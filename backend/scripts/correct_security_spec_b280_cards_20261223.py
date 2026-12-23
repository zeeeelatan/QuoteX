"""改正第二十五批 SEC-01282 TQ-2000-B280 规格 47985，补扩展板卡类型。不重跑第二十五批写入脚本。"""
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
    "2个40G QSFP+接口扩展板",
])
OLD_FIELDS = [
    ("硬件规格", "固定端口", "6个1G以太网端口\n4个1G SFP端口\n4个10G SFP+端口"),
    ("硬件规格", "扩展插槽", "1"),
    ("硬件规格", "尺寸（高x宽x深）", "8.8 x 43.5 x 50 cm"),
    ("硬件规格", "重量", "14 kg"),
]
NEW_FIELD = ("选件", "扩展板卡类型", CARDS)
B280_BASIS = (
    "打开浪潮官网系列页 https://www.inspur.com/lcjtww/2619827/2619835/2619841/2025021409563815760/index.html 。"
    "技术规格表型号格把 TQ-2000- 和 B280 分成两行，合起来是 TQ-2000-B280。图题写出 TQ-2000-B280正俯。"
    "B280 这一行的扩展板卡类型单元格是 rowspan=5，单元格写在 B280 这一行上。"
    "打开后的系列表把这一栏列在 TQ-2000-B280 这一行：8个1G以太网接口扩展板、4个1G SFP接口扩展板、"
    "8个1G SFP接口扩展板、4个1G以太网加4个1G SFP接口扩展板、2个10G SFP+接口扩展板、"
    "4个10G SFP+接口扩展板、2个40G QSFP+接口扩展板。B280 扩展插槽是 1，这一栏属于 B280 这一行。"
    "这一栏写出：固定端口 6个1G以太网端口 4个1G SFP端口 4个10G SFP+端口；扩展插槽 1；"
    "扩展板卡类型按上面选件抄；尺寸（高x宽x深） 8.8 x 43.5 x 50 cm；重量 14 kg。"
    "页面没有单独写出库内整串 2000-B280。少了 TQ- 前缀，型号格中间还有换行，属于写法偏差。系列表出现该型号即命中。"
    "型号保持 TQ-2000-B280，别名保持 2000-B280。处理方式仍记写法偏差改名。"
    "已有 4 个字段没有改。扩展板卡按选件抄，没有写成这台的固定接口。"
    "没有把这一栏抄到 TQ-2000-C300。C300 自己那一行没有单独写出扩展板卡，规格 47986 继续保持 4 个字段。"
    "没有抄 B260-R 或其他兄弟行。官网这一栏没有写 1U、电源，没有用三方页补进这条官网规格。"
    "经销商万佳页把 B280 固定端口写成 16个1G以太网端口，与官网 6个1G以太网端口对不上；三方不一致不能改已经命中的官方列。"
    "没有并进 2000-C300。没有复用库里未挂到设备行的旧规格 23892，也没有改它。"
)


def check_pdfs() -> None:
    main_dir = Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs")
    for name in KEEP_PDFS:
        path = main_dir / name
        if not path.is_file() or path.read_bytes()[:5] != b"%PDF-":
            raise RuntimeError(("keep pdf", name))


def dump_database() -> Path:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_security_spec_b280_cards_{datetime.now():%Y%m%d_%H%M%S}.dump"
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


def field_tuple(row: DeviceSpecField) -> tuple:
    return (row.section, row.field_name, row.field_value, row.sort_order)


def apply(db: Session) -> None:
    check_pdfs()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47986:
        raise RuntimeError("spec id")
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47986, True):
        raise RuntimeError("sequence")
    for missing in (47895, 47918, 47919):
        if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == missing).first() is not None:
            raise RuntimeError(missing)
    product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47985).one()
    if product.model != "TQ-2000-B280" or product.field_count != 4 or product.page_url != INSPUR_URL:
        raise RuntimeError(("47985 before", product.model, product.field_count))
    c300 = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47986).one()
    if c300.model != "TQ-2000-C300" or c300.field_count != 4:
        raise RuntimeError(("47986 before", c300.model, c300.field_count))
    item = one(db, "SEC-01282")
    if item.model != "TQ-2000-B280" or item.alias != "2000-B280" or item.spec_product_id != 47985:
        raise RuntimeError(("b280 row", item.model, item.alias, item.spec_product_id))
    if item.manufacturer != "浪潮/Inspur" or item.spec_match_method != "写法偏差改名":
        raise RuntimeError("b280 disposition")
    if one(db, "SEC-01294").model != "TQ-2000-C300" or one(db, "SEC-01294").spec_product_id != 47986:
        raise RuntimeError("c300 row")
    if one(db, "SEC-01258").model != "2000-B260" or one(db, "SEC-01258").spec_product_id:
        raise RuntimeError("b260 pending")
    if one(db, "SEC-01259").model != "2000-B260-R" or one(db, "SEC-01259").spec_product_id:
        raise RuntimeError("b260r pending")
    existing = (
        db.query(DeviceSpecField)
        .filter(DeviceSpecField.product_id == 47985)
        .order_by(DeviceSpecField.sort_order)
        .all()
    )
    if [(row.section, row.field_name, row.field_value) for row in existing] != [
        (section, name, value) for section, name, value in OLD_FIELDS
    ]:
        raise RuntimeError("47985 fields before")
    if [row.sort_order for row in existing] != [1, 2, 3, 4]:
        raise RuntimeError("47985 sort before")
    if db.query(DeviceSpecField).filter(DeviceSpecField.product_id == 47986).count() != 4:
        raise RuntimeError("47986 fields before")
    if db.query(DeviceSpecField).filter(
        DeviceSpecField.product_id == 47986, DeviceSpecField.field_name == "扩展板卡类型"
    ).first() is not None:
        raise RuntimeError("c300 already has cards")
    for spec_id, model in ((23868, "2000-B260"), (23869, "2000-B260-R"), (23892, "2000-B280"), (23904, "2000-C300")):
        old = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if old.model != model:
            raise RuntimeError(("old spec", spec_id, old.model))
        if db.query(SecurityDevice).filter(SecurityDevice.spec_product_id == spec_id).first() is not None:
            raise RuntimeError(("old spec attached", spec_id))
    for spec_id, field_count in NET_GUARD.items():
        guarded = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if guarded.field_count != field_count:
            raise RuntimeError((spec_id, guarded.field_count))
    for standard_id, spec_id in GF6000.items():
        if one(db, standard_id).spec_product_id != spec_id:
            raise RuntimeError((standard_id, spec_id))
    if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47981).one().model != "TQ-2000-A180":
        raise RuntimeError("47981")
    if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47984).one().model != "TQ-2000-B200-R":
        raise RuntimeError("47984")
    before_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    before_price = (item.original_price, item.template_id)
    before_existing_specs = {
        row.id: (row.field_count, row.model, row.page_url)
        for row in db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id != 47985).all()
    }
    before_old_fields = {
        row.id: field_tuple(row)
        for row in db.query(DeviceSpecField).filter(DeviceSpecField.product_id != 47985).all()
    }
    before_b280_fields = {row.id: field_tuple(row) for row in existing}
    before_other_rows = {
        row.standard_id: (row.model, row.spec_product_id, row.spec_match_method, row.alias, row.manufacturer)
        for row in db.query(SecurityDevice).all()
        if row.standard_id != "SEC-01282"
    }
    dump_database()
    db.add(DeviceSpecField(
        product_id=47985,
        section=NEW_FIELD[0],
        field_name=NEW_FIELD[1],
        field_value=NEW_FIELD[2],
        sort_order=5,
    ))
    product.field_count = 5
    db.flush()
    after_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    if after_rack != before_rack:
        raise RuntimeError("rack changed")
    item = one(db, "SEC-01282")
    if (item.original_price, item.template_id) != before_price:
        raise RuntimeError("price")
    if item.model != "TQ-2000-B280" or item.alias != "2000-B280" or item.spec_product_id != 47985:
        raise RuntimeError("b280 renamed or detached")
    if item.rack_units is None or float(item.rack_units) != 1:
        raise RuntimeError(("rack b280", item.rack_units))
    product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47985).one()
    if product.field_count != 5 or product.model != "TQ-2000-B280":
        raise RuntimeError("47985 after")
    after_fields = (
        db.query(DeviceSpecField)
        .filter(DeviceSpecField.product_id == 47985)
        .order_by(DeviceSpecField.sort_order)
        .all()
    )
    if len(after_fields) != 5:
        raise RuntimeError("47985 field count")
    for row in after_fields[:4]:
        if before_b280_fields[row.id] != field_tuple(row):
            raise RuntimeError(("old field changed", row.field_name))
    card = after_fields[4]
    if (card.section, card.field_name, card.field_value, card.sort_order) != (*NEW_FIELD, 5):
        raise RuntimeError("card field")
    if "固定" in card.section:
        raise RuntimeError("cards written as fixed ports")
    c300 = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47986).one()
    if c300.field_count != 4 or c300.model != "TQ-2000-C300":
        raise RuntimeError("47986 changed")
    if db.query(DeviceSpecField).filter(DeviceSpecField.product_id == 47986).count() != 4:
        raise RuntimeError("47986 fields after")
    if one(db, "SEC-01294").model != "TQ-2000-C300" or one(db, "SEC-01294").alias != "2000-C300":
        raise RuntimeError("c300 row after")
    if one(db, "SEC-01258").spec_product_id or one(db, "SEC-01259").spec_product_id:
        raise RuntimeError("b260 wrote")
    if one(db, "SEC-01258").model != "2000-B260" or one(db, "SEC-01259").model != "2000-B260-R":
        raise RuntimeError("b260 renamed")
    for spec_id, old in before_existing_specs.items():
        guarded = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if (guarded.field_count, guarded.model, guarded.page_url) != old:
            raise RuntimeError(("existing spec", spec_id))
    after_old_fields = {
        row.id: field_tuple(row)
        for row in db.query(DeviceSpecField).filter(DeviceSpecField.product_id != 47985).all()
    }
    if after_old_fields != before_old_fields:
        raise RuntimeError("other spec fields changed")
    after_other_rows = {
        row.standard_id: (row.model, row.spec_product_id, row.spec_match_method, row.alias, row.manufacturer)
        for row in db.query(SecurityDevice).all()
        if row.standard_id != "SEC-01282"
    }
    if after_other_rows != before_other_rows:
        raise RuntimeError("other rows changed")
    for missing in (47895, 47918, 47919):
        if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == missing).first() is not None:
            raise RuntimeError(("filled", missing))
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47986:
        raise RuntimeError("spec id after")
    if db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar() != 47986:
        raise RuntimeError("sequence after")
    db.commit()


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def write_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, pending_ws, summary = wb["明细"], wb["参数明细"], wb["待核"], wb["汇总"]
    if detail.cell(1232, 2).value != "SEC-01282" or detail.cell(1232, 6).value != "TQ-2000-B280":
        raise RuntimeError("detail 01282")
    if detail.cell(1232, 10).value != 4:
        raise RuntimeError("detail field count before")
    if detail.cell(1251, 2).value != "SEC-01301" or detail.cell(1252, 2).value:
        raise RuntimeError("detail tail")
    if detail.cell(1208, 2).value != "SEC-01258" or detail.cell(1208, 5).value != "待核":
        raise RuntimeError("detail b260")
    if detail.cell(1209, 2).value != "SEC-01259" or detail.cell(1209, 5).value != "待核":
        raise RuntimeError("detail b260r")
    if detail.cell(1244, 2).value != "SEC-01294" or detail.cell(1244, 10).value != 4:
        raise RuntimeError("detail c300")
    if pending_ws.cell(933, 2).value != "SEC-01258" or pending_ws.cell(934, 2).value != "SEC-01259":
        raise RuntimeError("pending b260")
    if pending_ws.cell(974, 2).value != "SEC-01301" or pending_ws.cell(975, 2).value:
        raise RuntimeError("pending tail")
    if params.cell(3431, 2).value != "SEC-01282" or params.cell(3434, 7).value != "重量":
        raise RuntimeError("param b280")
    if params.cell(3435, 2).value != "SEC-01294" or params.cell(3438, 2).value != "SEC-01294":
        raise RuntimeError("param c300")
    if params.cell(3439, 2).value:
        raise RuntimeError("param tail")
    if summary.cell(279, 2).value != 48 or summary.cell(281, 2).value != 2 or summary.cell(283, 2).value != 1251:
        raise RuntimeError("summary")
    summary_text = (
        "固定端口 6个1G以太网端口 4个1G SFP端口 4个10G SFP+端口；扩展插槽 1；"
        "尺寸（高x宽x深） 8.8 x 43.5 x 50 cm；重量 14 kg；"
        "扩展板卡类型 " + CARDS.replace("\n", " ")
    )
    values = [
        "安全", "SEC-01282", "浪潮/Inspur", "2000-B280", "写法偏差改名", "TQ-2000-B280", "2000-B280",
        INSPUR_URL, None, 5, summary_text, B280_BASIS,
        "高", "官网", "浪潮官网", None,
    ]
    for col, value in enumerate(values, 1):
        _put(detail, 1232, col, value)
    params.insert_rows(3435)
    for col, item in enumerate(
        ["安全", "SEC-01282", "浪潮/Inspur", "2000-B280", "写法偏差改名", "选件", "扩展板卡类型", CARDS], 1
    ):
        _put(params, 3435, col, item)
    _put(summary, 275, 2, 0)
    _put(summary, 276, 2, 0)
    _put(summary, 277, 2, 0)
    _put(summary, 278, 2, 0)
    _put(summary, 279, 2, 48)
    _put(summary, 280, 2, 0)
    _put(summary, 281, 2, 2)
    _put(summary, 282, 2, "47985、47986")
    _put(summary, 283, 2, 1251)
    _put(summary, 284, 1, "第二十五批改正")
    _put(summary, 285, 1, "SEC-01282 TQ-2000-B280 规格 47985 补扩展板卡类型，字段数改成 5。C300 规格 47986 仍是 4 个字段。B260、B260-R 继续待核。")
    if detail.cell(1232, 10).value != 5 or detail.cell(1232, 6).value != "TQ-2000-B280":
        raise RuntimeError("detail after")
    if detail.cell(1232, 7).value != "2000-B280" or detail.cell(1232, 4).value != "2000-B280":
        raise RuntimeError("detail alias")
    if "扩展板卡类型" not in str(detail.cell(1232, 12).value):
        raise RuntimeError("basis")
    if detail.cell(1251, 2).value != "SEC-01301" or detail.cell(1252, 2).value:
        raise RuntimeError("detail tail after")
    if detail.cell(1244, 10).value != 4:
        raise RuntimeError("c300 detail changed")
    if params.cell(3435, 2).value != "SEC-01282" or params.cell(3435, 7).value != "扩展板卡类型":
        raise RuntimeError("param card")
    if params.cell(3435, 6).value != "选件":
        raise RuntimeError("param section")
    if params.cell(3436, 2).value != "SEC-01294" or params.cell(3439, 2).value != "SEC-01294":
        raise RuntimeError("param c300 after")
    if params.cell(3440, 2).value:
        raise RuntimeError("param tail after")
    if pending_ws.cell(934, 2).value != "SEC-01259" or pending_ws.cell(974, 2).value != "SEC-01301":
        raise RuntimeError("pending after")
    wb.save(EXCEL)
    print("excel", EXCEL, "detail_end", 1251, "param_end", 3439)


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
    print("corrected TQ-2000-B280 47985")


if __name__ == "__main__":
    main()
