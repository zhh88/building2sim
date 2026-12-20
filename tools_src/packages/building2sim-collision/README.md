# b2s-collision

Independent T10 distribution. It writes a small OpenUSD stage with approximate
static collision proxies:

- one thin, triangulated floor mesh per room polygon (with `UsdPhysics.CollisionAPI`
  and mesh approximation `none`);
- one axis-oriented wall box for each remaining room-boundary segment, rotated
  to follow the edge, with intervals removed for doors inferred from the shared
  adjacency evidence.

```bash
b2s-collision --model building.json --out building_collision.usda \
  --report collision_report.json
```

Pinned dependency: `usd-core==25.5` (tested; 26.11 failed to initialise on the
authoring Windows machine). The tool reopens the written stage and verifies
collider counts, units and up axis. It does **not** create ceilings, dynamic
bodies, mass, friction, USD Semantics attributes, or validate in Isaac Sim /
PhysX. Geometry is an approximation of 2D room outlines, not a CAD boolean.
