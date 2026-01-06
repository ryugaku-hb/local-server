"""
BBS 模块路由定义

此模块定义了 BBS（公告板系统）的 URL 路由，包括：
- 首页：显示帖子列表
- 新帖发布：处理新帖子创建
- 删除帖子：删除指定帖子

所有路由都绑定到 "bbs" Blueprint，URL 前缀为 /bbs。
"""

from . import bbs_bp
from .handlers import delete_post_handler, index_page, new_post_handler


@bbs_bp.route("/", methods=["GET"])
def index():
    """BBS 模块首页路由

    显示所有帖子列表和管理界面。
    """
    return index_page()


@bbs_bp.route("/new", methods=["POST"])
def new_post():
    """新帖子发布路由

    处理用户提交的新帖子，验证输入后保存到系统。
    """
    return new_post_handler()


@bbs_bp.route("/delete/<int:post_index>", methods=["POST"])
def delete_post(post_index: int):
    """帖子删除路由

    删除指定索引的帖子，需要 POST 请求确认。

    Args:
        post_index (int): 要删除的帖子索引（从最新帖子开始计数）
    """
    return delete_post_handler(post_index)
