# SPDX-License-Identifier: Apache-2.0
"""Compatibility imports; the shared contract now lives in building2sim-core."""
from b2s_core.model import (
    LEGACY_SCHEMA_VERSIONS,
    SCHEMA_VERSION,
    BuildingModel,
    Door,
    Room,
    Storey,
    VerticalConnection,
    Wall,
)

__all__ = [
    "LEGACY_SCHEMA_VERSIONS",
    "SCHEMA_VERSION",
    "BuildingModel",
    "Door",
    "Room",
    "Storey",
    "VerticalConnection",
    "Wall",
]
