"""结果校验层：JSON Schema 结构校验 + 数值合理性检查。

支持 JSON Schema 的子集：type / properties / required / items，
并扩展了自定义关键字 ``xRange``，用于把数值字段绑定到 config 中的
数值合理范围（如 gc_content 必须落在 [0,1]）。
"""
from __future__ import annotations

from typing import Any, Mapping


class ValidationError(Exception):
    """校验失败异常，携带明确的错误说明。"""


def _type_name(value: Any) -> str:
    return type(value).__name__


def _check_type(value: Any, expected: str, path: str) -> None:
    """类型检查（bool 不属于 number/integer）。"""
    checks: dict[str, Any] = {
        "object": lambda v: isinstance(v, dict),
        "array": lambda v: isinstance(v, list),
        "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
        "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
        "string": lambda v: isinstance(v, str),
        "boolean": lambda v: isinstance(v, bool),
    }
    check = checks.get(expected)
    if check is None:  # 未知类型：跳过
        return
    if not check(value):
        raise ValidationError(
            f"校验失败: {path} 类型应为 {expected}，实际为 {_type_name(value)}"
        )


def _check_range(
    value: float, range_name: str, numeric_ranges: Mapping[str, list[float]], path: str
) -> None:
    """数值合理性检查（依据 config.validation.numeric_ranges）。"""
    rng = numeric_ranges.get(range_name)
    if not rng:
        return
    lo, hi = rng
    if not (lo <= value <= hi):
        raise ValidationError(
            f"校验失败: {path} = {value} 超出数值合理范围 [{lo}, {hi}]（{range_name}）"
        )


def validate_result(
    data: Any,
    schema: Mapping[str, Any],
    numeric_ranges: Mapping[str, list[float]],
    path: str = "$",
) -> None:
    """递归校验 data 是否符合 schema，并执行数值合理性检查。

    校验失败时抛出 :class:`ValidationError`，消息包含出错路径与原因。
    """
    if not isinstance(schema, Mapping):
        return

    expected_type = schema.get("type")
    if expected_type:
        _check_type(data, expected_type, path)

    # 数值字段的范围检查（自定义扩展关键字 xRange）
    if isinstance(data, (int, float)) and not isinstance(data, bool) and "xRange" in schema:
        _check_range(float(data), schema["xRange"], numeric_ranges, path)

    if isinstance(data, Mapping):
        for key in schema.get("required", []):
            if key not in data:
                raise ValidationError(f"校验失败: {path}.{key} 缺失（schema 要求必填）")
        properties = schema.get("properties", {})
        for key, value in data.items():
            if key in properties:
                validate_result(value, properties[key], numeric_ranges, f"{path}.{key}")
    elif isinstance(data, list):
        items_schema = schema.get("items")
        if items_schema:
            for idx, item in enumerate(data):
                validate_result(item, items_schema, numeric_ranges, f"{path}[{idx}]")
