# SPDX-License-Identifier: Apache-2.0
"""T8 standalone static-surface physics material authoring tool."""
from .physics import PHYSICS_SCHEMA_VERSION, apply_physics, resolve_parameters

__version__ = "0.2.0"

__all__ = ["PHYSICS_SCHEMA_VERSION", "apply_physics", "resolve_parameters"]
