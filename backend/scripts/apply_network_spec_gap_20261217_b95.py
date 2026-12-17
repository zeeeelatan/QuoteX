"""追加这 50 条。已写入的规格、空号和待核行不改。"""
from __future__ import annotations

import os
import subprocess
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
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
BATCH = "网络规格补采20261217-b95"
START = 4619
RUIJIE = "锐捷/RuiJie"
FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 47021))
)
GAPS = list(range(46555, 46572)) + [46578, 46822, 46839, 46893, 46968, 46969]
HELD = (
    "NET-04268", "NET-04610", "NET-04614", "NET-04649", "NET-04654", "NET-04655",
    "NET-04829", "NET-04844", "NET-04946", "NET-04963", "NET-05192", "NET-05197",
    "NET-05293", "NET-05317", "NET-05343", "NET-05344", "NET-05354", "NET-05466",
    "NET-05474", "NET-05547", "NET-05659", "NET-05734", "NET-05792", "NET-05824",
    "NET-05859", "NET-05958", "NET-05974", "NET-06002", "NET-06061", "NET-06097",
    "NET-06100", "NET-06101", "NET-06148", "NET-06149", "NET-06230", "NET-06231",
    "NET-06251", "NET-06255", "NET-06274", "NET-06278", "NET-06279", "NET-06280",
    "NET-06281",     "NET-06286", "NET-06344", "NET-06349", "NET-06432", "NET-06433", "NET-06459",
)
RAISE = "瑞斯康达/raisecom"
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"
BOOK = (
    "https://image.ruijie.com.cn/Upload/Article/dafaf217-c9d7-47bd-8bbb-abb48f85b7a0/"
    "RAL-0040%20%E9%94%90%E6%8D%B7%E4%BA%A7%E5%93%81%E5%B8%B8%E8%A7%81%E9%97%AE%E9%A2%98%E4%B8%80%E6%9C%AC%E9%80%9A"
    "%EF%BC%88V5.1%EF%BC%89/RAL-0040%20%E9%94%90%E6%8D%B7%E4%BA%A7%E5%93%81%E5%B8%B8%E8%A7%81%E9%97%AE%E9%A2%98"
    "%E4%B8%80%E6%9C%AC%E9%80%9A%EF%BC%88V5.1%EF%BC%89/cpmv.31c5/"
)
P_5750 = BOOK + "1/0/2/S5750.html"
P_5750EP = BOOK + "1/0/2/S5750-E_P.html"
P_5750L = BOOK + "1/0/2/S5750-L.html"
P_5760 = BOOK + "1/0/2/S5760.html"
P_7800 = BOOK + "2/0/S7800E.html"
P_8600E = BOOK + "2/0/S8600E.html"
P_6000 = "https://www.ruijie.com.cn/cp/jh-shjzhx-sjzxjr/48gt4sfp/"
P_6120 = "https://mall.ruijie.com.cn/product/431386595555540992.html"
P_6220 = "https://www.ruijie.com.cn/cp/jh-shjzhx-sjzxjr/s622032qxsh/"
P_8606 = "https://www.ruijie.com.cn/cp/jh-yqw-hxjh/8606/"
P_8612 = "https://www.ruijie.com.cn/cp/jh-yqw-hxjh/s8612e/"
P_SF = "https://www.ruijie.com.cn/cp/jh-yqw-jgjh/sf291024gt4xsup/"
P_5302 = BOOK.replace("cpmv.31c5/", "") + quote("cpmv.4124/1/0/WS5302产品介绍.html", safe="/")
P_5708 = BOOK.replace("cpmv.31c5/", "") + quote("cpmv.4124/1/0/WS5708产品介绍.html", safe="/")
P_EOL5302 = "https://www.ruijie.com.cn/fw/xw/83008/"
P_AC = "https://www.ruijie.com.cn/fw/wt/84317/"
P_STAR = "https://www.ruijie.com.cn/fw/xw/84177/"
P_EW = "https://www.ruijie.com.cn/fw/wd/86855/"
P_EWG = "https://www.ruijie.com.cn/fw/xw/91838/"
P_XING = (
    "https://www-file.ruijie.com.cn/Fu/Article/6c0a3b7c-66b2-41ca-910e-8b7de498bc7d/v7/20241202160851/PDF/00-pdf/"
    "%E9%94%90%E6%8D%B7%E6%98%9F%E8%80%80%E7%B3%BB%E5%88%97%20%E6%97%A0%E7%BA%BF%E8%B7%AF%E7%94%B1%E5%99%A8%20"
    "%E4%B8%80%E6%9C%AC%E9%80%9A%20(V1.9).pdf?response-content-type=application%2Foctet-stream"
)
P_RC = "https://www.raisecom.com.cn/?page_id=22616&post_type=products"
def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def exact(standard_id, model, url, summary, basis, fields):
    return {
        "standard_id": standard_id, "model": model, "brand": RUIJIE, "disposition": "完全匹配",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": None,
        "level": "A", "channel": "官网", "method": "官网文档/型号精确匹配",
        "note": "只抄这一款自己的那一列。", "confidence": "高",
        "source_kind": "官网", "source_name": "锐捷", "site": "锐捷",
    }


def miss(standard_id, model, url, basis, brand=RUIJIE):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "仍未找到",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def review(standard_id, model, url, basis, brand=RUIJIE):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "待核",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def gone(standard_id, model, basis, brand=RUIJIE):
    return miss(standard_id, model, zol(model), basis, brand)


ROWS = [
    gone("NET-06507", "RG-S9610", "没有标题正好是 RG-S9610 的端口列。没有从10猜槽位，也没有抄 RG-S9620。业务插槽、交换网板和电源模块不是固定口。" + MISS),
    gone("NET-06508", "RG-S9620", "没有标题正好是 RG-S9620 的端口列。没有从20猜槽位，也没有抄 RG-S9610。" + MISS),
    exact("NET-06509", "RG-SF2910-24GT4XS-UP", P_SF,
          "24个10/100/1000M自适应电口，4个1/10G SFP+光口；PoE功率370W",
          "锐捷产品页规格表列标题是 RG-SF2910-24GT4XS-UP，单独一列。固定端口是24个10/100/1000M自适应电口，4个1/10G SFP+光口。订货行标题也是这一款，口数相同。"
          "这一列写了整机最大PoE输出功率370W，只记在PoE功率。交换容量432Gbps/4.32Tbps横跨整组型号，没有写入。"
          "产品尺寸这一列是440mm x 350mm x 44mm，44毫米没有写成1U。没有抄同页其他 RG-SF2910 型号。SF和UP没有去掉。机架高度仍空。",
          [("接口", "端口", "24个10/100/1000M自适应电口，4个1/10G SFP+光口"), ("功耗", "PoE功率", "370W")]),
    gone("NET-06510", "RG-WS2000-A", "没有标题正好是 RG-WS2000-A 的端口列。没有抄 RG-WS5302 或 RG-WS6008，A没有去掉。可管理AP数量不是网口。" + MISS),
    review("NET-06511", "RG-WS5302", P_5302,
           "锐捷手册这一款写2个千兆光电复用端口。停止销售公告 https://www.ruijie.com.cn/fw/xw/83008/ 写2个10/100/1000M自适应电口和2个复用的千兆SFP接口。两份官网文档的口数对不上。整条待核，没有留下基础32个AP和最大128个AP，也没有留下小于100W。440mm×300mm×40mm没有写成1U。没有抄 RG-WS5708。"),
    exact("NET-06512", "RG-WS5708", P_5708,
          "8个千兆光电复用端口，2个复用的SFP+万兆端口；设备功耗小于100W；基础可管理128个AP，最大1024个AP",
          "锐捷手册产品型号是 RG-WS5708。业务端口是8个千兆光电复用端口和2个复用的SFP+万兆端口，复用没有另算成固定口。整机功耗小于100W。"
          "基础可管理AP数目128个，最大可管理AP数目1024个，这两栏不是网口。Console口和10/100M MGMT口是管理口，没有写成业务口。"
          "尺寸440mm×420mm×88.1mm，没有写成U。没有抄 RG-WS6008、RG-WS6108 的1U，也没有抄 RG-WS5302。机架高度仍空。",
          [("接口", "端口", "8个千兆光电复用端口，2个复用的SFP+万兆端口"),
           ("功耗", "设备功耗", "小于100W"),
           ("无线", "基础可管理AP", "128个"),
           ("无线", "最大可管理AP", "1024个")]),
    miss("NET-06514", "RG-WS6024", P_AC, "无线盒式参数表把多款控制器放在一起，没有 RG-WS6024 单独的端口列。没有把表里的可管理AP数写成网口，也没有从24猜口数。" + MISS),
    miss("NET-06516", "RG-WS6512", P_AC, "无线盒式参数表没有 RG-WS6512 单独的端口列。没有抄 RG-WS6812 或 RG-WS6816。" + MISS),
    gone("NET-06521", "RG-WS7216-S", "没有标题正好是 RG-WS7216-S 的端口列。没有抄 RG-WS7216-U，也没有抄 RG-WS7204-A 的1U和最大管理800台AP。S没有去掉。" + MISS),
    gone("NET-06522", "RG-WS7216-U", "没有标题正好是 RG-WS7216-U 的端口列。没有抄 RG-WS7216-S，也没有抄 RG-WS7208-A 的1U。U没有去掉。" + MISS),
    miss("NET-06523", "RG-WS7880", P_AC, "无线盒式参数表没有 RG-WS7880 单独的端口列。没有把表里的可管理AP数写成网口。" + MISS),
    miss("NET-06524", "RG-M18", P_XING, "星耀手册这一节写的是星耀M18，规格表型号格是 M18，不是 RG-M18。没有抄那一节的1个WAN和2个LAN，也没有抄小于18W。" + MISS),
    gone("NET-06525", "RG-MA2820", "没有标题正好是 RG-MA2820 的端口列。没有抄 RG-MA2822。" + MISS),
    gone("NET-06526", "RG-MA2822", "没有标题正好是 RG-MA2822 的端口列。没有抄 RG-MA2820。" + MISS),
    miss("NET-06527", "RG-EW1200", P_EW, "说明书页面没有打开这一款的规格正文。没有抄 RG-EW1200G，无线速率和适配器电压没有写成网口或整机功耗。" + MISS),
    miss("NET-06528", "RG-EW1200G", P_EWG, "停止服务公告没有 RG-EW1200G 的端口列。没有并进 RG-EW1200，G没有去掉。替代型号 RG-EW1200G PRO 的规格没有抄过来。" + MISS),
    gone("NET-06529", "STAR-S1805M", "没有标题正好是 STAR-S1805M 的端口列。没有从5猜口数，M没有去掉。" + MISS),
    gone("NET-06530", "STAR-S1826R", "没有标题正好是 STAR-S1826R 的端口列。没有抄 RG-S1826R 或 RG-S1826G。" + MISS),
    gone("NET-06531", "STAR-S1926F+", "没有标题正好是 STAR-S1926F+ 的端口列。加号和F没有去掉，没有抄 STAR-S1926G+。" + MISS),
    gone("NET-06532", "STAR-S1926G+", "没有标题正好是 STAR-S1926G+ 的端口列。加号和G没有去掉。" + MISS),
    gone("NET-06533", "STAR-S2024E", "没有标题正好是 STAR-S2024E 的端口列。没有从24猜口数，E没有去掉，也没有并进没有连字符的 STARS2024M增强型主机。" + MISS),
    gone("NET-06534", "STARS2024M增强型主机", "没有标题正好是 STARS2024M增强型主机 的端口列。没有连字符，增强型主机留着，没有并进 STAR-S2024E。" + MISS),
    miss("NET-06535", "STAR-S2126G", P_STAR, "停止销售公告把 STAR-S2126G 写成二层百兆接入交换机，没有写出这一款自己的口数。替代型号 RG-S2628G-I 的24个电口没有抄过来。没有抄 RG-S2126。G没有去掉。" + MISS),
    gone("NET-06536", "STAR-S2126S", "没有标题正好是 STAR-S2126S 的端口列。公告里的型号是 S2126S 带后缀的定制或直流款，不是 STAR-S2126S。S没有去掉，没有抄 STAR-S2126G。" + MISS),
    gone("NET-06537", "STARS2128G", "没有连字符。公告里的型号是 S2128G，不是 STARS2128G。没有并进去。" + MISS),
    gone("NET-06538", "STARS2150G", "没有连字符。公告里的型号是 STAR-S2150G，不是 STARS2150G。没有并进去，也没有抄替代型号的48个电口。" + MISS),
    gone("NET-06539", "STARS2800L3", "没有标题正好是 STARS2800L3 的端口列。没有连字符，L3留着。" + MISS),
    gone("NET-06540", "STARS3526", "没有标题正好是 STARS3526 的端口列。没有连字符。" + MISS),
    gone("NET-06541", "STAR-S3550-12G", "没有标题正好是 STAR-S3550-12G 的端口列。没有从12猜口数，也没有抄 STAR-S3550-24 或 STAR-S3550-48。" + MISS),
    gone("NET-06542", "STAR-S3550-24", "没有标题正好是 STAR-S3550-24 的端口列。没有从24猜口数。" + MISS),
    gone("NET-06543", "STAR-S3550-48", "没有标题正好是 STAR-S3550-48 的端口列。没有从48猜口数。" + MISS),
    gone("NET-06544", "STAR-S4900", "没有标题正好是 STAR-S4900 的端口列。没有把某一款的口数写成系列口数，所以没有写系列级参数。没有抄 STAR-S4909。" + MISS),
    gone("NET-06545", "STAR-S4909", "没有标题正好是 STAR-S4909 的端口列。没有抄 STAR-S4900。" + MISS),
    gone("NET-06546", "STAR-S5610", "没有标题正好是 STAR-S5610 的端口列。没有从10猜槽位。" + MISS),
    gone("NET-06547", "STAR-S6808", "没有标题正好是 STAR-S6808 的端口列。没有从8猜槽位。" + MISS),
    gone("NET-06548", "STAR-S9616", "没有标题正好是 STAR-S9616 的端口列。没有抄 RG-S9610 或 RG-S9620。" + MISS),
    review("NET-06549", "星耀M32", P_XING,
           "星耀手册这一节开头写的是星耀M32。同一节前面写最高3200Mbps，后面写双频并发3201Mbps，两个数字对不上。整条待核，没有留下1个10/100/1000 WAN口和3个LAN口，也没有留下小于30W。规格表型号格是 M32。无线速率没有写成网口，12V 2.5A没有当成整机功耗。没有抄星耀X32或星耀X32PRO。"),
    miss("NET-06550", "星耀X32", P_XING, "手册规格表型号格是 RG-X32，不是星耀X32。没有抄那一列的1个WAN和3个LAN，也没有抄小于24W。M和X没有互换。" + MISS),
    miss("NET-06551", "星耀X32PRO", P_XING, "手册这一节写的是 X32 PRO，规格表型号格也是 X32 PRO，不是星耀X32PRO。没有抄那一列的1个WAN和4个LAN，PRO没有去掉。" + MISS),
    gone("NET-06552", "ISCOM2110EA-MA-PWR", "瑞斯康达官网没有标题正好是 ISCOM2110EA-MA-PWR 的端口列。EA、MA和PWR没有去掉，没有从8或10猜口数。" + MISS, RAISE),
    gone("NET-06553", "ISCOM2508G-2GF", "瑞斯康达官网没有标题正好是 ISCOM2508G-2GF 的端口列。没有抄 ISCOM2508G-2GF-PWR，PWR没有并进来，也没有从8猜口数。" + MISS, RAISE),
    gone("NET-06554", "ISCOM2508G-2GF-PWR", "瑞斯康达官网没有标题正好是 ISCOM2508G-2GF-PWR 的端口列。PWR没有去掉，没有抄不带PWR的型号。" + MISS, RAISE),
    gone("NET-06555", "ISCOM2524G-4C", "瑞斯康达官网没有标题正好是 ISCOM2524G-4C 的端口列。没有抄 ISCOM2524G-4GF，4C和4GF没有互换，也没有抄 ISCOM3024G-4C 的1U。" + MISS, RAISE),
    gone("NET-06556", "ISCOM2524G-4C-PWR", "瑞斯康达官网没有标题正好是 ISCOM2524G-4C-PWR 的端口列。PWR没有去掉。" + MISS, RAISE),
    gone("NET-06557", "ISCOM2524G-4GF", "瑞斯康达官网没有标题正好是 ISCOM2524G-4GF 的端口列。没有抄 ISCOM2524G-4C。" + MISS, RAISE),
    gone("NET-06558", "ISCOM2524G-4GF-PWR", "瑞斯康达官网没有标题正好是 ISCOM2524G-4GF-PWR 的端口列。PWR没有去掉。" + MISS, RAISE),
    gone("NET-06559", "ISCOM2548G-4C", "瑞斯康达官网没有标题正好是 ISCOM2548G-4C 的端口列。没有从48猜口数，也没有抄 ISCOM2524G-4C。" + MISS, RAISE),
    miss("NET-06561", "ISCOM3048", P_RC, "瑞斯康达这一页写的是 ISCOM3048G-4C-PWR，不是 ISCOM3048。没有抄那一列的48个电口，43.6毫米没有写成1U。" + MISS, RAISE),
    miss("NET-06562", "ISCOM3052", "https://www.raisecom.com/?page_id=44741&post_type=products", "瑞斯康达这一页写的是 ISCOM3052G，不是 ISCOM3052。没有抄那一款的口数和1U。" + MISS, RAISE),
    gone("NET-06563", "ISCOM3948", "瑞斯康达官网没有标题正好是 ISCOM3948 的端口列。页面上的相近型号是 ISCOM3948XF-4Q，没有并进来。" + MISS, RAISE),
]

def check_lists() -> None:
    counts: dict[str, int] = {}
    seen, urls = [], {}
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        seen.append(row["standard_id"])
        urls[row["url"]] = urls.get(row["url"], 0) + 1
        blob = row["basis"] + (row.get("summary") or "") + " ".join(value for _, _, value in row["fields"])
        if "电源功率没有写" in blob:
            raise RuntimeError(row["standard_id"])
    if len(ROWS) != 50 or len(seen) != len(set(seen)):
        raise RuntimeError((len(ROWS), len(seen), len(set(seen))))
    if counts != {"完全匹配": 2, "仍未找到": 46, "待核": 2}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 6:
        raise RuntimeError(sum(len(row["fields"]) for row in ROWS))
    if any(count >= 30 for count in urls.values()):
        raise RuntimeError(max(urls, key=urls.get))
    written = {row["standard_id"] for row in ROWS if row["fields"]}
    if written != {"NET-06509", "NET-06512"}:
        raise RuntimeError(written)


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
        item.rack_units, item.switching_cap_gbps, item.downlink_ports, item.uplink_ports,
        item.is_archived, item.archive_reason,
    )


def apply(db: Session) -> None:
    check_lists()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47020:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47020).model != "RG-S8612E":
        raise RuntimeError("47020")
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    frozen = {}
    for spec_id in FROZEN:
        product = db.get(DeviceSpecProduct, spec_id)
        if product is None:
            raise RuntimeError(spec_id)
        frozen[spec_id] = (product.model, product.remark)
    for standard_id in HELD:
        if one(db, standard_id).spec_product_id:
            raise RuntimeError(standard_id)
    before = {row.standard_id: device_snapshot(row) for row in db.query(NetworkDevice).all()}
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived or item.rack_units is not None:
            raise RuntimeError((row["standard_id"], item.model, row["model"]))
    dump_database()
    new_ids = []
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=item.manufacturer, series=item.series, model=item.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["site"], page_url=row["url"], collect_date="2026-12-17",
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"], pdf_filename=None,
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
        item.evidence_file = None
        item.spec_summary = row["summary"]
        item.switching_cap_gbps = None
        item.downlink_ports = None
        item.uplink_ports = None
    db.flush()
    written = {row["standard_id"] for row in ROWS if row["fields"]}
    if len(new_ids) != 2 or new_ids[0] <= 47020 or new_ids != list(range(new_ids[0], new_ids[0] + 2)):
        raise RuntimeError(new_ids)
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9]:
            raise RuntimeError(row["standard_id"])
        if item.rack_units != old[10] or item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if not item.spec_product_id or item.spec_product_id <= 47020:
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


def update_excel() -> None:
    check_lists()
    wb = load_workbook(EXCEL)
    detail, params, pending, third_sheet, alias = wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"], wb["并入别名"]
    held_rows = {
        3075: "NET-04268", 4081: "NET-05734", 4169: "NET-05824", 4183: "NET-05859",
        4249: "NET-05958", 4254: "NET-05974", 4280: "NET-06002", 4334: "NET-06061",
        4359: "NET-06097", 4361: "NET-06100", 4362: "NET-06101", 4380: "NET-06148",
        4381: "NET-06149", 4410: "NET-06230", 4411: "NET-06231", 4423: "NET-06251",
        4427: "NET-06255", 4443: "NET-06274", 4446: "NET-06278", 4447: "NET-06279",
        4448: "NET-06280", 4449: "NET-06281", 4452: "NET-06286", 4503: "NET-06344",
        4508: "NET-06349", 4573: "NET-06432", 4574: "NET-06433", 4587: "NET-06459",
    }
    for row_index, standard_id in held_rows.items():
        if detail.cell(row_index, 2).value != standard_id or detail.cell(row_index, 5).value != "待核":
            raise SystemExit(standard_id)
    if detail.cell(4618, 2).value != "NET-06505" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if pending.cell(274, 2).value != "NET-06459" or pending.max_row != 274 or third_sheet.max_row != 561 or alias.max_row != 40 or params.max_row != 8603:
        raise SystemExit(f"附表边界不对 {pending.max_row} {params.max_row}")
    if params.cell(8603, 2).value != "NET-06505":
        raise SystemExit("params tail")
    held_values = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in held_rows}
    existing = {detail.cell(row, 2).value for row in range(2, START)}
    for offset, row in enumerate(ROWS):
        if row["standard_id"] in existing:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        values = [
            "网络", row["standard_id"], row["brand"], row["model"], row["disposition"], row["model"], None,
            row["url"], None, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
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
    for row_index, old in held_values.items():
        if [detail.cell(row_index, col).value for col in range(1, 17)] != old:
            raise SystemExit(f"待核行被改 {row_index}")
    if detail.cell(4618, 2).value != "NET-06505" or detail.cell(START, 2).value != "NET-06507" or detail.cell(4668, 2).value != "NET-06563" or detail.cell(4669, 2).value:
        raise SystemExit("追加不对")
    if pending.max_row != 276 or pending.cell(274, 2).value != "NET-06459" or pending.cell(275, 2).value != "NET-06511" or pending.cell(276, 2).value != "NET-06549":
        raise SystemExit(f"pending {pending.max_row} {pending.cell(pending.max_row, 2).value}")
    if params.max_row != 8609 or params.cell(8603, 2).value != "NET-06505" or params.cell(8604, 2).value != "NET-06509" or params.cell(8609, 2).value != "NET-06512":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 561 or alias.max_row != 40:
        raise SystemExit("third alias")
    detail.auto_filter.ref = "A1:P4668"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    pending.auto_filter.ref = "A1:F276"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 2，系列级参数 0，三方 0，仍未找到 46，待核 2，并入别名 0。口数只抄列标题或订货行正好是这一款的那一列。两份文档或同一节数字对不上的整条待核。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 2, 0, 0, 46, 2, 0)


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
