"""轻量几何工具：从覆铜 path 提取坐标、算面积、点到线段距离。

只依赖标准库。所有坐标单位与工程一致（通常为 mil）。
覆铜 path 采用官方"复杂多边形"结构，形式多样：
    [300, 200, "L", 400, 200, ...]          直线模式
    [["R", 100, 200, 300, 300, 0, 1, 0]]    矩形模式
    [[外框], [内洞]]                          复杂多边形
这里做宽容提取：递归收集数组中的数值，两两配对为 (x, y)。
"""

from __future__ import annotations

import math
from typing import Any, Iterable, List, Sequence, Tuple

Point = Tuple[float, float]

# path 中这些是命令/标志字符串，不是坐标
_NON_COORDS = {"L", "ARC", "CARC", "C", "R", "CIRCLE", "SOLID", "LINE"}


def extract_points(path: Any) -> List[Point]:
    """递归提取 path 中的坐标点（数值两两配对）。"""
    nums: List[float] = []

    def walk(node: Any) -> None:
        if isinstance(node, (int, float)) and not isinstance(node, bool):
            nums.append(float(node))
        elif isinstance(node, str):
            return
        elif isinstance(node, (list, tuple)):
            for item in node:
                walk(item)

    walk(path)
    points: List[Point] = []
    for i in range(0, len(nums) - 1, 2):
        points.append((nums[i], nums[i + 1]))
    return points


def polygon_area(points: Sequence[Point]) -> float:
    """鞋带公式计算多边形面积（绝对值）。点少于 3 个返回 0。"""
    if len(points) < 3:
        return 0.0
    total = 0.0
    n = len(points)
    for i in range(n):
        x1, y1 = points[i]
        x2, y2 = points[(i + 1) % n]
        total += x1 * y2 - x2 * y1
    return abs(total) / 2.0


def point_segment_distance(p: Point, a: Point, b: Point) -> float:
    """点 p 到线段 ab 的最短距离。"""
    px, py = p
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    if dx == 0 and dy == 0:
        return math.hypot(px - ax, py - ay)
    t = ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)
    t = max(0.0, min(1.0, t))
    cx = ax + t * dx
    cy = ay + t * dy
    return math.hypot(px - cx, py - cy)


def min_distance_to_segments(
    points: Iterable[Point],
    segments: Iterable[Tuple[Point, Point]],
) -> float:
    """点集到线段集合的最小距离；任一方为空返回 inf。"""
    pts = list(points)
    segs = list(segments)
    if not pts or not segs:
        return math.inf
    best = math.inf
    for p in pts:
        for a, b in segs:
            d = point_segment_distance(p, a, b)
            if d < best:
                best = d
    return best


def outline_segments(outlines: Iterable[Any]) -> List[Tuple[Point, Point]]:
    """把板框图元转成线段列表。"""
    segs: List[Tuple[Point, Point]] = []
    for o in outlines:
        if o.kind == "POLY":
            pts = extract_points(o.raw.get("path"))
            for i in range(len(pts) - 1):
                segs.append((pts[i], pts[i + 1]))
        else:
            segs.append((o.start, o.end))
    return segs
