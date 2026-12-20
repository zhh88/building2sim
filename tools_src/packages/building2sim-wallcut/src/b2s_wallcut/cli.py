# SPDX-License-Identifier: Apache-2.0
"""Console entry point for the independent wall-cut distribution."""
from __future__ import annotations

import argparse
import json

from b2s_core.model import BuildingModel

from .wallcut import run


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="b2s-wall-cut",
        description="T3 slice: cut door gaps in 2D room-boundary wall segments (not a 3D CAD boolean)",
    )
    parser.add_argument("--version", action="version", version="b2s-wall-cut 0.2.0")
    parser.add_argument("--model", required=True, help="BuildingModel JSON")
    parser.add_argument("--out", required=True, help="wall-cut result JSON")
    parser.add_argument("--tol", type=float, default=0.5,
                        help="door-to-boundary tolerance in metres (default: 0.5)")
    return parser


def main_cli(args) -> int:
    model = BuildingModel.load(args.model)
    result = run(model, tol=args.tol)
    with open(args.out, "w", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
    summary = result["summary"]
    print(f"[wall-cut] 二维墙段 {summary['wall_segments']} | "
          f"有门洞的门 {summary['doors_with_openings']} | 未决 {summary['unresolved_doors']} → {args.out}")
    for warning in result["warnings"]:
        print(f"  WARN {warning}")
    return 0


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return main_cli(args)


if __name__ == "__main__":
    raise SystemExit(main())
