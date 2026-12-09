"""多插件串联管线。

每个步骤可把上游步骤的输出（经点分路径）绑定为自身插件的输入参数，
从而实现数据流串联（例如 ORF 查找 -> k-mer 分析）。每个步骤执行：
输入校验 -> 插件计算 -> 结果校验，并用重试/降级策略包裹。
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Mapping

from .config import Config
from .registry import PluginRegistry, get_registry
from .retry import run_with_retry
from .schema import PluginResult
from .validator import validate_result


@dataclass
class PipelineStep:
    """管线中的一个执行步骤。

    - plugin:    插件名（须已在注册表中）
    - params:    静态参数
    - input_map: 参数名 -> 上游绑定 {"from": 步骤索引, "path": "orf_sequences"}
    - label:     步骤说明（用于报告展示）
    """

    plugin: str
    params: dict[str, Any] = field(default_factory=dict)
    input_map: dict[str, dict[str, Any]] = field(default_factory=dict)
    label: str = ""

    @classmethod
    def of(cls, plugin: str, params: dict[str, Any] | None = None,
           input_map: dict[str, dict[str, Any]] | None = None, label: str = "") -> "PipelineStep":
        return cls(plugin=plugin, params=params or {}, input_map=input_map or {}, label=label)


@dataclass
class StepRecord:
    """单个步骤的执行记录。"""

    index: int
    plugin: str
    label: str
    params: dict[str, Any]
    input_map: dict[str, dict[str, Any]]
    result: PluginResult
    attempts: int
    elapsed_ms: float

    @property
    def ok(self) -> bool:
        return self.result.ok


@dataclass
class PipelineResult:
    """管线执行结果汇总。"""

    steps: list[StepRecord]
    success: bool

    @property
    def ok(self) -> bool:
        return self.success


def _resolve_path(data: Any, path: str) -> Any:
    """按点分路径读取嵌套结构，例如 ``"orf_sequences"`` 或 ``"summary.mean_gc"``。"""
    node = data
    for part in path.split("."):
        node = node[part]
    return node


class Pipeline:
    """串联多个插件，并处理参数绑定、校验与重试/降级。"""

    def __init__(
        self,
        config: Config,
        registry: PluginRegistry | None = None,
    ) -> None:
        self._config = config
        self._registry = registry or get_registry()
        self._steps: list[PipelineStep] = []

    def add_step(self, step: PipelineStep) -> "Pipeline":
        """追加一个执行步骤（返回 self 以支持链式调用）。"""
        self._steps.append(step)
        return self

    def add(self, plugin: str, params: dict[str, Any] | None = None,
            input_map: dict[str, dict[str, Any]] | None = None, label: str = "") -> "Pipeline":
        """便捷追加步骤。"""
        return self.add_step(PipelineStep.of(plugin, params, input_map, label))

    def run(self) -> PipelineResult:
        """依次执行所有步骤，返回汇总结果。"""
        max_attempts = int(self._config.get("retry.max_attempts", 3))
        backoff = float(self._config.get("retry.backoff_seconds", 0.2))
        degrade = bool(self._config.get("retry.degrade_on_failure", True))
        numeric_ranges = self._config.get("validation.numeric_ranges", {}) or {}
        strict = bool(self._config.get("validation.strict_schema", True))

        records: list[StepRecord] = []
        for index, step in enumerate(self._steps):
            params = dict(step.params)
            # 解析上游绑定；绑定错误直接标记该步骤失败（无需重试）
            binding_error: str | None = None
            for param, binding in step.input_map.items():
                try:
                    source = records[binding["from"]]
                    params[param] = _resolve_path(source.result.data, binding["path"])
                except Exception as exc:  # noqa: BLE001 —— 绑定失败给出明确说明
                    binding_error = (
                        f"参数绑定失败 {param} ← step{binding.get('from')}.{binding.get('path')}：{exc}"
                    )
                    break
            if binding_error is not None:
                records.append(
                    StepRecord(
                        index=index,
                        plugin=step.plugin,
                        label=step.label,
                        params=params,
                        input_map=dict(step.input_map),
                        result=PluginResult.failure(binding_error, degraded=True),
                        attempts=1,
                        elapsed_ms=0.0,
                    )
                )
                continue

            plugin_cls = self._registry.get(step.plugin)
            plugin = plugin_cls()
            attempts_counter = {"n": 1}

            def attempt() -> PluginResult:
                plugin.validate_input(params)
                result = plugin.run(**params)
                if not result.ok:
                    raise RuntimeError(result.error or f"插件 {step.plugin} 返回失败")
                if strict:
                    validate_result(result.data, plugin_cls.output_schema, numeric_ranges)
                return result

            def degrade(exc: Exception) -> PluginResult:
                return PluginResult.failure(
                    f"插件 {step.plugin} 失败（重试 {attempts_counter['n']} 次后降级）：{exc}",
                    degraded=True,
                )

            def on_retry(attempt_num: int, exc: Exception) -> None:
                attempts_counter["n"] = attempt_num + 1

            start = time.perf_counter()
            result = run_with_retry(
                attempt,
                max_attempts=max_attempts,
                backoff_seconds=backoff,
                degrade_on_failure=degrade,
                degrade_fn=degrade,
                on_retry=on_retry,
            )
            elapsed_ms = (time.perf_counter() - start) * 1000.0

            records.append(
                StepRecord(
                    index=index,
                    plugin=step.plugin,
                    label=step.label,
                    params=params,
                    input_map=dict(step.input_map),
                    result=result,
                    attempts=attempts_counter["n"],
                    elapsed_ms=round(elapsed_ms, 3),
                )
            )

        return PipelineResult(steps=records, success=all(r.ok for r in records))
