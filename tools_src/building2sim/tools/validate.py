# SPDX-License-Identifier: Apache-2.0
"""Compatibility imports for the standalone b2s-validate distribution."""
from b2s_validate.validate import (
    VALIDATION_SCHEMA_VERSION,
    VALIDATION_SCOPE,
    main_cli,
    run,
)

__all__ = ["VALIDATION_SCHEMA_VERSION", "VALIDATION_SCOPE", "main_cli", "run"]
