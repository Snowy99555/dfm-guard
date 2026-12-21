"""板框（Board Outline）DFM 检查规则。

板框定义了 PCB 的实际外形，是 Gerber 与铣边（routing）的依据。
常见问题：板框缺失、板框未闭合（有缺口）、板框尺寸异常（过大/过小）。
"""

from __future__ import annotations

from typing import Dict, List, Tuple

from ..models import Board, Issue, SEVERITY_ERROR, SEVERITY_WARN
from .base import Rule, RuleConfig

# 端点闭合判定的坐标容差（mil）。工程浮点坐标常有微小误差。
_ENDPOINT_TOLERANCE = 0.5


def _quantize(pt: Tuple[float, float]) -> Tuple[float, float]:
    """把坐标点按容差量化，用于端点配对。"""
    return (round(pt[0] / _ENDPOINT_TOLERANCE), round(pt[1] / _ENDPOINT_TOLERANCE))


class OutlineMissingRule(Rule):
    """板框缺失：工程内没有任何板框图元，无法生成可靠外形。"""

    id = "DFM-OUTLINE-001"
    title = "板框缺失"

    def check(self, board: Board, cfg: RuleConfig) -> List[Issue]:
        if board.outlines:
            return []
        return [
            Issue(
                rule_id=self.id,
                severity=SEVERITY_ERROR,
                message="工程中未找到任何板框图元（板框层为空或未识别）",
                object_type="BOARD",
                hint="请在板框层（Board Outline）绘制封闭外形；这是投板铣边的依据。",
            )
        ]


class OutlineClosedRule(Rule):
    """板框闭合性：把线段端点配对，存在未配对端点即为缺口。

    POLY 自身首尾若重合视为闭合；LINE/ARC 通过端点出现次数判断
    （闭合多边形中每个端点应恰好属于两条线段）。
    """

    id = "DFM-OUTLINE-002"
    title = "板框未闭合"

    def check(self, board: Board, cfg: RuleConfig) -> List[Issue]:
        if not board.outlines:
            return []  # 缺失由 OUTLINE-001 负责，避免重复报错

        degree: Dict[Tuple[float, float], int] = {}
        for o in board.outlines:
            if o.kind == "POLY" and _quantize(o.start) == _quantize(o.end):
                continue  # 自闭合多边形，不贡献开放端点
            for pt in (o.start, o.end):
                q = _quantize(pt)
                degree[q] = degree.get(q, 0) + 1

        open_points = [(q[0] * _ENDPOINT_TOLERANCE, q[1] * _ENDPOINT_TOLERANCE)
                       for q, count in degree.items() if count % 2 != 0]
        if not open_points:
            return []

        preview = "、".join(f"({x:g}, {y:g})" for x, y in sorted(open_points)[:4])
        return [
            Issue(
                rule_id=self.id,
                severity=SEVERITY_ERROR,
                message=f"板框存在 {len(open_points)} 个未闭合端点，例如 {preview}",
                object_type="BOARD",
                hint="板框必须首尾相连形成封闭区域，否则无法生成 Gerber 外形与铣边路径。",
            )
        ]


class OutlineSizeRule(Rule):
    """板框尺寸异常：外接矩形任意一边过小或过大。"""

    id = "DFM-OUTLINE-003"
    title = "板框尺寸异常"

    def check(self, board: Board, cfg: RuleConfig) -> List[Issue]:
        if not board.outlines:
            return []

        xs: List[float] = []
        ys: List[float] = []
        for o in board.outlines:
            xs.extend([o.start[0], o.end[0]])
            ys.extend([o.start[1], o.end[1]])
        width = max(xs) - min(xs)
        height = max(ys) - min(ys)
        span = max(width, height)

        issues: List[Issue] = []
        if 0 < span < cfg.min_outline_size:
            issues.append(
                Issue(
                    rule_id=self.id,
                    severity=SEVERITY_WARN,
                    message=f"板框尺寸异常：外接框 {width:g} × {height:g} mil，"
                    f"小于最小值 {cfg.min_outline_size:g} mil",
                    object_type="BOARD",
                    measured=span,
                    limit=cfg.min_outline_size,
                    hint="确认板框是否误画或比例错误；过小尺寸可能无法制造。",
                )
            )
        elif span > cfg.max_outline_size:
            issues.append(
                Issue(
                    rule_id=self.id,
                    severity=SEVERITY_WARN,
                    message=f"板框尺寸异常：外接框 {width:g} × {height:g} mil，"
                    f"超过最大值 {cfg.max_outline_size:g} mil",
                    object_type="BOARD",
                    measured=span,
                    limit=cfg.max_outline_size,
                    hint="确认板框坐标是否异常；过大尺寸通常意味着单位或坐标错误。",
                )
            )
        return issues


ALL_RULES = [OutlineMissingRule(), OutlineClosedRule(), OutlineSizeRule()]
