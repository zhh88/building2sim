# SPDX-License-Identifier: Apache-2.0
"""Shared contracts and pure-Python geometry for building2sim tool packages."""
from .model import (
    SCHEMA_VERSION,
    BuildingModel,
    Door,
    Room,
    Storey,
    VerticalConnection,
    Wall,
)

__version__ = "0.2.0"

__all__ = [
    "SCHEMA_VERSION",
    "BuildingModel",
    "Door",
    "Room",
    "Storey",
    "VerticalConnection",
    "Wall",
]
