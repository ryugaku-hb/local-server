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
    # 分类收集结果，循环里不再逐条 flash（否则上传 10 个文件会弹 11 条消息）
    succeeded: list[str] = []
    duplicated: list[str] = []
    rejected: list[str] = []

    # 处理每个文件
    for file in files:
        if file and file.filename and allowed_file(file.filename):
            result = save_file(file)

            if not result.success:
                # 保存失败，通常是同名文件已存在
                duplicated.append(result.filename)
            else:
                succeeded.append(result.filename)
        else:
            rejected.append(file.filename or "unknown")

    # 只发一条汇总消息
    message, category = _summarize_upload(succeeded, duplicated, rejected)
    flash(message=message, category=category)

    return redirect(url_for("file.index"))


def _join_names(names: list[str], limit: int = 3) -> str:
    """把文件名列表拼成一句话，超过 limit 个时只列前几个。

    Args:
        names (list[str]): 文件名列表。
        limit (int): 最多列出几个名字。

    Returns:
        str: 拼接后的文件名描述。
    """
    head = "、".join(names[:limit])
    if len(names) > limit:
        return f"{head} 等 {len(names)} 个"
    return head


def _summarize_upload(
    succeeded: list[str], duplicated: list[str], rejected: list[str]
) -> tuple[str, str]:
    """把上传结果汇总成一条 flash 文案。

    Args:
        succeeded (list[str]): 上传成功的文件名。
        duplicated (list[str]): 因同名而失败的文件名。
        rejected (list[str]): 因扩展名不在白名单而失败的文件名。

    Returns:
        tuple[str, str]: (提示文案, flash 类别)
    """
    total = len(succeeded) + len(duplicated) + len(rejected)
    failed = len(duplicated) + len(rejected)

    if total == 0:
        return "⚠️ 未收到任何文件。", "warning"

    if failed == 0:
        return f"✅ {len(succeeded)} 个文件上传成功：{_join_names(succeeded)}", "success"

    # 失败原因拼成一段括号说明，避免拆成多条消息
    reasons = []
    if duplicated:
        reasons.append(f"已存在：{_join_names(duplicated)}")
    if rejected:
        reasons.append(f"类型不允许：{_join_names(rejected)}")
    detail = "；".join(reasons)

    if not succeeded:
        return f"❌ {failed} 个文件上传失败（{detail}）", "danger"

    return (
        f"⚠️ {len(succeeded)} 个成功，{failed} 个失败（{detail}）",
        "warning",
    )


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
