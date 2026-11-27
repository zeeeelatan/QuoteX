"""设备基础数据体检：检查办公设备数据.xlsx 与 DC基础数据.xlsx 的表头、规范性、重复与价格合理性。

用法：
    python scripts/audit_device_data.py [--office PATH] [--dc PATH] [--out PATH]

输出一个体检报告工作簿（不修改源文件），包含：汇总、字段规范建议、问题明细、
价格分布、重复型号、厂商写法冲突、档次价格倒挂。
"""

import argparse
import os
import re
import sys
from datetime import date

import numpy as np
import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")

CORE_COLUMNS = [
    "厂商", "设备系列", "设备型号", "业务场景", "设备一级分类", "设备二级分类",
    "设备三级分类", "备注", "整机价格", "设备档次",
]
VALID_GRADES = {"高", "中", "低"}
TEXT_COLUMNS = ["厂商", "设备系列", "设备型号", "备注"]
FULLWIDTH_RE = re.compile(r"[\uff01-\uff5e\u3000]")
# 办公表按备注识别配件/耗材；DC 表“模块化UPS/空调”等是整机，只认空开与纯光模块
OFFICE_ACCESSORY_RE = re.compile(
    r"跳线|综合布线|HDMI面板|支架|门磁|门禁卡|配件|电池|充电器|镜头|遥控器|蜂鸣器|磁力锁|门控安全模块"
)
DC_ACCESSORY_REMARKS = {"空开"}
OPTICAL_MODULE_RE = re.compile(r"^(?:SFP|SFP\+|SFP28|QSFP|QSFP28|XFP)[-+]", re.I)

# 各来源“疑似配件/耗材”的价格下限（元）
LOW_PRICE_FLOOR = {"办公": 100, "DC": 200}
PLACEHOLDER_MIN_ROWS = 5
PLACEHOLDER_SHARE = 0.6
OUTLIER_Z = 3.5

SEVERITY_ORDER = {"高": 0, "中": 1, "低": 2}

FIELD_SPEC = [
    # 字段, 状态, 必填, 取值/格式, 说明
    ("设备编码", "新增", "是", "文本，如 DC-000001 / OA-000001", "稳定主键，用于增量更新和与数据库记录对齐；型号改名也不变"),
    ("厂商", "已有", "是", "中文名/英文名，如 华为/HUAWEI", "两表需使用同一套品牌写法，以 manufacturer 字典表为准"),
    ("设备系列", "已有", "否", "文本；无系列时留空", "现用“/”占位，建议改为空值，避免被当作有效系列参与匹配"),
    ("设备型号", "已有", "是", "文本，半角字符，无首尾空格与换行", "同一厂商下唯一"),
    ("业务场景", "已有", "是", "办公 / 云端 / 场端 / 终端", "决定匹配数据源（办公 vs 数据中心）"),
    ("设备一级分类", "已有", "是", "硬件 / 软件", "与 maintenance_rate 分类体系一致"),
    ("设备二级分类", "已有", "是", "枚举", "与 maintenance_rate 分类体系一致"),
    ("设备三级分类", "已有", "是", "枚举", "必须能在 maintenance_rate 中查到费率"),
    ("细分类型", "改造", "否", "文本，如 UPS主机-10KVA、接入交换机-园区", "DC 表“备注”实际存的是细分类型，建议拆出为独立字段"),
    ("备注", "已有", "否", "自由文本", "只放说明性文字，项目号等结构化信息移到对应字段"),
    ("整机价格", "已有", "是", "数值，元，含税", "需明确口径；0 或占位价不得入库"),
    ("价格类型", "新增", "是", "目录价 / 市场价 / 成交价 / 估算价", "费率必须与价格口径配套；统一占位价应标为估算价"),
    ("价格日期", "新增", "是", "YYYY-MM", "价格采集时间，用于判断是否需要刷新"),
    ("价格来源", "新增", "否", "官网 / 电商 / 渠道报价 / 历史项目 / 人工估算", "便于追溯与复核"),
    ("设备档次", "已有", "是", "高 / 中 / 低", "建议按同三级分类内价格分位数统一规则判定"),
    ("发布日期", "新增", "否", "YYYY 或 YYYY-MM", "用于计算设备年龄"),
    ("停产日期(EOL)", "新增", "否", "YYYY-MM", "厂商停止销售日期"),
    ("停保日期(EOSL)", "新增", "否", "YYYY-MM", "厂商停止支持日期，驱动设备年龄/停保系数"),
    ("生命周期状态", "新增", "否", "在售 / 停产 / 停保", "可由上面两个日期推导"),
    ("是否可维保", "新增", "是", "是 / 否", "跳线、门磁、支架等配件耗材标“否”，不参与维保报价"),
    ("机架高度(U)", "已有", "否", "整数", "DC 专有；办公设备留空"),
    ("项目标签", "已有", "否", "文本，多个用英文逗号分隔", "两表统一保留该列"),
    ("数据状态", "新增", "是", "有效 / 待核实 / 停用", "体检发现问题的行标“待核实”，核实后改“有效”"),
    ("更新日期", "新增", "是", "YYYY-MM-DD", "该行最后一次修改日期"),
]


def accessory_mask(df, source):
    """疑似配件/耗材（不参与维保报价）的行。"""
    remark = df["备注"].fillna("").astype(str).str.strip()
    model = df["设备型号"].astype(str).str.strip()
    if source == "办公":
        return remark.str.contains(OFFICE_ACCESSORY_RE)
    return remark.isin(DC_ACCESSORY_REMARKS) | model.str.contains(OPTICAL_MODULE_RE)


def load_source(path, source):
    df = pd.read_excel(path, dtype=object)
    header = [c for c in df.columns if not str(c).startswith("Unnamed")]
    empty_cols = len(df.columns) - len(header)
    df = df[header].copy()
    df.insert(0, "来源", source)
    df.insert(1, "Excel行号", df.index + 2)
    df["_price"] = pd.to_numeric(df["整机价格"], errors="coerce")
    df["_brand_key"] = df["厂商"].astype(str).str.strip().str.upper()
    df["_model_key"] = df["设备型号"].astype(str).str.strip().str.upper()
    df["_key"] = df["_brand_key"] + "|" + df["_model_key"]
    return df, header, empty_cols


def fetch_rate_categories():
    try:
        sys.path.insert(0, os.path.join(ROOT, "backend"))
        from sqlalchemy import text
        from app.database import engine

        with engine.connect() as conn:
            rows = conn.execute(text(
                "select primary_category, secondary_category, tertiary_category from maintenance_rate"
            )).fetchall()
        return {tuple(r) for r in rows}
    except Exception as exc:
        print(f"[warn] 无法读取 maintenance_rate，跳过费率覆盖检查：{exc}")
        return None


def text_issues(df, add):
    for col in TEXT_COLUMNS:
        if col not in df:
            continue
        s = df[col].dropna().astype(str)
        for idx in s.index[s != s.str.strip()]:
            add(idx, "低", "格式", f"{col}含首尾空格", df.at[idx, col], s[idx].strip())
        for idx in s.index[s.str.contains(r"[\r\n\t]")]:
            add(idx, "高", "格式", f"{col}含换行/制表符", df.at[idx, col], re.sub(r"\s+", " ", s[idx]).strip())
    s = df["设备型号"].astype(str)
    for idx in s.index[s.str.contains(FULLWIDTH_RE)]:
        add(idx, "低", "格式", "设备型号含全角字符", s[idx], None)


def grade_issues(df, add):
    bad = ~df["设备档次"].isin(VALID_GRADES)
    for idx in df.index[bad]:
        add(idx, "高", "取值", "设备档次不是 高/中/低", df.at[idx, "设备档次"], None)


def category_issues(df, add, rate_keys, source):
    for idx in df.index[df["设备三级分类"].astype(str) == "其他"]:
        add(idx, "中", "分类", "三级分类为“其他”，无法精确匹配费率", "其他", None)
    remark = df["备注"].fillna("").astype(str)
    flagged = df["是否可维保"].eq("否") if "是否可维保" in df else pd.Series(False, index=df.index)
    for idx in df.index[accessory_mask(df, source) & ~flagged]:
        add(idx, "中", "分类", "疑似配件/耗材，建议标记为不可维保", remark[idx] or df.at[idx, "设备型号"], None)
    for idx in df.index[remark.str.fullmatch(r"\d{4,}")]:
        add(idx, "中", "取值", "备注为纯数字，疑似项目号/订单号", remark[idx], "移到项目标签")
    if rate_keys is not None:
        keys = list(zip(df["设备一级分类"], df["设备二级分类"], df["设备三级分类"]))
        missing = pd.Series([k not in rate_keys for k in keys], index=df.index)
        for idx in df.index[missing]:
            add(idx, "中", "分类", "三级分类在维保费率表中无精确费率", df.at[idx, "设备三级分类"], None)


def duplicate_issues(df, add):
    full_dup = df[CORE_COLUMNS].astype(str).duplicated(keep="first")
    for idx in df.index[full_dup]:
        add(idx, "高", "重复", "与另一行完全重复", df.at[idx, "设备型号"], "删除")
    dup = df["_key"].duplicated(keep=False) & ~full_dup
    groups = df[dup].groupby("_key")
    records = []
    for key, g in groups:
        prices = sorted(g["_price"].dropna().unique())
        cats = g["设备三级分类"].unique()
        for idx in g.index:
            if len(prices) > 1:
                add(idx, "高", "重复", "同厂商同型号存在多个价格",
                    df.at[idx, "整机价格"], "价格集合：" + " / ".join(f"{p:,.0f}" for p in prices))
            if len(cats) > 1:
                add(idx, "高", "重复", "同厂商同型号分到不同三级分类", df.at[idx, "设备三级分类"], " / ".join(cats))
        for idx in g.index:
            records.append({
                "来源": df.at[idx, "来源"], "Excel行号": df.at[idx, "Excel行号"],
                "厂商": df.at[idx, "厂商"], "设备系列": df.at[idx, "设备系列"],
                "设备型号": df.at[idx, "设备型号"], "设备三级分类": df.at[idx, "设备三级分类"],
                "整机价格": df.at[idx, "_price"], "价格个数": len(prices),
            })
    return pd.DataFrame(records)


def price_issues(df, add, source):
    p = df["_price"]
    for idx in df.index[p.isna()]:
        add(idx, "高", "价格", "整机价格不是数值", df.at[idx, "整机价格"], None)
    for idx in df.index[p <= 0]:
        add(idx, "高", "价格", "整机价格为 0 或负数", p[idx], None)
    floor = LOW_PRICE_FLOOR[source]
    hw = df["设备一级分类"] == "硬件"
    for idx in df.index[(p > 0) & (p < floor) & hw]:
        add(idx, "中", "价格", f"硬件价格低于 {floor} 元，疑似配件/消费级产品或漏位", p[idx], None)

    stats = []
    for cat, g in df.groupby("设备三级分类"):
        gp = g["_price"].dropna()
        gp = gp[gp > 0]
        if gp.empty:
            continue
        lg = np.log10(gp)
        med = lg.median()
        mad = (lg - med).abs().median()
        scale = 1.4826 * (mad if mad > 0 else 0.1)
        z = (lg - med) / scale
        n_out = 0
        if len(gp) >= 10:
            for idx in z.index[z.abs() > OUTLIER_Z]:
                n_out += 1
                ratio = gp[idx] / (10 ** med)
                direction = "偏高" if z[idx] > 0 else "偏低"
                add(idx, "中", "价格", f"价格显著{direction}（同类离群）",
                    gp[idx], f"约为同类中位数 {10 ** med:,.0f} 的 {ratio:.2g} 倍")
        vc = gp.value_counts()
        top_price, top_n = vc.index[0], vc.iloc[0]
        share = top_n / len(gp)
        if len(gp) >= PLACEHOLDER_MIN_ROWS and share >= PLACEHOLDER_SHARE:
            for idx in gp.index[gp == top_price]:
                add(idx, "中", "价格", "同类多数型号同一价格，疑似统一估算价",
                    top_price, f"同类 {share:.0%} 为此价格，价格类型标为“估算价”")
        stats.append({
            "来源": source, "设备二级分类": g["设备二级分类"].mode().iloc[0], "设备三级分类": cat,
            "型号数": len(g), "最低价": gp.min(), "P10": gp.quantile(.1), "中位数": gp.median(),
            "P90": gp.quantile(.9), "最高价": gp.max(), "离群条数": n_out,
            "最常见价格": top_price, "最常见价格占比": share,
        })

    model = df["设备型号"].astype(str)
    for idx in df.index[p > 0]:
        ps = str(int(p[idx])) if float(p[idx]).is_integer() else ""
        if len(ps) >= 4 and ps.rstrip("0") and ps in re.sub(r"\D", " ", model[idx]).split():
            add(idx, "低", "价格", "价格数字与型号中的数字相同，疑似按型号估价", p[idx], model[idx])
    return pd.DataFrame(stats)


def grade_price_inversion(df):
    rows = []
    med = df.groupby(["设备三级分类", "设备档次"])["_price"].median().unstack()
    for cat, r in med.iterrows():
        lo, mid, hi = r.get("低"), r.get("中"), r.get("高")
        pairs = [("低", lo, "中", mid), ("中", mid, "高", hi), ("低", lo, "高", hi)]
        bad = [f"{a}档中位价 {va:,.0f} > {b}档 {vb:,.0f}" for a, va, b, vb in pairs
               if pd.notna(va) and pd.notna(vb) and va > vb]
        if bad:
            rows.append({"来源": df["来源"].iloc[0], "设备三级分类": cat,
                         "低档中位价": lo, "中档中位价": mid, "高档中位价": hi, "问题": "；".join(bad)})
    return pd.DataFrame(rows)


def brand_conflicts(frames):
    all_brands = pd.concat([f[["来源", "厂商"]] for f in frames]).dropna()
    all_brands["厂商"] = all_brands["厂商"].astype(str).str.strip()
    b = all_brands.groupby("厂商")["来源"].agg(lambda s: "、".join(sorted(set(s)))).reset_index()
    b["中文名"] = b["厂商"].str.split("/").str[0].str.strip()
    b["英文名"] = b["厂商"].str.split("/").str[-1].str.replace(r"\s", "", regex=True).str.upper()
    rows = []
    for field in ("英文名", "中文名"):
        for key, g in b.groupby(field):
            if g["厂商"].nunique() > 1:
                rows.append({"冲突依据": f"{field}相同", "键": key,
                             "写法": " | ".join(f"{r.厂商}（{r.来源}）" for r in g.itertuples())})
    conflict = pd.DataFrame(rows).drop_duplicates("写法") if rows else pd.DataFrame(columns=["冲突依据", "键", "写法"])
    return conflict


def summary_rows(frames, headers, empties, issues):
    rows = []
    for df, header, empty in zip(frames, headers, empties):
        src = df["来源"].iloc[0]
        series = df["设备系列"].astype(str).str.strip()
        rows += [
            (src, "表头", "数据行数", len(df)),
            (src, "表头", "有效表头列数", len(header)),
            (src, "表头", "无表头的空列数（应删除）", empty),
            (src, "表头", "独有列", "、".join(c for c in header if c not in CORE_COLUMNS) or "无"),
            (src, "完整性", "设备系列为“/”占位", f"{(series == '/').sum()}（{(series == '/').mean():.1%}）"),
            (src, "完整性", "设备系列与型号完全相同", int((series == df["设备型号"].astype(str).str.strip()).sum())),
        ]
        if "机架高度(U)" in df:
            miss = df["机架高度(U)"].isna()
            hw = df["设备一级分类"] == "硬件"
            rows.append((src, "完整性", "硬件缺机架高度", f"{(miss & hw).sum()} / {hw.sum()}"))
        if "项目标签" in df:
            rows.append((src, "完整性", "项目标签有值", int(df["项目标签"].notna().sum())))
        grades = df["设备档次"].value_counts()
        rows.append((src, "取值", "设备档次分布", "，".join(f"{k}:{v}" for k, v in grades.items())))
        sub = issues[issues["来源"] == src]
        for (sev, cat, item), n in sub.groupby(["严重程度", "问题类别", "问题"]).size().items():
            rows.append((src, f"问题-{sev}-{cat}", item, int(n)))
    return pd.DataFrame(rows, columns=["来源", "检查项分组", "检查项", "结果"])


def write_report(out, sheets):
    with pd.ExcelWriter(out, engine="openpyxl") as writer:
        for name, frame in sheets.items():
            frame.to_excel(writer, sheet_name=name, index=False)
    wb = load_workbook(out)
    header_fill = PatternFill("solid", fgColor="1F4E78")
    sev_fill = {"高": "F8CBAD", "中": "FFE699", "低": "DDEBF7"}
    new_fill = PatternFill("solid", fgColor="E2EFDA")
    for ws in wb.worksheets:
        ws.freeze_panes = "A2"
        for cell in ws[1]:
            cell.font = Font(name="Arial", bold=True, color="FFFFFF")
            cell.fill = header_fill
            cell.alignment = Alignment(vertical="center", wrap_text=True)
        for row in ws.iter_rows(min_row=2):
            for cell in row:
                cell.font = Font(name="Arial")
        for i, col in enumerate(ws.columns, 1):
            width = max(len(str(c.value)) if c.value is not None else 0 for c in list(col)[:300])
            ws.column_dimensions[get_column_letter(i)].width = min(max(10, width * 1.6), 60)
        if ws.max_row > 1:
            ws.auto_filter.ref = ws.dimensions
        headers = [c.value for c in ws[1]]
        if "严重程度" in headers:
            k = headers.index("严重程度")
            for row in ws.iter_rows(min_row=2):
                color = sev_fill.get(row[k].value)
                if color:
                    row[k].fill = PatternFill("solid", fgColor=color)
        if ws.title == "字段规范建议":
            for row in ws.iter_rows(min_row=2):
                if row[1].value in ("新增", "改造"):
                    for cell in row:
                        cell.fill = new_fill
        for name in ("整机价格", "最低价", "P10", "中位数", "P90", "最高价", "最常见价格",
                     "低档中位价", "中档中位价", "高档中位价"):
            if name in headers:
                letter = get_column_letter(headers.index(name) + 1)
                for cell in ws[letter][1:]:
                    cell.number_format = "#,##0.##"
        if "最常见价格占比" in headers:
            letter = get_column_letter(headers.index("最常见价格占比") + 1)
            for cell in ws[letter][1:]:
                cell.number_format = "0%"
    wb.save(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--office", default=os.path.join(DATA_DIR, "办公设备数据.xlsx"))
    ap.add_argument("--dc", default=os.path.join(DATA_DIR, "DC基础数据.xlsx"))
    ap.add_argument("--out", default=os.path.join(DATA_DIR, "数据治理", f"设备数据体检报告_{date.today():%Y%m%d}.xlsx"))
    args = ap.parse_args()

    rate_keys = fetch_rate_categories()
    frames, headers, empties, stats, dups, inversions, issue_rows = [], [], [], [], [], [], []
    for path, source in ((args.office, "办公"), (args.dc, "DC")):
        df, header, empty = load_source(path, source)

        def add(idx, sev, cat, item, current, suggestion, df=df):
            issue_rows.append({
                "来源": df.at[idx, "来源"], "Excel行号": df.at[idx, "Excel行号"],
                "厂商": df.at[idx, "厂商"], "设备型号": df.at[idx, "设备型号"],
                "设备三级分类": df.at[idx, "设备三级分类"], "整机价格": df.at[idx, "_price"],
                "严重程度": sev, "问题类别": cat, "问题": item,
                "当前值": None if current is None else str(current), "建议/参考": suggestion,
            })

        text_issues(df, add)
        grade_issues(df, add)
        category_issues(df, add, rate_keys, source)
        dups.append(duplicate_issues(df, add))
        stats.append(price_issues(df, add, source))
        inversions.append(grade_price_inversion(df))
        frames.append(df)
        headers.append(header)
        empties.append(empty)

    issues = pd.DataFrame(issue_rows)
    issues["_s"] = issues["严重程度"].map(SEVERITY_ORDER)
    issues = issues.sort_values(["_s", "来源", "问题类别", "问题", "Excel行号"]).drop(columns="_s")

    brand_key = {}
    conflicts = brand_conflicts(frames)
    for w in conflicts["写法"]:
        for part in w.split(" | "):
            brand_key[part.split("（")[0]] = w
    for df in frames:
        hit = df["厂商"].astype(str).str.strip().map(brand_key)
        for idx in df.index[hit.notna()]:
            issues.loc[len(issues)] = {
                "来源": df.at[idx, "来源"], "Excel行号": df.at[idx, "Excel行号"], "厂商": df.at[idx, "厂商"],
                "设备型号": df.at[idx, "设备型号"], "设备三级分类": df.at[idx, "设备三级分类"],
                "整机价格": df.at[idx, "_price"], "严重程度": "中", "问题类别": "取值",
                "问题": "厂商写法与另一张表不一致", "当前值": df.at[idx, "厂商"], "建议/参考": hit[idx],
            }

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    sheets = {
        "汇总": summary_rows(frames, headers, empties, issues),
        "字段规范建议": pd.DataFrame(FIELD_SPEC, columns=["字段", "状态", "必填", "取值/格式", "说明"]),
        "问题明细": issues,
        "价格分布": pd.concat(stats, ignore_index=True),
        "重复型号": pd.concat(dups, ignore_index=True),
        "厂商写法冲突": conflicts,
        "档次价格倒挂": pd.concat(inversions, ignore_index=True),
    }
    write_report(args.out, sheets)
    print(f"报告已生成：{args.out}")
    print(issues.groupby(["来源", "严重程度"]).size().to_string())
    print(issues.groupby(["严重程度", "问题类别", "问题"]).size().to_string())


if __name__ == "__main__":
    main()
