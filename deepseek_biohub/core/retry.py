"""失败重试 / 降级策略。"""
from __future__ import annotations

import time
from typing import Callable, TypeVar

T = TypeVar("T")


def run_with_retry(
    fn: Callable[[], T],
    *,
    max_attempts: int = 3,
    backoff_seconds: float = 0.2,
    degrade_on_failure: bool = True,
    degrade_fn: Callable[[Exception], T] | None = None,
    on_retry: Callable[[int, Exception], None] | None = None,
) -> T:
    """执行 ``fn``，失败时按指数退避重试；重试耗尽后降级返回或抛出。

    - max_attempts:       最大尝试次数（含首次）
    - backoff_seconds:    退避基数（第 n 次重试等待 ``backoff * 2^(n-1)`` 秒）
    - degrade_on_failure: 耗尽后是否调用 ``degrade_fn`` 降级返回（否则抛出最后一个异常）
    - degrade_fn:         降级函数，接收最后一个异常，返回降级结果
    - on_retry:           每次重试前回调（参数为已尝试次数与异常）
    """
    last_error: Exception | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            return fn()
        except Exception as exc:  # noqa: BLE001 —— 需要捕获任意插件/校验异常
            last_error = exc
            if attempt < max_attempts:
                delay = backoff_seconds * (2 ** (attempt - 1))
                if on_retry is not None:
                    on_retry(attempt, exc)
                time.sleep(delay)

    if degrade_on_failure and degrade_fn is not None:
        return degrade_fn(last_error or RuntimeError("未知错误"))
    raise last_error  # type: ignore[misc]
