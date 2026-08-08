"""
T6 · navgraph — IndoorGML 生成器（纯 Python，仅用标准库 xml.etree，可独立运行）

真实问题：把房间/门/楼梯翻成标准室内导航图(OGC IndoorGML 1.1 Core)，
可供任何 IndoorGML 兼容引擎消费，且保留到 IFC 的反向引用(externalReference)。

输出结构（双空间模型）：
  - 每层一个 SpaceLayer，内含 CellSpace(实体/Primal) + State(节点/Dual)
  - 每个门 → 一个 Transition，连接同层两个 State
  - 每个楼梯/电梯 → 一个 InterLayerConnection，跨层连接两个 State

注意：这是 1.1 的 GML 编码实现；2.0(2025-08)解耦概念/编码，未来可平滑迁 JSON。
"""
from __future__ import annotations
import xml.etree.ElementTree as ET
from typing import Dict, Any
from ..model import BuildingModel

NS = {
    "gml": "http://www.opengis.net/gml/3.2",
    "indoorgml": "http://www.opengis.net/indoorgml/1.0/core",
    "xlink": "http://www.w3.org/1999/xlink",
}
ET.register_namespace("gml", NS["gml"])
ET.register_namespace("indoorgml", NS["indoorgml"])
ET.register_namespace("xlink", NS["xlink"])


def _q(name: str) -> str:
    prefix, local = name.split(":")
    return f"{{{NS[prefix]}}}{local}"


def build(model: BuildingModel) -> ET.Element:
    root = ET.Element(_q("indoorgml:IndoorGML"), attrib={_q("gml:id"): "indoor_" + _q_safe(model.name)})
    layers = ET.SubElement(root, _q("indoorgml:spaceLayers"))

    # 收集跨层连接：from/to storey 名 → 用该层第一个房间 State 作代表端点
    storey_first_state: Dict[str, str] = {}

    for s in model.storey_order():
        layer = ET.SubElement(layers, _q("indoorgml:SpaceLayer"), attrib={_q("gml:id"): f"L_{s.name}"})
        # --- CellSpace + State (Dual 节点 = 房间中心) ---
        cell_members = ET.SubElement(layer, _q("indoorgml:cellSpaceMembers"))
        state_members = ET.SubElement(layer, _q("indoorgml:stateMembers"))
        trans_members = ET.SubElement(layer, _q("indoorgml:transitionMembers"))

        state_by_room: Dict[str, str] = {}
        for r in s.rooms:
            cid = f"C_{r.guid}"
            cs = ET.SubElement(cell_members, _q("indoorgml:CellSpace"), attrib={_q("gml:id"): cid})
            ext = ET.SubElement(cs, _q("indoorgml:externalReference"))
            ET.SubElement(ext, _q("indoorgml:informationSystem")).text = "IFC"
            ET.SubElement(ext, _q("indoorgml:externalObject")).text = r.guid
            # Dual State
            sid = f"S_{r.guid}"
            st = ET.SubElement(state_members, _q("indoorgml:State"), attrib={_q("gml:id"): sid})
            point = ET.SubElement(st, _q("indoorgml:geometry"))
            pos = ET.SubElement(point, _q("gml:Point"))
            ET.SubElement(pos, _q("gml:pos")).text = f"{r.centroid[0]} {r.centroid[1]}"
            state_by_room[r.guid] = sid

        storey_first_state[s.name] = next(iter(state_by_room.values()), "")

        # --- Transition (门) ---
        guid2name_state = state_by_room
        for d in s.doors:
            if len(d.connects) < 2:
                continue
            tid = f"T_{d.guid}"
            tr = ET.SubElement(trans_members, _q("indoorgml:Transition"), attrib={_q("gml:id"): tid})
            ext = ET.SubElement(tr, _q("indoorgml:externalReference"))
            ET.SubElement(ext, _q("indoorgml:externalObject")).text = d.guid
            connects = ET.SubElement(tr, _q("indoorgml:connects"))
            for room_guid in d.connects[:2]:
                ref = ET.SubElement(connects, _q("indoorgml:state"))
                ref.set(_q("xlink:href"), f"#{guid2name_state.get(room_guid, '')}")

    # --- InterLayerConnection (楼梯/电梯) ---
    for v in model.verticals:
        il = ET.SubElement(layers, _q("indoorgml:InterLayerConnection"),
                           attrib={_q("gml:id"): f"IL_{v.guid or v.type}_{v.from_storey}_{v.to_storey}"})
        ext = ET.SubElement(il, _q("indoorgml:externalReference"))
        ET.SubElement(ext, _q("indoorgml:externalObject")).text = v.guid or v.type
        connects = ET.SubElement(il, _q("indoorgml:connects"))
        for st_name in (v.from_storey, v.to_storey):
            ref = ET.SubElement(connects, _q("indoorgml:state"))
            ref.set(_q("xlink:href"), f"#{storey_first_state.get(st_name, '')}")

    return root


def _q_safe(name: str) -> str:
    return "".join(ch for ch in name if ch.isalnum() or ch in "_-")


def run(model: BuildingModel, out_path: str) -> Dict[str, Any]:
    root = build(model)
    tree = ET.ElementTree(root)
    tree.write(out_path, encoding="utf-8", xml_declaration=True)
    return {
        "file": out_path,
        "storeys": len(model.storeys),
        "cells": len(model.all_rooms()),
        "transitions": len(model.all_doors()),
        "interlayer": len(model.verticals),
    }


def main_cli(args) -> None:
    model = BuildingModel.load(args.model)
    info = run(model, args.out)
    print(f"[navgraph] IndoorGML 已生成 → {args.out}")
    print(f"  楼层 {info['storeys']} | CellSpace {info['cells']} | "
          f"Transition {info['transitions']} | InterLayerConnection {info['interlayer']}")
