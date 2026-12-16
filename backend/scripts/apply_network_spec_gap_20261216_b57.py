"""追加这 50 条。机框只写自己的槽位，上网卡按参数页标题写入。"""
from __future__ import annotations

import os
import subprocess
import urllib.parse
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font
from sqlalchemy.orm import Session

from app.database import SessionLocal, engine
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct
from app.models.network_pricing import NetworkDevice

ROOT = Path(__file__).resolve().parents[2]
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_网络_20261215.xlsx"
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
HW = "华为/HUAWEI"
BATCH = "网络规格补采20261216-b57"


def zh(doc: str, section: str) -> str:
    return f"https://support.huawei.com/enterprise/zh/doc/{doc}/{section}"


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + urllib.parse.quote(keyword)


def exact(standard_id, model, url, summary, basis, fields, rack=None):
    row = {
        "standard_id": standard_id, "model": model, "disposition": "完全匹配", "url": url,
        "summary": summary, "basis": basis, "fields": fields, "level": "A", "channel": "官网",
        "method": "官网文档/型号精确匹配", "note": "硬件描述标题是该型号。",
        "confidence": "高", "source_kind": "官网", "source_name": "华为",
    }
    if rack is not None:
        row["rack"] = rack
    return row


def series(standard_id, model, url, summary, basis):
    return {
        "standard_id": standard_id, "model": model, "disposition": "系列级参数", "url": url,
        "summary": summary, "basis": basis, "fields": [("系列", "系列说明", summary)],
        "level": "A", "channel": "官网", "method": "官网文档/系列级参数",
        "note": "系列页没有某一款的槽位。", "confidence": "高", "source_kind": "官网", "source_name": "华为",
    }


def third(standard_id, model, url, summary, basis, fields, source_name="中关村在线"):
    return {
        "standard_id": standard_id, "model": model, "disposition": "三方", "url": url,
        "summary": summary, "basis": basis, "fields": fields, "level": "C", "channel": "三方",
        "method": "三方渠道/型号精确匹配", "note": "参数页标题是该型号。",
        "confidence": "低", "source_kind": "三方", "source_name": source_name,
    }


def miss(standard_id, model, url, basis):
    return {"standard_id": standard_id, "model": model, "disposition": "仍未找到", "url": url, "basis": basis, "fields": []}


def wifi(kind, rate, watts):
    fields = [("类型", "产品类型", kind)]
    if rate:
        fields.append(("性能", "无线速率", rate))
    if watts:
        fields.append(("电源", "功耗", watts))
    return fields


ROWS = [
    miss("NET-03984", "S8512", zol("S8512"),
         "打开的案例只提到 S8512，不是标题正好是 S8512 的硬件小节。没有抄 S8505 或 S8508 的槽位。"),
    series("NET-03985", "S9300X", "https://support.huawei.com/enterprise/en/doc/EDOC1000138177/7acb3cd6/chassis",
           "S9300X 包含多种机框，槽位数不同",
           "机框页列出 S9310X、S9300X-4、S9300X-8、S9300X-12，槽位数不同。没有写入某一款的槽位，也没有抄 S9312。"),
    exact("NET-03995", "S9712", zh("EDOC1000013715", "9446d6c4"),
          "12个业务板槽，2个主控槽；业务口在线卡上；满配最大功耗4906瓦；高度15U",
          "小节标题是 S9712。12个业务板槽、2个主控槽，业务口在线卡上。满配最大功耗4906瓦。页面写了15U。800瓦、2200瓦和3000瓦是电源模块。没有抄 S9703 或 S9706。",
          [("接口", "槽位", "12个业务板槽，2个主控槽，业务口在线卡上"), ("电源", "功耗", "满配最大功耗4906瓦")], rack=15),
    miss("NET-04003", "R2631E", "https://support.huawei.com/enterprise/en/knowledge/EKB0000109871",
         "打开的是故障案例，不是硬件描述。没有抄 R230D。"),
    miss("NET-04004", "RT-2620", zol("RT-2620"),
         "中关村打开的标题是综合搜索。没有抄 R230D。"),
    miss("NET-04022", "S1016", "http://detail.zol.com.cn/pk/61267_329582.shtml",
         "中关村对比页标题是 H3C S1016，不是华为 S1016。没有抄 16 个口，也没有抄 S1700。"),
    miss("NET-04023", "S1024", "https://detail.zol.com.cn/pk/61263_1137679.shtml",
         "中关村对比页标题是 H3C S1024，不是华为 S1024。没有抄 24 个口，也没有抄 S1700-16G。"),
    miss("NET-04024", "S1205D", zol("S1205D"),
         "中关村打开的标题是综合搜索。没有从型号里的数字猜口数。"),
    miss("NET-04025", "SE1000-E300", zol("SE1000-E300"),
         "官网文档列表没有打开到标题正好是 SE1000-E300 的硬件小节。没有抄 E600。"),
    miss("NET-04026", "SE1000-E600", zol("SE1000-E600"),
         "官网文档列表没有打开到标题正好是 SE1000-E600 的硬件小节。没有抄 E300。"),
    miss("NET-04027", "SIG 1000", zol("SIG 1000"),
         "没有打开到标题正好是 SIG 1000 的硬件小节。没有并进 SIG 1000E，也没有改名。"),
    miss("NET-04028", "SIG 1000E", zol("SIG 1000E"),
         "没有打开到标题正好是 SIG 1000E 的硬件小节。没有并进 SIG 1000。"),
    miss("NET-04029", "SIG 9280E", zol("SIG 9280E"),
         "没有打开到标题正好是 SIG 9280E 的硬件小节。没有改名。"),
    miss("NET-04030", "SIG 9810", zol("SIG 9810"),
         "没有打开到标题正好是 SIG 9810 的硬件小节。没有抄 SIG 9820。"),
    miss("NET-04031", "SIG 9820", zol("SIG 9820"),
         "没有打开到标题正好是 SIG 9820 的硬件小节。没有抄 SIG 9810。"),
    miss("NET-04032", "SIG9800-X16", "https://support.huawei.com/enterprise/en/routers/sig9800-pid-7105693",
         "支持页列出 SIG9800-X16 安装指导，硬件描述要受限权限，没有打开到这一节正文。没有抄 X16A 或 NE40E 的槽位。"),
    miss("NET-04033", "SIG9800-X16A", zol("SIG9800-X16A"),
         "没有打开到标题正好是 SIG9800-X16A 的硬件小节。没有并进 X16。"),
    miss("NET-04034", "SIG9800-X3", zol("SIG9800-X3"),
         "没有打开到标题正好是 SIG9800-X3 的硬件小节。没有抄 X8 的槽位。"),
    miss("NET-04035", "SIG9800-X8", zol("SIG9800-X8"),
         "没有打开到标题正好是 SIG9800-X8 的硬件小节。没有并进 X8A。"),
    miss("NET-04036", "SIG9800-X8A", zol("SIG9800-X8A"),
         "没有打开到标题正好是 SIG9800-X8A 的硬件小节。没有并进 X8。"),
    miss("NET-04037", "MA5200E", zol("MA5200E"),
         "中关村打开的标题是综合搜索。没有抄 MA5200G。"),
    miss("NET-04038", "MA5200EF", zol("MA5200EF"),
         "中关村打开的标题是综合搜索。没有抄 MA5200F。"),
    miss("NET-04039", "MA5200F", zol("MA5200F"),
         "中关村打开的标题是综合搜索。没有抄 MA5200G。"),
    miss("NET-04040", "MA5200G", "https://support.huawei.com/enterprise/en/enterprise-network-router/quidway-ma5200g-pid-15943",
         "打开的支持页没有硬件描述正文。没有抄 MA5200F。"),
    miss("NET-04041", "MA5300", zol("MA5300"),
         "中关村打开的标题是综合搜索。没有抄 MA5200。"),
    miss("NET-04042", "MA5620G-16", "https://support.huawei.cn/enterprise/zh/optical-access/smartax-ma5620-pid-1563473",
         "打开的是 SmartAX MA5620 文档列表，没有标题正好是 MA5620G-16 的小节。没有并进 MA5620 或 MA5680T。"),
    miss("NET-04054", "SRG1200", zol("SRG1200"),
         "中关村打开的标题是综合搜索。没有抄 SRG1210。"),
    miss("NET-04055", "SRG1210-S", zol("SRG1210-S"),
         "中关村打开的标题是综合搜索。没有抄 SRG1210-W。"),
    miss("NET-04056", "SRG1210-W", zol("SRG1210-W"),
         "中关村打开的标题是综合搜索。没有抄 SRG1210-S。"),
    miss("NET-04057", "SRG1220", zol("SRG1220"),
         "中关村打开的标题是综合搜索。没有抄 SRG1220-W。"),
    miss("NET-04058", "SRG1220-W", zol("SRG1220-W"),
         "中关村打开的标题是综合搜索。没有抄不带 W 的 SRG1220。"),
    miss("NET-04059", "SRG2200", zol("SRG2200"),
         "经销页面把 SRG2210 和 SRG2220 写在一起，没有标题正好是 SRG2200 的小节。没有挑一款。"),
    miss("NET-04060", "SRG2210", zol("SRG2210"),
         "经销页面把 SRG2210 和 SRG2220 写在同一张表里，不是中关村、太平洋或京东的单独参数页。没有写入。"),
    miss("NET-04061", "SRG2220", zol("SRG2220"),
         "经销页面把 SRG2220 和 SRG2210 写在同一张表里。没有抄 SRG2210 的转发性能。"),
    miss("NET-04062", "SRG2320", zol("SRG2320"),
         "官网彩页标题是 SRG2300 系列，表里是 SRG2320EI，不是 SRG2320。没有抄那一列。"),
    miss("NET-04063", "SRG3200", zol("SRG3200"),
         "中关村打开的标题是综合搜索。没有抄 SRG2200。"),
    miss("NET-04064", "SRG3230", zol("SRG3230"),
         "中关村打开的标题是综合搜索。没有抄 SRG3240。"),
    miss("NET-04065", "SRG3240", zol("SRG3240"),
         "中关村打开的标题是综合搜索。没有抄 SRG3230。"),
    miss("NET-04066", "SRG3250", zol("SRG3250"),
         "中关村打开的标题是综合搜索。没有抄 SRG3260。"),
    miss("NET-04067", "SRG3260", zol("SRG3260"),
         "中关村打开的标题是综合搜索。没有抄 SRG3250。"),
    miss("NET-04068", "SRG3300", zol("SRG3300"),
         "中关村打开的标题是综合搜索。没有抄 SRG3360。"),
    miss("NET-04069", "SRG3360", zol("SRG3360"),
         "中关村打开的标题是综合搜索。没有抄 SRG3300。"),
    miss("NET-04070", "TC7001", zol("TC7001"),
         "中关村打开的标题是综合搜索。"),
    third("NET-04071", "E3533", "https://product.pconline.com.cn/wireless_router/huawei/1028076.html",
          "3G无线路由器；无线速率21Mbps",
          "太平洋参数页全称是华为 E3533。3G无线路由器，无线速率21Mbps。页面没有写功耗。这是上网设备，不是交换机。",
          wifi("3G无线路由器", "21Mbps", None), "太平洋"),
    third("NET-04072", "E5330Bs-2", "https://detail.zol.com.cn/1165/1164324/param.shtml",
          "3G无线路由器；尺寸92.8×60×14毫米",
          "中关村参数页标题是华为E5330Bs-2。3G无线路由器，尺寸92.8×60×14毫米。最高传输速率写着暂无数据，没有补功耗。没有抄 E3533。",
          wifi("3G无线路由器", None, None)),
    miss("NET-04073", "E5373", zol("E5373"),
         "中关村打开的标题不是 E5373 的参数页。没有抄 E5375。"),
    third("NET-04074", "E5375", "https://gz.zol.com.cn/560/5608618.html",
          "便携式无线路由器；最高传输速率150Mbps；功耗小于6瓦",
          "中关村行情页的参数表名称是华为 E5375。便携式无线路由器，最高传输速率150Mbps，功耗小于6瓦。这是随身WiFi，不是交换机。没有抄 E5373。",
          wifi("便携式无线路由器", "最高150Mbps", "小于6瓦")),
    third("NET-04075", "E5573s-852", "https://detail.zol.com.cn/1137/1136470/param.shtml",
          "4G随身WiFi，中国移动；最高传输速率150Mbps；功耗3.5瓦",
          "中关村参数页标题是华为E5573s-852。4G随身WiFi，中国移动，最高传输速率150Mbps，功耗3.5瓦。没有抄 853 或 856。",
          wifi("4G随身WiFi，中国移动", "最高150Mbps", "3.5瓦")),
    third("NET-04076", "E5573s-853", "https://detail.zol.com.cn/1137/1136466/param.shtml",
          "4G随身WiFi，中国移动；最高传输速率150Mbps；功耗3.5瓦",
          "中关村参数页标题是华为E5573s-853。4G随身WiFi，中国移动，支持 TDD-LTE、FDD-LTE 和 TD-SCDMA，最高传输速率150Mbps，功耗3.5瓦。太平洋同一页也是3.5瓦和150Mbps。没有抄 852 或 856。",
          wifi("4G随身WiFi，中国移动", "最高150Mbps", "3.5瓦")),
    third("NET-04077", "E5573s-856", "https://detail.zol.com.cn/1137/1136459/param.shtml",
          "4G随身WiFi，中国联通；最高传输速率150Mbps；功耗3.5瓦",
          "中关村参数页标题是华为E5573s-856。4G随身WiFi，中国联通，最高传输速率150Mbps，功耗3.5瓦。没有抄 852 或 853。",
          wifi("4G随身WiFi，中国联通", "最高150Mbps", "3.5瓦")),
]


def check_lists() -> None:
    counts = {}
    urls = []
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        urls.append(row["url"])
        if "电源功率没有写" in row["basis"] or "电源功率没有写" in (row.get("summary") or ""):
            raise RuntimeError(row["standard_id"])
    if len(ROWS) != 50 or len(set(urls)) != 50 or len({row["standard_id"] for row in ROWS}) != 50:
        raise RuntimeError("rows")
    if counts != {"完全匹配": 1, "系列级参数": 1, "三方": 6, "仍未找到": 42}:
        raise RuntimeError(counts)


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


def one(db: Session, standard_id: str) -> NetworkDevice:
    return db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one()


def apply(db: Session) -> None:
    check_lists()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46492:
        raise RuntimeError("spec id")
    if one(db, "NET-03419").spec_product_id != 46429 or one(db, "NET-03420").spec_product_id != 46437:
        raise RuntimeError("frozen")
    frozen = {}
    for spec_id in range(46438, 46493):
        product = db.get(DeviceSpecProduct, spec_id)
        if product is None:
            raise RuntimeError(spec_id)
        frozen[spec_id] = (product.model, product.remark)
    kept = {sid: one(db, sid).spec_summary for sid in ("NET-03419", "NET-03420")}
    prices = {}
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != HW or item.spec_product_id or item.is_archived:
            raise RuntimeError(row["standard_id"])
        prices[row["standard_id"]] = (item.template_id, item.original_price, item.rack_units, item.alias)
    dump_database()
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=item.manufacturer, series=item.series, model=item.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site="华为", page_url=row["url"], collect_date="2026-12-16",
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"], pdf_filename=None,
        )
        db.add(spec)
        db.flush()
        for index, (section, name, value) in enumerate(row["fields"]):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        item.spec_product_id = spec.id
        item.spec_match_method = row["method"]
        item.source_level = row["level"]
        item.source_url = row["url"]
        item.evidence_file = None
        item.spec_summary = row["summary"]
        item.switching_cap_gbps = None
        item.downlink_ports = None
        item.uplink_ports = None
        if row.get("rack") is not None:
            item.rack_units = row["rack"]
    db.flush()
    for row in ROWS:
        item = one(db, row["standard_id"])
        template_id, original_price, old_rack, alias = prices[row["standard_id"]]
        if item.template_id != template_id or item.original_price != original_price or item.alias != alias:
            raise RuntimeError(row["standard_id"])
        expected_rack = row["rack"] if row.get("rack") is not None else old_rack
        if float(item.rack_units or 0) != float(expected_rack or 0):
            raise RuntimeError(row["standard_id"])
        if item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if not item.spec_product_id or item.spec_product_id <= 46492:
                raise RuntimeError(row["standard_id"])
        elif item.spec_product_id:
            raise RuntimeError(row["standard_id"])
    for spec_id, snapshot in frozen.items():
        product = db.get(DeviceSpecProduct, spec_id)
        if (product.model, product.remark) != snapshot:
            raise RuntimeError(spec_id)
    for standard_id, summary in kept.items():
        if one(db, standard_id).spec_summary != summary:
            raise RuntimeError(standard_id)
    db.commit()


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    check_lists()
    wb = load_workbook(EXCEL)
    detail, params, pending_sheet, third_sheet = wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"]
    if detail.cell(2868, 2).value != "NET-03983" or detail.cell(2869, 2).value:
        raise SystemExit("明细边界不对")
    if pending_sheet.max_row != 225 or third_sheet.max_row != 429 or wb["并入别名"].max_row != 37 or params.max_row != 7561:
        raise SystemExit("附表边界不对")
    existing = {detail.cell(row, 2).value for row in range(2, 2869)}
    third_added = 0
    for offset, row in enumerate(ROWS):
        if row["standard_id"] in existing:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        excel_row = 2869 + offset
        values = [
            "网络", row["standard_id"], HW, row["model"], row["disposition"], row["model"], "",
            row["url"], None, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
            row.get("confidence"), row.get("source_kind"), row.get("source_name"),
            None if written else row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, excel_row, col, value)
        if written:
            for section, name, value in row["fields"]:
                param_row = params.max_row + 1
                for col, cell in enumerate(["网络", row["standard_id"], HW, row["model"], row["disposition"], section, name, value], 1):
                    _put(params, param_row, col, cell)
        if row["disposition"] == "三方":
            third_added += 1
            third_row = third_sheet.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], HW, row["model"], row["source_name"], row["url"], "低", row["basis"]], 1):
                _put(third_sheet, third_row, col, cell)
    if detail.cell(2868, 2).value != "NET-03983" or detail.cell(2869, 2).value != "NET-03984" or detail.cell(2918, 2).value != "NET-04077":
        raise SystemExit("追加不对")
    if third_added != 6 or pending_sheet.max_row != 225 or third_sheet.max_row != 435 or wb["并入别名"].max_row != 37:
        raise SystemExit("附表被改")
    if params.max_row != 7579:
        raise SystemExit(params.max_row)
    detail.auto_filter.ref = "A1:P2918"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third_sheet.auto_filter.ref = f"A1:H{third_sheet.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 1，系列级参数 1，三方 6，仍未找到 42，待核 0，并入别名 0。没有打开到正文的没有改名。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 1, 1, 6, 42, 0, 0)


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


if __name__ == "__main__":
    main()
