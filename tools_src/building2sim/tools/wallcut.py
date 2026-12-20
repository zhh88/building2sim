# SPDX-License-Identifier: Apache-2.0
"""Compatibility imports for the standalone building2sim-wallcut distribution."""
from b2s_wallcut import WALLCUT_SCHEMA_VERSION, run
from b2s_wallcut.cli import main, main_cli

__all__ = ["WALLCUT_SCHEMA_VERSION", "run", "main", "main_cli"]
