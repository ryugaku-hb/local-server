"""识别本机的局域网地址，供页面提示「其它设备用这个地址访问」。

只有服务监听在 0.0.0.0 / :: 或某个具体网卡地址时才认为局域网可达；
监听 127.0.0.1 时局域网访问不到，直接返回 None，页面不显示提示。
"""

import socket

LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1", "0:0:0:0:0:0:0:1"}
ANY_HOSTS = {"0.0.0.0", "::"}


def default_route_ip() -> str | None:
    """取本机默认路由所用的 IP。

    对一个外部地址做 UDP connect：不会真的发包，只是让内核选好出口网卡，
    因此离线环境下也能拿到局域网 IP；没有默认路由时返回 None。
    """
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("8.8.8.8", 80))
        return str(sock.getsockname()[0])
    except OSError:
        return None
    finally:
        sock.close()


def lan_base_url(host: str, port: int) -> str | None:
    """拼出局域网访问地址；不可达时返回 None。

    Args:
        host: 服务监听地址（配置里的 FLASK_HOST）。
        port: 服务端口。

    Returns:
        str | None: 例如 "http://192.168.1.23:5001"。
    """
    host = (host or "").strip()
    if host in LOOPBACK_HOSTS:
        return None

    if host in ANY_HOSTS:
        ip = default_route_ip()
    else:
        ip = host

    if not ip or ip in LOOPBACK_HOSTS:
        return None
    return f"http://{ip}:{port}"
