"""改正第十七批抽查未通过的 SVN 与华耀 AG 行。不重跑第十七批写入脚本。"""
from __future__ import annotations

import os
import subprocess
from datetime import datetime
from pathlib import Path

import xlrd
from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import SessionLocal, engine
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct
from app.models.security_pricing import SecurityDevice

ROOT = Path(__file__).resolve().parents[2]
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_安全_20261222.xlsx"
CN_XLS = ROOT / "data" / "device_specs" / "Huawei_SVN5600_5800_V200R003_硬件规格速查表_03.xls"
EN_XLS = ROOT / "data" / "device_specs" / "Huawei_SVN5600_5800_Series_V200R003_Hardware_Specifications_03.xls"
CN_PDF = ROOT / "data" / "device_specs" / "pdfs" / "Huawei_SVN5600_5800_hw_spec_cn.pdf"
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
HUAWEI = "华为/HUAWEI"
ARRAY = "华耀/Array"
CN_URL = "https://support.huawei.ru/enterprise/zh/doc/EDOC1000057191"
EN_URL = "https://support.huawei.ru/enterprise/en/doc/EDOC1000057185"
GUIDE_URL = "https://support.huawei.ru/enterprise/en/doc/EDOC1000057175"
SVN5800C_URL = "https://support.huawei.ru/enterprise/en/security/svn5800-c-pid-21234781"
PDF_NAME = "Huawei_SVN5600_5800_hw_spec_cn.pdf"
WRITE_ROWS = [
    ("SEC-00867", "SVN5630", 47961, 1),
    ("SEC-00868", "SVN5660", 47962, 2),
    ("SEC-00870", "SVN5830", 47963, 3),
    ("SEC-00871", "SVN5850", 47964, 3),
    ("SEC-00872", "SVN5860", 47965, 4),
    ("SEC-00873", "SVN5880", 47966, 5),
]
DETAIL_ROWS = {
    "SEC-00867": 822,
    "SEC-00868": 823,
    "SEC-00869": 824,
    "SEC-00870": 825,
    "SEC-00871": 826,
    "SEC-00872": 827,
    "SEC-00873": 828,
    "SEC-00880": 834,
    "SEC-00884": 837,
}
SKIP_CN_ROWS = {0, 1, 3, 11, 14, 24, 27, 34, 41}
AG100_BASIS = (
    "重新打开华耀中国彩页 data/device_specs/pdfs/Array_AG_cn_brochure.pdf。"
    "封面写的是 AG100 v5。第 8 页产品规格表列名是 AG100 v5，不是 AG100 V5。"
    "型号名称按官方参数页保持 AG100 v5。别名仍保留 AG100v5，没有覆盖已有别名。"
    "规格号仍是 47959，已写入的 14 个字段没有改。判定仍是写法偏差改名。"
)
AG1150_BASIS = (
    "重新打开华耀中国彩页 data/device_specs/pdfs/Array_AG_cn_brochure.pdf。"
    "第 8 页产品规格表列名是 AG1150 v5，不是 AG1150 V5。"
    "型号名称按官方参数页保持 AG1150 v5。别名仍保留 AG1150v5。"
    "规格号仍是 47960，已写入的 14 个字段没有改。判定仍是写法偏差改名。"
)
SVN5800C_BASIS = (
    "已打开官网硬件规格表，表头是 SVN5880-C，没有写出 SVN5800-C。"
    "支持页 https://support.huawei.ru/enterprise/en/security/svn5800-c-pid-21234781 列出 SVN5800-C，并挂了同一份硬件规格表。"
    "已打开硬件指南 https://support.huawei.ru/enterprise/en/doc/EDOC1000057175 ，正文列出 SVN5630、SVN5660、SVN5830、SVN5850、SVN5860、SVN5880、SVN5880-C，没有写出 SVN5800-C。"
    "没有把 SVN5880-C 的规格抄到 SVN5800-C，也没有改名。"
)
KEEP_SPECS = {
    47959: ("AG100 v5", 14, "Array_AG_cn_brochure.pdf"),
    47960: ("AG1150 v5", 14, "Array_AG_cn_brochure.pdf"),
}


def cell_text(value) -> str:
    if isinstance(value, float) and value == int(value):
        value = int(value)
    text_value = str(value).replace("\r", "\n")
    parts = [part.strip() for part in text_value.split("\n") if part.strip()]
    return " ".join(parts)


def bom_for(model: str, raw: str) -> str:
    text_value = cell_text(raw)
    if "：" not in text_value and ":" not in text_value:
        return text_value
    for part in str(raw).replace("\r", "\n").split("\n"):
        line = part.strip()
        if line.startswith(model + "：") or line.startswith(model + ":"):
            return line.replace(":", "：", 1) if line.startswith(model + ":") else line
    raise RuntimeError(("bom", model, raw))


def height_from_size(size: str) -> str:
    if "（1U）" in size or "(1U)" in size:
        return "1U"
    if "（3U）" in size or "(3U)" in size:
        return "3U"
    raise RuntimeError(("height", size))


def load_sheet(path: Path, index: int):
    if not path.is_file():
        raise RuntimeError(("missing", path))
    return xlrd.open_workbook(str(path)).sheet_by_index(index)


def chinese_fields(model: str, col: int) -> list[tuple[str, str, str]]:
    sheet = load_sheet(CN_XLS, 2)
    header = cell_text(sheet.cell_value(1, col))
    allowed = {
        "SVN5630": "SVN5630",
        "SVN5660": "SVN5660",
        "SVN5830": "SVN5830/5850",
        "SVN5850": "SVN5830/5850",
        "SVN5860": "SVN5860",
        "SVN5880": "SVN5880/5880-C",
    }
    if header != allowed[model]:
        raise RuntimeError(("header", model, header))
    fields = []
    size_value = None
    for row in range(sheet.nrows):
        if row in SKIP_CN_ROWS:
            continue
        name = cell_text(sheet.cell_value(row, 0))
        raw = sheet.cell_value(row, col)
        if not name:
            continue
        value = bom_for(model, raw) if name == "BOM编码" else cell_text(raw)
        if not value:
            raise RuntimeError(("empty", model, name))
        fields.append(("硬件规格", name, value))
        if name.startswith("外形尺寸"):
            size_value = value
            fields.append(("硬件规格", "机箱高度", height_from_size(value)))
    if size_value is None:
        raise RuntimeError(("size", model))
    if model == "SVN5880" and any("02359833" in value for _, _, value in fields):
        raise RuntimeError("copied SVN5880-C BOM")
    if model == "SVN5830" and any("02359828" in value for _, name, value in fields if name == "BOM编码"):
        raise RuntimeError("copied SVN5850 BOM")
    if model == "SVN5850" and any("02359829" in value for _, name, value in fields if name == "BOM编码"):
        raise RuntimeError("copied SVN5830 BOM")
    return fields


def english_header_ok() -> None:
    sheet = load_sheet(EN_XLS, 2)
    headers = [cell_text(sheet.cell_value(1, col)) for col in range(1, 6)]
    if headers != ["SVN5630", "SVN5660", "SVN5830/5850", "SVN5860", "SVN5880/5880-C"]:
        raise RuntimeError(("en header", headers))
    cn = load_sheet(CN_XLS, 2)
    cn_headers = [cell_text(cn.cell_value(1, col)) for col in range(1, 6)]
    if cn_headers != headers:
        raise RuntimeError(("cn header", cn_headers))
    if any("SVN5800-C" in cell_text(cn.cell_value(row, col)) for row in range(cn.nrows) for col in range(cn.ncols)):
        raise RuntimeError("cn table writes SVN5800-C")
    if any("SVN5800-C" in cell_text(sheet.cell_value(row, col)) for row in range(sheet.nrows) for col in range(sheet.ncols)):
        raise RuntimeError("en table writes SVN5800-C")
    cn_bom = [cell_text(cn.cell_value(2, col)) for col in range(1, 6)]
    en_bom = [cell_text(sheet.cell_value(2, col)) for col in range(1, 6)]
    expected = [
        "02359824",
        "02359830",
        "SVN5830：02359829 SVN5850：02359828",
        "02359831",
        "SVN5880：02359832 SVN5880-C：02359833",
    ]
    if cn_bom != expected:
        raise RuntimeError(("cn bom", cn_bom))
    if "02359832" not in en_bom[4] or "02359833" not in en_bom[4]:
        raise RuntimeError(("en bom", en_bom))
    if cell_text(cn.cell_value(10, 1)) != "不支持":
        raise RuntimeError("guomi")
    for col, token in ((1, "1U"), (2, "1U"), (3, "1U"), (4, "3U"), (5, "3U")):
        if token not in cell_text(cn.cell_value(12, col)) or token not in cell_text(sheet.cell_value(11, col)):
            raise RuntimeError(("height token", col, token))
    pairs = [
        (4, 4, "1.0", "1.0"),
        (5, 5, "4GB", "4 GB"),
        (6, 6, "16MB", "16 MB"),
        (18, 17, "2.5A", "2.5 A"),
        (23, 22, "150W", "150 W"),
    ]
    for cn_row, en_row, cn_token, en_token in pairs:
        if cn_token not in cell_text(cn.cell_value(cn_row, 1)):
            raise RuntimeError(("cn token", cn_row, cn_token))
        if en_token not in cell_text(sheet.cell_value(en_row, 1)):
            raise RuntimeError(("en token", en_row, en_token))


def basis_for(model: str, header: str) -> str:
    extra = ""
    if model in {"SVN5830", "SVN5850"}:
        extra = "SVN5830 和 SVN5850 共用一列，BOM 只抄本型号那一行，其余共用单元格按该列抄。"
    elif model == "SVN5880":
        extra = "SVN5880 和 SVN5880-C 共用一列，BOM 只抄 SVN5880：02359832，没有抄 SVN5880-C 的 02359833。"
    else:
        extra = "只抄该型号列。"
    return (
        f"已打开官网中文硬件规格速查表 {CN_URL}，列名是 {header}。系列表出现该型号即命中。{extra}"
        f"英文表 {EN_URL} 同一栏数字和 BOM 对得上。中文表国密加密卡按官网原文抄，没有用三方页补。"
        "页面写出机箱高度，规格正文写入机箱高度，已有 rack_units 没有改。"
        "switching_cap_gbps、downlink_ports、uplink_ports 保持空。没有并进相近型号。"
    )


def summary_for(fields: list[tuple[str, str, str]]) -> str:
    return "；".join(f"{name} {value}" for _, name, value in fields[:4])


def dump_database() -> Path:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_security_spec_svn_array_{datetime.now():%Y%m%d_%H%M%S}.dump"
    dest.parent.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    if engine.url.password:
        env["PGPASSWORD"] = engine.url.password
    subprocess.run(
        ["pg_dump", "-Fc", "-h", engine.url.host or "localhost", "-p", str(engine.url.port or 5432),
         "-U", engine.url.username or "device_inventory_user",
         "-d", engine.url.database or "device_inventory_ai_quote_test", "-f", str(dest)],
        check=True, env=env,
    )
    print("backup", dest)
    return dest


def one(db: Session, standard_id: str) -> SecurityDevice:
    return db.query(SecurityDevice).filter(SecurityDevice.standard_id == standard_id).one()


def apply(db: Session) -> None:
    english_header_ok()
    if not CN_PDF.is_file() or CN_PDF.read_bytes()[:5] != b"%PDF-":
        raise RuntimeError("cn pdf")
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47960:
        raise RuntimeError("spec id")
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47960, True):
        raise RuntimeError("sequence")
    for missing in (47895, 47918, 47919):
        if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == missing).first() is not None:
            raise RuntimeError(missing)
    for spec_id, (model, field_count, pdf_name) in KEEP_SPECS.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.model != model or product.field_count != field_count or product.pdf_filename != pdf_name:
            raise RuntimeError((spec_id, product.model, product.field_count, product.pdf_filename))
    ag100 = one(db, "SEC-00880")
    ag1150 = one(db, "SEC-00884")
    if ag100.model != "AG100 v5" or ag100.alias != "AG100v5" or ag100.spec_product_id != 47959:
        raise RuntimeError(("ag100", ag100.model, ag100.alias, ag100.spec_product_id))
    if ag1150.model != "AG1150 v5" or ag1150.alias != "AG1150v5" or ag1150.spec_product_id != 47960:
        raise RuntimeError(("ag1150", ag1150.model, ag1150.alias, ag1150.spec_product_id))
    svn5800c = one(db, "SEC-00869")
    if svn5800c.model != "SVN5800-C" or svn5800c.spec_product_id is not None or svn5800c.spec_match_method is not None:
        raise RuntimeError(("svn5800c", svn5800c.model, svn5800c.spec_product_id))
    for standard_id, model, _spec_id, _col in WRITE_ROWS:
        item = one(db, standard_id)
        if item.manufacturer != HUAWEI or item.model != model or item.spec_product_id or item.is_archived:
            raise RuntimeError((standard_id, item.model, item.spec_product_id))
        if item.rack_units is None or float(item.rack_units) != 1:
            raise RuntimeError((standard_id, item.rack_units))
    occupied = db.query(SecurityDevice).filter(
        SecurityDevice.model.in_([model for _, model, _, _ in WRITE_ROWS]),
        SecurityDevice.standard_id.notin_([standard_id for standard_id, _, _, _ in WRITE_ROWS]),
    ).all()
    if occupied:
        raise RuntimeError(("occupied", [row.standard_id for row in occupied]))
    before_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    before_price = {
        row.standard_id: (row.original_price, row.template_id)
        for row in db.query(SecurityDevice).all()
    }
    changed_ids = {standard_id for standard_id, _, _, _ in WRITE_ROWS}
    before_other = {
        row.standard_id: (
            row.model, row.alias, row.spec_product_id, row.spec_match_method, row.original_price,
            row.template_id, row.source_url, row.rack_units, row.evidence_file, row.source_level,
        )
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.notin_(changed_ids)).all()
    }
    before_specs = {
        row.id: (row.field_count, row.model, row.page_url, row.source, row.remark, row.pdf_filename)
        for row in db.query(DeviceSpecProduct).all()
    }
    before_fields = {
        row.id: (row.product_id, row.section, row.field_name, row.field_value)
        for row in db.query(DeviceSpecField).all()
    }
    dump_database()
    for standard_id, model, spec_id, col in WRITE_ROWS:
        fields = chinese_fields(model, col)
        item = one(db, standard_id)
        product = DeviceSpecProduct(
            id=spec_id,
            batch="安全-20261222-17",
            source="官网",
            manufacturer=item.manufacturer,
            series=item.series,
            model=model,
            device_category="安全",
            collection_result="已提取",
            site="华为官网",
            page_url=CN_URL,
            collect_date="2026-12-23",
            channel_type="官网",
            channel_note=None,
            pdf_filename=PDF_NAME,
            field_count=len(fields),
            remark="系列级参数",
        )
        db.add(product)
        db.flush()
        for index, (section, name, value) in enumerate(fields, 1):
            db.add(DeviceSpecField(
                product_id=product.id, section=section, field_name=name, field_value=value, sort_order=index,
            ))
        item.spec_product_id = spec_id
        item.spec_match_method = "系列级参数"
        item.source_url = CN_URL
        item.evidence_file = PDF_NAME
        item.source_level = "A"
    db.flush()
    db.execute(text("SELECT setval('device_spec_product_id_seq', 47966, true)"))
    after_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    if after_rack != before_rack:
        raise RuntimeError("rack changed")
    for standard_id, old in before_price.items():
        item = one(db, standard_id)
        if (item.original_price, item.template_id) != old:
            raise RuntimeError(("price", standard_id))
    for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.notin_(changed_ids)).all():
        got = (
            row.model, row.alias, row.spec_product_id, row.spec_match_method, row.original_price,
            row.template_id, row.source_url, row.rack_units, row.evidence_file, row.source_level,
        )
        if got != before_other[row.standard_id]:
            raise RuntimeError(("other device", row.standard_id))
    for spec_id, old in before_specs.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if (product.field_count, product.model, product.page_url, product.source, product.remark, product.pdf_filename) != old:
            raise RuntimeError(("existing spec", spec_id))
    for field_id, old in before_fields.items():
        field = db.query(DeviceSpecField).filter(DeviceSpecField.id == field_id).one()
        if (field.product_id, field.section, field.field_name, field.field_value) != old:
            raise RuntimeError(("field", field_id))
    for standard_id, model, spec_id, col in WRITE_ROWS:
        item = one(db, standard_id)
        fields = chinese_fields(model, col)
        if item.model != model or item.spec_product_id != spec_id or item.spec_match_method != "系列级参数":
            raise RuntimeError((standard_id, item.model, item.spec_product_id, item.spec_match_method))
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.model != model or product.field_count != len(fields) or product.pdf_filename != PDF_NAME:
            raise RuntimeError((spec_id, product.model, product.field_count))
        written = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == spec_id).order_by(DeviceSpecField.sort_order).all()
        if [(row.section, row.field_name, row.field_value) for row in written] != fields:
            raise RuntimeError(("fields", spec_id))
    svn5800c = one(db, "SEC-00869")
    if svn5800c.model != "SVN5800-C" or svn5800c.spec_product_id is not None:
        raise RuntimeError("svn5800c written")
    ag100 = one(db, "SEC-00880")
    ag1150 = one(db, "SEC-00884")
    if ag100.model != "AG100 v5" or ag100.alias != "AG100v5" or ag1150.model != "AG1150 v5" or ag1150.alias != "AG1150v5":
        raise RuntimeError("ag renamed")
    for missing in (47895, 47918, 47919):
        if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == missing).first() is not None:
            raise RuntimeError(("filled", missing))
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47966:
        raise RuntimeError("spec id after")
    if db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar() != 47966:
        raise RuntimeError("sequence after")
    db.commit()


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def write_excel() -> None:
    english_header_ok()
    wb = load_workbook(EXCEL)
    detail, params, pending, summary = wb["明细"], wb["参数明细"], wb["待核"], wb["汇总"]
    if detail.cell(822, 2).value != "SEC-00867" or detail.cell(822, 5).value != "待核":
        raise RuntimeError("detail 822 before")
    if detail.cell(824, 2).value != "SEC-00869" or detail.cell(824, 5).value != "待核":
        raise RuntimeError("detail 824 before")
    if detail.cell(834, 2).value != "SEC-00880" or detail.cell(834, 6).value != "AG100 v5":
        raise RuntimeError("detail 834 before")
    if detail.cell(837, 2).value != "SEC-00884" or detail.cell(837, 6).value != "AG1150 v5":
        raise RuntimeError("detail 837 before")
    if detail.cell(851, 2).value != "SEC-00901" or detail.cell(852, 2).value:
        raise RuntimeError("detail end before")
    if params.cell(2782, 2).value != "SEC-00884" or params.cell(2783, 2).value:
        raise RuntimeError("param end before")
    if pending.cell(596, 2).value != "SEC-00867" or pending.cell(602, 2).value != "SEC-00873":
        raise RuntimeError("pending before")
    if pending.cell(618, 2).value != "SEC-00901" or pending.cell(619, 2).value:
        raise RuntimeError("pending end before")
    if (
        summary.cell(187, 2).value != 6 or summary.cell(188, 2).value != 7
        or summary.cell(189, 2).value != 2 or summary.cell(190, 2).value != 0
        or summary.cell(191, 2).value != 33 or summary.cell(192, 2).value != 0
        or summary.cell(193, 2).value != 2 or summary.cell(194, 2).value != "47944-47960"
        or summary.cell(195, 2).value != 851
    ):
        raise RuntimeError("summary before")
    headers = {
        1: "SVN5630",
        2: "SVN5660",
        3: "SVN5830/5850",
        4: "SVN5860",
        5: "SVN5880/5880-C",
    }
    param_row = 2783
    for standard_id, model, spec_id, col in WRITE_ROWS:
        fields = chinese_fields(model, col)
        basis = basis_for(model, headers[col])
        row_index = DETAIL_ROWS[standard_id]
        values = [
            "安全", standard_id, HUAWEI, model, "系列级参数", model, None,
            CN_URL, PDF_NAME, len(fields), summary_for(fields), basis,
            None, "官网", "华为官网", None,
        ]
        for col_index, value in enumerate(values, 1):
            _put(detail, row_index, col_index, value)
        for section, name, value in fields:
            for col_index, item in enumerate(["安全", standard_id, HUAWEI, model, "系列级参数", section, name, value], 1):
                _put(params, param_row, col_index, item)
            param_row += 1
    _put(detail, 824, 5, "待核")
    _put(detail, 824, 6, "SVN5800-C")
    _put(detail, 824, 8, SVN5800C_URL)
    _put(detail, 824, 12, SVN5800C_BASIS)
    _put(detail, 824, 16, SVN5800C_BASIS)
    _put(detail, 834, 12, AG100_BASIS)
    _put(detail, 837, 12, AG1150_BASIS)
    kept = []
    for row_index in range(2, 619):
        standard_id = pending.cell(row_index, 2).value
        values = [pending.cell(row_index, col).value for col in range(1, 7)]
        if standard_id in {item[0] for item in WRITE_ROWS}:
            continue
        if standard_id == "SEC-00869":
            values[4] = f"{SVN5800C_URL}；{CN_URL}；{EN_URL}；{GUIDE_URL}"
            values[5] = SVN5800C_BASIS
        kept.append(values)
    for row_index in range(2, 619):
        for col in range(1, 7):
            pending.cell(row_index, col).value = None
    for offset, values in enumerate(kept):
        for col, value in enumerate(values, 1):
            _put(pending, 2 + offset, col, value)
    pending_end = 1 + len(kept)
    _put(summary, 188, 2, 13)
    _put(summary, 191, 2, 27)
    _put(summary, 194, 2, "47944-47966")
    if detail.cell(822, 5).value != "系列级参数" or detail.cell(828, 5).value != "系列级参数":
        raise RuntimeError("detail svn after")
    if detail.cell(824, 5).value != "待核" or "SVN5880-C" not in str(detail.cell(824, 12).value):
        raise RuntimeError("detail svn5800c after")
    if detail.cell(834, 6).value != "AG100 v5" or detail.cell(837, 6).value != "AG1150 v5":
        raise RuntimeError("ag model after")
    if detail.cell(851, 2).value != "SEC-00901" or detail.cell(852, 2).value:
        raise RuntimeError("detail end after")
    if pending.cell(596, 2).value != "SEC-00869" or pending.cell(pending_end, 2).value != "SEC-00901":
        raise RuntimeError(("pending after", pending.cell(596, 2).value, pending.cell(pending_end, 2).value))
    if pending.cell(pending_end + 1, 2).value:
        raise RuntimeError("pending tail")
    if (
        summary.cell(187, 2).value != 6 or summary.cell(188, 2).value != 13
        or summary.cell(191, 2).value != 27 or summary.cell(193, 2).value != 2
        or summary.cell(194, 2).value != "47944-47966" or summary.cell(195, 2).value != 851
    ):
        raise RuntimeError("summary after")
    wb.save(EXCEL)
    print("excel", EXCEL, "detail_end", 851, "pending_end", pending_end, "param_end", param_row - 1)


def main() -> None:
    db = SessionLocal()
    try:
        apply(db)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    write_excel()
    print("corrected svn 47961-47966; svn5800-c pending; ag names unchanged")


if __name__ == "__main__":
    main()
