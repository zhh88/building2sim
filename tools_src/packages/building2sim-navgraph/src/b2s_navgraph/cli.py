# SPDX-License-Identifier: Apache-2.0
"""Console entry point for the independent navgraph distribution."""
from __future__ import annotations

import argparse

from .navgraph import main_cli


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="b2s-navgraph",
        description="T6: write experimental layered GML; not yet XSD-certified",
    )
    parser.add_argument("--version", action="version", version="b2s-navgraph 0.2.0")
    parser.add_argument("--model", required=True, help="BuildingModel JSON")
    parser.add_argument("--out", required=True, help="GML output path")
    parser.add_argument("--tol", type=float, default=2.0,
                        help="adjacency inference tolerance in metres (default: 2.0)")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return main_cli(args)


if __name__ == "__main__":
    raise SystemExit(main())
