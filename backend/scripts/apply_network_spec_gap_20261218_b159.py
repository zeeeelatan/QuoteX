"""追加 NET-13202 到 NET-13310 这 50 条。已写入的规格、空号和待核行不改。"""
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
BATCH = "网络规格补采20261218-b159"
START = 7819
SCOPTO = "中科光电/SCOPTO"
HUAWEI = "华为/HUAWEI"
SITE = "https://www.scopto.com/"
HDMI = "https://www.scopto.com/product-850.html"
MISS = "中关村打开的标题带厂商品牌前缀，不是库内整串，没有采用。京东标题也不是库内整串。太平洋检索没有打开这一款的参数页。"
CE_PDF = "https://e.huawei.com/marketingcloud/pep/asset/20000001/Material/cb3f7dc9ece74f21bb132968e1d98a0a/M1T1A669N745960882396500184/%E5%8D%8E%E4%B8%BACloudEngine%2012800%E6%95%B0%E6%8D%AE%E4%B8%AD%E5%BF%83%E4%BA%A4%E6%8D%A2%E6%9C%BA%E8%AF%A6%E7%89%88%E5%BD%A9%E9%A1%B5.pdf"
CE_FILE = "huawei_cloudengine_12800_brochure_20261222.pdf"
S5731H = "https://e.huawei.com/cn/products/switches/campus-switches/s5731-h-hybrid-optical-electrical"
S5731L = "https://e.huawei.com/cn/products/switches/campus-switches/s5731-l-remote-units"
S5731S = "https://e.huawei.com/en/products/switches/campus-switches/s5731-s"

GAPS = [
    46578, 46822, 46839, 46893, 46968, 46969,
    47364, 47385, 47487, 47508, 47539, 47557, 47559, 47565,
    47635, 47636, 47649, 47652, 47788, 47791,
]
KEEP = {
    47770: ("T4000", (("机箱高度", "approximately 21.4 U"),)),
    47780: ("T1600", (("机箱高度", "approximately 21.4 U"),)),
    47781: ("ZXWE C510", (("机箱高度", "1U"),)),
    47782: ("S10600X-12-G", (("机箱高度", "18RU"),)),
    47783: ("S6600X-26C-SI", (("端口", "24个1/2.5/10GE SFP Plus端口"),)),
    47784: ("7750 SR-7", (("机箱高度", "8RU"),)),
    47785: ("MX5-T-AC", (("机箱高度", "approximately 2 U"),)),
    47786: ("RC953E-GESTM1", (("端口", "1x9/DSC或SC,2个STM-1接口,E1子接口,1个GE光口(SFP)和1个GE电口(RJ45)"),)),
    47787: ("NPort 5650-8-DT-T", (("端口", "2个10/100BaseT(X) Ports，8个RS-232/422/485串口"),)),
    47789: ("CE3000-32F-EI", (("端口", "24个100/1000Base-X SFP口，4个SFP+口"),)),
    47790: ("S5048F-ON", (("端口", "forty-eight 25GbE SFP28 ports and six ports of 100GbE"), ("机箱高度", "1RU"))),
    47792: ("YTP04", (("端口", "4个E1接口、1个公务话机接口、1个RS232异步数据接口"), ("功耗", "≤ 10W"))),
}
HELD_MODELS = (
    "MX10", "MX2008", "MX480", "QFX5700", "NC5200C",
    "R9900-06-S", "R9900-08", "R9900-16",
    "S12600-04-G", "S12600-08-G", "S12600-16-G",
    "SIC-3100", "SI-DAS-M1200", "UNIS S7800XP-48X8C-G",
    "NAC-6380", "NAC-6600",
    "HJ-A2010C", "HJ-A2010E", "HJ-A2020C", "HJ-A2030", "HJ-A2040", "HJ-A2060",
    "HJ-AF120", "HJ-GAN111", "HJ-GAN116", "HJ-GAN117", "HJ-GAN202", "HJ-GAN226",
    "HJ-GAN-DVI04", "HJ-GAN-HDMI04", "HJ-GAN-SDI04", "HJ-iAN220", "YTD-30",
)
SKIP = {
    "NET-13244": (42416, None),
    "NET-13245": (42417, None),
    "NET-13246": (39193, None),
    "NET-13247": (39038, None),
    "NET-13248": (39039, None),
    "NET-13249": (39194, None),
    "NET-13250": (39195, None),
    "NET-13251": (39040, None),
    "NET-13252": (39041, None),
    "NET-13256": (39009, None),
    "NET-13257": (39010, 1),
    "NET-13258": (39011, None),
    "NET-13259": (39012, None),
    "NET-13260": (39013, None),
    "NET-13261": (39014, None),
    "NET-13262": (39015, None),
    "NET-13263": (39016, None),
    "NET-13264": (39017, None),
    "NET-13265": (39018, None),
    "NET-13266": (39019, None),
    "NET-13267": (39020, None),
    "NET-13268": (38564, None),
    "NET-13269": (38565, None),
    "NET-13270": (38566, None),
    "NET-13271": (38567, None),
    "NET-13272": (38568, None),
    "NET-13273": (38569, None),
    "NET-13274": (38570, None),
    "NET-13275": (38571, None),
    "NET-13276": (38572, None),
    "NET-13277": (38573, None),
    "NET-13278": (38574, None),
    "NET-13279": (38546, None),
    "NET-13280": (38547, None),
    "NET-13281": (38548, None),
    "NET-13282": (38549, None),
    "NET-13283": (38550, None),
    "NET-13284": (38295, None),
    "NET-13285": (38296, None),
    "NET-13286": (38313, 1),
    "NET-13287": (38395, 1),
    "NET-13288": (38511, 1),
    "NET-13289": (38504, 1),
    "NET-13290": (38461, 1),
    "NET-13291": (38420, 1),
    "NET-13292": (38319, 1),
    "NET-13293": (38849, 1),
    "NET-13294": (38243, 1),
    "NET-13295": (38215, 1),
    "NET-13296": (38274, 1),
    "NET-13297": (38248, 1),
    "NET-13298": (38244, 1),
    "NET-13299": (38219, 1),
    "NET-13300": (38216, 1),
    "NET-13301": (38275, 1),
    "NET-13302": (38253, 1),
    "NET-13303": (38338, 1),
    "NET-13304": (38156, None),
    "NET-13305": (38059, None),
}
MODELS = [
    ("NET-13202", SCOPTO, "ZK-4K-H60", "https://www.scopto.com/product-856.html", "没有并进ZK-4K-HU30、ZK-4K-HU60或上一批的ZK-4K-H30。官网产品页标题是4K超高清非压缩 60Hz LC接口，不是库内整串。正文提到ZK-4K-H60，但标题、规格表和订货行都不是正好这一串。"),
    ("NET-13203", SCOPTO, "ZK-4K-HU30", "https://www.scopto.com/product-853.html", "没有并进ZK-4K-H60或ZK-4K-HU60。官网产品页标题是4K超高清 带USB 60Hz LC接口，不是库内整串。正文提到ZK-4K-HU30，但标题、规格表和订货行都不是正好这一串。"),
    ("NET-13204", SCOPTO, "ZK-4K-HU60", "https://www.scopto.com/product-858.html", "没有并进ZK-4K-H60或ZK-4K-HU30。官网产品页标题是4K超高清 带USB 60Hz LC接口，不是库内整串。正文提到ZK-4K-HU60，但标题、规格表和订货行都不是正好这一串。"),
    ("NET-13205", SCOPTO, "ZK-8E1", SITE, "没有并进ZK-8E1-4FE、ZK-8E1-4GE或带（GL)的型号。京东打开的是ZK-8E1-20KM，不是库内整串。"),
    ("NET-13206", SCOPTO, "ZK-8E1-2GE4FE（GL)", SITE, "没有并进ZK-8E1或不带（GL)的型号。半角括号没有改成全角。"),
    ("NET-13207", SCOPTO, "ZK-8E1-4FE", SITE, "没有并进ZK-8E1-4FE（GL)或ZK-8E1。"),
    ("NET-13208", SCOPTO, "ZK-8E1-4FE（GL)", SITE, "没有并进ZK-8E1-4FE。半角括号没有改成全角。"),
    ("NET-13209", SCOPTO, "ZK-8E1-4GE", SITE, "没有并进ZK-8E1-4GE（GL)或ZK-8E1-4GE4FE。"),
    ("NET-13210", SCOPTO, "ZK-8E1-4GE（GL)", SITE, "没有并进ZK-8E1-4GE。半角括号没有改成全角。"),
    ("NET-13211", SCOPTO, "ZK-8E1-4GE4FE", SITE, "没有并进ZK-8E1-4GE或ZK-8E1-4FE。"),
    ("NET-13212", SCOPTO, "ZK-8E1-8FE（GL)", SITE, "没有并进ZK-8E1-4FE（GL)。半角括号没有改成全角。"),
    ("NET-13213", SCOPTO, "ZK-HDMI/4K-RAU", "https://www.scopto.com/product-860.html", "没有并进ZK-HDMI/4K-RU。官网产品页标题是4K超高清 本地环出+音频+USB FC接口，不是库内整串。"),
    ("NET-13214", SCOPTO, "ZK-HDMI/4K-RU", "https://www.scopto.com/product-859.html", "没有并进ZK-HDMI/4K-RAU。官网产品页标题是4K超高清 本地环出+USB LC接口，不是库内整串。"),
    ("NET-13215", SCOPTO, "ZK-HDMI/F-AU", "https://www.scopto.com/product-842.html", "斜杠没有改。官网产品页标题不是库内整串。"),
    ("NET-13216", SCOPTO, "ZK-HDMI/F-RA", "https://www.scopto.com/product-844.html", "没有并进ZK-HDMI/F-RUA。官网产品页标题不是库内整串。"),
    ("NET-13217", SCOPTO, "ZK-HDMI/F-RUA", "https://www.scopto.com/product-847.html", "没有并进ZK-HDMI/F-RA。官网产品页标题不是库内整串。"),
    ("NET-13218", SCOPTO, "ZK-HDMI-M", "https://www.scopto.com/product-835.html", "官网SC页和FC页标题都不是库内整串。"),
    ("NET-13219", SCOPTO, "ZK-HDMI-RAI/FC", "https://www.scopto.com/product-838.html", "FC没有并进SC。官网产品页标题不是库内整串。"),
    ("NET-13220", SCOPTO, "ZK-HDMI-RAI/SC", "https://www.scopto.com/product-837.html", "SC没有并进FC。官网产品页标题不是库内整串。"),
    ("NET-13221", SCOPTO, "ZK-HDMI-RAUI/FC", "https://www.scopto.com/product-840.html", "FC没有并进SC。官网产品页标题不是库内整串。"),
    ("NET-13222", SCOPTO, "ZK-HDMI-RAUI/SC", "https://www.scopto.com/product-839.html", "SC没有并进FC。官网产品页标题不是库内整串。"),
    ("NET-13223", SCOPTO, "ZK-O2H2A", "https://www.scopto.com/product-861.html", "没有并进ZK-O2H2A2U或ZK-O2H2A1U1F。官网产品页标题不是库内整串。"),
    ("NET-13224", SCOPTO, "ZK-O2H2A1U1F", "https://www.scopto.com/product-863.html", "没有并进ZK-O2H2A。官网产品页标题不是库内整串。"),
    ("NET-13225", SCOPTO, "ZK-O2H2A2U", "https://www.scopto.com/product-862.html", "没有并进ZK-O2H2A。官网产品页标题不是库内整串。"),
    ("NET-13226", SCOPTO, "ZK-O2H2R2A1UH", "https://www.scopto.com/product-864.html", "没有并进ZK-O2H2R2A1US。官网产品页标题不是库内整串。"),
    ("NET-13227", SCOPTO, "ZK-O2H2R2A1US", "https://www.scopto.com/product-865.html", "没有并进ZK-O2H2R2A1UH。官网产品页标题不是库内整串。"),
    ("NET-13228", SCOPTO, "ZK-O4H4A1U1F", "https://www.scopto.com/product-867.html", "没有并进ZK-O4H4A4U。官网产品页标题不是库内整串。"),
    ("NET-13229", SCOPTO, "ZK-O4H4A4U", "https://www.scopto.com/product-866.html", "没有并进ZK-O4H4A1U1F。官网产品页标题不是库内整串。"),
    ("NET-13230", SCOPTO, "ZK-O8H1A1U1F", "https://www.scopto.com/product-868.html", "没有并进ZK-O8H8A1U。官网产品页标题不是库内整串。"),
    ("NET-13231", SCOPTO, "ZK-O8H8A1U", "https://www.scopto.com/product-869.html", "没有并进ZK-O8H1A1U1F。官网产品页标题不是库内整串。"),
    ("NET-13232", SCOPTO, "ZK-T1H1A1FG", "https://www.scopto.com/product-872.html", "没有并进ZK-T1H1A1U。官网产品页标题不是库内整串。"),
    ("NET-13233", SCOPTO, "ZK-T1H1A1U", "https://www.scopto.com/product-871.html", "没有并进ZK-T1H1A1FG或ZK-T1H1U1F。官网产品页标题不是库内整串。"),
    ("NET-13234", SCOPTO, "ZK-T1H1A4K", "https://www.scopto.com/product-873.html", "官网产品页标题不是库内整串。"),
    ("NET-13235", SCOPTO, "ZK-T1H1U1F", "https://www.scopto.com/product-870.html", "没有并进ZK-T1H1A1U。官网产品页标题不是库内整串。"),
    ("NET-13236", SCOPTO, "ZK-T2H2A1FG", "https://www.scopto.com/product-875.html", "没有并进ZK-T2H2A1U1F。官网产品页标题不是库内整串。"),
    ("NET-13237", SCOPTO, "ZK-T2H2A1U1F", "https://www.scopto.com/product-874.html", "没有并进ZK-T2H2A1FG。官网产品页标题不是库内整串。"),
    ("NET-13238", SCOPTO, "ZK-T4H4A1F", "https://www.scopto.com/product-876.html", "没有并进ZK-T4H4A1FG。官网产品页标题不是库内整串。"),
    ("NET-13239", SCOPTO, "ZK-T4H4A1FG", "https://www.scopto.com/product-877.html", "没有并进ZK-T4H4A1F。官网产品页标题不是库内整串。"),
    ("NET-13240", SCOPTO, "ZK-T4H4A2F4PG", "https://www.scopto.com/product-878.html", "官网产品页标题不是库内整串。"),
    ("NET-13241", SCOPTO, "ZK-T8H8A2F4P", "https://www.scopto.com/product-880.html", "没有并进ZK-T8H8AG。官网产品页标题不是库内整串。"),
    ("NET-13242", SCOPTO, "ZK-T8H8AG", "https://www.scopto.com/product-879.html", "没有并进ZK-T8H8A2F4P。官网产品页标题不是库内整串。"),
    ("NET-13243", SCOPTO, "ZZK-4E1-4GE", SITE, "ZZK写法没有改，也没有并进ZK-4E1-4GE。"),
    ("NET-13253", HUAWEI, "S5731-H", S5731H, "没有并进S5731-L或S5731-S，也没有抄已经有规格的S5731-S24T4X这类具体型号。官网标题是CloudEngine S5731-H 系列光电混合交换机，不是库内整串。规格表列的是CloudEngine S5731-H24HB4XZ和CloudEngine S5731-H48HB4XZ。"),
    ("NET-13254", HUAWEI, "S5731-L", S5731L, "没有并进S5731-H或S5731-S。官网标题是CloudEngine S5731-L系列 交换机远端模块，不是库内整串。规格表列的是具体远端模块型号。"),
    ("NET-13255", HUAWEI, "S5731-S", S5731S, "没有并进S5731-H或S5731-L，也没有抄已经有规格的S5731-S24T4X这类具体型号。官网标题是CloudEngine S5731-S Series Switches，不是库内整串。规格表列的是具体型号。"),
]


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def miss(standard_id, model, brand, url, basis):
    prefix = "中科光电官网这次没有打开标题正好是" if brand == SCOPTO else "华为官网这次没有打开标题正好是"
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "仍未找到",
        "url": url, "basis": f"{prefix}{model}的规格页。{basis}" + MISS, "fields": [], "pdf": None,
    }


def exact(standard_id, model, url, summary, basis, fields, pdf=None):
    return {
        "standard_id": standard_id, "model": model, "brand": HUAWEI, "disposition": "完全匹配",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": pdf,
        "level": "A", "channel": "官网", "method": "官网文档/型号精确匹配",
        "note": "只抄标题正好是这一款的那一列或订货行。", "confidence": "高",
        "source_kind": "官网", "source_name": "华为", "site": "华为",
    }


def height(value):
    return ("机箱", "机箱高度", value)


def ce_row(standard_id, model, value, depth_note):
    return exact(
        standard_id, model, CE_PDF, f"机箱高度 {value}",
        f"华为CloudEngine 12800详版彩页规格表表头正好是{model}。表头换行拆成两段，拼回去正好是库内整串。这一列写了{value}。业务槽位和交换网槽位不是固定口，没有写入。系统最大供电能力是电源模块容量，不是整机功耗，没有写入。硬件描述写的是CE型号，少了CloudEngine和空格，没有互并，也没有抄它的深度。{depth_note}空的rack_units没有补。",
        [height(value)], CE_FILE,
    )


ROWS = [
    miss(standard_id, model, brand, url, extra)
    for standard_id, brand, model, url, extra in MODELS
] + [
    ce_row("NET-13306", "CloudEngine 12804S", "8U", "没有并进CloudEngine 12804。"),
    ce_row("NET-13307", "CloudEngine 12808S", "16U", "没有并进CloudEngine 12808。"),
    ce_row("NET-13308", "CloudEngine 12804", "11U", "没有并进CloudEngine 12804S。"),
    ce_row("NET-13309", "CloudEngine 12808", "17U", "没有并进CloudEngine 12808S。"),
    ce_row("NET-13310", "CloudEngine 12816", "36U", ""),
]
ORDER = [f"NET-{n}" for n in range(13202, 13244)] + ["NET-13253", "NET-13254", "NET-13255"] + [f"NET-{n}" for n in range(13306, 13311)]
EXPECTED_MODELS = {item[0]: item[2] for item in MODELS}
EXPECTED_MODELS.update({
    "NET-13306": "CloudEngine 12804S",
    "NET-13307": "CloudEngine 12808S",
    "NET-13308": "CloudEngine 12804",
    "NET-13309": "CloudEngine 12808",
    "NET-13310": "CloudEngine 12816",
})
EXPECTED_BRANDS = {item[0]: item[1] for item in MODELS}
EXPECTED_BRANDS.update({sid: HUAWEI for sid in ("NET-13306", "NET-13307", "NET-13308", "NET-13309", "NET-13310")})


def check_lists() -> None:
    counts: dict[str, int] = {}
    seen = []
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        seen.append(row["standard_id"])
        if row["disposition"] not in {"完全匹配", "三方"} and row["fields"]:
            raise RuntimeError(row["standard_id"])
        if row["model"] != EXPECTED_MODELS[row["standard_id"]] or row["brand"] != EXPECTED_BRANDS[row["standard_id"]]:
            raise RuntimeError(row["standard_id"])
    if len(ROWS) != 50 or len(seen) != len(set(seen)):
        raise RuntimeError((len(ROWS), len(set(seen))))
    if counts != {"仍未找到": 45, "完全匹配": 5}:
        raise RuntimeError(counts)
    if [row["standard_id"] for row in ROWS] != ORDER:
        raise RuntimeError("order")
    if [row["model"] for row in ROWS] != [EXPECTED_MODELS[sid] for sid in ORDER]:
        raise RuntimeError("models")
    pdf = ROOT / "data" / "device_specs" / "pdfs" / CE_FILE
    if not pdf.is_file() or pdf.stat().st_size < 1000:
        raise RuntimeError("pdf")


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


def fields_of(db: Session, spec_id: int) -> tuple:
    rows = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == spec_id).order_by(DeviceSpecField.sort_order).all()
    return tuple((row.field_name, row.field_value) for row in rows)


def rack_eq(actual, expected) -> bool:
    if expected is None:
        return actual is None
    return actual is not None and float(actual) == float(expected)


def apply(db: Session) -> list[int]:
    check_lists()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47792:
        raise RuntimeError("spec id")
    for spec_id, (model, fields) in KEEP.items():
        product = db.get(DeviceSpecProduct, spec_id)
        if product is None or product.model != model or fields_of(db, spec_id) != fields:
            raise RuntimeError(spec_id)
    for spec_id in list(range(47764, 47788)) + [47789, 47790, 47792]:
        if db.get(DeviceSpecProduct, spec_id) is None:
            raise RuntimeError(spec_id)
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    if unmapped(db) != 5684:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47792, True):
        raise RuntimeError("sequence")
    frozen = {
        spec_id: (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id))
        for spec_id in list(range(47764, 47788)) + [47789, 47790, 47792]
    }
    old_specs = {
        spec_id: (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id))
        for spec_id in range(10073, 10078)
    }
    for model in HELD_MODELS:
        rows = db.query(NetworkDevice).filter(NetworkDevice.model == model, NetworkDevice.is_archived.isnot(True)).all()
        if any(item.spec_product_id for item in rows):
            raise RuntimeError(model)
    skip_before = {}
    for standard_id, (spec_id, rack) in SKIP.items():
        item = one(db, standard_id)
        if item.spec_product_id != spec_id or not rack_eq(item.rack_units, rack):
            raise RuntimeError((standard_id, item.spec_product_id, item.rack_units))
        skip_before[standard_id] = device_snapshot(item)
    ytp04 = one(db, "NET-13133")
    if ytp04.spec_product_id != 47792 or ytp04.rack_units is not None:
        raise RuntimeError("YTP04")
    mapped_in_window = db.execute(text(
        "SELECT standard_id, spec_product_id, rack_units FROM network_device "
        "WHERE standard_id >= 'NET-13244' AND standard_id <= 'NET-13305' AND spec_product_id IS NOT NULL "
        "ORDER BY standard_id"
    )).all()
    before = {row.standard_id: device_snapshot(row) for row in db.query(NetworkDevice).all()}
    rack_before = {row.standard_id: row.rack_units for row in db.query(NetworkDevice).all()}
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer))
        if item.rack_units is not None:
            raise RuntimeError((row["standard_id"], item.rack_units))
    dump_database()
    new_ids = []
    written_ids = []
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
        written_ids.append(row["standard_id"])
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
    if new_ids != [47793, 47794, 47795, 47796, 47797]:
        raise RuntimeError(new_ids)
    written = set(written_ids)
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9] or item.rack_units != old[10]:
            raise RuntimeError(row["standard_id"])
        if item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if item.spec_summary != row["summary"] or item.rack_units is not None:
                raise RuntimeError(row["standard_id"])
        elif item.spec_product_id or item.spec_summary != old[3]:
            raise RuntimeError(row["standard_id"])
    for standard_id, snapshot in before.items():
        if standard_id in written:
            continue
        if device_snapshot(one(db, standard_id)) != snapshot:
            raise RuntimeError(standard_id)
    if {row.standard_id: row.rack_units for row in db.query(NetworkDevice).all()} != rack_before:
        raise RuntimeError("racks")
    for spec_id, snapshot in frozen.items():
        if (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) != snapshot:
            raise RuntimeError(spec_id)
    for spec_id, snapshot in old_specs.items():
        if (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) != snapshot:
            raise RuntimeError(spec_id)
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    if unmapped(db) != 5679:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47797, True):
        raise RuntimeError("sequence")
    after_mapped = db.execute(text(
        "SELECT standard_id, spec_product_id, rack_units FROM network_device "
        "WHERE standard_id >= 'NET-13244' AND standard_id <= 'NET-13305' AND spec_product_id IS NOT NULL "
        "ORDER BY standard_id"
    )).all()
    if after_mapped != mapped_in_window:
        raise RuntimeError("skip changed")
    for standard_id, snapshot in skip_before.items():
        if device_snapshot(one(db, standard_id)) != snapshot:
            raise RuntimeError(standard_id)
    db.commit()
    return new_ids


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def last_filled(ws) -> int:
    row = ws.max_row
    while row > 1 and not ws.cell(row, 2).value:
        row -= 1
    return row


def update_excel() -> None:
    check_lists()
    wb = load_workbook(EXCEL)
    detail, params, pending, third_sheet, alias = wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"], wb["并入别名"]
    if detail.cell(7818, 2).value != "NET-13201" or detail.cell(7818, 4).value != "ZK-4K-H30" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if last_filled(pending) != 604 or last_filled(third_sheet) != 715 or alias.max_row != 40 or last_filled(params) != 9906:
        raise SystemExit(f"附表边界不对 {last_filled(pending)} {last_filled(params)}")
    if params.cell(9906, 2).value != "NET-13133" or pending.cell(604, 2).value != "NET-13131":
        raise SystemExit("param tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (7817, 7818)}
    existing = {detail.cell(row, 2).value for row in range(2, START)}
    param_row = last_filled(params)
    pending_row = last_filled(pending)
    third_row = last_filled(third_sheet)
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
                param_row += 1
                for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["disposition"], section, name, value], 1):
                    _put(params, param_row, col, cell)
            if row["disposition"] == "三方":
                third_row += 1
                for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["source_name"], row["url"], "低", row["basis"]], 1):
                    _put(third_sheet, third_row, col, value)
        if row["disposition"] == "待核":
            pending_row += 1
            for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending, pending_row, col, value)
    for row_index, old in kept.items():
        if [detail.cell(row_index, col).value for col in range(1, 17)] != old:
            raise SystemExit(f"已有行被改 {row_index}")
    if detail.cell(7818, 2).value != "NET-13201" or detail.cell(7819, 2).value != "NET-13202" or detail.cell(7868, 2).value != "NET-13310" or detail.cell(7869, 2).value:
        raise SystemExit("追加不对")
    if last_filled(pending) != 604 or pending.cell(604, 2).value != "NET-13131":
        raise SystemExit(f"pending {last_filled(pending)}")
    if last_filled(params) != 9911 or params.cell(9907, 2).value != "NET-13306" or params.cell(9911, 2).value != "NET-13310":
        raise SystemExit(f"params {last_filled(params)}")
    if last_filled(third_sheet) != 715 or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P7868"
    params.auto_filter.ref = "A1:H9911"
    pending.auto_filter.ref = "A1:F604"
    third_sheet.auto_filter.ref = "A1:H715"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 5，系列级参数 0，三方 0，仍未找到 45，待核 0，并入别名 0。口数只抄标题正好是这一款的那一栏。后缀和已有规格没有互并，已有机架高度没有改。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 5, 0, 0, 45, 0, 0)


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
    print("specs", new_ids)


if __name__ == "__main__":
    main()
