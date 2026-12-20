# SPDX-License-Identifier: Apache-2.0
"""T12 USD structural verification gate (not an Isaac Sim/PhysX runtime test)."""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, List

VERIFY_SCHEMA_VERSION = "0.2"
TOOL_VERSION = "0.2.0"


def _layer_tools(layer_data: Dict[str, Any]) -> List[str]:
    tools: List[str] = []
    for key in ("building2sim", "building2sim_physics"):
        value = layer_data.get(key)
        if value is None:
            continue
        try:
            payload = json.loads(value) if isinstance(value, str) else value
            if isinstance(payload, dict) and isinstance(payload.get("tool"), str):
                tools.append(payload["tool"])
        except (TypeError, ValueError, json.JSONDecodeError):
            continue
    return sorted(set(tools))


def verify_stage(usd_path: str, require_physics_material: bool = False) -> Dict[str, Any]:
    try:
        from pxr import Usd, UsdGeom, UsdPhysics, UsdShade
    except Exception as exc:
        raise RuntimeError("b2s-usd-verify requires the tested usd-core==25.5 runtime") from exc
    path = Path(usd_path)
    if not path.exists():
        raise FileNotFoundError(str(path))
    stage = Usd.Stage.Open(str(path))
    if stage is None:
        raise ValueError(f"could not open USD stage: {path}")

    errors: List[str] = []
    warnings: List[str] = []
    default_prim = stage.GetDefaultPrim()
    if not default_prim or not default_prim.IsValid():
        errors.append("USD stage has no valid defaultPrim")
    up_axis = str(UsdGeom.GetStageUpAxis(stage))
    meters_per_unit = float(UsdGeom.GetStageMetersPerUnit(stage))
    if up_axis != "Z":
        errors.append(f"USD stage upAxis is {up_axis!r}, expected 'Z'")
    if abs(meters_per_unit - 1.0) > 1e-9:
        errors.append(f"USD stage metersPerUnit is {meters_per_unit}, expected 1.0")

    colliders: List[str] = []
    enabled_count = 0
    bound_count = 0
    for prim in stage.Traverse():
        if not prim.HasAPI(UsdPhysics.CollisionAPI):
            continue
        prim_path = str(prim.GetPath())
        colliders.append(prim_path)
        collision_api = UsdPhysics.CollisionAPI(prim)
        enabled = collision_api.GetCollisionEnabledAttr().Get()
        if enabled is False:
            errors.append(f"collider {prim_path} has physics:collisionEnabled=false")
        else:
            enabled_count += 1
        material, _ = UsdShade.MaterialBindingAPI(prim).ComputeBoundMaterial("physics")
        if material and material.GetPrim().IsValid():
            bound_count += 1
        elif require_physics_material:
            errors.append(f"collider {prim_path} has no bound physics-purpose material")
    if not colliders:
        errors.append("USD stage contains no UsdPhysics.CollisionAPI prims")

    materials: List[Dict[str, Any]] = []
    for prim in stage.Traverse():
        if not prim.HasAPI(UsdPhysics.MaterialAPI):
            continue
        material_api = UsdPhysics.MaterialAPI(prim)
        static = material_api.GetStaticFrictionAttr().Get()
        dynamic = material_api.GetDynamicFrictionAttr().Get()
        restitution = material_api.GetRestitutionAttr().Get()
        material_path = str(prim.GetPath())
        if static is None or dynamic is None or restitution is None:
            errors.append(f"physics material {material_path} is missing a friction/restitution value")
            continue
        values = {
            "static_friction": float(static),
            "dynamic_friction": float(dynamic),
            "restitution": float(restitution),
        }
        if not all(math.isfinite(value) for value in values.values()):
            errors.append(f"physics material {material_path} has a non-finite value")
        if values["static_friction"] < 0 or values["dynamic_friction"] < 0:
            errors.append(f"physics material {material_path} has a negative friction coefficient")
        if not (0.0 <= values["restitution"] <= 1.0):
            errors.append(f"physics material {material_path} restitution is outside [0, 1]")
        if values["dynamic_friction"] > values["static_friction"] + 1e-12:
            warnings.append(f"physics material {material_path} has dynamic_friction > static_friction")
        materials.append({"path": material_path, **values})

    if not materials:
        message = "stage has no UsdPhysics.MaterialAPI material"
        if require_physics_material:
            errors.append(message)
        else:
            warnings.append(message)
    elif colliders and bound_count < len(colliders):
        warnings.append(
            f"only {bound_count}/{len(colliders)} colliders have a physics-purpose material binding"
        )

    layer_tools = _layer_tools(dict(stage.GetRootLayer().customLayerData))
    floor_count = sum(1 for path in colliders if "/Floors/" in path)
    wall_count = sum(1 for path in colliders if "/Walls/" in path)
    return {
        "schema_version": VERIFY_SCHEMA_VERSION,
        "scope": "usd-structure-v0.2",
        "tool": "b2s-usd-verify",
        "tool_version": TOOL_VERSION,
        "input_usd": path.name,
        "ok": len(errors) == 0,
        "errors": errors,
        "warnings": list(dict.fromkeys(warnings)),
        "unverified": [
            "未在 Isaac Sim / PhysX 或其他目标物理运行时中加载或执行",
            "未验证语义属性、碰撞几何保真度、可通行性或真实机器人可行性",
            "T8 物理参数是默认假设或用户配置，不是材料实测/标定值",
            "未检查质量、惯性、关节、动态刚体或渲染材质",
        ],
        "stage": {
            "default_prim": str(default_prim.GetPath()) if default_prim and default_prim.IsValid() else None,
            "up_axis": up_axis,
            "meters_per_unit": meters_per_unit,
            "layer_tools": layer_tools,
        },
        "stats": {
            "colliders_total": len(colliders),
            "colliders_enabled": enabled_count,
            "colliders_physics_material_bound": bound_count,
            "materials_total": len(materials),
            "colliders_under_floors_path": floor_count,
            "colliders_under_walls_path": wall_count,
        },
        "materials": materials,
        "checks": {
            "require_physics_material": bool(require_physics_material),
            "runtime_tested": False,
            "semantic_validation": False,
        },
    }


def main_cli(args) -> int:
    report = verify_stage(args.usd, require_physics_material=getattr(args, "require_physics_material", False))
    with open(args.out, "w", encoding="utf-8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
    status = "PASS" if report["ok"] else "FAIL"
    print(f"[usd-verify] USD 结构检查 {status} → {args.out}")
    for error in report["errors"]:
        print(f"  ERROR {error}")
    for warning in report["warnings"]:
        print(f"  WARN {warning}")
    print(f"  碰撞体 {report['stats']['colliders_total']} | 物理绑定 {report['stats']['colliders_physics_material_bound']}")
    return 0 if report["ok"] else 2
