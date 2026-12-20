# Release verification — building2sim 0.2.0

Date: 2026-12-20. Environment: Windows, Python 3.12.1, `ifcopenshell 0.9.0.post1`,
`usd-core 25.5` (26.11 failed to initialise on this authoring machine).
This record covers the local working tree; no release tag or push is implied.

## Automated checks

From `tools_src`:

```bash
python -m unittest discover -s tests -v
python scripts/verify_distributions.py
```

Observed results:

- 35 unit / regression / failure-path tests passed.
- Fifteen fresh virtual environments were created by the distribution verifier:
  - `b2s-room-adj`: only `building2sim-core` + `building2sim-room-adj` installed;
    inferred four fixture edges, persisted connects through `--model-out`, and
    left a far-away door unresolved at `tol=0`.
  - `b2s-navgraph`: only core + navgraph installed; emitted four transitions
    after inference and emitted none for the far-away door.
  - `b2s-validate`: only core + validate installed; fixture exited 0, a
    degenerate polygon exited 2 with `ok: false`.
  - `b2s-semantic`: only core + semantic installed; six sample rooms were
    classified with a rule/source report and no unknown class.
  - `b2s-wall-cut`: only core + wallcut installed; produced 24 deduplicated 2D
    wall segments and cut openings for all four sample doors. Shared-wall
    deduplication and a door-interval geometry assertion pass in the suite.
  - `b2s-collision`: only core + collision installed with `usd-core==25.5`;
    reopened a generated USD stage with 30 collision prims, six floor meshes and
    24 wall boxes, and cut openings for all four doors. A separate geometry test
    confirmed no wall box covers the centre of a 1 m door at 1 m height.
  - `b2s-physics`: only physics installed with `usd-core==25.5`; authored a
    physics material on a minimal collider fixture, reopened it, and verified
    the material API, bound material and 1/1 collider binding. In the full test
    suite the collision→physics chain binds all 30 colliders and preserves
    per-parameter provenance; no parameter is labelled measured.
  - `b2s-usd-verify`: only verify installed with `usd-core==25.5`; a physics
    fixture passed strict material checks (exit 0) and a collider fixture
    without physics material was rejected (exit 2). In the full suite this
    included unit/axis checks, metadata tool markers, and a negative
    millimetre-stage test.
  - `b2s-plan-ocr`: only core + plan-ocr installed with OpenCV headless; a
    synthetic 600×400 clean plan image was vectorised into three enclosed room
    regions at 100 px/m, with polygon/centroid checks, explicit empty
    doors/stairs, a single-storey BuildingModel and a non-passing topology
    report until doors are supplied.
  - `b2s-rebase`: core + `building2sim-ifc` + rebase installed with the IFC
    runtime; rebased a public IFC file and wrote a manifest whose world-origin
    verification status was `passed`.
  - `b2s-storeys`: core + IFC adapter + storeys installed; listed the two public
    fixture storeys.
  - `b2s-spaces`: core + IFC adapter + spaces installed; emitted the six-room
    ground-floor slice and the seven-room full BuildingModel.
  - `b2s-vertical`: core + IFC adapter + vertical installed; emitted the stair
    connection clue.
  - compatibility `building2sim` (pure): installed the meta package plus the
    six pure split distributions and exposed the legacy CLI and standalone
    commands.
  - compatibility `building2sim[ifc]` equivalent: all eleven split distributions
    plus the meta package installed; legacy `building2sim storeys` succeeded.
- For the IFC-side standalone checks, the verifier installs only the local
  `building2sim-*` wheels with `--no-deps` and separately installs the declared
  external runtime (`ifcopenshell`, plus `pyproj`). This confirms the pure
  packages do not silently install the IFC stack.

## Public IFC fixture evidence

`fixtures/ifc/AC20-FZK-Haus.ifc` (KIT, hash and terms in its README) yielded:

- 2 storeys, 7 rooms, 5 doors, 13 walls, 1 stair connection.
- 5 door transitions inferred at `tol=2.0`, no unresolved doors.
- T9 semantic rules mapped all 7 public-fixture room LongNames (German) with
  source `rule`: bedroom, bathroom, office, living room, corridor, kitchen and
  gallery. This exercises naming only, not semantic correctness on real sites.
- validator rejected the model with exit code 2 because the room graph has two
  connected components. This is an expected failure, not a certified pass.
- The CLI path `spaces --model-out` → `validate` → `navgraph` was exercised.
- T0 rebase on this fixture with planar anchor `1250.5,430.25,2.5` shifted four
  root placements, compared world origins of 127 placement-bearing products,
  and recorded measured maximum absolute error `2.27e-13 m` (status `passed`).
  This is a placement-origin check, not a claim of production coordinate
  accuracy on all IFC authoring tools. `IfcMapConversion` is not rewritten.

This is a public interoperability fixture, not a real-customer building,
independent ground truth, or a production accuracy benchmark.

## Local wheel artifacts

Wheels are in `tools_src/dist` (ignored by Git until explicitly published):

| Wheel | Bytes | SHA-256 |
|---|---:|---|
| `building2sim_core-0.2.0-py3-none-any.whl` | 13,697 | `44ebfe46753c5088f6af4805484f17ab9cac66ae219a1226b00b333b6dba1c3d` |
| `building2sim_ifc-0.2.0-py3-none-any.whl` | 9,753 | `c8fa270f7e982a8745b39717495ac35b0a691c2c87365aa87e78dce7f2446051` |
| `building2sim_room_adj-0.2.0-py3-none-any.whl` | 7,535 | `52f945ec91f75d9d13008e2fea0be490ee4229874cba3d87f9defecf8d831a4c` |
| `building2sim_navgraph-0.2.0-py3-none-any.whl` | 10,514 | `bc7723b665ee022e4fea94d3acd7ea186c64b6e07a637863c0e88a1cfe45503d` |
| `building2sim_validate-0.2.0-py3-none-any.whl` | 11,901 | `0c16ce1a20772a1052fcc51277f7e6880d84f39d059d5d6cc59841e3257f686f` |
| `building2sim_semantic-0.2.0-py3-none-any.whl` | 10,749 | `fb1bef2d904039936833cd6b7b58d86ece6d8c11df975f1dc2755f140d3e7e80` |
| `building2sim_wallcut-0.2.0-py3-none-any.whl` | 10,395 | `66c98f3049b25e5b1747d89c10f290faf73a3622520717cbde3e9812e9b7aaa0` |
| `building2sim_collision-0.2.0-py3-none-any.whl` | 12,671 | `0e039c36aff37d2802a0e879d3ce351d8f8dfa426d12fd71c1a3d7524a5f2050` |
| `building2sim_physics-0.2.0-py3-none-any.whl` | 11,424 | `bd56e3322e030b767b2af1a965cad3b3c783327e9406d2da86ea57c441ee691b` |
| `building2sim_verify-0.2.0-py3-none-any.whl` | 10,440 | `24c6a8baafadf712ec210546fe609ef035229184967845a7f19968c651e9a6fc` |
| `building2sim_plan_ocr-0.2.0-py3-none-any.whl` | 11,602 | `f54fcd1558b14a62afa45c074308e29e6f50aca9b4c289dbd457702d805f38b9` |
| `building2sim_rebase-0.2.0-py3-none-any.whl` | 11,515 | `a83ac6975051facafac2e7df12b027f7854c25417231d72778776d1ec89c8562` |
| `building2sim_storeys-0.2.0-py3-none-any.whl` | 7,955 | `66f868140af9d2a333da31098f3487b32315a735aa3039ed45c41c83a0ec5abe` |
| `building2sim_spaces-0.2.0-py3-none-any.whl` | 8,282 | `16c93c9521d3b3cbb24fd3f098e62fda36ea83d5ae3a5943d703c6a55bb23709` |
| `building2sim_vertical-0.2.0-py3-none-any.whl` | 7,972 | `0be9d11550555096ac6207ec2f60dd396a987944ec851eb493eea4ebb05f0f27` |
| `building2sim-0.2.0-py3-none-any.whl` | 20,437 | `3ba5207c3469314136b5e50dee333f6f3470e1d39d8c5efb110bd628228d4569` |

Source distributions (`.tar.gz`) were also built for all sixteen projects.

## Not yet evidenced

- All 13 tool IDs have separate distributions, but several are first slices:
  T11 vectorises enclosed room regions from clean plan images using explicit
  pixels-per-meter and performs no text OCR, door/stair detection or
  multi-storey assembly; automatic names are region IDs. T3 is currently a 2D
  interval segmentation slice, not the planned OpenCASCADE 3D boolean. T9 is
  currently a room-label
  report with provenance; object-level classes and USD Semantics writing remain
  unimplemented. T10 is only an approximate static collision slice: it writes
  floor/wall colliders with door gaps and is checked by reopening USD, not by
  Isaac Sim/PhysX or any target runtime. T8 authors an uncalibrated static
  surface material with static/dynamic friction and restitution; it does not
  create rigid bodies, mass/inertia, semantic labels, or validate runtime
  behaviour. T12 is only a structural USD gate (units, colliders, material
  bindings); it is not an Isaac Sim/PhysX load, physics or multi-floor route
  test.
- No authorized real-customer buildings, human ground truth, independent
  holdout set, paid pilot, or target simulator acceptance has been obtained.
- IndoorGML XSD conformance and physical / semantic / collision / USD behavior
  remain unverified.
