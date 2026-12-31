"""文件模块的处理层：列表渲染、上传编排与批量操作。

- index_page / file_list_fragment：整页与局部刷新用的文件区
- upload_handler：多文件上传，汇总成一条反馈
- batch_delete_handler / batch_download_handler：批量删除与打包下载

实际的写入、删除与打包在 file_operations.py；这里只负责取参数、组织反馈
和选择返回整页还是片段。
"""

from datetime import datetime
from urllib.parse import parse_qs, urlsplit

from flask import (flash, jsonify, redirect, render_template, request,
                   send_file, url_for)
from werkzeug.wrappers import Response as BaseResponse

from .file_operations import (build_zip_archive, delete_file, rename_file,
                              save_file)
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
    """从 ``next`` 地址里取回搜索/筛选/排序/页码；只接受文件模块内部路径。"""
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
    """用请求参数（查询串或表单）组装当前文件列表。"""
    return query_files(
        query=values.get("q", ""),
        file_type=values.get("type", "all"),
        sort=values.get("sort", "newest"),
        page=_page_number(values.get("page")),
    )


def index_page() -> str:
    """渲染文件列表整页。

    列表参数全部来自查询串；next_url 带上当前查询串，删除/上传后能回到
    同一筛选条件下的同一页。

    Returns:
        str: 渲染后的 HTML 页面。
    """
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

    Args:
        query: 文件名关键词。
        file_type: 筛选大类。
        sort: 排序键。
        page: 页码，从 1 开始。
        next_url: 写进删除/翻页链接的回跳地址；为空时用文件页首页。

    Returns:
        str: 渲染后的文件区 HTML 片段。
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
    """上传失败的统一出口：局部刷新回 JSON，普通提交走 flash + 重定向。

    Args:
        message: 给用户看的失败原因。
        category: flash 类别，默认 ``warning``。

    Returns:
        BaseResponse: 局部刷新用的 JSON（400），或 flash 后的重定向响应。
    """
    if request.headers.get(FRAGMENT_HEADER) == "fetch":
        return jsonify({"error": message, "message": message, "category": category}), 400
    flash(message=message, category=category)
    return redirect(safe_return_url())


def upload_handler() -> BaseResponse:
    """接收一次上传请求里的全部文件，逐个保存后汇总成一条反馈。

    表单字段名固定为 files；任一文件可能因扩展名、文件名或磁盘问题失败，
    但不影响同批次其它文件。默认走 flash + 重定向，带局部刷新头时改回
    JSON（文案 + 最新文件区片段）。

    Returns:
        BaseResponse: 重定向响应，或局部刷新用的 JSON。
    """
    # 字段缺失（表单没带 enctype 或没选文件）与选了空文件是两种提示
    if "files" not in request.files:
        return _upload_failed("没有收到文件，请重新选择后上传。")

    # getlist 一次取出多选的全部文件，每项是 Werkzeug 的 FileStorage
    files = request.files.getlist("files")

    if not files or all(file.filename == "" for file in files):
        return _upload_failed("还没有选择文件，请先选择要上传的文件。")

    # 分类收集结果，循环里不逐条 flash：上传 10 个文件只该有一条汇总消息
    succeeded: list[str] = []
    failed: list[str] = []
    rejected: list[str] = []
    renamed: list[str] = []

    for file in files:
        if file and file.filename and allowed_file(file.filename):
            result = save_file(file)

            if not result.success:
                # 名字非法、同名副本过多或磁盘写入失败
                failed.append(result.filename)
            else:
                succeeded.append(result.filename)
                if result.renamed:
                    renamed.append(f"{file.filename} → {result.filename}")
        else:
            rejected.append(file.filename or "unknown")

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
        names: 文件名列表。
        limit: 最多列出几个名字。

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
    """把批量删除结果压成一条提示。

    Args:
        succeeded: 删除成功的文件名。
        failed: 删除失败的文件名。

    Returns:
        tuple[str, str]: (提示文案, flash 类别)。
    """
    if not failed:
        return f"已删除 {len(succeeded)} 个文件。", "success"
    if not succeeded:
        return f"{len(failed)} 个文件删除失败：{_join_names(failed)}", "danger"
    return (
        f"已删除 {len(succeeded)} 个，{len(failed)} 个失败：{_join_names(failed)}",
        "warning",
    )


def rename_handler(filename: str) -> BaseResponse:
    """把文件改成表单里提交的新名字，然后回到当前页。

    改名是不可撤销的操作，但也不做局部刷新：重命名后文件名变了，
    整页刷新一次更不容易让人对着旧名字操作。

    Args:
        filename: 原文件名。

    Returns:
        BaseResponse: 带 flash 反馈的重定向响应。
    """
    new_name = request.form.get("new_name", "").strip()
    target_url = safe_return_url()

    if not new_name:
        flash("新文件名不能为空。", "warning")
        return redirect(target_url)

    result = rename_file(filename, new_name)
    if result.success:
        flash(f"已把 {result.old_name} 重命名为 {result.new_name}。", "success")
    else:
        flash(f"重命名 {filename} 失败：{result.error}", "danger")
    return redirect(target_url)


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
