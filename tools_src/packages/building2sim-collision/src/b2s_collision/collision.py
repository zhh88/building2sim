# SPDX-License-Identifier: Apache-2.0
"""T10 approximate static collision proxy export to USD.

The proxy contains thin floor meshes for room polygons and wall boxes around
room boundaries with gaps cut for connected doors. It is deliberately limited:
no ceilings, dynamic bodies, friction, mass, semantic labels, or target-physics
runtime validation are produced here.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

from b2s_core.model import BuildingModel, Room
from b2s_core.room_adj import polygon_is_valid, polygon_signed_area
from b2s_wallcut import run as cut_wall_segments

COLLISION_SCHEMA_VERSION = "0.2"
TOOL_VERSION = "0.2.0"
_EPS = 1e-9


def _sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_]", "_", str(value))
    return cleaned[:40] or "item"


def _cross(ax: float, ay: float, bx: float, by: float) -> float:
    return ax * by - ay * bx


def _point_in_triangle(point, a, b, c) -> bool:
    px, py = point
    d1 = _cross(b[0] - a[0], b[1] - a[1], px - a[0], py - a[1])
    d2 = _cross(c[0] - b[0], c[1] - b[1], px - b[0], py - b[1])
    d3 = _cross(a[0] - c[0], a[1] - c[1], px - c[0], py - c[1])
    has_negative = min(d1, d2, d3) < -_EPS
    has_positive = max(d1, d2, d3) > _EPS
    return not (has_negative and has_positive)


def _triangle_area(a, b, c) -> float:
    return _cross(b[0] - a[0], b[1] - a[1], c[0] - a[0], c[1] - a[1])


def triangulate_polygon(polygon: Sequence[Sequence[float]]) -> List[Tuple[int, int, int]]:
    """Ear-clipping triangulation for a simple polygon; raises ValueError otherwise."""
    if not polygon_is_valid(list(polygon)):
        raise ValueError("room polygon is degenerate or has fewer than 3 vertices")
    points = [(float(p[0]), float(p[1])) for p in polygon]
    orientation = 1.0 if polygon_signed_area(points) > 0 else -1.0
    remaining = list(range(len(points)))
    triangles: List[Tuple[int, int, int]] = []
    guard = 0
    while len(remaining) > 3:
        guard += 1
        if guard > len(points) ** 2:
            raise ValueError("room polygon could not be triangulated (non-simple?)")
        ear_found = False
        for position in range(len(remaining)):
            i0 = remaining[position - 1]
            i1 = remaining[position]
            i2 = remaining[(position + 1) % len(remaining)]
            a, b, c = points[i0], points[i1], points[i2]
            if orientation * _triangle_area(a, b, c) <= _EPS:
                continue
            blocked = False
            for other in remaining:
                if other in (i0, i1, i2):
                    continue
                if _point_in_triangle(points[other], a, b, c):
                    blocked = True
                    break
            if blocked:
                continue
            triangles.append((i0, i1, i2))
            remaining.pop(position)
            ear_found = True
            break
        if not ear_found:
            raise ValueError("room polygon could not be triangulated (non-simple?)")
    if len(remaining) == 3:
        a, b, c = (points[index] for index in remaining)
        if abs(_triangle_area(a, b, c)) <= _EPS:
            raise ValueError("room polygon leaves a degenerate final triangle")
        triangles.append((remaining[0], remaining[1], remaining[2]))
    return triangles


def _define_floor_collider(stage, path: str, room: Room, z_top: float,
                           thickness: float, Gf, UsdGeom, UsdPhysics) -> None:
    polygon = [(float(point[0]), float(point[1])) for point in room.polygon]
    triangles = triangulate_polygon(polygon)
    count = len(polygon)
    z_bottom = z_top - thickness
    points = [Gf.Vec3f(x, y, z_top) for x, y in polygon]
    points += [Gf.Vec3f(x, y, z_bottom) for x, y in polygon]
    counts: List[int] = []
    indices: List[int] = []
    for a, b, c in triangles:
        counts.append(3)
        indices.extend((a, b, c))
    for a, b, c in triangles:
        counts.append(3)
        indices.extend((count + c, count + b, count + a))
    for index in range(count):
        nxt = (index + 1) % count
        counts.append(4)
        indices.extend((index, nxt, count + nxt, count + index))
    mesh = UsdGeom.Mesh.Define(stage, path)
    mesh.CreatePointsAttr(points)
    mesh.CreateFaceVertexCountsAttr(counts)
    mesh.CreateFaceVertexIndicesAttr(indices)
    mesh.CreateSubdivisionSchemeAttr("none")
    mesh.CreateDoubleSidedAttr(True)
    collision_api = UsdPhysics.CollisionAPI.Apply(mesh.GetPrim())
    collision_api.CreateCollisionEnabledAttr(True)
    mesh_collision = UsdPhysics.MeshCollisionAPI.Apply(mesh.GetPrim())
    mesh_collision.CreateApproximationAttr("none")


def _define_wall_collider(stage, path: str, a: Tuple[float, float],
                          b: Tuple[float, float], z_bottom: float, height: float,
                          thickness: float, Gf, UsdGeom, UsdPhysics) -> None:
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy)
    if length <= _EPS:
        return
    cube = UsdGeom.Cube.Define(stage, path)
    cube.CreateSizeAttr(1.0)
    xformable = UsdGeom.Xformable(cube.GetPrim())
    xformable.AddTranslateOp().Set(Gf.Vec3d((a[0] + b[0]) / 2.0,
                                            (a[1] + b[1]) / 2.0,
                                            z_bottom + height / 2.0))
    xformable.AddRotateZOp().Set(math.degrees(math.atan2(dy, dx)))
    xformable.AddScaleOp().Set(Gf.Vec3f(length, thickness, height))
    collision_api = UsdPhysics.CollisionAPI.Apply(cube.GetPrim())
    collision_api.CreateCollisionEnabledAttr(True)


def build_collision_stage(model: BuildingModel, out_path: str,
                          report_path: str | None = None,
                          default_storey_height: float = 3.0,
                          wall_thickness: float = 0.1,
                          floor_thickness: float = 0.05,
                          tol: float = 0.5) -> Dict[str, Any]:
    """Write an approximate static USD collision proxy and a verification report."""
    if min(default_storey_height, wall_thickness, floor_thickness) <= 0 or tol < 0:
        raise ValueError("heights and thicknesses must be positive; tol must be non-negative")
    try:
        from pxr import Gf, Usd, UsdGeom, UsdPhysics
    except Exception as exc:
        raise RuntimeError("b2s-collision requires the tested usd-core==25.5 runtime") from exc

    ordered = model.storey_order()
    cut_report = cut_wall_segments(model, tol=tol)
    warnings: List[str] = list(cut_report["warnings"])
    cut_by_storey = {item["name"]: item["wall_segments"] for item in cut_report["storeys"]}
    # Validate all polygons before creating the output file, so a rejected model
    # does not leave a partial USD stage behind.
    for storey in ordered:
        for room in storey.rooms:
            triangulate_polygon(room.polygon)
    heights: Dict[str, float] = {}
    for index, storey in enumerate(ordered):
        if index + 1 < len(ordered):
            delta = ordered[index + 1].elevation - storey.elevation
            heights[storey.name] = delta if delta > 0.1 else default_storey_height
        else:
            heights[storey.name] = default_storey_height

    stage = Usd.Stage.CreateNew(str(out_path))
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage, 1.0)
    world = UsdGeom.Xform.Define(stage, "/World")
    stage.SetDefaultPrim(world.GetPrim())
    UsdGeom.Xform.Define(stage, "/World/Storeys")
    stage.GetRootLayer().customLayerData = {
        "building2sim": json.dumps({
            "tool": "b2s-collision",
            "tool_version": TOOL_VERSION,
            "schema_version": COLLISION_SCHEMA_VERSION,
            "source_model_schema": model.schema_version,
        }, ensure_ascii=False)
    }

    storey_reports: List[Dict[str, Any]] = []
    floor_total = 0
    wall_total = 0
    for storey_index, storey in enumerate(ordered):
        height = heights[storey.name]
        storey_path = f"/World/Storeys/S{storey_index:02d}_{_safe(storey.name)}"
        UsdGeom.Xform.Define(stage, storey_path)
        floors_path = storey_path + "/Floors"
        walls_path = storey_path + "/Walls"
        UsdGeom.Xform.Define(stage, floors_path)
        UsdGeom.Xform.Define(stage, walls_path)

        floor_count = 0
        for room_index, room in enumerate(storey.rooms):
            room_path = f"{floors_path}/Floor_{room_index:03d}_{_safe(room.guid)}"
            _define_floor_collider(stage, room_path, room, storey.elevation,
                                    floor_thickness, Gf, UsdGeom, UsdPhysics)
            floor_count += 1

        segments = cut_by_storey[storey.name]
        for wall_index, segment in enumerate(segments):
            a = (float(segment["a"][0]), float(segment["a"][1]))
            b = (float(segment["b"][0]), float(segment["b"][1]))
            _define_wall_collider(stage, f"{walls_path}/Wall_{wall_index:04d}", a, b,
                                   storey.elevation, height, wall_thickness,
                                   Gf, UsdGeom, UsdPhysics)
        wall_count = len(segments)
        floor_total += floor_count
        wall_total += wall_count
        storey_reports.append({
            "name": storey.name,
            "elevation_m": float(storey.elevation),
            "height_m": float(height),
            "floor_colliders": floor_count,
            "wall_colliders": wall_count,
        })

    stage.GetRootLayer().Save()
    opened = Usd.Stage.Open(str(out_path))
    if opened is None:
        raise RuntimeError("written USD stage could not be reopened")
    floor_verified = 0
    wall_verified = 0
    collision_prims = 0
    for prim in opened.Traverse():
        if prim.HasAPI(UsdPhysics.CollisionAPI):
            collision_prims += 1
            if "/Floors/" in str(prim.GetPath()):
                floor_verified += 1
            elif "/Walls/" in str(prim.GetPath()):
                wall_verified += 1
    if floor_verified != floor_total or wall_verified != wall_total:
        raise RuntimeError("reopened USD collider counts do not match generated counts")

    report: Dict[str, Any] = {
        "schema_version": COLLISION_SCHEMA_VERSION,
        "tool": "b2s-collision",
        "tool_version": TOOL_VERSION,
        "source_model_schema": model.schema_version,
        "output_usd": Path(out_path).name,
        "output_usd_sha256": _sha256(str(out_path)),
        "settings": {
            "default_storey_height_m": float(default_storey_height),
            "wall_thickness_m": float(wall_thickness),
            "floor_thickness_m": float(floor_thickness),
            "tol_m": float(tol),
        },
        "summary": {
            "storeys": len(ordered),
            "floor_colliders": floor_total,
            "wall_colliders": wall_total,
            "total_colliders": floor_total + wall_total,
            "doors_total": len(model.all_doors()),
            "doors_with_openings": cut_report["summary"]["doors_with_openings"],
            "unresolved_doors": cut_report["summary"]["unresolved_doors"],
        },
        "storeys": storey_reports,
        "warnings": list(dict.fromkeys(warnings)),
        "verification": {
            "reopened": True,
            "up_axis": str(UsdGeom.GetStageUpAxis(opened)),
            "meters_per_unit": float(UsdGeom.GetStageMetersPerUnit(opened)),
            "collision_prims": collision_prims,
            "floor_colliders": floor_verified,
            "wall_colliders": wall_verified,
            "physics_runtime_tested": False,
            "semantic_attributes_written": False,
        },
        "unverified": [
            "未在 Isaac Sim / PhysX 或其他目标运行时加载和执行",
            "未生成 ceiling、动态刚体、质量、摩擦或恢复系数",
            "墙体是二维轮廓拉伸的近似静态碰撞，不是精确 CAD 布尔结果",
            "未写入 USD Semantics 或 object-level 语义标签",
        ],
    }
    report_file = report_path or str(Path(out_path).with_name(Path(out_path).stem + "_collision_report.json"))
    with open(report_file, "w", encoding="utf-8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
    return report


def main_cli(args) -> int:
    model = BuildingModel.load(args.model)
    report = build_collision_stage(
        model,
        args.out,
        report_path=getattr(args, "report", None),
        default_storey_height=getattr(args, "default_storey_height", 3.0),
        wall_thickness=getattr(args, "wall_thickness", 0.1),
        floor_thickness=getattr(args, "floor_thickness", 0.05),
        tol=getattr(args, "tol", 0.5),
    )
    summary = report["summary"]
    print(f"[collision] USD 碰撞代理 → {args.out}")
    print(f"  楼层 {summary['storeys']} | 地板 {summary['floor_colliders']} | "
          f"墙片 {summary['wall_colliders']} | 有门洞的门 {summary['doors_with_openings']}")
    for warning in report["warnings"]:
        print(f"  WARN {warning}")
    print("  仅验证 USD 可重开与碰撞计数；未做目标物理运行时验收")
    return 0
