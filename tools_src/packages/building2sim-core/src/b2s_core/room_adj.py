# SPDX-License-Identifier: Apache-2.0
"""
T5 · room-adj — 房间邻接判定（纯 Python，零依赖，可独立运行）

真实问题：导航图的"边"来自"共享门的两房间"。本工具通过几何证据，
为每扇门找出它连接的两个房间，输出邻接边列表。

输入：BuildingModel JSON（含 rooms + doors）
输出：adjacency.json —— {"edges":[...], "warnings":[...], "unresolved":[...]}

判定规则（v0.2）：
  - 门点必须落在两个房间边界的 ``tol`` 米范围内；不再无条件取最近两个质心。
  - 已显式声明且同层存在的 connects 优先保留；但超出几何容差会产生警告，
    并在 T7 校验时被拒绝。
  - 找不到两个有证据的房间时保持未决，不生成边。
"""
from __future__ import annotations

import json
import math
from typing import Any, Dict, List, Tuple

from .model import BuildingModel, Door, Room

ADJACENCY_SCHEMA_VERSION = "0.2"
_EPS = 1e-9


def _finite_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _finite_point(value: Any) -> bool:
    return isinstance(value, (list, tuple)) and len(value) >= 2 and all(
        _finite_number(v) for v in value[:2]
    )


def polygon_signed_area(poly: List[List[float]]) -> float:
    """返回多边形有向面积；非法多边形返回 0。"""
    if not isinstance(poly, (list, tuple)) or len(poly) < 3:
        return 0.0
    if not all(_finite_point(p) for p in poly):
        return 0.0
    area2 = 0.0
    for i, p in enumerate(poly):
        q = poly[(i + 1) % len(poly)]
        area2 += float(p[0]) * float(q[1]) - float(q[0]) * float(p[1])
    return area2 / 2.0


def polygon_is_valid(poly: List[List[float]]) -> bool:
    """至少 3 个顶点且面积非零。更深的 CAD 自交检查不在当前版本范围。"""
    return abs(polygon_signed_area(poly)) > _EPS


def point_in_polygon(pt: Tuple[float, float], poly: List[List[float]]) -> bool:
    """射线法判断点是否在多边形内；退化输入返回 False。"""
    if not polygon_is_valid(poly) or not _finite_point(pt):
        return False
    x, y = float(pt[0]), float(pt[1])
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = float(poly[i][0]), float(poly[i][1])
        xj, yj = float(poly[j][0]), float(poly[j][1])
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi) + xi):
            inside = not inside
        j = i
    return inside


def dist(a: Tuple[float, float], b: Tuple[float, float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def point_segment_distance(pt: Tuple[float, float], a: Tuple[float, float],
                           b: Tuple[float, float]) -> float:
    ax, ay = float(a[0]), float(a[1])
    bx, by = float(b[0]), float(b[1])
    px, py = float(pt[0]), float(pt[1])
    dx, dy = bx - ax, by - ay
    length2 = dx * dx + dy * dy
    if length2 <= _EPS:
        return dist((px, py), (ax, ay))
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / length2))
    return dist((px, py), (ax + t * dx, ay + t * dy))


def polygon_boundary_distance(pt: Tuple[float, float], poly: List[List[float]]) -> float:
    """点到多边形边界的最短距离；非法输入返回无穷大。"""
    if not polygon_is_valid(poly) or not _finite_point(pt):
        return math.inf
    return min(
        point_segment_distance(pt, tuple(poly[i][:2]), tuple(poly[(i + 1) % len(poly)][:2]))
        for i in range(len(poly))
    )


def nearest_room_guid(rooms: List[Room], at: Any, tol: float | None = None) -> str | None:
    """返回距 ``at`` 质心最近的房间 GUID。

    给定 ``tol`` 时，只考虑几何上确实包含该点或边界在该容差内的房间。
    这个辅助函数供竖向连接端点解析使用，不改变邻接边。
    """
    if not _finite_point(at):
        return None
    point = (float(at[0]), float(at[1]))
    candidates = []
    for room in rooms:
        if not _finite_point(room.centroid):
            continue
        if tol is not None:
            polygon = room.polygon
            if not polygon_is_valid(polygon):
                continue
            inside = point_in_polygon(point, polygon)
            distance_to_boundary = polygon_boundary_distance(point, polygon)
            if not inside and distance_to_boundary > float(tol) + _EPS:
                continue
        centroid = (float(room.centroid[0]), float(room.centroid[1]))
        candidates.append((dist(point, centroid), room.guid))
    if not candidates:
        return None
    candidates.sort(key=lambda item: (item[0], item[1]))
    return candidates[0][1]


def infer_connects(door: Door, rooms: List[Room], tol: float = 2.0) -> List[str]:
    """按门点到房间边界的距离推断连接房间，最多两个；证据不足返回空。"""
    if not _finite_number(tol) or tol < 0:
        raise ValueError("tol must be a finite number >= 0")
    if not _finite_point(door.point):
        return []
    candidates = []
    for room in rooms:
        distance = polygon_boundary_distance(tuple(door.point[:2]), room.polygon)
        if distance <= float(tol) + _EPS:
            candidates.append((distance, room.guid))
    candidates.sort(key=lambda item: (item[0], item[1]))
    return [guid for _, guid in candidates[:2]]


def _analyze(model: BuildingModel, tol: float) -> Tuple[
    List[Dict[str, Any]], List[str], List[Dict[str, str]], Dict[int, List[str]]
]:
    if not _finite_number(tol) or tol < 0:
        raise ValueError("tol must be a finite number >= 0")
    edges: List[Dict[str, Any]] = []
    warnings: List[str] = []
    unresolved: List[Dict[str, str]] = []
    resolved: Dict[int, List[str]] = {}

    for storey in model.storeys:
        rooms = storey.rooms
        room_by_guid = {r.guid: r for r in rooms}
        for door in storey.doors:
            declared_unique: List[str] = []
            for guid in door.connects:
                if guid not in declared_unique:
                    declared_unique.append(guid)

            connects: List[str] = []
            evidence = ""
            if len(declared_unique) >= 2:
                if all(guid in room_by_guid for guid in declared_unique[:2]):
                    connects = declared_unique[:2]
                    evidence = "declared"
                    for guid in connects:
                        room = room_by_guid[guid]
                        distance = polygon_boundary_distance(
                            tuple(door.point[:2]) if _finite_point(door.point) else (math.nan, math.nan),
                            room.polygon,
                        )
                        if distance > float(tol) + _EPS:
                            warnings.append(
                                f"门 {door.guid} 声明的房间 {guid} 距门点 {distance:.3f}m，"
                                f"超过容差 {tol:g}m；T7 将拒绝该连接"
                            )
                else:
                    warnings.append(
                        f"门 {door.guid} 的显式 connects 含不存在或非本层房间，已尝试几何推断"
                    )
            if not connects:
                inferred = infer_connects(door, rooms, tol)
                if len(inferred) >= 2:
                    connects = inferred[:2]
                    evidence = "inferred"
                else:
                    unresolved.append({
                        "storey": storey.name,
                        "door": door.guid,
                        "reason": f"在 {tol:g}m 容差内少于两个候选房间",
                    })
                    warnings.append(
                        f"门 {door.guid} 无法确定两个同层房间（容差 {tol:g}m），保持未决"
                    )
                    continue

            resolved[id(door)] = connects
            room_a, room_b = room_by_guid[connects[0]], room_by_guid[connects[1]]
            edges.append({
                "storey": storey.name,
                "roomA": room_a.name,
                "roomB": room_b.name,
                "roomA_guid": room_a.guid,
                "roomB_guid": room_b.guid,
                "via_door": door.guid,
                "width_m": door.width,
                "evidence": evidence,
            })
    return edges, warnings, unresolved, resolved


def resolve_adjacency(model: BuildingModel, tol: float = 2.0) -> Tuple[
    Dict[int, List[str]], List[str], List[Dict[str, str]]
]:
    """给 T6/T7 使用的内部解析结果：不修改模型。"""
    _, warnings, unresolved, resolved = _analyze(model, tol)
    return resolved, warnings, unresolved


def run(model: BuildingModel, tol: float = 2.0, apply: bool = False) -> Dict[str, Any]:
    """生成邻接结果。``apply=True`` 时把已确定的 connects 写回模型。"""
    edges, warnings, unresolved, resolved = _analyze(model, tol)
    if apply:
        for storey in model.storeys:
            for door in storey.doors:
                if id(door) in resolved:
                    door.connects = list(resolved[id(door)])
    return {
        "schema_version": ADJACENCY_SCHEMA_VERSION,
        "edges": edges,
        "warnings": warnings,
        "unresolved": unresolved,
        "storeys": len(model.storeys),
        "tol_m": float(tol),
    }


def main_cli(args) -> int:
    model = BuildingModel.load(args.model)
    result = run(model, tol=args.tol, apply=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    if getattr(args, "model_out", None):
        model.save(args.model_out)
    print(f"[room-adj] 生成 {len(result['edges'])} 条邻接边 → {args.out}")
    print(f"[room-adj] 未决门 {len(result['unresolved'])} 个 | 警告 {len(result['warnings'])} 条")
    for warning in result["warnings"]:
        print(f"  WARN {warning}")
    return 0
