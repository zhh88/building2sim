# Changelog

## 0.2.0 — 2026-12-20

### Trust and contract fixes

- Unified package metadata with the repository's Apache-2.0 license and added
  SPDX headers, NOTICE, trademark, open-source scope, CLA, and third-party
  notices.
- Added `schema_version = "0.2.0"` to BuildingModel and a JSON Schema for the
  serialized contract; missing legacy versions load and are upgraded on save.
- Replaced tolerance-ignoring room adjacency with boundary-distance evidence;
  unresolved doors remain unresolved instead of being connected to far rooms.
- Navgraph now consumes the same adjacency resolver, counts only emitted
  transitions, and attaches vertical connections to the nearest valid room.
- Validator now rejects degenerate geometry, duplicates, invalid references,
  non-adjacent vertical links, invalid door evidence, and disconnected rooms
  (unless explicitly relaxed). CLI returns exit code 2 on a failed topology
  check and lists unverified scope separately.
- Removed non-ASCII status symbols that crashed on a default Windows CP936
  console; tests run under the default encoding.
- Replaced the single script test with a discoverable unittest suite and added
  failure-path and geometry regressions.
- Marked T11 as experimental JSON-only until image OCR is actually implemented.

### Independent distributions

- Split T5/T6/T7 into `building2sim-core`, `building2sim-room-adj`,
  `building2sim-navgraph`, and `building2sim-validate`.
- Split IFC support into `building2sim-ifc` plus `building2sim-rebase`,
  `building2sim-storeys`, `building2sim-spaces`, and `building2sim-vertical`.
  The pure install remains free of IfcOpenShell; the `ifc` extra pulls the five
  additional distributions.
- Added independent T9 `building2sim-semantic` / `b2s-semantic`: multilingual
  rule-based room labels, explicit GUID overrides, provenance, unknown state,
  vocabulary validation and coverage summary. This is a semantic report, not a
  USD Semantics writer.
- Added independent T3 `building2sim-wallcut` / `b2s-wall-cut`: pure-Python 2D
  room-boundary segmentation with door-width intervals, shared-wall
  deduplication, unresolved-door reporting and explicit unverified scope. T10
  collision now consumes this tool instead of keeping a duplicate cutter.
- Added independent T10 `building2sim-collision` / `b2s-collision`: approximate
  static USD collision proxies with triangulated floor meshes, wall boxes cut
  around doors, `UsdPhysics.CollisionAPI`, reopened-stage count/unit/axis
  verification, and a regression asserting no wall box covers a door point.
- Added independent T8 `building2sim-physics` / `b2s-physics`: writes and binds a
  static-surface `UsdPhysics.MaterialAPI` material (static/dynamic friction and
  restitution), preserves per-parameter provenance, and verifies persisted
  values and collider bindings after reopening.
- Added independent T12 `building2sim-verify` / `b2s-usd-verify`: a structural
  USD gate that checks defaultPrim, Z-up, metres-per-unit, collider presence and
  enabled flags, material API values, and physics-purpose material bindings.
  Strict mode returns exit code 2 for colliders lacking a bound physics
  material. This is not an Isaac Sim/PhysX runtime test.
- Added independent T11 `building2sim-plan-ocr` / `b2s-plan-ocr`: clean raster
  plan image to enclosed non-border room regions through OpenCV thresholding and
  connected components, explicit pixels-per-meter scaling, versioned plan2d
  output and optional single-storey BuildingModel. It performs no text OCR
  (names are automatic region IDs) and detects no doors, windows, stairs, or
  elevators; the report lists those limits and requires manual verification.
- T8, T10, and T12 pin `usd-core==25.5` and live in the optional `usd` extra.
- The compatibility `building2sim` package depends on the pure-Python split
  distributions; its legacy CLI lazily imports optional IFC/USD tool packages.

### IFC and coordinate evidence

- IFC reader explicitly imports `ifcopenshell.geom`, handles spaces attached
  above storey level through a conservative elevation fallback, uses descriptive
  LongName when available, and records stair GUIDs.
- T0 rebase translates only root `IfcLocalPlacement` nodes, converts the metre
  offset to IFC project length units, reopens the written IFC, and compares world
  origins. The transform manifest records measured error and source/output
  hashes instead of a hard-coded 0.004 m claim.
- Added a public KIT IFC interoperability fixture with provenance and hash. The
  fixture is intentionally rejected by the topology gate until the missing
  connected topology is handled without guessing.

### Known limits

- All 13 tool IDs have separate distributions, but several are first slices:
  T3 is 2D interval logic rather than the planned OpenCASCADE 3D boolean; T11
  vectorises closed room regions from clean plan images but performs no text
  OCR and finds no doors/stairs; T12 is only a USD structural gate and has not
  been run in Isaac Sim/PhysX.
- T8 is an uncalibrated static-surface material profile: defaults are
  assumptions, not measurements. It does not create rigid bodies, mass, inertia,
  semantic labels, or engine acceptance evidence.
- T10 is an approximate static collision slice with no ceilings, dynamic bodies,
  semantic attributes, or target-runtime validation. It is checked by reopening
  USD and by local geometry assertions, not in Isaac Sim/PhysX.
- IndoorGML export has not been verified against the OGC XSD schema.
- No authorized real-customer building, independent human ground truth, paid
  pilot, or production accuracy benchmark exists in this repository.
