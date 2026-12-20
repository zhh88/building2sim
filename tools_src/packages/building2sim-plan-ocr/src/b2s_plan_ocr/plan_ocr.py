# SPDX-License-Identifier: Apache-2.0
"""T11 first slice: conservative raster room-region vectorisation.

No text OCR is performed. The output is a single-storey plan2d structure with
enclosed room regions only; doors, stairs, semantics and multi-storey topology
are deliberately left for manual or later-stage processing.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any, Dict, List

PLAN_SCHEMA_VERSION = "0.2"
TOOL_VERSION = "0.2.0"


def _sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def normalize_layout(layout: Dict[str, Any]) -> Dict[str, Any]:
    """Normalise an already-vectorised 2D JSON layout (no image processing)."""
    if not isinstance(layout, dict):
        raise ValueError("layout JSON must be an object")
    return {
        "schema_version": PLAN_SCHEMA_VERSION,
        "floor": layout.get("floor", "L1"),
        "rooms": layout.get("rooms", []),
        "doors": layout.get("doors", []),
        "stairs": layout.get("stairs", []),
        "warnings": ["输入为已矢量化 JSON，未执行图像 OCR/分割"],
        "unverified": ["未验证原始图像与人工标注的一致性"],
    }


def segment_plan_image(image_path: str, pixels_per_meter: float = 100.0,
                       min_room_area_m2: float = 1.0,
                       gap_close_px: int = 3, approximation_ratio: float = 0.02,
                       floor_name: str = "L1") -> Dict[str, Any]:
    """Detect enclosed room regions from a clean line drawing.

    Dark strokes become walls; connected non-wall components that do not touch
    the image border are candidates. Names are automatic region numbers, not OCR.
    """
    try:
        import cv2
        import numpy as np
    except Exception as exc:
        raise RuntimeError(
            "b2s-plan-ocr image mode requires opencv-python-headless>=4.8,<5"
        ) from exc
    if not math.isfinite(pixels_per_meter) or pixels_per_meter <= 0:
        raise ValueError("pixels_per_meter must be a finite number > 0")
    if not math.isfinite(min_room_area_m2) or min_room_area_m2 < 0:
        raise ValueError("min_room_area must be a finite number >= 0")
    if not isinstance(gap_close_px, int) or gap_close_px < 1:
        raise ValueError("gap_close_px must be an integer >= 1")
    if not math.isfinite(approximation_ratio) or not (0 <= approximation_ratio < 1):
        raise ValueError("approximation_ratio must be within [0, 1)")
    path = Path(image_path)
    if not path.exists():
        raise FileNotFoundError(str(path))
    image = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    if image is None:
        raise ValueError(f"could not read image: {path}")
    height_px, width_px = image.shape[:2]
    _, ink = cv2.threshold(image, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    if gap_close_px > 1:
        kernel = np.ones((gap_close_px, gap_close_px), np.uint8)
        ink = cv2.morphologyEx(ink, cv2.MORPH_CLOSE, kernel)
    free = cv2.bitwise_not(ink)
    count, labels, stats, centroids = cv2.connectedComponentsWithStats(free, connectivity=4)

    candidates: List[Dict[str, Any]] = []
    for label in range(1, count):
        x, y, w, h, pixel_area = stats[label]
        if x <= 0 or y <= 0 or x + w >= width_px or y + h >= height_px:
            continue
        area_m2 = float(pixel_area) / (pixels_per_meter ** 2)
        if area_m2 < min_room_area_m2:
            continue
        mask = (labels == label).astype(np.uint8) * 255
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            continue
        contour = max(contours, key=cv2.contourArea)
        if approximation_ratio > 0 and cv2.arcLength(contour, True) > 0:
            approximated = cv2.approxPolyDP(
                contour, approximation_ratio * cv2.arcLength(contour, True), True
            ).reshape(-1, 2)
        else:
            approximated = contour.reshape(-1, 2)
        if len(approximated) < 3:
            continue
        polygon = [
            [round(float(px) / pixels_per_meter, 6),
             round((height_px - float(py)) / pixels_per_meter, 6)]
            for px, py in approximated
        ]
        centroid = [
            round(float(centroids[label][0]) / pixels_per_meter, 6),
            round((height_px - float(centroids[label][1])) / pixels_per_meter, 6),
        ]
        candidates.append({
            "polygon": polygon,
            "centroid": centroid,
            "area": round(float(cv2.contourArea(contour)) / (pixels_per_meter ** 2), 6),
        })

    candidates.sort(key=lambda room: (-room["centroid"][1], room["centroid"][0]))
    rooms: List[Dict[str, Any]] = []
    for index, candidate in enumerate(candidates, start=1):
        rooms.append({
            "guid": f"R{index:03d}",
            "name": f"Room {index:03d}",
            "storey": floor_name,
            "polygon": candidate["polygon"],
            "centroid": candidate["centroid"],
            "area": candidate["area"],
        })

    warnings: List[str] = []
    if not rooms:
        warnings.append("未检测到不接触图像边界的封闭房间区域")
    warnings.extend([
        "未执行文字 OCR；房间名为自动编号",
        "门、窗、楼梯、电梯未从图像识别；doors/stairs 为空",
    ])
    return {
        "schema_version": PLAN_SCHEMA_VERSION,
        "tool": "b2s-plan-ocr",
        "tool_version": TOOL_VERSION,
        "source": {
            "kind": "raster_image",
            "file": path.name,
            "sha256": _sha256(str(path)),
            "width_px": width_px,
            "height_px": height_px,
        },
        "floor": floor_name,
        "pixels_per_meter": float(pixels_per_meter),
        "rooms": rooms,
        "doors": [],
        "stairs": [],
        "warnings": warnings,
        "unverified": [
            "只做单层封闭区域矢量化，不支持多层、门、窗、楼梯或电梯识别",
            "尺度完全依赖 --pixels-per-meter，未从图像中的标注校准",
            "未执行文字 OCR、房间名/语义识别或疏散图纸合规验证",
            "结果必须人工核对，不可直接用于消防或安全决策",
        ],
    }


def plan_to_building_model(plan: Dict[str, Any]):
    from b2s_core.model import BuildingModel, Door, Room, Storey, Wall

    floor = plan.get("floor", "L1")
    rooms = [Room(**room) for room in plan.get("rooms", [])]
    doors = [Door(**door) for door in plan.get("doors", [])]
    walls = [Wall(**wall) for wall in plan.get("walls", [])] if "walls" in plan else []
    model = BuildingModel(
        name="plan:" + floor,
        crs={"up_axis": "Z", "scale_source": "pixels_per_meter"},
        storeys=[Storey(name=floor, elevation=0.0, rooms=rooms, doors=doors, walls=walls)],
        verticals=[],
    )
    return model
