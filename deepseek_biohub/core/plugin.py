"""插件统一基类。

子类只需声明 name / description / input_schema / output_schema 并实现 run()，
在模块被导入（注册表 discover）时自动注册到全局注册表。
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, ClassVar, Mapping

from .registry import get_registry
from .schema import PluginResult, ToolSchema


class BioPlugin(ABC):
    """所有生物信息学插件的统一基类。

    类属性约定：
    - name:          插件唯一名称（tool 名）
    - description:   自然语言描述（供 LLM Function Calling 选择工具）
    - version:       插件版本号
    - input_schema:  输入参数的 JSON Schema
    - output_schema: 返回数据（PluginResult.data）的 JSON Schema
    """

    name: ClassVar[str] = ""
    description: ClassVar[str] = ""
    version: ClassVar[str] = "1.0.0"
    input_schema: ClassVar[dict[str, Any]] = {"type": "object", "properties": {}}
    output_schema: ClassVar[dict[str, Any]] = {"type": "object", "properties": {}}

    def __init_subclass__(cls, **kwargs: Any) -> None:
        """子类定义即注册（具名插件才注册，抽象中间类跳过）。"""
        super().__init_subclass__(**kwargs)
        if getattr(cls, "name", "") and not cls.__name__.startswith("_"):
            get_registry().register(cls)

    @classmethod
    def get_tool_schema(cls) -> ToolSchema:
        """组装对外暴露的 ToolSchema。"""
        return ToolSchema(
            name=cls.name,
            description=cls.description,
            parameters=cls.input_schema,
            returns=cls.output_schema,
        )

    def validate_input(self, params: Mapping[str, Any]) -> None:
        """输入参数的基础校验（子类可覆写以追加领域规则）。"""
        required = self.input_schema.get("required", [])
        missing = [key for key in required if key not in params]
        if missing:
            raise ValueError(f"缺少必需参数: {', '.join(missing)}")

    @abstractmethod
    def run(self, **params: Any) -> PluginResult:
        """执行插件逻辑并返回统一结果。"""
        raise NotImplementedError
