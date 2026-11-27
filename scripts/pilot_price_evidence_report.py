"""设备定价公开渠道可行性试点（1.3a-2）汇总。

读取 data/数据治理/试点/pilot_*.json（各品类联网核验结果）与抽样清单，输出核验表：
汇总、按品类统计、逐型号核验、价格依据明细、品牌口径系数样本。

用法：python scripts/pilot_price_evidence_report.py
"""

import glob
import json
import os
import re
import statistics

import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PILOT_DIR = os.path.join(ROOT, "data", "数据治理", "试点")
OUT = os.path.join(PILOT_DIR, "设备定价试点核验表_20260929.xlsx")

USED_RE = re.compile(r"翻新|二手|Refurb|再制造|准系统|CTO|处置|淘宝|聚合|占位|议价|无CPU|remanufactured", re.I)

SAMPLE = [
    # 编号, 来源表, 厂商, 型号, 三级分类, 系统价
    ("P01", "DC", "思科/Cisco", "SF500-48P", "以太网交换机", 6000),
    ("P02", "DC", "思科/Cisco", "WS-C4500X-F-16SFP+", "以太网交换机", 30000),
    ("P03", "DC", "华为/HUAWEI", "S1700", "以太网交换机", 5000),
    ("P04", "DC", "华为/HUAWEI", "S5735-L48P4X-A", "以太网交换机", 12000),
    ("P05", "DC", "新华三/H3C", "S2100", "以太网交换机", 5000),
    ("P06", "DC", "新华三/H3C", "LSS5648PPWR", "以太网交换机", 16800),
    ("P07", "DC", "锐捷/RuiJie", "RG-ES209CP", "以太网交换机", 2500),
    ("P08", "DC", "锐捷/RuiJie", "RG-S5750V2-28GT4XS-L", "以太网交换机", 15000),
    ("P09", "DC", "瞻博网络/Juniper", "QFX5100-96S-AFO", "以太网交换机", 30000),
    ("P10", "DC", "瞻博网络/Juniper", "EX9251", "以太网交换机", 120000),
    ("P11", "DC", "戴尔&易安信/DELL&EMC", "VXFLEX R640", "X86服务器", 24000),
    ("P12", "DC", "戴尔&易安信/DELL&EMC", "R7920", "X86服务器", 45000),
    ("P13", "DC", "惠普&慧与/HP&HPE", "DL365 Gen10 Plus", "X86服务器", 21600),
    ("P14", "DC", "惠普&慧与/HP&HPE", "BL660C Gen9", "X86服务器", 66000),
    ("P15", "DC", "联想/Lenovo", "X3500", "X86服务器", 16800),
    ("P16", "DC", "联想/Lenovo", "万全R525", "X86服务器", 38000),
    ("P17", "DC", "华为/HUAWEI", "H22H-05", "X86服务器", 23200),
    ("P18", "DC", "华为/HUAWEI", "RH5485 V2", "X86服务器", 65000),
    ("P19", "DC", "浪潮/Inspur", "i24-LC", "X86服务器", 24000),
    ("P20", "DC", "浪潮/Inspur", "SA5456M5", "X86服务器", 85000),
    ("P21", "DC", "华为/HUAWEI", "USG6307E", "防火墙", 37500),
    ("P22", "DC", "华为/HUAWEI", "Eudemon 1000E X3", "防火墙", 100000),
    ("P23", "DC", "新华三/H3C", "F1000-AK1130", "防火墙", 15000),
    ("P24", "DC", "新华三/H3C", "F1000-AK9130", "防火墙", 100000),
    ("P25", "DC", "飞塔/Fortinet", "FortiGate 100", "防火墙", 57600),
    ("P26", "DC", "飞塔/Fortinet", "FortiGate 3400E", "防火墙", 400000),
    ("P27", "DC", "深信服/SANGFOR", "AF-1000-D600-TC", "防火墙", 41000),
    ("P28", "DC", "深信服/SANGFOR", "EMM-1000-G440-Q", "防火墙", 200000),
    ("P29", "DC", "Palo Alto Networks", "PA-550", "防火墙", 45000),
    ("P30", "DC", "Palo Alto Networks", "PA-5250", "防火墙", 490000),
    ("P31", "办公", "惠普&慧与/HP&HPE", "M251n", "打印机", 2700),
    ("P32", "办公", "惠普&慧与/HP&HPE", "9040n", "打印机", 32000),
    ("P33", "办公", "佳能/Canon", "CP790", "打印机", 1500),
    ("P34", "办公", "佳能/Canon", "TM-5200MFP", "打印机", 29800),
    ("P35", "办公", "兄弟/Brother", "HL-5585D", "打印机", 1700),
    ("P36", "办公", "兄弟/Brother", "E850TKW", "打印机", 4200),
    ("P37", "办公", "奔图/Pantum", "P3060D", "打印机", 1000),
    ("P38", "办公", "奔图/Pantum", "P3019DW", "打印机", 3800),
    ("P39", "办公", "爱普生/Epson", "LQ-1600K", "打印机", 1800),
    ("P40", "办公", "爱普生/Epson", "T7080", "打印机", 30000),
    ("P41", "办公", "联想/Lenovo", "S410PT", "笔记本电脑", 4000),
    ("P42", "办公", "联想/Lenovo", "U410 Touch", "笔记本电脑", 7000),
    ("P43", "办公", "戴尔&易安信/DELL&EMC", "15R 378", "笔记本电脑", 5000),
    ("P44", "办公", "戴尔&易安信/DELL&EMC", "E6420", "笔记本电脑", 7000),
    ("P45", "办公", "惠普&慧与/HP&HPE", "5330M", "笔记本电脑", 4000),
    ("P46", "办公", "惠普&慧与/HP&HPE", "8 Pro", "笔记本电脑", 7000),
    ("P47", "办公", "华为/HUAWEI", "L420X", "笔记本电脑", 6000),
    ("P48", "办公", "华为/HUAWEI", "B3 410", "笔记本电脑", 8000),
    ("P49", "办公", "苹果/Apple", "MacBookPro 14英寸", "笔记本电脑", 20000),
    ("P50", "办公", "苹果/Apple", "MacBookPro 15英寸", "笔记本电脑", 20000),
]

# 可用于试算品牌口径系数的“同型号同配置”配对（成交价 / List 价），人工从核验结果中挑出
BRAND_PAIRS = [
    ("P07", "锐捷/RuiJie", "RG-ES209C-P", "官方商城零售价", 680, "政府采购合同单价 2025-04", 539),
    ("P35", "兄弟/Brother", "HL-5585D", "官网建议零售价", 3280, "网上超市成交中位 2026", 1310),
    ("P39", "爱普生/Epson", "LQ-1600KIVH", "官网建议零售价", 3779, "网上超市成交 2026-08（2 条均值）", 3250),
    ("P36", "兄弟/Brother", "PT-E850TKW", "官网建议零售价", 5999, "京东价", 4199),
    ("P34", "佳能/Canon", "TM-5200 MFP", "官网媒体建议价", 38000, "中关村在线市场价", 29800),
    ("P26", "飞塔/Fortinet", "FG-3400E 仅硬件", "经销商页面原价", 497000, "经销商售价", 337960),
    ("P29", "Palo Alto Networks", "PA-550 仅硬件", "MSRP", 61273, "经销商售价", 55146),
]


def load_results():
    items = []
    for path in sorted(glob.glob(os.path.join(PILOT_DIR, "pilot_*.json"))):
        with open(path, encoding="utf-8") as f:
            items += json.load(f)
    return {it["编号"]: it for it in items}


def classify(ev):
    t = ev.get("类型", "")
    note = str(ev.get("备注", "")) + " " + str(ev.get("来源URL", ""))
    if re.search(r"占位|残留|不宜|不建议|不可作为依据", note):
        return "不可用(核验人标注)"
    if t.startswith("List价(第三方"):
        return "List价(第三方转载)"
    if t.startswith("List价"):
        return "List价(官方)"
    if t.startswith("招标"):
        return "招标控制价/预算" if re.search(r"控制价|预算|限价|意向", note) else "招标成交价"
    return "电商价(翻新/二手/不可用)" if USED_RE.search(note) else "电商/经销商价(全新)"


def cny(ev):
    v = ev.get("折合人民币")
    if v is None and ev.get("币种") == "CNY":
        v = ev.get("价格")
    return float(v) if v is not None else None


def main():
    res = load_results()
    model_rows, ev_rows = [], []
    for no, src, brand, model, cat, sys_price in SAMPLE:
        r = res.get(no, {})
        evs = r.get("依据", [])
        kinds = {}
        for ev in evs:
            k = classify(ev)
            kinds.setdefault(k, []).append(cny(ev))
            ev_rows.append({
                "编号": no, "品类": cat, "厂商": brand, "型号": model, "依据分类": k, "原始类型": ev.get("类型"),
                "价格": ev.get("价格"), "币种": ev.get("币种"), "折合人民币": cny(ev), "含税": ev.get("含税"),
                "价格日期": ev.get("价格日期"), "来源URL": ev.get("来源URL"), "备注": ev.get("备注"),
            })

        def med(k):
            vals = [v for v in kinds.get(k, []) if v]
            return statistics.median(vals) if vals else None

        list_price = med("List价(官方)") or med("List价(第三方转载)")
        deal = med("招标成交价") or med("电商/经销商价(全新)")
        exist = r.get("型号是否存在", "")
        cat_ok = str(r.get("分类是否正确", ""))
        lifecycle = str(r.get("生命周期", ""))
        model_rows.append({
            "编号": no, "来源表": src, "品类": cat, "厂商": brand, "系统型号": model, "系统价格": sys_price,
            "型号是否存在": exist, "确认产品名称": r.get("确认产品名称"),
            "分类是否正确": "否" if cat_ok.startswith("否") else "是", "分类说明": cat_ok,
            "已停产/停服": "是" if re.search(r"停售|停产|EOS|EOL|停止|下市|下架|已被", lifecycle) else "否/未知",
            "生命周期": lifecycle,
            "有官方List价": "是" if "List价(官方)" in kinds else "否",
            "有第三方转载List价": "是" if "List价(第三方转载)" in kinds else "否",
            "有招标成交价": "是" if "招标成交价" in kinds else "否",
            "有全新电商/经销商价": "是" if "电商/经销商价(全新)" in kinds else "否",
            "有任一可用依据": "是" if any(k in kinds for k in ("List价(官方)", "List价(第三方转载)", "招标成交价", "电商/经销商价(全新)")) else "否",
            "List价参考(元)": list_price, "成交/市场价参考(元)": deal,
            "系统价/List价": round(sys_price / list_price, 2) if list_price else None,
            "系统价/成交市场价": round(sys_price / deal, 2) if deal else None,
            "搜索次数": r.get("搜索次数"), "核验备注": r.get("备注"),
        })

    m = pd.DataFrame(model_rows)
    e = pd.DataFrame(ev_rows)
    yes = lambda s: (s == "是").sum()

    def band(x):
        if x is None or pd.isna(x):
            return "无对照"
        return "偏低(<0.67)" if x < 0.67 else ("偏高(>1.5)" if x > 1.5 else "基本吻合(0.67~1.5)")

    m["系统价偏差(对成交市场价)"] = m["系统价/成交市场价"].map(band)

    by_cat = m.groupby("品类").agg(
        型号数=("编号", "size"),
        型号确认存在=("型号是否存在", lambda s: (s == "是").sum()),
        型号不完整或存疑=("型号是否存在", lambda s: (s != "是").sum()),
        分类错误=("分类是否正确", lambda s: (s == "否").sum()),
        已停产停服=("已停产/停服", yes),
        官方List价=("有官方List价", yes),
        第三方转载List价=("有第三方转载List价", yes),
        招标成交价=("有招标成交价", yes),
        全新电商经销商价=("有全新电商/经销商价", yes),
        有任一可用依据=("有任一可用依据", yes),
        平均搜索次数=("搜索次数", "mean"),
    ).reset_index()
    total = by_cat.drop(columns="品类").sum(numeric_only=True)
    total["平均搜索次数"] = m["搜索次数"].mean()
    by_cat.loc[len(by_cat)] = {"品类": "合计", **total.to_dict()}
    by_cat["平均搜索次数"] = by_cat["平均搜索次数"].round(1)

    dev = m.groupby(["品类", "系统价偏差(对成交市场价)"]).size().unstack(fill_value=0).reset_index()

    pairs = pd.DataFrame(BRAND_PAIRS, columns=["编号", "品牌", "型号/配置", "List依据", "List价(元)", "成交依据", "成交价(元)"])
    pairs["成交价/List价"] = (pairs["成交价(元)"] / pairs["List价(元)"]).round(2)

    summary = pd.DataFrame([
        ("样本", "5 个品类 × 10 个型号 = 50 个，按品牌和价格分层抽取，仅限“数据状态=有效、可维保”的记录"),
        ("方法", "只用公开渠道（网页搜索与抓取），每个型号最多约 6 次搜索；每条依据保留来源链接"),
        ("型号确认存在", f"{(m['型号是否存在'] == '是').sum()} / 50；其余为型号不完整、只写了系列名、跨代同名或查无记录"),
        ("分类错误", f"{(m['分类是否正确'] == '否').sum()} / 50"),
        ("已停产或停服", f"{yes(m['已停产/停服'])} / 50"),
        ("至少一条可用依据", f"{yes(m['有任一可用依据'])} / 50（可用 = 官方或转载 List 价、招标成交价、全新电商/经销商价）"),
        ("官方 List 价", f"{yes(m['有官方List价'])} / 50"),
        ("第三方转载 List 价", f"{yes(m['有第三方转载List价'])} / 50"),
        ("招标成交价", f"{yes(m['有招标成交价'])} / 50"),
        ("平均搜索次数", f"{m['搜索次数'].mean():.1f} 次/型号"),
        ("系统价与成交/市场价对照",
         "，".join(f"{k} {v}" for k, v in m["系统价偏差(对成交市场价)"].value_counts().items())),
    ], columns=["项目", "结果"])

    with pd.ExcelWriter(OUT, engine="openpyxl") as w:
        summary.to_excel(w, sheet_name="汇总", index=False)
        by_cat.to_excel(w, sheet_name="按品类统计", index=False)
        dev.to_excel(w, sheet_name="系统价偏差", index=False)
        m.to_excel(w, sheet_name="逐型号核验", index=False)
        e.to_excel(w, sheet_name="价格依据明细", index=False)
        pairs.to_excel(w, sheet_name="品牌口径系数样本", index=False)

    wb = load_workbook(OUT)
    for ws in wb.worksheets:
        ws.freeze_panes = "A2"
        for c in ws[1]:
            c.font = Font(name="Arial", bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="1F4E78")
            c.alignment = Alignment(vertical="center", wrap_text=True)
        for row in ws.iter_rows(min_row=2):
            for c in row:
                c.font = Font(name="Arial")
        for i, col in enumerate(ws.columns, 1):
            width = max(len(str(c.value)) if c.value is not None else 0 for c in col)
            ws.column_dimensions[get_column_letter(i)].width = min(max(10, width * 1.3), 60)
        if ws.max_row > 1:
            ws.auto_filter.ref = ws.dimensions
    wb.save(OUT)

    print(OUT)
    print(summary.to_string(index=False))
    print(by_cat.to_string(index=False))
    print(dev.to_string(index=False))
    print(pairs.to_string(index=False))
    print(m[["编号", "系统型号", "系统价格", "List价参考(元)", "成交/市场价参考(元)", "系统价/成交市场价"]].to_string(index=False))


if __name__ == "__main__":
    main()
