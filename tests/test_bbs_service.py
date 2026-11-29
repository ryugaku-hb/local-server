"""BBS 业务层的测试：字段校验、默认署名、落库。"""

import json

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
    repo = PostRepository(str(tmp_path / "posts.json"))

    post = create_post(repo, "标题", "内容", "", "127.0.0.1")

    assert post.author == DEFAULT_AUTHOR
    saved = json.loads((tmp_path / "posts.json").read_text(encoding="utf-8"))
    assert saved[0]["author"] == DEFAULT_AUTHOR


def test_blank_content_raises(tmp_path):
    """内容为空时抛 ValueError，交给 handler 转成提示。"""
    repo = PostRepository(str(tmp_path / "posts.json"))

    with pytest.raises(ValueError, match="标题和内容不能为空"):
        create_post(repo, "标题", "", "作者", "127.0.0.1")


def test_write_leaves_no_temporary_file(tmp_path):
    """写入走「临时文件 + os.replace」，结束后不留 .tmp 残留。"""
    repo = PostRepository(str(tmp_path / "posts.json"))
    create_post(repo, "标题", "内容", "作者", "127.0.0.1")

    assert not list(tmp_path.glob("*.tmp"))
