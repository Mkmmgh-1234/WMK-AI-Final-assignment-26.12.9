"""ORF（开放阅读框）查找插件。"""
from __future__ import annotations

from typing import Any, ClassVar

from deepseek_biohub.core.plugin import BioPlugin
from deepseek_biohub.core.schema import PluginResult

from .common import resolve_sequences


def _find_orfs(
    seq: str, min_length: int, start_codons: list[str], stop_codons: list[str]
) -> list[dict[str, Any]]:
    """在正向链三个读框中查找 ORF（起始密码子 -> 同框终止密码子）。

    返回每个 ORF 的 0-based 起止（end 为开区间）、长度、读框与序列。
    """
    orfs: list[dict[str, Any]] = []
    for frame in range(3):
        i = frame
        while i + 3 <= len(seq):
            if seq[i : i + 3] in start_codons:
                # 从起始密码子后按密码子步进，寻找同框终止密码子
                for j in range(i + 3, len(seq) - 2, 3):
                    if seq[j : j + 3] in stop_codons:
                        end = j + 3
                        length = end - i
                        if length >= min_length:
                            orfs.append(
                                {
                                    "start": i,
                                    "end": end,
                                    "length": length,
                                    "frame": frame,
                                    "sequence": seq[i:end],
                                }
                            )
                        break
            i += 3
    # 按出现位置排序，保证输出稳定
    orfs.sort(key=lambda o: (o["start"], o["end"]))
    return orfs


class OrfFinderPlugin(BioPlugin):
    """查找序列中的开放阅读框（ORF），返回起止位置、长度与序列。"""

    name: ClassVar[str] = "orf_finder"
    description: ClassVar[str] = "查找序列中的开放阅读框（ORF），返回起止位置、长度与序列"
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
            "min_length": {"type": "integer", "minimum": 1, "description": "ORF 最短长度（核苷酸，默认 90）"},
            "start_codons": {"type": "array", "items": {"type": "string"}, "description": "起始密码子列表（默认 [ATG]）"},
            "stop_codons": {"type": "array", "items": {"type": "string"}, "description": "终止密码子列表（默认 [TAA,TAG,TGA]）"},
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
                        "orf_count": {"type": "integer", "xRange": "count"},
                        "orfs": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "start": {"type": "integer", "xRange": "length"},
                                    "end": {"type": "integer", "xRange": "length"},
                                    "length": {"type": "integer", "xRange": "length"},
                                    "frame": {"type": "integer"},
                                    "sequence": {"type": "string"},
                                },
                                "required": ["start", "end", "length", "sequence"],
                            },
                        },
                    },
                    "required": ["id", "orf_count", "orfs"],
                },
            },
            "orf_sequences": {
                "type": "array",
                "description": "提取出的 ORF 序列（可被下游插件串联使用）",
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
            "summary": {
                "type": "object",
                "properties": {
                    "total_orfs": {"type": "integer", "xRange": "count"},
                    "longest_orf_length": {"type": "integer", "xRange": "length"},
                },
                "required": ["total_orfs", "longest_orf_length"],
            },
        },
        "required": ["results", "orf_sequences", "summary"],
    }

    def run(
        self,
        sequences: Any = None,
        fasta: Any = None,
        min_length: Any = None,
        start_codons: Any = None,
        stop_codons: Any = None,
        **_: Any,
    ) -> PluginResult:
        records = resolve_sequences({"sequences": sequences, "fasta": fasta})
        min_length = 90 if min_length is None else int(min_length)
        starts = list(start_codons) if start_codons else ["ATG"]
        stops = list(stop_codons) if stop_codons else ["TAA", "TAG", "TGA"]
        if min_length < 1:
            raise ValueError(f"min_length 必须 >= 1，收到 {min_length}")
        if not starts or not stops:
            raise ValueError("起始 / 终止密码子列表不能为空")

        results: list[dict[str, Any]] = []
        orf_sequences: list[dict[str, Any]] = []
        total_orfs = 0
        longest = 0

        for rec in records:
            orfs = _find_orfs(rec.sequence, min_length, starts, stops)
            for orf in orfs:
                total_orfs += 1
                longest = max(longest, orf["length"])
                orf_sequences.append(
                    {
                        "id": f"{rec.id}_orf_{total_orfs}",
                        "description": f"{rec.id} 的 ORF（{orf['start']}-{orf['end']}）",
                        "sequence": orf["sequence"],
                    }
                )
            results.append(
                {"id": rec.id, "orf_count": len(orfs), "orfs": orfs}
            )

        return PluginResult.success(
            {
                "results": results,
                "orf_sequences": orf_sequences,
                "summary": {"total_orfs": total_orfs, "longest_orf_length": longest},
            },
            plugin=self.name,
        )
