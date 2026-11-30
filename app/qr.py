"""局域网地址二维码：把当前可访问地址生成 SVG，手机扫码即可打开。

二维码在服务端生成，不依赖外网图床或第三方接口；即使断网，
只要手机和电脑在同一局域网，扫出来的仍然是可以访问的地址。
"""

import qrcode
from flask import Blueprint, Response, abort, current_app
from qrcode.constants import ERROR_CORRECT_M
from qrcode.image.svg import SvgPathImage

from .lan import lan_base_url

qr_bp = Blueprint("qr", __name__, url_prefix="/qr")


def build_qr_svg(data: str) -> str:
    """把任意文本编码成 SVG 二维码字符串。

    Args:
        data: 要编码的内容，这里通常是 ``http://192.168.x.x:5001``。

    Returns:
        str: 带白色底板的 SVG 文本。
    """
    qr = qrcode.QRCode(
        version=None,
        error_correction=ERROR_CORRECT_M,
        box_size=8,
        border=3,
    )
    qr.add_data(data)
    qr.make(fit=True)
    image = qr.make_image(image_factory=SvgPathImage)

    # qrcode 的 SVG 默认只有黑色模块，透明底在暗色容器里会看不清；
    # 用一层白底包住，扫码器更容易识别。
    svg = image.to_string().decode("utf-8")
    return svg.replace(
        '<path d="',
        '<rect width="100%" height="100%" fill="#fff"/><path d="',
        1,
    )


@qr_bp.route("/lan.svg", methods=["GET"])
def lan_svg():
    """当前局域网地址的二维码；只监听回环时返回 404。"""
    url = lan_base_url(current_app.config.get("HOST", ""), current_app.config["PORT"])
    if not url:
        abort(404, description="当前没有可用的局域网地址。")

    response = Response(build_qr_svg(url), mimetype="image/svg+xml")
    response.headers["Cache-Control"] = "private, max-age=60"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response
