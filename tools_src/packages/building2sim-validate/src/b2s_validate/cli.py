# SPDX-License-Identifier: Apache-2.0
"""Console entry point for the independent validate distribution."""
from __future__ import annotations

import argparse

from .validate import main_cli


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="b2s-validate",
        description="T7: validate layered topology; exit 2 when the topology is rejected",
    )
    parser.add_argument("--version", action="version", version="b2s-validate 0.2.0")
    parser.add_argument("--model", required=True, help="BuildingModel JSON")
    parser.add_argument("--out", required=True, help="validation report JSON")
    parser.add_argument("--tol", type=float, default=2.0,
                        help="door/vertical geometry tolerance in metres (default: 2.0)")
    parser.add_argument("--allow-disconnected", action="store_true",
                        help="do not reject disconnected room graphs")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return main_cli(args)


if __name__ == "__main__":
    raise SystemExit(main())
