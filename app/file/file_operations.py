"""
文件操作模块

此模块提供文件系统的基本操作功能，包括保存、下载和删除文件。
所有操作都针对配置的上传目录进行，并返回结构化的结果对象。

主要功能：
- save_file: 保存上传的文件，避免覆盖现有文件
- download_file: 提供文件下载服务
- delete_file: 删除指定的文件

使用数据类 (SaveResult, DeleteResult) 来封装操作结果，便于调用者处理。
"""

import os
from dataclasses import dataclass
from typing import Optional

from flask import Response, abort, send_from_directory
from werkzeug.datastructures import FileStorage

from app.config import Config

from .utils import is_file_exists, resolve_upload_path

# ==============================================================================
# 数据类定义
# ==============================================================================


@dataclass
class SaveResult:
    """表示文件保存操作的结果。

    用于封装文件保存的成功状态、文件名和可能的错误信息。

    Attributes:
        success (bool): 操作是否成功。
        filename (str): 被尝试保存的文件名。
        error (Optional[str]): 失败时的错误信息；成功时为 None。
    """

    success: bool
    filename: str
    error: Optional[str] = None
    renamed: bool = False


@dataclass
class DeleteResult:
    """表示文件删除操作的结果。

    用于封装文件删除的成功状态、文件名和可能的错误信息。

    Attributes:
        success (bool): 操作是否成功。
        filename (str): 被尝试删除的文件名。
        error (Optional[str]): 失败时的错误信息；成功时为 None。
    """

    success: bool
    filename: str
    error: Optional[str] = None


# ==============================================================================
# 文件操作函数
# ==============================================================================


def _available_name(filename: str, limit: int = 99) -> str:
    """返回上传目录中可用的文件名：同名时追加 (1)、(2) …。

    Args:
        filename: 已通过合法性校验的文件名。
        limit: 同名副本的尝试上限，避免病态情况下无限循环。

    Returns:
        str: 可用的文件名（原名或带序号的新名）。

    Raises:
        ValueError: 名字非法，或同名副本数量已达上限。
    """
    resolve_upload_path(filename)  # 先校验原名，非法就直接抛
    if not is_file_exists(filename):
        return filename

    stem, ext = os.path.splitext(filename)
    for index in range(1, limit + 1):
        candidate = f"{stem}({index}){ext}"
        if not is_file_exists(candidate):
            return candidate

    raise ValueError(f"同名文件过多（超过 {limit} 个），请先清理后再上传。")


def save_file(file: FileStorage) -> SaveResult:
    """保存上传的文件到上传目录。

    执行以下检查：
    1. 检查文件名是否有效（非空且非 None）
    2. 检查文件名安全性（防止路径遍历攻击）
    3. 同名文件不覆盖，自动追加 (1)、(2) 序号
    4. 保存文件并处理可能的异常

    Args:
        file (FileStorage): Flask 接收到的上传文件对象。

    Returns:
        SaveResult: 保存操作的结果对象。

    Note:
        使用安全的文件保存方式，避免路径遍历攻击。
    """
    filename = file.filename

    # 检查文件名是否有效
    if not filename or filename.strip() == "":  # strip() 去除字符串两端的空白字符
        return SaveResult(
            success=False, error="文件名无效。", filename=filename or ""
        )

    # 同名不报错：追加 (1)、(2) 后缀，返回实际落盘的名字
    try:
        final_name = _available_name(filename)
        target_path = resolve_upload_path(final_name)
    except ValueError as e:
        return SaveResult(success=False, error=str(e), filename=filename)

    # 尝试保存文件
    try:
        file.save(
            target_path
        )  # save(destination): 将上传的文件保存到指定路径
        return SaveResult(
            success=True,
            filename=final_name,
            renamed=final_name != filename,
        )
    except Exception as e:
        return SaveResult(
            success=False,
            error=f"保存文件失败：{e}",
            filename=filename,
        )


def download_file(filename: str) -> Response:
    """提供指定文件的下载服务。

    检查文件是否存在，如果不存在则返回 404 错误。
    使用 Flask 的 send_from_directory 安全地发送文件。

    Args:
        filename (str): 要下载的文件名。

    Returns:
        Response: 包含文件内容的 Flask 响应对象。

    Raises:
        HTTPException: 如果文件不存在，抛出 404 错误。
    """
    # 校验文件名并解析路径：非法名字直接返回 400，不进入文件查找
    try:
        file_path = resolve_upload_path(filename)
    except ValueError as e:
        abort(400, description=str(e))

    # 检查文件是否存在
    if not os.path.exists(file_path):  # os.path.exists(path) 检查指定路径是否存在
        abort(404, description=f"File {filename} Not Found.")
        # abort(status_code, description): 抛出 HTTP 异常，返回指定状态码和描述信息
        # abort 会中断当前请求处理流程，直接返回错误响应

    # 发送文件
    return send_from_directory(os.path.abspath(Config.UPLOAD_FOLDER), filename)
    # send_from_directory(directory, filename): 从指定目录发送文件
    # os.path.abspath(path): 获取指定路径的绝对路径


def delete_file(filename: str) -> DeleteResult:
    """删除上传目录中的指定文件。

    执行删除操作并处理可能的异常。
    如果文件不存在，返回相应的错误信息。

    Args:
        filename (str): 要删除的文件名。

    Returns:
        DeleteResult: 删除操作的结果对象。

    Note:
        删除操作不可逆，请谨慎使用。
    """
    # 校验文件名并解析路径，非法名字直接返回失败，不触碰文件系统
    try:
        file_path = resolve_upload_path(filename)
    except ValueError as e:
        return DeleteResult(success=False, filename=filename, error=str(e))

    try:
        # 检查文件是否存在
        if os.path.exists(file_path):
            os.remove(file_path)  # os.remove(path) 删除指定路径的文件
            return DeleteResult(success=True, filename=filename)
        else:
            # 文件名由上层拼进提示，这里只说原因，避免同一句话里出现两遍文件名
            return DeleteResult(success=False, filename=filename, error="文件不存在。")
    except Exception as e:
        # 捕获并返回异常信息
        return DeleteResult(success=False, filename=filename, error=str(e))
