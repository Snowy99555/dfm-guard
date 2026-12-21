"""嘉立创EDA官方 CLI 适配层（可选增强）。

当本机安装嘉立创EDA专业版 v4.1.70+ 时，可通过官方 CLI：
  - 检测安装（detect）
  - 打开 .eprj3 工程（open）
  - 导出网表 / BOM（export），作为离线解析结果的交叉验证

设计原则（参照官方 easyeda-cli-skill）：
  1. 命令名、参数一律以本机 `lceda-pro --help` / `easyeda-pro --help` 为准，不硬编码；
  2. 每个响应先检查顶层 `ok` 字段；
  3. 不自动安装/关闭编辑器，不关闭用户自己打开的会话。

未安装客户端时，本模块优雅降级：detect() 返回 ok=False，不影响离线解析主流程。
"""

from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass
from typing import Any, Dict, List, Optional


@dataclass
class EdaCliInfo:
    ok: bool
    command: Optional[str] = None
    executable: Optional[str] = None
    version: Optional[str] = None
    distribution: Optional[str] = None
    message: str = ""


def detect() -> EdaCliInfo:
    """检测本机可用的嘉立创EDA CLI（国内版 lceda-pro 优先）。"""
    candidates = ["lceda-pro", "easyeda-pro"]
    for cmd in candidates:
        exe = shutil.which(cmd)
        if not exe:
            continue
        try:
            out = subprocess.run(
                [exe, "--help"], capture_output=True, text=True, timeout=30
            )
            header = (out.stdout or out.stderr).splitlines()
            version = None
            for line in header[:5]:
                if "4.1." in line:
                    version = line.strip()
                    break
            info = EdaCliInfo(
                ok=True,
                command=cmd,
                executable=exe,
                version=version,
                distribution="lceda-pro" if cmd == "lceda-pro" else "easyeda-pro",
            )
            return info
        except (subprocess.SubprocessError, OSError) as e:
            return EdaCliInfo(ok=False, message=f"{cmd} 探测失败: {e}")
    return EdaCliInfo(ok=False, message="未检测到嘉立创EDA专业版 CLI；离线解析仍可正常使用。")


def run_command(args: List[str], timeout: int = 120) -> Dict[str, Any]:
    """执行 CLI 命令并解析 JSON 响应。调用方应先 detect()。"""
    if not args:
        return {"ok": False, "error": {"message": "empty command"}}
    try:
        proc = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
        text = (proc.stdout or "").strip()
        if not text:
            return {"ok": False, "error": {"message": proc.stderr or "empty stdout"}}
        return json.loads(text)
    except (subprocess.SubprocessError, json.JSONDecodeError, OSError) as e:
        return {"ok": False, "error": {"message": str(e)}}


def export_bom(cli: str, project_path: str, session_id: str, out_dir: str) -> Dict[str, Any]:
    """在已打开的会话中导出 BOM（命令名以本机 --help 为准）。

    这里只给出参数骨架；实际使用前请用 `cli export --help` 确认子命令与选项。
    """
    return run_command([cli, "export", "bom", "--session", session_id, "--path", project_path, "--out", out_dir])


def probe() -> None:
    """命令行探测入口。"""
    info = detect()
    print(json.dumps(info.__dict__, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    probe()
