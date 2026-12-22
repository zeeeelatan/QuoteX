"""安全库第四批 50 条补采。窗口 SEC-00183 到 SEC-00232，已有规格的跳过不改。"""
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
from app.models.device_spec import DeviceSpecProduct
from app.models.security_pricing import SecurityDevice

ROOT = Path(__file__).resolve().parents[2]
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_安全_20261222.xlsx"
PDF_DIR = ROOT / "data" / "device_specs" / "pdfs"
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
ABT_URL = "https://www.abtnetworks.com/temp/aqwg.html"
ABT_MARKET_URL = "https://www.abtnetworks.com/market/aqwg.html"
ADT_URL = "https://web.archive.org/web/20160321050021/http://adtsec.com/vpn/"
DAS_AC_URL = "https://www.dbappsecurity.com.cn/product/cloud2236.html"
DAS_DB_URL = "https://www.dbappsecurity.com.cn/product/cloud154.html"
DAS_APT_URL = "https://www.dbappsecurity.com.cn/content/details6065_122555.html"
DAS_ABL_URL = "https://www.dbappsecurity.com.cn/content/details6065_122558.html"
ZOL_A200_URL = "https://detail.zol.com.cn/application_monitoring/index1229036.shtml"
ZOL_A800_URL = "https://detail.zol.com.cn/application_monitoring/index1229037.shtml"
NET_GUARD = {44720: 11, 44721: 11}


def pending(standard_id, brand, model, url, basis):
    return {
        "standard_id": standard_id, "brand": brand, "model": model,
        "disposition": "待核", "new_model": model, "alias": None,
        "url": url, "pdf": None, "fields": [], "basis": basis,
    }


ROWS = [
    pending("SEC-00183", "安博通/ABT", "A6750", ABT_URL,
            "官网安全网关页列出 A6410、A6420、A6430、A6440，没有 A6750。相近型号不能确认是库内整串。整条待核。"),
    pending("SEC-00184", "安博通/ABT", "A6960", ABT_URL,
            "官网安全网关页没有 A6960。没有并进 A6750。整条待核。"),
    pending("SEC-00185", "安博通/ABT", "A6970", ABT_URL,
            "官网安全网关页没有 A6970。没有并进 A6960。整条待核。"),
    pending("SEC-00186", "安博通/ABT", "A6990", ABT_URL,
            "官网安全网关页没有 A6990。没有并进 A6970。整条待核。"),
    pending("SEC-00187", "安博通/ABT", "I7530", ABT_URL,
            "官网安全网关页产品型号写成 IPS-7000 [I7530]，标题前多了系列名，不是库内整串 I7530。没有抄这一行规格。整条待核。"),
    pending("SEC-00188", "安博通/ABT", "I7740", ABT_URL,
            "官网安全网关页列出 IPS-7000 [I7745]，没有 I7740。相近型号不能确认是库内整串。整条待核。"),
    pending("SEC-00189", "安博通/ABT", "I7960", ABT_URL,
            "官网安全网关页产品型号写成 IPS-7000 [I7960]，标题前多了系列名，不是库内整串 I7960。没有抄这一行规格。整条待核。"),
    pending("SEC-00190", "安博通/ABT", "I7990", ABT_URL,
            "官网安全网关页没有 I7990。没有并进 I7960。整条待核。"),
    pending("SEC-00191", "安博通/ABT", "S8310", ABT_URL,
            "官网安全网关页列出 SG-8000 S8530、SG-8000 S8740，没有 S8310。相近型号不能确认是库内整串。整条待核。"),
    pending("SEC-00192", "安博通/ABT", "S8530", ABT_URL,
            "官网安全网关页产品型号写成 SG-8000 S8530，标题前多了系列名，不是库内整串 S8530。没有抄这一行规格。整条待核。"),
    pending("SEC-00193", "安博通/ABT", "S8740", ABT_URL,
            "官网安全网关页产品型号写成 SG-8000 S8740，标题前多了系列名，不是库内整串 S8740。没有抄这一行规格。整条待核。"),
    pending("SEC-00194", "安博通/ABT", "S8750", ABT_MARKET_URL,
            "官网网上超市页列出 SG-8000 S8740、SG-8000 S8745，没有 S8750。相近型号不能确认是库内整串。整条待核。"),
    pending("SEC-00195", "安达通/an da tong", "SJW74-T3200W", ADT_URL,
            "现网 adtsec.com 打不开。归档官网 VPN 页写了 SJW74 系列安全网关，没有 SJW74-T3200W。相近系列页不能确认是库内整串。整条待核。"),
    pending("SEC-00196", "安恒信息/DAS-SECURITY", "ASICS-AM", DAS_AC_URL,
            "官网打开明御网络安全审计系统页，正文简称 DAS-AC，没有 ASICS-AM。相近名称不能确认是库内整串。整条待核。"),
    pending("SEC-00197", "安恒信息/DAS-SECURITY", "DAS-A1080", ZOL_A200_URL,
            "官网数据库审计页没有 DAS-A1080。中关村打开的是安恒DAS-A200，标题带厂商品牌前缀，不是库内整串。相近型号不能确认是同一个产品。整条待核。"),
    pending("SEC-00198", "安恒信息/DAS-SECURITY", "DAS-A1090", ZOL_A200_URL,
            "官网没有 DAS-A1090。没有并进 DAS-A1080。中关村相近页标题带厂商品牌前缀，不要采用。整条待核。"),
    pending("SEC-00199", "安恒信息/DAS-SECURITY", "DAS-A150", ZOL_A200_URL,
            "官网没有 DAS-A150。中关村相关列表出现安恒DAS-A150，标题带厂商品牌前缀，不是库内整串，不要采用。整条待核。"),
    pending("SEC-00200", "安恒信息/DAS-SECURITY", "DAS-A1790", ZOL_A800_URL,
            "官网没有 DAS-A1790。中关村打开的是安恒DAS-A800，标题带厂商品牌前缀。相近型号不能确认是库内整串。整条待核。"),
    pending("SEC-00201", "安恒信息/DAS-SECURITY", "DAS-A180", ZOL_A200_URL,
            "官网没有 DAS-A180。没有并进 DAS-A150。中关村相近页标题带厂商品牌前缀，不要采用。整条待核。"),
    pending("SEC-00202", "安恒信息/DAS-SECURITY", "DAS-A190", ZOL_A200_URL,
            "官网没有 DAS-A190。没有并进 DAS-A180。中关村相近页标题带厂商品牌前缀，不要采用。整条待核。"),
    pending("SEC-00203", "安恒信息/DAS-SECURITY", "DAS-A1900", ZOL_A800_URL,
            "官网没有 DAS-A1900。没有并进 DAS-A1790。中关村相近页标题带厂商品牌前缀，不要采用。整条待核。"),
    pending("SEC-00204", "安恒信息/DAS-SECURITY", "DAS-A200", ZOL_A200_URL,
            "官网数据库审计页没有 DAS-A200。中关村产品页标题是安恒DAS-A200，带厂商品牌前缀，不是库内整串，不要采用。整条待核。"),
    pending("SEC-00205", "安恒信息/DAS-SECURITY", "DAS-A280", ZOL_A200_URL,
            "官网没有 DAS-A280。没有并进 DAS-A200。中关村相近页标题带厂商品牌前缀，不要采用。整条待核。"),
    pending("SEC-00206", "安恒信息/DAS-SECURITY", "DAS-A290", ZOL_A200_URL,
            "官网没有 DAS-A290。没有并进 DAS-A280。中关村相近页标题带厂商品牌前缀，不要采用。整条待核。"),
    pending("SEC-00207", "安恒信息/DAS-SECURITY", "DAS-A300", ZOL_A200_URL,
            "官网没有 DAS-A300。没有并进 DAS-A200。中关村相近页标题带厂商品牌前缀，不要采用。整条待核。"),
    pending("SEC-00208", "安恒信息/DAS-SECURITY", "DAS-A3000", ZOL_A800_URL,
            "官网没有 DAS-A3000。中关村相近页标题带厂商品牌前缀，不要采用。整条待核。"),
    pending("SEC-00209", "安恒信息/DAS-SECURITY", "DAS-A3080", ZOL_A800_URL,
            "官网没有 DAS-A3080。没有并进 DAS-A3000。中关村相近页标题带厂商品牌前缀，不要采用。整条待核。"),
    pending("SEC-00210", "安恒信息/DAS-SECURITY", "DAS-A3090", ZOL_A800_URL,
            "官网没有 DAS-A3090。没有并进 DAS-A3080。中关村相近页标题带厂商品牌前缀，不要采用。整条待核。"),
    pending("SEC-00211", "安恒信息/DAS-SECURITY", "DAS-A3500", ZOL_A800_URL,
            "官网没有 DAS-A3500。中关村相近页标题带厂商品牌前缀，不要采用。整条待核。"),
    pending("SEC-00212", "安恒信息/DAS-SECURITY", "DAS-A3800", ZOL_A800_URL,
            "官网没有 DAS-A3800。没有并进 DAS-A3500。中关村相近页标题带厂商品牌前缀，不要采用。整条待核。"),
    pending("SEC-00213", "安恒信息/DAS-SECURITY", "DAS-A3900", ZOL_A800_URL,
            "官网没有 DAS-A3900。没有并进 DAS-A3800。中关村相近页标题带厂商品牌前缀，不要采用。整条待核。"),
    pending("SEC-00214", "安恒信息/DAS-SECURITY", "DAS-A5090", ZOL_A800_URL,
            "官网没有 DAS-A5090。中关村相近页标题带厂商品牌前缀，不要采用。整条待核。"),
    pending("SEC-00215", "安恒信息/DAS-SECURITY", "DAS-A590", ZOL_A200_URL,
            "官网没有 DAS-A590。中关村相近页标题带厂商品牌前缀，不要采用。整条待核。"),
    pending("SEC-00216", "安恒信息/DAS-SECURITY", "DAS-A880", ZOL_A800_URL,
            "官网没有 DAS-A880。没有并进 DAS-A800。中关村相近页标题带厂商品牌前缀，不要采用。整条待核。"),
    pending("SEC-00217", "安恒信息/DAS-SECURITY", "DAS-A890", ZOL_A800_URL,
            "官网没有 DAS-A890。没有并进 DAS-A880。中关村相近页标题带厂商品牌前缀，不要采用。整条待核。"),
    pending("SEC-00218", "安恒信息/DAS-SECURITY", "DAS-ABL-CH-A780", DAS_ABL_URL,
            "官网白皮书标题是 AiLPHA高级威胁检测与分析系统(DAS-ABL-AXDR2000-K)，没有 DAS-ABL-CH-A780。相近 DAS-ABL 名称不能确认是库内整串。整条待核。"),
    pending("SEC-00219", "安恒信息/DAS-SECURITY", "DAS-ABL-MSA1080", DAS_ABL_URL,
            "官网 DAS-ABL 白皮书没有 DAS-ABL-MSA1080。没有并进 DAS-ABL-CH-A780。整条待核。"),
    pending("SEC-00220", "安恒信息/DAS-SECURITY", "DAS-ABL-MSA3080", DAS_ABL_URL,
            "官网 DAS-ABL 白皮书没有 DAS-ABL-MSA3080。没有并进 DAS-ABL-MSA1080。整条待核。"),
    pending("SEC-00221", "安恒信息/DAS-SECURITY", "DAS-ABL-MSA5080", DAS_ABL_URL,
            "官网 DAS-ABL 白皮书没有 DAS-ABL-MSA5080。没有并进 DAS-ABL-MSA3080。整条待核。"),
    pending("SEC-00222", "安恒信息/DAS-SECURITY", "DAS-ABL-MSA580", DAS_ABL_URL,
            "官网 DAS-ABL 白皮书没有 DAS-ABL-MSA580。没有并进 DAS-ABL-MSA1080。整条待核。"),
    pending("SEC-00223", "安恒信息/DAS-SECURITY", "DAS-ABL-S2100", DAS_ABL_URL,
            "官网 DAS-ABL 白皮书没有 DAS-ABL-S2100。整条待核。"),
    pending("SEC-00224", "安恒信息/DAS-SECURITY", "DAS-ABL-SP600", DAS_ABL_URL,
            "官网 DAS-ABL 白皮书没有 DAS-ABL-SP600。没有并进 DAS-ABL-S2100。整条待核。"),
    pending("SEC-00225", "安恒信息/DAS-SECURITY", "DAS-APT-1000", DAS_APT_URL,
            "官网 APT 白皮书标题是明御APT攻击预警平台(DAS-APT-G)，没有 DAS-APT-1000。相近名称不能确认是库内整串。没有并进 DAS-APT-1000 APT。整条待核。"),
    pending("SEC-00226", "安恒信息/DAS-SECURITY", "DAS-APT-1000 APT", DAS_APT_URL,
            "官网 APT 白皮书没有 DAS-APT-1000 APT。库内整串带空格和 APT 后缀，没有并进 DAS-APT-1000。整条待核。"),
    pending("SEC-00227", "安恒信息/DAS-SECURITY", "DAS-APT-1080", DAS_APT_URL,
            "官网 APT 白皮书没有 DAS-APT-1080。没有并进 DAS-APT-1000。整条待核。"),
    pending("SEC-00228", "安恒信息/DAS-SECURITY", "DAS-APT-1500", DAS_APT_URL,
            "官网 APT 白皮书没有 DAS-APT-1500。没有并进 DAS-APT-1080。整条待核。"),
    pending("SEC-00229", "安恒信息/DAS-SECURITY", "DAS-APT-200", DAS_APT_URL,
            "官网 APT 产品页和白皮书写的是 DAS-APT-G、DAS-APT-G2000，没有 DAS-APT-200。相近名称不能确认是库内整串。整条待核。"),
    pending("SEC-00230", "安恒信息/DAS-SECURITY", "DAS-APT-280", DAS_APT_URL,
            "官网 APT 白皮书没有 DAS-APT-280。没有并进 DAS-APT-200。整条待核。"),
    pending("SEC-00231", "安恒信息/DAS-SECURITY", "DAS-APT-3000", DAS_APT_URL,
            "官网 APT 白皮书没有 DAS-APT-3000。没有并进 DAS-APT-G2000。整条待核。"),
    pending("SEC-00232", "安恒信息/DAS-SECURITY", "DAS-APT-3080", DAS_APT_URL,
            "官网 APT 白皮书没有 DAS-APT-3080。没有并进 DAS-APT-3000。整条待核。"),
]


def check_lists() -> None:
    if len(ROWS) != 50:
        raise RuntimeError(len(ROWS))
    ids = [row["standard_id"] for row in ROWS]
    expected = [f"SEC-{n:05d}" for n in range(183, 233)]
    if ids != expected:
        raise RuntimeError(ids)
    writes = [row for row in ROWS if row["fields"]]
    if writes:
        raise RuntimeError(writes)
    counts = {}
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"待核": 50}:
        raise RuntimeError(counts)


def dump_database() -> Path:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_security_spec_backfill_b4_{datetime.now():%Y%m%d_%H%M%S}.dump"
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


def apply(db: Session) -> list[int]:
    check_lists()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47818:
        raise RuntimeError("spec id")
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47818, True):
        raise RuntimeError("sequence")
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    before_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    before_price = {
        row.standard_id: (row.original_price, row.template_id)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.in_([r["standard_id"] for r in ROWS])).all()
    }
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer, item.spec_product_id))
        if item.rack_units is None or float(item.rack_units) != 1:
            raise RuntimeError((row["standard_id"], item.rack_units))
    dump_database()
    new_ids = []
    after_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    if after_rack != before_rack:
        raise RuntimeError("rack changed")
    for standard_id, old in before_price.items():
        item = one(db, standard_id)
        if (item.original_price, item.template_id) != old:
            raise RuntimeError(("price", standard_id))
        if item.spec_product_id:
            raise RuntimeError(("spec written", standard_id))
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47818:
        raise RuntimeError("spec id after")
    if db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar() != 47818:
        raise RuntimeError("sequence after")
    db.commit()
    return new_ids


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def write_excel() -> None:
    check_lists()
    wb = load_workbook(EXCEL)
    detail, pending_ws, summary = wb["明细"], wb["待核"], wb["汇总"]
    if detail.cell(151, 2).value != "SEC-00182" or detail.cell(152, 2).value:
        raise RuntimeError("detail start")
    counts = {key: 0 for key in ("完全匹配", "系列级参数", "三方", "仍未找到", "待核", "并入别名", "写法偏差改名")}
    pending_row = pending_ws.max_row + 1
    for offset, row in enumerate(ROWS):
        counts[row["disposition"]] += 1
        values = [
            "安全", row["standard_id"], row["brand"], row["model"], row["disposition"], row["new_model"], row["alias"],
            row["url"], row["pdf"], 0, None, row["basis"],
            None, None, None, row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, 152 + offset, col, value)
        if row["disposition"] == "待核":
            for col, value in enumerate(["安全", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending_ws, pending_row, col, value)
            pending_row += 1
    _put(summary, 40, 1, "第四批 50 条")
    _put(summary, 41, 1, "窗口 SEC-00183 到 SEC-00232。这 50 条当前都没有规格，没有跳过行。")
    _put(summary, 42, 1, "完全匹配")
    _put(summary, 42, 2, counts["完全匹配"])
    _put(summary, 43, 1, "系列级参数")
    _put(summary, 43, 2, counts["系列级参数"])
    _put(summary, 44, 1, "三方")
    _put(summary, 44, 2, counts["三方"])
    _put(summary, 45, 1, "仍未找到")
    _put(summary, 45, 2, counts["仍未找到"])
    _put(summary, 46, 1, "待核")
    _put(summary, 46, 2, counts["待核"])
    _put(summary, 47, 1, "并入别名")
    _put(summary, 47, 2, counts["并入别名"])
    _put(summary, 48, 1, "改名")
    _put(summary, 48, 2, counts["写法偏差改名"])
    _put(summary, 49, 1, "新规格号")
    _put(summary, 49, 2, "无")
    _put(summary, 50, 1, "明细结束行")
    _put(summary, 50, 2, 201)
    if detail.cell(201, 2).value != "SEC-00232" or detail.cell(202, 2).value:
        raise RuntimeError("detail tail")
    wb.save(EXCEL)
    print("excel", EXCEL, "detail_end", 201, counts)


def main() -> None:
    check_lists()
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    db = SessionLocal()
    try:
        new_ids = apply(db)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    write_excel()
    print("specs", new_ids)


if __name__ == "__main__":
    main()
