"""k-mer 频率统计插件。"""
from __future__ import annotations

from collections import Counter
from typing import Any, ClassVar

from deepseek_biohub.core.plugin import BioPlugin
from deepseek_biohub.core.schema import PluginResult

from .common import resolve_sequences


class KmerFrequencyPlugin(BioPlugin):
    """统计序列中所有 k-mer 的出现次数与频率，并给出最高频 k-mer。"""

    name: ClassVar[str] = "kmer_frequency"
    description: ClassVar[str] = "统计序列中所有 k-mer 的出现次数与频率，并给出最高频 k-mer"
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
            "k": {"type": "integer", "minimum": 1, "description": "k-mer 的 k 值（默认 3）"},
            "top_n": {"type": "integer", "minimum": 1, "description": "每条序列保留的高频 k-mer 个数（默认 10）"},
        },
    }

    output_schema: ClassVar[dict[str, Any]] = {
        "type": "object",
        "properties": {
            "k": {"type": "integer", "minimum": 1},
            "results": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string"},
                        "total_kmers": {"type": "integer", "xRange": "count"},
                        "top_kmers": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "kmer": {"type": "string"},
                                    "count": {"type": "integer", "xRange": "count"},
                                    "frequency": {"type": "number", "xRange": "frequency"},
                                },
                                "required": ["kmer", "count", "frequency"],
                            },
                        },
                    },
                    "required": ["id", "total_kmers", "top_kmers"],
                },
            },
            "summary": {
                "type": "object",
                "properties": {
                    "total_kmers": {"type": "integer", "xRange": "count"},
                    "most_common": {"type": "string"},
                    "max_frequency": {"type": "number", "xRange": "frequency"},
                },
                "required": ["total_kmers", "most_common", "max_frequency"],
            },
            "global_top": {
                "type": "array",
                "description": "全部序列合并统计后的高频 k-mer（用于绘图）",
                "items": {
                    "type": "object",
                    "properties": {
                        "kmer": {"type": "string"},
                        "count": {"type": "integer", "xRange": "count"},
                        "frequency": {"type": "number", "xRange": "frequency"},
                    },
                    "required": ["kmer", "count", "frequency"],
                },
            },
        },
        "required": ["k", "results", "summary", "global_top"],
    }

    def run(
        self,
        sequences: Any = None,
        fasta: Any = None,
        k: Any = None,
        top_n: Any = 10,
        **_: Any,
    ) -> PluginResult:
        records = resolve_sequences({"sequences": sequences, "fasta": fasta})
        k = 3 if k is None else int(k)
        top_n = 10 if top_n is None else int(top_n)
        if k < 1:
            raise ValueError(f"k 必须 >= 1，收到 {k}")
        if top_n < 1:
            raise ValueError(f"top_n 必须 >= 1，收到 {top_n}")

        results: list[dict[str, Any]] = []
        global_counter: Counter[str] = Counter()
        total_kmers_all = 0

        for rec in records:
            seq = rec.sequence
            if len(seq) < k:
                raise ValueError(f"序列 {rec.id} 长度 {len(seq)} 小于 k={k}，无法统计 k-mer")
            total = len(seq) - k + 1
            counter = Counter(seq[i : i + k] for i in range(total))
            total_kmers_all += total
            global_counter.update(counter)
            top_kmers = [
                {"kmer": km, "count": c, "frequency": round(c / total, 6)}
                for km, c in counter.most_common(top_n)
            ]
            results.append({"id": rec.id, "total_kmers": total, "top_kmers": top_kmers})

        most_common = global_counter.most_common(1)
        mc_kmer, mc_count = most_common[0] if most_common else ("", 0)
        summary = {
            "total_kmers": total_kmers_all,
            "most_common": mc_kmer,
            "max_frequency": round(mc_count / total_kmers_all, 6) if total_kmers_all else 0.0,
        }
        global_top = [
            {"kmer": km, "count": c, "frequency": round(c / total_kmers_all, 6)}
            for km, c in global_counter.most_common(top_n)
        ] if total_kmers_all else []
        return PluginResult.success(
            {"k": k, "results": results, "summary": summary, "global_top": global_top},
            plugin=self.name,
        )
