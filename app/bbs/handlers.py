"""
BBS 处理函数：把 HTTP 输入交给业务层与持久化层

- index_page:          渲染帖子列表
- new_post_handler:    校验 → 落库 → 反馈（AJAX 时返回列表片段）
- delete_post_handler: 按 ID 删除并反馈

字段长度上限与校验规则在 service.py，读写 JSON 在 repository.py，
这里只负责取参数、调服务、把结果翻成 flash。
"""

import logging
import math
from typing import Union

from flask import current_app, flash, redirect, render_template, request, url_for
from werkzeug.wrappers import Response as BaseResponse

from .repository import PostRepository
from .service import create_post, validate_post_input

logger = logging.getLogger(__name__)

# 每页帖子数：卡片式布局下 10 条一页在手机上也不会太长
PAGE_SIZE = 10


def _get_post_repo() -> PostRepository:
    """从应用扩展中取出帖子仓库（由 create_app 统一构造）。

    不用模块级单例：模块级实例会在 import 时读盘、阻碍测试替换数据文件，
    调试模式下主/子进程各持一份内存副本，会互相覆盖写入。
    """
    return current_app.extensions["post_repo"]


def _current_page(pages: int) -> int:
    """从 ?page= 取页码并夹在 1..pages 之间，非法输入一律回第一页。"""
    try:
        page = int(request.args.get("page", 1))
    except (TypeError, ValueError):
        return 1
    return min(max(page, 1), pages)


def index_page() -> str:
    """BBS 首页处理函数

    获取所有帖子并渲染首页模板。
    按时间倒序显示，最新的帖子在前。

    Returns:
        str: 渲染后的 HTML 页面

    Raises:
        TemplateNotFound: 如果模板文件不存在
    """
    try:
        repo = _get_post_repo()
        total = repo.count_posts()
        pages = max(1, math.ceil(total / PAGE_SIZE))
        page = _current_page(pages)
        posts = repo.list_posts(limit=PAGE_SIZE, offset=(page - 1) * PAGE_SIZE)
        return render_template(
            "bbs/index.html", posts=posts, page=page, pages=pages, total=total
        )
    except Exception as e:
        # 处理可能的数据库 / 文件读取错误
        flash(f"加载帖子失败：{str(e)}", "danger")
        return render_template(
            "bbs/index.html", posts=[], page=1, pages=1, total=0
        )


def new_post_handler() -> Union[str, BaseResponse]:
    """新帖子发布处理函数

    处理用户提交的新帖子，包括输入验证、内容清理和保存。
    使用 flash 消息提供用户反馈。

    验证步骤：
    1. 检查必需字段是否存在
    2. 验证字段长度和内容
    3. 清理和过滤输入内容
    4. 保存帖子并返回结果

    Returns:
        BaseResponse: 重定向响应或部分 HTML 内容

    Note:
        支持 AJAX 提交，返回部分 HTML 用于动态更新
    """
    try:
        # 获取表单数据
        title = request.form.get("title", "").strip()
        content = request.form.get("content", "").strip()
        author = request.form.get("author", "").strip()
        ip = request.remote_addr or "unknown"

        # 校验规则在 service.py，这里只关心「有没有错」和「怎么回复」
        error = validate_post_input(title, content, author)
        if error:
            flash(error, "warning")
            return redirect(url_for("bbs.index"))

        # 默认署名与落库都在 service.create_post 里
        repo = _get_post_repo()
        create_post(repo, title, content, author, ip)

        # 检查是否为 AJAX 请求
        is_ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest"

        if is_ajax:
            # AJAX 请求：返回部分 HTML 用于动态更新
            posts = repo.list_posts(limit=PAGE_SIZE)
            html = render_template("bbs/_post_list.html", posts=posts)
            return html
        else:
            # 普通表单提交：重定向到首页
            flash("帖子发布成功！", "success")
            return redirect(url_for("bbs.index"))

    except ValueError as e:
        # 字段内容不合法属于可预期的业务错误
        flash(f"发布帖子失败：{str(e)}", "warning")
        return redirect(url_for("bbs.index"))
    except Exception:
        # 其余异常属于程序问题，记日志后给用户笼统提示
        logger.exception("发布帖子时发生未预期错误")
        flash("发布帖子失败：服务器内部错误", "danger")
        return redirect(url_for("bbs.index"))


def delete_post_handler(post_id: str) -> BaseResponse:
    """帖子删除处理函数

    按帖子 ID 删除，包含错误处理。

    Args:
        post_id (str): 要删除的帖子唯一标识

    Returns:
        BaseResponse: 重定向响应

    Note:
        目前没有用户认证，任何人都可以删除帖子
        生产环境应添加权限控制
    """
    try:
        # 执行删除操作
        _get_post_repo().delete_post(post_id)

        flash("帖子删除成功！", "success")
        return redirect(url_for("bbs.index"))

    except ValueError as e:
        # 帖子不存在属于可预期的业务错误，直接提示用户
        flash(f"删除帖子失败：{str(e)}", "danger")
        return redirect(url_for("bbs.index"))
    except Exception:
        # 其余异常属于程序问题，记日志后再给用户一个笼统提示
        logger.exception("删除帖子时发生未预期错误")
        flash("删除帖子失败：服务器内部错误", "danger")
        return redirect(url_for("bbs.index"))
