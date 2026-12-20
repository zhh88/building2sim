# SPDX-License-Identifier: Apache-2.0
"""Compatibility imports for the optional building2sim-collision distribution."""
from b2s_collision import COLLISION_SCHEMA_VERSION, build_collision_stage, triangulate_polygon
from b2s_collision.cli import main, main_cli

__all__ = [
    "COLLISION_SCHEMA_VERSION",
    "build_collision_stage",
    "triangulate_polygon",
    "main",
    "main_cli",
]
