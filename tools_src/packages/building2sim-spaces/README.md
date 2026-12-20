# b2s-spaces

Independent T2 distribution. Extracts one storey's rooms, doors, and walls, with
an optional full `BuildingModel` output for the pure-Python topology tools.

```bash
b2s-spaces --ifc building.ifc --storey "Erdgeschoss" \
  --out ground.json --model-out building.json
```

Current limitation: room outlines are geometry bounding-box approximations, not
exact `IfcRelSpaceBoundary` footprints. Do not present them as exact geometry.
