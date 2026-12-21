"""焊盘（PAD）DFM 检查规则。"""

from __future__ import annotations

from typing import List

from ..models import Board, Issue, SEVERITY_ERROR, SEVERITY_WARN
from .base import Rule, RuleConfig


class PadHoleRingRule(Rule):
    """金属化孔焊盘环宽：焊盘最小尺寸 - 孔尺寸 的一半。

    注意：官方格式里焊盘尺寸存于 defaultPad（参考焊盘），孔存于 hole（参考孔）。
    若两者都无法取得数值（占位符形式），则跳过，避免误报。
    """

    id = "DFM-PAD-001"
    title = "焊盘环宽不足"

    def check(self, board: Board, cfg: RuleConfig) -> List[Issue]:
        issues: List[Issue] = []
        for pad in board.pads:
            hole = pad.hole
            if hole is None or hole.diameter <= 0:
                continue
            # 尝试从 defaultPad 取焊盘尺寸；占位符时跳过
            default_pad = pad.raw.get("defaultPad")
            pad_size = 0.0
            if isinstance(default_pad, (list, tuple)) and len(default_pad) >= 2:
                try:
                    pad_size = float(default_pad[1])
                except (TypeError, ValueError):
                    pad_size = 0.0
            if pad_size <= 0:
                continue
            ring = (pad_size - hole.diameter) / 2.0
            if ring < cfg.min_pad_annular_ring:
                issues.append(
                    Issue(
                        rule_id=self.id,
                        severity=SEVERITY_ERROR if pad.plated else SEVERITY_WARN,
                        message=f"焊盘 {pad.id} 环宽不足：实测 {ring:.2f} mil，"
                        f"低于阈值 {cfg.min_pad_annular_ring:.2f} mil",
                        object_id=pad.id,
                        object_type="PAD",
                        measured=ring,
                        limit=cfg.min_pad_annular_ring,
                        hint="增大焊盘直径或减小钻孔；插件孔建议环宽 ≥ 0.15mm。",
                    )
                )
        return issues


class PadDrillMismatchRule(Rule):
    """孔尺寸为 0 但 plated=1（金属化孔必须有孔）的异常数据检查。"""

    id = "DFM-PAD-002"
    title = "焊盘钻孔数据异常"

    def check(self, board: Board, cfg: RuleConfig) -> List[Issue]:
        issues: List[Issue] = []
        for pad in board.pads:
            if pad.plated and pad.hole is not None and pad.hole.diameter == 0:
                issues.append(
                    Issue(
                        rule_id=self.id,
                        severity=SEVERITY_WARN,
                        message=f"焊盘 {pad.id} 标记为金属化孔但钻孔尺寸为 0，"
                        f"可能是数据占位符（hole={pad.hole.shape}），请人工核对",
                        object_id=pad.id,
                        object_type="PAD",
                        hint="若确为表贴焊盘，忽略；若为插件孔，请补全钻孔尺寸。",
                    )
                )
        return issues


ALL_RULES = [PadHoleRingRule(), PadDrillMismatchRule()]
