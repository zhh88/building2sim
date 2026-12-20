# SPDX-License-Identifier: Apache-2.0
"""Console entry point for the independent room adjacency distribution."""
from __future__ import annotations

import argparse

from b2s_core.room_adj import main_cli


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="b2s-room-adj",
        description="T5: infer same-storey room adjacency from door/room boundary evidence",
    )
    parser.add_argument("--version", action="version", version="b2s-room-adj 0.2.0")
    parser.add_argument("--model", required=True, help="BuildingModel JSON")
    parser.add_argument("--tol", type=float, default=2.0,
                        help="maximum door-to-boundary distance in metres (default: 2.0)")
    parser.add_argument("--out", required=True, help="adjacency JSON output")
    parser.add_argument("--model-out", help="optional enriched BuildingModel JSON")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return main_cli(args)


if __name__ == "__main__":
    raise SystemExit(main())
