# SPDX-License-Identifier: Apache-2.0
"""Console entry point for the independent physics material distribution."""
from __future__ import annotations

import argparse
import sys

from .physics import apply_physics


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="b2s-physics",
        description="T8: author and verify a physics material on existing USD colliders",
    )
    parser.add_argument("--version", action="version", version="b2s-physics 0.2.0")
    parser.add_argument("--usd", required=True, help="input USD stage with collision prims")
    parser.add_argument("--out", required=True, help="physics-authored USD output")
    parser.add_argument("--report", help="optional physics report JSON")
    parser.add_argument("--profile", help="optional JSON object with friction/restitution values")
    return parser


def main_cli(args) -> int:
    try:
        profile = None
        profile_name = None
        if args.profile:
            import json
            from pathlib import Path
            with open(args.profile, "r", encoding="utf-8") as stream:
                profile = json.load(stream)
            profile_name = Path(args.profile).name
        report = apply_physics(args.usd, args.out, report_path=args.report,
                               profile=profile, profile_name=profile_name)
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"[physics] ERROR {exc}", file=sys.stderr)
        return 2
    print(f"[physics] 物理材质已写入 → {args.out}")
    print(f"  绑定碰撞体 {report['summary']['colliders_bound']}/{report['summary']['colliders_total']}")
    for warning in report["warnings"]:
        print(f"  WARN {warning}")
    return 0


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return main_cli(args)


if __name__ == "__main__":
    raise SystemExit(main())
