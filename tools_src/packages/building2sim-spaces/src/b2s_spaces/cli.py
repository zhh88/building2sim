# SPDX-License-Identifier: Apache-2.0
"""Console entry point for the independent spaces distribution."""
from __future__ import annotations

import argparse

from .spaces import main_cli


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="b2s-spaces",
        description="T2: extract one storey's approximate rooms/doors/walls; optional full BuildingModel",
    )
    parser.add_argument("--version", action="version", version="b2s-spaces 0.2.0")
    parser.add_argument("--ifc", required=True, help="input IFC file")
    parser.add_argument("--epsg", type=int, default=4547)
    parser.add_argument("--storey", required=True, help="storey name")
    parser.add_argument("--out", required=True, help="storey slice JSON")
    parser.add_argument("--model-out", help="optional full BuildingModel JSON for T5/T6/T7")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return main_cli(args)


if __name__ == "__main__":
    raise SystemExit(main())
