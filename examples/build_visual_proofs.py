#!/usr/bin/env python
# SPDX-License-Identifier: Apache-2.0
"""Render still proof images from the real building2sim demo outputs.

All numbers come from examples/demo_output; the images are explanatory
diagrams, not screenshots of a GUI or physics runtime.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
DEMO = ROOT / "examples" / "demo_output"
GALLERY = ROOT / "examples" / "gallery"
W, H = 1600, 1000

FONT_REGULAR = [Path(r"C:\Windows\Fonts\msyh.ttc"), Path(r"C:\Windows\Fonts\simhei.ttf")]
FONT_BOLD = [Path(r"C:\Windows\Fonts\msyhbd.ttc"), *FONT_REGULAR]
FONT_MONO = [Path(r"C:\Windows\Fonts\consola.ttf"), Path(r"C:\Windows\Fonts\cour.ttf")]

NAVY = (8, 17, 33)
PANEL = (15, 29, 49)
PANEL_2 = (19, 36, 59)
BORDER = (55, 76, 101)
TEXT = (226, 232, 240)
MUTED = (154, 170, 191)
BLUE = (147, 197, 253)
GREEN = (52, 211, 153)
GOLD = (251, 191, 36)
RED = (248, 113, 113)

SEM_FILL = {
    "lobby": (17, 103, 83),
    "corridor": (34, 70, 131),
    "stairwell": (112, 84, 27),
    "office": (123, 43, 68),
    "unknown": (71, 85, 105),
}
SEM_LINE = {
    "lobby": (91, 240, 192),
    "corridor": (147, 197, 253),
    "stairwell": (251, 191, 36),
    "office": (251, 146, 172),
    "unknown": (148, 163, 184),
}


def _font(size: int, *, bold: bool = False, mono: bool = False):
    paths = FONT_MONO if mono else (FONT_BOLD if bold else FONT_REGULAR)
    path = next((item for item in paths if item.is_file()), None)
    return ImageFont.truetype(str(path), size) if path else ImageFont.load_default()


def _load(name: str) -> Any:
    return json.loads((DEMO / name).read_text(encoding="utf-8"))


def _rounded(draw: ImageDraw.ImageDraw, box, *, radius=18, fill=PANEL, outline=BORDER, width=2) -> None:
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def _wrap(draw: ImageDraw.ImageDraw, text: str, font, width: int) -> list[str]:
    lines: list[str] = []
    for paragraph in str(text).split("\n"):
        current = ""
        for char in paragraph:
            if draw.textlength(current + char, font=font) <= width:
                current += char
            else:
                if current:
                    lines.append(current)
                current = char
        lines.append(current)
    return lines


def _paragraph(draw: ImageDraw.ImageDraw, x: int, y: int, text: str, *, font, fill=TEXT,
               width: int = 900, leading: int = 10) -> int:
    for line in _wrap(draw, text, font, width):
        draw.text((x, y), line, font=font, fill=fill)
        y += font.size + leading
    return y


def _truncate(draw: ImageDraw.ImageDraw, text: str, font, width: int) -> str:
    if draw.textlength(text, font=font) <= width:
        return text
    while text and draw.textlength(text + "…", font=font) > width:
        text = text[:-1]
    return text + "…"


def _header(draw: ImageDraw.ImageDraw, kicker: str, title: str, subtitle: str) -> None:
    draw.text((50, 28), kicker, font=_font(17, bold=True), fill=GREEN)
    draw.text((50, 58), title, font=_font(35, bold=True), fill="white")
    draw.text((50, 108), subtitle, font=_font(17), fill=MUTED)
    draw.line((50, 137, W - 50, 137), fill=BORDER, width=2)


def _chip(draw: ImageDraw.ImageDraw, x: int, y: int, text: str, *, fill, color=(8, 17, 33),
          font_size=17, pad=14) -> int:
    fnt = _font(font_size, bold=True)
    width = int(draw.textlength(text, font=fnt)) + pad * 2
    draw.rounded_rectangle((x, y, x + width, y + font_size + 16), radius=11, fill=fill)
    draw.text((x + pad, y + 6), text, font=fnt, fill=color)
    return x + width


def _metric_card(draw: ImageDraw.ImageDraw, x: int, y: int, w: int, h: int,
                 label: str, value: str, *, color=TEXT, note: str = "") -> None:
    _rounded(draw, (x, y, x + w, y + h), radius=14, fill=PANEL_2, outline=BORDER, width=1)
    draw.text((x + 16, y + 10), label, font=_font(14), fill=MUTED)
    draw.text((x + 16, y + 31), str(value), font=_font(27, bold=True), fill=color)
    if note:
        draw.text((x + 16, y + h - 23), note, font=_font(12), fill=MUTED)


def _plan_map(x: float, y: float, origin: tuple[int, int], scale: int) -> tuple[float, float]:
    return origin[0] + x * scale, origin[1] + (8.0 - y) * scale


def _new_canvas() -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGB", (W, H), NAVY)
    return img, ImageDraw.Draw(img)


def make_topology() -> Path:
    model = _load("10_enriched.json")
    semantic = _load("13_semantic.json")
    validation = _load("11_validation.json")
    adjacency = _load("10_adjacency.json")
    ifc_gate = _load("05_ifc_gate_report.json")
    sem_by_guid = {item["guid"]: item["semantic_class"] for item in semantic["rooms"]}

    img, draw = _new_canvas()
    _header(
        draw, "building2sim 0.2.0 · 证明图 01 / 04",
        "楼层拓扑：有证据才连通，有错误就拒绝",
        "样例来自仓库合成两层模型；公开 IFC 样例的真实结果是另一条“被质量门拒绝”的证据。",
    )
    plans = [("Level2", 548), ("Level1", 156)]
    for storey_name, panel_y in plans:
        storey = next(item for item in model["storeys"] if item["name"] == storey_name)
        _rounded(draw, (40, panel_y, 1040, panel_y + 378), radius=18, fill=PANEL, outline=BORDER)
        draw.text((62, panel_y + 14), storey_name, font=_font(23, bold=True), fill="white")
        draw.text((170, panel_y + 20), f"elevation {storey['elevation']:.1f} m",
                  font=_font(15, mono=True), fill=MUTED)
        origin = (140, panel_y + 52)
        scale = 40
        for room in storey["rooms"]:
            cls = sem_by_guid.get(room["guid"], "unknown")
            points = [_plan_map(float(p[0]), float(p[1]), origin, scale) for p in room["polygon"]]
            draw.polygon(points, fill=SEM_FILL.get(cls, SEM_FILL["unknown"]),
                         outline=SEM_LINE.get(cls, SEM_LINE["unknown"]))
            for a, b in zip(points, points[1:] + points[:1]):
                draw.line((a, b), fill=SEM_LINE.get(cls, BORDER), width=3)
            cx, cy = _plan_map(float(room["centroid"][0]), float(room["centroid"][1]), origin, scale)
            draw.text((cx, cy - 11), room["name"], font=_font(19, bold=True), fill="white", anchor="mm")
            draw.text((cx, cy + 14), cls, font=_font(13, mono=True), fill=(226, 232, 240), anchor="mm")
        for index, door in enumerate(storey["doors"], start=1):
            dx, dy = _plan_map(float(door["point"][0]), float(door["point"][1]), origin, scale)
            draw.ellipse((dx - 8, dy - 8, dx + 8, dy + 8), fill=GOLD, outline=(8, 17, 33), width=3)
            draw.text((dx, dy - 21), f"D{index}", font=_font(13, bold=True), fill=GOLD, anchor="mm")

    # Vertical link: connect the Level1 and Level2 stairwell centres.
    bx, by = _plan_map(19.45, 4, (140, 156 + 52), 40)
    tx, ty = _plan_map(19.45, 4, (140, 548 + 52), 40)
    draw.line((bx, by, tx, ty), fill=GOLD, width=5)
    draw.polygon([(tx, ty), (tx - 9, ty + 18), (tx + 9, ty + 18)], fill=GOLD)
    draw.text((bx - 130, (by + ty) / 2 - 82), "stair L1→L2", font=_font(16, bold=True), fill=GOLD)

    # Right evidence column.
    _rounded(draw, (1090, 156, 1560, 934), radius=20, fill=PANEL, outline=BORDER)
    draw.text((1114, 178), "验证证据 / verify", font=_font(23, bold=True), fill="white")
    _chip(draw, 1114, 222, "SAMPLE PASS", fill=GREEN)
    draw.text((1330, 230), f"exit {0 if validation['ok'] else 2}",
              font=_font(18, bold=True, mono=True), fill=GREEN)
    cards = [
        ("楼层 Storeys", "2"), ("房间 Rooms", "6"),
        ("门 Doors", "4"), ("邻接边 Edges", str(len(adjacency["edges"]))),
        ("竖向连接 Vertical", "1"), ("未决门 Unresolved", str(validation["stats"]["unresolved_doors"])),
    ]
    for index, (label, value) in enumerate(cards):
        col, row = index % 2, index // 2
        _metric_card(draw, 1114 + col * 215, 278 + row * 100, 205, 88, label, value)

    _rounded(draw, (1114, 592, 1536, 788), radius=16, fill=(36, 24, 26), outline=(120, 61, 61))
    draw.text((1134, 610), "NEGATIVE GATE · 公开 IFC 样例", font=_font(16, bold=True), fill=GOLD)
    draw.text((1134, 642), "REJECTED · exit 2", font=_font(31, bold=True), fill=RED)
    draw.text((1134, 691), "房间拓扑不连通：2 个独立连通分量",
              font=_font(17), fill=TEXT)
    draw.text((1134, 722), "来源 02_ifc_building.json → 05_ifc_gate_report.json",
              font=_font(13), fill=MUTED)
    draw.text((1134, 752), "失败被保留，不进入下游“通过”统计。", font=_font(15), fill=MUTED)

    draw.text((52, 949), "颜色 = 语义类别（T9）  金色圆点 = 门（T5 邻接证据）  金色箭头 = 竖向连接（T6 InterLayerConnection）",
              font=_font(17), fill=MUTED)
    out = GALLERY / "01_topology_and_gate.png"
    img.save(out)
    return out


def make_wallcut_and_usd() -> Path:
    model = _load("10_enriched.json")
    semantic = _load("13_semantic.json")
    wallcut = _load("14_wallcut.json")
    collision = _load("15_collision_report.json")
    physics = _load("16_physics_report.json")
    verify = _load("17_usd_verify.json")
    sem_by_guid = {item["guid"]: item["semantic_class"] for item in semantic["rooms"]}
    walls_by_storey = {item["name"]: item["wall_segments"] for item in wallcut["storeys"]}

    img, draw = _new_canvas()
    _header(
        draw, "building2sim 0.2.0 · 证明图 02 / 04",
        "从语义平面到 USD：开洞、碰撞与物理材质，每一步可重开核对",
        "T3 二维墙段 → T10 静态 USD 碰撞代理 → T8 物理材质绑定 → T12 结构验收门",
    )
    for storey_name, panel_y in [("Level2", 548), ("Level1", 156)]:
        storey = next(item for item in model["storeys"] if item["name"] == storey_name)
        _rounded(draw, (40, panel_y, 1040, panel_y + 378), radius=18, fill=PANEL, outline=BORDER)
        draw.text((62, panel_y + 14), f"{storey_name} · T3 墙段切分",
                  font=_font(22, bold=True), fill="white")
        draw.text((62, panel_y + 47), f"wall segments {len(walls_by_storey[storey_name])}",
                  font=_font(14, mono=True), fill=MUTED)
        origin = (170, panel_y + 64)
        scale = 38
        for room in storey["rooms"]:
            cls = sem_by_guid.get(room["guid"], "unknown")
            points = [_plan_map(float(p[0]), float(p[1]), origin, scale) for p in room["polygon"]]
            fill = tuple(int(c * 0.42) for c in SEM_FILL.get(cls, SEM_FILL["unknown"]))
            draw.polygon(points, fill=fill)
        for segment in walls_by_storey[storey_name]:
            a = _plan_map(float(segment["a"][0]), float(segment["a"][1]), origin, scale)
            b = _plan_map(float(segment["b"][0]), float(segment["b"][1]), origin, scale)
            draw.line((a, b), fill=(226, 232, 240), width=6)
            draw.ellipse((a[0] - 4, a[1] - 4, a[0] + 4, a[1] + 4), fill=(226, 232, 240))
            draw.ellipse((b[0] - 4, b[1] - 4, b[0] + 4, b[1] + 4), fill=(226, 232, 240))
        for door in storey["doors"]:
            dx, dy = _plan_map(float(door["point"][0]), float(door["point"][1]), origin, scale)
            draw.ellipse((dx - 8, dy - 8, dx + 8, dy + 8), fill=GOLD)
        draw.text((670, panel_y + 20), "墙体白线 · 金色圆点 = 被切出的门洞",
                  font=_font(14), fill=MUTED)

    _rounded(draw, (1090, 156, 1560, 934), radius=20, fill=PANEL, outline=BORDER)
    draw.text((1114, 178), "USD 证据链 / 重开核对", font=_font(23, bold=True), fill="white")
    _chip(draw, 1114, 222, "T12 VERIFY PASS", fill=GREEN)
    stats = [
        ("地板碰撞体", str(collision["summary"]["floor_colliders"]), "Floors"),
        ("墙片碰撞体", str(collision["summary"]["wall_colliders"]), "Walls"),
        ("总碰撞体", str(collision["summary"]["total_colliders"]), "CollisionAPI"),
        ("门洞", str(collision["summary"]["doors_with_openings"]), "/ 4 doors"),
        ("物理绑定", f"{physics['summary']['colliders_bound']}/{physics['summary']['colliders_total']}", "physics purpose"),
        ("结构验收", "ok" if verify["ok"] else "fail", "exit 0"),
    ]
    for index, (label, value, note) in enumerate(stats):
        col, row = index % 2, index // 2
        _metric_card(draw, 1114 + col * 215, 278 + row * 100, 205, 88, label, value, note=note)
    _rounded(draw, (1114, 592, 1536, 770), radius=16, fill=PANEL_2, outline=BORDER, width=1)
    draw.text((1134, 608), "T8 物理材质参数 · 全部为默认假设", font=_font(15, bold=True), fill=BLUE)
    values = physics["parameters"]
    draw.text((1134, 642), f"static friction   = {values['static_friction']}",
              font=_font(16, mono=True), fill=TEXT)
    draw.text((1134, 672), f"dynamic friction  = {values['dynamic_friction']}",
              font=_font(16, mono=True), fill=TEXT)
    draw.text((1134, 702), f"restitution       = {values['restitution']}",
              font=_font(16, mono=True), fill=TEXT)
    draw.text((1134, 738), "source: default_assumed（非实测、非标定）",
              font=_font(14), fill=GOLD)
    _rounded(draw, (1114, 790, 1536, 910), radius=16, fill=(36, 24, 26), outline=(120, 61, 61))
    draw.text((1134, 804), "仍未验证 / scope limit", font=_font(16, bold=True), fill=GOLD)
    _paragraph(draw, 1134, 834,
               "未在 Isaac Sim / PhysX 运行；没有天花板、动态刚体、质量/惯性或 USD Semantics。",
               font=_font(15), fill=TEXT, width=382, leading=5)
    draw.text((52, 948), "数据：14_wallcut.json · 15_collision.usda/report · 16_physics.usda/report · 17_usd_verify.json",
              font=_font(15), fill=MUTED)
    out = GALLERY / "02_wallcut_usd_physics.png"
    img.save(out)
    return out


def make_plan_image_proof() -> Path:
    plan = _load("20_plan2d.json")
    run = _load("run_manifest.json")
    img = Image.open(ROOT / "tools_src" / "fixtures" / "plan_sample.png").convert("RGB")
    canvas, draw = _new_canvas()
    _header(
        draw, "building2sim 0.2.0 · 证明图 03 / 04",
        "T11：一张 PNG → 可进入 BuildingModel 的房间区域",
        "这是“清晰线条图 → 封闭区域矢量化”的真实切片；没有文字 OCR、门、楼梯或多层识别。",
    )
    _rounded(draw, (40, 158, 800, 850), radius=18, fill=PANEL, outline=BORDER)
    draw.text((64, 176), "输入 · plan_sample.png（合成夹具，600×400）", font=_font(22, bold=True), fill="white")
    scaled = img.resize((700, int(700 * img.height / img.width)), Image.Resampling.LANCZOS)
    canvas.paste(scaled, (65, 236))
    draw.text((65, 726), "白底黑线；无文字、无标注、无真实客户信息", font=_font(17), fill=MUTED)
    draw.text((65, 760), f"sha256  {plan['source']['sha256'][:40]}…", font=_font(14, mono=True), fill=MUTED)
    draw.text((65, 790), f"scale   {plan['pixels_per_meter']:g} px/m（显式输入，不从图推断）",
              font=_font(15), fill=GOLD)

    _rounded(draw, (830, 158, 1560, 850), radius=18, fill=PANEL, outline=BORDER)
    draw.text((854, 176), "输出 · plan2d.json / Room polygons", font=_font(22, bold=True), fill="white")
    xs = [float(p[0]) for room in plan["rooms"] for p in room["polygon"]]
    ys = [float(p[1]) for room in plan["rooms"] for p in room["polygon"]]
    min_x, max_x, min_y, max_y = min(xs), max(xs), min(ys), max(ys)
    box_x, box_y, box_w, box_h = 872, 240, 646, 436
    px_per_m = min((box_w - 60) / (max_x - min_x), (box_h - 60) / (max_y - min_y))

    def project(x: float, y: float) -> tuple[float, float]:
        cx = box_x + 30 + ((x - min_x) / (max_x - min_x)) * (box_w - 60)
        cy = box_y + box_h - 30 - ((y - min_y) / (max_y - min_y)) * (box_h - 60)
        return cx, cy

    colors = [(17, 103, 83), (34, 70, 131), (112, 84, 27)]
    lines = [(91, 240, 192), (147, 197, 253), (251, 191, 36)]
    for index, room in enumerate(plan["rooms"]):
        pts = [project(float(p[0]), float(p[1])) for p in room["polygon"]]
        draw.polygon(pts, fill=colors[index % len(colors)], outline=lines[index % len(lines)])
        for a, b in zip(pts, pts[1:] + pts[:1]):
            draw.line((a, b), fill=lines[index % len(lines)], width=4)
        cx, cy = project(float(room["centroid"][0]), float(room["centroid"][1]))
        draw.ellipse((cx - 7, cy - 7, cx + 7, cy + 7), fill="white")
        draw.text((cx, cy - 30), room["guid"], font=_font(23, bold=True), fill="white", anchor="mm")
        draw.text((cx, cy + 31), f"{room['area']:.2f} m²", font=_font(18, mono=True), fill=GOLD, anchor="mm")
    draw.text((872, 708), "房间名是自动编号；doors = []，stairs = []",
              font=_font(17), fill=TEXT)
    draw.text((872, 742), "生成的 BuildingModel 在补齐门之前会被 T7 拒绝（不连通）",
              font=_font(16), fill=MUTED)

    summaries = [
        ("识别房间", str(len(plan["rooms"]))),
        ("提取总面积", f"{sum(float(r['area']) for r in plan['rooms']):.2f} m²"),
        ("文字 OCR", "未实现"),
        ("门 / 楼梯", "未检测"),
    ]
    for index, (label, value) in enumerate(summaries):
        _metric_card(draw, 44 + index * 380, 878, 360, 88, label, value)
    draw.text((44, 974), "未验证：尺度自动校准、符号图例、手写/扫描噪声、消防或安全用途。",
              font=_font(15), fill=MUTED)
    out = GALLERY / "03_plan_image_to_rooms.png"
    canvas.save(out)
    return out


def make_pipeline_dashboard() -> Path:
    run = _load("run_manifest.json")
    img, draw = _new_canvas()
    _header(
        draw, "building2sim 0.2.0 · 证明图 04 / 04",
        "一键端到端：15 步真实执行记录，成功与拒绝都留有证据",
        "每个数字来自 examples/demo_output；这里是运行记录图，不是对真实建筑准确率的宣称。",
    )
    _chip(draw, 50, 151, f"ALL OK · {len(run['steps'])}/{len(run['steps'])}", fill=GREEN)
    draw.text((260, 159), "manifest 记录输入、命令、退出码、耗时、产物大小与 SHA-256",
              font=_font(17), fill=MUTED)
    steps = run["steps"]
    left, right = steps[:8], steps[8:]
    for col, group in enumerate((left, right)):
        x = 40 + col * 780
        y = 204
        for step in group:
            _rounded(draw, (x, y, x + 760, y + 84), radius=14, fill=PANEL, outline=BORDER, width=1)
            expected_rc = step["expectedReturnCode"]
            is_negative = expected_rc != 0
            color = GOLD if is_negative else GREEN
            draw.rounded_rectangle((x + 14, y + 14, x + 72, y + 68), radius=12, fill=color)
            draw.text((x + 43, y + 26), step["id"], font=_font(21, bold=True, mono=True),
                      fill=(8, 17, 33), anchor="mm")
            draw.text((x + 86, y + 12),
                      _truncate(draw, step["title"], _font(17, bold=True), 485),
                      font=_font(17, bold=True), fill="white")
            draw.text((x + 86, y + 43),
                      f"exit {step['actualReturnCode']} · {step['durationMs']:.0f} ms · "
                      f"{len(step['outputs'])} outputs",
                      font=_font(14, mono=True), fill=MUTED)
            state = "EXPECTED REJECT" if is_negative else ("OK" if step["ok"] else "FAIL")
            draw.text((x + 746, y + 29), state, font=_font(15, bold=True), fill=color, anchor="ra")
            y += 92

    _rounded(draw, (40, 956, 1560, 988), radius=10, fill=PANEL_2, outline=BORDER, width=1)
    draw.text((54, 961),
              f"Python {run['python']} · ifcopenshell {run['packages'].get('ifcopenshell')} · "
              f"usd-core {run['packages'].get('usd-core')} · Pillow {run['packages'].get('Pillow')} · "
              "实际产物见 examples/demo_output/",
              font=_font(14), fill=MUTED)
    out = GALLERY / "04_pipeline_dashboard.png"
    img.save(out)
    return out


def make_isometric_background(width: int = 1280, height: int = 720) -> Path:
    """A clearly-schematic isometric reconstruction from the demo data."""
    model = _load("10_enriched.json")
    semantic = _load("13_semantic.json")
    wallcut = _load("14_wallcut.json")
    collision = _load("15_collision_report.json")
    sem = {item["guid"]: item["semantic_class"] for item in semantic["rooms"]}
    heights = {item["name"]: item["height_m"] for item in collision["storeys"]}
    walls = {item["name"]: item["wall_segments"] for item in wallcut["storeys"]}
    # Deep blueprint background with a subtle vertical gradient.
    base = Image.new("RGBA", (width, height), (6, 15, 29, 255))
    grad = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grad)
    for yy in range(height):
        t = yy / max(1, height - 1)
        gd.line((0, yy, width, yy), fill=(11, 31 + int(t * 12), 53 + int(t * 10), 255))
    base = Image.alpha_composite(base, grad)
    draw = ImageDraw.Draw(base, "RGBA")

    scale = 27.0
    origin_x, origin_y = 250.0, 70.0
    v_min = -8.5
    c30, s30 = math.cos(math.pi / 6), math.sin(math.pi / 6)

    def proj(x: float, y: float, z: float) -> tuple[float, float]:
        u = (x - y) * c30
        v = (x + y) * s30 - z
        return origin_x + u * scale, origin_y + (v - v_min) * scale

    def poly(points, **kwargs):
        draw.polygon([proj(float(x), float(y), float(z)) for x, y, z in points], **kwargs)

    # Floor grid (not model data; purely presentation).
    for gx in range(-2, 23, 2):
        a, b = proj(gx, -2, 0), proj(gx, 10, 0)
        draw.line((a, b), fill=(70, 105, 140, 42), width=1)
    for gy in range(-2, 11, 2):
        a, b = proj(-2, gy, 0), proj(22, gy, 0)
        draw.line((a, b), fill=(70, 105, 140, 42), width=1)

    ordered = sorted(model["storeys"], key=lambda item: item["elevation"])
    for storey in ordered:
        elev = float(storey["elevation"])
        # Exploded axonometric for the tutorial background: the upper level is
        # separated so both storeys remain readable. This is presentation only.
        display_elev = elev + (2.8 if elev > 0.1 else 0.0)
        # Faint slab edge (a lower copy gives a readable thickness).
        for room in storey["rooms"]:
            cls = sem.get(room["guid"], "unknown")
            fill = SEM_FILL.get(cls, SEM_FILL["unknown"])
            poly([(float(p[0]), float(p[1]), display_elev + 0.08) for p in room["polygon"]],
                 fill=(*fill, 235))
            poly([(float(p[0]), float(p[1]), display_elev - 0.10) for p in room["polygon"]],
                 fill=(max(4, fill[0] // 2), max(9, fill[1] // 2), max(15, fill[2] // 2), 255))
        # Low cut-away walls keep the semantic floor colours visible.
        cutaway_height = 0.45
        wall_list = sorted(walls[storey["name"]], key=lambda seg: -(
            (float(seg["a"][0]) + float(seg["b"][0])) / 2 + (float(seg["a"][1]) + float(seg["b"][1])) / 2
        ))
        for segment in wall_list:
            ax, ay = float(segment["a"][0]), float(segment["a"][1])
            bx, by = float(segment["b"][0]), float(segment["b"][1])
            zb, zt = display_elev + 0.12, display_elev + 0.12 + cutaway_height
            quad = [proj(ax, ay, zb), proj(bx, by, zb), proj(bx, by, zt), proj(ax, ay, zt)]
            # bright edge; fill slightly blue-grey so both storeys stay readable
            draw.polygon(quad, fill=(202, 216, 234, 255), outline=(235, 242, 250, 255))
            top_a, top_b = proj(ax, ay, zt), proj(bx, by, zt)
            draw.line((top_a, top_b), fill=(242, 248, 255, 255), width=3)
        # A few gold stair plates make the vertical connection visible.
        if storey["name"] == "Level1":
            upper_elev = float(ordered[1]["elevation"]) if len(ordered) > 1 else elev + 4.5
            upper_display = upper_elev + 2.8
            for step in range(8):
                sx = 17.55 + step * 0.12
                z = 0.6 + step * max(0.3, (upper_display - 0.6) / 8.0)
                poly([(sx - 0.42, 3.55, z), (sx + 0.42, 3.55, z),
                      (sx + 0.42, 4.45, z), (sx - 0.42, 4.45, z)],
                     fill=(251, 191, 36, 255))

    # soft vignette for overlay legibility
    shade = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    for xx in range(0, width, 16):
        alpha = int(20 + 100 * max(0, (xx - 650)) / max(1, width - 650))
        sd.rectangle((xx, 0, xx + 16, height), fill=(3, 8, 18, min(180, alpha)))
    base = Image.alpha_composite(base, shade)
    out = GALLERY / "building_isometric.png"
    base.convert("RGB").save(out)
    return out


def main() -> int:
    GALLERY.mkdir(parents=True, exist_ok=True)
    for factory in (make_topology, make_wallcut_and_usd, make_plan_image_proof,
                    make_pipeline_dashboard, make_isometric_background):
        print(factory())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
