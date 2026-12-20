# SPDX-License-Identifier: Apache-2.0
"""building2sim — 建筑到仿真管线的小工具集。

统一数据模型(model.BuildingModel) 是各工具间的契约；纯 Python 工具
(room-adj / navgraph / validate) 零依赖可跑，IFC 侧工具(ifc_reader) 依赖 ifcopenshell。
"""
from pathlib import Path
import sys


def _expose_monorepo_sources() -> None:
    """Make a source checkout runnable before the local packages are installed.

    Installed wheels do not contain a sibling ``packages`` directory, so this is
    a no-op for normal users. It lets contributors run the convenience CLI and
    tests directly from a clone while each tool remains a separate distribution.
    """
    packages = Path(__file__).resolve().parent.parent / "packages"
    if not packages.is_dir():
        return
    for source in sorted(packages.glob("*/src")):
        if source.is_dir() and str(source) not in sys.path:
            sys.path.insert(0, str(source))


_expose_monorepo_sources()

__version__ = "0.2.0"
