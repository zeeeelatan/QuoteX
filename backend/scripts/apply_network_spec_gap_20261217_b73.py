"""追加迈普这 50 条。已写入的规格、46578 和待核行不改。"""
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
from sqlalchemy.orm import Session

from app.database import SessionLocal, engine
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct
from app.models.network_pricing import NetworkDevice

ROOT = Path(__file__).resolve().parents[2]
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_网络_20261215.xlsx"
MAIN_PDF = Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs")
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
BATCH = "网络规格补采20261217-b73"
START = 3519
MP = "迈普/MAIPU"
ZOL = "中关村在线"
FROZEN = list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46743))
GAPS = list(range(46555, 46572)) + [46578]
TARGET_IDS = [f"NET-{n:05d}" for n in range(4867, 4917)]
IS430 = "https://www.maipu.com/upfiles/tinymce/files/20250917/8397a80ff207499581cb62df068e662b.pdf"
IS660 = "https://www.maipu.com/Goods/Details?id=1110"
MP40 = "https://www.maipu.com/upfiles/tinymce/files/20250917/8fb6db8d5ca04dd98fc7fba5a3c43c3e.pdf"
MP50 = "https://www.maipu.com/Goods/Details/715"
MP1900 = "https://www.maipu.com/Goods/Details/714"
PDFS = {
    "is430": ("网络-迈普/maipu-is430-series.pdf", IS430),
    "mp40": ("网络-迈普/maipu-mp1800x-40-series.pdf", MP40),
}


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def zpage(path: str) -> str:
    return "https://detail.zol.com.cn/" + path + "/param.shtml"


def exact(standard_id, model, url, summary, basis, fields, pdf=None):
    return {
        "standard_id": standard_id, "model": model, "brand": MP, "disposition": "完全匹配",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": pdf,
        "level": "A", "channel": "官网", "method": "官网文档/型号精确匹配",
        "note": "只抄这一款自己的那一列。", "confidence": "高",
        "source_kind": "官网", "source_name": "迈普", "site": "迈普",
    }


def third(standard_id, model, url, summary, basis, fields):
    return {
        "standard_id": standard_id, "model": model, "brand": MP, "disposition": "三方",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": None,
        "level": "C", "channel": "三方", "method": "三方参数页/型号精确匹配",
        "note": "标题与型号一致，低置信度。", "confidence": "低",
        "source_kind": "三方", "source_name": ZOL, "site": ZOL,
    }


def miss(standard_id, model, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": MP, "disposition": "仍未找到",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def ports(text):
    return [("接口", "端口", text)]


RATE = "传输速率这一栏是10/100Mbps，没有写成交换容量。"
ROWS = [
    miss("NET-04867", "IS320", "https://www.maipu.com/upfiles/tinymce/files/20260527/943c93fb92db491896d7cde267717c45.pdf",
         "系列页列出 IS320-12TXF-AC、28TXF-AC、28TXP-AC、52TF-AC，口数各不相同。12TXF 订货行写12个电口，规格表写8个电口，对不上，也没有写到不带后缀的 IS320 上。"),
    miss("NET-04868", "IS330", "https://www.maipu.com/Goods/Details/1117",
         "系列页列出 IS330-28TXF-AC、28GXF-AC、54TXF-AC，口数分别是24电加4个万兆、24个光加4个万兆、48电加6个万兆。没有把某一款写成系列口数。"),
    miss("NET-04869", "IS420", "https://www.maipu.com/upfiles/tinymce/files/20250917/7ea68e50b2d44fc09e248d1ca0e048ad.pdf",
         "系列页列出 IS420-30TXF-AC 和 IS420-36GTXF-AC，交换容量分别是168Gbps和144Gbps。没有把某一款写成系列口数。"),
    miss("NET-04870", "IS430", IS430,
         "系列页列出 IS430-54GXF 和 IS430-54TGXF，口数不同。没有把 54GXF 的口数写成不带后缀的 IS430，也没有抄 IS230-54TXP-AC。"),
    exact("NET-04871", "IS430-54GXF", IS430, "48个1G SFP，4个10G SFP+；交换容量216Gbps",
          "型号行的标题是 IS430-54GXF，写48个1G SFP、4个10G SFP+和交换容量216Gbps。扩展槽没有写成固定口。规格表另有 IS430-54GXF-AC 列，功耗没有从那一列抄过来。44.2毫米不是U。没有从54猜口数，也没有抄 IS230-54TXP-AC。",
          ports("48个1G SFP口，4个10G SFP+口") + [("性能", "交换容量", "216Gbps")], pdf="is430"),
    miss("NET-04872", "IS580", "https://www.maipu.com/upfiles/tinymce/files/20260924/3d39a9d29bc74193b909ec8d2fbd88b1.pdf",
         "系列页列出 IS580-26XF、IS580-48XF、IS580-50TXFP，口数各不相同。没有把 26XF 或 48XF 写到不带后缀的 IS580 上。"),
    exact("NET-04873", "IS660-04", IS660, "2个主控槽，4个业务槽，2个电源槽，1个风扇槽；交换容量1.28Tbps",
          "规格表这一列的标题是 IS660-04。主控槽2个、业务槽4个、电源槽2个、风扇槽1个，交换容量1.28Tbps。最大192个千兆和64个万兆是插卡上限，没有写成固定口。500瓦是电源模块。222毫米不是U。没有抄 IS660-06，也没有从04猜槽位。",
          [("结构", "槽位", "2个主控引擎槽，4个业务槽，2个电源槽，1个风扇槽"), ("性能", "交换容量", "1.28Tbps")]),
    miss("NET-04874", "IS660-08", IS660,
         "这份系列页只列出 IS660-04 和 IS660-06，没有 IS660-08 自己的列。没有从08猜槽位，也没有抄 IS660-04 的4个业务槽。"),
    miss("NET-04875", "MPsec ISG1000-AD15", zol("迈普 ISG1000-AD15"),
         "迈普官网没有这一款自己的端口列。中关村打开到的是漫步者G1000音箱。没有从15猜口数，也没有抄 AD25、AD45。"),
    miss("NET-04876", "MPsec ISG1000-AD25", zol("迈普 ISG1000-AD25"),
         "迈普官网没有这一款自己的端口列。中关村打开到的仍是漫步者G1000音箱。没有从25猜口数。"),
    miss("NET-04877", "MPsec ISG1000-AD45", zol("迈普 ISG1000-AD45"),
         "迈普官网没有这一款自己的端口列。中关村打开到的仍是漫步者G1000音箱。没有从45猜口数。"),
    miss("NET-04878", "MP1700X-40", zol("迈普 MP1700X-40"),
         "迈普官网没有标题正好是 MP1700X-40 的端口列。中关村打开到的是 AMD Ryzen 7 1700X。没有抄 MP1800X-40。"),
    miss("NET-04879", "MP1800M", zol("迈普 MP1800M"),
         "迈普官网和中关村都没有标题正好是 MP1800M 的端口页。没有抄 MP1800X。"),
    miss("NET-04880", "MP1800X", MP40,
         "MP1800X-40 数据表的型号列是 MP1800X-40 和 MP1800X-40E，MP1800X-50 数据表的型号列是 MP1800X-50 和 MP1800X-51。没有不带后缀的 MP1800X 列，没有把5个千兆口写成这一条。"),
    exact("NET-04881", "MP1800X-40", MP40, "5个千兆电口；不大于20瓦",
          "规格表这一列的标题是 MP1800X-40。固定口是5个千兆RJ45，另有1个Console和1个USB。功耗不大于20瓦。12伏是外置适配器。38毫米不是U。2个SMA是天线。没有抄 MP1800X-40E。",
          ports("5个10/100/1000电口，1个RJ45 Console，1个USB") + [("电源", "设备功耗", "不大于20瓦")], pdf="mp40"),
    exact("NET-04882", "MP1800X-40E", MP40, "5个千兆电口；不大于20瓦",
          "规格表这一列的标题是 MP1800X-40E。固定口是5个千兆RJ45，另有1个Console和1个USB，功耗不大于20瓦。双模组没有写成网口。没有把 MP1800X-40 的列抄过来，两列各自都写了这组口。",
          ports("5个10/100/1000电口，1个RJ45 Console，1个USB") + [("电源", "设备功耗", "不大于20瓦")], pdf="mp40"),
    miss("NET-04883", "MP1800X-40W", MP40,
         "同一份数据表只在无线功能行写了 Only for MP1800X-40W，没有这一款自己的口数列。中关村打开到的是夏新40W电视。没有把 MP1800X-40 的5个千兆口抄过来，原摘要仍是无线功能。"),
    exact("NET-04884", "MP1800X-50", MP50, "5个千兆电口；不大于20瓦；高度1U",
          "规格表这一列的标题是 MP1800X-50。固定口是5个千兆RJ45，另有1个Console和1个USB。功耗不大于20瓦。尺寸写了44毫米（1U）。没有抄 MP1800X-51 的 Combo 口，也没有抄 MP1800X-40。",
          ports("5个10/100/1000电口，1个RJ45 Console，1个USB") + [("电源", "设备功耗", "不大于20瓦"), ("结构", "高度", "1U")]),
    miss("NET-04885", "MP1900X", MP1900,
         "系列页写这一系列只有 MP1900X-22-AC。没有把22的口数写成不带后缀的 MP1900X，也没有抄同页点到的 MP2900X、MP3900X。"),
    miss("NET-04886", "MP1900X-12", zol("迈普 MP1900X-12"),
         "MP1900X 数据表没有 MP1900X-12 这一列。中关村打开到的是巫1900 DVD播放器。没有抄 MP1900X-22。"),
    exact("NET-04887", "MP1900X-22", MP1900, "1个千兆光WAN，4个千兆电WAN，8个千兆电LAN；不大于26瓦；高度1U",
          "规格表这一列的标题是 MP1900X-22。WAN 是1个千兆光口加4个千兆电口，LAN 是8个千兆电口。2个RM2B是扩展槽，没有写成固定口。功耗不大于26瓦。尺寸写了44.2毫米（1U）。交流电压没有写成瓦数。没有抄 MP1900X-12。",
          ports("1个千兆光纤WAN口，4个千兆RJ45 WAN口，8个千兆RJ45 LAN口，1个RJ45 Console，1个USB") + [("电源", "设备功耗", "不大于26瓦"), ("结构", "高度", "1U")]),
    miss("NET-04888", "MP2000-104A", zol("迈普 MP2000-104A"),
         "迈普官网没有这一款自己的端口列。中关村打开到的是得丽珑104A显示器。没有从104猜口数，也没有抄 MP2000-108A。"),
    third("NET-04889", "MP2000-108A", zpage("165/164621"), "2个广域网口，8个局域网口；传输速率10/100Mbps",
          "中关村参数页标题是 MAIPU MP2000-108A。广域网接口这一栏是2个，局域网接口这一栏是8个。" + RATE,
          ports("2个广域网口，8个局域网口；传输速率10/100Mbps")),
    miss("NET-04890", "MP2000-208B", zol("迈普 MP2000-208B"),
         "迈普官网没有这一款自己的端口列。中关村打开到的是酷冷之星208B机箱。没有抄 MP2000-108A。"),
    miss("NET-04891", "MP2000X", zol("迈普 MP2000X"),
         "迈普官网和中关村都没有标题正好是 MP2000X 的端口页。没有抄 MP2000-104A。"),
    third("NET-04892", "MP2600", zpage("165/164600"), "2个局域网口；传输速率10/100Mbps",
          "中关村参数页标题是 MAIPU MP2600。局域网接口这一栏是2个。广域网接口这一栏是串口插槽，没有写成固定口。" + RATE,
          ports("2个局域网口；传输速率10/100Mbps")),
    miss("NET-04893", "MP2600C(AC)", zol("迈普 MP2600C"),
         "中关村打开到的标题是 MP2600C AC，不是 MP2600C(AC)。广域网接口是暂无数据。没有把 AC 并进来，也没有抄 MP2600 的2个局域网口。"),
    miss("NET-04894", "MP2600D(AC)", zol("迈普 MP2600D"),
         "中关村打开到的标题是 MP2600D AC，不是 MP2600D(AC)。没有把 AC 并进来，也没有抄 MP2600C。"),
    miss("NET-04895", "MP2600E", zol("迈普 MP2600E"),
         "中关村打开到的标题是 MP2600E AC，不是不带 AC 的 MP2600E。没有把带 AC 的页并到这一条，也没有抄 MP2600。"),
    miss("NET-04896", "MP2600E(AC)", zol("迈普 MP2600E"),
         "中关村标题是 MP2600E AC，不是 MP2600E(AC)。AC 没有并进来，也没有写成整机功耗。"),
    third("NET-04897", "MP2632", zpage("165/164622"), "2个局域网口；传输速率10/100Mbps",
          "中关村参数页标题是 MAIPU MP2632。局域网接口这一栏是2个。广域网接口是暂无数据，没有写入。" + RATE,
          ports("2个局域网口；传输速率10/100Mbps")),
    third("NET-04898", "MP2692", zpage("165/164599"), "2个局域网口；传输速率10/100Mbps",
          "中关村参数页标题是 MAIPU MP2692。局域网接口这一栏是2个。广域网接口是暂无数据，没有写入。没有抄 MP2632。" + RATE,
          ports("2个局域网口；传输速率10/100Mbps")),
    miss("NET-04899", "MP2700", zol("迈普 MP2700"),
         "中关村打开到的是森海克斯2700对讲机。迈普官网没有不带后缀的 MP2700 端口列。没有从8、16、24抄口数。"),
    third("NET-04900", "MP2700-16", zpage("166/165020"), "2个广域网口，16个局域网口；传输速率10/100Mbps",
          "中关村参数页标题是 MAIPU MP2700-16。广域网接口这一栏是2个，局域网接口这一栏是16个。不是从型号里的16猜的。" + RATE,
          ports("2个广域网口，16个局域网口；传输速率10/100Mbps")),
    third("NET-04901", "MP2700-24", zpage("166/165021"), "2个广域网口，24个局域网口；传输速率10/100Mbps",
          "中关村参数页标题是 MAIPU MP2700-24。广域网接口这一栏是2个，局域网接口这一栏是24个。没有抄 MP2700-16。" + RATE,
          ports("2个广域网口，24个局域网口；传输速率10/100Mbps")),
    third("NET-04902", "MP2700-8", zpage("166/165019"), "2个广域网口，8个局域网口；传输速率10/100Mbps",
          "中关村参数页标题是 MAIPU MP2700-8。广域网接口这一栏是2个，局域网接口这一栏是8个。没有抄 MP2700-16 或 MP2700-24。" + RATE,
          ports("2个广域网口，8个局域网口；传输速率10/100Mbps")),
    miss("NET-04903", "MP2800", zol("迈普 MP2800"),
         "中关村打开到的是得力2800激光笔。迈普官网没有标题正好是 MP2800 的端口页。没有抄 MP2816。"),
    miss("NET-04904", "MP2816", zol("迈普 MP2816"),
         "迈普官网和中关村都没有标题正好是 MP2816 的端口页。没有抄 MP2816-24-AC，也没有从型号猜口数。"),
    miss("NET-04905", "MP2816-24-AC", zol("迈普 MP2816-24-AC"),
         "迈普官网和中关村都没有标题正好是 MP2816-24-AC 的端口页。没有从24猜口数，AC 没有写成整机功耗。"),
    miss("NET-04906", "MP2818", zol("迈普 MP2818"),
         "中关村打开到的是长虹 GH2818 手机。没有抄 MP2816，也没有抄 MP2818-24-AC。"),
    miss("NET-04907", "MP2818-24-AC", zol("迈普 MP2818-24-AC"),
         "中关村打开到的是长虹 GH2818 手机，不是 MP2818-24-AC。没有从24猜口数。"),
    miss("NET-04908", "MP2824", zol("迈普 MP2824"),
         "迈普官网和中关村都没有标题正好是 MP2824 的端口页。没有抄 MP2816 或 MP2818。"),
    miss("NET-04909", "MP2900-04", zol("迈普 MP2900-04"),
         "迈普现站没有标题正好是 MP2900-04 的硬件列。MP2900X-04D 是另一款。没有抄 MP2900-14，也没有抄 MP2900X-04-AC。"),
    miss("NET-04910", "MP2900-14", zol("迈普 MP2900-14"),
         "迈普现站没有标题正好是 MP2900-14 的硬件列。没有把带 P 的 PoE 抄过来，也没有抄 MP2900-14-AC 的摘要。"),
    miss("NET-04911", "MP2900-14-AC", zol("迈普 MP2900-14-AC"),
         "没有找到标题正好是 MP2900-14-AC 的列。MP2900X-14D-AC 写的是4个千兆Combo和24个千兆LAN，不是这条摘要里的一个Combo加24个百兆。对不上的是另一款，原摘要保留，没有写入。"),
    miss("NET-04912", "MP2900-14P", zol("迈普 MP2900-14P"),
         "迈普现站和中关村都没有标题正好是 MP2900-14P 的列。没有把 PoE 抄给不带 P 的型号，也没有从14猜口数。"),
    miss("NET-04913", "MP2900-14P-AC", zol("迈普 MP2900-14P-AC"),
         "迈普现站和中关村都没有标题正好是 MP2900-14P-AC 的列。AC 没有写成整机功耗，也没有抄 MP2900-14P。"),
    miss("NET-04914", "MP2900-24", zol("迈普 MP2900-24"),
         "迈普现站没有标题正好是 MP2900-24 的硬件列。没有从24猜口数，也没有抄 MP2900-14 摘要里的24个百兆。"),
    miss("NET-04915", "MP2900X", "https://www.maipu.com/Goods/Details/345",
         "系列页列出 MP2900X-04D、14D、24D，LAN 口分别是没有、24个千兆、48个千兆。没有把某一款写成不带后缀的 MP2900X。"),
    miss("NET-04916", "MP2900X-04-AC", "https://www.maipu.com/Goods/Details/345",
         "订货行的标题是 MP2900X-04D-AC，不是 MP2900X-04-AC。没有把4个Combo抄过来，也没有抄 MP2900-04。"),
]


def check_lists() -> None:
    counts: dict[str, int] = {}
    seen, urls = [], {}
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        seen.append(row["standard_id"])
        urls[row["url"]] = urls.get(row["url"], 0) + 1
        blob = row["basis"] + row.get("summary", "") + " ".join(value for _, _, value in row["fields"])
        if "电源功率没有写" in blob:
            raise RuntimeError(row["standard_id"])
    if seen != TARGET_IDS or len(ROWS) != 50:
        raise RuntimeError((len(ROWS), [a for a, b in zip(seen, TARGET_IDS) if a != b][:5]))
    if counts != {"完全匹配": 6, "三方": 7, "仍未找到": 37}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 21:
        raise RuntimeError(sum(len(row["fields"]) for row in ROWS))
    if any(count >= 30 for count in urls.values()):
        raise RuntimeError(max(urls.values()))


def install_pdfs() -> dict[str, str]:
    saved = {}
    for key, (relative, url) in PDFS.items():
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
        saved[key] = relative
    return saved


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


def apply(db: Session, pdfs: dict[str, str]) -> None:
    check_lists()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46742:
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
    for standard_id in ("NET-04268", "NET-04610", "NET-04614", "NET-04649", "NET-04654", "NET-04655", "NET-04829", "NET-04844"):
        if one(db, standard_id).spec_product_id:
            raise RuntimeError(standard_id)
    before = {row.standard_id: device_snapshot(row) for row in db.query(NetworkDevice).all()}
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != MP or item.spec_product_id or item.is_archived:
            raise RuntimeError(row["standard_id"])
    dump_database()
    new_ids = []
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        relative = pdfs.get(row["pdf"]) if row.get("pdf") else None
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=item.manufacturer, series=item.series, model=item.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["site"], page_url=row["url"], collect_date="2026-12-17",
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"], pdf_filename=relative,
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
        item.evidence_file = relative
        item.spec_summary = row["summary"]
        item.switching_cap_gbps = None
        item.downlink_ports = None
        item.uplink_ports = None
    db.flush()
    written = {row["standard_id"] for row in ROWS if row["fields"]}
    if len(new_ids) != 13 or new_ids[0] <= 46742 or new_ids != list(range(new_ids[0], new_ids[0] + 13)):
        raise RuntimeError(new_ids)
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9]:
            raise RuntimeError(row["standard_id"])
        if item.rack_units != old[10] or item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if not item.spec_product_id or item.spec_product_id <= 46742:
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
    db.commit()
    print("specs", new_ids[0], new_ids[-1])


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel(pdfs: dict[str, str]) -> None:
    check_lists()
    wb = load_workbook(EXCEL)
    detail, params, pending, third_sheet = wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"]
    if detail.cell(3518, 2).value != "NET-04866" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if detail.cell(3075, 2).value != "NET-04268" or detail.cell(3075, 5).value != "待核":
        raise SystemExit("待核行")
    if pending.cell(233, 2).value != "NET-04844" or pending.max_row != 233 or third_sheet.max_row != 534 or wb["并入别名"].max_row != 38 or params.max_row != 8047:
        raise SystemExit(f"附表边界不对 {pending.max_row} {third_sheet.max_row} {params.max_row} {pending.cell(233, 2).value}")
    existing = {detail.cell(row, 2).value for row in range(2, START)}
    held = [detail.cell(3075, col).value for col in range(1, 17)]
    for offset, row in enumerate(ROWS):
        if row["standard_id"] in existing:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        relative = pdfs.get(row["pdf"]) if row.get("pdf") else None
        values = [
            "网络", row["standard_id"], row["brand"], row["model"], row["disposition"], row["model"], None,
            row["url"], relative, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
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
    if [detail.cell(3075, col).value for col in range(1, 17)] != held:
        raise SystemExit("待核行被改")
    if detail.cell(3518, 2).value != "NET-04866" or detail.cell(START, 2).value != "NET-04867" or detail.cell(3568, 2).value != "NET-04916":
        raise SystemExit("追加不对")
    if detail.cell(3569, 2).value or pending.max_row != 233 or third_sheet.max_row != 541 or params.max_row != 8068:
        raise SystemExit(f"params {params.max_row} third {third_sheet.max_row} pending {pending.max_row}")
    detail.auto_filter.ref = "A1:P3568"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    pending.auto_filter.ref = f"A1:F{pending.max_row}"
    third_sheet.auto_filter.ref = f"A1:H{third_sheet.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 6，系列级参数 0，三方 7，仍未找到 37，待核 0，并入别名 0。系列页口数各不相同的没有写成系列口数。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 6, 0, 7, 37, 0, 0)


def main() -> None:
    pdfs = install_pdfs()
    db = SessionLocal()
    try:
        apply(db, pdfs)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    update_excel(pdfs)


if __name__ == "__main__":
    main()
