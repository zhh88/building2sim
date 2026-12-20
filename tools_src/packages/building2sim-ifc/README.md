# building2sim-ifc

Optional shared IFC adapter used by T0/T1/T2/T4. It depends on
`ifcopenshell>=0.9,<0.10`, so the pure-Python core tools never import or install
it transitively.

The reader is still an interoperability prototype: room footprints are
bounding-box approximations, and 3D geometry, exact boundaries, semantic
classification, and physical properties are not complete. The public fixture
documented in the source repository is an interoperability sample, not a
production benchmark.
