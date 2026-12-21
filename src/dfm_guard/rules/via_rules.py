"""过孔（VIA）DFM 检查规则。"""

from __future__ import annotations

import math
from typing import List

from ..models import Board, Issue, SEVERITY_ERROR, SEVERITY_WARN
from .base import Rule, RuleConfig


class ViaAnnularRingRule(Rule):
    """过孔环宽不足：viaDiameter - holeDiameter 的一半低于阈值。"""

    id = "DFM-VIA-001"
    title = "过孔环宽不足"

    def check(self, board: Board, cfg: RuleConfig) -> List[Issue]:
        issues: List[Issue] = []
        for via in board.vias:
            ring = via.annular_ring
            if ring < cfg.min_via_annular_ring:
                issues.append(
                    Issue(
                        rule_id=self.id,
                        severity=SEVERITY_ERROR,
                        message=f"过孔 {via.id} 环宽不足：实测 {ring:.2f} mil，低于阈值 "
                        f"{cfg.min_via_annular_ring:.2f} mil（焊盘 {via.via_diameter:g} / 钻孔 {via.hole_diameter:g}）",
                        object_id=via.id,
                        object_type="VIA",
                        measured=ring,
                        limit=cfg.min_via_annular_ring,
                        hint="增大 viaDiameter 或减小 holeDiameter；或选用 HDI/更小钻孔工艺。",
                    )
                )
        return issues


class ViaHoleMinRule(Rule):
    """钻孔低于工艺下限。"""

    id = "DFM-VIA-002"
    title = "过孔钻孔过小"

    def check(self, board: Board, cfg: RuleConfig) -> List[Issue]:
        issues: List[Issue] = []
        for via in board.vias:
            if 0 < via.hole_diameter < cfg.min_via_hole:
                issues.append(
                    Issue(
                        rule_id=self.id,
                        severity=SEVERITY_ERROR,
                        message=f"过孔 {via.id} 钻孔过小：{via.hole_diameter:g} mil，"
                        f"低于工艺下限 {cfg.min_via_hole:g} mil",
                        object_id=via.id,
                        object_type="VIA",
                        measured=via.hole_diameter,
                        limit=cfg.min_via_hole,
                        hint="常规板厂最小钻孔约 0.2mm（8 mil），更小需 HDI 激光孔。",
                    )
                )
        return issues


class ViaHoleToHoleRule(Rule):
    """孔间距过近（孔壁间距 = 中心距 - 两钻孔半径之和）。"""

    id = "DFM-VIA-003"
    title = "过孔孔间距不足"

    def check(self, board: Board, cfg: RuleConfig) -> List[Issue]:
        issues: List[Issue] = []
        vias = board.vias
        # 简单空间分桶，避免 O(n^2) 在大板上过慢
        bucket = 100.0
        cells: dict[tuple[int, int], list[int]] = {}
        for idx, v in enumerate(vias):
            key = (int(v.center_x // bucket), int(v.center_y // bucket))
            cells.setdefault(key, []).append(idx)

        seen: set[tuple[int, int]] = set()
        for idx, v in enumerate(vias):
            cx, cy = int(v.center_x // bucket), int(v.center_y // bucket)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for j in cells.get((cx + dx, cy + dy), []):
                        if j <= idx:
                            continue
                        pair = (idx, j)
                        if pair in seen:
                            continue
                        seen.add(pair)
                        other = vias[j]
                        dist = math.hypot(v.center_x - other.center_x, v.center_y - other.center_y)
                        edge_gap = dist - (v.hole_diameter + other.hole_diameter) / 2.0
                        if 0 <= edge_gap < cfg.min_hole_to_hole:
                            issues.append(
                                Issue(
                                    rule_id=self.id,
                                    severity=SEVERITY_WARN,
                                    message=f"过孔 {v.id} 与 {other.id} 孔壁间距 {edge_gap:.2f} mil，"
                                    f"低于建议值 {cfg.min_hole_to_hole:.2f} mil",
                                    object_id=v.id,
                                    object_type="VIA",
                                    measured=edge_gap,
                                    limit=cfg.min_hole_to_hole,
                                    hint="拉开两孔距离，或确认是否为同网络可接受的密集过孔。",
                                )
                            )
        return issues


class ViaMaxDiameterRule(Rule):
    """过孔直径过大（提示性）。"""

    id = "DFM-VIA-004"
    title = "过孔直径偏大"

    def check(self, board: Board, cfg: RuleConfig) -> List[Issue]:
        issues: List[Issue] = []
        for via in board.vias:
            if via.via_diameter > cfg.max_via_diameter:
                issues.append(
                    Issue(
                        rule_id=self.id,
                        severity=SEVERITY_WARN,
                        message=f"过孔 {via.id} 直径 {via.via_diameter:g} mil 超过常规上限 "
                        f"{cfg.max_via_diameter:g} mil，可能占用过多布线空间",
                        object_id=via.id,
                        object_type="VIA",
                        measured=via.via_diameter,
                        limit=cfg.max_via_diameter,
                        hint="确认是否为散热/大电流过孔；否则减小焊盘直径。",
                    )
                )
        return issues


ALL_RULES = [
    ViaAnnularRingRule(),
    ViaHoleMinRule(),
    ViaHoleToHoleRule(),
    ViaMaxDiameterRule(),
]
