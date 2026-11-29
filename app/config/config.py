"""
Flask 应用配置文件
"""

import os
from typing import Set

from .defaults import (
    ALLOWED_EXTENSIONS,
    BBS_DATA_FILE,
    DEBUG,
    HOST,
    LOG_FILE,
    MAX_CONTENT_LENGTH,
    MAX_PORT,
    MIN_PORT,
    PORT,
    SECRET_KEY,
    UPLOAD_FOLDER,
)


class Config:
    """基础配置类 (开发/生产通用)

    包含所有应用的配置项，通过类属性提供给 Flask 应用。
    Flask 的 app.config.from_object() 方法会使用此类属性。

    属性说明：
    - PORT: 服务器监听端口
    - HOST: 服务器监听地址（默认仅本机，局域网共享需显式放开）
    - MAX_CONTENT_LENGTH: 请求体最大大小（字节）
    - SECRET_KEY: 会话加密密钥
    - DEBUG: 调试模式标志
    - ALLOWED_EXTENSIONS: 允许的文件扩展名集合
    - UPLOAD_FOLDER: 文件上传目录路径
    - BBS_DATA_FILE: BBS 数据文件路径
    - LOG_FILE: 日志文件路径
    """

    PORT: int = PORT
    HOST: str = HOST
    MAX_CONTENT_LENGTH: int = MAX_CONTENT_LENGTH
    SECRET_KEY: bytes = SECRET_KEY
    DEBUG: bool = DEBUG
    ALLOWED_EXTENSIONS: Set[str] = ALLOWED_EXTENSIONS
    UPLOAD_FOLDER: str = UPLOAD_FOLDER
    BBS_DATA_FILE: str = BBS_DATA_FILE
    LOG_FILE: str = LOG_FILE

    @classmethod
    def validate(cls) -> None:
        """验证配置项的有效性。

        在应用启动前检查配置合理性，提前发现潜在问题：
        - 调试模式与监听地址的冲突检查
        - 端口范围检查
        - 文件大小限制验证
        - 扩展名集合非空检查
        - 必要目录自动创建

        Raises:
            ValueError: 如果发现无效配置项。
        """
        # 调试模式会开启 Werkzeug 的交互式调试器（可查看源码、调用栈），
        # 一旦同时对外监听，局域网内任何人都能访问它，因此这里直接拒绝启动。
        if cls.DEBUG and cls.HOST not in {"127.0.0.1", "localhost"}:
            raise ValueError(
                f"DEBUG=True 时不允许监听 {cls.HOST}，"
                "请设置 FLASK_DEBUG=false，或把 FLASK_HOST 改回 127.0.0.1。"
            )

        if not (MIN_PORT <= cls.PORT <= MAX_PORT):
            raise ValueError(
                f"端口 {cls.PORT} 不在有效范围内 ({MIN_PORT}-{MAX_PORT})。"
            )

        if cls.MAX_CONTENT_LENGTH <= 0:
            raise ValueError("MAX_CONTENT_LENGTH 必须大于 0。")

        if not cls.ALLOWED_EXTENSIONS:
            raise ValueError("ALLOWED_EXTENSIONS 不能为空。")

        # 确保上传目录存在
        os.makedirs(
            cls.UPLOAD_FOLDER, exist_ok=True
        )  # os.makedirs() 用于递归创建目录，exist_ok=True 表示如果目录已存在则不报错

        # 确保 BBS 数据目录存在
        bbs_dir: str = os.path.dirname(
            cls.BBS_DATA_FILE
        )  # os.path.dirname(path) 返回指定路径的目录部分
        if bbs_dir:
            os.makedirs(bbs_dir, exist_ok=True)

        # 确保日志目录存在（configure_logging 也会补建，这里提前兜住）
        log_dir: str = os.path.dirname(cls.LOG_FILE)
        if log_dir:
            os.makedirs(log_dir, exist_ok=True)

    # 注意：原先的 get_upload_path(filename) 已被移除。
    # 它只是裸调 os.path.join，不校验文件名，容易被误用成路径穿越的入口。
    # 需要拼上传路径时，请改用 app.file.utils.resolve_upload_path()。

    @classmethod
    def print_all(cls) -> None:
        """打印所有配置项"""
        for key in cls.__annotations__:
            value = getattr(cls, key)
            print(f"{key}: {value}")
