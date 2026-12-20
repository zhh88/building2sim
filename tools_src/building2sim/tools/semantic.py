# SPDX-License-Identifier: Apache-2.0
"""Compatibility imports for the standalone building2sim-semantic distribution."""
from b2s_semantic import (
    RULE_VERSION,
    SEMANTIC_SCHEMA_VERSION,
    UNKNOWN,
    VOCABULARY,
    classify_model,
    classify_name,
)
from b2s_semantic.cli import main, main_cli

__all__ = [
    "RULE_VERSION",
    "SEMANTIC_SCHEMA_VERSION",
    "UNKNOWN",
    "VOCABULARY",
    "classify_model",
    "classify_name",
    "main",
    "main_cli",
]
