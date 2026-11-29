"""接口层测试：转义只发生一次、按 ID 删除、上传只发一条汇总消息。"""

import io

from app.bbs.repository import PostRepository


def test_post_markup_is_escaped_exactly_once(client, app):
    """帖子里的尖括号应被 Jinja 转义一次，而不是被转义两次。"""
    client.post("/bbs/new", data={"title": "a<b>c", "content": "x<y", "author": "t"})

    html = client.get("/bbs/").get_data(as_text=True)

    assert "a&lt;b&gt;c" in html
    assert "a&amp;lt;" not in html


def test_delete_route_uses_post_id(client, app):
    """模板里的删除链接带的是帖子 ID，删掉的是目标那条。"""
    client.post("/bbs/new", data={"title": "第一", "content": "c1", "author": "t"})
    client.post("/bbs/new", data={"title": "第二", "content": "c2", "author": "t"})

    data_file = app.config["BBS_DATA_FILE"]
    target = next(p for p in PostRepository(data_file).get_all_posts() if p.title == "第一")

    client.post(f"/bbs/delete/{target.id}")

    # 重新加载，避免读到删除前构造的实例里的旧内存副本
    remaining = [p.title for p in PostRepository(data_file).get_all_posts()]
    assert remaining == ["第二"]


def test_delete_unknown_id_redirects_without_crash(client):
    """删不存在的 ID 只给提示，不返回 500。"""
    response = client.post("/bbs/delete/" + "0" * 32)
    assert response.status_code == 302


def test_multi_file_upload_emits_single_flash(client, app):
    """一次上传多个文件只产生一条 flash，而不是每个文件一条。"""
    data = {
        "files": [
            (io.BytesIO(b"a"), "ok1.txt"),
            (io.BytesIO(b"b"), "ok2.md"),
            (io.BytesIO(b"c"), "bad.exe"),
        ]
    }

    client.post("/file/upload", data=data, content_type="multipart/form-data")

    with client.session_transaction() as session:
        flashes = session.get("_flashes", [])

    assert len(flashes) == 1
    category, message = flashes[0]
    assert category == "warning"
    assert "2 个成功" in message and "1 个失败" in message


def test_upload_rejects_name_with_separator(client):
    """带路径分隔符的上传文件名会被拒绝，不会落盘到目录外。"""
    data = {"files": [(io.BytesIO(b"x"), "../escape.txt")]}

    client.post("/file/upload", data=data, content_type="multipart/form-data")

    with client.session_transaction() as session:
        messages = [m for _, m in session.get("_flashes", [])]

    assert any("已存在" in m or "类型不允许" in m for m in messages)


def test_bbs_pages_render(client):
    """首页与文件页都能正常渲染（保证工厂装配没坏）。"""
    assert client.get("/file/").status_code == 200
    assert client.get("/bbs/").status_code == 200
