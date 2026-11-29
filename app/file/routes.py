"""
文件模块的蓝图与路由

Blueprint 定义和视图放在同一文件：前缀、模板目录一眼可见，也不必再从
`__init__.py` 反向 import bp。

- 名称: file（url_for 写作 file.index / file.upload）
- 前缀: /file
- 模板: 本模块下的 templates/（本模块无静态资源，故不声明 static_folder）
"""

from flask import Blueprint

from .handlers import (delete_handler, download_handler, index_page,
                       upload_handler)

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
    """按文件名下载；中文与特殊字符由 Werkzeug 自动解码。"""
    return download_handler(filename)


@file_bp.route("/delete/<filename>", methods=["POST"])
def delete(filename: str):
    """删除指定文件。用 POST 是为了避免误触或爬虫误删。"""
    return delete_handler(filename)
