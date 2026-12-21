"""丝印（STRING / 丝印层图元）DFM 检查规则。

丝印常见问题：文字压在焊盘上（生产时被覆盖或与焊盘重叠）、
丝印超出板框（铣边后被切掉）、丝印线宽过细（印刷不清）。
"""

from __future__ import annotations

import math
from typing import List, Tuple

from ..models import Board, Issue, SEVERITY_WARN
from .base import Rule, RuleConfig


def _text_bbox(text_obj, default_size: float) -> Tuple[float, float, float, float]:
    """估算文字包围盒 (x1, y1, x2, y2)。

    官方 width/height 为包围盒尺寸（文档注释里二者含义写反，这里按数值用）。
    缺失时用字号与字数估算。以 position 为中心。
    """
    w = text_obj.width or 0.0
    h = text_obj.height or 0.0
    fs = text_obj.font_size or default_size
    if w <= 0:
        w = max(len(text_obj.text), 1) * fs * 0.6
    if h <= 0:
        h = fs
    hw, hh = w / 2.0, h / 2.0
    cx, cy = text_obj.position_x, text_obj.position_y
    return cx - hw, cy - hh, cx + hw, cy + hh


def _bbox_contains_point(bbox, px: float, py: float, margin: float) -> bool:
    x1, y1, x2, y2 = bbox
    return (x1 - margin) <= px <= (x2 + margin) and (y1 - margin) <= py <= (y2 + margin)


class SilkOverPadRule(Rule):
    """丝印压焊盘：文字包围盒覆盖焊盘中心，印刷会落在焊盘上。"""

    id = "DFM-SILK-001"
    title = "丝印压焊盘"

    def check(self, board: Board, cfg: RuleConfig) -> List[Issue]:
        if not board.silk_texts or not board.pads:
            return []
        issues: List[Issue] = []
        for text_obj in board.silk_texts:
            bbox = _text_bbox(text_obj, 40.0)
            for pad in board.pads:
                # 焊盘半径：优先钻孔直径，否则给一个保守默认值
                radius = pad.hole.diameter if pad.hole and pad.hole.diameter > 0 else 30.0
                margin = radius / 2.0 + cfg.silk_pad_clearance
                if _bbox_contains_point(bbox, pad.center_x, pad.center_y, margin):
                    issues.append(
                        Issue(
                            rule_id=self.id,
                            severity=SEVERITY_WARN,
                            message=f"丝印文字 \"{text_obj.text}\"（{text_obj.id}）"
                            f"压在焊盘 {pad.id} 上",
                            object_id=text_obj.id,
                            object_type="STRING",
                            hint="丝印落在焊盘上会被阻焊开窗覆盖或被焊接遮挡，应移开文字或缩小字号。",
                        )
                    )
        return issues


class SilkOutsideOutlineRule(Rule):
    """丝印超出板框：文字包围盒任一角落在板框外接矩形之外。"""

    id = "DFM-SILK-002"
    title = "丝印超出板框"

    def check(self, board: Board, cfg: RuleConfig) -> List[Issue]:
        if not board.silk_texts or not board.outlines:
            return []
        xs: List[float] = []
        ys: List[float] = []
        for o in board.outlines:
            xs.extend([o.start[0], o.end[0]])
            ys.extend([o.start[1], o.end[1]])
        bx1, bx2 = min(xs), max(xs)
        by1, by2 = min(ys), max(ys)

        issues: List[Issue] = []
        for text_obj in board.silk_texts:
            x1, y1, x2, y2 = _text_bbox(text_obj, 40.0)
            if x1 < bx1 or x2 > bx2 or y1 < by1 or y2 > by2:
                issues.append(
                    Issue(
                        rule_id=self.id,
                        severity=SEVERITY_WARN,
                        message=f"丝印文字 \"{text_obj.text}\"（{text_obj.id}）超出板框范围",
                        object_id=text_obj.id,
                        object_type="STRING",
                        hint="超出板框的丝印会在铣边时被切掉，应将文字移入板内。",
                    )
                )
        return issues


class SilkLineWidthRule(Rule):
    """丝印线宽过细：丝印层上的 LINE 宽度低于工艺下限。"""

    id = "DFM-SILK-003"
    title = "丝印线宽过细"

    def check(self, board: Board, cfg: RuleConfig) -> List[Issue]:
        issues: List[Issue] = []
        for shape in board.silk_shapes:
            if shape.kind != "LINE":
                continue
            if 0 < shape.width < cfg.min_silk_width:
                issues.append(
                    Issue(
                        rule_id=self.id,
                        severity=SEVERITY_WARN,
                        message=f"丝印线 {shape.id} 线宽 {shape.width:g} mil，"
                        f"低于建议值 {cfg.min_silk_width:g} mil",
                        object_id=shape.id,
                        object_type="SILK_LINE",
                        measured=shape.width,
                        limit=cfg.min_silk_width,
                        hint="过细的丝印线印刷后可能断续不清，建议加粗到 0.15mm 以上。",
                    )
                )
        return issues


ALL_RULES = [SilkOverPadRule(), SilkOutsideOutlineRule(), SilkLineWidthRule()]
