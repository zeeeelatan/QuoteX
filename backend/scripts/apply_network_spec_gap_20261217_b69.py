"""追加磊科这 50 条。已写入的规格、46578、4202vl-72、N1 和 NB1200C 不改。"""
from __future__ import annotations

import os
import shutil
import subprocess
import urllib.request
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font
from sqlalchemy.orm import Session

from app.database import SessionLocal, engine
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct
from app.models.network_pricing import NetworkDevice

ROOT = Path(__file__).resolve().parents[2]
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_网络_20261215.xlsx"
MAIN_PDF = Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs")
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
BATCH = "网络规格补采20261217-b69"
START = 3319
NC = "磊科/netcore"
ZOL = "中关村在线"
PDF_NSW = "https://www.netcoretec.com/upload2022/portal/20201104/202011040910574067.pdf"
PDF_605 = "https://www.netcoretec.com/upload2022/portal/20201103/202011031350311394.pdf"
PDF_605P = "https://www.netcoretec.com/upload2022/portal/20201103/202011031342589052.pdf"
PDF_702 = "https://www.netcoretec.com/upload2022/portal/20201103/202011031337206762.pdf"
PDF_618 = "https://www.netcoretec.com/upload2022/portal/20201103/202011031338526275.pdf"
PDF_SHARE = "https://www.netcoretec.com/upload2022/portal/20201103/202011031334446014.pdf"
PAGE = "https://www.netcoretec.com/product-center/commercial/{}/{}.html"
FROZEN = list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46660))
GAPS = list(range(46555, 46572)) + [46578]
TARGET_IDS = [f"NET-{n:05d}" for n in (
    list(range(4621, 4636)) + list(range(4637, 4645)) + [4648, 4649]
    + list(range(4652, 4656)) + list(range(4659, 4680))
)]
PDFS = {
    "nsw": ("网络-磊科/netcore-nsw16-manual.pdf", PDF_NSW),
    "605": ("网络-磊科/netcore-nw605plus-manual.pdf", PDF_605),
}


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def page(kind: str, number: int) -> str:
    return PAGE.format(kind, number)


def exact(standard_id, model, url, summary, basis, fields, pdf=None):
    return {
        "standard_id": standard_id, "model": model, "brand": NC, "disposition": "完全匹配",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": pdf,
        "level": "A", "channel": "官网", "method": "官网文档/型号精确匹配",
        "note": "只抄这一款自己的那一节。", "confidence": "高", "source_kind": "官网",
        "source_name": "磊科", "site": "磊科",
    }


def miss(standard_id, model, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": NC, "disposition": "仍未找到",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def review(standard_id, model, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": NC, "disposition": "待核",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def gone(standard_id, model, note):
    return miss(standard_id, model, zol(f"磊科 {model}"), note)


def box(standard_id, model, url, ports, cap, basis, poe=None):
    fields = [("接口", "端口", ports), ("性能", "交换容量", cap)]
    summary = f"{ports}；交换容量{cap}"
    if poe:
        fields.append(("电源", "PoE功率", poe))
        summary += f"；PoE {poe}"
    return exact(standard_id, model, url, summary, basis, fields)


ROWS = [
    gone("NET-04621", "3105NS", "官网产品页没有标题正好是 3105NS 的端口小节。没有从5猜口数，也没有抄 3108NS。"),
    gone("NET-04622", "3108NS", "官网产品页没有标题正好是 3108NS 的端口小节。没有抄 3105NS，也没有从8猜口数。"),
    gone("NET-04623", "3308NS", "官网产品页没有标题正好是 3308NS 的端口小节。没有抄 3816NS 或 3824DNS。"),
    gone("NET-04624", "3816NS", "官网产品页没有标题正好是 3816NS 的端口小节。没有从16猜口数。"),
    gone("NET-04625", "3824DNS", "官网产品页没有标题正好是 3824DNS 的端口小节。没有从24猜口数。"),
    gone("NET-04626", "5116NS", "官网产品页没有标题正好是 5116NS 的端口小节。没有抄 5124NS。"),
    gone("NET-04627", "5124NS", "官网产品页没有标题正好是 5124NS 的端口小节。没有抄 5116NS。"),
    gone("NET-04628", "6008NS", "官网产品页没有标题正好是 6008NS 的端口小节。没有抄 6024NSW 或 6124NSM。"),
    gone("NET-04629", "6024NSW", "官网产品页没有标题正好是 6024NSW 的端口小节。没有从24猜口数。"),
    gone("NET-04630", "6124NSM", "官网产品页没有标题正好是 6124NSM 的端口小节。没有抄 6024NSW。"),
    gone("NET-04631", "7008DNS", "官网产品页没有标题正好是 7008DNS 的端口小节。没有抄 7016DNS 或 7024DNS。"),
    gone("NET-04632", "7016DNS", "官网产品页没有标题正好是 7016DNS 的端口小节。没有从16猜口数。"),
    gone("NET-04633", "7024DNS", "官网产品页没有标题正好是 7024DNS 的端口小节。没有从24猜口数。"),
    gone("NET-04634", "7224NSM", "官网产品页没有标题正好是 7224NSM 的端口小节。没有抄 7226DNS。"),
    gone("NET-04635", "7226DNS", "官网产品页没有标题正好是 7226DNS 的端口小节。没有从26猜口数。"),
    box("NET-04637", "NS105D", page("switch", 1151),
        "5个10/100M自适应RJ45端口", "1Gbps",
        "官网规格表型号是 NS105D。端口和背板都是5个10/100M、1Gbps。DC 5V/800mA是适配器，没有写成功耗。没有抄已经有规格的 NS105，也没有抄 NS105P。"),
    box("NET-04638", "NS105P", page("poe-switch", 1171),
        "5个10/100M自适应RJ45端口，端口1到4支持PoE", "1Gbps",
        "官网规格表标题是 NS105P。5个10/100M口，其中端口1到4支持PoE，背板1Gbps。页面没有写出PoE瓦数。交流电压不是整机功耗。没有抄 NS105D，也没有抄不带 P 的型号。"),
    box("NET-04639", "NS106P", page("poe-switch", 1111),
        "4个10/100M PoE口，2个10/100M级联RJ45口", "1.2Gbps",
        "官网规格表型号是 NS106P。页头和PoE栏都写整机最大65瓦、单口最大30瓦。交换内容是1.2G。交流110到220伏是输入电压，没有写成整机功耗。没有抄 NS105P。",
        poe="单口最大30瓦，整机最大65瓦"),
    box("NET-04640", "NS108D", page("switch", 1152),
        "8个10/100M自适应RJ45端口", "1.6Gbps",
        "官网规格表型号是 NS108D。8个10/100M口，背板1.6Gbps。DC 5V/800mA是适配器。没有抄 NS105D 的5口，也没有抄 NS108V。"),
    box("NET-04641", "NS108V", page("switch", 1153),
        "8个10/100Mbps快速以太网端口，端口8为上联口", "1.6Gbps",
        "官网规格表标题是 NS108V。8个10/100Mbps口，并写明其中一个端口8为上联口，背板1.6Gbps。没有把它写成9个口，也没有抄 NS108D 的2K地址表。"),
    box("NET-04642", "NS109P", page("poe-switch", 1172),
        "9个10/100M自适应RJ45端口，端口1到8支持PoE", "1.8Gbps",
        "官网规格表标题是 NS109P。9个10/100M口，端口1到8支持PoE，背板1.8Gbps。页面没有写出PoE瓦数。没有抄 NS105P 的5口。"),
    box("NET-04643", "NS1105PE", page("poe-switch", 1176),
        "5个10/100M自适应RJ45端口，端口1到4支持POE", "1Gbps",
        "官网规格表标题是 NS1105PE。5个10/100M口，端口1到4支持POE，背板1Gbps。页面没有写出PoE瓦数。没有抄 NS110GP。"),
    box("NET-04644", "NS110GP", page("poe-switch", 1174),
        "8个100M PoE口，2个1000M级联RJ45口，1个1000M SFP口", "7.6Gbps",
        "官网规格表型号是 NS110GP。页头和端口栏一致：8个百兆PoE、2个千兆级联、1个千兆SFP。PoE栏写单口最大30瓦、整机最大120瓦。标配120瓦电源是电源输出，没有另写成设备功耗。没有抄 NS110GP V2 的5.6Gbps。",
        poe="单口最大30瓦，整机最大120瓦"),
    box("NET-04648", "NS1306GP", page("poe-switch", 1106),
        "4个10/100/1000M PoE口，1个10/100/1000M级联口，1个SFP扩展槽", "12Gbps",
        "官网规格表型号是 NS1306GP。页头写5个千兆RJ45加1个SFP，端口栏是4个PoE加1个级联加1个SFP，口数一致。PoE整机最大60瓦、单口最大30瓦。没有抄 NS1310GPE，也没有抄已经有规格的 NS315。",
        poe="单口最大30瓦，整机最大60瓦"),
    review("NET-04649", "NS1310GPE", "https://detail.zol.com.cn/1395/1394192/param.shtml",
           "中关村参数页标题是 netcore NS1310GPE。端口数量写8个，端口描述写9个千兆RJ45加1个SFP。同一页口数对不上，没有写入。官网没有这一款的产品页。没有抄 NS1306GP。"),
    box("NET-04652", "NSD1016D", page("switch", 1161),
        "16个10/100M RJ45端口", "3.2Gbps",
        "官网规格表标题是 NSD1016D。页头和端口栏都是16个10/100M，背板3.2Gbps。44毫米不是U。交流100到240伏不是整机功耗。没有并进 NSD1016R，也没有抄已经有规格的 NSD1316D。"),
    gone("NET-04653", "NSD1016R", "官网没有标题正好是 NSD1016R 的产品页。没有把 NSD1016D 的16口和3.2Gbps抄过来。"),
    review("NET-04654", "NSD1024", page("switch", 1163),
           "官网页标题是 NSD1024。页头写16个10/100M口，规格表写24个10/100M口。同一页口数对不上，没有写入。没有抄到 NSD1024D。"),
    review("NET-04655", "NSD1024D", page("switch", 1164),
           "官网页标题是 NSD1024D。页头写16个10/100M口，规格表写24个10/100M口。同一页口数对不上，没有写入。没有抄 NSD1024，也没有抄已经有规格的 NSD1324D。"),
    miss("NET-04659", "NSW1608", PDF_NSW, "NSW16系列手册写明没有单独说明的内容以 NSW1624 为例。没有 NSW1608 自己的端口段，没有把24口抄过来。"),
    gone("NET-04660", "NSW1610", "官网没有标题正好是 NSW1610 的端口小节。没有抄 NSW1624 的24口，也没有从型号猜口数。"),
    miss("NET-04661", "NSW1616", PDF_NSW, "NSW16系列手册没有 NSW1616 自己的端口段，未说明的内容以 NSW1624 为例。没有把24口抄过来。"),
    exact("NET-04662", "NSW1624", PDF_NSW,
          "24个10/100M自适应端口；交换容量4.8Gbps",
          "手册产品概述的标题就是 NSW1624。写明24个10/100M自适应双绞线端口，背板4.8G。交流100到240伏是输入电压，没有写成功耗。没有把这24口抄给 NSW1608 或 NSW1616。",
          [("接口", "端口", "24个10/100M自适应双绞线端口"), ("性能", "交换容量", "4.8Gbps")],
          pdf="nsw"),
    gone("NET-04663", "NSW1626", "官网没有标题正好是 NSW1626 的端口小节。没有抄 NSW1624，也没有从26猜口数。"),
    gone("NET-04664", "NSW1628", "官网没有标题正好是 NSW1628 的端口小节。没有抄 NSW1624。"),
    gone("NET-04665", "NSW1652", "官网没有标题正好是 NSW1652 的端口小节。没有从52猜口数。"),
    gone("NET-04666", "NSW1816", "官网没有标题正好是 NSW1816 的端口小节。没有抄 NSW16 系列的口数。"),
    gone("NET-04667", "NV1300AC", "官网产品页标题是 NW1300AC，不是 NV1300AC。没有把那一页的口数抄过来，也没有编成交换机口。"),
    miss("NET-04668", "NW604", PDF_SHARE, "这份手册页写明以 NW705p 为例，适用于多款。没有 NW604 自己的端口小节，没有把示例型号的口数抄过来。"),
    exact("NET-04669", "NW605+", PDF_605,
          "4个LAN口，1个10M/100M WAN口",
          "用户手册封面是 NW605+。规格写明4个LAN口和1个10M/100M以太网WAN接口。没有抄 NW605P。下载页名叫 NW605P 的那份 PDF 正文是 NW605 PLUS，没有拿来写这一条。",
          [("接口", "端口", "4个LAN口，1个10M/100M以太网WAN接口")],
          pdf="605"),
    miss("NET-04670", "NW605P", PDF_605P, "下载页标题是 NW605P使用说明书，打开的 PDF 正文是 NW605 PLUS。没有 NW605P 自己的端口小节，没有把 PLUS 的口数抄过来。"),
    gone("NET-04671", "NW608", "官网没有标题正好是 NW608 的端口小节。没有抄 NW604 或 NW605+。"),
    miss("NET-04672", "NW614", "https://www.netcoretec.com/service-support/download/manual/363.html",
         "说明书页写明适用于 NW714、NW614 等多款，并以 NW714 为例。没有 NW614 自己的端口小节，没有抄示例型号。"),
    miss("NET-04673", "NW618", PDF_618, "手册封面是 NW618，安装步骤里写的是 NW725P。没有把别的型号的口数写成 NW618。"),
    gone("NET-04674", "NW625 PLUS", "官网没有标题正好是 NW625 PLUS 的端口小节。没有并进 NW625P。"),
    gone("NET-04675", "NW625P", "官网没有标题正好是 NW625P 的端口小节。没有抄 NW625 PLUS。"),
    miss("NET-04676", "NW702", PDF_702, "手册写明便携路由包括 NW712 和 NW702，并以 NW712 说明。规格里的1个复用口没有写成 NW702 自己的固定口。"),
    miss("NET-04677", "NW703", PDF_SHARE, "这份手册以 NW705p 为例，没有 NW703 自己的端口小节。没有抄 NW702 或 NW704。"),
    gone("NET-04678", "NW704", "官网没有标题正好是 NW704 的端口小节。没有抄 NW703 或 NW705+。"),
    miss("NET-04679", "NW705+", PDF_SHARE, "手册页把 NW705+ 和 NW604、NW703 放在一起，并以 NW705p 为例。没有 NW705+ 自己的端口小节，没有抄 NW705P。"),
]


def check_lists() -> None:
    counts: dict[str, int] = {}
    seen = []
    urls: dict[str, int] = {}
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        seen.append(row["standard_id"])
        urls[row["url"]] = urls.get(row["url"], 0) + 1
        blob = row["basis"] + row.get("summary", "") + " ".join(value for _, _, value in row["fields"])
        if "电源功率没有写" in blob:
            raise RuntimeError(row["standard_id"])
    if seen != TARGET_IDS or len(ROWS) != 50:
        raise RuntimeError((len(ROWS), [a for a, b in zip(seen, TARGET_IDS) if a != b][:5], seen[:3], TARGET_IDS[:3]))
    if counts != {"完全匹配": 12, "仍未找到": 35, "待核": 3}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 26:
        raise RuntimeError(sum(len(row["fields"]) for row in ROWS))
    if any(count >= 30 for count in urls.values()):
        raise RuntimeError(urls)


def install_pdfs() -> dict[str, str]:
    saved = {}
    for key, (relative, url) in PDFS.items():
        dests = [ROOT / "data" / "device_specs" / "pdfs" / relative, MAIN_PDF / relative]
        for dest in dests:
            dest.parent.mkdir(parents=True, exist_ok=True)
        target = dests[0]
        if not target.exists() or target.stat().st_size < 1000:
            urllib.request.urlretrieve(url, target)
        if target.read_bytes()[:4] != b"%PDF":
            raise RuntimeError(relative)
        if dests[1].resolve() != target.resolve():
            shutil.copy2(target, dests[1])
        saved[key] = relative
    return saved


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


def device_snapshot(item: NetworkDevice) -> tuple:
    return (
        item.model, item.alias, item.spec_product_id, item.spec_summary, item.spec_match_method,
        item.source_level, item.source_url, item.evidence_file, item.original_price, item.template_id,
        item.rack_units, item.switching_cap_gbps, item.downlink_ports, item.uplink_ports, item.is_archived,
    )


def apply(db: Session, pdfs: dict[str, str]) -> None:
    check_lists()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46659:
        raise RuntimeError("spec id")
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    frozen = {}
    for spec_id in FROZEN:
        product = db.get(DeviceSpecProduct, spec_id)
        if product is None:
            raise RuntimeError(spec_id)
        frozen[spec_id] = (product.model, product.remark)
    for standard_id in ("NET-04268", "NET-04610", "NET-04614"):
        held = one(db, standard_id)
        if held.spec_product_id or held.spec_summary:
            raise RuntimeError(standard_id)
    before = {row.standard_id: device_snapshot(row) for row in db.query(NetworkDevice).all()}
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError(row["standard_id"])
    dump_database()
    new_ids = []
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        relative = pdfs.get(row["pdf"]) if row.get("pdf") else None
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=item.manufacturer, series=item.series, model=item.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["site"], page_url=row["url"], collect_date="2026-12-17",
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"], pdf_filename=relative,
        )
        db.add(spec)
        db.flush()
        new_ids.append(spec.id)
        for index, (section, name, value) in enumerate(row["fields"]):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        item.spec_product_id = spec.id
        item.spec_match_method = row["method"]
        item.source_level = row["level"]
        item.source_url = row["url"]
        item.evidence_file = relative
        item.spec_summary = row["summary"]
        item.switching_cap_gbps = None
        item.downlink_ports = None
        item.uplink_ports = None
    db.flush()
    written = [row["standard_id"] for row in ROWS if row["fields"]]
    if len(new_ids) != 12 or new_ids[0] <= 46659 or new_ids != list(range(new_ids[0], new_ids[0] + 12)):
        raise RuntimeError(new_ids)
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != row["model"] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9]:
            raise RuntimeError(row["standard_id"])
        if item.rack_units != old[10] or item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if not item.spec_product_id or item.spec_product_id <= 46659:
                raise RuntimeError(row["standard_id"])
        elif item.spec_product_id or item.spec_summary != old[3]:
            raise RuntimeError(row["standard_id"])
    for standard_id, snapshot in before.items():
        if standard_id in written:
            continue
        if device_snapshot(one(db, standard_id)) != snapshot:
            raise RuntimeError(standard_id)
    for spec_id, snapshot in frozen.items():
        product = db.get(DeviceSpecProduct, spec_id)
        if (product.model, product.remark) != snapshot:
            raise RuntimeError(spec_id)
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    db.commit()
    print("specs", new_ids[0], new_ids[-1])


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel(pdfs: dict[str, str]) -> None:
    check_lists()
    wb = load_workbook(EXCEL)
    detail, params, pending, third = wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"]
    if detail.cell(3318, 2).value != "NET-04620" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if detail.cell(3075, 2).value != "NET-04268" or detail.cell(3075, 5).value != "待核":
        raise SystemExit("待核行")
    if pending.cell(227, 2).value != "NET-04610" or pending.cell(228, 2).value != "NET-04614":
        raise SystemExit("已有待核")
    if pending.max_row != 228 or third.max_row != 500 or wb["并入别名"].max_row != 37 or params.max_row != 7888:
        raise SystemExit(f"附表边界不对 {pending.max_row} {third.max_row} {params.max_row}")
    existing = {detail.cell(row, 2).value for row in range(2, START)}
    for row in ROWS:
        if row["standard_id"] in existing:
            raise SystemExit(row["standard_id"])
    held = [detail.cell(3075, col).value for col in range(1, 17)]
    for offset, row in enumerate(ROWS):
        written = bool(row["fields"])
        relative = pdfs.get(row["pdf"]) if row.get("pdf") else None
        values = [
            "网络", row["standard_id"], row["brand"], row["model"], row["disposition"], row["model"], None,
            row["url"], relative, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
            row.get("confidence"), row.get("source_kind"), row.get("source_name"),
            None if written else row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, START + offset, col, value)
        if written:
            for section, name, value in row["fields"]:
                param_row = params.max_row + 1
                for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["disposition"], section, name, value], 1):
                    _put(params, param_row, col, cell)
        if row["disposition"] == "待核":
            pending_row = pending.max_row + 1
            for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending, pending_row, col, value)
    if [detail.cell(3075, col).value for col in range(1, 17)] != held:
        raise SystemExit("待核行被改")
    if detail.cell(3318, 2).value != "NET-04620" or detail.cell(START, 2).value != "NET-04621" or detail.cell(3368, 2).value != "NET-04679":
        raise SystemExit("追加不对")
    if detail.cell(3369, 2).value:
        raise SystemExit("多了一行")
    if pending.max_row != 231 or third.max_row != 500 or wb["并入别名"].max_row != 37 or params.max_row != 7914:
        raise SystemExit(f"params {params.max_row} third {third.max_row} pending {pending.max_row}")
    detail.auto_filter.ref = "A1:P3368"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    pending.auto_filter.ref = f"A1:F{pending.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 12，系列级参数 0，三方 0，仍未找到 35，待核 3，并入别名 0。适配器电压和电源模块输出没有写成整机功耗。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 12, 0, 0, 35, 3, 0)


def main() -> None:
    pdfs = install_pdfs()
    db = SessionLocal()
    try:
        apply(db, pdfs)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    update_excel(pdfs)


if __name__ == "__main__":
    main()
