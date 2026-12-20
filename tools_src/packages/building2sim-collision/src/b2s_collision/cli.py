# SPDX-License-Identifier: Apache-2.0
"""Console entry point for the independent collision proxy distribution."""
from __future__ import annotations

import argparse
import sys

from b2s_core.model import BuildingModel

from .collision import build_collision_stage


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="b2s-collision",
        description="T10: approximate static USD floor/wall colliders with door gaps",
    )
    parser.add_argument("--version", action="version", version="b2s-collision 0.2.0")
    parser.add_argument("--model", required=True, help="BuildingModel JSON")
    parser.add_argument("--out", required=True, help="USD output (.usda recommended)")
    parser.add_argument("--report", help="optional collision report JSON")
    parser.add_argument("--default-storey-height", type=float, default=3.0)
    parser.add_argument("--wall-thickness", type=float, default=0.1)
    parser.add_argument("--floor-thickness", type=float, default=0.05)
    parser.add_argument("--tol", type=float, default=0.5,
                        help="door-to-boundary tolerance in metres (default: 0.5)")
    return parser


def main_cli(args) -> int:
    try:
        model = BuildingModel.load(args.model)
        build_collision_stage(
            model, args.out, report_path=args.report,
            default_storey_height=args.default_storey_height,
            wall_thickness=args.wall_thickness,
            floor_thickness=args.floor_thickness, tol=args.tol,
        )
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"[collision] ERROR {exc}", file=sys.stderr)
        return 2
    return 0


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return main_cli(args)


if __name__ == "__main__":
    raise SystemExit(main())
