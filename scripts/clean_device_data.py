"""设备基础数据清洗：统一办公设备数据.xlsx 与 DC基础数据.xlsx 的表头，并修正确定性问题。

用法：
    python scripts/clean_device_data.py [--office PATH] [--dc PATH] [--out-dir DIR]

处理规则（不改动源文件，结果写到 out-dir）：
- 删除无表头的空列；两表统一为同一套表头
- 厂商/系列/型号/备注去首尾空格，换行和制表符替换为空格
- 设备型号全角字符转半角
- 设备系列“/”占位改为空值
- 备注为纯数字（项目号）的移到项目标签
- 统一跨表厂商写法（BRAND_CANONICAL）
- 删除规范化后完全重复的行
- 新增“是否可维保”：疑似配件/耗材标“否”
- 新增“数据状态”：同型号多价格、同型号多分类、价格≤0、档次非法的行标“待核实”
另输出清洗记录工作簿：修改记录 + 待核实清单。
"""

import argparse
import os
import re
import shutil
import sys
from copy import copy
from datetime import date

import pandas as pd
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from audit_device_data import VALID_GRADES, accessory_mask  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")

STANDARD_HEADER = [
    "厂商", "设备系列", "设备型号", "业务场景", "设备一级分类", "设备二级分类", "设备三级分类",
    "备注", "整机价格", "设备档次", "机架高度(U)", "项目标签", "是否可维保", "数据状态",
]
DEDUP_COLUMNS = STANDARD_HEADER[:12]
CLEAN_TEXT_COLUMNS = ["厂商", "设备系列", "设备型号", "备注"]
BRAND_CANONICAL = {
    "光电通/toec": "光电通/TOEC",
    "超越申泰/SuperShine": "超越申泰/ChaoyueShentai",
}


def to_halfwidth(s):
    out = []
    for ch in s:
        code = ord(ch)
        if 0xFF01 <= code <= 0xFF5E:
            out.append(chr(code - 0xFEE0))
        elif code == 0x3000:
            out.append(" ")
        else:
            out.append(ch)
    return "".join(out)


def clean_text(value):
    if value is None:
        return None
    s = re.sub(r"[\r\n\t]+", " ", str(value))
    s = re.sub(r" {2,}", " ", s).strip()
    return s


def build_plan(path, source):
    """返回 (清洗后的 DataFrame, 修改记录列表)。DataFrame 以源 Excel 行号为索引。"""
    raw = pd.read_excel(path, dtype=object)
    raw = raw[[c for c in raw.columns if not str(c).startswith("Unnamed")]]
    raw.index = raw.index + 2
    df = raw.copy()
    for col in STANDARD_HEADER:
        if col not in df:
            df[col] = None
    df = df[STANDARD_HEADER].astype(object).where(df[STANDARD_HEADER].notna(), None)
    log = []

    def change(row, col, new, reason):
        old = df.at[row, col]
        if old == new or (old is None and new is None):
            return
        log.append({"文件": source, "原Excel行号": row, "字段": col, "原值": old, "新值": new, "原因": reason})
        df.at[row, col] = new

    for row in df.index:
        for col in CLEAN_TEXT_COLUMNS:
            v = df.at[row, col]
            if v is None:
                continue
            new = clean_text(v)
            if col == "设备型号":
                new = clean_text(to_halfwidth(new))
            if new != str(v):
                reason = "全角转半角/空白清理" if col == "设备型号" and to_halfwidth(str(v)) != str(v) else "去除首尾空格/换行"
                change(row, col, new or None, reason)
        if df.at[row, "设备系列"] == "/":
            change(row, "设备系列", None, "系列“/”占位改为空值")
        remark = df.at[row, "备注"]
        if remark is not None and re.fullmatch(r"\d{4,}", str(remark)):
            tags = [t for t in str(df.at[row, "项目标签"] or "").split(",") if t]
            change(row, "项目标签", ",".join(tags + [str(remark)]), "纯数字备注移到项目标签")
            change(row, "备注", None, "纯数字备注移到项目标签")
        brand = df.at[row, "厂商"]
        if brand in BRAND_CANONICAL:
            change(row, "厂商", BRAND_CANONICAL[brand], "统一跨表厂商写法")

    key_frame = df[DEDUP_COLUMNS].astype(str)
    dup_rows = df.index[key_frame.duplicated(keep="first")]
    for row in dup_rows:
        first = df.index[(key_frame == key_frame.loc[row]).all(axis=1)][0]
        log.append({"文件": source, "原Excel行号": row, "字段": "(整行)", "原值": df.at[row, "设备型号"],
                    "新值": None, "原因": f"与第 {first} 行完全重复，删除"})
    df = df.drop(index=dup_rows)

    acc = accessory_mask(df, source)
    df["是否可维保"] = acc.map({True: "否", False: "是"})
    for row in df.index[acc]:
        log.append({"文件": source, "原Excel行号": row, "字段": "是否可维保", "原值": None, "新值": "否",
                    "原因": "疑似配件/耗材"})

    price = pd.to_numeric(df["整机价格"], errors="coerce")
    key = df["厂商"].astype(str).str.upper() + "|" + df["设备型号"].astype(str).str.upper()
    reasons = pd.Series([[] for _ in range(len(df))], index=df.index)
    n_price = price.groupby(key).transform("nunique")
    n_cat = df["设备三级分类"].groupby(key).transform("nunique")
    for row in df.index[n_price > 1]:
        reasons[row].append("同厂商同型号存在多个价格")
    for row in df.index[n_cat > 1]:
        reasons[row].append("同厂商同型号分到不同三级分类")
    for row in df.index[price.isna() | (price <= 0)]:
        reasons[row].append("整机价格为空、0 或负数")
    for row in df.index[~df["设备档次"].isin(VALID_GRADES)]:
        reasons[row].append("设备档次不是 高/中/低")
    pending = reasons.map(bool)
    df["数据状态"] = pending.map({True: "待核实", False: "有效"})
    df["_待核实原因"] = reasons.map("；".join)
    df["_key"] = key
    return df, log


def write_clean_workbook(src, dst, df):
    shutil.copyfile(src, dst)
    wb = load_workbook(dst)
    ws = wb.worksheets[0]

    header_cells = {ws.cell(1, c).value: c for c in range(1, ws.max_column + 1) if ws.cell(1, c).value}
    last_real = max(header_cells.values())
    if ws.max_column > last_real:
        ws.delete_cols(last_real + 1, ws.max_column - last_real)

    # 按标准表头顺序插入缺失列（办公表缺“机架高度(U)”，DC 表缺“项目标签”）
    for pos, name in enumerate(STANDARD_HEADER, 1):
        if ws.cell(1, pos).value != name:
            ws.insert_cols(pos)
            ws.cell(1, pos).value = name
    template = ws.cell(1, 1)
    for pos in range(1, len(STANDARD_HEADER) + 1):
        cell = ws.cell(1, pos)
        cell.font = copy(template.font)
        cell.fill = copy(template.fill)
        cell.alignment = copy(template.alignment)
        cell.border = copy(template.border)
    assert [ws.cell(1, c).value for c in range(1, len(STANDARD_HEADER) + 1)] == STANDARD_HEADER

    keep = set(df.index)
    for row in range(2, ws.max_row + 1):
        if row not in keep:
            continue
        for pos, name in enumerate(STANDARD_HEADER, 1):
            ws.cell(row, pos).value = df.at[row, name]

    for row in sorted(set(range(2, ws.max_row + 1)) - keep, reverse=True):
        ws.delete_rows(row)

    for name in ("是否可维保", "数据状态", "项目标签", "机架高度(U)"):
        ws.column_dimensions[get_column_letter(STANDARD_HEADER.index(name) + 1)].width = 12
    wb.save(dst)


def write_log_workbook(path, logs, pendings):
    wb = Workbook()
    ws = wb.active
    ws.title = "修改记录"
    headers = ["文件", "原Excel行号", "字段", "原值", "新值", "原因"]
    ws.append(headers)
    for r in logs:
        ws.append([r[h] for h in headers])

    ws2 = wb.create_sheet("待核实清单")
    headers2 = ["文件", "原Excel行号", "厂商", "设备系列", "设备型号", "设备三级分类", "整机价格",
                "设备档次", "待核实原因", "同型号价格集合", "确认价格", "确认意见"]
    ws2.append(headers2)
    for r in pendings:
        ws2.append([r.get(h) for h in headers2])

    ws3 = wb.create_sheet("说明")
    for line in [
        ["待核实清单填写说明"],
        ["1. 黄色列“确认价格”“确认意见”由业务人员填写；其余列勿改。"],
        ["2. 同型号多价格：在同组任一行填确认价格即可；若确属不同配置，请在确认意见写明区分方式（如补充型号后缀）。"],
        ["3. 价格为 0 或档次非法的行：直接填写正确值。"],
        ["示例：", "办公", 8355, "奔图/Pantum", "", "P3305DN", "打印机", 1900, "第", "设备档次不是 高/中/低", "",
         "", "档次改为 中"],
    ]:
        ws3.append(line)

    header_fill = PatternFill("solid", fgColor="1F4E78")
    input_fill = PatternFill("solid", fgColor="FFFF00")
    for sheet in (ws, ws2):
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        for cell in sheet[1]:
            cell.font = Font(name="Arial", bold=True, color="FFFFFF")
            cell.fill = header_fill
            cell.alignment = Alignment(vertical="center")
        for i in range(1, sheet.max_column + 1):
            sheet.column_dimensions[get_column_letter(i)].width = 18
    for row in ws2.iter_rows(min_row=1):
        for cell in row[10:12]:
            cell.fill = input_fill if cell.row > 1 else header_fill
    for sheet in wb.worksheets:
        for row in sheet.iter_rows(min_row=2):
            for cell in row:
                cell.font = Font(name="Arial")
    ws3["A1"].font = Font(name="Arial", bold=True)
    ws3.column_dimensions["A"].width = 100
    wb.save(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--office", default=os.path.join(DATA_DIR, "办公设备数据.xlsx"))
    ap.add_argument("--dc", default=os.path.join(DATA_DIR, "DC基础数据.xlsx"))
    ap.add_argument("--out-dir", default=os.path.join(DATA_DIR, "数据治理"))
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)
    stamp = f"{date.today():%Y%m%d}"

    all_logs, all_pending = [], []
    for src, source in ((args.office, "办公"), (args.dc, "DC")):
        df, log = build_plan(src, source)
        stem = os.path.splitext(os.path.basename(src))[0]
        dst = os.path.join(args.out_dir, f"{stem}_清洗后_{stamp}.xlsx")
        write_clean_workbook(src, dst, df)

        price = pd.to_numeric(df["整机价格"], errors="coerce")
        price_sets = price.groupby(df["_key"]).agg(
            lambda s: " / ".join(f"{p:,.0f}" for p in sorted(s.dropna().unique())))
        pend = df[df["数据状态"] == "待核实"].sort_values(["_key"])
        for row, r in pend.iterrows():
            all_pending.append({
                "文件": source, "原Excel行号": row, "厂商": r["厂商"], "设备系列": r["设备系列"],
                "设备型号": r["设备型号"], "设备三级分类": r["设备三级分类"], "整机价格": price[row],
                "设备档次": r["设备档次"], "待核实原因": r["_待核实原因"], "同型号价格集合": price_sets[r["_key"]],
            })
        all_logs += log
        print(f"[{source}] 输出 {dst}")
        print(f"   行数 {len(df)}，修改记录 {len(log)} 条，待核实 {len(pend)} 行，"
              f"不可维保 {(df['是否可维保'] == '否').sum()} 行")
        print("   " + pd.Series([r['原因'] for r in log]).value_counts().to_string().replace("\n", "\n   "))

    log_path = os.path.join(args.out_dir, f"设备数据清洗记录_{stamp}.xlsx")
    write_log_workbook(log_path, all_logs, all_pending)
    print(f"清洗记录：{log_path}")


if __name__ == "__main__":
    main()
