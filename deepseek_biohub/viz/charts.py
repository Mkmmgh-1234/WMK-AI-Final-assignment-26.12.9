"""图表渲染：matplotlib（PNG）+ Plotly（交互式 HTML）。

可视化约定（遵循 dataviz 方法）：
- 分类色按固定顺序取用，不做循环生成；色板已经色盲安全校验；
- 细柱、弱化网格线与坐标轴、直接标注数值；
- 单一 Y 轴（不同量纲分图），表格视图由报告层提供。
"""
from __future__ import annotations

import base64
from pathlib import Path
from typing import Any, Sequence

import matplotlib

matplotlib.use("Agg")  # 无界面后端，保证无显示环境可用
import matplotlib.pyplot as plt
from matplotlib import font_manager

import plotly.graph_objects as go

from ..core.pipeline import PipelineResult

# ---- 中文字体检测（避免 PNG 出现方块字） ----
_FONT_CANDIDATES = [
    "Microsoft YaHei",
    "SimHei",
    "SimSun",
    "Noto Sans CJK SC",
    "WenQuanYi Micro Hei",
    "PingFang SC",
]


def _setup_chinese_font() -> None:
    """优先选用系统可用的中文字体。"""
    available = {f.name for f in font_manager.fontManager.ttflist}
    for name in _FONT_CANDIDATES:
        if name in available:
            plt.rcParams["font.sans-serif"] = [name, "DejaVu Sans"]
            break
    plt.rcParams["axes.unicode_minus"] = False  # 正常显示负号


_setup_chinese_font()


class ChartRenderer:
    """把数据渲染为 PNG（matplotlib）与交互式 HTML（Plotly）。"""

    def __init__(self, output_dir: str | Path, palette: list[str], dpi: int = 150) -> None:
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.palette = palette or ["#2a78d6"]
        self.dpi = dpi

    # ------------------------------------------------------------------ 基础图型
    def bar(
        self,
        categories: Sequence[str],
        values: Sequence[float],
        *,
        title: str,
        filename: str,
        xlabel: str = "",
        ylabel: str = "",
        colors: str | Sequence[str] | None = None,
        value_format: str = ".3g",
    ) -> dict[str, Any]:
        """分类柱状图（单一系列：单色；多分类：按分类取色）。"""
        cats = list(categories)
        vals = list(values)
        n = len(cats)
        if colors is None:
            color_list: str | list[str] = self.palette[0]
        elif isinstance(colors, str):
            color_list = colors
        else:
            color_list = list(colors)[:n]

        # ---- matplotlib PNG ----
        fig, ax = plt.subplots(figsize=(max(5.5, n * 0.7), 4.4), dpi=self.dpi)
        bars = ax.bar(cats, vals, color=color_list, width=0.62)
        ax.grid(axis="y", linestyle="--", alpha=0.3)
        ax.set_axisbelow(True)
        for spine in ("top", "right"):
            ax.spines[spine].set_visible(False)
        ax.set_title(title, fontsize=12, pad=10)
        ax.set_xlabel(xlabel)
        ax.set_ylabel(ylabel)
        if n > 6:
            plt.setp(ax.get_xticklabels(), rotation=45, ha="right")
        for b, v in zip(bars, vals):
            ax.text(
                b.get_x() + b.get_width() / 2,
                b.get_height(),
                format(v, value_format),
                ha="center",
                va="bottom",
                fontsize=8,
            )
        fig.tight_layout()
        png_path = self.output_dir / f"{filename}.png"
        fig.savefig(png_path, dpi=self.dpi)
        plt.close(fig)

        # ---- Plotly HTML ----
        pfig = go.Figure(
            go.Bar(
                x=cats,
                y=vals,
                marker_color=color_list,
                text=[format(v, value_format) for v in vals],
                textposition="outside",
            )
        )
        pfig.update_layout(
            title=title,
            xaxis_title=xlabel,
            yaxis_title=ylabel,
            template="plotly_white",
            font=dict(family="Microsoft YaHei, PingFang SC, sans-serif"),
            margin=dict(l=60, r=20, t=60, b=60),
        )
        return self._finalize(pfig, filename, title, "bar")

    def hist(
        self,
        values: Sequence[float],
        *,
        title: str,
        filename: str,
        xlabel: str = "",
        ylabel: str = "数量",
        bins: int | Sequence[float] | None = None,
        color: str | None = None,
    ) -> dict[str, Any]:
        """数值分布直方图。"""
        vals = [float(v) for v in values]
        color = color or self.palette[0]

        fig, ax = plt.subplots(figsize=(6.5, 4.2), dpi=self.dpi)
        ax.hist(vals, bins=bins or "auto", color=color, edgecolor="white", alpha=0.9)
        ax.grid(axis="y", linestyle="--", alpha=0.3)
        ax.set_axisbelow(True)
        for spine in ("top", "right"):
            ax.spines[spine].set_visible(False)
        ax.set_title(title, fontsize=12, pad=10)
        ax.set_xlabel(xlabel)
        ax.set_ylabel(ylabel)
        fig.tight_layout()
        png_path = self.output_dir / f"{filename}.png"
        fig.savefig(png_path, dpi=self.dpi)
        plt.close(fig)

        pfig = go.Figure(go.Histogram(x=vals, nbinsx=bins if isinstance(bins, int) else None, marker_color=color))
        pfig.update_layout(
            title=title,
            xaxis_title=xlabel,
            yaxis_title=ylabel,
            template="plotly_white",
            font=dict(family="Microsoft YaHei, PingFang SC, sans-serif"),
            margin=dict(l=60, r=20, t=60, b=60),
        )
        return self._finalize(pfig, filename, title, "hist")

    def scatter(
        self,
        x: Sequence[float],
        y: Sequence[float],
        *,
        title: str,
        filename: str,
        xlabel: str = "",
        ylabel: str = "",
        color: str | None = None,
    ) -> dict[str, Any]:
        """散点图。"""
        xs = [float(v) for v in x]
        ys = [float(v) for v in y]
        color = color or self.palette[0]

        fig, ax = plt.subplots(figsize=(6.5, 4.2), dpi=self.dpi)
        ax.scatter(xs, ys, s=26, color=color, alpha=0.8)
        ax.grid(linestyle="--", alpha=0.3)
        ax.set_axisbelow(True)
        for spine in ("top", "right"):
            ax.spines[spine].set_visible(False)
        ax.set_title(title, fontsize=12, pad=10)
        ax.set_xlabel(xlabel)
        ax.set_ylabel(ylabel)
        fig.tight_layout()
        png_path = self.output_dir / f"{filename}.png"
        fig.savefig(png_path, dpi=self.dpi)
        plt.close(fig)

        pfig = go.Figure(go.Scatter(x=xs, y=ys, mode="markers", marker=dict(size=9, color=color)))
        pfig.update_layout(
            title=title,
            xaxis_title=xlabel,
            yaxis_title=ylabel,
            template="plotly_white",
            font=dict(family="Microsoft YaHei, PingFang SC, sans-serif"),
            margin=dict(l=60, r=20, t=60, b=60),
        )
        return self._finalize(pfig, filename, title, "scatter")

    # ------------------------------------------------------------------ 收尾
    def _finalize(self, pfig: go.Figure, filename: str, title: str, kind: str) -> dict[str, Any]:
        """写入 PNG / HTML 文件，返回嵌入报告所需的信息。"""
        html_path = self.output_dir / f"{filename}.html"
        png_path = self.output_dir / f"{filename}.png"
        pfig.write_html(html_path, include_plotlyjs="cdn")
        png_b64 = base64.b64encode(png_path.read_bytes()).decode("ascii")
        return {
            "kind": kind,
            "title": title,
            "filename": filename,
            "png": str(png_path),
            "html": str(html_path),
            "png_b64": png_b64,
            "html_snippet": pfig.to_html(full_html=False, include_plotlyjs="cdn"),
        }


def build_pipeline_charts(pipeline_result: PipelineResult, renderer: ChartRenderer) -> list[dict[str, Any]]:
    """根据管线结果生成图表（GC 柱状图、ORF 长度直方图、k-mer 柱状图、基序位置散点）。"""
    charts: list[dict[str, Any]] = []
    by_plugin = {step.plugin: step for step in pipeline_result.steps if step.ok}

    # 1) GC 含量柱状图
    if "gc_content" in by_plugin:
        data = by_plugin["gc_content"].result.data or {}
        results = data.get("results", [])
        if results:
            n = len(results)
            charts.append(
                renderer.bar(
                    [r["id"] for r in results],
                    [r["gc_content"] for r in results],
                    title="各序列 GC 含量",
                    filename="gc_content",
                    xlabel="序列",
                    ylabel="GC 含量",
                    colors=renderer.palette[:n],
                    value_format=".2f",
                )
            )

    # 2) ORF 长度分布直方图
    if "orf_finder" in by_plugin:
        data = by_plugin["orf_finder"].result.data or {}
        lengths = [orf["length"] for r in data.get("results", []) for orf in r.get("orfs", [])]
        if lengths:
            charts.append(
                renderer.hist(
                    lengths,
                    title="ORF 长度分布",
                    filename="orf_length_hist",
                    xlabel="ORF 长度 (nt)",
                    ylabel="ORF 数量",
                )
            )

    # 3) 高频 k-mer 柱状图
    if "kmer_frequency" in by_plugin:
        data = by_plugin["kmer_frequency"].result.data or {}
        global_top = data.get("global_top", [])
        if global_top:
            charts.append(
                renderer.bar(
                    [t["kmer"] for t in global_top],
                    [t["count"] for t in global_top],
                    title=f"高频 k-mer（k={data.get('k')}）",
                    filename="kmer_top",
                    xlabel="k-mer",
                    ylabel="出现次数",
                    value_format="d",
                )
            )

    # 4) 基序出现位置散点图
    if "motif_scan" in by_plugin:
        data = by_plugin["motif_scan"].result.data or {}
        xs: list[float] = []
        ys: list[float] = []
        for idx, r in enumerate(data.get("results", [])):
            for pos in r.get("positions", []):
                xs.append(float(pos))
                ys.append(float(idx))
        if xs:
            charts.append(
                renderer.scatter(
                    xs,
                    ys,
                    title=f"基序 {data.get('motif', '')} 出现位置分布",
                    filename="motif_positions",
                    xlabel="位置 (nt)",
                    ylabel="序列序号",
                )
            )

    return charts
