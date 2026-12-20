# SPDX-License-Identifier: Apache-2.0
"""
T6 · navgraph — IndoorGML-style GML 生成器（纯 Python）

真实问题：把房间/门/楼梯翻成可供室内导航系统读取的分层图，并保留到 IFC
对象的反向引用。输出是 **实验性 IndoorGML-style GML**，尚未通过 OGC XSD
验证；不要把本工具的“生成成功”当成标准符合性证书。

v0.2 修复：
  - 自动用 T5 的同一套几何证据推断缺失的 connects，不再静默跳过门；
  - 摘要中的 Transition / InterLayerConnection 数量等于实际写入 XML 的数量；
  - 跨层连接挂到竖向设施位置最近的房间 State，而不是每层第一个房间；
  - 无证据的门保持未决并给出警告，不猜测最远房间。
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Tuple

from b2s_core.model import BuildingModel
from b2s_core.room_adj import nearest_room_guid, resolve_adjacency

NS = {
    "gml": "http://www.opengis.net/gml/3.2",
    "indoorgml": "http://www.opengis.net/indoorgml/1.0/core",
    "xlink": "http://www.w3.org/1999/xlink",
}
ET.register_namespace("gml", NS["gml"])
ET.register_namespace("indoorgml", NS["indoorgml"])
ET.register_namespace("xlink", NS["xlink"])
GRAPH_SCHEMA_VERSION = "0.2"


def _q(name: str) -> str:
    prefix, local = name.split(":")
    return f"{{{NS[prefix]}}}{local}"


def _q_safe(name: str) -> str:
    return "".join(ch for ch in str(name) if ch.isalnum() or ch in "_-.")


def _unique_id(prefix: str, raw: str, used: set[str]) -> str:
    safe = _q_safe(raw) or "unnamed"
    base = f"{prefix}_{safe}"
    candidate = base
    suffix = 2
    while candidate in used:
        candidate = f"{base}_{suffix}"
        suffix += 1
    used.add(candidate)
    return candidate


def _build(model: BuildingModel, tol: float) -> Tuple[ET.Element, Dict[str, Any]]:
    resolved, adjacency_warnings, unresolved = resolve_adjacency(model, tol)
    warnings: List[str] = list(dict.fromkeys(adjacency_warnings))

    root = ET.Element(_q("indoorgml:IndoorGML"), attrib={
        _q("gml:id"): "indoor_" + (_q_safe(model.name) or "building")
    })
    layers = ET.SubElement(root, _q("indoorgml:spaceLayers"))
    used_ids = {_q_safe("indoor_" + (_q_safe(model.name) or "building"))}

    state_by_room: Dict[Tuple[str, str], str] = {}
    cells = 0
    transitions = 0
    interlayer = 0

    for storey in model.storey_order():
        layer_id = _unique_id("L", storey.name, used_ids)
        layer = ET.SubElement(layers, _q("indoorgml:SpaceLayer"),
                              attrib={_q("gml:id"): layer_id})
        cell_members = ET.SubElement(layer, _q("indoorgml:cellSpaceMembers"))
        state_members = ET.SubElement(layer, _q("indoorgml:stateMembers"))
        trans_members = ET.SubElement(layer, _q("indoorgml:transitionMembers"))

        for room in storey.rooms:
            cell_id = _unique_id("C", room.guid, used_ids)
            cell = ET.SubElement(cell_members, _q("indoorgml:CellSpace"),
                                 attrib={_q("gml:id"): cell_id})
            ext = ET.SubElement(cell, _q("indoorgml:externalReference"))
            ET.SubElement(ext, _q("indoorgml:informationSystem")).text = "IFC"
            ET.SubElement(ext, _q("indoorgml:externalObject")).text = room.guid

            state_id = _unique_id("S", room.guid, used_ids)
            state = ET.SubElement(state_members, _q("indoorgml:State"),
                                  attrib={_q("gml:id"): state_id})
            point = ET.SubElement(state, _q("indoorgml:geometry"))
            gml_point = ET.SubElement(point, _q("gml:Point"))
            centroid = room.centroid if isinstance(room.centroid, (list, tuple)) and len(room.centroid) >= 2 else [0.0, 0.0]
            ET.SubElement(gml_point, _q("gml:pos")).text = f"{centroid[0]} {centroid[1]}"
            state_by_room[(storey.name, room.guid)] = state_id
            cells += 1

        for door in storey.doors:
            connects = resolved.get(id(door), [])
            target_states = [state_by_room.get((storey.name, guid)) for guid in connects]
            if len(target_states) < 2 or any(target is None for target in target_states):
                if not any(item.get("door") == door.guid and item.get("storey") == storey.name
                           for item in unresolved):
                    warnings.append(f"门 {door.guid} 的邻接端点无法在楼层 {storey.name} 的 State 中解析，未写入 Transition")
                continue
            transition_id = _unique_id("T", door.guid, used_ids)
            transition = ET.SubElement(trans_members, _q("indoorgml:Transition"),
                                       attrib={_q("gml:id"): transition_id})
            ext = ET.SubElement(transition, _q("indoorgml:externalReference"))
            ET.SubElement(ext, _q("indoorgml:externalObject")).text = door.guid
            link = ET.SubElement(transition, _q("indoorgml:connects"))
            for state_id in target_states[:2]:
                reference = ET.SubElement(link, _q("indoorgml:state"))
                reference.set(_q("xlink:href"), f"#{state_id}")
            transitions += 1

    for index, vertical in enumerate(model.verticals):
        from_storey = model.storey(vertical.from_storey)
        to_storey = model.storey(vertical.to_storey)
        from_guid = nearest_room_guid(from_storey.rooms, vertical.at, tol=tol) if from_storey else None
        to_guid = nearest_room_guid(to_storey.rooms, vertical.at, tol=tol) if to_storey else None
        from_state = state_by_room.get((vertical.from_storey, from_guid)) if from_guid else None
        to_state = state_by_room.get((vertical.to_storey, to_guid)) if to_guid else None
        if not from_state or not to_state:
            warnings.append(
                f"竖向连接 {vertical.guid or vertical.type} 无法在 {vertical.from_storey}"
                f" / {vertical.to_storey} 找到有效的上下端房间 State，未写入 XML"
            )
            continue
        vertical_raw = vertical.guid or f"{vertical.type}_{vertical.from_storey}_{vertical.to_storey}_{index}"
        il_id = _unique_id("IL", vertical_raw, used_ids)
        il = ET.SubElement(
            layers,
            _q("indoorgml:InterLayerConnection"),
            attrib={_q("gml:id"): il_id},
        )
        ext = ET.SubElement(il, _q("indoorgml:externalReference"))
        ET.SubElement(ext, _q("indoorgml:externalObject")).text = vertical.guid or vertical.type
        link = ET.SubElement(il, _q("indoorgml:connects"))
        for state_id in (from_state, to_state):
            reference = ET.SubElement(link, _q("indoorgml:state"))
            reference.set(_q("xlink:href"), f"#{state_id}")
        interlayer += 1

    info: Dict[str, Any] = {
        "schema_version": GRAPH_SCHEMA_VERSION,
        "storeys": len(model.storeys),
        "cells": cells,
        "transitions": transitions,
        "interlayer": interlayer,
        "unresolved_doors": len(unresolved),
        "warnings": list(dict.fromkeys(warnings)),
    }
    return root, info


def build(model: BuildingModel, tol: float = 2.0) -> ET.Element:
    root, _ = _build(model, tol)
    return root


def run(model: BuildingModel, out_path: str, tol: float = 2.0) -> Dict[str, Any]:
    root, info = _build(model, tol)
    tree = ET.ElementTree(root)
    tree.write(out_path, encoding="utf-8", xml_declaration=True)
    info["file"] = out_path
    return info


def main_cli(args) -> int:
    model = BuildingModel.load(args.model)
    info = run(model, args.out, tol=getattr(args, "tol", 2.0))
    print(f"[navgraph] IndoorGML-style GML 已生成 → {args.out}")
    print(f"  楼层 {info['storeys']} | CellSpace {info['cells']} | "
          f"Transition {info['transitions']} | InterLayerConnection {info['interlayer']}")
    print(f"  未决门 {info['unresolved_doors']} | 警告 {len(info['warnings'])}")
    for warning in info["warnings"]:
        print(f"  WARN {warning}")
    return 0
