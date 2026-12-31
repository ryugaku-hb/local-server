"""Flask 应用工厂。

create_app() 统一日志、装配配置与帖子仓库、注册蓝图，并挂上根路径跳转与
404/413/500 错误页。测试通过传入不同的配置类来隔离数据目录。
"""

import logging
import os
from logging.handlers import RotatingFileHandler

from flask import Flask, Response, redirect, render_template, request, url_for
from flask.globals import request_ctx
from werkzeug.exceptions import HTTPException

from .bbs import bbs_bp
from .bbs.repository import PostRepository
from .config import Config
from .file import file_bp
from .lan import lan_base_url
from .qr import qr_bp
from .security import init_security
from .utils import human_size

logger = logging.getLogger(__name__)

# 日志文件滚动上限：单文件 1 MB，保留 3 份历史
LOG_MAX_BYTES = 1_000_000
LOG_BACKUP_COUNT = 3

# 其它 HTTP 错误的中文标题与说明；未列出的状态码回落到 Werkzeug 的 description
HTTP_ERROR_TEXT: dict[int, tuple[str, str]] = {
    400: ("请求有误", "提交的内容不合法，可能是文件名或参数带了非法字符。"),
    401: ("需要登录", "服务启用了 Basic 认证，请输入启动时配置的用户名与密码。"),
    403: ("来源不可信", "这次请求不是从本站页面发起的，已拒绝执行。"),
    405: ("请求方式不对", "这个地址不接受当前的请求方式，请从页面上的按钮操作。"),
    409: ("状态冲突", "文件或数据刚被改动过，请刷新页面后重试。"),
    415: ("不支持的类型", "该文件类型不支持在线预览，请下载后查看。"),
}


def configure_logging(config: type[Config]) -> None:
    """统一配置根日志：控制台 + 按大小滚动的文件。

    全项目只有 bbs 的 models/handlers 用 logging，如果不在这里统一配置，
    默认的 root logger 没有格式、没有时间戳、也不会落盘，出了问题只能靠终端
    里滚动过的输出回看。配置成文件后，上传失败、数据文件损坏备份这类事件
    可以事后查 data/logs/app.log。

    Args:
        config: 配置类，提供 LOG_FILE 与 DEBUG。
    """
    log_path = config.LOG_FILE
    log_dir = os.path.dirname(log_path)
    if log_dir:
        os.makedirs(log_dir, exist_ok=True)

    formatter = logging.Formatter(
        fmt="%(asctime)s %(levelname)-8s %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    file_handler = RotatingFileHandler(
        log_path,
        maxBytes=LOG_MAX_BYTES,
        backupCount=LOG_BACKUP_COUNT,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)

    # 反复调用 create_app（测试里每个用例都会建一次）时不叠加 handler
    logging.basicConfig(
        level=logging.DEBUG if config.DEBUG else logging.INFO,
        handlers=[console_handler, file_handler],
        force=True,
    )


def create_app(config: type[Config]) -> Flask:
    """创建并配置 Flask 应用实例。

    注册文件、BBS 与二维码蓝图，并设置首页跳转和错误页。

    Args:
        config: 配置类，包含应用的所有配置项。

    Returns:
        Flask: 配置完成的 Flask 应用实例。
    """
    # 统一日志：控制台 + 滚动文件，必须在其它模块打日志之前完成
    configure_logging(config)

    # 创建 Flask 应用实例，指定模板和静态文件目录
    app = Flask(__name__, template_folder="templates", static_folder="static")

    # 从配置类加载配置项到应用配置中
    app.config.from_object(config)

    # 可信 Host、Basic 认证与 CSRF 来源校验：必须在任何业务请求之前生效
    init_security(app)

    # 帖子仓库挂在应用扩展上，由工厂统一构造：
    # 避免模块级单例在 import 时就读盘，也便于测试替换数据文件路径。
    app.extensions["post_repo"] = PostRepository(app.config["BBS_DB_FILE"])

    # 注册功能模块的蓝图
    app.register_blueprint(file_bp)  # 文件上传/下载模块
    app.register_blueprint(bbs_bp)  # BBS 公告板模块
    app.register_blueprint(qr_bp)  # 局域网地址二维码

    @app.context_processor
    def inject_lan_url() -> dict[str, str | None]:
        """给模板提供局域网访问地址；只监听回环时不提供，页面自然不显示。"""
        return {"lan_url": lan_base_url(app.config.get("HOST", ""), app.config["PORT"])}

    @app.context_processor
    def inject_upload_meta() -> dict[str, str | int | list[str] | None]:
        """给模板提供上传相关的元信息：大小上限与允许的扩展名。

        上限给出可读文案与字节数（前端做总量预检），
        扩展名按字母排好序，页面据此提示「能传什么」，脚本据此提前拦掉不支持的文件。
        """
        limit = app.config.get("MAX_CONTENT_LENGTH") or 0
        return {
            "max_upload_label": human_size(limit) if limit else None,
            "max_upload_bytes": limit or None,
            "allowed_extensions": sorted(app.config.get("ALLOWED_EXTENSIONS") or []),
        }

    # 定义根路径路由，重定向到文件模块首页
    @app.route("/")
    def home():
        """根路径统一跳到文件模块，避免访问 / 看到空白页。"""
        return redirect(url_for("file.index"))

    # 404 / 413 / 500 各有更具体的 handler，这里兜住其余状态码（400 文件名非法、
    # 405 方法不对、415 不可预览等），避免落回 Werkzeug 的英文默认页
    @app.errorhandler(HTTPException)
    def handle_http_error(error: HTTPException):
        """把未被具体 handler 接管的 HTTP 错误渲染成统一错误页。"""
        code = error.code or 500
        title, detail = HTTP_ERROR_TEXT.get(
            code, ("请求无法完成", error.description or "服务器拒绝了这次请求。")
        )
        # Host 头被 TRUSTED_HOSTS 拒掉时 URL 适配器还没建起来，模板里的 url_for
        # 不可用，这种情况退回纯文本，否则错误页自己会再抛一次异常
        if getattr(request_ctx, "url_adapter", None) is None:
            return Response(
                f"{code} {title}\n{detail}",
                status=code,
                content_type="text/plain; charset=utf-8",
            )
        return render_template("error.html", code=code, title=title, detail=detail), code

    # 错误页统一渲染 error.html：给出真实状态码，而不是掩盖成跳转，
    # 否则写错的地址会被当成"提交成功"的 302。
    @app.errorhandler(404)
    def page_not_found(error):
        """地址不存在时渲染统一错误页，并保留真实的 404 状态码。"""
        return (
            render_template(
                "error.html",
                code=404,
                title="页面不存在",
                detail="这个地址没有对应的功能，可能是链接写错了。",
            ),
            404,
        )

    @app.errorhandler(413)
    def request_entity_too_large(error):
        """请求体超过 MAX_CONTENT_LENGTH 时给出中文提示与实际上限。"""
        limit = app.config.get("MAX_CONTENT_LENGTH") or 0
        detail = (
            f"本次上传超过了单次 {human_size(limit)} 的上限，请分批上传，"
            "或调大 FLASK_MAX_CONTENT_LENGTH。"
            if limit
            else "上传内容过大。"
        )
        logger.warning("413 请求体超限：%s", request.path)
        return (
            render_template(
                "error.html", code=413, title="上传内容过大", detail=detail
            ),
            413,
        )

    @app.errorhandler(500)
    def internal_error(error):
        """未处理异常：完整堆栈进日志，浏览器只看统一错误页。"""
        # 不把堆栈暴露给浏览器，但完整记进日志，便于事后定位
        logger.exception("500 未处理异常：%s", request.path)
        return (
            render_template(
                "error.html",
                code=500,
                title="服务器出错了",
                detail="详细堆栈已经写进 data/logs/app.log，可对照时间点查看。",
            ),
            500,
        )

    return app
