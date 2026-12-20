# SPDX-License-Identifier: Apache-2.0
"""Console entry point for the independent raster plan import distribution."""
from __future__ import annotations

import argparse
import json
import sys

from .plan_ocr import normalize_layout, plan_to_building_model, segment_plan_image


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="b2s-plan-ocr",
        description="T11 slice: vectorise enclosed room regions from a clean plan image (no text OCR)",
    )
    parser.add_argument("--version", action="version", version="b2s-plan-ocr 0.2.0")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--image", help="clean raster floor-plan image")
    source.add_argument("--json", help="already-vectorised layout JSON")
    parser.add_argument("--out", required=True, help="plan2d JSON output")
    parser.add_argument("--model-out", help="optional single-storey BuildingModel JSON")
    parser.add_argument("--floor", default="L1")
    parser.add_argument("--pixels-per-meter", type=float, default=100.0)
    parser.add_argument("--min-room-area", type=float, default=1.0)
    parser.add_argument("--gap-close-px", type=int, default=3)
    parser.add_argument("--approximation-ratio", type=float, default=0.02)
    return parser


def main_cli(args) -> int:
    try:
        if args.image:
            result = segment_plan_image(
                args.image,
                pixels_per_meter=getattr(args, "pixels_per_meter", 100.0),
                min_room_area_m2=getattr(args, "min_room_area", 1.0),
                gap_close_px=getattr(args, "gap_close_px", 3),
                approximation_ratio=getattr(args, "approximation_ratio", 0.02),
                floor_name=getattr(args, "floor", "L1"),
            )
        else:
            with open(args.json, "r", encoding="utf-8") as stream:
                result = normalize_layout(json.load(stream))
        with open(args.out, "w", encoding="utf-8") as stream:
            json.dump(result, stream, ensure_ascii=False, indent=2)
        if args.model_out:
            plan_to_building_model(result).save(args.model_out)
    except (OSError, ValueError, RuntimeError, json.JSONDecodeError) as exc:
        print(f"[plan-ocr] ERROR {exc}", file=sys.stderr)
        return 2
    print(f"[plan-ocr] 图片/布局 → {args.out} | 房间 {len(result['rooms'])} | "
          f"门 {len(result.get('doors', []))} | 楼梯 {len(result.get('stairs', []))}")
    for warning in result.get("warnings", []):
        print(f"  WARN {warning}")
    return 0


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return main_cli(args)


if __name__ == "__main__":
    raise SystemExit(main())
