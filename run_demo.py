#!/usr/bin/env python
"""一键运行 demo：自然语言指令 -> 插件链 -> 图表 + 报告。

用法：
    python run_demo.py

演示一条自然语言指令触发 4 个插件（其中 k-mer 与基序扫描串联在 ORF 输出上），
并产出包含柱状图 / 直方图 / 散点图的 Markdown 与 HTML 报告。
"""
from __future__ import annotations

import sys
from pathlib import Path

from deepseek_biohub.core.config import Config
from deepseek_biohub.data.sample import write_sample_fasta
from deepseek_biohub.runner import run_instruction

INSTRUCTION = (
    "分析 data/examples/sample.fasta 的 GC 含量、查找 ORF，"
    "并对 ORF 做 k-mer 统计与 TATAA 基序扫描"
)


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    sample = Path("data/examples/sample.fasta")
    if not sample.exists():
        write_sample_fasta(sample)
        print(f"已生成示例数据：{sample}")

    print("自然语言指令：", INSTRUCTION)
    print()
    outcome = run_instruction(INSTRUCTION, Config.load())

    print("插件链：", " -> ".join(s.plugin for s in outcome.plan.steps))
    for step in outcome.pipeline_result.steps:
        status = "成功" if step.ok else f"失败：{step.result.error}"
        print(
            f"  step{step.index} {step.plugin:<15} {step.label:<10} "
            f"-> {status}（尝试 {step.attempts} 次，{step.elapsed_ms} ms）"
        )

    print()
    print("图表：")
    for chart in outcome.charts:
        print(f"  - [{chart['kind']}] {chart['title']}")
        print(f"      PNG : {chart['png']}")
        print(f"      HTML: {chart['html']}")

    print()
    print("报告：")
    print(f"  Markdown: {outcome.reports['markdown']}")
    print(f"  HTML:     {outcome.reports['html']}")

    return 0 if outcome.pipeline_result.success else 1


if __name__ == "__main__":
    raise SystemExit(main())
