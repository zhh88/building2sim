# Public IFC interoperability fixture

`AC20-FZK-Haus.ifc` is the "FZK Haus" example published by the Institute for
Applied Computer Science / Institute for Automation and Applied Informatics
(IAI) at Karlsruhe Institute of Technology (KIT).

- Source page: <https://www.ifcwiki.org/index.php?title=KIT_IFC_Examples>
- File URL: <https://www.ifcwiki.org/images/e/e3/AC20-FZK-Haus.ifc>
- Retrieved: 2026-12-20
- SHA-256: `70cc8ff245fc0894201d96496c031005a5cbd7a96b22d8a1b87c5a883fb77994`
- Terms: the source page states the examples are for unrestricted use and asks
  users to credit IAI/KIT in publications. The file is not authored by this
  project and is not licensed under Apache-2.0.

The page describes the model as a "Simple Phantasy Building". It is useful for
exercising public IFC import and for catching assumptions in our reader, but it
is **not** a real-customer building or part of a production accuracy benchmark.

Current regression evidence with `ifcopenshell 0.9.0.post1`:

- 2 storeys, 7 rooms (6 ground / 1 upper), 5 doors, 13 walls, 1 stair;
- the source attaches its spaces to the building rather than the storeys, so the
  reader's positive-elevation fallback is required to avoid dropping every room;
- five door edges are inferred with `tol=2.0`; one vertical connection is found;
- the topology validator **rejects** the result because the room graph has two
  connected components. This is an expected, intentionally failing gate until
  the missing topology evidence is handled rather than guessed.
