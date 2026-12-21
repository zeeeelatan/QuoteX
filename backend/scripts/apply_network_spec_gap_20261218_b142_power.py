"""WAP632H、WAP811H、WAP822H 产品页小于号功耗和安装指导没有小于号的功耗对不上，整条改回待核。规格号 47539、47557、47559 留空。"""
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
OLD_SUMMARY_LINE = "这 50 条：完全匹配 12，系列级参数 0，三方 18，仍未找到 13，待核 7，并入别名 0。"
NEW_SUMMARY_LINE = "这 50 条：完全匹配 9，系列级参数 0，三方 18，仍未找到 13，待核 10，并入别名 0。"
KEEP = (
    tuple(range(47481, 47487)) + (47488, 47489, 47490)
    + tuple(range(47491, 47508)) + tuple(range(47509, 47516))
    + tuple(range(47516, 47533))
    + tuple(range(47533, 47539)) + tuple(range(47540, 47557))
    + (47558,) + tuple(range(47560, 47563))
    + (47355,)
)
GAPS = (46578, 46822, 46839, 46893, 46968, 46969, 47364, 47385, 47487, 47508)
HELD = (
    "NET-09764", "NET-09902", "NET-10808", "NET-10809", "NET-10810", "NET-10811",
    "NET-10815", "NET-10833", "NET-10834", "NET-10835", "NET-10836", "NET-10870",
    "NET-10878", "NET-10895", "NET-10897", "NET-10899", "NET-10929", "NET-10930",
    "NET-10931", "NET-10932", "NET-10933", "NET-10934", "NET-10935", "NET-10936",
    "NET-10937", "NET-10938", "NET-10963", "NET-10995", "NET-11025",
    "NET-11091", "NET-11097", "NET-11098", "NET-11122", "NET-11133", "NET-11134",
    "NET-11146",
)
SKIP = {
    "NET-11104": 43789, "NET-11110": 43790, "NET-11111": 43791, "NET-11114": 43792,
    "NET-11116": 43793, "NET-11119": 43794, "NET-11120": 43795, "NET-11123": 43796,
    "NET-11124": 43797, "NET-11126": 43798, "NET-11129": 43799, "NET-11131": 43800,
    "NET-11135": 43801, "NET-11136": 43818, "NET-11137": 43802, "NET-11138": 43803,
    "NET-11141": 43804, "NET-11148": 43757, "NET-11149": 43816, "NET-11150": 43819,
    "NET-11151": 43805, "NET-11152": 43758, "NET-11160": 42466, "NET-11161": 42467,
}
ROWS = (
    {
        "standard_id": "NET-11102", "model": "WAP632H", "spec_id": 47539,
        "url": "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/IP_Wlan/Products/X_B/B_AP/ANGEL/H3C_WAP632H/",
        "install": "https://www.h3c.com/cn/d_202112/1504785_30005_0.htm",
        "old_summary": "正面1个10/100/1000Mbps、背面1个10/100/1000Mbps上行口，整机功耗<8W",
        "old_port": "正面：1个10/100/1000Mbps 自协商以太网口；背面：1个10/100/1000Mbps 自协商以太网口上行口（PoE受电）",
        "old_power": "整机功耗<8W", "price": 1000.0, "field_ids": (514215, 514216),
        "detail_row": 6982, "param_row": 9579,
        "basis": (
            "产品页规格列正好是WAP632H，整机功耗写<8W。"
            "安装指导正文标题正好是H3C WAP632H无线接入点 安装指导，规格行正好是WAP632H，功耗写≤8W。"
            "小于号和没有小于号的功耗对不上，整条待核，没有只删掉功耗再写入口数。"
            "安装指导地址是https://www.h3c.com/cn/d_202112/1504785_30005_0.htm。"
        ),
    },
    {
        "standard_id": "NET-11144", "model": "WAP811H", "spec_id": 47557,
        "url": "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/IP_Wlan/Products/X_B/B_AP/ANGEL/WAP811H/",
        "install": "https://www.h3c.com/cn/d_202112/1504789_30005_0.htm",
        "old_summary": "正面1个10/100Mbps、背面1个10/100Mbps上行口，整机功耗<6W",
        "old_port": "正面：1个10/100Mbps 自协商以太网口；背面：1个10/100Mbps 自协商以太网口上行口（PoE受电）",
        "old_power": "整机功耗<6W", "price": 600.0, "field_ids": (514234, 514235),
        "detail_row": 7007, "param_row": 9598,
        "basis": (
            "产品页规格列正好是WAP811H，整机功耗写<6W。"
            "安装指导正文标题正好是H3C WAP811H无线接入点 安装指导，规格行正好是WAP811H，功耗写≤6W。"
            "小于号和没有小于号的功耗对不上，整条待核，没有只删掉功耗再写入口数。"
            "安装指导地址是https://www.h3c.com/cn/d_202112/1504789_30005_0.htm。"
        ),
    },
    {
        "standard_id": "NET-11147", "model": "WAP822H", "spec_id": 47559,
        "url": "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/IP_Wlan/Products/X_B/B_AP/ANGEL/WAP822H/",
        "install": "https://www.h3c.com/cn/d_202112/1504781_30005_0.htm",
        "old_summary": "正面1个10/100/1000Mbps、背面1个10/100/1000Mbps上行口，整机功耗<8W",
        "old_port": "正面：1个10/100/1000Mbps 自协商以太网口；背面：1个10/100/1000Mbps 自协商以太网口上行口（PoE受电）",
        "old_power": "整机功耗<8W", "price": 1100.0, "field_ids": (514238, 514239),
        "detail_row": 7010, "param_row": 9602,
        "basis": (
            "产品页规格列正好是WAP822H，整机功耗写<8W。"
            "安装指导正文标题正好是H3C WAP822H无线接入点 安装指导，规格行正好是WAP822H，功耗写≤8W。"
            "小于号和没有小于号的功耗对不上，整条待核，没有只删掉功耗再写入口数。"
            "安装指导地址是https://www.h3c.com/cn/d_202112/1504781_30005_0.htm。"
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
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47562, True):
        raise RuntimeError("sequence")
    if unmapped(db) != 5904:
        raise RuntimeError(unmapped(db))
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47562:
        raise RuntimeError("max")
    found = {}
    for row in ROWS:
        product = db.get(DeviceSpecProduct, row["spec_id"])
        if product is None or product.model != row["model"]:
            raise RuntimeError(row["spec_id"])
        fields = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == row["spec_id"]).order_by(DeviceSpecField.sort_order).all()
        if [(item.id, item.field_name, item.field_value) for item in fields] != [
            (row["field_ids"][0], "端口", row["old_port"]),
            (row["field_ids"][1], "设备功耗", row["old_power"]),
        ]:
            raise RuntimeError([(item.id, item.field_value) for item in fields])
        item = db.query(NetworkDevice).filter(NetworkDevice.standard_id == row["standard_id"]).one()
        if item.model != row["model"] or item.manufacturer != "新华三/H3C" or item.spec_product_id != row["spec_id"]:
            raise RuntimeError(row["standard_id"])
        if item.spec_summary != row["old_summary"] or item.rack_units is not None or item.original_price != row["price"] or item.template_id != "T-WL-AP-STD":
            raise RuntimeError("device columns")
        if item.spec_match_method != "官网文档/型号精确匹配" or item.source_level != "A" or item.source_url != row["url"] or item.alias:
            raise RuntimeError("source")
        found[row["spec_id"]] = (product, fields, item)
    kept = {spec_id: (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) for spec_id in KEEP}
    if kept[47355] != ("S10516X", (("机箱高度", "38RU"),)):
        raise RuntimeError(kept[47355])
    if kept[47532][0] != "WAP500ag" or kept[47533][0] != "WAP611H-G" or kept[47538][0] != "WAP622-U":
        raise RuntimeError("neighbors")
    if kept[47540][0] != "WAP711H-FIT" or kept[47556][0] != "WAP723-W2-FIT" or kept[47558][0] != "WAP812":
        raise RuntimeError("neighbors")
    if kept[47560][0] != "WAS120" or kept[47562][0] != "WBR204g":
        raise RuntimeError("neighbors")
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
        item = db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one()
        if item.spec_product_id != spec_id or item.rack_units is not None:
            raise RuntimeError(standard_id)
    dump_database()
    for row in ROWS:
        product, fields, item = found[row["spec_id"]]
        for field in fields:
            db.delete(field)
        db.delete(product)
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
        if item.spec_product_id or item.spec_summary or item.rack_units is not None or item.original_price != row["price"] or item.template_id != "T-WL-AP-STD":
            raise RuntimeError("cleared")
        if item.model != row["model"] or item.manufacturer != "新华三/H3C" or item.alias:
            raise RuntimeError("name")
    for spec_id, snapshot in kept.items():
        if (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) != snapshot:
            raise RuntimeError(spec_id)
    for spec_id in GAPS + (47539, 47557, 47559):
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    for standard_id in HELD + tuple(row["standard_id"] for row in ROWS):
        if db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one().spec_product_id:
            raise RuntimeError(standard_id)
    for standard_id, spec_id in SKIP.items():
        item = db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one()
        if item.spec_product_id != spec_id or item.rack_units is not None:
            raise RuntimeError(standard_id)
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47562, True):
        raise RuntimeError("sequence moved")
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47562:
        raise RuntimeError("max moved")
    if unmapped(db) != 5907:
        raise RuntimeError(unmapped(db))
    db.commit()


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, pending, third_sheet, alias, summary = (
        wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"], wb["并入别名"], wb["汇总"],
    )
    for row in ROWS:
        hits = [index for index in range(2, 7019) if detail.cell(index, 2).value == row["standard_id"]]
        if hits != [row["detail_row"]]:
            raise SystemExit(hits)
        if detail.cell(row["detail_row"], 4).value != row["model"] or detail.cell(row["detail_row"], 5).value != "完全匹配":
            raise SystemExit(row["standard_id"])
        if detail.cell(row["detail_row"], 11).value != row["old_summary"] or detail.cell(row["detail_row"], 8).value != row["url"]:
            raise SystemExit("明细内容")
        if params.cell(row["param_row"], 2).value != row["standard_id"] or params.cell(row["param_row"] + 1, 2).value != row["standard_id"]:
            raise SystemExit("参数行")
    if detail.cell(6981, 2).value != "NET-11101" or detail.cell(6983, 2).value != "NET-11103":
        raise SystemExit("相邻行")
    if detail.cell(7006, 2).value != "NET-11143" or detail.cell(7008, 2).value != "NET-11145":
        raise SystemExit("相邻行")
    if detail.cell(7009, 2).value != "NET-11146" or detail.cell(7011, 2).value != "NET-11153":
        raise SystemExit("相邻行")
    if params.cell(9578, 2).value != "NET-11100" or params.cell(9581, 2).value != "NET-11105":
        raise SystemExit("参数边界")
    if params.cell(9597, 2).value != "NET-11142" or params.cell(9600, 2).value != "NET-11145":
        raise SystemExit("参数边界")
    if params.cell(9601, 2).value != "NET-11145" or params.cell(9604, 2).value != "NET-11154" or params.cell(9607, 2).value != "NET-11162":
        raise SystemExit("参数边界")
    if pending.cell(424, 2).value != "NET-11146" or pending.cell(425, 2).value:
        raise SystemExit("待核边界")
    if third_sheet.cell(671, 2).value != "NET-11162" or alias.max_row != 40:
        raise SystemExit("附表")
    if summary.cell(364, 1).value is None or not str(summary.cell(364, 1).value).startswith(OLD_SUMMARY_LINE):
        raise SystemExit("汇总")
    kept_detail = {index: [detail.cell(index, col).value for col in range(1, 17)] for index in (6981, 6983, 7006, 7008, 7009, 7011, 7018)}
    for row in ROWS:
        _put(detail, row["detail_row"], 5, "待核")
        _put(detail, row["detail_row"], 10, 0)
        _put(detail, row["detail_row"], 11, None)
        _put(detail, row["detail_row"], 12, row["basis"])
        _put(detail, row["detail_row"], 13, None)
        _put(detail, row["detail_row"], 14, None)
        _put(detail, row["detail_row"], 15, None)
        _put(detail, row["detail_row"], 16, row["basis"])
    params.delete_rows(9602, 2)
    params.delete_rows(9598, 2)
    params.delete_rows(9579, 2)
    for offset, row in enumerate(ROWS):
        for col, value in enumerate(["网络", row["standard_id"], "新华三/H3C", row["model"], row["url"], row["basis"]], 1):
            _put(pending, 425 + offset, col, value)
    for index, old in kept_detail.items():
        if [detail.cell(index, col).value for col in range(1, 17)] != old:
            raise SystemExit(index)
    for row in ROWS:
        if detail.cell(row["detail_row"], 5).value != "待核" or detail.cell(row["detail_row"], 11).value or detail.cell(row["detail_row"], 12).value != row["basis"]:
            raise SystemExit("改后明细")
        if [detail.cell(index, 2).value for index in range(2, 7019)].count(row["standard_id"]) != 1:
            raise SystemExit("第二行")
        if any(params.cell(index, 2).value == row["standard_id"] for index in range(9570, 9610)):
            raise SystemExit("参数还在")
    if params.cell(9578, 2).value != "NET-11100" or params.cell(9579, 2).value != "NET-11105":
        raise SystemExit(f"参数删后 {params.cell(9579, 2).value}")
    if params.cell(9595, 2).value != "NET-11142" or params.cell(9596, 2).value != "NET-11145" or params.cell(9598, 2).value != "NET-11154":
        raise SystemExit("参数删后")
    if params.cell(9601, 2).value != "NET-11162" or params.cell(9602, 2).value:
        raise SystemExit("参数删后尾")
    if pending.cell(424, 2).value != "NET-11146" or pending.cell(425, 2).value != "NET-11102" or pending.cell(426, 2).value != "NET-11144" or pending.cell(427, 2).value != "NET-11147" or pending.cell(428, 2).value:
        raise SystemExit("待核追加")
    if third_sheet.cell(671, 2).value != "NET-11162" or alias.max_row != 40:
        raise SystemExit("附表被改")
    detail.auto_filter.ref = "A1:P7018"
    params.auto_filter.ref = "A1:H9601"
    pending.auto_filter.ref = "A1:F427"
    third_sheet.auto_filter.ref = "A1:H671"
    old = summary.cell(364, 1).value
    summary.cell(364, 1).value = old.replace(OLD_SUMMARY_LINE, NEW_SUMMARY_LINE, 1)
    summary.cell(364, 1).font = FONT
    summary.cell(364, 1).alignment = WRAP
    wb.save(EXCEL)
    print("excel", 6982, 7007, 7010, 425)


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
    print("removed", 47539, 47557, 47559)


if __name__ == "__main__":
    main()
