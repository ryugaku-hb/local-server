import os

from .cli import get_max_content_length_from_input, get_port_from_input
from .config import Config


def get_runtime_config() -> tuple[type[Config], int]:
    """获取运行时的配置，包括配置类和端口号。

    此函数处理 Flask 调试模式下的多进程问题：
    - 主进程：验证配置、获取用户端口输入、设置环境变量
    - 子进程：从环境变量读取端口，避免重复输入

    返回配置类和实际使用的端口号。

    Returns:
        tuple: (Config 类, 端口号)
    """
    # 验证配置
    Config.validate()

    if os.getenv("WERKZEUG_RUN_MAIN") != "true":  # 只在主进程中执行一次
        # 获取用户输入
        port: int = get_port_from_input()
        max_content_length: int = get_max_content_length_from_input()

        # 更新 Config 类属性
        Config.PORT = port
        Config.MAX_CONTENT_LENGTH = max_content_length

        # 存入环境变量，供子进程读取
        os.environ["FLASK_PORT"] = str(port)
        os.environ["FLASK_MAX_CONTENT_LENGTH"] = str(max_content_length)
        # os.environ 设置的环境变量会传递给子进程
        # 子进程启动时可以通过 os.getenv 读取

        return Config, port
    else:
        # 子进程: 从环境变量读取端口号
        return Config, Config.PORT

    # --- WERKZEUG_RUN_MAIN 说明 ---
    # WERKZEUG_RUN_MAIN 是 Werkzeug 开发服务器在调试模式下使用的一个环境变量,
    # 主要用于区分主进程和自动重启的子进程。
    # 作用机制:
    # 当 Flask 应用以 debug=True 启动时, Werkzeug 会启用自动重启功能 (热更新)
    # 此时会启动两个进程:
    # - 主进程: 执行原始命令 (如 python3 app.py), 此时 WERKZEUG_RUN_MAIN 未设置或为 None
    # - 子进程: Werkzeug 自动重启应用时创建, 此时会设置 WERKZEUG_RUN_MAIN = 'true'
    # 典型使用场景:
    # if __name__ == "__main__":
    #     if os.environ.get("WERKZEUG_RUN_MAIN") != "true":
    #         # 这段代码只在主进程执行一次
    #     app.run(debug=True)
    # 通过判断 os.environ["WERKZEUG_RUN_MAIN"] 是否为 "true",
    # 可以避免主进程和子进程重复执行某些逻辑，例如 input()
