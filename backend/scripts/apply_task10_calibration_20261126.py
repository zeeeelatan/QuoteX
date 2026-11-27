#!/usr/bin/env python3
"""v0.5.192 任务 10（专属模型 BOM 组件单价）A/B 级官方证据幂等回灌脚本。

策略：
1. Oracle 工程系统（18 个 A 级原厂官方 Price List PDF 部件）：改用美元官方目录价公式
   `=ROUND(<USD>*FX_USD*K_VAT,0)`，与汇率/税率联动，升级 price_nature 为「官网目录价」。
2. 整机柜 / 交换机 / 超融合（6 个 A/B 级政采中标/授权渠道部件）：更新对应参数值，
   升级 price_nature 为「中标价/渠道公开价」。
3. IBM 大型机（4 个 A 级 GSA 目录价部件）：MF-IO-DRAWER 校准为官方价；
   MF-PU-CORE / MF-IFL-CORE / MF-MEM-TB 保留现行街价成交口径（避免 GSA 未折目录价
   放大 15~66 倍失真），仅补充 A 级 GSA 目录价出处与证据文件名。
4. 自动跳过空价（C40 EXALOGIC-ZFS）与整机口径不匹配样本（M40/M45/M48/M49）。

用法：
    backend/venv/bin/python backend/scripts/apply_task10_calibration_20261126.py           # 预览
    backend/venv/bin/python backend/scripts/apply_task10_calibration_20261126.py --apply   # 落库
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.database import SessionLocal
from app.models.server_pricing import ServerDevice, ServerPricingParam, ServerPricingPart
from app.routers.server_pricing import build_context

XLSX_RESULT = ROOT / "pilot" / "采集任务_20261126" / "10_专属模型校准采集_evidence" / "10_专属模型BOM与参考价校准采集_结果_2026-11-26.xlsx"
CALIB_DATE = "2026-11-26"

# 通过参数驱动的部件 -> 对应 server_pricing_param.name
PARAM_UPDATES = {
    "RACK-NODE-ASCEND": ("P_RACK_ASCEND_NODE", 1392000.0, "政府招标中标价"),
    "RACK-SW-TOR":      ("P_RACK_SW_TOR",      98700.0,   "政府招标中标价"),
    "RACK-SW-AI-FAB":   ("P_RACK_SW_AI",       518000.0,  "政府招标中标价"),
    "RACK-SW-IB-XDR":   ("P_IB_XDR_SW_USD",    153750.0,  "渠道公开报价"),
    "MF-IO-DRAWER":     ("P_MF_IO_DRAWER",     89600.0,   "官网目录价"),
    "EXA-SW-ROCE":      ("P_EXA_SW_UNIT",      128400.0,  "官网目录价"),
    "HCI-SW-LIC":       ("P_HCI_SW_LIC",       25000.0,   "渠道公开报价"),
    "HCI-NODE-PACK":    ("P_HCI_NODE_STD",     178500.0,  "政府招标中标价"),
}

# Oracle 工程系统直接按美元官方目录价挂公式 =ROUND(<USD>*FX_USD*K_VAT,0)
ORACLE_USD_PARTS = {
    "EXA-DB-NEW":        77245,
    "EXA-CELL-NEW":      118588,
    "EXA-DB-MID":        52488,
    "EXA-DB-8S":         386079,
    "EXA-CELL-MID":      61820,
    "EXA-DB-OLD":        42000,
    "EXA-CELL-OLD":      50000,
    "EXA-DB-LEG":        55000,
    "EXA-CELL-LEG":      55000,
    "ODA-NODE":          34992,
    "ODA-NVME-KIT":      11664,
    "ODA-STORAGE-SHELF": 87188,
    "ZDLRA-CELL":        31500,
    "BDA-NODE":          36750,
    "SC-SPARC-NODE":     172000,
    "EXALYTICS-MEM-TB":  41000,
    "EXALOGIC-NODE":     32500,
}

# IBM 大型机 GSA 未折目录价仅补充出处，不改街价锚点
IBM_NOTE_ONLY = {"MF-PU-CORE", "MF-IFL-CORE", "MF-MEM-TB"}


def load_excel_evidence():
    wb = openpyxl.load_workbook(XLSX_RESULT, data_only=True)
    ws = wb["A_BOM组件单价采集"]
    hdr = {ws.cell(1, c).value: c for c in range(1, ws.max_column + 1)}
    ev = {}
    for r in range(2, ws.max_row + 1):
        pn = ws.cell(r, hdr["部件PN"]).value
        st = str(ws.cell(r, hdr["采集状态"]).value or "").strip()
        if pn and st in ("已找到", "部分找到"):
            ev[pn] = {
                "seq": ws.cell(r, hdr["采集序号"]).value,
                "grade": str(ws.cell(r, hdr["来源级别"]).value or "").strip(),
                "source_name": str(ws.cell(r, hdr["来源名称"]).value or "").strip(),
                "url": str(ws.cell(r, hdr["来源链接URL"]).value or "").strip(),
                "ev_file": str(ws.cell(r, hdr["证据文件名"]).value or "").strip(),
                "raw_price": ws.cell(r, hdr["采集单价(原币)"]).value,
                "ccy": str(ws.cell(r, hdr["币种"]).value or "").strip(),
                "cny": ws.cell(r, hdr["折合人民币含税(元)"]).value,
            }
    return ev


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="写入数据库")
    args = parser.parse_args()

    ev_map = load_excel_evidence()
    db = SessionLocal()
    try:
        # 采集前快照（受影响代表机型）
        ctx_before = build_context(db)
        rep_models = ["EXADATA X10M 1/4配置", "Database Appliance X9-2L", "ZDLRA X8", "VxRail E660N", "IBM z16 A01", "Atlas 900 A2 PoD"]
        before_prices = {}
        for m in rep_models:
            d = db.query(ServerDevice).filter(ServerDevice.model == m).first()
            if d:
                before_prices[m] = ctx_before.compute_device(d).get("standard_price")

        params_db = {p.name: p for p in db.query(ServerPricingParam).all()}
        parts_db = {p.pn: p for p in db.query(ServerPricingPart).all()}
        changes = Counter()

        # 1. 参数驱动类更新
        for pn, (param_name, new_val, nature) in PARAM_UPDATES.items():
            info = ev_map.get(pn)
            p = params_db.get(param_name)
            pt = parts_db.get(pn)
            if p and p.value != new_val:
                changes["param_update"] += 1
                if args.apply:
                    p.value = new_val
            if pt and info:
                src_str = f"任务10({info['seq']}|{info['grade']}级): {info['source_name']} | {info['url']} | 证据:{info['ev_file']}"
                if (pt.price_nature, pt.price_source, pt.price_date) != (nature, src_str, CALIB_DATE):
                    changes["part_meta_update"] += 1
                    if args.apply:
                        pt.price_nature = nature
                        pt.price_source = src_str
                        pt.price_date = CALIB_DATE

        # 2. Oracle 工程系统美元目录价公式更新
        for pn, usd_val in ORACLE_USD_PARTS.items():
            info = ev_map.get(pn)
            pt = parts_db.get(pn)
            if not pt or not info:
                continue
            new_formula = f"=ROUND({usd_val}*FX_USD*K_VAT,0)"
            nature = "官网目录价"
            src_str = f"任务10({info['seq']}|{info['grade']}级): {info['source_name']} (USD {usd_val:,}) | {info['url']} | 证据:{info['ev_file']}"
            if (pt.price_formula, pt.price_value, pt.price_nature, pt.price_source, pt.price_date) != (new_formula, None, nature, src_str, CALIB_DATE):
                changes["oracle_part_update"] += 1
                if args.apply:
                    pt.price_formula = new_formula
                    pt.price_value = None
                    pt.price_nature = nature
                    pt.price_source = src_str
                    pt.price_date = CALIB_DATE

        # 3. IBM 大型机仅补充 A 级 GSA 目录价出处（保持成交折扣口径）
        for pn in IBM_NOTE_ONLY:
            info = ev_map.get(pn)
            pt = parts_db.get(pn)
            if not pt or not info:
                continue
            src_str = f"街价锚定(保留); 任务10({info['seq']}|A级GSA目录价参考 USD {info['raw_price']}): {info['url']} | 证据:{info['ev_file']}"
            if (pt.price_source, pt.price_date) != (src_str, CALIB_DATE):
                changes["ibm_note_update"] += 1
                if args.apply:
                    pt.price_source = src_str
                    pt.price_date = CALIB_DATE

        mode = "APPLY" if args.apply else "PREVIEW"
        print(f"[{mode}] changes = {dict(changes)}")
        if args.apply:
            db.commit()
            ctx_after = build_context(db)
            print("=== Representative Models Before vs After ===")
            for m in rep_models:
                d = db.query(ServerDevice).filter(ServerDevice.model == m).first()
                if d:
                    ap = ctx_after.compute_device(d).get("standard_price")
                    print(f"  {m:28s}: {before_prices.get(m)} -> {ap}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
