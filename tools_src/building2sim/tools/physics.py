# SPDX-License-Identifier: Apache-2.0
"""Compatibility imports for the optional building2sim-physics distribution."""
from b2s_physics import PHYSICS_SCHEMA_VERSION, apply_physics, resolve_parameters
from b2s_physics.cli import main, main_cli

__all__ = [
    "PHYSICS_SCHEMA_VERSION",
    "apply_physics",
    "resolve_parameters",
    "main",
    "main_cli",
]
