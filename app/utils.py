"""应用级公共小工具。

放不属于任何单一模块的纯函数，避免它们散落在应用工厂里。
"""


def human_size(num_bytes: int) -> str:
    """把字节数转成人类可读的容量文案。

    用于 413 错误页与上传表单的上限提示，例如 524288000 → "500 MB"。
    前端 upload-form.js 的 formatSize 按同一规则（1024 进制、6 位有效数字）
    实现，改这里的格式时要同步改那边，避免前后端显示的上限不一致。

    Args:
        num_bytes: 字节数。

    Returns:
        str: 形如 "500 MB" / "7.8125 KB" / "12 B" 的字符串。
    """
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:g} {unit}"
        size /= 1024
    return f"{size:g} TB"
