"""错误页与日志落盘的测试。

覆盖三件事：
- 不存在的地址返回真实 404，而不是伪装成 302 跳转；
- 请求体超限返回中文 413 页面，而不是 Werkzeug 的英文裸页；
- 关键事件确实写进了日志文件。
"""

import io
import logging

import pytest

from app.config import Config


def test_unknown_path_returns_404(client):
    """写错的地址应给出 404，且页面带返回入口。"""
    response = client.get("/not-a-real-page")

    assert response.status_code == 404
    body = response.get_data(as_text=True)
    assert "页面不存在" in body
    assert "回到文件管理" in body


def test_unknown_upload_path_is_not_masked_as_redirect(client):
    """多发一个斜杠的接口地址不再被 302 掩盖。"""
    response = client.post("/file/upload/")

    assert response.status_code == 404


@pytest.fixture
def small_limit_app(app):
    """把单次请求上限压到 1 KB，方便触发 413。"""
    app.config["MAX_CONTENT_LENGTH"] = 1024
    return app


def test_oversized_upload_returns_chinese_413(small_limit_app):
    """超出上限时返回中文提示，并说明具体上限。"""
    client = small_limit_app.test_client()

    response = client.post(
        "/file/upload",
        data={"files": (io.BytesIO(b"x" * 5000), "big.txt")},
        content_type="multipart/form-data",
    )

    assert response.status_code == 413
    body = response.get_data(as_text=True)
    assert "上传内容过大" in body
    assert "KB" in body  # 上限以人类可读容量呈现


def test_413_is_written_to_log_file(small_limit_app):
    """超限事件应落到日志文件，便于事后排查。"""
    client = small_limit_app.test_client()

    client.post(
        "/file/upload",
        data={"files": (io.BytesIO(b"x" * 5000), "big.txt")},
        content_type="multipart/form-data",
    )

    content = open(Config.LOG_FILE, encoding="utf-8").read()
    assert "413" in content


def test_log_file_has_timestamp_and_level(app):
    """日志行应带时间戳与级别，而不是裸消息。"""
    logging.getLogger("test.logger").warning("探针消息")

    content = open(Config.LOG_FILE, encoding="utf-8").read()
    line = next(line for line in content.splitlines() if "探针消息" in line)
    assert "WARNING" in line
    assert line[:4].isdigit()  # 形如 2026-11-29 22:20:00
