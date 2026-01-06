"""
BBS 模块处理函数

此模块包含 BBS（公告板系统）的业务逻辑处理函数：
- index_page:       显示帖子列表页面
- new_post_handler: 处理新帖子发布
- delete_post_handler: 处理帖子删除

所有函数都使用适当的输入验证和错误处理。
"""

from typing import Union

from flask import flash, redirect, render_template, request, url_for
from werkzeug.wrappers import Response as BaseResponse

from .models import PostModel

# 初始化帖子模型
post_model = PostModel()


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
        posts = post_model.get_all_posts()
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

        # 输入验证
        if not title or not content:
            flash("标题和内容不能为空", "warning")
            return redirect(url_for("bbs.index"))

        if len(title) > 200:
            flash("标题长度不能超过 200 个字符", "warning")
            return redirect(url_for("bbs.index"))

        if len(content) > 5000:
            flash("内容长度不能超过 5000 个字符", "warning")
            return redirect(url_for("bbs.index"))

        if len(author) > 50:
            flash("作者名称长度不能超过 50 个字符", "warning")
            return redirect(url_for("bbs.index"))

        # 内容清理（基础的 XSS 防护）
        title = title.replace("<", "&lt;").replace(">", "&gt;")
        content = content.replace("<", "&lt;").replace(">", "&gt;")
        author = author.replace("<", "&lt;").replace(">", "&gt;")

        # 设置默认作者
        if not author:
            author = "匿名用户"

        # 创建新帖子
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

    except Exception as e:
        flash(f"发布帖子失败：{str(e)}", "danger")
        return redirect(url_for("bbs.index"))


def delete_post_handler(post_index: int) -> BaseResponse:
    """帖子删除处理函数

    删除指定索引的帖子，包含权限检查和错误处理。

    Args:
        post_index (int): 要删除的帖子索引（从最新帖子开始计数）

    Returns:
        BaseResponse: 重定向响应

    Note:
        目前没有用户认证，任何人都可以删除帖子
        生产环境应添加权限控制
    """
    try:
        # 验证索引范围
        if post_index < 0:
            flash("无效的帖子索引", "warning")
            return redirect(url_for("bbs.index"))

        # 执行删除操作
        post_model.delete_post(post_index)

        flash("帖子删除成功！", "success")
        return redirect(url_for("bbs.index"))

    except Exception as e:
        flash(f"删除帖子失败：{str(e)}", "danger")
        return redirect(url_for("bbs.index"))
