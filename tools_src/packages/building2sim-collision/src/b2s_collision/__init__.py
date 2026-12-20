# SPDX-License-Identifier: Apache-2.0
"""T10 standalone approximate USD collision proxy tool."""
from .collision import COLLISION_SCHEMA_VERSION, build_collision_stage, triangulate_polygon

__version__ = "0.2.0"

__all__ = ["COLLISION_SCHEMA_VERSION", "build_collision_stage", "triangulate_polygon"]
