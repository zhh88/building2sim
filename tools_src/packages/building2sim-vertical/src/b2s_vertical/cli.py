# SPDX-License-Identifier: Apache-2.0
"""Console entry point for the independent vertical distribution."""
from __future__ import annotations

import argparse

from .vertical import main_cli


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="b2s-vertical",
        description="T4: extract stair/elevator vertical-connection clues from IFC",
    )
    parser.add_argument("--version", action="version", version="b2s-vertical 0.2.0")
    parser.add_argument("--ifc", required=True, help="input IFC file")
    parser.add_argument("--epsg", type=int, default=4547)
    parser.add_argument("--out", required=True, help="vertical connections JSON")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return main_cli(args)


if __name__ == "__main__":
    raise SystemExit(main())
