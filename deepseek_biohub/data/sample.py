"""内置示例 FASTA 数据生成（确定性，保证含 ORF 与 TATAA 基序）。

三条序列分别代表高 / 中 / 低 GC 含量，每条都含一个 >=90 nt 的 ORF，
且 ORF 内部包含基序 TATAA（便于演示 ORF -> 基序扫描 / k-mer 的串联）。
"""
from __future__ import annotations

from pathlib import Path

from .fasta import SequenceRecord, write_fasta


def _make_orf(n1: int, n2: int, codon: str) -> str:
    """构造含 TATAA 基序的 ORF：ATG + codon*n1 + TATAAA + codon*n2 + TAA。

    TATAAA 使插入段保持 3 的倍数（TAT / AAA 两个密码子），从而保证
    终止密码子 TAA 仍在读框内，且基序内部的 TAA 不会落在读框位置。
    """
    return "ATG" + codon * n1 + "TATAAA" + codon * n2 + "TAA"


def build_sample_records() -> list[SequenceRecord]:
    """返回 3 条示例序列（高 / 中 / 低 GC）。"""
    return [
        SequenceRecord(
            "seq1",
            "高 GC 示例序列（含 ORF 与 TATAA 基序）",
            "GGC" * 4 + _make_orf(14, 16, "GGC") + "GCG" * 4,
        ),
        SequenceRecord(
            "seq2",
            "中 GC 示例序列（含 ORF 与 TATAA 基序）",
            "ACGT" * 3 + _make_orf(10, 20, "GCT") + "ACGTTGCA",
        ),
        SequenceRecord(
            "seq3",
            "低 GC 示例序列（含 ORF 与 TATAA 基序）",
            "AATT" * 3 + _make_orf(12, 18, "AAC") + "TTAATTAA",
        ),
    ]


def write_sample_fasta(path: str | Path) -> Path:
    """把示例序列写入 FASTA 文件。"""
    path = Path(path)
    write_fasta(path, build_sample_records())
    return path
