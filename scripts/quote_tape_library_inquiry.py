#!/usr/bin/env python3
"""按标准维保口径回填磁带库询价表「1-磁带库」。

基准价（LTO5*1，与前端 layout4 一致）：
  P = 设备价格 × 维保费率 × 1.13

配置扩展（非整机倍增）：
  将 P 拆成「库体基础维保 B」+「单颗 LTO5 控制器维保 D5」
  增加控制器数量：只叠加控制器部分
  升级控制器代数：控制器部分按代际系数加价

  单价(LTOx*n) = B + n × D5 × k(x)
  其中 B = P×(1-α), D5 = P×α, α=控制器占比
"""
from __future__ import annotations

import re
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from app.database import SessionLocal  # noqa: E402
from app import matching  # noqa: E402

SRC = ROOT / "带库框架询价V2.xlsx"
OUT_WS = ROOT / "带库框架询价V2-已报价.xlsx"
OUT_DESKTOP = Path.home() / "Desktop" / "带库框架询价V2-已报价.xlsx"

SLA = "7*24*ND"
TAX = 1.13

# 控制器维保占 LTO5*1 整机维保价的比例（其余为库体/机械臂等基础维保）
# 磁带库维保中驱动器/控制器成本占比通常较高，取 40%
DRIVE_SHARE = 0.40

# 代际相对系数：取自系统联想框架中端/高端 7*24*ND 磁带库价相对 LTO5 的比值
# （仅借用相对比例，不借用联想绝对价）
# 中端：LTO5=1700, LTO6=2200, LTO7=2700, LTO8=3800
# 高端：LTO7=2800, LTO8=3900
GEN_FACTOR_STD = {
    "LTO5": 1700 / 1700,
    "LTO6": 2200 / 1700,
    "LTO7": 2700 / 1700,
    "LTO8": 3800 / 1700,
}
GEN_FACTOR_HIGH = {
    "LTO5": 1700 / 1700,
    "LTO6": 2200 / 1700,
    "LTO7": 2800 / 1700,
    "LTO8": 3900 / 1700,
}

DRIVE_HEADERS = [
    "LTO5*1", "LTO5*2", "LTO5*3",
    "LTO6*1", "LTO6*2", "LTO6*3",
    "LTO7*1", "LTO7*2", "LTO7*3",
    "LTO8*1", "LTO8*2", "LTO8*3",
]
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


def norm_end_level(raw) -> str:
    if not raw:
        return "中端"
    s = str(raw).strip()
    for level in ("超高端", "高端", "中端", "低端"):
        if s.startswith(level):
            return "高端" if level in ("高端", "超高端") else level
    return "中端"


def gen_factor(gen: str, end_level: str) -> float:
    table = GEN_FACTOR_HIGH if end_level == "高端" else GEN_FACTOR_STD
    return table[gen]


def config_price(base_lto5_1: float, gen: str, qty: int, end_level: str = "中端") -> float:
    """由 LTO5*1 标准整机价推导 LTOx*n 配置价。

    P = LTO5*1 整机维保（含 1 颗 LTO5 控制器）
    B = P × (1-α)  库体基础
    D5 = P × α     单颗 LTO5 控制器
    单价 = B + n × D5 × k(gen)
    """
    p = float(base_lto5_1)
    alpha = DRIVE_SHARE
    body = p * (1.0 - alpha)
    drive5 = p * alpha
    k = gen_factor(gen, end_level)
    return round(body + qty * drive5 * k, 2)


def read_sheet_rows(path: Path, sheet_name: str):
    with zipfile.ZipFile(path) as z:
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        sheets = [
            (
                s.attrib.get("name"),
                s.attrib.get(
                    "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
                ),
            )
            for s in wb.findall("m:sheets/m:sheet", NS)
        ]
        rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        rid = {rel.attrib["Id"]: rel.attrib["Target"] for rel in rels}
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            ss = ET.fromstring(z.read("xl/sharedStrings.xml"))
            for si in ss.findall("m:si", NS):
                shared.append("".join(t.text or "" for t in si.findall(".//m:t", NS)))
        target = None
        for name, r in sheets:
            if name == sheet_name:
                target = rid[r]
        if target is None:
            raise KeyError(sheet_name)
        if not target.startswith("xl/"):
            target = "xl/" + target
        root = ET.fromstring(z.read(target))

        def col_to_idx(col: str) -> int:
            n = 0
            for ch in col:
                n = n * 26 + (ord(ch) - 64)
            return n - 1

        rows_out = []
        for row in root.findall("m:sheetData/m:row", NS):
            cells = {}
            for c in row.findall("m:c", NS):
                ref = c.attrib.get("r", "")
                m = re.match(r"[A-Z]+", ref)
                if not m:
                    continue
                col = m.group(0)
                t = c.attrib.get("t")
                v = c.find("m:v", NS)
                if t == "s" and v is not None:
                    val = shared[int(v.text)]
                elif v is not None:
                    val = v.text
                else:
                    val = None
                cells[col_to_idx(col)] = val
            if cells:
                max_i = max(cells)
                rows_out.append([cells.get(i) for i in range(max_i + 1)])
        return rows_out


def parse_drive(h: str):
    m = re.fullmatch(r"(LTO[5-8])\*(\d+)", str(h).strip(), re.I)
    if not m:
        return None
    return "LTO" + m.group(1)[-1], int(m.group(2))


# 询价型号 → 设备库候选（原串匹配失败或不可靠时的人工别名）
# 3576-E9U / 3576-L5B：与 TS3310 同 MT=3576（分类表），设备库无独立条目，按 TS3310 计价
MODEL_ALIASES = {
    "7226 MODEL 1U3 MULTI-MEDIA ENCLOSURE": ("IBM", "7226-1U3"),
    "LTO5-140": ("DELL", "PowerVault 114X LTO5 140"),
    "3576-E9U": ("IBM", "TS3310"),
    "3576-L5B": ("IBM", "TS3310"),
}


def _lookup_ibm_exact_tape(db, model: str):
    """设备库中是否存在 IBM 磁带存储、型号完全一致的条目。"""
    from sqlalchemy import func
    from app.models.device_inventory import DeviceInventory

    q = (model or "").strip()
    if not q:
        return None
    return (
        db.query(DeviceInventory)
        .filter(
            DeviceInventory.manufacturer.ilike("%IBM%"),
            func.upper(func.trim(DeviceInventory.model_number)) == q.upper(),
            DeviceInventory.tertiary_category.ilike("%磁带%"),
        )
        .first()
    )


def match_quote(db, brand: str, model: str) -> dict:
    """标准口径匹配并计算含税13%单价。"""
    brand_try = (brand or "").replace("|", "&").split("&")[0].strip()
    brand_l = (brand or "").strip().lower()
    is_lenovo = brand_l in ("lenovo", "联想", "联想/lenovo") or "lenovo" in brand_l or "联想" in brand_l

    # Lenovo：若存在与 IBM 完全同型号的磁带库条目，强制与 IBM 同价
    if is_lenovo:
        ibm_row = _lookup_ibm_exact_tape(db, model)
        if ibm_row is not None:
            alt = matching.match_device(db, "IBM", model.strip(), None, "hybrid")
            if alt and str(alt.get("matched_model") or "").strip().upper() == model.strip().upper():
                result = dict(alt)
                result["_alias_note"] = f"Lenovo 与 IBM 型号一致，按 IBM {model.strip()} 同价"
                # 跳过后续别名逻辑，直接进入计价
                return _finalize_quote(result, model)

    result = matching.match_device(
        db,
        manufacturer=brand_try or brand or "",
        model=model,
        category=None,
        source="hybrid",
    )

    # 别名兜底
    key = re.sub(r"\s+", " ", (model or "").upper()).strip()
    alias = MODEL_ALIASES.get(key)
    need_alias = (
        result is None
        or not result.get("matched_model")
        or float(result.get("match_rate") or 0) < 70
        or float(result.get("device_price") or 0) <= 0
        or ("磁带" not in (result.get("tertiary_category") or "")
            and "Tape" not in (result.get("matched_model") or ""))
    )
    if need_alias and alias:
        a_brand, a_model = alias
        alt = matching.match_device(db, a_brand, a_model, None, "hybrid")
        if alt and float(alt.get("match_rate") or 0) >= 70:
            result = dict(alt)
            result["_alias_note"] = f"按别名匹配：{a_brand} {a_model}"
    elif need_alias and key.startswith("7226") and "1U3" in key:
        alt = matching.match_device(db, "IBM", "7226-1U3", None, "hybrid")
        if alt and float(alt.get("match_rate") or 0) >= 70:
            result = dict(alt)
            result["_alias_note"] = "按别名匹配：IBM 7226-1U3"
    # Lenovo 无精确 IBM 同型号、且自身匹配不可靠时：再试 IBM 精确型号
    elif need_alias and is_lenovo:
        alt = matching.match_device(db, "IBM", model.strip(), None, "hybrid")
        if (
            alt
            and str(alt.get("matched_model") or "").strip().upper() == model.strip().upper()
            and "磁带" in (alt.get("tertiary_category") or "")
        ):
            result = dict(alt)
            result["_alias_note"] = f"Lenovo 无可靠库价，按 IBM {model.strip()} 同价"
    return _finalize_quote(result, model)


def _finalize_quote(result, model: str) -> dict:
    if not result:
        return {
            "status": "unmatched",
            "matched_model": None,
            "match_rate": 0,
            "device_price": None,
            "rate": None,
            "pretax": None,
            "unit_tax13": None,
            "message": "未匹配到设备",
        }
    dp = float(result.get("device_price") or 0)
    rate = float(result.get("rate") or 0)
    match_rate = float(result.get("match_rate") or 0)
    matched_model = result.get("matched_model")
    pretax = dp * rate
    unit = round(pretax * TAX, 2)

    tertiary = (result.get("tertiary_category") or "").strip()
    # 磁带库询价：拒绝匹配到非磁带存储类目（如存储扩展柜 S3200）
    tape_ok = ("磁带" in tertiary) or ("Tape" in (matched_model or ""))

    # 无效匹配：无型号 / 匹配率过低 / 单价为 0 / 非磁带类
    if not matched_model or match_rate < 70 or unit <= 0 or not tape_ok:
        reason = "未可靠匹配，需人工确认"
        if matched_model and not tape_ok:
            reason = f"匹配到非磁带类目（{tertiary or '空'} → {matched_model}），已弃用"
        elif match_rate < 70:
            reason = "匹配率<70%，已弃用"
        elif unit <= 0:
            reason = "无有效价格"
        return {
            "status": "unmatched",
            "matched_model": matched_model,
            "match_rate": match_rate,
            "device_price": dp or None,
            "rate": rate or None,
            "pretax": pretax if unit > 0 else None,
            "unit_tax13": None,
            "manufacturer": result.get("manufacturer"),
            "primary_category": result.get("primary_category"),
            "secondary_category": result.get("secondary_category"),
            "tertiary_category": tertiary,
            "message": reason,
        }

    msg = ""
    if result.get("_alias_note"):
        msg = result["_alias_note"]
    if match_rate < 85:
        msg = (msg + "；" if msg else "") + "匹配率偏低，建议人工确认"
    # 询价型号主干需出现在匹配型号中（避免 TS3200→S3200 这类子串误判反向成立）
    norm_q = re.sub(r"[\s\-_/]", "", (model or "").upper())
    norm_m = re.sub(r"[\s\-_/]", "", (matched_model or "").upper())
    if norm_q and norm_m and norm_q not in norm_m and not result.get("_alias_note"):
        msg = (msg + "；" if msg else "") + f"匹配型号与询价型号差异较大（→{matched_model}）"

    return {
        "status": "ok",
        "matched_model": matched_model,
        "match_rate": match_rate,
        "device_price": dp,
        "rate": rate,
        "pretax": pretax,
        "unit_tax13": unit,
        "manufacturer": result.get("manufacturer"),
        "primary_category": result.get("primary_category"),
        "secondary_category": result.get("secondary_category"),
        "tertiary_category": tertiary,
        "message": msg,
    }


def main():
    if not SRC.exists():
        raise FileNotFoundError(SRC)

    raw_rows = read_sheet_rows(SRC, "1-磁带库")
    assert raw_rows and raw_rows[0][0] == "大类"
    print(f"Parsed {len(raw_rows) - 1} models from {SRC}")

    db = SessionLocal()
    quotes = []
    try:
        for row in raw_rows[1:]:
            while len(row) < 5:
                row.append(None)
            cat, brand, model, mt, end_raw = row[0], row[1], row[2], row[3], row[4]
            if isinstance(model, str):
                model = model.replace("\n", " ").strip()
            if not model:
                continue
            q = match_quote(db, brand or "", model)
            q.update({
                "cat": cat,
                "brand": brand,
                "model": model,
                "mt": mt,
                "end_raw": end_raw,
            })
            quotes.append(q)
            print(
                f"{q['status']:9} {str(brand):10} {model:40} "
                f"-> {q.get('matched_model')} "
                f"rate={q.get('rate')} dp={q.get('device_price')} "
                f"tax13={q.get('unit_tax13')} match={q.get('match_rate')}"
            )
    finally:
        db.close()

    wb = Workbook()
    header_font = Font(name="Arial", size=11, bold=True)
    text_font = Font(name="Arial", size=11)
    price_font = Font(name="Arial", size=11, color="0000FF")
    fill_header = PatternFill("solid", fgColor="D9E2F3")
    fill_ok = PatternFill("solid", fgColor="E8F5E9")
    fill_warn = PatternFill("solid", fgColor="FFF3CD")
    fill_miss = PatternFill("solid", fgColor="FFEBEE")
    center = Alignment(horizontal="center", vertical="center", wrap_text=True)
    thin = Border(
        left=Side(style="thin", color="B0B0B0"),
        right=Side(style="thin", color="B0B0B0"),
        top=Side(style="thin", color="B0B0B0"),
        bottom=Side(style="thin", color="B0B0B0"),
    )

    # --- 报价说明 ---
    note = wb.active
    note.title = "报价说明"
    ok_n = sum(1 for q in quotes if q["status"] == "ok")
    p_demo = 8475.0
    demo_lto52 = config_price(p_demo, "LTO5", 2, "中端")
    demo_lto61 = config_price(p_demo, "LTO6", 1, "中端")
    demo_lto83 = config_price(p_demo, "LTO8", 3, "中端")
    k6 = GEN_FACTOR_STD["LTO6"]
    k8 = GEN_FACTOR_STD["LTO8"]
    logic_lines = [
        ("磁带库询价 — 报价说明（标准口径）", ""),
        ("", ""),
        ("报价口径", "标准维保口径（非联想框架）"),
        ("LTO5*1 基准价", "P = 设备价格 × 维保费率 × 1.13（系统标准价，整机维保）"),
        ("税率", "13%（对应系统导出 layout4）"),
        ("服务级别", f"{SLA}（系数 1.0，不额外加价）"),
        ("匹配来源", "device_inventory hybrid 三层匹配"),
        ("Lenovo 同价规则", "Lenovo 型号与 IBM 完全一致时，强制按 IBM 同型号设备价计价"),
        ("回填范围", "「1-磁带库」全部机型的 LTO5*1 ~ LTO8*3 列"),
        ("", ""),
        ("【配置扩展逻辑】（非整机倍增）", ""),
        ("业务含义", "LTO5*1=库体+1颗LTO5控制器；LTO5*2=同库体再多1颗控制器；LTO6*1=控制器升级为LTO6"),
        ("价格分拆", f"P = 库体基础B + 单颗LTO5控制器D5；α={DRIVE_SHARE:.0%}（控制器占比），B=P×{1-DRIVE_SHARE:.0%}，D5=P×{DRIVE_SHARE:.0%}"),
        ("通项公式", "单价(LTOx*n) = B + n × D5 × k(x) = P×(1-α) + n × P×α × k(x)"),
        ("数量扩展", "同代增加控制器：只叠加 D5×k，不翻倍整机价；LTO5*2 = B+2×D5 = P×(1+α) ≠ 2P"),
        ("代数升级", "升级控制器代数：k 取代际系数，放大控制器部分；库体B不变"),
        ("代际系数k", "相对LTO5：中端 k6=2200/1700、k7=2700/1700、k8=3800/1700；高端LTO7/8用2800、3900（来源：系统框架价相对比）"),
        ("", ""),
        ("【MSL2024 验算】P=8475", ""),
        ("LTO5*1", f"{config_price(p_demo, 'LTO5', 1, '中端'):,.2f}  （=P）"),
        ("LTO5*2", f"{demo_lto52:,.2f}  （B+2×D5 = 8475×{1+DRIVE_SHARE:.2f}，而非 2×8475）"),
        ("LTO6*1", f"{demo_lto61:,.2f}  （B+D5×{k6:.4f}，高于LTO5*1）"),
        ("LTO8*3", f"{demo_lto83:,.2f}  （B+3×D5×{k8:.4f}）"),
        ("", ""),
        ("统计", f"成功匹配 {ok_n}/{len(quotes)} 台"),
        ("备注", "蓝色数字为写入单价（元/年，含税13%）。若需调整控制器占比α或代际系数，可改脚本参数后重算。"),
    ]
    for i, (a, b) in enumerate(logic_lines, 1):
        note.cell(i, 1).value = a
        note.cell(i, 2).value = b
        bold = (i == 1) or str(a).startswith("【")
        note.cell(i, 1).font = Font(name="Arial", size=11, bold=bold)
        note.cell(i, 2).font = Font(name="Arial", size=11)
    note.column_dimensions["A"].width = 28
    note.column_dimensions["B"].width = 105

    # --- 1-磁带库 ---
    ws = wb.create_sheet("1-磁带库")
    base_headers = ["大类", "品牌", "机型", "MT", "端型"] + DRIVE_HEADERS + [
        "匹配型号", "匹配率%", "设备价格", "维保费率", "未税单价", "备注",
    ]
    for col, h in enumerate(base_headers, 1):
        cell = ws.cell(1, col, h)
        cell.font = header_font
        cell.fill = fill_header
        cell.alignment = center
        cell.border = thin

    ws.cell(1, 6).comment = Comment(
        "LTO5*1=系统标准整机维保价P（含税13%）\n"
        f"LTOx*n = P×{1-DRIVE_SHARE:.0%}+n×P×{DRIVE_SHARE:.0%}×k(代际)\n"
        "增加控制器只叠加控制器部分，不倍增整机",
        "AI报价系统",
    )

    filled = 0
    for r_i, q in enumerate(quotes, start=2):
        for col, val in enumerate(
            [q["cat"], q["brand"], q["model"], q["mt"], q["end_raw"]], 1
        ):
            cell = ws.cell(r_i, col, val)
            cell.font = text_font
            cell.alignment = Alignment(vertical="center", wrap_text=True)
            cell.border = thin

        unit = q.get("unit_tax13")
        match_rate = float(q.get("match_rate") or 0)
        end_level = norm_end_level(q.get("end_raw"))
        if unit is not None:
            row_fill = fill_ok if match_rate >= 85 else fill_warn
            for j, h in enumerate(DRIVE_HEADERS):
                gen, n = parse_drive(h)
                price = config_price(unit, gen, n, end_level)
                cell = ws.cell(r_i, 6 + j, price)
                cell.font = price_font
                cell.alignment = center
                cell.number_format = '¥#,##0.00'
                cell.fill = row_fill
                cell.border = thin
                filled += 1
        else:
            for j in range(12):
                cell = ws.cell(r_i, 6 + j, None)
                cell.fill = fill_miss
                cell.border = thin

        extras = [
            q.get("matched_model"),
            q.get("match_rate"),
            q.get("device_price"),
            q.get("rate"),
            q.get("pretax"),
            q.get("message") or ("低匹配率，请人工确认" if 0 < match_rate < 85 else ""),
        ]
        for j, val in enumerate(extras):
            cell = ws.cell(r_i, 18 + j, val)
            cell.font = text_font
            cell.border = thin
            if j in (2, 4) and isinstance(val, (int, float)):
                cell.number_format = '#,##0.00'
            if j == 3 and isinstance(val, (int, float)):
                cell.number_format = '0.00%'

    widths = [10, 12, 42, 10, 14] + [12] * 12 + [28, 10, 12, 10, 12, 24]
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "F2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(base_headers))}{len(quotes) + 1}"

    # --- 匹配明细 ---
    detail = wb.create_sheet("匹配明细")
    d_headers = [
        "序号", "品牌", "询价机型", "匹配型号", "匹配率%", "设备价格",
        "维保费率", "未税单价", "含税13%单价(LTO*1)", "一级分类", "二级分类", "三级分类", "状态",
    ]
    for c, h in enumerate(d_headers, 1):
        cell = detail.cell(1, c, h)
        cell.font = header_font
        cell.fill = fill_header
        cell.border = thin
    for i, q in enumerate(quotes, start=1):
        vals = [
            i, q["brand"], q["model"], q.get("matched_model"), q.get("match_rate"),
            q.get("device_price"), q.get("rate"), q.get("pretax"), q.get("unit_tax13"),
            q.get("primary_category"), q.get("secondary_category"), q.get("tertiary_category"),
            q["status"],
        ]
        for c, val in enumerate(vals, 1):
            cell = detail.cell(i + 1, c, val)
            cell.font = text_font
            cell.border = thin
            if c in (6, 8, 9) and isinstance(val, (int, float)):
                cell.number_format = '¥#,##0.00'
            if c == 7 and isinstance(val, (int, float)):
                cell.number_format = '0.00%'
        fill = fill_ok if q["status"] == "ok" and float(q.get("match_rate") or 0) >= 85 else (
            fill_warn if q["status"] == "ok" else fill_miss
        )
        for c in range(1, len(d_headers) + 1):
            detail.cell(i + 1, c).fill = fill

    for i, w in enumerate([6, 12, 36, 28, 10, 12, 10, 12, 18, 10, 12, 12, 10], 1):
        detail.column_dimensions[get_column_letter(i)].width = w

    # --- 配置试算（以 MSL2024 为例拆解）---
    calc = wb.create_sheet("配置试算-MSL2024")
    calc_rows = [
        ("参数", "值", "说明"),
        ("P (LTO5*1)", p_demo, "系统标准整机维保含税价"),
        ("α 控制器占比", DRIVE_SHARE, "单颗LTO5控制器占P的比例"),
        ("B 库体基础", round(p_demo * (1 - DRIVE_SHARE), 2), "P×(1-α)，不随控制器数量/代数倍增"),
        ("D5 单颗LTO5控制器", round(p_demo * DRIVE_SHARE, 2), "P×α"),
        ("", "", ""),
        ("配置", "单价", "计算式"),
    ]
    for r, row in enumerate(calc_rows, 1):
        for c, val in enumerate(row, 1):
            cell = calc.cell(r, c, val)
            cell.font = header_font if r in (1, 7) else text_font
            cell.border = thin
            if r == 1 or r == 7:
                cell.fill = fill_header
            if isinstance(val, float) and c == 2 and r > 1:
                cell.number_format = '¥#,##0.00' if r != 3 else '0%'
                if r == 3:
                    cell.number_format = '0%'

    r = 8
    for h in DRIVE_HEADERS:
        gen, n = parse_drive(h)
        price = config_price(p_demo, gen, n, "中端")
        k = gen_factor(gen, "中端")
        expr = f"B + {n}×D5×{k:.4f} = {p_demo*(1-DRIVE_SHARE):.2f} + {n}×{p_demo*DRIVE_SHARE:.2f}×{k:.4f}"
        calc.cell(r, 1, h).font = text_font
        calc.cell(r, 2, price).font = price_font
        calc.cell(r, 2).number_format = '¥#,##0.00'
        calc.cell(r, 3, expr).font = text_font
        for c in range(1, 4):
            calc.cell(r, c).border = thin
            calc.cell(r, c).fill = fill_ok
        r += 1
    for i, w in enumerate([18, 14, 70], 1):
        calc.column_dimensions[get_column_letter(i)].width = w

    wb.save(OUT_WS)
    wb.save(OUT_DESKTOP)
    print(f"\nfilled_cells={filled}, ok={ok_n}/{len(quotes)}")
    print(f"DRIVE_SHARE={DRIVE_SHARE}, factors_std={ {k: round(v,4) for k,v in GEN_FACTOR_STD.items()} }")
    print(f"MSL2024 demo: LTO5*1={config_price(p_demo,'LTO5',1):.2f} "
          f"LTO5*2={demo_lto52:.2f} LTO6*1={demo_lto61:.2f} LTO8*3={demo_lto83:.2f}")
    print(f"saved: {OUT_WS}")
    print(f"saved: {OUT_DESKTOP}")

    v = load_workbook(OUT_WS)
    s = v["1-磁带库"]
    print("Sheets:", v.sheetnames)
    for rr in [2, 5]:
        print(
            rr,
            s.cell(rr, 3).value,
            "LTO5*1", s.cell(rr, 6).value,
            "LTO5*2", s.cell(rr, 7).value,
            "LTO6*1", s.cell(rr, 9).value,
            "LTO8*3", s.cell(rr, 17).value,
        )


if __name__ == "__main__":
    main()
