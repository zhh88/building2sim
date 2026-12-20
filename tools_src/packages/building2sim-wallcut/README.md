# b2s-wall-cut

Independent T3 **first slice**. It produces versioned 2D wall segments from room
polygons and removes door-width intervals on connected room boundaries.

```bash
b2s-wall-cut --model building.json --out walls.json --tol 0.5
```

Shared segments are deduplicated by a quantized endpoint key. Unresolved doors
are reported and never guessed. Output includes counts, warnings and explicit
unverified items.

This is pure-Python interval logic on 2D footprints. It is **not** the planned
OpenCASCADE 3D wall boolean: it does not create solids, wall thickness, height,
door frames, or validate 3D clearance.
