"""高层编排：自然语言指令 -> 插件链 -> 图表 -> 报告。"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .core.config import Config, PROJECT_ROOT
from .core.pipeline import Pipeline, PipelineResult
from .core.registry import PluginRegistry, get_registry
from .nl import NLPlanner, Plan
from .report import ReportGenerator
from .viz import ChartRenderer, build_pipeline_charts

# 内置示例数据（当指令未指定 FASTA 时使用）
DEFAULT_SAMPLE_FASTA = PROJECT_ROOT / "data" / "examples" / "sample.fasta"


@dataclass
class RunOutcome:
    """一次完整运行的结果。"""

    instruction: str
    plan: Plan
    pipeline_result: PipelineResult
    charts: list[dict[str, Any]]
    reports: dict[str, str]


def run_instruction(
    instruction: str,
    config: Config | None = None,
    registry: PluginRegistry | None = None,
    *,
    fasta_required: bool = True,
) -> RunOutcome:
    """解析自然语言指令，串联插件并生成含图表的报告。"""
    config = config or Config.load()
    registry = registry or get_registry()
    registry.discover()

    planner = NLPlanner(config, registry)
    plan = planner.parse(instruction)

    # 兜底：指令未指定 FASTA 时使用内置示例数据，并注入到各步骤
    if fasta_required and plan.fasta is None:
        plan.fasta = str(DEFAULT_SAMPLE_FASTA)
        for step in plan.steps:
            if not step.input_map and "sequences" not in step.params and "fasta" not in step.params:
                step.params["fasta"] = plan.fasta

    pipeline = Pipeline(config, registry)
    for step in plan.steps:
        pipeline.add_step(step)
    pipeline_result = pipeline.run()

    renderer = ChartRenderer(
        config.get("output.chart_dir", "output/charts"),
        config.get("viz.palette", ["#2a78d6"]),
        int(config.get("viz.dpi", 150)),
    )
    charts = build_pipeline_charts(pipeline_result, renderer)

    generator = ReportGenerator(config)
    reports = generator.generate(
        instruction=instruction, pipeline_result=pipeline_result, charts=charts
    )
    return RunOutcome(instruction, plan, pipeline_result, charts, reports)
