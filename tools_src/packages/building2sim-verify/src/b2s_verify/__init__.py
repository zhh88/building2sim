# SPDX-License-Identifier: Apache-2.0
"""T12 standalone USD structural verification gate."""
from .verify import VERIFY_SCHEMA_VERSION, verify_stage

__version__ = "0.2.0"

__all__ = ["VERIFY_SCHEMA_VERSION", "verify_stage"]
