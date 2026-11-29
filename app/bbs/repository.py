"""BBS 持久化层：负责 posts.json 的读写、并发保护与损坏兜底。

这一层不感知 HTTP，也不做业务判断（长度、默认作者等），只回答
「文件里现在有哪些帖子」和「把这份列表写回去」。

设计要点：
- 路径由调用方显式传入，不再直接读全局 Config，便于测试替换；
- 写入先写临时文件再 os.replace，进程被中断也不会留下半截 JSON；
- 读盘遇到损坏先备份再重置为空，避免下一次写入把还能手工修复的数据覆盖掉。
"""

import json
import logging
import os
import shutil
import threading
from datetime import datetime
from typing import List

from .models import Post

logger = logging.getLogger(__name__)


class PostRepository:
    """帖子的 JSON 仓库。

    单实例在多线程下安全：读与写都在同一把锁里完成。
    """

    def __init__(self, filepath: str):
        """打开（或初始化）指定路径的帖子数据。

        Args:
            filepath: posts.json 的路径。
        """
        self._filepath = filepath
        self._posts: List[Post] = []
        self._lock = threading.Lock()

        self._ensure_directory()
        self._load()

    # --- 读盘与写盘 ---------------------------------------------------------

    def _ensure_directory(self) -> None:
        """确保数据文件所在目录存在。"""
        try:
            os.makedirs(os.path.dirname(self._filepath) or ".", exist_ok=True)
        except Exception as e:
            raise RuntimeError(f"无法创建数据目录：{e}")

    def _load(self) -> None:
        """从 JSON 加载帖子，必要时做损坏备份与旧数据补 ID。"""
        legacy_without_id = False

        if os.path.exists(self._filepath):
            try:
                with open(self._filepath, "r", encoding="utf-8") as f:
                    data = json.load(f)

                self._posts = [Post.from_dict(d) for d in data]
                # 旧版数据没有 id 字段，标记出来待会儿补发并回写
                legacy_without_id = any(
                    isinstance(d, dict) and not d.get("id") for d in data
                )
            except (json.JSONDecodeError, KeyError, TypeError) as e:
                backup_path = self._backup_corrupt_file()
                logger.warning(
                    "帖子数据文件损坏，已备份到 %s 并重置为空列表。错误：%s",
                    backup_path,
                    e,
                )
                self._posts = []
            except Exception as e:
                raise RuntimeError(f"加载帖子数据失败：{e}")

        if legacy_without_id:
            # 必须立即落盘，否则每次重启都会重新生成一批新 ID
            logger.info("检测到旧版帖子数据缺少 ID，正在补发并回写。")
            self._write()

    def _backup_corrupt_file(self) -> str:
        """把损坏的数据文件复制成带时间戳的副本，返回副本路径。"""
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        backup_path = f"{self._filepath}.corrupt-{stamp}"
        shutil.copy2(self._filepath, backup_path)
        return backup_path

    def _write(self) -> None:
        """把当前列表写回 JSON。

        先写 <path>.tmp 再 os.replace：即使进程在写入中途被杀掉，
        原文件也仍是上一次的完整内容，不会变成半截 JSON。
        """
        tmp_path = f"{self._filepath}.tmp"
        try:
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(
                    [post.to_dict() for post in self._posts],
                    f,
                    ensure_ascii=False,
                    indent=2,
                )
            os.replace(tmp_path, self._filepath)
        except Exception as e:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
            raise RuntimeError(f"保存帖子数据失败：{e}")

    # --- 对外操作 -----------------------------------------------------------

    def get_all_posts(self) -> List[Post]:
        """返回全部帖子，最新的在前。"""
        with self._lock:
            return self._posts[::-1]

    def add_post(self, post: Post) -> Post:
        """把已构造好的帖子追加到列表并落盘。"""
        with self._lock:
            self._posts.append(post)
            self._write()
        return post

    def delete_post(self, post_id: str) -> None:
        """按 ID 删除帖子。

        Args:
            post_id: 帖子唯一标识。

        Raises:
            ValueError: 找不到对应 ID 的帖子。
        """
        with self._lock:
            for index, post in enumerate(self._posts):
                if post.id == post_id:
                    self._posts.pop(index)
                    self._write()
                    return

        raise ValueError("帖子不存在或已被删除")
