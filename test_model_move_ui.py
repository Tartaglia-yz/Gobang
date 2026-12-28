import os
import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from ai_move import ModelMoveError
from model_move_ui import ask_retry, request_move_with_retry


class ModelMoveUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.display.init()
        pygame.font.init()
        cls.screen = pygame.display.set_mode((600, 600))

    @classmethod
    def tearDownClass(cls):
        pygame.display.quit()
        pygame.font.quit()

    def test_keyboard_and_close_choices(self):
        for event, expected in (
            (pygame.event.Event(pygame.KEYDOWN, key=pygame.K_r), True),
            (pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN), True),
            (pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE), False),
            (pygame.event.Event(pygame.QUIT), False),
        ):
            with self.subTest(event=event), patch(
                "model_move_ui.pygame.event.get", return_value=[event]
            ):
                self.assertEqual(ask_retry(self.screen), expected)

    def test_mouse_choices_and_font_fallback(self):
        for pos, expected in (((205, 355), True), ((395, 355), False)):
            event = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos)
            with self.subTest(pos=pos), patch(
                "model_move_ui.pygame.font.match_font", return_value=None
            ), patch("model_move_ui.pygame.event.get", return_value=[event]):
                self.assertEqual(ask_retry(self.screen), expected)

    def test_failed_move_is_logged_and_retry_returns_move(self):
        board = [[0]]
        output = io.StringIO()
        with patch(
            "model_move_ui.get_best_move_from_model",
            side_effect=[ModelMoveError("连接失败"), (2, 3)],
        ) as move, patch("model_move_ui.ask_retry", return_value=True) as retry, patch(
            "model_move_ui.time.perf_counter", side_effect=[10.0, 11.25, 30.0, 32.5]
        ), redirect_stdout(output):
            with self.assertLogs("model_move_ui", level="ERROR") as logs:
                self.assertEqual(request_move_with_retry(self.screen, board), (2, 3))
        self.assertIn("连接失败", logs.output[0])
        self.assertEqual(move.call_count, 2)
        retry.assert_called_once_with(self.screen)
        self.assertEqual(output.getvalue(), "电脑下棋位置: [2, 3]，耗时: 3.75 秒\n")

    def test_success_reports_position_and_duration_on_one_line(self):
        output = io.StringIO()
        with patch("model_move_ui.get_best_move_from_model", return_value=(4, 5)), patch(
            "model_move_ui.time.perf_counter", side_effect=[10.0, 12.345]
        ), redirect_stdout(output):
            self.assertEqual(request_move_with_retry(self.screen, [[0]]), (4, 5))
        self.assertEqual(output.getvalue(), "电脑下棋位置: [4, 5]，耗时: 2.35 秒\n")

    def test_cancel_does_not_retry(self):
        output = io.StringIO()
        with patch(
            "model_move_ui.get_best_move_from_model",
            side_effect=ModelMoveError("配置错误"),
        ) as move, patch("model_move_ui.ask_retry", return_value=False), redirect_stdout(output):
            with self.assertLogs("model_move_ui", level="ERROR") as logs:
                self.assertIsNone(request_move_with_retry(self.screen, [[0]]))
        self.assertIn("配置错误", logs.output[0])
        move.assert_called_once()
        self.assertEqual(output.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
