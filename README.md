# DFM Guard

> **参赛话题：#嘉立创EDA AI生态热身赛**
> 赛道：工具生态赛道 · 嘉立创EDA AI 驱动硬件开发工具生态热身赛

**DFM Guard** 是一个零依赖、可离线运行的命令行工具，直接解析嘉立创EDA专业版的 `.eprj3` 工程文件（`.epcb2` PCB 源码），在投板前自动检查过孔、焊盘的可制造性（DFM）风险，输出 JSON / Markdown 报告。

设计目标：**让零基础用户不用装 EDA 客户端，也能对 `.eprj3` 工程做可制造性体检。**

---

## 快速开始

需要 Python 3.9+（无需任何第三方库）。

```bash
# 1. 生成演示工程和默认规则（首次运行）
python -m dfm_guard init --demo --rules

# 2. 检查演示工程
python -m dfm_guard check ./DemoBoard.eprj3

# 3. 输出 Markdown 报告
python -m dfm_guard check ./DemoBoard.eprj3 --format md --unit mm --output report.md
```

示例输出：

```
[FAIL] DemoBoard  ERROR=3 WARN=1 INFO=0
  ERROR DFM-VIA-001 via_bad_ring: 环宽不足：实测 1.00 mil，低于阈值 6.00 mil
  ERROR DFM-VIA-002 via_small_hole: 钻孔过小：4 mil，低于工艺下限 8 mil
  ...
```

退出码：`0` = 全部通过；`1` = 存在 ERROR；`2` = 工程读取失败。**便于接入 CI 流水线。**

---

## 功能

| 规则 ID | 检查项 | 默认阈值（mil） |
|---|---|---|
| DFM-VIA-001 | 过孔环宽不足 | 6 |
| DFM-VIA-002 | 钻孔低于工艺下限 | 8 |
| DFM-VIA-003 | 过孔孔间距不足 | 8 |
| DFM-VIA-004 | 过孔直径偏大 | 40 |
| DFM-PAD-001 | 焊盘环宽不足 | 6 |
| DFM-PAD-002 | 焊盘钻孔数据异常 | — |
| DFM-TRACK-001 | 信号线线宽不足 | 6 |
| DFM-OUTLINE-001 | 板框缺失 | — |
| DFM-OUTLINE-002 | 板框未闭合（端点配对） | — |
| DFM-OUTLINE-003 | 板框尺寸异常 | 100 / 40000 |
| DFM-POUR-001 | 覆铜细铜皮（neck 过细） | 10 |
| DFM-POUR-002 | 覆铜孤岛（keepIsland / 小面积铜区） | 10000 mil² |
| DFM-POUR-003 | 覆铜到板框间距不足 | 10 |
| DFM-SILK-001 | 丝印压焊盘 | 焊盘半径 |
| DFM-SILK-002 | 丝印超出板框 | — |
| DFM-SILK-003 | 丝印线宽过细 | 6 |

阈值全部可在 `rules.json` 中修改：

```json
{
  "min_via_annular_ring": 6.0,
  "min_via_hole": 8.0,
  "min_pad_annular_ring": 6.0,
  "min_hole_to_hole": 8.0,
  "max_via_diameter": 40.0,
  "min_track_width": 6.0,
  "min_outline_size": 100.0,
  "max_outline_size": 40000.0,
  "min_pour_neck": 10.0,
  "min_pour_to_outline": 10.0,
  "min_island_area": 10000.0,
  "min_silk_width": 6.0,
  "silk_pad_clearance": 0.0
}
```

---

## 如何接入嘉立创EDA生态

赛事要求作品须实质接入嘉立创EDA CLI 或 `.eprj3` 工程数据。本作品通过以下方式接入：

1. **离线解析（默认）**：直接读取 `.eprj3` 工程内 `pcb/*.epcb2` 的 JSON 记录流（官方文件夹化工程格式）。字段定义严格参照官方 `easyeda/easyeda-file-format` 规范。
2. **CLI 适配（可选增强）**：`eda_adapter.py` 提供通过官方 CLI（`lceda-pro` / `easyeda-pro`）打开工程、导出网表/BOM 的接口，可与离线结果交叉验证。装上嘉立创EDA专业版 v4.1.70+ 即可启用。

> 采用离线解析为主，是为了让没有安装 EDA 客户端的用户也能开发、测试、演示；CLI 作为深度接入的增强项。

---

## 目录结构

```
dfm-guard/
├── README.md              # 本文件
├── PROJECT_PLAN.md        # 立项文档
├── ACCEPTANCE.md          # 目标验收表
├── rules.json             # 默认阈值
├── src/dfm_guard/
│   ├── cli.py             # 命令行入口
│   ├── parser.py          # .epcb2 解析器
│   ├── models.py          # 数据模型
│   ├── engine.py          # 检查引擎
│   ├── reporter.py        # 报告渲染
│   ├── demo.py            # 演示工程生成
│   └── rules/             # 规则集
├── tests/                 # 4 个测试文件 / 7 个测试案例
└── docs/
    └── 演示脚本.md        # 视频分镜与讲解词
```

---

## 测试

```bash
python -m pip install pytest   # 仅测试需要
python -m pytest tests/ -q
# 7 passed
```

测试覆盖：解析器字段映射、环宽/钻孔规则命中、正常过孔无误报、导线线宽、板框闭合、覆铜三类、丝印三类、几何计算、阈值可配置、CLI 端到端（13 个测试）。

---

## 兼容性与限制

- 仅支持官方**文件夹化工程格式 `.eprj3`**；旧版单文件 `.eprj`/`.eprj2`（SQLite）不支持。
- `.epcb2` 中 `hole` / `defaultPad` 为"参考孔/参考焊盘"占位符时无法取得数值，相关规则会跳过并在报告中提示人工核对，避免误报。
- 当前覆盖过孔、焊盘、导线、板框、覆铜、丝印六类规则，共 16 条检查项。
- 板框层通过 LAYER 记录的 `layerType`/`layerName` 关键字（OUTLINE / BOARD / 板框 / 边框 / 外形）识别，兼容各版本差异；板框段不参与导线线宽检查。
- 覆铜检查基于 POUR / POURED 记录，用轻量几何工具（`geometry.py`）做多边形面积与点到线段距离计算；孤岛同时检查 `keepIsland` 开关与覆铜结果中的小面积铜区。
- 丝印检查基于 STRING 文字记录（包围盒 + 焊盘中心判定压盘）与丝印层图元，丝印层按 `layerType`/`layerName` 含 SILK/丝印 识别。

---

## 致谢与参考

- 嘉立创EDA官方格式规范：<https://github.com/easyeda/easyeda-file-format>
- 嘉立创EDA CLI Skill：<https://github.com/easyeda/easyeda-cli-skill>
- `.eprj3` 格式说明：<https://github.com/easyeda/easyeda-eprj3-format>
- 赛事页面：<https://oshwhub.com/activities/ai-hardware-tool-ecosystem>

本项目为赛事期间新立项开发，保留真实连续 Commit 记录。作品知识产权归创作者所有。

# 参赛话题：#嘉立创EDA AI生态热身赛
# 本仓库为赛事期间新立项开发，保留真实连续 Commit 记录。
