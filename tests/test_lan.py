"""局域网地址识别：回环不提示、0.0.0.0 取默认路由 IP、指定网卡直接拼。"""

from app.lan import lan_base_url


def test_loopback_is_not_shared():
    """只监听回环时局域网访问不到，不应给出地址。"""
    assert lan_base_url("127.0.0.1", 5001) is None
    assert lan_base_url("localhost", 5001) is None


def test_all_interfaces_uses_default_route_ip(monkeypatch):
    """监听 0.0.0.0 时用本机默认路由的网卡 IP 拼地址。"""
    monkeypatch.setattr("app.lan.default_route_ip", lambda: "192.168.1.23")

    assert lan_base_url("0.0.0.0", 5001) == "http://192.168.1.23:5001"


def test_all_interfaces_without_route(monkeypatch):
    """没有默认路由（比如断网）时宁可什么都不显示。"""
    monkeypatch.setattr("app.lan.default_route_ip", lambda: None)

    assert lan_base_url("0.0.0.0", 5001) is None


def test_explicit_lan_host_is_used_as_is():
    """配置成具体网卡地址时直接用它。"""
    assert lan_base_url("10.0.0.8", 8080) == "http://10.0.0.8:8080"
