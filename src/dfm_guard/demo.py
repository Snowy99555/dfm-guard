"""生成一个符合官方 .eprj3 格式的演示工程，含故意植入的 DFM 缺陷。

用途：
1. 让零基础用户在没有真实工程时也能跑通全流程；
2. 作为测试夹具的来源；
3. 作为演示视频的素材。
"""

from __future__ import annotations

import json
from pathlib import Path

from .models import Hole, Via

TAG = "#嘉立创EDA AI生态热身赛"


def _rec(typ: str, rid: str, ticket: int, payload: dict) -> str:
    head = json.dumps({"type": typ, "id": rid, "ticket": ticket}, ensure_ascii=False)
    body = json.dumps(payload, ensure_ascii=False)
    return f"{head}||{body}|"


def build_demo_project(target: Path) -> Path:
    """在 target 下创建 DemoBoard.eprj3 工程，返回工程根目录。"""
    root = target / "DemoBoard.eprj3"
    (root / "pcb").mkdir(parents=True, exist_ok=True)
    (root / "sch").mkdir(parents=True, exist_ok=True)

    # 工程索引
    (root / "DemoBoard.eprj3").write_text(
        json.dumps(
            {
                "type": "PROJECT",
                "name": "DemoBoard",
                "version": "1.0",
                "generator": "DFM Guard demo",
                "tag": TAG,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    lines = []
    ticket = 1
    # 文档头
    lines.append(
        json.dumps({"type": "DOCHEAD", "ticket": ticket}, ensure_ascii=False)
        + "||"
        + json.dumps({"docType": "PCB", "uuid": "demo-uuid-001", "client": "dfm-guard"}, ensure_ascii=False)
        + "|"
    )
    ticket += 1
    # 画布
    lines.append(
        _rec("CANVAS", "CANVAS", ticket, {"originX": 0, "originY": 0, "unit": "mm", "gridXSize": 10, "gridYSize": 10})
    )
    ticket += 1
    # 层
    for lid, ltype, lname in [
        (0, "TOP", "Top Layer"),
        (2, "BOTTOM", "Bottom Layer"),
        (3, "TOP_SILK", "Top Silkscreen Layer"),
        (11, "OUTLINE", "Board Outline Layer"),
    ]:
        lines.append(_rec("LAYER", str(lid), ticket, {"layerType": ltype, "layerName": lname, "status": 3}))
        ticket += 1

    # 过孔：3 个，含 2 个缺陷 + 1 个正常
    vias = [
        # 环宽不足：盘 10，孔 8 -> 环宽 1 mil (< 6)
        Via(id="via_bad_ring", center_x=100, center_y=100, hole_diameter=8, via_diameter=10, net_name="GND"),
        # 钻孔过小：孔 4 mil (< 8)
        Via(id="via_small_hole", center_x=300, center_y=100, hole_diameter=4, via_diameter=14, net_name="VCC"),
        # 正常：盘 24，孔 12 -> 环宽 6 mil (= 阈值，不报错)
        Via(id="via_ok", center_x=500, center_y=100, hole_diameter=12, via_diameter=24, net_name="SIG"),
    ]
    for v in vias:
        payload = {
            "netName": v.net_name,
            "centerX": v.center_x,
            "centerY": v.center_y,
            "holeDiameter": v.hole_diameter,
            "viaDiameter": v.via_diameter,
            "viaType": 0,
        }
        lines.append(_rec("VIA", v.id, ticket, payload))
        ticket += 1

    # 焊盘：1 个异常（金属化但尺寸占位符）
    lines.append(
        _rec(
            "PAD",
            "pad_1",
            ticket,
            {
                "netName": "GND",
                "layerId": 0,
                "num": "1",
                "centerX": 200,
                "centerY": 200,
                "hole": ["ROUND", 0, 0],
                "defaultPad": ["ROUND", 0],
                "plated": 1,
            },
        )
    )
    ticket += 1

    # 导线：1 条过细信号线（应报 WARN）+ 1 条正常电源线（应忽略）
    lines.append(
        _rec(
            "LINE",
            "track_thin",
            ticket,
            {"netName": "SIG", "layerId": 0, "startX": 100, "startY": 200, "endX": 300, "endY": 200, "width": 4},
        )
    )
    ticket += 1
    lines.append(
        _rec(
            "LINE",
            "track_power",
            ticket,
            {"netName": "GND", "layerId": 0, "startX": 100, "startY": 300, "endX": 500, "endY": 300, "width": 20},
        )
    )
    ticket += 1

    # 板框：layerId=11（板框层），3 条线构成的开口矩形（缺左边），
    # 用于验证"板框未闭合"规则命中；尺寸 1000×500 mil 属正常范围。
    for rid, sx, sy, ex, ey in [
        ("outline_top", 0, 0, 1000, 0),
        ("outline_right", 1000, 0, 1000, 500),
        ("outline_bottom", 1000, 500, 0, 500),
    ]:
        lines.append(
            _rec(
                "LINE",
                rid,
                ticket,
                {"netName": "", "layerId": 11, "startX": sx, "startY": sy,
                 "endX": ex, "endY": ey, "width": 6},
            )
        )
        ticket += 1

    # 覆铜：3 类缺陷各一个
    # 1) 细铜皮：SOLID neck=4 mil（< 10）
    lines.append(
        _rec(
            "POUR",
            "pour_thin_neck",
            ticket,
            {"netName": "GND", "layerId": 0, "name": "GND_Thin", "width": 6,
             "pourType": ["SOLID", 4], "keepIsland": 0,
             "path": [200, 350, "L", 800, 350, 800, 450, 200, 450]},
        )
    )
    ticket += 1
    # 2) 孤岛：keepIsland=1
    lines.append(
        _rec(
            "POUR",
            "pour_island",
            ticket,
            {"netName": "VCC", "layerId": 0, "name": "VCC_Island", "width": 6,
             "pourType": ["SOLID", 12], "keepIsland": 1,
             "path": [300, 50, "L", 700, 50, 700, 150, 300, 150]},
        )
    )
    ticket += 1
    # 覆铜结果：面积过小的小铜区（约 400 mil² << 10000）-> 疑似孤岛
    lines.append(
        _rec(
            "POURED",
            "poured_small",
            ticket,
            {"targetId": "pour_island", "strokeWidth": 0, "fill": 1,
             "path": [[500, 100, "L", 520, 100, 520, 120, 500, 120]]},
        )
    )
    ticket += 1
    # 3) 覆铜贴板框：顶点 (995, 5) 距板框顶边/右边约 5 mil（< 10）
    lines.append(
        _rec(
            "POUR",
            "pour_near_outline",
            ticket,
            {"netName": "GND", "layerId": 2, "name": "GND_Edge", "width": 6,
             "pourType": ["SOLID", 12], "keepIsland": 0,
             "path": [995, 5, "L", 999, 5, 999, 9, 995, 9]},
        )
    )
    ticket += 1

    # 丝印：3 类缺陷各一个（均在丝印层 layerId=3）
    # 1) 压焊盘：文字正好落在 pad_1 (200,200) 上
    lines.append(
        _rec(
            "STRING",
            "silk_on_pad",
            ticket,
            {"layerId": 3, "positionX": 200, "positionY": 200, "text": "R1",
             "fontFamily": "Arial", "fontSize": 40, "strokeWidth": 6,
             "angle": 0, "mirror": 0, "width": 48, "height": 40},
        )
    )
    ticket += 1
    # 2) 超出板框：文字在 x=1100，超出板框右边界 1000
    lines.append(
        _rec(
            "STRING",
            "silk_outside",
            ticket,
            {"layerId": 3, "positionX": 1100, "positionY": 250, "text": "OUT",
             "fontFamily": "Arial", "fontSize": 50, "strokeWidth": 6,
             "angle": 0, "mirror": 0, "width": 90, "height": 50},
        )
    )
    ticket += 1
    # 3) 丝印线宽过细：layerId=3，width=3 mil（< 6）
    lines.append(
        _rec(
            "LINE",
            "silk_thin_line",
            ticket,
            {"netName": "", "layerId": 3, "startX": 400, "startY": 450,
             "endX": 600, "endY": 450, "width": 3},
        )
    )
    ticket += 1

    # 规则模板
    lines.append(
        json.dumps({"type": "RULE_TEMPLATE", "ticket": ticket}, ensure_ascii=False)
        + "||"
        + json.dumps({"name": "JLCPCB Capability"}, ensure_ascii=False)
        + "|"
    )

    pcb = root / "pcb" / "DemoBoard.epcb2"
    pcb.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return root
