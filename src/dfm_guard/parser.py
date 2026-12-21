"""`.eprj3` / `.epcb2` 解析器。

嘉立创EDA专业版的文件夹工程 (.eprj3) 中，PCB 源码存于 pcb/*.epcb2。
该文件是"记录流"：每行一条记录，形如
    {"type":"VIA","id":"e1","ticket":1}||{ ...payload... }|
左侧是记录头，右侧是负载，用 "||" 分隔，行尾可能有 "|"。

本模块只依赖标准库，只读、不修改工程文件。
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

from .models import Board, BoardOutline, DesignRule, Hole, Layer, Pad, Poured, Pour, SilkText, Track, Via


class ParseError(Exception):
    """工程格式无法解析。"""


def _split_record(line: str) -> Optional[Tuple[Dict[str, Any], Dict[str, Any]]]:
    """解析单行记录，返回 (header, payload)。空行/非记录行返回 None。"""
    line = line.strip()
    if not line or "||" not in line:
        return None
    head, payload = line.split("||", 1)
    payload = payload.strip().rstrip("|")
    try:
        h = json.loads(head)
        p = json.loads(payload) if payload else {}
    except json.JSONDecodeError:
        return None
    if not isinstance(h, dict) or not isinstance(p, dict):
        return None
    return h, p


def iter_records(path: Path) -> Iterable[Tuple[Dict[str, Any], Dict[str, Any]]]:
    """逐行读取 .epcb2，产出 (header, payload)。"""
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for lineno, line in enumerate(f, 1):
            rec = _split_record(line)
            if rec is None:
                continue
            yield rec


def _num(value: Any, default: float = 0.0) -> float:
    """把可能是数字或字符串的值转成 float。"""
    if value is None:
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def parse_hole(raw: Any) -> Optional[Hole]:
    """解析焊盘的 hole 字段。

    官方示例: hole 为 ["参考孔"]；实际数据通常为
      null / ["ROUND", w, h] / ["RECT", w, h] / ["NGON", d, n] / ["POLY", ...]
    这里做宽容解析，取能识别的形状与尺寸。
    """
    if not raw or not isinstance(raw, (list, tuple)):
        return None
    shape = str(raw[0]).upper() if raw else ""
    if shape in ("ROUND", "RECT"):
        w = _num(raw[1]) if len(raw) > 1 else 0.0
        h = _num(raw[2]) if len(raw) > 2 else w
        return Hole(shape=shape, width=w, height=h, diameter=max(w, h))
    if shape == "NGON":
        d = _num(raw[1]) if len(raw) > 1 else 0.0
        n = int(_num(raw[2])) if len(raw) > 2 else 0
        return Hole(shape=shape, diameter=d, vertices=n)
    if shape == "POLY":
        return Hole(shape=shape)
    # ["参考孔"] 之类的占位：无法取尺寸，保留形状名
    return Hole(shape=shape or "UNKNOWN")


def _is_outline_layer(layer_type: str, layer_name: str) -> bool:
    """判断一个层是否为板框层（宽容匹配）。

    嘉立创官方没有为板框层公布独立的 layer.md，不同版本字段取值不一致，
    因此按 layerType / layerName 中的关键字识别，兼容中英文与常见别名。
    """
    text = f"{layer_type} {layer_name}".upper()
    for kw in ("OUTLINE", "BOARD_OUTLINE", "BOARD", "板框", "边框", "外形"):
        if kw.upper() in text:
            return True
    return False


def _is_silk_layer(layer_type: str, layer_name: str) -> bool:
    """判断是否为丝印层：layerType/layerName 含 SILK 或 丝印。"""
    text = f"{layer_type} {layer_name}".upper()
    return "SILK" in text or "丝印" in text


def _poly_endpoints(path: Any) -> tuple[tuple[float, float], tuple[float, float]]:
    """从 POLY 的 path 数组提取首末坐标点。

    path 形如 [300, 200, "L", 400, 200, ...] 或 [["R", ...]]。
    取所有出现的数字对，首对为起点、末对为终点；取不到时返回 (0,0)。
    """
    nums: List[float] = []
    if isinstance(path, (list, tuple)):
        for item in path:
            if isinstance(item, (list, tuple)):
                for sub in item:
                    if isinstance(sub, (int, float)):
                        nums.append(float(sub))
            elif isinstance(item, (int, float)):
                nums.append(float(item))
    if len(nums) >= 4:
        return (nums[0], nums[1]), (nums[-2], nums[-1])
    return (0.0, 0.0), (0.0, 0.0)


def parse_pcb(path: Path, name: Optional[str] = None) -> Board:
    """解析一个 .epcb2 文件为 Board 对象。"""
    if not path.exists():
        raise ParseError(f"PCB 文件不存在: {path}")

    board = Board(name=name or path.stem)
    counts: Dict[str, int] = {}
    records = list(iter_records(path))

    # 第一遍：收集层定义，识别板框层 id
    for header, payload in records:
        if str(header.get("type", "")).upper() == "LAYER":
            ltype = str(payload.get("layerType", ""))
            lname = str(payload.get("layerName", ""))
            lid = int(_num(header.get("id"), -1))
            if _is_outline_layer(ltype, lname):
                board.outline_layer_ids.add(lid)
            if _is_silk_layer(ltype, lname):
                board.silk_layer_ids.add(lid)

    # 第二遍：解析各记录
    for header, payload in records:
        typ = str(header.get("type", "")).upper()
        counts[typ] = counts.get(typ, 0) + 1

        if typ == "VIA":
            board.vias.append(
                Via(
                    id=str(header.get("id", "")),
                    center_x=_num(payload.get("centerX")),
                    center_y=_num(payload.get("centerY")),
                    hole_diameter=_num(payload.get("holeDiameter")),
                    via_diameter=_num(payload.get("viaDiameter")),
                    net_name=payload.get("netName"),
                    rule_name=payload.get("ruleName"),
                    via_type=int(_num(payload.get("viaType"), 0)),
                    raw=payload,
                )
            )
        elif typ == "PAD":
            board.pads.append(
                Pad(
                    id=str(header.get("id", "")),
                    center_x=_num(payload.get("centerX")),
                    center_y=_num(payload.get("centerY")),
                    net_name=payload.get("netName"),
                    layer_id=int(_num(payload.get("layerId"), -1))
                    if payload.get("layerId") is not None
                    else None,
                    num=str(payload["num"]) if payload.get("num") is not None else None,
                    hole=parse_hole(payload.get("hole")),
                    plated=bool(_num(payload.get("plated"), 1)),
                    pad_type=int(_num(payload.get("padType"), 0))
                    if payload.get("padType") is not None
                    else None,
                    raw=payload,
                )
            )
        elif typ in ("LINE", "ARC", "CARC", "POLY"):
            width = _num(payload.get("width"))
            layer_id = (
                int(_num(payload.get("layerId"), -1))
                if payload.get("layerId") is not None
                else -1
            )
            # 板框层上的图元归入 outlines，不参与导线线宽检查
            if layer_id in board.outline_layer_ids:
                if typ == "POLY":
                    start, end = _poly_endpoints(payload.get("path"))
                else:
                    start = (_num(payload.get("startX")), _num(payload.get("startY")))
                    end = (_num(payload.get("endX")), _num(payload.get("endY")))
                board.outlines.append(
                    BoardOutline(
                        id=str(header.get("id", "")),
                        kind=typ,
                        layer_id=layer_id,
                        start=start,
                        end=end,
                        width=width,
                        raw=payload,
                    )
                )
            elif layer_id in board.silk_layer_ids:
                # 丝印层图元：归为丝印图形，不做导线线宽检查
                board.silk_shapes.append(
                    Track(
                        id=str(header.get("id", "")),
                        kind=typ,
                        width=width,
                        layer_id=layer_id,
                        net_name=payload.get("netName"),
                        raw=payload,
                    )
                )
            elif width > 0:  # POLY 折线也可能只是图形，线宽为 0 时跳过
                board.tracks.append(
                    Track(
                        id=str(header.get("id", "")),
                        kind=typ,
                        width=width,
                        layer_id=layer_id,
                        net_name=payload.get("netName"),
                        raw=payload,
                    )
                )
        elif typ == "STRING":
            board.silk_texts.append(
                SilkText(
                    id=str(header.get("id", "")),
                    text=str(payload.get("text", "")),
                    position_x=_num(payload.get("positionX")),
                    position_y=_num(payload.get("positionY")),
                    layer_id=int(_num(payload.get("layerId"), -1))
                    if payload.get("layerId") is not None
                    else -1,
                    font_size=_num(payload.get("fontSize")),
                    stroke_width=_num(payload.get("strokeWidth")),
                    width=_num(payload.get("width")),
                    height=_num(payload.get("height")),
                    angle=_num(payload.get("angle")),
                    mirror=int(_num(payload.get("mirror"), 0)),
                    raw=payload,
                )
            )
        elif typ == "POUR":
            board.pours.append(
                Pour(
                    id=str(header.get("id", "")),
                    layer_id=int(_num(payload.get("layerId"), -1))
                    if payload.get("layerId") is not None
                    else -1,
                    net_name=payload.get("netName"),
                    name=str(payload.get("name", "")),
                    width=_num(payload.get("width")),
                    pour_type=payload.get("pourType") or [],
                    keep_island=int(_num(payload.get("keepIsland"), 0)),
                    path=payload.get("path") or [],
                    raw=payload,
                )
            )
        elif typ == "POURED":
            board.poured.append(
                Poured(
                    id=str(header.get("id", "")),
                    target_id=str(payload.get("targetId", "")),
                    stroke_width=_num(payload.get("strokeWidth")),
                    fill=int(_num(payload.get("fill"), 1)),
                    path=payload.get("path") or [],
                    raw=payload,
                )
            )
        elif typ == "LAYER":
            board.layers.append(
                Layer(
                    id=int(_num(header.get("id"), -1)),
                    layer_type=str(payload.get("layerType", "")),
                    name=str(payload.get("layerName", "")),
                    status=int(_num(payload.get("status"), 1)),
                )
            )
        elif typ == "RULE":
            board.rules.append(
                DesignRule(
                    id=str(header.get("id", "")),
                    rule_type=payload.get("ruleType"),
                    rule_name=payload.get("ruleName"),
                    state=int(_num(payload.get("ruleState"), 0)),
                    context=payload.get("ruleContext") or {},
                )
            )
        elif typ == "CANVAS":
            unit = payload.get("unit")
            if isinstance(unit, str):
                board.unit = unit.lower()

    board.raw_counts = counts
    return board


def find_project_root(path: Path) -> Path:
    """接受 .eprj3 文件、工程目录或 .epcb2 文件，返回工程根目录。"""
    path = Path(path)
    if path.is_dir():
        return path
    if path.suffix == ".epcb2":
        # pcb/xxx.epcb2 -> 上一级是工程根
        return path.parent.parent
    if path.suffix == ".eprj3":
        return path.parent
    raise ParseError(f"无法识别的工程路径: {path}")


def discover_pcbs(root: Path) -> List[Path]:
    """列出工程内所有 .epcb2 文件。"""
    root = find_project_root(root)
    return sorted((root / "pcb").glob("*.epcb2")) if (root / "pcb").exists() else []


def parse_project(path: Path) -> List[Board]:
    """解析整个工程，返回所有 PCB 的 Board 列表。"""
    pcb_files = discover_pcbs(path)
    if not pcb_files:
        raise ParseError(f"工程内未找到 .epcb2 PCB 文件: {path}")
    return [parse_pcb(p) for p in pcb_files]
