"""规则基类与默认阈值配置。

单位约定：阈值以 mil 存储（嘉立创EDA内部单位常见为 mil）。
当用户以 mm 查看时，report 层负责换算显示。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import List

from ..models import Board, Issue


@dataclass
class RuleConfig:
    """板厂能力阈值。数值单位 = mil。"""

    min_via_annular_ring: float = 6.0      # 最小过孔环宽
    min_via_hole: float = 8.0              # 最小钻孔直径
    min_pad_annular_ring: float = 6.0      # 最小焊盘环宽
    min_hole_to_hole: float = 8.0          # 最小孔间距（同网络可放宽）
    max_via_diameter: float = 40.0         # 过孔最大直径（提示）
    min_track_width: float = 6.0           # 信号线最小线宽（约 0.15mm）
    min_outline_size: float = 100.0        # 板框最小尺寸（约 2.54mm，过小视为异常）
    max_outline_size: float = 40000.0      # 板框最大尺寸（约 1016mm，过大视为异常）
    min_pour_neck: float = 10.0            # 最小覆铜细度 neck（约 0.25mm）
    min_pour_to_outline: float = 10.0      # 覆铜到板框最小间距（约 0.25mm）
    min_island_area: float = 10000.0       # 覆铜孤岛判定面积（mil²，约 6.5mm²）
    min_silk_width: float = 6.0            # 丝印最小线宽（约 0.15mm）
    silk_pad_clearance: float = 0.0        # 丝印与焊盘的额外间距（mil，0=仅判重叠）

    @classmethod
    def load(cls, path: Path) -> "RuleConfig":
        data = json.loads(path.read_text(encoding="utf-8"))
        return cls(**{k: data[k] for k in cls.__dataclass_fields__ if k in data})

    def save(self, path: Path) -> None:
        path.write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False), encoding="utf-8")


class Rule:
    """规则接口。子类实现 id / check。"""

    id: str = "BASE"
    title: str = ""

    def check(self, board: Board, cfg: RuleConfig) -> List[Issue]:
        raise NotImplementedError


# mil <-> mm
MIL_TO_MM = 0.0254


def to_display(value: float, unit: str) -> float:
    """把 mil 数值换算为显示单位。"""
    if unit == "mm":
        return round(value * MIL_TO_MM, 4)
    return round(value, 4)
