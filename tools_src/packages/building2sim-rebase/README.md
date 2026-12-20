# b2s-rebase

Independent T0 distribution. It translates only root `IfcLocalPlacement`
relative coordinates (never every nested placement), converts a metre offset to
the IFC project length unit, reopens the written file, and compares world
origins of placement-bearing products against the requested shift.

```bash
b2s-rebase --ifc building.ifc --anchor-kind xy --anchor 500000,3456789,0 \
  --out building_local.ifc --transform-out transform.json
```

The transform manifest records source/output hashes, root count, the IFC unit
scale, measured `max_abs_error_m`, and verification status. Failure is nonzero.
`IfcMapConversion` is not rewritten; geographic map conversion remains a known
boundary and the manifest records whether one was present.
