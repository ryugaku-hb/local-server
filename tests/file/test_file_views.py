"""文件视图层测试：上传汇总、同名自动改名、非法文件名被拒、页面可渲染。"""

import io
import os
import time
import zipfile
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
    (Path(app.config["UPLOAD_FOLDER"]) / "archive.zip").write_bytes(b"PK\x03\x04")

    assert client.get("/file/view/archive.zip").status_code == 415


def test_preview_missing_file_returns_404(client):
    """预览不存在的文件回 404，而不是 500 或空响应。"""
    assert client.get("/file/view/nope.jpg").status_code == 404


def test_file_list_marks_previewable_rows(client, app):
    """可预览文件把原图标做成按钮；压缩包等不可预览的类型仍是普通图标。"""
    upload_root = Path(app.config["UPLOAD_FOLDER"])
    (upload_root / "photo.png").write_bytes(b"fake-png")
    (upload_root / "note.txt").write_text("x", encoding="utf-8")
    (upload_root / "bundle.zip").write_bytes(b"PK\x03\x04")

    html = client.get("/file/").get_data(as_text=True)

    assert 'class="file-preview-trigger"' in html
    assert 'data-preview-name="photo.png"' in html
    assert 'aria-label="预览 photo.png"' in html
    assert 'data-preview-kind="image"' in html
    # 文本现在也能内联预览，但走的是纯文本通道
    assert 'data-preview-name="note.txt"' in html
    assert 'data-preview-kind="text"' in html
    assert 'data-preview-name="bundle.zip"' not in html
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


def test_file_search_filters_list_and_keeps_keyword(client, app):
    """搜索只展示匹配文件，并给出找到数量；关键词回填到输入框。"""
    upload_root = Path(app.config["UPLOAD_FOLDER"])
    (upload_root / "alpha.txt").write_text("a", encoding="utf-8")
    (upload_root / "beta.pdf").write_bytes(b"b")

    html = client.get("/file/?q=ALPHA").get_data(as_text=True)

    assert "alpha.txt" in html
    assert "beta.pdf" not in html
    assert "找到 1 个" in html
    assert 'value="ALPHA"' in html
    assert "没有找到匹配的文件" not in html


def test_file_type_filter_and_empty_state(client, app):
    """类型筛选只保留对应大类；没有匹配时给出区别于「还没有文件」的空态。"""
    upload_root = Path(app.config["UPLOAD_FOLDER"])
    (upload_root / "photo.PNG").write_bytes(b"p")
    (upload_root / "report.pdf").write_bytes(b"r")

    html = client.get("/file/?type=image").get_data(as_text=True)
    assert "photo.PNG" in html
    assert "report.pdf" not in html

    empty = client.get("/file/?type=image&q=missing").get_data(as_text=True)
    assert "没有找到匹配的文件" in empty


def test_file_pagination_keeps_query_state_in_links(client, app):
    """分页链接保留关键词、类型与排序；越界页码夹到最后一页。"""
    upload_root = Path(app.config["UPLOAD_FOLDER"])
    for index in range(21):
        (upload_root / f"{index:02}.txt").write_text("x", encoding="utf-8")

    html = client.get("/file/?page=2&sort=name&type=doc&q=txt").get_data(as_text=True)

    assert "第 2 / 2 页" in html
    assert "20.txt" in html
    assert "page=1" in html
    assert "sort=name" in html
    assert "type=doc" in html


def test_batch_download_returns_zip_with_selected_files(client, app):
    """勾选多个文件打包下载，ZIP 里文件名与内容都完整。"""
    upload_root = Path(app.config["UPLOAD_FOLDER"])
    (upload_root / "a.txt").write_text("alpha", encoding="utf-8")
    (upload_root / "b.md").write_text("beta", encoding="utf-8")

    response = client.get("/file/batch/download?files=a.txt&files=b.md")

    assert response.status_code == 200
    assert response.mimetype == "application/zip"
    assert "attachment" in response.headers["Content-Disposition"]
    with zipfile.ZipFile(io.BytesIO(response.data)) as archive:
        assert sorted(archive.namelist()) == ["a.txt", "b.md"]
        assert archive.read("a.txt") == b"alpha"
        assert archive.read("b.md") == b"beta"


def test_batch_download_rejects_missing_file(client, app):
    """有文件不存在时整体拒绝，不下载少了文件的残缺压缩包。"""
    upload_root = Path(app.config["UPLOAD_FOLDER"])
    (upload_root / "a.txt").write_text("alpha", encoding="utf-8")

    response = client.get("/file/batch/download?files=a.txt&files=missing.txt")

    assert response.status_code == 302
    assert response.headers["Location"].startswith("/file/")


def test_batch_delete_returns_fragment_and_message(client, app):
    """批量删除成功只回文件区片段，前端就地替换。"""
    upload_root = Path(app.config["UPLOAD_FOLDER"])
    (upload_root / "a.txt").write_text("alpha", encoding="utf-8")
    (upload_root / "b.txt").write_text("beta", encoding="utf-8")

    response = client.post(
        "/file/batch/delete",
        data={"files": ["a.txt", "b.txt"], "next": "/file/?q=txt"},
        headers=FRAGMENT_HEADERS,
    )

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["category"] == "success"
    assert "已删除 2 个" in payload["message"]
    assert 'id="file-area"' in payload["files_html"]
    assert "a.txt" not in payload["files_html"]
    assert "b.txt" not in payload["files_html"]
    assert not (upload_root / "a.txt").exists()
    assert not (upload_root / "b.txt").exists()


def test_batch_delete_without_selection_returns_json_error(client):
    """批量删除没有勾选时回 400 JSON，而不是静默成功。"""
    response = client.post(
        "/file/batch/delete", data={}, headers=FRAGMENT_HEADERS
    )

    assert response.status_code == 400
    assert "没有选中文件" in response.get_json()["error"]


def test_delete_ignores_external_next_and_stays_in_file_module(client, app):
    """表单里的 next 只允许回到文件页，不能被拿来做站外跳转。"""
    upload_root = Path(app.config["UPLOAD_FOLDER"])
    (upload_root / "gone.txt").write_text("x", encoding="utf-8")

    response = client.post(
        "/file/delete/gone.txt",
        data={"next": "https://evil.example/"},
    )

    assert response.status_code == 302
    assert response.headers["Location"].startswith("/file/")


def test_upload_preserves_filter_after_native_submit(client, app):
    """普通上传提交后回到带筛选参数的列表，而不是未筛选首页。"""
    response = client.post(
        "/file/upload",
        data={
            "files": (io.BytesIO(b"x"), "kept.txt"),
            "next": "/file/?q=kept&type=doc",
        },
        content_type="multipart/form-data",
    )

    assert response.status_code == 302
    assert response.headers["Location"] == "/file/?q=kept&type=doc"


def test_file_search_toolbar_groups_filters_and_uses_icon_actions(client):
    """筛选栏的 C 版结构：类型/排序共用分组，筛选和清除用带标签的图标。"""
    html = client.get("/file/?type=doc").get_data(as_text=True)

    assert 'class="file-filter-group"' in html
    assert 'aria-label="文件类型"' in html
    assert 'aria-label="排序方式"' in html
    assert 'aria-label="筛选"' in html
    assert 'aria-label="清除筛选"' in html


def test_file_search_toolbar_always_shows_clear_action(client, app):
    """默认无筛选时也保留清除按钮，用户不必先筛选才能看到它。"""
    (Path(app.config["UPLOAD_FOLDER"]) / "kept.txt").write_text("x", encoding="utf-8")

    html = client.get("/file/").get_data(as_text=True)

    assert 'aria-label="清除筛选"' in html
