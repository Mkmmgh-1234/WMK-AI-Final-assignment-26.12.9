"""插件注册表：注册 / 自动发现 / 查询，并导出 Function Calling tools。"""
from __future__ import annotations

import importlib
import pkgutil
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:  # 仅类型检查时引用，避免运行时循环导入
    from .plugin import BioPlugin

# 插件包名（discover 时自动导入其中的所有插件模块）
_PLUGINS_PACKAGE = "deepseek_biohub.plugins"


class PluginRegistry:
    """按名称管理插件类，支持从 plugins 包自动发现。"""

    def __init__(self) -> None:
        self._plugins: dict[str, type["BioPlugin"]] = {}

    def register(self, plugin_cls: type["BioPlugin"]) -> None:
        """注册一个插件类（按 name 索引，重复注册时覆盖）。"""
        if not plugin_cls.name:
            raise ValueError(f"插件 {plugin_cls.__name__} 缺少 name 属性")
        self._plugins[plugin_cls.name] = plugin_cls

    def get(self, name: str) -> type["BioPlugin"]:
        """按名称获取插件类。"""
        if name not in self._plugins:
            registered = ", ".join(self._plugins) or "无"
            raise KeyError(f"未找到插件: {name}（已注册: {registered}）")
        return self._plugins[name]

    def all(self) -> dict[str, type["BioPlugin"]]:
        """返回全部已注册插件（名称 -> 类）。"""
        return dict(self._plugins)

    def discover(self) -> None:
        """自动发现并导入 plugins 包下的所有插件模块，触发注册。"""
        package = importlib.import_module(_PLUGINS_PACKAGE)
        for mod_info in pkgutil.iter_modules(package.__path__, package.__name__ + "."):
            importlib.import_module(mod_info.name)

    def tool_schemas(self) -> list[dict[str, Any]]:
        """导出全部插件工具定义（DeepSeek Function Calling 兼容格式）。"""
        return [cls.get_tool_schema().to_function_definition() for cls in self._plugins.values()]


# 全局注册表单例
_registry = PluginRegistry()


def get_registry() -> PluginRegistry:
    """获取全局插件注册表单例。"""
    return _registry
