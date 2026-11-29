"""BBS 视图层测试：转义只发生一次、按 ID 删除、页面可渲染。"""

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
    response = client.post(
        "/bbs/delete/" + "0" * 32, headers={"X-Requested-With": "fetch"}
    )

    assert response.status_code == 404
    assert response.get_json()["error"]
