# building2sim — 建筑到仿真管线小工具集

把"真实建筑 → 带楼层拓扑/垂直交通/语义/物理的多层可导航仿真环境"这条管线，
拆成 **13 个可独立运行、可独立打包的命令行小工具**（对应 `web/tools.html` 的 T0–T12）。

本仓库是**可运行的技术基石**：统一数据模型 + 纯 Python 即可跑通的导航图生成与质量校验，
加上基于 IfcOpenShell 的真实 IFC 读取器（正确但需安装依赖的"未来扩展点"）。

## 目录结构
```
building2sim/
  model.py            # BuildingModel 统一数据模型（各工具间的契约/基石）
  ifc_reader.py       # IFC → BuildingModel 读取器（IfcOpenShell，T0/T1/T2/T4 共享）
  cli.py              # 统一命令行入口
  tools/
    rebase.py         # T0  坐标系归位
    storeys.py        # T1  楼层分割
    spaces.py         # T2  房间/门/墙提取
    vertical.py       # T4  垂直交通识别
    room_adj.py       # T5  房间邻接判定（纯 Python ✅）
    navgraph.py       # T6  IndoorGML 生成器（纯 Python ✅）
    validate.py       # T7  质量自检门（纯 Python ✅）
    ocrlayout.py      # T11 疏散图→2D 布局（接口+JSON 回退 ✅）
fixtures/             # sample_building.json 测试用 2 层楼
tests/test_core.py    # 端到端测试（零依赖）
```

## 快速开始（零依赖即可跑核心）
```bash
cd tools_src
python -m building2sim.cli navgraph  --model fixtures/sample_building.json --out out.nav.gml
python -m building2sim.cli validate  --model fixtures/sample_building.json --out report.json
python -m building2sim.cli room-adj  --model fixtures/sample_building.json --out adj.json
python tests/test_core.py          # 端到端断言测试
```

## 启用 IFC 侧工具（需安装依赖）
```bash
pip install ifcopenshell pyproj
python -m building2sim.cli rebase   --ifc x.ifc --epsg 4547 --anchor "121.47,31.23,0" --out x_local.ifc
python -m building2sim.cli storeys  --ifc x_local.ifc --out storeys.json
python -m building2sim.cli spaces   --ifc x_local.ifc --storey "Level 2" --out l2.json
python -m building2sim.cli vertical --ifc x_local.ifc --out vertical.json
```

## 设计要点（为什么它是"基石"）
1. **统一数据模型 `BuildingModel`** 是唯一的工具间契约：JSON / GML / USD / STEP 四类中间格式
   即接口，保证"单独用"和"串起来用"是同一套——这是整条管线可组合的根本。
2. **零依赖核心**：model / room-adj / navgraph / validate 仅用标准库，永远可跑、可测、可开源。
3. **IFC 侧可插拔**：ifc_reader 用 IfcOpenShell 一次读取完成 T0–T4；把它替换为 CityGML / 点云 /
   Revit 读取器即可接入其它数据源，不影响下游纯 Python 工具。
4. **与 web 体系对齐**：每个工具对应 `web/tools.html` 的一个条目，含真实问题、输入/输出示例、技术依赖。

## 下一步（规划中的里程碑）
- T3 wall-cut（OpenCASCADE 门洞布尔）：C++ 热路径经 pybind11 编译进 wheel
- T8/T9/T10/T12（SimReady 物理/语义/碰撞代理 + Isaac 跑分）：接 Isaac Sim 的 UsdPhysics API
