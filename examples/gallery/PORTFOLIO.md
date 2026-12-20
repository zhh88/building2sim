# building2sim 教程作品集（本地生成）

> 视频为 1280×720 / 30 fps / 12 秒，背景是依据真实 demo 输出绘制的等距数据重建视图，**不是 Unreal 截图**。
> 每个数字均来自 `examples/demo_output/`；限制与未验证项写在画面和报告中。

## 01 · 拓扑：每条边有证据，失败有退出码

[![01 · 拓扑：每条边有证据，失败有退出码](tutorial-01-topology.png)](tutorial-01-topology.mp4)

▶ [MP4 视频（12 秒）](tutorial-01-topology.mp4) · [封面 PNG](tutorial-01-topology.png)

building2sim 教程 01：两层、六房间、四扇门、一条楼梯连接；样例 PASS，公开 IFC 样例被质量门 REJECT（exit 2）；摘要计数等于实际 GML。所有数字来自 examples/demo_output 的真实执行。

## 02 · 语义、门洞与图像入口：保留“不知道”

[![02 · 语义、门洞与图像入口：保留“不知道”](tutorial-02-semantic-wallcut-image.png)](tutorial-02-semantic-wallcut-image.mp4)

▶ [MP4 视频（12 秒）](tutorial-02-semantic-wallcut-image.mp4) · [封面 PNG](tutorial-02-semantic-wallcut-image.png)

building2sim 教程 02：T9 六房间全部有来源、unknown 可保留、显式 GUID 覆盖；T3 24 个去重墙段与 4 处门洞；T11 从 600×400 合成线条图提取 3 个房间。无文字 OCR、无门楼梯识别。

## 03 · 从平面到 USD：碰撞、材质、结构门

[![03 · 从平面到 USD：碰撞、材质、结构门](tutorial-03-usd-collision-physics.png)](tutorial-03-usd-collision-physics.mp4)

▶ [MP4 视频（12 秒）](tutorial-03-usd-collision-physics.mp4) · [封面 PNG](tutorial-03-usd-collision-physics.png)

building2sim 教程 03：T10 生成 30 个静态碰撞体（6 地板 + 24 墙片 + 4 处门洞）；T8 把 30/30 碰撞体绑定到物理材质（参数为默认假设）；T12 严格 USD 结构门通过但未在 Isaac/PhysX 运行。

## 04 · 可复现交付：13 个工具、真实文件、可追踪限制

[![04 · 可复现交付：13 个工具、真实文件、可追踪限制](tutorial-04-reproducible-delivery.png)](tutorial-04-reproducible-delivery.mp4)

▶ [MP4 视频（12 秒）](tutorial-04-reproducible-delivery.mp4) · [封面 PNG](tutorial-04-reproducible-delivery.png)

building2sim 教程 04：一条命令完成 15 步真实运行；13 个工具 ID 均有独立发行包，35 项测试、15 个隔离环境、16 个发行物；负向测试与未验证范围留下可审计记录。
