"""Command line interface; offline commands never make network requests."""

import argparse
import json
import os
from collections.abc import Sequence

from . import __version__
from .catalog import (
    CATALOG, ELIGIBILITY_NOTE, KINDS, catalog_document, find_achievement,
    render_detail, render_plan,
)

_TIER_NAMES = {"bronze": "铜级", "silver": "银级", "gold": "金级"}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="GitHub 成就学习工具（不保证授予）")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    listing = commands.add_parser("list", help="离线浏览成就目录")
    listing.add_argument("--json", action="store_true", help="输出结构化 JSON")
    detail = commands.add_parser("show", help="查看单项社区观察与下一步")
    detail.add_argument("slug", help="例如 pull-shark")
    commands.add_parser("plan", help="输出中文 Markdown 学习计划")
    inspect = commands.add_parser("inspect", help="只读核验公开仓库 PR 与个人页徽章")
    inspect.add_argument("owner", help="GitHub 用户或组织名")
    inspect.add_argument("repo", help="公开仓库名")
    inspect.add_argument("--json", action="store_true", help="输出完整结构化快照")
    inspect.add_argument("--timeout", type=float, default=15.0, help="单次请求超时：大于 0 且不超过 60 秒，默认 15")
    inspect.add_argument("--max-pages", type=int, default=3, help="最多读取多少页 PR（1–10，默认3）")
    inspect.add_argument(
        "--use-env-token", action="store_true",
        help="显式使用 GH_TOKEN 或 GITHUB_TOKEN 环境变量；默认匿名访问",
    )
    return parser


def _count_label(pulls: dict, field: str) -> str:
    value = pulls[field]
    if pulls["status"] == "unknown" or value is None:
        return "未知"
    return f"至少 {value}" if pulls["status"] == "partial" else str(value)


def render_inspection(report: dict) -> str:
    repository = report["repository"]
    profile = report["profile"]
    pulls = report["pull_requests"]
    lines = [f"# GitHub 核验：{repository['full_name']}", f"观察时间（UTC）：{report['observed_at']}", ""]
    if repository["status"] == "observed":
        visibility = "公开" if repository["public"] else "非公开（不统计 PR）"
    else:
        visibility = "未知"
    lines.append(f"仓库可见性：{visibility}")
    count = _count_label(pulls, "merged_count")
    if pulls["status"] == "partial":
        count += "（结果不完整）"
    elif pulls["status"] == "unknown":
        count += "（未成功核验，不能记作零）"
    lines.append(f"本仓库已合并 PR：{count}；不代表账号全部历史或个人成就档位。")
    if "owner_authored_count" in pulls:
        lines.append(
            f"其中可确认由仓库所有者提交：{_count_label(pulls, 'owner_authored_count')}；"
            f"作者不明：{_count_label(pulls, 'unknown_author_count')}。"
        )
    for pull in pulls["merged"][:10]:
        lines.append(f"- PR #{pull['number']}：{pull['url']}")
    if len(pulls["merged"]) > 10:
        lines.append("其余合并链接请使用 --json 查看。")
    lines.extend(("", "个人页实际展示："))
    if profile["status"] == "observed":
        for slug in profile["visible_badges"]:
            try:
                title = find_achievement(slug).title
            except KeyError:
                title = slug
            tier = profile.get("visible_tiers", {}).get(slug)
            suffix = f" · {_TIER_NAMES[tier['tier']]} {tier['label']}" if tier else ""
            lines.append(f"- {title} ({slug}){suffix}")
    else:
        lines.append("未知（未取得可识别徽章标记）；不能据此断定未获得。")
    lines.extend((profile["note"], f"成就页：{profile['url']}", ""))
    for warning in report["warnings"]:
        lines.append(f"注意：{warning}")
    lines.extend(("", report["eligibility_note"]))
    return "\n".join(lines)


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
    elif args.command == "inspect":
        from .inspection import inspect_github

        token = None
        if args.use_env_token:
            token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
            if not token:
                parser.error("未设置 GH_TOKEN 或 GITHUB_TOKEN；请设置环境变量或移除 --use-env-token。")
        try:
            report = inspect_github(
                args.owner, args.repo, timeout=args.timeout,
                max_pages=args.max_pages, token=token,
            )
        except ValueError as error:
            parser.error(str(error))
        print(json.dumps(report, ensure_ascii=False, indent=2) if args.json else render_inspection(report))
        complete = (
            report["repository"]["public"] is True
            and report["profile"]["status"] == "observed"
            and report["pull_requests"]["status"] == "complete"
        )
        return 0 if complete else 1
    return 0
