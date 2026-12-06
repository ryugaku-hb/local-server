"""BBS 业务规则：字段校验与发帖流程。

限制值集中放在这里，页面模板或前端要同步时只改一处；
仓库（repository.py）只负责存取，不判断内容合法与否。
"""

from .models import Post
from .repository import PostRepository

# 发帖字段长度上限（按 Python len 计字符数，不是字节数）
MAX_TITLE_CHARS = 200
MAX_CONTENT_CHARS = 5000
MAX_AUTHOR_CHARS = 50

# 未填写作者时的默认署名
DEFAULT_AUTHOR = "匿名用户"


def validate_post_input(title: str, content: str, author: str) -> str | None:
    """校验发帖字段。

    Args:
        title: 标题（已 strip）。
        content: 正文（已 strip）。
        author: 作者（已 strip，可为空）。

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


def create_post(
    repo: PostRepository,
    title: str,
    content: str,
    author: str,
    ip: str,
    device: str = "",
) -> Post:
    """校验通过后构造帖子并写入仓库。

    Args:
        repo: 帖子仓库。
        title: 标题（已 strip）。
        content: 正文（已 strip）。
        author: 作者（空字符串会被替换为默认署名）。
        ip: 发布者 IP。
        device: 发帖时访问页面的设备描述，例如 "macOS · Chrome"。

    Returns:
        Post: 新建的帖子。

    Raises:
        ValueError: 标题或内容为空。
    """
    if not title or not content:
        raise ValueError("标题和内容不能为空")

    post = Post(
        title=title,
        content=content,
        ip=ip,
        author=author or DEFAULT_AUTHOR,
        device=device,
    )
    return repo.add_post(post)
