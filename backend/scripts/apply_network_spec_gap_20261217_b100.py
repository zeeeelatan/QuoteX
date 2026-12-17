"""追加这 50 条神州数码。已写入的规格、空号和待核行不改。"""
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
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import SessionLocal, engine
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct
from app.models.network_pricing import NetworkDevice

ROOT = Path(__file__).resolve().parents[2]
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_网络_20261215.xlsx"
MAIN_PDF = Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs")
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
BATCH = "网络规格补采20261217-b100"
START = 4869
BRAND = "神州数码/DCN"
ZOL = "中关村在线"
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"
PDFS = {}
FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 47038))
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
)
NE = ("NET-04754", "NET-04755", "NET-04756", "NET-04757")


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def third(standard_id, model, url, summary, basis, fields):
    return {
        "standard_id": standard_id, "model": model, "brand": BRAND, "disposition": "三方",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": None,
        "level": "C", "channel": "三方", "method": "三方参数页/型号精确匹配",
        "note": "标题与型号一致，低置信度。", "confidence": "低",
        "source_kind": "三方", "source_name": ZOL, "site": ZOL,
    }


def miss(standard_id, model, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": BRAND, "disposition": "仍未找到",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def review(standard_id, model, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": BRAND, "disposition": "待核",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def gone(standard_id, model, extra):
    basis = (
        f"神州数码官网检索没有打开 {model} 的规格页。没有互抄，加号、括号、POE、版本号和空格没有去掉，也没有从型号里的数字猜口数。{extra}"
        + MISS
    )
    return miss(standard_id, model, zol(model), basis)


ROWS = [
    gone("NET-06802", "DCS-1026", "中关村有 DCS-1026+，不是这一款。加号没有补上，没有抄它的24个10/100和4.8Gbps。"),
    third("NET-06803", "DCS-1026+", "https://detail.zol.com.cn/248/247635/param.shtml",
          "24个10/100BASE-T端口，2个千兆铜缆端口；背板带宽4.8Gbps",
          "中关村参数页标题是 DCN DCS-1026+。端口数量是26个，和24个10/100BASE-T加2个千兆铜缆一致。10/100没有加成10/100/1000。"
          "背板带宽4.8Gbps。加号留着，没有抄 DCS-1024+(R2) 的24个10/100，也没有抄 DCS-1024G+。电源功率10W没有当成整机功耗。机架高度栏仍空。",
          [("接口", "端口", "24个10/100BASE-T端口，2个千兆铜缆端口"), ("性能", "背板带宽", "4.8Gbps")]),
    gone("NET-06804", "DCS-1026S", "S留着，没有抄 DCS-1026+。"),
    gone("NET-06805", "DCS-1026VCS", "VCS留着，没有抄 DCS-1026+。"),
    third("NET-06806", "DCS-1064(R2)", "https://detail.zol.com.cn/248/247638/param.shtml",
          "48个10/100Mbps端口，2个千兆端口；背板带宽13.6Gbps；包转发率12Mpps",
          "中关村参数页标题是 DCN DCS-1064(R2)。端口数量是50个，和48个10/100Mbps加2个千兆端口一致。10/100没有加成10/100/1000。"
          "背板带宽13.6Gbps，包转发率12Mpps。括号和R2留着，没有抄 DCRS-1064(V5.0) 或 DCRS-1064(V7.0)。机架高度栏仍空。",
          [("接口", "端口", "48个10/100Mbps端口，2个千兆端口"), ("性能", "背板带宽", "13.6Gbps"), ("性能", "包转发率", "12Mpps")]),
    gone("NET-06807", "DCS-2008A", "A留着，没有抄 DCS-2008E。"),
    gone("NET-06808", "DCS-2008E", "E留着，没有抄 DCS-2008A。"),
    gone("NET-06809", "DCS-2016A", "A留着，没有抄 DCS-2017。"),
    third("NET-06810", "DCS-2017", "https://detail.zol.com.cn/54/53749/param.shtml",
          "端口数量16个",
          "中关村参数页标题是 DCN DCS-2017。端口描述没有单独一栏，端口数量这一栏是16个，按这一栏写入。这一页没有写背板带宽。"
          "没有从型号猜口数，也没有抄 DCS-1016D 的16和3.2Gbps。E没有补上。机架高度栏仍空。",
          [("接口", "端口", "16个")]),
    gone("NET-06811", "DCS-2017E", "E留着，没有抄 DCS-2017 的16个。"),
    gone("NET-06812", "DCS-2026E", "E留着。中关村有 DCS-2026，不是 DCS-2026E。"),
    gone("NET-06813", "DCS-2026-E(V2)", "连字符、括号和V2留着，没有抄 DCS-2026E。"),
    gone("NET-06814", "DCS-3026C", "C留着，没有从26猜口数。"),
    third("NET-06815", "DCS-3526", "https://detail.zol.com.cn/65/64775/param.shtml",
          "端口数量24；背板带宽17.6",
          "中关村参数页标题是 DCN DCS-3526。端口描述没有单独一栏，端口数量这一栏是24，按这一栏写入。背板带宽这一格原文是17.6，没有补单位。"
          "没有从型号里的26猜口数，也没有抄 DCS-3526-B 或 DCS-3526-C。机架高度栏仍空。",
          [("接口", "端口", "24"), ("性能", "背板带宽", "17.6")]),
    gone("NET-06816", "DCS-3526-B", "B留着，没有抄 DCS-3526 的24和17.6。"),
    gone("NET-06817", "DCS-3526-C", "C留着，没有抄 DCS-3526。"),
    gone("NET-06818", "DCS-3526-C(V2)", "括号和V2留着，没有抄 DCS-3526-C。"),
    third("NET-06819", "DCS-3600-26C", "https://detail.zol.com.cn/174/173012/param.shtml",
          "24个10/100M端口，2个千兆/百兆Combo接口；背板带宽32Gbps；包转发率6.6Mpps",
          "中关村参数页标题是 DCN DCS-3600-26C。端口数量是26个，和24个10/100M加2个Combo一致。Combo没有再另算。10/100没有加成10/100/1000。"
          "背板带宽32Gbps，包转发率6.6Mpps。没有抄带R3的那一款的描述，也没有抄 DCS-3600-52C。电源功率最大18W没有当成整机功耗。机架高度栏仍空。",
          [("接口", "端口", "24个10/100M端口，2个千兆/百兆Combo接口"), ("性能", "背板带宽", "32Gbps"), ("性能", "包转发率", "6.6Mpps")]),
    third("NET-06820", "DCS-3600-26C(R3)", "https://detail.zol.com.cn/248/247651/param.shtml",
          "端口数量26个；背板带宽32Gbps；包转发率6.6Mpps",
          "中关村参数页标题是 DCN DCS-3600-26C(R3)。端口描述没有单独一栏，端口数量这一栏是26个，按这一栏写入。背板带宽32Gbps，包转发率6.6Mpps。"
          "括号和R3留着。没有把不带R3那一款的Combo描述抄过来。电源功率最大18W没有当成整机功耗。机架高度栏仍空。",
          [("接口", "端口", "26个"), ("性能", "背板带宽", "32Gbps"), ("性能", "包转发率", "6.6Mpps")]),
    third("NET-06821", "DCS-3600-52C", "https://detail.zol.com.cn/248/247648/param.shtml",
          "48个10/100M端口，4个千兆/百兆Combo接口；背板带宽32Gbps；包转发率13.2Mpps",
          "中关村参数页标题是 DCN DCS-3600-52C。端口数量是52个，和48个10/100M加4个Combo一致。Combo没有再另算。10/100没有加成10/100/1000。"
          "背板带宽32Gbps，包转发率13.2Mpps。没有抄 DCS-3600-26C 的6.6Mpps。电源功率最大18W没有当成整机功耗。机架高度栏仍空。",
          [("接口", "端口", "48个10/100M端口，4个千兆/百兆Combo接口"), ("性能", "背板带宽", "32Gbps"), ("性能", "包转发率", "13.2Mpps")]),
    third("NET-06822", "DCS-3628S", "https://detail.zol.com.cn/54/53719/param.shtml",
          "端口数量24；背板带宽18Gbps",
          "中关村参数页标题是 DCN DCS-3628S。端口描述没有单独一栏，端口数量这一栏是24，按这一栏写入。背板带宽18Gbps。"
          "没有从型号里的28猜口数。S留着。机架高度栏仍空。",
          [("接口", "端口", "24"), ("性能", "背板带宽", "18Gbps")]),
    miss("NET-06823", "DCS-3726B", "https://detail.zol.com.cn/54/53756/param.shtml",
         "中关村参数页标题是 DCN DCS-3726B。没有端口数量，也没有端口描述。传输速率没有写成网口。没有从26猜口数。440×324×43毫米没有写成1U。没有抄 DCS-3726S。"),
    third("NET-06824", "DCS-3750", "https://detail.zol.com.cn/65/64773/param.shtml",
          "端口数量48；背板带宽27.8Gbps",
          "中关村参数页标题是 DCN DCS-3750。端口描述没有单独一栏，端口数量这一栏是48，按这一栏写入。背板带宽27.8Gbps。没有从型号猜口数。机架高度栏仍空。",
          [("接口", "端口", "48"), ("性能", "背板带宽", "27.8Gbps")]),
    gone("NET-06825", "DCS-3926S", "S留着，没有抄带V2或V3的型号。"),
    gone("NET-06826", "DCS-3926S(V2)", "括号和V2留着，没有抄 DCS-3926S。"),
    gone("NET-06827", "DCS-3926S(V3)", "括号和V3留着，没有抄带1GC、1GT或1SFP的型号。"),
    gone("NET-06828", "DCS-3926S(V3)-1GC", "1GC留着，没有抄 1GT 或 1SFP。"),
    gone("NET-06829", "DCS-3926S(V3)-1GT", "1GT留着，没有抄 1GC。"),
    gone("NET-06830", "DCS-3926S(V3)-1SFP", "1SFP留着，没有抄 1GC 或 1GT。"),
    gone("NET-06831", "DCS-3950-26C", "没有从26猜口数，也没有抄 DCS-3950-28CT-POE。"),
    gone("NET-06832", "DCS-3950-28CT", "没有抄 DCS-3950-28CT-POE。POE没有补上。"),
    third("NET-06833", "DCS-3950-28CT-POE", "https://detail.zol.com.cn/328/327150/param.shtml",
          "24个10/100M端口（PoE），2个千兆SFP光/电/堆叠复用口，2个千兆电/堆叠复用口；背板带宽48Gbps；包转发率9.6Mpps",
          "中关村参数页标题是 DCN DCS-3950-28CT-POE。端口数量是28个，和24个10/100M加4个复用口一致。复用口没有再另算。10/100没有加成10/100/1000。"
          "背板带宽48Gbps，包转发率9.6Mpps。POE留着，没有改成PoE，也没有抄不带POE的 DCS-3950-28CT。机架高度栏仍空。",
          [("接口", "端口", "24个10/100M端口（PoE），2个千兆SFP光/电/堆叠复用口，2个千兆电/堆叠复用口"), ("性能", "背板带宽", "48Gbps"), ("性能", "包转发率", "9.6Mpps")]),
    gone("NET-06834", "DCS-3950-52C", "没有从52猜口数，也没有抄 DCS-3950-28CT-POE。"),
    gone("NET-06835", "DCS-3950-52CT", "没有抄 DCS-3950-52C。"),
    gone("NET-06836", "DCS-3950S", "S留着，没有抄 DCS-3950-26C。"),
    gone("NET-06837", "DCS 4500T", "中间是空格，不是连字符。没有并进 DCS-4500-24T，也没有抄 DCS-4500-26T。"),
    review("NET-06838", "DCS-4500-24T", "https://detail.zol.com.cn/174/173013/param.shtml",
           "中关村参数页标题是 DCN DCS-4500-24T。端口数量是24个，端口描述是24个10/100/1000Base-T自适应以太网端口和4个可选SFP光口。"
           "端口数量和端口描述对不上，整条待核，没有写入。同页对比区里其他型号的口数没有抄。没有抄已经有规格的 DCS-4500-26T。"),
    gone("NET-06840", "DCS-4500-26T-PoE", "后缀是PoE，没有改成POE。没有抄已经有规格的 DCS-4500-26T，也没有抄 DCS-4500-24T。"),
    third("NET-06841", "DCS-4500-28T", "https://detail.zol.com.cn/344/343110/param.shtml",
          "24个10/100/1000M端口，2个千兆Combo端口，2个千兆SFP口；背板带宽208Gbps；包转发率84Mbps",
          "中关村参数页标题是 DCN DCS-4500-28T。端口数量是28个，和24个电口、2个Combo、2个SFP一致。Combo没有再另算。"
          "背板带宽208Gbps，包转发率这一格原文是84Mbps。没有抄 DCS-4500-26T，也没有抄同页对比区里其他型号。电源功率42W没有当成整机功耗。机架高度栏仍空。",
          [("接口", "端口", "24个10/100/1000M端口，2个千兆Combo端口，2个千兆SFP口"), ("性能", "背板带宽", "208Gbps"), ("性能", "包转发率", "84Mbps")]),
    gone("NET-06842", "DCS-4500-48T", "没有抄 DCS-4500-28T，也没有抄 DCS-4500-50T。"),
    third("NET-06843", "DCS-4500-50T", "https://detail.zol.com.cn/248/247925/param.shtml",
          "端口数量50个；包转发率75Mpps",
          "中关村参数页标题是 DCN DCS-4500-50T。端口描述没有单独一栏，这一页也没有写背板带宽。端口数量这一栏是50个，按这一栏写入。包转发率75Mpps。"
          "同页对比区里其他型号的口数没有抄。没有抄 DCS-4500-26T，也没有抄 ES450-50T。电源功率58.4W没有当成整机功耗。机架高度栏仍空。",
          [("接口", "端口", "50个"), ("性能", "包转发率", "75Mpps")]),
    gone("NET-06844", "DCS-4500-52T", "没有抄 DCS-4500-50T 的50个和75Mpps。"),
    gone("NET-06845", "DCRS-5200-28", "没有从28猜口数，也没有抄 DCRS-5200-52。"),
    gone("NET-06846", "DCRS-5200-52", "没有从52猜口数，也没有抄 DCRS-5200-28。"),
    gone("NET-06847", "DCRS-5512G", "没有抄 DCRS-5512GC。C没有补上。"),
    third("NET-06848", "DCRS-5512GC", "https://detail.zol.com.cn/66/65549/param.shtml",
          "端口数量12；背板带宽36",
          "中关村参数页标题是 DCN DCRS-5512GC。端口描述没有单独一栏，端口数量这一栏是12，按这一栏写入。背板带宽这一格原文是36，没有补单位。"
          "C留着，没有抄不带C的 DCRS-5512G。没有从型号猜口数。业务插槽没有写成固定口。机架高度栏仍空。",
          [("接口", "端口", "12"), ("性能", "背板带宽", "36")]),
    third("NET-06849", "DCRS-5526S", "https://detail.zol.com.cn/66/65548/param.shtml",
          "端口数量24；背板带宽18",
          "中关村参数页标题是 DCN DCRS-5526S。端口描述没有单独一栏，端口数量这一栏是24，按这一栏写入。背板带宽这一格原文是18，没有补单位。"
          "没有从型号里的26猜口数。S留着，没有抄 DCRS-5526S(V2) 或 DCRS-5526S(V3)。机架高度栏仍空。",
          [("接口", "端口", "24"), ("性能", "背板带宽", "18")]),
    gone("NET-06850", "DCRS-5526S(V2)", "括号和V2留着，没有抄 DCRS-5526S 的24和18。"),
    gone("NET-06851", "DCRS-5526S(V3)", "括号和V3留着，没有抄 DCRS-5526S(V2)。"),
    gone("NET-06852", "DCRS-5624GX", "GX留着，没有从24猜口数。"),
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
        if row["disposition"] == "待核" and row["fields"]:
            raise RuntimeError(row["standard_id"])
    if len(ROWS) != 50 or len(seen) != len(set(seen)):
        raise RuntimeError((len(ROWS), len(set(seen))))
    if counts != {"三方": 14, "仍未找到": 35, "待核": 1}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 33:
        raise RuntimeError(sum(len(row["fields"]) for row in ROWS))
    if any(count >= 30 for count in urls.values()):
        raise RuntimeError(max(urls, key=urls.get))


def install_pdfs() -> None:
    for relative, url in PDFS.items():
        dests = [ROOT / "data" / "device_specs" / "pdfs" / relative, MAIN_PDF / relative]
        for dest in dests:
            dest.parent.mkdir(parents=True, exist_ok=True)
        target = dests[0]
        if not target.exists() or target.stat().st_size < 1000:
            request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(request, timeout=60) as response, target.open("wb") as handle:
                shutil.copyfileobj(response, handle)
        if target.read_bytes()[:4] != b"%PDF":
            raise RuntimeError(relative)
        if dests[1].resolve() != target.resolve():
            shutil.copy2(target, dests[1])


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


def apply(db: Session) -> list[int]:
    check_lists()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47037:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47037).model != "DCS-1024G+":
        raise RuntimeError("47037")
    if db.get(DeviceSpecProduct, 47025).model != "G2124T":
        raise RuntimeError("47025")
    if one(db, "NET-06839").model != "DCS-4500-26T" or one(db, "NET-06839").spec_product_id != 44925:
        raise RuntimeError("DCS-4500-26T")
    if db.get(DeviceSpecProduct, 47024).model != "SJJ1823":
        raise RuntimeError("47024")
    if db.get(DeviceSpecProduct, 47023).model != "SG-6000-AX500":
        raise RuntimeError("47023")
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
    if unmapped(db) != 6425:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47037, True):
        raise RuntimeError(sequence)
    before = {row.standard_id: device_snapshot(row) for row in db.query(NetworkDevice).all()}
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived or item.rack_units is not None:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer))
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
    if new_ids != list(range(47038, 47052)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47038
    for row in ROWS:
        if row["fields"]:
            expected[row["standard_id"]] = cursor
            cursor += 1
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9]:
            raise RuntimeError(row["standard_id"])
        if item.rack_units is not None or item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if item.spec_product_id != expected[row["standard_id"]] or item.spec_summary != row["summary"]:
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
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    if unmapped(db) != 6411:
        raise RuntimeError(unmapped(db))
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
    if detail.cell(4868, 2).value != "NET-06801" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if detail.cell(4776, 2).value != "NET-06690" or detail.cell(4776, 5).value != "完全匹配":
        raise SystemExit("G2124T")
    if detail.cell(4761, 2).value != "NET-06675" or detail.cell(4761, 5).value != "待核":
        raise SystemExit("F1024")
    if detail.cell(4725, 2).value != "NET-06638" or detail.cell(4725, 5).value != "完全匹配":
        raise SystemExit("SJJ")
    if detail.cell(4678, 2).value != "NET-06583" or detail.cell(4678, 5).value != "完全匹配":
        raise SystemExit("AX500")
    if detail.cell(4674, 2).value != "NET-06569" or detail.cell(4674, 5).value != "待核":
        raise SystemExit("A22")
    if pending.cell(283, 2).value != "NET-06777" or pending.max_row != 283 or third_sheet.max_row != 573 or alias.max_row != 40 or params.max_row != 8643:
        raise SystemExit(f"附表边界不对 {pending.max_row} {params.max_row} {third_sheet.max_row}")
    if params.cell(8643, 2).value != "NET-06800":
        raise SystemExit("params tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (4674, 4678, 4725, 4761, 4776, 4868)}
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
            if row["disposition"] == "三方":
                third_row = third_sheet.max_row + 1
                for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], ZOL, row["url"], "低", row["basis"]], 1):
                    _put(third_sheet, third_row, col, value)
        if row["disposition"] == "待核":
            pending_row = pending.max_row + 1
            for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending, pending_row, col, value)
    for row_index, old in kept.items():
        if [detail.cell(row_index, col).value for col in range(1, 17)] != old:
            raise SystemExit(f"已有行被改 {row_index}")
    if detail.cell(4868, 2).value != "NET-06801" or detail.cell(START, 2).value != "NET-06802" or detail.cell(4918, 2).value != "NET-06852" or detail.cell(4919, 2).value:
        raise SystemExit("追加不对")
    if detail.cell(4870, 2).value != "NET-06803" or detail.cell(4870, 5).value != "三方":
        raise SystemExit("DCS-1026+")
    if pending.max_row != 284 or pending.cell(283, 2).value != "NET-06777" or pending.cell(284, 2).value != "NET-06838":
        raise SystemExit(f"pending {pending.max_row} {pending.cell(pending.max_row, 2).value}")
    if params.max_row != 8676 or params.cell(8643, 2).value != "NET-06800" or params.cell(8644, 2).value != "NET-06803" or params.cell(8676, 2).value != "NET-06849":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 587 or third_sheet.cell(574, 2).value != "NET-06803" or third_sheet.cell(587, 2).value != "NET-06849" or alias.max_row != 40:
        raise SystemExit(f"third {third_sheet.max_row}")
    detail.auto_filter.ref = "A1:P4918"
    params.auto_filter.ref = "A1:H8676"
    pending.auto_filter.ref = "A1:F284"
    third_sheet.auto_filter.ref = "A1:H587"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 0，系列级参数 0，三方 14，仍未找到 35，待核 1，并入别名 0。口数和背板只抄标题正好是这一款的参数页。DCS-4500-24T 端口数量和可选光口对不上，没有写入。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 0, 0, 14, 35, 1, 0)


def main() -> None:
    check_lists()
    install_pdfs()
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
