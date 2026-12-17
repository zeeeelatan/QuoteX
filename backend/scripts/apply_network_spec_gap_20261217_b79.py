"""追加这 50 条。已写入的规格、46578 和待核行不改。"""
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
BATCH = "网络规格补采20261217-b79"
START = 3819
MP = "迈普/MAIPU"
AOPRE = "欧柏互联/AOPRE"
NOKIA = "诺基亚/NOKIA"
MAISSN = "迈森/Maissn"
MEIZU = "魅族/MEIZU"
MOTO = "摩托罗拉/Motorola"
MOYING = "魔影/moying"
ZOL = "中关村在线"
FROZEN = list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46772))
GAPS = list(range(46555, 46572)) + [46578]
PWNC = "https://www.maipu.com/Goods/Details/1178"
PWA = "https://www.maipu.com/Goods/Details/1056"
PNOKIA = "https://www.nokia.com/sites/default/files/2019-07/wifi-user-guide.pdf"
PBEACON = "https://www.nokia.com/broadband-access/in-home-connectivity/home-wi-fi/wi-fi-beacon-1-1/"
PVG32 = "https://www.maipu.com/Resources/Details?id=774"
PT628 = "https://detail.zol.com.cn/1330/1329642/param.shtml"
PT6016 = "https://detail.zol.com.cn/switches/index1329624.shtml"
PMS10 = "https://detail.zol.com.cn/switches/index1158141.shtml"
PDFS = {
    "nokia": ("网络-诺基亚/nokia-wifi-user-guide.pdf", PNOKIA),
}
HELD = (
    "NET-04268", "NET-04610", "NET-04614", "NET-04649", "NET-04654", "NET-04655",
    "NET-04829", "NET-04844", "NET-04946", "NET-04963", "NET-05192", "NET-05197",
)
WNC_SMALL = [
    ("接口", "端口", "12个10/100/1000M电口，8个10/25G SFP28口，1个RJ45 Console，1个RJ45 DC0，1个USB3.0"),
    ("结构", "槽位", "2个电源槽"),
    ("性能", "交换容量", "424Gbps"),
    ("电源", "设备功耗", "≤73W"),
]
WNC_SMALL_BASIS = (
    "迈普产品页规格表这一列的标题就是这一款。订货行写12个10/100/1000M电口和8个10/25G SFP28口，与规格表一致。"
    "交换容量是424Gbps，设备功耗不大于73W。2个电源槽没有写成固定口。75W电源模块和交流100-240V没有当成整机功耗。"
    "442*420*44.3mm不是U。页面上的数据表链接下不来，没有编文件。没有抄给带D的型号，也没有把型号里的数字写成交换容量。"
)


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def exact(standard_id, model, brand, url, summary, basis, fields, pdf=None, site="迈普", source_name="迈普"):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "完全匹配",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": pdf,
        "level": "A", "channel": "官网", "method": "官网文档/型号精确匹配",
        "note": "只抄这一款自己的那一列。", "confidence": "高",
        "source_kind": "官网", "source_name": source_name, "site": site,
    }


def third(standard_id, model, brand, url, summary, basis, fields):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "三方",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": None,
        "level": "C", "channel": "三方", "method": "三方参数页/型号精确匹配",
        "note": "标题与型号一致，低置信度。", "confidence": "低",
        "source_kind": "三方", "source_name": ZOL, "site": ZOL,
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


def wnc_small(standard_id, model):
    return exact(
        standard_id, model, MP, PWNC,
        "12个10/100/1000M电口，8个10/25G SFP28口；交换容量424Gbps；设备功耗≤73W",
        WNC_SMALL_BASIS, WNC_SMALL,
    )


ROWS = [
    miss("NET-05246", "SM5820-26F", MP, zol("迈普 SM5820-26F"),
         "迈普官网打开到的是 NSS5810-26XF，不是 SM5820-26F。中关村没有标题正好是 SM5820-26F 的端口列。没有抄 SM5820-52F 的48个SFP，也没有从26猜口数。"),
    miss("NET-05248", "SM8900-16", MP, zol("迈普 SM8900-16"),
         "迈普官网打开到的是 S8900E，不是 SM8900-16。没有从16猜槽位，也没有抄 S8900E 的容量。中关村没有这一款自己的端口列。"),
    miss("NET-05249", "SM8900-4", MP, zol("迈普 SM8900-4"),
         "没有标题正好是 SM8900-4 的端口列。没有从4猜槽位，也没有抄 SM8900-16 或 SM8900-8。"),
    miss("NET-05250", "SM8900-8", MP, zol("迈普 SM8900-8"),
         "没有标题正好是 SM8900-8 的端口列。没有从8猜槽位，也没有抄 SM8900-4。"),
    miss("NET-05251", "VG2000-16", MP, zol("迈普 VG2000-16"),
         "系列页只写系列支持8、16、32口FXS，没有标题正好是 VG2000-16 的那一列。没有把系列口数写成这一款，也没有和上一批仍未找到的 MyPower VG2000 并。"),
    miss("NET-05252", "VG2000-32", MP, PVG32,
         "页面标题是 Maipu VG2000-32，正文只说支持多种 E1、FXO、FXS，没有口数表。没有从32猜口数，也没有和 VG2000-32S 并。"),
    miss("NET-05253", "VG2000-32S", MP, zol("迈普 VG2000-32S"),
         "没有标题正好是 VG2000-32S 的端口列。32 和 32S 没有并，也没有抄 VG2000-32。"),
    miss("NET-05254", "WA2600-211-D-PE", MP, zol("迈普 WA2600-211-D-PE"),
         "迈普官网没有标题正好是 WA2600-211-D-PE 的端口列。带D的没有和不带D的并，也没有从211猜口数。"),
    miss("NET-05255", "WA2600-211-PE", MP, zol("迈普 WA2600-211-PE"),
         "迈普官网没有标题正好是 WA2600-211-PE 的端口列。没有抄带D的那一款，也没有抄已经有规格的相邻型号。"),
    miss("NET-05256", "WA2600-215-D-PE", MP, zol("迈普 WA2600-215-D-PE"),
         "迈普官网没有标题正好是 WA2600-215-D-PE 的端口列。没有和不带D的并，也没有从215猜口数。"),
    miss("NET-05257", "WA2600-215-PE", MP, zol("迈普 WA2600-215-PE"),
         "迈普官网没有标题正好是 WA2600-215-PE 的端口列。PE 没有和 PTE 并。"),
    miss("NET-05258", "WA2600-321-D-PTE", MP, zol("迈普 WA2600-321-D-PTE"),
         "迈普官网没有标题正好是 WA2600-321-D-PTE 的端口列。带D的没有并，PTE 没有和 PE 并。"),
    miss("NET-05259", "WA2600-321-PTE", MP, zol("迈普 WA2600-321-PTE"),
         "迈普官网没有标题正好是 WA2600-321-PTE 的端口列。没有抄带D的那一款。"),
    miss("NET-05260", "WA2600-323-D-PTE", MP, zol("迈普 WA2600-323-D-PTE"),
         "迈普官网没有标题正好是 WA2600-323-D-PTE 的端口列。没有从323猜口数。"),
    miss("NET-05262", "WA2600-362-D-PTE", MP, zol("迈普 WA2600-362-D-PTE"),
         "迈普官网没有标题正好是 WA2600-362-D-PTE 的端口列。没有抄不带D的 WA2600-362-PTE。"),
    miss("NET-05263", "WA2600-362-PTE", MP, zol("迈普 WA2600-362-PTE"),
         "迈普官网没有标题正好是 WA2600-362-PTE 的端口列。没有抄带D的那一款。"),
    miss("NET-05264", "WA2600-521-D-PE", MP, zol("迈普 WA2600-521-D-PE"),
         "迈普官网没有标题正好是 WA2600-521-D-PE 的端口列。没有和 WA2600-521W-PTE 并。"),
    miss("NET-05267", "WA2600-521W-PTE", MP, zol("迈普 WA2600-521W-PTE"),
         "迈普官网没有标题正好是 WA2600-521W-PTE 的端口列。W 和 PTE 没有并进去。"),
    miss("NET-05269", "WA2600-620-PE", MP, zol("迈普 WA2600-620-PE"),
         "迈普官网没有标题正好是 WA2600-620-PE 的端口列。没有从620猜口数，也没有抄吸顶或2U。"),
    miss("NET-05273", "WA2600-715-PE", MP, zol("迈普 WA2600-715-PE"),
         "迈普官网没有标题正好是 WA2600-715-PE 的端口列。没有抄 WA2600-721-PE 或 WA2600-815-PE。"),
    miss("NET-05274", "WA2600-721-PE", MP, zol("迈普 WA2600-721-PE"),
         "迈普官网没有标题正好是 WA2600-721-PE 的端口列。没有抄 WA2600-815-PE 的口数。"),
    exact("NET-05276", "WA2600-815-PE", MP, PWA,
          "1个802.3af千兆PoE口，4个千兆电口；壁挂；设备功耗<13W",
          "迈普产品页标题是 WA2600-815-PE。业务口是1个802.3af千兆PoE口和4个千兆电口，另有1个Micro-USB Console。设备功耗小于13W。安装方式是壁挂。适配器12V/1.5A没有当成整机功耗。162*86*44.5mm不是U。页面上的数据表链接下不来，没有编文件。没有抄相邻型号的2U或吸顶。",
          [("接口", "端口", "1个10/100/1000M PoE电口（802.3af），4个10/100/1000M电口，1个Micro-USB Console"),
           ("结构", "安装方式", "壁挂"),
           ("电源", "设备功耗", "<13W")]),
    miss("NET-05278", "WA2600-826-PTE", MP, zol("迈普 WA2600-826-PTE"),
         "迈普官网没有标题正好是 WA2600-826-PTE 的端口列。PTE 没有和 PE 并，也没有抄 WA2600-815-PE。"),
    wnc_small("NET-05281", "WNC6600-1000-AC"),
    miss("NET-05282", "WNC6600-1000-D-AC", MP, zol("迈普 WNC6600-1000-D-AC"),
         "产品页的列是 WNC6600-1000-AC，没有带D的这一列。带D的没有并，也没有把1000写成交换容量。"),
    miss("NET-05283", "WNC6600-100-AC", MP, zol("迈普 WNC6600-100-AC"),
         "产品页没有标题正好是 WNC6600-100-AC 的列。没有抄 WNC6600-1000-AC 的424Gbps，也没有把100写成交换容量。"),
    miss("NET-05284", "WNC6600-100-D-AC", MP, zol("迈普 WNC6600-100-D-AC"),
         "产品页没有标题正好是 WNC6600-100-D-AC 的列。带D的没有并。"),
    exact("NET-05285", "WNC6600-2000-AC", MP, PWNC,
          "24个10/100/1000M电口，8个1/10G SFP+口，8个10/25G SFP28口；交换容量608Gbps；设备功耗≤95W",
          "迈普产品页规格表这一列的标题是 WNC6600-2000-AC。订货行写24个10/100/1000M电口、8个1/10G SFP+和8个10/25G SFP28，与规格表一致。交换容量是608Gbps，和原摘要一致，已换成完整口数。设备功耗不大于95W。150W电源模块没有当成整机功耗。没有抄200、500、1000那一列的424Gbps，也没有把2000写成交换容量。",
          [("接口", "端口", "24个10/100/1000M电口，8个1/10G SFP+口，8个10/25G SFP28口，1个RJ45 Console，1个RJ45 DC0，1个USB3.0"),
           ("结构", "槽位", "2个电源槽"),
           ("性能", "交换容量", "608Gbps"),
           ("电源", "设备功耗", "≤95W")]),
    wnc_small("NET-05286", "WNC6600-200-AC"),
    miss("NET-05287", "WNC6600-30-D-AC", MP, zol("迈普 WNC6600-30-D-AC"),
         "产品页没有标题正好是 WNC6600-30-D-AC 的列。带D的没有并，也没有把30写成交换容量。"),
    wnc_small("NET-05288", "WNC6600-500-AC"),
    miss("NET-05289", "WNC6600-500-D-AC", MP, zol("迈普 WNC6600-500-D-AC"),
         "产品页的列是 WNC6600-500-AC，没有带D的这一列。没有把500写成交换容量。"),
    miss("NET-05290", "WNC6600-60-D-AC", MP, zol("迈普 WNC6600-60-D-AC"),
         "产品页没有标题正好是 WNC6600-60-D-AC 的列。没有把60写成交换容量。"),
    miss("NET-05291", "WNC6600-AC", MP, zol("迈普 WNC6600-AC"),
         "产品页没有不带数字后缀的 WNC6600-AC 这一列。没有抄只写了1U的 WNC6600，AC 也没有写成整机功耗。"),
    miss("NET-05292", "WNC6600-AC-L", MP, zol("迈普 WNC6600-AC-L"),
         "产品页的授权行是 WNC6600-L-32、L-64、L-128，不是 WNC6600-AC-L。没有抄主机口数。"),
    review("NET-05293", "MS10S-2SSC", MAISSN, PMS10,
           "中关村标题是迈森MS10S-2SSC。端口数量写8个，端口描述写8个千兆电口、2个千兆SFP和1个Console。两栏对不上，没有写入。没有从型号里的2猜口数。背板带宽是暂无数据。电源功率一栏写的是100-240V，没有当成整机功耗。"),
    miss("NET-05296", "路由器极速版", MEIZU, "https://detail.meizu.com/item/router_f1.html",
         "魅族商城标题是魅族路由器极速版，页面没有端口表。频段筛选项没有当成规格。没有从评测抄口数，也没有抄路由器 mini 的5伏适配器。"),
    miss("NET-05306", "Vanguard 6425", MOTO, zol("摩托罗拉 Vanguard 6425"),
         "摩托罗拉官网和中关村都没有标题正好是 Vanguard 6425 的槽位列。没有从6425猜槽位，也没有抄 C1L、CX2、M2、MX1 的口数。"),
    miss("NET-05307", "Vanguard 6430", MOTO, zol("摩托罗拉 Vanguard 6430"),
         "没有标题正好是 Vanguard 6430 的槽位列。没有抄 Vanguard 6425 或其他 Vanguard。"),
    miss("NET-05308", "Vanguard 6435", MOTO, zol("摩托罗拉 Vanguard 6435"),
         "没有标题正好是 Vanguard 6435 的槽位列。没有从6435猜槽位。"),
    miss("NET-05309", "Vanguard 6450", MOTO, zol("摩托罗拉 Vanguard 6450"),
         "没有标题正好是 Vanguard 6450 的槽位列。没有抄 Vanguard 6455。"),
    miss("NET-05310", "Vanguard 6455", MOTO, zol("摩托罗拉 Vanguard 6455"),
         "没有标题正好是 Vanguard 6455 的槽位列。没有抄 Vanguard 6560。"),
    miss("NET-05311", "Vanguard 6560", MOTO, zol("摩托罗拉 Vanguard 6560"),
         "没有标题正好是 Vanguard 6560 的槽位列。没有从6560猜槽位，也没有抄 C1L 的1个千兆WAN加3个千兆LAN。"),
    miss("NET-05313", "3G路由器", MOYING, zol("魔影 3G路由器"),
         "中关村没有标题正好是魔影3G路由器的端口列。没有抄魔豆 M101 的1个WAN加2个LAN。"),
    review("NET-05317", "WiFi Beacon 1", NOKIA, PNOKIA,
           "诺基亚用户手册这一节的标题是 Beacon 1，写1个千兆WAN和3个千兆LAN。现官网 WiFi Beacon 1.1 页面写 Beacon 1 的LAN是1个千兆口。两处口数对不上，没有写入。没有抄 Beacon 3 的3x3和4x4。"),
    exact("NET-05318", "WiFi Beacon 3", NOKIA, PNOKIA,
          "1个千兆WAN，3个千兆LAN；2.4GHz 3x3，5GHz 4x4",
          "诺基亚用户手册技术规格这一节的标题是 Beacon 3。以太网是1个千兆WAN和3个千兆LAN。2.4GHz是3x3，5GHz是4x4 MU-MIMO。没有和 Beacon 1 并。160*94*94mm不是U。",
          [("接口", "端口", "1个千兆WAN口，3个千兆LAN口"),
           ("无线", "无线规格", "2.4GHz 3x3 802.11b/g/n，5GHz 4x4 802.11ac MU-MIMO")],
          pdf="nokia", site="诺基亚", source_name="诺基亚"),
    miss("NET-05320", "T626FS", AOPRE, zol("欧柏 T626FS"),
         "官网打开到的是 T626FS系列和 T626FS-SC2，不是标题正好为 T626FS 的那一列。没有从6猜口数，也没有抄 T628GS-SFP。"),
    third("NET-05321", "T628GS-SFP", AOPRE, PT628,
          "8个千兆RJ45口，2个千兆SFP口；背板带宽28Gbps",
          "官网没有标题正好是 T628GS-SFP 的页面，打开到的是 T628GS-M-SFP。中关村标题是 aopre T628GS-SFP。端口描述是8个RJ45和2个1000Base-FX SFP，端口数量是10个，两栏一致。背板带宽28Gbps。电源功率5W没有当成整机功耗。SFP没有去掉。没有抄 T682G-SFP 的14.88Mpps。",
          [("接口", "端口", "8个10/100/1000M RJ45口，2个1000Base-FX SFP口"),
           ("性能", "背板带宽", "28Gbps")]),
    miss("NET-05322", "T648GS-SFP", AOPRE, zol("欧柏 T648GS-SFP"),
         "官网打开到的是 T648GST4-M-SFP，不是 T648GS-SFP。中关村没有标题正好是 T648GS-SFP 的端口列。没有从48猜口数，也没有抄下一条 T6416GS-SFP。"),
    third("NET-05324", "T6016GS", AOPRE, PT6016,
          "16个千兆RJ45口；背板带宽48Gbps",
          "中关村标题是 aopre T6016GS。端口数量是16个，端口描述是16个10/100/1000M RJ45口，两栏一致。背板带宽48Gbps。直流电压没有当成整机功耗。没有从16猜口数，也没有抄 T6416GS-SFP。",
          [("接口", "端口", "16个10/100/1000M RJ45口"),
           ("性能", "背板带宽", "48Gbps")]),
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
    if len(ROWS) != 50 or len(seen) != len(set(seen)):
        raise RuntimeError(len(ROWS))
    if counts != {"完全匹配": 6, "三方": 2, "仍未找到": 40, "待核": 2}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 25:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46771:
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
    for standard_id in HELD:
        if one(db, standard_id).spec_product_id:
            raise RuntimeError(standard_id)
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
    if len(new_ids) != 8 or new_ids[0] <= 46771 or new_ids != list(range(new_ids[0], new_ids[0] + 8)):
        raise RuntimeError(new_ids)
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9]:
            raise RuntimeError(row["standard_id"])
        if item.rack_units != old[10] or item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if not item.spec_product_id or item.spec_product_id <= 46771:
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
    detail, params, pending, third_sheet, alias = wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"], wb["并入别名"]
    if detail.cell(3818, 2).value != "NET-05245" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if detail.cell(3075, 2).value != "NET-04268" or detail.cell(3075, 5).value != "待核":
        raise SystemExit("待核行")
    if pending.cell(237, 2).value != "NET-05197" or pending.max_row != 237 or third_sheet.max_row != 545 or alias.max_row != 40 or params.max_row != 8108:
        raise SystemExit(f"附表边界不对 {pending.max_row} {third_sheet.max_row} {alias.max_row} {params.max_row}")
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
        if row["disposition"] == "待核":
            pending_row = pending.max_row + 1
            for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending, pending_row, col, value)
    if [detail.cell(3075, col).value for col in range(1, 17)] != held:
        raise SystemExit("待核行被改")
    if detail.cell(3818, 2).value != "NET-05245" or detail.cell(START, 2).value != "NET-05246" or detail.cell(3868, 2).value != "NET-05324":
        raise SystemExit("追加不对")
    if detail.cell(3869, 2).value or pending.max_row != 239 or pending.cell(239, 2).value != "NET-05317" or third_sheet.max_row != 547 or alias.max_row != 40 or params.max_row != 8133:
        raise SystemExit(f"params {params.max_row} pending {pending.max_row} {pending.cell(pending.max_row, 2).value} third {third_sheet.max_row}")
    detail.auto_filter.ref = "A1:P3868"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    pending.auto_filter.ref = f"A1:F{pending.max_row}"
    third_sheet.auto_filter.ref = f"A1:H{third_sheet.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 6，系列级参数 0，三方 2，仍未找到 40，待核 2，并入别名 0。WNC6600 四款和 WA2600-815-PE、Beacon 3 按各自标题写入。迈森 MS10S-2SSC 和 WiFi Beacon 1 口数对不上，没有写入。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 6, 0, 2, 40, 2, 0)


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
