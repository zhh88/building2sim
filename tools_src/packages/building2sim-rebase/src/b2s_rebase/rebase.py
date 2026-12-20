# SPDX-License-Identifier: Apache-2.0
"""
T0 · ifc-rebase — 坐标系归位 / 配准（IfcOpenShell）

真实问题：IFC 用全局投影坐标（百万级数值）→ 进仿真器单精度抖动。
本工具只平移**根** IfcLocalPlacement，不重建几何。子放置使用相对坐标，
不能像旧实现那样对每个 IfcLocalPlacement 都减去偏移，否则会重复平移。

重要边界：
  - 输入偏移以米计；写出前按 IFC 项目长度单位换算。
  - 只处理 IfcLocalPlacement 的根放置；IfcMapConversion 的地理配准不自动改写。
  - 写出后重新打开 IFC，对带 ObjectPlacement 的产品比较世界坐标位移；
    实测最大误差写入 transform 清单，不再写死精度数字。
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any, Dict, List

from b2s_ifc import ifc_reader

T0_SCHEMA_VERSION = "0.2"
_VERIFY_TOLERANCE_M = 1e-5


def _sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _finite(values) -> bool:
    return all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
               for v in values)


def compute_offset(epsg: int, anchor, anchor_kind: str = "auto") -> List[float]:
    """返回以米计的平移量。

    ``anchor_kind``:
      - ``xy``：anchor 已是 EPSG 平面坐标；
      - ``lonlat``：anchor 是经度、纬度、[Z]，用 pyproj 转 EPSG；
      - ``auto``：经纬度范围外视为平面坐标，范围内按经纬度处理。坐标范围
        有歧义时请显式指定 ``xy``。
    """
    if len(anchor) < 2:
        raise ValueError("anchor 至少需要两个数值")
    values = [float(v) for v in anchor[:3]]
    if not _finite(values):
        raise ValueError("anchor 含非有限数值")
    if len(values) == 2:
        values.append(0.0)
    kind = anchor_kind or "auto"
    if kind not in ("auto", "lonlat", "xy"):
        raise ValueError(f"unsupported anchor_kind: {anchor_kind}")
    lon, lat, z = values
    if kind == "auto":
        kind = "lonlat" if (-180.0 <= lon <= 180.0 and -90.0 <= lat <= 90.0) else "xy"
    if kind == "xy":
        return [lon, lat, z]
    if not (-180.0 <= lon <= 180.0 and -90.0 <= lat <= 90.0):
        raise ValueError("经纬度 anchor 超出合法范围")
    try:
        import pyproj
        transformer = pyproj.Transformer.from_crs("EPSG:4326", f"EPSG:{epsg}", always_xy=True)
        x, y = transformer.transform(lon, lat)
    except Exception as exc:
        raise RuntimeError(
            "anchor 为经纬度时需要可用的 pyproj 与目标 EPSG；可安装 pyproj，"
            "或显式传 --anchor-kind xy 提供平面坐标"
        ) from exc
    if not math.isfinite(float(x)) or not math.isfinite(float(y)):
        raise ValueError("anchor 投影结果不是有限数值")
    return [float(x), float(y), float(z)]


def rebase_placements(ifc, offset: List[float]) -> int:
    """只平移根 IfcLocalPlacement 的 xy[z] 坐标；返回被修改的根数量。"""
    if len(offset) < 2 or not _finite(offset[:3]):
        raise ValueError("offset 必须含至少两个有限数值")
    offsets = [float(offset[0]), float(offset[1]),
               float(offset[2]) if len(offset) > 2 else 0.0]
    roots = [
        placement for placement in ifc.by_type("IfcLocalPlacement")
        if getattr(placement, "PlacementRelTo", None) is None
    ]
    changed = 0
    for placement in roots:
        relative = getattr(placement, "RelativePlacement", None)
        location = getattr(relative, "Location", None)
        coordinates = list(getattr(location, "Coordinates", []) or [])
        if len(coordinates) < 2:
            continue
        updated = [float(value) for value in coordinates]
        updated[0] -= offsets[0]
        updated[1] -= offsets[1]
        if len(updated) >= 3:
            updated[2] -= offsets[2]
        location.Coordinates = tuple(updated)
        changed += 1
    return changed


def _placement_origins(ifc) -> Dict[str, List[float]]:
    import ifcopenshell.util.placement as util_plc

    origins: Dict[str, List[float]] = {}
    for product in ifc.by_type("IfcProduct"):
        guid = getattr(product, "GlobalId", None)
        if not guid or getattr(product, "ObjectPlacement", None) is None:
            continue
        try:
            matrix = util_plc.get_local_placement(product.ObjectPlacement)
            origins[guid] = [float(matrix[0][3]), float(matrix[1][3]), float(matrix[2][3])]
        except Exception:
            continue
    return origins


def _verify_world_shift(before: Dict[str, List[float]], ifc, offset_ifc_units: List[float],
                        unit_scale_to_m: float) -> Dict[str, Any]:
    import ifcopenshell.util.placement as util_plc

    compared = 0
    missing = 0
    max_error_m = 0.0
    for guid, old_origin in before.items():
        try:
            product = ifc.by_guid(guid)
        except Exception:
            product = None
        if product is None or getattr(product, "ObjectPlacement", None) is None:
            missing += 1
            continue
        try:
            matrix = util_plc.get_local_placement(product.ObjectPlacement)
            new_origin = [float(matrix[0][3]), float(matrix[1][3]), float(matrix[2][3])]
        except Exception:
            missing += 1
            continue
        error = max(
            abs((new_origin[index] - old_origin[index]) + offset_ifc_units[index])
            for index in range(3)
        ) * unit_scale_to_m
        max_error_m = max(max_error_m, error)
        compared += 1
    return {
        "compared_products": compared,
        "missing_products": missing,
        "max_abs_error_m": max_error_m,
    }


def default_transform_path(out_path: str) -> str:
    output = Path(out_path)
    return str(output.with_name(output.stem + "_transform.json"))


def rebase_file(ifc_path: str, output_path: str, epsg: int, anchor,
                anchor_kind: str = "auto", transform_out: str | None = None) -> Dict[str, Any]:
    """平移 IFC 并写出实测校验清单；验证不通过时抛错。"""
    ifc_reader._require_ifc()
    import ifcopenshell
    import ifcopenshell.util.unit as util_unit

    source_path = Path(ifc_path)
    output = Path(output_path)
    if source_path.resolve() == output.resolve():
        raise ValueError("输出路径不能覆盖输入 IFC")
    source_sha256 = _sha256(str(source_path))

    ifc = ifcopenshell.open(str(source_path))
    unit_scale_to_m = float(util_unit.calculate_unit_scale(ifc))
    if not math.isfinite(unit_scale_to_m) or unit_scale_to_m <= 0:
        raise ValueError("IFC 项目长度单位换算无效")
    offset_m = compute_offset(epsg, anchor, anchor_kind=anchor_kind)
    offset_ifc_units = [value / unit_scale_to_m for value in offset_m]

    before = _placement_origins(ifc)
    root_count = rebase_placements(ifc, offset_ifc_units)
    if root_count == 0:
        raise RuntimeError("未找到可平移的根 IfcLocalPlacement，未写出结果")
    output.parent.mkdir(parents=True, exist_ok=True)
    ifc.write(str(output))

    after_ifc = ifcopenshell.open(str(output))
    verification = _verify_world_shift(before, after_ifc, offset_ifc_units, unit_scale_to_m)
    verification["tolerance_m"] = _VERIFY_TOLERANCE_M
    if verification["compared_products"] == 0:
        verification["status"] = "unverified"
    elif verification["max_abs_error_m"] <= _VERIFY_TOLERANCE_M and verification["missing_products"] == 0:
        verification["status"] = "passed"
    else:
        verification["status"] = "failed"

    manifest: Dict[str, Any] = {
        "schema_version": T0_SCHEMA_VERSION,
        "tool": "b2s-rebase",
        "source_ifc": source_path.name,
        "source_sha256": source_sha256,
        "output_ifc": output.name,
        "output_sha256": _sha256(str(output)),
        "epsg": int(epsg),
        "anchor_input": [float(v) for v in anchor[:3]],
        "anchor_kind": anchor_kind or "auto",
        "offset_xyz_m": offset_m,
        "offset_xyz_ifc_units": offset_ifc_units,
        "ifc_unit_scale_to_m": unit_scale_to_m,
        "up_axis": "Z",
        "method": "translate root IfcLocalPlacement relative locations",
        "root_placements_shifted": root_count,
        "map_conversion_rewritten": False,
        "map_conversion_present": bool(after_ifc.by_type("IfcMapConversion")),
        "verification": verification,
    }
    manifest_path = transform_out or default_transform_path(str(output))
    with open(manifest_path, "w", encoding="utf-8") as stream:
        json.dump(manifest, stream, ensure_ascii=False, indent=2)
    if verification["status"] != "passed":
        raise RuntimeError(
            "坐标归位验证未通过；详情见 transform 清单，不会声明成功："
            f"{verification}"
        )
    return manifest


def main_cli(args) -> int:
    anchor = [float(value) for value in args.anchor.split(",")]
    manifest = rebase_file(
        args.ifc,
        args.out,
        int(args.epsg),
        anchor,
        anchor_kind=getattr(args, "anchor_kind", "auto"),
        transform_out=getattr(args, "transform_out", None),
    )
    verification = manifest["verification"]
    print(f"[ifc-rebase] 已归位 → {args.out}")
    print(f"  根放置平移 {manifest['root_placements_shifted']} 个 | "
          f"核对产品 {verification['compared_products']} 个 | "
          f"实测最大误差 {verification['max_abs_error_m']:.3g}m")
    return 0
