"""配置校验的测试：调试模式与对外监听不能同时开启。"""

import pytest

from app.config import Config


def test_debug_with_remote_host_is_rejected(monkeypatch):
    """DEBUG=True 且监听 0.0.0.0 时必须拒绝启动，避免调试器暴露。"""
    monkeypatch.setattr(Config, "DEBUG", True)
    monkeypatch.setattr(Config, "HOST", "0.0.0.0")

    with pytest.raises(ValueError, match="不允许监听"):
        Config.validate()


@pytest.mark.parametrize("host", ["127.0.0.1", "localhost"])
def test_debug_with_local_host_is_allowed(monkeypatch, host):
    """只监听本机时允许开启调试模式。"""
    monkeypatch.setattr(Config, "DEBUG", True)
    monkeypatch.setattr(Config, "HOST", host)

    Config.validate()  # 不应抛异常


def test_remote_host_without_debug_is_allowed(monkeypatch):
    """局域网共享且关闭调试模式是允许的组合。"""
    monkeypatch.setattr(Config, "DEBUG", False)
    monkeypatch.setattr(Config, "HOST", "0.0.0.0")

    Config.validate()
