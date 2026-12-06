"""配置模块的对外出口：Config 与 get_runtime_config。"""

from .config import Config
from .runtime import get_runtime_config

__all__ = [
    "Config",
    "get_runtime_config",
]
