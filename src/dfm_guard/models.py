"""数据模型：把 .epcb2 的记录映射成强类型对象。

所有几何尺寸单位与工程文件一致（嘉立创EDA内部单位，通常为 mil）。
单位换算在 rules 层完成，模型层保持原始数值。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class Via:
    """过孔记录 (type=VIA)。字段参照官方 pad_via.md。"""

    id: str
    center_x: float
    center_y: float
    hole_diameter: float  # 钻孔直径
    via_diameter: float  # 焊盘直径
    net_name: Optional[str] = None
    rule_name: Optional[str] = None
    via_type: int = 0  # 0 普通过孔, 1 缝合孔
    layer_start: Optional[int] = None
    layer_end: Optional[int] = None
    raw: Dict[str, Any] = field(default_factory=dict)

    @property
    def annular_ring(self) -> float:
        """环宽 = (焊盘直径 - 钻孔直径) / 2。"""
        return (self.via_diameter - self.hole_diameter) / 2.0


@dataclass
class Hole:
    """焊盘上的孔。shape 取 ROUND/RECT/NGON/POLY。"""

    shape: str
    width: float = 0.0
    height: float = 0.0
    diameter: float = 0.0
    vertices: int = 0


@dataclass
class Pad:
    """焊盘记录 (type=PAD)。字段参照官方 pad_via.md。"""

    id: str
    center_x: float
    center_y: float
    net_name: Optional[str] = None
    layer_id: Optional[int] = None
    num: Optional[str] = None
    hole: Optional[Hole] = None
    plated: bool = True
    pad_type: Optional[int] = None
    raw: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Track:
    """导线记录 (LINE / ARC / POLY)。字段参照官方 shape.md。"""

    id: str
    kind: str  # LINE / ARC / POLY
    width: float
    layer_id: Optional[int]
    net_name: Optional[str] = None
    raw: Dict[str, Any] = field(default_factory=dict)


@dataclass
class BoardOutline:
    """板框图元：画在板框层上的 LINE / ARC / POLY。

    坐标与工程文件一致（通常为 mil）。LINE/ARC 用 start/end 两点，
    POLY 用 path 首末点，均用于闭合性判断。
    """

    id: str
    kind: str  # LINE / ARC / POLY
    layer_id: int
    start: tuple[float, float]
    end: tuple[float, float]
    width: float = 0.0
    raw: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Pour:
    """覆铜边框记录 (type=POUR)。字段参照官方 shape.md。

    pour_type 保留原始数组：
      ["SOLID", neck]  neck=最小覆铜细度（0 表示关闭生产优化）
      ["LINE", mode, angle, width, gap]
    """

    id: str
    layer_id: int
    net_name: Optional[str] = None
    name: str = ""
    width: float = 0.0  # 覆铜边框线宽
    pour_type: List[Any] = field(default_factory=list)
    keep_island: int = 0
    path: List[Any] = field(default_factory=list)
    raw: Dict[str, Any] = field(default_factory=dict)

    @property
    def pour_kind(self) -> str:
        return str(self.pour_type[0]).upper() if self.pour_type else "SOLID"

    @property
    def neck_width(self) -> float:
        """SOLID 模式的最小覆铜细度；无则 0。"""
        if self.pour_kind == "SOLID" and len(self.pour_type) > 1:
            try:
                return float(self.pour_type[1])
            except (TypeError, ValueError):
                return 0.0
        return 0.0


@dataclass
class Poured:
    """覆铜结果记录 (type=POURED)，target_id 指向 POUR。"""

    id: str
    target_id: str
    stroke_width: float = 0.0
    fill: int = 1
    path: List[Any] = field(default_factory=list)
    raw: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SilkText:
    """丝印文字记录 (type=STRING)。字段参照官方 text.md。"""

    id: str
    text: str
    position_x: float
    position_y: float
    layer_id: int
    font_size: float = 0.0
    stroke_width: float = 0.0
    width: float = 0.0   # 文字包围盒宽（官方：height 字段实为宽）
    height: float = 0.0  # 文字包围盒高
    angle: float = 0.0
    mirror: int = 0
    raw: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Layer:
    """层记录 (type=LAYER)。"""

    id: int
    layer_type: str
    name: str
    status: int = 1


@dataclass
class DesignRule:
    """设计规则记录 (type=RULE)。"""

    id: str
    rule_type: Optional[str] = None
    rule_name: Optional[str] = None
    state: int = 0
    context: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Board:
    """一张 PCB 的解析结果。"""

    name: str
    unit: str = "mil"
    vias: List[Via] = field(default_factory=list)
    pads: List[Pad] = field(default_factory=list)
    tracks: List[Track] = field(default_factory=list)
    outlines: List[BoardOutline] = field(default_factory=list)
    outline_layer_ids: set[int] = field(default_factory=set)
    pours: List[Pour] = field(default_factory=list)
    poured: List[Poured] = field(default_factory=list)
    silk_texts: List[SilkText] = field(default_factory=list)
    silk_shapes: List[Track] = field(default_factory=list)
    silk_layer_ids: set[int] = field(default_factory=set)
    layers: List[Layer] = field(default_factory=list)
    rules: List[DesignRule] = field(default_factory=list)
    raw_counts: Dict[str, int] = field(default_factory=dict)

    @property
    def signal_layers(self) -> List[Layer]:
        return [l for l in self.layers if l.layer_type in ("TOP", "BOTTOM", "SIGNAL", "PLANE")]


SEVERITY_ERROR = "ERROR"
SEVERITY_WARN = "WARN"
SEVERITY_INFO = "INFO"


@dataclass
class Issue:
    """一条检查结果。"""

    rule_id: str
    severity: str
    message: str
    object_id: Optional[str] = None
    object_type: Optional[str] = None
    measured: Optional[float] = None
    limit: Optional[float] = None
    unit: str = "mil"
    hint: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "severity": self.severity,
            "message": self.message,
            "object_id": self.object_id,
            "object_type": self.object_type,
            "measured": self.measured,
            "limit": self.limit,
            "unit": self.unit,
            "hint": self.hint,
        }


@dataclass
class Report:
    """一次检查的完整报告。"""

    project: str
    board: str
    issues: List[Issue] = field(default_factory=list)
    stats: Dict[str, Any] = field(default_factory=dict)

    def count(self, severity: str) -> int:
        return sum(1 for i in self.issues if i.severity == severity)

    @property
    def passed(self) -> bool:
        return self.count(SEVERITY_ERROR) == 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "project": self.project,
            "board": self.board,
            "passed": self.passed,
            "summary": {
                "error": self.count(SEVERITY_ERROR),
                "warn": self.count(SEVERITY_WARN),
                "info": self.count(SEVERITY_INFO),
            },
            "stats": self.stats,
            "issues": [i.to_dict() for i in self.issues],
        }
