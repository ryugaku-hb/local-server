"""BBS 数据模型：只有 Post 一个数据类。

持久化（SQLite 读写、旧 JSON 导入）在 repository.py，
业务规则（长度校验、默认署名）在 service.py。
"""

from datetime import datetime
from uuid import uuid4


class Post:
    """单个帖子。

    属性与 posts 表一一对应；timestamp 落库时写进 created_at 列。
    """

    def __init__(
        self,
        title: str,
        content: str,
        ip: str,
        author: str,
        timestamp: str | None = None,
        post_id: str | None = None,
        device: str = "",
        pinned: bool = False,
    ):
        """初始化一个帖子。

        Args:
            title: 标题。
            content: 正文。
            ip: 发布者 IP。
            author: 作者名。
            timestamp: 发布时间，默认取当前时间。
            post_id: 唯一标识。新建时随机生成；从旧数据加载时按原值恢复，
                保证跨重启稳定（删帖依赖它，不能靠列表位置）。
            device: 发帖时访问页面的设备描述，例如 "macOS · Chrome"。
                旧帖没有这一项，留空时页面不显示。
            pinned: 是否置顶；置顶的帖子排在列表最前面。
        """
        self.id = post_id or uuid4().hex
        self.title = title
        self.content = content
        self.ip = ip
        self.author = author
        self.device = device
        self.pinned = pinned
        self.timestamp = timestamp or datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    @property
    def day(self) -> str:
        """发布时间所在的日期（YYYY-MM-DD），列表按天分组用。"""
        return self.timestamp[:10]

    @property
    def time(self) -> str:
        """发布时间中的 HH:MM，列表里只展示到分钟。"""
        return self.timestamp[11:16]

    def to_dict(self) -> dict:
        """转成可直接 JSON 序列化的字典。"""
        return {
            "id": self.id,
            "title": self.title,
            "content": self.content,
            "ip": self.ip,
            "author": self.author,
            "timestamp": self.timestamp,
            "device": self.device,
            "pinned": self.pinned,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Post":
        """从 JSON 反序列化的字典恢复帖子。

        Args:
            data: 含 title / content / ip / author 的字典，id、timestamp、
                device 与 pinned 可缺省。
        """
        return cls(
            title=data["title"],
            content=data["content"],
            ip=data["ip"],
            author=data["author"],
            timestamp=data.get("timestamp"),
            post_id=data.get("id"),
            device=data.get("device", ""),
            pinned=bool(data.get("pinned", False)),
        )
