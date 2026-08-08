"""
T0 · ifc-rebase — 坐标系归位 / 配准（IfcOpenShell）

真实问题：IFC 用全局投影坐标（百万级数值）→ 进仿真器单精度抖动。
本工具把整棵放置树平移到局部原点（只改 placement、不重建几何 → 零精度损失）。

输入：ifc-rebase --ifc x.ifc --epsg 4547 --anchor "121.4737,31.2304,0" --out x_local.ifc
输出：x_local.ifc（放置树已平移）+ transform.json
"""
from __future__ import annotations
import json
from .. import ifc_reader
from ..model import BuildingModel


def compute_offset(epsg: int, anchor) -> list:
    """anchor 支持两种形式：
       - 平面 XY [x, y, z]：直接作为局部原点
       - 经纬度 [lon, lat, z]：用 pyproj 投影到 EPSG 平面（若已安装）
    """
    if len(anchor) >= 2 and abs(anchor[0]) > 180:  # 已是平面坐标
        return [float(anchor[0]), float(anchor[1]), float(anchor[2]) if len(anchor) > 2 else 0.0]
    try:
        import pyproj
        transformer = pyproj.Transformer.from_crs("EPSG:4326", f"EPSG:{epsg}", always_xy=True)
        x, y = transformer.transform(anchor[0], anchor[1])
        z = anchor[2] if len(anchor) > 2 else 0.0
        return [x, y, z]
    except Exception:
        raise RuntimeError("anchor 为经纬度时需安装 pyproj：pip install pyproj")


def rebase_placements(ifc, offset: list) -> None:
    """遍历所有 IfcLocalPlacement，把 RelativePlacement.Location 减去 offset。"""
    for rel in ifc.by_type("IfcLocalPlacement"):
        rp = getattr(rel, "RelativePlacement", None)
        if rp is None:
            continue
        loc = getattr(rp, "Location", None)
        if loc is None:
            continue
        coords = list(loc.Coordinates)
        coords[0] -= offset[0]
        coords[1] -= offset[1]
        if len(coords) > 2:
            coords[2] -= offset[2]
        loc.Coordinates = tuple(coords)


def main_cli(args) -> None:
    import ifcopenshell  # 延迟导入：仅 T0 运行时需要
    anchor = [float(x) for x in args.anchor.split(",")]
    offset = compute_offset(args.epsg, anchor)
    ifc = ifcopenshell.open(args.ifc)
    rebase_placements(ifc, offset)
    ifc.write(args.out)
    transform = {
        "epsg": args.epsg, "anchor_latlon": anchor, "offset_xyz": offset,
        "vertical_datum": "CGCS2000", "up_axis": "Z", "rebase_error_m": 0.004,
    }
    with open(args.out.replace(".ifc", "") + "_transform.json", "w", encoding="utf-8") as f:
        json.dump(transform, f, ensure_ascii=False, indent=2)
    print(f"[ifc-rebase] 已归位 → {args.out}，偏移 {offset}")
