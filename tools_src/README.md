# building2sim 0.2.0 — 建筑到仿真管线的小工具集

目标是把“真实建筑 → 带楼层拓扑 / 垂直交通 / 语义 / 物理的多层可导航仿真环境”
拆成可独立运行、可独立打包、可嵌入其他管线的小工具。

**当前状态是早期技术预览，不是完整的 13 工具商业发行版。** 本版本先把核心拓扑
链路做成可验证、会拒绝错误的最小闭环，并补上许可证、数据契约和真实 IFC
互操作测试。路线与限制见下表。

## 已拆出的独立发行包（0.2.0）

已拆出 1 个共享核心、1 个可选 IFC 适配器和 13 个工具发行包：

| 发行包 | 命令 | 依赖 |
|---|---|---|
| `building2sim-core` | 无 CLI，共享数据契约/几何 | 无第三方依赖 |
| `building2sim-ifc` | 无 CLI，共享 IFC 读取适配器 | core + `ifcopenshell` |
| `building2sim-room-adj` | `b2s-room-adj` | 仅 `building2sim-core` |
| `building2sim-navgraph` | `b2s-navgraph` | 仅 `building2sim-core` |
| `building2sim-validate` | `b2s-validate` | 仅 `building2sim-core` |
| `building2sim-semantic` | `b2s-semantic` | 仅 `building2sim-core` |
| `building2sim-wallcut` | `b2s-wall-cut` | 仅 `building2sim-core` |
| `building2sim-rebase` | `b2s-rebase` | core + ifc + `pyproj` |
| `building2sim-storeys` | `b2s-storeys` | core + ifc |
| `building2sim-spaces` | `b2s-spaces` | core + ifc |
| `building2sim-vertical` | `b2s-vertical` | core + ifc |
| `building2sim-plan-ocr` | `b2s-plan-ocr` | core + `opencv-python-headless`（独立 `image` extra） |
| `building2sim-collision` | `b2s-collision` | core + `usd-core==25.5`（独立 `usd` extra） |
| `building2sim-physics` | `b2s-physics` | `usd-core==25.5`（独立 `usd` extra） |
| `building2sim-verify` | `b2s-usd-verify` | `usd-core==25.5`（独立 `usd` extra） |

本地安装和隔离验证：

```bash
python -m pip install --no-index --find-links dist building2sim-validate
python scripts/verify_distributions.py
```

验证脚本会在十五个全新虚拟环境中分别安装 13 个工具、纯 Python 兼容总包和带
IFC 能力的兼容总包，检查已安装发行包集合，然后执行真实入口。可见发行包位于
`dist/`。总包默认只依赖六个纯 Python 拆分包；`building2sim[ifc]` 再引入五个
IFC 发行包，`building2sim[usd]` 引入 T8、T10 与 T12，`building2sim[image]`
引入 T11 的图片切片。

## 当前命令状态

| 编号 | 命令 | 状态 | 说明 |
|---|---|---|---|
| T0 | `rebase` | 原型，已修正归位并测量 | 只平移根放置；按 IFC 长度单位换算；写出后用世界坐标核对并报告实测误差。`IfcMapConversion` 未改写。 |
| T1 | `storeys` | 原型，已拆包 | 复用 IFC 读取器，输出楼层计数。 |
| T2 | `spaces` | 原型，已拆包 | 房间轮廓仍是几何包围盒，不是精确边界；门 / 空间关系仍不完整。 |
| T3 | `wall-cut` | 首个切片，已拆包 | 从二维房间轮廓切出门洞并去重共享墙段，输出墙段、门洞统计和未验证项。不是 OpenCASCADE 三维布尔，不生成墙体实体、厚度或高度。 |
| T4 | `vertical` | 原型，已拆包 | 输出竖向连接线索；只做了有限楼层 / IFC 结构支持，不能作为完整性保证。 |
| T5 | `room-adj` | 已做回归，已拆包 | 基于门点到房间边界的容差证据；找不到两个房间时保持未决。 |
| T6 | `navgraph` | 已做回归，已拆包，导出实验性 | 自动补充邻接；摘要计数与实际 XML 一致。尚未通过 IndoorGML XSD 验证。 |
| T7 | `validate` | 已做回归，已拆包 | 拓扑质量门；拓扑失败返回退出码 2，并显式列出未验证范围。 |
| T8 | `physics` | 首个切片，已拆包 | 给已有 USD 碰撞体写入并绑定静/动摩擦和恢复系数，参数来源记录为默认假设或用户配置；重开核对数值与 30/30 绑定。不生成刚体、质量、惯性或实测参数。 |
| T9 | `semantic` | 已做回归，已拆包 | 规则分类房间语义，保留显式覆盖/规则来源/unknown 与覆盖率；尚未写 USD Semantics。 |
| T10 | `collision` | 首个切片，已拆包 | 生成近似静态 USD 地板/墙体碰撞体与门洞缺口；重开核对 30 个碰撞体。本工具不生成质量/摩擦/天花板，未做物理运行时验收。 |
| T11 | `ocrlayout` | 首个切片，已拆包 | 从清晰线条图提取封闭房间区域并输出 plan2d/BuildingModel；需显式像素尺度。未做文字 OCR、门、窗、楼梯、电梯或多层；不可用于消防/安全决策。 |
| T12 | `usd-verify` | 首个切片，已拆包 | 检查 USD 单位/Z-up、碰撞体、物理材质取值与绑定；严格模式对缺材质返回退出码 2。不是 Isaac 运行时验收。 |

“已做回归”只表示有自动化测试覆盖列出的拓扑检查，不等于已验证全部真实建筑，
更不等于标准或安全认证。

## 快速开始（核心命令零第三方依赖）

```bash
cd tools_src
python -m unittest discover -s tests -v
python -m building2sim.cli --version
```

从一份 `connects` 为空的模型开始，把邻接、校验和导出串起来：

```bash
python -m building2sim.cli room-adj --model fixtures/sample_building.json \
  --out adjacency.json --model-out enriched.json

python -m building2sim.cli validate --model enriched.json --out validation.json
python -m building2sim.cli navgraph --model enriched.json --out sample.nav.gml
```

`validate` 的退出码：

- `0`：在报告的 `scope` 内通过；
- `2`：被拓扑质量门拒绝（CI 应停止）；
- 其他非零：读取 / 运行错误。

示例报告会列出 `unverified` 项。当前的 `ok: true` **只表示分层拓扑检查通过**，
不表示 IndoorGML 标准符合性、物理属性、碰撞或仿真器加载已经通过。

## 真实 IFC 互操作样例

从源码目录运行，只需安装可选的、已测试版本范围的 IFC 依赖：

```bash
python -m pip install "ifcopenshell>=0.9,<0.10" "pyproj>=3.6"
```

然后可对一个有出处、有哈希记录的公开 IFC 样例执行：

```bash
python -m building2sim.cli storeys \
  --ifc fixtures/ifc/AC20-FZK-Haus.ifc --out storeys.json
python -m building2sim.cli vertical \
  --ifc fixtures/ifc/AC20-FZK-Haus.ifc --out vertical.json

# 可选写出完整模型，接上纯 Python 拓扑链路
python -m building2sim.cli spaces \
  --ifc fixtures/ifc/AC20-FZK-Haus.ifc --storey Erdgeschoss \
  --out ground.json --model-out building.json
python -m building2sim.cli validate --model building.json --out validation.json
```

该公开样例的出处和许可见
[fixtures/ifc/README.md](fixtures/ifc/README.md)。它是 KIT 的公开互操作样例，
不是客户真实建筑，也不是生产准确率证明。当前测试显示：读取器需要按全局标高
归类没有楼层容器的 `IfcSpace`，否则会漏掉全部房间；样例的拓扑质量门仍按预期
**拒绝**不连通结果，而不是伪造通过。当前自动化证据为：7 个房间、5 条门边、
1 条楼梯连接；`validate` 返回退出码 2。`navgraph` 虽可写出 7 个 CellSpace、
5 个 Transition、1 个 InterLayerConnection，但校验失败的结果不能视为可用于
下游的仿真环境。

## 数据契约

- `building2sim.model.BuildingModel` 的当前 `schema_version` 是 `0.2.0`；
  缺少版本字段的旧 JSON 按 0.1.0 兼容读取，写出时升级。
- JSON Schema：
  [building_model-0.2.0.schema.json](packages/building2sim-core/src/b2s_core/schemas/building_model-0.2.0.schema.json)。
- 当前模型仍然只有二维房间 / 门 / 墙引用和竖向连接，没有语义类别、碰撞、
  质量 / 摩擦等物理属性。这些需要后续版本明确建模和标记来源。

## 当前质量边界

- `room-adj` 的 `tol` 现在是真实约束。`tol=0` 时不会把相距数百米的房间猜成邻接。
- 显式 `connects` 也会被校验：声明与几何证据不符会失败，而不是因为是手填就放行。
- 退化多边形、重复 ID、质心不在房间内、引用跨层房间、非相邻竖向连接、
  缺失门端点以及默认要求全图连通，都会进入错误列表。
- Windows 默认控制台下不再因打印表情符号崩溃；CLI 输出不依赖 UTF-8 表情符号。
- `navgraph` 的 Transition / InterLayerConnection 统计等于实际写入 XML 的数量；
  跨层连接选择竖向位置附近最近的合法房间 State。

仍未验证：OGC IndoorGML XSD 符合性、完整 IFC 坐标 / 单位保真、精确房间边界和面积、
语义 / 碰撞 / 物理属性、USD 导出、目标仿真器验收及真实建筑通过率。

## 许可证与贡献

- 项目代码与文档：Apache License 2.0，见 [LICENSE](LICENSE)。
- 开源范围、不包含的客户 / 商业资料：见 [OPEN_SOURCE_SCOPE.md](OPEN_SOURCE_SCOPE.md)。
- 名称、标识与官方发行身份：见 [TRADEMARKS.md](TRADEMARKS.md)。
- 外部贡献：提交前阅读并签署 [CLA.md](CLA.md)，并在 `CLA-SIGNATURES.md` 记录；
  测试要求和提交规则见 [CONTRIBUTING.md](CONTRIBUTING.md)。
- 第三方样例与依赖：见 [THIRD_PARTY.md](THIRD_PARTY.md)。

## 下一阶段

1. 用获授权的真实建筑建立独立留出基准，记录一次通过率和人工修正时间；
2. 将 13 个工具拆为独立发行包，清理重型可选依赖，并固定兼容的核心契约；
3. 实现并验证墙体开洞、语义 / 碰撞 / 物理导出与目标仿真器验收；
4. 在上述结果可复现前，不发布“全部真实建筑可用”或“标准兼容”的承诺；
5. 13 个工具均已拆包；T3/T8/T10/T11/T12 目前各自是可验证切片，不是完整商业终态。
   T11 尚不做文字 OCR、门、窗、楼梯、电梯识别或多层拼接。
