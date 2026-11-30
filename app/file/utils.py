"""
文件模块工具函数

此模块提供文件处理相关的辅助函数，包括文件类型验证、存在性检查、
目录管理、文件大小计算等。
所有函数都基于配置的上传目录进行操作。
"""

import os
from app.config import Config


def allowed_file(filename: str) -> bool:
    """检查文件类型是否符合允许的格式。

    通过检查文件扩展名是否在配置的允许扩展名集合中来验证文件类型。
    此函数用于防止上传不安全或不受支持的文件类型。

    Args:
        filename (str): 上传的文件名，例如 "example.jpg"。

    Returns:
        bool: 如果扩展名合法且在允许列表中，返回 True；否则返回 False。

    Examples:
        >>> allowed_file("document.pdf")
        True
        >>> allowed_file("script.exe")
        False
    """
    # 检查文件名是否包含扩展名分隔符
    if "." not in filename:
        return False

    # 提取并转换为小写的扩展名
    extension = filename.rsplit(".", 1)[1].lower()
    # resplit(sep, maxsplit): 从右侧分割字符串，返回分割后的列表
    # 这里使用 maxsplit=1 只分割一次，获取最后一个扩展名部分

    # 检查扩展名是否在允许列表中
    return extension in Config.ALLOWED_EXTENSIONS


# 可在页面内直接预览的扩展名 → (预览类型, MIME)
# 只列浏览器能安全内联渲染的格式：SVG/HTML 这类可执行脚本的内容不放进来。
PREVIEW_TYPES: dict[str, tuple[str, str]] = {
    "png": ("image", "image/png"),
    "jpg": ("image", "image/jpeg"),
    "jpeg": ("image", "image/jpeg"),
    "gif": ("image", "image/gif"),
    "pdf": ("pdf", "application/pdf"),
    "mp4": ("video", "video/mp4"),
    "mov": ("video", "video/quicktime"),
}


def _extension(filename: str) -> str:
    """取小写扩展名；没有扩展名时返回空串。"""
    return filename.rsplit(".", 1)[-1].lower() if "." in filename else ""


def preview_kind(filename: str) -> str | None:
    """返回可预览类型（image / video / pdf）；不支持预览时返回 None。"""
    info = PREVIEW_TYPES.get(_extension(filename))
    return info[0] if info else None


def preview_mimetype(filename: str) -> str | None:
    """返回预览响应用的 MIME；不支持预览时返回 None。"""
    info = PREVIEW_TYPES.get(_extension(filename))
    return info[1] if info else None


def resolve_upload_path(filename: str) -> str:
    """校验文件名并返回上传目录内的绝对路径。

    所有涉及上传目录的路径拼接都必须经过这里，避免路径穿越：
    用户提交的文件名可能带 ``..``、``/``、``\\\\``，直接交给
    ``os.path.join`` 会跳出上传目录，导致读取或删除任意文件。

    校验分两层：
    1. 字面量检查：拒绝空名、绝对路径，以及包含 ``..`` / ``/`` / ``\\\\`` 的名字；
    2. 结果校验：拼接并规范化后，确认父目录仍然是上传目录本身
       （防止通过符号链接或平台差异绕过第一层）。

    Args:
        filename (str): 待校验的文件名，例如 "data.pdf"。

    Returns:
        str: 上传目录内的绝对路径。

    Raises:
        ValueError: 文件名为空或包含非法字符、拼接后超出上传目录时抛出。

    Examples:
        >>> resolve_upload_path("report.pdf")  # doctest: +SKIP
        '/path/to/data/uploads/report.pdf'
    """
    if not filename or filename.strip() == "":
        raise ValueError("文件名无效。")

    if os.path.isabs(filename) or ".." in filename or "/" in filename or "\\" in filename:
        raise ValueError("文件名包含非法字符。")

    upload_root = os.path.abspath(Config.UPLOAD_FOLDER)
    target = os.path.abspath(os.path.join(upload_root, filename))

    # 规范化之后父目录必须仍是上传目录，否则说明已经跑出去了
    if os.path.dirname(target) != upload_root:
        raise ValueError("文件路径超出上传目录。")

    return target


def is_file_exists(filename: str) -> bool:
    """检查上传目录中是否已存在指定文件。

    构造完整的文件路径并检查文件是否存在。
    用于避免文件覆盖或提供存在性信息。

    Args:
        filename (str): 要检查的文件名，例如 "data.pdf"。

    Returns:
        bool: 如果文件存在，返回 True；否则返回 False。
              文件名为空或包含非法字符时同样返回 False。

    Note:
        此函数不检查文件是否可读或可写，只检查存在性。
    """
    try:
        file_path = resolve_upload_path(filename)
    except ValueError:
        return False

    return os.path.exists(file_path)  # os.path.exists(path) 检查指定路径是否存在


def ensure_upload_folder_exists() -> None:
    """确保上传文件夹存在，如果不存在则创建。

    使用 os.makedirs 的 exist_ok=True 参数安全地创建目录，
    避免目录已存在时的异常。

    Note:
        此函数应在应用启动或首次文件操作前调用。
    """
    os.makedirs(
        Config.UPLOAD_FOLDER, exist_ok=True
    )  # os.makedirs() 用于递归创建目录，exist_ok=True 表示如果目录已存在则不报错


def get_file_size(filename: str) -> str:
    """获取指定文件的大小，并以人类可读的格式返回。

    将字节大小转换为合适的单位（bytes、KB、MB、GB），
    并保留两位小数精度。

    Args:
        filename (str): 要查询的文件名。

    Returns:
        str: 文件大小的字符串表示，例如 "1.23 MB"；
             如果文件不存在，则返回 "文件不存在。"。

    Examples:
        >>> get_file_size("small.txt")
        '512 bytes'
        >>> get_file_size("large.mp4")
        '45.67 MB'
    """
    try:
        file_path = resolve_upload_path(filename)
    except ValueError:
        return "文件不存在。"

    # 检查文件是否存在
    if not os.path.exists(file_path):
        return "文件不存在。"

    # 获取文件大小（字节）
    size_bytes = os.path.getsize(
        file_path
    )  # os.path.getsize(path) 返回指定路径文件的大小，单位为字节

    # 根据大小选择合适的单位
    if size_bytes < 1024:
        return f"{size_bytes} bytes"
    elif size_bytes < 1048576:
        return f"{size_bytes / 1024:.2f} KB"
    elif size_bytes < 1073741824:
        return f"{size_bytes / 1048576:.2f} MB"
    else:
        return f"{size_bytes / 1073741824:.2f} GB"


def get_files() -> list[str]:
    """获取上传目录中的所有非隐藏文件列表，最新的排在最前面。

    扫描上传目录，返回所有不以点（.）开头的普通文件名。
    隐藏文件（如系统文件或临时文件）与子目录会被过滤掉。

    排序按文件的修改时间倒序：上传写入即产生新的修改时间，
    所以列表顺序就是上传先后，最新上传的在最上面；
    时间完全相同时（同一批次写入）再按文件名升序，保证顺序稳定。

    Returns:
        list[str]: 非隐藏文件的文件名列表，最新上传的在最前。

    Note:
        此函数不递归扫描子目录，只处理上传目录的直接内容。
    """
    # 过滤隐藏文件与子目录：目录不该出现在下载列表里，
    # 否则点进去会 404，体积列也会显示成目录占用的字节数
    upload_root = Config.UPLOAD_FOLDER

    entries: list[tuple[int, str]] = []
    for name in os.listdir(upload_root):
        if name.startswith("."):
            continue
        path = os.path.join(upload_root, name)
        if not os.path.isfile(path):
            continue
        try:
            # 纳秒精度：同一秒内连传多个文件也能分出先后
            stamp = os.stat(path).st_mtime_ns
        except OSError:
            stamp = 0
        entries.append((stamp, name))

    # 负数让时间倒序，名字顺手做稳定的同时间兜底
    entries.sort(key=lambda item: (-item[0], item[1].casefold()))
    return [name for _, name in entries]
