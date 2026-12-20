# SPDX-License-Identifier: Apache-2.0
"""T9 standalone room semantic classification tool."""
from .classify import (
    RULE_VERSION,
    SEMANTIC_SCHEMA_VERSION,
    UNKNOWN,
    VOCABULARY,
    classify_model,
    classify_name,
)

__version__ = "0.2.0"

__all__ = [
    "RULE_VERSION",
    "SEMANTIC_SCHEMA_VERSION",
    "UNKNOWN",
    "VOCABULARY",
    "classify_model",
    "classify_name",
]
