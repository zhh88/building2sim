# SPDX-License-Identifier: Apache-2.0
"""
building2sim.ifc_reader — IFC → BuildingModel 读取器（IfcOpenShell，管线 IFC 侧的基石）

依赖：ifcopenshell（pip install ifcopenshell）。本模块被 T0/T1/T2/T4 共享调用。

读取模型：
  - T1 楼层分割：by_type(IfcBuildingStorey) + 按容器/标高归类
  - T2 房间/门/墙提取：IfcSpace / IfcDoor / IfcWall 的几何与容器关系
  - T4 垂直交通：IfcStair / IfcTransportElement 推断跨层连接

T0 坐标归位由 tools/rebase.py 独立执行；read_model 不隐式改写坐标。

这是"未来技术基石"的 IFC 入口：把它替换/扩展即可接入 CityGML、点云、Revit 等其它源。
"""
from __future__ import annotations
import math
from pathlib import Path
from typing import Dict, Any, List, Optional

try:
    import ifcopenshell
    import ifcopenshell.geom  # 显式加载几何子模块；0.9 不再从顶层包自动暴露 geom
    import ifcopenshell.util.element as util_el
    import ifcopenshell.util.placement as util_plc
    _HAS_IFC = True
except Exception:  # pragma: no cover
    _HAS_IFC = False

from b2s_core.model import BuildingModel, Storey, Room, Door, Wall, VerticalConnection


def _require_ifc():
    if not _HAS_IFC:
        raise RuntimeError(
            "未安装 ifcopenshell。请运行: pip install ifcopenshell\n"
            "（纯 Python 工具 room-adj / navgraph / validate 无需此依赖，可直接使用）"
        )


def _centroid_from_placement(element) -> List[float]:
    """从 ObjectPlacement 取局部原点作为中心点（XY）。"""
    try:
        m = util_plc.get_local_placement(element.ObjectPlacement)
        return [float(m[0][3]), float(m[1][3])]
    except Exception:
        try:
            return [float(element.ObjectPlacement.RelativePlacement.Location.Coordinates[0]),
                    float(element.ObjectPlacement.RelativePlacement.Location.Coordinates[1])]
        except Exception:
            return [0.0, 0.0]


def _polygon_from_geom(element, settings) -> Optional[List[List[float]]]:
    """用 triangulated 几何在 XY 平面的包围盒近似房间外轮廓（基石版）。
    真实实现应解析 IfcRelSpaceBoundary 得到精确房间多边形。"""
    try:
        shape = ifcopenshell.geom.create_shape(settings, element)
        verts = shape.geometry.verts  # [x0,y0,z0,x1,y1,z1,...]
        xs, ys = [], []
        for i in range(0, len(verts), 3):
            xs.append(verts[i]); ys.append(verts[i + 1])
        if not xs:
            return None
        x0, x1 = min(xs), max(xs)
        y0, y1 = min(ys), max(ys)
        return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
    except Exception:
        return None


def _storey_for_element(element, storey_objs, sorted_storeys, elevation_tolerance: float = 0.75):
    """优先用空间容器；若构件聚合到 Building 等上层节点，则用全局 Z 标高归类。

    真实 IFC 中 IfcSpace 经常直接聚合到 IfcBuilding，而不是 IfcBuildingStorey。
    旧实现把这些空间全部丢弃。这里只做最近标高且不超过容差的保守归类，
    归类失败时返回 None，不猜测。
    """
    container = util_el.get_container(element)
    container_guid = getattr(container, "GlobalId", None)
    if container_guid in storey_objs:
        return storey_objs[container_guid]
    try:
        placement = util_plc.get_local_placement(element.ObjectPlacement)
        z = float(placement[2][3])
    except Exception:
        return None
    if not math.isfinite(z) or not sorted_storeys:
        return None
    nearest = min(sorted_storeys, key=lambda storey: abs(storey.elevation - z))
    if abs(nearest.elevation - z) <= elevation_tolerance:
        return nearest
    return None


def read_model(ifc_path: str, epsg: int = 4547, anchor: List[float] = None) -> BuildingModel:
    """读取 IFC 项目坐标，返回统一 BuildingModel。

    ``anchor`` 仅为旧签名兼容保留；传入会被拒绝，避免用户误以为已归位。
    先运行 T0 rebase，再读取归位后的文件。
    """
    _require_ifc()
    if anchor is not None:
        raise ValueError("read_model 不应用 anchor；请先运行 T0 rebase，再读取归位后的 IFC")
    ifc = ifcopenshell.open(ifc_path)
    settings = ifcopenshell.geom.settings()
    settings.set(settings.USE_WORLD_COORDS, True)

    storeys_raw = ifc.by_type("IfcBuildingStorey")
    # 楼层按标高
    storey_objs: Dict[str, Storey] = {}
    for st in storeys_raw:
        elev = float(getattr(st, "Elevation", 0.0) or 0.0)
        storey_objs[st.GlobalId] = Storey(name=st.Name or st.GlobalId, elevation=elev)
    sorted_storeys = sorted(storey_objs.values(), key=lambda storey: storey.elevation)

    # 收集各空间元素
    for space in ifc.by_type("IfcSpace"):
        so = _storey_for_element(space, storey_objs, sorted_storeys)
        if so is None:
            continue
        poly = _polygon_from_geom(space, settings)
        if poly:
            xs = [float(vertex[0]) for vertex in poly]
            ys = [float(vertex[1]) for vertex in poly]
            centroid = [(min(xs) + max(xs)) / 2.0, (min(ys) + max(ys)) / 2.0]
        else:
            centroid = _centroid_from_placement(space)
        area = float(getattr(space, "Area", 0.0) or 0.0)
        display_name = getattr(space, "LongName", None) or space.Name or space.GlobalId
        so.rooms.append(Room(guid=space.GlobalId, name=display_name,
                             storey=so.name, polygon=poly or [centroid[:2]] * 4,
                             centroid=centroid, area=area))

    for door in ifc.by_type("IfcDoor"):
        so = _storey_for_element(door, storey_objs, sorted_storeys)
        if so is None:
            continue
        width = 0.9
        try:
            pw = door.OverallWidth
            if pw:
                width = float(pw)
        except Exception:
            pass
        so.doors.append(Door(guid=door.GlobalId, name=door.Name or door.GlobalId,
                             storey=so.name, point=_centroid_from_placement(door),
                             width=width))

    for wall in ifc.by_type("IfcWall"):
        so = _storey_for_element(wall, storey_objs, sorted_storeys)
        if so is None:
            continue
        so.walls.append(Wall(guid=wall.GlobalId, storey=so.name))

    # 垂直交通：IfcStair / IfcTransportElement(电梯)
    sorted_by_elev = sorted(storey_objs.values(), key=lambda s: s.elevation)
    verticals: List[VerticalConnection] = []

    def add_vertical(from_storey, vtype, at, guid):
        from_elev = from_storey.elevation
        target = None
        for s in sorted_by_elev:
            if s.elevation > from_elev + 0.1:
                target = s; break
        if target:
            verticals.append(VerticalConnection(type=vtype, from_storey=from_storey.name,
                                                to_storey=target.name, at=list(at), guid=guid))

    for stair in ifc.by_type("IfcStair") + ifc.by_type("IfcStairFlight"):
        from_storey = _storey_for_element(stair, storey_objs, sorted_storeys)
        if from_storey is not None:
            add_vertical(from_storey, "stair", _centroid_from_placement(stair), stair.GlobalId)

    for trans in ifc.by_type("IfcTransportElement"):
        from_storey = _storey_for_element(trans, storey_objs, sorted_storeys)
        if from_storey is not None:
            add_vertical(from_storey, "elevator", _centroid_from_placement(trans), trans.GlobalId)

    model = BuildingModel(name=Path(ifc_path).stem, crs={"epsg": epsg, "up_axis": "Z"},
                          storeys=list(storey_objs.values()), verticals=verticals)
    return model
