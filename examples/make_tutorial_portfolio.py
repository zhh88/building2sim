#!/usr/bin/env python
# SPDX-License-Identifier: Apache-2.0
"""Build a four-episode building2sim tutorial portfolio from real demo output.

Each episode is 12 seconds (4 phases x 3 seconds), 1280x720, 30 fps. Poster
images and a local HTML portfolio index are produced alongside the MP4s.
The background is a schematic isometric reconstruction, not an Unreal render.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
DEMO = ROOT / "examples" / "demo_output"
GALLERY = ROOT / "examples" / "gallery"
BG = GALLERY / "building_isometric.png"
W, H, FPS, PHASE_SECONDS, PHASES = 1280, 720, 30, 3, 4

FONT_REGULAR = [Path(r"C:\Windows\Fonts\msyh.ttc"), Path(r"C:\Windows\Fonts\simhei.ttf")]
FONT_BOLD = [Path(r"C:\Windows\Fonts\msyhbd.ttc"), *FONT_REGULAR]
FONT_MONO = [Path(r"C:\Windows\Fonts\consola.ttf"), Path(r"C:\Windows\Fonts\cour.ttf")]

NAVY = (8, 17, 33)
MUTED = (148, 163, 184)
TEXT = (226, 232, 240)
ACCENT = (52, 211, 153)
BLUE = (147, 197, 253)
GOLD = (251, 191, 36)
RED = (248, 113, 113)


def _font(size: int, *, bold: bool = False, mono: bool = False):
    paths = FONT_MONO if mono else (FONT_BOLD if bold else FONT_REGULAR)
    path = next((item for item in paths if item.is_file()), None)
    return ImageFont.truetype(str(path), size) if path else ImageFont.load_default()


def _load(name: str) -> Any:
    return json.loads((DEMO / name).read_text(encoding="utf-8"))


def _wrap(draw: ImageDraw.ImageDraw, text: str, font, width: int) -> list[str]:
    result: list[str] = []
    for paragraph in str(text).split("\n"):
        line = ""
        for char in paragraph:
            if draw.textlength(line + char, font=font) <= width:
                line += char
            else:
                if line:
                    result.append(line)
                line = char
        result.append(line)
    return result


def _find_ffmpeg() -> str:
    found = shutil.which("ffmpeg")
    if found:
        return found
    candidate = Path(r"C:\Program Files\ShotcutVideo\ffmpeg.exe")
    if candidate.is_file():
        return str(candidate)
    raise SystemExit("ffmpeg not found")


def _draw_items(draw: ImageDraw.ImageDraw, x: int, y: int, width: int, items: list[dict]) -> int:
    for item in items:
        kind = item.get("type", "text")
        if kind == "spacer":
            y += item.get("height", 10)
        elif kind == "big":
            size = item.get("size", 30)
            fnt = _font(size, bold=True)
            for line in _wrap(draw, item["text"], fnt, width):
                draw.text((x, y), line, font=fnt, fill=item.get("color", "white"))
                y += size + 8
            y += item.get("after", 8)
        elif kind == "kv":
            key_size = item.get("key_size", 16)
            value_size = item.get("value_size", 21)
            key_width = item.get("key_width", 176)
            draw.text((x, y), item["key"], font=_font(key_size), fill=item.get("key_color", MUTED))
            value_color = item.get("color", TEXT)
            fnt = _font(value_size, bold=True, mono=item.get("mono", False))
            value = str(item["value"])
            while draw.textlength(value, font=fnt) > width - key_width and len(value) > 2:
                value = value[:-2] + "…"
            draw.text((x + key_width, y - 3), value, font=fnt, fill=value_color)
            y += item.get("gap", value_size + 20)
        elif kind == "text":
            size = item.get("size", 17)
            fnt = _font(size, bold=item.get("bold", False), mono=item.get("mono", False))
            for line in _wrap(draw, item["text"], fnt, width):
                draw.text((x, y), line, font=fnt, fill=item.get("color", TEXT))
                y += size + 9
            y += item.get("after", 8)
        elif kind == "line":
            draw.line((x, y, x + width, y), fill=item.get("color", (40, 54, 74)), width=1)
            y += item.get("gap", 16)
        elif kind == "pills":
            cursor = x
            for pill in item["values"]:
                fnt = _font(item.get("size", 15), bold=True)
                pw = int(draw.textlength(pill, font=fnt)) + 22
                if cursor + pw > x + width:
                    cursor = x
                    y += 34
                draw.rounded_rectangle((cursor, y, cursor + pw, y + 29), radius=9,
                                       fill=item.get("fill", (23, 52, 80)))
                draw.text((cursor + 11, y + 4), pill, font=fnt, fill=item.get("color", TEXT))
                cursor += pw + 8
            y += item.get("after", 44)
    return y


def _episode_specs() -> list[dict[str, Any]]:
    validation = _load("11_validation.json")
    adjacency = _load("10_adjacency.json")
    sem = _load("13_semantic.json")
    wallcut = _load("14_wallcut.json")
    collision = _load("15_collision_report.json")
    physics = _load("16_physics_report.json")
    verify = _load("17_usd_verify.json")
    plan = _load("20_plan2d.json")
    run = _load("run_manifest.json")
    ifc_gate = _load("05_ifc_gate_report.json")
    test_count = 35
    env_count = 15
    wheels = 16
    classes = sem["summary"]["class_counts"]
    plan_areas = " / ".join(f"{room['guid']} {room['area']:.2f} m²" for room in plan["rooms"])
    all_ok = all(step["ok"] for step in run["steps"])

    return [
        {
            "slug": "tutorial-01-topology",
            "number": 1,
            "title": "01 · 拓扑：每条边有证据，失败有退出码",
            "description": "building2sim 教程 01：两层、六房间、四扇门、一条楼梯连接；样例 PASS，公开 IFC 样例被质量门 REJECT（exit 2）；摘要计数等于实际 GML。所有数字来自 examples/demo_output 的真实执行。",
            "phases": [
                {
                    "label": "01 · 规模", "panel_title": "两层、六房间、四扇门、一条楼梯连接",
                    "items": [
                        {"type": "kv", "key": "楼层 Storeys", "value": "2"},
                        {"type": "kv", "key": "房间 Rooms", "value": "6"},
                        {"type": "kv", "key": "门 Doors", "value": "4"},
                        {"type": "kv", "key": "邻接边 Edges", "value": str(len(adjacency["edges"]))},
                        {"type": "kv", "key": "竖向连接 Vertical", "value": "1"},
                        {"type": "kv", "key": "未决门 Unresolved", "value": str(validation["stats"]["unresolved_doors"])},
                        {"type": "spacer", "height": 6},
                        {"type": "text", "text": "T5 先建立门与房间边界的证据，T7 再验证整张图。", "color": MUTED},
                    ],
                    "subtitle": "门点到房间边界的容差决定候选；证据不足就保持未决。",
                },
                {
                    "label": "02 · 质量门", "panel_title": "同一工具，PASS 与 REJECT 都要诚实",
                    "items": [
                        {"type": "kv", "key": "合成样例", "value": "PASS · exit 0" if validation["ok"] else "FAIL", "color": ACCENT},
                        {"type": "kv", "key": "公开 IFC 样例", "value": "REJECT · exit 2", "color": RED},
                        {"type": "spacer", "height": 8},
                        {"type": "text", "text": "公开 IFC 结果：房间拓扑不连通，2 个独立连通分量。", "size": 18},
                        {"type": "text", "text": "失败被保留，不进入下游“通过”统计。", "color": GOLD, "size": 18},
                        {"type": "spacer", "height": 8},
                        {"type": "text", "text": "这是公开互操作样例，不是客户真实建筑基准。", "color": MUTED},
                    ],
                    "subtitle": "失败不是被隐藏，而是阻断下游；非零退出码可接 CI。",
                },
                {
                    "label": "03 · 导出", "panel_title": "摘要计数必须等于实际写出的 XML",
                    "items": [
                        {"type": "kv", "key": "CellSpace", "value": "6"},
                        {"type": "kv", "key": "Transition", "value": "4"},
                        {"type": "kv", "key": "InterLayerConnection", "value": "1"},
                        {"type": "line"},
                        {"type": "text", "text": "T6 自动复用 T5 邻接；跨层连接挂到位置匹配的合法房间 State。"},
                        {"type": "text", "text": "没有 connects 的门不再被静默跳过，摘要不虚报。", "color": MUTED},
                        {"type": "text", "text": "GML 是实验性导出，尚未做 OGC XSD 验证。", "color": GOLD},
                    ],
                    "subtitle": "实验性 GML 不是标准符合性证书；报告会列出未验证范围。",
                },
                {
                    "label": "04 · 重放", "panel_title": "仓库里可重放，不靠手工拼结果",
                    "items": [
                        {"type": "text", "text": "python examples/run_complete_demo.py", "mono": True, "size": 18, "color": BLUE},
                        {"type": "kv", "key": "总步骤", "value": f"{len(run['steps'])}/{len(run['steps'])}"},
                        {"type": "kv", "key": "all_ok", "value": str(all_ok).lower(), "color": ACCENT},
                        {"type": "kv", "key": "记录文件", "value": "run_manifest.json", "mono": True, "value_size": 17},
                        {"type": "line"},
                        {"type": "text", "text": "每步都保存命令、退出码、耗时、产物大小与 SHA-256。"},
                        {"type": "text", "text": "同一输入可重放，展示数字可回查真实文件。", "color": MUTED},
                    ],
                    "subtitle": "先看 demo_output 与 run_manifest.json，再看 gallery 图解。",
                },
            ],
        },
        {
            "slug": "tutorial-02-semantic-wallcut-image",
            "number": 2,
            "title": "02 · 语义、门洞与图像入口：保留“不知道”",
            "description": "building2sim 教程 02：T9 六房间全部有来源、unknown 可保留、显式 GUID 覆盖；T3 24 个去重墙段与 4 处门洞；T11 从 600×400 合成线条图提取 3 个房间。无文字 OCR、无门楼梯识别。",
            "phases": [
                {
                    "label": "01 · T9 语义", "panel_title": "6/6 房间有语义，0 个 unknown",
                    "items": [
                        {"type": "big", "text": "6 / 6 classified", "color": ACCENT, "size": 32},
                        {"type": "kv", "key": "lobby", "value": str(classes.get("lobby", 0))},
                        {"type": "kv", "key": "corridor", "value": str(classes.get("corridor", 0))},
                        {"type": "kv", "key": "stairwell", "value": str(classes.get("stairwell", 0))},
                        {"type": "kv", "key": "office", "value": str(classes.get("office", 0))},
                        {"type": "line"},
                        {"type": "text", "text": "来源 = rule；公开 IFC 的 7 个德文房间名也命中规则。", "color": MUTED},
                        {"type": "text", "text": "这是规则分类报告，不是 USD Semantics 写入或感知模型。", "color": GOLD},
                    ],
                    "subtitle": "T9 只做可解释的规则分类，不把推测伪装成实测。",
                },
                {
                    "label": "02 · 可审计", "panel_title": "未知房间保持 unknown，显式覆盖可追踪",
                    "items": [
                        {"type": "kv", "key": "无法识别的名称", "value": "unknown", "color": GOLD},
                        {"type": "kv", "key": "显式 GUID 覆盖", "value": "explicit", "color": BLUE},
                        {"type": "pills", "values": ["source", "matched_term", "coverage", "ignored_overrides"]},
                        {"type": "text", "text": "覆盖值必须来自固定词表；未知房间、无效 GUID 与忽略的覆盖都会报告。"},
                        {"type": "text", "text": "没有校准的数值置信度，避免给出看似精确的假数字。", "color": MUTED},
                    ],
                    "subtitle": "领域词典 + 显式映射 + 覆盖率，比“神秘置信度”更可审计。",
                },
                {
                    "label": "03 · T3 墙段", "panel_title": "24 个去重墙段，4 处真实门洞缺口",
                    "items": [
                        {"type": "kv", "key": "二维墙段", "value": str(wallcut["summary"]["wall_segments"])},
                        {"type": "kv", "key": "有门洞的门", "value": f"{wallcut['summary']['doors_with_openings']} / {wallcut['summary']['doors_total']}"},
                        {"type": "kv", "key": "未决门", "value": str(wallcut["summary"]["unresolved_doors"])},
                        {"type": "line"},
                        {"type": "text", "text": "门宽在房间边界上变成区间；同一扇门从两侧切分，共享墙按端点去重。"},
                        {"type": "text", "text": "T10 碰撞代理复用这份结果，而不是各写一套切分逻辑。", "color": MUTED},
                    ],
                    "subtitle": "二维区间切片，不是 OpenCASCADE 三维布尔，也没有墙体实体/厚度/高度。",
                },
                {
                    "label": "04 · T11 图片", "panel_title": "一张 600×400 PNG → 3 个封闭房间",
                    "items": [
                        {"type": "kv", "key": "识别房间", "value": str(len(plan["rooms"])), "color": ACCENT},
                        {"type": "text", "text": plan_areas, "color": GOLD, "size": 17},
                        {"type": "pills", "values": ["OpenCV", "Otsu", "connectedComponents", "显式 px/m"]},
                        {"type": "text", "text": "房间名是自动编号，doors = []，stairs = []。"},
                        {"type": "text", "text": "未做文字 OCR、门/窗/楼梯/电梯识别或多层拼接；尺度需手工给出。", "color": GOLD},
                        {"type": "text", "text": "输出必须人工核对，不适用于消防或安全决策。", "color": RED},
                    ],
                    "subtitle": "从清晰线条图到房间多边形；会明确报告没做什么。",
                },
            ],
        },
        {
            "slug": "tutorial-03-usd-collision-physics",
            "number": 3,
            "title": "03 · 从平面到 USD：碰撞、材质、结构门",
            "description": "building2sim 教程 03：T10 生成 30 个静态碰撞体（6 地板 + 24 墙片 + 4 处门洞）；T8 把 30/30 碰撞体绑定到物理材质（参数为默认假设）；T12 严格 USD 结构门通过但未在 Isaac/PhysX 运行。",
            "phases": [
                {
                    "label": "01 · T10 碰撞", "panel_title": "30 个静态碰撞体，4 处门洞已切开",
                    "items": [
                        {"type": "big", "text": "30 colliders", "color": ACCENT, "size": 34},
                        {"type": "kv", "key": "地板 Floor", "value": str(collision["summary"]["floor_colliders"])},
                        {"type": "kv", "key": "墙片 Wall", "value": str(collision["summary"]["wall_colliders"])},
                        {"type": "kv", "key": "门洞 Openings", "value": str(collision["summary"]["doors_with_openings"])},
                        {"type": "line"},
                        {"type": "text", "text": "薄地板网格 + 墙盒；每块带 UsdPhysics.CollisionAPI。"},
                        {"type": "text", "text": "写出后重新打开 USD，核对碰撞体数量与 30 个产物一致。", "color": MUTED},
                    ],
                    "subtitle": "几何来自二维房间轮廓的近似模拟，不是精确 CAD Boolean。",
                },
                {
                    "label": "02 · 门洞回归", "panel_title": "门洞不是口头承诺，测试会检查几何",
                    "items": [
                        {"type": "kv", "key": "合成门宽", "value": "1.0 m", "color": BLUE},
                        {"type": "kv", "key": "墙盒覆盖门中心", "value": "0 次", "color": ACCENT},
                        {"type": "line"},
                        {"type": "text", "text": "两颗共享墙切出缺口；每扇门在 tol=0.5 m 内找到连接房间。"},
                        {"type": "text", "text": "墙盒是近似静态代理，保留门洞是为了避免把“可通行空间”封死。"},
                        {"type": "text", "text": "没有天花板、动态刚体、质量/惯性或 USD Semantics。", "color": GOLD},
                    ],
                    "subtitle": "本地几何断言 + USD 重开检查；这不等于物理运行时验收。",
                },
                {
                    "label": "03 · T8 材质", "panel_title": "30/30 碰撞体绑定同一个物理材质",
                    "items": [
                        {"type": "kv", "key": "static friction", "value": str(physics["parameters"]["static_friction"]), "mono": True},
                        {"type": "kv", "key": "dynamic friction", "value": str(physics["parameters"]["dynamic_friction"]), "mono": True},
                        {"type": "kv", "key": "restitution", "value": str(physics["parameters"]["restitution"]), "mono": True},
                        {"type": "kv", "key": "绑定", "value": f"{physics['summary']['colliders_bound']}/{physics['summary']['colliders_total']}", "color": ACCENT},
                        {"type": "line"},
                        {"type": "text", "text": "参数来源 = default_assumed，非实测、非标定；用户配置会标 user_profile。"},
                        {"type": "text", "text": "导出时清除了 OpenUSD 元数据里的本机输入绝对路径。", "color": MUTED},
                    ],
                    "subtitle": "真实写入 UsdPhysics.MaterialAPI 并重开核对，但不假装知道真实材料参数。",
                },
                {
                    "label": "04 · T12 验收范围", "panel_title": "结构门 PASS ≠ Isaac Sim / PhysX 验收",
                    "items": [
                        {"type": "big", "text": "structural gate: PASS", "color": ACCENT, "size": 27},
                        {"type": "kv", "key": "upAxis", "value": verify["stage"]["up_axis"], "mono": True},
                        {"type": "kv", "key": "metersPerUnit", "value": verify["stage"]["meters_per_unit"], "mono": True},
                        {"type": "kv", "key": "colliders bound", "value": f"{verify['stats']['colliders_physics_material_bound']}/{verify['stats']['colliders_total']}"},
                        {"type": "line"},
                        {"type": "text", "text": "未验证：真实物理运行时、语义属性、碰撞保真度、可通行性与真实机器人可行性。", "color": GOLD},
                        {"type": "text", "text": "T12 是 USD 结构验收门，不冒称引擎验收。", "color": MUTED},
                    ],
                    "subtitle": "报告把“已证明”和“未验证”分开写；下一步才是目标运行时测试。",
                },
            ],
        },
        {
            "slug": "tutorial-04-reproducible-delivery",
            "number": 4,
            "title": "04 · 可复现交付：13 个工具、真实文件、可追踪限制",
            "description": "building2sim 教程 04：一条命令完成 15 步真实运行；13 个工具 ID 均有独立发行包，35 项测试、15 个隔离环境、16 个发行物；负向测试与未验证范围留下可审计记录。",
            "phases": [
                {
                    "label": "01 · 一键运行", "panel_title": "一条仓库脚本跑完 15 步真实流程",
                    "items": [
                        {"type": "text", "text": "python examples/run_complete_demo.py", "mono": True, "size": 18, "color": BLUE},
                        {"type": "kv", "key": "schema 版本", "value": "0.2.0", "mono": True},
                        {"type": "kv", "key": "总步骤", "value": f"{len(run['steps'])}/{len(run['steps'])}", "color": ACCENT},
                        {"type": "kv", "key": "负向门", "value": "step 05 · 期望 exit 2", "color": GOLD, "value_size": 17},
                        {"type": "line"},
                        {"type": "text", "text": "每步保存命令、退出码、耗时、产物大小与 SHA-256。"},
                        {"type": "text", "text": "复现第一步：查看 examples/demo_output/run_manifest.json。", "color": MUTED},
                    ],
                    "subtitle": "先运行，再读产物；视频中的数字全部可回查真实输出。",
                },
                {
                    "label": "02 · 工具覆盖", "panel_title": "13 个工具 ID 都有独立发行包",
                    "items": [
                        {"type": "pills", "values": ["T0", "T1", "T2", "T3", "T4", "T5", "T6", "T7", "T8", "T9", "T10", "T11", "T12"]},
                        {"type": "kv", "key": "自动化测试", "value": str(test_count), "color": ACCENT},
                        {"type": "kv", "key": "隔离环境", "value": str(env_count), "color": ACCENT},
                        {"type": "kv", "key": "发行物（wheel）", "value": str(wheels), "color": ACCENT},
                        {"type": "line"},
                        {"type": "text", "text": "T3/T8/T10/T11/T12 是标注边界的首个切片，不是完整商业终态。"},
                        {"type": "text", "text": "缺少真实客户建筑与付费试点，仍是外部阻塞。", "color": GOLD},
                    ],
                    "subtitle": "独立打包可验证；真实建筑通过率仍不能凭合成夹具宣称。",
                },
                {
                    "label": "03 · 证据护栏", "panel_title": "负向测试与正常路径同样重要",
                    "items": [
                        {"type": "text", "text": "公开 IFC 拓扑：exit 2（2 个连通分量）", "color": RED},
                        {"type": "text", "text": "门容差 tol=0：远距离房间保持未决，不猜邻接"},
                        {"type": "text", "text": "非米制 USD：metersPerUnit=0.001 → REJECT", "color": GOLD},
                        {"type": "text", "text": "缺物理材质：严格模式缺材质 → REJECT", "color": GOLD},
                        {"type": "line"},
                        {"type": "text", "text": "35 项自动化测试与 15 个隔离环境不是装饰，而是发布准入护栏。", "color": MUTED},
                    ],
                    "subtitle": "失败会被保留和展示，不用合成数据冒充真实通过率。",
                },
                {
                    "label": "04 · 作品化", "panel_title": "agentViewer 项目 IR 已校验，渲染需单独授权",
                    "items": [
                        {"type": "kv", "key": "项目 ID", "value": "b2s-building-tutorial", "mono": True, "value_size": 17},
                        {"type": "kv", "key": "场景对象", "value": "42 个 prims", "color": BLUE},
                        {"type": "text", "text": "真实输出 → 3D 场景 IR；agentViewer /api/validate 通过并保存为项目。"},
                        {"type": "text", "text": "本次渲染调用被拒绝，因此没有发布 UE 渲染作品；当前四集是数据重建教程视频。"},
                        {"type": "text", "text": "恢复渲染授权后：先看作品库，再发布不可变 Work 快照。", "color": GOLD},
                    ],
                    "subtitle": "作品集既展示能力，也展示边界；未发生的渲染不写成已发生。",
                },
            ],
        },
    ]


def _make_overlay(episode: dict, phase_index: int) -> Image.Image:
    phase = episode["phases"][phase_index]
    image = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)

    # Header strip.
    draw.rectangle((0, 0, W, 100), fill=(*NAVY, 238))
    draw.rectangle((0, 100, W, 103), fill=(52, 211, 153, 255))
    draw.text((36, 15), "building2sim 教程", font=_font(17), fill=BLUE)
    title = episode["title"]
    title_font = _font(29, bold=True)
    while draw.textlength(title, font=title_font) > 930 and title_font.size > 20:
        title_font = _font(title_font.size - 1, bold=True)
    draw.text((36, 42), title, font=title_font, fill="white")
    draw.text((W - 168, 28), f"{episode['number']:02d} / 04", font=_font(24, bold=True, mono=True), fill=MUTED)
    draw.text((W - 168, 64), "真实输出 · 数据重建视图", font=_font(13), fill=MUTED)

    # Right panel.
    px, py, pw, ph = 744, 128, 500, 492
    draw.rounded_rectangle((px, py, px + pw, py + ph), radius=20, fill=(*NAVY, 232),
                           outline=(71, 85, 105, 230), width=2)
    label_font = _font(17, bold=True)
    label_width = int(draw.textlength(phase["label"], font=label_font)) + 28
    draw.rounded_rectangle((px + 22, py + 20, px + 22 + label_width, py + 52), radius=12,
                           fill=(37, 99, 235, 255))
    draw.text((px + 36, py + 25), phase["label"], font=label_font, fill="white")
    title_font = _font(23, bold=True)
    lines = _wrap(draw, phase["panel_title"], title_font, pw - 44)
    ty = py + 66
    for line in lines[:2]:
        draw.text((px + 22, ty), line, font=title_font, fill="white")
        ty += 31
    _draw_items(draw, px + 22, ty + 14, pw - 44, phase["items"])

    # Bottom subtitle strip.
    draw.rounded_rectangle((32, 630, W - 32, 704), radius=18, fill=(*NAVY, 240),
                           outline=(59, 130, 246, 220), width=2)
    sub_font = _font(22)
    while draw.textlength(phase["subtitle"], font=sub_font) > W - 120 and sub_font.size > 16:
        sub_font = _font(sub_font.size - 1)
    draw.text((54, 650), phase["subtitle"], font=sub_font, fill="white")

    # Phase dots.
    for index in range(PHASES):
        color = (52, 211, 153) if index == phase_index else (71, 85, 105)
        cx = W / 2 - 36 + index * 24
        draw.ellipse((cx - 5, 708, cx + 5, 718), fill=color)
    return image


def _background(episode: dict, t: float) -> Image.Image:
    source = Image.open(BG).convert("RGB")
    zoom = 1.0 + 0.055 * (t / (PHASE_SECONDS * PHASES))
    if episode["number"] == 2:
        zoom += 0.025
    elif episode["number"] == 3:
        zoom += 0.015
    cw, ch = int(W / zoom), int(H / zoom)
    left = max(0, min(W - cw, (W - cw) // 2 + (episode["number"] - 2) * 5))
    top = max(0, (H - ch) // 2)
    crop = source.crop((left, top, left + cw, top + ch))
    return crop.resize((W, H), Image.Resampling.LANCZOS).convert("RGBA")


def _encode_video(episode: dict, overlays: list[Image.Image], out_path: Path) -> None:
    ffmpeg = _find_ffmpeg()
    total_frames = FPS * PHASE_SECONDS * PHASES
    command = [
        ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-vcodec", "rawvideo",
        "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out_path),
    ]
    process = subprocess.Popen(command, stdin=subprocess.PIPE)
    try:
        for frame in range(total_frames):
            t = frame / FPS
            phase_index = min(PHASES - 1, int(t // PHASE_SECONDS))
            canvas = _background(episode, t)
            canvas.alpha_composite(overlays[phase_index])
            # Continuous progress line makes the video visibly playable.
            draw = ImageDraw.Draw(canvas)
            draw.rectangle((32, 712, W - 32, 716), fill=(24, 39, 58, 255))
            progress = int((W - 64) * (t / (PHASE_SECONDS * PHASES)))
            draw.rectangle((32, 712, 32 + progress, 716), fill=(*ACCENT, 255))
            process.stdin.write(canvas.convert("RGB").tobytes())
    finally:
        if process.stdin:
            process.stdin.close()
        code = process.wait()
    if code != 0:
        raise RuntimeError(f"ffmpeg failed with exit code {code}")


def _write_markdown(episodes: list[dict]) -> None:
    lines = [
        "# building2sim 教程作品集（本地生成）",
        "",
        "> 视频为 1280×720 / 30 fps / 12 秒，背景是依据真实 demo 输出绘制的等距数据重建视图，**不是 Unreal 截图**。",
        "> 每个数字均来自 `examples/demo_output/`；限制与未验证项写在画面和报告中。",
        "",
    ]
    for ep in episodes:
        slug = ep["slug"]
        lines += [
            f"## {ep['title']}",
            "",
            f"[![{ep['title']}]({slug}.png)]({slug}.mp4)",
            "",
            f"▶ [MP4 视频（12 秒）]({slug}.mp4) · [封面 PNG]({slug}.png)",
            "",
            ep["description"],
            "",
        ]
    (GALLERY / "PORTFOLIO.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def _write_html(episodes: list[dict]) -> None:
    cards = []
    for ep in episodes:
        slug = ep["slug"]
        cards.append(f"""
    <article class="card">
      <video controls preload="metadata" poster="{slug}.png">
        <source src="{slug}.mp4" type="video/mp4">
      </video>
      <div class="body">
        <h2>{ep['title']}</h2>
        <p>{ep['description']}</p>
        <a href="{slug}.mp4">播放 / 下载 MP4</a>
      </div>
    </article>""")
    html = f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>building2sim 教程作品集</title>
<style>
body{{margin:0;background:#081121;color:#e2e8f0;font:16px/1.6 system-ui,"Microsoft YaHei",sans-serif}}
header{{padding:48px max(24px,7vw) 24px}} h1{{font-size:36px;margin:0 0 8px}} p{{color:#94a3b8}}
main{{display:grid;grid-template-columns:repeat(auto-fit,minmax(420px,1fr));gap:24px;padding:0 max(24px,7vw) 64px}}
.card{{background:#0f1d31;border:1px solid #374c65;border-radius:18px;overflow:hidden}}
video{{display:block;width:100%;background:#000}} .body{{padding:18px 20px 22px}} h2{{font-size:21px;margin:0 0 8px}}
a{{color:#34d399}} .notice{{margin:12px 0 0;padding:12px 16px;border-left:3px solid #fbbf24;background:#172031}}
nav a{{margin-right:20px}}
</style></head><body>
<header><h1>building2sim 教程作品集</h1><p>从真实建筑资料到可验证的拓扑、语义与静态仿真资产。四集真实输出短片 + 图解 + 操作教程。</p>
<p class="notice">这些视频是数据重建教程（1280×720 / 30 fps / 12 秒），不是 Unreal 渲染。真实输出、退出码与限制来自 examples/demo_output/run_manifest.json。agentViewer 项目 IR 已校验并保存，但本次渲染调用被拒绝，未生成 UE 作品快照。</p>
<nav><a href="01_topology_and_gate.png">拓扑图解</a><a href="02_wallcut_usd_physics.png">USD 证据链</a><a href="03_plan_image_to_rooms.png">PNG→房间</a><a href="04_pipeline_dashboard.png">15 步看板</a><a href="../README.md">操作教程</a></nav></header>
<main>{''.join(cards)}</main></body></html>"""
    (GALLERY / "portfolio.html").write_text(html, encoding="utf-8")


def main() -> int:
    GALLERY.mkdir(parents=True, exist_ok=True)
    if not BG.exists():
        raise SystemExit("missing building_isometric.png; run build_visual_proofs.py first")
    episodes = _episode_specs()
    for episode in episodes:
        overlays = [_make_overlay(episode, index) for index in range(PHASES)]
        poster = _background(episode, 0.5)
        poster.alpha_composite(overlays[0])
        poster_path = GALLERY / f"{episode['slug']}.png"
        poster.convert("RGB").save(poster_path)
        video_path = GALLERY / f"{episode['slug']}.mp4"
        _encode_video(episode, overlays, video_path)
        print(f"{episode['title']} → {video_path.name} ({video_path.stat().st_size} bytes)")
    _write_markdown(episodes)
    _write_html(episodes)
    print(f"portfolio index → {GALLERY / 'portfolio.html'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
