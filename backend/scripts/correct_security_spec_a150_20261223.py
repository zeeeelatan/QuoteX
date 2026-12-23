"""改正第二十三批 SEC-01186 与 SEC-01187。不重跑第二十三批写入脚本。"""
from __future__ import annotations

import os
import subprocess
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import SessionLocal, engine
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct
from app.models.security_pricing import SecurityDevice

ROOT = Path(__file__).resolve().parents[2]
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_安全_20261222.xlsx"
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
NET_GUARD = {44720: 11, 44721: 11}
KEEP_PDFS = [
    "Zyxel_qsg_security_2020.pdf",
    "Huawei_FireHunter6000_sandbox_20251013.pdf",
    "Huawei_NIP_quick_hw_260550.pdf",
    "Huawei_UMA1000_brochure.pdf",
    "Huawei_VSCAN_brochure.pdf",
    "Array_AG_cn_brochure.pdf",
    "Huawei_SVN5600_5800_hw_spec_cn.pdf",
    "Huawei_SVN5600_5800_hw_spec_en.pdf",
    "Colasoft_UPM_Userguide.pdf",
]
GF6000 = {
    "SEC-00954": 47970,
    "SEC-00959": 47971,
    "SEC-00960": 47972,
    "SEC-00968": 47973,
    "SEC-00969": 47974,
    "SEC-00973": 47975,
    "SEC-00981": 47976,
}
INSPUR_URL = "https://www.inspur.com/lcjtww/2619827/2619835/2619841/2025021409563815760/index.html"
CARDS = "\n".join([
    "8个1G以太网接口扩展板",
    "4个1G SFP接口扩展板",
    "8个1G SFP接口扩展板",
    "4个1G以太网加4个1G SFP接口扩展板",
    "2个10G SFP+接口扩展板",
    "4个10G SFP+接口扩展板",
])
A150_FIELDS = [
    ("硬件规格", "固定端口", "6个1G以太网端口"),
    ("硬件规格", "扩展插槽", "1"),
    ("选件", "扩展板卡类型", CARDS),
    ("硬件规格", "尺寸（高x宽x深）", "4.5 x 43.5 x 36 cm"),
    ("硬件规格", "重量", "6 kg"),
]
A150_BASIS = (
    "打开浪潮官网系列页 https://www.inspur.com/lcjtww/2619827/2619835/2619841/2025021409563815760/index.html 。"
    "技术规格表设备型号单元格写出 TQ-2000-A150/A150-R。这一行写出：固定端口 6个1G以太网端口；扩展插槽 1；"
    "扩展板卡类型 8个1G以太网接口扩展板、4个1G SFP接口扩展板、8个1G SFP接口扩展板、"
    "4个1G以太网加4个1G SFP接口扩展板、2个10G SFP+接口扩展板、4个10G SFP+接口扩展板；"
    "尺寸（高x宽x深） 4.5 x 43.5 x 36 cm；重量 6 kg。"
    "页面没有单独写出库内整串 2000-A150。少了 TQ- 前缀，属于写法偏差。系列表出现该型号即命中。"
    "合并列是官网自己把 A150 和 A150-R 写成同一栏硬件规格，不是两份官网对不上。"
    "按官网这一栏补规格。型号改成 TQ-2000-A150，原型号 2000-A150 追加到别名。处理方式记写法偏差改名。"
    "只抄上面这些官网字段，扩展板卡按选件抄，没有写成这台的固定接口。"
    "官网这一栏没有写 1U、单电源、存储介质，没有把经销商页 "
    "http://www.jianyixx.com/ProDetail.aspx?ProId=12 的 1U、单电源、1*2G CF 卡、1*64G SSD 硬盘补进这条官网规格。"
    "没有抄 A180、B200 或其他兄弟行。没有并进 2000-A150-R。"
    "安装手册 https://www.inspur.com/lcjtww/articleFileDir/2024-08/13/2852941.pdf 打开后是快速安装指南，"
    "没有写出 A150 硬件列，没有用它改这条的官网字段。"
    "没有复用库里未挂到设备行的旧规格 23796，也没有改它。"
)
A150R_BASIS = (
    "同一官网系列页同一单元格写出 TQ-2000-A150/A150-R，硬件栏与 A150 相同。"
    "页面没有单独写出库内整串 2000-A150-R，也没有写出 TQ-2000-A150-R 整串。"
    "A150-R 是这一格斜杠后的型号，对应库内 2000-A150-R。少了 TQ- 前缀，属于写法偏差。"
    "没有因为官网没有单独拆成两列就记待核，也没有把两条并成一条。"
    "按同一栏补规格。型号改成 TQ-2000-A150-R，原型号 2000-A150-R 追加到别名。"
    "依据里写明官网单元格写法是 TQ-2000-A150/A150-R。处理方式记写法偏差改名。"
    "字段与 A150 相同，但是两条各自新建规格，没有共用一个规格号。"
    "只抄固定端口 6个1G以太网端口、扩展插槽 1、扩展板卡类型选件、尺寸（高x宽x深） 4.5 x 43.5 x 36 cm、重量 6 kg。"
    "没有把经销商页的 1U、单电源补进来。没有抄 A180、B200 或其他兄弟行。"
    "安装手册打开后是快速安装指南，没有写出 A150 硬件列，没有用它改这条的官网字段。"
    "没有复用库里未挂到设备行的旧规格 23797，也没有改它。"
)
SUFFIX_IDS = [f"SEC-{n:05d}" for n in range(1188, 1202)]


def dump_database() -> Path:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_security_spec_correct_a150_{datetime.now():%Y%m%d_%H%M%S}.dump"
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


def append_alias(current: str | None, old_model: str) -> str:
    parts = [item.strip() for item in (current or "").split(";") if item.strip()]
    if old_model not in parts:
        parts.append(old_model)
    return ";".join(parts)


def check_pdfs() -> None:
    main_dir = Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs")
    work_dir = ROOT / "data" / "device_specs" / "pdfs"
    for name in KEEP_PDFS:
        for folder in (main_dir, work_dir):
            path = folder / name
            if not path.is_file() or path.read_bytes()[:5] != b"%PDF-":
                raise RuntimeError(("keep pdf", path))


def add_spec(db: Session, spec_id: int, item: SecurityDevice, model: str) -> DeviceSpecProduct:
    product = DeviceSpecProduct(
        id=spec_id,
        batch="安全-20261222-23改正",
        source="官网",
        manufacturer=item.manufacturer,
        series=item.series,
        model=model,
        device_category="安全",
        collection_result="已提取",
        site="Inspur",
        page_url=INSPUR_URL,
        collect_date="2026-12-23",
        channel_type="官网",
        channel_note=None,
        pdf_filename=None,
        field_count=len(A150_FIELDS),
        remark="写法偏差改名",
    )
    db.add(product)
    db.flush()
    for index, (section, name, value) in enumerate(A150_FIELDS, 1):
        db.add(DeviceSpecField(
            product_id=product.id, section=section, field_name=name, field_value=value, sort_order=index,
        ))
    return product


def apply(db: Session) -> None:
    check_pdfs()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47978:
        raise RuntimeError("spec id")
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47978, True):
        raise RuntimeError("sequence")
    for missing in (47895, 47918, 47919):
        if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == missing).first() is not None:
            raise RuntimeError(missing)
    for spec_id, model in ((23796, "2000-A150"), (23797, "2000-A150-R")):
        old = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if old.model != model or old.field_count != 5 or old.page_url != INSPUR_URL:
            raise RuntimeError(("old spec", spec_id, old.model, old.field_count))
        if db.query(SecurityDevice).filter(SecurityDevice.spec_product_id == spec_id).first() is not None:
            raise RuntimeError(("old spec attached", spec_id))
    m1360 = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47977).one()
    if m1360.model != "BDFW-M1360" or m1360.field_count != 15:
        raise RuntimeError("47977")
    upm_spec = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47978).one()
    if upm_spec.model != "UPM3010" or upm_spec.field_count != 7:
        raise RuntimeError("47978")
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    for standard_id, spec_id in GF6000.items():
        if one(db, standard_id).spec_product_id != spec_id:
            raise RuntimeError((standard_id, spec_id))
    a150 = one(db, "SEC-01186")
    a150r = one(db, "SEC-01187")
    if a150.model != "2000-A150" or a150.manufacturer != "浪潮/Inspur" or a150.spec_product_id or a150.is_archived or a150.alias:
        raise RuntimeError("a150 before")
    if a150r.model != "2000-A150-R" or a150r.manufacturer != "浪潮/Inspur" or a150r.spec_product_id or a150r.is_archived or a150r.alias:
        raise RuntimeError("a150r before")
    if float(a150.rack_units) != 1 or float(a150r.rack_units) != 1:
        raise RuntimeError("rack before")
    if one(db, "SEC-01115").spec_product_id != 47978 or one(db, "SEC-01115").model != "UPM3010":
        raise RuntimeError("upm")
    if one(db, "SEC-01144").spec_product_id != 47977 or one(db, "SEC-01144").model != "BDFW-M1360":
        raise RuntimeError("m1360")
    usg = one(db, "SEC-01126")
    if usg.model != "CNGate-USG-1000" or usg.spec_product_id:
        raise RuntimeError("usg")
    for standard_id in SUFFIX_IDS:
        row = one(db, standard_id)
        if row.spec_product_id or row.is_archived:
            raise RuntimeError(("suffix before", standard_id))
    if db.query(SecurityDevice).filter(SecurityDevice.model.in_(["TQ-2000-A150", "TQ-2000-A150-R"])).first() is not None:
        raise RuntimeError("target model occupied")
    before_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    before_price = {
        row.standard_id: (row.original_price, row.template_id)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.in_(["SEC-01186", "SEC-01187"])).all()
    }
    before_existing_specs = {
        row.id: (row.field_count, row.model, row.page_url)
        for row in db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id <= 47978).all()
    }
    before_old_fields = {
        row.id: (row.product_id, row.section, row.field_name, row.field_value, row.sort_order)
        for row in db.query(DeviceSpecField).filter(DeviceSpecField.product_id.in_([23796, 23797])).all()
    }
    before_prior = {
        row.standard_id: (row.model, row.spec_product_id, row.spec_match_method, row.alias)
        for row in db.query(SecurityDevice).all()
        if row.standard_id not in ("SEC-01186", "SEC-01187")
    }
    dump_database()
    add_spec(db, 47979, a150, "TQ-2000-A150")
    add_spec(db, 47980, a150r, "TQ-2000-A150-R")
    a150.model = "TQ-2000-A150"
    a150.alias = append_alias(a150.alias, "2000-A150")
    a150.spec_product_id = 47979
    a150.spec_match_method = "写法偏差改名"
    a150.source_url = INSPUR_URL
    a150r.model = "TQ-2000-A150-R"
    a150r.alias = append_alias(a150r.alias, "2000-A150-R")
    a150r.spec_product_id = 47980
    a150r.spec_match_method = "写法偏差改名"
    a150r.source_url = INSPUR_URL
    db.flush()
    db.execute(text("SELECT setval('device_spec_product_id_seq', 47980, true)"))
    after_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    if after_rack != before_rack:
        raise RuntimeError("rack changed")
    for standard_id, old in before_price.items():
        item = one(db, standard_id)
        if (item.original_price, item.template_id) != old:
            raise RuntimeError(("price", standard_id))
    a150 = one(db, "SEC-01186")
    a150r = one(db, "SEC-01187")
    if a150.model != "TQ-2000-A150" or a150.alias != "2000-A150" or a150.spec_product_id != 47979:
        raise RuntimeError(("a150 after", a150.model, a150.alias, a150.spec_product_id))
    if a150r.model != "TQ-2000-A150-R" or a150r.alias != "2000-A150-R" or a150r.spec_product_id != 47980:
        raise RuntimeError(("a150r after", a150r.model, a150r.alias, a150r.spec_product_id))
    if a150.spec_match_method != "写法偏差改名" or a150r.spec_match_method != "写法偏差改名":
        raise RuntimeError("disposition")
    if a150.spec_product_id == a150r.spec_product_id:
        raise RuntimeError("shared spec")
    for spec_id, old in before_existing_specs.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if (product.field_count, product.model, product.page_url) != old:
            raise RuntimeError(("existing spec", spec_id))
    after_old_fields = {
        row.id: (row.product_id, row.section, row.field_name, row.field_value, row.sort_order)
        for row in db.query(DeviceSpecField).filter(DeviceSpecField.product_id.in_([23796, 23797])).all()
    }
    if after_old_fields != before_old_fields:
        raise RuntimeError("old spec fields changed")
    after_prior = {
        row.standard_id: (row.model, row.spec_product_id, row.spec_match_method, row.alias)
        for row in db.query(SecurityDevice).all()
        if row.standard_id not in ("SEC-01186", "SEC-01187")
    }
    if after_prior != before_prior:
        raise RuntimeError("other rows changed")
    for standard_id in SUFFIX_IDS:
        if one(db, standard_id).spec_product_id:
            raise RuntimeError(("suffix wrote spec", standard_id))
    if one(db, "SEC-01126").spec_product_id or one(db, "SEC-01126").model != "CNGate-USG-1000":
        raise RuntimeError("usg changed")
    if one(db, "SEC-01115").spec_product_id != 47978 or one(db, "SEC-01115").model != "UPM3010":
        raise RuntimeError("upm changed")
    if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47977).one().field_count != 15:
        raise RuntimeError("47977 changed")
    if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47978).one().field_count != 7:
        raise RuntimeError("47978 changed")
    for missing in (47895, 47918, 47919):
        if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == missing).first() is not None:
            raise RuntimeError(("filled", missing))
    if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 23796).one().model != "2000-A150":
        raise RuntimeError("23796 changed")
    if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 23797).one().model != "2000-A150-R":
        raise RuntimeError("23797 changed")
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47980:
        raise RuntimeError("spec id after")
    if db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar() != 47980:
        raise RuntimeError("sequence after")
    if db.query(DeviceSpecField).filter(DeviceSpecField.product_id == 47979).count() != 5:
        raise RuntimeError("47979 fields")
    if db.query(DeviceSpecField).filter(DeviceSpecField.product_id == 47980).count() != 5:
        raise RuntimeError("47980 fields")
    db.commit()


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def find_row(ws, standard_id: str, start: int = 2) -> int:
    for row in range(start, ws.max_row + 1):
        if ws.cell(row, 2).value == standard_id:
            return row
    raise RuntimeError(("missing row", standard_id))


def write_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, pending_ws, summary = wb["明细"], wb["参数明细"], wb["待核"], wb["汇总"]
    if detail.cell(1136, 2).value != "SEC-01186" or detail.cell(1136, 5).value != "待核":
        raise RuntimeError("detail 01186")
    if detail.cell(1137, 2).value != "SEC-01187" or detail.cell(1137, 5).value != "待核":
        raise RuntimeError("detail 01187")
    if detail.cell(1151, 2).value != "SEC-01201" or detail.cell(1152, 2).value:
        raise RuntimeError("detail tail")
    if pending_ws.cell(867, 2).value != "SEC-01186" or pending_ws.cell(868, 2).value != "SEC-01187":
        raise RuntimeError("pending a150")
    if pending_ws.cell(882, 2).value != "SEC-01201" or pending_ws.cell(883, 2).value:
        raise RuntimeError("pending tail")
    if params.cell(3400, 2).value != "SEC-01115" or params.cell(3401, 2).value:
        raise RuntimeError("param tail")
    if summary.cell(257, 2).value != 50 or summary.cell(259, 2).value != 0 or summary.cell(261, 2).value != 1151:
        raise RuntimeError("summary")
    summary_text = "；".join(f"{name} {value.replace(chr(10), '、')}" for _, name, value in A150_FIELDS[:2])
    summary_text += "；尺寸（高x宽x深） 4.5 x 43.5 x 36 cm；重量 6 kg"
    rows = [
        (1136, "SEC-01186", "2000-A150", "TQ-2000-A150", "2000-A150", A150_BASIS),
        (1137, "SEC-01187", "2000-A150-R", "TQ-2000-A150-R", "2000-A150-R", A150R_BASIS),
    ]
    for row, standard_id, old_model, new_model, alias, basis in rows:
        values = [
            "安全", standard_id, "浪潮/Inspur", old_model, "写法偏差改名", new_model, alias,
            INSPUR_URL, None, len(A150_FIELDS), summary_text, basis,
            "高", "官网", "浪潮官网", None,
        ]
        for col, value in enumerate(values, 1):
            _put(detail, row, col, value)
    kept = []
    last = pending_ws.max_row
    while last > 1 and not pending_ws.cell(last, 2).value:
        last -= 1
    for row in range(2, last + 1):
        standard_id = pending_ws.cell(row, 2).value
        values = [pending_ws.cell(row, col).value for col in range(1, 7)]
        if standard_id in ("SEC-01186", "SEC-01187"):
            continue
        kept.append(values)
    for row in range(2, last + 1):
        for col in range(1, 7):
            pending_ws.cell(row, col).value = None
    for offset, values in enumerate(kept):
        for col, value in enumerate(values, 1):
            _put(pending_ws, 2 + offset, col, value)
    pending_end = 1 + len(kept)
    param_row = 3401
    for standard_id, old_model in (("SEC-01186", "2000-A150"), ("SEC-01187", "2000-A150-R")):
        for section, name, value in A150_FIELDS:
            for col, item in enumerate(["安全", standard_id, "浪潮/Inspur", old_model, "写法偏差改名", section, name, value], 1):
                _put(params, param_row, col, item)
            param_row += 1
    _put(summary, 253, 2, 0)
    _put(summary, 254, 2, 0)
    _put(summary, 255, 2, 0)
    _put(summary, 256, 2, 0)
    _put(summary, 257, 2, 48)
    _put(summary, 258, 2, 0)
    _put(summary, 259, 2, 2)
    _put(summary, 260, 2, "47979、47980")
    _put(summary, 261, 2, 1151)
    if detail.cell(1136, 5).value != "写法偏差改名" or detail.cell(1137, 5).value != "写法偏差改名":
        raise RuntimeError("detail after")
    if detail.cell(1136, 6).value != "TQ-2000-A150" or detail.cell(1137, 6).value != "TQ-2000-A150-R":
        raise RuntimeError("new model")
    if "TQ-2000-A150/A150-R" not in str(detail.cell(1137, 12).value):
        raise RuntimeError("a150r basis")
    if detail.cell(1151, 2).value != "SEC-01201" or detail.cell(1152, 2).value:
        raise RuntimeError("detail tail after")
    if pending_ws.cell(pending_end, 2).value != "SEC-01201" or pending_ws.cell(pending_end + 1, 2).value:
        raise RuntimeError(("pending tail", pending_ws.cell(pending_end, 2).value))
    if any(pending_ws.cell(row, 2).value in ("SEC-01186", "SEC-01187") for row in range(2, pending_end + 1)):
        raise RuntimeError("pending still has a150")
    if pending_ws.cell(867, 2).value != "SEC-01188":
        raise RuntimeError(("pending 01188", pending_ws.cell(867, 2).value))
    if params.cell(param_row - 1, 2).value != "SEC-01187" or params.cell(param_row, 2).value:
        raise RuntimeError("param tail after")
    if detail.cell(1138, 5).value != "待核" or detail.cell(1151, 5).value != "待核":
        raise RuntimeError("suffix detail changed")
    wb.save(EXCEL)
    print("excel", EXCEL, "detail_end", 1151, "pending_end", pending_end, "param_end", param_row - 1)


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
    print("corrected TQ-2000-A150 47979; TQ-2000-A150-R 47980")


if __name__ == "__main__":
    main()
