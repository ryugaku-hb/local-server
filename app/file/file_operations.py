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
import shutil
import zipfile
from dataclasses import dataclass
from tempfile import SpooledTemporaryFile
from typing import BinaryIO, Optional

from flask import Response, abort, send_file, send_from_directory
from werkzeug.datastructures import FileStorage

from app.config import Config

from .utils import preview_mimetype, preview_kind, resolve_upload_path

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
class ZipResult:
    """批量打包结果：归档留在内存/临时文件里，由响应关闭时释放。"""

    success: bool
    archive: Optional[BinaryIO] = None
    count: int = 0
    error: Optional[str] = None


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


def _candidate_names(filename: str, limit: int = 99):
    """依次给出原名与 name(1)..name(limit) 的候选名。

    只生成名字、不碰文件系统；是否存在交给下面的原子创建来判定，
    避免「先查再写」之间被并发请求插队。
    """
    yield filename
    stem, ext = os.path.splitext(filename)
    for index in range(1, limit + 1):
        yield f"{stem}({index}){ext}"


def _reserve_path(filename: str, limit: int = 99) -> str:
    """原子地占用一个可用的落盘名字，返回实际占用的文件名。

    用 O_CREAT | O_EXCL 建空文件：两个同名上传同时到达时，内核只让其中一个成功，
    另一个收到 FileExistsError 后自动换下一个序号，因此不会互相覆盖。

    Args:
        filename: 已通过合法性校验的文件名。
        limit: 同名副本的尝试上限，避免病态情况下无限循环。

    Returns:
        str: 实际占用的文件名（相对上传目录）。

    Raises:
        ValueError: 原名非法，或同名副本数量已达上限。
        OSError: 创建文件失败（磁盘满、权限不足等）。
    """
    resolve_upload_path(filename)  # 先校验原名，非法就直接抛

    for candidate in _candidate_names(filename, limit):
        target = resolve_upload_path(candidate)
        try:
            fd = os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
        except FileExistsError:
            continue
        os.close(fd)
        return candidate

    raise ValueError(f"同名文件过多（超过 {limit} 个），请先清理后再上传。")


def save_file(file: FileStorage) -> SaveResult:
    """保存上传的文件到上传目录。

    执行以下检查：
    1. 检查文件名是否有效（非空且非 None）
    2. 检查文件名安全性（防止路径遍历攻击）
    3. 同名文件不覆盖：原子抢占名字，抢不到就换 name(1)、name(2) …
    4. 保存文件并处理可能的异常（写一半失败会删掉空壳）

    Args:
        file (FileStorage): Flask 接收到的上传文件对象。

    Returns:
        SaveResult: 保存操作的结果对象。

    Note:
        使用 O_CREAT | O_EXCL 原子创建，并发同名上传也不会互相覆盖。
    """
    filename = file.filename

    # 检查文件名是否有效
    if not filename or filename.strip() == "":  # strip() 去除字符串两端的空白字符
        return SaveResult(
            success=False, error="文件名无效。", filename=filename or ""
        )

    try:
        final_name = _reserve_path(filename)
    except ValueError as e:
        return SaveResult(success=False, error=str(e), filename=filename)
    except OSError as e:
        return SaveResult(
            success=False, error=f"保存文件失败：{e}", filename=filename
        )

    target_path = resolve_upload_path(final_name)

    try:
        with open(target_path, "wb") as target:
            shutil.copyfileobj(file.stream, target)
    except Exception as e:
        # 写了一半（磁盘满、连接断开）时删掉空壳，别让列表里出现 0 字节文件
        try:
            os.remove(target_path)
        except OSError:
            pass
        return SaveResult(
            success=False,
            error=f"保存文件失败：{e}",
            filename=filename,
        )

    return SaveResult(
        success=True,
        filename=final_name,
        renamed=final_name != filename,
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


def preview_file(filename: str) -> Response:
    """在浏览器内联打开可预览的文件，而不是下载。

    只允许图片、PDF 与 mp4/mov：这些格式交给浏览器自带查看器渲染，
    不会执行文件里的脚本。其它类型一律 415，避免把任意内容塞进页面。

    Args:
        filename: 上传目录内的文件名。

    Returns:
        Response: 内联响应；视频支持 Range，可拖动进度条。

    Raises:
        HTTPException: 文件不存在返回 404，类型不支持返回 415，名字非法返回 400。
    """
    try:
        file_path = resolve_upload_path(filename)
    except ValueError as e:
        abort(400, description=str(e))

    if not os.path.exists(file_path):
        abort(404, description=f"File {filename} Not Found.")

    mimetype = preview_mimetype(filename)
    kind = preview_kind(filename)
    if not mimetype or not kind:
        abort(415, description="该文件类型不支持在线预览，请下载后查看。")

    response = send_file(
        file_path,
        mimetype=mimetype,
        as_attachment=False,
        download_name=filename,
        conditional=True,
    )
    # 扩展名与真实内容不一致时，也别让浏览器猜成 HTML 执行
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "private, max-age=300"
    return response


def build_zip_archive(filenames: list[str]) -> ZipResult:
    """把多个上传文件打包成一个 ZIP。

    先逐个校验路径与存在性，全部合法才创建归档；任何名字非法或缺失都
    整体失败，避免下载到一个少了文件的压缩包。归档优先留在内存，超过
    32 MB 自动滚到临时文件，不会把几个 GB 的上传目录一次性读进内存。
    """
    names = list(dict.fromkeys(filenames))
    if not names:
        return ZipResult(success=False, error="没有选中文件。")

    valid: list[tuple[str, str]] = []
    for filename in names:
        try:
            file_path = resolve_upload_path(filename)
        except ValueError as e:
            return ZipResult(success=False, error=f"{filename}：{e}")
        if not os.path.isfile(file_path):
            return ZipResult(success=False, error=f"文件 {filename} 不存在。")
        valid.append((filename, file_path))

    archive = SpooledTemporaryFile(max_size=32 * 1024 * 1024, mode="w+b")
    try:
        with zipfile.ZipFile(
            archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6
        ) as zip_file:
            for filename, file_path in valid:
                zip_file.write(file_path, arcname=filename)
        archive.seek(0)
    except Exception as e:
        archive.close()
        return ZipResult(success=False, error=f"打包失败：{e}")

    return ZipResult(success=True, archive=archive, count=len(valid))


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
