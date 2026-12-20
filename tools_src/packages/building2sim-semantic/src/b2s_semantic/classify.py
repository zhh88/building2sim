# SPDX-License-Identifier: Apache-2.0
"""T9 room semantic classification with explicit provenance and unknown state.

This is a conservative rule-based labelling stage. It does not write USD
Semantics attributes and does not claim calibrated confidence.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Any, Dict, List, Tuple

from b2s_core.model import BuildingModel

SEMANTIC_SCHEMA_VERSION = "0.2"
RULE_VERSION = "2026-12-20"

UNKNOWN = "unknown"
VOCABULARY: Tuple[str, ...] = (
    "office",
    "meeting_room",
    "classroom",
    "corridor",
    "lobby",
    "stairwell",
    "elevator",
    "bedroom",
    "living_room",
    "kitchen",
    "bathroom",
    "storage",
    "utility",
    "retail",
    "gallery",
    UNKNOWN,
)

# Order matters: more specific / safety-relevant classes are tested first.
RULES: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    ("stairwell", ("楼梯间", "楼梯", "楼梯井", "stairwell", "staircase", "stair", "stairs", "treppenhaus", "treppe")),
    ("elevator", ("电梯", "电梯厅", "电梯井", "elevator", "lift", "aufzug")),
    ("meeting_room", ("会议室", "会议", "meeting room", "meeting", "boardroom", "conference room", "konferenzraum")),
    ("corridor", ("走廊", "过道", "连廊", "通道", "corridor", "hallway", "flur", "gang")),
    ("lobby", ("大厅", "门厅", "前厅", "lobby", "foyer", "vestibule")),
    ("classroom", ("教室", "classroom", "seminar room", "seminarraum")),
    ("office", ("办公室", "办公", "office", "buero", "buro", "arbeitszimmer")),
    ("bedroom", ("卧室", "宿舍", "bedroom", "schlafzimmer")),
    ("bathroom", ("浴室", "卫生间", "洗手间", "厕所", "bathroom", "restroom", "toilet", "wc", "bad", "badezimmer")),
    ("kitchen", ("厨房", "kitchen", "kuche", "kueche")),
    ("living_room", ("客厅", "起居室", "起居", "living room", "living", "wohnzimmer", "wohnen")),
    ("storage", ("储藏室", "储藏", "仓库", "storage", "storeroom", "warehouse", "abstellraum")),
    ("utility", ("设备间", "机房", "设备", "配电", "utility", "mechanical room", "electrical room", "plant room", "technikraum")),
    ("retail", ("商铺", "商店", "零售", "超市", "retail", "shop", "supermarket")),
    ("gallery", ("展厅", "画廊", "gallery", "galerie", "ausstellung")),
)


def _normalize(name: str) -> str:
    decomposed = unicodedata.normalize("NFKD", str(name)).casefold()
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def _term_matches(normalized_name: str, term: str) -> bool:
    normalized_term = _normalize(term)
    if any("\u3400" <= ch <= "\u9fff" for ch in normalized_term):
        return normalized_term in normalized_name
    # Word-like boundary for Latin terms; digits are allowed at the edge so
    # "Office101" still matches, while "badminton" does not match "bad".
    pattern = rf"(?<![a-z]){re.escape(normalized_term)}(?![a-z])"
    return re.search(pattern, normalized_name) is not None


def classify_name(name: str) -> Tuple[str, str | None]:
    """Return (semantic_class, matched_term); unknown if no rule matches."""
    normalized = _normalize(name)
    for semantic_class, terms in RULES:
        for term in terms:
            if _term_matches(normalized, term):
                return semantic_class, term
    return UNKNOWN, None


def classify_model(model: BuildingModel, overrides: Dict[str, str] | None = None) -> Dict[str, Any]:
    override_map = dict(overrides or {})
    if not isinstance(override_map, dict):
        raise ValueError("semantic overrides must be a JSON object mapping room GUID to class")
    for guid, semantic_class in override_map.items():
        if not isinstance(guid, str) or not isinstance(semantic_class, str):
            raise ValueError("semantic override keys and values must be strings")
        if semantic_class not in VOCABULARY:
            raise ValueError(f"unsupported semantic class for {guid!r}: {semantic_class!r}")

    rooms: List[Dict[str, Any]] = []
    warnings: List[str] = []
    known_guids = set()
    counts: Dict[str, int] = {}
    explicit_applied = 0
    unknown_count = 0

    for storey in model.storeys:
        for room in storey.rooms:
            known_guids.add(room.guid)
            if room.guid in override_map:
                semantic_class = override_map[room.guid]
                source = "explicit"
                matched_term = None
                explicit_applied += 1
            else:
                semantic_class, matched_term = classify_name(room.name)
                source = "rule" if semantic_class != UNKNOWN else "unclassified"
            if semantic_class == UNKNOWN:
                unknown_count += 1
                warnings.append(f"房间 {room.guid} ({room.name}) 未分类，保留 unknown")
            counts[semantic_class] = counts.get(semantic_class, 0) + 1
            rooms.append({
                "guid": room.guid,
                "name": room.name,
                "storey": storey.name,
                "semantic_class": semantic_class,
                "source": source,
                "matched_term": matched_term,
            })

    ignored_overrides = sorted(set(override_map) - known_guids)
    for guid in ignored_overrides:
        warnings.append(f"显式映射引用了不存在的房间 GUID: {guid}")

    total = len(rooms)
    return {
        "schema_version": SEMANTIC_SCHEMA_VERSION,
        "rule_version": RULE_VERSION,
        "target_schema": model.schema_version,
        "vocabulary": list(VOCABULARY),
        "summary": {
            "rooms": total,
            "mapped": total - unknown_count,
            "unknown": unknown_count,
            "coverage": (total - unknown_count) / total if total else 0.0,
            "explicit_overrides_applied": explicit_applied,
            "ignored_overrides": len(ignored_overrides),
            "class_counts": dict(sorted(counts.items())),
        },
        "rooms": rooms,
        "warnings": warnings,
    }
