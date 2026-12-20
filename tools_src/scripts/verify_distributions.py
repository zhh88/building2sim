# SPDX-License-Identifier: Apache-2.0
"""Verify that each split tool wheel works without installing the meta package.

Prerequisites:
    python -m build --no-isolation --outdir dist packages/building2sim-core
    python -m build --no-isolation --outdir dist packages/building2sim-ifc
    python -m build --no-isolation --outdir dist packages/building2sim-room-adj
    python -m build --no-isolation --outdir dist packages/building2sim-navgraph
    python -m build --no-isolation --outdir dist packages/building2sim-validate
    python -m build --no-isolation --outdir dist packages/building2sim-semantic
    python -m build --no-isolation --outdir dist packages/building2sim-wallcut
    python -m build --no-isolation --outdir dist packages/building2sim-collision
    python -m build --no-isolation --outdir dist packages/building2sim-physics
    python -m build --no-isolation --outdir dist packages/building2sim-verify
    python -m build --no-isolation --outdir dist packages/building2sim-plan-ocr
    python -m build --no-isolation --outdir dist packages/building2sim-rebase
    python -m build --no-isolation --outdir dist packages/building2sim-storeys
    python -m build --no-isolation --outdir dist packages/building2sim-spaces
    python -m build --no-isolation --outdir dist packages/building2sim-vertical
    python -m build --no-isolation --outdir dist .

Run from tools_src:
    python scripts/verify_distributions.py
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import venv
import xml.etree.ElementTree as ET
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent
DIST = TOOLS / "dist"
FIXTURE = TOOLS / "fixtures" / "sample_building.json"
IFC_FIXTURE = TOOLS / "fixtures" / "ifc" / "AC20-FZK-Haus.ifc"
USD_FIXTURE = TOOLS / "fixtures" / "minimal_collider.usda"
USD_PHYSICS_FIXTURE = TOOLS / "fixtures" / "minimal_physics_collider.usda"
PLAN_FIXTURE = TOOLS / "fixtures" / "plan_sample.png"
GML_NS = "{http://www.opengis.net/indoorgml/1.0/core}"

TOOLS_TO_TEST = {
    "b2s-room-adj": "building2sim-room-adj",
    "b2s-navgraph": "building2sim-navgraph",
    "b2s-validate": "building2sim-validate",
    "b2s-semantic": "building2sim-semantic",
    "b2s-wall-cut": "building2sim-wallcut",
}

IFC_TOOLS_TO_TEST = {
    "b2s-rebase": "building2sim-rebase",
    "b2s-storeys": "building2sim-storeys",
    "b2s-spaces": "building2sim-spaces",
    "b2s-vertical": "building2sim-vertical",
}

USD_TOOLS_TO_TEST = {
    "b2s-collision": "building2sim-collision",
    "b2s-physics": "building2sim-physics",
    "b2s-usd-verify": "building2sim-verify",
}

IMAGE_TOOLS_TO_TEST = {
    "b2s-plan-ocr": "building2sim-plan-ocr",
}


def wheel_for(distribution: str) -> Path:
    matches = sorted(DIST.glob(f"{distribution.replace('-', '_')}-0.2.0-*.whl"))
    if len(matches) != 1:
        raise AssertionError(f"expected one wheel for {distribution}, got {matches}")
    return matches[0]


def executable(venv_dir: Path, name: str) -> Path:
    folder = "Scripts" if os.name == "nt" else "bin"
    suffix = ".exe" if os.name == "nt" else ""
    path = venv_dir / folder / f"{name}{suffix}"
    if not path.exists():
        raise AssertionError(f"missing console script: {path}")
    return path


def clean_env() -> dict[str, str]:
    env = os.environ.copy()
    for key in ("PYTHONPATH", "PYTHONHOME"):
        env.pop(key, None)
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def run(command: list[str], cwd: Path) -> subprocess.CompletedProcess:
    result = subprocess.run(
        command,
        cwd=str(cwd),
        env=clean_env(),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=90,
    )
    return result


def installed_building2sim_distributions(python: Path, cwd: Path) -> set[str]:
    code = (
        "import importlib.metadata as m;"
        "print('|'.join(sorted(d.metadata['Name'] for d in m.distributions() "
        "if (d.metadata['Name'] or '').lower().startswith('building2sim'))))"
    )
    result = run([str(python), "-c", code], cwd)
    if result.returncode != 0:
        raise AssertionError(result.stderr)
    return {name for name in result.stdout.strip().split("|") if name}


def make_venv(root: Path, name: str) -> tuple[Path, Path]:
    venv_dir = root / name
    venv.EnvBuilder(with_pip=True, clear=True).create(venv_dir)
    python = venv_dir / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    return venv_dir, python


def install_local(python: Path, wheel: Path, cwd: Path) -> None:
    result = run(
        [str(python), "-m", "pip", "install", "--quiet", "--disable-pip-version-check",
         "--no-index", "--find-links", str(DIST), str(wheel)],
        cwd,
    )
    if result.returncode != 0:
        raise AssertionError(f"pip install failed for {wheel.name}:\n{result.stdout}\n{result.stderr}")


def install_local_no_deps(python: Path, wheels: list[Path], cwd: Path) -> None:
    result = run(
        [str(python), "-m", "pip", "install", "--quiet", "--disable-pip-version-check",
         "--no-index", "--no-deps", *[str(wheel) for wheel in wheels]],
        cwd,
    )
    if result.returncode != 0:
        raise AssertionError(f"local no-deps install failed:\n{result.stdout}\n{result.stderr}")


def install_ifc_runtime(python: Path, cwd: Path) -> None:
    """Install only external runtime deps; building2sim wheels stay from dist/."""
    result = run(
        [str(python), "-m", "pip", "install", "--quiet", "--disable-pip-version-check",
         "ifcopenshell>=0.9,<0.10", "pyproj>=3.6"],
        cwd,
    )
    if result.returncode != 0:
        raise AssertionError(f"IFC runtime install failed:\n{result.stdout}\n{result.stderr}")


def setup_ifc_tool(root: Path, short_name: str, distribution: str) -> tuple[Path, Path]:
    venv_dir, python = make_venv(root, "ifc-" + short_name)
    install_local_no_deps(
        python,
        [wheel_for("building2sim-core"), wheel_for("building2sim-ifc"), wheel_for(distribution)],
        root,
    )
    install_ifc_runtime(python, root)
    names = installed_building2sim_distributions(python, root)
    expected = {"building2sim-core", "building2sim-ifc", distribution}
    if names != expected:
        raise AssertionError(f"IFC tool install set mismatch for {distribution}: {names}")
    return venv_dir, python


def clear_fixture_connects(target: Path) -> None:
    payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
    for storey in payload["storeys"]:
        for door in storey["doors"]:
            door["connects"] = []
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def write_far_door_model(target: Path) -> None:
    payload = {
        "name": "far-door",
        "schema_version": "0.2.0",
        "crs": {},
        "storeys": [{
            "name": "L1",
            "elevation": 0.0,
            "rooms": [
                {"guid": "A", "name": "A", "storey": "L1",
                 "polygon": [[0, 0], [1, 0], [1, 1], [0, 1]],
                 "centroid": [0.5, 0.5], "area": 1.0},
                {"guid": "B", "name": "B", "storey": "L1",
                 "polygon": [[100, 100], [101, 100], [101, 101], [100, 101]],
                 "centroid": [100.5, 100.5], "area": 1.0},
            ],
            "doors": [{"guid": "D", "name": "D", "storey": "L1",
                       "point": [500, 500], "connects": [], "width": 0.9, "swing": "in"}],
            "walls": [],
        }],
        "verticals": [],
    }
    target.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def verify_room_adj(root: Path) -> None:
    venv_dir, python = make_venv(root, "room-adj")
    install_local(python, wheel_for("building2sim-room-adj"), root)
    assert installed_building2sim_distributions(python, root) == {
        "building2sim-core", "building2sim-room-adj"
    }
    model = root / "room-adj" / "input.json"
    clear_fixture_connects(model)
    output = root / "room-adj" / "adj.json"
    enriched = root / "room-adj" / "enriched.json"
    result = run([
        str(executable(venv_dir, "b2s-room-adj")),
        "--model", str(model), "--out", str(output), "--model-out", str(enriched),
    ], root)
    if result.returncode != 0:
        raise AssertionError(result.stdout + result.stderr)
    payload = json.loads(output.read_text(encoding="utf-8"))
    if len(payload["edges"]) != 4 or payload["unresolved"]:
        raise AssertionError(f"unexpected room-adj result: {payload}")
    enriched_payload = json.loads(enriched.read_text(encoding="utf-8"))
    if any(len(door["connects"]) != 2 for storey in enriched_payload["storeys"]
           for door in storey["doors"]):
        raise AssertionError("model-out did not persist inferred connects")

    far_model = root / "room-adj" / "far.json"
    write_far_door_model(far_model)
    far_out = root / "room-adj" / "far-result.json"
    far = run([
        str(executable(venv_dir, "b2s-room-adj")), "--model", str(far_model),
        "--tol", "0", "--out", str(far_out),
    ], root)
    far_payload = json.loads(far_out.read_text(encoding="utf-8"))
    if far.returncode != 0 or far_payload["edges"] or len(far_payload["unresolved"]) != 1:
        raise AssertionError(f"far-door evidence constraint failed: {far_payload}")
    shutil.rmtree(venv_dir)


def verify_navgraph(root: Path) -> None:
    venv_dir, python = make_venv(root, "navgraph")
    install_local(python, wheel_for("building2sim-navgraph"), root)
    assert installed_building2sim_distributions(python, root) == {
        "building2sim-core", "building2sim-navgraph"
    }
    model = root / "navgraph" / "input.json"
    clear_fixture_connects(model)
    output = root / "navgraph" / "building.gml"
    result = run([
        str(executable(venv_dir, "b2s-navgraph")),
        "--model", str(model), "--out", str(output),
    ], root)
    if result.returncode != 0:
        raise AssertionError(result.stdout + result.stderr)
    xml_root = ET.parse(output).getroot()
    transitions = len(xml_root.findall(f".//{GML_NS}Transition"))
    if transitions != 4:
        raise AssertionError(f"expected 4 inferred transitions, got {transitions}")

    far_model = root / "navgraph" / "far.json"
    write_far_door_model(far_model)
    far_gml = root / "navgraph" / "far.gml"
    far = run([
        str(executable(venv_dir, "b2s-navgraph")), "--model", str(far_model),
        "--tol", "0", "--out", str(far_gml),
    ], root)
    far_root = ET.parse(far_gml).getroot()
    if far.returncode != 0 or far_root.findall(f".//{GML_NS}Transition"):
        raise AssertionError("navgraph emitted a transition without adjacency evidence")
    shutil.rmtree(venv_dir)


def verify_validate(root: Path) -> None:
    venv_dir, python = make_venv(root, "validate")
    install_local(python, wheel_for("building2sim-validate"), root)
    assert installed_building2sim_distributions(python, root) == {
        "building2sim-core", "building2sim-validate"
    }
    exe = str(executable(venv_dir, "b2s-validate"))
    good = root / "validate" / "good.json"
    passed = run([exe, "--model", str(FIXTURE), "--out", str(good)], root)
    if passed.returncode != 0 or not json.loads(good.read_text(encoding="utf-8"))["ok"]:
        raise AssertionError(passed.stdout + passed.stderr)

    payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
    payload["storeys"][0]["rooms"][0]["polygon"] = [[0, 0]]
    bad_model = root / "validate" / "bad-input.json"
    bad_model.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    bad_report = root / "validate" / "bad-report.json"
    rejected = run([exe, "--model", str(bad_model), "--out", str(bad_report)], root)
    if rejected.returncode != 2 or json.loads(bad_report.read_text(encoding="utf-8"))["ok"]:
        raise AssertionError(rejected.stdout + rejected.stderr)
    shutil.rmtree(venv_dir)


def verify_semantic(root: Path) -> None:
    venv_dir, python = make_venv(root, "semantic")
    install_local(python, wheel_for("building2sim-semantic"), root)
    assert installed_building2sim_distributions(python, root) == {
        "building2sim-core", "building2sim-semantic"
    }
    output = root / "semantic" / "semantic.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    result = run([
        str(executable(venv_dir, "b2s-semantic")),
        "--model", str(FIXTURE), "--out", str(output),
    ], root)
    if result.returncode != 0:
        raise AssertionError(result.stdout + result.stderr)
    payload = json.loads(output.read_text(encoding="utf-8"))
    if payload["summary"]["mapped"] != 6 or payload["summary"]["unknown"] != 0:
        raise AssertionError(f"unexpected semantic summary: {payload.get('summary')}")
    shutil.rmtree(venv_dir)


def verify_wallcut(root: Path) -> None:
    venv_dir, python = make_venv(root, "wallcut")
    install_local(python, wheel_for("building2sim-wallcut"), root)
    assert installed_building2sim_distributions(python, root) == {
        "building2sim-core", "building2sim-wallcut"
    }
    work = root / "artifacts" / "wallcut"
    work.mkdir(parents=True, exist_ok=True)
    output = work / "walls.json"
    result = run([
        str(executable(venv_dir, "b2s-wall-cut")),
        "--model", str(FIXTURE), "--out", str(output), "--tol", "0.5",
    ], root)
    if result.returncode != 0:
        raise AssertionError(result.stdout + result.stderr)
    payload = json.loads(output.read_text(encoding="utf-8"))
    if payload["summary"]["wall_segments"] != 24 or payload["summary"]["doors_with_openings"] != 4:
        raise AssertionError(f"unexpected wall-cut summary: {payload.get('summary')}")
    shutil.rmtree(venv_dir)


def verify_collision(root: Path) -> None:
    venv_dir, python = make_venv(root, "collision")
    install_local_no_deps(
        python,
        [wheel_for("building2sim-core"), wheel_for("building2sim-wallcut"),
         wheel_for("building2sim-collision")],
        root,
    )
    installed = run(
        [str(python), "-m", "pip", "install", "--quiet", "--disable-pip-version-check",
         "usd-core==25.5"],
        root,
    )
    if installed.returncode != 0:
        raise AssertionError(f"USD runtime install failed:\n{installed.stdout}\n{installed.stderr}")
    assert installed_building2sim_distributions(python, root) == {
        "building2sim-core", "building2sim-wallcut", "building2sim-collision"
    }
    work = root / "artifacts" / "collision"
    work.mkdir(parents=True, exist_ok=True)
    output = work / "sample.usda"
    report = work / "collision.json"
    result = run([
        str(executable(venv_dir, "b2s-collision")), "--model", str(FIXTURE),
        "--out", str(output), "--report", str(report),
    ], root)
    if result.returncode != 0 or not output.exists():
        raise AssertionError(result.stdout + result.stderr)
    payload = json.loads(report.read_text(encoding="utf-8"))
    summary = payload["summary"]
    if (summary["floor_colliders"], summary["wall_colliders"],
            summary["doors_with_openings"], payload["verification"]["collision_prims"]) != (6, 24, 4, 30):
        raise AssertionError(f"unexpected collision result: {summary}")
    shutil.rmtree(venv_dir)


def verify_physics(root: Path) -> None:
    venv_dir, python = make_venv(root, "physics")
    install_local_no_deps(python, [wheel_for("building2sim-physics")], root)
    installed = run(
        [str(python), "-m", "pip", "install", "--quiet", "--disable-pip-version-check",
         "usd-core==25.5"],
        root,
    )
    if installed.returncode != 0:
        raise AssertionError(f"USD runtime install failed:\n{installed.stdout}\n{installed.stderr}")
    assert installed_building2sim_distributions(python, root) == {"building2sim-physics"}
    work = root / "artifacts" / "physics"
    work.mkdir(parents=True, exist_ok=True)
    output = work / "physics.usda"
    report = work / "physics.json"
    result = run([
        str(executable(venv_dir, "b2s-physics")), "--usd", str(USD_FIXTURE),
        "--out", str(output), "--report", str(report),
    ], root)
    if result.returncode != 0 or not output.exists():
        raise AssertionError(result.stdout + result.stderr)
    payload = json.loads(report.read_text(encoding="utf-8"))
    if payload["summary"] != {"colliders_total": 1, "colliders_bound": 1}:
        raise AssertionError(f"unexpected physics binding result: {payload['summary']}")
    if not payload["verification"]["reopened"] or payload["verification"]["parameters_are_measured"]:
        raise AssertionError("physics verification flags are not conservative")
    shutil.rmtree(venv_dir)


def verify_usd_gate(root: Path) -> None:
    venv_dir, python = make_venv(root, "usd-verify")
    install_local_no_deps(python, [wheel_for("building2sim-verify")], root)
    installed = run(
        [str(python), "-m", "pip", "install", "--quiet", "--disable-pip-version-check",
         "usd-core==25.5"],
        root,
    )
    if installed.returncode != 0:
        raise AssertionError(f"USD runtime install failed:\n{installed.stdout}\n{installed.stderr}")
    assert installed_building2sim_distributions(python, root) == {"building2sim-verify"}
    work = root / "artifacts" / "usd-verify"
    work.mkdir(parents=True, exist_ok=True)
    passed_report = work / "passed.json"
    exe = str(executable(venv_dir, "b2s-usd-verify"))
    passed = run([
        exe, "--usd", str(USD_PHYSICS_FIXTURE), "--out", str(passed_report),
        "--require-physics-material",
    ], root)
    if passed.returncode != 0 or not json.loads(passed_report.read_text(encoding="utf-8"))["ok"]:
        raise AssertionError(passed.stdout + passed.stderr)

    rejected_report = work / "rejected.json"
    rejected = run([
        exe, "--usd", str(USD_FIXTURE), "--out", str(rejected_report),
        "--require-physics-material",
    ], root)
    payload = json.loads(rejected_report.read_text(encoding="utf-8"))
    if rejected.returncode != 2 or payload["ok"]:
        raise AssertionError("USD gate did not reject a collider without physics material")
    shutil.rmtree(venv_dir)


def verify_plan_image(root: Path) -> None:
    venv_dir, python = make_venv(root, "plan-image")
    install_local_no_deps(
        python,
        [wheel_for("building2sim-core"), wheel_for("building2sim-plan-ocr")],
        root,
    )
    installed = run(
        [str(python), "-m", "pip", "install", "--quiet", "--disable-pip-version-check",
         "opencv-python-headless>=4.8,<5"],
        root,
    )
    if installed.returncode != 0:
        raise AssertionError(f"OpenCV install failed:\n{installed.stdout}\n{installed.stderr}")
    assert installed_building2sim_distributions(python, root) == {
        "building2sim-core", "building2sim-plan-ocr"
    }
    work = root / "artifacts" / "plan-image"
    work.mkdir(parents=True, exist_ok=True)
    plan = work / "plan2d.json"
    model = work / "plan_model.json"
    result = run([
        str(executable(venv_dir, "b2s-plan-ocr")), "--image", str(PLAN_FIXTURE),
        "--out", str(plan), "--model-out", str(model), "--pixels-per-meter", "100",
    ], root)
    if result.returncode != 0:
        raise AssertionError(result.stdout + result.stderr)
    payload = json.loads(plan.read_text(encoding="utf-8"))
    model_payload = json.loads(model.read_text(encoding="utf-8"))
    if len(payload["rooms"]) != 3 or len(model_payload["storeys"][0]["rooms"]) != 3:
        raise AssertionError("plan image did not produce the expected three rooms")
    shutil.rmtree(venv_dir)


def verify_ifc_rebase(root: Path) -> None:
    venv_dir, _ = setup_ifc_tool(root, "rebase", "building2sim-rebase")
    work = root / "artifacts" / "rebase"
    work.mkdir(parents=True, exist_ok=True)
    output = work / "local.ifc"
    manifest = work / "transform.json"
    result = run([
        str(executable(venv_dir, "b2s-rebase")), "--ifc", str(IFC_FIXTURE),
        "--anchor-kind", "xy", "--anchor", "1250.5,430.25,2.5",
        "--out", str(output), "--transform-out", str(manifest),
    ], root)
    if result.returncode != 0:
        raise AssertionError(result.stdout + result.stderr)
    payload = json.loads(manifest.read_text(encoding="utf-8"))
    if payload["verification"]["status"] != "passed" or not output.exists():
        raise AssertionError(f"rebase verification did not pass: {payload.get('verification')}")
    shutil.rmtree(venv_dir)


def verify_ifc_storeys(root: Path) -> None:
    venv_dir, _ = setup_ifc_tool(root, "storeys", "building2sim-storeys")
    work = root / "artifacts" / "storeys"
    work.mkdir(parents=True, exist_ok=True)
    output = work / "storeys.json"
    result = run([
        str(executable(venv_dir, "b2s-storeys")), "--ifc", str(IFC_FIXTURE),
        "--out", str(output),
    ], root)
    if result.returncode != 0:
        raise AssertionError(result.stdout + result.stderr)
    payload = json.loads(output.read_text(encoding="utf-8"))
    if [item["name"] for item in payload["storeys"]] != ["Erdgeschoss", "Dachgeschoss"]:
        raise AssertionError(f"unexpected storeys output: {payload}")
    shutil.rmtree(venv_dir)


def verify_ifc_spaces(root: Path) -> None:
    venv_dir, _ = setup_ifc_tool(root, "spaces", "building2sim-spaces")
    work = root / "artifacts" / "spaces"
    work.mkdir(parents=True, exist_ok=True)
    slice_out = work / "ground.json"
    model_out = work / "building.json"
    result = run([
        str(executable(venv_dir, "b2s-spaces")), "--ifc", str(IFC_FIXTURE),
        "--storey", "Erdgeschoss", "--out", str(slice_out), "--model-out", str(model_out),
    ], root)
    if result.returncode != 0:
        raise AssertionError(result.stdout + result.stderr)
    ground = json.loads(slice_out.read_text(encoding="utf-8"))
    model = json.loads(model_out.read_text(encoding="utf-8"))
    if len(ground["rooms"]) != 6 or model["schema_version"] != "0.2.0":
        raise AssertionError("unexpected spaces/model output")
    if sum(len(storey["rooms"]) for storey in model["storeys"]) != 7:
        raise AssertionError("full model did not preserve both storeys")
    shutil.rmtree(venv_dir)


def verify_ifc_vertical(root: Path) -> None:
    venv_dir, _ = setup_ifc_tool(root, "vertical", "building2sim-vertical")
    work = root / "artifacts" / "vertical"
    work.mkdir(parents=True, exist_ok=True)
    output = work / "vertical.json"
    result = run([
        str(executable(venv_dir, "b2s-vertical")), "--ifc", str(IFC_FIXTURE),
        "--out", str(output),
    ], root)
    if result.returncode != 0:
        raise AssertionError(result.stdout + result.stderr)
    payload = json.loads(output.read_text(encoding="utf-8"))
    if len(payload) != 1 or payload[0]["type"] != "stair":
        raise AssertionError(f"unexpected vertical output: {payload}")
    shutil.rmtree(venv_dir)


def verify_meta(root: Path) -> None:
    venv_dir, python = make_venv(root, "meta")
    install_local(python, wheel_for("building2sim"), root)
    names = installed_building2sim_distributions(python, root)
    expected = {
        "building2sim", "building2sim-core", "building2sim-room-adj",
        "building2sim-navgraph", "building2sim-validate", "building2sim-semantic",
        "building2sim-wallcut",
    }
    if names != expected:
        raise AssertionError(f"meta install set mismatch: {names}")
    result = run([str(executable(venv_dir, "building2sim")), "--version"], root)
    if result.returncode != 0 or "0.2.0" not in result.stdout:
        raise AssertionError(result.stdout + result.stderr)
    pure_report = root / "meta-pure-validation.json"
    pure = run([
        str(executable(venv_dir, "building2sim")), "validate",
        "--model", str(FIXTURE), "--out", str(pure_report),
    ], root)
    if pure.returncode != 0 or not json.loads(pure_report.read_text(encoding="utf-8"))["ok"]:
        raise AssertionError(pure.stdout + pure.stderr)
    for name in TOOLS_TO_TEST:
        executable(venv_dir, name)
    shutil.rmtree(venv_dir)


def verify_meta_with_ifc(root: Path) -> None:
    venv_dir, python = make_venv(root, "meta-ifc")
    distributions = [
        "building2sim-core", "building2sim-ifc", "building2sim-room-adj",
        "building2sim-navgraph", "building2sim-validate", "building2sim-semantic",
        "building2sim-wallcut", "building2sim-rebase", "building2sim-storeys",
        "building2sim-spaces", "building2sim-vertical", "building2sim",
    ]
    install_local_no_deps(python, [wheel_for(name) for name in distributions], root)
    install_ifc_runtime(python, root)
    names = installed_building2sim_distributions(python, root)
    if names != set(distributions):
        raise AssertionError(f"meta+ifc install set mismatch: {names}")
    output = root / "meta-ifc-storeys.json"
    result = run([
        str(executable(venv_dir, "building2sim")), "storeys",
        "--ifc", str(IFC_FIXTURE), "--out", str(output),
    ], root)
    if result.returncode != 0 or not output.exists():
        raise AssertionError(result.stdout + result.stderr)
    shutil.rmtree(venv_dir)


def main() -> int:
    if not FIXTURE.exists():
        raise SystemExit(f"missing fixture: {FIXTURE}")
    missing = [dist for dist in [
        "building2sim-core", "building2sim-ifc", *TOOLS_TO_TEST.values(),
        *IFC_TOOLS_TO_TEST.values(), *USD_TOOLS_TO_TEST.values(),
        *IMAGE_TOOLS_TO_TEST.values(), "building2sim",
    ]
               if not list(DIST.glob(f"{dist.replace('-', '_')}-0.2.0-*.whl"))]
    if missing:
        raise SystemExit(f"missing wheels: {missing}; build them first")
    with tempfile.TemporaryDirectory(prefix="b2s-dist-verify-") as temp:
        root = Path(temp)
        verify_room_adj(root)
        print("PASS room-adj: isolated install, only core dependency, inference works")
        verify_navgraph(root)
        print("PASS navgraph: isolated install, only core dependency, inferences emitted")
        verify_validate(root)
        print("PASS validate: isolated install, exit 0 on pass and 2 on rejected topology")
        verify_semantic(root)
        print("PASS semantic: isolated install, six rooms classified with unknown-free sample")
        verify_wallcut(root)
        print("PASS wall-cut: isolated install, 24 2D segments with 4 door openings")
        verify_collision(root)
        print("PASS collision: isolated install, USD reopened with 30 colliders and 4 door gaps")
        verify_physics(root)
        print("PASS physics: isolated install, material persisted and bound to collider")
        verify_usd_gate(root)
        print("PASS usd-verify: isolated install, strict material pass and missing-material reject")
        verify_plan_image(root)
        print("PASS plan-ocr: isolated install, three enclosed rooms vectorised from PNG")
        verify_ifc_rebase(root)
        print("PASS rebase: isolated install with IFC runtime, measured shift verification passes")
        verify_ifc_storeys(root)
        print("PASS storeys: isolated install with IFC runtime, storeys listed")
        verify_ifc_spaces(root)
        print("PASS spaces: isolated install with IFC runtime, slice and full model emitted")
        verify_ifc_vertical(root)
        print("PASS vertical: isolated install with IFC runtime, stair clue emitted")
        verify_meta(root)
        print("PASS meta: pure compatibility CLI resolves its six split dependencies")
        verify_meta_with_ifc(root)
        print("PASS meta+ifc: optional full CLI resolves eleven split distributions plus the meta package")
    return 0


if __name__ == "__main__":
    sys.exit(main())
