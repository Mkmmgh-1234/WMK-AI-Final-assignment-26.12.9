"""基序（motif）扫描插件。"""
from __future__ import annotations

from typing import Any, ClassVar

from deepseek_biohub.core.plugin import BioPlugin
from deepseek_biohub.core.schema import PluginResult
from deepseek_biohub.data.fasta import VALID_BASES

from .common import resolve_sequences


class MotifScanPlugin(BioPlugin):
    """在序列中扫描指定基序（motif），返回所有出现位置与上下文。"""

    name: ClassVar[str] = "motif_scan"
    description: ClassVar[str] = "在序列中扫描指定基序（motif），返回所有出现位置与上下文"
    version: ClassVar[str] = "1.0.0"

    input_schema: ClassVar[dict[str, Any]] = {
        "type": "object",
        "properties": {
            "sequences": {
                "type": "array",
                "description": "待分析的序列对象列表（含 id/description/sequence）",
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
            "motif": {"type": "string", "description": "要扫描的基序（如 TATAA），必需参数"},
            "window": {"type": "integer", "minimum": 0, "description": "位置两侧展示的上下文窗口（默认 100）"},
        },
        "required": ["motif"],
    }

    output_schema: ClassVar[dict[str, Any]] = {
        "type": "object",
        "properties": {
            "motif": {"type": "string"},
            "results": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string"},
                        "count": {"type": "integer", "xRange": "count"},
                        "positions": {
                            "type": "array",
                            "items": {"type": "integer", "xRange": "length"},
                        },
                        "contexts": {"type": "array", "items": {"type": "string"}},
                    },
                    "required": ["id", "count", "positions"],
                },
            },
            "summary": {
                "type": "object",
                "properties": {
                    "total_hits": {"type": "integer", "xRange": "count"},
                    "sequences_with_hits": {"type": "integer", "xRange": "count"},
                },
                "required": ["total_hits", "sequences_with_hits"],
            },
        },
        "required": ["motif", "results", "summary"],
    }

    def run(
        self,
        sequences: Any = None,
        fasta: Any = None,
        motif: Any = None,
        window: Any = None,
        **_: Any,
    ) -> PluginResult:
        if not motif:
            raise ValueError("缺少必需参数 motif（要扫描的基序）")
        motif = str(motif).upper()
        if set(motif) - VALID_BASES:
            raise ValueError(f"motif 含有非法字符: {sorted(set(motif) - VALID_BASES)}")
        window = 100 if window is None else int(window)
        if window < 0:
            raise ValueError(f"window 必须 >= 0，收到 {window}")

        records = resolve_sequences({"sequences": sequences, "fasta": fasta})
        results: list[dict[str, Any]] = []
        total_hits = 0
        sequences_with_hits = 0

        for rec in records:
            seq = rec.sequence
            positions: list[int] = []
            contexts: list[str] = []
            start = seq.find(motif)
            while start != -1:
                positions.append(start)
                left = max(0, start - window)
                right = min(len(seq), start + len(motif) + window)
                contexts.append(seq[left:right])
                start = seq.find(motif, start + 1)
            if positions:
                sequences_with_hits += 1
                total_hits += len(positions)
            results.append({"id": rec.id, "count": len(positions), "positions": positions, "contexts": contexts})

        return PluginResult.success(
            {
                "motif": motif,
                "results": results,
                "summary": {"total_hits": total_hits, "sequences_with_hits": sequences_with_hits},
            },
            plugin=self.name,
        )
