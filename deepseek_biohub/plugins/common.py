"""插件公共工具函数。"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

from deepseek_biohub.data import SequenceRecord, coerce_sequences, read_fasta


def resolve_sequences(params: Mapping[str, Any]) -> list[SequenceRecord]:
    """从参数中解析输入序列。

    优先使用内存中的 ``sequences``（供插件串联），否则回退到 ``fasta`` 文件路径。
    两者都缺失或文件不存在时抛出带明确说明的错误。
    """
    sequences = params.get("sequences")
    if sequences is not None:
        return coerce_sequences(list(sequences))
    fasta = params.get("fasta")
    if fasta:
        path = Path(fasta)
        if not path.exists():
            raise ValueError(f"FASTA 文件不存在：{fasta}")
        return read_fasta(path)
    raise ValueError("缺少输入序列：请提供 sequences（内存序列）或 fasta（FASTA 文件路径）")
