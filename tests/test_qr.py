"""局域网二维码：只在可局域网访问时生成，输出是可直接给 img 用的 SVG。"""

from app.qr import build_qr_svg


def test_build_qr_svg_has_white_background():
    """SVG 要有白底，扫码器在深色/透明容器里也能识别。"""
    svg = build_qr_svg("http://192.168.1.23:5001")

    assert svg.startswith("<svg")
    assert 'fill="#fff"' in svg
    assert "<path" in svg


def test_qr_route_is_404_on_loopback(client):
    """只监听 127.0.0.1 时没有局域网地址，二维码路由应回 404。"""
    assert client.get("/qr/lan.svg").status_code == 404


def test_qr_route_serves_svg_for_lan(client, app, monkeypatch):
    """监听 0.0.0.0 时用默认路由 IP 生成 SVG，并带上防嗅探头。"""
    app.config["HOST"] = "0.0.0.0"
    app.config["PORT"] = 5001
    monkeypatch.setattr("app.lan.default_route_ip", lambda: "192.168.1.23")

    response = client.get("/qr/lan.svg")

    assert response.status_code == 200
    assert response.mimetype == "image/svg+xml"
    assert response.data.startswith(b"<svg")
    assert response.headers["X-Content-Type-Options"] == "nosniff"


def test_lan_bar_includes_qr_entry(client, app, monkeypatch):
    """局域网可达时，地址条旁边要有二维码按钮和对应浮层。"""
    app.config["HOST"] = "0.0.0.0"
    app.config["PORT"] = 5001
    monkeypatch.setattr("app.lan.default_route_ip", lambda: "192.168.1.23")

    html = client.get("/file/").get_data(as_text=True)

    assert 'id="lan-qr-open"' in html
    assert 'id="lan-qr-dialog"' in html
    assert "/qr/lan.svg" in html


def test_lan_bar_hides_qr_on_loopback(client):
    """只监听本机时不显示二维码入口，避免给一个连不上的地址。"""
    html = client.get("/file/").get_data(as_text=True)

    assert 'id="lan-qr-open"' not in html
