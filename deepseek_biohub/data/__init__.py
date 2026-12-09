"""数据模型与 FASTA 解析。"""

from .fasta import (
    SequenceRecord,
    coerce_sequences,
    parse_fasta,
    read_fasta,
    write_fasta,
)

__all__ = [
    "SequenceRecord",
    "coerce_sequences",
    "parse_fasta",
    "read_fasta",
    "write_fasta",
]
