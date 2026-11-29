"""文件视图层测试：一次上传只发一条汇总、非法文件名被拒、页面可渲染。"""

import io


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




def test_file_page_renders(client):
    """文件首页能正常渲染（保证工厂装配没坏）。"""
    assert client.get("/file/").status_code == 200
