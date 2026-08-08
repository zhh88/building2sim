"""
T7 · ifc-validate — 质量自检门（纯 Python，零依赖，可独立运行）

真实问题：生成的导航图可能悬空节点 / 跨层错连 / 房间无中心。
交付前卡一道质量关，输出 JSON 报告。

校验规则：
  1. 每个房间必须有 centroid（否则 CellSpace 的 State 无法定位）
  2. 每个 InterLayerConnection 的两端必须属于"相邻楼层"（标高差最小），且类型确为 stair/elevator
  3. 每个有 connects 的门，连接的两个房间必须同层
  4. 楼层标题不能重复
"""
from __future__ import annotations
import json
from typing import Dict, Any, List
from ..model import BuildingModel


def run(model: BuildingModel) -> Dict[str, Any]:
    errors: List[str] = []
    warnings: List[str] = []

    # 楼层标高表
    elevations = {s.name: s.elevation for s in model.storeys}
    sorted_names = [s.name for s in model.storey_order()]

    # 规则 4：楼层名唯一
    seen = set()
    for s in model.storeys:
        if s.name in seen:
            errors.append(f"楼层名重复: {s.name}")
        seen.add(s.name)

    # 规则 1：房间必须有 centroid
    for r in model.all_rooms():
        if not r.centroid or len(r.centroid) < 2:
            errors.append(f"CellSpace#{r.guid}({r.name}) 无 centroid，几何退化")

    # 规则 2：跨层连接
    for v in model.verticals:
        if v.type not in ("stair", "elevator"):
            errors.append(f"InterLayerConnection#{v.guid or v.type} 类型非法: {v.type}")
        if v.from_storey not in elevations or v.to_storey not in elevations:
            errors.append(f"InterLayerConnection 引用了不存在的楼层: {v.from_storey}→{v.to_storey}")
            continue
        diff = abs(elevations[v.from_storey] - elevations[v.to_storey])
        # 相邻楼层：标高差在所有楼层相邻差的最小值附近（容差 0.5m）
        adjacent_diffs = [abs(elevations[sorted_names[i+1]] - elevations[sorted_names[i]])
                          for i in range(len(sorted_names)-1)]
        min_diff = min(adjacent_diffs) if adjacent_diffs else diff
        if adjacent_diffs and diff > min_diff + 0.5:
            errors.append(f"InterLayerConnection#{v.guid or v.type}: "
                          f"{v.from_storey}→{v.to_storey} 跨 {diff:.2f}m（应为相邻层 ~{min_diff:.2f}m）")

    # 规则 3：门连接同层
    for d in model.all_doors():
        if len(d.connects) >= 2:
            # connects 存的是 guid；检查两房间是否同层
            room_storey = {}
            for s in model.storeys:
                for r in s.rooms:
                    room_storey[r.guid] = s.name
            sa, sb = room_storey.get(d.connects[0]), room_storey.get(d.connects[1])
            if sa and sb and sa != sb:
                warnings.append(f"门 {d.guid} 连接了不同层房间: {sa}≠{sb}")

    return {
        "ok": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "stats": {
            "cells": len(model.all_rooms()),
            "transitions": len(model.all_doors()),
            "interlayer": len(model.verticals),
        },
    }


def main_cli(args) -> None:
    model = BuildingModel.load(args.model)
    report = run(model)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    status = "✅ 通过" if report["ok"] else "❌ 未通过"
    print(f"[ifc-validate] 质量自检 {status} → {args.out}")
    for e in report["errors"]:
        print(f"  ✗ {e}")
    for w in report["warnings"]:
        print(f"  ⚠ {w}")
