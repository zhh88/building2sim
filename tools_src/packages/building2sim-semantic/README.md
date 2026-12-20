# b2s-semantic

Independent T9 distribution. It consumes a `BuildingModel`, classifies rooms from
a versioned multilingual rule set, and preserves the decision source:

- `explicit` — a user mapping for that room GUID won;
- `rule` — a named keyword rule matched;
- `unclassified` — no rule matched and the class remains `unknown`.

```bash
b2s-semantic --model building.json --out semantic.json
b2s-semantic --model building.json --mapping labels.json --out semantic.json
```

`labels.json` is a JSON object such as `{"room-guid": "meeting_room"}`. Unknown
classes, missing room GUIDs, and out-of-vocabulary values are reported; there is
no calibrated numeric confidence. This stage only writes a semantic report. It
does not yet write USD Semantics attributes, assign object classes, or claim
complete SimReady semantic coverage.
