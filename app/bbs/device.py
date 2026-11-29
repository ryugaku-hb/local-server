"""从 User-Agent 里认出「什么设备、什么浏览器」，用于帖子旁的来源标注。

设备只取大类，浏览器带上主版本号：版本能帮人判断兼容性问题，
但完整版本号（142.0.0.0）太长，展示价值不大。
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

# 关键字 → (展示名, UA 里的版本标记)。
# Safari 的版本在 "Version/x.y" 里，而不是 "Safari/605.1.15"，单独处理。
_BROWSERS = (
    ("edg/", "Edge", "edg/"),
    ("opr/", "Opera", "opr/"),
    ("opera", "Opera", "version/"),
    ("firefox", "Firefox", "firefox/"),
    ("chrome", "Chrome", "chrome/"),
    ("safari", "Safari", "version/"),
)

UNKNOWN_DEVICE = "未知设备"


def _version(ua: str, marker: str) -> str:
    """取 UA 里 marker 后面那串版本号的主要部分。

    Args:
        ua: 已小写的 User-Agent。
        marker: 版本前缀，如 "chrome/"、"version/"。

    Returns:
        str: "142"、"18.1" 这样的短版本；取不到时返回空串。
    """
    start = ua.find(marker)
    if start < 0:
        return ""
    raw = ua[start + len(marker):]
    digits = ""
    for ch in raw:
        if ch.isdigit() or (ch == "." and digits):
            digits += ch
        else:
            break
    # "142.0.0.0" 收成 "142"，"18.1" 保留成 "18.1"：次版本非 0 才有信息量
    parts = [part for part in digits.split(".") if part]
    if not parts:
        return ""
    if len(parts) > 1 and parts[1] != "0":
        return f"{parts[0]}.{parts[1]}"
    return parts[0]


def describe_device(user_agent: str | None) -> str:
    """把 User-Agent 压成「设备 · 浏览器 版本」这样的短标签。

    Args:
        user_agent: 请求头里的 User-Agent，可能为空。

    Returns:
        str: 例如 "macOS · Chrome 142"、"iPhone · Safari 18.1"；
        认不出来时返回 "未知设备"。
    """
    ua = (user_agent or "").strip().lower()
    if not ua:
        return UNKNOWN_DEVICE

    device = next((name for key, name in _DEVICES if key in ua), "")
    browser = ""
    for key, name, marker in _BROWSERS:
        if key in ua:
            version = _version(ua, marker)
            browser = f"{name} {version}".strip()
            break

    if device and browser:
        return f"{device} · {browser}"
    if device:
        return device
    if browser:
        return browser
    # curl / wget / python-requests 这类客户端没有可读的设备特征
    return UNKNOWN_DEVICE
