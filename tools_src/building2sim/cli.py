"""
building2sim.cli — 统一命令行入口

用法示例（纯 Python 工具，零依赖即可跑）：
  python -m building2sim.cli navgraph  --model fixtures/sample_building.json --out out.nav.gml
  python -m building2sim.cli validate  --model fixtures/sample_building.json --out report.json
  python -m building2sim.cli room-adj --model fixtures/sample_building.json --out adj.json

IFC 侧工具（需 ifcopenshell）：
  python -m building2sim.cli rebase   --ifc x.ifc --epsg 4547 --anchor "121.47,31.23,0" --out x_local.ifc
  python -m building2sim.cli storeys  --ifc x_local.ifc --out storeys.json
  python -m building2sim.cli spaces   --ifc x_local.ifc --storey "Level 2" --out l2.json
  python -m building2sim.cli vertical --ifc x_local.ifc --out vertical.json
"""
from __future__ import annotations
import argparse
import sys

from . import ifc_reader  # noqa: F401  (确保导入，IFC 工具可用)
from .tools import rebase, storeys, spaces, vertical, room_adj, navgraph, validate, ocrlayout


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="building2sim", description="建筑→仿真管线小工具集")
    sub = p.add_subparsers(dest="cmd", required=True)

    # T0
    sp = sub.add_parser("rebase", help="T0 坐标系归位")
    sp.add_argument("--ifc", required=True); sp.add_argument("--epsg", type=int, default=4547)
    sp.add_argument("--anchor", required=True, help="lon,lat,z 或 x,y,z")
    sp.add_argument("--out", required=True); sp.set_defaults(func=rebase.main_cli)

    # T1
    sp = sub.add_parser("storeys", help="T1 楼层分割")
    sp.add_argument("--ifc", required=True); sp.add_argument("--epsg", type=int, default=4547)
    sp.add_argument("--out", required=True); sp.set_defaults(func=storeys.main_cli)

    # T2
    sp = sub.add_parser("spaces", help="T2 房间/门/墙提取")
    sp.add_argument("--ifc", required=True); sp.add_argument("--epsg", type=int, default=4547)
    sp.add_argument("--storey", required=True); sp.add_argument("--out", required=True)
    sp.set_defaults(func=spaces.main_cli)

    # T4
    sp = sub.add_parser("vertical", help="T4 垂直交通识别")
    sp.add_argument("--ifc", required=True); sp.add_argument("--epsg", type=int, default=4547)
    sp.add_argument("--out", required=True); sp.set_defaults(func=vertical.main_cli)

    # T5
    sp = sub.add_parser("room-adj", help="T5 房间邻接判定")
    sp.add_argument("--model", required=True); sp.add_argument("--tol", type=float, default=2.0)
    sp.add_argument("--out", required=True); sp.set_defaults(func=room_adj.main_cli)

    # T6
    sp = sub.add_parser("navgraph", help="T6 IndoorGML 生成器")
    sp.add_argument("--model", required=True); sp.add_argument("--out", required=True)
    sp.set_defaults(func=navgraph.main_cli)

    # T7
    sp = sub.add_parser("validate", help="T7 质量自检门")
    sp.add_argument("--model", required=True); sp.add_argument("--out", required=True)
    sp.set_defaults(func=validate.main_cli)

    # T11
    sp = sub.add_parser("ocrlayout", help="T11 疏散图→2D 布局")
    sp.add_argument("--image"); sp.add_argument("--json")
    sp.add_argument("--out", required=True); sp.set_defaults(func=ocrlayout.main_cli)

    return p


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    args.func(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
