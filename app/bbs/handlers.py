"""BBS 处理函数：把 HTTP 输入交给业务层与持久化层。

- index_page:          渲染帖子列表
- new_post_handler:    校验 → 落库 → 重定向回列表（PRG）
- delete_post_handler: 按 ID 删除并反馈

字段长度上限与校验规则在 service.py，读写 SQLite 在 repository.py，
这里只负责取参数、调服务、把结果翻成 flash。
"""

import logging
import math
from datetime import datetime
from itertools import groupby
from typing import Union

from flask import (current_app, flash, jsonify, redirect, render_template,
                   request, url_for)
from werkzeug.wrappers import Response as BaseResponse

from .device import describe_device
from .repository import PostRepository
from .service import (
    MAX_AUTHOR_CHARS,
    MAX_CONTENT_CHARS,
    MAX_TITLE_CHARS,
    create_post,
    validate_post_input,
)

logger = logging.getLogger(__name__)

# 每页帖子数：列表式布局下 10 条一页，手机上也不会滚太久
PAGE_SIZE = 10

# 局部刷新的约定：脚本带这个请求头，服务端只回帖子区片段而不是整页
FRAGMENT_HEADER = "X-Requested-With"


def _get_post_repo() -> PostRepository:
    """从应用扩展中取出帖子仓库（由 create_app 统一构造）。

    不用模块级单例：模块级实例会在 import 时读盘、阻碍测试替换数据文件，
    调试模式下主/子进程各持一份内存副本，会互相覆盖写入。
    """
    return current_app.extensions["post_repo"]


def _wants_fragment() -> bool:
    """本次请求是否来自页内局部刷新（post_form.js 会带上 FRAGMENT_HEADER）。"""
    return request.headers.get(FRAGMENT_HEADER) == "fetch"


def _group_posts_by_day(posts: list) -> list[tuple[str, list]]:
    """把已按时间倒序的帖子按日期分组，保持原有顺序。

    Jinja 的 groupby 会重新排序，直接把分组后的日期倒过来；
    这里用 itertools.groupby，输入已是倒序，输出就仍是倒序。
    """
    return [
        (day, list(items))
        for day, items in groupby(posts, key=lambda post: post.day)
    ]


def _list_context(page: int = 1, query: str = "") -> dict:
    """组装帖子区渲染需要的数据：列表、当前页、总页数、总数与字段上限。

    整页渲染与局部刷新的片段共用这一份，避免两处各算一遍导致页码不一致。
    字段上限一并带上，保证局部刷新换出来的编辑框也有限长。
    """
    repo = _get_post_repo()
    total = repo.count_posts(query)
    pages = max(1, math.ceil(total / PAGE_SIZE))
    page = min(max(page, 1), pages)
    posts = repo.list_posts(
        limit=PAGE_SIZE, offset=(page - 1) * PAGE_SIZE, query=query
    )
    return {
        "posts": posts,
        "post_groups": _group_posts_by_day(posts),
        "today": datetime.now().strftime("%Y-%m-%d"),
        "page": page,
        "pages": pages,
        "total": total,
        "query": query,
        "max_title": MAX_TITLE_CHARS,
        "max_content": MAX_CONTENT_CHARS,
        "max_author": MAX_AUTHOR_CHARS,
    }


def _current_page(pages: int) -> int:
    """从 ?page= 取页码并夹在 1..pages 之间，非法输入一律回第一页。"""
    try:
        page = int(request.args.get("page", 1))
    except (TypeError, ValueError):
        return 1
    return min(max(page, 1), pages)


def index_page() -> str:
    """渲染 BBS 整页：当前页帖子、按天分组，以及前端 maxlength 用的字段上限。

    字段上限一并传给模板，保证前端限制与后端校验来自同一处常量。
    ``?q=`` 是搜索关键词，只匹配标题、正文与署名。

    Returns:
        str: 渲染后的 HTML 页面。
    """
    query = request.args.get("q", "").strip()
    try:
        # 页码要先按总页数夹取，所以先取总数，再取当页数据
        repo = _get_post_repo()
        pages = max(1, math.ceil(repo.count_posts(query) / PAGE_SIZE))
        context = _list_context(_current_page(pages), query)
        return render_template("bbs/index.html", **context)
    except Exception as e:
        # 数据库损坏或表结构异常时也别白屏：给提示并渲染空列表
        flash(f"加载帖子失败：{str(e)}", "danger")
        return render_template(
            "bbs/index.html",
            posts=[],
            post_groups=[],
            today=datetime.now().strftime("%Y-%m-%d"),
            page=1,
            pages=1,
            total=0,
            query=query,
            max_title=MAX_TITLE_CHARS,
            max_content=MAX_CONTENT_CHARS,
            max_author=MAX_AUTHOR_CHARS,
        )


def _post_failed(message: str, category: str) -> Union[str, BaseResponse]:
    """发布失败的统一出口：局部刷新回 JSON，普通提交走 flash + 重定向。

    局部刷新时不再 flash，否则错误会和页面上的红字提示重复，
    还会残留到下一次整页刷新里。

    Args:
        message: 给用户看的失败原因。
        category: flash 类别；``danger`` 视为服务端错误，局部刷新回 500。

    Returns:
        Union[str, BaseResponse]: 重定向响应，或 ``{"error": ...}`` 的 JSON。
    """
    if _wants_fragment():
        status = 500 if category == "danger" else 400
        return jsonify({"error": message}), status
    flash(message, category)
    return redirect(url_for("bbs.index"))


def new_post_handler() -> Union[str, BaseResponse]:
    """处理新帖提交：取表单 → 校验 → 落库 → 按提交方式返回。

    两种返回方式：
    - 普通表单提交：flash 反馈 + 302 回列表（PRG，刷新不会重复发帖）
    - 页内局部刷新（带 FRAGMENT_HEADER）：成功直接回帖子区片段，
      校验失败回 {"error": ...} 的 JSON，前端就地显示，不整页跳转

    Returns:
        Union[str, BaseResponse]: 重定向响应、帖子区片段或错误 JSON
    """
    try:
        # 三个文本字段统一去首尾空白，避免「只输空格」绕过非空校验
        title = request.form.get("title", "").strip()
        content = request.form.get("content", "").strip()
        author = request.form.get("author", "").strip()
        ip = request.remote_addr or "unknown"
        # 设备只在发帖这一刻记录：它是「发帖设备」，不是当前访问者的
        device = describe_device(request.headers.get("User-Agent"))

        # 校验规则在 service.py，这里只关心「有没有错」和「怎么回复」
        error = validate_post_input(title, content, author)
        if error:
            return _post_failed(error, "warning")

        # 默认署名与落库都在 service.create_post 里
        repo = _get_post_repo()
        create_post(repo, title, content, author, ip, device)

        if _wants_fragment():
            # 新帖子在第一页最前面，直接回第一页的片段给前端替换
            return render_template("bbs/_post_area.html", **_list_context())

        # PRG：提交成功后重定向回列表，刷新页面不会重复发帖
        flash("帖子发布成功！", "success")
        return redirect(url_for("bbs.index"))

    except ValueError as e:
        # 字段内容不合法属于可预期的业务错误
        return _post_failed(f"发布帖子失败：{str(e)}", "warning")
    except Exception:
        # 其余异常属于程序问题，记日志后给用户笼统提示
        logger.exception("发布帖子时发生未预期错误")
        return _post_failed("发布帖子失败：服务器内部错误", "danger")


def _index_url(page: int, query: str = "") -> str:
    """回列表的地址：只有需要时才带查询串，保持 URL 干净。"""
    if page <= 1 and not query:
        return url_for("bbs.index")
    return url_for("bbs.index", page=page, q=query)


def _requested_page() -> int:
    """从 ?page= 里取用户当前所在的页，非法值一律当第 1 页（不夹取，交给渲染时处理）。"""
    try:
        return max(int(request.args.get("page", 1)), 1)
    except (TypeError, ValueError):
        return 1


def _back_url() -> str:
    """回到用户刚才所在的那一页，并保留搜索词。"""
    return _index_url(_requested_page(), request.args.get("q", "").strip())


def pin_post_handler(post_id: str) -> BaseResponse:
    """把帖子置顶或取消置顶。

    表单字段 ``pinned`` 为 "1" 表示置顶，其余值都按取消置顶处理。

    Args:
        post_id: 帖子唯一标识。

    Returns:
        BaseResponse: 带 flash 反馈的重定向响应。
    """
    pinned = request.form.get("pinned") == "1"

    try:
        _get_post_repo().set_pinned(post_id, pinned)
    except ValueError as e:
        flash(f"置顶操作失败：{e}", "danger")
        return redirect(_back_url())
    except Exception:
        logger.exception("置顶帖子时发生未预期错误")
        flash("置顶操作失败：服务器内部错误", "danger")
        return redirect(_back_url())

    flash("已置顶这条帖子。" if pinned else "已取消置顶。", "success")
    return redirect(_back_url())


def delete_post_handler(post_id: str) -> Union[str, BaseResponse]:
    """按帖子 ID 删除，并按提交方式返回整页跳转或帖子区片段。

    两种返回方式：
    - 普通表单提交：flash 反馈 + 302 回原页（PRG）
    - 页内局部刷新：成功回刷新后的帖子区片段，失败回错误 JSON，
      前端就地替换，页面不跳回顶部

    Args:
        post_id: 要删除的帖子唯一标识。

    Returns:
        Union[str, BaseResponse]: 重定向响应、帖子区片段或错误 JSON

    Note:
        目前没有用户认证，任何人都可以删除帖子；部署到公网前必须加权限控制。
    """
    fragment = _wants_fragment()
    page = _requested_page()
    query = request.args.get("q", "").strip()

    try:
        _get_post_repo().delete_post(post_id)

        if fragment:
            # 页码在渲染时会被夹取：删掉某页最后一条不会停在空页
            return render_template("bbs/_post_area.html", **_list_context(page, query))

        flash("帖子删除成功！", "success")
        return redirect(_index_url(page, query))

    except ValueError as e:
        # 帖子不存在属于可预期的业务错误，直接提示用户
        message = f"删除帖子失败：{str(e)}"
        if fragment:
            return jsonify({"error": message}), 404
        flash(message, "danger")
        return redirect(_index_url(page, query))
    except Exception:
        # 其余异常属于程序问题，记日志后再给用户一个笼统提示
        logger.exception("删除帖子时发生未预期错误")
        message = "删除帖子失败：服务器内部错误"
        if fragment:
            return jsonify({"error": message}), 500
        flash(message, "danger")
        return redirect(_index_url(page, query))
