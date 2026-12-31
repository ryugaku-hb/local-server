"""默认配置值：全部可用环境变量覆盖，未设置时回落到这里。

路径统一挂在项目根目录的 data/ 下，与启动时的工作目录无关。
"""

import os
from pathlib import Path
from typing import Set

# 项目根目录：以本文件位置为基准，避免受启动时的当前工作目录影响。
# app/config/defaults.py -> parents[0]=config, [1]=app, [2]=项目根
BASE_DIR: Path = Path(__file__).resolve().parents[2]

# 端口范围：低于 1024 是特权端口，绑定通常需要管理员权限，因此从 1024 起算
MIN_PORT = 1024
MAX_PORT = 65535

# 默认启动端口
# 服务器监听的 TCP 端口，范围 1024-65535
PORT: int = int(os.getenv("FLASK_PORT", 5001))

# 配置最大上传文件大小 (默认: 500 MB)
# 限制单个 HTTP 请求的 body 大小，防止恶意大文件上传
MAX_CONTENT_LENGTH: int = int(os.getenv("FLASK_MAX_CONTENT_LENGTH", 500 * 1024 * 1024))

# 会话密钥 (用于 session 和 flash 的加密)
# 未设置 FLASK_SECRET_KEY 时每次启动随机生成：跨重启的 session 会失效，
# 调试模式下主/子进程也会各用一份。局域网长期使用建议固定一个值。
secret_key_str: str | None = os.getenv("FLASK_SECRET_KEY")
SECRET_KEY: bytes = secret_key_str.encode("utf-8") if secret_key_str else os.urandom(32)

# 调试模式
# 默认关闭。开启后 Werkzeug 会提供一个交互式调试器，可查看源码与调用栈，
# 因此绝不能在对外监听的地址上同时开启（见下方 HOST 与 Config.validate 的检查）
DEBUG: bool = os.getenv("FLASK_DEBUG", "False").lower() == "true"

# 监听地址
# 默认只监听本机回环地址，只有本机可访问。
# 需要同一局域网内其它设备访问时，显式设置 FLASK_HOST=0.0.0.0，
# 并保持 FLASK_DEBUG=false，否则调试器会暴露给局域网内所有人。
HOST: str = os.getenv("FLASK_HOST", "127.0.0.1")

# 可选 HTTP Basic 认证，格式 "用户名:密码"；留空表示不认证
# 局域网共享建议设置，否则同一网络内任何人都能增删文件
AUTH: str = os.getenv("FLASK_AUTH", "").strip()

# 可信 Host 白名单（逗号分隔），用于挡 DNS rebinding
# 留空时自动推导：回环主机名 + 当前监听地址（0.0.0.0 时取默认路由的局域网 IP）
TRUSTED_HOSTS: str = os.getenv("FLASK_TRUSTED_HOSTS", "").strip()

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
# 运行时数据统一放 data/：备份时只需拷这一个目录。
# 日志单独放 logs/，它是可再生的；uploads 与 bbs 才是不可再生的用户数据。
UPLOAD_FOLDER: str = os.getenv("UPLOAD_FOLDER", str(BASE_DIR / "data" / "uploads"))

# BBS 数据库路径
# 帖子存 SQLite 单文件；同目录若存在 posts.json，启动时会自动导入并改名留档
BBS_DB_FILE: str = os.getenv("BBS_DB_FILE", str(BASE_DIR / "data" / "bbs" / "posts.db"))

# 日志文件路径
# 便于事后排查上传失败、数据损坏等事件；单文件 1 MB，保留 3 份历史
LOG_FILE: str = os.getenv("LOG_FILE", str(BASE_DIR / "data" / "logs" / "app.log"))
