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
BATCH = "网络规格补采20261217-b93"
START = 4519
RUIJIE = "锐捷/RuiJie"
FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 47003))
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
    "NET-06281", "NET-06286", "NET-06344", "NET-06349",
)
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"
BOOK = (
    "https://image.ruijie.com.cn/Upload/Article/dafaf217-c9d7-47bd-8bbb-abb48f85b7a0/"
    "RAL-0040%20%E9%94%90%E6%8D%B7%E4%BA%A7%E5%93%81%E5%B8%B8%E8%A7%81%E9%97%AE%E9%A2%98%E4%B8%80%E6%9C%AC%E9%80%9A"
    "%EF%BC%88V5.1%EF%BC%89/RAL-0040%20%E9%94%90%E6%8D%B7%E4%BA%A7%E5%93%81%E5%B8%B8%E8%A7%81%E9%97%AE%E9%A2%98"
    "%E4%B8%80%E6%9C%AC%E9%80%9A%EF%BC%88V5.1%EF%BC%89/cpmv.31c5/1/0/2/"
)
P_EOM = "https://www.ruijie.com.cn/fw/xw/83010/"
P_2928 = "https://www.ruijie.com.cn/cp/jh-yqw-jrjh/s2928gev3/"
P_2952 = "https://www.ruijie.com.cn/cp/jh-yqw-jrjh/s2952gev3/"
P_2930 = "https://www.ruijie.com.cn/cp/jh-yqw-jrjh/s293012gt12mg4xsuph/"
P_3760 = BOOK + "S3760.html"
P_3250 = BOOK + "S3250E.html"
P_5750 = BOOK + "S5750.html"
P_5300 = "https://www.ruijie.com.cn/cp/jh-yqw-jrjh/s530048gt4xse/"
P_5510 = "https://www.ruijie.com.cn/fw/xw/86344/"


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


def miss(standard_id, model, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": RUIJIE, "disposition": "仍未找到",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def gone(standard_id, model, basis):
    return miss(standard_id, model, zol(model), basis)


def ports(text):
    return [("接口", "端口", text)]


def three(port, power, cap):
    return [("接口", "端口", port), ("电源", "设备功耗", power), ("性能", "交换容量", cap)]


def poe_three(port, poe, cap):
    return [("接口", "端口", port), ("电源", "PoE功率", poe), ("性能", "交换容量", cap)]


NEAR_5750 = (
    "打开的手册列标题是 RG-S5750-24GT/12SFP 这一类，带斜杠，或者把两款叠在同一个标题格里，不是这一款。"
    "没有抄那些口数，也没有抄 RG-S5750-24GT4XS-L 的336Gbps。E、P、S、L和连字符没有去掉。" + MISS
)


ROWS = [
    gone("NET-06374", "RG-S2927XG", "没有标题正好是 RG-S2927XG 的端口列。没有抄 RG-S2928G-E，也没有从27猜口数。" + MISS),
    gone("NET-06375", "RG-S2928G12P", "没有标题正好是 RG-S2928G12P 的端口列。没有连字符，没有并进 RG-S2928G-24P，12P没有去掉。" + MISS),
    gone("NET-06376", "RG-S2928G-24P", "没有标题正好是 RG-S2928G-24P 的端口列。24P没有去掉，没有抄 RG-S2928G-E，也没有从24猜口数。" + MISS),
    exact("NET-06377", "RG-S2928G-E", P_EOM,
          "24个10/100/1000M自适应电口，4个SFP光口",
          "停售公告这一行的型号是 RG-S2928G-E，没有 V3。描述是24口10/100/1000M自适应电口，4个SFP光口。"
          "替代列 RG-S2928G-E V3 的功耗和风扇没有抄过来。E没有去掉，空格和V3没有并进来。没有从28猜口数。机架高度仍空。",
          ports("24个10/100/1000M自适应电口，4个SFP光口")),
    exact("NET-06378", "RG-S2928G-E V3", P_2928,
          "24个10/100/1000M自适应电口，4个1G SFP光口；设备功耗小于等于24W；交换容量672Gbps/6.72Tbps",
          "锐捷产品页规格表列标题是 RG-S2928G-E V3，这一列占一格。固化业务接口是24个10/100/1000M自适应电口，4个1G SFP光口。"
          "订货行标题也是这一款，口数相同。整机功耗这一格是小于等于24W。交换容量这一格是672Gbps/6.72Tbps，写在这一列下面，不是整组一格。"
          "尺寸格同时盖住两款，44毫米没有写成1U。空格和V3留着，没有抄给不带 V3 的 RG-S2928G-E，也没有抄 RG-S2628G-E。机架高度仍空。",
          three("24个10/100/1000M自适应电口，4个1G SFP光口", "小于等于24W", "672Gbps/6.72Tbps")),
    gone("NET-06379", "RG-S2928G-S", "没有标题正好是 RG-S2928G-S 的端口列。S没有去掉，没有抄 RG-S2928G-E 或 V3。" + MISS),
    miss("NET-06380", "RG-S2930", P_2930,
         "产品页规格表型号是 RG-S2930-12GT12MG4XS-UP-H，没有单独的 RG-S2930 列。那一款的口数没有写成系列口数，所以没有写系列级参数。" + MISS),
    exact("NET-06381", "RG-S2930-12GT12MG4XS-UP-H", P_2930,
          "12个10/100/1000M自适应电口，12个100M/1000M/2.5G自适应电口，4个10G/1G SFP+光口；PoE功率385W；交换容量336Gbps/3.36T",
          "锐捷产品页规格表型号是 RG-S2930-12GT12MG4XS-UP-H，只有这一款。固定端口是12个10/100/1000M自适应电口，12个100M/1000M/2.5G自适应电口，4个10G/1G SFP+光口。"
          "订货行写成12个100/1000M/2.5G，口数仍是12个，按规格表写入。PoE性能这一栏写整机最大输出功率385W，1-8号端口单口最大60W是单口高功率，没有当成整机功耗。"
          "交换容量336Gbps/3.36T写在这一款自己的格子里，不是从 RG-S5750-24GT4XS-L 抄来的。UP和H没有去掉。输入电压没有当成整机功耗。没有抄给 RG-S2930。机架高度仍空。",
          poe_three("12个10/100/1000M自适应电口，12个100M/1000M/2.5G自适应电口，4个10G/1G SFP+光口", "385W", "336Gbps/3.36T")),
    gone("NET-06382", "RG-S2951XG", "没有标题正好是 RG-S2951XG 的端口列。没有抄 RG-S2952G-E，也没有从51猜口数。" + MISS),
    exact("NET-06383", "RG-S2952G-E", P_EOM,
          "48个10/100/1000M自适应电口，4个SFP光口",
          "停售公告这一行的型号是 RG-S2952G-E，没有 V3。描述是48口10/100/1000M自适应端口，4个SFP光口。"
          "替代列 RG-S2952G-E V3 的功耗和风扇没有抄过来。E没有去掉，空格和V3没有并进来。没有从48猜口数。机架高度仍空。",
          ports("48个10/100/1000M自适应电口，4个SFP光口")),
    exact("NET-06384", "RG-S2952G-E V3", P_2952,
          "48个10/100/1000M自适应电口，4个1G SFP光口；设备功耗小于等于40W；交换容量672Gbps/6.72Tbps",
          "锐捷产品页规格表列标题是 RG-S2952G-E V3。固化业务接口是48个10/100/1000M自适应电口，4个1G SFP光口。"
          "订货行标题也是这一款，口数相同。整机功耗这一格是小于等于40W。交换容量这一格是672Gbps/6.72Tbps。"
          "尺寸格同时盖住两款，44毫米没有写成1U。空格和V3留着，没有抄给不带 V3 的 RG-S2952G-E。机架高度仍空。",
          three("48个10/100/1000M自适应电口，4个1G SFP光口", "小于等于40W", "672Gbps/6.72Tbps")),
    miss("NET-06385", "RG-S3250-24", P_3250,
         "打开的手册列标题是 RG-S3250E-24 和 RG-S3250E-48，不是 RG-S3250-24。没有抄那两列的口数，也没有从24猜口数。" + MISS),
    miss("NET-06386", "RG-S3250-48", P_3250,
         "打开的手册列标题是 RG-S3250E-48，不是 RG-S3250-48。没有抄那一列的口数，也没有从48猜口数。" + MISS),
    miss("NET-06387", "RG-S3250E24", P_3250,
         "打开的手册列标题是 RG-S3250E-24，中间有连字符，不是没有连字符的 RG-S3250E24。E没有去掉，没有并进去，也没有抄口数。" + MISS),
    gone("NET-06388", "RG-S3250P24", "没有标题正好是 RG-S3250P24 的端口列。没有连字符，P没有去掉，没有并进 RG-S3250-24。" + MISS),
    gone("NET-06389", "RG-S3512G", "没有标题正好是 RG-S3512G 的端口列。没有抄 RG-S3512G+，加号没有去掉，也没有从12猜口数。" + MISS),
    gone("NET-06390", "RG-S3512G+", "没有标题正好是 RG-S3512G+ 的端口列。加号没有去掉，没有抄 RG-S3512G。" + MISS),
    gone("NET-06391", "RG-S3526", "没有标题正好是 RG-S3526 的端口列。没有并进没有连字符的 RG-S352624，也没有从26猜口数。" + MISS),
    gone("NET-06392", "RG-S352624", "没有标题正好是 RG-S352624 的端口列。没有连字符，没有并进 RG-S3526。" + MISS),
    gone("NET-06393", "RG-S3750-24", "没有标题正好是 RG-S3750-24 的端口列。没有抄 RG-S3750-48，也没有从24猜口数。" + MISS),
    gone("NET-06394", "RG-S3750-48", "没有标题正好是 RG-S3750-48 的端口列。没有抄 RG-S3750-24，也没有从48猜口数。" + MISS),
    miss("NET-06395", "RG-S3760-12SFP-GT", P_3760,
         "手册列标题是 RG-S3760-12SFP/GT，中间是斜杠，不是连字符的 RG-S3760-12SFP-GT。没有抄那一列的12个复用口，也没有从12猜口数。" + MISS),
    miss("NET-06396", "RG-S376024", P_3760,
         "手册列标题是 RG-S3760-24，有连字符，不是没有连字符的 RG-S376024。没有并进去，也没有抄那一列的口数。" + MISS),
    exact("NET-06397", "RG-S3760-48", P_3760,
          "48个10/100M自适应电口，4个SFP接口，4个复用的10/100/1000M电口；设备功耗44W",
          "锐捷常见问题一本通规格表列标题是 RG-S3760-48。固定端口是48端口10/100M自适应端口，4个SFP接口，4个复用的10/100/1000M电口。复用没有另算成固定口。"
          "功耗这一行是44W。订货行标题也是这一款，口数相同。440×325×44毫米没有写成1U。没有抄 RG-S3760-24，也没有抄带斜杠的 RG-S3760-12SFP/GT。页面写10/100，没有加成10/100/1000。输入电压没有当成整机功耗。机架高度仍空。",
          [("接口", "端口", "48个10/100M自适应电口，4个SFP接口，4个复用的10/100/1000M电口"), ("电源", "设备功耗", "44W")]),
    gone("NET-06398", "RG-S3760E", "没有标题正好是 RG-S3760E 的端口列。E没有去掉，没有并进 RG-S3760-48，也没有从口数里猜。" + MISS),
    gone("NET-06399", "RG-S3760E24", "没有标题正好是 RG-S3760E24 的端口列。没有连字符，E没有去掉，没有并进 RG-S3760-24。" + MISS),
    gone("NET-06400", "RG-S3760E24DC", "没有标题正好是 RG-S3760E24DC 的端口列。DC没有去掉，没有并进 RG-S3760E24。" + MISS),
    gone("NET-06401", "RG-S3760E24P", "没有标题正好是 RG-S3760E24P 的端口列。P没有去掉，没有并进 RG-S3760E24。" + MISS),
    gone("NET-06402", "RG-S3760E-48", "没有标题正好是 RG-S3760E-48 的端口列。连字符和E没有去掉，没有并进 RG-S3760-48 或没有连字符的 RG-S3760E48DC。" + MISS),
    gone("NET-06403", "RG-S3760E48DC", "没有标题正好是 RG-S3760E48DC 的端口列。没有连字符，DC没有去掉，没有并进 RG-S3760E-48。" + MISS),
    gone("NET-06404", "RG-S4009", "没有标题正好是 RG-S4009 的端口列。没有并进没有 RG- 前缀的 S4009，也没有从9猜口数。" + MISS),
    gone("NET-06405", "S4009", "没有标题正好是 S4009 的端口列。没有 RG- 前缀，没有并进 RG-S4009。" + MISS),
    exact("NET-06406", "RG-S5300-48GT2SFP2XS-E", P_5300,
          "48个10/100/1000M自适应电口，2个千兆SFP光口，2个1G/10G SFP+光口；设备功耗小于等于55W；交换容量672Gbps/6.72Tbps",
          "锐捷产品页规格表列标题是 RG-S5300-48GT2SFP2XS-E，单独一列。固化业务接口是48个10/100/1000M自适应电口，2个千兆SFP光口，2个1G/10G SFP+光口，默认速率为1G。"
          "订货行是2个1G/10G SFP+光口和2个1G SFP光口，口数相同。10G速率要另购授权，没有另算成口。整机功耗这一格是小于等于55W。交换容量这一格是672Gbps/6.72Tbps。"
          "旁边把两款24口叠在同一个标题格里，没有抄。尺寸442×220×43.6毫米盖住整行，没有写成1U。E没有去掉。没有抄 RG-S5310-24GT4XS 或 RG-S5310-48GT4XS 的1U和1.36Tbps。机架高度仍空。",
          three("48个10/100/1000M自适应电口，2个千兆SFP光口，2个1G/10G SFP+光口", "小于等于55W", "672Gbps/6.72Tbps")),
    gone("NET-06407", "RG-S5310", "没有标题正好是 RG-S5310 的端口列。没有抄 RG-S5310-24GT4XS 和 RG-S5310-48GT4XS 的1U和1.36Tbps/13.6Tbps。" + MISS),
    miss("NET-06410", "RG-S5510-24GT8SFP-E", P_5510,
         "退市公告写的是 RG-S5510-24GT/8SFP-E，中间有斜杠，不是 RG-S5510-24GT8SFP-E。没有抄那一行的口数，E没有去掉。" + MISS),
    gone("NET-06411", "RG-S551048GT4SFPE", "没有标题正好是 RG-S551048GT4SFPE 的端口列。没有连字符，没有并进 RG-S5510-24GT8SFP-E。" + MISS),
    gone("NET-06412", "GNBS570016SFP12GT", "没有标题正好是 GNBS570016SFP12GT 的端口列。没有 RG- 前缀，没有连字符，没有并进 RG-S5750。" + MISS),
    miss("NET-06413", "RG-S575024GT12SFP", P_5750, NEAR_5750),
    miss("NET-06415", "RG-S5750-24GT8SFP-E", P_5750, NEAR_5750),
    miss("NET-06416", "RG-S5750-24GT8SFP-P", P_5750, NEAR_5750),
    miss("NET-06417", "RG-S575024GT8SFPS", P_5750, NEAR_5750),
    miss("NET-06418", "RG-S575024SFP12GT", P_5750, NEAR_5750),
    miss("NET-06419", "RG-S5750-24SFP8GT-E", P_5750, NEAR_5750),
    miss("NET-06420", "RG-S5750-24SFP8GT-S", P_5750, NEAR_5750),
    miss("NET-06421", "RG-S575028GTL", P_5750, NEAR_5750),
    miss("NET-06422", "RG-S575028GTS", P_5750, NEAR_5750),
    miss("NET-06423", "RG-S575048GT4SFP", P_5750, NEAR_5750),
    miss("NET-06424", "RG-S5750-48GT4SFP-E", P_5750, NEAR_5750),
    miss("NET-06425", "RG-S5750-48GT4SFP-P", P_5750, NEAR_5750),
    miss("NET-06426", "RG-S575048GT4SFPS", P_5750, NEAR_5750),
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
        raise RuntimeError(len(ROWS))
    if counts != {"完全匹配": 7, "仍未找到": 43}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 16:
        raise RuntimeError(sum(len(row["fields"]) for row in ROWS))
    if any(count >= 30 for count in urls.values()):
        raise RuntimeError(max(urls.values()))
    written = {row["standard_id"] for row in ROWS if row["fields"]}
    if written != {"NET-06377", "NET-06378", "NET-06381", "NET-06383", "NET-06384", "NET-06397", "NET-06406"}:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47002:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47002).model != "RG-S1920-8GT2SFP-P":
        raise RuntimeError("47002")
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
            raise RuntimeError(row["standard_id"])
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
    if len(new_ids) != 7 or new_ids[0] <= 47002 or new_ids != list(range(new_ids[0], new_ids[0] + 7)):
        raise RuntimeError(new_ids)
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9]:
            raise RuntimeError(row["standard_id"])
        if item.rack_units != old[10] or item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if not item.spec_product_id or item.spec_product_id <= 47002:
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
        4508: "NET-06349",
    }
    for row_index, standard_id in held_rows.items():
        if detail.cell(row_index, 2).value != standard_id or detail.cell(row_index, 5).value != "待核":
            raise SystemExit(standard_id)
    if detail.cell(4483, 2).value != "NET-06324" or detail.cell(4483, 5).value != "完全匹配":
        raise SystemExit("06324")
    if detail.cell(4518, 2).value != "NET-06373" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if pending.cell(271, 2).value != "NET-06349" or pending.max_row != 271 or third_sheet.max_row != 561 or alias.max_row != 40 or params.max_row != 8569:
        raise SystemExit(f"附表边界不对 {pending.max_row} {params.max_row}")
    if params.cell(8569, 2).value != "NET-06324":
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
    for row_index, old in held_values.items():
        if [detail.cell(row_index, col).value for col in range(1, 17)] != old:
            raise SystemExit(f"待核行被改 {row_index}")
    if detail.cell(4518, 2).value != "NET-06373" or detail.cell(START, 2).value != "NET-06374" or detail.cell(4568, 2).value != "NET-06426" or detail.cell(4569, 2).value:
        raise SystemExit("追加不对")
    if pending.max_row != 271 or pending.cell(271, 2).value != "NET-06349":
        raise SystemExit(f"pending {pending.max_row}")
    if params.max_row != 8585 or params.cell(8569, 2).value != "NET-06324" or params.cell(8570, 2).value != "NET-06377" or params.cell(8585, 2).value != "NET-06406":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 561 or alias.max_row != 40:
        raise SystemExit("third alias")
    detail.auto_filter.ref = "A1:P4568"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    pending.auto_filter.ref = "A1:F271"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 7，系列级参数 0，三方 0，仍未找到 43，待核 0，并入别名 0。口数只抄列标题或订货行正好是这一款的那一列。斜杠、连字符和 V3 没有并进去。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 7, 0, 0, 43, 0, 0)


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
