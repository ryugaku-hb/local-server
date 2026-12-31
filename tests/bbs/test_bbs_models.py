"""BBS 模型：列表展示用的日期与时间派生字段。"""

from app.bbs.models import Post


def test_post_day_and_time_are_derived_from_timestamp():
    """Post.day 取日期、Post.time 取到分钟，供时间线分组与显示。"""
    post = Post(
        title="标题",
        content="内容",
        ip="127.0.0.1",
        author="刘学",
        timestamp="2026-11-30 13:45:38",
    )

    assert post.day == "2026-11-30"
    assert post.time == "13:45"
