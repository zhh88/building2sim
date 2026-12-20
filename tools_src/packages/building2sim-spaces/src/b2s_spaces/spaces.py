# SPDX-License-Identifier: Apache-2.0
"""
T2 · ifc-spaces — 房间 / 门 / 墙提取（IfcOpenShell）

输入：ifc-spaces --ifc x_local.ifc --storey "Level 2" --out level2_spaces.json
输出：level2_spaces.json（rooms/doors/walls）
可选：--model-out building.json 写出完整 BuildingModel，供 T5/T6/T7 消费。
"""
from __future__ import annotations
import json
from b2s_ifc import ifc_reader


def main_cli(args) -> None:
    model = ifc_reader.read_model(args.ifc, epsg=args.epsg)
    so = model.storey(args.storey)
    if so is None:
        raise SystemExit(f"找不到楼层: {args.storey}，可用: {[s.name for s in model.storeys]}")
    out = {
        "storey": so.name,
        "rooms": [r.__dict__ for r in so.rooms],
        "doors": [d.__dict__ for d in so.doors],
        "walls": [w.__dict__ for w in so.walls],
    }
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    if getattr(args, "model_out", None):
        model.save(args.model_out)
    print(f"[ifc-spaces] {len(so.rooms)} 房间 / {len(so.doors)} 门 / {len(so.walls)} 墙 → {args.out}")
    if getattr(args, "model_out", None):
        print(f"[ifc-spaces] 完整 BuildingModel → {args.model_out}")
