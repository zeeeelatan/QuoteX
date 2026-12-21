"""追加 NET-12733 到 NET-12842 这 50 条。已写入的规格、空号和待核行不改。"""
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
BATCH = "网络规格补采20261218-b153"
START = 7519
ZT = "中兴/ZTE"
DW = "中怡数宽/dwnet"
UN = "紫光恒越/Unisyue"
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"
HOSP = "https://www.zte.com.cn/content/dam/zte-site/res-www-zte-com-cn/%E6%94%BF%E4%BC%81/ted/%E6%96%B0%E4%B8%9A%E5%8A%A1/%E4%B8%AD%E5%85%B4%E9%80%9A%E8%AE%AF%E5%8C%BB%E9%99%A2%E5%85%A8%E5%85%89%E8%A7%A3%E5%86%B3%E6%96%B9%E6%A1%88.pdf"
HOSP_PDF = "network/zte-hospital-all-optical.pdf"
R74 = "https://www.unisyue.com/Commercial_Product/22/UNIS-R9900/74.html"
R1651 = "https://www.unisyue.com/Commercial_Product/22/UNISR9900/1651.html"
E8900 = "https://www.zte.com.cn/china/product_index/ip_network/item03/zxr10-8900e/zxr10_8900e.html"
C89E4 = "https://www.zte.com.cn/global/product_index/campus-ethernet-switch/campus-core-switch/zxr10/zxr10-c89e-4.html"
C89E8 = "https://www.zte.com.cn/global/product_index/campus-ethernet-switch/campus-core-switch/zxr10/zxr10-c89e-8.html"
S6004 = "https://www.zte.com.cn/china/product_index/campus_ethernet_switch/campus_core_switch/ZXR10/zxr10-s600e-4.html"
S6008 = "https://www.zte.com.cn/china/product_index/campus_ethernet_switch/campus_core_switch/ZXR10/zxr10-s600e-8.html"
S60012 = "https://www.zte.com.cn/china/product_index/campus_ethernet_switch/campus_core_switch/ZXR10/zxr10-s600e-12.html"
CATALOG = "https://www.zte.com.cn/content/dam/zte-site/res-www-zte-com-cn/mediares/zte/zhengqi/2-solution/1_gov/document/Network-Products.pdf"

GAPS = [46578, 46822, 46839, 46893, 46968, 46969, 47364, 47385, 47487, 47508, 47539, 47557, 47559, 47565, 47635, 47636, 47649, 47652]
HELD = (
    "NET-12112", "NET-12118", "NET-12125", "NET-12249", "NET-12268",
)
STAY_MISS = (
    "NET-12107", "NET-12108", "NET-12109", "NET-12110", "NET-12111",
    "NET-12147", "NET-12148",
    "NET-12252", "NET-12253", "NET-12256", "NET-12258", "NET-12259",
    "NET-12261", "NET-12262", "NET-12263", "NET-12264",
    "NET-12272", "NET-12273", "NET-12274", "NET-12275", "NET-12301",
    "NET-12373", "NET-12374", "NET-12375",
    "NET-12428", "NET-12429", "NET-12430", "NET-12732",
)
SKIP = {
    "NET-12741": 44874, "NET-12748": 41688, "NET-12749": 41714, "NET-12750": 38149,
    "NET-12751": 38072, "NET-12752": 38058, "NET-12753": 38025, "NET-12754": 38008,
    "NET-12755": 38135, "NET-12756": 38048, "NET-12757": 38005, "NET-12760": 41534,
    "NET-12761": 41537, "NET-12762": 41556, "NET-12763": 41544, "NET-12764": 41488,
    "NET-12765": 41531, "NET-12766": 41512, "NET-12767": 41506, "NET-12768": 41499,
    "NET-12769": 41489, "NET-12770": 41689, "NET-12771": 41690, "NET-12772": 41691,
    "NET-12773": 41692, "NET-12774": 41693, "NET-12775": 41694, "NET-12776": 41661,
    "NET-12777": 41645, "NET-12827": 41939, "NET-12828": 42376, "NET-12830": 42231,
    "NET-12831": 42050, "NET-12832": 42172, "NET-12835": 41495, "NET-12836": 41483,
    "NET-12837": 41651, "NET-12838": 41551, "NET-12839": 41532,
}
SKIP_RACK = {
    "NET-12750": 8, "NET-12751": 21, "NET-12752": 16, "NET-12754": 32,
}


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def exact(standard_id, model, brand, url, summary, basis, fields, site, pdf=None):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "完全匹配",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": pdf,
        "level": "A", "channel": "官网", "method": "官网文档/型号精确匹配",
        "note": "只抄标题正好是这一款的那一列或订货行。", "confidence": "高",
        "source_kind": "官网", "source_name": site, "site": site,
    }


def miss(standard_id, model, brand, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "仍未找到",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def review(standard_id, model, brand, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "待核",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def tall(value):
    return ("外观", "机箱高度", value)


ROWS = [
    miss("NET-12733", "RS-8905-AC", ZT, zol("RS-8905-AC"),
         "中兴官网这次没有打开标题正好是RS-8905-AC的规格页。没有并进RS-8905-CMP-AC、RS-8908-AC、RS-8902-AC，也没有并进已有规格的RS-6905-CHS-AC。"),
    miss("NET-12734", "RS-8905-CMP-AC", ZT, zol("RS-8905-CMP-AC"),
         "中兴官网这次没有打开标题正好是RS-8905-CMP-AC的规格页。没有并进RS-8905-AC或RS-8908-AC。"),
    miss("NET-12735", "RS-8908-AC", ZT, zol("RS-8908-AC"),
         "中兴官网这次没有打开标题正好是RS-8908-AC的规格页。没有并进RS-8905-AC，也没有并进已有规格的RS-6908-CHS-AC。"),
    miss("NET-12736", "ZXR10 8902", ZT, zol("ZXR10 8902"),
         "中兴官网这次没有打开标题正好是ZXR10 8902的规格页。没有并进ZXR10 8905、8908、8912，也没有并进已有规格的ZXR10 8902E。"),
    miss("NET-12737", "ZXR10 8905", ZT, zol("ZXR10 8905"),
         "中兴官网这次没有打开标题正好是ZXR10 8905的规格页。没有并进ZXR10 8902、8908、8912或8905E。"),
    miss("NET-12738", "ZXR10 8908", ZT, zol("ZXR10 8908"),
         "中兴官网这次没有打开标题正好是ZXR10 8908的规格页。没有并进ZXR10 8902、8905、8912或8908E。"),
    miss("NET-12739", "ZXR10 8912", ZT, zol("ZXR10 8912"),
         "中兴官网这次没有打开标题正好是ZXR10 8912的规格页。没有并进ZXR10 8902、8905、8908或8912E。"),
    miss("NET-12740", "ZXR10 8912E-H", ZT, E8900,
         "中兴8900E规格页这一行写了ZXR10 8912E-H的毫米尺寸，没有写U或RU，也没有写固定口。业务槽位不是固定口。没有并进ZXR10 8912E。"),
    miss("NET-12742", "ZXR10 8905E", ZT, E8900,
         "中兴8900E规格页这一行写了ZXR10 8905E的毫米尺寸，没有写U或RU，也没有写固定口。业务槽位不是固定口。没有并进ZXR10 8905E-S或已有规格的ZXR10 8902E。"),
    miss("NET-12743", "ZXR10 8905E-S", ZT, zol("ZXR10 8905E-S"),
         "中兴8900E规格页没有ZXR10 8905E-S这一行。没有把8905E的尺寸抄过来。"),
    miss("NET-12744", "ZXR10 8908E", ZT, E8900,
         "中兴8900E规格页这一行写了ZXR10 8908E的毫米尺寸，没有写U或RU，也没有写固定口。没有并进ZXR10 8908E-H或8908E-S。"),
    miss("NET-12745", "ZXR10 8908E-H", ZT, E8900,
         "中兴8900E规格页这一行写了ZXR10 8908E-H的毫米尺寸，没有写U或RU，也没有写固定口。没有并进ZXR10 8908E。"),
    miss("NET-12746", "ZXR10 8908E-S", ZT, zol("ZXR10 8908E-S"),
         "中兴8900E规格页没有ZXR10 8908E-S这一行。没有把8908E的尺寸抄过来。"),
    miss("NET-12747", "ZXR10 8912E", ZT, E8900,
         "中兴8900E规格页这一行写了ZXR10 8912E的毫米尺寸，没有写U或RU，也没有写固定口。没有并进ZXR10 8912E-H。"),
    miss("NET-12758", "ZXR10 C89E-4", ZT, C89E4,
         "中兴官网这一页标题正好是ZXR10 C89E-4，只写了业务槽位和接口类型，没有写固定口，也没有写U或RU。业务槽位不是固定口。没有并进ZXR10 C89E-8。"),
    miss("NET-12759", "ZXR10 C89E-8", ZT, C89E8,
         "中兴官网这一页标题正好是ZXR10 C89E-8，只写了业务槽位和接口类型，没有写固定口，也没有写U或RU。没有并进ZXR10 C89E-4。"),
    miss("NET-12778", "ZXR10 S600E-12", ZT, S60012,
         "中兴这一页标题是ZXR10 S600E-12系列交换机，不是库内整串。尺寸只写了毫米，没有写U或RU。业务槽位不是固定口。没有并进S600E-4或S600E-8。"),
    miss("NET-12779", "ZXR10 S600E-4", ZT, S6004,
         "中兴这一页标题是ZXR10 S600E-4系列交换机，不是库内整串。尺寸只写了毫米，没有写U或RU。业务槽位不是固定口。没有并进S600E-8或S600E-12。"),
    miss("NET-12780", "ZXR10 S600E-8", ZT, S6008,
         "中兴这一页标题是ZXR10 S600E-8系列交换机，不是库内整串。尺寸只写了毫米，没有写U或RU。业务槽位不是固定口。没有并进S600E-4或S600E-12。"),
    miss("NET-12802", "W811N", ZT, zol("W811N"),
         "中兴官网这次没有打开标题正好是W811N的规格页。" + MISS + "没有并进W812N V2。"),
    miss("NET-12803", "W812N V2", ZT, zol("W812N V2"),
         "中兴官网这次没有打开标题正好是W812N V2的规格页。" + MISS + "V2没有去掉，也没有并进W811N。"),
    exact("NET-12804", "ZXWE C510", ZT, HOSP, "1U",
          "中兴全光医院方案PDF这一行列出ZXWE C510，写了1U盒式。页面写了U，只放进规格正文，空的rack_units不补。没有写固定口。Console不是固定口。集中转发512个AP不是网口。没有并进ZXWE C610或C810。",
          [tall("1U")], "ZTE", HOSP_PDF),
    miss("NET-12805", "ZXWE C610", ZT, CATALOG,
         "中兴画册只列出C610这个名字，没有写固定口或U。没有把ZXA10 C610的上联口抄过来。没有并进ZXWE C510或C810。"),
    miss("NET-12806", "ZXWE C810", ZT, CATALOG,
         "中兴画册只列出C810这个名字，没有写固定口或U。没有并进ZXWE C510或C610。"),
    miss("NET-12807", "ZXWE A2012", ZT, CATALOG,
         "中兴画册只列出A2012这个名字，没有写固定口或U。没有并进A2122、A3122、A4123、A5224或A6123。"),
    miss("NET-12808", "ZXWE A2122", ZT, CATALOG,
         "中兴画册只列出A2122这个名字，没有写固定口或U。没有并进A2012。"),
    miss("NET-12809", "ZXWE A3122", ZT, CATALOG,
         "中兴画册只列出A3122这个名字，没有写固定口或U。没有并进A2012或A4123。"),
    miss("NET-12810", "ZXWE A4123", ZT, CATALOG,
         "中兴画册只列出A4123这个名字，没有写固定口或U。没有并进A3122或A5224。"),
    miss("NET-12811", "ZXWE A5224", ZT, CATALOG,
         "中兴画册只列出A5224这个名字，没有写固定口或U。没有并进A2012或A6123。"),
    miss("NET-12812", "ZXWE A6123", ZT, CATALOG,
         "中兴画册只列出A6123这个名字，没有写固定口或U。没有并进A5224。"),
    miss("NET-12813", "W202U 3G/4G", ZT, zol("W202U 3G/4G"),
         "中兴官网这次没有打开标题正好是W202U 3G/4G的规格页。" + MISS + "空格和斜杠没有去掉。"),
    miss("NET-12814", "W615 V3", ZT, zol("W615 V3"),
         "中兴官网这次没有打开标题正好是W615 V3的规格页。" + MISS + "V3没有去掉，也没有并进W615U。"),
    miss("NET-12815", "W615U", ZT, zol("W615U"),
         "中兴官网这次没有打开标题正好是W615U的规格页。" + MISS + "没有并进W615 V3。"),
    miss("NET-12816", "W620U", ZT, zol("W620U"),
         "中兴官网这次没有打开标题正好是W620U的规格页。" + MISS),
    miss("NET-12817", "W815S", ZT, zol("W815S"),
         "中兴官网这次没有打开标题正好是W815S的规格页。" + MISS),
    miss("NET-12818", "W821S", ZT, zol("W821S"),
         "中兴官网这次没有打开标题正好是W821S的规格页。" + MISS + "没有并进W821U或W822Ui。"),
    miss("NET-12819", "W821U", ZT, zol("W821U"),
         "中兴官网这次没有打开标题正好是W821U的规格页。" + MISS + "没有并进W821S或W822Ui。"),
    miss("NET-12820", "W822Ui", ZT, zol("W822Ui"),
         "中兴官网这次没有打开标题正好是W822Ui的规格页。" + MISS + "没有并进W821S或W821U。"),
    miss("NET-12821", "W981", ZT, zol("W981"),
         "中兴官网这次没有打开标题正好是W981的规格页。" + MISS + "没有并进W988。"),
    miss("NET-12822", "W988", ZT, zol("W988"),
         "中兴官网这次没有打开标题正好是W988的规格页。" + MISS + "没有并进W981。"),
    miss("NET-12823", "WE2012", ZT, zol("WE2012"),
         "中兴官网这次没有打开标题正好是WE2012的规格页。" + MISS + "没有并进WE8022。"),
    miss("NET-12824", "WE8022", ZT, zol("WE8022"),
         "中兴官网这次没有打开标题正好是WE8022的规格页。" + MISS + "没有并进WE2012。"),
    miss("NET-12825", "WG205E", ZT, zol("WG205E"),
         "中兴官网这次没有打开标题正好是WG205E的规格页。" + MISS + "没有并进WG300。"),
    miss("NET-12826", "WG300", ZT, zol("WG300"),
         "中兴官网这次没有打开标题正好是WG300的规格页。" + MISS + "没有并进WG205E。"),
    miss("NET-12829", "AP55GA", DW, zol("AP55GA"),
         "中怡数宽官网这次没有打开标题正好是AP55GA的规格页。" + MISS + "没有并进已有规格的AP51GA。"),
    miss("NET-12833", "OP51GA", DW, zol("OP51GA"),
         "中怡数宽官网这次没有打开标题正好是OP51GA的规格页。" + MISS + "没有并进WB11G。"),
    miss("NET-12834", "WB11G", DW, zol("WB11G"),
         "中怡数宽官网这次没有打开标题正好是WB11G的规格页。" + MISS + "没有并进OP51GA。"),
    review("NET-12840", "R9900-06-S", UN, R74,
           "紫光恒越产品页这一列正好是R9900-06-S，写了13RU。硬件描述同一列也写了13RU。产品页工作温度写-40~65℃，硬件描述工作温度写0℃～45℃；产品页工作海拔写≤4000m，硬件描述写≤5000m；产品页湿度写5~95%，硬件描述工作湿度写10%～95%RH。两份官网文档同一栏对不上，整条待核。线卡槽位不是固定口。没有并进R9900-08或R9900-16。"),
    review("NET-12841", "R9900-08", UN, R1651,
           "紫光恒越产品页和彩页这一列正好是R9900-08，写了21RU，尺寸440×660×930。硬件描述把R9900-08分成单风扇框款型20RU、886mm×440mm×660mm，和双风扇框款型21RU、930mm×440mm×660mm。两份官网文档同一栏对不上，整条待核。没有并进R9900-06-S或R9900-16。"),
    review("NET-12842", "R9900-16", UN, R74,
           "紫光恒越两页产品规格这一列都正好是R9900-16，都写了38RU。74.html写交换容量390.48Tbps、包转发率76800~345600Mpps，1651.html写交换容量1626.98Tbps、包转发率364800Mpps。两份官网文档同一栏对不上，整条待核。没有并进R9900-06-S或R9900-08。"),
]


def check_lists() -> None:
    counts: dict[str, int] = {}
    seen = []
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        seen.append(row["standard_id"])
        if row["disposition"] not in {"完全匹配", "三方"} and row["fields"]:
            raise RuntimeError(row["standard_id"])
    if len(ROWS) != 50 or len(seen) != len(set(seen)):
        raise RuntimeError((len(ROWS), len(set(seen))))
    if counts != {"仍未找到": 46, "完全匹配": 1, "待核": 3}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 1:
        raise RuntimeError("fields")
    if [row["standard_id"] for row in ROWS] != [
        "NET-12733", "NET-12734", "NET-12735", "NET-12736", "NET-12737", "NET-12738", "NET-12739", "NET-12740",
        "NET-12742", "NET-12743", "NET-12744", "NET-12745", "NET-12746", "NET-12747", "NET-12758", "NET-12759",
        "NET-12778", "NET-12779", "NET-12780", "NET-12802", "NET-12803", "NET-12804", "NET-12805", "NET-12806",
        "NET-12807", "NET-12808", "NET-12809", "NET-12810", "NET-12811", "NET-12812", "NET-12813", "NET-12814",
        "NET-12815", "NET-12816", "NET-12817", "NET-12818", "NET-12819", "NET-12820", "NET-12821", "NET-12822",
        "NET-12823", "NET-12824", "NET-12825", "NET-12826", "NET-12829", "NET-12833", "NET-12834", "NET-12840",
        "NET-12841", "NET-12842",
    ]:
        raise RuntimeError("order")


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


def apply(db: Session) -> list[int]:
    check_lists()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47780:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47780).model != "T1600" or fields_of(db, 47780) != (("机箱高度", "approximately 21.4 U"),):
        raise RuntimeError("47780")
    if db.get(DeviceSpecProduct, 47770).model != "T4000" or fields_of(db, 47770) != (("机箱高度", "approximately 21.4 U"),):
        raise RuntimeError("47770")
    if fields_of(db, 47769) != (("端口", "ports 0 and 1 of the built-in 10-Gigabit Ethernet MIC"), ("机箱高度", "two rack units (U)")):
        raise RuntimeError("47769")
    if fields_of(db, 47777) != (("端口", "1个10/100Mbps WAN口，4个10/100Mbps LAN口"),):
        raise RuntimeError("47777")
    for spec_id in range(47764, 47781):
        if db.get(DeviceSpecProduct, spec_id) is None:
            raise RuntimeError(spec_id)
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    if unmapped(db) != 5694:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47780, True):
        raise RuntimeError("sequence")
    frozen = {spec_id: (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) for spec_id in range(47745, 47781)}
    for standard_id in HELD + STAY_MISS:
        if one(db, standard_id).spec_product_id:
            raise RuntimeError(standard_id)
    for standard_id, spec_id in SKIP.items():
        item = one(db, standard_id)
        if item.spec_product_id != spec_id or item.rack_units != SKIP_RACK.get(standard_id):
            raise RuntimeError((standard_id, item.spec_product_id, item.rack_units))
    mapped_in_window = db.execute(text(
        "SELECT standard_id, spec_product_id, rack_units FROM network_device "
        "WHERE standard_id >= 'NET-12733' AND standard_id <= 'NET-12842' AND spec_product_id IS NOT NULL "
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
    if new_ids != [47781]:
        raise RuntimeError(new_ids)
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9] or item.rack_units != old[10]:
            raise RuntimeError(row["standard_id"])
        if item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if item.spec_product_id != 47781 or item.spec_summary != row["summary"] or item.rack_units is not None:
                raise RuntimeError(row["standard_id"])
        elif item.spec_product_id or item.spec_summary != old[3]:
            raise RuntimeError(row["standard_id"])
    for standard_id, snapshot in before.items():
        if standard_id == "NET-12804":
            continue
        if device_snapshot(one(db, standard_id)) != snapshot:
            raise RuntimeError(standard_id)
    if {row.standard_id: row.rack_units for row in db.query(NetworkDevice).all()} != rack_before:
        raise RuntimeError("racks")
    for spec_id, snapshot in frozen.items():
        if (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) != snapshot:
            raise RuntimeError(spec_id)
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    if unmapped(db) != 5693:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47781, True):
        raise RuntimeError("sequence")
    after_mapped = db.execute(text(
        "SELECT standard_id, spec_product_id, rack_units FROM network_device "
        "WHERE standard_id >= 'NET-12733' AND standard_id <= 'NET-12842' AND spec_product_id IS NOT NULL "
        "AND standard_id <> 'NET-12804' ORDER BY standard_id"
    )).all()
    if after_mapped != mapped_in_window:
        raise RuntimeError("skip changed")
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
    if detail.cell(7518, 2).value != "NET-12732" or detail.cell(7518, 4).value != "RS-8902-AC" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if detail.cell(7486, 2).value != "NET-12250" or detail.cell(7486, 5).value != "完全匹配":
        raise SystemExit("T1600被改")
    if last_filled(pending) != 576 or last_filled(third_sheet) != 714 or alias.max_row != 40 or last_filled(params) != 9894:
        raise SystemExit(f"附表边界不对 {last_filled(pending)} {last_filled(params)}")
    if params.cell(9894, 2).value != "NET-12250":
        raise SystemExit("param tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (7486, 7518)}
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
        if row["disposition"] == "待核":
            pending_row += 1
            for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending, pending_row, col, value)
    for row_index, old in kept.items():
        if [detail.cell(row_index, col).value for col in range(1, 17)] != old:
            raise SystemExit(f"已有行被改 {row_index}")
    if detail.cell(7518, 2).value != "NET-12732" or detail.cell(7519, 2).value != "NET-12733" or detail.cell(7568, 2).value != "NET-12842" or detail.cell(7569, 2).value:
        raise SystemExit("追加不对")
    if last_filled(pending) != 579 or pending.cell(577, 2).value != "NET-12840" or pending.cell(579, 2).value != "NET-12842":
        raise SystemExit(f"pending {last_filled(pending)}")
    if last_filled(params) != 9895 or params.cell(9895, 2).value != "NET-12804" or params.cell(9895, 8).value != "1U":
        raise SystemExit(f"params {last_filled(params)}")
    if last_filled(third_sheet) != 714 or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P7568"
    params.auto_filter.ref = "A1:H9895"
    pending.auto_filter.ref = "A1:F579"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 1，系列级参数 0，三方 0，仍未找到 46，待核 3，并入别名 0。口数只抄标题正好是这一款的那一栏。后缀和已有规格没有互并，已有机架高度没有改。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 1, 0, 0, 46, 3, 0)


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
