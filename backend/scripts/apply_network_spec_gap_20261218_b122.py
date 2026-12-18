"""追加这 50 条。已写入的规格、空号和待核行不改。"""
from __future__ import annotations

import os
import subprocess
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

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
BATCH = "网络规格补采20261218-b122"
START = 5969
H3 = "新华三/H3C"
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"
MS4300 = "http://www.h3c.com/cn/d_201705/995450_30005_0.htm"
MSR26 = "https://www.h3c.com/cn/d_202509/2646624_30005_0.htm"
MSR36 = "https://www.h3c.com/cn/d_202409/2260694_30005_0.htm"

FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 47316))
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
    "NET-06281", "NET-06286", "NET-06344", "NET-06349", "NET-06432", "NET-06433",
    "NET-06459", "NET-06511", "NET-06549", "NET-06569", "NET-06675",
    "NET-06761", "NET-06765", "NET-06769", "NET-06773", "NET-06777",
    "NET-06838", "NET-06870", "NET-06973", "NET-06977", "NET-06978",
    "NET-07109", "NET-07111", "NET-07112", "NET-07187", "NET-07189", "NET-08081", "NET-08542",
    "NET-08575", "NET-08583", "NET-08584", "NET-08588", "NET-08591", "NET-08592", "NET-08595", "NET-08596", "NET-08597", "NET-08598", "NET-08611", "NET-08614", "NET-08781", "NET-08840", "NET-08855",
    "NET-09043", "NET-09045", "NET-09047", "NET-09052", "NET-09060", "NET-09064", "NET-09066", "NET-09069", "NET-09070", "NET-09080", "NET-09127", "NET-09246", "NET-09251",
)
NE = ("NET-04754", "NET-04755", "NET-04756", "NET-04757")
KEEP_FIELDS = (47288, 47315)


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def exact(standard_id, model, url, summary, basis, fields):
    return {
        "standard_id": standard_id, "model": model, "brand": H3, "disposition": "完全匹配",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": None,
        "level": "A", "channel": "官网", "method": "官网文档/型号精确匹配",
        "note": "只抄标题正好是这一款的那一列或订货行。", "confidence": "高",
        "source_kind": "官网", "source_name": "H3C", "site": "H3C",
    }


def miss(standard_id, model, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": H3, "disposition": "仍未找到",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def review(standard_id, model, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": H3, "disposition": "待核",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def gone(standard_id, model, extra):
    basis = (
        f"新华三官网检索没有打开 {model} 的规格栏。没有互抄，大小写、连字符、方括号、&、WiNet 和空格没有去掉，也没有从型号里的数字猜口数。{extra}"
        + MISS
    )
    return miss(standard_id, model, zol(model), basis)


def port(value):
    return ("接口", "端口", value)


def power(value):
    return ("功耗", "设备功耗", value)


ROWS = [
    miss("NET-09511", "MS4100V2-EI", "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/MS/MS4100v2-EI/",
         "页面是MS4100v2-EI系列，型号列是MS4100V2-10P-EI等带后缀的型号。没有抄已有的MS4100v2-10P，大小写v和V也没有互并。"),
    miss("NET-09512", "MS4120", "http://www.h3c.com/cn/d_201706/1008245_30005_0.htm",
         "安装指导标题是MS4120系列，规格栏只有MS4120-26TP。没有把那一列的口数写到整串MS4120。"),
    exact("NET-09513", "MS4120-26TP", "http://www.h3c.com/cn/d_201706/1008245_30005_0.htm",
          "24个10/100Base-TX自适应以太网端口，2个Combo口",
          "安装指导型号列是MS4120-26TP。固定端口是24个10/100Base-TX自适应以太网端口和2个Combo口，每个Combo口的光口和电口同一时刻只能用一个。静态7W，满负荷13W。Console是管理口。43.6mm没有写成U。没有抄整串MS4120。",
          [port("24个10/100Base-TX自适应以太网端口，2个Combo口（每个Combo口包含一个100/1000Base-X SFP口和一个10/100/1000Base-T电口，同一时刻只能使用一个）"),
           power("功耗（静态）7W"), power("功耗（满负荷时）13W")]),
    gone("NET-09514", "MS4200", "没有打开整串MS4200的规格栏。没有抄已有的MS4200-10TP、MS4200-28TP或MS4200-28TP-PWR。"),
    miss("NET-09520", "MS4300", MS4300,
         "快速入门标题是MS4300系列，型号列是MS4308、MS4308-PWR、MS4300-28P、MS4300-52P。没有把那些口数写到整串MS4300。"),
    exact("NET-09521", "MS4300-28P", MS4300,
          "24个10/100/1000Base-T电口+4个100/1000Base-X SFP光口",
          "快速入门型号列是MS4300-28P。端口是24个10/100/1000Base-T电口加4个100/1000Base-X SFP光口。静态9.5W，满负荷≤19W。Console是管理口。44mm没有写成U。没有抄MS4300-52P或MS4308。",
          [port("24个10/100/1000Base-T电口+4个100/1000Base-X SFP光口"),
           power("功耗（静态）9.5W"), power("功耗（满负荷时）≤19W")]),
    exact("NET-09522", "MS4300-52P", MS4300,
          "48个10/100/1000Base-T电口+4个100/1000Base-X SFP光口",
          "快速入门型号列是MS4300-52P。端口是48个10/100/1000Base-T电口加4个100/1000Base-X SFP光口。静态20W，满负荷≤32W。Console是管理口。44mm没有写成U。没有抄MS4300-28P。",
          [port("48个10/100/1000Base-T电口+4个100/1000Base-X SFP光口"),
           power("功耗（静态）20W"), power("功耗（满负荷时）≤32W")]),
    gone("NET-09523", "MS4300V2", "没有打开整串MS4300V2的规格栏。没有抄已有的MS4300V2-10PP、MS4300V2-28或MS4300V2-52P。"),
    exact("NET-09528", "MS4308", MS4300,
          "8个10/100/1000Base-T电口+1个100/1000Base-X SFP光口",
          "快速入门型号列是MS4308。端口是8个10/100/1000Base-T电口加1个100/1000Base-X SFP光口。静态4.5W，满负荷≤9W。Console是管理口。44mm没有写成U。没有抄MS4308-PWR的功耗。",
          [port("8个10/100/1000Base-T电口+1个100/1000Base-X SFP光口"),
           power("功耗（静态）4.5W"), power("功耗（满负荷时）≤9W")]),
    exact("NET-09529", "MS4308-PWR", MS4300,
          "8个10/100/1000Base-T电口+1个100/1000Base-X SFP光口",
          "快速入门型号列是MS4308-PWR。端口是8个10/100/1000Base-T电口加1个100/1000Base-X SFP光口。静态13W，满负荷≤235W，其中PoE供电总功率190W写在满负荷这一栏。Console是管理口。44mm没有写成U。没有抄MS4308的9W。",
          [port("8个10/100/1000Base-T电口+1个100/1000Base-X SFP光口"),
           power("功耗（静态）13W"),
           power("功耗（满负荷时）≤235W（满负荷，其中包含PoE供电总功率190W）")]),
    gone("NET-09530", "MS4320", "没有打开整串MS4320的规格栏。没有抄已有的MS4320-28F、MS4320-28S或MS4320-52S。"),
    gone("NET-09541", "MS4320V2", "没有打开整串MS4320V2的规格栏。没有抄已有的MS4320V2-28F、MS4320V2-28S或MS4320V2-52S。"),
    gone("NET-09546", "MS4320V3", "没有打开整串MS4320V3的规格栏。没有抄MS4320或MS4320V2。"),
    miss("NET-09547", "MS4520", "http://www.h3c.com/cn/d_201901/1142882_30005_0.htm",
         "安装指导列出的是MS4520-30F、MS4520-28TP、MS4520-28S，不是整串MS4520。面板没有写出电口个数，没有从型号数字猜口数。"),
    miss("NET-09548", "MS4520-28S", "http://www.h3c.com/cn/d_201901/1142882_30005_0.htm",
         "安装指导有MS4520-28S的面板，只标了电口和SFP+的种类，并写前面板有4个SFP+口，没有写出电口个数。没有从型号数字猜口数，也没有抄已有的MS4520V2-28S。"),
    miss("NET-09549", "MS4520-28TP", "http://www.h3c.com/cn/d_201901/1142882_30005_0.htm",
         "安装指导有MS4520-28TP的面板，管理口、Console和USB不是业务口。前面板写了2个SFP+口，没有写出电口个数。没有抄MS4520-28S。"),
    miss("NET-09550", "MS4520-30F", "http://www.h3c.com/cn/d_201901/1142882_30005_0.htm",
         "安装指导有MS4520-30F，前面板写了4个SFP+口，扩展卡槽不是固定口。没有写出电口个数，没有抄MS4520V2-30F。"),
    gone("NET-09551", "MS4520V2", "没有打开整串MS4520V2的规格栏。没有抄已有的MS4520V2-24TP、MS4520V2-28S或MS4520V2-30F。"),
    gone("NET-09555", "MS4600", "没有打开整串MS4600的规格栏。没有抄已有的MS4620-16S。"),
    miss("NET-09560", "MSG360", "https://www.h3c.com/cn/d_201808/1097993_30005_0.htm",
         "安装指导标题是MSG360系列，型号是MSG360-4、MSG360-10等带后缀的型号。没有把那些口数写到整串MSG360，也没有抄已有的MSG360-10。"),
    gone("NET-09567", "MSR2010E", "没有打开标题正好是MSR2010E的规格栏。"),
    gone("NET-09568", "MSR20-1X", "没有打开标题正好是MSR20-1X的规格栏。没有并进MSR20-2X。"),
    gone("NET-09569", "MSR20-2X[40]", "方括号整串没有拆开。没有抄MSR20-1X。"),
    gone("NET-09570", "MSR30", "没有打开整串MSR30的规格栏。没有抄MSR30-11F或MSR30-20。"),
    gone("NET-09571", "MSR30-11F", "没有打开标题正好是MSR30-11F的规格栏。没有抄MSR3016。"),
    gone("NET-09572", "MSR3016", "没有打开标题正好是MSR3016的规格栏。没有抄MSR30-11F或MSR3040。"),
    gone("NET-09573", "MSR30-20", "没有打开标题正好是MSR30-20的规格栏。没有抄MSR30。"),
    gone("NET-09574", "MSR3040", "没有打开标题正好是MSR3040的规格栏。没有抄MSR3016。"),
    gone("NET-09575", "MSR-EAD-AK770", "没有打开标题正好是MSR-EAD-AK770的规格栏。"),
    gone("NET-09576", "MSR1000", "没有打开整串MSR1000的规格栏。没有抄MSR1004。"),
    gone("NET-09577", "MSR1004", "没有打开标题正好是MSR1004的规格栏。没有抄MSR1000。"),
    miss("NET-09578", "MSR2600", MSR26,
         "硬件描述标题是MSR 2600系列，型号列是MSR2600-10等带后缀的型号，没有整串MSR2600。没有把MSR2600-10的10个GE口写过来。"),
    exact("NET-09579", "MSR2600-10", MSR26,
          "10个千兆以太网接口（GE0、GE1、GE2～GE9）",
          "硬件描述型号列是MSR2600-10。前面板是GE0、GE1和GE2到GE9，规格表GE接口是10个，没有SFP。最大功耗22.8W。最大支持功率30W没有当成整机功耗。Console和USB不是业务口，SIC槽不是固定口。机箱高度栏写了1U，只写入规格文字，没有改机架高度栏。没有抄MSR2600-10-X1或MSR2600-10Winet。",
          [port("10个千兆以太网接口（GE0、GE1、GE2～GE9）"), power("最大功耗22.8W"), ("外观", "机箱高度", "1U")]),
    review("NET-09583", "MSR2600-6-WiNet", "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Routers/Products/Enterprise/Winet/MSR2600_WiNet/",
           "产品页规格栏是MSR2600-6-WiNet，固定GE口写成1GE电+1GE光+4GE（LAN）。同一行订货描述写成MSR2600-6-X1，口数是2GE WAN+4GE LAN。同一页两个口数，整条没有写入。1U没有写入机架高度。"),
    miss("NET-09584", "MSR2600-6-X1", MSR26,
         "规格表表头是MSR2600-6-X1/2630-XS，两款叠在同一列，不是整串MSR2600-6-X1单独一列。没有写入，也没有改已有的MSR2630-XS。"),
    miss("NET-09585", "MSR2600WiNet", "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Routers/Products/Enterprise/Winet/MSR2600_WiNet/",
         "页面标题是MSR2600-WiNet系列，中间有连字符，不是整串MSR2600WiNet。没有把MSR2600-6-WiNet的口数写过来。"),
    gone("NET-09586", "MSR2600-XS", "没有打开整串MSR2600-XS的规格栏。没有抄已有的MSR2630-XS。"),
    gone("NET-09588", "MSR2630-WiNet", "没有打开写出固定口数量、标题正好是MSR2630-WiNet的规格栏。没有抄已有的MSR2630。"),
    gone("NET-09590", "RT-2600-10", "没有打开标题正好是RT-2600-10的规格栏。没有抄MSR2600-10或已有的RT-2600-10-X1。"),
    gone("NET-09593", "RT-2600-5-GT-CNDE", "没有打开标题正好是RT-2600-5-GT-CNDE的规格栏。硬件表列的是MSR2600-5-GT-CNDE，没有互并。"),
    gone("NET-09595", "MSR2600-10Winet", "没有打开整串MSR2600-10Winet的规格栏。Winet的大小写和少了的连字符没有并进MSR2600-10-WiNet。"),
    miss("NET-09596", "MSR3600", MSR36,
         "硬件描述标题是MSR 3600 WiNet系列，型号列是MSR3600-28-WiNet等带后缀的型号，没有整串MSR3600。没有把那些口数写过来。"),
    exact("NET-09597", "MSR3600-28-WiNet", MSR36,
          "千兆以太网接口GE0、GE1、GE2、GE3～GE14、GE15～GE26，光模块接口SFP27",
          "硬件描述1.1.7前视图型号是MSR3600-28-WiNet。固定口是千兆以太网接口GE0、GE1、GE2、GE3～GE14、GE15～GE26，光模块接口SFP27。页面没有把这些口标成WAN或LAN。USB、RESET、CON/AUX不是业务口。后视图的SIC槽不是固定口。44.2mm没有写成U。交流电源额定功率54W是电源输出，没有当成整机功耗。没有抄MSR3600-28-X1。",
          [port("千兆以太网接口GE0、GE1、GE2、GE3～GE14、GE15～GE26，光模块接口SFP27")]),
    miss("NET-09601", "MSR3600WiNet", MSR36,
         "硬件描述写的是MSR 3600 WiNet，中间有空格，不是整串MSR3600WiNet。没有把MSR3600-28-WiNet的口数写过来。"),
    gone("NET-09602", "MSR3600-XS&3610-I-XSICT", "&整串没有拆开。没有抄已有的MSR3600-28-XS或MSR3610。"),
    gone("NET-09606", "MSR3610-IE-ES", "没有打开标题正好是MSR3610-IE-ES的规格栏。没有抄已有的MSR3610-IE-DP或MSR3610-IE-XS。"),
    miss("NET-09608", "MSR3610-WiNet", MSR36,
         "硬件描述写的是MSR 36-10-WiNet，中间有空格和连字符，不是整串MSR3610-WiNet。没有把那一页的口数写过来。"),
    miss("NET-09612", "MSR3620-10-WiNet", MSR36,
         "硬件描述写的是MSR 36-20-10-WiNet，由MSR 36-20-WiNet加HMIM模块组成，不是整串MSR3620-10-WiNet。模块口没有当成固定口。"),
    review("NET-09613", "MSR3620-DP-WiNet", MSR36,
           "硬件描述型号是MSR3620-DP-WiNet。规格表写4个GE WAN和4个SFP Combo，面板标注了SFP0到SFP5。同一页两个光口数，整条没有写入。44.2mm没有写成U。"),
    miss("NET-09617", "MSR3660-WiNet", MSR36,
         "硬件描述写的是MSR 36-60-WiNet，中间有空格和连字符，不是整串MSR3660-WiNet。没有抄已有MSR3660的3U。"),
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
        if row["disposition"] != "完全匹配" and row["fields"]:
            raise RuntimeError(row["standard_id"])
    if len(ROWS) != 50 or len(seen) != len(set(seen)):
        raise RuntimeError((len(ROWS), len(set(seen))))
    if counts != {"完全匹配": 7, "仍未找到": 41, "待核": 2}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 19:
        raise RuntimeError(sum(len(row["fields"]) for row in ROWS))
    if any(count >= 30 for count in urls.values()):
        raise RuntimeError(max(urls, key=urls.get))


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
        item.is_archived, item.archive_reason, item.manufacturer,
    )


def unmapped(db: Session) -> int:
    return db.execute(text(
        "SELECT count(*) FROM network_device WHERE spec_product_id IS NULL AND is_archived IS NOT TRUE"
    )).scalar()


def field_snapshot(db: Session) -> dict:
    state = {}
    for spec_id in KEEP_FIELDS:
        rows = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == spec_id).order_by(DeviceSpecField.sort_order).all()
        state[spec_id] = tuple((row.field_name, row.field_value) for row in rows)
    return state


def apply(db: Session) -> list[int]:
    check_lists()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47315:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47315).model != "MS4100-26TP-PWR":
        raise RuntimeError("47315")
    if db.get(DeviceSpecProduct, 47294).model != "Magic S005":
        raise RuntimeError("47294")
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    frozen = {}
    for spec_id in FROZEN:
        product = db.get(DeviceSpecProduct, spec_id)
        if product is None:
            raise RuntimeError(spec_id)
        frozen[spec_id] = (product.model, product.remark)
    for standard_id in HELD + NE:
        if one(db, standard_id).spec_product_id:
            raise RuntimeError(standard_id)
    if unmapped(db) != 6147:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47315, True):
        raise RuntimeError(sequence)
    before = {row.standard_id: device_snapshot(row) for row in db.query(NetworkDevice).all()}
    kept_fields = field_snapshot(db)
    if kept_fields[47288][0] != ("端口", "8个10/100Base-TX电口+2个100/1000Base-X SFP光口+2个10/100/1000Base-TX电口"):
        raise RuntimeError(kept_fields[47288])
    if kept_fields[47315] != (("端口", "24个10/100Base-TX电口+2个Combo口"),):
        raise RuntimeError(kept_fields[47315])
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer, item.rack_units))
        if item.rack_units is not None:
            raise RuntimeError((row["standard_id"], item.rack_units))
    dump_database()
    new_ids = []
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=item.manufacturer, series=item.series, model=item.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["site"], page_url=row["url"], collect_date="2026-12-18",
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"], pdf_filename=row["pdf"],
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
        item.evidence_file = row["pdf"]
        item.spec_summary = row["summary"]
        item.switching_cap_gbps = None
        item.downlink_ports = None
        item.uplink_ports = None
    db.flush()
    if new_ids != list(range(47316, 47323)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47316
    for row in ROWS:
        if row["fields"]:
            expected[row["standard_id"]] = cursor
            cursor += 1
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9] or item.rack_units != old[10]:
            raise RuntimeError(row["standard_id"])
        if item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if item.spec_product_id != expected[row["standard_id"]] or item.spec_summary != row["summary"] or item.rack_units is not None:
                raise RuntimeError(row["standard_id"])
        elif item.spec_product_id or item.spec_summary != old[3]:
            raise RuntimeError(row["standard_id"])
    written = set(expected)
    for standard_id, snapshot in before.items():
        if standard_id in written:
            continue
        if device_snapshot(one(db, standard_id)) != snapshot:
            raise RuntimeError(standard_id)
    for spec_id, snapshot in frozen.items():
        product = db.get(DeviceSpecProduct, spec_id)
        if (product.model, product.remark) != snapshot:
            raise RuntimeError(spec_id)
    if field_snapshot(db) != kept_fields:
        raise RuntimeError("kept fields")
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    if unmapped(db) != 6140:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47322, True):
        raise RuntimeError("sequence")
    db.commit()
    return new_ids


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    check_lists()
    wb = load_workbook(EXCEL)
    detail, params, pending, third_sheet, alias = wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"], wb["并入别名"]
    if detail.cell(5968, 2).value != "NET-09505" or detail.cell(5968, 4).value != "MS4100V2" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if pending.cell(323, 2).value != "NET-09251" or pending.max_row != 323 or third_sheet.max_row != 645 or alias.max_row != 40 or params.max_row != 9120:
        raise SystemExit(f"附表边界不对 {pending.max_row} {params.max_row}")
    if params.cell(9120, 2).value != "NET-09504":
        raise SystemExit("params tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (5876, 5879, 5968)}
    existing = {detail.cell(row, 2).value for row in range(2, START)}
    for offset, row in enumerate(ROWS):
        if row["standard_id"] in existing:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        values = [
            "网络", row["standard_id"], row["brand"], row["model"], row["disposition"], row["model"], None,
            row["url"], row.get("pdf"), len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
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
    for row_index, old in kept.items():
        if [detail.cell(row_index, col).value for col in range(1, 17)] != old:
            raise SystemExit(f"已有行被改 {row_index}")
    if detail.cell(5968, 2).value != "NET-09505" or detail.cell(5969, 2).value != "NET-09511" or detail.cell(6018, 2).value != "NET-09617" or detail.cell(6019, 2).value:
        raise SystemExit("追加不对")
    if pending.max_row != 325 or pending.cell(323, 2).value != "NET-09251" or pending.cell(324, 2).value != "NET-09583" or pending.cell(325, 2).value != "NET-09613":
        raise SystemExit(f"pending {pending.max_row}")
    if params.max_row != 9139 or params.cell(9120, 2).value != "NET-09504" or params.cell(9121, 2).value != "NET-09513" or params.cell(9139, 2).value != "NET-09597":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 645 or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P6018"
    params.auto_filter.ref = "A1:H9139"
    pending.auto_filter.ref = "A1:F325"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 7，系列级参数 0，三方 0，仍未找到 41，待核 2，并入别名 0。口数只抄标题正好是这一款的那一栏。同一页两个口数的没有写入。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 7, 0, 0, 41, 2, 0)


def main() -> None:
    check_lists()
    db = SessionLocal()
    try:
        new_ids = apply(db)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    update_excel()
    print("specs", new_ids[0], new_ids[-1])


if __name__ == "__main__":
    main()
