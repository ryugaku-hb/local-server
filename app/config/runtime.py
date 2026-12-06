"""启动阶段的运行时配置：按需交互提问，并处理调试模式下的主/子进程衔接。"""

import os
import sys

from .cli import get_max_content_length_from_input, get_port_from_input
from .config import Config


def _prompt_enabled() -> bool:
    """判断启动时是否需要交互式提问。

    以下两种情况跳过提问，直接采用当前配置：
    - 已通过 FLASK_PORT / FLASK_MAX_CONTENT_LENGTH 显式指定；
    - 标准输入不是终端（编辑器、CI、管道里启动）。

    不这么做的话，在 VS Code 调试器或脚本中启动时 input() 会阻塞或抛 EOFError。

    Returns:
        bool: 需要交互时返回 True。
    """
    if "FLASK_PORT" in os.environ or "FLASK_MAX_CONTENT_LENGTH" in os.environ:
        return False
    return sys.stdin.isatty()


def get_runtime_config() -> tuple[type[Config], int]:
    """获取运行时的配置，包括配置类和端口号。

    此函数处理 Flask 调试模式下的多进程问题：
    - 主进程：验证配置、按需获取用户输入、设置环境变量
    - 子进程：从环境变量读取端口，避免重复输入

    返回配置类和实际使用的端口号。

    Returns:
        tuple: (Config 类, 端口号)
    """
    # 先校验：DEBUG 与对外监听冲突这类问题不该等到服务起来才发现
    Config.validate()

    if os.getenv("WERKZEUG_RUN_MAIN") == "true":
        # 子进程：端口已由主进程写进环境变量，直接复用，避免二次提问
        return Config, Config.PORT

    # 主进程：只在可以交互时提问，否则沿用环境变量或默认值
    if _prompt_enabled():
        port: int = get_port_from_input()
        max_content_length: int = get_max_content_length_from_input()
    else:
        port = Config.PORT
        max_content_length = Config.MAX_CONTENT_LENGTH

    # 更新 Config 类属性
    Config.PORT = port
    Config.MAX_CONTENT_LENGTH = max_content_length

    # 存入环境变量，供子进程读取
    os.environ["FLASK_PORT"] = str(port)
    os.environ["FLASK_MAX_CONTENT_LENGTH"] = str(max_content_length)

    return Config, port
