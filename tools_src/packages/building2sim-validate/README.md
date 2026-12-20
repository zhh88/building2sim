# b2s-validate

Independent T7 distribution. It depends only on `building2sim-core` and installs
the `b2s-validate` command.

```bash
b2s-validate --model building.json --out validation.json
```

Exit 0 means the declared `topology-v0.2` checks passed. Exit 2 means the
topology was rejected and a CI pipeline must stop. Standards conformance,
semantics, collision, physical properties, and simulator acceptance remain in
the report's `unverified` list until implemented.
