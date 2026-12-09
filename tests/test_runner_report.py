"""端到端集成测试：自然语言指令 -> 插件链 -> 图表 -> 报告。"""
from __future__ import annotations

from pathlib import Path

from deepseek_biohub.data.sample import write_sample_fasta
from deepseek_biohub.runner import run_instruction


def test_run_instruction_end_to_end(make_config, tmp_path):
    fasta = tmp_path / "sample.fasta"
    write_sample_fasta(fasta)
    cfg = make_config()

    instruction = f"分析 {fasta} 的 GC 含量与 ORF，并对 ORF 做 k-mer 统计与 TATAA 基序扫描"
    outcome = run_instruction(instruction, cfg)

    assert outcome.pipeline_result.success
    assert [s.plugin for s in outcome.plan.steps] == [
        "gc_content",
        "orf_finder",
        "kmer_frequency",
        "motif_scan",
    ]

    # 至少 2 个插件串联（下游插件从 ORF 取数）
    chained = [s for s in outcome.plan.steps if s.input_map]
    assert len(chained) >= 2

    # 图表：至少 2 类（bar / hist / scatter）
    kinds = {c["kind"] for c in outcome.charts}
    assert len(kinds) >= 2
    assert {"bar", "hist", "scatter"} == kinds

    # 报告文件存在且含必要章节
    for report_path in outcome.reports.values():
        assert Path(report_path).exists()
    md = Path(outcome.reports["markdown"]).read_text(encoding="utf-8")
    for section in ("需求描述", "插件链", "结果表格", "图表", "结论摘要"):
        assert section in md

    html_text = Path(outcome.reports["html"]).read_text(encoding="utf-8")
    assert "data:image/png;base64," in html_text  # PNG 嵌入 HTML 报告
    assert "Plotly.newPlot" in html_text  # 交互式图表嵌入


def test_default_chain_without_explicit_plugins(make_config, tmp_path):
    """未指明插件时默认 GC + ORF + k-mer。"""
    fasta = tmp_path / "sample.fasta"
    write_sample_fasta(fasta)
    cfg = make_config()
    outcome = run_instruction(f"分析 {fasta}", cfg)
    assert outcome.pipeline_result.success
    plugins = [s.plugin for s in outcome.plan.steps]
    assert plugins == ["gc_content", "orf_finder", "kmer_frequency"]
