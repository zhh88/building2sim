# building2sim

将真实建筑资料转换为带楼层拓扑、垂直交通、语义与物理属性的多层可导航仿真
环境。当前公开的是 **0.2.0 技术预览**：13 个工具 ID 均有独立发行包，核心拓扑
与失败路径有回归测试；T3/T8/T10/T11/T12 是明确标注范围的首个切片，真实建筑
基准、商业试点与完整引擎验收仍在等待外部输入。

T0–T12 已拆为 13 个独立工具发行包，共享
`building2sim-core` 与可选的 `building2sim-ifc`，并在全新虚拟环境中逐个验证。
兼容总包 `building2sim` 保留原有入口：默认依赖纯 Python 包，`[ifc]` extra
引入 IFC 侧五个发行包。

- 快速开始、命令状态和质量边界：[tools_src/README.md](tools_src/README.md)
- **完整示例、证明图与四集教程视频：[examples/README.md](examples/README.md) / [作品集 HTML](examples/gallery/portfolio.html)**
- **免费接入体检入口（本地预览）：<http://127.0.0.1:8799/lead/>** · 启动方式见 [examples/lead/README.md](examples/lead/README.md)
- 一键重放：`python examples/run_complete_demo.py`
- 13 个工具的共同发布门槛与逐项验收证据：[docs/TOOL_ACCEPTANCE.md](docs/TOOL_ACCEPTANCE.md)
- 本轮测试、独立安装与发行包哈希：[docs/RELEASE_VERIFICATION.md](docs/RELEASE_VERIFICATION.md)
- 开源范围与商业边界：[OPEN_SOURCE_SCOPE.md](OPEN_SOURCE_SCOPE.md)
- 许可证：[LICENSE](LICENSE)（Apache-2.0）
- 商标与官方发行身份：[TRADEMARKS.md](TRADEMARKS.md)
- 贡献与授权：[CONTRIBUTING.md](CONTRIBUTING.md)、[CLA.md](CLA.md)
- 第三方样例与依赖：[THIRD_PARTY.md](THIRD_PARTY.md)

本仓库不包含客户原始资料、人工真值、私有留出基准或商业计划。
