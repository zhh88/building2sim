"""
tests/test_core.py — 验证纯 Python 基石可端到端运行（零第三方依赖）

运行：从 tools_src 目录执行
  python tests/test_core.py
它会对 sample_building.json 依次跑 room-adj → navgraph → validate，
断言：邻接边数正确、IndoorGML 生成且可被标准库解析、质量自检通过。
"""
from __future__ import annotations
import os
import sys
import json
import xml.etree.ElementTree as ET

# 让包可导入（tests 在 tools_src 下一级）
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from building2sim.model import BuildingModel
from building2sim.tools import room_adj, navgraph, validate

FIX = os.path.join(ROOT, "fixtures", "sample_building.json")
OUT = os.path.join(ROOT, "tests", "out")
os.makedirs(OUT, exist_ok=True)


def main() -> int:
    model = BuildingModel.load(FIX)
    assert len(model.storeys) == 2, "应有 2 个楼层"
    assert len(model.verticals) == 1, "应有 1 条垂直连接"

    # T5 room-adj
    adj = room_adj.run(model)
    assert len(adj["edges"]) == 4, f"应有 4 条邻接边, 实际 {len(adj['edges'])}"
    print(f"[ok] room-adj 生成 {len(adj['edges'])} 条边")

    # T6 navgraph
    gml_path = os.path.join(OUT, "sample.nav.gml")
    info = navgraph.run(model, gml_path)
    assert os.path.exists(gml_path), "IndoorGML 文件应生成"
    # 用标准库解析，确认是合法 XML 且含关键元素
    tree = ET.parse(gml_path)
    root = tree.getroot()
    ns = "{http://www.opengis.net/indoorgml/1.0/core}"
    cells = root.findall(f".//{ns}CellSpace")
    trans = root.findall(f".//{ns}Transition")
    ils = root.findall(f".//{ns}InterLayerConnection")
    assert len(cells) == 6, f"应有 6 个 CellSpace, 实际 {len(cells)}"
    assert len(trans) == 4, f"应有 4 个 Transition, 实际 {len(trans)}"
    assert len(ils) == 1, f"应有 1 个 InterLayerConnection, 实际 {len(ils)}"
    print(f"[ok] navgraph 生成 IndoorGML: {len(cells)} CellSpace / {len(trans)} Transition / {len(ils)} InterLayer")

    # T7 validate
    report = validate.run(model)
    assert report["ok"] is True, f"质量自检应通过, 错误: {report['errors']}"
    print(f"[ok] validate 通过: {report['stats']}")

    print("\n✅ 全部基石测试通过：room-adj / navgraph / validate 可端到端运行")
    return 0


if __name__ == "__main__":
    sys.exit(main())
