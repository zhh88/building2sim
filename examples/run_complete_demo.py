#!/usr/bin/env python
# SPDX-License-Identifier: Apache-2.0
"""Run every implemented building2sim tool on repository fixtures.

This is the reproducible tutorial example. It writes real CLI outputs plus a
machine-readable run manifest. The public IFC fixture has a known disconnected
topology, so its validation step is expected to reject with exit code 2; that
is recorded as a successful negative-gate demonstration, not as a pass.

Run from the repository root:
    python examples/run_complete_demo.py
"""
from __future__ import annotations

import datetime as dt
import hashlib
import importlib.metadata
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools_src"
OUT = ROOT / "examples" / "demo_output"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def rel(path: Path) -> str:
    return os.path.relpath(path, TOOLS).replace("\\", "/")


def package_versions() -> dict[str, str | None]:
    result: dict[str, str | None] = {}
    for name in ("ifcopenshell", "pyproj", "usd-core", "opencv-python-headless", "numpy", "Pillow"):
        try:
            result[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            result[name] = None
    return result


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    steps = []
    logs = []

    def run_step(step_id: str, title: str, args: list[str], outputs: list[str],
                 expected_rc: int = 0) -> None:
        start = time.perf_counter()
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        command = [sys.executable, "-m", "building2sim.cli", *args]
        proc = subprocess.run(
            command, cwd=str(TOOLS), env=env,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8", errors="replace", timeout=180,
        )
        duration_ms = round((time.perf_counter() - start) * 1000, 1)
        files = []
        for name in outputs:
            path = OUT / name
            files.append({
                "path": f"demo_output/{name}",
                "exists": path.exists(),
                "bytes": path.stat().st_size if path.exists() else 0,
                "sha256": sha256(path) if path.exists() else None,
            })
        ok = proc.returncode == expected_rc and all(item["exists"] for item in files)
        steps.append({
            "id": step_id,
            "title": title,
            "command": ["python", "-m", "building2sim.cli", *args],
            "workingDirectory": "tools_src",
            "expectedReturnCode": expected_rc,
            "actualReturnCode": proc.returncode,
            "ok": ok,
            "durationMs": duration_ms,
            "outputs": files,
        })
        display_command = ["python", "-m", "building2sim.cli", *args]
        logs.append(f"## {step_id} — {title}\n$ {' '.join(display_command)}\nexit={proc.returncode}\n{proc.stdout}{proc.stderr}\n")
        print(f"[{ 'PASS' if ok else 'FAIL' }] {step_id} {title} (exit {proc.returncode})")
        if not ok:
            print(proc.stdout)
            print(proc.stderr)
            raise SystemExit(1)

    ifc = "fixtures/ifc/AC20-FZK-Haus.ifc"
    sample = "fixtures/sample_building.json"
    plan = "fixtures/plan_sample.png"

    def out(name: str) -> str:
        return rel(OUT / name)

    run_step("01", "T1 楼层清单（公开 IFC 样例）", [
        "storeys", "--ifc", ifc, "--out", out("01_storeys.json"),
    ], ["01_storeys.json"])
    run_step("02", "T2 提取并写出 IFC BuildingModel", [
        "spaces", "--ifc", ifc, "--storey", "Erdgeschoss",
        "--out", out("02_level1_spaces.json"), "--model-out", out("02_ifc_building.json"),
    ], ["02_level1_spaces.json", "02_ifc_building.json"])
    run_step("03", "T4 竖向交通线索", [
        "vertical", "--ifc", ifc, "--out", out("03_vertical.json"),
    ], ["03_vertical.json"])
    run_step("04", "T0 根放置归位、单位换算与实测校验", [
        "rebase", "--ifc", ifc, "--anchor-kind", "xy", "--anchor", "1250.5,430.25,2.5",
        "--out", out("04_local.ifc"), "--transform-out", out("04_rebase_transform.json"),
    ], ["04_local.ifc", "04_rebase_transform.json"])
    run_step("05", "T7 质量门正确拒绝不连通的公开 IFC 拓扑", [
        "validate", "--model", out("02_ifc_building.json"),
        "--out", out("05_ifc_gate_report.json"),
    ], ["05_ifc_gate_report.json"], expected_rc=2)
    run_step("06", "T9 对 IFC 房间名做语义分类（7/7，仅规则来源）", [
        "semantic", "--model", out("02_ifc_building.json"),
        "--out", out("06_ifc_semantic.json"),
    ], ["06_ifc_semantic.json"])

    run_step("10", "T5 邻接推断并写出补齐 connects 的模型", [
        "room-adj", "--model", sample, "--out", out("10_adjacency.json"),
        "--model-out", out("10_enriched.json"),
    ], ["10_adjacency.json", "10_enriched.json"])
    run_step("11", "T7 拓扑质量门通过", [
        "validate", "--model", out("10_enriched.json"), "--out", out("11_validation.json"),
    ], ["11_validation.json"])
    run_step("12", "T6 生成实验性 IndoorGML-style GML", [
        "navgraph", "--model", out("10_enriched.json"), "--out", out("12_sample.nav.gml"),
    ], ["12_sample.nav.gml"])
    run_step("13", "T9 房间语义分类（6/6）", [
        "semantic", "--model", out("10_enriched.json"), "--out", out("13_semantic.json"),
    ], ["13_semantic.json"])
    run_step("14", "T3 二维墙段与门洞切分", [
        "wall-cut", "--model", out("10_enriched.json"), "--out", out("14_wallcut.json"),
    ], ["14_wallcut.json"])
    run_step("15", "T10 生成近似静态 USD 碰撞代理", [
        "collision", "--model", out("10_enriched.json"), "--out", out("15_collision.usda"),
        "--report", out("15_collision_report.json"),
    ], ["15_collision.usda", "15_collision_report.json"])
    run_step("16", "T8 写入并绑定物理材质参数", [
        "physics", "--usd", out("15_collision.usda"), "--out", out("16_physics.usda"),
        "--report", out("16_physics_report.json"),
    ], ["16_physics.usda", "16_physics_report.json"])
    run_step("17", "T12 USD 结构验收门（严格物理材质绑定）", [
        "usd-verify", "--usd", out("16_physics.usda"), "--out", out("17_usd_verify.json"),
        "--require-physics-material",
    ], ["17_usd_verify.json"])
    run_step("20", "T11 平面图封闭房间区域矢量化", [
        "ocrlayout", "--image", plan, "--pixels-per-meter", "100",
        "--out", out("20_plan2d.json"), "--model-out", out("20_plan_model.json"),
    ], ["20_plan2d.json", "20_plan_model.json"])

    manifest = {
        "schema_version": "0.2",
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "packages": package_versions(),
        "fixtures": {
            "ifc": {"path": ifc, "sha256": sha256(TOOLS / ifc)},
            "model": {"path": sample, "sha256": sha256(TOOLS / sample)},
            "plan_image": {"path": plan, "sha256": sha256(TOOLS / plan)},
        },
        "all_ok": all(step["ok"] for step in steps),
        "negative_gates": [step["id"] for step in steps if step["expectedReturnCode"] != 0],
        "steps": steps,
    }
    (OUT / "run_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (OUT / "run_logs.txt").write_text("\n".join(logs).rstrip() + "\n", encoding="utf-8")
    print(f"\n{len(steps)} steps; all_ok={manifest['all_ok']}; outputs → {OUT}")
    return 0 if manifest["all_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
