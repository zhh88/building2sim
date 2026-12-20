# b2s-usd-verify

Independent T12 **first slice**: a structural USD verification gate. It checks:

- valid defaultPrim, Z up axis and metres-per-unit 1.0;
- at least one `UsdPhysics.CollisionAPI` prim, enabled collision flags and
  optional physics-purpose material binding on every collider;
- `UsdPhysics.MaterialAPI` values are present, finite, and within basic bounds;
- layer metadata tool markers when authored by T10/T8.

```bash
b2s-usd-verify --usd physics.usda --out usd_report.json --require-physics-material
```

Exit 0 passes this structural scope; exit 2 rejects it. The report always lists
unverified items. This is **not** an Isaac Sim/PhysX runtime test, does not
validate semantic attributes, geometric fidelity, traversability, mass/inertia,
or real-robot safety.
