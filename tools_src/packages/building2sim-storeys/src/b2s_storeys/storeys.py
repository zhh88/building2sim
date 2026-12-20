# SPDX-License-Identifier: Apache-2.0
"""
T1 · ifc-storeys — 楼层分割（IfcOpenShell）

输入：ifc-storeys --ifc x_local.ifc --out storeys.json
输出：storeys.json（每层构件清单 + 标高）
"""
from __future__ import annotations
import json
from b2s_ifc import ifc_reader


def main_cli(args) -> None:
    model = ifc_reader.read_model(args.ifc, epsg=args.epsg)
    out = {
        "building": model.name,
        "storeys": [
            {"name": s.name, "elevation": s.elevation,
             "rooms": len(s.rooms), "doors": len(s.doors), "walls": len(s.walls)}
            for s in model.storey_order()
        ],
    }
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(f"[ifc-storeys] {len(out['storeys'])} 个楼层 → {args.out}")
