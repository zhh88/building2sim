# SPDX-License-Identifier: Apache-2.0
"""T3 first-slice standalone 2D wall opening segmentation tool."""
from .wallcut import WALLCUT_SCHEMA_VERSION, run

__version__ = "0.2.0"

__all__ = ["WALLCUT_SCHEMA_VERSION", "run"]
