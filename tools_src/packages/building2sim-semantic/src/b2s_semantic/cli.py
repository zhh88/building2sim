# SPDX-License-Identifier: Apache-2.0
"""Console entry point for the independent semantic classification distribution."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from b2s_core.model import BuildingModel

from .classify import classify_model


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="b2s-semantic",
        description="T9: rule-based room semantic labels with explicit provenance and unknown state",
    )
    parser.add_argument("--version", action="version", version="b2s-semantic 0.2.0")
    parser.add_argument("--model", required=True, help="BuildingModel JSON")
    parser.add_argument("--out", required=True, help="semantic report JSON")
    parser.add_argument("--mapping", help="optional JSON object mapping room GUID to semantic class")
    return parser


def main_cli(args) -> int:
    try:
        model = BuildingModel.load(args.model)
        overrides = None
        if args.mapping:
            overrides = json.loads(Path(args.mapping).read_text(encoding="utf-8"))
            if not isinstance(overrides, dict):
                raise ValueError("--mapping must contain a JSON object of room GUID to class")
        result = classify_model(model, overrides)
        with open(args.out, "w", encoding="utf-8") as stream:
            json.dump(result, stream, ensure_ascii=False, indent=2)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"[semantic] ERROR {exc}", file=sys.stderr)
        return 2
    summary = result["summary"]
    print(f"[semantic] {summary['mapped']}/{summary['rooms']} 房间已分类 → {args.out}")
    print(f"  未分类 {summary['unknown']} | 显式覆盖 {summary['explicit_overrides_applied']}")
    for warning in result["warnings"]:
        print(f"  WARN {warning}")
    return 0


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return main_cli(args)


if __name__ == "__main__":
    raise SystemExit(main())
