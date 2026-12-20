# SPDX-License-Identifier: Apache-2.0
"""Compatibility wrapper for the optional building2sim-ifc distribution."""
try:
    from b2s_ifc import ifc_reader as _impl
    from b2s_ifc.ifc_reader import read_model
except ImportError as exc:  # pragma: no cover - exercised only without IFC extra
    raise ImportError(
        "IFC support is not installed. Install the optional extra "
        "`building2sim[ifc]` or the standalone IFC tool distribution."
    ) from exc

_HAS_IFC = _impl._HAS_IFC
_require_ifc = _impl._require_ifc

__all__ = ["read_model", "_HAS_IFC", "_require_ifc"]
