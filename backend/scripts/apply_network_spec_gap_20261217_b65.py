"""追加捷希和金浪这 50 条。46578 保持空，4202vl-72 和骇客 H3 不改。"""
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
BATCH = "网络规格补采20261217-b65"
START = 3119
JCG = "捷希/JCG"
KN = "金浪/KingNet"
ZOL = "中关村在线"
Q9 = "https://detail.zol.com.cn/1282/1281685/param.shtml"
Q9PRO = "https://detail.zol.com.cn/1282/1281669/param.shtml"
Y2 = "https://detail.zol.com.cn/1282/1281716/param.shtml"
FROZEN = list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46589))
GAPS = list(range(46555, 46572)) + [46578]
TARGET_IDS = [f"NET-{n:05d}" for n in list(range(4338, 4342)) + list(range(4343, 4389))]


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def page(product_id: str) -> str:
    return f"https://detail.zol.com.cn/{int(product_id) // 1000}/{product_id}/param.shtml"


def third(standard_id, model, brand, url, summary, basis, fields):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "三方",
        "url": url, "summary": summary, "basis": basis, "fields": fields,
        "level": "C", "channel": "三方", "method": "三方参数页/型号精确匹配",
        "note": "参数页标题就是这一款。", "confidence": "低", "source_kind": "三方",
        "source_name": ZOL, "site": ZOL,
    }


def miss(standard_id, model, brand, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "仍未找到",
        "url": url, "basis": basis, "fields": [],
    }


def kn_miss(standard_id, model, basis):
    return miss(standard_id, model, KN, zol(f"金浪 {model}"), basis)


def kn_ports(standard_id, model, product_id, summary, basis, fields):
    return third(standard_id, model, KN, page(product_id), summary, basis, fields)


ROWS = [
    miss("NET-04338", "Q8", JCG, zol("捷希 Q8"),
         "捷希官网和中关村都没有打开到标题正好是 Q8 的参数页。没有抄 Q9、Q9PRO、Y2，也没有抄 JHR-AC836M。"),
    third("NET-04339", "Q9", JCG, Q9,
          "1个百兆WAN口，3个百兆LAN口",
          "中关村参数页标题是 JCG Q9。1个百兆WAN口，3个百兆LAN口。DC 12伏0.5安是适配器。没有抄 Q9PRO，也没有抄 JHR-AC836M。",
          [("接口", "端口", "1个10/100 WAN口，3个10/100 LAN口")]),
    third("NET-04340", "Q9PRO", JCG, Q9PRO,
          "1个千兆WAN口，4个千兆LAN口",
          "中关村参数页标题是 JCG Q9PRO。1个千兆WAN口，4个千兆LAN口。尺寸是毫米，没有写成U。没有抄 Q9。",
          [("接口", "端口", "1个10/100/1000 WAN口，4个10/100/1000 LAN口")]),
    third("NET-04341", "Y2", JCG, Y2,
          "1个千兆WAN口，4个千兆LAN口，1个USB口",
          "中关村参数页标题是 JCG Y2。1个千兆WAN口，4个千兆LAN口，1个USB口。DC 12伏1安是适配器。没有抄 Q9 和 Q9PRO。",
          [("接口", "端口", "1个10/100/1000 WAN口，4个10/100/1000 LAN口，1个USB口")]),
    kn_ports("NET-04343", "KN-S1005DL", "202295",
             "5个百兆自适应口；交换容量1Gbps；最大功耗3瓦",
             "中关村参数页标题是金浪KN-S1005DL。端口描述是5个百兆自适应口，背板带宽1Gbps，电源功率最大3瓦。DC 9伏0.5安是适配器。没有抄同系列其他后缀。",
             [("接口", "端口", "5个10/100Mbps自适应端口"), ("性能", "交换容量", "1Gbps"), ("电源", "功耗", "最大3瓦")]),
    kn_miss("NET-04344", "KN-S1005G", "鑫金浪官网产品中心没有 KN-S1005G。中关村没有标题正好是这一款的参数页。没有从5猜口数，也没有抄 GL、GM。"),
    kn_ports("NET-04345", "KN-S1005GL", "202300",
             "交换容量10Gbps；最大功耗5瓦",
             "中关村参数页标题是金浪KN-S1005GL。背板带宽10Gbps。电源电压一栏另写功耗最大5瓦，DC 12伏0.5安是外置电源。端口描述是暂无数据，没有从5猜口数，没有抄 G 和 GM。",
             [("性能", "交换容量", "10Gbps"), ("电源", "功耗", "最大5瓦")]),
    kn_ports("NET-04346", "KN-S1005GM", "196106",
             "交换容量10Gbps；最大功耗3瓦",
             "中关村参数页标题是金浪KN-S1005GM。背板带宽10Gbps。电源电压一栏另写功耗最大3瓦。端口描述是暂无数据，没有从5猜口数，没有抄 GL。",
             [("性能", "交换容量", "10Gbps"), ("电源", "功耗", "最大3瓦")]),
    kn_miss("NET-04347", "KN-S1005PM", "鑫金浪官网产品中心没有 KN-S1005PM。中关村没有标题正好是这一款的参数页。没有从5猜口数，也没有把别的型号的 PoE 抄过来。"),
    kn_miss("NET-04348", "KN-S1005T", "鑫金浪官网产品中心没有 KN-S1005T。中关村没有标题正好是这一款的参数页。没有从5猜口数，也没有抄 TG。"),
    miss("NET-04349", "KN-S1005TG", KN, page("68198"),
         "打开了标题是金浪KN-S1005TG的参数页，端口、背板和功耗都是暂无数据。没有从5猜口数。"),
    kn_miss("NET-04350", "KN-S1008G", "鑫金浪官网产品中心没有 KN-S1008G。中关村没有标题正好是这一款的参数页。没有从8猜口数，也没有抄 GM、GV。"),
    kn_miss("NET-04351", "KN-S1008GM", "鑫金浪官网产品中心没有 KN-S1008GM。中关村目录里的 KN-S1008GM+ 不是这一款。没有抄 1008G。"),
    kn_miss("NET-04352", "KN-S1008GV", "鑫金浪官网产品中心没有 KN-S1008GV。中关村没有标题正好是这一款的参数页。没有从8猜口数。"),
    kn_miss("NET-04353", "KN-S1008M", "鑫金浪官网产品中心没有 KN-S1008M。中关村目录里的 KN-S1008M+ 不是这一款。没有抄 1008G。"),
    kn_miss("NET-04354", "KN-S1008P", "鑫金浪官网产品中心没有 KN-S1008P。中关村没有标题正好是这一款的参数页。没有把 PoE 抄给不带 P 的型号，也没有从8猜口数。"),
    kn_miss("NET-04355", "KN-S1008PG", "鑫金浪官网产品中心没有 KN-S1008PG。中关村没有标题正好是这一款的参数页。没有抄 1008P。"),
    kn_miss("NET-04356", "KN-S1008PV", "鑫金浪官网产品中心没有 KN-S1008PV。中关村没有标题正好是这一款的参数页。没有抄 1008V。"),
    kn_miss("NET-04357", "KN-S1008TG", "鑫金浪官网产品中心没有 KN-S1008TG。中关村没有标题正好是这一款的参数页。没有抄 1005TG。"),
    kn_ports("NET-04358", "KN-S1008V", "196109",
             "8个百兆自适应口；交换容量1.6Gbps；最大功耗30瓦",
             "中关村参数页标题是金浪KN-S1008V。端口描述是8个百兆自适应口，背板带宽1.6Gbps，电源功率最大30瓦。没有抄 1016V 和 1024V。",
             [("接口", "端口", "8个10/100Mbps自适应端口"), ("性能", "交换容量", "1.6Gbps"), ("电源", "功耗", "最大30瓦")]),
    kn_miss("NET-04359", "KN-S1016G", "鑫金浪官网产品中心没有 KN-S1016G。中关村没有标题正好是这一款的参数页。没有从16猜口数，也没有抄 KN-S10-3016。"),
    kn_miss("NET-04360", "KN-S1016GM", "鑫金浪官网产品中心没有 KN-S1016GM。中关村没有标题正好是这一款的参数页。没有抄 KN-S10-3016GM。"),
    kn_miss("NET-04361", "KN-S1016GV", "鑫金浪官网产品中心没有 KN-S1016GV。中关村没有标题正好是这一款的参数页。没有抄 KN-S10-3016GV。"),
    kn_miss("NET-04362", "KN-S1016M", "鑫金浪官网产品中心没有 KN-S1016M。中关村没有标题正好是这一款的参数页。没有从16猜口数。"),
    kn_miss("NET-04363", "KN-S1016P", "鑫金浪官网产品中心没有 KN-S1016P。中关村没有标题正好是这一款的参数页。没有把 PoE 抄给不带 P 的型号。"),
    kn_miss("NET-04364", "KN-S1016PV", "鑫金浪官网产品中心没有 KN-S1016PV。中关村目录里的 KN-S1016PV+ 不是这一款。没有抄 1016V。"),
    kn_miss("NET-04365", "KN-S1016T", "鑫金浪官网产品中心没有 KN-S1016T。中关村没有标题正好是这一款的参数页。没有从16猜口数。"),
    kn_ports("NET-04366", "KN-S1016V", "196113",
             "16个百兆自适应口；交换容量3.2Gbps；最大功耗30瓦",
             "中关村参数页标题是金浪KN-S1016V。端口描述是16个百兆自适应口，背板带宽3.2Gbps，电源功率最大30瓦。没有抄 1008V 和 1024V。",
             [("接口", "端口", "16个10/100Mbps自适应端口"), ("性能", "交换容量", "3.2Gbps"), ("电源", "功耗", "最大30瓦")]),
    kn_miss("NET-04367", "KN-S10-2226", "鑫金浪官网产品中心没有 KN-S10-2226。中关村没有标题正好是这一款的参数页。没有从26猜口数。"),
    kn_miss("NET-04368", "KN-S1024G", "鑫金浪官网产品中心没有 KN-S1024G。中关村没有标题正好是这一款的参数页。没有抄 KN-S1024GB+，也没有从24猜口数。"),
    kn_ports("NET-04369", "KN-S1024GB+", "202324",
             "24个千兆口；交换容量48Gbps；最大功耗40瓦",
             "中关村参数页标题是金浪KN-S1024GB+。端口描述是24个千兆口，背板带宽48Gbps，电源功率最大40瓦。没有抄 KN-S1024G，也没有抄 GT 的25瓦。",
             [("接口", "端口", "24个10/100/1000Mbps端口"), ("性能", "交换容量", "48Gbps"), ("电源", "功耗", "最大40瓦")]),
    kn_ports("NET-04370", "KN-S1024GF", "202401",
             "24个千兆自适应口；交换容量48Gbps；最大功耗40瓦",
             "中关村参数页标题是金浪KN-S1024GF。端口描述是24个千兆自适应口，背板带宽48Gbps，电源功率最大40瓦。没有抄 GMF 的复用口。",
             [("接口", "端口", "24个10/100/1000Mbps自适应端口"), ("性能", "交换容量", "48Gbps"), ("电源", "功耗", "最大40瓦")]),
    kn_miss("NET-04371", "KN-S1024GM", "鑫金浪官网产品中心没有 KN-S1024GM。中关村没有标题正好是这一款的参数页。没有抄 KN-S1024GMF。"),
    kn_ports("NET-04372", "KN-S1024GMF", "202398",
             "24个千兆自适应RJ-45口，2个千兆口为复用；交换容量48Gbps；最大功耗40瓦",
             "中关村参数页标题是金浪KN-S1024GMF。端口描述是24个千兆自适应RJ-45口，另2个千兆口写的是复用，没有另算成固定口。背板带宽48Gbps，电源功率最大40瓦。没有抄 GM。",
             [("接口", "端口", "24个10/100/1000Mbps自适应RJ-45端口，2个千兆端口复用"),
              ("性能", "交换容量", "48Gbps"), ("电源", "功耗", "最大40瓦")]),
    kn_ports("NET-04373", "KN-S1024GT", "202400",
             "24个千兆自适应RJ45口；交换容量48Gbps；最大功耗25瓦",
             "中关村参数页标题是金浪KN-S1024GT。端口描述是24个千兆自适应RJ45口，背板带宽48Gbps，电源功率最大25瓦。没有抄 GB+ 和 GF 的40瓦。",
             [("接口", "端口", "24个10/100/1000Mbps自适应RJ45端口"), ("性能", "交换容量", "48Gbps"), ("电源", "功耗", "最大25瓦")]),
    kn_miss("NET-04374", "KN-S1024GV", "鑫金浪官网产品中心没有 KN-S1024GV。中关村没有标题正好是这一款的参数页。没有抄 1024V。"),
    kn_miss("NET-04375", "KN-S1024M", "鑫金浪官网产品中心没有 KN-S1024M。中关村目录里的 KN-S1024M+ 不是这一款。没有从24猜口数。"),
    kn_miss("NET-04376", "KN-S1024P", "鑫金浪官网产品中心没有 KN-S1024P。中关村没有标题正好是这一款的参数页。没有把 PoE 抄给不带 P 的型号。"),
    kn_miss("NET-04377", "KN-S1024PG", "鑫金浪官网产品中心没有 KN-S1024PG。中关村没有标题正好是这一款的参数页。没有抄 1024P。"),
    kn_miss("NET-04378", "KN-S1024PV", "鑫金浪官网产品中心没有 KN-S1024PV。中关村目录里的 KN-S1024PV PRO 不是这一款。没有抄 1024V。"),
    kn_ports("NET-04379", "KN-S1024V", "196116",
             "24个百兆自适应口；交换容量4.8Gbps；最大功耗30瓦",
             "中关村参数页标题是金浪KN-S1024V。端口描述是24个百兆自适应口，背板带宽4.8Gbps，电源功率最大30瓦。没有抄 GB+ 的千兆口。",
             [("接口", "端口", "24个10/100Mbps自适应端口"), ("性能", "交换容量", "4.8Gbps"), ("电源", "功耗", "最大30瓦")]),
    kn_ports("NET-04380", "KN-S1026MG", "196104",
             "交换容量8.8Gbps；最大功耗16瓦",
             "中关村参数页标题是金浪KN-S1026MG。背板带宽8.8Gbps。电源电压一栏另写功耗最大16瓦。端口描述是暂无数据，没有从26猜口数。",
             [("性能", "交换容量", "8.8Gbps"), ("电源", "功耗", "最大16瓦")]),
    kn_ports("NET-04381", "KN-S10-3016GM", "196130",
             "交换容量32Gbps；最大功耗30瓦",
             "中关村参数页标题是金浪KN-S10-3016GM。背板带宽32Gbps。电源电压一栏另写功耗最大30瓦。端口描述是暂无数据，没有抄 KN-S1016，也没有从16猜口数。",
             [("性能", "交换容量", "32Gbps"), ("电源", "功耗", "最大30瓦")]),
    kn_ports("NET-04382", "KN-S10-3016GV", "196120",
             "交换容量48Gbps；最大功耗30瓦",
             "中关村参数页标题是金浪KN-S10-3016GV。背板带宽48Gbps。电源电压一栏另写功耗最大30瓦。端口描述是暂无数据，没有抄 3016GM，也没有抄 KN-S1016。",
             [("性能", "交换容量", "48Gbps"), ("电源", "功耗", "最大30瓦")]),
    kn_ports("NET-04383", "KN-S10-3024G", "196117",
             "交换容量48Gbps；最大功耗40瓦",
             "中关村参数页标题是金浪KN-S10-3024G。背板带宽48Gbps。电源电压一栏另写功耗最大40瓦。端口描述是暂无数据，没有抄 KN-S1024，也没有从24猜口数。",
             [("性能", "交换容量", "48Gbps"), ("电源", "功耗", "最大40瓦")]),
    kn_ports("NET-04384", "KN-S10-3024GM", "196128",
             "交换容量48Gbps；最大功耗40瓦",
             "中关村参数页标题是金浪KN-S10-3024GM。背板带宽48Gbps。电源电压一栏另写功耗最大40瓦。端口描述是暂无数据，没有抄 3024G，也没有抄 KN-S1024GM。",
             [("性能", "交换容量", "48Gbps"), ("电源", "功耗", "最大40瓦")]),
    kn_ports("NET-04385", "KN-S10-3024GV", "196124",
             "交换容量72Gbps；最大功耗40瓦",
             "中关村参数页标题是金浪KN-S10-3024GV。背板带宽72Gbps。电源电压一栏另写功耗最大40瓦。端口描述是暂无数据，没有抄 3024GM。",
             [("性能", "交换容量", "72Gbps"), ("电源", "功耗", "最大40瓦")]),
    kn_miss("NET-04386", "KN-S10-3312S", "鑫金浪官网产品中心没有 KN-S10-3312S。中关村没有标题正好是这一款的参数页。没有从12猜口数。"),
    kn_ports("NET-04387", "KN-S10-5024GMF", "202408",
             "12个千兆自适应RJ-45口；交换容量48Gbps；最大功耗40瓦",
             "中关村参数页标题是金浪KN-S10-5024GMF。端口描述写的是12个千兆自适应RJ-45口，没有按型号里的24改口数。背板带宽48Gbps，电源功率最大40瓦。没有抄 KN-S1024GMF。",
             [("接口", "端口", "12个10/100/1000Mbps自适应RJ-45端口"), ("性能", "交换容量", "48Gbps"), ("电源", "功耗", "最大40瓦")]),
    kn_miss("NET-04388", "KN-S1077R", "鑫金浪官网产品中心没有 KN-S1077R。中关村没有标题正好是这一款的参数页。没有从型号猜口数。"),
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
        raise RuntimeError(seen)
    if counts != {"三方": 20, "仍未找到": 30}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 46:
        raise RuntimeError("fields")
    if any(count >= 30 for count in urls.values()):
        raise RuntimeError(urls)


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


def apply(db: Session) -> None:
    check_lists()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46588:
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
    held = one(db, "NET-04268")
    if held.model != "ProCurve Switch 4202vl-72(J8772B)" or held.spec_product_id or held.spec_summary:
        raise RuntimeError("NET-04268")
    skipped = one(db, "NET-04342")
    if skipped.model != "骇客H3" or skipped.spec_product_id != 42020:
        raise RuntimeError("NET-04342")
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
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=item.manufacturer, series=item.series, model=item.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["site"], page_url=row["url"], collect_date="2026-12-17",
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"],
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
    written = [row["standard_id"] for row in ROWS if row["fields"]]
    if len(new_ids) != 20 or new_ids[0] <= 46588 or new_ids != list(range(new_ids[0], new_ids[0] + 20)):
        raise RuntimeError(new_ids)
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != row["model"] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9]:
            raise RuntimeError(row["standard_id"])
        if item.rack_units != old[10] or item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if not item.spec_product_id or item.spec_product_id <= 46588:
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
    detail, params, pending, third = wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"]
    if detail.cell(3118, 2).value != "NET-04334" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if detail.cell(3075, 2).value != "NET-04268" or detail.cell(3075, 5).value != "待核":
        raise SystemExit("待核行")
    if pending.max_row != 226 or third.max_row != 453 or wb["并入别名"].max_row != 37 or params.max_row != 7751:
        raise SystemExit("附表边界不对")
    existing = {detail.cell(row, 2).value for row in range(2, START)}
    third_ids = {third.cell(row, 2).value for row in range(2, third.max_row + 1)}
    held = [detail.cell(3075, col).value for col in range(1, 17)]
    for row in ROWS:
        if row["standard_id"] in existing or row["standard_id"] in third_ids:
            raise SystemExit(row["standard_id"])
    for offset, row in enumerate(ROWS):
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
            third_row = third.max_row + 1
            for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], ZOL, row["url"], "低", row["basis"]], 1):
                _put(third, third_row, col, value)
    if [detail.cell(3075, col).value for col in range(1, 17)] != held:
        raise SystemExit("待核行被改")
    if detail.cell(3118, 2).value != "NET-04334" or detail.cell(START, 2).value != "NET-04338" or detail.cell(3168, 2).value != "NET-04388":
        raise SystemExit("追加不对")
    if detail.cell(3169, 2).value:
        raise SystemExit("多了一行")
    if pending.max_row != 226 or third.max_row != 473 or wb["并入别名"].max_row != 37 or params.max_row != 7797:
        raise SystemExit(f"params {params.max_row} third {third.max_row}")
    detail.auto_filter.ref = "A1:P3168"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 0，系列级参数 0，三方 20，仍未找到 30，待核 0，并入别名 0。口数只取各参数页自己写的，KN-S10-5024GMF 按页面写成 12 口。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 0, 0, 20, 30, 0, 0)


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
