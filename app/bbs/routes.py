"""BBS 模块的蓝图与路由。

蓝图名 bbs，前缀 /bbs；模板与静态资源都放在本模块目录下。
具体的参数处理与反馈逻辑在 handlers.py。

- /bbs/                index()            帖子列表（分页，?q= 搜索）
- /bbs/new             new_post()         发布新帖
- /bbs/pin/<id>        pin_post(id)       置顶 / 取消置顶
- /bbs/delete/<id>     delete_post(id)    按 ID 删除
"""

from flask import Blueprint

from .handlers import (delete_post_handler, index_page, new_post_handler,
                       pin_post_handler)

bbs_bp = Blueprint(
    "bbs",
    __name__,
    url_prefix="/bbs",
    template_folder="templates",
    static_folder="static",
)


@bbs_bp.route("/", methods=["GET"])
def index():
    """帖子列表页，按天分组展示；?page= 控制页码。"""
    return index_page()


@bbs_bp.route("/new", methods=["POST"])
def new_post():
    """接收新帖表单，校验并落库后回到列表。"""
    return new_post_handler()


@bbs_bp.route("/pin/<post_id>", methods=["POST"])
def pin_post(post_id: str):
    """置顶或取消置顶一条帖子，置顶后排在列表最前面。

    Args:
        post_id: 帖子唯一标识。
    """
    return pin_post_handler(post_id)


@bbs_bp.route("/delete/<post_id>", methods=["POST"])
def delete_post(post_id: str):
    """删除指定帖子；用 POST 避免链接预取或误触删除。

    Args:
        post_id: 要删除的帖子唯一标识。
    """
    return delete_post_handler(post_id)
