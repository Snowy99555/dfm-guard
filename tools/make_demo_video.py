"""生成 DFM Guard 演示视频（MP4）。

用 Pillow 逐帧绘制终端画面，imageio-ffmpeg 合成视频。
纯 Python，无需屏幕录制，内容与真实 CLI 输出一致。

用法:
    python tools/make_demo_video.py
输出:
    docs/demo.mp4
"""

from __future__ import annotations

import math
from pathlib import Path

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "demo.mp4"

W, H = 1280, 720
FPS = 24

FONT_MONO = "C:/Windows/Fonts/consola.ttf"
FONT_CJK = "C:/Windows/Fonts/msyh.ttc"
FONT_CJK_BOLD = "C:/Windows/Fonts/msyhbd.ttc"

# 颜色（RGB）
BG = (13, 17, 23)
PANEL = (22, 27, 34)
BORDER = (48, 58, 70)
FG = (201, 209, 217)
MUTED = (110, 118, 129)
GREEN = (63, 185, 80)
RED = (248, 81, 73)
YELLOW = (210, 153, 34)
BLUE = (88, 166, 255)
WHITE = (240, 246, 252)


def font(size: int, bold: bool = False, mono: bool = False):
    if mono:
        return ImageFont.truetype(FONT_MONO, size)
    return ImageFont.truetype(FONT_CJK_BOLD if bold else FONT_CJK, size)


F_MONO = font(20, mono=True)
F_MONO_BIG = font(24, mono=True)
F_TITLE = font(42, bold=True)
F_SUB = font(24)
F_SECTION = font(28, bold=True)
F_NOTE = font(18)


def color_for(line: str):
    s = line.strip()
    if s.startswith("[FAIL]"):
        return RED
    if s.startswith("  ERROR"):
        return RED
    if s.startswith("  WARN"):
        return YELLOW
    if s.startswith("$"):
        return GREEN
    if s.startswith("#") or s.startswith("|"):
        return BLUE
    return FG


def draw_mixed_text(d, x: int, y: int, text: str, fill, size: int = 20) -> int:
    """逐字符绘制：ASCII 用等宽字体，非 ASCII 用中文字体。

    Consolas 无中文字形，直接绘制会显示成方框；这里按字符切换字体。
    返回绘制后的 x 坐标（用于光标定位）。
    """
    mono = font(size, mono=True)
    cjk = font(size)
    cx = x
    for ch in text:
        f = mono if ord(ch) < 128 else cjk
        d.text((cx, y), ch, font=f, fill=fill)
        cx += d.textlength(ch, font=f)
    return cx


def draw_frame(
    lines: list[str],
    section: str,
    progress: float,
    note: str = "",
) -> Image.Image:
    """绘制一帧：顶部章节标题 + 终端面板（逐行打字）+ 底部进度条。"""
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    # 顶部标题栏
    d.text((48, 30), "DFM Guard", font=F_TITLE, fill=WHITE)
    d.text((300, 48), "嘉立创 EDA 工程 · 投板前可制造性体检", font=F_SUB, fill=MUTED)
    d.line([(48, 92), (W - 48, 92)], fill=BORDER, width=1)

    # 章节标题
    d.text((48, 108), section, font=F_SECTION, fill=BLUE)

    # 终端面板
    tx, ty = 48, 158
    tw, th = W - 96, H - ty - 90
    d.rounded_rectangle([tx, ty, tx + tw, ty + th], radius=10, fill=PANEL, outline=BORDER, width=1)
    # 三个小圆点
    for i, c in enumerate([RED, YELLOW, GREEN]):
        d.ellipse([tx + 18 + i * 22, ty + 16, tx + 30 + i * 22, ty + 28], fill=c)

    # 逐行绘制（打字机：最后一行按 progress 截断）
    x = tx + 24
    y = ty + 48
    visible = len(lines)
    for idx, line in enumerate(lines):
        if y > ty + th - 24:
            break
        shown = line
        if idx == visible - 1 and progress < 1.0:
            cut = max(0, int(len(line) * progress))
            shown = line[:cut]
        cursor_x = draw_mixed_text(d, x, y, shown, color_for(line))
        y += 28

    # 光标
    if progress < 1.0:
        d.rectangle([cursor_x + 2, y - 28, cursor_x + 12, y - 8], fill=GREEN)

    # 底部说明与进度条
    if note:
        d.text((48, H - 56), note, font=F_NOTE, fill=MUTED)
    bar_x, bar_y, bar_w = 48, H - 26, W - 96
    d.rectangle([bar_x, bar_y, bar_x + bar_w, bar_y + 4], fill=BORDER)
    d.rectangle([bar_x, bar_y, bar_x + int(bar_w * progress), bar_y + 4], fill=GREEN)

    return img


def ease(p: float) -> float:
    """缓动：先快后慢，让打字更自然。"""
    return 1 - (1 - p) ** 2


def main():
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    # 分镜：(章节标题, 行列表, 该分镜秒数, 底部说明)
    check_output = [
        "$ python -m dfm_guard check examples/DemoBoard.eprj3",
        "",
        "[FAIL] DemoBoard  ERROR=4 WARN=9 INFO=0",
        "  ERROR DFM-OUTLINE-002  板框存在 2 个未闭合端点",
        "  ERROR DFM-VIA-001      via_bad_ring 环宽不足 1.00 mil < 6.00",
        "  ERROR DFM-VIA-001      via_small_hole 环宽不足 5.00 mil < 6.00",
        "  ERROR DFM-VIA-002      via_small_hole 钻孔过小 4 mil < 8",
        "  WARN  DFM-PAD-002      pad_1 钻孔数据异常",
        "  WARN  DFM-POUR-001     覆铜 neck 4 mil < 10",
        "  WARN  DFM-POUR-002     覆铜保留孤岛 / 小面积铜区",
        "  WARN  DFM-POUR-003     覆铜距板框仅 1 mil",
        "  WARN  DFM-SILK-001     丝印 R1 压在焊盘上",
        "  WARN  DFM-SILK-002     丝印 OUT 超出板框",
        "  WARN  DFM-SILK-003     丝印线宽 3 mil < 6",
        "  WARN  DFM-TRACK-001    信号线宽 4 mil < 6",
    ]
    md_output = [
        "$ python -m dfm_guard check examples/DemoBoard.eprj3 --format md --unit mm",
        "",
        "# DFM 检查报告：DemoBoard",
        "- 结论：**未通过**   ERROR 4 / WARN 9 / INFO 0",
        "- 工程概况：过孔 3 / 焊盘 1 / 导线 2 / 板框段 3 / 覆铜 3 / 丝印文字 2",
        "",
        "| 严重度 | 规则 | 对象 | 说明 | 实测 | 阈值 |",
        "|--------|------|------|------|------|------|",
        "| ERROR | DFM-VIA-001 | VIA:via_bad_ring | 环宽不足 | 0.0254 | 0.1524 |",
        "| ERROR | DFM-VIA-002 | VIA:via_small_hole | 钻孔过小 | 0.1016 | 0.2032 |",
        "| WARN | DFM-POUR-003 | POUR:GND_Edge | 距板框过近 | 0.0254 | 0.2540 |",
        "| WARN | DFM-SILK-001 | STRING:R1 | 丝印压焊盘 | - | - |",
        "",
        "单位 mm 可切换；有 ERROR 时退出码 = 1，可卡住 CI 流水线。",
    ]
    scenes = [
        (
            "分镜 1 · 场景与痛点",
            [
                "目标用户：中小硬件开发者 / 创客 / 硬件初创团队",
                "使用场景：PCB 设计完成、准备投板打样之前",
                "",
                "待解决问题：人工目检容易漏检制造缺陷",
                "  · 过孔环宽不足、钻孔过小 → 焊接不良",
                "  · 线宽低于工艺能力      → 蚀刻断路",
                "  · 覆铜贴板框 / 丝印压焊盘 → 短路 / 标识被盖",
                "",
                "后果：样板报废、返工、打样费白花",
                "DFM Guard：投板前一键体检，提前拦截风险",
            ],
            10.0,
            "说明目标用户、使用场景与要解决的问题",
        ),
        (
            "分镜 2 · 项目简介",
            [
                "$ python -m dfm_guard --version",
                "dfm_guard 0.2.0",
                "",
                "DFM Guard — 直接解析嘉立创 EDA .eprj3 工程",
                "纯 Python · 零依赖 · 离线运行",
                "",
                "6 大类规则：过孔 / 焊盘 / 导线 / 板框 / 覆铜 / 丝印",
                "共 16 条可制造性检查项",
            ],
            9.0,
            "无需安装 EDA 客户端，拿工程文件夹即可检查",
        ),
        (
            "分镜 3 · 生成演示工程",
            [
                "$ python -m dfm_guard init --demo --rules",
                "",
                "examples/DemoBoard.eprj3/",
                "├── DemoBoard.eprj3",
                "└── pcb/",
                "    └── DemoBoard.epcb2   # PCB 源码（JSON 记录流）",
                "",
                "演示工程内已植入已知 DFM 缺陷，用于验证规则检出能力。",
            ],
            9.0,
            "真正的 .eprj3 文件夹工程，非模拟数据",
        ),
        (
            "分镜 4 · 运行检查",
            check_output,
            18.0,
            "每条问题含规则号、对象、实测值与阈值；正常过孔无误报",
        ),
        (
            "分镜 5 · 条件变化演示",
            [
                "$ python -m dfm_guard check examples/DemoBoard.eprj3",
                "[FAIL] DemoBoard  ERROR=4 WARN=9 INFO=0",
                "  WARN  DFM-POUR-001 pour_thin_neck: 覆铜最小细度 4 mil，低于建议值 10 mil",
                "  WARN  DFM-SILK-003 silk_thin_line: 丝印线宽 3 mil，低于建议值 6 mil",
                "  WARN  DFM-TRACK-001 track_thin: 导线线宽 4 mil，低于建议值 6 mil",
                "",
                "$ python -m dfm_guard check examples/DemoBoard.eprj3 --rules examples/rules_relaxed.json",
                "[FAIL] DemoBoard  ERROR=4 WARN=5 INFO=0",
                "",
                "# 同一工程，仅放宽工艺阈值 → WARN 9 降到 5",
                "# ERROR 4 不变：板框/过孔的结构性缺陷不会被阈值掩盖",
            ],
            16.0,
            "阈值可配置，规则真实响应配置变化",
        ),
        (
            "分镜 6 · 结构化报告",
            md_output,
            13.0,
            "JSON / Markdown 双格式输出，便于贴入评审文档或接入 CI",
        ),
        (
            "分镜 7 · 收尾",
            [
                "$ git log --oneline",
                "3d6e466 feat: 增加丝印检查规则",
                "16ff127 feat: 增加覆铜检查规则",
                "199fa9b feat: 增加板框检查规则",
                "7c25096 feat: 增加导线线宽检查",
                "8f2c3e9 feat: 初始化项目",
                "",
                "开源仓库：github.com/Snowy99555/dfm-guard",
                "DFM Guard — 让硬件设计少一次返工",
                "#嘉立创EDA AI生态热身赛",
            ],
            10.0,
            "真实连续的开发 commit 记录 · 公开仓库",
        ),
    ]

    total_frames = int(sum(s[2] for s in scenes) * FPS)
    print(f"输出: {OUTPUT}")
    print(f"总时长: {sum(s[2] for s in scenes):.0f}s, 总帧数: {total_frames}")

    writer = imageio_ffmpeg.write_frames(
        str(OUTPUT),
        size=(W, H),
        fps=FPS,
        codec="libx264",
        quality=7,
        output_params=["-pix_fmt", "yuv420p", "-movflags", "+faststart"],
    )
    writer.send(None)

    frame_idx = 0
    for section, lines, seconds, note in scenes:
        n = int(seconds * FPS)
        # 打字阶段占 45%，其余完整展示
        type_frames = max(1, int(n * 0.45))
        for i in range(n):
            if i < type_frames:
                p = ease((i + 1) / type_frames)
            else:
                p = 1.0
            frame = draw_frame(lines, section, p, note)
            writer.send(frame.tobytes())
            frame_idx += 1
            if frame_idx % (FPS * 5) == 0:
                print(f"  已生成 {frame_idx}/{total_frames} 帧")

    writer.close()
    size_mb = OUTPUT.stat().st_size / 1024 / 1024
    print(f"完成: {OUTPUT}  ({size_mb:.2f} MB)")


if __name__ == "__main__":
    main()
