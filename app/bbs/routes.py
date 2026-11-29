"""
BBS 模块的蓝图与路由

Blueprint 定义和视图放在同一文件：前缀、模板与静态目录一眼可见，
`__init__.py` 只负责把 bbs_bp 暴露给 create_app。

- 名称: bbs（url_for 写作 bbs.index / bbs.new_post）
- 前缀: /bbs
- 模板: 本模块下的 templates/，静态资源: 本模块下的 static/
"""

from flask import Blueprint

from .handlers import delete_post_handler, index_page, new_post_handler

bbs_bp = Blueprint(
    "bbs",
    __name__,
    url_prefix="/bbs",
    template_folder="templates",
    static_folder="static",
)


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


@bbs_bp.route("/delete/<post_id>", methods=["POST"])
def delete_post(post_id: str):
    """帖子删除路由

    删除指定帖子，需要 POST 请求确认。

    Args:
        post_id (str): 要删除的帖子唯一标识
    """
    return delete_post_handler(post_id)
