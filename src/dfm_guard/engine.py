"""检查引擎：注册规则、逐条执行、汇总报告。"""

from __future__ import annotations

from typing import List, Sequence

from .models import Board, Issue, Report, SEVERITY_ERROR, SEVERITY_INFO, SEVERITY_WARN
from .rules.base import Rule, RuleConfig
from .rules import outline_rules, pad_rules, pour_rules, silk_rules, track_rules, via_rules


def default_rules() -> List[Rule]:
    rules: List[Rule] = []
    rules.extend(via_rules.ALL_RULES)
    rules.extend(pad_rules.ALL_RULES)
    rules.extend(track_rules.ALL_RULES)
    rules.extend(outline_rules.ALL_RULES)
    rules.extend(pour_rules.ALL_RULES)
    rules.extend(silk_rules.ALL_RULES)
    return rules


def check_board(
    board: Board,
    cfg: RuleConfig | None = None,
    rules: Sequence[Rule] | None = None,
) -> Report:
    """对单张 PCB 执行所有规则。"""
    cfg = cfg or RuleConfig()
    rules = list(rules) if rules is not None else default_rules()

    issues: List[Issue] = []
    for rule in rules:
        issues.extend(rule.check(board, cfg))

    # 稳定排序：ERROR > WARN > INFO，其次按规则号
    order = {SEVERITY_ERROR: 0, SEVERITY_WARN: 1, SEVERITY_INFO: 2}
    issues.sort(key=lambda i: (order.get(i.severity, 9), i.rule_id, i.object_id or ""))

    report = Report(project="", board=board.name, issues=issues)
    report.stats = {
        "vias": len(board.vias),
        "pads": len(board.pads),
        "tracks": len(board.tracks),
        "outlines": len(board.outlines),
        "outline_layers": sorted(board.outline_layer_ids),
        "pours": len(board.pours),
        "poured": len(board.poured),
        "silk_texts": len(board.silk_texts),
        "silk_shapes": len(board.silk_shapes),
        "layers": len(board.layers),
        "rules_in_project": len(board.rules),
        "record_counts": board.raw_counts,
        "unit": board.unit,
    }
    return report
