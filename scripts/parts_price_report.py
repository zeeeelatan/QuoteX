"""部件全新价格表汇总与模板部件合计价测算（1.3a-3 ④）。

读取 data/数据治理/部件价格/ 下的 spec_*.json（规格清单）与 price_*.json（联网采集结果），
输出部件全新价格表，并按 X86 服务器标准配置模板计算 P6~P8 的部件合计价，
与现有价格中位数对照（用于后续确定整机系数）。

取价规则：
- 建议全新价 = 国内全新价（电商/经销商/招标，人民币，默认含税）的中位数；
- 没有国内价时 = 海外经销商/电商全新价中位数 × 汇率 × (1 + 增值税)（页面已含当地税的不再加），标“按海外价折算”；
- 再没有时 = 官方建议价 × 汇率 × (1 + 增值税)，标“按官方价折算”；
- 国内价与海外价/官方价折算值相差超过 2 倍时标“需复核”；
- 内存、SSD 另有 normal_*.json（涨价前正常价，2025 上半年）时，建议全新价改用正常价，当前价保留对照；
- 原厂料号价不参与建议价，只用于测算原厂溢价倍数；服务器原厂官网商城（戴尔、慧与、联想等）
  的选件标价即使采集时标为电商价，也按原厂料号价处理。

汇率为假设值（未联网核实），可用 --usd 调整美元汇率，其他币种见 FX。

用法：python scripts/parts_price_report.py [--usd 7.1]
"""

import argparse
import glob
import json
import os
import re
import statistics
import sys

import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(ROOT, "data", "数据治理", "部件价格")
OUT = os.path.join(DIR, "部件全新价格表_20260929.xlsx")
TPL = os.path.join(ROOT, "data", "数据治理", "配置模板", "X86服务器_形态代际标注_20260929.xlsx")
VAT = 0.13
DOMESTIC = ("电商全新价", "经销商全新价", "招标成交价")
MARKET = ("渠道行情价", "合约价")
FX = {"EUR": 7.8, "GBP": 9.3, "HKD": 0.91, "TWD": 0.22, "AUD": 4.6, "ZAR": 0.39}
BB_NO_PSU = {"BB-单路-P8", "BB-1U双路-P8", "BB-2U双路-P8"}
GEN_COEF = {"P1": 0.55, "P2": 0.60, "P3": 0.65, "P4": 0.70, "P5": 0.75, "P6": 0.80, "P7": 1.00, "P8": 1.15}
GEN_COEF_MP = {"P1": 0.70, "P2": 0.75, "P3": 0.80, "P4": 0.85, "P5": 0.90, "P6": 0.95, "P7": 1.00, "P8": 1.15}
HD_NODES = 4
OEM_STORE_RE = re.compile(r"dell\.com|hpe\.com|buy\.hpe|lenovo\.com(\.cn)?/.*(shop|p/)|shop\.lenovo|vmall\.com|h3c\.com.*shop|inspur\.com.*shop", re.I)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from x86_template_tagging import (F1S, F1U, F2U, F4S, F8S, FBL2, FBL4, FGPU, FHD, FSTO, FTWR,  # noqa: E402
                                  std_config)

CPU_2S = {"P6": "CPU-I-P6-5318Y", "P7": "CPU-I-P7-6430", "P8": "CPU-I-P8-6530P"}
CPU_1S = {"P6": "CPU-1S-P6-E2314", "P7": "CPU-1S-P7-E2434", "P8": "CPU-1S-P8-6300"}
CPU_4S = {"P6": "CPU-4S-P6-6330H", "P7": "CPU-4S-P7-8444H", "P8": "CPU-4S-P8-6724P"}
MEM = {"P6": "MEM-D4-3200-32", "P7": "MEM-D5-4800-32", "P8": "MEM-D5-6400-32"}
HDD = {"P6": "HDD-SAS10K-2.4T", "P7": "HDD-SAS10K-2.4T", "P8": "SSD-NVMe-3.84T"}
BOOT = {"P6": "SSD-M2SATA-480", "P7": "SSD-M2NVMe-480", "P8": "SSD-M2NVMe-960"}
RAID = {"P6": "RAID-4G", "P7": "RAID-4G", "P8": "RAID-8G"}
PSU = {"P6": "PSU-1200", "P7": "PSU-1400", "P8": "PSU-1600"}
BB_FORM = {F1S: "单路", F1U: "1U双路", F2U: "2U双路", FTWR: "塔式双路", F4S: "四路", F8S: "四路",
           FBL2: "刀片节点", FBL4: "刀片节点", FHD: "高密2U4节点(整机框+4节点)", FGPU: "GPU服务器4U(8卡位)",
           FSTO: "存储型4U(24~36盘位)"}
DERIVED_ANCHOR = {F8S: (F4S, 2.8, "八路 = 四路 × 2.8"), FBL4: (FBL2, 1.9, "四路刀片 = 双路刀片 × 1.9")}


def to_cny(ev, usd):
    p, cur = ev.get("价格"), (ev.get("币种") or "").upper()
    if p is None:
        return None
    try:
        p = float(p)
    except (TypeError, ValueError):
        return None
    if cur in ("CNY", "RMB", "人民币", ""):
        return p
    rate = usd if cur == "USD" else FX.get(cur)
    if rate is None:
        return None
    return p * rate * (1 if ev.get("含税") is True else 1 + VAT)


def classify(ev):
    t = ev.get("类型", "")
    if t in DOMESTIC and OEM_STORE_RE.search(str(ev.get("来源URL", ""))):
        return "原厂料号价"
    if t in DOMESTIC + MARKET and (ev.get("币种") or "CNY").upper() not in ("CNY", "RMB", "人民币"):
        return "海外全新价"
    if t in MARKET:
        return "电商全新价"
    return t


def normal_prices(usd, specs, evs):
    out = {}
    for f in glob.glob(os.path.join(DIR, "normal_*.json")):
        for p in json.load(open(f, encoding="utf-8")):
            sid = p["规格ID"]
            dom, abroad = [], []
            for ev in p.get("依据", []) or []:
                t, v = classify(ev), to_cny(ev, usd)
                evs.append({"规格ID": sid, "规格": specs.get(sid, {}).get("规格", p.get("规格")),
                            **{k: ev.get(k) for k in ("类型", "价格", "币种", "含税", "价格日期", "来源URL", "备注")},
                            "汇总归类": f"正常价-{t}", "折合人民币(含税)": round(v, 2) if v else None})
                if v is None:
                    continue
                if t in DOMESTIC:
                    dom.append(v)
                elif t == "海外全新价":
                    abroad.append(v)
            if dom:
                out[sid] = (statistics.median(dom), f"涨价前正常价：国内中位数（{len(dom)} 条）")
            elif abroad:
                out[sid] = (statistics.median(abroad), f"涨价前正常价：海外/行情折算（{len(abroad)} 条）")
    return out


def load(usd):
    specs, prices = {}, {}
    for f in glob.glob(os.path.join(DIR, "spec_*.json")):
        for s in json.load(open(f, encoding="utf-8")):
            specs[s["规格ID"]] = s
    files = sorted(glob.glob(os.path.join(DIR, "price_*.json")), key=lambda f: "同档" in f)
    for f in files:
        for p in json.load(open(f, encoding="utf-8")):
            prices[p["规格ID"]] = p
            if p["规格ID"] not in specs:
                specs[p["规格ID"]] = {"规格ID": p["规格ID"], "部件类型": p.get("部件类型", ""), "规格": p.get("规格", ""),
                                    "适用代际": "P8",
                                    "模板用到": "是" if p["规格ID"] in (CPU_2S["P8"], CPU_4S["P8"]) else "否"}
    rows, evs = [], []
    normal = normal_prices(usd, specs, evs)
    for sid, s in specs.items():
        p = prices.get(sid, {})
        dom, abroad, off, oem, dates = [], [], [], [], []
        for ev in p.get("依据", []) or []:
            t = classify(ev)
            v = to_cny(ev, usd)
            evs.append({"规格ID": sid, "规格": s["规格"], **{k: ev.get(k) for k in ("类型", "价格", "币种", "含税", "价格日期", "来源URL", "备注")},
                        "汇总归类": t, "折合人民币(含税)": round(v, 2) if v else None})
            if ev.get("价格日期"):
                dates.append(str(ev["价格日期"]))
            if v is None:
                continue
            if t in DOMESTIC:
                dom.append(v)
            elif t == "海外全新价":
                abroad.append(v)
            elif t.startswith("官方建议价"):
                off.append(v)
            elif t == "原厂料号价":
                oem.append(v)
        ref = statistics.median(abroad) if abroad else (statistics.median(off) if off else None)
        if dom:
            price, how = statistics.median(dom), f"国内全新价中位数（{len(dom)} 条）"
        elif abroad:
            price, how = statistics.median(abroad), f"按海外价折算（{len(abroad)} 条，含 13% 增值税）"
        elif off:
            price, how = statistics.median(off), f"按官方价折算（汇率 {usd}，含 13% 增值税）"
        else:
            price, how = None, "未找到"
        current = price
        if sid in normal:
            price, how = normal[sid]
        n_src = len(dom) + len(abroad) + len(off)
        flag = []
        if dom and ref and not 0.5 <= statistics.median(dom) / ref <= 2:
            flag.append("国内价与海外/官方价相差超 2 倍")
        if price and n_src == 1:
            flag.append("仅 1 条依据")
        rows.append({
            "规格ID": sid, "部件类型": s["部件类型"], "规格": s["规格"], "适用代际": s["适用代际"], "模板用到": s["模板用到"],
            "代表型号": p.get("代表型号"), "建议全新价(元,含税)": round(price) if price else None, "取价方法": how,
            "需复核": "；".join(flag),
            "当前价(元,2026-09)": round(current) if current else None,
            "当前价/正常价": round(current / price, 2) if sid in normal and current and price else None,
            "国内价中位数(元)": round(statistics.median(dom)) if dom else None,
            "海外价折算(元)": round(statistics.median(abroad)) if abroad else None,
            "官方价折算(元)": round(statistics.median(off)) if off else None,
            "国内价/官方价": round(statistics.median(dom) / statistics.median(off), 2) if dom and off else None,
            "原厂料号价(元)": round(statistics.median(oem)) if oem else None,
            "原厂溢价倍数": round(statistics.median(oem) / price, 2) if oem and price else None,
            "价格日期范围": f"{min(dates)} ~ {max(dates)}" if dates else "",
            "核实说明": p.get("核实说明"), "采集备注": p.get("备注"), "搜索次数": p.get("搜索次数"),
            "确认价格": None, "确认意见": None,
        })
    return pd.DataFrame(rows).sort_values(["部件类型", "规格ID"]), pd.DataFrame(evs)


def template_sums(parts):
    price = {k: v for k, v in parts.set_index("规格ID")["建议全新价(元,含税)"].items() if pd.notna(v)}
    est = {}
    twr7, u2_7, u2_8 = (price.get(f"BB-{f}") for f in ("塔式双路-P7", "2U双路-P7", "2U双路-P8"))
    if "BB-塔式双路-P8" not in price and twr7 and u2_7 and u2_8:
        price["BB-塔式双路-P8"] = twr7 * (u2_8 + price.get(PSU["P8"], 0) * 2) / u2_7
        est["BB-塔式双路-P8"] = "塔式 P8 准系统未找到，按 P7 塔式 × (P8 2U+电源)/P7 2U 推算"
    tpl = pd.read_excel(TPL, sheet_name="模板价格分布")
    out = []
    for _, r in tpl.iterrows():
        gen = r["代际"][:2]
        if gen not in ("P6", "P7", "P8"):
            continue
        form = r["形态"]
        c = std_config(form, gen)
        cpu = CPU_1S[gen] if form == F1S else (CPU_4S[gen] if form in (F4S, F8S, FBL4) else CPU_2S[gen])
        if form in (FBL2, FBL4, FHD):
            disk = "SSD-SATA-480"
        elif form == FSTO:
            disk = "HDD-NLSAS-8T"
        else:
            disk = HDD[gen]
        bb = f"BB-{BB_FORM[form]}-{gen}"
        items = [(cpu, c["CPU数量"]), (MEM[gen], c["内存数量"]), (disk, c["数据盘数量"]),
                 (BOOT[gen], c["系统盘数量"]), (RAID[gen], 1 if c["RAID卡"] else 0), ("NIC-25G-2P", 1),
                 (PSU[gen], c["电源数量"] if bb in BB_NO_PSU else 0), (bb, 1)]
        missing = [sid for sid, n in items if n and price.get(sid) is None]
        total = sum((price.get(sid) or 0) * n for sid, n in items)
        detail = "；".join(f"{sid}×{n}={int((price.get(sid) or 0) * n):,}" for sid, n in items if n)
        out.append({
            "模板编号": f"X86-{form}-{gen}", "形态": form, "代际": r["代际"], "型号数": r["型号数"],
            "部件合计(元)": round(total), "缺价部件": "、".join(missing), "现有价格中位数": r["中位价"],
            "现有中位数/部件合计": round(r["中位价"] / total, 2) if total and not missing else None,
            "明细": detail,
            "备注": "；".join(filter(None, [
                est.get(bb),
                "准系统不含电源，电源单列" if bb in BB_NO_PSU else "电源已含在准系统内",
                {FHD: "高密机型为整机框+4节点价，现有价格可能按单节点计", FGPU: "GPU 卡不计入",
                 F8S: "八路按四路准系统近似", FBL2: "刀片为单节点价，不含机框、机框电源和交换模块",
                 FBL4: "刀片为单节点价，不含机框、机框电源和交换模块"}.get(form, "")])),
        })
    df = pd.DataFrame(out)
    df["代"] = df["代际"].str[:2]
    for form, g in df.groupby("形态"):
        g = g.set_index("代")
        base = next((gen for gen in ("P7", "P6") if gen in g.index and g.at[gen, "型号数"] >= 3
                     and pd.notna(g.at[gen, "现有中位数/部件合计"])), None)
        if base is None:
            continue
        coef = g.at[base, "现有中位数/部件合计"]
        p7 = g.at["P7", "部件合计(元)"] if "P7" in g.index else None
        idx = df["形态"] == form
        df.loc[idx, "整机系数"] = coef
        df.loc[idx, "校准代际"] = f"{base}（{int(g.at[base, '型号数'])} 个型号）"
        df.loc[idx, "标准价(元)"] = (df.loc[idx, "部件合计(元)"] * coef).round(-2)
        if p7:
            df.loc[idx, "部件合计/P7"] = (df.loc[idx, "部件合计(元)"] / p7).round(2)
    cols = ["模板编号", "形态", "代际", "型号数", "部件合计(元)", "部件合计/P7", "现有价格中位数", "现有中位数/部件合计",
            "整机系数", "校准代际", "标准价(元)", "缺价部件", "明细", "备注"]
    return df[[c for c in cols if c in df.columns]]


def standard_prices(sums):
    """模板标准价 = 同形态 P7 标准价 × 代际系数（D-029、D-030）；P7 标准价 = P7 部件合计 × 整机系数。"""
    tpl = pd.read_excel(TPL, sheet_name="模板价格分布")
    anchor = {r["形态"]: r["标准价(元)"] for _, r in sums.iterrows()
              if str(r["代际"]).startswith("P7") and pd.notna(r.get("标准价(元)"))}
    note = {}
    if FHD in anchor:
        anchor[FHD] = round(anchor[FHD] / HD_NODES, -2)
        note[FHD] = f"按单节点计价：整框（{HD_NODES} 节点）标准价 ÷ {HD_NODES}"
    for form, (src, k, desc) in DERIVED_ANCHOR.items():
        if form not in anchor and src in anchor:
            anchor[form] = round(anchor[src] * k, -2)
            note[form] = desc
    rows = []
    for _, r in tpl.iterrows():
        gen, form = r["代际"][:2], r["形态"]
        coef = (GEN_COEF_MP if form in (F4S, F8S, FBL4) else GEN_COEF)[gen]
        base = anchor.get(form)
        std = round(base * coef, -2) if base else None
        rows.append({
            "模板编号": f"X86-{form}-{gen}", "形态": form, "代际": r["代际"], "代际系数": coef,
            "形态P7标准价(元)": base, "模板标准价(元)": std, "型号数": r["型号数"],
            "现有低位价(P10)": r["P10"], "现有中位价": r["中位价"], "现有高位价(P90)": r["P90"],
            "标准价/现有中位价": round(std / r["中位价"], 2) if std and r["中位价"] else None,
            "备注": note.get(form, "") if base else "该形态缺 P7 校准价，待定",
        })
    return pd.DataFrame(rows)


def style(path):
    wb = load_workbook(path)
    yellow = PatternFill("solid", fgColor="FFF2CC")
    for ws in wb.worksheets:
        ws.freeze_panes = "A2"
        for c in ws[1]:
            c.font = Font(name="Arial", bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="1F4E78")
            c.alignment = Alignment(vertical="center", wrap_text=True)
            if c.value in ("确认价格", "确认意见"):
                for r in range(2, ws.max_row + 1):
                    ws.cell(r, c.column).fill = yellow
            if c.value and any(k in str(c.value) for k in ("元", "中位数", "人民币")) and "/" not in str(c.value):
                for r in range(2, ws.max_row + 1):
                    ws.cell(r, c.column).number_format = "#,##0"
        for i, col in enumerate(ws.columns, 1):
            width = max(len(str(c.value)) if c.value is not None else 0 for c in col)
            ws.column_dimensions[get_column_letter(i)].width = min(max(10, width * 1.3), 60)
        if ws.max_row > 1:
            ws.auto_filter.ref = ws.dimensions
    wb.save(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--usd", type=float, default=7.1, help="美元兑人民币汇率")
    args = ap.parse_args()
    parts, evs = load(args.usd)
    sums = template_sums(parts)
    miss = parts[parts["建议全新价(元,含税)"].isna()][["规格ID", "部件类型", "规格", "模板用到", "核实说明", "采集备注"]]
    oem = parts[parts["原厂溢价倍数"].notna()][["规格ID", "规格", "建议全新价(元,含税)", "原厂料号价(元)", "原厂溢价倍数"]]
    found = parts["建议全新价(元,含税)"].notna()
    summary = pd.DataFrame([
        ("规格数", len(parts)),
        ("有建议全新价", int(found.sum())),
        ("其中国内全新价", int(parts["取价方法"].str.startswith("国内").sum())),
        ("其中按官方价折算", int(parts["取价方法"].str.startswith("按官方").sum())),
        ("未找到", int((~found).sum())),
        ("模板用到的规格中未找到", int((~found & (parts["模板用到"] == "是")).sum())),
        ("价格依据条数", len(evs)),
        ("汇率与税率", f"USD→CNY {args.usd}；海外价按含 13% 增值税折算"),
        ("取价规则", "国内全新价中位数优先；无国内价按官方价折算；原厂料号价只用于测算溢价，不进建议价"),
    ], columns=["项目", "内容"])
    with pd.ExcelWriter(OUT, engine="openpyxl") as w:
        summary.to_excel(w, sheet_name="汇总", index=False)
        parts.to_excel(w, sheet_name="部件全新价格表", index=False)
        sums.to_excel(w, sheet_name="模板部件合计(P6-P8)", index=False)
        standard_prices(sums).to_excel(w, sheet_name="模板标准价(P1-P8)", index=False)
        miss.to_excel(w, sheet_name="未找到价格", index=False)
        oem.to_excel(w, sheet_name="原厂溢价样本", index=False)
        evs.to_excel(w, sheet_name="价格依据明细", index=False)
    style(OUT)
    print(OUT)
    print(summary.to_string(index=False))
    print(parts[["规格ID", "建议全新价(元,含税)", "取价方法", "国内价/官方价", "原厂溢价倍数"]].to_string(index=False))
    print(sums.drop(columns=["明细"]).to_string(index=False))


if __name__ == "__main__":
    main()
