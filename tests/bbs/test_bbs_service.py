"""BBS 业务层的测试：字段校验、默认署名、落库。"""

import pytest

from app.bbs.repository import PostRepository
from app.bbs.service import (
    DEFAULT_AUTHOR,
    MAX_CONTENT_CHARS,
    MAX_TITLE_CHARS,
    create_post,
    validate_post_input,
)


def test_valid_input_passes():
    """正常字段返回 None。"""
    assert validate_post_input("标题", "内容", "作者") is None


def test_blank_title_is_rejected():
    """标题为空直接拒绝。"""
    assert validate_post_input("", "内容", "作者") == "标题和内容不能为空"


@pytest.mark.parametrize(
    ("title", "content", "author", "expected"),
    [
        ("题" * (MAX_TITLE_CHARS + 1), "内容", "作者", f"标题长度不能超过 {MAX_TITLE_CHARS} 个字符"),
        ("标题", "文" * (MAX_CONTENT_CHARS + 1), "作者", f"内容长度不能超过 {MAX_CONTENT_CHARS} 个字符"),
        ("标题", "内容", "名" * 51, "作者名称长度不能超过 50 个字符"),
    ],
)
def test_over_limit_fields_are_rejected(title, content, author, expected):
    """三个字段各自的上限都会被拦下。"""
    assert validate_post_input(title, content, author) == expected


def test_empty_author_falls_back_to_default(tmp_path):
    """作者留空时写入默认署名，并落盘。"""
    repo = PostRepository(str(tmp_path / "posts.db"))

    post = create_post(repo, "标题", "内容", "", "127.0.0.1")

    assert post.author == DEFAULT_AUTHOR

    # 重新打开数据库，确认默认署名真的落盘了
    reloaded = PostRepository(str(tmp_path / "posts.db"))
    assert [p.author for p in reloaded.get_all_posts()] == [DEFAULT_AUTHOR]


def test_blank_content_raises(tmp_path):
    """内容为空时抛 ValueError，交给 handler 转成提示。"""
    repo = PostRepository(str(tmp_path / "posts.db"))

    with pytest.raises(ValueError, match="标题和内容不能为空"):
        create_post(repo, "标题", "", "作者", "127.0.0.1")


def test_write_leaves_no_stray_files(tmp_path):
    """写入只产生数据库文件与必要的 WAL 文件，没有临时残留。"""
    repo = PostRepository(str(tmp_path / "posts.db"))
    create_post(repo, "标题", "内容", "作者", "127.0.0.1")

    names = sorted(p.name for p in tmp_path.iterdir())
    allowed = {"posts.db", "posts.db-wal", "posts.db-shm"}
    assert set(names) <= allowed
