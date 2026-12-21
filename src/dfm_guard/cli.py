"""命令行入口: python -m dfm_guard <command>"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List

from . import __version__
from .demo import build_demo_project
from .engine import check_board
from .models import Report
from .parser import ParseError, parse_project
from .reporter import render_json, render_markdown
from .rules.base import RuleConfig


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="dfm_guard",
        description="DFM Guard - 嘉立创EDA .eprj3 工程可制造性检查工具 | " + "#嘉立创EDA AI生态热身赛",
    )
    p.add_argument("--version", action="version", version=f"dfm_guard {__version__}")
    sub = p.add_subparsers(dest="command")

    # init
    init = sub.add_parser("init", help="生成演示工程 / 默认规则文件")
    init.add_argument("--demo", action="store_true", help="生成演示工程")
    init.add_argument("--rules", action="store_true", help="生成默认 rules.json")
    init.add_argument("--dir", default=".", help="输出目录")

    # probe：探测本机嘉立创EDA CLI
    sub.add_parser("probe", help="探测本机嘉立创EDA专业版 CLI（可选增强）")

    # check
    chk = sub.add_parser("check", help="检查工程")
    chk.add_argument("path", help=".eprj3 工程目录 / .eprj3 文件 / .epcb2 文件")
    chk.add_argument("--format", choices=["json", "md", "text"], default="text")
    chk.add_argument("--unit", choices=["mil", "mm"], default="mil", help="显示单位")
    chk.add_argument("--rules", help="自定义规则 JSON")
    chk.add_argument("--output", help="报告输出文件（默认 stdout）")

    return p


def cmd_init(args) -> int:
    out = Path(args.dir)
    out.mkdir(parents=True, exist_ok=True)
    if args.rules or not (args.demo or args.rules):
        cfg = RuleConfig()
        cfg.save(out / "rules.json")
        print(f"[OK] 默认规则已生成: {out / 'rules.json'}")
    if args.demo or not (args.demo or args.rules):
        root = build_demo_project(out)
        print(f"[OK] 演示工程已生成: {root}")
    return 0


def cmd_check(args) -> int:
    cfg = RuleConfig.load(Path(args.rules)) if args.rules else RuleConfig()
    try:
        boards = parse_project(Path(args.path))
    except ParseError as e:
        print(f"[ERROR] {e}", file=sys.stderr)
        return 2

    reports: List[Report] = []
    for board in boards:
        report = check_board(board, cfg)
        report.project = str(Path(args.path))
        reports.append(report)

    chunks = []
    for report in reports:
        if args.format == "json":
            chunks.append(render_json(report))
        elif args.format == "md":
            chunks.append(render_markdown(report, args.unit))
        else:
            # text: 精简版
            status = "PASS" if report.passed else "FAIL"
            chunks.append(
                f"[{status}] {report.board}  ERROR={report.count('ERROR')} "
                f"WARN={report.count('WARN')} INFO={report.count('INFO')}"
            )
            for issue in report.issues:
                chunks.append(f"  {issue.severity:5s} {issue.rule_id} {issue.object_id}: {issue.message}")
    text = "\n".join(chunks) + "\n"

    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
        print(f"[OK] 报告已写入: {args.output}")
    else:
        print(text)

    # 有 ERROR 返回 1，便于 CI 判定
    return 1 if any(not r.passed for r in reports) else 0


def main(argv: List[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "init":
        return cmd_init(args)
    if args.command == "check":
        return cmd_check(args)
    if args.command == "probe":
        from .eda_adapter import probe

        probe()
        return 0
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
