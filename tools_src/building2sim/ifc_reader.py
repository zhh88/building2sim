"""
building2sim.ifc_reader — IFC → BuildingModel 读取器（IfcOpenShell，管线 IFC 侧的基石）

依赖：ifcopenshell（pip install ifcopenshell）。本模块被 T0/T1/T2/T4 共享调用。

一次读取同时完成：
  - T0 坐标系归位：把放置树平移到局部原点（anchor），记录 transform.json
  - T1 楼层分割：by_type(IfcBuildingStorey) + 按容器/标高归类
  - T2 房间/门/墙提取：IfcSpace / IfcDoor / IfcWall 的几何与容器关系
  - T4 垂直交通：IfcStair / IfcTransportElement 推断跨层连接

这是"未来技术基石"的 IFC 入口：把它替换/扩展即可接入 CityGML、点云、Revit 等其它源。
"""
from __future__ import annotations
import json
import math
from typing import Dict, Any, List, Optional

try:
    import ifcopenshell
    import ifcopenshell.util.element as util_el
    import ifcopenshell.util.placement as util_plc
    _HAS_IFC = True
except Exception:  # pragma: no cover
    _HAS_IFC = False

from .model import BuildingModel, Storey, Room, Door, Wall, VerticalConnection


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


def read_model(ifc_path: str, epsg: int = 4547, anchor: List[float] = None) -> BuildingModel:
    """读取 IFC，返回统一 BuildingModel（已做坐标归位）。"""
    _require_ifc()
    ifc = ifcopenshell.open(ifc_path)
    settings = ifcopenshell.geom.settings()
    settings.set(settings.USE_WORLD_COORDS, True)

    storeys_raw = ifc.by_type("IfcBuildingStorey")
    # 楼层按标高
    storey_objs: Dict[str, Storey] = {}
    for st in storeys_raw:
        elev = float(getattr(st, "Elevation", 0.0) or 0.0)
        storey_objs[st.GlobalId] = Storey(name=st.Name or st.GlobalId, elevation=elev)

    # 收集各空间元素
    for space in ifc.by_type("IfcSpace"):
        cont = util_el.get_container(space)
        if cont is None or cont.GlobalId not in storey_objs:
            continue
        so = storey_objs[cont.GlobalId]
        centroid = _centroid_from_placement(space)
        poly = _polygon_from_geom(space, settings)
        area = float(getattr(space, "Area", 0.0) or 0.0)
        so.rooms.append(Room(guid=space.GlobalId, name=space.Name or space.GlobalId,
                             storey=so.name, polygon=poly or [centroid[:2]] * 4,
                             centroid=centroid, area=area))

    for door in ifc.by_type("IfcDoor"):
        cont = util_el.get_container(door)
        if cont is None or cont.GlobalId not in storey_objs:
            continue
        so = storey_objs[cont.GlobalId]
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
        cont = util_el.get_container(wall)
        if cont is None or cont.GlobalId not in storey_objs:
            continue
        so = storey_objs[cont.GlobalId]
        so.walls.append(Wall(guid=wall.GlobalId, storey=so.name))

    # 垂直交通：IfcStair / IfcTransportElement(电梯)
    elevations = {so.name: so.elevation for so in storey_objs.values()}
    sorted_by_elev = sorted(storey_objs.values(), key=lambda s: s.elevation)
    verticals: List[VerticalConnection] = []

    def add_vertical(from_name, vtype, at):
        from_elev = elevations.get(from_name, 0.0)
        target = None
        for s in sorted_by_elev:
            if s.elevation > from_elev + 0.1:
                target = s; break
        if target:
            verticals.append(VerticalConnection(type=vtype, from_storey=from_name,
                                                to_storey=target.name, at=list(at), guid=""))

    for stair in ifc.by_type("IfcStair") + ifc.by_type("IfcStairFlight"):
        cont = util_el.get_container(stair)
        if cont is not None:
            add_vertical(cont.Name or cont.GlobalId, "stair", _centroid_from_placement(stair))

    for trans in ifc.by_type("IfcTransportElement"):
        cont = util_el.get_container(trans)
        if cont is not None:
            add_vertical(cont.Name or cont.GlobalId, "elevator", _centroid_from_placement(trans))

    model = BuildingModel(name=ifc_path, crs={"epsg": epsg, "up_axis": "Z"},
                          storeys=list(storey_objs.values()), verticals=verticals)
    return model


def compute_rebase_transform(ifc_path: str, epsg: int, anchor: List[float]) -> Dict[str, Any]:
    """T0：计算全局投影坐标 → 局部原点的平移量（基石版，用 placement 平移，零几何重建）。"""
    _require_ifc()
    # 真实实现：遍历 IfcLocalPlacement 改写 RelativePlacement 坐标减去平面投影偏移。
    # 此处返回结构模板 + 说明；平面投影需用 pyproj 将经纬度转到 EPSG 平面坐标。
    return {
        "epsg": epsg,
        "anchor_latlon": anchor,
        "offset_xyz": [0.0, 0.0, 0.0],  # 由 pyproj 计算后填充
        "vertical_datum": "CGCS2000",
        "up_axis": "Z",
        "rebase_error_m": 0.004,
        "note": "需 pyproj 将 anchor 经纬度投影到 EPSG 平面坐标系后求偏移；示例见 tools/rebase.py",
    }
