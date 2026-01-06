"""
文件模块路由定义

此模块定义了文件上传/下载功能的 URL 路由，包括：
- 首页：显示文件列表
- 上传：处理文件上传
- 下载：提供文件下载
- 删除：删除指定文件

所有路由都绑定到 "file" Blueprint，URL 前缀为 /file。
"""

from . import file_bp
from .handlers import (delete_handler, download_handler, index_page,
                       upload_handler)

# 绑定 Blueprint 路由和视图处理函数
# Blueprint 名为 "file"，挂载在 url_prefix="/file"

# 实际访问路径
# /file/                    -> index_page()               -> 文件列表页面
# /file/upload              -> upload_handler()           -> 文件上传处理
# /file/download/<filename> -> download_handler(filename) -> 文件下载
# /file/delete/<filename>   -> delete_handler(filename)   -> 文件删除

# url_for() 的 endpoint 参数格式为 "file.函数名"
# 使用 url_for("file.index")、url_for("file.upload") 等


@file_bp.route("/", methods=["GET"])
def index():
    """文件模块首页路由

    显示文件列表和管理界面。
    """
    return index_page()


@file_bp.route("/upload", methods=["POST"])
def upload():
    """文件上传路由

    处理用户上传的文件，保存到服务器并返回结果。
    """
    return upload_handler()


@file_bp.route("/download/<filename>", methods=["GET"])
def download(filename: str):
    """文件下载路由

    根据文件名提供文件下载服务。
    支持中文文件名等特殊字符。
    """
    return download_handler(filename)


@file_bp.route("/delete/<filename>", methods=["POST"])
def delete(filename: str):
    """文件删除路由

    删除指定的文件，需要 POST 请求确认。
    """
    return delete_handler(filename)
