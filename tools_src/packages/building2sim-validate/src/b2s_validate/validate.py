# SPDX-License-Identifier: Apache-2.0
"""
T7 · validate — 拓扑质量门（纯 Python，零依赖）

v0.2 的定位是 **失败关闭的拓扑检查器**，不是标准符合性或物理安全认证。
检查范围见返回报告中的 ``scope``；范围外能力明确列在 ``unverified``，不能
被解读成已经通过。

退出码：0 = 拓扑检查通过；2 = 拓扑检查拒绝；其他非零 = 处理失败。
"""
from __future__ import annotations

import json
import math
from typing import Any, Dict, List

from b2s_core.model import BuildingModel
from b2s_core.room_adj import (
    nearest_room_guid,
    point_in_polygon,
    polygon_boundary_distance,
    polygon_is_valid,
    polygon_signed_area,
    resolve_adjacency,
)

VALIDATION_SCHEMA_VERSION = "0.2"
VALIDATION_SCOPE = "topology-v0.2"
_EPS = 1e-9


def _finite_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _finite_point(value: Any) -> bool:
    return isinstance(value, (list, tuple)) and len(value) >= 2 and all(
        _finite_number(v) for v in value[:2]
    )


class _UnionFind:
    def __init__(self, values: List[str]):
        self.parent = {value: value for value in values}

    def find(self, value: str) -> str:
        root = value
        while self.parent[root] != root:
            root = self.parent[root]
        while self.parent[value] != value:
            nxt = self.parent[value]
            self.parent[value] = root
            value = nxt
        return root

    def union(self, left: str, right: str) -> None:
        root_left, root_right = self.find(left), self.find(right)
        if root_left != root_right:
            self.parent[root_right] = root_left


def run(model: BuildingModel, tol: float = 2.0, require_connected: bool = True) -> Dict[str, Any]:
    if not isinstance(tol, (int, float)) or isinstance(tol, bool) or not math.isfinite(tol) or tol < 0:
        raise ValueError("tol must be a finite number >= 0")

    errors: List[str] = []
    warnings: List[str] = []

    if not model.storeys:
        errors.append("模型没有楼层")

    # 楼层唯一性、标高合法性
    seen_storeys = set()
    elevations = []
    for storey in model.storeys:
        if not storey.name:
            errors.append("楼层名不能为空")
        if storey.name in seen_storeys:
            errors.append(f"楼层名重复: {storey.name}")
        seen_storeys.add(storey.name)
        if not _finite_number(storey.elevation):
            errors.append(f"楼层 {storey.name} 标高非法")
        else:
            elevations.append(float(storey.elevation))
    if len(set(elevations)) != len(elevations):
        errors.append("存在相同标高的楼层，无法确定竖向相邻顺序")

    # 全局唯一 ID 与归属关系
    rooms_by_guid: Dict[str, Any] = {}
    duplicate_room_guid = False
    for storey in model.storeys:
        for room in storey.rooms:
            if not room.guid:
                errors.append(f"楼层 {storey.name} 存在空房间 GUID")
            elif room.guid in rooms_by_guid:
                errors.append(f"房间 GUID 重复: {room.guid}")
                duplicate_room_guid = True
            else:
                rooms_by_guid[room.guid] = room
            if room.storey != storey.name:
                errors.append(f"房间 {room.guid} 的 storey 字段 {room.storey!r} 与所属楼层 {storey.name!r} 不一致")

    seen_doors = set()
    for storey in model.storeys:
        for door in storey.doors:
            if not door.guid:
                errors.append(f"楼层 {storey.name} 存在空门 GUID")
            elif door.guid in seen_doors:
                errors.append(f"门 GUID 重复: {door.guid}")
            seen_doors.add(door.guid)
            if door.storey != storey.name:
                errors.append(f"门 {door.guid} 的 storey 字段与所属楼层不一致")
            if not _finite_point(door.point):
                errors.append(f"门 {door.guid} 的门点坐标非法")
            if not _finite_number(door.width) or float(door.width) <= 0:
                errors.append(f"门 {door.guid} 的宽度必须为正数")

    seen_walls = set()
    for storey in model.storeys:
        for wall in storey.walls:
            if not wall.guid:
                errors.append(f"楼层 {storey.name} 存在空墙 GUID")
            elif wall.guid in seen_walls:
                errors.append(f"墙 GUID 重复: {wall.guid}")
            seen_walls.add(wall.guid)
            if wall.storey != storey.name:
                errors.append(f"墙 {wall.guid} 的 storey 字段与所属楼层不一致")

    # 几何合法性
    for storey in model.storeys:
        for room in storey.rooms:
            polygon_valid = polygon_is_valid(room.polygon)
            if not polygon_valid:
                errors.append(f"房间 {room.guid} 多边形退化或顶点不足（至少 3 个非共线点）")
            if not _finite_point(room.centroid):
                errors.append(f"房间 {room.guid} 无合法 centroid，几何退化")
            elif polygon_valid:
                centroid = (float(room.centroid[0]), float(room.centroid[1]))
                if (not point_in_polygon(centroid, room.polygon)
                        and polygon_boundary_distance(centroid, room.polygon) > 1e-6):
                    errors.append(f"房间 {room.guid} 的 centroid 落在多边形之外")
            if polygon_valid:
                actual_area = abs(polygon_signed_area(room.polygon))
                if _finite_number(room.area) and float(room.area) < 0:
                    errors.append(f"房间 {room.guid} 面积为负数")
                elif _finite_number(room.area) and float(room.area) > 0:
                    tolerance = max(0.1, actual_area * 0.05)
                    if abs(float(room.area) - actual_area) > tolerance:
                        warnings.append(
                            f"房间 {room.guid} 声明面积 {room.area} 与多边形面积 {actual_area:.2f} 不一致"
                        )

    # 邻接证据：先复用 T5 的解析，再额外检查显式 connects 与几何证据
    resolved, adjacency_warnings, unresolved = resolve_adjacency(model, tol)
    for warning in adjacency_warnings:
        if warning.startswith("门 ") and "超过容差" in warning:
            # 这已经是错误而不是普通提示；下面会按房间逐个核实并去重。
            continue
        if warning not in warnings:
            warnings.append(warning)

    for storey in model.storeys:
        for door in storey.doors:
            if door.connects:
                if len(door.connects) != 2 or len(set(door.connects)) != 2:
                    errors.append(f"门 {door.guid} 的显式 connects 必须恰好是两个不同的房间 GUID")
                for guid in door.connects:
                    room = rooms_by_guid.get(guid)
                    if room is None:
                        errors.append(f"门 {door.guid} 引用了不存在的房间 {guid}")
                    elif room.storey != storey.name:
                        errors.append(f"门 {door.guid} 引用了不同楼层的房间 {guid}")
            connects = resolved.get(id(door))
            if not connects:
                errors.append(f"门 {door.guid} 无法由几何证据确定两个同层房间（容差 {tol:g}m）")
                continue
            for guid in connects:
                room = rooms_by_guid.get(guid)
                if room is None:
                    errors.append(f"门 {door.guid} 的邻接结果引用了不存在的房间 {guid}")
                    continue
                if _finite_point(door.point):
                    distance = polygon_boundary_distance(tuple(door.point[:2]), room.polygon)
                    if distance > float(tol) + _EPS:
                        errors.append(
                            f"门 {door.guid} 与房间 {guid} 的边界距离 {distance:.3f}m 超过容差 {tol:g}m"
                        )

    # 竖向交通
    ordered = [storey.name for storey in model.storey_order()]
    index = {name: position for position, name in enumerate(ordered)}
    valid_verticals = 0
    vertical_endpoints = []
    for vertical_index, vertical in enumerate(model.verticals):
        label = vertical.guid or f"{vertical.type}[{vertical_index}]"
        if vertical.type not in ("stair", "elevator"):
            errors.append(f"竖向连接 {label} 类型非法: {vertical.type}")
        from_storey = model.storey(vertical.from_storey)
        to_storey = model.storey(vertical.to_storey)
        if from_storey is None or to_storey is None:
            errors.append(
                f"竖向连接 {label} 引用了不存在的楼层: {vertical.from_storey}→{vertical.to_storey}"
            )
            continue
        if vertical.from_storey == vertical.to_storey:
            errors.append(f"竖向连接 {label} 的起始层与目标层相同")
            continue
        if abs(index[vertical.from_storey] - index[vertical.to_storey]) != 1:
            errors.append(
                f"竖向连接 {label} 不是相邻楼层: {vertical.from_storey}→{vertical.to_storey}"
            )
        if not _finite_point(vertical.at):
            errors.append(f"竖向连接 {label} 缺少合法的二维位置 at")
            continue
        if not _finite_number(vertical.clearance) or float(vertical.clearance) <= 0:
            errors.append(f"竖向连接 {label} 的 clearance 必须为正数")
        from_guid = nearest_room_guid(from_storey.rooms, vertical.at, tol=tol)
        to_guid = nearest_room_guid(to_storey.rooms, vertical.at, tol=tol)
        if not from_guid or not to_guid:
            errors.append(
                f"竖向连接 {label} 在 {vertical.from_storey}/{vertical.to_storey} 缺少落点容差内的房间端点"
            )
            continue
        valid_verticals += 1
        vertical_endpoints.append((from_guid, to_guid))

    # 连通性：把门和有效竖向连接的端点并查集，确保所有房间在同一可达分量
    if require_connected and not duplicate_room_guid and rooms_by_guid:
        union_find = _UnionFind(list(rooms_by_guid))
        for door in model.all_doors():
            connects = resolved.get(id(door))
            if connects and all(guid in rooms_by_guid for guid in connects):
                union_find.union(connects[0], connects[1])
        for left, right in vertical_endpoints:
            if left in rooms_by_guid and right in rooms_by_guid:
                union_find.union(left, right)
        components = {union_find.find(guid) for guid in rooms_by_guid}
        if len(components) > 1:
            errors.append(f"房间拓扑不连通：存在 {len(components)} 个独立连通分量")
    elif require_connected and duplicate_room_guid:
        warnings.append("存在重复房间 GUID，已跳过连通分量结论")

    unverified = [
        "IndoorGML / GML XSD 标准符合性（当前没有模式验证）",
        "IFC 来源、单位、坐标配准和原始精度（需由读取阶段另行核验）",
        "语义类别、碰撞代理、质量/摩擦等物理属性与 USD 导出（当前版本未实现）",
        "目标仿真器加载、跨层通行和真实机器人可行性（需 T12 验收）",
    ]

    return {
        "schema_version": VALIDATION_SCHEMA_VERSION,
        "scope": VALIDATION_SCOPE,
        "ok": len(errors) == 0,
        "errors": errors,
        "warnings": list(dict.fromkeys(warnings)),
        "unverified": unverified,
        "stats": {
            "storeys": len(model.storeys),
            "cells": len(model.all_rooms()),
            "doors_total": len(model.all_doors()),
            "transitions": len(resolved),
            "unresolved_doors": len(unresolved),
            "interlayer": valid_verticals,
        },
        "checks": {
            "storey_count": len(model.storeys),
            "room_count": len(model.all_rooms()),
            "door_count": len(model.all_doors()),
            "resolved_doors": len(resolved),
            "vertical_count": len(model.verticals),
            "valid_vertical_endpoints": valid_verticals,
            "require_connected": bool(require_connected),
            "tol_m": float(tol),
        },
    }


def main_cli(args) -> int:
    model = BuildingModel.load(args.model)
    report = run(model, tol=getattr(args, "tol", 2.0),
                 require_connected=not getattr(args, "allow_disconnected", False))
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    status = "PASS" if report["ok"] else "FAIL"
    print(f"[validate] 拓扑质量检查 {status} → {args.out}")
    for error in report["errors"]:
        print(f"  ERROR {error}")
    for warning in report["warnings"]:
        print(f"  WARN {warning}")
    print(f"  覆盖范围: {report['scope']} | 未验证事项: {len(report['unverified'])}")
    return 0 if report["ok"] else 2
