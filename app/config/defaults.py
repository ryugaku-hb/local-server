import os
from typing import Set

# 端口范围常量
MIN_PORT = 1024
MAX_PORT = 65535

# 默认启动端口
# 服务器监听的 TCP 端口，范围 1024-65535
PORT: int = int(os.getenv("FLASK_PORT", 5001))

# 配置最大上传文件大小 (默认: 500 MB)
# 限制单个 HTTP 请求的 body 大小，防止恶意大文件上传
MAX_CONTENT_LENGTH: int = int(os.getenv("FLASK_MAX_CONTENT_LENGTH", 500 * 1024 * 1024))

# 会话密钥 (用于 session 和 flash 的加密)
# Flask 使用此密钥加密会话数据，生产环境应设置强密钥
secret_key_str: str | None = os.getenv("FLASK_SECRET_KEY")
SECRET_KEY: bytes = secret_key_str.encode("utf-8") if secret_key_str else os.urandom(32)

# 调试模式
# 启用时显示详细错误信息和自动重载，生产环境应禁用
DEBUG: bool = os.getenv("FLASK_DEBUG", "True").lower() == "true"

# fmt: off
# 允许上传的文件扩展名 (白名单)
# 仅允许这些扩展名的文件上传，提高安全性
ALLOWED_EXTENSIONS: Set[str] = {
    "txt", "pdf", "doc", "docx", "xls", "xlsx", "ppt", "pptx",
    "png", "jpg", "jpeg", "gif", "mp4", "mov", "avi", "py", "md",
    "zip", "json",
}
# fmt: on

# 配置上传目录
# 存储用户上传的文件，所有文件操作都在此目录下进行
UPLOAD_FOLDER: str = os.getenv("UPLOAD_FOLDER", "cache/file/uploads")

# BBS 数据文件路径
# 存储 BBS 帖子数据的 JSON 文件路径
BBS_DATA_FILE: str = os.getenv("BBS_DATA_FILE", "cache/bbs/posts.json")
