# building2sim-core

Shared, dependency-free contract for building2sim tool packages:

- `BuildingModel` schema version `0.2.0` (reads legacy 0.1.0 inputs);
- JSON Schema packaged with the module;
- polygon / door-boundary geometry and adjacency resolution shared by T5, T6,
  and T7.

The package has no CLI. Install a tool distribution such as
`building2sim-room-adj`, `building2sim-navgraph`, or `building2sim-validate`
instead. The shared code is Apache-2.0; a model does not assert semantic,
collision, physical, or simulator-runtime validity.
