"""Markdown / HTML 报告生成。

报告包含：需求描述、插件链、参数、结果表格、图表（PNG + 交互式 HTML）、
结论摘要，以及执行状态与耗时等附录信息。
"""
from __future__ import annotations

import html
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping, Sequence

import pandas as pd

from ..core.config import Config
from ..core.pipeline import PipelineResult


def _format_params(params: Mapping[str, Any]) -> str:
    """把（解析后的）参数压缩为一行可读文本，序列用数量代替。"""
    parts: list[str] = []
    for key, value in params.items():
        if key == "sequences":
            parts.append(f"sequences：{len(value)} 条序列")
        elif isinstance(value, Mapping):
            parts.append(f"{key}：{{…}}")
        elif isinstance(value, (list, tuple)):
            parts.append(f"{key}：{value}")
        else:
            parts.append(f"{key}：{value}")
    return "；".join(parts) if parts else "（默认）"


def _format_bindings(input_map: Mapping[str, Mapping[str, Any]]) -> str:
    """把上游绑定渲染为可读文本。"""
    parts = [f"{p} ← step{info['from']}.{info['path']}" for p, info in input_map.items()]
    return "；".join(parts) if parts else "—"


def _df_to_markdown(df: pd.DataFrame) -> str:
    """简单 Markdown 表格（避免额外依赖 tabulate）。"""
    header = "| " + " | ".join(str(c) for c in df.columns) + " |"
    sep = "| " + " | ".join("---" for _ in df.columns) + " |"
    rows = ["| " + " | ".join("" if pd.isna(v) else str(v) for v in row) + " |" for row in df.itertuples(index=False)]
    return "\n".join([header, sep, *rows])


# --------------------------------------------------------------------------- 结果表格
def _gc_table(data: Mapping[str, Any]) -> tuple[str, pd.DataFrame]:
    rows = [
        {
            "序列": r["id"],
            "长度 (nt)": r["length"],
            "GC 数": r["gc_count"],
            "AT 数": r["at_count"],
            "GC 含量": f"{r['gc_content']:.4f}",
        }
        for r in data.get("results", [])
    ]
    return "GC 含量统计", pd.DataFrame(rows)


def _kmer_table(data: Mapping[str, Any]) -> tuple[str, pd.DataFrame]:
    rows = [
        {
            "序列": r["id"],
            "k-mer 总数": r["total_kmers"],
            "高频 k-mer（前 5）": ", ".join(f"{t['kmer']}(×{t['count']})" for t in r["top_kmers"][:5]),
        }
        for r in data.get("results", [])
    ]
    return f"k-mer 频率统计（k={data.get('k')}）", pd.DataFrame(rows)


def _orf_table(data: Mapping[str, Any]) -> tuple[str, pd.DataFrame]:
    rows = [
        {
            "序列": r["id"],
            "ORF 数量": r["orf_count"],
            "ORF 区间（前 5）": ", ".join(f"{o['start']}–{o['end']}({o['length']}nt)" for o in r["orfs"][:5]),
        }
        for r in data.get("results", [])
    ]
    return "ORF 查找", pd.DataFrame(rows)


def _motif_table(data: Mapping[str, Any]) -> tuple[str, pd.DataFrame]:
    motif = data.get("motif", "")
    rows = [
        {
            "序列": r["id"],
            "命中数": r["count"],
            "位置（前 10）": ", ".join(map(str, r["positions"][:10])) + ("…" if len(r["positions"]) > 10 else ""),
        }
        for r in data.get("results", [])
    ]
    return f"基序 {motif} 扫描", pd.DataFrame(rows)


_TABLE_BUILDERS = {
    "gc_content": _gc_table,
    "kmer_frequency": _kmer_table,
    "orf_finder": _orf_table,
    "motif_scan": _motif_table,
}


def _conclusion(steps: Sequence[Any]) -> list[str]:
    """根据各步骤结果自动生成结论摘要。"""
    bullets: list[str] = []
    for step in steps:
        if not step.ok:
            bullets.append(f"⚠️ 插件 {step.plugin} 执行失败（降级）：{step.result.error}")
            continue
        data = step.result.data or {}
        if step.plugin == "gc_content":
            s = data.get("summary", {})
            bullets.append(f"共分析 {s.get('total_sequences', 0)} 条序列，平均 GC 含量 {s.get('mean_gc', 0):.2%}。")
        elif step.plugin == "orf_finder":
            s = data.get("summary", {})
            bullets.append(f"共识别 {s.get('total_orfs', 0)} 个 ORF，最长 {s.get('longest_orf_length', 0)} nt。")
        elif step.plugin == "kmer_frequency":
            s = data.get("summary", {})
            bullets.append(
                f"k={data.get('k')} 时最高频 k-mer 为 {s.get('most_common')}（频率 {s.get('max_frequency', 0):.2%}）。"
            )
        elif step.plugin == "motif_scan":
            s = data.get("summary", {})
            bullets.append(
                f"基序 {data.get('motif')} 共命中 {s.get('total_hits', 0)} 次，分布于 {s.get('sequences_with_hits', 0)} 条序列。"
            )
    return bullets


class ReportGenerator:
    """生成 Markdown 与 HTML 双格式报告。"""

    def __init__(self, config: Config) -> None:
        self.config = config
        self.report_dir = Path(config.get("output.report_dir", "output/reports"))
        self.report_dir.mkdir(parents=True, exist_ok=True)

    def generate(
        self,
        *,
        instruction: str,
        pipeline_result: PipelineResult,
        charts: list[dict[str, Any]],
        timestamp: datetime | None = None,
    ) -> dict[str, str]:
        """生成报告，返回 {"markdown": 路径, "html": 路径}。"""
        ts = timestamp or datetime.now()
        stamp = ts.strftime("%Y%m%d_%H%M%S")
        md_path = self.report_dir / f"report_{stamp}.md"
        html_path = self.report_dir / f"report_{stamp}.html"

        md_path.write_text(self._render_markdown(instruction, pipeline_result, charts, ts), encoding="utf-8")
        html_path.write_text(self._render_html(instruction, pipeline_result, charts, ts), encoding="utf-8")
        return {"markdown": str(md_path), "html": str(html_path)}

    # ------------------------------------------------------------------ 公共片段
    def _chain_rows(self, steps: Sequence[Any]) -> pd.DataFrame:
        rows = [
            {
                "步骤": step.index,
                "插件": step.plugin,
                "说明": step.label or step.plugin,
                "参数": _format_params(step.params),
                "数据来源": _format_bindings(step.input_map),
                "状态": "✅ 成功" if step.ok else f"❌ {step.result.error}",
            }
            for step in steps
        ]
        return pd.DataFrame(rows)

    # ------------------------------------------------------------------ Markdown
    def _render_markdown(
        self,
        instruction: str,
        pipeline_result: PipelineResult,
        charts: list[dict[str, Any]],
        ts: datetime,
    ) -> str:
        lines: list[str] = []
        lines.append("# DeepSeekBioHub 分析报告")
        lines.append("")
        lines.append(f"> 生成时间：{ts.strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append("")

        lines.append("## 1. 需求描述")
        lines.append("")
        lines.append(instruction.strip())
        lines.append("")

        lines.append("## 2. 插件链")
        lines.append("")
        lines.append(_df_to_markdown(self._chain_rows(pipeline_result.steps)))
        lines.append("")

        lines.append("## 3. 结果表格")
        lines.append("")
        for idx, step in enumerate(pipeline_result.steps):
            if not step.ok:
                lines.append(f"### 3.{idx + 1} {step.plugin}（失败）")
                lines.append("")
                lines.append(f"> 错误：{step.result.error}")
                lines.append("")
                continue
            builder = _TABLE_BUILDERS.get(step.plugin)
            if builder is None:
                continue
            title, df = builder(step.result.data or {})
            lines.append(f"### 3.{idx + 1} {title}")
            lines.append("")
            lines.append(_df_to_markdown(df))
            lines.append("")

        lines.append("## 4. 图表")
        lines.append("")
        if not charts:
            lines.append("（本次运行未生成图表）")
            lines.append("")
        for i, chart in enumerate(charts, start=1):
            rel_png = os.path.relpath(chart["png"], self.report_dir).replace(os.sep, "/")
            rel_html = os.path.relpath(chart["html"], self.report_dir).replace(os.sep, "/")
            lines.append(f"### 4.{i} {chart['title']}")
            lines.append("")
            lines.append(f"![{chart['title']}]({rel_png})")
            lines.append("")
            lines.append(f"[打开交互式图表（HTML）]({rel_html})")
            lines.append("")

        lines.append("## 5. 结论摘要")
        lines.append("")
        for bullet in _conclusion(pipeline_result.steps):
            lines.append(f"- {bullet}")
        lines.append("")

        lines.append("## 附录：执行信息")
        lines.append("")
        lines.append(
            f"- 执行状态：{'全部成功' if pipeline_result.success else '存在失败步骤'}"
        )
        for step in pipeline_result.steps:
            lines.append(f"- step{step.index} {step.plugin}：尝试 {step.attempts} 次，耗时 {step.elapsed_ms} ms")
        lines.append("")
        return "\n".join(lines)

    # ------------------------------------------------------------------ HTML
    def _render_html(
        self,
        instruction: str,
        pipeline_result: PipelineResult,
        charts: list[dict[str, Any]],
        ts: datetime,
    ) -> str:
        chain = self._chain_rows(pipeline_result.steps)

        result_sections: list[str] = []
        for idx, step in enumerate(pipeline_result.steps):
            if not step.ok:
                result_sections.append(
                    f'<h3>3.{idx + 1} {html.escape(step.plugin)}（失败）</h3>'
                    f'<p class="error">{html.escape(step.result.error or "")}</p>'
                )
                continue
            builder = _TABLE_BUILDERS.get(step.plugin)
            if builder is None:
                continue
            title, df = builder(step.result.data or {})
            result_sections.append(
                f'<h3>3.{idx + 1} {html.escape(title)}</h3>'
                + df.to_html(index=False, border=0, classes="result-table", escape=True)
            )

        chart_sections: list[str] = []
        for i, chart in enumerate(charts):
            chart_sections.append(
                f'<h3>4.{i + 1} {html.escape(chart["title"])}</h3>'
                f'<div class="chart">{chart["html_snippet"]}</div>'
                f'<details><summary>离线 PNG 快照</summary>'
                f'<img src="data:image/png;base64,{chart["png_b64"]}" alt="{html.escape(chart["title"])}">'
                f"</details>"
            )

        conclusion = "".join(f"<li>{html.escape(b)}</li>" for b in _conclusion(pipeline_result.steps))

        return f"""<!DOCTYPE html>
<html lang="zh">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>DeepSeekBioHub 分析报告</title>
<style>
  :root {{ --ink: #0b0b0b; --muted: #52514e; --line: #e3e2dc; --surface: #fcfcfb; --accent: #2a78d6; }}
  * {{ box-sizing: border-box; }}
  body {{ font-family: -apple-system, "Segoe UI", "Microsoft YaHei", sans-serif; color: var(--ink);
         background: var(--surface); max-width: 960px; margin: 0 auto; padding: 32px 24px 64px; line-height: 1.6; }}
  h1 {{ border-bottom: 2px solid var(--accent); padding-bottom: 8px; }}
  h2 {{ margin-top: 40px; color: #1c5cab; }}
  h3 {{ margin-top: 24px; }}
  table {{ border-collapse: collapse; width: 100%; font-size: 14px; margin: 12px 0; }}
  th, td {{ border: 1px solid var(--line); padding: 6px 10px; text-align: left; vertical-align: top; }}
  th {{ background: #f1f0ec; }}
  .chart {{ margin: 16px 0; }}
  details {{ margin: 8px 0 24px; color: var(--muted); }}
  img {{ max-width: 100%; border: 1px solid var(--line); }}
  .error {{ color: #c0392b; font-weight: 600; }}
  code {{ background: #f1f0ec; padding: 1px 5px; border-radius: 4px; }}
  footer {{ margin-top: 48px; color: var(--muted); font-size: 13px; border-top: 1px solid var(--line); padding-top: 12px; }}
</style>
</head>
<body>
<h1>DeepSeekBioHub 分析报告</h1>
<p>生成时间：{ts.strftime('%Y-%m-%d %H:%M:%S')}</p>

<h2>1. 需求描述</h2>
<p>{html.escape(instruction.strip())}</p>

<h2>2. 插件链</h2>
{chain.to_html(index=False, border=0, classes="chain-table", escape=True)}

<h2>3. 结果表格</h2>
{''.join(result_sections)}

<h2>4. 图表</h2>
{''.join(chart_sections) if chart_sections else '<p>（本次运行未生成图表）</p>'}

<h2>5. 结论摘要</h2>
<ul>{conclusion}</ul>

<h2>附录：执行信息</h2>
<p>执行状态：{'全部成功' if pipeline_result.success else '存在失败步骤'}</p>
<ul>
{''.join(f'<li>step{step.index} {html.escape(step.plugin)}：尝试 {step.attempts} 次，耗时 {step.elapsed_ms} ms</li>' for step in pipeline_result.steps)}
</ul>

<footer>由 DeepSeekBioHub 生成 · {ts.strftime('%Y-%m-%d')}</footer>
</body>
</html>
"""
