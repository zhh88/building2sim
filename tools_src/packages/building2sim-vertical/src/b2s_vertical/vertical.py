# SPDX-License-Identifier: Apache-2.0
"""
T4 · ifc-vertical — 垂直交通识别（IfcOpenShell）

输入：ifc-vertical --ifc x_local.ifc --out vertical.json
输出：vertical.json（楼梯/电梯连接对）
"""
from __future__ import annotations
import json
from b2s_ifc import ifc_reader


def main_cli(args) -> None:
    model = ifc_reader.read_model(args.ifc, epsg=args.epsg)
    out = [
        {"type": v.type, "from": v.from_storey, "to": v.to_storey,
         "at": v.at, "clearance": v.clearance}
        for v in model.verticals
    ]
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(f"[ifc-vertical] {len(out)} 条垂直连接 → {args.out}")
