"""补 NET-01221 到 NET-01272 里还没有规格页的 50 条。

跳过已有规格的 BT2920G-18-EI 和 BT2920G-26-EI。
口数只抄点名该型号的那一段，乐活和疾速、千兆和百兆没有混用。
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
BATCH = "网络规格补采20261216-b18"
APX = "北京华夏创新科技限公司/AppEx Networks"
BK = "贝尔金/BELKIN"
BL = "必联/B-Link"
SKIPPED = {"NET-01239", "NET-01240"}
UBEL = "https://product.pconline.com.cn/history/wireless_router/belkin/"
UMY = "http://www.myprice.com.cn/manu/front/productlist_1435_0_96_0_1.html"
U4301 = "https://product.pconline.com.cn/itbk/wlbg/office/1708/9777944.html"
U1103 = "https://product.pconline.com.cn/wireless_router/belkin/506693_detail.html"
UBL = "https://product.pconline.com.cn/history/wireless_router/b-link/"
UBL300 = "https://product.pconline.com.cn/history/wireless_router/b-link/c14633/s5.shtml"
UBL150 = "https://product.pconline.com.cn/history/wireless_router/b-link/c13851_c14632/"
U720 = "http://wap.makepolo.com/product-detail/100353448739.html"
USW = "https://product.pconline.com.cn/history/switch/b_link/c22274/s5.shtml"
ULOT = "https://articles.e-works.net.cn/security/article120393_11.htm"
NOTE = "经销商参数页，低置信。"
PCPOP = "https://www.pcpop.com/article/639216_21.shtml"


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def item(**kwargs):
    kwargs.setdefault("rack", None)
    kwargs.setdefault("fields", [])
    return kwargs


def third(standard_id, model, brand, url, source, summary, basis, fields):
    return item(
        standard_id=standard_id, model=model, brand=brand, disposition="三方", url=url,
        source_name=source, source_kind="三方", confidence="低",
        method="三方页面/型号精确匹配", note=NOTE, basis=basis, summary=summary, fields=fields,
    )


def miss(standard_id, model, brand, disposition, url, basis):
    return item(standard_id=standard_id, model=model, brand=brand, disposition=disposition, url=url, basis=basis)


WRITTEN = [
    third("NET-01241", "F5D7230zh4", BK, UBEL, "太平洋电脑网",
          "11b/g；1 个百兆 WAN 加 4 个百兆 LAN",
          "太平洋历史页点名 F5D7230zh4。泡泡网另写最高 54Mbps。没有抄 11n 型号。",
          rows(("无线", "射频", "802.11b/g；泡泡网写最高54Mbps"),
               ("接口", "端口", "WAN 1个10/100，LAN 4个10/100"))),
    third("NET-01242", "F5D8230zh4", BK, UBEL, "太平洋电脑网",
          "11b/g；1 个百兆 WAN 加 4 个百兆 LAN",
          "太平洋历史页点名 F5D8230zh4，工作频段 2.4GHz。没有抄 8233 的 11n。",
          rows(("无线", "射频", "802.11b/g，2.4GHz"),
               ("接口", "端口", "WAN 1个10/100，LAN 4个10/100"))),
    third("NET-01243", "F5D8232zh4", BK, UBEL, "太平洋电脑网",
          "2.4GHz 11n/g/b；页面没写端口",
          "太平洋历史页只写了无线标准和工作频段。没有从 8233 或 8236 抄口数。",
          rows(("无线", "射频", "802.11n/g/b，2.4GHz"))),
    third("NET-01244", "F5D8233zh4", BK, UBEL, "太平洋电脑网",
          "2.4GHz 11n/g/b；1 个 WAN 加 4 个 LAN，没写口速",
          "太平洋把 F5D8233zh4 的口写成 1 个 WAN 和 4 个 LAN，没有写 10/100 或千兆。没有抄 F5D8233TW4 的 802.3ab。",
          rows(("无线", "射频", "802.11n/g/b，2.4GHz"),
               ("接口", "端口", "1个WAN口，4个LAN口，页面没写口速"))),
    third("NET-01245", "F5D8236zh4", BK, UMY, "MyPrice",
          "1 个百兆 WAN 加 4 个百兆 LAN",
          "MyPrice 点名 F5D8236zh4 的口速。太平洋同名条目写 11n/g/b，局域网是 4 个 10/100。",
          rows(("接口", "端口", "WAN 1个10/100，LAN 4个10/100"),
               ("无线", "射频", "太平洋写802.11n/g/b"))),
    third("NET-01246", "F5D9230zh4", BK, UBEL, "太平洋电脑网",
          "1 个百兆 WAN 加 4 个百兆 LAN；频段只写 2.4GHz",
          "太平洋条目名是 G Plus MIMO(F5D9230zh4)。标准栏有 802.11a，工作频段只写 2.4GHz，不把 11a 写成 5GHz。",
          rows(("无线", "射频", "标准栏写了802.11a/b/g，工作频段只写2.4-2.4835GHz"),
               ("接口", "端口", "WAN 1个10/100，LAN 4个10/100"))),
    third("NET-01247", "F6D4230zh4", BK, UBEL, "太平洋电脑网",
          "11n/g/b；1 个百兆 WAN 加 4 个百兆 LAN",
          "太平洋历史页点名 F6D4230zh4。没有写无线速率，不从别的型号补 300Mbps。",
          rows(("无线", "射频", "802.11n/g/b"),
               ("接口", "端口", "WAN 1个10/100，LAN 4个10/100"))),
    third("NET-01248", "F7D1301zh(乐活版)", BK, UBEL, "太平洋电脑网",
          "2.4GHz 11n/g/b；1 个百兆 WAN 加 4 个百兆 LAN；1 根天线",
          "乐活版没有另列端口。同页 F7D1301zh 写了这些口。没有抄疾速版的 300Mbps 和 2 根天线。",
          rows(("无线", "射频", "802.11n/g/b，2.4GHz"),
               ("无线", "天线", "1根"),
               ("接口", "端口", "WAN 1个10/100，LAN 4个10/100"))),
    third("NET-01249", "F7D2301zh(疾速版)", BK, UBEL, "太平洋电脑网",
          "2.4GHz 最高 300Mbps；1 个 WAN 加 4 个 LAN；2 根内置天线",
          "太平洋把端口和 300Mbps 写在 F7D2301zh，正文称这款为疾速。口速没写，不从乐活版的百兆口抄。",
          rows(("无线", "射频", "802.11n/g/b，2.4GHz，最高300Mbps"),
               ("无线", "天线", "2根内置天线"),
               ("接口", "端口", "1个WAN，4个LAN，页面没写口速"))),
    third("NET-01250", "F7D3302zh(畅享版)", BK, UBEL, "太平洋电脑网",
          "2.4GHz 最高 300Mbps；1 个百兆 WAN 加 4 个百兆 LAN；2 根内置天线",
          "畅享版自己的条目。没有抄不带后缀的 F7D3302zh 的 1 根天线，也没有抄酷玩版的千兆口。",
          rows(("无线", "射频", "802.11b/g/n，2.4GHz，最高300Mbps"),
               ("无线", "天线", "2根内置天线"),
               ("接口", "端口", "WAN 1个10/100，LAN 4个10/100"))),
    third("NET-01251", "F7D4301zh(酷玩版)", BK, U4301, "太平洋电脑网",
          "双频最高 300Mbps；4 个千兆 LAN；2 个 USB",
          "百科点名酷玩版有 4 个千兆 LAN 和 2 个 USB 2.0。历史页写 11b/g/n、300Mbps、2.4GHz 和 5GHz。没有抄 N750 的 450Mbps。",
          rows(("无线", "射频", "802.11b/g/n，2.4GHz和5GHz，最高300Mbps"),
               ("接口", "端口", "4个千兆LAN，2个USB 2.0"))),
    third("NET-01252", "F9K1001zh", BK, UMY, "MyPrice",
          "1 个百兆 WAN 加 4 个百兆 LAN",
          "MyPrice 列表点名 F9K1001zh 的口。无线速率被截断，不补。",
          rows(("接口", "端口", "WAN 1个10/100，LAN 4个10/100"))),
    third("NET-01253", "F9K1002zh", BK, UMY, "MyPrice",
          "1 个百兆 WAN 加 4 个百兆 LAN",
          "MyPrice 列表点名 F9K1002zh 的口。没有抄 F9K1005 的单 LAN。",
          rows(("接口", "端口", "WAN 1个10/100，LAN 4个10/100"))),
    third("NET-01254", "F9K1005zh", BK, UBEL, "太平洋电脑网",
          "便携路由；最高 150Mbps；1 个百兆 WAN 加 1 个百兆 LAN",
          "太平洋点名 F9K1005zh 只有 1 个 LAN。没有抄其他 F9K 的 4 个 LAN。",
          rows(("无线", "射频", "2.4GHz，最高150Mbps"),
               ("硬件", "类型", "便携式无线路由"),
               ("接口", "端口", "WAN 1个10/100，LAN 1个10/100"))),
    third("NET-01255", "F9K1102zh", BK, UBEL, "太平洋电脑网",
          "双频最高 300Mbps；1 个百兆 WAN 加 4 个百兆 LAN；4 根内置天线",
          "太平洋历史页点名 F9K1102ZH。没有抄 F9K1103 参数页上的千兆口。",
          rows(("无线", "射频", "802.11b/g/n，2.4GHz和5GHz，最高300Mbps"),
               ("无线", "天线", "4根内置天线"),
               ("接口", "端口", "WAN 1个10/100，LAN 4个10/100"))),
    third("NET-01257", "F9K1107zh", BK, UBEL, "太平洋电脑网",
          "双频最高 150Mbps",
          "太平洋点名 F9K1107zh。页面没有写端口，不从 1102 抄 4 个百兆口。",
          rows(("无线", "射频", "802.11b/g/n，2.4GHz和5GHz，最高150Mbps"))),
    third("NET-01258", "F9K1116zh", BK, UBEL, "太平洋电脑网",
          "双频 11ac，最高 433Mbps",
          "太平洋点名 F9K1116zh。页面没有写端口，不从 1103 抄千兆口。",
          rows(("无线", "射频", "802.11ac/n/g/b，2.4GHz和5GHz，最高433Mbps"))),
    third("NET-01260", "BL-150RM", BL, UBL, "太平洋电脑网",
          "便携路由；最高 150Mbps；1 个百兆 WAN 加 1 个百兆 LAN",
          "太平洋点名 BL-150RM。没有抄 BL-745R 的 4 个 LAN。",
          rows(("无线", "射频", "802.11b/g/n，2.4GHz，最高150Mbps"),
               ("无线", "天线", "内置天线"),
               ("接口", "端口", "WAN 1个10/100，LAN 1个10/100"))),
    third("NET-01261", "BL-310R", BL, UBL300, "太平洋电脑网",
          "2.4GHz 最高 300Mbps；1 个百兆 WAN 加 4 个百兆 LAN；3 根天线",
          "太平洋 300Mbps 列表点名 BL-310R。没有抄 BL-410R，那个条目没有端口。",
          rows(("无线", "射频", "802.11b/g/n，2.4GHz，最高300Mbps"),
               ("无线", "天线", "3根外置天线，5dBi"),
               ("接口", "端口", "WAN 1个10/100，LAN 4个10/100"))),
    third("NET-01264", "BL-410R", BL, UBL300, "太平洋电脑网",
          "最高 300Mbps；页面没写端口",
          "太平洋只写了 BL-410R 的速率和 WPS。不从 BL-310R 抄 4 个 LAN。",
          rows(("无线", "射频", "最高300Mbps"))),
    third("NET-01269", "BL-720G", BL, U720, "马可波罗",
          "最高 150Mbps；1 个百兆 WAN 加 1 个百兆 LAN；内置电池",
          "商家页点名 BL-720G。只有 1 个 LAN，另有 USB 插 3G 上网卡。没有抄 4 口路由。",
          rows(("无线", "射频", "802.11n/g/b，最高150Mbps"),
               ("无线", "天线", "内置天线"),
               ("接口", "端口", "WAN 1个10/100，LAN 1个10/100，USB可接3G上网卡"),
               ("电源", "电池", "内置2000mAh锂电池"))),
    third("NET-01271", "BL-741R", BL, UBL, "太平洋电脑网",
          "最高 150Mbps；1 个百兆 WAN 加 4 个百兆 LAN；1 根外置天线",
          "太平洋点名 BL-741R。没有抄 BL-745R 的条目，虽然口数相同，仍按这一行写。",
          rows(("无线", "射频", "802.11b/g/n，最高150Mbps"),
               ("无线", "天线", "1根外置天线"),
               ("接口", "端口", "WAN 1个10/100，LAN 4个10/100"))),
    third("NET-01272", "BL-745R", BL, UBL150, "太平洋电脑网",
          "2.4GHz 最高 150Mbps；1 个百兆 WAN 加 4 个百兆 LAN；1 根外置天线",
          "太平洋 150Mbps 外置天线列表点名 BL-745R。没有抄 BL-720G 的单 LAN。",
          rows(("无线", "射频", "802.11b/g/n，2.4GHz，最高150Mbps"),
               ("无线", "天线", "1根外置天线"),
               ("接口", "端口", "WAN 1个10/100，LAN 4个10/100"))),
]
UNWRITTEN = [
    miss("NET-01256", "F9K1103zh", BK, "待核", U1103,
         "参数页同时写 1 个百兆 WAN 和 1 个千兆 WAN、4 个千兆 LAN；历史列表写成 1 个百兆 WAN 和 4 个百兆 LAN。不选。"),
    miss("NET-01267", "BL-5224", BL, "待核", USW,
         "太平洋把 BL-5224 写成 24 口、传输速率含 1000Mbps、背板 48Gbps，和上一行 BL-G5224 的千兆参数相同，端口没有写成 24 个千兆口。不把千兆型号套过来。"),
]
LOT = [
    ("NET-01221", "LotWAN\u20023522"), ("NET-01222", "LotWAN\u20023620T"), ("NET-01223", "LotWAN\u20023622T"),
    ("NET-01224", "LotWAN\u20023700T"), ("NET-01225", "LotWAN\u20023702T"), ("NET-01226", "LotWAN\u20023720"),
    ("NET-01227", "LotWAN\u20023722"), ("NET-01228", "LotWAN\u20023800"), ("NET-01229", "LotWAN\u20023802"),
    ("NET-01230", "LotWAN\u20023820"), ("NET-01231", "LotWAN\u20023822"), ("NET-01232", "LotWAN\u20023840"),
    ("NET-01233", "LotWAN\u20023842"), ("NET-01234", "LotWAN\u20023920"), ("NET-01235", "LotWAN\u20023922"),
    ("NET-01236", "LotWAN\u20023940"), ("NET-01237", "LotWAN\u20023942"), ("NET-01238", "LotWAN1300"),
]
UNWRITTEN += [
    miss(sid, model, APX, "仍未找到", ULOT, "介绍和 LotWan3000 技术稿都没有这个型号自己的端口或吞吐。不把通用加速倍数抄过来。")
    for sid, model in LOT
]
UNWRITTEN += [
    miss("NET-01259", "BL-105+", BL, "仍未找到", "", "没有找到 BL-105+ 自己的端口页。"),
    miss("NET-01262", "BL-3226", BL, "仍未找到", "", "厂商目录只有名字，没有端口数。不从 24 口型号抄。"),
    miss("NET-01263", "BL-360", BL, "仍未找到", "", "没有找到 BL-360 自己的规格页。"),
    miss("NET-01265", "BL-430R", BL, "仍未找到", "", "没有找到 BL-430R 自己的规格页。不从 BL-410R 抄。"),
    miss("NET-01266", "BL-5205", BL, "仍未找到", "", "厂商目录只有名字，没有端口数。"),
    miss("NET-01268", "BL-600N", BL, "仍未找到", "", "没有找到 BL-600N 自己的规格页。不从 BL-R600N+ 抄。"),
    miss("NET-01270", "BL-740R", BL, "仍未找到", UBL, "太平洋有这个名字，参数是空的。不从 BL-741R 抄。"),
]


def blob(fields) -> str:
    return "\n".join(value for _, _, value in fields)


def check_lists() -> None:
    ids = [row["standard_id"] for row in WRITTEN + UNWRITTEN]
    expect = [f"NET-{num:05d}" for num in range(1221, 1273) if f"NET-{num:05d}" not in SKIPPED]
    if sorted(ids, key=lambda sid: int(sid.split("-")[1])) != expect or len(ids) != 50:
        raise RuntimeError(f"不是这 50 条: {len(ids)} {set(expect) - set(ids)}")
    text = {row["standard_id"]: blob(row["fields"]) for row in WRITTEN}
    if "11n" in text["NET-01241"] or "11n" in text["NET-01242"]:
        raise RuntimeError("7230 或 8230 被写成 11n")
    if "10/100" in text["NET-01244"] or "10/100" in text["NET-01249"]:
        raise RuntimeError("没写口速的型号被补了百兆")
    if "4个" in text["NET-01254"] or "1个10/100" not in text["NET-01254"]:
        raise RuntimeError("F9K1005 口数不对")
    if "千兆" in text["NET-01255"] or "300" not in text["NET-01255"]:
        raise RuntimeError("1102 被写成千兆")
    if "450" in text["NET-01251"] or "千兆" not in text["NET-01251"]:
        raise RuntimeError("酷玩版混了")
    if "300" in text["NET-01248"] or "1根" not in text["NET-01248"]:
        raise RuntimeError("乐活版抄了疾速")
    if "2根" not in text["NET-01250"] or "千兆" in text["NET-01250"]:
        raise RuntimeError("畅享版抄了酷玩")
    if "4个" in text["NET-01260"] or "4个" in text["NET-01269"]:
        raise RuntimeError("单 LAN 被写成 4 口")
    if "4个" in text["NET-01264"] or "300" not in text["NET-01264"]:
        raise RuntimeError("410R 抄了端口")
    if "300" in text["NET-01272"] or "4个" not in text["NET-01272"]:
        raise RuntimeError("745R 不对")
    if "3根" not in text["NET-01261"] or "150" in text["NET-01261"]:
        raise RuntimeError("310R 不对")
    counts = {}
    for row in WRITTEN + UNWRITTEN:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        if row.get("note") and len(row["note"]) > 255:
            raise RuntimeError(row["model"])
    if counts != {"三方": 23, "待核": 2, "仍未找到": 25}:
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
    for row in WRITTEN + UNWRITTEN:
        device = one(db, row["standard_id"])
        if device.model != row["model"] or device.manufacturer != row["brand"] or device.spec_product_id or device.is_archived:
            raise RuntimeError(f"{row['standard_id']} 不能写 {device.model!r} {device.manufacturer!r}")
        prices[row["standard_id"]] = (device.template_id, device.original_price, device.rack_units)
    for sid in SKIPPED:
        if not one(db, sid).spec_product_id:
            raise RuntimeError(f"{sid} 应已有规格")
    dump_database()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=device.manufacturer, series=device.series, model=device.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["source_name"], page_url=row["url"], collect_date="2026-12-16",
            channel_type="三方", channel_note=row["note"], remark=row["basis"],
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
        device.switching_cap_gbps = None
        device.downlink_ports = None
        device.uplink_ports = None
    db.flush()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        template_id, original_price, rack = prices[row["standard_id"]]
        if (device.template_id, device.original_price, device.rack_units) != (template_id, original_price, rack):
            raise RuntimeError(f"{row['standard_id']} 价格或高度被改")
        if device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports:
            raise RuntimeError(row["standard_id"])
    for row in UNWRITTEN:
        if one(db, row["standard_id"]).spec_product_id:
            raise RuntimeError(row["standard_id"])
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, third_ws, pending, alias = wb["明细"], wb["参数明细"], wb["三方来源"], wb["待核"], wb["并入别名"]
    if detail.max_row != 918 or detail.cell(918, 2).value != "NET-01220" or detail.cell(869, 2).value != "NET-01157":
        raise SystemExit("明细边界不对")
    if detail.cell(440, 5).value != "写法偏差改名" or alias.cell(2, 2).value != "NET-00008" or pending.cell(2, 2).value != "NET-00122":
        raise SystemExit("前序行被改")
    if third_ws.max_row != 180 or pending.max_row != 86 or alias.max_row != 31:
        raise SystemExit("附表边界不对")
    existing = {detail.cell(row, 2).value for row in range(2, detail.max_row + 1)}
    third_added = pending_added = 0
    for row in sorted(WRITTEN + UNWRITTEN, key=lambda item: int(item["standard_id"].split("-")[1])):
        if row["standard_id"] in existing or row["standard_id"] in SKIPPED:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        excel_row = detail.max_row + 1
        values = [
            "网络", row["standard_id"], row["brand"], row["model"], row["disposition"], row["model"], "",
            row.get("url"), None, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
            row.get("confidence"), row.get("source_kind"), row.get("source_name"),
            None if written else row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, excel_row, col, value)
        if written:
            for section, name, value in row["fields"]:
                excel_row = params.max_row + 1
                for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["disposition"], section, name, value], 1):
                    _put(params, excel_row, col, cell)
            third_added += 1
            excel_row = third_ws.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["source_name"], row["url"], "低", row["basis"]], 1):
                _put(third_ws, excel_row, col, cell)
        elif row["disposition"] == "待核":
            pending_added += 1
            excel_row = pending.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row.get("url"), row["basis"]], 1):
                _put(pending, excel_row, col, cell)
    new_ids = {detail.cell(row, 2).value for row in range(919, 969)}
    if detail.max_row != 968 or detail.cell(919, 2).value != "NET-01221" or detail.cell(968, 2).value != "NET-01272":
        raise SystemExit(f"追加不对 {detail.max_row}")
    if detail.cell(918, 2).value != "NET-01220" or SKIPPED & new_ids or third_added != 23 or pending_added != 2:
        raise SystemExit(f"数量不对 三方{third_added} 待核{pending_added}")
    if third_ws.max_row != 203 or pending.max_row != 88 or alias.max_row != 31:
        raise SystemExit("附表行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third_ws.auto_filter.ref = f"A1:H{third_ws.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-01221 至 NET-01272 跳过已有规格的 2 条后这 50 条：完全匹配 0，系列级参数 0，三方 23，仍未找到 25，待核 2，并入别名 0。F9K1103 的百兆和千兆口径冲突未写，BL-5224 没有套用千兆型号。")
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
