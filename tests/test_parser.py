"""测试案例 1：解析器能正确解析演示工程。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from dfm_guard.demo import build_demo_project
from dfm_guard.parser import parse_project


def test_parse_demo_project(tmp_path):
    root = build_demo_project(tmp_path)
    boards = parse_project(root)
    assert len(boards) == 1
    board = boards[0]
    assert board.name == "DemoBoard"
    assert len(board.vias) == 3
    assert len(board.pads) == 1
    assert len(board.tracks) == 2
    assert len(board.outlines) == 3
    assert 11 in board.outline_layer_ids
    assert len(board.pours) == 3
    assert len(board.poured) == 1
    assert len(board.silk_texts) == 2
    assert len(board.silk_shapes) == 1
    assert 3 in board.silk_layer_ids
    assert len(board.layers) == 4
    assert board.raw_counts.get("VIA") == 3
    assert any(l.layer_type == "OUTLINE" for l in board.layers)


def test_parse_via_fields(tmp_path):
    root = build_demo_project(tmp_path)
    board = parse_project(root)[0]
    bad = [v for v in board.vias if v.id == "via_bad_ring"][0]
    assert bad.hole_diameter == 8
    assert bad.via_diameter == 10
    assert abs(bad.annular_ring - 1.0) < 1e-6
