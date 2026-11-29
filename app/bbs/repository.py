"""BBS 持久化层：SQLite 版。

相比原来的「整个 posts.json 读进内存再整体写回」，这里用 SQLite 解决三件事：
- 发帖/删帖是单行事务，不再重写整个文件；
- 列表借助 LIMIT/OFFSET 分页，帖子多了也不用全量加载；
- 并发写由数据库串行化，不需要应用层再拿一把锁。

旧数据兼容：若同目录下存在 posts.json 且库里还没有帖子，启动时自动导入，
导入完成后把原文件改名为 posts.json.migrated-<时间戳>（保留，不删除）。
"""

import json
import logging
import os
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import List

from .models import Post

logger = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE IF NOT EXISTS posts (
    id         TEXT PRIMARY KEY,
    title      TEXT NOT NULL,
    content    TEXT NOT NULL,
    ip         TEXT NOT NULL,
    author     TEXT NOT NULL,
    created_at TEXT NOT NULL,
    device     TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_posts_created ON posts (created_at DESC);
"""

INSERT_SQL = (
    "INSERT OR IGNORE INTO posts "
    "(id, title, content, ip, author, created_at, device) "
    "VALUES (?, ?, ?, ?, ?, ?, ?)"
)


class PostRepository:
    """帖子的 SQLite 仓库。

    每个操作使用一条短连接：本地单用户场景下开销可以忽略，
    也避免了「全局连接被多线程共用」这类问题。
    """

    def __init__(self, db_path: str):
        """打开（或初始化）指定路径的数据库，并尝试导入旧 JSON。

        Args:
            db_path: posts.db 的路径。旧 JSON 会被推导为同目录的 posts.json。
        """
        self._db_path = db_path
        self._legacy_json = str(Path(db_path).with_suffix(".json"))

        self._ensure_directory()
        self._init_schema()
        self._import_legacy_json_if_needed()

    # --- 基础设施 -----------------------------------------------------------

    def _connect(self) -> sqlite3.Connection:
        """建一条连接并开启 WAL（读不阻塞写）。"""
        conn = sqlite3.connect(self._db_path, timeout=5.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    def _ensure_directory(self) -> None:
        """确保数据库所在目录存在。"""
        try:
            os.makedirs(os.path.dirname(self._db_path) or ".", exist_ok=True)
        except Exception as e:
            raise RuntimeError(f"无法创建数据目录：{e}")

    def _init_schema(self) -> None:
        """建表建索引，幂等；旧库缺 device 列时补上。

        SQLite 的 ALTER TABLE 只能加列，正好够用：老数据补默认空串，
        模板遇到空串就不显示设备信息。
        """
        try:
            with self._connect() as conn:
                conn.executescript(SCHEMA)
                columns = {
                    row["name"] for row in conn.execute("PRAGMA table_info(posts)")
                }
                if "device" not in columns:
                    conn.execute(
                        "ALTER TABLE posts ADD COLUMN device TEXT NOT NULL DEFAULT ''"
                    )
        except sqlite3.Error as e:
            raise RuntimeError(f"初始化帖子数据库失败：{e}")

    # --- 旧数据迁移 ---------------------------------------------------------

    def _import_legacy_json_if_needed(self) -> None:
        """把同目录的 posts.json 导入数据库，成功后改名留档。"""
        legacy = Path(self._legacy_json)
        if not legacy.exists() or self.count_posts() > 0:
            return

        try:
            rows = json.loads(legacy.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as e:
            logger.warning("旧帖数据无法解析，跳过导入：%s", e)
            return

        posts = []
        for row in rows:
            try:
                posts.append(Post.from_dict(row))
            except (KeyError, TypeError) as e:
                logger.warning("跳过一条字段不全的旧帖：%s", e)

        if not posts:
            return

        try:
            with self._connect() as conn:
                conn.executemany(
                    INSERT_SQL,
                    [
                        (
                            p.id,
                            p.title,
                            p.content,
                            p.ip,
                            p.author,
                            p.timestamp,
                            p.device,
                        )
                        for p in posts
                    ],
                )
        except sqlite3.Error as e:
            raise RuntimeError(f"导入旧帖失败：{e}")

        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        legacy.rename(legacy.with_name(f"{legacy.name}.migrated-{stamp}"))
        logger.info(
            "已把 %d 条旧帖从 %s 导入 %s", len(posts), legacy, self._db_path
        )

    # --- 对外操作 -----------------------------------------------------------

    def list_posts(self, limit: int | None = None, offset: int = 0) -> List[Post]:
        """按时间倒序返回帖子，可限制条数与偏移。"""
        sql = "SELECT * FROM posts ORDER BY created_at DESC, rowid DESC"
        params: tuple = ()
        if limit is not None:
            sql += " LIMIT ? OFFSET ?"
            params = (limit, offset)

        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()

        return [
            Post(
                title=r["title"],
                content=r["content"],
                ip=r["ip"],
                author=r["author"],
                timestamp=r["created_at"],
                post_id=r["id"],
                device=r["device"],
            )
            for r in rows
        ]

    def get_all_posts(self) -> List[Post]:
        """返回全部帖子（兼容旧接口，列表页走 list_posts 分页）。"""
        return self.list_posts()

    def count_posts(self) -> int:
        """帖子总数，用于分页计算。"""
        with self._connect() as conn:
            return int(conn.execute("SELECT COUNT(*) FROM posts").fetchone()[0])

    def add_post(self, post: Post) -> Post:
        """插入一条帖子（单行事务）。"""
        try:
            with self._connect() as conn:
                conn.execute(
                    INSERT_SQL,
                    (
                        post.id,
                        post.title,
                        post.content,
                        post.ip,
                        post.author,
                        post.timestamp,
                        post.device,
                    ),
                )
        except sqlite3.Error as e:
            raise RuntimeError(f"保存帖子失败：{e}")
        return post

    def delete_post(self, post_id: str) -> None:
        """按 ID 删除帖子。

        Args:
            post_id: 帖子唯一标识。

        Raises:
            ValueError: 找不到对应 ID 的帖子。
        """
        try:
            with self._connect() as conn:
                cursor = conn.execute("DELETE FROM posts WHERE id = ?", (post_id,))
                deleted = cursor.rowcount
        except sqlite3.Error as e:
            raise RuntimeError(f"删除帖子失败：{e}")

        if not deleted:
            raise ValueError("帖子不存在或已被删除")
