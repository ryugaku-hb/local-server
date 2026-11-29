"""测试公共夹具。

所有测试都把上传目录、帖子数据与日志文件指向 tmp_path，避免碰到 cache/ 里的真实数据。
"""

import pytest

from app.config import Config


@pytest.fixture
def upload_dir(tmp_path, monkeypatch):
    """把上传目录指向临时目录，返回该目录路径。"""
    path = tmp_path / "uploads"
    path.mkdir()
    monkeypatch.setattr(Config, "UPLOAD_FOLDER", str(path))
    return path


@pytest.fixture
def app(tmp_path, monkeypatch):
    """构造使用临时上传目录、临时帖子文件与临时日志的 Flask 应用。"""
    upload_path = tmp_path / "uploads"
    upload_path.mkdir()
    data_file = tmp_path / "posts.json"

    monkeypatch.setattr(Config, "UPLOAD_FOLDER", str(upload_path))
    monkeypatch.setattr(Config, "BBS_DATA_FILE", str(data_file))
    monkeypatch.setattr(Config, "LOG_FILE", str(tmp_path / "app.log"))

    from app import create_app

    app = create_app(Config)
    app.config["BBS_DATA_FILE"] = str(data_file)
    return app


@pytest.fixture
def client(app):
    """Flask 测试客户端。"""
    return app.test_client()
