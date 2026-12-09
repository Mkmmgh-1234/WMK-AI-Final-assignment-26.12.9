"""结果校验层与重试/降级测试。"""
from __future__ import annotations

import pytest

from deepseek_biohub.core.retry import run_with_retry
from deepseek_biohub.core.validator import ValidationError, validate_result

RANGES = {
    "gc_content": [0.0, 1.0],
    "frequency": [0.0, 1.0],
    "count": [0, 10**9],
    "length": [0, 10**9],
}


def test_missing_required_field():
    schema = {
        "type": "object",
        "properties": {
            "summary": {
                "type": "object",
                "properties": {"mean_gc": {"type": "number"}},
                "required": ["mean_gc"],
            }
        },
        "required": ["summary"],
    }
    with pytest.raises(ValidationError):
        validate_result({"summary": {}}, schema, RANGES)


def test_type_error():
    with pytest.raises(ValidationError):
        validate_result("not-an-object", {"type": "object"}, RANGES)


def test_numeric_range_error():
    schema = {"type": "object", "properties": {"gc_content": {"type": "number", "xRange": "gc_content"}}}
    with pytest.raises(ValidationError):
        validate_result({"gc_content": 1.5}, schema, RANGES)


def test_valid_data_passes():
    schema = {"type": "object", "properties": {"gc_content": {"type": "number", "xRange": "gc_content"}}}
    validate_result({"gc_content": 0.5}, schema, RANGES)  # 不应抛异常


def test_nested_array_range():
    schema = {
        "type": "object",
        "properties": {
            "freqs": {"type": "array", "items": {"type": "number", "xRange": "frequency"}}
        },
    }
    with pytest.raises(ValidationError):
        validate_result({"freqs": [0.2, 1.7]}, schema, RANGES)


# --------------------------------------------------------------------------- 重试 / 降级
def test_retry_degrade_after_exhaustion():
    calls = {"n": 0}

    def flaky() -> str:
        calls["n"] += 1
        raise RuntimeError("boom")

    out = run_with_retry(
        flaky,
        max_attempts=3,
        backoff_seconds=0.0,
        degrade_on_failure=True,
        degrade_fn=lambda e: f"degraded:{e}",
    )
    assert out == "degraded:boom"
    assert calls["n"] == 3


def test_retry_recovers_on_transient_failure():
    calls = {"n": 0}

    def flaky() -> str:
        calls["n"] += 1
        if calls["n"] < 3:
            raise RuntimeError("transient")
        return "ok"

    out = run_with_retry(flaky, max_attempts=3, backoff_seconds=0.0)
    assert out == "ok"
    assert calls["n"] == 3
