"""文件模块的蓝图与视图。

分工：
- 本文件：HTTP 层，取参数、调业务、返回响应；
- handlers.py：页面组装与上传/批量操作编排（需要请求上下文与 flash）；
- file_operations.py：纯文件系统操作，不依赖 Flask 请求。

蓝图名 file，前缀 /file，模板放在本模块的 templates/；本模块没有静态资源。

实际访问路径
- /file/                    index()            文件列表
- /file/upload              upload()           上传处理
- /file/view/<filename>     view(filename)     页内预览
- /file/download/<filename> download(filename) 下载
- /file/delete/<filename>   delete(filename)   删除
- /file/rename/<filename>   rename(filename)   重命名
- /file/batch/delete        batch_delete()     批量删除
- /file/batch/download      batch_download()   打包下载
"""

from flask import Blueprint, flash, jsonify, redirect, request

from .file_operations import delete_file, download_file, preview_file
from .handlers import (FRAGMENT_HEADER, batch_delete_handler,
                       batch_download_handler, file_list_fragment, index_page,
                       listing_args_from_url, rename_handler, safe_return_url,
                       upload_handler)

file_bp = Blueprint(
    "file",
    __name__,
    url_prefix="/file",
    template_folder="templates",
)


@file_bp.route("/", methods=["GET"])
def index():
    """文件模块首页：列出上传目录里的文件。"""
    return index_page()


@file_bp.route("/upload", methods=["POST"])
def upload():
    """处理上传：逐个保存，最后只发一条汇总消息。"""
    return upload_handler()


@file_bp.route("/view/<filename>", methods=["GET"])
def view(filename: str):
    """在页面内直接预览图片、PDF 或视频；不支持的类型返回 415。"""
    return preview_file(filename)


@file_bp.route("/download/<filename>", methods=["GET"])
def download(filename: str):
    """按文件名下载；中文与特殊字符由 Werkzeug 自动解码。

    文件名非法时 file_operations 会 abort(400)，文件不存在则 abort(404)，
    都由全局错误页接管。
    """
    return download_file(filename)


@file_bp.route("/delete/<filename>", methods=["POST"])
def delete(filename: str):
    """删除指定文件，用 POST 避免误触或爬虫误删。

    页内局部刷新时只回文件区片段与失败 JSON，前端就地替换、不跳页；
    普通提交仍走 flash + 重定向。表单里的 next 让删除后保留搜索/筛选。
    """
    result = delete_file(filename)
    fragment = request.headers.get(FRAGMENT_HEADER) == "fetch"
    target_url = safe_return_url()

    if result.success:
        if fragment:
            return file_list_fragment(
                next_url=target_url, **listing_args_from_url(target_url)
            )
        flash(message=f"文件 {result.filename} 已删除。", category="success")
        return redirect(target_url)

    message = f"删除文件 {result.filename} 失败：{result.error}"
    if fragment:
        return jsonify({"error": message}), 409
    flash(message=message, category="danger")
    return redirect(target_url)


@file_bp.route("/rename/<filename>", methods=["POST"])
def rename(filename: str):
    """重命名文件；POST 提交，避免预览脚本或爬虫改掉文件名。

    新名字来自表单字段 new_name，扩展名仍需在白名单里，
    重名与非法名字都不会覆盖原文件。
    """
    return rename_handler(filename)


@file_bp.route("/batch/delete", methods=["POST"])
def batch_delete():
    """批量删除选中的文件，支持局部刷新与普通表单提交。"""
    return batch_delete_handler()


@file_bp.route("/batch/download", methods=["GET"])
def batch_download():
    """把选中的文件打包成 ZIP 下载。"""
    return batch_download_handler()
