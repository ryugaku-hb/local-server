"""发帖设备的测试：UA 解析、按 UA 落库、旧库加列迁移。"""

import sqlite3

import pytest

from app.bbs.device import describe_device
from app.bbs.repository import PostRepository

MAC_CHROME = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36"
)
IPHONE_SAFARI = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/18.1 Mobile/15E148 Safari/604.1"
)
WINDOWS_EDGE = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36 Edg/142.0.0.0"
)


@pytest.mark.parametrize(
    ("user_agent", "expected"),
    [
        (MAC_CHROME, "macOS · Chrome 142"),
        (IPHONE_SAFARI, "iPhone · Safari 18.1"),
        # Chrome 的 UA 里含 safari、Edge 的 UA 里含 chrome，顺序错了会认错
        (WINDOWS_EDGE, "Windows · Edge 142"),
        ("curl/8.7.1", "未知设备"),
        ("", "未知设备"),
    ],
)
def test_describe_device(user_agent, expected):
    """按 UA 关键字先设备后浏览器，认不出时回退到「未知设备」。"""
    assert describe_device(user_agent) == expected


def test_post_records_device_from_user_agent(client, app):
    """发帖时把 UA 压成短标签落库，并在列表里展示。"""
    client.post(
        "/bbs/new",
        data={"title": "来自 iPhone", "content": "c", "author": "t"},
        headers={"User-Agent": IPHONE_SAFARI},
    )

    post = next(
        p for p in PostRepository(app.config["BBS_DB_FILE"]).get_all_posts()
        if p.title == "来自 iPhone"
    )
    assert post.device == "iPhone · Safari 18.1"

    html = client.get("/bbs/").get_data(as_text=True)
    assert "iPhone · Safari 18.1" in html
    assert 'class="tl-tag"' in html


def test_old_database_gains_device_column(tmp_path):
    """旧库没有 device 列：打开后补列，老帖子以空值读出、页面不显示设备。"""
    db_path = tmp_path / "posts.db"
    conn = sqlite3.connect(db_path)
    conn.executescript(
        """
        CREATE TABLE posts (
            id TEXT PRIMARY KEY, title TEXT NOT NULL, content TEXT NOT NULL,
            ip TEXT NOT NULL, author TEXT NOT NULL, created_at TEXT NOT NULL
        );
        """
    )
    conn.execute(
        "INSERT INTO posts VALUES ('old', '旧帖', '内容', '1.2.3.4', '老用户', '2026-01-01')"
    )
    conn.commit()
    conn.close()

    repo = PostRepository(str(db_path))

    assert [p.device for p in repo.get_all_posts()] == [""]
    assert repo.count_posts() == 1
