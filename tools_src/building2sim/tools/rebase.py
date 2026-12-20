# SPDX-License-Identifier: Apache-2.0
"""Compatibility imports for the standalone building2sim-rebase distribution."""
from b2s_rebase.rebase import (
    T0_SCHEMA_VERSION,
    compute_offset,
    default_transform_path,
    main_cli,
    rebase_file,
    rebase_placements,
)

__all__ = [
    "T0_SCHEMA_VERSION",
    "compute_offset",
    "default_transform_path",
    "main_cli",
    "rebase_file",
    "rebase_placements",
]
