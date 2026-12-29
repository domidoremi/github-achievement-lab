"""Command line interface; offline commands never make network requests."""

import argparse
import json
from collections.abc import Sequence

from . import __version__
from .catalog import (
    CATALOG, ELIGIBILITY_NOTE, KINDS, catalog_document, find_achievement,
    render_detail, render_plan,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="GitHub 成就学习工具（不保证授予）")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    listing = commands.add_parser("list", help="离线浏览成就目录")
    listing.add_argument("--json", action="store_true", help="输出结构化 JSON")
    detail = commands.add_parser("show", help="查看单项社区观察与下一步")
    detail.add_argument("slug", help="例如 pull-shark")
    commands.add_parser("plan", help="输出中文 Markdown 学习计划")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "list":
        if args.json:
            print(json.dumps(catalog_document(), ensure_ascii=False, indent=2))
        else:
            print(ELIGIBILITY_NOTE)
            for item in CATALOG:
                print(f"{item.slug:32} {item.title} / {KINDS[item.kind]}")
    elif args.command == "show":
        try:
            item = find_achievement(args.slug)
        except KeyError:
            parser.error(f"未知成就：{args.slug}；请先运行 list")
        print(render_detail(item))
    elif args.command == "plan":
        print(render_plan())
    return 0
