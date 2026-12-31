"""BBS 搜索与置顶测试。"""

from app.bbs.repository import PostRepository


def _repo(app) -> PostRepository:
    """用应用配置里的数据文件开一个仓库。"""
    return PostRepository(app.config["BBS_DB_FILE"])


def test_search_filters_by_title_and_content(client):
    """搜索匹配标题与正文，未命中的帖子不出现。"""
    client.post("/bbs/new", data={"title": "部署说明", "content": "nginx 配置", "author": "甲"})
    client.post("/bbs/new", data={"title": "随手记", "content": "今天天气不错", "author": "乙"})

    html = client.get("/bbs/?q=nginx").get_data(as_text=True)

    assert "部署说明" in html
    assert "随手记" not in html


def test_search_matches_author(client):
    """署名也参与匹配。"""
    client.post("/bbs/new", data={"title": "甲写的", "content": "c", "author": "alice"})
    client.post("/bbs/new", data={"title": "乙写的", "content": "c", "author": "bob"})

    html = client.get("/bbs/?q=alice").get_data(as_text=True)

    assert "甲写的" in html
    assert "乙写的" not in html


def test_pinned_post_sorts_first(client, app):
    """置顶的帖子排在最前面，即使它是更早发布的。"""
    client.post("/bbs/new", data={"title": "早", "content": "c", "author": "甲"})
    client.post("/bbs/new", data={"title": "晚", "content": "c", "author": "乙"})
    early = next(p for p in _repo(app).get_all_posts() if p.title == "早")

    client.post(f"/bbs/pin/{early.id}", data={"pinned": "1"})

    titles = [p.title for p in _repo(app).get_all_posts()]
    assert titles == ["早", "晚"]


def test_unpin_restores_time_order(client, app):
    """取消置顶后回到按时间倒序。"""
    client.post("/bbs/new", data={"title": "早", "content": "c", "author": "甲"})
    client.post("/bbs/new", data={"title": "晚", "content": "c", "author": "乙"})
    early = next(p for p in _repo(app).get_all_posts() if p.title == "早")

    client.post(f"/bbs/pin/{early.id}", data={"pinned": "1"})
    client.post(f"/bbs/pin/{early.id}", data={"pinned": "0"})

    assert [p.title for p in _repo(app).get_all_posts()] == ["晚", "早"]


def test_pin_unknown_post_redirects(client):
    """置顶不存在的 ID 只给提示，不返回 500。"""
    assert client.post("/bbs/pin/" + "0" * 32, data={"pinned": "1"}).status_code == 302


def test_old_database_gets_pinned_column(tmp_path):
    """旧库没有 pinned 列时自动补列，老帖子按未置顶处理。"""
    import sqlite3

    db_file = tmp_path / "old.db"
    conn = sqlite3.connect(db_file)
    conn.executescript(
        "CREATE TABLE posts (id TEXT PRIMARY KEY, title TEXT NOT NULL,"
        " content TEXT NOT NULL, ip TEXT NOT NULL, author TEXT NOT NULL,"
        " created_at TEXT NOT NULL);"
        "INSERT INTO posts VALUES ('a', 't', 'c', '127.0.0.1', '甲', '2026-01-01 00:00:00');"
    )
    conn.commit()
    conn.close()

    posts = PostRepository(str(db_file)).get_all_posts()

    assert len(posts) == 1 and posts[0].pinned is False
