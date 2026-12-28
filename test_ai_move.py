import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from langchain_core.exceptions import OutputParserException
from langchain_core.output_parsers import PydanticOutputParser
from langchain_openai import ChatOpenAI
from openai import APIConnectionError
import httpx
from pydantic import ValidationError

from ai_move import (
    BOARD_SIZE, MAX_ATTEMPTS, ModelMoveError, MoveMatrix, create_model,
    get_best_move_from_model, load_model_settings,
)


def matrix_at(x, y):
    matrix = [[0] * BOARD_SIZE for _ in range(BOARD_SIZE)]
    matrix[y][x] = 1
    return matrix


class MoveMatrixTests(unittest.TestCase):
    def setUp(self):
        create_model.cache_clear()
        self.addCleanup(create_model.cache_clear)
        self.config = SimpleNamespace(
            MODEL_URL="https://example.com/v1/chat/completions",
            AUTHORIZATION="Bearer test-key",
            MODEL_NAME="test/model",
        )
        config_patch = patch("ai_move.import_module", return_value=self.config)
        config_patch.start()
        self.addCleanup(config_patch.stop)

    def test_reads_api_config_and_normalizes_url_and_key(self):
        for authorization in ("test-key", " Bearer test-key ", "bearer test-key"):
            for url in ("https://example.com/v1", " https://example.com/v1/chat/completions/ "):
                with self.subTest(authorization=authorization, url=url):
                    self.config.AUTHORIZATION = authorization
                    self.config.MODEL_URL = url
                    self.assertEqual(
                        load_model_settings(),
                        ("https://example.com/v1", "test-key", "test/model"),
                    )

    def test_model_name_is_required_and_trimmed(self):
        for value in (None, "", "   ", 123):
            with self.subTest(value=value), self.assertRaisesRegex(ModelMoveError, "MODEL_NAME"):
                self.config.MODEL_NAME = value
                load_model_settings()
        del self.config.MODEL_NAME
        with self.assertRaisesRegex(ModelMoveError, "MODEL_NAME"):
            load_model_settings()
        self.config.MODEL_NAME = "  another/model  "
        self.assertEqual(load_model_settings()[2], "another/model")

    def test_invalid_config_is_reported_without_disclosing_secret(self):
        for authorization in ("", "Bearer ", "secret with space", None):
            with self.subTest(authorization=authorization):
                self.config.AUTHORIZATION = authorization
                with self.assertRaises(ModelMoveError) as error:
                    load_model_settings()
                self.assertNotIn("secret with space", str(error.exception))
        self.config.AUTHORIZATION = "test-key"
        for url in ("", "not-a-url", "https://example.com/v1?key=secret", "https://example.com:invalid"):
            with self.subTest(url=url), self.assertRaises(ModelMoveError):
                self.config.MODEL_URL = url
                load_model_settings()

    def test_missing_config_is_reported(self):
        with patch("ai_move.import_module", side_effect=ModuleNotFoundError(name="config")):
            with self.assertRaisesRegex(ModelMoveError, "找不到 config.py"):
                load_model_settings()

    def test_missing_config_dependency_is_not_misreported(self):
        with patch("ai_move.import_module", side_effect=ModuleNotFoundError(name="dependency")):
            with self.assertRaises(ModuleNotFoundError):
                load_model_settings()

    @patch("ai_move.ChatOpenAI")
    def test_client_is_reused_and_rebuilt_if_settings_change(self, chat_model):
        structured = chat_model.return_value.with_structured_output.return_value
        structured.invoke.return_value = MoveMatrix(matrix=matrix_at(3, 5))
        board = [[0] * BOARD_SIZE for _ in range(BOARD_SIZE)]
        get_best_move_from_model(board)
        get_best_move_from_model(board)
        self.assertEqual(chat_model.call_count, 1)
        self.config.AUTHORIZATION = "new-key"
        get_best_move_from_model(board)
        self.assertEqual(chat_model.call_count, 2)
        self.config.MODEL_NAME = "another/model"
        get_best_move_from_model(board)
        self.assertEqual(chat_model.call_count, 3)
        self.assertEqual(chat_model.call_args.kwargs["model"], "another/model")

    def test_langchain_parser_accepts_json_matrix(self):
        parser = PydanticOutputParser(pydantic_object=MoveMatrix)
        result = parser.invoke(json.dumps({"matrix": matrix_at(3, 5)}))
        self.assertEqual(result.matrix[5][3], 1)

    def test_rejects_bad_shapes_values_and_marker_counts(self):
        invalid: list[object] = [
            [[0] * BOARD_SIZE for _ in range(BOARD_SIZE - 1)],
            [[0] * (BOARD_SIZE - 1) for _ in range(BOARD_SIZE)],
            [[0] * BOARD_SIZE for _ in range(BOARD_SIZE)],
            [[1] * BOARD_SIZE for _ in range(BOARD_SIZE)],
        ]
        for value in (True, "1", 2, -1):
            invalid_matrix: list[list[object]] = [list(row) for row in matrix_at(3, 5)]
            invalid_matrix[5][3] = value
            invalid.append(invalid_matrix)
        for matrix in invalid:
            with self.subTest(matrix=matrix), self.assertRaises(ValidationError):
                MoveMatrix.model_validate({"matrix": matrix})

    def test_real_langchain_json_mode_retries_malformed_response(self):
        requests = []

        def respond(request):
            payload = json.loads(request.content)
            requests.append(payload)
            self.assertEqual(str(request.url), "https://example.com/v1/chat/completions")
            self.assertEqual(request.headers["Authorization"], "Bearer test-key")
            content = "not json" if len(requests) == 1 else json.dumps(
                {"matrix": matrix_at(4, 6)}
            )
            return httpx.Response(200, json={
                "id": "test",
                "object": "chat.completion",
                "model": "test",
                "choices": [{
                    "index": 0,
                    "message": {"role": "assistant", "content": content},
                    "finish_reason": "stop",
                }],
            })

        with httpx.Client(transport=httpx.MockTransport(respond)) as client:
            def create_model(**kwargs):
                return ChatOpenAI(**kwargs, http_client=client)

            with patch("ai_move.ChatOpenAI", side_effect=create_model):
                self.assertEqual(
                    get_best_move_from_model([[0] * BOARD_SIZE for _ in range(BOARD_SIZE)]),
                    (4, 6),
                )
        self.assertEqual(len(requests), 2)
        self.assertEqual(requests[0]["model"], "test/model")
        self.assertEqual(requests[0]["response_format"], {"type": "json_object"})
        self.assertEqual(requests[0]["max_tokens"], 1024)
        self.assertNotIn("max_completion_tokens", requests[0])

    @patch("ai_move.ChatOpenAI")
    def test_retries_invalid_and_occupied_then_returns_xy(self, chat_model):
        structured = chat_model.return_value.with_structured_output.return_value
        structured.invoke.side_effect = [
            OutputParserException("invalid JSON"),
            MoveMatrix(matrix=matrix_at(2, 1)),
            MoveMatrix(matrix=matrix_at(3, 5)),
        ]
        board = [[0] * BOARD_SIZE for _ in range(BOARD_SIZE)]
        board[1][2] = 1
        self.assertEqual(get_best_move_from_model(board), (3, 5))
        self.assertEqual(structured.invoke.call_count, 3)
        self.assertEqual(board[5][3], 0)
        chat_model.return_value.with_structured_output.assert_called_once_with(
            MoveMatrix, method="json_mode"
        )

    @patch("ai_move.ChatOpenAI")
    def test_exhausted_retries_raise(self, chat_model):
        structured = chat_model.return_value.with_structured_output.return_value
        structured.invoke.side_effect = OutputParserException("invalid JSON")
        with self.assertRaises(ModelMoveError):
            get_best_move_from_model([[0] * BOARD_SIZE for _ in range(BOARD_SIZE)])
        self.assertEqual(structured.invoke.call_count, MAX_ATTEMPTS)

    @patch("ai_move.ChatOpenAI")
    def test_api_error_is_reported(self, chat_model):
        structured = chat_model.return_value.with_structured_output.return_value
        structured.invoke.side_effect = APIConnectionError(
            request=httpx.Request("POST", "https://example.com")
        )
        with self.assertRaisesRegex(ModelMoveError, "模型 API 请求失败"):
            get_best_move_from_model([[0] * BOARD_SIZE for _ in range(BOARD_SIZE)])


if __name__ == "__main__":
    unittest.main()
