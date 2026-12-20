# b2s-room-adj

Independent T5 distribution. It depends only on `building2sim-core` and installs
the `b2s-room-adj` command.

```bash
b2s-room-adj --model building.json --out adjacency.json --model-out enriched.json
```

Doors without two rooms inside the boundary tolerance remain unresolved rather
than being connected to the nearest centroids. Exit 0 means the command wrote a
result; inspect `unresolved` and feed `--model-out` to `b2s-validate`.
