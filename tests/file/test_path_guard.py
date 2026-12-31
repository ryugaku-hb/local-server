"""路径守卫与扩展名白名单的测试。"""

import os

import pytest

from app.config import Config
from app.file.utils import allowed_file, is_file_exists, resolve_upload_path


def test_resolves_inside_upload_dir(upload_dir):
    """合法文件名解析后应落在上传目录内。"""
    expected = os.path.join(os.path.realpath(Config.UPLOAD_FOLDER), "report.pdf")
    assert resolve_upload_path("report.pdf") == expected


@pytest.mark.parametrize(
    "name",
    [
        "",  # 空名
        "   ",  # 仅空白
        "../evil.txt",  # 上跳
        "..%2Fevil.txt",  # 编码过的上跳（到了业务层已经是字面量）
        "sub/evil.txt",  # 带分隔符
        "sub\\evil.txt",  # Windows 分隔符
        "/etc/passwd",  # 绝对路径
    ],
)
def test_rejects_invalid_names(upload_dir, name):
    """非法文件名一律抛出 ValueError，不允许落到文件系统。"""
    with pytest.raises(ValueError):
        resolve_upload_path(name)


@pytest.mark.parametrize("name", ["../evil.txt", "sub/evil.txt", ""])
def test_is_file_exists_returns_false_for_invalid_names(upload_dir, name):
    """存在性检查遇到非法名直接返回 False，不泄露目录外的信息。"""
    assert is_file_exists(name) is False


def test_rejects_symlink_pointing_outside(upload_dir, tmp_path):
    """上传目录里的软链指向目录外时，解析结果必须被拒绝。"""
    outside = tmp_path / "outside.txt"
    outside.write_text("secret", encoding="utf-8")
    try:
        (upload_dir / "link.txt").symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("当前环境不支持创建符号链接")

    with pytest.raises(ValueError):
        resolve_upload_path("link.txt")


@pytest.mark.parametrize(
    ("filename", "expected"),
    [
        ("a.txt", True),
        ("a.TXT", True),
        ("archive.tar.gz", False),  # 只看最后一段，gz 不在白名单
        ("noext", False),
        ("a.exe", False),
        ("a.txt.exe", False),
    ],
)
def test_allowed_file(filename, expected):
    """扩展名白名单按最后一段、忽略大小写判断。"""
    assert allowed_file(filename) is expected
