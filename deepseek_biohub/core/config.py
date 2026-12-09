"""配置加载与访问。

配置来源优先级：命令行 / 环境变量 > config.yaml > 内置默认值。
内置默认值保证在 config.yaml 缺失时也能离线运行。
"""
from __future__ import annotations

import os
from copy import deepcopy
from pathlib import Path
from typing import Any

import yaml

# 仓库根目录（config.yaml 所在位置）
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config.yaml"

# 内置默认配置（与 config.yaml 保持一致，作为兜底）
DEFAULT_CONFIG: dict[str, Any] = {
    "app": {"name": "DeepSeekBioHub", "version": "0.1.0", "language": "zh"},
    "validation": {
        "strict_schema": True,
        "numeric_ranges": {
            "gc_content": [0.0, 1.0],
            "frequency": [0.0, 1.0],
            "count": [0, 1_000_000_000],
            "length": [0, 1_000_000_000],
        },
    },
    "retry": {"max_attempts": 3, "backoff_seconds": 0.2, "degrade_on_failure": True},
    "plugins": {
        "default_k": 3,
        "orf_min_length": 90,
        "orf_start_codons": ["ATG"],
        "orf_stop_codons": ["TAA", "TAG", "TGA"],
        "motif_window": 100,
    },
    "nl": {"engine": "rule-based"},
    "output": {
        "report_dir": "output/reports",
        "chart_dir": "output/charts",
        "chart_formats": ["png", "html"],
        "report_formats": ["markdown", "html"],
    },
    "viz": {
        "palette": ["#4C78A8", "#F58518", "#54A24B", "#E45756", "#72B7B2", "#B279A2"],
        "dpi": 150,
    },
}


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """递归合并配置字典，override 优先。"""
    result = deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


class Config:
    """对配置字典的轻量封装，支持点分路径访问。"""

    def __init__(self, data: dict[str, Any]) -> None:
        self._data = data

    @classmethod
    def load(cls, path: str | Path | None = None) -> "Config":
        """加载配置：内置默认值 <- config.yaml <- 环境变量。"""
        data = deepcopy(DEFAULT_CONFIG)
        config_path = Path(path) if path else DEFAULT_CONFIG_PATH
        if config_path.exists():
            with open(config_path, "r", encoding="utf-8") as fh:
                file_data = yaml.safe_load(fh) or {}
            data = _deep_merge(data, file_data)

        # 环境变量覆盖示例：DEEPSEEK_API_KEY 注入 LLM 配置（优先于配置文件）
        api_key = os.environ.get("DEEPSEEK_API_KEY")
        if api_key:
            data.setdefault("nl", {}).setdefault("llm", {})["api_key"] = api_key
        return cls(data)

    def get(self, dotted: str, default: Any = None) -> Any:
        """按点分路径读取配置，例如 ``get("retry.max_attempts")``。"""
        node: Any = self._data
        for part in dotted.split("."):
            if not isinstance(node, dict) or part not in node:
                return default
            node = node[part]
        return node

    def as_dict(self) -> dict[str, Any]:
        """返回配置的深拷贝。"""
        return deepcopy(self._data)

    # ---- 常用快捷访问 ----
    @property
    def retry(self) -> dict[str, Any]:
        return self._data["retry"]

    @property
    def validation(self) -> dict[str, Any]:
        return self._data["validation"]

    @property
    def output(self) -> dict[str, Any]:
        return self._data["output"]

    @property
    def viz(self) -> dict[str, Any]:
        return self._data["viz"]

    @property
    def plugins(self) -> dict[str, Any]:
        return self._data["plugins"]
