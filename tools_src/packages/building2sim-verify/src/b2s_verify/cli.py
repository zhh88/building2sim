# SPDX-License-Identifier: Apache-2.0
"""Console entry point for the independent USD verification distribution."""
from __future__ import annotations

import argparse
import sys

from .verify import main_cli as _main_cli


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="b2s-usd-verify",
        description="T12 slice: USD structure/units/collider/material-binding gate; not an Isaac runtime",
    )
    parser.add_argument("--version", action="version", version="b2s-usd-verify 0.2.0")
    parser.add_argument("--usd", required=True, help="USD stage to verify")
    parser.add_argument("--out", required=True, help="verification report JSON")
    parser.add_argument("--require-physics-material", action="store_true",
                        help="reject colliders without a bound physics-purpose material")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return _main_cli(args)
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"[usd-verify] ERROR {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
