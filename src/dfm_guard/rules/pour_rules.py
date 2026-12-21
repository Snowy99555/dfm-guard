"""覆铜（POUR / POURED）DFM 检查规则。

覆铜常见问题：细铜皮（neck 过细，蚀刻易断）、孤岛（孤立铜区浮置）、
覆铜贴近板框（铣边后露铜/铜皮外露）。
"""

from __future__ import annotations

from typing import List

from ..geometry import (
    extract_points,
    min_distance_to_segments,
    outline_segments,
    polygon_area,
)
from ..models import Board, Issue, SEVERITY_WARN
from .base import Rule, RuleConfig


class PourThinNeckRule(Rule):
    """细铜皮：SOLID 覆铜的最小细度 neck 低于工艺下限。

    neck=0 表示关闭生产优化（官方定义），不视为缺陷，跳过。
    """

    id = "DFM-POUR-001"
    title = "覆铜细铜皮"

    def check(self, board: Board, cfg: RuleConfig) -> List[Issue]:
        issues: List[Issue] = []
        for pour in board.pours:
            neck = pour.neck_width
            if 0 < neck < cfg.min_pour_neck:
                issues.append(
                    Issue(
                        rule_id=self.id,
                        severity=SEVERITY_WARN,
                        message=f"覆铜 {pour.id}（{pour.name or pour.net_name or '-'}）最小细度 "
                        f"{neck:g} mil，低于建议值 {cfg.min_pour_neck:g} mil",
                        object_id=pour.id,
                        object_type="POUR",
                        measured=neck,
                        limit=cfg.min_pour_neck,
                        hint="过细的铜皮在蚀刻中容易断裂或翘起；建议增大 neck 或调整覆铜形状。",
                    )
                )
        return issues


class PourIslandRule(Rule):
    """孤岛：keepIsland=1 保留孤岛，或覆铜结果中出现小面积孤立铜区。"""

    id = "DFM-POUR-002"
    title = "覆铜孤岛"

    def check(self, board: Board, cfg: RuleConfig) -> List[Issue]:
        issues: List[Issue] = []

        # 情况一：显式开启保留孤岛
        for pour in board.pours:
            if pour.keep_island == 1:
                issues.append(
                    Issue(
                        rule_id=self.id,
                        severity=SEVERITY_WARN,
                        message=f"覆铜 {pour.id}（{pour.name or pour.net_name or '-'}）开启了"
                        f"保留孤岛（keepIsland=1），可能产生浮置铜区",
                        object_id=pour.id,
                        object_type="POUR",
                        hint="建议关闭 keepIsland 移除孤岛，或为孤岛补接地过孔，避免浮置铜影响信号。",
                    )
                )

        # 情况二：覆铜结果里面积过小的独立铜区（视为疑似孤岛）
        pour_ids = {p.id for p in board.pours}
        for poured in board.poured:
            if poured.target_id and poured.target_id not in pour_ids:
                continue
            pts = extract_points(poured.path)
            area = polygon_area(pts)
            if 0 < area < cfg.min_island_area:
                issues.append(
                    Issue(
                        rule_id=self.id,
                        severity=SEVERITY_WARN,
                        message=f"覆铜结果 {poured.id} 面积仅 {area:.0f} mil²，"
                        f"疑似孤岛（阈值 {cfg.min_island_area:.0f} mil²）",
                        object_id=poured.id,
                        object_type="POURED",
                        measured=area,
                        limit=cfg.min_island_area,
                        hint="小面积孤立铜区建议移除或接地处理。",
                    )
                )
        return issues


class PourToOutlineRule(Rule):
    """覆铜贴板框：覆铜区域顶点到板框线段距离低于工艺下限。

    铣边后铜皮距板边过近可能导致露铜/毛刺，需预留间距。
    """

    id = "DFM-POUR-003"
    title = "覆铜到板框间距不足"

    def check(self, board: Board, cfg: RuleConfig) -> List[Issue]:
        if not board.pours or not board.outlines:
            return []

        segments = outline_segments(board.outlines)
        issues: List[Issue] = []
        for pour in board.pours:
            pts = extract_points(pour.path)
            dist = min_distance_to_segments(pts, segments)
            if 0 <= dist < cfg.min_pour_to_outline:
                issues.append(
                    Issue(
                        rule_id=self.id,
                        severity=SEVERITY_WARN,
                        message=f"覆铜 {pour.id}（{pour.name or pour.net_name or '-'}）"
                        f"距板框仅 {dist:g} mil，低于建议值 {cfg.min_pour_to_outline:g} mil",
                        object_id=pour.id,
                        object_type="POUR",
                        measured=dist,
                        limit=cfg.min_pour_to_outline,
                        hint="覆铜应距板边预留间距（常见 0.25mm 以上），避免铣边露铜或铜皮外露。",
                    )
                )
        return issues


ALL_RULES = [PourThinNeckRule(), PourIslandRule(), PourToOutlineRule()]
