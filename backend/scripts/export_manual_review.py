"""导出主机设备定价模型「人工核对清单」，只读。

按当前设备库与计价引擎实时汇总需要人工核对或校验的数据，每类一张表，黄色列供填写核对结论：
需人工定价、底座推算待校准、代际未核实、规格缺失或可疑、新价与原价悬殊、推算 / 待定价格项、
锚点估算与现值差异、采集遗留人工项、生命周期与三方维保待核。

    venv/bin/python scripts/export_manual_review.py [--out 文件.xlsx]
"""
from __future__ import annotations

import argparse
import math
import re
import statistics
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from openpyxl import Workbook, load_workbook  # noqa: E402
from openpyxl.styles import Alignment, Font, PatternFill  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import (  # noqa: E402
    ServerDevice, ServerPricingParam, ServerPricingPart, ServerPricingTemplate,
)
from app.routers.server_pricing import build_context  # noqa: E402
from app.server_pricing import anchoring  # noqa: E402
from app.server_pricing.engine import GEN_UNVERIFIED, NO_CPU_CLASSES, NOT_APPLICABLE_CLASSES  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
PACK = ROOT / "pilot" / "采集任务_20261118"
LIFECYCLE = PACK / "3_生命周期与第三方维保采集_结果_2026-11-18.xlsx"
DEFAULT_OUT = ROOT / "pilot" / "人工核对" / f"主机设备定价_人工核对清单_{date.today():%Y%m%d}.xlsx"
HEAD = PatternFill("solid", fgColor="D9E1F2")
INPUT = PatternFill("solid", fgColor="FFF2CC")
CHECK_COLS = ["核对结论（待填）", "正确值 / 人工价（待填）", "依据链接或说明（待填）", "核对人（待填）"]
# 原整机价不作基准（D-065），只列极端偏离
DEV_EXTREME = 5.0
ESTIMATE = re.compile(r"推算|占位|待采集|待校准|粗估|估算|估价")
DEV_OPEN = "待核：查规格 / 模板"
ACCEL_TEMPLATE = re.compile(r"^T-(GPU|HGX|NPU)")


def deviation_cause(d, ratio: float) -> str:
    tid = d.template_id or ""
    if tid.startswith("T-MINI-") and "-NEW" not in tid and "HMC" not in tid and "-FT-" not in tid:
        return "已按上市价重标（2026-11-21），原价不是上市价"
    if ACCEL_TEMPLATE.match(tid) and ratio < 1:
        return "原价含 GPU / 加速卡，整机价不含（按 GPU 价格表另计）"
    if tid.startswith(("T-CH-", "T-JBOD")) and ratio < 1:
        return "原价可能含刀片 / 节点，机箱价只算空箱"
    if "模板错误修正（2026-11-21）" in (d.correction_note or ""):
        return "已按原厂规格修正模板（2026-11-21）"
    return DEV_OPEN

# 已由用户拍板、不再列入锚点估算差异的参数
ANCHOR_DECIDED = {"B_2U": "2026-11-21 用户确认保持 18,500，不按 12 组成交样本下调"}

# 采集复核留下、写库脚本未处理的项（复核意见 2026-11-21）
LEFTOVERS = [
    ("采集包 4", 1164, "EX4252 Gen2 Compute Blade", "采集按单节点 2 路 / 24 槽，库内按整刀 4 路 / 96 槽；无 T-BL-2S-D5 模板，未写",
     "确认计价口径（单节点还是整刀），必要时建 T-BL-2S-D5"),
    ("采集包 4", 1435, "R100 G2", "采集结论「型号不存在」（新华三仅有 UIS R100 G2 文档）", "确认是否删除或改名"),
    ("采集包 4", 230, "IPU-M2000", "代际「其他」：4 颗 Graphcore Colossus GC200 IPU", "确认代际与计价方式（专用加速设备？）"),
    ("采集包 4", 902, "ALPHA XP900", "采集结论非服务器（AlphaStation 工作站），库内归小型机模型", "确认是否移出小型机改工控机"),
    ("采集包 4", 2456, "HC10", "采集结论非服务器（BladeCenter 工作站刀片），机箱家族脚本按刀片维护", "确认是否改工控机"),
    ("采集包 4", 2014, "ACP-1320", "采集结论机箱，库内为工控机", "确认类别"),
    ("采集包 4", 2016, "IPC-610L", "采集结论机箱，库内为工控机", "确认类别"),
    ("采集包 4", 2018, "IPC-810E", "采集结论机箱，库内为工控机", "确认类别"),
    ("采集包 4", 2019, "IPC-820", "采集结论机箱，库内为工控机", "确认类别"),
    ("采集包 3", 2461, "UCS 5108", "两份停产公告按供电 PID 区分（EOL15630 AC2 / EOL15461 DC2），未填日期", "按库内配置选公告"),
    ("采集包 3", 2462, "UCS 5108刀箱", "同上", "按库内配置选公告"),
    ("采集包 3", None, "HPE 36 台", "限制原因由「管理软件许可绑定」改为「固件或补丁需原厂授权」（Gen8 起 SPP 需保修或合同）",
     "抽查确认；清单见「生命周期与三方维保待核」表三方维保说明含「采集原填」的行"),
    ("采集包 3", None, "IBM 4 台（2453 / 2455 / 2456 / 2518）", "C 级 EOSL 汇总，未抄厂商原文日期名称", "补抄汇总页字段名"),
    ("GRACE 代际", None, "P_GH200_USD", "GH200 超级芯片按 3.5 万美元占位（含 H100 与 LPDDR5X），影响 ARS-221GL-NHIR / ARS-111GL-NHR-LCC",
     "采集 GH200 整机或模块成交价后改参数"),
    ("D-065", None, "小型机无上市价样本的代际",
     "安腾 9700、UltraSPARC III、T1 / T2 / T4、SPARC64 V / VII、Alpha、Cell、容错机仍为二手推算；平台系数和中端 / 高端倍数未改",
     "有样本后补上市价；平台系数另行校准"),
]


def style(ws, headers, widths, inputs=()):
    ws.append(headers)
    for c, h in enumerate(headers, start=1):
        cell = ws.cell(1, c)
        cell.font = Font(bold=True)
        cell.fill = INPUT if h in inputs else HEAD
        cell.alignment = Alignment(wrap_text=True, vertical="center")
    for c, w in enumerate(widths, start=1):
        ws.column_dimensions[ws.cell(1, c).column_letter].width = w
    ws.freeze_panes = "C2"
    ws.auto_filter.ref = f"A1:{ws.cell(1, len(headers)).column_letter}1"


def sheet(wb, title, headers, rows, widths, with_check=True):
    ws = wb.create_sheet(title)
    hs = headers + (CHECK_COLS if with_check else [])
    style(ws, hs, widths + ([18, 18, 30, 10] if with_check else []), inputs=CHECK_COLS)
    for r in rows:
        ws.append(list(r) + ([None] * len(CHECK_COLS) if with_check else []))
    return len(rows)


def dev_cols(d, res):
    return [d.id, d.standard_id, d.manufacturer, d.series, d.model, d.machine_class, d.template_id, d.generation,
            d.tier, res.get("reference_price"), res.get("confidence")]


DEV_HEAD = ["ID", "标准ID", "厂商", "系列", "型号", "机型类别", "模板", "代际", "档次", "整机参考价", "可信等级"]
DEV_W = [7, 14, 16, 14, 28, 14, 18, 8, 6, 12, 8]


def lifecycle_status() -> dict[int, str]:
    if not LIFECYCLE.exists():
        return {}
    rows = list(load_workbook(LIFECYCLE, read_only=True)["采集清单"].iter_rows(values_only=True))
    head = rows[0]
    return {int(r[0]): dict(zip(head, r)).get("采集状态") for r in rows[1:] if r and str(r[0]).isdigit()}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()
    db = SessionLocal()
    ctx = build_context(db)
    devices = db.query(ServerDevice).order_by(ServerDevice.id).all()
    res = {d.id: ctx.compute_device(d) for d in devices}
    by_price = sorted(devices, key=lambda d: -(res[d.id].get("reference_price") or d.original_price or 0))
    wb = Workbook()
    summary = wb.active
    summary.title = "汇总说明"
    counts = []

    rows = [dev_cols(d, res[d.id])[:9] + [d.original_price, res[d.id].get("price_basis"),
                                           "不属于服务器定价范围：确认类别；专属模型待建：给参考价或建模型"]
            for d in by_price if res[d.id].get("price_status") == "需人工定价"]
    counts.append(("需人工定价", sheet(wb, "需人工定价", DEV_HEAD[:9] + ["原整机价", "原因", "核对要点"], rows,
                                       DEV_W[:9] + [12, 34, 40]),
                   "引擎不自动计价的设备（工控机、机框、专用加速设备等），需人工给价或确认类别"))

    groups = defaultdict(list)
    for d in devices:
        if any("底座参数为推算值" in str(w) for w in res[d.id].get("warnings") or []):
            groups[d.template_id].append(d)
    tpls = {t.template_id: t for t in db.query(ServerPricingTemplate)}
    rows = []
    for tid, ds in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        t = tpls.get(tid)
        prices = [res[d.id]["reference_price"] for d in ds if res[d.id].get("reference_price")]
        root = anchoring.root_param(ctx, tid)[0]
        rows.append([tid, t.form if t else None, len(ds), round(statistics.median(prices)) if prices else None,
                     round(sum(prices)) if prices else None, t.base_formula if t else None, root,
                     (t.evidence or "") if t else None, "；".join(d.model for d in ds[:6])])
    counts.append(("底座推算待校准", sheet(wb, "底座推算待校准",
                                          ["模板", "形态", "设备数", "参考价中位", "参考价合计", "底座公式", "根参数",
                                           "模板依据", "型号示例"], rows, [24, 12, 8, 12, 14, 30, 14, 16, 60]),
                   "模板底座价是推算值（小型机、机箱、扩展柜等），按模板采集真实价校准"))

    rows = []
    for d in by_price:
        cls = (d.machine_class or "").strip()
        if d.generation_basis == GEN_UNVERIFIED and cls not in NOT_APPLICABLE_CLASSES | NO_CPU_CLASSES:
            rows.append(dev_cols(d, res[d.id]) + [d.alias, d.source_url, "查原厂规格确认处理器代际"])
    counts.append(("代际未核实", sheet(wb, "代际未核实", DEV_HEAD + ["别名", "依据链接", "核对要点"], rows,
                                     DEV_W + [20, 30, 24]),
                   "代际是建库默认推定、没有规格或官方依据，可信等级为 D"))

    rows = []
    for d in by_price:
        r = res[d.id]
        cls = (d.machine_class or "").strip()
        if r.get("price_status") != "已计价" or cls in NO_CPU_CLASSES:
            continue
        miss = [lbl for attr, lbl in (("memory_slots", "内存槽"), ("max_drives", "盘位"), ("rack_units", "高度U"))
                if getattr(d, attr) is None and not (attr == "rack_units" and not (d.template_id or "").startswith("T-R"))]
        odd = [str(w) for w in r.get("warnings") or [] if "规格可疑" in str(w) or "超出规格" in str(w)]
        if miss or odd:
            rows.append(dev_cols(d, r) + [d.cpu_sockets, d.memory_slots, d.max_drives, d.rack_units,
                                          "、".join(miss) or None, "；".join(odd) or None])
    counts.append(("规格缺失或可疑", sheet(wb, "规格缺失或可疑",
                                          DEV_HEAD + ["路数", "内存槽", "盘位", "高度U", "缺失字段", "可疑提示"], rows,
                                          DEV_W + [6, 7, 6, 6, 16, 30]),
                   "已计价设备缺内存槽 / 盘位 / 高度，或规格与配置矛盾；缺失时按模板默认计"))

    rows = []
    for d in devices:
        r = res[d.id]
        ratio = r.get("corrected_ratio")
        if ratio and (ratio > DEV_EXTREME or ratio < 1 / DEV_EXTREME):
            rows.append(dev_cols(d, r) + [d.original_price, round(ratio, 3), "偏高" if ratio > 1 else "偏低",
                                          d.date_basis, deviation_cause(d, ratio),
                                          "新价与原整机价悬殊：确认规格 / 模板是否正确（原价不作基准）"])
    rows.sort(key=lambda x: (x[15] != DEV_OPEN, -abs(math.log(x[12] or 1))))
    counts.append(("新价与原价悬殊", sheet(wb, "新价与原价悬殊",
                                          DEV_HEAD + ["原整机价", "新价 ÷ 原价", "提示", "日期依据", "成因判断", "核对要点"], rows,
                                          DEV_W + [12, 10, 6, 16, 30, 40]),
                   f"新价 ÷ 原整机价超过 {DEV_EXTREME:g} 倍或低于 1/{DEV_EXTREME:g}（全库中位 1.38）；"
                   f"「成因判断」为口径差异或已修正的只作参考，「{DEV_OPEN}」排在前面"))

    rows = []
    for p in db.query(ServerPricingParam).filter(ServerPricingParam.is_section.is_(False)).order_by(ServerPricingParam.sort_order):
        if ESTIMATE.search(f"{p.note or ''}{p.section or ''}{p.label or ''}"):
            val = ctx.symbol(p.name) if p.name else None
            rows.append(["参数", p.name, p.label, p.section, val, p.formula, None, p.note])
    for p in db.query(ServerPricingPart).order_by(ServerPricingPart.sort_order):
        if (p.price_nature or "") in ("推算", "待定") or ESTIMATE.search(p.price_source or ""):
            rows.append(["部件", p.pn, p.description, p.part_class, ctx.part_price(p.pn), p.price_formula,
                         p.price_nature, p.price_source])
    counts.append(("推算与待定价格", sheet(wb, "推算与待定价格", ["类型", "名称 / PN", "说明", "分组 / 类别", "当前值",
                                                                "公式", "报价性质", "依据 / 备注"], rows,
                                          [6, 18, 30, 22, 12, 30, 8, 60]),
                   "命名参数与部件中性质为推算 / 待定、或依据写明推算 / 占位 / 待采集的价格"))

    rows = []
    try:
        est = anchoring.estimate(db, build_context(db))
        for p in anchoring._proposals(ctx, est):
            if p["name"] in ANCHOR_DECIDED:
                continue
            cur, new = p["current"], p["proposed"]
            rows.append([p["name"], cur, new, p["delta"], round(new / cur, 3) if cur else None, p["basis"]])
    except Exception as exc:  # noqa: BLE001
        rows.append(["（估算失败）", None, None, None, None, str(exc)])
    counts.append(("锚点估算差异", sheet(wb, "锚点估算差异", ["参数", "当前值", "样本估算值", "差额", "估算 ÷ 当前", "估算依据"],
                                        rows, [12, 12, 12, 10, 10, 80]),
                   "按成交 / 公布价样本估算的底座与国产 CPU 价与当前值的差异（此前选择忽略，需人工判断是否采纳）"))

    by_id = {d.id: d for d in devices}
    rows = [[src, i, by_id[i].model if i in by_id else m, why, todo] for src, i, m, why, todo in LEFTOVERS]
    counts.append(("采集遗留人工项", sheet(wb, "采集遗留人工项", ["来源", "ID", "型号 / 项", "情况", "需要确认"], rows,
                                          [10, 7, 28, 70, 40]),
                   "采集复核中未自动写库、需人工判断的个案"))

    pack3 = lifecycle_status()
    rows = []
    for d in by_price:
        r = res[d.id]
        if r.get("lifecycle_status") == "待核（日期推算）" or (d.third_party or "") == "待核":
            rows.append(dev_cols(d, r) + [d.release_date, d.eos_date, d.eosl_date, d.date_basis, r.get("lifecycle_status"),
                                          r.get("lifecycle_hint"), d.third_party, d.third_party_note,
                                          pack3.get(d.id) or "不在清单"])
    counts.append(("生命周期与三方维保待核", sheet(wb, "生命周期与三方维保待核",
                                               DEV_HEAD + ["上市", "停售", "停保", "日期依据", "生命周期", "推算提示",
                                                           "三方维保", "三方维保说明", "采集包 3 状态"], rows,
                                               DEV_W + [10, 11, 11, 30, 14, 10, 8, 40, 10]),
                   "停售 / 停保仍为代际推算，或三方维保待核；采集包 3 下一批交付后重跑写库脚本可减少"))

    style(summary, ["工作表", "条数", "内容", "怎么核对"], [22, 8, 70, 50])
    for name, n, desc in counts:
        summary.append([name, n, desc, "在黄色列填核对结论、正确值与依据，交回后按 ID 回填"])
    summary.append([])
    summary.append(["生成时间", None, f"{date.today():%Y-%m-%d}，按当前设备库与计价引擎实时导出"])
    summary.append(["设备总数", len(devices), f"已计价 {sum(1 for r in res.values() if r.get('price_status') == '已计价')}，"
                                            f"可信等级 C {sum(1 for r in res.values() if r.get('confidence') == 'C')}，"
                                            f"D {sum(1 for r in res.values() if r.get('confidence') == 'D')}"])
    args.out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(args.out)
    for name, n, _ in counts:
        print(f"{name}：{n}")
    print(f"→ {args.out}")
    db.close()


if __name__ == "__main__":
    main()
