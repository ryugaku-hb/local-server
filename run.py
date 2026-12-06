"""应用启动入口。

流程只有三步：取运行时配置（交互终端里会询问端口与上传上限）→ 用配置类
创建 Flask 应用 → 启动开发服务器。

运行方式：
    python run.py

监听地址与调试开关由 FLASK_HOST / FLASK_DEBUG 控制，默认只监听 127.0.0.1。
"""

from app import create_app
from app.config import get_runtime_config

if __name__ == "__main__":
    # 已设置 FLASK_PORT / FLASK_MAX_CONTENT_LENGTH 或非交互环境时不再提问
    config, port = get_runtime_config()

    app = create_app(config)

    # debug 默认关闭：Werkzeug 调试器能在页面上执行任意代码，只应配合本机监听使用
    app.run(debug=config.DEBUG, host=config.HOST, port=port)
