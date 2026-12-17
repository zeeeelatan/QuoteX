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
BATCH = "网络规格补采20261217-b96"
START = 4669
RUIJIE = "锐捷/RuiJie"
FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 47023))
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
    "NET-06281",     "NET-06286", "NET-06344", "NET-06349", "NET-06432", "NET-06433", "NET-06459", "NET-06511", "NET-06549",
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
    gone("NET-06564", "RC001", "瑞斯康达官网没有标题正好是 RC001 的端口列。没有抄 RCOO1，字母 O 和数字 0 没有互换，也没有从数字猜口数。" + MISS, RAISE),
    gone("NET-06565", "RC111", "瑞斯康达官网没有标题正好是 RC111 的端口列。没有抄 RC112。" + MISS, RAISE),
    gone("NET-06566", "RC112", "瑞斯康达官网没有标题正好是 RC112 的端口列。没有抄 RC111。" + MISS, RAISE),
    gone("NET-06567", "RCOO1", "瑞斯康达官网没有标题正好是 RCOO1 的端口列。中间是两个字母 O，不是数字 0，没有并进 RC001。" + MISS, RAISE),
    gone("NET-06568", "S2811", "瑞斯康达官网没有标题正好是 S2811 的端口列。没有并进 RC 系列。" + MISS, RAISE),
    review("NET-06569", "A22", "https://www.wavlink.com/zh_cn/product/A23_A22.html",
           "Wavlink 产品页型号格写成 A23、A22，两款叠在一起。整条待核，没有留下1个1000Mbps WAN口和1个1000Mbps LAN口。没有抄 A33。无线速率和 DC 5V 没有写成网口或整机功耗。", "睿因/Wavlink"),
    miss("NET-06575", "WL-WN521N2", "https://www.wavlink.com/zh_cn/product/WN521N2A.html",
         "官网产品页型号是 WL-WN521N2A，不是 WL-WN521N2。没有抄那一页的1个10/100 WAN和2个10/100 LAN，也没有抄 WN523N2 或 WL-WN570HA1。" + MISS, "睿因/Wavlink"),
    miss("NET-06579", "Ubigate iBG2016", "https://www.samsung.com/global/business/networks/insights/case-studies/samsung-enters-enterprise-networking-market/",
         "三星新闻稿点了 Ubigate iBG2016，没有这一款自己的端口列。模块槽不是固定口。没有抄 Ubigate iBG3026。库里的产品定位句子没有当成规格，也没有清掉。" + MISS, "三星/Samsung"),
    miss("NET-06580", "Ubigate iBG3026", "https://www.samsung.com/global/business/networks/insights/case-studies/samsung-enters-enterprise-networking-market/",
         "三星新闻稿点了 Ubigate iBG3026，没有这一款自己的端口列。模块槽不是固定口。没有抄 Ubigate iBG2016。库里的产品定位句子没有当成规格，也没有清掉。" + MISS, "三星/Samsung"),
    review("NET-06583", "SG-6000-AX500", "https://kb.hillstonenet.com/en/wp-content/uploads/2020/08/Hillstone-Networks-ADC-Hardware-Reference-Guide.pdf",
           "山石硬件指南前面单独写了 SG-6000-AX500 的前面板是4个千兆电口。系统参数表把这一款和 SG-6000-AX1000、SG-6000-AX2000 等叠在一起，功耗、尺寸和闪存的数字对不齐。整条待核，没有留下4个电口。扩展槽不是固定口。没有抄 SG-6000-AX1000S 的2U和30Gbps，也没有抄 SG-6000-AX2000S 的2U和50Gbps。44毫米没有写成1U。", "山石/Hillstone"),
    gone("NET-06586", "AD-1000", "白皮书没有单独的 AD-1000 列。表上的型号各自写了吞吐，没有把某一款的口数或吞吐写成系列参数，所以没有写系列级参数。扩展槽不是固定口。" + MISS, "深信服/SANGFOR"),
    gone("NET-06587", "AD-1000-A800", "没有标题正好是 AD-1000-A800 的吞吐列。没有从800猜吞吐。扩展槽不是固定口。" + MISS, "深信服/SANGFOR"),
    gone("NET-06588", "AD-1000-B1200", "没有标题正好是 AD-1000-B1200 的吞吐列。没有从1200猜吞吐。扩展槽不是固定口。" + MISS, "深信服/SANGFOR"),
    gone("NET-06589", "AD-1000-B1300", "没有标题正好是 AD-1000-B1300 的吞吐列。没有抄 AD-1000-B1200。扩展槽不是固定口。" + MISS, "深信服/SANGFOR"),
    gone("NET-06590", "AD-1000-B1800", "没有标题正好是 AD-1000-B1800 的吞吐列。没有从1800猜吞吐。扩展槽不是固定口。" + MISS, "深信服/SANGFOR"),
    gone("NET-06591", "AD-1000-B2200", "没有标题正好是 AD-1000-B2200 的吞吐列。没有抄 AD-1000-B2400 的2U、20Gbps、8个千兆电口和12个万兆光口。扩展槽不是固定口。" + MISS, "深信服/SANGFOR"),
    gone("NET-06592", "AD-1000-B2300", "没有标题正好是 AD-1000-B2300 的吞吐列。没有抄 AD-1000-B2400。扩展槽不是固定口。" + MISS, "深信服/SANGFOR"),
    gone("NET-06594", "AD-1000-B2500", "没有标题正好是 AD-1000-B2500 的吞吐列。扩展槽不是固定口。" + MISS, "深信服/SANGFOR"),
    gone("NET-06595", "AD-1000-B2650", "没有标题正好是 AD-1000-B2650 的吞吐列。扩展槽不是固定口。" + MISS, "深信服/SANGFOR"),
    gone("NET-06596", "AD-1000-B3100", "没有标题正好是 AD-1000-B3100 的吞吐列。扩展槽不是固定口。" + MISS, "深信服/SANGFOR"),
    gone("NET-06597", "AD-1000-B3130", "没有标题正好是 AD-1000-B3130 的吞吐列。扩展槽不是固定口。" + MISS, "深信服/SANGFOR"),
    gone("NET-06598", "AD-1000-B3160", "没有标题正好是 AD-1000-B3160 的吞吐列。扩展槽不是固定口。" + MISS, "深信服/SANGFOR"),
    gone("NET-06599", "AD-1000-B600", "没有标题正好是 AD-1000-B600 的吞吐列。没有从600猜吞吐。扩展槽不是固定口。" + MISS, "深信服/SANGFOR"),
    gone("NET-06600", "AD-1000-C620", "没有标题正好是 AD-1000-C620 的吞吐列。没有抄 AD-1000-D620 的10Gbps。扩展槽不是固定口。" + MISS, "深信服/SANGFOR"),
    gone("NET-06601", "AD-1000-CM642", "没有标题正好是 AD-1000-CM642 的吞吐列。没有并进 AD-1000-H642 或其他 642。扩展槽不是固定口。" + MISS, "深信服/SANGFOR"),
    gone("NET-06603", "AD-1000-E640", "没有标题正好是 AD-1000-E640 的吞吐列。扩展槽不是固定口。" + MISS, "深信服/SANGFOR"),
    gone("NET-06605", "AD-1000-F680-DX", "没有标题正好是 AD-1000-F680-DX 的吞吐列。没有并进 AD-1000-F680，也没有抄它的20Gbps。DX没有去掉。扩展槽不是固定口。" + MISS, "深信服/SANGFOR"),
    gone("NET-06606", "AD-1000-G642", "没有标题正好是 AD-1000-G642 的吞吐列。没有并进 AD-1000-CM642。扩展槽不是固定口。" + MISS, "深信服/SANGFOR"),
    gone("NET-06608", "AD-1000-I482", "没有标题正好是 AD-1000-I482 的吞吐列。没有抄 AD-1000-K482 的65Gbps，也没有并进 AD-1000-I482-H。扩展槽不是固定口。" + MISS, "深信服/SANGFOR"),
    gone("NET-06609", "AD-1000-I482-H", "没有标题正好是 AD-1000-I482-H 的吞吐列。H没有去掉，没有并进 AD-1000-I482。扩展槽不是固定口。" + MISS, "深信服/SANGFOR"),
    gone("NET-06610", "AD-1000-J442", "没有标题正好是 AD-1000-J442 的吞吐列。扩展槽不是固定口。" + MISS, "深信服/SANGFOR"),
    gone("NET-06613", "AD-1000-M482", "没有标题正好是 AD-1000-M482 的吞吐列。没有抄 AD-1000-L482 的73Gbps。扩展槽不是固定口。" + MISS, "深信服/SANGFOR"),
    gone("NET-06614", "AD-1000-N8082", "没有标题正好是 AD-1000-N8082 的吞吐列。扩展槽不是固定口。" + MISS, "深信服/SANGFOR"),
    gone("NET-06615", "AD-10000", "没有标题正好是 AD-10000 的吞吐列。AD-10000 不是 AD-1000，没有从10000猜吞吐。扩展槽不是固定口。" + MISS, "深信服/SANGFOR"),
    gone("NET-06616", "AD-12000", "没有标题正好是 AD-12000 的吞吐列。没有抄 AD-10000。扩展槽不是固定口。" + MISS, "深信服/SANGFOR"),
    gone("NET-06617", "AD-13000", "没有标题正好是 AD-13000 的吞吐列。扩展槽不是固定口。" + MISS, "深信服/SANGFOR"),
    gone("NET-06618", "AD-1600", "没有标题正好是 AD-1600 的吞吐列。没有从1600猜吞吐，也没有抄 AD-1000 各后缀。扩展槽不是固定口。" + MISS, "深信服/SANGFOR"),
    gone("NET-06619", "AD-1800", "没有标题正好是 AD-1800 的吞吐列。扩展槽不是固定口。" + MISS, "深信服/SANGFOR"),
    gone("NET-06620", "AD-1900", "没有标题正好是 AD-1900 的吞吐列。扩展槽不是固定口。" + MISS, "深信服/SANGFOR"),
    gone("NET-06621", "AD-2000", "没有标题正好是 AD-2000 的吞吐列。扩展槽不是固定口。" + MISS, "深信服/SANGFOR"),
    gone("NET-06622", "AD-2200", "没有标题正好是 AD-2200 的吞吐列。扩展槽不是固定口。" + MISS, "深信服/SANGFOR"),
    gone("NET-06623", "AD-2600", "没有标题正好是 AD-2600 的吞吐列。扩展槽不是固定口。" + MISS, "深信服/SANGFOR"),
    gone("NET-06624", "AD-4000", "没有标题正好是 AD-4000 的吞吐列。扩展槽不是固定口。" + MISS, "深信服/SANGFOR"),
    gone("NET-06625", "AD4700", "没有标题正好是 AD4700 的吞吐列。没有连字符，没有并进带连字符的型号。扩展槽不是固定口。" + MISS, "深信服/SANGFOR"),
    gone("NET-06626", "AD-5000", "没有标题正好是 AD-5000 的吞吐列。扩展槽不是固定口。" + MISS, "深信服/SANGFOR"),
    gone("NET-06627", "AD-6000", "没有标题正好是 AD-6000 的吞吐列。扩展槽不是固定口。" + MISS, "深信服/SANGFOR"),
    gone("NET-06628", "AD-6050", "没有标题正好是 AD-6050 的吞吐列。没有并进 AD-6000。扩展槽不是固定口。" + MISS, "深信服/SANGFOR"),
    gone("NET-06629", "AD-7000", "没有标题正好是 AD-7000 的吞吐列。扩展槽不是固定口。" + MISS, "深信服/SANGFOR"),
    gone("NET-06630", "AD-7080", "没有标题正好是 AD-7080 的吞吐列。没有并进 AD-7000。扩展槽不是固定口。" + MISS, "深信服/SANGFOR"),
    gone("NET-06631", "AD-8050", "没有标题正好是 AD-8050 的吞吐列。扩展槽不是固定口。" + MISS, "深信服/SANGFOR"),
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
    if counts != {"仍未找到": 48, "待核": 2}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 0:
        raise RuntimeError(sum(len(row["fields"]) for row in ROWS))
    if any(count >= 30 for count in urls.values()):
        raise RuntimeError(max(urls, key=urls.get))
    if any(row["fields"] for row in ROWS):
        raise RuntimeError("fields")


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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47022:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47022).model != "RG-WS5708":
        raise RuntimeError("47022")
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
    if new_ids:
        raise RuntimeError(new_ids)
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9]:
            raise RuntimeError(row["standard_id"])
        if item.rack_units != old[10] or item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if not item.spec_product_id or item.spec_product_id <= 47022:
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
    print("specs", "none")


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
        4623: "NET-06511", 4655: "NET-06549",
    }
    for row_index, standard_id in held_rows.items():
        if detail.cell(row_index, 2).value != standard_id or detail.cell(row_index, 5).value != "待核":
            raise SystemExit(standard_id)
    if detail.cell(4668, 2).value != "NET-06563" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if pending.cell(276, 2).value != "NET-06549" or pending.max_row != 276 or third_sheet.max_row != 561 or alias.max_row != 40 or params.max_row != 8609:
        raise SystemExit(f"附表边界不对 {pending.max_row} {params.max_row}")
    if params.cell(8609, 2).value != "NET-06512":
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
    if detail.cell(4668, 2).value != "NET-06563" or detail.cell(START, 2).value != "NET-06564" or detail.cell(4718, 2).value != "NET-06631" or detail.cell(4719, 2).value:
        raise SystemExit("追加不对")
    if pending.max_row != 278 or pending.cell(276, 2).value != "NET-06549" or pending.cell(277, 2).value != "NET-06569" or pending.cell(278, 2).value != "NET-06583":
        raise SystemExit(f"pending {pending.max_row} {pending.cell(pending.max_row, 2).value}")
    if params.max_row != 8609 or params.cell(8609, 2).value != "NET-06512":
        raise SystemExit(f"params {params.max_row}")
    if third_sheet.max_row != 561 or alias.max_row != 40:
        raise SystemExit("third alias")
    detail.auto_filter.ref = "A1:P4718"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    pending.auto_filter.ref = "A1:F278"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 0，系列级参数 0，三方 0，仍未找到 48，待核 2，并入别名 0。没有标题正好是这一款的列。型号叠在一起或数字对不齐的整条待核。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 0, 0, 0, 48, 2, 0)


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
