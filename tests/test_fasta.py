"""FASTA 解析与序列数据模型测试。"""
from __future__ import annotations

import pytest

from deepseek_biohub.data import (
    SequenceRecord,
    coerce_sequences,
    parse_fasta,
    read_fasta,
    write_fasta,
)


def test_parse_and_roundtrip(tmp_path):
    text = ">a desc\nACGT\nacgt\n>b\nTTTT\n"
    records = parse_fasta(text)
    assert [r.id for r in records] == ["a", "b"]
    assert records[0].description == "desc"
    assert records[0].sequence == "ACGTACGT"

    path = tmp_path / "x.fa"
    write_fasta(path, records)
    records2 = read_fasta(path)
    assert [r.sequence for r in records2] == [r.sequence for r in records]


def test_missing_header_raises():
    with pytest.raises(ValueError):
        parse_fasta("ACGT")


def test_invalid_char_raises():
    with pytest.raises(ValueError):
        SequenceRecord("x", "", "ACGZ")


def test_empty_sequence_raises():
    with pytest.raises(ValueError):
        SequenceRecord("x", "", "")


def test_coerce_sequences():
    records = coerce_sequences(
        [{"id": "a", "sequence": "acgt"}, SequenceRecord("b", "", "TTTT")]
    )
    assert [r.id for r in records] == ["a", "b"]
    assert records[0].sequence == "ACGT"


def test_coerce_invalid_type_raises():
    with pytest.raises(TypeError):
        coerce_sequences(["not-a-record"])  # type: ignore[list-item]
