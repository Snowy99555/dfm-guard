"""测试案例 4：CLI 端到端，JSON 报告结构正确。"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from dfm_guard.cli import main
from dfm_guard.demo import build_demo_project


def test_cli_json_output(tmp_path, capsys):
    root = build_demo_project(tmp_path)
    out = tmp_path / "report.json"
    code = main(["check", str(root), "--format", "json", "--output", str(out)])
    assert code == 1  # 有 ERROR
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["passed"] is False
    assert data["summary"]["error"] >= 2
    assert any(i["rule_id"] == "DFM-VIA-001" for i in data["issues"])


def test_cli_init(tmp_path, capsys):
    code = main(["init", "--demo", "--rules", "--dir", str(tmp_path)])
    assert code == 0
    assert (tmp_path / "rules.json").exists()
    assert (tmp_path / "DemoBoard.eprj3" / "pcb" / "DemoBoard.epcb2").exists()
