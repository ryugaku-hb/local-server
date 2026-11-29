"""文件模块的对外出口。

蓝图定义与视图都在 routes.py 里，这里只把 file_bp 暴露给 create_app，
避免 routes.py 反过来 import 本文件造成的循环导入。
"""

from .routes import file_bp

__all__ = ["file_bp"]
