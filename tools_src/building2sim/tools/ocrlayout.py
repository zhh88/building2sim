"""
T11 · ocrlayout — 疏散图 OCR → 2D 布局（L0 免费启动源）

真实问题：没有 IFC 时，用法律强制张贴的消防疏散平面图起步，
提取房间/门/楼梯的 2D 拓扑（IndoorGML 导航图的零成本起点）。

真实实现管线（需 OpenCV + 轻量 OCR）：
  1. 图像预处理：灰度 / 去噪 / 二值化 / 透视校正
  2. 房间轮廓分割：轮廓提取 + 多边形简化
  3. 图例识别：楼梯 / 电梯图标模板匹配 + 文字 OCR（楼层号、房间名）
  4. 拓扑组装：门点位落在两房间公共边界 → 邻接

为保持"可独立运行、可测试"，本模块提供两种入口：
  - --image 真实图片（需安装 opencv-python + pytesseract，真实管线占位）
  - --json  直接读入已矢量化好的 2D 布局 JSON（用于测试 / 无图场景）

输出：plan2d.json —— {floor, rooms[], doors[], stairs[]}（与 BuildingModel 同构）
"""
from __future__ import annotations
import json
from typing import Dict, Any


def from_json(layout: Dict[str, Any]) -> Dict[str, Any]:
    """把已矢量化的 2D 布局规整成标准 plan2d 结构。"""
    return {
        "floor": layout.get("floor", "L0"),
        "rooms": layout.get("rooms", []),
        "doors": layout.get("doors", []),
        "stairs": layout.get("stairs", []),
    }


def from_image(image_path: str, out_path: str) -> Dict[str, Any]:
    """真实 CV 管线入口（基石版占位，需 opencv-python + pytesseract）。"""
    try:
        import cv2  # noqa: F401
    except Exception:
        raise RuntimeError("真实图片管线需安装: pip install opencv-python pytesseract")
    # TODO: 实现预处理→分割→OCR→拓扑组装（见模块 docstring 四步）
    raise NotImplementedError("from_image 的 CV 实现为后续里程碑，先用 --json 入口验证流程")


def main_cli(args) -> None:
    if args.json:
        with open(args.json, "r", encoding="utf-8") as f:
            layout = json.load(f)
        result = from_json(layout)
    elif args.image:
        result = from_image(args.image, args.out)
    else:
        raise SystemExit("需提供 --image 或 --json 之一")
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(f"[ocrlayout] 2D 布局 → {args.out} "
          f"({len(result['rooms'])} 房间 / {len(result['doors'])} 门 / {len(result['stairs'])} 楼梯)")
