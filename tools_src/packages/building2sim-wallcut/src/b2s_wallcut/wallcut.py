# SPDX-License-Identifier: Apache-2.0
"""T3 first slice: cut door gaps in 2D room-boundary wall segments.

This is a pure 2D boundary/interval operation on the BuildingModel footprints.
It is not a 3D CAD boolean and does not create wall solids, thickness, or height.
"""
from __future__ import annotations

import math
from typing import Any, Dict, Iterable, List, Tuple

from b2s_core.model import BuildingModel, Door, Room
from b2s_core.room_adj import polygon_is_valid, resolve_adjacency

WALLCUT_SCHEMA_VERSION = "0.2"
_EPS = 1e-9


def _merge_intervals(intervals: List[Tuple[float, float]]) -> List[Tuple[float, float]]:
    merged: List[Tuple[float, float]] = []
    for start, end in sorted(intervals):
        if not merged or start > merged[-1][1] + _EPS:
            merged.append((start, end))
        else:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
    return merged


def _edge_wall_pieces(a: Tuple[float, float], b: Tuple[float, float],
                      connected_doors: Iterable[Door], tol: float) -> Tuple[
                          List[Tuple[Tuple[float, float], Tuple[float, float]]], set[int]
                      ]:
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy)
    if length <= _EPS:
        return [], set()
    length2 = length * length
    intervals: List[Tuple[float, float]] = []
    intersecting: set[int] = set()
    for door in connected_doors:
        point = door.point
        if not isinstance(point, (list, tuple)) or len(point) < 2:
            continue
        if not isinstance(door.width, (int, float)) or not math.isfinite(door.width) or door.width <= 0:
            continue
        px, py = float(point[0]), float(point[1])
        t = ((px - a[0]) * dx + (py - a[1]) * dy) / length2
        perpendicular = abs(dx * (py - a[1]) - dy * (px - a[0])) / length
        if perpendicular > tol + _EPS:
            continue
        if t < -(tol / length) - _EPS or t > 1 + (tol / length) + _EPS:
            continue
        half = float(door.width) / (2.0 * length)
        start, end = max(0.0, t - half), min(1.0, t + half)
        if end - start <= _EPS:
            continue
        intervals.append((start, end))
        intersecting.add(id(door))
    merged = _merge_intervals(intervals)
    pieces: List[Tuple[Tuple[float, float], Tuple[float, float]]] = []
    cursor = 0.0
    for start, end in merged:
        if start - cursor > _EPS:
            pieces.append((cursor, start))
        cursor = max(cursor, end)
    if 1.0 - cursor > _EPS:
        pieces.append((cursor, 1.0))

    def at(value: float) -> Tuple[float, float]:
        return (a[0] + dx * value, a[1] + dy * value)

    return [(at(start), at(end)) for start, end in pieces], intersecting


def _room_wall_pieces(room: Room, connected_doors: List[Door], tol: float) -> Tuple[
        List[Tuple[Tuple[float, float], Tuple[float, float]]], set[int]
]:
    polygon = room.polygon
    pieces: List[Tuple[Tuple[float, float], Tuple[float, float]]] = []
    touched_doors: set[int] = set()
    for index, vertex in enumerate(polygon):
        nxt = polygon[(index + 1) % len(polygon)]
        a = (float(vertex[0]), float(vertex[1]))
        b = (float(nxt[0]), float(nxt[1]))
        edge_pieces, touched = _edge_wall_pieces(a, b, connected_doors, tol)
        pieces.extend(edge_pieces)
        touched_doors.update(touched)
    return pieces, touched_doors


def _segment_key(a: Tuple[float, float], b: Tuple[float, float]) -> Tuple[float, float, float, float]:
    rounded_a = (round(a[0], 4), round(a[1], 4))
    rounded_b = (round(b[0], 4), round(b[1], 4))
    left, right = sorted((rounded_a, rounded_b))
    return (left[0], left[1], right[0], right[1])


def run(model: BuildingModel, tol: float = 0.5) -> Dict[str, Any]:
    """Return the 2D wall-segment result; does not modify the input model."""
    if (not isinstance(tol, (int, float)) or isinstance(tol, bool)
            or not math.isfinite(tol) or tol < 0):
        raise ValueError("tol must be a finite number >= 0")
    resolved, adjacency_warnings, unresolved = resolve_adjacency(model, tol=tol)
    warnings: List[str] = [f"邻接: {warning}" for warning in adjacency_warnings]
    cut_doors: set[int] = set()
    storey_reports: List[Dict[str, Any]] = []
    total_segments = 0

    for storey in model.storeys:
        for room in storey.rooms:
            if not polygon_is_valid(room.polygon):
                raise ValueError(f"room {room.guid!r} has a degenerate polygon")
        wall_segments: Dict[Tuple[float, float, float, float], Tuple[
            Tuple[float, float], Tuple[float, float]
        ]] = {}
        for room in storey.rooms:
            connected_doors = [
                door for door in storey.doors
                if id(door) in resolved and room.guid in resolved[id(door)]
            ]
            pieces, touched = _room_wall_pieces(room, connected_doors, tol)
            cut_doors.update(touched)
            for a, b in pieces:
                wall_segments.setdefault(_segment_key(a, b), (a, b))
        for door in storey.doors:
            if id(door) in resolved and id(door) not in cut_doors:
                warnings.append(f"门 {door.guid} 已连接但未在任何边界边找到门洞切分位置")
        ordered = sorted(wall_segments.values(), key=lambda item: _segment_key(item[0], item[1]))
        segments = [
            {
                "a": [a[0], a[1]],
                "b": [b[0], b[1]],
                "length_m": math.hypot(b[0] - a[0], b[1] - a[1]),
            }
            for a, b in ordered
        ]
        total_segments += len(segments)
        storey_reports.append({"name": storey.name, "wall_segments": segments})

    return {
        "schema_version": WALLCUT_SCHEMA_VERSION,
        "method": "2d_room_boundary_segments_with_door_intervals",
        "storeys": storey_reports,
        "summary": {
            "storeys": len(model.storeys),
            "wall_segments": total_segments,
            "doors_total": len(model.all_doors()),
            "doors_with_openings": len(cut_doors),
            "resolved_doors": len(resolved),
            "unresolved_doors": len(unresolved),
        },
        "warnings": list(dict.fromkeys(warnings)),
        "unverified": [
            "不是 OpenCASCADE 三维墙体布尔，不生成墙体实体、厚度或高度",
            "输入是近似二维房间轮廓时，结果继承该几何近似误差",
            "未验证三维净空、门扇开启、机器人通过性或目标运行时碰撞",
        ],
    }
