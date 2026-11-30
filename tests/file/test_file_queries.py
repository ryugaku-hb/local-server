"""文件列表查询：搜索、类型筛选、排序与分页。"""

from app.file.utils import query_files


def test_query_files_filters_keyword_and_type(upload_dir):
    """关键词大小写不敏感，类型按粗分类收拢。"""
    (upload_dir / "Alpha.PDF").write_bytes(b"x" * 30)
    (upload_dir / "alpha.png").write_bytes(b"x" * 10)
    (upload_dir / "beta.txt").write_text("x", encoding="utf-8")

    listing = query_files(query="ALPHA", file_type="doc")

    assert listing.total == 1
    assert listing.files == ["Alpha.PDF"]
    assert listing.query == "ALPHA"
    assert listing.file_type == "doc"


def test_query_files_sorts_by_size_and_name(upload_dir):
    """大小排序按字节数，文件名排序忽略大小写。"""
    (upload_dir / "small.txt").write_bytes(b"x")
    (upload_dir / "large.txt").write_bytes(b"x" * 100)
    (upload_dir / "medium.txt").write_bytes(b"x" * 10)

    assert query_files(sort="size_desc").files == ["large.txt", "medium.txt", "small.txt"]
    assert query_files(sort="size_asc").files == ["small.txt", "medium.txt", "large.txt"]
    assert query_files(sort="name").files == ["large.txt", "medium.txt", "small.txt"]


def test_query_files_paginates_and_clamps_page(upload_dir):
    """每页 20 条；页码越界会夹到最后一页，空结果保持第 1 页。"""
    for index in range(21):
        (upload_dir / f"{index:02}.txt").write_text("x", encoding="utf-8")

    second = query_files(sort="name", page=2)

    assert second.total == 21
    assert second.pages == 2
    assert second.page == 2
    assert second.files == ["20.txt"]
    assert query_files(sort="name", page=99).page == 2

    empty = query_files(query="没有这个文件")
    assert empty.total == 0
    assert empty.page == 1
    assert empty.pages == 1
