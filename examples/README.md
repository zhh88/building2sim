# building2sim 完整示例与教程作品集

> **免费接入体检入口：** 启动 `python examples\lead\server.py --port 8799` 后打开
> <http://127.0.0.1:8799/lead/>。说明见 [lead/README.md](lead/README.md)。这是本地
> 预览入口，表单初判由规则生成，不代表工程验收或报价承诺。

这里把已实现的 13 个工具做成一条可重放的演示：读取公开 IFC、建模楼层与门、
校验拓扑、生成语义/墙段/GML、导出并验证 USD、从 PNG 提取房间，最后产出
真实输出清单、证明图、四集教程视频和一个 agentViewer 项目 IR。

> 本目录不是实机消防或机器人安全验证。合成样例、公开 IFC 夹具与真实客户建筑
> 要分开看；视频中的数字来自本次运行输出，但“工程可复现”不等于“所有真实建筑可用”。

## 1. 一键重放

在仓库根目录运行：

```powershell
python examples/run_complete_demo.py
python examples/build_visual_proofs.py
python examples/make_tutorial_portfolio.py
python examples/build_agentviewer_scene.py
```

依赖见 [requirements.txt](requirements.txt)。当前验证环境是 Python 3.12；
`usd-core` 固定为 25.5（26.11 在本次 Windows 环境出现过 DLL 初始化失败）。
源码运行会由 `building2sim` 的开发兼容层找到本地 `packages/*/src`，无需先把
每个包单独安装到全局环境。

第一行命令会执行 15 个 CLI 步骤，并写出 [demo_output](demo_output) 与
[run_manifest.json](demo_output/run_manifest.json)。其中步骤 05 的退出码 2 是
**预期负向证据**：公开 KIT IFC 样例的 7 个房间分成 2 个连通分量，质量门正确地
拒绝它，而不是被算成“通过”。

## 2. 分步操作（可直接复制）

以下命令在 `tools_src` 目录运行；输出路径可自行修改。

### A. 公开 IFC 样例：楼层、空间、竖向线索、坐标归底

```powershell
cd tools_src
$ifc = "fixtures/ifc/AC20-FZK-Haus.ifc"
python -m building2sim.cli storeys  --ifc $ifc --out ..\examples\demo_output\01_storeys.json
python -m building2sim.cli spaces   --ifc $ifc --storey Erdgeschoss `
  --out ..\examples\demo_output\02_level1_spaces.json `
  --model-out ..\examples\demo_output\02_ifc_building.json
python -m building2sim.cli vertical --ifc $ifc --out ..\examples\demo_output\03_vertical.json
python -m building2sim.cli rebase   --ifc $ifc --anchor-kind xy --anchor 1250.5,430.25,2.5 `
  --out ..\examples\demo_output\04_local.ifc `
  --transform-out ..\examples\demo_output\04_rebase_transform.json
python -m building2sim.cli validate --model ..\examples\demo_output\02_ifc_building.json `
  --out ..\examples\demo_output\05_ifc_gate_report.json
# 上一条 exit=2 是正确结果：拓扑不连通
python -m building2sim.cli semantic --model ..\examples\demo_output\02_ifc_building.json `
  --out ..\examples\demo_output\06_ifc_semantic.json
```

能看到什么：2 层、7 房间、5 门、1 条楼梯线索；归位清单记录 127 个产品的世界
原点核对，公开样例实测最大误差约 `2.27e-13 m`（仅放置原点校验）；7 个德文房间名
被规则映射为 bedroom/bathroom/office/living_room/corridor/kitchen/gallery。

### B. 合成两层模型：从邻接到可验证 GML

```powershell
python -m building2sim.cli room-adj --model fixtures/sample_building.json `
  --out ..\examples\demo_output\10_adjacency.json `
  --model-out ..\examples\demo_output\10_enriched.json
python -m building2sim.cli validate --model ..\examples\demo_output\10_enriched.json `
  --out ..\examples\demo_output\11_validation.json
python -m building2sim.cli navgraph --model ..\examples\demo_output\10_enriched.json `
  --out ..\examples\demo_output\12_sample.nav.gml
python -m building2sim.cli semantic --model ..\examples\demo_output\10_enriched.json `
  --out ..\examples\demo_output\13_semantic.json
python -m building2sim.cli wall-cut --model ..\examples\demo_output\10_enriched.json `
  --out ..\examples\demo_output\14_wallcut.json
```

能得到：4 条邻接边、0 个未决门、校验通过（2 层/6 房间/4 门/1 竖向连接）、
GML 中 6 个 CellSpace + 4 个 Transition + 1 个 InterLayerConnection、6/6 语义标签、
24 个去重二维墙段与 4 处门洞。

### C. USD 碰撞 → 物理材质 → 结构验收门

```powershell
python -m building2sim.cli collision --model ..\examples\demo_output\10_enriched.json `
  --out ..\examples\demo_output\15_collision.usda `
  --report ..\examples\demo_output\15_collision_report.json
python -m building2sim.cli physics --usd ..\examples\demo_output\15_collision.usda `
  --out ..\examples\demo_output\16_physics.usda `
  --report ..\examples\demo_output\16_physics_report.json
python -m building2sim.cli usd-verify --usd ..\examples\demo_output\16_physics.usda `
  --out ..\examples\demo_output\17_usd_verify.json --require-physics-material
```

能得到：6 个地板 + 24 个墙片 = 30 个 `UsdPhysics.CollisionAPI` 碰撞体、4 处门洞；
30/30 个碰撞体绑定同一个物理材质；T12 返回 exit 0。物理参数是
`default_assumed`（非实测），也没有创建动态刚体、质量/惯性或 USD Semantics。

### D. T11 PNG → 房间区域

```powershell
python -m building2sim.cli ocrlayout --image fixtures/plan_sample.png `
  --pixels-per-meter 100 --out ..\examples\demo_output\20_plan2d.json `
  --model-out ..\examples\demo_output\20_plan_model.json
```

能从 600×400 的合成清晰线条图得到 3 个封闭房间（面积约 3.91 / 7.98 / 3.91 m²）。
它不做文字 OCR，也不识别门、窗、楼梯或电梯，且尺度必须显式提供。

## 3. 直接看证明材料

- [portfolio.html](gallery/portfolio.html)：可在浏览器打开的四集视频作品集，带四张证明图入口。
- [PORTFOLIO.md](gallery/PORTFOLIO.md)：四集视频/封面索引与每集说明。
- [01_topology_and_gate.png](gallery/01_topology_and_gate.png)：2 层 6 房间颜色语义、门点、竖向连接；同时展示“合成样例 PASS、公开 IFC REJECT(exit 2)”。
- [02_wallcut_usd_physics.png](gallery/02_wallcut_usd_physics.png)：真实墙段开门洞与 30 个 USD 碰撞体/材质绑定证据。
- [03_plan_image_to_rooms.png](gallery/03_plan_image_to_rooms.png)：PNG 输入与真实提取出的 3 个房间叠加。
- [04_pipeline_dashboard.png](gallery/04_pipeline_dashboard.png)：15 步实际执行退出码、耗时与产物数量。
- `tutorial-01-topology.mp4` … `tutorial-04-reproducible-delivery.mp4`：每集 12 秒、1280×720、30fps；背景为依据 demo 数据绘制的等距示意，**不是 Unreal 截图**。
- [run_logs.txt](demo_output/run_logs.txt) 与 [run_manifest.json](demo_output/run_manifest.json)：重放命令、退出码、耗时、产物大小和 SHA-256。

所有教程里的数字由真实输出文件读取；教程图/视频也写明“未做 OCR / 未在 Isaac 运行 /
不是标准符合性证书”等范围，不把首个切片说成完成品。

## 4. 有什么用途可以展示

| 展示场景 | 可操作的证明 | 价值 |
|---|---|---|
| BIM / 数字孪生数据接入 | IFC → 楼层计数 → BuildingModel → 质检 | 先识别不可靠数据并阻断，而不是把坏模型传给仿真 |
| 室内机器人与具身智能仿真 | 拓扑 + 语义 + 墙段 → USD 碰撞/材质 | 快速把平面资料变成可加载、可检查的仿真资产切片 |
| 平台集成 | 13 个独立 wheel/命令 + `run_manifest` | 每个工具可单独装、单独调用、嵌入其他管线 |
| 没有 IFC 的存量建筑 | 清晰平面图 → 房间多边形 → BuildingModel | 先得到可复核草稿，再人工补门/尺度（目前仅单层） |
| 质量与合规沟通 | exit code、报告中的 `unverified`、来源/参数来源 | 主动说清“已经证明什么、还没有证明什么” |
| 社区 / 教程 / 投标演示 | 四集短片、四张证明图、可重放脚本 | 让别人不是只听介绍，而是能自己运行得到同一结果 |

不能拿这套样例去宣称：真实客户建筑 20 栋通过率、标准符合性证书、Isaac/PhysX
实测通过、生产级消防或机器人安全。公开夹具和合成样例都不是客户基准。

## 5. 与 agentViewer 的关系

[build_agentviewer_scene.py](build_agentviewer_scene.py) 从真实 demo 输出生成了一个
agentViewer 项目 IR：两层楼板、24 面低墙、语义配色与楼梯示意共 42 个 prim。
[agentviewer_project.json](agentviewer_project.json) 已通过 agentViewer
`/api/validate`，并保存为项目 `b2s-building-tutorial`；
本机 agentViewer 页面在 <http://127.0.0.1:8777/>，
项目深链接为 <http://127.0.0.1:8777/?project=b2s-building-tutorial>。

本次对 `agentviewer_render` 的调用被环境拒绝，所以**没有伪造 UE 渲染作品或已发布
Work 快照**；当前四集 MP4 是 building2sim 数据重建教程。恢复渲染授权后，可用
agentViewer 的 PIE 录制同一项目，再按四集脚本替换 UI 叠层并发布到作品库。

## 6. 复现失败的读取方式

- 先看 `run_manifest.json` 的 `all_ok` 与每步 `ok`；步骤 05 的 `expectedReturnCode=2` 说明负向门符合预期。
- 再看 `run_logs.txt` 里每个命令的 stdout/stderr。
- 最后看 `17_usd_verify.json` 的 `unverified`、`11_validation.json` 的 `unverified`、`15_collision_report.json` 的 `unverified`，这些是尚未完成的能力清单，不是隐藏字段。
