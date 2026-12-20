# SPDX-License-Identifier: Apache-2.0
"""Compatibility imports for the standalone b2s-room-adj distribution."""
from b2s_core.room_adj import (
    ADJACENCY_SCHEMA_VERSION,
    infer_connects,
    main_cli,
    nearest_room_guid,
    point_in_polygon,
    polygon_boundary_distance,
    polygon_is_valid,
    polygon_signed_area,
    resolve_adjacency,
    run,
)

__all__ = [
    "ADJACENCY_SCHEMA_VERSION",
    "infer_connects",
    "main_cli",
    "nearest_room_guid",
    "point_in_polygon",
    "polygon_boundary_distance",
    "polygon_is_valid",
    "polygon_signed_area",
    "resolve_adjacency",
    "run",
]
