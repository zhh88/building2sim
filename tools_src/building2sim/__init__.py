"""building2sim — 建筑到仿真管线的小工具集。

统一数据模型(model.BuildingModel) 是各工具间的契约；纯 Python 工具
(room-adj / navgraph / validate) 零依赖可跑，IFC 侧工具(ifc_reader) 依赖 ifcopenshell。
"""
__version__ = "0.1.0"
