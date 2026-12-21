"""报告渲染：JSON / Markdown。"""

from __future__ import annotations

import json
from typing import List

import re

from .models import Issue, Report, SEVERITY_ERROR, SEVERITY_INFO, SEVERITY_WARN
from .rules.base import MIL_TO_MM


def _localize_message(issue: Issue, display_unit: str) -> str:
    """把说明文字里的 mil 数值换算为显示单位，避免与表格数值单位不一致。"""
    if display_unit != "mm":
        return issue.message

    def repl(m: re.Match) -> str:
        value = float(m.group(1))
        return f"{value * MIL_TO_MM:.4f} mm"

    # 只换算后跟 " mil" 的数值
    return re.sub(r"([0-9]+(?:\.[0-9]+)?)\s+mil", repl, issue.message)


def render_json(report: Report) -> str:
    data = report.to_dict()
    return json.dumps(data, indent=2, ensure_ascii=False)


def _fmt(value, unit: str) -> str:
    if value is None:
        return "-"
    if unit == "mm":
        return f"{value * MIL_TO_MM:.4f}"
    return f"{value:.2f}"


def render_markdown(report: Report, display_unit: str = "mil") -> str:
    lines: List[str] = []
    status = "通过" if report.passed else "未通过"
    lines.append(f"# DFM 检查报告：{report.board}")
    lines.append("")
    lines.append(f"- 结论：**{status}**")
    lines.append(
        f"- 问题统计：ERROR {report.count(SEVERITY_ERROR)} / "
        f"WARN {report.count(SEVERITY_WARN)} / INFO {report.count(SEVERITY_INFO)}"
    )
    st = report.stats or {}
    lines.append(
        f"- 工程概况：过孔 {st.get('vias', 0)} / 焊盘 {st.get('pads', 0)} / "
        f"导线 {st.get('tracks', 0)} / 板框段 {st.get('outlines', 0)} / "
        f"覆铜 {st.get('pours', 0)} / 丝印文字 {st.get('silk_texts', 0)} / "
        f"层 {st.get('layers', 0)} / 规则 {st.get('rules_in_project', 0)}"
    )
    lines.append(f"- 显示单位：{display_unit}")
    lines.append("")

    if not report.issues:
        lines.append("> 未发现可制造性问题。")
        return "\n".join(lines) + "\n"

    lines.append("## 问题明细")
    lines.append("")
    lines.append("| 严重度 | 规则 | 对象 | 说明 | 实测 | 阈值 |")
    lines.append("|---|---|---|---|---|---|")
    for issue in report.issues:
        measured = _fmt(issue.measured, display_unit)
        limit = _fmt(issue.limit, display_unit)
        lines.append(
            f"| {issue.severity} | {issue.rule_id} | {issue.object_type or '-'}:{issue.object_id or '-'} | "
            f"{_localize_message(issue, display_unit)} | {measured} | {limit} |"
        )
    lines.append("")

    hints = [i.hint for i in report.issues if i.hint]
    if hints:
        lines.append("## 修复建议")
        lines.append("")
        for idx, hint in enumerate(dict.fromkeys(hints), 1):
            lines.append(f"{idx}. {hint}")
        lines.append("")

    return "\n".join(lines)
