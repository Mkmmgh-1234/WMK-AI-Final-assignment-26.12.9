"""Tool Schema 与统一结果模型。

ToolSchema 描述插件对外的「工具调用协议」（名称 / 描述 / 参数 / 返回格式），
与 DeepSeek / OpenAI Function Calling 的 function 定义格式兼容。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ToolSchema:
    """一个插件对外暴露的工具协议。

    - name:        工具名称（全局唯一）
    - description: 自然语言描述（供 LLM 选择工具时参考）
    - parameters:  输入参数的 JSON Schema
    - returns:     返回值的 JSON Schema（描述 PluginResult.data 的结构）
    """

    name: str
    description: str
    parameters: dict[str, Any]
    returns: dict[str, Any]

    def to_function_definition(self) -> dict[str, Any]:
        """转换为 DeepSeek Function Calling 的 tools 列表项格式。"""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


@dataclass
class PluginResult:
    """插件统一返回格式。

    - ok:    执行是否成功（计算 / 校验是否通过）
    - data:  结果数据（JSON 可序列化，结构由插件的 returns schema 描述）
    - error: 失败时的明确错误说明
    - meta:  附加元信息（插件名、耗时、降级标记等）
    """

    ok: bool = True
    data: dict[str, Any] | None = None
    error: str | None = None
    meta: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def success(cls, data: dict[str, Any], **meta: Any) -> "PluginResult":
        """构造成功结果。"""
        return cls(ok=True, data=data, meta=meta)

    @classmethod
    def failure(cls, error: str, **meta: Any) -> "PluginResult":
        """构造失败（或降级）结果，携带明确错误说明。"""
        return cls(ok=False, data=None, error=error, meta=meta)

    def to_dict(self) -> dict[str, Any]:
        """序列化为普通字典（便于报告 / 日志输出）。"""
        return {"ok": self.ok, "data": self.data, "error": self.error, "meta": self.meta}
