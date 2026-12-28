# 五子棋游戏

这是一个使用 Pygame 和 LangChain 的五子棋游戏。玩家可以与电脑对战，电脑的下棋位置由模型 API 决定。

## 运行环境与安装

- Python 3.11（通过 uv 管理）
- Pygame 2.6.1
- Requests 2.32.3

```bash
uv sync
```

也可以使用 `pip install -r requirements.txt`。`pyproject.toml` 和 `uv.lock` 管理 uv 环境。

## 配置与运行

在项目目录中创建 `config.py`：

```python
MODEL_URL = "https://api.siliconflow.cn/v1"
MODEL_NAME = "Qwen/Qwen2.5-7B-Instruct"
AUTHORIZATION = "替换为你的API密钥"
```
在终端中运行以下命令启动游戏：

```bash
uv run gomoku.py
```

## 游戏玩法

- 使用方向键移动光标选择位置。
- 按下回车键在选定位置下棋。
- 玩家与电脑轮流下棋，先连成五子的玩家获胜。
- 电脑思考时仍可关闭游戏窗口；关闭窗口不会立即取消已发出的模型请求。
- 游戏结束时，棋盘上会显示胜负动画，5 秒后自动退出；也可以直接关闭窗口。
- 模型落子失败时，终端会显示错误详情；在游戏窗口中点击按钮，或按 R 重试、按 Esc 退出。

## 联系方式

如果有任何问题或建议，请在Issues中联系作者。

## 游戏截图

以下是游戏的截图预览：

![游戏截图](./1742797643380.jpg)
