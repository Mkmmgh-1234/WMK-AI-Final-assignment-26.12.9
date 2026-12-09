"""多插件串联管线测试。"""
from __future__ import annotations

from typing import Any

from deepseek_biohub.core.pipeline import Pipeline
from deepseek_biohub.core.plugin import BioPlugin
from deepseek_biohub.core.registry import get_registry
from deepseek_biohub.core.schema import PluginResult
from deepseek_biohub.data import SequenceRecord


class BrokenPlugin(BioPlugin):
    """测试用插件：返回缺失必填字段的数据，触发结果校验失败。"""

    name = "broken_test"
    description = "测试用：故意返回不合规结果"
    input_schema: dict[str, Any] = {"type": "object", "properties": {}}
    output_schema: dict[str, Any] = {
        "type": "object",
        "properties": {"x": {"type": "integer"}},
        "required": ["x"],
    }

    def run(self, **params: Any) -> PluginResult:
        return PluginResult.success({})  # 缺少 x -> 校验失败


def test_chain_orf_to_kmer(make_config):
    cfg = make_config()
    seqs = [SequenceRecord("s1", "", "ATG" + "GCT" * 29 + "TAA")]
    pipe = Pipeline(cfg)
    pipe.add("orf_finder", {"sequences": seqs, "min_length": 90})
    pipe.add("kmer_frequency", {"k": 3}, input_map={"sequences": {"from": 0, "path": "orf_sequences"}})
    result = pipe.run()
    assert result.success
    assert result.steps[1].result.data["summary"]["total_kmers"] == 91


def test_bad_binding_reports_clear_error(make_config):
    cfg = make_config()
    pipe = Pipeline(cfg)
    pipe.add("kmer_frequency", {"k": 3}, input_map={"sequences": {"from": 5, "path": "x"}})
    result = pipe.run()
    assert not result.success
    assert "参数绑定失败" in result.steps[0].result.error


def test_validation_failure_degrades(make_config):
    get_registry().register(BrokenPlugin)  # 确保已注册
    cfg = make_config()
    pipe = Pipeline(cfg)
    pipe.add("broken_test", {})
    result = pipe.run()
    assert not result.success
    assert "校验失败" in result.steps[0].result.error
    assert result.steps[0].attempts >= 1


def test_missing_input_degrades_with_clear_error(make_config):
    cfg = make_config()
    pipe = Pipeline(cfg)
    pipe.add("gc_content", {})  # 既无 sequences 也无 fasta
    result = pipe.run()
    assert not result.success
    assert "缺少输入序列" in result.steps[0].result.error
