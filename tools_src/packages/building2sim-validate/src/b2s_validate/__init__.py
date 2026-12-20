# SPDX-License-Identifier: Apache-2.0
"""Standalone fail-closed topology validation tool."""
from .validate import VALIDATION_SCHEMA_VERSION, VALIDATION_SCOPE, run

__version__ = "0.2.0"

__all__ = ["VALIDATION_SCHEMA_VERSION", "VALIDATION_SCOPE", "run"]
