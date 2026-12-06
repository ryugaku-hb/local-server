"""BBS 视图层测试：转义只发生一次、按 ID 删除、页面可渲染。"""

from datetime import datetime, timedelta

from app.bbs.models import Post
from app.bbs.repository import PostRepository


def test_post_markup_is_escaped_exactly_once(client, app):
    """帖子里的尖括号应被 Jinja 转义一次，而不是被转义两次。"""
    client.post("/bbs/new", data={"title": "a<b>c", "content": "x<y", "author": "t"})

    html = client.get("/bbs/").get_data(as_text=True)

    assert "a&lt;b&gt;c" in html
    assert "a&amp;lt;" not in html


def test_delete_route_uses_post_id(client, app):
    """模板里的删除链接带的是帖子 ID，删掉的是目标那条。"""
    client.post("/bbs/new", data={"title": "第一", "content": "c1", "author": "t"})
    client.post("/bbs/new", data={"title": "第二", "content": "c2", "author": "t"})

    data_file = app.config["BBS_DB_FILE"]
    target = next(p for p in PostRepository(data_file).get_all_posts() if p.title == "第一")

    client.post(f"/bbs/delete/{target.id}")

    # 重新加载，避免读到删除前构造的实例里的旧内存副本
    remaining = [p.title for p in PostRepository(data_file).get_all_posts()]
    assert remaining == ["第二"]


def test_delete_unknown_id_redirects_without_crash(client):
    """删不存在的 ID 只给提示，不返回 500。"""
    response = client.post("/bbs/delete/" + "0" * 32)
    assert response.status_code == 302


def test_bbs_page_renders(client):
    """BBS 首页能正常渲染（保证工厂装配没坏）。"""
    assert client.get("/bbs/").status_code == 200


FRAGMENT_HEADERS = {"X-Requested-With": "fetch"}


def test_new_post_returns_fragment_for_inline_refresh(client):
    """带局部刷新头时只回帖子区片段，不再整页重定向。"""
    response = client.post(
        "/bbs/new",
        data={"title": "局部发布", "content": "不该跳页", "author": "t"},
        headers=FRAGMENT_HEADERS,
    )

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert '<div class="post-area" id="post-area">' in html
    assert "局部发布" in html
    # 片段里不能混进整页骨架，否则前端替换会出现嵌套的 html/body
    assert "<html" not in html and "<body" not in html


def test_invalid_post_returns_json_error_for_inline_refresh(client):
    """校验失败时回 400 + JSON，前端就地显示，不靠 flash。"""
    response = client.post(
        "/bbs/new",
        data={"title": "   ", "content": "c", "author": "t"},
        headers=FRAGMENT_HEADERS,
    )

    assert response.status_code == 400
    assert response.get_json()["error"]


def test_delete_returns_fragment_for_inline_refresh(client, app):
    """带局部刷新头时删除只回帖子区片段，并停在原页。"""
    client.post("/bbs/new", data={"title": "要删的", "content": "c", "author": "t"})
    data_file = app.config["BBS_DB_FILE"]
    target = next(
        p for p in PostRepository(data_file).get_all_posts() if p.title == "要删的"
    )

    response = client.post(
        f"/bbs/delete/{target.id}",
        query_string={"page": 1},
        headers={"X-Requested-With": "fetch"},
    )

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert '<div class="post-area" id="post-area">' in html
    assert "要删的" not in html
    assert "<html" not in html


def test_delete_unknown_id_returns_json_for_inline_refresh(client):
    """局部刷新下删不存在的帖子回 404 JSON，前端可就地提示。"""
    response = client.post(
        "/bbs/delete/" + "0" * 32, headers={"X-Requested-With": "fetch"}
    )

    assert response.status_code == 404
    assert response.get_json()["error"]


def test_timeline_groups_posts_by_day_and_keeps_descending_order(client, app):
    """时间线先按天分组，且今天的帖子排在昨天前面。"""
    repo = PostRepository(app.config["BBS_DB_FILE"])
    today = datetime.now()
    yesterday = today - timedelta(days=1)

    repo.add_post(
        Post(
            "今天的第一条",
            "c1",
            "127.0.0.1",
            "刘学",
            timestamp=today.strftime("%Y-%m-%d 09:00:00"),
            device="macOS · Chrome 142",
        )
    )
    repo.add_post(
        Post(
            "今天的第二条",
            "c2",
            "127.0.0.1",
            "刘学",
            timestamp=today.strftime("%Y-%m-%d 13:45:00"),
        )
    )
    repo.add_post(
        Post(
            "昨天的帖子",
            "c3",
            "127.0.0.1",
            "刘学",
            timestamp=yesterday.strftime("%Y-%m-%d 20:00:00"),
        )
    )

    html = client.get("/bbs/").get_data(as_text=True)

    assert '<div class="feed-day">' in html
    assert "今天" in html
    assert "2 条更新" in html
    assert f"{yesterday.month}月{yesterday.day}日" in html
    assert "1 条更新" in html
    assert '<span class="tl-avatar">刘</span>' in html
    # 时间倒序：13:45 排在 09:00 前面
    assert html.index("今天的第二条") < html.index("今天的第一条")
    assert html.index("今天的第一条") < html.index("昨天的帖子")
