"""
BBS 模块处理函数

此模块包含 BBS（公告板系统）的业务逻辑处理函数：
- index_page:       显示帖子列表页面
- new_post_handler: 处理新帖子发布
- delete_post_handler: 处理帖子删除

所有函数都使用适当的输入验证和错误处理。
"""

import logging
from typing import Union

from flask import current_app, flash, redirect, render_template, request, url_for
from werkzeug.wrappers import Response as BaseResponse

from .models import PostModel

logger = logging.getLogger(__name__)


def _get_post_model() -> PostModel:
    """从应用扩展中取出帖子模型实例（由 create_app 统一构造）。

    不使用模块级单例：模块级实例会在 import 时读盘、阻碍测试替换数据文件，
    且调试模式下主/子进程各持一份内存副本，会互相覆盖写入。
    """
    return current_app.extensions["post_model"]


# 发帖字段长度上限
MAX_TITLE_CHARS = 200
MAX_CONTENT_CHARS = 5000
MAX_AUTHOR_CHARS = 50


def _validate_post_input(title: str, content: str, author: str) -> str | None:
    """校验发帖字段。

    Args:
        title (str): 帖子标题。
        content (str): 帖子内容。
        author (str): 作者名称。

    Returns:
        str | None: 校验失败时返回提示文案；全部合法时返回 None。
    """
    if not title or not content:
        return "标题和内容不能为空"
    if len(title) > MAX_TITLE_CHARS:
        return f"标题长度不能超过 {MAX_TITLE_CHARS} 个字符"
    if len(content) > MAX_CONTENT_CHARS:
        return f"内容长度不能超过 {MAX_CONTENT_CHARS} 个字符"
    if len(author) > MAX_AUTHOR_CHARS:
        return f"作者名称长度不能超过 {MAX_AUTHOR_CHARS} 个字符"
    return None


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
        posts = _get_post_model().get_all_posts()
        return render_template("bbs/index.html", posts=posts)
    except Exception as e:
        # 处理可能的数据库 / 文件读取错误
        flash(f"加载帖子失败：{str(e)}", "danger")
        return render_template("bbs/index.html", posts=[])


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

        # 输入验证：四段重复的 if/flash/redirect 收敛成一次校验
        error = _validate_post_input(title, content, author)
        if error:
            flash(error, "warning")
            return redirect(url_for("bbs.index"))

        # 设置默认作者
        if not author:
            author = "匿名用户"

        # 创建新帖子
        post_model = _get_post_model()
        post_model.create_post(title, content, ip, author)

        # 检查是否为 AJAX 请求
        is_ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest"

        if is_ajax:
            # AJAX 请求：返回部分 HTML 用于动态更新
            posts = post_model.get_all_posts()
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
        _get_post_model().delete_post(post_id)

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
