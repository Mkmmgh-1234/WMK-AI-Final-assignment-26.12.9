#!/usr/bin/env python
"""DeepSeekBioHub 命令行入口。

用法：
    python main.py list-plugins            # 列出已注册插件
    python main.py list-tools              # 导出 Function Calling 工具定义（JSON）
    python main.py run "自然语言指令"      # 解析指令 -> 串联插件 -> 生成报告
"""
from __future__ import annotations

import argparse
import json
import sys

from deepseek_biohub.core.config import Config
from deepseek_biohub.core.registry import get_registry
from deepseek_biohub.runner import run_instruction


def _reconfigure_utf8() -> None:
    """把标准输出切换为 UTF-8，避免 Windows 控制台中文乱码。"""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def _cmd_list_plugins(_args: argparse.Namespace) -> int:
    registry = get_registry()
    registry.discover()
    plugins = registry.all()
    if not plugins:
        print("（暂无插件）")
        return 0
    for name, cls in plugins.items():
        print(f"{name:<16} v{cls.version:<8} {cls.description}")
    return 0


def _cmd_list_tools(_args: argparse.Namespace) -> int:
    registry = get_registry()
    registry.discover()
    print(json.dumps(registry.tool_schemas(), ensure_ascii=False, indent=2))
    return 0


def _cmd_run(args: argparse.Namespace) -> int:
    config = Config.load()
    outcome = run_instruction(args.instruction, config)
    print("插件链：", " -> ".join(s.plugin for s in outcome.plan.steps))
    print("执行状态：", "全部成功" if outcome.pipeline_result.success else "存在失败步骤")
    print("图表数量：", len(outcome.charts))
    print("报告(Markdown)：", outcome.reports["markdown"])
    print("报告(HTML)：    ", outcome.reports["html"])
    return 0 if outcome.pipeline_result.success else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="deepseek-biohub",
        description="DeepSeekBioHub —— 基于 DeepSeek Harness 插件的生物信息学工作平台",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list-plugins", help="列出已注册插件")
    sub.add_parser("list-tools", help="导出 Function Calling 工具定义（JSON）")
    run_p = sub.add_parser("run", help="执行自然语言指令（解析并串联插件）")
    run_p.add_argument("instruction", help="自然语言指令，例如：分析 sample.fasta 的 GC 含量与 ORF")
    return parser


def main(argv: list[str] | None = None) -> int:
    _reconfigure_utf8()
    parser = build_parser()
    args = parser.parse_args(argv)
    handlers = {
        "list-plugins": _cmd_list_plugins,
        "list-tools": _cmd_list_tools,
        "run": _cmd_run,
    }
    return handlers[args.command](args)


if __name__ == "__main__":
    raise SystemExit(main())
