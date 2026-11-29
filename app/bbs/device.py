"""从 User-Agent 里认出「什么设备、什么浏览器」，用于帖子旁的来源标注。

只取大类，不记版本号：版本更新频繁，展示出来既长又没意义；
目的只是让人一眼看出这条帖子是从手机还是电脑发出的。
"""

# 关键字 → 展示名。顺序重要：先匹配到的赢，
# 因为 Chrome 的 UA 里也含 "safari"，Edge 的 UA 里也含 "chrome"。
_DEVICES = (
    ("ipad", "iPad"),
    ("iphone", "iPhone"),
    ("ipod", "iPod"),
    ("android", "Android"),
    ("cros", "ChromeOS"),
    ("windows", "Windows"),
    ("macintosh", "macOS"),
    ("mac os", "macOS"),
    ("linux", "Linux"),
)

_BROWSERS = (
    ("edg/", "Edge"),
    ("opr/", "Opera"),
    ("opera", "Opera"),
    ("firefox", "Firefox"),
    ("chrome", "Chrome"),
    ("safari", "Safari"),
)

UNKNOWN_DEVICE = "未知设备"


def describe_device(user_agent: str | None) -> str:
    """把 User-Agent 压成「设备 · 浏览器」这样的短标签。

    Args:
        user_agent: 请求头里的 User-Agent，可能为空。

    Returns:
        str: 例如 "macOS · Chrome"、"iPhone · Safari"；认不出来时返回 "未知设备"。
    """
    ua = (user_agent or "").strip().lower()
    if not ua:
        return UNKNOWN_DEVICE

    device = next((name for key, name in _DEVICES if key in ua), "")
    browser = next((name for key, name in _BROWSERS if key in ua), "")

    if device and browser:
        return f"{device} · {browser}"
    if device:
        return device
    if browser:
        return browser
    # curl / wget / python-requests 这类客户端没有可读的设备特征
    return UNKNOWN_DEVICE
