"""文件模块的纯工具：扩展名判断、类型分类、列表查询、路径守卫与容量格式化。

这里的函数不依赖 Flask 请求上下文，视图层和文件操作层都可以直接调用。
所有涉及上传目录的函数都以 Config.UPLOAD_FOLDER 为边界。
"""

import math
import os
from dataclasses import dataclass

from app.config import Config
from app.utils import human_size


def allowed_file(filename: str) -> bool:
    """检查文件类型是否符合允许的格式。

    通过检查文件扩展名是否在配置的允许扩展名集合中来验证文件类型。
    此函数用于防止上传不安全或不受支持的文件类型。

    Args:
        filename: 上传的文件名，例如 "example.jpg"。

    Returns:
        bool: 如果扩展名合法且在允许列表中，返回 True；否则返回 False。

    Examples:
        >>> allowed_file("document.pdf")
        True
        >>> allowed_file("script.exe")
        False
    """
    if "." not in filename:
        return False

    extension = filename.rsplit(".", 1)[1].lower()
    return extension in Config.ALLOWED_EXTENSIONS


# 列表筛选用的粗分类：图标仍按扩展名细分，筛选时按大类收拢；
# 未列出的扩展名统一归到 other。
FILE_TYPE_GROUPS: dict[str, set[str]] = {
    "image": {"png", "jpg", "jpeg", "gif"},
    "video": {"mp4", "mov", "avi"},
    "doc": {"pdf", "doc", "docx", "md", "txt"},
    "sheet": {"xls", "xlsx"},
    "slides": {"ppt", "pptx"},
    "archive": {"zip"},
    "code": {"py", "json"},
}
FILE_TYPE_LABELS: dict[str, str] = {
    "all": "全部类型",
    "image": "图片",
    "video": "视频",
    "doc": "文档",
    "sheet": "表格",
    "slides": "演示",
    "archive": "压缩包",
    "code": "代码",
    "other": "其他",
}
FILE_SORT_LABELS: dict[str, str] = {
    "newest": "最新上传",
    "oldest": "最早上传",
    "name": "文件名",
    "size_desc": "从大到小",
    "size_asc": "从小到大",
}
FILE_PAGE_SIZE = 20


@dataclass(frozen=True)
class FileEntry:
    """文件列表需要的最小元数据：名字、字节数、修改时间。"""

    name: str
    size: int
    mtime_ns: int


# 目录扫描缓存：键是上传目录，值是 (目录 mtime_ns, 条目列表)。
# 目录 mtime 一变（上传/删除/改名）缓存即失效，无需手工清理。
_SCAN_CACHE: dict[str, tuple[int, list[FileEntry]]] = {}


@dataclass(frozen=True)
class FileListing:
    """一次文件列表查询的结果，模板与分页都从这里取。

    Attributes:
        files: 当前页的文件名。
        total: 当前筛选条件下的文件总数。
        total_bytes: 当前筛选条件下所有文件的总字节数。
        total_size_label: ``total_bytes`` 的可读文案，如 "12.5 MB"。
        page: 当前页码。
        pages: 总页数。
        query: 本次搜索关键词。
        file_type: 本次筛选大类。
        sort: 本次排序方式。
        per_page: 每页条数。
    """

    files: list[str]
    total: int
    total_bytes: int
    total_size_label: str
    page: int
    pages: int
    query: str
    file_type: str
    sort: str
    per_page: int


# 可在页面内直接预览的扩展名 → (预览类型, MIME)
# 只列浏览器能安全内联渲染的格式：SVG/HTML 这类可执行脚本的内容不放进来。
# txt / md 一律按 text/plain 输出（nosniff），浏览器只会当纯文本显示。
PREVIEW_TYPES: dict[str, tuple[str, str]] = {
    "png": ("image", "image/png"),
    "jpg": ("image", "image/jpeg"),
    "jpeg": ("image", "image/jpeg"),
    "gif": ("image", "image/gif"),
    "pdf": ("pdf", "application/pdf"),
    "mp4": ("video", "video/mp4"),
    "mov": ("video", "video/quicktime"),
    "txt": ("text", "text/plain; charset=utf-8"),
    "md": ("text", "text/plain; charset=utf-8"),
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


def file_group(filename: str) -> str:
    """把扩展名归到筛选大类；未知类型归到 other。"""
    extension = _extension(filename)
    for group, extensions in FILE_TYPE_GROUPS.items():
        if extension in extensions:
            return group
    return "other"


def _scan_entries() -> list[FileEntry]:
    """扫描上传目录，返回非隐藏普通文件的元数据。

    隐藏文件（.DS_Store 之类）与子目录都不进列表：前者不是用户内容，
    后者点进去只会 404。扫描过程中被删掉的文件直接跳过，不让整页报错。

    结果按「目录 mtime」缓存在模块级字典里：上传、删除、改名都会改动目录
    mtime，所以缓存自然失效，不需要各处手工清理。用 scandir 一次拿到类型与
    大小，比 listdir + stat 少一半系统调用。

    Returns:
        list[FileEntry]: 上传目录下所有可用文件的元数据。
    """
    upload_root = Config.UPLOAD_FOLDER
    try:
        root_mtime = os.stat(upload_root).st_mtime_ns
    except OSError:
        root_mtime = -1

    cached = _SCAN_CACHE.get(upload_root)
    if cached is not None and cached[0] == root_mtime:
        return list(cached[1])

    entries: list[FileEntry] = []
    try:
        with os.scandir(upload_root) as items:
            for item in items:
                if item.name.startswith("."):
                    continue
                try:
                    if not item.is_file():
                        continue
                    info = item.stat()
                except OSError:
                    continue
                entries.append(
                    FileEntry(
                        name=item.name,
                        size=info.st_size,
                        mtime_ns=info.st_mtime_ns,
                    )
                )
    except OSError:
        # 目录暂时不可读时按空列表处理，页面给出「还没有文件」而不是 500
        entries = []

    _SCAN_CACHE[upload_root] = (root_mtime, entries)
    return list(entries)


def _sort_entries(entries: list[FileEntry], sort: str) -> list[FileEntry]:
    """按页面选择的排序方式排序；未知值回退到最新上传。

    Args:
        entries: 待排序的文件元数据。
        sort: 排序键，取值见 ``FILE_SORT_LABELS``。

    Returns:
        list[FileEntry]: 排好序的新列表，不修改入参。
    """
    if sort == "oldest":
        return sorted(entries, key=lambda item: (item.mtime_ns, item.name.casefold()))
    if sort == "name":
        return sorted(entries, key=lambda item: item.name.casefold())
    if sort == "size_desc":
        return sorted(entries, key=lambda item: (-item.size, item.name.casefold()))
    if sort == "size_asc":
        return sorted(entries, key=lambda item: (item.size, item.name.casefold()))
    return sorted(entries, key=lambda item: (-item.mtime_ns, item.name.casefold()))


def query_files(
    query: str = "",
    file_type: str = "all",
    sort: str = "newest",
    page: int = 1,
    per_page: int = FILE_PAGE_SIZE,
) -> FileListing:
    """按关键词、类型、排序与页码查询上传目录，返回当前页结果。

    搜索只匹配文件名，大小写不敏感；类型筛选按 FILE_TYPE_GROUPS 的粗分类。
    页码越界会自动夹到合法范围，和 BBS 的分页保持一致。

    Args:
        query: 文件名关键词；空串表示不搜索。
        file_type: 筛选大类，取值见 ``FILE_TYPE_LABELS``，非法值按 ``all`` 处理。
        sort: 排序键，取值见 ``FILE_SORT_LABELS``，非法值按 ``newest`` 处理。
        page: 页码，从 1 开始；越界会被夹到合法范围。
        per_page: 每页条数，默认 ``FILE_PAGE_SIZE``。

    Returns:
        FileListing: 当前页的文件名、总数、总占用、页码与本次查询条件。
    """
    query_text = (query or "").strip()
    needle = query_text.casefold()
    normalized_type = file_type if file_type in FILE_TYPE_LABELS else "all"
    normalized_sort = sort if sort in FILE_SORT_LABELS else "newest"
    normalized_per_page = max(1, int(per_page))

    entries = _scan_entries()
    if needle:
        entries = [entry for entry in entries if needle in entry.name.casefold()]
    if normalized_type != "all":
        entries = [entry for entry in entries if file_group(entry.name) == normalized_type]

    entries = _sort_entries(entries, normalized_sort)
    total = len(entries)
    total_bytes = sum(entry.size for entry in entries)
    pages = max(1, math.ceil(total / normalized_per_page))
    try:
        current_page = max(1, int(page))
    except (TypeError, ValueError):
        current_page = 1
    current_page = min(current_page, pages)

    start = (current_page - 1) * normalized_per_page
    current = entries[start:start + normalized_per_page]
    return FileListing(
        files=[entry.name for entry in current],
        total=total,
        total_bytes=total_bytes,
        total_size_label=human_size(total_bytes),
        page=current_page,
        pages=pages,
        query=query_text,
        file_type=normalized_type,
        sort=normalized_sort,
        per_page=normalized_per_page,
    )


def resolve_upload_path(filename: str) -> str:
    r"""校验文件名并返回上传目录内的绝对路径。

    所有涉及上传目录的路径拼接都必须经过这里，避免路径穿越：
    用户提交的文件名可能带 ``..``、斜杠或反斜杠，直接交给
    ``os.path.join`` 会跳出上传目录，导致读取或删除任意文件。

    校验分三层：
    1. 字面量检查：拒绝空名、绝对路径，以及包含 ``..``、``/``、``\`` 的名字；
    2. 结果校验：拼接并规范化后，确认父目录仍然是上传目录本身
       （防止通过平台差异绕过第一层）；
    3. 软链校验：用 ``realpath`` 解析后再比一次，防止上传目录里被放了
       指向目录外的符号链接（同步盘、手工 ``ln -s`` 都可能造成）。

    Args:
        filename: 待校验的文件名，例如 "data.pdf"。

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

    # realpath 会解析软链：root 自己也解析一次，避免根目录本身是软链时误判
    upload_root = os.path.realpath(Config.UPLOAD_FOLDER)
    target = os.path.realpath(os.path.join(upload_root, filename))

    # 规范化之后父目录必须仍是上传目录，否则说明已经跑出去了
    if os.path.dirname(target) != upload_root:
        raise ValueError("文件路径超出上传目录。")

    return target


def is_file_exists(filename: str) -> bool:
    """检查上传目录中是否已存在指定文件。

    文件名先过 resolve_upload_path；非法名字直接当作「不存在」，
    既不泄露目录外的信息，也避免调用方在外层再包一层 try。

    Args:
        filename: 要检查的文件名，例如 "data.pdf"。

    Returns:
        bool: 如果文件存在，返回 True；否则返回 False。
              文件名为空或包含非法字符时同样返回 False。

    Note:
        只检查存在性，不判断是否可读或可写。
    """
    try:
        file_path = resolve_upload_path(filename)
    except ValueError:
        return False

    return os.path.exists(file_path)


def ensure_upload_folder_exists() -> None:
    """确保上传目录存在；已存在时不报错。

    应用启动时 Config.validate 已建过一次，这里再兜一层，
    防止运行期目录被手工删掉后上传直接报错。
    """
    os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)


def get_file_size(filename: str) -> str:
    """获取指定文件的大小，并以人类可读的格式返回。

    不足 1 KB 时按整数字节显示；KB 及以上保留两位小数。文件不存在或
    文件名非法时返回「文件不存在。」，模板可以直接展示。

    Args:
        filename: 要查询的文件名。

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

    if not os.path.exists(file_path):
        return "文件不存在。"

    size_bytes = os.path.getsize(file_path)

    if size_bytes < 1024:
        return f"{size_bytes} bytes"
    elif size_bytes < 1048576:
        return f"{size_bytes / 1024:.2f} KB"
    elif size_bytes < 1073741824:
        return f"{size_bytes / 1048576:.2f} MB"
    else:
        return f"{size_bytes / 1073741824:.2f} GB"


def get_files() -> list[str]:
    """上传目录中所有可见文件的名字，按修改时间倒序（最新在前）。

    不做搜索、筛选与分页；需要这些能力时用 query_files。
    """
    entries = _scan_entries()
    return [entry.name for entry in _sort_entries(entries, "newest")]
