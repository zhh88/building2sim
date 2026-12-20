# b2s-storeys

Independent T1 distribution. Lists IFC storeys with elevations and element
counts.

```bash
b2s-storeys --ifc building.ifc --out storeys.json
```

This is currently a prototype summary tool. It requires the shared
`building2sim-ifc` adapter, and it does not yet certify floor accuracy or IFC
conversion completeness.
