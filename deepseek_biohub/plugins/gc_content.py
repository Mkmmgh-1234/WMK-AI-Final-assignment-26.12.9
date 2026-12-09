"""GC 含量计算插件。"""
from __future__ import annotations

from typing import Any, ClassVar

from deepseek_biohub.core.plugin import BioPlugin
from deepseek_biohub.core.schema import PluginResult

from .common import resolve_sequences


class GCContentPlugin(BioPlugin):
    """统计每条 DNA 序列的 GC 含量（0~1）与碱基组成。"""

    name: ClassVar[str] = "gc_content"
    description: ClassVar[str] = "计算每条 DNA 序列的 GC 含量（0~1）与碱基组成统计"
    version: ClassVar[str] = "1.0.0"

    input_schema: ClassVar[dict[str, Any]] = {
        "type": "object",
        "properties": {
            "sequences": {
                "type": "array",
                "description": "待分析的序列对象列表（含 id/description/sequence），由上游插件或 FASTA 解析器提供",
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string"},
                        "description": {"type": "string"},
                        "sequence": {"type": "string"},
                    },
                    "required": ["id", "sequence"],
                },
            },
            "fasta": {"type": "string", "description": "FASTA 文件路径（与 sequences 二选一）"},
        },
    }

    output_schema: ClassVar[dict[str, Any]] = {
        "type": "object",
        "properties": {
            "results": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string"},
                        "length": {"type": "integer", "xRange": "length"},
                        "gc_count": {"type": "integer", "xRange": "count"},
                        "at_count": {"type": "integer", "xRange": "count"},
                        "gc_content": {"type": "number", "xRange": "gc_content"},
                    },
                    "required": ["id", "length", "gc_content"],
                },
            },
            "summary": {
                "type": "object",
                "properties": {
                    "total_sequences": {"type": "integer", "xRange": "count"},
                    "mean_gc": {"type": "number", "xRange": "gc_content"},
                },
                "required": ["total_sequences", "mean_gc"],
            },
        },
        "required": ["results", "summary"],
    }

    def run(self, sequences: Any = None, fasta: Any = None, **_: Any) -> PluginResult:
        records = resolve_sequences({"sequences": sequences, "fasta": fasta})
        results: list[dict[str, Any]] = []
        gc_sum = 0.0

        for rec in records:
            seq = rec.sequence
            length = len(seq)
            gc_count = seq.count("G") + seq.count("C")
            at_count = seq.count("A") + seq.count("T")
            gc_content = round(gc_count / length, 6)
            gc_sum += gc_content
            results.append(
                {
                    "id": rec.id,
                    "length": length,
                    "gc_count": gc_count,
                    "at_count": at_count,
                    "gc_content": gc_content,
                }
            )

        mean_gc = round(gc_sum / len(records), 6) if records else 0.0
        return PluginResult.success(
            {
                "results": results,
                "summary": {"total_sequences": len(records), "mean_gc": mean_gc},
            },
            plugin=self.name,
        )
