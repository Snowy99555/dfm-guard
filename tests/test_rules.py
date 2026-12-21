"""测试案例 2 & 3：规则命中与无误报。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from dfm_guard.demo import build_demo_project
from dfm_guard.engine import check_board
from dfm_guard.parser import parse_project
from dfm_guard.rules.base import RuleConfig


def _report(tmp_path):
    root = build_demo_project(tmp_path)
    board = parse_project(root)[0]
    return check_board(board, RuleConfig())


def test_case2_annular_ring_detected(tmp_path):
    """案例2：环宽不足 + 钻孔过小必须被检出。"""
    report = _report(tmp_path)
    ids = {i.object_id for i in report.issues if i.severity == "ERROR"}
    assert "via_bad_ring" in ids
    assert "via_small_hole" in ids
    assert not report.passed


def test_case3_no_false_positive(tmp_path):
    """案例3：正常过孔 via_ok 不得出现在任何问题里。"""
    report = _report(tmp_path)
    ids = {i.object_id for i in report.issues}
    assert "via_ok" not in ids


def test_track_width_rule(tmp_path):
    """导线规则：细信号线报 WARN，电源线（GND）被排除。"""
    report = _report(tmp_path)
    warns = {i.object_id for i in report.issues if i.severity == "WARN"}
    assert "track_thin" in warns
    assert "track_power" not in {i.object_id for i in report.issues}


def test_outline_rules(tmp_path):
    """板框规则：演示工程板框未闭合应被检出，尺寸正常不误报。"""
    report = _report(tmp_path)
    errs = {i.rule_id for i in report.issues if i.severity == "ERROR"}
    assert "DFM-OUTLINE-002" in errs  # 开口矩形 -> 未闭合
    assert "DFM-OUTLINE-001" not in errs  # 板框存在，不应报缺失
    assert "DFM-OUTLINE-003" not in {i.rule_id for i in report.issues}  # 尺寸正常


def test_pour_rules(tmp_path):
    """铺铜规则：细铜皮、孤岛、贴板框三类缺陷均被检出。"""
    report = _report(tmp_path)
    rule_ids = {i.rule_id for i in report.issues}
    assert "DFM-POUR-001" in rule_ids  # neck=4 过细
    assert "DFM-POUR-002" in rule_ids  # keepIsland=1 + 小面积覆铜结果
    assert "DFM-POUR-003" in rule_ids  # 覆铜距离板框 5 mil


def test_silk_rules(tmp_path):
    """丝印规则：压焊盘、超出板框、线宽过细三类均被检出。"""
    report = _report(tmp_path)
    rule_ids = {i.rule_id for i in report.issues}
    assert "DFM-SILK-001" in rule_ids
    assert "DFM-SILK-002" in rule_ids
    assert "DFM-SILK-003" in rule_ids
    # 对象核对
    objs = {i.object_id for i in report.issues}
    assert "silk_on_pad" in objs
    assert "silk_outside" in objs
    assert "silk_thin_line" in objs


def test_geometry_helpers():
    """几何工具：面积与点到线段距离计算正确。"""
    from dfm_guard.geometry import point_segment_distance, polygon_area
    pts = [(0, 0), (10, 0), (10, 10), (0, 10)]
    assert abs(polygon_area(pts) - 100.0) < 1e-6
    assert abs(point_segment_distance((5, 3), (0, 0), (10, 0)) - 3.0) < 1e-6


def test_outline_missing(tmp_path):
    """无板框图元时报告板框缺失。"""
    from dfm_guard.models import Board
    from dfm_guard.engine import check_board
    board = Board(name="empty")
    report = check_board(board, RuleConfig())
    assert any(i.rule_id == "DFM-OUTLINE-001" for i in report.issues)


def test_config_threshold_changes_result(tmp_path):
    """阈值调低后，环宽不足的过孔不再报错。"""
    root = build_demo_project(tmp_path)
    board = parse_project(root)[0]
    relaxed = RuleConfig(min_via_annular_ring=0.5)
    report = check_board(board, relaxed)
    assert "via_bad_ring" not in {i.object_id for i in report.issues if i.severity == "ERROR"}
