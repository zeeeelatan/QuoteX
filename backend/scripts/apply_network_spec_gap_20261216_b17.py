"""补 NET-01157 到 NET-01220 里还没有规格页的 50 条。

跳过已经有规格页的 14 条。4524GT、4526T-PWR、4550T、4550T-PWR
并入上一批已经写过的订货号，不改基型号的规格和价格。
"""
from __future__ import annotations

import os
import subprocess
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
BATCH = "网络规格补采20261216-b17"
NT = "北电网络/Nortel"
BJ = "北极星光/BJXG"
APX = "北京华夏创新科技限公司/AppEx Networks"
SKIPPED = {
    "NET-01166", "NET-01171", "NET-01172", "NET-01173", "NET-01174",
    "NET-01185", "NET-01186", "NET-01187", "NET-01192", "NET-01193",
    "NET-01194", "NET-01196", "NET-01200", "NET-01202",
}
U470 = "https://www.andovercg.com/datasheets/notrel-baystack-470.pdf"
UERS = "https://www.zones.com/images/pdf/avaya-ethernet-routing-switch-4000-series.pdf"
U86 = "https://www.logix.ca/catalogue/vproducts/NORTEL-NETWORKS-CANADA10.html"
UA = "https://www.myprice.cn/manu/front/productdetail_6654_0_462733.html"
UB = "https://www.myprice.cn/manu/front/productlist_6654_0_96_0_1.html"
NOTE = "经销商或存档参数页，低置信。"
MERGES = [
    ("NET-01175", "NET-01148", "4524GT"),
    ("NET-01180", "NET-01150", "4526T-PWR"),
    ("NET-01183", "NET-01147", "4550T"),
    ("NET-01184", "NET-01149", "4550T-PWR"),
]


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def item(**kwargs):
    kwargs.setdefault("rack", None)
    kwargs.setdefault("pdf", None)
    kwargs.setdefault("fields", [])
    return kwargs


def third(standard_id, model, url, source, summary, basis, fields, rack=None):
    return item(
        standard_id=standard_id, model=model, brand=NT, disposition="三方", url=url,
        source_name=source, source_kind="三方", rack=rack, confidence="低",
        method="三方页面/型号精确匹配", note=NOTE, basis=basis, summary=summary, fields=fields,
    )


def miss(standard_id, model, brand, disposition, url, basis):
    return item(standard_id=standard_id, model=model, brand=brand, disposition=disposition, url=url, basis=basis)


def merged(standard_id, model, base_model, base_id, basis):
    return item(
        standard_id=standard_id, model=model, brand=NT, disposition="并入别名", url=UERS,
        target=base_model, target_id=base_id, basis=basis, summary=f"并入 {base_model}",
    )


WRITTEN = [
    third("NET-01157", "BAYSTACK 470-48T", U470, "Andover",
          "48 个百兆口；2 个 GBIC；1 个机架单元",
          "Nortel BayStack 470 产品简介点名 470-48T。47 和 48 口可以改用 GBIC。最多堆叠 8 台是上限。2.56Gbps 是级联带宽，没有写入交换容量。规格书这次没有下到，只留链接。没有抄 470-24T。",
          rows(("接口", "端口", "48个10/100BASE-TX，2个内置GBIC；47和48口可改成使用GBIC"),
               ("硬件", "高度", "1个机架单元"),
               ("性能", "级联", "级联带宽2.56Gbps；最多堆叠8台"),
               ("接口", "堆叠", "自带堆叠口，不占上行")),
          rack=1),
    third("NET-01164", "Passport 8606", U86, "Logix",
          "6 槽机箱",
          "经销商目录把 8606 写成 6 slot chassis。没有抄 8610 的 10 槽。",
          rows(("硬件", "槽位", "6槽机箱"),
               ("硬件", "类型", "以太网路由交换机机箱"))),
    third("NET-01165", "Passport 8610", U86, "Logix",
          "10 槽机箱",
          "经销商目录把 8610 写成 10 slot chassis。没有抄 8606 的 6 槽。",
          rows(("硬件", "槽位", "10槽机箱"),
               ("硬件", "类型", "以太网路由交换机机箱"))),
    third("NET-01176", "4526FX", UERS, "Zones",
          "24 个百兆光口加 2 个 Combo",
          "Avaya 订货表 AL4500?01-E6 对应 ERS 4526FX。没有抄电口的 4526T，也没有抄 PoE。",
          rows(("接口", "端口", "24个100BASE-FX，加2个Combo 10/100/1000/SFP"),
               ("硬件", "类型", "ERS 4526FX"))),
    third("NET-01178", "4526GTX-PWR", UERS, "Zones",
          "24 个千兆 PoE 口，4 个共用 SFP，另加 2 个万兆 XFP",
          "订货表 AL4500?16-E6 对应 ERS 4526GTX-PWR。没有抄不带 PWR 的那一行，因为那一行也写了 PoE，分不清。",
          rows(("接口", "端口", "24个10/100/1000BASE-T，支持802.3af PoE，含4个共用SFP，另加2个10GbE XFP"),
               ("硬件", "类型", "ERS 4526GTX-PWR"))),
    third("NET-01179", "4526T", UERS, "Zones",
          "24 个百兆电口加 2 个 Combo",
          "订货表 AL4500?03-E6 对应 ERS 4526T，不带 PoE。没有抄 4526T-PWR，也没有抄 4526FX 的光口。",
          rows(("接口", "端口", "24个10/100BASE-TX，加2个Combo 10/100/1000/SFP"),
               ("硬件", "类型", "ERS 4526T"))),
    third("NET-01181", "4548GT", UERS, "Zones",
          "48 个千兆口，含 4 个共用 SFP",
          "订货表 AL4500?04-E6 对应 ERS 4548GT，不带 PoE。没有抄 4548GT-PWR。",
          rows(("接口", "端口", "48个10/100/1000BASE-T，其中4个与SFP共用"),
               ("硬件", "类型", "ERS 4548GT"))),
    third("NET-01182", "4548GT-PWR", UERS, "Zones",
          "48 个千兆 PoE 口，含 4 个共用 SFP",
          "订货表 AL4500?14-E6 对应 ERS 4548GT-PWR。没有抄不带 PoE 的 4548GT。",
          rows(("接口", "端口", "48个10/100/1000BASE-T，支持802.3af PoE，其中4个与SFP共用"),
               ("硬件", "类型", "ERS 4548GT-PWR"))),
    item(standard_id="NET-01197", model="PS-R50A+", brand=BJ, disposition="三方", url=UA,
         source_name="MyPrice", source_kind="三方", confidence="低",
         method="三方页面/型号精确匹配", note=NOTE,
         summary="3G 路由；11n 最高 150Mbps",
         basis="MyPrice 产品页点名 PS-R50A+。页面没有写网口数量，不从 PS-R50A 的 4 个 LAN 抄。",
         fields=rows(("无线", "射频", "802.11b/g/n，最高150Mbps，14个信道"),
                     ("接口", "有线标准", "IEEE802.3、IEEE802.3u"),
                     ("硬件", "类型", "3G无线路由器"),
                     ("硬件", "尺寸", "186.2×119.7×26.5mm"))),
    item(standard_id="NET-01198", model="PS-R50B+", brand=BJ, disposition="三方", url=UB,
         source_name="MyPrice", source_kind="三方", confidence="低",
         method="三方页面/型号精确匹配", note=NOTE,
         summary="3G 路由；最高 300Mbps",
         basis="MyPrice 产品列表点名 PS-R50B+ 为 300Mbps 的 3G 路由器。没有抄 A+ 的 150Mbps 和尺寸。",
         fields=rows(("无线", "射频", "最高300Mbps"),
                     ("硬件", "类型", "3G无线路由器"))),
]
MERGED = [
    merged("NET-01175", "4524GT", "AL4500F05-E6", "NET-01148",
           "上一批 AL4500F05-E6 的规格已经写成 ERS 4524GT。别名追加到订货号上，不改那一行的规格和价格。"),
    merged("NET-01180", "4526T-PWR", "AL4500F13-E6", "NET-01150",
           "上一批 AL4500F13-E6 的规格已经写成 ERS 4526T-PWR。别名追加到订货号上。"),
    merged("NET-01183", "4550T", "AL4500F02-E6", "NET-01147",
           "上一批 AL4500F02-E6 的规格已经写成 ERS 4550T。别名追加到订货号上，不并进 4550T-PWR。"),
    merged("NET-01184", "4550T-PWR", "AL4500F12-E6", "NET-01149",
           "上一批 AL4500F12-E6 的规格已经写成 ERS 4550T-PWR。别名追加到订货号上。"),
]
UNWRITTEN = [
    miss("NET-01158", "CONTIVITY 1750", NT, "仍未找到", "", "订货清单只有 56 位和 128 位的代号，没有端口规格。"),
    miss("NET-01159", "OM3500", NT, "仍未找到", "", "没有找到 OM3500 自己的规格页。"),
    miss("NET-01160", "OM4100", NT, "仍未找到", "", "没有找到 OM4100 自己的规格页。"),
    miss("NET-01161", "OM5200", NT, "仍未找到", "", "没有找到 OM5200 自己的规格页。"),
    miss("NET-01162", "Passport 1612G", NT, "仍未找到", "", "没有找到 Passport 1612G 自己的端口列。不从 1624G 抄。"),
    miss("NET-01163", "Passport 1624G", NT, "仍未找到", "", "没有找到 Passport 1624G 自己的端口列。"),
    miss("NET-01167", "S1624G", NT, "仍未找到", "", "没有资料说明 S1624G 就是 Passport 1624G。不并入。"),
    miss("NET-01168", "S1800", NT, "仍未找到", "", "没有找到 S1800 自己的规格页。"),
    miss("NET-01169", "S1850", NT, "仍未找到", "", "没有找到 S1850 自己的规格页。"),
    miss("NET-01170", "Business Policy Switch 2000", NT, "仍未找到", U470, "470 规格书只说可以和 Business Policy Switch 堆叠，没有它自己的端口。"),
    miss("NET-01177", "4526GTX", NT, "待核", UERS, "订货表 ?06 的 4526GTX 一行也写了 802.3af，和 ?16 的 4526GTX-PWR 分不清。不抄 PoE，也不当成非 PoE。"),
    miss("NET-01188", "S5510", NT, "仍未找到", "", "没有找到 S5510 自己的规格页。不从已有规格的 5510-24T 抄。"),
    miss("NET-01189", "S8006", NT, "仍未找到", "", "没有找到 S8006 自己的槽位数。不从 Passport 8606 的 6 槽抄。"),
    miss("NET-01190", "S8600", NT, "仍未找到", "", "没有资料说明 S8600 就是 Passport 8606。不抄 6 槽。"),
    miss("NET-01191", "S8610", NT, "仍未找到", "", "没有资料说明 S8610 就是 Passport 8610。不抄 10 槽。"),
    miss("NET-01195", "VPN5000", NT, "仍未找到", "", "没有找到 VPN5000 自己的规格页。"),
    miss("NET-01199", "PS-R50C", BJ, "仍未找到", UB, "MyPrice 列表没有 PS-R50C。不从 A+ 或 B+ 抄。"),
    miss("NET-01201", "PS-R50D+", BJ, "仍未找到", UB, "列表里的是 PS-R50D，不是 D+。不抄。"),
    miss("NET-01203", "LotBalance 5530", APX, "仍未找到", "", "介绍只写到 LotBalance 产品线，没有 5530 的端口或吞吐。"),
]
LOT = [
    ("NET-01204", "LotWAN 2300"),
    ("NET-01205", "LotWAN 3000"),
    ("NET-01206", "LotWAN 4832-H"),
    ("NET-01207", "LotWAN 5000"),
    ("NET-01208", "LotWAN\u20023030T"),
    ("NET-01209", "LotWAN\u20023032T"),
    ("NET-01210", "LotWAN\u20023050"),
    ("NET-01211", "LotWAN\u20023052"),
    ("NET-01212", "LotWAN\u20023120T"),
    ("NET-01213", "LotWAN\u20023122T"),
    ("NET-01214", "LotWAN\u20023220"),
    ("NET-01215", "LotWAN\u20023222"),
    ("NET-01216", "LotWAN\u20023300T"),
    ("NET-01217", "LotWAN\u20023302TC167"),
    ("NET-01218", "LotWAN\u20023400"),
    ("NET-01219", "LotWAN\u20023402"),
    ("NET-01220", "LotWAN\u20023520"),
]
UNWRITTEN += [
    miss(sid, model, APX, "仍未找到", "https://articles.e-works.net.cn/security/article120393_11.htm",
         "华夏创新的介绍没有点名这个型号的端口或吞吐。用户手册只分 1Gbps 和 10Gbps 两个平台，不抄到具体型号。")
    for sid, model in LOT
]


def blob(fields) -> str:
    return "\n".join(value for _, _, value in fields)


def check_lists() -> None:
    ids = [row["standard_id"] for row in WRITTEN + MERGED + UNWRITTEN]
    expect = [f"NET-{num:05d}" for num in range(1157, 1221) if f"NET-{num:05d}" not in SKIPPED]
    if sorted(ids, key=lambda sid: int(sid.split("-")[1])) != expect or len(ids) != 50:
        raise RuntimeError(f"不是这 50 条: {len(ids)} {set(expect) - set(ids)}")
    text = {row["standard_id"]: blob(row["fields"]) for row in WRITTEN}
    if "24个" in text["NET-01157"] or "48个" not in text["NET-01157"] or "机架单元" not in text["NET-01157"]:
        raise RuntimeError("470 口数或高度不对")
    if "10槽" in text["NET-01164"] or "6槽" not in text["NET-01164"]:
        raise RuntimeError("8606 槽位不对")
    if "6槽" in text["NET-01165"] or "10槽" not in text["NET-01165"]:
        raise RuntimeError("8610 槽位不对")
    if "PoE" in text["NET-01176"] or "100BASE-FX" not in text["NET-01176"]:
        raise RuntimeError("4526FX 混了")
    if "PoE" in text["NET-01179"] or "FX" in text["NET-01179"] or "24个" not in text["NET-01179"]:
        raise RuntimeError("4526T 混了")
    if "48个" in text["NET-01178"] or "PoE" not in text["NET-01178"] or "XFP" not in text["NET-01178"]:
        raise RuntimeError("4526GTX-PWR 混了")
    if "PoE" in text["NET-01181"] or "48个" not in text["NET-01181"]:
        raise RuntimeError("4548GT 混了")
    if "PoE" not in text["NET-01182"] or "48个" not in text["NET-01182"]:
        raise RuntimeError("4548GT-PWR 混了")
    if "300" in text["NET-01197"] or "150" not in text["NET-01197"]:
        raise RuntimeError("R50A+ 速率不对")
    if "150" in text["NET-01198"] or "300" not in text["NET-01198"] or "186" in text["NET-01198"]:
        raise RuntimeError("R50B+ 抄了 A+")
    counts = {}
    for row in WRITTEN + MERGED + UNWRITTEN:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        if row.get("note") and len(row["note"]) > 255:
            raise RuntimeError(row["model"])
    if counts != {"三方": 10, "并入别名": 4, "待核": 1, "仍未找到": 35}:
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
    prices = {}
    for row in WRITTEN + MERGED + UNWRITTEN:
        device = one(db, row["standard_id"])
        if device.model != row["model"] or device.manufacturer != row["brand"] or device.spec_product_id or device.is_archived:
            raise RuntimeError(f"{row['standard_id']} 不能写 {device.model!r} {device.manufacturer!r}")
        prices[row["standard_id"]] = (device.template_id, device.original_price, device.rack_units, device.spec_product_id)
    for sid in SKIPPED:
        if not one(db, sid).spec_product_id:
            raise RuntimeError(f"{sid} 应已有规格")
    base_keep = {}
    for extra_id, base_id, name in MERGES:
        base = one(db, base_id)
        if base.spec_product_id is None or base.is_archived or name not in (base.spec_summary or ""):
            raise RuntimeError(f"{extra_id} 不能并入 {base_id}")
        if name == "4550T" and "4550T-PWR" in (base.spec_summary or ""):
            raise RuntimeError("4550T 并错到 PWR")
        base_keep[base_id] = (base.template_id, base.original_price, base.spec_product_id, base.rack_units, base.model, base.spec_summary)
    dump_database()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=device.manufacturer, series=device.series, model=device.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["source_name"], page_url=row["url"], collect_date="2026-12-16",
            channel_type=row["source_kind"], channel_note=row["note"], remark=row["basis"],
        )
        db.add(spec)
        db.flush()
        for index, (section, name, value) in enumerate(row["fields"]):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        device.spec_product_id = spec.id
        device.spec_match_method = row["method"]
        device.source_level = "C"
        device.source_url = row["url"]
        device.spec_summary = row["summary"]
        if row["rack"] is not None:
            device.rack_units = row["rack"]
        device.switching_cap_gbps = None
        device.downlink_ports = None
        device.uplink_ports = None
    for extra_id, base_id, name in MERGES:
        extra = one(db, extra_id)
        base = one(db, base_id)
        current = base.alias or ""
        if name not in [part.strip() for part in current.split(";") if part.strip()]:
            base.alias = f"{current}; {name}" if current else name
        extra.is_archived = True
        extra.archive_reason = f"并入 {base.model}（{base.standard_id}）。型号与已写规格的订货号相同，规格留在订货号上。"
    db.flush()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        template_id, original_price, old_rack, _spec = prices[row["standard_id"]]
        expect_rack = row["rack"] if row["rack"] is not None else old_rack
        if device.template_id != template_id or device.original_price != original_price or float(device.rack_units or 0) != float(expect_rack or 0):
            raise RuntimeError(f"{row['standard_id']} 价格或高度被改")
        if device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports:
            raise RuntimeError(row["standard_id"])
    for base_id, before in base_keep.items():
        base = one(db, base_id)
        template_id, original_price, spec_id, rack, model, summary = before
        if (base.template_id, base.original_price, base.spec_product_id, base.rack_units, base.model, base.spec_summary) != before:
            raise RuntimeError(f"{base_id} 基型号被改了")
        if name_of(base_id) not in (base.alias or ""):
            raise RuntimeError(f"{base_id} 别名没加上")
    for row in UNWRITTEN:
        device = one(db, row["standard_id"])
        if device.spec_product_id or device.is_archived:
            raise RuntimeError(row["standard_id"])
    db.commit()


def name_of(base_id: str) -> str:
    return next(name for _extra, bid, name in MERGES if bid == base_id)


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, third_ws, pending, alias = wb["明细"], wb["参数明细"], wb["三方来源"], wb["待核"], wb["并入别名"]
    if detail.max_row != 868 or detail.cell(868, 2).value != "NET-01156" or detail.cell(819, 2).value != "NET-01094":
        raise SystemExit("明细边界不对")
    if detail.cell(818, 2).value != "NET-01093" or detail.cell(440, 5).value != "写法偏差改名":
        raise SystemExit("前序行被改")
    if alias.cell(2, 2).value != "NET-00008" or pending.cell(2, 2).value != "NET-00122" or third_ws.max_row != 170:
        raise SystemExit("附表边界不对")
    existing = {detail.cell(row, 2).value for row in range(2, detail.max_row + 1)}
    third_before, pending_before, alias_before = third_ws.max_row, pending.max_row, alias.max_row
    third_added = pending_added = alias_added = 0
    rows_out = WRITTEN + MERGED + UNWRITTEN
    for row in sorted(rows_out, key=lambda item: int(item["standard_id"].split("-")[1])):
        if row["standard_id"] in existing or row["standard_id"] in SKIPPED:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        excel_row = detail.max_row + 1
        new_model = row.get("target") or row["model"]
        alias_written = row["model"] if row["disposition"] == "并入别名" else ""
        values = [
            "网络", row["standard_id"], row["brand"], row["model"], row["disposition"], new_model, alias_written,
            row.get("url"), None, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
            row.get("confidence"), row.get("source_kind"), row.get("source_name"),
            None if written or row["disposition"] == "并入别名" else row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, excel_row, col, value)
        if written:
            for section, name, value in row["fields"]:
                excel_row = params.max_row + 1
                for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["disposition"], section, name, value], 1):
                    _put(params, excel_row, col, cell)
            if row["disposition"] == "三方":
                third_added += 1
                excel_row = third_ws.max_row + 1
                for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["source_name"], row["url"], "低", row["basis"]], 1):
                    _put(third_ws, excel_row, col, cell)
        elif row["disposition"] == "待核":
            pending_added += 1
            excel_row = pending.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row.get("url"), row["basis"]], 1):
                _put(pending, excel_row, col, cell)
        elif row["disposition"] == "并入别名":
            alias_added += 1
            excel_row = alias.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], row["model"], row["target"], row["target_id"], row["model"], row["basis"]], 1):
                _put(alias, excel_row, col, cell)
    new_ids = {detail.cell(row, 2).value for row in range(869, 919)}
    if detail.max_row != 918 or detail.cell(869, 2).value != "NET-01157" or detail.cell(918, 2).value != "NET-01220":
        raise SystemExit(f"追加不对 {detail.max_row}")
    if detail.cell(868, 2).value != "NET-01156" or SKIPPED & new_ids or third_added != 10 or pending_added != 1 or alias_added != 4:
        raise SystemExit(f"数量不对 三方{third_added} 待核{pending_added} 并入{alias_added}")
    if third_ws.max_row != third_before + 10 or pending.max_row != pending_before + 1 or alias.max_row != alias_before + 4:
        raise SystemExit("附表行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third_ws.auto_filter.ref = f"A1:H{third_ws.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-01157 至 NET-01220 跳过已有规格的 14 条后这 50 条：完全匹配 0，系列级参数 0，三方 10，仍未找到 35，待核 1，并入别名 4。4524GT、4526T-PWR、4550T、4550T-PWR 并入已写规格的订货号。4526GTX 因订货表 PoE 冲突未写。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)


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
