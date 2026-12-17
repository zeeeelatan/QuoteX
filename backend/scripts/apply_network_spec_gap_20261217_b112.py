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
BATCH = "网络规格补采20261217-b112"
START = 5469
DCN = "神州数码/DCN"
CEN = "盛科/Centec"
BIL = "盛永达/Billion"
SHI = "仕/SHI"
ZOL = "中关村在线"
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"
PDFS = {
    "network/netgear-fs728tlp-datasheet.pdf": "https://www.downloads.netgear.com/files/GDC/datasheet/en/FS526T-FS726T-FS728TLP-FS728TP-FS750T2.pdf",
    "network/netgear-gs108t-datasheet.pdf": "https://www.downloads.netgear.com/files/GDC/GS108Tv1/gs108t_26march07.pdf",
    "network/netgear-gc110-user-manual.pdf": "https://www.downloads.netgear.com/files/GDC/GC110/GC110-P-GC510P-PP_UM_EN.pdf",
    "network/netgear-gs108p-datasheet.pdf": "https://www.downloads.netgear.com/files/GDC/datasheet/en/GS108P.pdf",
    "network/netgear-gs110tp-datasheet.pdf": "https://www.downloads.netgear.com/files/GDC/datasheet/en/GS110TP.pdf",
    "network/netgear-gs510tp-datasheet.pdf": "https://www.downloads.netgear.com/files/GDC/datasheet/en/GS510TP.pdf",
    "network/netgear-gs750e-hig.pdf": "https://www.downloads.netgear.com/files/GDC/GS750E/GS750E_HIG_EN.pdf",
    "network/netgear-gss108e-user-manual.pdf": "https://www.downloads.netgear.com/files/GDC/GSS108E/GSS108E_GSS116E_GSS108EPP_UM_EN.pdf",
    "network/netgear-jfs516-datasheet.pdf": "https://www.downloads.netgear.com/files/GDC/datasheet/en/JFS516.pdf",
}
FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 47191))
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
    "NET-08575", "NET-08583", "NET-08584", "NET-08588", "NET-08591", "NET-08592", "NET-08595", "NET-08596", "NET-08597", "NET-08598", "NET-08611", "NET-08614",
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
    exact("NET-08753", "FS728TP", "https://www.downloads.netgear.com/files/GDC/datasheet/en/FS526T-FS726T-FS728TLP-FS728TP-FS750T2.pdf",
          "24 10/100Mbps ports；2 dedicated Gigabit copper ports and 2 combo copper/SFP ports",
          "网捷数据表FS728TP这一列是24个10/100口、2个独立千兆电口和2个光电复用口。规格表千兆口写4，和2加2一致，复用没有另算。PoE预算192W，整机功耗256w，是两行分开的栏。没有抄FS728TLP的100W和124w。43毫米没有写成U。",
          [("接口", "端口", "24 10/100Mbps ports；2 dedicated Gigabit copper ports and 2 combo copper/SFP ports"), ("电源", "PoE功率", "192W"), ("电源", "设备功耗", "256w")],
          "网捷/NETGEAR", "NETGEAR", "network/netgear-fs728tlp-datasheet.pdf"),
    gone("NET-08754", "FS728TS", "没有抄FS728TP。", "网捷/NETGEAR", "网捷官网检索"),
    gone("NET-08755", "FS750T", "没有并进FS750T2。", "网捷/NETGEAR", "网捷官网检索"),
    exact("NET-08756", "FS750T2", "https://www.downloads.netgear.com/files/GDC/datasheet/en/FS526T-FS726T-FS728TLP-FS728TP-FS750T2.pdf",
          "48 10/100Mbps ports；2 Gigabit combo copper/SFP ports",
          "网捷数据表FS750T2这一列是48个10/100口和2个千兆光电复用口。规格表千兆口写2，SFP也写2个复用，是同一组口，没有另算。整机功耗19.65w。这一列没有PoE。没有抄FS750T或FS728TLP。43毫米没有写成U。",
          [("接口", "端口", "48 10/100Mbps ports；2 Gigabit combo copper/SFP ports"), ("电源", "设备功耗", "19.65w")],
          "网捷/NETGEAR", "NETGEAR", "network/netgear-fs728tlp-datasheet.pdf"),
    gone("NET-08757", "FS752TS", "没有抄GS752TS。", "网捷/NETGEAR", "网捷官网检索"),
    gone("NET-08758", "FSM7326P", "没有从型号猜口数。", "网捷/NETGEAR", "网捷官网检索"),
    gone("NET-08759", "FSM7328PS", "没有抄FSM7326P。", "网捷/NETGEAR", "网捷官网检索"),
    gone("NET-08760", "FSM750S", "没有抄FS750T2。", "网捷/NETGEAR", "网捷官网检索"),
    gone("NET-08761", "GC108P", "没有并进GC108PP。", "网捷/NETGEAR", "网捷官网检索"),
    gone("NET-08762", "GC108PP", "PP留着，没有并进GC108P。", "网捷/NETGEAR", "网捷官网检索"),
    exact("NET-08763", "GC110", "https://www.downloads.netgear.com/files/GDC/GC110/GC110-P-GC510P-PP_UM_EN.pdf",
          "Eight 10/100/1000Mbps ports；Two 10G/1G SFP+ ports",
          "网捷手册规格表GC110这一行是8个10/100/1000口和2个万兆或千兆SFP+口。这一行写不支持PoE。整组交换容量和包转发率没有写在型号名后面，没有写入。通用线速没有写成这台的包转发率。没有抄GC110P。",
          [("接口", "端口", "Eight 10/100/1000Mbps ports；Two 10G/1G SFP+ ports")],
          "网捷/NETGEAR", "NETGEAR", "network/netgear-gc110-user-manual.pdf"),
    exact("NET-08764", "GC110P", "https://www.downloads.netgear.com/files/GDC/GC110/GC110-P-GC510P-PP_UM_EN.pdf",
          "Eight PoE 10/100/1000Mbps ports；Two 10G/1G SFP+ ports",
          "网捷手册规格表GC110P这一行是8个PoE的10/100/1000口和2个万兆或千兆SFP+口。PoE单口最大15.4W，总预算62W，是两列分开的栏。没有抄GC110或GC510P。",
          [("接口", "端口", "Eight PoE 10/100/1000Mbps ports；Two 10G/1G SFP+ ports"), ("电源", "PoE功率", "15.4W PoE (IEEE 802.3af)；62W")],
          "网捷/NETGEAR", "NETGEAR", "network/netgear-gc110-user-manual.pdf"),
    gone("NET-08766", "GC728XP", "XP留着，没有抄GC728X。", "网捷/NETGEAR", "网捷官网检索"),
    gone("NET-08767", "GC752X", "没有抄GC728XP。", "网捷/NETGEAR", "网捷官网检索"),
    exact("NET-08772", "GS108P", "https://www.downloads.netgear.com/files/GDC/datasheet/en/GS108P.pdf",
          "8 auto speed-sensing 10/100/1000 RJ-45 ports",
          "网捷数据表规格节标题是GS108P。端口是8个自适应10/100/1000。交换容量16Gbps。整机功耗60W，PoE功耗50W，是两行分开的栏。封面把多款叠在一起的对照表没有当依据。适配器48V没有当成整机功耗。通用线速没有写成这台的包转发率。毫米没有写成U。没有抄FS108P或GS108。",
          [("接口", "端口", "8 auto speed-sensing 10/100/1000 RJ-45 ports"), ("性能", "交换容量", "16 Gbps (non-blocking)"), ("电源", "设备功耗", "60W maximum"), ("电源", "PoE功率", "50W maximum (ports 1– 4)")],
          "网捷/NETGEAR", "NETGEAR", "network/netgear-gs108p-datasheet.pdf"),
    exact("NET-08775", "GS108T", "https://www.downloads.netgear.com/files/GDC/GS108Tv1/gs108t_26march07.pdf",
          "8 10/100/1000 Mbps ports",
          "网捷数据表标题和包装清单是GS108T，不是GS108TV2。正文写8个10/100/1000口。交换容量16Gbps全双工。功耗12W。没有并进GS108TV2。",
          [("接口", "端口", "8 10/100/1000 Mbps ports"), ("性能", "交换容量", "16 Gbps full duplex"), ("电源", "设备功耗", "12W maximum")],
          "网捷/NETGEAR", "NETGEAR", "network/netgear-gs108t-datasheet.pdf"),
    gone("NET-08776", "GS108TV2", "V2留着，没有并进GS108T。", "网捷/NETGEAR", "网捷官网检索"),
    gone("NET-08777", "GS110EMX", "没有抄GS110MX。", "网捷/NETGEAR", "网捷官网检索"),
    gone("NET-08778", "GS110MX", "没有抄GS110EMX或GS110TP。", "网捷/NETGEAR", "网捷官网检索"),
    exact("NET-08780", "GS110TP", "https://www.downloads.netgear.com/files/GDC/datasheet/en/GS110TP.pdf",
          "Eight (8) 10/100/1000Mbps autosensing + 2 Gigabit SFP uplinks",
          "网捷数据表标题是GS110TP。端口是8个10/100/1000自适应口加2个千兆SFP上联。交换容量20Gbps全双工。整机功耗59.3W，PoE预算46W，是两行分开的栏。没有抄GS110TPP。毫米没有写成U。",
          [("接口", "端口", "Eight (8) 10/100/1000Mbps autosensing + 2 Gigabit SFP uplinks"), ("性能", "交换容量", "20Gbps full duplex"), ("电源", "设备功耗", "59.3W maximum"), ("电源", "PoE功率", "46 Watts of power budget")],
          "网捷/NETGEAR", "NETGEAR", "network/netgear-gs110tp-datasheet.pdf"),
    review("NET-08781", "GS110TPP", "https://www.downloads.netgear.com/files/GDC/datasheet/en/GS110TPP.pdf",
           "网捷数据表标题是GS110TPP。PoE总预算同一栏写成120W/190W两个数字，整条待核，没有写入。",
           "网捷/NETGEAR"),
    gone("NET-08782", "GS110TUP", "没有抄GS110TP或GS110TPP。", "网捷/NETGEAR", "网捷官网检索"),
    gone("NET-08783", "GS116", "没有抄GS116E或JGS516。", "网捷/NETGEAR", "网捷官网检索"),
    gone("NET-08786", "GS205", "没有抄FS305或GS208。", "网捷/NETGEAR", "网捷官网检索"),
    gone("NET-08787", "GS208", "没有抄FS308或300系列里的GS308。", "网捷/NETGEAR", "网捷官网检索"),
    gone("NET-08792", "GS310TP", "没有抄GS110TP。", "网捷/NETGEAR", "网捷官网检索"),
    gone("NET-08796", "GS418TPP", "没有抄GS110TPP。", "网捷/NETGEAR", "网捷官网检索"),
    gone("NET-08797", "GS510TLP", "没有并进GS510TP。", "网捷/NETGEAR", "网捷官网检索"),
    exact("NET-08798", "GS510TP", "https://www.downloads.netgear.com/files/GDC/datasheet/en/GS510TP.pdf",
          "8 10/100/1000Mbps auto sensing Gigabit Ethernet；2 SFP slots",
          "网捷数据表标题是GS510TP。电口是8个10/100/1000。另外2个写的是SFP插槽，没有另算成固定电口。交换容量20Gbps。整机功耗147W，PoE预算130W，是两行分开的栏。没有抄GS510TLP。",
          [("接口", "端口", "8 10/100/1000Mbps auto sensing Gigabit Ethernet；2 SFP slots"), ("性能", "交换容量", "20Gbps"), ("电源", "设备功耗", "147W maximum"), ("电源", "PoE功率", "130W")],
          "网捷/NETGEAR", "NETGEAR", "network/netgear-gs510tp-datasheet.pdf"),
    gone("NET-08800", "GS710TUP", "没有抄GS110TUP。", "网捷/NETGEAR", "网捷官网检索"),
    gone("NET-08801", "GS716T", "官网这份数据表列标题是GS716Tv3，没有写入。", "网捷/NETGEAR", "网捷官网检索"),
    gone("NET-08802", "GS716Tv2", "v2留着，没有并进GS716T，也没有抄GS716Tv3。", "网捷/NETGEAR", "网捷官网检索"),
    gone("NET-08803", "GS724AT", "没有抄GS724T。", "网捷/NETGEAR", "网捷官网检索"),
    exact("NET-08816", "GS750E", "https://www.downloads.netgear.com/files/GDC/GS750E/GS750E_HIG_EN.pdf",
          "forty-eight 10/100/1000M BASE-T RJ-45 copper ports；two dedicated 100 Mb or 1 Gb SFP fiber ports",
          "网捷硬件安装指导标题是GS750E。正文写48个10/100/1000M电口和2个独立的百兆或千兆SFP光口。交换容量100Gbps全双工无阻塞。光模块是选配，端口按正文的独立光口写入。没有写U。没有抄GS748。",
          [("接口", "端口", "forty-eight 10/100/1000M BASE-T RJ-45 copper ports；two dedicated 100 Mb or 1 Gb SFP fiber ports"), ("性能", "交换容量", "100 Gbps switch fabric full duplex nonblocking")],
          "网捷/NETGEAR", "NETGEAR", "network/netgear-gs750e-hig.pdf"),
    gone("NET-08819", "GS808E", "没有抄GS908E。", "网捷/NETGEAR", "网捷官网检索"),
    gone("NET-08820", "GS908", "没有并进GS908E。", "网捷/NETGEAR", "网捷官网检索"),
    gone("NET-08821", "GS908E", "E留着，没有并进GS908。", "网捷/NETGEAR", "网捷官网检索"),
    gone("NET-08822", "GSM7212", "没有抄GSM7224。", "网捷/NETGEAR", "网捷官网检索"),
    gone("NET-08823", "GSM7224", "没有抄JGSM7224或GSM7224R。", "网捷/NETGEAR", "网捷官网检索"),
    gone("NET-08824", "GSM7224R", "R留着，没有并进GSM7224。", "网捷/NETGEAR", "网捷官网检索"),
    gone("NET-08825", "GSM7228PS", "没有抄GSM7224。", "网捷/NETGEAR", "网捷官网检索"),
    gone("NET-08826", "GSM7248R", "没有抄GSM7224R。", "网捷/NETGEAR", "网捷官网检索"),
    gone("NET-08827", "GSM7252PS", "没有抄GS752。", "网捷/NETGEAR", "网捷官网检索"),
    gone("NET-08828", "GSM7312", "没有抄GSM7212。", "网捷/NETGEAR", "网捷官网检索"),
    gone("NET-08829", "GSM7324", "没有抄GSM7224。", "网捷/NETGEAR", "网捷官网检索"),
    exact("NET-08830", "GSS108E", "https://www.downloads.netgear.com/files/GDC/GSS108E/GSS108E_GSS116E_GSS108EPP_UM_EN.pdf",
          "8；RJ-45 connectors supporting 10BASE-T, 100BASE-TX, or 1000BASE-T",
          "网捷手册规格节标题是GSS108E。以太网口是8个，接口支持10BASE-T、100BASE-TX或1000BASE-T。功耗20.14W。USB供电没有当成整机功耗，也没有写成网口。旁边GSS116E的16口没有抄过来。毫米没有写成U。",
          [("接口", "端口", "8；RJ-45 connectors supporting 10BASE-T, 100BASE-TX, or 1000BASE-T"), ("电源", "设备功耗", "20.14W maximum")],
          "网捷/NETGEAR", "NETGEAR", "network/netgear-gss108e-user-manual.pdf"),
    exact("NET-08831", "JFS516", "https://www.downloads.netgear.com/files/GDC/datasheet/en/JFS516.pdf",
          "16 10 or 100 Mbps RJ-45 ports",
          "网捷数据表标题是JFS516。端口是16个10或100兆口。10/100没有加成。通用线速没有写成这台的包转发率。43毫米没有写成U。没有抄JGS516。",
          [("接口", "端口", "16 10 or 100 Mbps RJ-45 ports")],
          "网捷/NETGEAR", "NETGEAR", "network/netgear-jfs516-datasheet.pdf"),
    gone("NET-08832", "JGS516", "数据表标题是JGS516v2，没有写入。", "网捷/NETGEAR", "网捷官网检索"),
    gone("NET-08833", "JGS516PE", "PE留着，没有并进JGS516。", "网捷/NETGEAR", "网捷官网检索"),
    gone("NET-08834", "JGS524", "数据表标题是JGS524v2，没有写入。", "网捷/NETGEAR", "网捷官网检索"),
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
    if counts != {"完全匹配": 11, "仍未找到": 38, "待核": 1}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 28:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47190:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47190).model != "FS728TLP":
        raise RuntimeError("47190")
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
    if unmapped(db) != 6272:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47190, True):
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
    if new_ids != list(range(47191, 47202)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47191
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
    if unmapped(db) != 6261:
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
    if detail.cell(5468, 2).value != "NET-08752" or detail.cell(START, 2).value:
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
    if pending.cell(307, 2).value != "NET-08614" or pending.max_row != 307 or third_sheet.max_row != 630 or alias.max_row != 40 or params.max_row != 8903:
        raise SystemExit(f"附表边界不对 {pending.max_row} {params.max_row} {third_sheet.max_row}")
    if params.cell(8903, 2).value != "NET-08752" or third_sheet.cell(630, 2).value != "NET-08695":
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
    _put(detail, 5432, 4, "Video YT100")
    _put(detail, 5432, 6, "Video YT100")
    if detail.cell(5432, 5).value != "仍未找到" or detail.cell(5432, 3).value != "天创恒达/TCHD Video":
        raise SystemExit("YT100改动")
    if detail.cell(5468, 2).value != "NET-08752" or detail.cell(START, 2).value != "NET-08753" or detail.cell(5518, 2).value != "NET-08834" or detail.cell(5519, 2).value:
        raise SystemExit("追加不对")
    if detail.cell(5469, 2).value != "NET-08753" or detail.cell(5469, 5).value != "完全匹配":
        raise SystemExit("FS728TP")
    if detail.cell(5472, 2).value != "NET-08756" or detail.cell(5472, 5).value != "完全匹配":
        raise SystemExit("FS750T2")
    if detail.cell(5489, 2).value != "NET-08781" or detail.cell(5489, 5).value != "待核":
        raise SystemExit("GS110TPP")
    if detail.cell(5515, 2).value != "NET-08831" or detail.cell(5515, 5).value != "完全匹配":
        raise SystemExit("JFS516")
    if detail.cell(5468, 5).value != "完全匹配":
        raise SystemExit("FS728TLP")
    if pending.max_row != 308 or pending.cell(307, 2).value != "NET-08614" or pending.cell(308, 2).value != "NET-08781":
        raise SystemExit(f"pending {pending.max_row}")
    if params.max_row != 8931 or params.cell(8903, 2).value != "NET-08752" or params.cell(8904, 2).value != "NET-08753" or params.cell(8931, 2).value != "NET-08831":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 630 or third_sheet.cell(630, 2).value != "NET-08695" or alias.max_row != 40:
        raise SystemExit(f"third {third_sheet.max_row}")
    detail.auto_filter.ref = "A1:P5518"
    params.auto_filter.ref = "A1:H8931"
    pending.auto_filter.ref = "A1:F308"
    third_sheet.auto_filter.ref = "A1:H630"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 11，系列级参数 0，三方 0，仍未找到 38，待核 1，并入别名 0。口数只抄标题正好是这一款的那一列。同一栏两个功耗数字的没有写入。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 11, 0, 0, 38, 1, 0)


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
