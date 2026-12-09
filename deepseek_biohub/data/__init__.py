"""数据模型、FASTA 解析与示例数据。"""

from .fasta import (
    SequenceRecord,
    coerce_sequences,
    parse_fasta,
    read_fasta,
    write_fasta,
)
from .sample import build_sample_records, write_sample_fasta

__all__ = [
    "SequenceRecord",
    "build_sample_records",
    "coerce_sequences",
    "parse_fasta",
    "read_fasta",
    "write_fasta",
    "write_sample_fasta",
]
