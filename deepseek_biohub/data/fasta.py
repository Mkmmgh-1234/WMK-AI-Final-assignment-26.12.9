"""FASTA 解析与序列数据模型。"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Mapping, Union

# 允许出现的 IUPAC 核苷酸字符（统一转大写）
VALID_BASES = frozenset("ACGTUNRYKMSWBDHV")


@dataclass
class SequenceRecord:
    """单条序列记录。

    - id:          序列标识（FASTA 头部 '>' 后的第一个词）
    - description: 头部剩余描述
    - sequence:    碱基序列（自动转大写并做合法性检查）
    """

    id: str
    description: str = ""
    sequence: str = ""

    def __post_init__(self) -> None:
        self.sequence = self.sequence.upper()
        if not self.sequence:
            raise ValueError(f"序列 {self.id} 为空")
        invalid = set(self.sequence) - VALID_BASES
        if invalid:
            raise ValueError(f"序列 {self.id} 含有非法字符: {sorted(invalid)}")

    def __len__(self) -> int:
        return len(self.sequence)


def parse_fasta(text: str) -> list[SequenceRecord]:
    """解析 FASTA 文本为 SequenceRecord 列表。"""
    records: list[SequenceRecord] = []
    current_id: str | None = None
    current_desc = ""
    current_lines: list[str] = []

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith(">"):
            if current_id is not None:
                records.append(SequenceRecord(current_id, current_desc, "".join(current_lines)))
            header = line[1:].strip()
            parts = header.split(None, 1)
            current_id = parts[0]
            current_desc = parts[1] if len(parts) > 1 else ""
            current_lines = []
        else:
            if current_id is None:
                raise ValueError("FASTA 文本缺少 '>' 头部")
            current_lines.append(line.replace(" ", ""))

    if current_id is not None:
        records.append(SequenceRecord(current_id, current_desc, "".join(current_lines)))
    return records


def read_fasta(path: str | Path) -> list[SequenceRecord]:
    """从文件读取 FASTA。"""
    with open(path, "r", encoding="utf-8") as fh:
        return parse_fasta(fh.read())


def write_fasta(path: str | Path, records: Iterable[SequenceRecord]) -> None:
    """把序列记录写入 FASTA 文件（每行 80 个字符换行）。"""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        for rec in records:
            header = rec.id + (f" {rec.description}" if rec.description else "")
            fh.write(f">{header}\n")
            for i in range(0, len(rec.sequence), 80):
                fh.write(rec.sequence[i : i + 80] + "\n")


def coerce_sequences(items: list[Union[SequenceRecord, Mapping[str, str]]]) -> list[SequenceRecord]:
    """把字典 / 对象混合的序列列表统一转换为 SequenceRecord 列表（供插件串联）。"""
    records: list[SequenceRecord] = []
    for item in items:
        if isinstance(item, SequenceRecord):
            records.append(item)
        elif isinstance(item, Mapping):
            records.append(
                SequenceRecord(
                    id=str(item.get("id", f"seq{len(records) + 1}")),
                    description=str(item.get("description", "")),
                    sequence=str(item.get("sequence", "")),
                )
            )
        else:
            raise TypeError(f"无法转换为序列记录: {type(item)!r}")
    return records
