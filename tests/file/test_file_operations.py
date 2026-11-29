"""文件落盘的并发正确性：同名抢占用原子创建，不会互相覆盖。"""

from concurrent.futures import ThreadPoolExecutor
from io import BytesIO

from werkzeug.datastructures import FileStorage

from app.file.file_operations import save_file


def test_concurrent_same_name_uploads_never_overwrite(upload_dir):
    """16 个同名并发上传：应落下 16 个文件，内容各不相同，没有谁被覆盖。"""
    payloads = [f"value-{index}".encode() for index in range(16)]

    def upload(payload):
        return save_file(FileStorage(stream=BytesIO(payload), filename="race.txt"))

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(upload, payloads))

    assert all(result.success for result in results)
    names = sorted(path.name for path in upload_dir.iterdir())
    assert len(names) == 16
    assert "race.txt" in names and "race(15).txt" in names
    assert sorted(path.read_bytes() for path in upload_dir.iterdir()) == sorted(payloads)
