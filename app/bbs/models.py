"""
BBS 模块数据模型

此模块定义了 BBS（公告板系统）的数据结构和持久化逻辑：
- Post: 单个帖子类
- PostModel: 帖子管理类，支持 CRUD 操作

数据存储在 JSON 文件中，支持并发访问的基本保护。
"""

import json
import logging
import os
import shutil
import threading
from datetime import datetime
from typing import List
from uuid import uuid4

from app.config import Config

logger = logging.getLogger(__name__)


class Post:
    """封装单个帖子的数据类

    包含帖子的所有字段：标题、内容、作者、IP 地址和时间戳。
    提供字典转换和访问方法。
    """

    def __init__(
        self,
        title: str,
        content: str,
        ip: str,
        author: str,
        timestamp: str | None = None,
        post_id: str | None = None,
    ):
        """初始化一个新的 Post 实例。

        Args:
            title (str): 帖子标题。
            content (str): 帖子内容。
            ip (str): 发布者 IP 地址。
            author (str): 作者名称。
            timestamp (str, optional): 帖子发布时间戳，格式 "YYYY-MM-DD HH:MM:SS"。 默认使用当前时间。
            post_id (str, optional): 帖子唯一标识。新建时自动生成随机 ID；
                从旧数据文件加载时按原值恢复，保证跨重启稳定。
        """
        self.id = post_id or uuid4().hex
        self.title = title
        self.content = content
        self.ip = ip
        self.author = author
        self.timestamp = timestamp or datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def to_dict(self) -> dict:
        """将帖子转换为字典格式，用于 JSON 序列化。

        Returns:
            dict: 包含帖子 ID、标题、内容、IP、作者和时间戳的字典。
        """
        return {
            "id": self.id,
            "title": self.title,
            "content": self.content,
            "ip": self.ip,
            "author": self.author,
            "timestamp": self.timestamp,
        }

    def __getitem__(self, key: str):
        """允许通过键访问帖子字段，如字典一样。

        Args:
            key (str): 字段名，例如 "title"。

        Returns:
            Any: 对应字段的值。

        Raises:
            KeyError: 如果字段不存在。
        """
        return self.to_dict()[key]

    @classmethod
    def from_dict(cls, data: dict) -> "Post":
        """从字典创建 Post 实例。

        Args:
            data (dict): 包含帖子信息的字典。

        Returns:
            Post: 创建好的 Post 实例。
        """
        return cls(
            title=data["title"],
            content=data["content"],
            ip=data["ip"],
            author=data["author"],
            timestamp=data.get("timestamp"),
            post_id=data.get("id"),
        )


class PostModel:
    """帖子数据管理模型类

    负责帖子的创建、读取、删除操作，以及数据持久化。
    使用 JSON 文件存储，支持基本的并发访问保护。
    """

    def __init__(self, filepath: str = Config.BBS_DATA_FILE):
        """初始化 PostModel，自动加载已有帖子数据。

        Args:
            filepath (str): 帖子数据保存路径，默认为 Config.BBS_DATA_FILE。
        """
        self._posts: List[Post] = []
        self._filepath = filepath
        self._lock = threading.Lock()  # 用于保护并发访问

        self._ensure_directory()
        self._load_posts()

    def _ensure_directory(self) -> None:
        """确保帖子保存目录存在，若不存在则创建。"""
        try:
            os.makedirs(os.path.dirname(self._filepath), exist_ok=True)
        except Exception as e:
            raise RuntimeError(f"无法创建数据目录：{e}")

    def _load_posts(self) -> None:
        """从 JSON 文件加载帖子数据。

        如果文件不存在，使用空列表初始化；如果文件损坏，先备份一份再重置，
        避免下一次写入把原本可能还能手工修复的数据覆盖掉。
        """
        legacy_without_id = False

        # 检查帖子数据文件是否存在
        if os.path.exists(self._filepath):
            try:
                with open(self._filepath, "r", encoding="utf-8") as f:
                    # 从文件中读取 JSON → 转换为 Python 对象
                    data = json.load(f)
                    # 将字典恢复为 Post 对象列表
                    self._posts = [Post.from_dict(d) for d in data]
                    # 旧版本数据没有 id 字段，需要补发并回写（见下方）
                    legacy_without_id = any(
                        isinstance(d, dict) and not d.get("id") for d in data
                    )
            # JSONDecodeError: JSON 格式损坏（文件被手动改坏、写入中断）
            # KeyError / TypeError: 字段缺失或结构不是预期的字典
            except (json.JSONDecodeError, KeyError, TypeError) as e:
                backup_path = self._backup_corrupt_file()
                logger.warning(
                    "帖子数据文件损坏，已备份到 %s 并重置为空列表。错误：%s",
                    backup_path,
                    e,
                )
                self._posts = []
            # 兜底异常
            except Exception as e:
                raise RuntimeError(f"加载帖子数据失败：{e}")

        # 为旧数据补齐 ID 后立即落盘，否则每次重启都会重新生成一批新 ID
        if legacy_without_id:
            logger.info("检测到旧版帖子数据缺少 ID，正在补发并回写。")
            self._save_posts()

    def _backup_corrupt_file(self) -> str:
        """把损坏的帖子数据文件复制一份带时间戳的副本。

        Returns:
            str: 备份文件路径。
        """
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        backup_path = f"{self._filepath}.corrupt-{stamp}"
        shutil.copy2(self._filepath, backup_path)
        return backup_path

    def _save_posts(self) -> None:
        """将当前帖子列表保存到 JSON 文件中。

        使用线程锁保护并发写入操作。
        """
        try:
            with open(self._filepath, "w", encoding="utf-8") as f:
                # 将帖子对象列表序列化为 JSON 并写入文件
                # json.dump(obj, file) 写入文件
                json.dump(
                    # 要序列化并写入文件的数据对象
                    # 这里是一个列表，每个元素都是 post.to_dict() 返回的字典
                    # 之所以必须是 dict / list，是因为 JSON 只能表示基础数据结构
                    # 将每个 Post 对象转换为可序列化的字典
                    [post.to_dict() for post in self._posts],
                    f,  # 文件对象（必须是以写模式打开的 file-like 对象），json.dump 会直接把序列化后的 JSON 文本写入该文件
                    ensure_ascii=False,  # 允许直接写入中文等非 ASCII 字符，True 会把中文转成 \u4e2d\u6587 形式
                    indent=2,  # 使用 2 个空格缩进，使 JSON 文件更易读
                )
        except Exception as e:
            raise RuntimeError(f"保存帖子数据失败：{e}")

    def get_all_posts(self) -> List[Post]:
        """获取所有帖子，按时间倒序返回。

        Returns:
            List[Post]: 所有帖子组成的列表，最新的帖子在前面。
        """
        with self._lock:
            # 倒序返回，最新的帖子在前面
            return self._posts[::-1]

    def create_post(self, title: str, content: str, ip: str, author: str) -> Post:
        """创建一个新帖子并保存到文件。

        Args:
            title (str): 帖子标题。
            content (str): 帖子内容。
            ip (str): 发布者 IP。
            author (str): 作者名。

        Returns:
            Post: 新创建的帖子实例。

        Raises:
            ValueError: 如果输入参数无效。
        """
        if not title or not content:
            raise ValueError("标题和内容不能为空")

        post = Post(title, content, ip, author)
        with self._lock:
            self._posts.append(post)
            self._save_posts()
        return post

    def delete_post(self, post_id: str) -> None:
        """按帖子 ID 删除。

        ID 来自列表渲染时的实际数据，不依赖位置，因此并发增删时不会删错帖。

        Args:
            post_id (str): 目标帖子的唯一标识。

        Raises:
            ValueError: 找不到对应 ID 的帖子。
        """
        with self._lock:
            for index, post in enumerate(self._posts):
                if post.id == post_id:
                    self._posts.pop(index)
                    self._save_posts()
                    return

            raise ValueError("帖子不存在或已被删除")
