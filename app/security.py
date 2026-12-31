"""请求级安全防护：CSRF 来源校验、可信 Host 与可选 Basic 认证。

本地服务的攻击面主要来自浏览器：服务跑在 127.0.0.1 或局域网时，用户访问的
任意网页都能向本服务提交表单（跨站表单提交不受同源策略限制）。这里做三件事：

- ``TRUSTED_HOSTS``：拒绝 Host 头不在白名单的请求，挡 DNS rebinding；
- ``check_csrf_origin()``：改写类请求的 Origin / Referer 必须是本站；
- ``check_basic_auth()``：设置了 ``FLASK_AUTH`` 时要求 HTTP Basic 认证。

三者都在 ``before_request`` 里执行，对全部蓝图（含静态文件）生效。
"""

import base64
import hmac
import logging
from urllib.parse import urlsplit

from flask import Flask, Response, current_app, render_template, request

from .lan import default_route_ip

logger = logging.getLogger(__name__)

# 不修改服务端状态的方法，不做来源校验
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS", "TRACE"})

# 自动推导可信 Host 时始终放行的回环主机名
LOOPBACK_HOSTS = ("localhost", "127.0.0.1", "[::1]")


def _split_host(value: str) -> str:
    """从 URL 或 Host 头里取出主机名，去掉端口与用户信息。

    Args:
        value: 形如 ``http://192.168.1.2:5001`` 或 ``localhost:5001``。

    Returns:
        str: 小写主机名；解析不出时返回空串。
    """
    text = (value or "").strip()
    if not text:
        return ""
    parsed = urlsplit(text if "//" in text else f"//{text}")
    return (parsed.hostname or "").lower()


def build_trusted_hosts(host: str, extra: str = "") -> list[str]:
    """推导允许的 Host 头列表。

    始终包含回环主机名；监听 0.0.0.0 / :: 时把默认路由的局域网 IP 也加进来，
    监听具体地址时把该地址加进来。``extra`` 非空时直接以它为准。

    Args:
        host: 配置里的监听地址（FLASK_HOST）。
        extra: 逗号分隔的额外主机名，来自 FLASK_TRUSTED_HOSTS。

    Returns:
        list[str]: 交给 Flask ``TRUSTED_HOSTS`` 的主机名列表。
    """
    custom = [item.strip().lower() for item in (extra or "").split(",") if item.strip()]
    if custom:
        return custom

    hosts = list(LOOPBACK_HOSTS)
    host = (host or "").strip().lower()
    if host in {"0.0.0.0", "::"}:
        ip = default_route_ip()
        if ip:
            hosts.append(ip)
    elif host:
        name = _split_host(host)
        if name:
            hosts.append(name)
    return hosts


def _current_host() -> str:
    """当前请求的 Host 主机名（小写，不含端口）。

    Returns:
        str: 例如 ``127.0.0.1`` 或 ``[::1]``。
    """
    return _split_host(request.host)


def _origin_is_same_site() -> bool:
    """改写类请求的 Origin / Referer 是否指向本站。

    Origin 优先；缺失时退回 Referer。两者都没有时放行——浏览器发起跨站表单
    提交一定会带 Origin，缺头只可能是 curl、脚本或测试客户端。

    Returns:
        bool: 来源可信时返回 True。
    """
    for header in ("Origin", "Referer"):
        value = request.headers.get(header)
        if value:
            return _split_host(value) == _current_host()
    return True


def check_csrf_origin() -> Response | None:
    """改写类请求的来源校验；不通过时返回 403 错误页。

    Returns:
        Response | None: 来源可疑时返回 403 响应，正常请求返回 None。
    """
    if request.method in SAFE_METHODS or _origin_is_same_site():
        return None

    logger.warning(
        "403 来源不可信：%s %s Origin=%s Referer=%s",
        request.method,
        request.path,
        request.headers.get("Origin"),
        request.headers.get("Referer"),
    )
    return build_error_page(
        403,
        "来源不可信",
        "这个表单不是从本站页面提交的，已拒绝执行。若从其它设备访问，请先在浏览器里打开本站页面。",
    )


def check_basic_auth() -> Response | None:
    """设置了 AUTH 时校验 HTTP Basic 认证。

    Returns:
        Response | None: 未认证时返回 401（带 WWW-Authenticate），否则返回 None。
    """
    expected = current_app.config.get("AUTH") or ""
    if not expected:
        return None

    header = request.headers.get("Authorization", "")
    scheme, _, payload = header.partition(" ")
    if scheme.lower() == "basic" and payload:
        try:
            decoded = base64.b64decode(payload, validate=True).decode("utf-8")
        except (ValueError, UnicodeDecodeError):
            decoded = ""
        if hmac.compare_digest(decoded, expected):
            return None

    logger.warning("401 未通过认证：%s %s", request.method, request.path)
    response = build_error_page(
        401,
        "需要登录",
        "服务启用了 Basic 认证，请输入启动时配置的用户名与密码。",
    )
    response.headers["WWW-Authenticate"] = 'Basic realm="local-server", charset="UTF-8"'
    return response


def build_error_page(code: int, title: str, detail: str) -> Response:
    """渲染统一错误页，并带上真实状态码。

    Args:
        code: HTTP 状态码。
        title: 错误页标题。
        detail: 给用户看的说明。

    Returns:
        Response: 渲染好的错误页，状态码为 ``code``。
    """
    return Response(
        render_template("error.html", code=code, title=title, detail=detail),
        status=code,
        content_type="text/html; charset=utf-8",
    )


def init_security(app: Flask) -> None:
    """把安全钩子挂到应用上。

    Args:
        app: 由 ``create_app()`` 建好的应用实例。
    """
    app.config["TRUSTED_HOSTS"] = build_trusted_hosts(
        app.config.get("HOST", ""), app.config.get("TRUSTED_HOSTS", "")
    )

    @app.before_request
    def guard() -> Response | None:
        """先认证，再校验改写请求的来源，任一不通过直接返回错误响应。"""
        unauthorized = check_basic_auth()
        if unauthorized is not None:
            return unauthorized
        return check_csrf_origin()
