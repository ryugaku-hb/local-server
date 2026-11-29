"""
Flask 应用工厂模块

此模块定义了 Flask 应用的创建函数，包括：
- 应用实例化
- 配置加载
- 蓝图注册
- 路由和错误处理

主要功能：
- create_app(): 应用工厂函数
"""

from flask import Flask, redirect, url_for

from .bbs import bbs_bp
from .bbs.models import PostModel
from .config import Config
from .file import file_bp


def create_app(config: type[Config]) -> Flask:
    """创建并配置 Flask 应用实例。

    使用应用工厂模式创建 Flask 应用，支持不同的配置类。
    注册文件和 BBS 蓝图，设置首页和错误页面。

    Args:
        config: 配置类，包含应用的所有配置项。

    Returns:
        Flask: 配置完成的 Flask 应用实例。
    """
    # 创建 Flask 应用实例，指定模板和静态文件目录
    app = Flask(__name__, template_folder="templates", static_folder="static")

    # 从配置类加载配置项到应用配置中
    app.config.from_object(config)

    # 帖子模型挂在应用扩展上，由工厂统一构造：
    # 避免模块级单例在 import 时就读盘，也便于测试替换数据文件路径。
    app.extensions["post_model"] = PostModel(app.config["BBS_DATA_FILE"])

    # 注册功能模块的蓝图
    app.register_blueprint(file_bp)  # 文件上传/下载模块
    app.register_blueprint(bbs_bp)  # BBS 公告板模块

    # 定义根路径路由，重定向到文件模块首页
    @app.route("/")
    def home():
        return redirect(url_for("file.index"))
        # 可选：重定向到 BBS 首页
        # return redirect(url_for("bbs.index"))

    # 定义 404 错误处理器，重定向到文件模块首页
    @app.errorhandler(404)
    def page_not_found(e):
        return redirect(url_for("file.index"))

    return app
