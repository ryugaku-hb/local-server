"""文件视图层测试：上传汇总、同名自动改名、非法文件名被拒、页面可渲染。"""

import io
import os
import time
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
    assert "2 个文件上传成功" in message and "1 个失败" in message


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


def test_delete_returns_fragment_for_inline_refresh(client, app):
    """带局部刷新头时只回文件区片段，不再整页重定向。"""
    (Path(app.config["UPLOAD_FOLDER"]) / "gone.txt").write_text("x", encoding="utf-8")

    response = client.post(
        "/file/delete/gone.txt", headers={"X-Requested-With": "fetch"}
    )

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert '<div class="file-area" id="file-area">' in html
    assert "gone.txt" not in html
    assert "<html" not in html and "<body" not in html


def test_delete_missing_file_returns_json_for_inline_refresh(client):
    """删不存在的文件回 409 + JSON，前端就地提示而不是白屏。"""
    response = client.post(
        "/file/delete/nope.txt", headers={"X-Requested-With": "fetch"}
    )

    assert response.status_code == 409
    assert response.get_json()["error"]


def test_file_list_maps_extension_to_icon(client, app):
    """按扩展名给出对应图标；大小写不敏感，未知类型回落到通用文件图标。"""
    upload_root = Path(app.config["UPLOAD_FOLDER"])
    for name in ("report.PDF", "sheet.xlsx", "clip.mp4", "notes.md", "misc.bin"):
        (upload_root / name).write_text("x", encoding="utf-8")

    html = client.get("/file/").get_data(as_text=True)

    assert 'file-icon file-icon--pdf' in html
    assert 'file-icon file-icon--sheet' in html
    assert 'file-icon file-icon--video' in html
    assert 'file-icon file-icon--md' in html
    assert 'file-icon file-icon--file' in html


def test_file_list_sorts_newest_first(client, app):
    """列表按上传时间倒序：最新写的排最前，并给出排序提示。"""
    upload_root = Path(app.config["UPLOAD_FOLDER"])
    older = upload_root / "older.txt"
    newer = upload_root / "newer.txt"
    older.write_text("a", encoding="utf-8")
    newer.write_text("b", encoding="utf-8")

    # 显式拉开修改时间，避免依赖写入顺序造成的秒级抖动
    now = time.time()
    os.utime(older, (now - 90, now - 90))
    os.utime(newer, (now, now))

    html = client.get("/file/").get_data(as_text=True)

    assert html.index("newer.txt") < html.index("older.txt")
    assert "最新上传在前" in html


FRAGMENT_HEADERS = {"X-Requested-With": "fetch"}


def test_upload_with_fetch_returns_json_and_files_fragment(client, app):
    """XHR 上传回 JSON：一条汇总文案 + 最新文件区片段，且不留下 flash。"""
    response = client.post(
        "/file/upload",
        data={"files": (io.BytesIO(b"inline"), "inline.txt")},
        content_type="multipart/form-data",
        headers=FRAGMENT_HEADERS,
    )

    assert response.status_code == 200
    payload = response.get_json()
    assert "1 个文件上传成功" in payload["message"]
    assert payload["category"] == "success"
    assert 'id="file-area"' in payload["files_html"]
    assert "inline.txt" in payload["files_html"]

    with client.session_transaction() as session:
        assert not session.get("_flashes")


def test_upload_without_files_returns_json_error_for_fetch(client):
    """局部刷新下没带文件字段，回 400 JSON 而不是重定向。"""
    response = client.post(
        "/file/upload",
        data={},
        content_type="multipart/form-data",
        headers=FRAGMENT_HEADERS,
    )

    assert response.status_code == 400
    assert "没有收到文件" in response.get_json()["error"]


def test_preview_serves_image_inline_with_nosniff(client, app):
    """图片预览走内联响应，不让浏览器把它当下载，也不让它猜别的类型执行。"""
    (Path(app.config["UPLOAD_FOLDER"]) / "photo.jpg").write_bytes(b"fake-jpeg")

    response = client.get("/file/view/photo.jpg")

    assert response.status_code == 200
    assert response.mimetype == "image/jpeg"
    assert response.headers["Content-Disposition"].startswith("inline")
    assert response.headers["X-Content-Type-Options"] == "nosniff"


def test_preview_supports_pdf_and_video_range(client, app):
    """PDF 用 application/pdf；视频支持 Range，进度条才能拖动。"""
    upload_root = Path(app.config["UPLOAD_FOLDER"])
    (upload_root / "doc.pdf").write_bytes(b"%PDF-1.4")
    (upload_root / "clip.mp4").write_bytes(b"0123456789")

    pdf = client.get("/file/view/doc.pdf")
    assert pdf.status_code == 200
    assert pdf.mimetype == "application/pdf"

    video = client.get("/file/view/clip.mp4", headers={"Range": "bytes=2-5"})
    assert video.status_code == 206
    assert video.data == b"2345"


def test_preview_rejects_unsupported_type(client, app):
    """白名单外的类型不内联渲染，返回 415，避免把任意内容塞进页面。"""
    (Path(app.config["UPLOAD_FOLDER"]) / "note.txt").write_text("x", encoding="utf-8")

    assert client.get("/file/view/note.txt").status_code == 415


def test_preview_missing_file_returns_404(client):
    assert client.get("/file/view/nope.jpg").status_code == 404


def test_file_list_marks_previewable_rows(client, app):
    """可预览文件把原图标做成按钮，文本仍是普通图标；两者都保留下载链接。"""
    upload_root = Path(app.config["UPLOAD_FOLDER"])
    (upload_root / "photo.png").write_bytes(b"fake-png")
    (upload_root / "note.txt").write_text("x", encoding="utf-8")

    html = client.get("/file/").get_data(as_text=True)

    assert 'class="file-preview-trigger"' in html
    assert 'data-preview-name="photo.png"' in html
    assert 'aria-label="预览 photo.png"' in html
    assert 'data-preview-kind="image"' in html
    assert 'data-preview-name="note.txt"' not in html
    assert '/file/download/photo.png' in html


def test_file_page_includes_preview_dialog(client):
    """整页要带上 dialog 外壳与交互脚本，否则图标按钮点开没有东西可显示。"""
    html = client.get("/file/").get_data(as_text=True)

    assert 'id="file-preview"' in html
    assert "js/file-preview.js" in html


def test_upload_panel_mentions_paste_screenshot(client):
    """上传框要提示桌面端可以粘贴截图，且交互脚本已加载。"""
    html = client.get("/file/").get_data(as_text=True)

    assert "直接粘贴截图" in html
    assert "js/upload-form.js" in html
