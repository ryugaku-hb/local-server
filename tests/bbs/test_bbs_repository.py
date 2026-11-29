"""帖子持久化层的测试：ID 生成与迁移、按 ID 删除、损坏数据备份。"""

import json

import pytest

from app.bbs.models import Post
from app.bbs.repository import PostRepository
from app.bbs.service import create_post


def _legacy_row(**overrides):
    """构造一条旧版（没有 id 字段）的帖子数据。"""
    row = {
        "title": "标题",
        "content": "内容",
        "ip": "127.0.0.1",
        "author": "匿名用户",
        "timestamp": "2026-01-01 00:00:00",
    }
    row.update(overrides)
    return row


def test_new_post_persists_id(tmp_path):
    """新建帖子会生成 ID 并写入文件。"""
    data_file = tmp_path / "posts.json"
    model = PostRepository(str(data_file))

    post = create_post(model, "t", "c", "a", "127.0.0.1")

    assert len(post.id) == 32
    saved = json.loads(data_file.read_text(encoding="utf-8"))
    assert saved[0]["id"] == post.id


def test_legacy_rows_get_ids_and_stay_stable(tmp_path):
    """旧数据缺 ID 时补发并回写，重新加载后 ID 不变。"""
    data_file = tmp_path / "posts.json"
    data_file.write_text(
        json.dumps([_legacy_row()], ensure_ascii=False), encoding="utf-8"
    )

    first_load = PostRepository(str(data_file))
    first_id = first_load.get_all_posts()[0].id
    assert first_id

    second_load = PostRepository(str(data_file))
    assert second_load.get_all_posts()[0].id == first_id


def test_delete_by_id_removes_the_right_one(tmp_path):
    """按 ID 删除只移除目标帖，与顺序无关。"""
    data_file = tmp_path / "posts.json"
    model = PostRepository(str(data_file))

    first = create_post(model, "第一", "c1", "a", "ip")
    second = create_post(model, "第二", "c2", "a", "ip")
    create_post(model, "第三", "c3", "a", "ip")

    model.delete_post(second.id)

    remaining = [p.title for p in model.get_all_posts()]
    assert remaining == ["第三", "第一"]
    assert first.id in {p.id for p in model.get_all_posts()}


def test_delete_missing_id_raises(tmp_path):
    """删除不存在的 ID 抛出 ValueError，供 handler 捕获。"""
    model = PostRepository(str(tmp_path / "posts.json"))
    with pytest.raises(ValueError):
        model.delete_post("f" * 32)


def test_corrupt_file_is_backed_up_not_overwritten(tmp_path):
    """数据文件损坏时先备份，原有内容不能丢。"""
    data_file = tmp_path / "posts.json"
    broken = '{"title": "缺右括号"'
    data_file.write_text(broken, encoding="utf-8")

    model = PostRepository(str(data_file))

    assert model.get_all_posts() == []
    backups = list(tmp_path.glob("posts.json.corrupt-*"))
    assert len(backups) == 1
    assert backups[0].read_text(encoding="utf-8") == broken


def test_from_dict_keeps_optional_fields():
    """from_dict 对 timestamp / id 缺失是容忍的。"""
    post = Post.from_dict({"title": "t", "content": "c", "ip": "i", "author": "a"})
    assert post.id
    assert post.timestamp
