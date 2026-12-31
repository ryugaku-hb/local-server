"""文件重命名与文本预览测试：改名规则、重名保护、txt/md 内联输出。"""

from pathlib import Path

from app.file.file_operations import MAX_TEXT_PREVIEW_BYTES, rename_file
from app.file.utils import preview_kind, preview_mimetype


def _flash_messages(client) -> list[str]:
    """取出当前会话里的 flash 文案。"""
    with client.session_transaction() as session:
        return [message for _, message in session.get("_flashes", [])]


def test_rename_file_moves_on_disk(upload_dir):
    """改名的结果对象与磁盘状态一致。"""
    (upload_dir / "old.txt").write_text("hi", encoding="utf-8")

    result = rename_file("old.txt", "new.txt")

    assert result.success and result.new_name == "new.txt"
    assert not (upload_dir / "old.txt").exists()
    assert (upload_dir / "new.txt").read_text(encoding="utf-8") == "hi"


def test_rename_refuses_existing_target(upload_dir):
    """目标名已存在时不覆盖，两个文件都保持原样。"""
    (upload_dir / "a.txt").write_text("a", encoding="utf-8")
    (upload_dir / "b.txt").write_text("b", encoding="utf-8")

    result = rename_file("a.txt", "b.txt")

    assert not result.success
    assert "同名文件已存在" in result.error
    assert (upload_dir / "a.txt").read_text(encoding="utf-8") == "a"
    assert (upload_dir / "b.txt").read_text(encoding="utf-8") == "b"


def test_rename_refuses_disallowed_extension(upload_dir):
    """改成白名单外的扩展名会被拒，避免产生无法下载的文件。"""
    (upload_dir / "note.txt").write_text("x", encoding="utf-8")

    result = rename_file("note.txt", "note.exe")

    assert not result.success
    assert "扩展名" in result.error
    assert (upload_dir / "note.txt").exists()


def test_rename_refuses_path_escape(upload_dir):
    """带路径分隔符的新名字不能把文件搬出上传目录。"""
    (upload_dir / "note.txt").write_text("x", encoding="utf-8")

    result = rename_file("note.txt", "../escape.txt")

    assert not result.success
    assert (upload_dir / "note.txt").exists()


def test_rename_missing_file(upload_dir):
    """原文件不存在时按业务失败返回。"""
    result = rename_file("ghost.txt", "ghost2.txt")

    assert not result.success
    assert "不存在" in result.error


def test_rename_view_redirects_and_flashes(client, app):
    """页面上改名成功后回到列表，并给出一条成功提示。"""
    upload_root = Path(app.config["UPLOAD_FOLDER"])
    (upload_root / "before.txt").write_text("x", encoding="utf-8")

    response = client.post(
        "/file/rename/before.txt",
        data={"new_name": "after.txt", "next": "/file/"},
    )

    assert response.status_code == 302
    assert (upload_root / "after.txt").exists()
    assert any("重命名为 after.txt" in message for message in _flash_messages(client))


def test_rename_view_rejects_empty_name(client, app):
    """新名字为空时给出提示，不改动任何文件。"""
    upload_root = Path(app.config["UPLOAD_FOLDER"])
    (upload_root / "keep.txt").write_text("x", encoding="utf-8")

    client.post("/file/rename/keep.txt", data={"new_name": "   "})

    assert (upload_root / "keep.txt").exists()
    assert any("不能为空" in message for message in _flash_messages(client))


def test_text_files_are_previewable(client, app):
    """文本类文件归到 text 预览类型，按 text/plain 内联输出。"""
    upload_root = Path(app.config["UPLOAD_FOLDER"])
    (upload_root / "notes.md").write_text("# 标题", encoding="utf-8")

    assert preview_kind("notes.md") == "text"
    assert preview_mimetype("notes.md").startswith("text/plain")

    response = client.get("/file/view/notes.md")

    assert response.status_code == 200
    assert response.headers["Content-Type"].startswith("text/plain")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert "# 标题" in response.get_data(as_text=True)


def test_oversized_text_preview_is_rejected(client, app):
    """超过体积上限的文本不做内联预览，提示下载后查看。"""
    upload_root = Path(app.config["UPLOAD_FOLDER"])
    (upload_root / "big.txt").write_bytes(b"a" * (MAX_TEXT_PREVIEW_BYTES + 1))

    response = client.get("/file/view/big.txt")

    assert response.status_code == 415
