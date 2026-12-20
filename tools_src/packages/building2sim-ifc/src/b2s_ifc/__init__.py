# SPDX-License-Identifier: Apache-2.0
"""Shared IFC reader adapter for building2sim IFC-side tool distributions."""
from .ifc_reader import read_model

__version__ = "0.2.0"

__all__ = ["read_model"]
