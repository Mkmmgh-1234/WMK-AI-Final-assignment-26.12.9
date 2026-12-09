#!/usr/bin/env python
"""DeepSeekBioHub 命令行入口。

用法：
    python main.py list-plugins           # 列出已注册插件与 tool schema
    python main.py run "自然语言指令"     # 解析指令 -> 串联插件 -> 生成报告
"""
from __future__ import annotations

import argparse

from deepseek_biohub.core.registry import get_registry


def _cmd_list_plugins(_args: argparse.Namespace) -> None:
    """列出已注册插件。"""
    registry = get_registry()
    registry.discover()
    plugins = registry.all()
    if not plugins:
        print("（暂无插件）")
        return
    for name, cls in plugins.items():
        print(f"{name:<16} v{cls.version:<8} {cls.description}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="deepseek-biohub",
        description="DeepSeekBioHub —— 基于 DeepSeek Harness 插件的生物信息学工作平台",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list-plugins", help="列出已注册插件")
    sub.add_parser("run", help="执行自然语言指令（解析并串联插件）").add_argument(
        "instruction", help="自然语言指令，例如：分析 sample.fasta 的 GC 含量与 ORF"
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "list-plugins":
        _cmd_list_plugins(args)
        return 0
    # 其它子命令（run）在后续阶段接入管线后实现
    parser.error(f"命令 {args.command} 尚未实现")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
