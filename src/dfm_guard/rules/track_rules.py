"""导线（LINE / ARC / POLY）DFM 检查规则。"""

from __future__ import annotations

from typing import List

from ..models import Board, Issue, SEVERITY_ERROR, SEVERITY_WARN
from .base import Rule, RuleConfig


class TrackMinWidthRule(Rule):
    """信号线线宽低于工艺下限。

    排除电源网络（VCC/GND/+/- 开头）与内层，因为这些常被刻意加宽/加细。
    """

    id = "DFM-TRACK-001"
    title = "导线线宽不足"

    def check(self, board: Board, cfg: RuleConfig) -> List[Issue]:
        issues: List[Issue] = []
        power_nets = ("vcc", "gnd", "+", "-", "v+", "v-")
        for track in board.tracks:
            net = (track.net_name or "").lower()
            if net.startswith(power_nets):
                continue
            if 0 < track.width < cfg.min_track_width:
                issues.append(
                    Issue(
                        rule_id=self.id,
                        severity=SEVERITY_WARN,
                        message=f"导线 {track.id}（{track.kind}，网络 {track.net_name or '-'}）"
                        f"线宽 {track.width:g} mil，低于建议值 {cfg.min_track_width:g} mil",
                        object_id=track.id,
                        object_type=track.kind,
                        measured=track.width,
                        limit=cfg.min_track_width,
                        hint="常规板厂最小线宽约 0.15mm（6 mil）；更细需确认板厂能力。",
                    )
                )
        return issues


ALL_RULES = [TrackMinWidthRule()]
