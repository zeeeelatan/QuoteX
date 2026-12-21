"""DES-1100-16、DES-1100-24、DGS-1005D、DGS-1018TP-CN 两份官网文档同一栏功耗对不上，整条改回待核。规格号 47635、47636、47649、47652 留空。"""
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
from app.models.network_pricing import NetworkDevice

ROOT = Path(__file__).resolve().parents[2]
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_网络_20261215.xlsx"
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
OLD_SUMMARY_LINE = "这 50 条：完全匹配 19，系列级参数 0，三方 2，仍未找到 4，待核 25，并入别名 0。"
NEW_SUMMARY_LINE = "这 50 条：完全匹配 15，系列级参数 0，三方 2，仍未找到 4，待核 29，并入别名 0。"
CN = "https://www.dlink.com.cn/techsupport/ProductInfo.aspx?m="
KEEP = (
    tuple(range(47615, 47633))
    + (47633, 47634, 47637, 47638, 47639, 47640, 47641, 47642, 47643, 47644, 47645, 47646, 47647, 47648, 47650, 47651, 47653)
    + (47563, 47564, 47566, 47567, 47355)
    + tuple(range(47568, 47591))
    + tuple(range(47591, 47615))
)
GAPS = (46578, 46822, 46839, 46893, 46968, 46969, 47364, 47385, 47487, 47508, 47539, 47557, 47559, 47565)
REMOVED = (47635, 47636, 47649, 47652)
HELD = (
    "NET-11172", "NET-11502", "NET-11595",
    "NET-11605", "NET-11618", "NET-11625", "NET-11626", "NET-11627", "NET-11629",
    "NET-11630", "NET-11632", "NET-11633", "NET-11634", "NET-11635", "NET-11637",
    "NET-11639", "NET-11640", "NET-11642", "NET-11647", "NET-11649", "NET-11651",
    "NET-11652", "NET-11657", "NET-11658", "NET-11662", "NET-11670", "NET-11671",
    "NET-11673",
)
SKIP = {
    "NET-11606": 41455, "NET-11608": 41433, "NET-11614": 41250, "NET-11615": 41144,
    "NET-11619": 40401, "NET-11636": 40504, "NET-11641": 38422, "NET-11653": 41221,
    "NET-11654": 41249, "NET-11656": 41239, "NET-11659": 41294, "NET-11660": 41200,
    "NET-11661": 41287, "NET-11663": 41201, "NET-11664": 41264, "NET-11666": 41266,
    "NET-11667": 41293, "NET-11668": 41288, "NET-11669": 41262,
}
SKIP_RACK = {
    "NET-11636": 1.0, "NET-11653": 1.0, "NET-11656": 1.0, "NET-11659": 1.0,
    "NET-11660": 1.0, "NET-11661": 1.0, "NET-11663": 1.0, "NET-11664": 1.0,
    "NET-11666": 1.0, "NET-11667": 1.0, "NET-11668": 1.0, "NET-11669": 1.0,
}
ROWS = (
    {
        "standard_id": "NET-11610",
        "model": "DES-1100-16",
        "spec_id": 47635,
        "detail_row": 7222,
        "url": CN + "DES-1100-16",
        "pdf": None,
        "old_summary": "16个10/100BASE-TX接口，最大功率消耗5.96W",
        "old_fields": (("端口", "16个10/100BASE-TX接口"), ("设备功耗", "5.96W")),
        "field_ids": (514348, 514349),
        "basis": (
            "友讯中国规格页型号正好是DES-1100-16，最大功率消耗写5.96W。"
            "2011系列彩页这一列Max Power Consumption写5.96 watts，Standby写2.67 watts。"
            "2014欧洲系列彩页同一列Standby Mode写5.96 watts，Maximum写2.67 watts。"
            "两份官网文档同一栏最大功耗对不上，整条待核，没有只删掉功耗再写入口数。"
            "2011彩页地址是https://ftp.dlink.ru/pub/Switch/DES-1100-16/Data_sh/DS_DES-1100_Series_ENG_03(WW).pdf，"
            "2014欧洲彩页地址是https://www.dlink.com/en/-/media/business_products/des/des-1100/datasheet/des_1100_series_datasheet_en_eu.pdf。"
            "没有并进DES-1100-08、DES-1100-24或DES-1100-26。"
        ),
    },
    {
        "standard_id": "NET-11611",
        "model": "DES-1100-24",
        "spec_id": 47636,
        "detail_row": 7223,
        "url": CN + "DES-1100-24",
        "pdf": None,
        "old_summary": "24个10/100BASE-TX接口，最大功率消耗7.68W",
        "old_fields": (("端口", "24个10/100BASE-TX接口"), ("设备功耗", "7.68W")),
        "field_ids": (514350, 514351),
        "basis": (
            "友讯中国规格页型号正好是DES-1100-24，最大功率消耗写7.68W。"
            "2011系列彩页这一列Max Power Consumption写7.68 watts，Standby写2.87 watts。"
            "2014欧洲系列彩页同一列Standby Mode写7.68 watts，Maximum写2.87 watts。"
            "两份官网文档同一栏最大功耗对不上，整条待核，没有只删掉功耗再写入口数。"
            "2011彩页地址是https://ftp.dlink.ru/pub/Switch/DES-1100-16/Data_sh/DS_DES-1100_Series_ENG_03(WW).pdf，"
            "2014欧洲彩页地址是https://www.dlink.com/en/-/media/business_products/des/des-1100/datasheet/des_1100_series_datasheet_en_eu.pdf。"
            "没有并进DES-1100-08、DES-1100-16或DES-1100-26。"
        ),
    },
    {
        "standard_id": "NET-11648",
        "model": "DGS-1005D",
        "spec_id": 47649,
        "detail_row": 7255,
        "url": "https://support.dlink.com/resource/products/DGS-1005D/REVA/DGS-1005D_MANUAL_1.00_EN.PDF",
        "pdf": "network/dlink-dgs-1005d.pdf",
        "old_summary": "5个10/100/1000BASE-T口，最大功耗11 watts",
        "old_fields": (("端口", "Five (5) 10/100/1000BASE-T Gigabit Ethernet ports"), ("设备功耗", "11 watts maximum")),
        "field_ids": (514381, 514382),
        "basis": (
            "友讯美国手册标题正好是DGS-1005D。规格表写Five (5) 10/100/1000BASE-T Gigabit Ethernet ports，"
            "Power Consumption 11 watts maximum，尺寸235mm x 161.9mm x 35.6mm。"
            "欧洲K1彩页标题正好是DGS-1005D，写5 x Gigabit Ethernet LAN ports，Maximum AC input 2.87 W，尺寸94 x 75 x 22.45 mm。"
            "两份官网文档同一栏功耗和尺寸对不上，整条待核，没有只删掉功耗再写入口数。"
            "欧洲K1彩页地址是https://www.dlink.com/en/-/media/consumer_products/dgs/dgs-1005d/datasheet/dgs_1005d_k1_datasheet_en_eu.pdf。"
            "D没有去掉，没有并进DGS-1005A、DGS-1005P或DGS-1005S-CN。"
        ),
    },
    {
        "standard_id": "NET-11665",
        "model": "DGS-1018TP-CN",
        "spec_id": 47652,
        "detail_row": 7264,
        "url": CN + "DGS-1018TP-CN",
        "pdf": None,
        "old_summary": "16个10/100/1000Mbps PoE RJ-45电口，2个1000Mbps SFP光口，最大功耗278W，PoE整机最大功率240W",
        "old_fields": (
            ("端口", "16个10/100/1000Mbps PoE RJ-45电口，2个1000Mbps SFP光口"),
            ("设备功耗", "278W"),
            ("设备功耗", "PoE整机最大功率 240W"),
        ),
        "field_ids": (514387, 514388, 514389),
        "basis": (
            "友讯中国产品页和规格页型号正好是DGS-1018TP-CN，最大功耗写278W，PoE整机最大功率240W。"
            "中国规格表表头正好是DGS-1018TP-CN，最大功耗写277.5W，PoE额定功率整机240 W。"
            "两份官网文档同一栏最大功耗对不上，整条待核，没有只删掉功耗再写入口数和PoE。"
            "产品页地址是https://www.dlink.com.cn/business/product?hid=6&id=3056，"
            "规格表地址是http://www.dlink.com.cn/techsupport/download.ashx?file=7659。"
            "CN没有去掉，没有抄已有规格的DGS-1018TS-CN。"
        ),
    },
)


def dump_database() -> None:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_spec_backfill_{datetime.now():%Y%m%d_%H%M%S}.dump"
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


def fields_of(db: Session, spec_id: int) -> tuple:
    rows = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == spec_id).order_by(DeviceSpecField.sort_order).all()
    return tuple((row.field_name, row.field_value) for row in rows)


def unmapped(db: Session) -> int:
    return db.execute(text(
        "SELECT count(*) FROM network_device WHERE spec_product_id IS NULL AND is_archived IS NOT TRUE"
    )).scalar()


def apply(db: Session) -> None:
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47653, True):
        raise RuntimeError("sequence")
    if unmapped(db) != 5817:
        raise RuntimeError(unmapped(db))
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47653:
        raise RuntimeError("max")
    kept = {spec_id: (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) for spec_id in KEEP}
    if kept[47355] != ("S10516X", (("机箱高度", "38RU"),)):
        raise RuntimeError(kept[47355])
    if kept[47632][0] != "DES-1048" or kept[47633][0] != "DES-105-CN" or kept[47634][0] != "DES-1100-08":
        raise RuntimeError("neighbors")
    if kept[47637][0] != "DES-1100-26" or kept[47648][0] != "DGL-4500" or kept[47650][0] != "DGS-1005S-CN":
        raise RuntimeError("neighbors")
    if kept[47651][0] != "DGS-1008S-CN" or kept[47653][0] != "DGS-1024T(绿色交换机)":
        raise RuntimeError("neighbors")
    prices = {}
    for row in ROWS:
        product = db.get(DeviceSpecProduct, row["spec_id"])
        if product is None or product.model != row["model"] or product.page_url != row["url"] or product.pdf_filename != row["pdf"]:
            raise RuntimeError(row["spec_id"])
        fields = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == row["spec_id"]).order_by(DeviceSpecField.sort_order).all()
        if [(item.id, item.field_name, item.field_value) for item in fields] != [
            (field_id, name, value) for field_id, (name, value) in zip(row["field_ids"], row["old_fields"])
        ]:
            raise RuntimeError([(item.id, item.field_value) for item in fields])
        item = db.query(NetworkDevice).filter(NetworkDevice.standard_id == row["standard_id"]).one()
        if item.model != row["model"] or item.manufacturer != "友讯/D-Link" or item.spec_product_id != row["spec_id"]:
            raise RuntimeError(row["standard_id"])
        if item.spec_summary != row["old_summary"] or item.rack_units is not None or item.template_id != "T-SW-SOHO":
            raise RuntimeError("device columns")
        if item.spec_match_method != "官网文档/型号精确匹配" or item.source_level != "A" or item.source_url != row["url"] or item.alias:
            raise RuntimeError("source")
        if item.evidence_file != row["pdf"]:
            raise RuntimeError("evidence")
        prices[row["standard_id"]] = item.original_price
    racks = {
        row.model: row.rack_units
        for row in db.query(NetworkDevice).filter(
            NetworkDevice.manufacturer == "新华三/H3C",
            NetworkDevice.model.in_(("SR8802-X-S", "SR8816-X", "S10516X")),
        )
    }
    if racks != {"SR8802-X-S": 4.0, "SR8816-X": 38.0, "S10516X": None}:
        raise RuntimeError(racks)
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    for standard_id in HELD:
        if db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one().spec_product_id:
            raise RuntimeError(standard_id)
    for standard_id, spec_id in SKIP.items():
        skip = db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one()
        if skip.spec_product_id != spec_id or skip.rack_units != SKIP_RACK.get(standard_id):
            raise RuntimeError(standard_id)
    dump_database()
    for row in ROWS:
        fields = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == row["spec_id"]).all()
        for field in fields:
            db.delete(field)
        db.delete(db.get(DeviceSpecProduct, row["spec_id"]))
        item = db.query(NetworkDevice).filter(NetworkDevice.standard_id == row["standard_id"]).one()
        item.spec_product_id = None
        item.spec_summary = None
        item.spec_match_method = None
        item.source_level = None
        item.source_url = None
        item.evidence_file = None
        item.switching_cap_gbps = None
        item.downlink_ports = None
        item.uplink_ports = None
    db.flush()
    for row in ROWS:
        item = db.query(NetworkDevice).filter(NetworkDevice.standard_id == row["standard_id"]).one()
        if db.get(DeviceSpecProduct, row["spec_id"]) is not None or fields_of(db, row["spec_id"]):
            raise RuntimeError(row["spec_id"])
        if item.spec_product_id or item.spec_summary or item.rack_units is not None or item.original_price != prices[row["standard_id"]] or item.template_id != "T-SW-SOHO":
            raise RuntimeError("cleared")
        if item.model != row["model"] or item.manufacturer != "友讯/D-Link" or item.alias:
            raise RuntimeError("name")
    for spec_id, snapshot in kept.items():
        if (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) != snapshot:
            raise RuntimeError(spec_id)
    for spec_id in GAPS + REMOVED:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    for standard_id in HELD + tuple(row["standard_id"] for row in ROWS):
        if db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one().spec_product_id:
            raise RuntimeError(standard_id)
    for standard_id, spec_id in SKIP.items():
        skip = db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one()
        if skip.spec_product_id != spec_id or skip.rack_units != SKIP_RACK.get(standard_id):
            raise RuntimeError(standard_id)
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47653, True):
        raise RuntimeError("sequence moved")
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47653:
        raise RuntimeError("max moved")
    if unmapped(db) != 5821:
        raise RuntimeError(unmapped(db))
    db.commit()


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def last_filled(ws) -> int:
    row = ws.max_row
    while row > 1 and not ws.cell(row, 2).value:
        row -= 1
    return row


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, pending, third_sheet, alias, summary = (
        wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"], wb["并入别名"], wb["汇总"],
    )
    for row in ROWS:
        hits = [index for index in range(2, 7269) if detail.cell(index, 2).value == row["standard_id"]]
        if hits != [row["detail_row"]]:
            raise SystemExit(hits)
        if detail.cell(row["detail_row"], 4).value != row["model"] or detail.cell(row["detail_row"], 5).value != "完全匹配":
            raise SystemExit(row["standard_id"])
        if detail.cell(row["detail_row"], 11).value != row["old_summary"] or detail.cell(row["detail_row"], 8).value != row["url"]:
            raise SystemExit("明细内容")
        if any(pending.cell(index, 2).value == row["standard_id"] for index in range(2, 512)):
            raise SystemExit("待核已有")
    if params.cell(9703, 2).value != "NET-11609" or params.cell(9704, 2).value != "NET-11610" or params.cell(9707, 2).value != "NET-11611":
        raise SystemExit("参数前段")
    if params.cell(9708, 2).value != "NET-11612" or params.cell(9736, 2).value != "NET-11646" or params.cell(9737, 2).value != "NET-11648":
        raise SystemExit("参数中段")
    if params.cell(9739, 2).value != "NET-11650" or params.cell(9743, 2).value != "NET-11665" or params.cell(9746, 2).value != "NET-11672":
        raise SystemExit("参数后段")
    if last_filled(params) != 9746 or last_filled(pending) != 511 or pending.cell(511, 2).value != "NET-11673":
        raise SystemExit("附表边界")
    if detail.cell(7221, 2).value != "NET-11609" or detail.cell(7224, 2).value != "NET-11612":
        raise SystemExit("相邻行")
    if detail.cell(7254, 2).value != "NET-11647" or detail.cell(7256, 2).value != "NET-11649":
        raise SystemExit("相邻行")
    if detail.cell(7263, 2).value != "NET-11662" or detail.cell(7265, 2).value != "NET-11670":
        raise SystemExit("相邻行")
    if third_sheet.cell(699, 2).value != "NET-11672" or alias.max_row != 40:
        raise SystemExit("附表")
    if summary.cell(374, 1).value is None or not str(summary.cell(374, 1).value).startswith(OLD_SUMMARY_LINE):
        raise SystemExit("汇总")
    kept_detail = {
        index: [detail.cell(index, col).value for col in range(1, 17)]
        for index in (7218, 7221, 7224, 7254, 7256, 7263, 7265, 7268)
    }
    for row in ROWS:
        _put(detail, row["detail_row"], 5, "待核")
        _put(detail, row["detail_row"], 9, None)
        _put(detail, row["detail_row"], 10, 0)
        _put(detail, row["detail_row"], 11, None)
        _put(detail, row["detail_row"], 12, row["basis"])
        _put(detail, row["detail_row"], 13, None)
        _put(detail, row["detail_row"], 14, None)
        _put(detail, row["detail_row"], 15, None)
        _put(detail, row["detail_row"], 16, row["basis"])
    params.delete_rows(9743, 3)
    params.delete_rows(9737, 2)
    params.delete_rows(9706, 2)
    params.delete_rows(9704, 2)
    pending_row = 511
    for row in ROWS:
        pending_row += 1
        for col, value in enumerate(["网络", row["standard_id"], "友讯/D-Link", row["model"], row["url"], row["basis"]], 1):
            _put(pending, pending_row, col, value)
    for index, old in kept_detail.items():
        if [detail.cell(index, col).value for col in range(1, 17)] != old:
            raise SystemExit(index)
    for row in ROWS:
        if detail.cell(row["detail_row"], 5).value != "待核" or detail.cell(row["detail_row"], 11).value or detail.cell(row["detail_row"], 12).value != row["basis"]:
            raise SystemExit("改后明细")
        if [detail.cell(index, 2).value for index in range(2, 7269)].count(row["standard_id"]) != 1:
            raise SystemExit("第二行")
        if any(params.cell(index, 2).value == row["standard_id"] for index in range(9700, 9740)):
            raise SystemExit("参数还在")
    if params.cell(9703, 2).value != "NET-11609" or params.cell(9704, 2).value != "NET-11612":
        raise SystemExit(f"参数删后 {params.cell(9704, 2).value}")
    if params.cell(9732, 2).value != "NET-11646" or params.cell(9733, 2).value != "NET-11650":
        raise SystemExit("参数删后中段")
    if params.cell(9735, 2).value != "NET-11655" or params.cell(9737, 2).value != "NET-11672" or params.cell(9738, 2).value:
        raise SystemExit("参数删后尾")
    if last_filled(params) != 9737 or last_filled(pending) != 515:
        raise SystemExit(f"删后边界 {last_filled(params)} {last_filled(pending)}")
    if pending.cell(511, 2).value != "NET-11673" or pending.cell(512, 2).value != "NET-11610" or pending.cell(515, 2).value != "NET-11665" or pending.cell(516, 2).value:
        raise SystemExit("待核追加")
    if third_sheet.cell(699, 2).value != "NET-11672" or alias.max_row != 40:
        raise SystemExit("附表被改")
    detail.auto_filter.ref = "A1:P7268"
    params.auto_filter.ref = "A1:H9737"
    pending.auto_filter.ref = "A1:F515"
    third_sheet.auto_filter.ref = "A1:H699"
    old = summary.cell(374, 1).value
    summary.cell(374, 1).value = old.replace(OLD_SUMMARY_LINE, NEW_SUMMARY_LINE, 1)
    summary.cell(374, 1).font = FONT
    summary.cell(374, 1).alignment = WRAP
    wb.save(EXCEL)
    print("excel", 7222, 515)


def main() -> None:
    db = SessionLocal()
    try:
        apply(db)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    update_excel()
    print("removed", REMOVED)


if __name__ == "__main__":
    main()
