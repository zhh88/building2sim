# b2s-navgraph

Independent T6 distribution. It depends only on `building2sim-core` and installs
the `b2s-navgraph` command.

```bash
b2s-navgraph --model building.json --out building.nav.gml
```

The output is an experimental layered GML encoding. It uses the shared
adjacency evidence and reports only transitions actually emitted. It has not
passed the OGC IndoorGML XSD and must not be labelled certified or
standard-compatible.
