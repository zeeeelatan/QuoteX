"""Copy the host workbook and price memory and disks at chassis capacity.

Reads pilot/DC基础数据-修正版.xlsx and writes pilot/DC基础数据-满配.xlsx.
Does not overwrite the source workbook.
"""
import shutil
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "pilot" / "DC基础数据-修正版.xlsx"
OUT = ROOT / "pilot" / "DC基础数据-满配.xlsx"

F = Font(name="Arial", size=10)
FB = Font(name="Arial", size=10, bold=True)
FT = Font(name="Arial", size=14, bold=True)
FI = Font(name="Arial", size=10, color="0000FF", italic=True)
YEL = PatternFill("solid", fgColor="FFFF00")
WRAP = Alignment(wrap_text=True, vertical="center")

# Only counts already stated in the field notes. Drive bays stay blank.
SLOTS = {"SR550": 12, "SR590": 16}


def scaled(row, src, value_col, count_col):
    base = (
        f'IFERROR(INDEX(标准配置模板!${value_col}$2:${value_col}$60,'
        f'MATCH($M{row},标准配置模板!$A$2:$A$60,0)),"")'
    )
    count = (
        f'IFERROR(INDEX(标准配置模板!${count_col}$2:${count_col}$60,'
        f'MATCH($M{row},标准配置模板!$A$2:$A$60,0)),"")'
    )
    return (
        f'=IF($M{row}="","",'
        f'IF(OR({src}{row}="",NOT(ISNUMBER({src}{row})),{count}="",{count}=0,{base}=""),{base},'
        f'ROUND({src}{row}*{base}/{count},0)))'
    )


def basis(row):
    inner = (
        f'IF(AND($N{row}="标准",$O{row}=INDEX(标准配置模板!$D$2:$D$60,MATCH($M{row},标准配置模板!$A$2:$A$60,0)),'
        f'ISNUMBER(SEARCH("|"&$E{row}&"|",INDEX(标准配置模板!$F$2:$F$60,MATCH($M{row},标准配置模板!$A$2:$A$60,0))))),'
        f'INDEX(标准配置模板!$E$2:$E$60,MATCH($M{row},标准配置模板!$A$2:$A$60,0)),"参数推算")'
    )
    return (
        f'=IF($M{row}="","原价保留（未锚定）",IF(AB{row}="","缺CPU键",'
        f'IF(OR(ISNUMBER(AW{row}),ISNUMBER(AX{row})),"满配",{inner})))'
    )


def patch_templates(ws):
    ws.cell(1, 16, "标准内存条数").font = FB
    ws.cell(1, 17, "标准硬盘块数").font = FB
    written = 0
    for row in range(2, 61):
        if not ws.cell(row, 1).value:
            continue
        ws.cell(
            row, 16,
            f'=SUMIFS(标准配置BOM!$C:$C,标准配置BOM!$A:$A,A{row},标准配置BOM!$D:$D,"内存")',
        ).font = F
        ws.cell(
            row, 17,
            f'=SUMIFS(标准配置BOM!$C:$C,标准配置BOM!$A:$A,A{row},标准配置BOM!$D:$D,"硬盘")',
        ).font = F
        ws.cell(row, 16).number_format = "0"
        ws.cell(row, 17).number_format = "0"
        written += 1
    if written < 30:
        raise SystemExit(f"标准配置模板只写了 {written} 行，中止")


def patch_devices(ws):
    filled = []
    for row in range(2, ws.max_row + 1):
        if ws.cell(row, 5).value is None and ws.cell(row, 13).value is None:
            continue
        ws.cell(row, 23, scaled(row, "AW", "J", "P")).font = F
        ws.cell(row, 24, scaled(row, "AX", "K", "Q")).font = F
        ws.cell(row, 23).number_format = "#,##0"
        ws.cell(row, 24).number_format = "#,##0"
        ws.cell(row, 32, basis(row)).font = F
        if not ws.cell(row, 13).value:
            continue
        for col in (49, 50):
            cell = ws.cell(row, col)
            cell.font = FI
            cell.fill = YEL
        model = str(ws.cell(row, 5).value or "").strip()
        if model in SLOTS:
            cell = ws.cell(row, 49, SLOTS[model])
            cell.font = FI
            cell.fill = YEL
            cell.number_format = "0"
            filled.append((ws.title, model, row))
    return filled


def patch_readme(ws):
    ws["A1"] = "DC 基础数据 · 主机设备满配"
    ws["A1"].font = FT
    ws.insert_rows(3)
    ws.cell(3, 1, "满配").font = FB
    ws.cell(
        3, 2,
        "填了内存槽数或最大硬盘位数的型号，内存和硬盘按本机机箱插满重算，零件仍用模板里的标准条和标准盘。"
        "没填的型号继续用模板标准件数。CPU 颗数仍由模板插座类决定。RAID 和 GPU 仍用模板数量。"
        "整框加总仍用模板标准节点，不跟某一行的槽位走。"
        "目前只预填了 SR550 的 12 个内存槽和 SR590 的 16 个内存槽，盘位都留空。"
        "上一版 DC基础数据-修正版.xlsx 不改。",
    ).font = F
    ws.cell(3, 2).alignment = WRAP
    ws.row_dimensions[3].height = 48


def patch_fields(ws):
    notes = {
        "内存槽数": "有数字时，内存 = 槽数 ×（模板内存 ÷ 模板标准条数）。留空则用模板标准条数。目前只填了 SR550=12、SR590=16。",
        "最大硬盘位数": "有数字时，硬盘 = 盘位数 ×（模板硬盘 ÷ 模板标准块数）。留空则用模板标准块数。不加扩展柜。",
        "CPU插槽数": "CPU 颗数仍由模板插座类决定，这一列只做核对，不单独改 CPU 数量。",
    }
    seen = set()
    for row in range(5, ws.max_row + 1):
        name = ws.cell(row, 1).value
        if name in notes:
            ws.cell(row, 4, notes[name]).alignment = WRAP
            seen.add(name)
    missing = set(notes) - seen
    if missing:
        raise SystemExit(f"字段说明缺 {missing}")


def patch_frame(ws):
    extra = "整框用的是模板标准节点，不读取设备库里某一行的内存槽数或硬盘位数。"
    text = ws["A2"].value or ""
    if extra not in text:
        ws["A2"] = text + extra


def main():
    if not SRC.exists():
        raise SystemExit(f"找不到 {SRC}")
    shutil.copy(SRC, OUT)
    wb = load_workbook(OUT)
    patch_templates(wb["标准配置模板"])
    filled = patch_devices(wb["设备库"]) + patch_devices(wb["工作站"])
    patch_readme(wb["说明"])
    patch_fields(wb["字段说明"])
    patch_frame(wb["整框加总"])
    wb.save(OUT)
    print(f"written: {OUT}")
    print(f"预填槽位: {filled}")


if __name__ == "__main__":
    main()
