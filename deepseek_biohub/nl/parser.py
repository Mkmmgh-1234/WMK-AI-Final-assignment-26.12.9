"""自然语言指令解析：规则引擎 + 可选 DeepSeek LLM Function Calling。

规则引擎把一句中文/英文指令解析为「插件链」：
- 识别 FASTA 文件路径、目标插件（GC / ORF / k-mer / 基序）与关键参数（k、motif 等）；
- 若同时存在 ORF 与下游序列分析（k-mer / 基序），则下游插件串联在 ORF 输出上。

LLM 模式（config.nl.engine = "llm" 且配置了 DEEPSEEK_API_KEY）会把插件
tool schema 交给 DeepSeek Function Calling，由模型选择工具；任何失败都
自动回退到规则引擎，保证离线可运行。
"""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any

from ..core.config import Config
from ..core.pipeline import PipelineStep
from ..core.registry import PluginRegistry, get_registry

_FASTA_RE = re.compile(r"[\w:./\\-]+\.(?:fa|fna|fasta|faa)\b", re.IGNORECASE)
_GC_RE = re.compile(r"gc含量|gc content|\bgc\b", re.IGNORECASE)
_ORF_RE = re.compile(r"\borf\b|开放阅读框|open reading frame", re.IGNORECASE)
_KMER_RE = re.compile(r"k-?mer|kmer|k聚|聚体", re.IGNORECASE)
_MOTIF_RE = re.compile(r"motif|基序", re.IGNORECASE)

# 插件执行的规范顺序（下游序列分析排在 ORF 之后）
_PLUGIN_ORDER = ["gc_content", "orf_finder", "kmer_frequency", "motif_scan"]


@dataclass
class Plan:
    """解析得到的执行计划。"""

    instruction: str
    steps: list[PipelineStep] = field(default_factory=list)
    fasta: str | None = None


class NLPlanner:
    """把自然语言指令转换为插件链执行计划。"""

    def __init__(self, config: Config, registry: PluginRegistry | None = None) -> None:
        self.config = config
        self.registry = registry or get_registry()

    # ------------------------------------------------------------------ 入口
    def parse(self, instruction: str) -> Plan:
        """解析指令；LLM 模式失败时回退到规则引擎。"""
        if self.config.get("nl.engine", "rule-based") == "llm":
            try:
                plan = self._plan_from_llm(instruction)
                if plan and plan.steps:
                    return plan
            except Exception:  # noqa: BLE001 —— LLM 不可用时静默回退
                pass
        return self._plan_rule_based(instruction)

    # ------------------------------------------------------------------ 规则引擎
    def _plan_rule_based(self, instruction: str) -> Plan:
        want = {
            "gc_content": bool(_GC_RE.search(instruction)),
            "orf_finder": bool(_ORF_RE.search(instruction)),
            "kmer_frequency": bool(_KMER_RE.search(instruction)),
            "motif_scan": bool(_MOTIF_RE.search(instruction)),
        }
        # 未明确提及任何插件时，默认执行 GC + ORF + k-mer（保证至少 2 个插件串联）
        if not any(want.values()):
            want = {"gc_content": True, "orf_finder": True, "kmer_frequency": True, "motif_scan": False}
        return self._build_steps(
            instruction,
            want,
            fasta=self._extract_fasta(instruction),
            k=self._extract_k(instruction),
            motif=self._extract_motif(instruction),
        )

    def _build_steps(
        self,
        instruction: str,
        want: dict[str, bool],
        *,
        fasta: str | None = None,
        k: int | None = None,
        motif: str | None = None,
        min_length: int | None = None,
    ) -> Plan:
        """按规范顺序组装步骤，并处理 ORF -> 下游序列分析的串联。"""
        seq_src: dict[str, Any] = {"fasta": fasta} if fasta else {}
        steps: list[PipelineStep] = []
        orf_index: int | None = None

        for name in _PLUGIN_ORDER:
            if not want.get(name):
                continue
            params: dict[str, Any] = {}
            input_map: dict[str, dict[str, Any]] = {}
            label = name

            if name == "gc_content":
                params = dict(seq_src)
                label = "GC 含量统计"
            elif name == "orf_finder":
                params = dict(seq_src)
                params["min_length"] = min_length or int(self.config.get("plugins.orf_min_length", 90))
                label = "ORF 查找"
            elif name == "kmer_frequency":
                params = {"k": k or int(self.config.get("plugins.default_k", 3))}
                if orf_index is not None:
                    input_map = {"sequences": {"from": orf_index, "path": "orf_sequences"}}
                else:
                    params.update(seq_src)
                label = "k-mer 频率统计"
            elif name == "motif_scan":
                params = {"motif": motif or "TATAA", "window": int(self.config.get("plugins.motif_window", 100))}
                if orf_index is not None:
                    input_map = {"sequences": {"from": orf_index, "path": "orf_sequences"}}
                else:
                    params.update(seq_src)
                label = "基序扫描"

            steps.append(PipelineStep.of(name, params, input_map, label))
            if name == "orf_finder":
                orf_index = len(steps) - 1

        return Plan(instruction=instruction, steps=steps, fasta=fasta)

    # ------------------------------------------------------------------ 参数抽取
    def _extract_fasta(self, text: str) -> str | None:
        m = _FASTA_RE.search(text)
        return m.group(0) if m else None

    def _extract_k(self, text: str) -> int | None:
        m = re.search(r"(?:k|k-?mer)\s*[=：:]\s*(\d+)", text, re.IGNORECASE)
        if m:
            return int(m.group(1))
        m = re.search(r"(\d+)\s*-?\s*mer", text, re.IGNORECASE)
        if m:
            return int(m.group(1))
        return None

    def _extract_motif(self, text: str) -> str | None:
        m = re.search(r"(?:motif|基序)\s*[=：:]\s*\"?([A-Za-z]+)\"?", text, re.IGNORECASE)
        if m:
            return m.group(1).upper()
        m = re.search(r"(?:扫描|scan)\s+([A-Za-z]{3,})", text, re.IGNORECASE)
        if m:
            return m.group(1).upper()
        m = re.search(r"([A-Za-z]{3,})\s*基序", text, re.IGNORECASE)
        if m:
            return m.group(1).upper()
        return None

    # ------------------------------------------------------------------ LLM Function Calling
    def _plan_from_llm(self, instruction: str) -> Plan | None:
        """调用 DeepSeek Function Calling，由模型选择插件；失败返回 None。"""
        api_key = self.config.get("nl.llm.api_key") or os.environ.get(
            self.config.get("nl.llm.api_key_env", "DEEPSEEK_API_KEY")
        )
        if not api_key:
            return None
        api_base = self.config.get("nl.llm.api_base", "https://api.deepseek.com")
        model = self.config.get("nl.llm.model", "deepseek-chat")
        tools = self.registry.tool_schemas()
        messages = [
            {"role": "system", "content": "你是生物信息学分析助手，根据用户指令调用合适的工具完成序列分析。"},
            {"role": "user", "content": instruction},
        ]
        payload = {"model": model, "messages": messages, "tools": tools, "temperature": 0}
        request = urllib.request.Request(
            api_base.rstrip("/") + "/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
        )
        with urllib.request.urlopen(request, timeout=30) as resp:
            body = json.loads(resp.read().decode("utf-8"))

        tool_calls = body["choices"][0]["message"].get("tool_calls", [])
        if not tool_calls:
            return None

        want: dict[str, bool] = {}
        fasta: str | None = None
        k: int | None = None
        motif: str | None = None
        min_length: int | None = None
        for call in tool_calls:
            fn = call["function"]
            want[fn["name"]] = True
            args = json.loads(fn.get("arguments") or "{}")
            fasta = fasta or args.get("fasta")
            k = k or (int(args["k"]) if args.get("k") else None)
            motif = motif or (str(args["motif"]).upper() if args.get("motif") else None)
            min_length = min_length or (int(args["min_length"]) if args.get("min_length") else None)

        return self._build_steps(
            instruction,
            want,
            fasta=fasta or self._extract_fasta(instruction),
            k=k or self._extract_k(instruction),
            motif=motif or self._extract_motif(instruction),
            min_length=min_length,
        )
