# Third-party fixtures and dependencies

The project's own code is Apache-2.0. Third-party data and optional dependencies
keep their own terms.

## Bundled fixtures

| Path | Source | Terms / credit |
|---|---|---|
| `tools_src/fixtures/ifc/AC20-FZK-Haus.ifc` | Institute for Applied Computer Science / Institute for Automation and Applied Informatics (IAI), Karlsruhe Institute of Technology (KIT), via [KIT IFC Examples](https://www.ifcwiki.org/index.php?title=KIT_IFC_Examples) | The KIT examples page states they are for unrestricted use and requests source credit for publications. Retrieved 2026-12-20. SHA-256 `70cc8ff245fc0894201d96496c031005a5cbd7a96b22d8a1b87c5a883fb77994`. |

The fixture is a public IFC interoperability sample. It is not a customer
building, is not covered by the project's Apache-2.0 license, and is not
evidence of production accuracy on real buildings.

## Optional dependencies

Packages such as `ifcopenshell`, `pyproj`, `opencv-python`, and `pytesseract`
are installed separately by the user and are not vendored here. Review their
licenses before redistributing a combined binary or commercial product.
