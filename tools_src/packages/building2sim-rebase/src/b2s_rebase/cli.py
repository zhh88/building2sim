# SPDX-License-Identifier: Apache-2.0
"""Console entry point for the independent rebase distribution."""
from __future__ import annotations

import argparse

from .rebase import main_cli


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="b2s-rebase",
        description="T0: translate root IFC placements and record measured world-shift verification",
    )
    parser.add_argument("--version", action="version", version="b2s-rebase 0.2.0")
    parser.add_argument("--ifc", required=True, help="input IFC file")
    parser.add_argument("--epsg", type=int, default=4547,
                        help="target projected CRS for a lon/lat anchor (default: 4547)")
    parser.add_argument("--anchor", required=True, help="anchor as lon,lat,z or x,y,z")
    parser.add_argument("--anchor-kind", choices=["auto", "lonlat", "xy"], default="auto",
                        help="how to interpret --anchor; use xy when ranges are ambiguous")
    parser.add_argument("--transform-out", help="transform manifest path")
    parser.add_argument("--out", required=True, help="rebased IFC output")
    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return main_cli(args)


if __name__ == "__main__":
    raise SystemExit(main())
