# 13-tool release acceptance checklist

Status: v0.2 hardening baseline; all 13 tool IDs have separate distributions.
Several are explicitly first slices with unverified limits; packaging existence
is not a claim that every tool is commercially complete.
Tool names T8–T12 below are working names until a reviewed specification fixes
their contracts.

## Common release bar for every standalone package

Each tool must have its own installable artifact and console entry point while
sharing only a version-pinned core contract.

- [ ] `--help` states input, output, limitations, and the compatible core schema.
- [ ] `--version` identifies its own package version and core schema range.
- [ ] Deterministic output for the same input and options; JSON contains a
  versioned schema field plus input/tool provenance once that contract exists.
- [ ] Exit codes: 0 success, 2 input rejected by a quality rule, other nonzero
  for runtime / unsupported input; documented in help.
- [ ] At least one passing fixture, one invalid input, and one unsupported-input
  test that do not require another tool package to be installed.
- [ ] Heavy optional dependencies are isolated to that package and cannot break
  import of the pure-Python core.
- [ ] Apache-2.0 SPDX header, LICENSE, NOTICE, third-party notices, and a clean
  sdist/wheel build. No customer data or hidden commercial module.
- [ ] No placeholder may claim success. Experimental tools are labelled and
  excluded from paid delivery claims.
- [ ] A public benchmark report states building count, source, version, metric
  definition, and known failures. Synthetic/public fixtures are not called
  real-customer accuracy evidence.

## Per-tool gates

| ID | Working package / command | Required acceptance evidence | Current v0.2 state |
|---|---|---|---|
| T0 | `b2s-rebase` | Round-trip coordinate test with known anchor; nested placement test; measured error; no hard-coded accuracy claim | Root-only translation, IFC unit conversion, reopen/world-origin verification, measured error in transform manifest; separate wheel verified. Map conversion not rewritten; prototype scope. |
| T1 | `b2s-storeys` | Stable floor ordering and elevations for IFC 2x3 / IFC4 fixtures; missing elevation policy documented | Prototype; separate wheel verified with public IFC fixture; counts only |
| T2 | `b2s-spaces` | Exact space footprints/boundaries or clearly labelled approximation; door/wall relations; no bbox presented as exact geometry | Prototype; separate wheel verified; bbox approximation remains |
| T3 | `b2s-wall-cut` | Parametric opening cut with topology preservation, tolerance, deterministic mesh/geometry check | First slice: pure-Python 2D room-boundary segmentation, door-width intervals, shared-segment deduplication, geometry regression and explicit unverified list. Not an OpenCASCADE 3D boolean; no wall solids/thickness/height; separate wheel. T10 now consumes this tool. |
| T4 | `b2s-vertical` | Stair flights, elevators, escalator policy, multi-storey runs, no duplicate or cross-floor false links | Prototype; separate wheel verified; limited inference remains |
| T5 | `b2s-room-adj` | No distant-room guessing; tolerance respected; unresolved state; declared vs inferred evidence separated | Tested; separate wheel/entry point verified in isolated venv |
| T6 | `b2s-navgraph` | Counts match emitted XML; consumes adjacency evidence; endpoint geometry tested; XSD conformance before “standard-compatible” claim | Tested; separate wheel/entry point verified in isolated venv; standards conformance unverified |
| T7 | `b2s-validate` | Failure closed; nonzero exit on rejection; degenerate/disconnected/ID/reference cases; scope and unverified list in report | Tested; separate wheel/entry point verified in isolated venv |
| T8 | `b2s-physics` | Declared units, mass/friction/material provenance, estimated vs measured flags, USD/UsdPhysics check | First slice: authors/binds a `UsdPhysics.MaterialAPI` material with static/dynamic friction and restitution, records per-parameter provenance (`default_assumed` or `user_profile`), reopens USD and checks all collider bindings. No measured calibration, rigid bodies, mass/inertia, semantics, or target-runtime validation; separate `usd` extra. |
| T9 | `b2s-semantic` | Room/object classes and labels with mapping source/confidence; unknown class handling | Rule/explicit classification report with source, version, coverage and `unknown`; separate wheel verified. USD Semantics and object-level labels remain unimplemented. |
| T10 | `b2s-collision` | Clearance-preserving proxy, collision shape validation, documented fidelity tradeoff | First slice: approximate floor meshes and wall boxes with door gaps, `UsdPhysics.CollisionAPI`, reopened USD count/axis/unit check, and a measured door-clearance test. No ceilings, materials, dynamic bodies, semantics, or target-runtime validation; separate `usd` extra. |
| T11 | `b2s-plan-ocr` | Image input, confidence, manual-review state, never auto-certified; only then public CLI | First slice: clean raster image → enclosed non-border room regions via OpenCV threshold/connected components; explicit pixels-per-meter; plan2d JSON and optional single-storey BuildingModel with automatic names, empty doors/stairs. No text OCR, confidence calibration, door/stair detection, or multi-storey assembly; separate `image` extra. |
| T12 | `b2s-usd-verify` | Pinned target version; load test, physics/collision checks, multi-floor route test, reproducible report | First slice: structural USD gate checking defaultPrim, Z-up, metresPerUnit, collider presence/enabled flags, material values and purpose-physics bindings; exit 2 on rejection; separate wheel. Not an Isaac Sim/PhysX runtime test; no route/traversability or semantic validation. |

## Packaging order

1. Extract the core schema and geometry contract, keeping pure-Python tools free
   of simulator and CAD dependencies.
2. **Done for T5/T6/T7:** split them first around `building2sim-core`; per-tool
   wheel builds and isolated-install verification live in
   `scripts/verify_distributions.py`. The legacy CLI installs them as dependencies.
3. **Done for T0–T2/T4:** they now depend on `building2sim-ifc` and are installed
   by the explicit `ifc` extra. Pure-Python installs do not pull IfcOpenShell.
4. **Done for T8/T9/T10/T12 first slices:** they are separate distributions in the
   optional `usd` extra or pure tier, with explicit scope limits in their
   reports. T8/T10/T12 still need target-runtime validation, semantic USD binding,
   and measured calibration before broader claims.
5. **Done for T3 first slice:** pure-Python 2D wall opening segmentation is a
   separate distribution and is consumed by T10. A full 3D CAD boolean remains
   future work beyond the current scope claim.
6. **Done for T11 first slice:** clean raster region vectorisation is a separate
   `image` distribution with explicit non-OCR/non-door limits. Text OCR and
   multi-storey assembly remain future work.
7. Keep the current single `building2sim` CLI as a developer convenience meta
   package while the independent artifacts are introduced.
