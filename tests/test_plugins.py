"""插件单元测试。"""
from __future__ import annotations

import pytest

from deepseek_biohub.data import SequenceRecord
from deepseek_biohub.plugins.gc_content import GCContentPlugin
from deepseek_biohub.plugins.kmer_frequency import KmerFrequencyPlugin
from deepseek_biohub.plugins.motif_scan import MotifScanPlugin
from deepseek_biohub.plugins.orf_finder import OrfFinderPlugin


def _seqs(*sequences: str) -> list[SequenceRecord]:
    return [SequenceRecord(f"s{i}", "", s) for i, s in enumerate(sequences)]


# --------------------------------------------------------------------------- GC
def test_gc_content_full():
    result = GCContentPlugin().run(sequences=_seqs("GGGGCCCC"))
    assert result.ok
    assert result.data["results"][0]["gc_content"] == 1.0
    assert result.data["summary"]["mean_gc"] == 1.0


def test_gc_content_zero():
    result = GCContentPlugin().run(sequences=_seqs("AAAA"))
    assert result.data["results"][0]["gc_content"] == 0.0


# --------------------------------------------------------------------------- k-mer
def test_kmer_frequency():
    result = KmerFrequencyPlugin().run(sequences=_seqs("AAAA"), k=2)
    top = result.data["results"][0]["top_kmers"]
    assert top[0]["kmer"] == "AA"
    assert top[0]["count"] == 3
    assert top[0]["frequency"] == 1.0
    assert result.data["summary"]["most_common"] == "AA"


def test_kmer_invalid_k_raises():
    with pytest.raises(ValueError):
        KmerFrequencyPlugin().run(sequences=_seqs("AAAA"), k=0)


# --------------------------------------------------------------------------- ORF
def test_orf_finder_finds_orf():
    orf = "ATG" + "GCT" * 29 + "TAA"  # 93 nt
    result = OrfFinderPlugin().run(sequences=_seqs(orf), min_length=90)
    assert result.data["summary"]["total_orfs"] == 1
    assert result.data["orf_sequences"][0]["sequence"] == orf


def test_orf_min_length_filters_short():
    short = "ATG" + "GCT" * 5 + "TAA"  # 21 nt
    result = OrfFinderPlugin().run(sequences=_seqs(short), min_length=90)
    assert result.data["summary"]["total_orfs"] == 0


# --------------------------------------------------------------------------- motif
def test_motif_scan_positions():
    result = MotifScanPlugin().run(sequences=_seqs("AAATATAAACCC"), motif="TATAA")
    assert result.data["summary"]["total_hits"] == 1
    assert result.data["results"][0]["positions"] == [3]


def test_motif_required_raises():
    with pytest.raises(ValueError):
        MotifScanPlugin().run(sequences=_seqs("AAAA"))


def test_plugin_tool_schema_complete():
    for cls in (GCContentPlugin, KmerFrequencyPlugin, OrfFinderPlugin, MotifScanPlugin):
        schema = cls.get_tool_schema()
        assert schema.name
        assert schema.description
        assert schema.parameters["type"] == "object"
        assert schema.returns["type"] == "object"
