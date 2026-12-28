from functools import lru_cache
from importlib import import_module
from typing import Annotated
from urllib.parse import urlsplit

from langchain_core.exceptions import OutputParserException
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from openai import OpenAIError
from pydantic import BaseModel, ConfigDict, Field, SecretStr, ValidationError, model_validator

BOARD_SIZE = 15
MAX_ATTEMPTS = 3
MAX_OUTPUT_TOKENS = 1024

Cell = Annotated[int, Field(strict=True, ge=0, le=1)]
Row = Annotated[list[Cell], Field(min_length=BOARD_SIZE, max_length=BOARD_SIZE)]


class MoveMatrix(BaseModel):
    model_config = ConfigDict(extra="forbid")

    matrix: list[Row] = Field(min_length=BOARD_SIZE, max_length=BOARD_SIZE)

    @model_validator(mode="after")
    def check_single_move(self):
        if sum(sum(row) for row in self.matrix) != 1:
            raise ValueError("落子矩阵必须恰好包含一个 1")
        return self


class ModelMoveError(Exception):
    """模型无法提供有效落子。"""


def load_model_settings() -> tuple[str, str, str]:
    try:
        config = import_module("config")
    except ModuleNotFoundError as exc:
        if exc.name != "config":
            raise
        raise ModelMoveError("找不到 config.py，请按照 README 配置模型 API") from exc

    authorization = getattr(config, "AUTHORIZATION", None)
    if not isinstance(authorization, str):
        raise ModelMoveError("请在 config.py 中将 AUTHORIZATION 配置为 API 密钥字符串")
    api_key = authorization.strip()
    if api_key.lower() == "bearer":
        api_key = ""
    elif api_key.lower().startswith("bearer "):
        api_key = api_key[7:].strip()
    if not api_key or any(char.isspace() for char in api_key):
        raise ModelMoveError("config.py 中的 AUTHORIZATION 为空或格式不正确")

    url = getattr(config, "MODEL_URL", None)
    if not isinstance(url, str) or not url.strip():
        raise ModelMoveError("请在 config.py 中配置 MODEL_URL")
    url = url.strip().rstrip("/")
    try:
        parsed = urlsplit(url)
        valid_url = (
            parsed.scheme in ("http", "https")
            and bool(parsed.hostname)
            and parsed.port != 0
            and not parsed.username
            and not parsed.password
            and not parsed.query
            and not parsed.fragment
            and not any(char.isspace() for char in url)
        )
    except ValueError:
        valid_url = False
    if not valid_url:
        raise ModelMoveError("config.py 中的 MODEL_URL 不是有效的 API 地址")

    model_name = getattr(config, "MODEL_NAME", None)
    if not isinstance(model_name, str) or not model_name.strip():
        raise ModelMoveError("请在 config.py 中配置非空的 MODEL_NAME")
    return url.removesuffix("/chat/completions"), api_key, model_name.strip()


@lru_cache(maxsize=1)
def create_model(base_url: str, api_key: str, model_name: str):
    return ChatOpenAI(
        model=model_name,
        api_key=SecretStr(api_key),
        base_url=base_url,
        temperature=0.1,
        extra_body={"max_tokens": MAX_OUTPUT_TOKENS},
        timeout=60,
        max_retries=0,
    ).with_structured_output(MoveMatrix, method="json_mode")


def get_best_move_from_model(board: list[list[int]]) -> tuple[int, int]:
    base_url, api_key, model_name = load_model_settings()
    model = create_model(base_url, api_key, model_name)
    messages = [
        SystemMessage(content=(
            "你是一位五子棋高手，执棋为 2，玩家执棋为 1，空位为 0。"
            "请分析棋盘，选择可以取胜或阻止对手获胜的空位。"
            "必须只返回 JSON 对象，格式为 {\"matrix\": [[...], ...]}。"
            "matrix 必须为 15 行 15 列的二维整数数组，除了选中落子位置为 1，"
            "其余所有位置均为 0，且 1 必须恰好出现一次。"
            "矩阵索引为 matrix[行 y][列 x]，从 0 开始。"
        )),
        HumanMessage(content=f"当前棋盘（board[y][x]）：{board}"),
    ]

    last_error = ""
    for _ in range(MAX_ATTEMPTS):
        try:
            move = model.invoke(messages)
            if not isinstance(move, MoveMatrix):
                raise ValueError("模型未返回落子矩阵")
            for y, row in enumerate(move.matrix):
                for x, cell in enumerate(row):
                    if cell == 1:
                        if board[y][x] != 0:
                            raise ValueError(f"位置 [{x}, {y}] 已有棋子")
                        return x, y
        except (OutputParserException, ValidationError, ValueError) as exc:
            last_error = str(exc)[:400]
            messages.append(HumanMessage(content=(
                f"上次输出无效：{last_error}。请重新输出符合要求的 JSON 落子矩阵，"
                "并确保标记的位置在当前棋盘上为空。"
            )))
        except OpenAIError as exc:
            raise ModelMoveError(f"模型 API 请求失败：{exc}") from exc

    raise ModelMoveError(f"模型连续 {MAX_ATTEMPTS} 次未返回有效的落子矩阵：{last_error}")
