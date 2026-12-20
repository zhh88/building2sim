# SPDX-License-Identifier: Apache-2.0
"""Core regression and failure-path tests for building2sim 0.2.

Run from tools_src:
    python -m unittest discover -s tests -v
"""
from __future__ import annotations

import json
import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from building2sim import __version__  # noqa: E402
from building2sim.model import SCHEMA_VERSION, BuildingModel, Door, Room, Storey  # noqa: E402
from building2sim.tools import collision, navgraph, ocrlayout, physics, room_adj, semantic, usd_verify, validate, wallcut  # noqa: E402
import b2s_core  # noqa: E402

FIX = ROOT / "fixtures" / "sample_building.json"
IFC_FIX = ROOT / "fixtures" / "ifc" / "AC20-FZK-Haus.ifc"
MINIMAL_USD = ROOT / "fixtures" / "minimal_collider.usda"
MINIMAL_PHYSICS_USD = ROOT / "fixtures" / "minimal_physics_collider.usda"
PLAN_IMAGE = ROOT / "fixtures" / "plan_sample.png"
GML_NS = "{http://www.opengis.net/indoorgml/1.0/core}"
XLINK_NS = "{http://www.w3.org/1999/xlink}"


def load_sample() -> BuildingModel:
    return BuildingModel.load(str(FIX))


def clear_connects(model: BuildingModel) -> None:
    for storey in model.storeys:
        for door in storey.doors:
            door.connects = []


def run_cli(*args: str) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env.pop("PYTHONIOENCODING", None)
    return subprocess.run(
        [sys.executable, "-m", "building2sim.cli", *args],
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )


class CorePipelineTests(unittest.TestCase):
    def test_sample_end_to_end_and_schema_version(self):
        model = load_sample()
        self.assertEqual(__version__, "0.2.0")
        self.assertEqual(model.schema_version, SCHEMA_VERSION)
        self.assertEqual(model.to_dict()["schema_version"], "0.2.0")
        self.assertEqual(len(model.storeys), 2)
        self.assertEqual(len(model.verticals), 1)

        adjacency = room_adj.run(model, tol=2.0, apply=True)
        self.assertEqual(len(adjacency["edges"]), 4)
        self.assertEqual(adjacency["unresolved"], [])
        self.assertTrue(all(edge["evidence"] == "declared" for edge in adjacency["edges"]))

        with tempfile.TemporaryDirectory() as temp:
            gml_path = os.path.join(temp, "sample.nav.gml")
            info = navgraph.run(model, gml_path)
            tree = ET.parse(gml_path)
            root = tree.getroot()
            cells = root.findall(f".//{GML_NS}CellSpace")
            transitions = root.findall(f".//{GML_NS}Transition")
            interlayer = root.findall(f".//{GML_NS}InterLayerConnection")
            self.assertEqual(len(cells), 6)
            self.assertEqual(len(transitions), 4)
            self.assertEqual(len(interlayer), 1)
            self.assertEqual(info["cells"], 6)
            self.assertEqual(info["transitions"], 4)
            self.assertEqual(info["interlayer"], 1)
            self.assertEqual(info["unresolved_doors"], 0)

            hrefs = [
                reference.attrib[f"{XLINK_NS}href"]
                for reference in interlayer[0].findall(f"{GML_NS}connects/{GML_NS}state")
            ]
            self.assertEqual(hrefs, ["#S_L1_Stair", "#S_L2_Stair"])

        report = validate.run(model)
        self.assertTrue(report["ok"], report["errors"])
        self.assertEqual(report["scope"], "topology-v0.2")
        self.assertEqual(report["stats"]["transitions"], 4)
        self.assertEqual(report["stats"]["interlayer"], 1)
        self.assertGreaterEqual(len(report["unverified"]), 1)
        schema = Path(b2s_core.__file__).resolve().parent / "schemas" / "building_model-0.2.0.schema.json"
        schema_payload = json.loads(schema.read_text(encoding="utf-8"))
        self.assertEqual(schema_payload["properties"]["schema_version"]["const"], SCHEMA_VERSION)

    def test_navgraph_infers_missing_connects_and_summary_matches_xml(self):
        model = load_sample()
        clear_connects(model)
        with tempfile.TemporaryDirectory() as temp:
            gml_path = os.path.join(temp, "inferred.nav.gml")
            info = navgraph.run(model, gml_path)
            root = ET.parse(gml_path).getroot()
            actual = len(root.findall(f".//{GML_NS}Transition"))
        self.assertEqual(info["transitions"], 4)
        self.assertEqual(info["transitions"], actual)
        self.assertEqual(info["unresolved_doors"], 0)
        self.assertEqual(info["warnings"], [])

    def test_vertical_connection_uses_nearest_valid_room(self):
        model = load_sample()
        # Move the vertical marker onto Level2's stair room; endpoint selection
        # must use geometry, not "first room in storey" order.
        model.storeys[1].rooms.reverse()
        with tempfile.TemporaryDirectory() as temp:
            root = navgraph.build(model)
            interlayer = root.findall(f".//{GML_NS}InterLayerConnection")
            hrefs = [
                reference.attrib[f"{XLINK_NS}href"]
                for reference in interlayer[0].findall(f"{GML_NS}connects/{GML_NS}state")
            ]
        self.assertEqual(hrefs, ["#S_L1_Stair", "#S_L2_Stair"])


class FailurePathTests(unittest.TestCase):
    def test_far_door_is_not_guessed_even_when_tol_is_zero(self):
        model = BuildingModel(
            name="far-rooms",
            storeys=[Storey(
                name="L1",
                elevation=0.0,
                rooms=[
                    Room(guid="A", name="A", storey="L1",
                         polygon=[[0, 0], [1, 0], [1, 1], [0, 1]], centroid=[0.5, 0.5]),
                    Room(guid="B", name="B", storey="L1",
                         polygon=[[100, 100], [101, 100], [101, 101], [100, 101]],
                         centroid=[100.5, 100.5]),
                ],
                doors=[Door(guid="D", name="D", storey="L1", point=[500, 500])],
            )],
        )
        result = room_adj.run(model, tol=0.0, apply=True)
        self.assertEqual(result["edges"], [])
        self.assertEqual(result["unresolved"][0]["door"], "D")
        self.assertEqual(model.storeys[0].doors[0].connects, [])
        report = validate.run(model)
        self.assertFalse(report["ok"])
        self.assertTrue(any("无法由几何证据确定" in error for error in report["errors"]))

    def test_degenerate_polygon_is_rejected(self):
        model = BuildingModel(
            name="degenerate",
            storeys=[Storey(
                name="L1",
                elevation=0.0,
                rooms=[Room(guid="A", name="A", storey="L1",
                            polygon=[[0, 0]], centroid=[0, 0])],
            )],
        )
        report = validate.run(model)
        self.assertFalse(report["ok"])
        self.assertTrue(any("多边形退化" in error for error in report["errors"]))

    def test_disconnected_rooms_are_rejected_by_default(self):
        model = load_sample()
        for storey in model.storeys:
            storey.doors = []
        model.verticals = []
        report = validate.run(model)
        self.assertFalse(report["ok"])
        self.assertTrue(any("不连通" in error for error in report["errors"]))
        relaxed = validate.run(model, require_connected=False)
        self.assertTrue(relaxed["ok"], relaxed["errors"])

    def test_explicit_connects_are_not_blindly_trusted(self):
        model = load_sample()
        model.storeys[0].doors[0].connects = ["L1_Hall", "L1_Stair"]
        report = validate.run(model)
        self.assertFalse(report["ok"])
        self.assertTrue(any("超过容差" in error or "边界距离" in error for error in report["errors"]))

    def test_unknown_schema_version_is_rejected_and_legacy_gets_upgraded(self):
        payload = load_sample().to_dict()
        payload["schema_version"] = "9.0.0"
        with self.assertRaises(ValueError):
            BuildingModel.from_dict(payload)

        legacy = load_sample().to_dict()
        legacy.pop("schema_version", None)
        loaded = BuildingModel.from_dict(legacy)
        self.assertEqual(loaded.schema_version, SCHEMA_VERSION)


class SemanticTests(unittest.TestCase):
    def test_sample_rooms_classified_with_rule_provenance(self):
        result = semantic.classify_model(load_sample())
        self.assertEqual(result["schema_version"], "0.2")
        self.assertEqual(result["summary"]["rooms"], 6)
        self.assertEqual(result["summary"]["mapped"], 6)
        self.assertEqual(result["summary"]["unknown"], 0)
        by_name = {room["name"]: room for room in result["rooms"]}
        self.assertEqual(by_name["大厅"]["semantic_class"], "lobby")
        self.assertEqual(by_name["走廊"]["semantic_class"], "corridor")
        self.assertEqual(by_name["楼梯间"]["semantic_class"], "stairwell")
        self.assertEqual(by_name["办公室A"]["semantic_class"], "office")
        self.assertTrue(all(room["source"] == "rule" for room in result["rooms"]))

    def test_unknown_requires_explicit_override_and_is_reported(self):
        model = BuildingModel(
            name="semantic-unknown",
            storeys=[Storey(
                name="L1", elevation=0.0,
                rooms=[
                    Room(guid="u1", name="R-101", storey="L1",
                         polygon=[[0, 0], [1, 0], [1, 1], [0, 1]], centroid=[0.5, 0.5]),
                    Room(guid="m1", name="会议室", storey="L1",
                         polygon=[[2, 0], [3, 0], [3, 1], [2, 1]], centroid=[2.5, 0.5]),
                ],
            )],
        )
        baseline = semantic.classify_model(model)
        self.assertEqual(baseline["summary"]["unknown"], 1)
        self.assertEqual(baseline["summary"]["coverage"], 0.5)
        self.assertTrue(any("u1" in warning for warning in baseline["warnings"]))

        overridden = semantic.classify_model(model, {"u1": "storage", "ghost": "office"})
        self.assertEqual(overridden["summary"]["mapped"], 2)
        self.assertEqual(overridden["summary"]["explicit_overrides_applied"], 1)
        self.assertEqual(overridden["summary"]["ignored_overrides"], 1)
        u1 = next(room for room in overridden["rooms"] if room["guid"] == "u1")
        self.assertEqual((u1["semantic_class"], u1["source"]), ("storage", "explicit"))
        self.assertTrue(any("ghost" in warning for warning in overridden["warnings"]))
        with self.assertRaises(ValueError):
            semantic.classify_model(model, {"u1": "not-a-real-class"})


class WallCutTests(unittest.TestCase):
    def test_sample_wall_segments_are_cut_for_all_four_doors(self):
        result = wallcut.run(load_sample(), tol=0.5)
        self.assertEqual(result["schema_version"], "0.2")
        self.assertEqual(result["summary"]["wall_segments"], 24)
        self.assertEqual(result["summary"]["doors_with_openings"], 4)
        self.assertEqual(result["summary"]["unresolved_doors"], 0)
        self.assertEqual(result["warnings"], [])
        self.assertTrue(all(segment["length_m"] > 0
                            for storey in result["storeys"]
                            for segment in storey["wall_segments"]))
        self.assertTrue(any("OpenCASCADE" in item for item in result["unverified"]))

    def test_shared_wall_is_deduplicated_and_door_interval_is_open(self):
        model = BuildingModel(
            name="two-rooms",
            storeys=[Storey(
                name="L1", elevation=0.0,
                rooms=[
                    Room("A", "A", "L1", [[0, 0], [4, 0], [4, 4], [0, 4]], [2, 2], 16.0),
                    Room("B", "B", "L1", [[4, 0], [8, 0], [8, 4], [4, 4]], [6, 2], 16.0),
                ],
                doors=[Door("D", "D", "L1", [4, 2], ["A", "B"], 1.0)],
            )],
        )
        result = wallcut.run(model, tol=0.5)
        self.assertEqual(result["summary"]["wall_segments"], 8)
        self.assertEqual(result["summary"]["doors_with_openings"], 1)
        shared = [segment for segment in result["storeys"][0]["wall_segments"]
                  if abs(segment["a"][0] - 4.0) < 1e-9 and abs(segment["b"][0] - 4.0) < 1e-9]
        self.assertEqual(len(shared), 2)
        for segment in shared:
            y_min = min(segment["a"][1], segment["b"][1])
            y_max = max(segment["a"][1], segment["b"][1])
            self.assertFalse(y_min < 2.0 < y_max)

    def test_wallcut_cli_outputs_unverified_scope(self):
        with tempfile.TemporaryDirectory() as temp:
            output = os.path.join(temp, "walls.json")
            result = run_cli("wall-cut", "--model", str(FIX), "--out", output)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            payload = json.loads(Path(output).read_text(encoding="utf-8"))
            self.assertEqual(payload["method"], "2d_room_boundary_segments_with_door_intervals")
            self.assertEqual(payload["summary"]["wall_segments"], 24)
            self.assertEqual(len(payload["unverified"]), 3)


@unittest.skipUnless(importlib.util.find_spec("cv2") is not None
                     and importlib.util.find_spec("numpy") is not None,
                     "optional OpenCV/NumPy dependency is not installed")
class PlanImageTests(unittest.TestCase):
    def test_clean_plan_image_yields_three_enclosed_rooms(self):
        result = ocrlayout.segment_plan_image(
            str(PLAN_IMAGE), pixels_per_meter=100.0, min_room_area_m2=1.0,
            gap_close_px=3, approximation_ratio=0.02, floor_name="L1",
        )
        self.assertEqual(result["schema_version"], "0.2")
        self.assertEqual(len(result["rooms"]), 3)
        self.assertEqual(result["source"]["width_px"], 600)
        self.assertEqual(result["source"]["height_px"], 400)
        self.assertEqual(result["doors"], [])
        self.assertEqual(result["stairs"], [])
        self.assertTrue(any("OCR" in warning for warning in result["warnings"]))
        for room in result["rooms"]:
            self.assertGreaterEqual(len(room["polygon"]), 4)
            self.assertGreater(room["area"], 3.0)
            self.assertTrue(room_adj.point_in_polygon(
                tuple(room["centroid"]), room["polygon"]))

        model = ocrlayout.plan_to_building_model(result)
        self.assertEqual(len(model.storeys), 1)
        self.assertEqual(len(model.all_rooms()), 3)
        self.assertEqual(len(model.all_doors()), 0)
        report = validate.run(model)
        self.assertFalse(report["ok"])
        self.assertTrue(any("不连通" in error for error in report["errors"]))

    def test_plan_image_cli_writes_plan_and_optional_model(self):
        with tempfile.TemporaryDirectory() as temp:
            plan_out = os.path.join(temp, "plan2d.json")
            model_out = os.path.join(temp, "plan_model.json")
            result = run_cli(
                "ocrlayout", "--image", str(PLAN_IMAGE), "--out", plan_out,
                "--model-out", model_out, "--floor", "L1",
                "--pixels-per-meter", "100",
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            payload = json.loads(Path(plan_out).read_text(encoding="utf-8"))
            self.assertEqual(len(payload["rooms"]), 3)
            model = BuildingModel.load(model_out)
            self.assertEqual(len(model.all_rooms()), 3)


@unittest.skipUnless(importlib.util.find_spec("pxr") is not None,
                     "optional usd-core dependency is not installed")
class CollisionProxyTests(unittest.TestCase):
    def _two_room_model(self) -> BuildingModel:
        return BuildingModel(
            name="two-rooms",
            storeys=[Storey(
                name="L1", elevation=0.0,
                rooms=[
                    Room("A", "A", "L1", [[0, 0], [4, 0], [4, 4], [0, 4]], [2, 2], 16.0),
                    Room("B", "B", "L1", [[4, 0], [8, 0], [8, 4], [4, 4]], [6, 2], 16.0),
                ],
                doors=[Door("D", "D", "L1", [4, 2], ["A", "B"], 1.0)],
            )],
        )

    def test_stage_reopens_counts_colliders_and_leaves_door_gap(self):
        from pxr import Usd, UsdGeom, UsdPhysics

        with tempfile.TemporaryDirectory() as temp:
            output = os.path.join(temp, "two.usda")
            report_path = os.path.join(temp, "report.json")
            report = collision.build_collision_stage(
                self._two_room_model(), output, report_path=report_path, tol=0.5,
            )
            self.assertEqual(report["summary"]["floor_colliders"], 2)
            self.assertEqual(report["summary"]["wall_colliders"], 8)
            self.assertEqual(report["summary"]["doors_with_openings"], 1)
            self.assertTrue(report["verification"]["reopened"])
            self.assertFalse(report["verification"]["physics_runtime_tested"])
            self.assertFalse(report["verification"]["semantic_attributes_written"])
            self.assertTrue(os.path.exists(report_path))

            stage = Usd.Stage.Open(output)
            self.assertEqual(str(UsdGeom.GetStageUpAxis(stage)), "Z")
            self.assertEqual(float(UsdGeom.GetStageMetersPerUnit(stage)), 1.0)
            colliders = [prim for prim in stage.Traverse()
                         if prim.HasAPI(UsdPhysics.CollisionAPI)]
            self.assertEqual(len(colliders), 10)

            cache = UsdGeom.BBoxCache(Usd.TimeCode.Default(), [UsdGeom.Tokens.default_])
            for prim in stage.Traverse():
                if "/Walls/" not in str(prim.GetPath()):
                    continue
                aligned = cache.ComputeWorldBound(prim).ComputeAlignedRange()
                low, high = aligned.GetMin(), aligned.GetMax()
                # Door is 1 m wide, centred at (4, 2); no wall volume may cover
                # that point at 1 m above the floor.
                self.assertFalse(low[0] <= 4.0 <= high[0]
                                 and low[1] <= 2.0 <= high[1]
                                 and low[2] <= 1.0 <= high[2])

    def test_degenerate_polygon_fails_before_writing_stage(self):
        model = BuildingModel(
            name="degenerate", storeys=[Storey(
                name="L1", elevation=0.0,
                rooms=[Room("A", "A", "L1", [[0, 0], [1, 0], [2, 0]], [1, 0], 0.0)],
            )],
        )
        with tempfile.TemporaryDirectory() as temp:
            output = os.path.join(temp, "bad.usda")
            with self.assertRaises(ValueError):
                collision.build_collision_stage(model, output)
            self.assertFalse(os.path.exists(output))


class PhysicsProfileTests(unittest.TestCase):
    def test_partial_profile_preserves_provenance_and_rejects_bad_values(self):
        parameters, sources, warnings = physics.resolve_parameters({"restitution": 0.1})
        self.assertEqual(parameters["restitution"], 0.1)
        self.assertEqual(sources["restitution"], "user_profile")
        self.assertEqual(sources["static_friction"], "default_assumed")
        self.assertEqual(sources["dynamic_friction"], "default_assumed")
        self.assertEqual(warnings, [])
        for profile in (
            {"static_friction": -0.1},
            {"dynamic_friction": float("nan")},
            {"restitution": 1.2},
            {"density": 1000},
        ):
            with self.assertRaises(ValueError):
                physics.resolve_parameters(profile)


@unittest.skipUnless(importlib.util.find_spec("pxr") is not None,
                     "optional usd-core dependency is not installed")
class PhysicsMaterialTests(unittest.TestCase):
    def test_physics_material_binds_to_every_collider_and_reopens(self):
        from pxr import Usd, UsdPhysics, UsdShade

        with tempfile.TemporaryDirectory() as temp:
            collision_usd = os.path.join(temp, "collision.usda")
            physics_usd = os.path.join(temp, "physics.usda")
            report_path = os.path.join(temp, "physics.json")
            collision_report = collision.build_collision_stage(
                load_sample(), collision_usd, tol=0.5,
            )
            report = physics.apply_physics(
                collision_usd, physics_usd, report_path=report_path,
                profile={"static_friction": 0.8, "dynamic_friction": 0.6,
                         "restitution": 0.05},
                profile_name="test-profile.json",
            )
            self.assertEqual(report["summary"]["colliders_total"], 30)
            self.assertEqual(report["summary"]["colliders_bound"], 30)
            self.assertEqual(report["parameters"]["static_friction"], 0.8)
            self.assertTrue(all(source == "user_profile"
                                for source in report["parameter_sources"].values()))
            self.assertFalse(report["verification"]["parameters_are_measured"])
            self.assertFalse(report["verification"]["target_runtime_tested"])
            self.assertTrue(os.path.exists(report_path))
            physics_text = Path(physics_usd).read_text(encoding="utf-8")
            self.assertNotIn(str(Path(collision_usd)), physics_text)
            self.assertNotIn(str(Path(temp)), physics_text)

            input_stage = Usd.Stage.Open(collision_usd)
            self.assertFalse(input_stage.GetPrimAtPath("/PhysicsMaterials/BuildingSurface").IsValid())
            stage = Usd.Stage.Open(physics_usd)
            material_prim = stage.GetPrimAtPath(report["material_path"])
            self.assertTrue(material_prim.IsValid())
            material_api = UsdPhysics.MaterialAPI(material_prim)
            self.assertAlmostEqual(material_api.GetStaticFrictionAttr().Get(), 0.8, places=5)
            self.assertAlmostEqual(material_api.GetDynamicFrictionAttr().Get(), 0.6, places=5)
            self.assertAlmostEqual(material_api.GetRestitutionAttr().Get(), 0.05, places=5)
            bound = 0
            for prim in stage.Traverse():
                if not prim.HasAPI(UsdPhysics.CollisionAPI):
                    continue
                material, _ = UsdShade.MaterialBindingAPI(prim).ComputeBoundMaterial("physics")
                if material and str(material.GetPath()) == report["material_path"]:
                    bound += 1
            self.assertEqual(bound, 30)
            self.assertFalse(report["verification"]["semantic_attributes_written"])

    def test_physics_cli_chain_from_collision_stage(self):
        with tempfile.TemporaryDirectory() as temp:
            collision_usd = os.path.join(temp, "collision.usda")
            physics_usd = os.path.join(temp, "physics.usda")
            collision_report = os.path.join(temp, "collision.json")
            physics_report = os.path.join(temp, "physics.json")
            profile = os.path.join(temp, "surface.json")
            Path(profile).write_text('{"static_friction": 0.75}', encoding="utf-8")
            first = run_cli("collision", "--model", str(FIX), "--out", collision_usd,
                            "--report", collision_report)
            self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
            second = run_cli("physics", "--usd", collision_usd, "--out", physics_usd,
                             "--profile", profile, "--report", physics_report)
            self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
            payload = json.loads(Path(physics_report).read_text(encoding="utf-8"))
            self.assertEqual(payload["summary"]["colliders_bound"], 30)
            self.assertEqual(payload["parameter_sources"]["static_friction"], "user_profile")
            self.assertEqual(payload["parameter_sources"]["dynamic_friction"], "default_assumed")
            self.assertTrue(os.path.exists(physics_usd))


@unittest.skipUnless(importlib.util.find_spec("pxr") is not None,
                     "optional usd-core dependency is not installed")
class UsdVerificationTests(unittest.TestCase):
    def test_collision_stage_needs_strict_material_gate(self):
        with tempfile.TemporaryDirectory() as temp:
            collision_usd = os.path.join(temp, "collision.usda")
            collision.build_collision_stage(load_sample(), collision_usd, tol=0.5)
            relaxed = usd_verify.verify_stage(collision_usd, require_physics_material=False)
            self.assertTrue(relaxed["ok"], relaxed["errors"])
            self.assertEqual(relaxed["stats"]["colliders_total"], 30)
            self.assertEqual(relaxed["stats"]["materials_total"], 0)
            self.assertTrue(any("MaterialAPI" in warning for warning in relaxed["warnings"]))
            strict = usd_verify.verify_stage(collision_usd, require_physics_material=True)
            self.assertFalse(strict["ok"])
            self.assertTrue(any("no bound physics-purpose material" in error for error in strict["errors"]))

    def test_physics_authored_stage_passes_strict_structure_gate(self):
        with tempfile.TemporaryDirectory() as temp:
            collision_usd = os.path.join(temp, "collision.usda")
            physics_usd = os.path.join(temp, "physics.usda")
            collision.build_collision_stage(load_sample(), collision_usd, tol=0.5)
            physics.apply_physics(collision_usd, physics_usd)
            report = usd_verify.verify_stage(physics_usd, require_physics_material=True)
            self.assertTrue(report["ok"], report["errors"])
            self.assertEqual(report["scope"], "usd-structure-v0.2")
            self.assertEqual(report["stats"]["colliders_total"], 30)
            self.assertEqual(report["stats"]["colliders_physics_material_bound"], 30)
            self.assertEqual(report["stats"]["materials_total"], 1)
            self.assertEqual(report["stats"]["colliders_under_floors_path"], 6)
            self.assertEqual(report["stats"]["colliders_under_walls_path"], 24)
            self.assertEqual(report["stage"]["layer_tools"], ["b2s-collision", "b2s-physics"])
            self.assertFalse(report["checks"]["runtime_tested"])
            self.assertFalse(report["checks"]["semantic_validation"])
            self.assertTrue(any("Isaac Sim" in item for item in report["unverified"]))

    def test_non_metre_stage_is_rejected(self):
        from pxr import Usd, UsdGeom
        with tempfile.TemporaryDirectory() as temp:
            target = os.path.join(temp, "millimetre.usda")
            stage = Usd.Stage.Open(str(MINIMAL_PHYSICS_USD))
            UsdGeom.SetStageMetersPerUnit(stage, 0.001)
            stage.GetRootLayer().Export(target)
            report = usd_verify.verify_stage(target, require_physics_material=True)
            self.assertFalse(report["ok"])
            self.assertTrue(any("metersPerUnit" in error for error in report["errors"]))

    def test_verify_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as temp:
            passed = run_cli("usd-verify", "--usd", str(MINIMAL_PHYSICS_USD),
                             "--out", os.path.join(temp, "pass.json"),
                             "--require-physics-material")
            self.assertEqual(passed.returncode, 0, passed.stdout + passed.stderr)
            rejected = run_cli("usd-verify", "--usd", str(MINIMAL_USD),
                               "--out", os.path.join(temp, "reject.json"),
                               "--require-physics-material")
            self.assertEqual(rejected.returncode, 2, rejected.stdout + rejected.stderr)


class CommandLineTests(unittest.TestCase):
    def _run(self, *args: str) -> subprocess.CompletedProcess:
        return run_cli(*args)

    def test_validate_cli_passes_and_rejects_with_nonzero_exit(self):
        with tempfile.TemporaryDirectory() as temp:
            good_report = os.path.join(temp, "good.json")
            good = self._run("validate", "--model", str(FIX), "--out", good_report)
            self.assertEqual(good.returncode, 0, good.stdout + good.stderr)
            self.assertTrue(json.loads(Path(good_report).read_text(encoding="utf-8"))["ok"])

            bad_model = os.path.join(temp, "bad.json")
            Path(bad_model).write_text(json.dumps({
                "name": "bad",
                "schema_version": "0.2.0",
                "storeys": [{
                    "name": "L1", "elevation": 0.0,
                    "rooms": [{
                        "guid": "R", "name": "R", "storey": "L1",
                        "polygon": [[0, 0]], "centroid": [],
                    }],
                }],
            }, ensure_ascii=False), encoding="utf-8")
            bad_report = os.path.join(temp, "bad-report.json")
            bad = self._run("validate", "--model", bad_model, "--out", bad_report)
            self.assertEqual(bad.returncode, 2, bad.stdout + bad.stderr)
            self.assertFalse(json.loads(Path(bad_report).read_text(encoding="utf-8"))["ok"])

    def test_room_adj_model_out_connects_to_validator(self):
        with tempfile.TemporaryDirectory() as temp:
            model = load_sample()
            clear_connects(model)
            model_input = os.path.join(temp, "input.json")
            model.save(model_input)
            adjacency = os.path.join(temp, "adj.json")
            enriched = os.path.join(temp, "enriched.json")
            result = self._run(
                "room-adj", "--model", model_input, "--out", adjacency,
                "--model-out", enriched,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(len(json.loads(Path(adjacency).read_text(encoding="utf-8"))["edges"]), 4)
            enriched_model = BuildingModel.load(enriched)
            self.assertTrue(all(len(door.connects) == 2
                                for storey in enriched_model.storeys for door in storey.doors))
            validate.run(enriched_model)
            self.assertTrue(validate.run(enriched_model)["ok"])

    def test_ocr_image_does_not_pretend_to_work(self):
        with tempfile.TemporaryDirectory() as temp:
            out = os.path.join(temp, "plan.json")
            result = self._run("ocrlayout", "--image", "missing.png", "--out", out)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(os.path.exists(out))

    def test_semantic_cli_and_invalid_mapping_exit(self):
        with tempfile.TemporaryDirectory() as temp:
            output = os.path.join(temp, "semantic.json")
            good = run_cli("semantic", "--model", str(FIX), "--out", output)
            self.assertEqual(good.returncode, 0, good.stdout + good.stderr)
            payload = json.loads(Path(output).read_text(encoding="utf-8"))
            self.assertEqual(payload["summary"]["mapped"], 6)

            bad_mapping = os.path.join(temp, "bad-map.json")
            Path(bad_mapping).write_text('{"L1_Hall": "not-a-class"}', encoding="utf-8")
            bad = run_cli("semantic", "--model", str(FIX), "--mapping", bad_mapping,
                          "--out", os.path.join(temp, "bad.json"))
            self.assertEqual(bad.returncode, 2, bad.stdout + bad.stderr)

    @unittest.skipUnless(importlib.util.find_spec("pxr") is not None,
                         "optional usd-core dependency is not installed")
    def test_collision_cli_writes_usd_and_report(self):
        with tempfile.TemporaryDirectory() as temp:
            output = os.path.join(temp, "sample.usda")
            report_path = os.path.join(temp, "collision.json")
            result = run_cli("collision", "--model", str(FIX), "--out", output,
                             "--report", report_path)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            report = json.loads(Path(report_path).read_text(encoding="utf-8"))
            self.assertEqual(report["summary"]["floor_colliders"], 6)
            self.assertEqual(report["summary"]["wall_colliders"], 24)
            self.assertEqual(report["summary"]["doors_with_openings"], 4)
            self.assertEqual(report["verification"]["collision_prims"], 30)
            self.assertTrue(os.path.exists(output))

    def test_all_python_sources_declare_apache_license(self):
        sources = list((ROOT / "building2sim").rglob("*.py"))
        sources += list((ROOT / "packages").rglob("*.py"))
        self.assertGreaterEqual(len(sources), 20)
        for source in sources:
            first_line = source.read_text(encoding="utf-8").splitlines()[0]
            self.assertEqual(first_line, "# SPDX-License-Identifier: Apache-2.0", str(source))

    @unittest.skipUnless(importlib.util.find_spec("ifcopenshell") is not None,
                         "optional ifcopenshell dependency is not installed")
    def test_public_ifc_model_out_reaches_failing_gate_and_gml(self):
        with tempfile.TemporaryDirectory() as temp:
            storey_slice = os.path.join(temp, "ground.json")
            model_out = os.path.join(temp, "building.json")
            extracted = self._run(
                "spaces", "--ifc", str(IFC_FIX), "--storey", "Erdgeschoss",
                "--out", storey_slice, "--model-out", model_out,
            )
            self.assertEqual(extracted.returncode, 0, extracted.stdout + extracted.stderr)
            ground = json.loads(Path(storey_slice).read_text(encoding="utf-8"))
            self.assertEqual(len(ground["rooms"]), 6)
            loaded = BuildingModel.load(model_out)
            self.assertEqual(sum(len(storey.rooms) for storey in loaded.storeys), 7)

            report_path = os.path.join(temp, "report.json")
            gate = self._run("validate", "--model", model_out, "--out", report_path)
            self.assertEqual(gate.returncode, 2, gate.stdout + gate.stderr)
            report = json.loads(Path(report_path).read_text(encoding="utf-8"))
            self.assertFalse(report["ok"])
            self.assertTrue(any("不连通" in error for error in report["errors"]))

            gml_path = os.path.join(temp, "building.nav.gml")
            graph = self._run("navgraph", "--model", model_out, "--out", gml_path)
            self.assertEqual(graph.returncode, 0, graph.stdout + graph.stderr)
            root = ET.parse(gml_path).getroot()
            self.assertEqual(len(root.findall(f".//{GML_NS}Transition")), 5)

            storeys_out = os.path.join(temp, "storeys.json")
            listed = self._run("storeys", "--ifc", str(IFC_FIX), "--out", storeys_out)
            self.assertEqual(listed.returncode, 0, listed.stdout + listed.stderr)
            storeys_payload = json.loads(Path(storeys_out).read_text(encoding="utf-8"))
            self.assertEqual([s["name"] for s in storeys_payload["storeys"]],
                             ["Erdgeschoss", "Dachgeschoss"])
            self.assertEqual(storeys_payload["storeys"][0]["rooms"], 6)

            vertical_out = os.path.join(temp, "vertical.json")
            verticals = self._run("vertical", "--ifc", str(IFC_FIX), "--out", vertical_out)
            self.assertEqual(verticals.returncode, 0, verticals.stdout + verticals.stderr)
            vertical_payload = json.loads(Path(vertical_out).read_text(encoding="utf-8"))
            self.assertEqual(len(vertical_payload), 1)
            self.assertEqual(vertical_payload[0]["type"], "stair")


@unittest.skipUnless(importlib.util.find_spec("ifcopenshell") is not None,
                     "optional ifcopenshell dependency is not installed")
class RealIfcFixtureTests(unittest.TestCase):
    """Interoperability evidence for a public IFC file, not a real-customer benchmark."""

    def test_rebase_shifts_root_placements_and_measures_error(self):
        import ifcopenshell
        from building2sim.tools import rebase

        anchor = [500000.0, 3456789.0, 12.0]
        with tempfile.TemporaryDirectory() as temp:
            # Simulate an exported model whose root placements already use global
            # engineering coordinates; rebasing should bring them back near zero.
            source = ifcopenshell.open(str(IFC_FIX))
            baseline = read_model_for_test()
            roots = [p for p in source.by_type("IfcLocalPlacement")
                     if getattr(p, "PlacementRelTo", None) is None]
            self.assertEqual(len(roots), 4)
            for placement in roots:
                location = placement.RelativePlacement.Location
                coords = list(location.Coordinates)
                coords[0] += anchor[0]
                coords[1] += anchor[1]
                if len(coords) > 2:
                    coords[2] += anchor[2]
                location.Coordinates = tuple(coords)
            global_ifc = os.path.join(temp, "global.ifc")
            rebased_ifc = os.path.join(temp, "local.ifc")
            manifest_path = os.path.join(temp, "custom_transform.json")
            source.write(global_ifc)

            manifest = rebase.rebase_file(
                global_ifc, rebased_ifc, 4547, anchor, anchor_kind="xy",
                transform_out=manifest_path,
            )
            self.assertEqual(manifest["root_placements_shifted"], 4)
            self.assertEqual(manifest["verification"]["status"], "passed")
            self.assertGreater(manifest["verification"]["compared_products"], 0)
            self.assertLessEqual(manifest["verification"]["max_abs_error_m"],
                                 manifest["verification"]["tolerance_m"])
            self.assertEqual(manifest["offset_xyz_m"], anchor)
            self.assertEqual(len(manifest["source_sha256"]), 64)
            self.assertEqual(len(manifest["output_sha256"]), 64)
            self.assertTrue(os.path.exists(manifest_path))

            rebased = read_model_for_test(rebased_ifc)
            for storey in baseline.storeys:
                for room in storey.rooms:
                    moved = next(r for r in rebased.all_rooms() if r.guid == room.guid)
                    self.assertAlmostEqual(moved.centroid[0], room.centroid[0], places=3)
                    self.assertAlmostEqual(moved.centroid[1], room.centroid[1], places=3)

    def test_read_model_refuses_unapplied_anchor(self):
        from building2sim.ifc_reader import read_model
        with self.assertRaises(ValueError):
            read_model(str(IFC_FIX), anchor=[1.0, 2.0, 0.0])

    def test_rebase_cli_writes_verified_manifest(self):
        with tempfile.TemporaryDirectory() as temp:
            output = os.path.join(temp, "local.ifc")
            manifest = os.path.join(temp, "transform.json")
            result = run_cli(
                "rebase", "--ifc", str(IFC_FIX), "--anchor-kind", "xy",
                "--anchor", "1250.5,430.25,2.5", "--out", output,
                "--transform-out", manifest,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertTrue(os.path.exists(output))
            payload = json.loads(Path(manifest).read_text(encoding="utf-8"))
            self.assertEqual(payload["verification"]["status"], "passed")
            self.assertEqual(payload["method"],
                             "translate root IfcLocalPlacement relative locations")

    def test_public_ifc_fixture_exposes_storey_fallback_and_failed_gate(self):
        from building2sim.ifc_reader import read_model

        self.assertTrue(IFC_FIX.exists())
        model = read_model_for_test()
        counts = {
            storey.name: (len(storey.rooms), len(storey.doors), len(storey.walls))
            for storey in model.storey_order()
        }
        self.assertEqual(counts, {
            "Erdgeschoss": (6, 5, 9),
            "Dachgeschoss": (1, 0, 4),
        })
        self.assertEqual(len(model.verticals), 1)
        self.assertEqual(model.verticals[0].type, "stair")
        self.assertTrue(model.verticals[0].guid)
        self.assertIn("Schlafzimmer", [room.name for room in model.all_rooms()])

        adjacency = room_adj.run(model, tol=2.0)
        self.assertEqual(len(adjacency["edges"]), 5)
        self.assertEqual(adjacency["unresolved"], [])
        self.assertTrue(all(edge["evidence"] == "inferred" for edge in adjacency["edges"]))

        report = validate.run(model, tol=2.0)
        self.assertFalse(report["ok"])
        self.assertTrue(any("不连通" in error for error in report["errors"]))

        with tempfile.TemporaryDirectory() as temp:
            info = navgraph.run(model, os.path.join(temp, "fzk.nav.gml"), tol=2.0)
        self.assertEqual(info["cells"], 7)
        self.assertEqual(info["transitions"], 5)
        self.assertEqual(info["interlayer"], 1)
        self.assertEqual(info["unresolved_doors"], 0)

        semantic_report = semantic.classify_model(model)
        self.assertEqual(semantic_report["summary"]["mapped"], 7)
        self.assertEqual(semantic_report["summary"]["unknown"], 0)
        by_name = {room["name"]: room["semantic_class"] for room in semantic_report["rooms"]}
        self.assertEqual(by_name["Schlafzimmer"], "bedroom")
        self.assertEqual(by_name["Küche"], "kitchen")
        self.assertEqual(by_name["Flur"], "corridor")


def read_model_for_test(path: str | None = None) -> BuildingModel:
    from building2sim.ifc_reader import read_model
    return read_model(path or str(IFC_FIX), epsg=4547)


if __name__ == "__main__":
    unittest.main(verbosity=2)
