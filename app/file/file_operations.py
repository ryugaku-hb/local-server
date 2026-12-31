"""文件系统操作：保存、下载、预览、打包与删除，全部限定在上传目录内。

上层（views.py / handlers.py）负责 HTTP 与提示文案，这里只碰文件系统，
用 SaveResult / DeleteResult / ZipResult 返回结果，不直接 flash 或渲染。
"""

import os
import shutil
import zipfile
from dataclasses import dataclass
from tempfile import SpooledTemporaryFile
from typing import BinaryIO, Iterator, Optional

from flask import Response, abort, send_file, send_from_directory
from werkzeug.datastructures import FileStorage

from app.config import Config

from .utils import (allowed_file, preview_mimetype, preview_kind,
                    resolve_upload_path)

# 单次打包允许的最大文件数：再多就该分批下载，避免长时间占住请求线程
MAX_ARCHIVE_FILES = 200

# 文本类文件内联预览的体积上限：再大就该下载后看，避免整段读进内存
MAX_TEXT_PREVIEW_BYTES = 2 * 1024 * 1024

# ==============================================================================
# 数据类定义
# ==============================================================================


@dataclass
class SaveResult:
    """文件保存结果。

    Attributes:
        success: 是否成功落盘。
        filename: 最终落盘的文件名；失败时是用户提交的原名。
        error: 失败原因；成功时为 None。
        renamed: 是否因同名而自动改成了 name(n).ext。
    """

    success: bool
    filename: str
    error: Optional[str] = None
    renamed: bool = False


@dataclass
class ZipResult:
    """批量打包结果。

    归档优先留在内存，超过阈值自动滚到临时文件，由响应关闭时释放。

    Attributes:
        success: 是否成功生成归档。
        archive: 可读的 ZIP 文件对象；失败时为 None。
        count: 实际打进包里的文件数。
        error: 失败原因；成功时为 None。
    """

    success: bool
    archive: Optional[BinaryIO] = None
    count: int = 0
    error: Optional[str] = None


@dataclass
class DeleteResult:
    """文件删除结果。

    Attributes:
        success: 是否成功删除。
        filename: 被尝试删除的文件名。
        error: 失败原因；成功时为 None。
    """

    success: bool
    filename: str
    error: Optional[str] = None


@dataclass
class RenameResult:
    """文件重命名结果。

    Attributes:
        success: 是否成功改名。
        old_name: 原文件名。
        new_name: 新文件名；失败时是用户提交的名字（可能为空）。
        error: 失败原因；成功时为 None。
    """

    success: bool
    old_name: str
    new_name: str = ""
    error: Optional[str] = None


# ==============================================================================
# 文件操作函数
# ==============================================================================


def _candidate_names(filename: str, limit: int = 99) -> Iterator[str]:
    """依次给出原名与 name(1)..name(limit) 的候选名。

    只生成名字、不碰文件系统；名字是否被占用交给下面的原子创建来判定，
    避免「先查再写」之间被并发请求插队。

    Args:
        filename: 用户提交的文件名。
        limit: 同名副本的尝试上限。

    Yields:
        str: 从原名开始的候选文件名。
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

    流程：校验文件名 → 原子抢占一个不冲突的名字 → 写入内容；
    写一半失败（磁盘满、连接断开）时会删掉空壳，避免列表里出现 0 字节文件。

    Args:
        file: Flask 接收到的上传文件对象。

    Returns:
        SaveResult: 保存操作的结果对象。
    """
    filename = file.filename

    if not filename or filename.strip() == "":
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
    """以附件形式下载上传目录里的文件。

    用 send_from_directory 发送，文件名中的中文与特殊字符交由 Werkzeug 处理。

    Args:
        filename: 要下载的文件名。

    Returns:
        Response: 带文件内容的下载响应。

    Raises:
        HTTPException: 名字非法返回 400，文件不存在返回 404。
    """
    try:
        file_path = resolve_upload_path(filename)
    except ValueError as e:
        abort(400, description=str(e))

    if not os.path.exists(file_path):
        abort(404, description=f"File {filename} Not Found.")

    return send_from_directory(os.path.abspath(Config.UPLOAD_FOLDER), filename)


def preview_file(filename: str) -> Response:
    """在浏览器内联打开可预览的文件，而不是下载。

    只允许图片、PDF、mp4/mov 与纯文本（txt/md）：前几类交给浏览器自带
    查看器渲染，文本按 text/plain 原样输出，都不会执行文件里的脚本。
    其它类型一律 415，避免把任意内容塞进页面。

    Args:
        filename: 上传目录内的文件名。

    Returns:
        Response: 内联响应；视频支持 Range，可拖动进度条。

    Raises:
        HTTPException: 文件不存在返回 404，类型不支持或文本过大返回 415，名字非法返回 400。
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

    # 文本预览是把整个文件读进内存再交给浏览器，太大就退回下载
    if kind == "text" and os.path.getsize(file_path) > MAX_TEXT_PREVIEW_BYTES:
        abort(415, description="文本超过 2 MB，请下载后查看。")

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

    Args:
        filenames: 要打包的文件名列表，重复项自动去重。

    Returns:
        ZipResult: 成功时带可读的归档对象与文件数。
    """
    names = list(dict.fromkeys(filenames))
    if not names:
        return ZipResult(success=False, error="没有选中文件。")

    # 一次打包太多文件会长时间占住一个请求线程，超过上限请分几批下载
    if len(names) > MAX_ARCHIVE_FILES:
        return ZipResult(
            success=False,
            error=f"一次最多打包 {MAX_ARCHIVE_FILES} 个文件，请分批下载。",
        )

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

    名字先过 resolve_upload_path；非法名字直接返回失败，不触碰文件系统。
    文件不存在按业务失败返回而不是抛异常，批量删除时其余文件才能继续处理。

    Args:
        filename: 要删除的文件名。

    Returns:
        DeleteResult: 删除操作的结果对象。
    """
    try:
        file_path = resolve_upload_path(filename)
    except ValueError as e:
        return DeleteResult(success=False, filename=filename, error=str(e))

    try:
        if os.path.exists(file_path):
            os.remove(file_path)
            return DeleteResult(success=True, filename=filename)
        # 文件名由上层拼进提示，这里只说原因，避免同一句话里出现两遍文件名
        return DeleteResult(success=False, filename=filename, error="文件不存在。")
    except Exception as e:
        # 权限不足、文件被占用等：把系统原因原样交给上层展示
        return DeleteResult(success=False, filename=filename, error=str(e))


def rename_file(filename: str, new_name: str) -> RenameResult:
    """把上传目录里的文件改成新名字。

    改名不会覆盖已有文件：目标名已存在、扩展名不在白名单、名字非法都按
    业务失败返回，原文件保持不动。用 ``os.rename`` 而不是「复制 + 删除」，
    同一分区内是原子操作。

    Args:
        filename: 原文件名。
        new_name: 新文件名（调用方已 strip）。

    Returns:
        RenameResult: 改名结果；失败时 ``error`` 是给用户看的原因。
    """
    try:
        source = resolve_upload_path(filename)
        target = resolve_upload_path(new_name)
    except ValueError as e:
        return RenameResult(False, filename, new_name, str(e))

    if not os.path.isfile(source):
        return RenameResult(False, filename, new_name, "文件不存在。")
    if os.path.basename(target) == os.path.basename(source):
        return RenameResult(False, filename, new_name, "新文件名与原文件名相同。")
    # 改名后仍要能从列表里预览、下载，所以扩展名同样受白名单约束
    if not allowed_file(new_name):
        return RenameResult(
            False, filename, new_name, "新文件名的扩展名不在允许的类型里。"
        )
    if os.path.exists(target):
        return RenameResult(False, filename, new_name, "同名文件已存在，请换一个名字。")

    try:
        os.rename(source, target)
    except OSError as e:
        return RenameResult(False, filename, new_name, str(e))

    return RenameResult(True, filename, new_name)
