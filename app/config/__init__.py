"""
配置模块初始化

此模块提供 Flask 应用的配置相关功能，包括：
- Config 类：包含所有配置项
- get_runtime_config 函数：获取运行时配置和端口

主要导出：
- Config: 配置类
- get_runtime_config: 运行时配置获取函数
"""

from .config import Config
from .runtime import get_runtime_config

__all__ = [
    "Config",
    "get_runtime_config",
]
