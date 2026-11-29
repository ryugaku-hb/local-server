"""
文件模块的蓝图与视图

三层职责在这里收敛为两层：
- 本文件：HTTP 层，负责取参数、flash 反馈、返回响应；
- handlers.py：页面组装与上传编排（需要在请求上下文里 flash）；
- file_operations.py：纯文件系统操作，不依赖 Flask 之外的上下文。

Blueprint 定义与视图同处一文件，前缀和模板目录一眼可见：

- 名称: file（url_for 写作 file.index / file.upload）
- 前缀: /file
- 模板: 本模块下的 templates/（本模块无静态资源，故不声明 static_folder）
"""

from flask import Blueprint, flash, redirect, url_for

from .file_operations import delete_file, download_file
from .handlers import index_page, upload_handler

file_bp = Blueprint(
    "file",
    __name__,
    url_prefix="/file",
    template_folder="templates",
)


# 实际访问路径
# /file/                    -> index()              -> 文件列表
# /file/upload              -> upload()             -> 上传处理
# /file/download/<filename> -> download(filename)   -> 下载
# /file/delete/<filename>   -> delete(filename)     -> 删除


@file_bp.route("/", methods=["GET"])
def index():
    """文件模块首页：列出上传目录里的文件。"""
    return index_page()


@file_bp.route("/upload", methods=["POST"])
def upload():
    """处理上传：逐个保存，最后只发一条汇总消息。"""
    return upload_handler()


@file_bp.route("/download/<filename>", methods=["GET"])
def download(filename: str):
    """按文件名下载；中文与特殊字符由 Werkzeug 自动解码。

    文件名非法时 file_operations 会 abort(400)，文件不存在则 abort(404)，
    都由全局错误页接管。
    """
    return download_file(filename)


@file_bp.route("/delete/<filename>", methods=["POST"])
def delete(filename: str):
    """删除指定文件，用 POST 避免误触或爬虫误删。"""
    result = delete_file(filename)

    if result.success:
        flash(message=f"✅ 文件 {result.filename} 删除成功！", category="success")
    else:
        flash(
            message=f"❌ 删除文件 {result.filename} 失败！错误：{result.error}",
            category="danger",
        )

    return redirect(url_for("file.index"))
