"""
文件模块处理函数

此模块包含文件上传/下载功能的业务逻辑处理函数：
- index_page:       显示文件列表页面
- upload_handler:   处理文件上传
- download_handler: 处理文件下载
- delete_handler:   处理文件删除

所有函数都使用 Flask 的 flash 消息提供用户反馈，并进行适当的输入验证。
"""

from flask import Response, flash, redirect, render_template, request, url_for
from werkzeug.wrappers import Response as BaseResponse

from .file_operations import delete_file, download_file, save_file
from .utils import (allowed_file, ensure_upload_folder_exists, get_file_size,
                    get_files)


def index_page() -> str:
    """文件列表页面处理函数

    获取文件列表并渲染首页模板。
    确保上传目录存在，并传递文件信息到模板。

    Returns:
        str: 渲染后的 HTML 页面

    Raises:
        TemplateNotFound: 如果模板文件不存在
    """
    # 确保上传文件夹存在
    ensure_upload_folder_exists()

    # 获取文件列表
    files = get_files()

    # 渲染模板，传递文件列表和文件大小获取函数
    return render_template(
        "file/index.html", files=files, get_file_size=get_file_size
    )  # render_template(template_name, **context): 渲染指定模板并传递上下文变量


def upload_handler() -> BaseResponse:
    """文件上传处理函数

    处理用户上传的文件，包括验证、保存和反馈。
    使用 flash 消息向用户报告上传结果。

    验证步骤：
    1. 检查请求中是否有文件字段
    2. 检查用户是否选择了文件
    3. 验证文件类型是否允许
    4. 保存文件并处理结果

    Returns:
        BaseResponse: 重定向响应

    Note:
        使用 flash 消息提供用户反馈，支持不同类别 (success, warning, danger)
    """

    # --- request.files 说明 ---
    # Flask 中 request.files 是处理文件上传的核心:
    # 它是一个类字典 (dict-like) 结构，包含所有通过 <input type="file"> 上传的文件。
    # 每个 key 对应表单里 <input type="file" name="xxx"> 的 name 值。
    # 每个 value 是一个 Werkzeug 的 FileStorage 对象，包含文件名、文件内容等信息。
    #
    # 示例 HTML 表单:
    # <form method="POST" enctype="multipart/form-data">
    #     <input type="file" name="files" multiple>
    #     <input type="submit" value="上传">
    # </form>
    #
    # 示例用法:
    # files = request.files.getlist("files")
    # for file in files:
    #     file.filename      # 用户上传的文件名
    #     file.save(path)    # 保存文件到指定路径

    # 检查请求中是否包含文件字段
    if "files" not in request.files:
        # 没有文件字段，提示用户选择文件
        flash(
            message="⚠️ 请求中没有文件字段。", category="warning"
        )  # flash(message, category): 在下一个请求中显示消息，category 用于区分消息类型
        return redirect(request.url)

    # 获取上传的文件对象列表
    files = request.files.getlist("files")

    # 检查用户是否选择了文件
    if not files or all(file.filename == "" for file in files):
        # 没有选择文件，提示用户
        flash(message="⚠️ 未选择文件，请选择文件。", category="warning")
        return redirect(request.url)

    # 初始化结果计数
    success_count = 0
    fail_count = 0
    failed_files = []

    # 处理每个文件
    for file in files:
        if file and file.filename and allowed_file(file.filename):
            result = save_file(file)

            if not result.success:
                # 文件保存失败
                fail_count += 1
                failed_files.append(result.filename)
                flash(
                    message=f"⚠️ 文件 【{result.filename}】 已存在！",
                    category="warning",
                )
            else:
                # 文件上传成功
                success_count += 1
                flash(
                    message=f"✅ 文件 【{result.filename}】 上传成功！",
                    category="success",
                )
        else:
            fail_count += 1
            failed_files.append(file.filename or "unknown")
            flash(
                message=f"❌ 文件 【{file.filename or 'unknown'}】 类型不允许。",
                category="danger",
            )

    # 总结上传结果
    if success_count > 0 and fail_count == 0:
        flash(
            message=f"✅ 所有 {success_count} 个文件上传成功！",
            category="success",
        )
    elif success_count > 0 and fail_count > 0:
        flash(
            message=f"⚠️ {success_count} 个文件上传成功，{fail_count} 个失败。",
            category="warning",
        )
    elif fail_count > 0:
        flash(
            message=f"❌ 所有 {fail_count} 个文件上传失败。",
            category="danger",
        )

    return redirect(url_for("file.index"))


def download_handler(filename: str) -> Response:
    """文件下载处理函数

    根据文件名提供文件下载服务。
    如果文件不存在，file_operations.download_file 会处理错误。

    Args:
        filename (str): 要下载的文件名

    Returns:
        Response: Flask 响应对象，包含文件数据或错误页面
    """
    return download_file(filename)


def delete_handler(filename: str) -> BaseResponse:
    """文件删除处理函数

    删除指定的文件并提供用户反馈。
    处理删除成功和失败的情况。

    Args:
        filename (str): 要删除的文件名

    Returns:
        BaseResponse: 重定向响应

    Note:
        删除操作不可逆，成功后显示成功消息，失败时显示错误详情
    """
    result = delete_file(filename)

    if result.success:
        flash(
            message=f"✅ 文件 {result.filename} 删除成功！",
            category="success",
        )
    else:
        flash(
            message=f"❌ 删除文件 {result.filename} 失败！错误：{result.error}",
            category="danger",
        )

    return redirect(url_for("file.index"))
