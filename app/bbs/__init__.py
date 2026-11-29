"""BBS 模块的对外出口。

蓝图定义与视图都在 routes.py 里，这里只把 bbs_bp 暴露给 create_app。
"""

from .routes import bbs_bp

__all__ = ["bbs_bp"]
