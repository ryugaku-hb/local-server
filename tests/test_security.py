"""请求级安全防护的测试：CSRF 来源校验、可信 Host 与 Basic 认证。"""

import base64

import pytest

from app.config import Config
from app.security import build_trusted_hosts


@pytest.fixture
def secured_client(tmp_path, monkeypatch):
    """构造启用了 Basic 认证的测试客户端。"""
    upload_path = tmp_path / "uploads"
    upload_path.mkdir()
    monkeypatch.setattr(Config, "UPLOAD_FOLDER", str(upload_path))
    monkeypatch.setattr(Config, "BBS_DB_FILE", str(tmp_path / "posts.db"))
    monkeypatch.setattr(Config, "LOG_FILE", str(tmp_path / "app.log"))
    monkeypatch.setattr(Config, "AUTH", "admin:secret")
    monkeypatch.setattr(Config, "TRUSTED_HOSTS", "")

    from app import create_app

    return create_app(Config).test_client()


def _auth_header(username: str, password: str) -> dict[str, str]:
    """拼出 Basic 认证请求头。"""
    token = base64.b64encode(f"{username}:{password}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


def test_safe_method_with_foreign_origin_is_allowed(client):
    """GET 不改状态，跨站来源也放行，否则无法从其它页面跳进来。"""
    response = client.get("/file/", headers={"Origin": "http://evil.example"})

    assert response.status_code == 200


def test_post_with_foreign_origin_is_rejected(client):
    """跨站表单提交（Origin 不是本站）直接拒绝，避免被别的网页删文件。"""
    response = client.post(
        "/bbs/new",
        data={"title": "标题", "content": "内容"},
        headers={"Origin": "http://evil.example"},
    )

    assert response.status_code == 403
    assert "来源不可信" in response.get_data(as_text=True)


def test_post_with_foreign_referer_is_rejected(client):
    """Origin 缺失时退回校验 Referer，跨站来源同样拒绝。"""
    response = client.post(
        "/bbs/new",
        data={"title": "标题", "content": "内容"},
        headers={"Referer": "http://evil.example/page"},
    )

    assert response.status_code == 403


def test_post_with_same_origin_passes(client):
    """同源提交照常处理。"""
    response = client.post(
        "/bbs/new",
        data={"title": "标题", "content": "内容"},
        headers={"Origin": "http://localhost"},
    )

    assert response.status_code == 302


def test_post_without_origin_or_referer_passes(client):
    """Curl / 脚本 / 测试客户端不带来源头，按放行处理。"""
    response = client.post("/bbs/new", data={"title": "标题", "content": "内容"})

    assert response.status_code == 302


def test_untrusted_host_is_rejected(client):
    """Host 头不在白名单时拒绝，挡住 DNS rebinding。"""
    response = client.get("/file/", headers={"Host": "evil.example"})

    assert response.status_code == 400


def test_trusted_hosts_follow_listen_address():
    """监听具体地址时把它加进白名单，回环始终放行。"""
    hosts = build_trusted_hosts("192.168.1.23", "")

    assert "localhost" in hosts
    assert "192.168.1.23" in hosts


def test_trusted_hosts_env_overrides_auto_list():
    """显式设置 FLASK_TRUSTED_HOSTS 时不再自动推导。"""
    assert build_trusted_hosts("0.0.0.0", "files.lan, 10.0.0.5") == [
        "files.lan",
        "10.0.0.5",
    ]


def test_requires_auth_when_configured(secured_client):
    """启用认证后，未带凭据的请求回 401 并提示 Basic 认证。"""
    response = secured_client.get("/file/")

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"].startswith("Basic")


def test_accepts_correct_credentials(secured_client):
    """凭据正确时正常返回页面。"""
    response = secured_client.get("/file/", headers=_auth_header("admin", "secret"))

    assert response.status_code == 200


def test_rejects_wrong_password(secured_client):
    """密码错误仍然 401。"""
    response = secured_client.get("/file/", headers=_auth_header("admin", "wrong"))

    assert response.status_code == 401
