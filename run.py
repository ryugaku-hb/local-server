"""
Flask 应用启动脚本

此脚本是应用的入口点，负责：
- 获取运行时配置（包括端口）
- 创建 Flask 应用实例
- 启动开发服务器

运行方式：
    python run.py

服务器将在指定端口启动，支持文件上传和 BBS 功能。
"""

from app import create_app  # create_app: 创建 Flask 应用实例的工厂函数
from app.config import get_runtime_config  # get_runtime_config: 获取运行时配置和端口

# 判断该脚本是否是直接运行的 (而非作为模块导入)
if __name__ == "__main__":
    # 获取配置类和运行时端口
    config, port = get_runtime_config()

    # 使用配置创建 Flask 应用实例
    app = create_app(config)

    # 启动 Flask 服务器
    # - debug: 根据配置启用调试模式（默认关闭，开启后会暴露 Werkzeug 调试器）
    # - host: 监听地址，默认 127.0.0.1（仅本机）；要用局域网共享则设置 FLASK_HOST=0.0.0.0
    # - port: 使用获取的端口号
    app.run(debug=config.DEBUG, host=config.HOST, port=port)
