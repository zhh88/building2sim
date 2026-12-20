# SPDX-License-Identifier: Apache-2.0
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

from . import __version__
from .tools import room_adj, navgraph, validate, semantic, wallcut


def _ifc_tool_entry(tool: str, args) -> int:
    """Import IFC-side dependencies only when an IFC subcommand is invoked."""
    from importlib import import_module
    module = import_module(f"building2sim.tools.{tool}")
    return int(module.main_cli(args) or 0)


def _cmd_rebase(args) -> int:
    return _ifc_tool_entry("rebase", args)


def _cmd_storeys(args) -> int:
    return _ifc_tool_entry("storeys", args)


def _cmd_spaces(args) -> int:
    return _ifc_tool_entry("spaces", args)


def _cmd_vertical(args) -> int:
    return _ifc_tool_entry("vertical", args)


def _cmd_collision(args) -> int:
    from importlib import import_module
    module = import_module("building2sim.tools.collision")
    return int(module.main_cli(args) or 0)


def _cmd_physics(args) -> int:
    from importlib import import_module
    module = import_module("building2sim.tools.physics")
    return int(module.main_cli(args) or 0)


def _cmd_usd_verify(args) -> int:
    from importlib import import_module
    module = import_module("building2sim.tools.usd_verify")
    return int(module.main_cli(args) or 0)


def _cmd_ocrlayout(args) -> int:
    from importlib import import_module
    module = import_module("building2sim.tools.ocrlayout")
    return int(module.main_cli(args) or 0)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="building2sim", description="建筑→仿真管线小工具集")
    p.add_argument("--version", action="version", version=f"building2sim {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    # T0
    sp = sub.add_parser("rebase", help="T0 坐标系归位")
    sp.add_argument("--ifc", required=True); sp.add_argument("--epsg", type=int, default=4547)
    sp.add_argument("--anchor", required=True, help="lon,lat,z 或 x,y,z")
    sp.add_argument("--anchor-kind", choices=["auto", "lonlat", "xy"], default="auto",
                    help="anchor 解释方式；坐标范围有歧义时显式指定")
    sp.add_argument("--transform-out", help="可选：transform 清单路径；默认在输出 IFC 同目录")
    sp.add_argument("--out", required=True); sp.set_defaults(func=_cmd_rebase)

    # T1
    sp = sub.add_parser("storeys", help="T1 楼层分割")
    sp.add_argument("--ifc", required=True); sp.add_argument("--epsg", type=int, default=4547)
    sp.add_argument("--out", required=True); sp.set_defaults(func=_cmd_storeys)

    # T2
    sp = sub.add_parser("spaces", help="T2 房间/门/墙提取")
    sp.add_argument("--ifc", required=True); sp.add_argument("--epsg", type=int, default=4547)
    sp.add_argument("--storey", required=True); sp.add_argument("--out", required=True)
    sp.add_argument("--model-out", help="可选：写出完整 BuildingModel JSON，供 T5/T6/T7 串联使用")
    sp.set_defaults(func=_cmd_spaces)

    # T4
    sp = sub.add_parser("vertical", help="T4 垂直交通识别")
    sp.add_argument("--ifc", required=True); sp.add_argument("--epsg", type=int, default=4547)
    sp.add_argument("--out", required=True); sp.set_defaults(func=_cmd_vertical)

    # T5
    sp = sub.add_parser("room-adj", help="T5 房间邻接判定")
    sp.add_argument("--model", required=True); sp.add_argument("--tol", type=float, default=2.0)
    sp.add_argument("--out", required=True)
    sp.add_argument("--model-out", help="可选：写出补齐已确定 connects 的模型，供后续工具消费")
    sp.set_defaults(func=room_adj.main_cli)

    # T6
    sp = sub.add_parser("navgraph", help="T6 IndoorGML-style GML 生成器（实验性导出）")
    sp.add_argument("--model", required=True); sp.add_argument("--out", required=True)
    sp.add_argument("--tol", type=float, default=2.0)
    sp.set_defaults(func=navgraph.main_cli)

    # T7
    sp = sub.add_parser("validate", help="T7 拓扑质量门（失败返回退出码 2）")
    sp.add_argument("--model", required=True); sp.add_argument("--out", required=True)
    sp.add_argument("--tol", type=float, default=2.0)
    sp.add_argument("--allow-disconnected", action="store_true",
                    help="允许房间图存在多个连通分量（默认拒绝）")
    sp.set_defaults(func=validate.main_cli)

    # T3
    sp = sub.add_parser("wall-cut", help="T3 二维房间边界墙段与门洞切分（非三维 CAD 布尔）")
    sp.add_argument("--model", required=True); sp.add_argument("--out", required=True)
    sp.add_argument("--tol", type=float, default=0.5)
    sp.set_defaults(func=wallcut.main_cli)

    # T9
    sp = sub.add_parser("semantic", help="T9 房间语义分类（规则来源、显式覆盖、unknown）")
    sp.add_argument("--model", required=True); sp.add_argument("--out", required=True)
    sp.add_argument("--mapping", help="可选：房间 GUID → 语义类别的 JSON 对象")
    sp.set_defaults(func=semantic.main_cli)

    # T10
    sp = sub.add_parser("collision", help="T10 近似静态 USD 碰撞代理（可选 usd extra）")
    sp.add_argument("--model", required=True); sp.add_argument("--out", required=True)
    sp.add_argument("--report"); sp.add_argument("--default-storey-height", type=float, default=3.0)
    sp.add_argument("--wall-thickness", type=float, default=0.1)
    sp.add_argument("--floor-thickness", type=float, default=0.05)
    sp.add_argument("--tol", type=float, default=0.5)
    sp.set_defaults(func=_cmd_collision)

    # T8
    sp = sub.add_parser("physics", help="T8 为 USD 碰撞体写入物理材质参数（可选 usd extra）")
    sp.add_argument("--usd", required=True); sp.add_argument("--out", required=True)
    sp.add_argument("--report"); sp.add_argument("--profile")
    sp.set_defaults(func=_cmd_physics)

    # T12
    sp = sub.add_parser("usd-verify", help="T12 USD 结构验收门（不是 Isaac 运行时验收）")
    sp.add_argument("--usd", required=True); sp.add_argument("--out", required=True)
    sp.add_argument("--require-physics-material", action="store_true")
    sp.set_defaults(func=_cmd_usd_verify)

    # T11
    sp = sub.add_parser("ocrlayout", help="T11 图片封闭房间区域矢量化（可选 image extra；无文字 OCR）")
    sp.add_argument("--image"); sp.add_argument("--json")
    sp.add_argument("--out", required=True)
    sp.add_argument("--model-out")
    sp.add_argument("--floor", default="L1")
    sp.add_argument("--pixels-per-meter", type=float, default=100.0)
    sp.add_argument("--min-room-area", type=float, default=1.0)
    sp.add_argument("--gap-close-px", type=int, default=3)
    sp.add_argument("--approximation-ratio", type=float, default=0.02)
    sp.set_defaults(func=_cmd_ocrlayout)

    return p


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    result = args.func(args)
    return 0 if result is None else int(result)


if __name__ == "__main__":
    sys.exit(main())
