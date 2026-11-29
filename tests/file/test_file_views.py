"""文件视图层测试：上传汇总、同名自动改名、非法文件名被拒、页面可渲染。"""

import io
from pathlib import Path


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

    # 带分隔符的名字进不了保存流程，归到「保存失败」而不是成功
    assert any("保存失败" in m for m in messages)




def test_file_page_renders(client):
    """文件首页能正常渲染（保证工厂装配没坏）。"""
    assert client.get("/file/").status_code == 200


def test_file_page_lists_allowed_formats(client, app):
    """允许的格式要出现在页面上（提示文案与 accept 初筛都由它生成）。"""
    html = client.get("/file/").get_data(as_text=True)
    extensions = sorted(app.config["ALLOWED_EXTENSIONS"])

    # 卡片右上角给出格式数量，避免用户翻文档才知道能传什么
    assert f"支持 {len(extensions)} 种格式" in html
    # 每个扩展名都要渲染成胶囊，且出现在 input 的 accept 里
    for ext in extensions:
        assert f'<span class="format-chip">{ext}</span>' in html
        assert f".{ext}" in html


def test_same_name_upload_gets_numbered_copy(client, app):
    """同名文件不覆盖，第二次落盘为 name(1).ext，并在提示里说明已改名。"""
    upload_root = Path(app.config["UPLOAD_FOLDER"])

    for payload in (b"v1", b"v2"):
        client.post(
            "/file/upload",
            data={"files": [(io.BytesIO(payload), "note.txt")]},
            content_type="multipart/form-data",
        )

    assert sorted(f.name for f in upload_root.iterdir()) == ["note(1).txt", "note.txt"]
    assert (upload_root / "note(1).txt").read_bytes() == b"v2"

    with client.session_transaction() as session:
        messages = [m for _, m in session.get("_flashes", [])]

    assert any("自动改名" in m for m in messages)


def test_listing_ignores_subdirectories(client, app):
    """上传目录里的子目录不该出现在下载列表里。"""
    upload_root = Path(app.config["UPLOAD_FOLDER"])
    (upload_root / "bucket").mkdir()
    (upload_root / "real.txt").write_text("x", encoding="utf-8")

    html = client.get("/file/").get_data(as_text=True)

    assert "real.txt" in html
    assert "bucket" not in html
