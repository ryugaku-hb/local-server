"""
文件模块处理函数

此模块包含文件上传功能的业务逻辑处理函数：
- index_page:       显示文件列表页面
- upload_handler:   处理文件上传

下载与删除的响应逻辑在 views.py 里，这里不再保留纯转发的壳。

所有函数都使用 Flask 的 flash 消息提供用户反馈，并进行适当的输入验证。
"""

from datetime import datetime
from urllib.parse import parse_qs, urlsplit

from flask import (flash, jsonify, redirect, render_template, request,
                   send_file, url_for)
from werkzeug.wrappers import Response as BaseResponse

from .file_operations import build_zip_archive, delete_file, save_file
from .utils import (allowed_file, ensure_upload_folder_exists, get_file_size,
                    preview_kind, query_files)

# 局部刷新的约定：脚本带这个请求头，服务端只回文件区片段而不是整页
FRAGMENT_HEADER = "X-Requested-With"


def _page_number(value: str | None) -> int:
    """把页码参数转成 >=1 的整数，非法值回到第一页。"""
    try:
        return max(1, int(value or 1))
    except (TypeError, ValueError):
        return 1


def listing_args_from_url(url: str | None) -> dict:
    """从 ``next`` 地址里取回筛选状态；只接受文件模块内部路径。"""
    if not url:
        return {}
    parsed = urlsplit(url)
    if parsed.scheme or parsed.netloc or parsed.path not in {"/file", "/file/"}:
        return {}
    params = parse_qs(parsed.query)
    return {
        "query": params.get("q", [""])[0],
        "file_type": params.get("type", ["all"])[0],
        "sort": params.get("sort", ["newest"])[0],
        "page": _page_number(params.get("page", ["1"])[0]),
    }


def safe_return_url(fallback: str | None = None) -> str:
    """取表单/查询串里的 ``next``，只允许跳回文件模块本地页面。"""
    next_url = request.values.get("next", "")
    if next_url:
        parsed = urlsplit(next_url)
        if not parsed.scheme and not parsed.netloc and parsed.path in {"/file", "/file/"}:
            return next_url
    return fallback or url_for("file.index")


def _listing_from_values(values) -> object:
    """用请求参数组装当前文件列表。"""
    return query_files(
        query=values.get("q", ""),
        file_type=values.get("type", "all"),
        sort=values.get("sort", "newest"),
        page=_page_number(values.get("page")),
    )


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

    listing = _listing_from_values(request.args)
    current_url = request.full_path if request.query_string else request.path

    return render_template(
        "file/index.html",
        files=listing.files,
        listing=listing,
        next_url=current_url,
        get_file_size=get_file_size,
        preview_kind=preview_kind,
    )


def file_list_fragment(
    query: str = "",
    file_type: str = "all",
    sort: str = "newest",
    page: int = 1,
    next_url: str | None = None,
) -> str:
    """只渲染文件区（搜索栏 + 数量 + 表格 / 空态 + 分页）。

    删除、上传后由前端就地替换这一块，页面滚动位置与筛选状态都不受影响。
    """
    ensure_upload_folder_exists()
    listing = query_files(query=query, file_type=file_type, sort=sort, page=page)
    return render_template(
        "file/_file_area.html",
        files=listing.files,
        listing=listing,
        next_url=next_url or url_for("file.index"),
        get_file_size=get_file_size,
        preview_kind=preview_kind,
    )


def _upload_failed(message: str, category: str = "warning") -> BaseResponse:
    """上传失败的统一出口：局部刷新回 JSON，普通提交走 flash + 重定向。"""
    if request.headers.get(FRAGMENT_HEADER) == "fetch":
        return jsonify({"error": message, "message": message, "category": category}), 400
    flash(message=message, category=category)
    return redirect(safe_return_url())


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
        return _upload_failed("没有收到文件，请重新选择后上传。")

    # 获取上传的文件对象列表
    files = request.files.getlist("files")

    # 检查用户是否选择了文件
    if not files or all(file.filename == "" for file in files):
        # 没有选择文件，提示用户
        return _upload_failed("还没有选择文件，请先选择要上传的文件。")

    # 初始化结果计数
    # 分类收集结果，循环里不再逐条 flash（否则上传 10 个文件会弹 11 条消息）
    succeeded: list[str] = []
    failed: list[str] = []
    rejected: list[str] = []
    renamed: list[str] = []

    # 处理每个文件
    for file in files:
        if file and file.filename and allowed_file(file.filename):
            result = save_file(file)

            if not result.success:
                # 保存失败，通常是文件名非法或磁盘问题
                failed.append(result.filename)
            else:
                succeeded.append(result.filename)
                if result.renamed:
                    renamed.append(f"{file.filename} → {result.filename}")
        else:
            rejected.append(file.filename or "unknown")

    # 只发一条汇总消息
    message, category = _summarize_upload(succeeded, failed, rejected, renamed)

    target_url = safe_return_url()
    if request.headers.get(FRAGMENT_HEADER) == "fetch":
        # XHR 上传：回文案 + 最新的文件区片段，前端就地替换、页面不跳不滚
        return jsonify(
            {
                "message": message,
                "category": category,
                "files_html": file_list_fragment(
                    next_url=target_url, **listing_args_from_url(target_url)
                ),
            }
        )

    flash(message=message, category=category)
    return redirect(target_url)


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
    succeeded: list[str],
    failed: list[str],
    rejected: list[str],
    renamed: list[str],
) -> tuple[str, str]:
    """把上传结果汇总成一条 flash 文案。

    Args:
        succeeded: 上传成功的文件名（已含改名前后的最终名字）。
        failed: 保存失败的文件名（名字非法、磁盘错误等）。
        rejected: 因扩展名不在白名单而拒绝的文件名。
        renamed: 因同名而自动改名的记录，形如 "a.txt → a(1).txt"。

    Returns:
        tuple[str, str]: (提示文案, flash 类别)
    """
    total = len(succeeded) + len(failed) + len(rejected)
    problems = len(failed) + len(rejected)

    if total == 0:
        return "没有收到任何文件。", "warning"

    # 改名不是失败，但要让用户知道落盘的名字变了
    rename_note = f"（{len(renamed)} 个同名文件已自动改名）" if renamed else ""

    if problems == 0:
        return (
            f"{len(succeeded)} 个文件上传成功：{_join_names(succeeded)}{rename_note}",
            "success",
        )

    reasons = []
    if failed:
        reasons.append(f"保存失败：{_join_names(failed)}")
    if rejected:
        reasons.append(f"类型不允许：{_join_names(rejected)}")
    detail = "；".join(reasons)

    if not succeeded:
        return f"{problems} 个文件上传失败（{detail}）", "danger"

    return (
        f"{len(succeeded)} 个文件上传成功，{problems} 个失败（{detail}）{rename_note}",
        "warning",
    )


def _batch_delete_message(succeeded: list[str], failed: list[str]) -> tuple[str, str]:
    """把批量删除结果压成一条提示。"""
    if not failed:
        return f"已删除 {len(succeeded)} 个文件。", "success"
    if not succeeded:
        return f"{len(failed)} 个文件删除失败：{_join_names(failed)}", "danger"
    return (
        f"已删除 {len(succeeded)} 个，{len(failed)} 个失败：{_join_names(failed)}",
        "warning",
    )


def batch_delete_handler() -> BaseResponse:
    """批量删除选中的文件；局部刷新回片段，普通提交走 flash + 重定向。"""
    filenames = list(dict.fromkeys(request.form.getlist("files")))
    target_url = safe_return_url()

    if not filenames:
        message = "没有选中文件，请先勾选要删除的文件。"
        if request.headers.get(FRAGMENT_HEADER) == "fetch":
            return jsonify({"error": message, "message": message}), 400
        flash(message=message, category="warning")
        return redirect(target_url)

    succeeded: list[str] = []
    failed: list[str] = []
    for filename in filenames:
        result = delete_file(filename)
        if result.success:
            succeeded.append(filename)
        else:
            failed.append(filename)

    message, category = _batch_delete_message(succeeded, failed)
    if request.headers.get(FRAGMENT_HEADER) == "fetch":
        return jsonify(
            {
                "message": message,
                "category": category,
                "files_html": file_list_fragment(
                    next_url=target_url, **listing_args_from_url(target_url)
                ),
            }
        )

    flash(message=message, category=category)
    return redirect(target_url)


def batch_download_handler() -> BaseResponse:
    """把选中的文件打成一个 ZIP 下载；文件名非法或缺失时不下载残缺包。"""
    filenames = list(dict.fromkeys(request.args.getlist("files")))
    target_url = safe_return_url()

    if not filenames:
        flash("没有选中文件，请先勾选要打包的文件。", "warning")
        return redirect(target_url)

    result = build_zip_archive(filenames)
    if not result.success or result.archive is None:
        flash(f"打包失败：{result.error}", "danger")
        return redirect(target_url)

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    response = send_file(
        result.archive,
        mimetype="application/zip",
        as_attachment=True,
        download_name=f"files-{stamp}.zip",
    )
    response.call_on_close(result.archive.close)
    return response
