# SPDX-License-Identifier: Apache-2.0
"""Standalone room adjacency tool; shared geometry comes from b2s_core."""
from b2s_core.room_adj import (
    ADJACENCY_SCHEMA_VERSION,
    infer_connects,
    resolve_adjacency,
    run,
)

__version__ = "0.2.0"

__all__ = [
    "ADJACENCY_SCHEMA_VERSION",
    "infer_connects",
    "resolve_adjacency",
    "run",
]
