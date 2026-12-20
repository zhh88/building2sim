# b2s-physics

Independent T8 distribution. It copies an existing USD stage, authors one
`UsdPhysics.MaterialAPI` material, binds it to every prim carrying
`UsdPhysics.CollisionAPI` for the `physics` purpose, saves, reopens, and checks
the persisted values and bindings.

```bash
b2s-physics --usd collision.usda --out physics.usda --report physics.json
b2s-physics --usd collision.usda --out physics.usda --profile surface.json
```

Defaults are explicitly assumptions (`static_friction=0.6`,
`dynamic_friction=0.5`, `restitution=0.0`). A JSON profile may override any of
those three keys; the report records each key's source. These are simulation
settings, not measurements. No rigid bodies, mass, inertia, semantics, or target
runtime validation are created. Pinned runtime: `usd-core==25.5`.
