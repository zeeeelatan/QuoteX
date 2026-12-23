"""改正 SEC-00806、SEC-00813、SEC-00814。FireHunter6200 按彩页改名，NIP2100 与 NIP2100D 因官网性能栏对不上改记待核。"""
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
HUAWEI = "华为/HUAWEI"
FH_ID = "SEC-00806"
FH_OLD = "FireHunter6200"
FH_NEW = "Firehunter 6200"
FH_SPEC = 47912
FH_PDF = "Huawei_FireHunter6000_sandbox_20251013.pdf"
FH_URL = (
    "https://e.huawei.com/marketingcloud/pep/asset/20000001/Material/"
    "7493a25f8a834daa9d4a88f852fcab30/M3T1A590N1184538592901992504/"
    "%E5%8D%8E%E4%B8%BAFireHunter6000_%E4%BA%91%E6%B2%99%E7%AE%B1%E6%9C%8D%E5%8A%A1%E5%BD%A9%E9%A1%B5_20251013.pdf"
)
FH_PRIVACY = "持在配置文件中以加密格式存储密码"
NIP_PDF = "Huawei_NIP_quick_hw_260550.pdf"
NIP_URL = "http://enterprise.huawei.com/ucmf/groups/entpublic/documents/enterprise_webasset/hw_260550.pdf"
NIP2100_ID = "SEC-00813"
NIP2100_MODEL = "NIP2100"
NIP2100_SPEC = 47918
NIP2100_NLA = "http://enterprise.huawei.com/nla/products/network/security/ssl-vpn-gateway/hw-356697.htm"
NIP2100D_ID = "SEC-00814"
NIP2100D_MODEL = "NIP2100D"
NIP2100D_SPEC = 47919
NIP2100D_NLA = "http://enterprise.huawei.com/nla/products/network/security/intrusion-detection-system/hw-356685.htm"
KEEP_SPECS = {
    47913: (47, "IPS6515E"),
    47914: (48, "IPS6555E"),
    47915: (48, "IPS6555ED"),
    47916: (10, "NIP2050"),
    47917: (3, "NIP2050D"),
    47920: (10, "NIP2130"),
    47921: (10, "NIP2130D"),
    47922: (10, "NIP2150"),
    47923: (10, "NIP2150D"),
    47924: (10, "NIP2200"),
    47925: (10, "NIP2200D"),
    47926: (10, "NIP5100"),
    47927: (10, "NIP5100D"),
    47928: (10, "NIP5200"),
    47929: (10, "NIP5200D"),
    47930: (10, "NIP5500"),
    47931: (10, "NIP5500D"),
    47932: (47, "NIP6305E"),
    47933: (47, "NIP6310E"),
    47934: (37, "NIP6320"),
    47935: (37, "NIP6320D"),
    47936: (37, "NIP6330"),
    47937: (37, "NIP6330D"),
    47938: (47, "NIP6510E"),
    47939: (48, "NIP6550E"),
    47940: (48, "NIP6550ED"),
    47941: (37, "NIP6610"),
    47942: (48, "NIP6610E"),
    47943: (38, "NIP6620"),
}
PLACEHOLDER_SPECS = {
    26198: "NIP2100",
    26199: "NIP2100D",
    26924: "FireHunter6200",
}
FH_BASIS = (
    "官网彩页 data/device_specs/pdfs/Huawei_FireHunter6000_sandbox_20251013.pdf "
    "规格表表头写的是 Firehunter 6200，不是 FireHunter6200。"
    "差别是空格和大小写，属于厂商命名习惯。"
    "按官方参数页改名为 Firehunter 6200，原型号 FireHunter6200 追加到别名。"
    "规格号仍是 47912，已写入的字段未改。"
    "数据隐私一栏彩页原文是「持在配置文件中以加密格式存储密码」，保持原文。"
    "没有并进 Firehunter 6300 或 Firehunter 6000-C。"
)
NIP2100_BASIS = (
    "中文速查手册 http://enterprise.huawei.com/ucmf/groups/entpublic/documents/enterprise_webasset/hw_260550.pdf "
    "第 4 页 NIP2100 列产品性能写高端百兆。"
    "华为官网 NLA 页 http://enterprise.huawei.com/nla/products/network/security/ssl-vpn-gateway/hw-356697.htm "
    "的 Hardware Specifications(NIP2000) 里，NIP2100 列 Product performance 写 Mid-end Megabit。"
    "两份都是官网，同一栏对不上。撤回规格 47918，不补这个空号。整条待核。"
)
NIP2100D_BASIS = (
    "中文速查手册 http://enterprise.huawei.com/ucmf/groups/entpublic/documents/enterprise_webasset/hw_260550.pdf "
    "第 5 页 NIP2100D 列产品性能写高端百兆。"
    "华为官网 NLA 页 http://enterprise.huawei.com/nla/products/network/security/intrusion-detection-system/hw-356685.htm "
    "的 Hardware Specifications（NIP2000D）里，NIP2100D 列 Product performance 写 Low-end megabit。"
    "两份都是官网，同一栏对不上。撤回规格 47919，不补这个空号。整条待核。"
)
CHANGED_IDS = (FH_ID, NIP2100_ID, NIP2100D_ID)
CHANGED_SPECS = (FH_SPEC, NIP2100_SPEC, NIP2100D_SPEC)


def append_alias(existing: str | None, old_model: str) -> str:
    parts = [part.strip() for part in (existing or "").split(";") if part.strip()]
    if old_model not in parts:
        parts.append(old_model)
    return ";".join(parts)


def dump_database() -> Path:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_security_spec_firehunter_nip2100_{datetime.now():%Y%m%d_%H%M%S}.dump"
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


def apply(db: Session) -> None:
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47943:
        raise RuntimeError("spec id")
    if db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar() != 47943:
        raise RuntimeError("sequence")
    if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47895).one_or_none() is not None:
        raise RuntimeError("47895 present")
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    for spec_id, (field_count, model) in KEEP_SPECS.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count or product.model != model:
            raise RuntimeError((spec_id, product.field_count, product.model))
    for spec_id, model in PLACEHOLDER_SPECS.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.model != model or product.field_count != 0:
            raise RuntimeError((spec_id, product.model, product.field_count))
    soc = db.query(SecurityDevice).filter(SecurityDevice.standard_id == "SEC-00686").one()
    if soc.spec_product_id is not None or soc.spec_match_method is not None:
        raise RuntimeError(("SEC-00686", soc.spec_product_id, soc.spec_match_method))
    fh = db.query(SecurityDevice).filter(SecurityDevice.standard_id == FH_ID).one()
    if (
        fh.manufacturer != HUAWEI or fh.model != FH_OLD or fh.alias
        or fh.spec_product_id != FH_SPEC or fh.spec_match_method != "系列级参数"
        or fh.source_url != FH_URL or fh.evidence_file != FH_PDF or fh.source_level != "A" or fh.is_archived
    ):
        raise RuntimeError((fh.model, fh.alias, fh.spec_product_id, fh.spec_match_method, fh.source_url))
    if float(fh.original_price) != 500000 or fh.template_id != "T-SOC-PRO" or float(fh.rack_units) != 1:
        raise RuntimeError((fh.original_price, fh.template_id, fh.rack_units))
    occupied = db.query(SecurityDevice).filter(
        SecurityDevice.model == FH_NEW, SecurityDevice.standard_id != FH_ID,
    ).all()
    if occupied:
        raise RuntimeError("occupied")
    fh_product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == FH_SPEC).one()
    if (
        fh_product.model != FH_OLD or fh_product.field_count != 18 or fh_product.pdf_filename != FH_PDF
        or fh_product.page_url != FH_URL or fh_product.source != "官网" or fh_product.remark != "系列级参数"
    ):
        raise RuntimeError((fh_product.model, fh_product.field_count, fh_product.remark))
    fh_fields = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == FH_SPEC).order_by(DeviceSpecField.sort_order).all()
    if len(fh_fields) != 18:
        raise RuntimeError(len(fh_fields))
    privacy = fh_fields[-1]
    if privacy.field_name != "数据隐私" or privacy.field_value != FH_PRIVACY:
        raise RuntimeError((privacy.field_name, privacy.field_value))
    nip2100 = db.query(SecurityDevice).filter(SecurityDevice.standard_id == NIP2100_ID).one()
    if (
        nip2100.manufacturer != HUAWEI or nip2100.model != NIP2100_MODEL or nip2100.alias
        or nip2100.spec_product_id != NIP2100_SPEC or nip2100.spec_match_method != "系列级参数"
        or nip2100.source_url != NIP_URL or nip2100.evidence_file != NIP_PDF or nip2100.source_level != "A"
        or nip2100.is_archived
    ):
        raise RuntimeError((nip2100.model, nip2100.spec_product_id, nip2100.spec_match_method))
    if float(nip2100.original_price) != 3500 or nip2100.template_id != "T-IPS-S" or float(nip2100.rack_units) != 1:
        raise RuntimeError((nip2100.original_price, nip2100.template_id, nip2100.rack_units))
    nip2100_product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == NIP2100_SPEC).one()
    if nip2100_product.model != NIP2100_MODEL or nip2100_product.field_count != 10 or nip2100_product.pdf_filename != NIP_PDF:
        raise RuntimeError((nip2100_product.model, nip2100_product.field_count))
    nip2100d = db.query(SecurityDevice).filter(SecurityDevice.standard_id == NIP2100D_ID).one()
    if (
        nip2100d.manufacturer != HUAWEI or nip2100d.model != NIP2100D_MODEL or nip2100d.alias
        or nip2100d.spec_product_id != NIP2100D_SPEC or nip2100d.spec_match_method != "系列级参数"
        or nip2100d.source_url != NIP_URL or nip2100d.evidence_file != NIP_PDF or nip2100d.source_level != "A"
        or nip2100d.is_archived
    ):
        raise RuntimeError((nip2100d.model, nip2100d.spec_product_id, nip2100d.spec_match_method))
    if float(nip2100d.original_price) != 3500 or nip2100d.template_id != "T-IPS-S" or float(nip2100d.rack_units) != 1:
        raise RuntimeError((nip2100d.original_price, nip2100d.template_id, nip2100d.rack_units))
    nip2100d_product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == NIP2100D_SPEC).one()
    if nip2100d_product.model != NIP2100D_MODEL or nip2100d_product.field_count != 10 or nip2100d_product.pdf_filename != NIP_PDF:
        raise RuntimeError((nip2100d_product.model, nip2100d_product.field_count))
    holders = db.query(SecurityDevice).filter(SecurityDevice.spec_product_id.in_([NIP2100_SPEC, NIP2100D_SPEC])).all()
    if sorted(row.standard_id for row in holders) != [NIP2100_ID, NIP2100D_ID]:
        raise RuntimeError([row.standard_id for row in holders])
    before_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    before_other = {
        row.standard_id: (
            row.model, row.alias, row.spec_product_id, row.spec_match_method, row.original_price,
            row.template_id, row.source_url, row.rack_units, row.evidence_file, row.source_level,
        )
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.notin_(CHANGED_IDS)).all()
    }
    before_specs = {
        row.id: (row.field_count, row.model, row.page_url, row.source, row.channel_type, row.remark, row.pdf_filename)
        for row in db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id.notin_(CHANGED_SPECS)).all()
    }
    before_fields = {
        row.id: (row.product_id, row.section, row.field_name, row.field_value)
        for row in db.query(DeviceSpecField).all()
        if row.product_id not in (NIP2100_SPEC, NIP2100D_SPEC)
    }
    dump_database()
    fh.model = FH_NEW
    fh.alias = append_alias(fh.alias, FH_OLD)
    fh.spec_match_method = "写法偏差改名"
    fh_product.model = FH_NEW
    fh_product.remark = "写法偏差改名"
    db.flush()
    db.query(DeviceSpecField).filter(DeviceSpecField.product_id.in_([NIP2100_SPEC, NIP2100D_SPEC])).delete(synchronize_session=False)
    db.flush()
    for item in (nip2100, nip2100d):
        item.spec_product_id = None
        item.spec_match_method = None
        item.source_url = None
        item.evidence_file = None
        item.source_level = None
    db.flush()
    db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id.in_([NIP2100_SPEC, NIP2100D_SPEC])).delete(synchronize_session=False)
    db.flush()
    if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id.in_([47895, NIP2100_SPEC, NIP2100D_SPEC])).count() != 0:
        raise RuntimeError("withdrawn spec still present")
    if db.query(DeviceSpecField).filter(DeviceSpecField.product_id.in_([NIP2100_SPEC, NIP2100D_SPEC])).count() != 0:
        raise RuntimeError("withdrawn fields remain")
    if db.query(SecurityDevice).filter(SecurityDevice.spec_product_id.in_([NIP2100_SPEC, NIP2100D_SPEC])).count() != 0:
        raise RuntimeError("withdrawn spec reassigned")
    fh = db.query(SecurityDevice).filter(SecurityDevice.standard_id == FH_ID).one()
    if fh.model != FH_NEW or fh.alias != FH_OLD or fh.spec_product_id != FH_SPEC or fh.spec_match_method != "写法偏差改名":
        raise RuntimeError((fh.model, fh.alias, fh.spec_product_id, fh.spec_match_method))
    if fh.source_url != FH_URL or fh.evidence_file != FH_PDF or fh.source_level != "A":
        raise RuntimeError((fh.source_url, fh.evidence_file, fh.source_level))
    if float(fh.original_price) != 500000 or fh.template_id != "T-SOC-PRO" or float(fh.rack_units) != 1:
        raise RuntimeError("fh price or rack")
    fh_product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == FH_SPEC).one()
    if fh_product.model != FH_NEW or fh_product.field_count != 18 or fh_product.remark != "写法偏差改名":
        raise RuntimeError((fh_product.model, fh_product.field_count, fh_product.remark))
    if fh_product.page_url != FH_URL or fh_product.pdf_filename != FH_PDF:
        raise RuntimeError((fh_product.page_url, fh_product.pdf_filename))
    after_fh_fields = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == FH_SPEC).order_by(DeviceSpecField.sort_order).all()
    expected_fh = sorted(
        (field_id, FH_SPEC, old[1], old[2], old[3])
        for field_id, old in before_fields.items() if old[0] == FH_SPEC
    )
    got_fh = sorted((row.id, row.product_id, row.section, row.field_name, row.field_value) for row in after_fh_fields)
    if got_fh != expected_fh:
        raise RuntimeError("fh fields changed")
    if after_fh_fields[-1].field_name != "数据隐私" or after_fh_fields[-1].field_value != FH_PRIVACY:
        raise RuntimeError(after_fh_fields[-1].field_value)
    for standard_id, model, price, template in (
        (NIP2100_ID, NIP2100_MODEL, 3500, "T-IPS-S"),
        (NIP2100D_ID, NIP2100D_MODEL, 3500, "T-IPS-S"),
    ):
        item = db.query(SecurityDevice).filter(SecurityDevice.standard_id == standard_id).one()
        if item.model != model or item.spec_product_id is not None or item.spec_match_method is not None:
            raise RuntimeError((standard_id, item.model, item.spec_product_id, item.spec_match_method))
        if item.source_url is not None or item.evidence_file is not None or item.source_level is not None:
            raise RuntimeError((standard_id, item.source_url, item.evidence_file, item.source_level))
        if float(item.original_price) != price or item.template_id != template or float(item.rack_units) != 1:
            raise RuntimeError((standard_id, item.original_price, item.template_id, item.rack_units))
    after_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    if after_rack != before_rack:
        raise RuntimeError("rack changed")
    for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.notin_(CHANGED_IDS)).all():
        got = (
            row.model, row.alias, row.spec_product_id, row.spec_match_method, row.original_price,
            row.template_id, row.source_url, row.rack_units, row.evidence_file, row.source_level,
        )
        if got != before_other[row.standard_id]:
            raise RuntimeError(("other device", row.standard_id))
    for spec_id, old in before_specs.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if (product.field_count, product.model, product.page_url, product.source, product.channel_type, product.remark, product.pdf_filename) != old:
            raise RuntimeError(("existing spec", spec_id))
    for field_id, old in before_fields.items():
        field = db.query(DeviceSpecField).filter(DeviceSpecField.id == field_id).one()
        if (field.product_id, field.section, field.field_name, field.field_value) != old:
            raise RuntimeError(("field", field_id))
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    for spec_id, (field_count, model) in KEEP_SPECS.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count or product.model != model:
            raise RuntimeError(("keep", spec_id, product.field_count, product.model))
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47943:
        raise RuntimeError("spec id after")
    if db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar() != 47943:
        raise RuntimeError("sequence after")
    db.commit()


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def write_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, pending, summary = wb["明细"], wb["参数明细"], wb["待核"], wb["汇总"]
    if detail.cell(762, 2).value != FH_ID or detail.cell(762, 4).value != FH_OLD or detail.cell(762, 5).value != "系列级参数":
        raise RuntimeError("detail 762 before")
    if detail.cell(769, 2).value != NIP2100_ID or detail.cell(769, 5).value != "系列级参数":
        raise RuntimeError("detail 769 before")
    if detail.cell(770, 2).value != NIP2100D_ID or detail.cell(770, 5).value != "系列级参数":
        raise RuntimeError("detail 770 before")
    if detail.cell(801, 2).value != "SEC-00845" or detail.cell(802, 2).value:
        raise RuntimeError("detail end before")
    if params.cell(1556, 2).value != FH_ID or params.cell(1573, 2).value != FH_ID or params.cell(1573, 8).value != FH_PRIVACY:
        raise RuntimeError("param fh rows")
    if params.cell(1574, 2).value != "SEC-00807":
        raise RuntimeError("param after fh")
    if params.cell(1730, 2).value != NIP2100_ID or params.cell(1739, 2).value != NIP2100_ID:
        raise RuntimeError("param nip2100 rows")
    if params.cell(1740, 2).value != NIP2100D_ID or params.cell(1749, 2).value != NIP2100D_ID:
        raise RuntimeError("param nip2100d rows")
    if params.cell(1750, 2).value != "SEC-00815" or params.cell(2377, 2).value != "SEC-00845" or params.cell(2378, 2).value:
        raise RuntimeError("param tail before")
    if pending.cell(583, 2).value != "SEC-00844" or pending.cell(584, 2).value:
        raise RuntimeError("pending tail")
    if (
        summary.cell(176, 2).value != 15 or summary.cell(177, 2).value != 17
        or summary.cell(178, 2).value != 0 or summary.cell(179, 2).value != 0
        or summary.cell(180, 2).value != 18 or summary.cell(181, 2).value != 0
        or summary.cell(182, 2).value != 0 or summary.cell(183, 2).value != "47912-47943"
        or summary.cell(184, 2).value != 801
    ):
        raise RuntimeError("summary before")
    _put(detail, 762, 5, "写法偏差改名")
    _put(detail, 762, 6, FH_NEW)
    _put(detail, 762, 7, FH_OLD)
    _put(detail, 762, 12, FH_BASIS)
    _put(detail, 769, 5, "待核")
    _put(detail, 769, 6, NIP2100_MODEL)
    _put(detail, 769, 7, None)
    _put(detail, 769, 8, None)
    _put(detail, 769, 9, None)
    _put(detail, 769, 10, None)
    _put(detail, 769, 11, None)
    _put(detail, 769, 12, NIP2100_BASIS)
    _put(detail, 769, 13, None)
    _put(detail, 769, 14, None)
    _put(detail, 769, 15, None)
    _put(detail, 769, 16, NIP2100_BASIS)
    _put(detail, 770, 5, "待核")
    _put(detail, 770, 6, NIP2100D_MODEL)
    _put(detail, 770, 7, None)
    _put(detail, 770, 8, None)
    _put(detail, 770, 9, None)
    _put(detail, 770, 10, None)
    _put(detail, 770, 11, None)
    _put(detail, 770, 12, NIP2100D_BASIS)
    _put(detail, 770, 13, None)
    _put(detail, 770, 14, None)
    _put(detail, 770, 15, None)
    _put(detail, 770, 16, NIP2100D_BASIS)
    for row_index in range(1556, 1574):
        if params.cell(row_index, 2).value != FH_ID:
            raise RuntimeError(("fh param", row_index))
        _put(params, row_index, 4, FH_NEW)
        _put(params, row_index, 5, "写法偏差改名")
    if params.cell(1573, 8).value != FH_PRIVACY:
        raise RuntimeError("privacy rewritten")
    params.delete_rows(1730, 20)
    if params.cell(1730, 2).value != "SEC-00815" or params.cell(2357, 2).value != "SEC-00845" or params.cell(2358, 2).value:
        raise RuntimeError("param after delete")
    if any(params.cell(row_index, 2).value in (NIP2100_ID, NIP2100D_ID) for row_index in range(2, 2358)):
        raise RuntimeError("withdrawn param remains")
    for col, value in enumerate(("安全", NIP2100_ID, HUAWEI, NIP2100_MODEL, f"{NIP_URL}；{NIP2100_NLA}", NIP2100_BASIS), 1):
        _put(pending, 584, col, value)
    for col, value in enumerate(("安全", NIP2100D_ID, HUAWEI, NIP2100D_MODEL, f"{NIP_URL}；{NIP2100D_NLA}", NIP2100D_BASIS), 1):
        _put(pending, 585, col, value)
    _put(summary, 177, 2, 14)
    _put(summary, 180, 2, 20)
    _put(summary, 182, 2, 1)
    _put(summary, 183, 2, "47912-47917,47920-47943")
    if detail.cell(762, 5).value != "写法偏差改名" or detail.cell(762, 6).value != FH_NEW or detail.cell(762, 7).value != FH_OLD:
        raise RuntimeError("detail 762 after")
    if detail.cell(769, 5).value != "待核" or detail.cell(770, 5).value != "待核":
        raise RuntimeError("detail pending after")
    if detail.cell(801, 2).value != "SEC-00845" or detail.cell(802, 2).value:
        raise RuntimeError("detail end after")
    if (
        summary.cell(176, 2).value != 15 or summary.cell(177, 2).value != 14
        or summary.cell(178, 2).value != 0 or summary.cell(179, 2).value != 0
        or summary.cell(180, 2).value != 20 or summary.cell(182, 2).value != 1
        or summary.cell(183, 2).value != "47912-47917,47920-47943" or summary.cell(184, 2).value != 801
    ):
        raise RuntimeError("summary after")
    if pending.cell(584, 2).value != NIP2100_ID or pending.cell(585, 2).value != NIP2100D_ID or pending.cell(586, 2).value:
        raise RuntimeError("pending after")
    wb.save(EXCEL)
    print("excel", EXCEL, "detail_end", 801, "pending_end", 585, "param_end", 2357)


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
    print("corrected", FH_ID, FH_NEW, FH_SPEC, "withdrawn", NIP2100_SPEC, NIP2100D_SPEC)


if __name__ == "__main__":
    main()
