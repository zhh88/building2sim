# SPDX-License-Identifier: Apache-2.0
"""
building2sim.model — 统一数据模型（整条管线的"基石"契约）

这是所有工具之间交换数据的唯一契约：
  - IFC 读取器(ifc_reader)把 IFC 解析成 BuildingModel
  - T5/T6/T7 等纯 Python 工具直接消费 BuildingModel，无需任何重依赖
  - 任何工具都能把 BuildingModel 序列化为 JSON，实现"单独用 / 串起来用"同一套接口

设计原则：
  - 仅用标准库(dataclasses + json)，零第三方依赖 → 这一层永远可跑
  - 几何只存 2D 投影多边形 + 楼层标高，足够生成导航图与坐标配准
  - 物理/语义/3D 网格等重信息以"引用路径/标签"形式挂接，不在此层展开

Schema 版本说明：
  - 当前写出格式为 ``schema_version = "0.2.0"``
  - 缺少版本字段的旧输入按 0.1.0 兼容读取，写出时升级到当前版本
  - 更高主版本明确拒绝，避免静默误解新字段
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List

SCHEMA_VERSION = "0.2.0"
LEGACY_SCHEMA_VERSIONS = ("0.1.0",)


@dataclass
class Room:
    guid: str
    name: str
    storey: str
    polygon: List[List[float]]   # 2D 顶点 [[x,y],...] (逆时针/顺时针均可)
    centroid: List[float]        # [x,y]
    area: float = 0.0


@dataclass
class Door:
    guid: str
    name: str
    storey: str
    point: List[float]           # [x,y] 门洞中心(2D)
    connects: List[str] = field(default_factory=list)  # 房间 GUID；可空→由 T5 推断
    width: float = 0.9
    swing: str = "in"            # in / out / double


@dataclass
class Wall:
    guid: str
    storey: str
    mesh: str = ""               # 网格文件路径(OBJ/STEP)，可空


@dataclass
class VerticalConnection:
    type: str                    # "stair" | "elevator"
    from_storey: str
    to_storey: str
    at: List[float] = field(default_factory=list)   # [x,y] 出口位置
    clearance: float = 1.0
    guid: str = ""


@dataclass
class Storey:
    name: str
    elevation: float             # 相对局部原点的 Z 标高(米)
    rooms: List[Room] = field(default_factory=list)
    doors: List[Door] = field(default_factory=list)
    walls: List[Wall] = field(default_factory=list)


@dataclass
class BuildingModel:
    name: str
    schema_version: str = SCHEMA_VERSION
    crs: Dict[str, Any] = field(default_factory=dict)   # {"epsg":4547,"up_axis":"Z",...}
    storeys: List[Storey] = field(default_factory=list)
    verticals: List[VerticalConnection] = field(default_factory=list)

    # ---------- 序列化 ----------
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def save(self, path: str) -> None:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, ensure_ascii=False, indent=2)

    @classmethod
    def load(cls, path: str) -> "BuildingModel":
        with open(path, "r", encoding="utf-8") as f:
            d = json.load(f)
        return cls.from_dict(d)

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "BuildingModel":
        if not isinstance(d, dict):
            raise ValueError("BuildingModel input must be a JSON object")
        version = d.get("schema_version", "0.1.0")
        if version not in (SCHEMA_VERSION, *LEGACY_SCHEMA_VERSIONS):
            raise ValueError(
                f"Unsupported BuildingModel schema_version {version!r}; "
                f"this release reads {SCHEMA_VERSION} and legacy "
                f"{', '.join(LEGACY_SCHEMA_VERSIONS)}"
            )
        try:
            storeys = [
                Storey(
                    name=s["name"],
                    elevation=float(s.get("elevation", 0.0)),
                    rooms=[Room(**r) for r in s.get("rooms", [])],
                    doors=[Door(**dr) for dr in s.get("doors", [])],
                    walls=[Wall(**w) for w in s.get("walls", [])],
                )
                for s in d.get("storeys", [])
            ]
            verticals = [VerticalConnection(**v) for v in d.get("verticals", [])]
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"Invalid BuildingModel payload: {exc}") from exc
        return cls(
            name=str(d.get("name") or "building"),
            schema_version=SCHEMA_VERSION,
            crs=dict(d.get("crs") or {}),
            storeys=storeys,
            verticals=verticals,
        )

    # ---------- 实用查询 ----------
    def storey(self, name: str) -> Storey | None:
        for s in self.storeys:
            if s.name == name:
                return s
        return None

    def storey_order(self) -> List[Storey]:
        """按标高升序返回楼层（跨层连通推导用）。"""
        return sorted(self.storeys, key=lambda s: s.elevation)

    def all_rooms(self) -> List[Room]:
        return [r for s in self.storeys for r in s.rooms]

    def all_doors(self) -> List[Door]:
        return [d for s in self.storeys for d in s.doors]
