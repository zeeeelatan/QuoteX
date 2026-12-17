"""追加这 50 条。已写入的规格、空号和待核行不改。"""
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
BATCH = "网络规格补采20261217-b116"
START = 5669
NG = "网捷/NETGEAR"
SW = "网神/SECWORLD"
LS = "网御星云/Leadsec"
ND = "网卓/NetzDc"
WP = "威普/WeiPu"
WO = "维盟/WayOS"
DCN = "神州数码/DCN"
CEN = "盛科/Centec"
BIL = "盛永达/Billion"
SHI = "仕/SHI"
ZOL = "中关村在线"
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"
PDFS = {
}

FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 47251))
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
)
NE = ("NET-04754", "NET-04755", "NET-04756", "NET-04757")


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def exact(standard_id, model, url, summary, basis, fields, brand, site, pdf=None):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "完全匹配",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": pdf,
        "level": "A", "channel": "官网", "method": "官网文档/型号精确匹配",
        "note": "只抄标题正好是这一款的那一列或订货行。", "confidence": "高",
        "source_kind": "官网", "source_name": site, "site": site,
    }


def third(standard_id, model, url, summary, basis, fields, brand=DCN, source=ZOL):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "三方",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": None,
        "level": "C", "channel": "三方", "method": "三方参数页/型号精确匹配",
        "note": "标题与型号一致，低置信度。", "confidence": "低",
        "source_kind": "三方", "source_name": source, "site": source,
    }


def miss(standard_id, model, url, basis, brand=DCN):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "仍未找到",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def review(standard_id, model, url, basis, brand=DCN):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "待核",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def gone(standard_id, model, extra, brand=DCN, who="神州数码官网检索"):
    basis = (
        f"{who}没有打开 {model} 的规格页。没有互抄，括号、版本号、空格和后缀没有去掉，也没有从型号里的数字猜口数。{extra}"
        + MISS
    )
    return miss(standard_id, model, zol(model), basis, brand)


ROWS = [
    gone("NET-09011", "Leadsec-ADC600-N6260", "没有打开这一款自己的规格栏，没有抄ADC600-N6280。", LS, "网御星云官网检索"),
    gone("NET-09012", "Leadsec-ADC600-N6280", "没有并进Leadsec-ADC600-N6260。", LS, "网御星云官网检索"),
    gone("NET-09013", "Leadsec-ADC601－BJ", "全角横线留着，没有改成半角。", LS, "网御星云官网检索"),
    gone("NET-09014", "Leadsec-ADC606", "没有抄其他ADC。", LS, "网御星云官网检索"),
    gone("NET-09015", "Leadsec-ADC800", "没有并进Leadsec-ADC800-N8280。", LS, "网御星云官网检索"),
    gone("NET-09016", "Leadsec-ADC800-N8280", "没有并进Leadsec-ADC800。", LS, "网御星云官网检索"),
    gone("NET-09017", "Leadsec-ADC900", "没有抄Leadsec-ADC910。", LS, "网御星云官网检索"),
    gone("NET-09018", "Leadsec-ADC910", "没有抄Leadsec-ADC900。", LS, "网御星云官网检索"),
    gone("NET-09019", "Leadsec-ADC-CLOUD-V2", "V2留着，没有并进V4或V8。", LS, "网御星云官网检索"),
    gone("NET-09020", "Leadsec-ADC-CLOUD-V4", "V4留着，没有并进V2。", LS, "网御星云官网检索"),
    gone("NET-09021", "Leadsec-ADC-CLOUD-V8", "V8留着，没有并进V4。", LS, "网御星云官网检索"),
    gone("NET-09022", "LeadsecAP600-H", "H留着，没有并进其他AP600。", LS, "网御星云官网检索"),
    gone("NET-09023", "LeadsecAP600-I", "I留着，没有并进LeadsecAP600-H。", LS, "网御星云官网检索"),
    gone("NET-09024", "LeadsecAP600-OH", "OH留着，没有并进LeadsecAP600-OI。", LS, "网御星云官网检索"),
    gone("NET-09025", "LeadsecAP600-OI", "OI留着，没有并进LeadsecAP600-OH。", LS, "网御星云官网检索"),
    gone("NET-09026", "LeadsecAP600-W", "W留着，没有并进其他AP600。", LS, "网御星云官网检索"),
    gone("NET-09027", "LeadsecAP800-I", "没有并进LeadsecAP600-I。", LS, "网御星云官网检索"),
    gone("NET-09028", "LeadsecAP800-OI", "没有并进LeadsecAP600-OI。", LS, "网御星云官网检索"),
    gone("NET-09029", "LeadsecAP800-Q", "Q留着，没有并进其他AP800。", LS, "网御星云官网检索"),
    gone("NET-09030", "S1800-26G-2SFP", "打开的手册型号是S1800-26G-2F，不是S1800-26G-2SFP，没有写入，也没有从26猜口数。", ND, "网卓官网检索"),
    gone("NET-09033", "TDMX-2000", "打开的页面型号是TDMX-2000的子型号，不是整串TDMX-2000，没有写入。", WP, "威普官网检索"),
    exact("NET-09037", "FBM-1000G", "https://www.wayos.com/zhiqixilie/2307.html",
          "4*WAN/1*LAN,10/100/1000Mbps RJ45端口",
          "维盟产品页型号格是FBM-1000G。网络端口是4*WAN/1*LAN,10/100/1000Mbps RJ45端口。正文4个广域网和这4个WAN一致。USB不是业务口。19寸没有写成U。没有并进FBM-1000V。",
          [("接口", "端口", "4*WAN/1*LAN,10/100/1000Mbps RJ45端口")],
          WO, "WayOS"),
    third("NET-09038", "FBM-1000V", "https://detail.zol.com.cn/1146/1145458/param.shtml",
          "广域网接口2个，局域网接口3个，传输速率10/100/1000Mbps",
          "中关村参数页标题是WayOS FBM-1000V。广域网接口2个，局域网接口3个，传输速率10/100/1000Mbps。可同时接入2条和2WAN/3LAN对得上。电源功率24W没有当成整机功耗。44mm没有写成U。没有并进FBM-1000G。",
          [("接口", "端口", "广域网接口2个，局域网接口3个，传输速率10/100/1000Mbps")],
          WO),
    third("NET-09039", "FBM-1021V(A2)", "https://detail.zol.com.cn/1167/1166643/param.shtml",
          "广域网接口4个，局域网接口1个",
          "中关村参数页标题是WayOS FBM-1021V(A2)，括号留着。广域网接口4个，局域网接口1个。传输速率是暂无数据，没有补速率。USB不是业务口。19寸没有写成U。官网规格表型号是FBM-1021V，没有抄那一格。",
          [("接口", "端口", "广域网接口4个，局域网接口1个")],
          WO),
    exact("NET-09040", "FBM-1051V", "https://wayos.com/product/qiyezuwang/luyouwangguan/zhiqixilie/2245.html",
          "4WAN/1LAN,100/1000Mbps自适应RJ45端口",
          "维盟产品页型号格是FBM-1051V。网络端口是4WAN/1LAN,100/1000Mbps自适应RJ45端口，没有加成10/100/1000。正文4个广域网和这4个WAN一致。USB不是业务口。19寸没有写成U。",
          [("接口", "端口", "4WAN/1LAN,100/1000Mbps自适应RJ45端口")],
          WO, "WayOS"),
    exact("NET-09041", "FBM-1061V", "https://www.wayos.com/zhiqixilie/2258.html",
          "4WAN/1LAN,100/1000Mbps自适应RJ45端口",
          "维盟产品页型号格是FBM-1061V。网络端口是4WAN/1LAN,100/1000Mbps自适应RJ45端口，没有加成10/100/1000。正文4个广域网和这4个WAN一致。USB不是业务口。没有抄FBM-1051V。",
          [("接口", "端口", "4WAN/1LAN,100/1000Mbps自适应RJ45端口")],
          WO, "WayOS"),
    exact("NET-09042", "FBM-1081V", "https://wayos.com/zhixiangxilie/2260.html",
          "6个千兆电口",
          "维盟产品页型号格是FBM-1081V。网络端口是6个千兆电口。多WAN接入另写可同时接入5条外网，不是同一栏。USB和Console不是业务口。扩展至100没有写成固定口。19寸没有写成U。",
          [("接口", "端口", "6个千兆电口")],
          WO, "WayOS"),
    review("NET-09043", "FBM-1900", "https://detail.zol.com.cn/1146/1145455/param.shtml",
           "中关村参数页标题是WayOS FBM-1900。广域网接口写4个，局域网接口写1个，其它性能写可同时接入2条并转换为2WAN/3LAN，口数对不上，整条没有写入。电源功率没有当成整机功耗。44mm没有写成U。", WO),
    exact("NET-09044", "FBM-220G", "https://www.wayos.com/zhiqixilie/2222.html",
          "4*WAN/1*LAN,10/100/1000Mbps RJ45端口",
          "维盟产品页型号格是FBM-220G。网络端口是4*WAN/1*LAN,10/100/1000Mbps RJ45端口。正文4个广域网和这4个WAN一致。USB不是业务口。7寸没有写成U。没有并进FBM-220W。",
          [("接口", "端口", "4*WAN/1*LAN,10/100/1000Mbps RJ45端口")],
          WO, "WayOS"),
    review("NET-09045", "FBM-220W", "https://detail.zol.com.cn/382/381754/param.shtml",
           "中关村参数页标题是WayOS FBM-220W。网络接口写1或2个10/100Mbps WAN口和4或3个10/100Mbps LAN口，其它性能又写可同时接入4条，同一栏两个数字，整条没有写入。没有加成10/100/1000。无线速率没有写成网口。没有并进FBM-220G。", WO),
    exact("NET-09046", "FBM-2500V", "https://www.wayos.com/zhixiangxilie/2262.html",
          "8个千兆电口，2个万兆光口",
          "维盟产品页型号格是FBM-2500V。网络端口是8个千兆电口，2个万兆光口。多WAN接入另写可同时接入9条外网，不是同一栏。USB和Console不是业务口。19寸没有写成U。",
          [("接口", "端口", "8个千兆电口，2个万兆光口")],
          WO, "WayOS"),
    review("NET-09047", "FBM-260W", "https://detail.zol.com.cn/1146/1145451/param.shtml",
           "中关村参数页标题是WayOS FBM-260W。广域网接口写4个，局域网接口写1个，其它性能写可同时接入2条并转换为2WAN/3LAN，口数对不上，整条没有写入。传输速率10/100没有加成。电源功率没有当成整机功耗。", WO),
    third("NET-09048", "FBM-290W", "https://detail.zol.com.cn/1167/1166644/param.shtml",
          "广域网接口4个，局域网接口1个",
          "中关村参数页标题是WayOS FBM-290W。广域网接口4个，局域网接口1个。传输速率是暂无数据，没有补速率。电源功率和12V输出没有当成整机功耗。没有抄FBM-296W。",
          [("接口", "端口", "广域网接口4个，局域网接口1个")],
          WO),
    third("NET-09049", "FBM-296W", "https://detail.zol.com.cn/1282/1281740/param.shtml",
          "3个10/100/1000Mbps WAN口，1个10/100/1000Mbps LAN口",
          "中关村参数页标题是WayOS FBM-296W。网络接口是3个10/100/1000Mbps WAN口，1个10/100/1000Mbps LAN口。1750Mbps是无线速率，没有写成网口。USB不是业务口。",
          [("接口", "端口", "3个10/100/1000Mbps WAN口，1个10/100/1000Mbps LAN口")],
          WO),
    gone("NET-09050", "FBM-330W", "没有打开标题正好是FBM-330W的规格栏。", WO, "维盟官网检索"),
    gone("NET-09051", "FBM-541G", "官网新闻没有写出这一款的口数。", WO, "维盟官网检索"),
    review("NET-09052", "FBM-568", "https://detail.zol.com.cn/401/400312/param.shtml",
           "中关村参数页标题是WayOS FBM-568。广域网接口写4个，局域网接口写1个，端口切换又写可转换为4WAN/1LAN或1WAN/4LAN，口数对不上，整条没有写入。没有抄FBM-568G。传输速率10/100没有加成。电源功率没有当成整机功耗。", WO),
    gone("NET-09054", "FBM-6001W", "没有从型号猜口数。", WO, "维盟官网检索"),
    gone("NET-09055", "GQR-6200", "没有抄GQR-6400、GQR-8200或GQR-8400。", WO, "维盟官网检索"),
    gone("NET-09056", "GQR-6400", "没有抄GQR-6200。", WO, "维盟官网检索"),
    gone("NET-09057", "GQR-8200", "没有抄GQR-8400。", WO, "维盟官网检索"),
    gone("NET-09058", "GQR-8400", "没有抄GQR-8200。", WO, "维盟官网检索"),
    gone("NET-09059", "IBR-690", "打开的产品页型号是IBR-690G，不是IBR-690，没有写入。", WO, "维盟官网检索"),
    review("NET-09060", "IVM-80", "https://detail.zol.com.cn/382/381706/param.shtml",
           "中关村参数页标题是WayOS IVM-80。广域网接口写5-1个，局域网接口写1-5个，正文又写四WAN，同一栏两个数字，整条没有写入。USB不是业务口。19寸没有写成U。电源功率没有当成整机功耗。", WO),
    third("NET-09061", "LQ-05", "https://detail.zol.com.cn/1159/1158904/param.shtml",
          "广域网接口4个，局域网接口4个，传输速率10/100/1000Mbps",
          "中关村参数页标题是WayOS LQ-05，连字符留着。广域网接口4个，局域网接口4个，传输速率10/100/1000Mbps。最多4条外线和广域网4个一致。AP承载量不是网口。电源功率没有当成整机功耗。44cm没有写成U。官网规格表写成LQ05，那一格没有写入。没有抄LQ-06。",
          [("接口", "端口", "广域网接口4个，局域网接口4个，传输速率10/100/1000Mbps")],
          WO),
    third("NET-09062", "LQ-06", "https://detail.zol.com.cn/1159/1158905/param.shtml",
          "广域网接口4个，局域网接口4个，传输速率10/100/1000Mbps",
          "中关村参数页标题是WayOS LQ-06。这一页自己写广域网接口4个，局域网接口4个，传输速率10/100/1000Mbps，带机数270台。最多4条外线和广域网4个一致。AP承载量不是网口。电源功率没有当成整机功耗。44cm没有写成U。没有抄LQ-05。",
          [("接口", "端口", "广域网接口4个，局域网接口4个，传输速率10/100/1000Mbps")],
          WO),
    third("NET-09063", "LQ-08", "https://detail.zol.com.cn/1159/1158901/param.shtml",
          "广域网接口4个，局域网接口4个，传输速率10/100/1000Mbps",
          "中关村参数页标题是WayOS LQ-08。这一页自己写广域网接口4个，局域网接口4个，传输速率10/100/1000Mbps，带机数370台。最多4条外线和广域网4个一致。AP承载量不是网口。电源功率没有当成整机功耗。44cm没有写成U。没有抄LQ-06。",
          [("接口", "端口", "广域网接口4个，局域网接口4个，传输速率10/100/1000Mbps")],
          WO),
    review("NET-09064", "S-100", "https://detail.zol.com.cn/382/381703/param.shtml",
           "中关村参数页标题是WayOS S-100。广域网接口写5-1个，局域网接口写1-5个，同一栏两个数字，整条没有写入。正文提到S6，没有并进S6。电源功率没有当成整机功耗。44mm没有写成U。", WO),
    gone("NET-09065", "S6", "没有并进S-100。", WO, "维盟官网检索"),
    review("NET-09066", "WAM-100W", "https://detail.zol.com.cn/382/381029/param.shtml",
           "中关村参数页标题是WayOS WAM-100W。网络接口写1或2个10/100Mbps WAN口和4或3个10/100Mbps LAN口，其它性能又写可同时接入4条，同一栏两个数字，整条没有写入。没有加成10/100/1000。无线速率没有写成网口。", WO),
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
    if counts != {"完全匹配": 6, "仍未找到": 30, "待核": 7, "三方": 7}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 13:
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
            with urllib.request.urlopen(request, timeout=180) as response, target.open("wb") as handle:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47250:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47250).model != "XS716T":
        raise RuntimeError("47250")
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
    if unmapped(db) != 6212:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47250, True):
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
    if new_ids != list(range(47251, 47264)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47251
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
    if unmapped(db) != 6199:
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
    if detail.cell(5668, 2).value != "NET-09010" or detail.cell(5668, 4).value != "Leadsec-ADC600-N6220" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if detail.cell(5432, 2).value != "NET-08699" or detail.cell(5432, 4).value != "YT100" or detail.cell(5432, 6).value != "YT100" or detail.cell(5432, 5).value != "仍未找到":
        raise SystemExit("YT100")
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
    if pending.cell(310, 2).value != "NET-08855" or pending.cell(309, 2).value != "NET-08840" or pending.cell(308, 2).value != "NET-08781" or pending.max_row != 310 or third_sheet.max_row != 636 or alias.max_row != 40 or params.max_row != 8989:
        raise SystemExit(f"附表边界不对 {pending.max_row} {params.max_row} {third_sheet.max_row}")
    if params.cell(8989, 2).value != "NET-08990" or third_sheet.cell(636, 2).value != "NET-08894":
        raise SystemExit("params tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (4674, 4678, 4725, 4761, 4776, 4870, 5218, 5336, 5368)}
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
            if row["disposition"] == "三方":
                third_row = third_sheet.max_row + 1
                for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["source_name"], row["url"], "低", row["basis"]], 1):
                    _put(third_sheet, third_row, col, value)
        if row["disposition"] == "待核":
            pending_row = pending.max_row + 1
            for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending, pending_row, col, value)
    for row_index, old in kept.items():
        if [detail.cell(row_index, col).value for col in range(1, 17)] != old:
            raise SystemExit(f"已有行被改 {row_index}")
    if detail.cell(5432, 4).value != "YT100" or detail.cell(5432, 6).value != "YT100" or detail.cell(5432, 5).value != "仍未找到":
        raise SystemExit("YT100改动")
    if detail.cell(5668, 2).value != "NET-09010" or detail.cell(START, 2).value != "NET-09011" or detail.cell(5718, 2).value != "NET-09066" or detail.cell(5719, 2).value:
        raise SystemExit("追加不对")
    if detail.cell(5690, 2).value != "NET-09037" or detail.cell(5690, 5).value != "完全匹配":
        raise SystemExit("FBM-1000G")
    if detail.cell(5691, 2).value != "NET-09038" or detail.cell(5691, 5).value != "三方":
        raise SystemExit("FBM-1000V")
    if detail.cell(5692, 4).value != "FBM-1021V(A2)" or detail.cell(5692, 5).value != "三方":
        raise SystemExit("A2")
    if detail.cell(5695, 2).value != "NET-09042" or detail.cell(5695, 5).value != "完全匹配" or detail.cell(5696, 5).value != "待核":
        raise SystemExit("1081")
    if detail.cell(5697, 2).value != "NET-09044" or detail.cell(5697, 5).value != "完全匹配" or detail.cell(5699, 5).value != "完全匹配":
        raise SystemExit("220G")
    if detail.cell(5713, 2).value != "NET-09061" or detail.cell(5715, 2).value != "NET-09063" or detail.cell(5716, 5).value != "待核" or detail.cell(5718, 5).value != "待核":
        raise SystemExit("tail rows")
    if detail.cell(5524, 2).value != "NET-08840" or detail.cell(5524, 5).value != "待核":
        raise SystemExit("JNR3210")
    if detail.cell(5538, 2).value != "NET-08855" or detail.cell(5538, 5).value != "待核":
        raise SystemExit("MS510TXPP")
    if pending.max_row != 317 or pending.cell(310, 2).value != "NET-08855" or pending.cell(311, 2).value != "NET-09043" or pending.cell(317, 2).value != "NET-09066":
        raise SystemExit(f"pending {pending.max_row}")
    if params.max_row != 9002 or params.cell(8989, 2).value != "NET-08990" or params.cell(8990, 2).value != "NET-09037" or params.cell(9002, 2).value != "NET-09063":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 643 or third_sheet.cell(636, 2).value != "NET-08894" or third_sheet.cell(637, 2).value != "NET-09038" or third_sheet.cell(643, 2).value != "NET-09063" or alias.max_row != 40:
        raise SystemExit(f"third {third_sheet.max_row}")
    detail.auto_filter.ref = "A1:P5718"
    params.auto_filter.ref = "A1:H9002"
    pending.auto_filter.ref = "A1:F317"
    third_sheet.auto_filter.ref = "A1:H643"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 6，系列级参数 0，三方 7，仍未找到 30，待核 7，并入别名 0。口数只抄型号格或参数页标题正好是这一款的那一栏。同一栏两个数字的没有写入。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 6, 0, 7, 30, 7, 0)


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
