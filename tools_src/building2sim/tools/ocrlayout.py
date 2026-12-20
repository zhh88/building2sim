# SPDX-License-Identifier: Apache-2.0
"""Compatibility imports for the optional building2sim-plan-ocr distribution."""
from b2s_plan_ocr import (
    PLAN_SCHEMA_VERSION,
    normalize_layout,
    plan_to_building_model,
    segment_plan_image,
)
from b2s_plan_ocr.cli import main, main_cli

__all__ = [
    "PLAN_SCHEMA_VERSION",
    "normalize_layout",
    "plan_to_building_model",
    "segment_plan_image",
    "main",
    "main_cli",
]
