#!/usr/bin/env python
# SPDX-License-Identifier: Apache-2.0
"""Build an agentViewer project IR that visualises the building2sim sample.

The 3D scene is generated from the real demo outputs:
  - floor plates and semantic colours from 10_enriched.json / 13_semantic.json;
  - wall boxes with door gaps from 14_wallcut.json;
  - heights and storey stats from 15_collision_report.json.

The geometry is an approximate visual/tutorial model, not a claim that the
UE scene is physics-identical to the exported USD stage.
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DEMO = ROOT / "examples" / "demo_output"

CLASS_COLOUR = {
    "lobby": "green",
    "corridor": "blue",
    "stairwell": "gold",
    "office": "red",
    "meeting_room": "gold",
    "bedroom": "blue",
    "kitchen": "green",
    "bathroom": "white",
    "storage": "wood",
    "unknown": "white",
}


def _cube(prim_id: str, name: str, location: list[float], scale: list[float],
          material: str | None = None, physics: dict[str, Any] | None = None) -> dict[str, Any]:
    prim: dict[str, Any] = {
        "id": prim_id,
        "name": name,
        "kind": "mesh",
        "source": "engine:/Engine/BasicShapes/Cube",
        "transform": {
            "location": [round(float(v), 3) for v in location],
            "rotation": [0, 0, 0],
            "scale": [round(float(v), 4) for v in scale],
        },
    }
    if material:
        prim["material"] = {"preset": material}
    if physics:
        prim["physics"] = physics
    return prim


def build_project(demo: Path = DEMO) -> dict[str, Any]:
    model = json.loads((demo / "10_enriched.json").read_text(encoding="utf-8"))
    semantics = json.loads((demo / "13_semantic.json").read_text(encoding="utf-8"))
    wallcut = json.loads((demo / "14_wallcut.json").read_text(encoding="utf-8"))
    collision = json.loads((demo / "15_collision_report.json").read_text(encoding="utf-8"))
    validation = json.loads((demo / "11_validation.json").read_text(encoding="utf-8"))
    verify = json.loads((demo / "17_usd_verify.json").read_text(encoding="utf-8"))
    run = json.loads((demo / "run_manifest.json").read_text(encoding="utf-8"))

    class_by_guid = {room["guid"]: room["semantic_class"] for room in semantics["rooms"]}
    height_by_storey = {item["name"]: item["height_m"] for item in collision["storeys"]}
    walls_by_storey = {item["name"]: item["wall_segments"] for item in wallcut["storeys"]}

    prims: list[dict[str, Any]] = [{
        "id": "p-ground",
        "name": "Ground",
        "kind": "mesh",
        "source": "engine:/Engine/BasicShapes/Plane",
        "transform": {"location": [0, 0, -4], "rotation": [0, 0, 0], "scale": [45, 45, 1]},
    }]

    # Map model metres (x: 0..20, y: 0..8) into a UE scene centred on the origin.
    def scene_xy(x: float, y: float) -> tuple[float, float]:
        return (x - 10.0) * 100.0, (y - 4.0) * 100.0

    ordered_storeys = sorted(model["storeys"], key=lambda item: item["elevation"])
    for storey in ordered_storeys:
        elev = float(storey["elevation"])
        storey_name = storey["name"]
        for room in storey["rooms"]:
            xs = [float(p[0]) for p in room["polygon"]]
            ys = [float(p[1]) for p in room["polygon"]]
            cx, cy = (min(xs) + max(xs)) / 2.0, (min(ys) + max(ys)) / 2.0
            width, depth = max(xs) - min(xs), max(ys) - min(ys)
            ux, uy = scene_xy(cx, cy)
            semantic = class_by_guid.get(room["guid"], "unknown")
            prims.append(_cube(
                "floor-" + room["guid"].lower(), f"Floor {storey_name} {room['name']}",
                [ux, uy, elev * 100.0 + 8.0], [width, depth, 0.16],
                CLASS_COLOUR.get(semantic, "white"),
                {"body": "static"},
            ))

        height_m = float(height_by_storey[storey_name])
        for index, segment in enumerate(walls_by_storey[storey_name]):
            ax, ay = float(segment["a"][0]), float(segment["a"][1])
            bx, by = float(segment["b"][0]), float(segment["b"][1])
            ux, uy = scene_xy((ax + bx) / 2.0, (ay + by) / 2.0)
            dx, dy = abs(bx - ax), abs(by - ay)
            if dx >= dy:
                scale = [max(dx, 0.1), 0.10, height_m]
            else:
                scale = [0.10, max(dy, 0.1), height_m]
            prims.append(_cube(
                f"wall-{storey_name.lower()}-{index:02d}", f"Wall {storey_name} {index}",
                [ux, uy, elev * 100.0 + 16.0 + height_m * 50.0], scale,
                "dark", {"body": "static"},
            ))

    # An illustrative gold stair stack at the sample stairwell centre (18,4).
    for step in range(7):
        ux, uy = scene_xy(17.6 + step * 0.11, 4.0)
        prims.append(_cube(
            f"stair-step-{step}", f"Stair step {step}",
            [ux, uy, 35.0 + step * 62.0], [0.75, 0.9, 0.11],
            "gold", {"body": "static"},
        ))

    # A few StarterContent props make the scene readable without claiming they
    # are part of the building model.
    props = [
        ("prop-bush-a", "SM_Bush", [1550, 720, 0], [2.1, 2.1, 2.1]),
        ("prop-bush-b", "SM_Bush", [-1520, 700, 0], [2.4, 2.4, 2.4]),
        ("prop-rock-a", "SM_Rock", [1650, -720, 0], [1.8, 1.8, 1.8]),
        ("prop-rock-b", "SM_Rock", [-1600, -700, 0], [1.5, 1.5, 1.5]),
    ]
    for prim_id, mesh, location, scale in props:
        prims.append({
            "id": prim_id,
            "name": prim_id,
            "kind": "mesh",
            "source": f"/Game/StarterContent/Props/{mesh}",
            "transform": {"location": location, "rotation": [0, 15, 0], "scale": scale},
        })

    step_ok = sum(1 for step in run["steps"] if step["ok"])
    stages = [
        {
            "id": "topology",
            "title": "1 拓扑：两层、六房间、四扇门、一条楼梯连接",
            "description": f"邻接 4 条；实际校验通过={str(validation['ok']).lower()}；公开 IFC 的另一条样例被质量门以 exit 2 拒绝。",
        },
        {
            "id": "semantic",
            "title": "2 语义与门洞：6/6 房间有来源，24 个墙片保留 4 处门洞",
            "description": "T9 只给规则/显式来源标签；T3 只做二维区间切分，不冒充 3D CAD 布尔。",
        },
        {
            "id": "usd",
            "title": "3 USD：30 个碰撞体，30 个物理材质绑定",
            "description": "6 个地板 + 24 个墙片，全部带 CollisionAPI；T12 严格结构门通过，但未在 Isaac/PhysX 运行。",
        },
        {
            "id": "repro",
            "title": f"4 可复现：{step_ok}/{len(run['steps'])} 步完成，结果带哈希与未验证清单",
            "description": "物理参数是默认假设或用户配置，不是材料实测；没有真实客户通过率或付费试点。",
        },
    ]

    project: dict[str, Any] = {
        "format": "agentviewer.project",
        "version": 1,
        "meta": {
            "id": "b2s-building-tutorial",
            "name": "building2sim 教程 00 · 从真实建筑到可验证仿真环境",
            "description": "用真实 demo 输出驱动的 building2sim 3D 教程场景：楼层拓扑、语义门洞、USD 碰撞/材质链与可复现边界。",
            "createdBy": "agent",
            "template": "building2sim + UE BasicShapes/StarterContent",
            "generator": "building2sim 0.2.0 + agentViewer",
            "duration": 12,
        },
        "scene": {"format": "agentviewer.scene", "version": 1, "upAxis": "Z", "prims": prims},
        "graphs": [{
            "id": "graph-main", "name": "Main", "variables": [],
            "nodes": [{"id": "n-start", "type": "event.begin_play", "pos": {"x": 80, "y": 120}, "args": {}}],
            "edges": [],
        }],
        "tests": [{
            "id": "t1", "name": "building2sim demo scene present",
            "steps": [
                {"kind": "assert_scene", "op": ">=", "value": 40},
                {"kind": "assert_artifact", "name": "screenshot"},
            ],
        }],
        "camera": {
            "mode": "fixed", "fov": 52,
            "location": [1900, -2700, 1550],
            "rotation": [-21.5, 125.4, 0],
        },
        "lighting": {"preset": "outdoor"},
        "postprocess": {"bloom": 0.15, "dof": False, "focalDistance": 2500, "fstop": 2.8},
        "flow": {"format": "agentviewer.flow", "version": 1, "stages": stages},
    }
    return project


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(ROOT / "examples" / "agentviewer_project.json"))
    args = parser.parse_args()
    project = build_project()
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(project, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"project={out} prims={len(project['scene']['prims'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
