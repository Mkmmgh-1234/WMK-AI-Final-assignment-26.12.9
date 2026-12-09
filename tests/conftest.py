"""pytest 共享夹具。"""
from __future__ import annotations

import pytest

from deepseek_biohub.core.config import DEFAULT_CONFIG, Config, _deep_merge
from deepseek_biohub.core.registry import get_registry
from deepseek_biohub.data.sample import build_sample_records


@pytest.fixture(scope="session", autouse=True)
def _discover_plugins() -> None:
    """确保所有插件已注册。"""
    get_registry().discover()


@pytest.fixture
def make_config(tmp_path):
    """构造使用临时输出目录、快速重试的 Config。"""

    def _make(**overrides: object) -> Config:
        base = {
            "output": {
                "report_dir": str(tmp_path / "reports"),
                "chart_dir": str(tmp_path / "charts"),
            },
            "retry": {"max_attempts": 2, "backoff_seconds": 0.0, "degrade_on_failure": True},
        }
        data = _deep_merge(DEFAULT_CONFIG, base)
        data = _deep_merge(data, overrides)
        return Config(data)

    return _make


@pytest.fixture
def sample_records():
    """内置示例序列（3 条，含 ORF 与 TATAA 基序）。"""
    return build_sample_records()
