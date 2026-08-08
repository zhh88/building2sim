"""
T5 · room-adj — 房间邻接判定（纯 Python，零依赖，可独立运行）

真实问题：导航图的"边"来自"共享门的两房间"。本工具通过几何判定，
为每扇门找出它连接的两个房间，输出邻接边列表。

输入：BuildingModel JSON（含 rooms + doors），或单独 spaces JSON
输出：adjacency.json —— {"edges":[{roomA,roomB,via_door,width}]}
"""
from __future__ import annotations
import json
import math
from typing import List, Dict, Any, Tuple
from ..model import BuildingModel, Room, Door


def point_in_polygon(pt: Tuple[float, float], poly: List[List[float]]) -> bool:
    """射线法判断点是否在多边形内。"""
    x, y = pt
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i][0], poly[i][1]
        xj, yj = poly[j][0], poly[j][1]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi) + xi):
            inside = not inside
        j = i
    return inside


def dist(a: Tuple[float, float], b: Tuple[float, float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def infer_connects(door: Door, rooms: List[Room], tol: float = 2.0) -> List[str]:
    """推断一扇门连接的房间：优先"门点在房间多边形内"，否则取最近的两个房间。"""
    inside = [r for r in rooms if point_in_polygon(tuple(door.point), r.polygon)]
    if len(inside) >= 2:
        return [r.guid for r in inside[:2]]
    if len(inside) == 1:
        # 一个在内，另一个取最近的（门在墙上的典型情况）
        rest = [r for r in rooms if r not in inside]
        rest.sort(key=lambda r: dist(tuple(door.point), tuple(r.centroid)))
        return [inside[0].guid, rest[0].guid] if rest else [inside[0].guid]
    # 都不在：取最近两个
    ranked = sorted(rooms, key=lambda r: dist(tuple(door.point), tuple(r.centroid)))
    return [r.guid for r in ranked[:2]]


def run(model: BuildingModel, tol: float = 2.0) -> Dict[str, Any]:
    edges: List[Dict[str, Any]] = []
    warnings: List[str] = []
    for s in model.storeys:
        rooms = s.rooms
        guid2name = {r.guid: r.name for r in rooms}
        for d in s.doors:
            if not d.connects:
                d.connects = infer_connects(d, rooms, tol)
            if len(d.connects) < 2:
                warnings.append(f"门 {d.guid} 仅连到 {len(d.connects)} 个房间，需人工确认")
                continue
            edges.append({
                "storey": s.name,
                "roomA": guid2name.get(d.connects[0], d.connects[0]),
                "roomB": guid2name.get(d.connects[1], d.connects[1]),
                "via_door": d.guid,
                "width_m": d.width,
            })
    return {"edges": edges, "warnings": warnings, "storeys": len(model.storeys)}


def main_cli(args) -> None:
    model = BuildingModel.load(args.model)
    result = run(model, tol=args.tol)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(f"[room-adj] 生成 {len(result['edges'])} 条邻接边 → {args.out}")
    for w in result["warnings"]:
        print(f"  ⚠ {w}")
