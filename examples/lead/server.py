#!/usr/bin/env python
# SPDX-License-Identifier: Apache-2.0
"""Local preview server for the building2sim free-intake landing page.

Only the Python standard library is used. Submissions are stored as JSON Lines
inside examples/lead/data/submissions.jsonl; the directory is git-ignored.
This is a local preview, not a public production endpoint (there is no login,
rate limiting, email notification or hosted database).
"""
from __future__ import annotations

import argparse
import json
import mimetypes
import re
import secrets
import threading
from datetime import datetime, timedelta, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

LEAD_DIR = Path(__file__).resolve().parent
EXAMPLES_DIR = LEAD_DIR.parent
DEFAULT_DATA_DIR = LEAD_DIR / "data"
MAX_BODY = 32 * 1024
DATA_LOCK = threading.Lock()

DATA_SOURCES = {
    "ifc": "IFC / Revit 导出的 IFC",
    "plan_png": "清晰的平面图图片（PNG/JPG）",
    "pointcloud": "点云 / 激光扫描",
    "mixed": "多种资料混合",
    "other": "还没有确定 / 其他",
}
TARGET_SIMS = {
    "isaac": "NVIDIA Isaac Sim",
    "ue": "Unreal Engine",
    "unity": "Unity",
    "other": "其他仿真器 / 自研",
    "undecided": "还没确定",
}
COUNTS = {"1": "1 栋", "2-5": "2–5 栋", "6+": "6 栋以上", "unknown": "尚未确定"}
BLOCKERS = {
    "topology": "楼层 / 房间 / 门 / 竖向拓扑",
    "semantics": "语义与命名",
    "collision": "碰撞与物理参数",
    "data": "不知道从哪种资料开始",
    "unknown": "还不确定，需要一起梳理",
}


def _now_iso() -> str:
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds")


def _clean_text(value: object, limit: int) -> str:
    if not isinstance(value, str):
        return ""
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", value).strip()[:limit]


def validate_submission(payload: object) -> tuple[dict, list[str]]:
    if not isinstance(payload, dict):
        return {}, ["提交内容必须是 JSON 对象"]
    errors: list[str] = []
    if str(payload.get("website") or "").strip():
        errors.append("提交被拒绝")
    name = _clean_text(payload.get("name"), 80)
    contact = _clean_text(payload.get("contact"), 160)
    if len(name) < 2:
        errors.append("请填写称呼或团队名称（至少 2 个字符）")
    if len(contact) < 3:
        errors.append("请填写可联系的邮箱或微信")
    data_source = str(payload.get("dataSource") or "")
    if data_source not in DATA_SOURCES:
        errors.append("请选择建筑资料类型")
    target_sim = str(payload.get("targetSim") or "")
    if target_sim not in TARGET_SIMS:
        errors.append("请选择目标仿真器")
    count = str(payload.get("buildingCount") or "")
    if count not in COUNTS:
        errors.append("请选择建筑数量")
    blocker = str(payload.get("blocker") or "")
    if blocker not in BLOCKERS:
        errors.append("请选择当前最想解决的问题")
    if payload.get("consent") is not True:
        errors.append("请确认同意仅就本次接入咨询联系你")
    note = _clean_text(payload.get("note"), 600)
    return {
        "name": name,
        "contact": contact,
        "dataSource": data_source,
        "targetSim": target_sim,
        "buildingCount": count,
        "blocker": blocker,
        "note": note,
        "consent": True,
    }, errors


def assess(payload: dict) -> dict:
    """Deterministic rule-based first-pass assessment from the current scope."""
    ds = payload["dataSource"]
    sim = payload["targetSim"]
    blocker = payload["blocker"]
    ds_label = DATA_SOURCES[ds]
    sim_label = TARGET_SIMS[sim]
    rows: list[dict[str, str]] = []

    if ds == "ifc":
        rows.append({"label": "数据读取", "status": "可进入初筛", "tone": "good",
                     "detail": "有 IFC 读取、楼层/空间/竖向线索与公开 IFC 夹具；真实文件仍需逐栋核对。"})
        rows.append({"label": "楼层 / 门 / 竖向拓扑", "status": "可做可复现验证", "tone": "good",
                     "detail": "合成样例 4 边、1 竖向连接通过；公开 IFC 样例因不连通被质量门以 exit 2 拒绝，不会假通过。"})
        fit = "可进入免费初筛"
        primary_gap = "IFC 可以初筛，但房间轮廓目前是几何包围盒近似，且真实文件可能出现空间未挂楼层、门边不连通等问题。"
    elif ds == "plan_png":
        rows.append({"label": "数据读取", "status": "仅首个切片", "tone": "warn",
                     "detail": "只支持清晰线条图的封闭房间区域提取；需要显式 pixels-per-meter。"})
        rows.append({"label": "楼层 / 门 / 竖向拓扑", "status": "需人工补齐", "tone": "warn",
                     "detail": "当前没有文字 OCR、门/窗/楼梯/电梯识别和多层拼接；需要人工补拓扑。"})
        fit = "适合先做单层初稿"
        primary_gap = "PNG 路线目前只能做清晰单层图的房间区域草稿；门、窗、楼梯、语义命名和尺度都需要人工补齐。"
    elif ds == "pointcloud":
        rows.append({"label": "数据读取", "status": "当前不支持", "tone": "bad",
                     "detail": "当前公开版本没有点云/激光扫描读取管线，不能承诺自动处理。"})
        rows.append({"label": "楼层 / 门 / 竖向拓扑", "status": "需先转为结构化数据", "tone": "bad",
                     "detail": "建议先把点云整理为 IFC/BuildingModel 或可复核平面，再进入体检。"})
        fit = "当前适配度低"
        primary_gap = "当前公开版本没有点云读取器；第一步要先确认谁能把扫描资料整理成可核验的结构化模型。"
    elif ds == "mixed":
        rows.append({"label": "数据读取", "status": "需人工确认主源", "tone": "warn",
                     "detail": "当前最成熟的路径是 IFC 和清晰平面 PNG；混源需要先对齐主数据和坐标系。"})
        rows.append({"label": "楼层 / 门 / 竖向拓扑", "status": "按主源决定", "tone": "warn",
                     "detail": "多来源不一致时不能直接自动合并；先做数据清单与冲突检查。"})
        fit = "需先人工确认"
        primary_gap = "资料混合时缺的不是转换命令，而是主数据源、坐标系和冲突处理规则；需要先做一次 30 分钟数据访谈。"
    else:
        rows.append({"label": "数据读取", "status": "尚未形成输入", "tone": "warn",
                     "detail": "如果还没有确定的建筑资料，建议先梳理现有资料清单，再选择试点范围。"})
        rows.append({"label": "楼层 / 门 / 竖向拓扑", "status": "待确定", "tone": "warn",
                     "detail": "没有确定的数据源，无法可靠估计拓扑步骤。"})
        fit = "先梳理资料"
        primary_gap = "当前最需要确定的是数据源和授权边界；在没有一栋可用建筑前，不宜讨论自动转换承诺。"

    rows.extend([
        {"label": "房间语义", "status": "规则初稿", "tone": "warn",
         "detail": "中/英/德规则分类，保留 source、显式覆盖和 unknown；不是感知模型，也没有校准置信度，需人工确认。"},
        {"label": "墙段 / 门洞", "status": "二维区间切片", "tone": "warn",
         "detail": "24 个去重墙段、4 处门洞可复现；不是 OpenCASCADE 三维布尔，也没有墙体实体/厚度/高度。"},
        {"label": "USD 静态碰撞", "status": "可演示（结构层）", "tone": "good",
         "detail": "T10 写入静态地板/墙碰撞体，T12 可重开核对单位、碰撞体和材质；不等于 Isaac/PhysX 运行通过。"},
        {"label": "物理材质", "status": "参数可配置但非实测", "tone": "warn",
         "detail": "可写静/动摩擦和恢复系数并记录参数来源；默认值是 assumption，没有质量/惯性或现场标定。"},
        {"label": f"目标仿真器：{sim_label}", "status": "未完成运行时验收", "tone": "bad",
         "detail": "当前没有 Isaac Sim / PhysX 的实机通过记录；任何指向该目标的期望都要先过结构门与后续试点验收。"},
    ])

    scopes = {
        "topology": "1 栋授权多层建筑，先做楼层 / 门 / 竖向交通体检与负向门报告（2–3 周假设）",
        "semantics": "规则语义初稿 + 人工确认 + 不一致清单；不承诺自动语义真值",
        "collision": "静态 USD 碰撞代理 + 物理参数来源说明 + T12 结构门（先不做引擎运行时验收）",
        "data": "30 分钟数据接入访谈：确认可用建筑资料、主数据源、授权边界和首选试点",
        "unknown": "30 分钟数据接入访谈 + 1 栋楼的免费可行性初判",
    }
    next_materials = [
        "1 栋可授权或已脱敏建筑（优先 IFC；不要直接提交客户机密图纸）",
        f"目标仿真器与版本：{sim_label}",
        "当前流程、失败样例或期望输出（可选）",
        "验收指标，例如楼层/门边正确、人工耗时下降、USD 能否重开",
    ]
    return {
        "fit": fit,
        "rows": rows,
        "primaryGap": primary_gap,
        "recommendedScope": scopes[blocker],
        "nextMaterials": next_materials,
        "note": "以上是依据当前公开能力的规则初判，不是工程验收、交付承诺或报价。正式体检需另行确认数据授权和范围。",
    }


def create_ticket(payload: dict, data_dir: Path) -> dict:
    form, errors = validate_submission(payload)
    if errors:
        raise ValueError("；".join(errors))
    assessment = assess(form)
    now = datetime.now(timezone(timedelta(hours=8)))
    ticket_id = "B2S-" + now.strftime("%Y%m%d") + "-" + secrets.token_hex(3).upper()
    record = {
        "ticketId": ticket_id,
        "createdAt": now.isoformat(timespec="seconds"),
        "submission": form,
        "assessment": assessment,
    }
    data_dir.mkdir(parents=True, exist_ok=True)
    with DATA_LOCK:
        with (data_dir / "submissions.jsonl").open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")
    return {
        "ticketId": ticket_id,
        "createdAt": record["createdAt"],
        "disclaimer": "规则初判，不是工程验收、报价或交付承诺。",
        **assessment,
    }


class Handler(SimpleHTTPRequestHandler):
    server_version = "building2sim-lead/0.1"
    data_dir = DEFAULT_DATA_DIR
    examples_dir = EXAMPLES_DIR

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(self.examples_dir), **kwargs)

    def log_message(self, fmt, *args):
        # Keep local logs quiet; a preview server should not echo submitted data.
        pass

    def _json(self, code: int, payload: dict) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):  # noqa: N802
        path = urlparse(self.path).path
        if path == "/api/health":
            self._json(200, {"ok": True, "service": "building2sim-lead-preview"})
            return
        if path == "/":
            self.send_response(302)
            self.send_header("Location", "/lead/")
            self.end_headers()
            return
        if path == "/lead":
            self.send_response(302)
            self.send_header("Location", "/lead/")
            self.end_headers()
            return
        super().do_GET()

    def do_POST(self):  # noqa: N802
        path = urlparse(self.path).path
        if path != "/api/intake":
            self._json(404, {"ok": False, "error": "not found"})
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length <= 0 or length > MAX_BODY:
            self._json(400, {"ok": False, "error": "请求体大小不合法"})
            return
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._json(400, {"ok": False, "error": "请求不是合法 JSON"})
            return
        try:
            result = create_ticket(payload, self.data_dir)
        except ValueError as exc:
            self._json(400, {"ok": False, "error": str(exc)})
            return
        self._json(200, {"ok": True, **result})


def main() -> int:
    parser = argparse.ArgumentParser(description="Serve the building2sim free-intake preview")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8799)
    parser.add_argument("--data-dir", default=str(DEFAULT_DATA_DIR))
    args = parser.parse_args()
    Handler.data_dir = Path(args.data_dir).resolve()
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"free-intake preview: http://{args.host}:{args.port}/lead/")
    print(f"submissions: {Handler.data_dir / 'submissions.jsonl'}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
