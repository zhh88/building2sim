# SPDX-License-Identifier: Apache-2.0
"""Compatibility imports for the optional building2sim-verify distribution."""
from b2s_verify import VERIFY_SCHEMA_VERSION, verify_stage
from b2s_verify.cli import main
from b2s_verify.verify import main_cli

__all__ = ["VERIFY_SCHEMA_VERSION", "verify_stage", "main", "main_cli"]
