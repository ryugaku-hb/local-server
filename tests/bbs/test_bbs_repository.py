"""帖子持久化层的测试：排序、分页、按 ID 删除、旧 JSON 导入。"""

import json

import pytest

from app.bbs.models import Post
from app.bbs.repository import PostRepository
from app.bbs.service import create_post


def _legacy_row(**overrides):
    """构造一条旧版（JSON 时代）的帖子数据。"""
    row = {
        "title": "标题",
        "content": "内容",
        "ip": "127.0.0.1",
        "author": "匿名用户",
        "timestamp": "2026-01-01 00:00:00",
    }
    row.update(overrides)
    return row


def test_add_and_list_newest_first(tmp_path):
    """新帖排在前面，ID 由模型生成并持久化。"""
    repo = PostRepository(str(tmp_path / "posts.db"))

    first = create_post(repo, "第一", "c1", "a", "ip")
    second = create_post(repo, "第二", "c2", "a", "ip")

    assert len(first.id) == 32
    assert [p.title for p in repo.get_all_posts()] == ["第二", "第一"]
    assert repo.count_posts() == 2
    assert second.id in {p.id for p in repo.get_all_posts()}


def test_list_posts_supports_pagination(tmp_path):
    """limit/offset 只返回目标区间，用于列表分页。"""
    repo = PostRepository(str(tmp_path / "posts.db"))
    for index in range(5):
        create_post(repo, f"帖{index}", "内容", "a", "ip")

    page_one = repo.list_posts(limit=2)
    page_two = repo.list_posts(limit=2, offset=2)

    assert [p.title for p in page_one] == ["帖4", "帖3"]
    assert [p.title for p in page_two] == ["帖2", "帖1"]


def test_delete_by_id_removes_the_right_one(tmp_path):
    """按 ID 删除只移除目标帖，与顺序无关。"""
    repo = PostRepository(str(tmp_path / "posts.db"))

    first = create_post(repo, "第一", "c1", "a", "ip")
    second = create_post(repo, "第二", "c2", "a", "ip")
    create_post(repo, "第三", "c3", "a", "ip")

    repo.delete_post(second.id)

    remaining = [p.title for p in repo.get_all_posts()]
    assert remaining == ["第三", "第一"]
    assert first.id in {p.id for p in repo.get_all_posts()}


def test_delete_missing_id_raises(tmp_path):
    """删除不存在的 ID 抛出 ValueError，供 handler 捕获。"""
    repo = PostRepository(str(tmp_path / "posts.db"))
    with pytest.raises(ValueError):
        repo.delete_post("f" * 32)


def test_legacy_json_is_imported_and_renamed(tmp_path):
    """同目录的 posts.json 会被导入，随后改名留档，不重复导入。"""
    legacy = tmp_path / "posts.json"
    legacy.write_text(
        json.dumps(
            [_legacy_row(title="旧1"), _legacy_row(title="旧2")], ensure_ascii=False
        ),
        encoding="utf-8",
    )

    repo = PostRepository(str(tmp_path / "posts.db"))

    assert [p.title for p in repo.get_all_posts()] == ["旧2", "旧1"]
    assert not legacy.exists()
    assert list(tmp_path.glob("posts.json.migrated-*"))

    # 再建一次仓库，不会重复导入
    again = PostRepository(str(tmp_path / "posts.db"))
    assert again.count_posts() == 2


def test_legacy_rows_missing_fields_are_skipped(tmp_path):
    """旧 JSON 里字段不全的行跳过，其余照常导入。"""
    legacy = tmp_path / "posts.json"
    legacy.write_text(
        json.dumps(
            [{"title": "只有标题"}, _legacy_row(title="完整")], ensure_ascii=False
        ),
        encoding="utf-8",
    )

    repo = PostRepository(str(tmp_path / "posts.db"))

    assert [p.title for p in repo.get_all_posts()] == ["完整"]


def test_from_dict_keeps_optional_fields():
    """from_dict 对 timestamp / id 缺失是容忍的。"""
    post = Post.from_dict({"title": "t", "content": "c", "ip": "i", "author": "a"})
    assert post.id
    assert post.timestamp
