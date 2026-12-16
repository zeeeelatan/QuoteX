"""补 NET-02938 到 NET-02990 里还没有规格页的 50 条。

跳过已有规格的 AR651、AR651F-Lite、AR651W。不改 NET-02938 之前的行。
"""
from __future__ import annotations

import os
import subprocess
from datetime import datetime
from pathlib import Path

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
BATCH = "网络规格补采20261216-b46"
HW = "华为/HUAWEI"
AR6 = "https://support.huawei.com/enterprise/zh/doc/EDOC1100041470/"
MISS = "已打开同文档里相邻型号的硬件描述，没有标题是该型号的那一节。"
SKIPPED = {"NET-02943": 41789, "NET-02945": 41790, "NET-02950": 41791}
C651 = AR6 + "b416a60a"
U4 = AR6 + "7c718e44"
W8 = AR6 + "8c091a30"
X4 = AR6 + "2cc1adcc"
X8 = AR6 + "b5c8fc76"
W657 = AR6 + "927fef68"
AR720 = "https://support.huawei.com/enterprise/en/doc/EDOC1100300717/72b0a3cc/ar720"
AR730 = "https://support.huawei.com/enterprise/en/doc/EDOC1100300717/3800bb6d/ar730"
FE_S = "https://support.huawei.com/enterprise/en/doc/EDOC1000127105/73c921f5/ar2201-48fe-s"
INSTALL = "https://support.huawei.com/enterprise/en/doc/EDOC1100316397/5a86b3ab/installing-a-router-in-a-cabinet-using-front-and-rear-mounting-brackets"
CHASSIS = "https://support.huawei.com/enterprise/en/doc/EDOC1100213474/3f525d67/chassis"
POWER = "https://support.huawei.com/enterprise/zh/doc/EDOC1000061500/20235ae8"
ATN = "https://support.huawei.com/enterprise/zh/routers/atn-900-pid-250590447"
AE = "https://support.huawei.com/enterprise/zh/doc/EDOC1100560093/5cf17d7d"
CX = "https://support.huawei.com/enterprise/zh/category/routers-pid-1482607112869?submodel=doc"
AX2 = "https://consumer.huawei.com/cn/routers/ax2-pro/specs/"
AX3 = "https://consumer.huawei.com/cn/support/content/zh-cn00926626/"
AX6 = "https://consumer.huawei.com/cn/routers/ax6/specs/"
E5573 = "https://consumer.huawei.com/mx/routers/e5573/specs/"


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def exact(standard_id, model, url, summary, basis, fields, rack=None):
    return {
        "standard_id": standard_id, "model": model, "disposition": "完全匹配", "url": url,
        "summary": summary, "basis": basis, "fields": fields, "rack": rack,
        "confidence": "高", "source_kind": "官网", "source_name": "华为", "channel": "官网",
        "level": "A", "method": "官网文档/型号精确匹配", "note": "官网规格页点名该型号。",
    }


def third(standard_id, model, url, summary, basis, fields):
    return {
        "standard_id": standard_id, "model": model, "disposition": "三方", "url": url,
        "summary": summary, "basis": basis, "fields": fields, "rack": None,
        "confidence": "低", "source_kind": "三方", "source_name": "中关村在线", "channel": "三方",
        "level": "C", "method": "三方页面/型号精确匹配", "note": "官网没有该订货号的规格表，中关村参数页标题对上。",
    }


def miss(standard_id, model, url, basis=MISS):
    return {"standard_id": standard_id, "model": model, "disposition": "仍未找到", "url": url, "basis": basis, "fields": [], "rack": None}


def pending(standard_id, model, url, basis):
    return {"standard_id": standard_id, "model": model, "disposition": "待核", "url": url, "basis": basis, "fields": [], "rack": None}


WRITTEN = [
    exact("NET-02944", "AR651C", C651,
          "WAN 2个千兆电口加2个千兆光口，LAN 8个千兆电口；内存1GB，闪存1GB；机箱高度1U；部件号02352RLG",
          "小节标题是 AR651C。描述里的 10 个千兆电口是 8 个 LAN 加 2 个 WAN。没有抄已有的 AR651。",
          rows(("接口", "端口", "标配：WAN 2个千兆电口和2个千兆光口，LAN 8个千兆电口"),
               ("系统", "内存", "内存1GB，四核1.2GHz"),
               ("存储", "闪存", "闪存1GB"),
               ("结构", "高度", "机箱高度1U")),
          rack=1.0),
    exact("NET-02947", "AR651U-A4", U4,
          "WAN 2个千兆Combo，LAN 8个千兆电口；内存4GB，闪存1GB；部件号50010484",
          "小节标题是 AR651U-A4，不带 LTE 单板。没有抄 AR651U-A4-L4EA 或 L6EA，也没有抄已有的 AR651。",
          rows(("接口", "端口", "标配：WAN 2个千兆Combo，LAN 8个千兆电口"),
               ("系统", "内存", "内存4GB，四核1.4GHz"),
               ("存储", "闪存", "闪存1GB"))),
    exact("NET-02951", "AR651W-8P", W8,
          "WAN 2个千兆Combo，LAN 8个千兆电口支持PoE，另有Wi-Fi；内存2GB，闪存1GB；部件号50010492",
          "小节标题是 AR651W-8P。口数来自这一节的密度表。150瓦是 PoE 适配器，不是整机功耗。没有抄已有的 AR651W。",
          rows(("接口", "端口", "标配：WAN 2个千兆Combo，LAN 8个千兆电口支持PoE，另有Wi-Fi"),
               ("系统", "内存", "内存2GB，四核1.4GHz"),
               ("存储", "闪存", "闪存1GB"))),
    exact("NET-02952", "AR651W-X4", X4,
          "WAN 2个千兆Combo，LAN 4个千兆电口加3个Wi-Fi天线；内存16GB；最大功耗37瓦，典型32瓦；机箱高度1U；部件号02351RHE",
          "小节标题是 AR651W-X4。口数来自密度表，没有按 X4 猜。60瓦是适配器输出。没有抄 AR651W-8P。",
          rows(("接口", "端口", "标配：WAN 2个千兆Combo，LAN 4个千兆电口和3个Wi-Fi天线"),
               ("系统", "内存", "内存16GB，四核2.2GHz"),
               ("电源", "功耗", "最大功耗37瓦，典型功耗32瓦"),
               ("结构", "高度", "机箱高度1U")),
          rack=1.0),
    exact("NET-02953", "AR651-X8", X8,
          "WAN 2个千兆Combo，LAN 4个千兆电口；内存16GB；最大功耗39瓦，典型35瓦；机箱高度1U；部件号02351RHF",
          "小节标题是 AR651-X8。口数来自密度表，没有按 X8 猜。60瓦是适配器输出。没有抄 AR651W-X4。",
          rows(("接口", "端口", "标配：WAN 2个千兆Combo，LAN 4个千兆电口"),
               ("系统", "内存", "内存16GB，八核2.2GHz"),
               ("电源", "功耗", "最大功耗39瓦，典型功耗35瓦"),
               ("结构", "高度", "机箱高度1U")),
          rack=1.0),
    exact("NET-02956", "AR720", AR720,
          "WAN 2个千兆Combo，LAN 8个千兆电口；内存4GB，闪存1GB；机箱高度1U；部件号02354GBG-001",
          "小节标题是 AR720。没有抄 AR730 的万兆口。",
          rows(("接口", "端口", "标配：WAN 2个千兆Combo，LAN 8个千兆电口"),
               ("系统", "内存", "内存4GB，四核1.4GHz"),
               ("存储", "闪存", "闪存1GB"),
               ("结构", "高度", "机箱高度1U")),
          rack=1.0),
    exact("NET-02957", "AR730", AR730,
          "WAN 2个千兆Combo加1个万兆光口，LAN 8个千兆电口加1个千兆Combo；内存4GB，闪存1GB；机箱高度1U；部件号02354GBM-001",
          "小节标题是 AR730。没有抄 AR720。",
          rows(("接口", "端口", "标配：WAN 2个千兆Combo和1个万兆光口，LAN 8个千兆电口和1个千兆Combo"),
               ("系统", "内存", "内存4GB，四核1.4GHz"),
               ("存储", "闪存", "闪存1GB"),
               ("结构", "高度", "机箱高度1U")),
          rack=1.0),
    exact("NET-02959", "AR2201-48FE-S", FE_S,
          "WAN 1个千兆Combo加1个千兆电口，LAN 48个百兆电口；内存512MB，闪存512MB；最大功耗40瓦，典型35瓦；高度43.6毫米，页面没有写U；部件号02356733",
          "小节标题是 AR2201-48FE-S。没有抄已经写入的 AR2201-48FE。60瓦是电源输出。",
          rows(("接口", "端口", "标配：WAN 1个千兆Combo和1个千兆电口，LAN 48个百兆电口"),
               ("系统", "内存", "内存512MB，双核533MHz"),
               ("存储", "闪存", "闪存512MB"),
               ("电源", "功耗", "最大功耗40瓦，典型功耗35瓦"))),
    exact("NET-02973", "路由 AX2 Pro", AX2,
          "4个千兆网口，WAN和LAN自适应；内存128MB，机身存储128MB；功耗小于12瓦；高度39毫米，页面没有写U",
          "官网规格页标题是华为路由 AX2 Pro。没有改名，也没有抄 AX3 Pro 或 AX6。理论协商速率不写成已配置值。",
          rows(("接口", "端口", "4个千兆网口，WAN和LAN自适应"),
               ("系统", "内存", "内存128MB"),
               ("存储", "闪存", "机身存储128MB"),
               ("电源", "功耗", "功耗小于12瓦"))),
    exact("NET-02990", "随行WiFi（E5573）", E5573,
          "Wi-Fi 802.11b/g/n；宽度58毫米，重量75克；页面没有写U",
          "官网规格页标题是 HUAWEI E5573。电池一行把 1500 毫安时和 41.7 瓦时写在一起，对不上，所以不写电池。没有把中文商品名改成订货号。",
          rows(("无线", "制式", "Wi-Fi 802.11b/g/n"),
               ("结构", "尺寸", "宽度58毫米，重量75克"))),
    third("NET-02976", "B310As-852", "https://detail.zol.com.cn/1162/1161661/param.shtml",
          "1个百兆LAN/WAN复用口；功耗小于6瓦；尺寸180.74×126×36毫米",
          "中关村参数页标题是 B310As-852。没有抄不带 As-852 的 B310。最高传输速率不写成已配置值。",
          rows(("接口", "端口", "1个10/100Mbps LAN/WAN复用口"),
               ("电源", "功耗", "功耗小于6瓦"),
               ("结构", "尺寸", "180.74×126×36毫米，重量226克"))),
    third("NET-02977", "B315（B315s-936）", "https://detail.zol.com.cn/ProductComp_param_1148846.html",
          "3个LAN口加1个WAN/LAN自适应口；功耗小于12瓦；尺寸186×139×46毫米",
          "中关村参数页标题带 B315s-936。没有抄不带 s-936 的 B315。",
          rows(("接口", "端口", "3个LAN口，1个WAN/LAN自适应口"),
               ("电源", "功耗", "功耗小于12瓦"),
               ("结构", "尺寸", "186×139×46毫米，重量275克"))),
    third("NET-02981", "随行WiFi 2 mini（E8372h-155）", "https://detail.zol.com.cn/1213/1212051/param.shtml",
          "Wi-Fi 802.11b/g/n；尺寸94×30×14毫米，重量40克",
          "中关村参数页标题带 E8372h-155。最高传输速率不写成已配置值。",
          rows(("无线", "制式", "Wi-Fi 802.11b/g/n"),
               ("结构", "尺寸", "94×30×14毫米，重量40克"))),
    third("NET-02982", "随行WiFi 2 Pro（E5885Ls-93a）", "https://detail.zol.com.cn/1175/1174798/param.shtml",
          "1个自适应网口；双频Wi-Fi；电池6400毫安时；尺寸112×69.2×23毫米",
          "中关村参数页标题带 E5885Ls-93a。最高传输速率不写成已配置值。",
          rows(("接口", "端口", "1个自适应RJ45网口"),
               ("无线", "制式", "Wi-Fi 802.11b/g/n/ac，2.4GHz和5GHz"),
               ("电源", "电池", "电池6400毫安时"),
               ("结构", "尺寸", "112×69.2×23毫米，重量195克"))),
    third("NET-02983", "随行WiFi 2 畅享版（E5572-855）", "https://detail.zol.com.cn/wireless_router/index1247844.shtml",
          "Wi-Fi 802.11b/g/n，2.4GHz；尺寸96.8×58×12.8毫米，重量40克",
          "中关村页面标题带 E5572-855。没有抄 E5577Bs-937。最高传输速率不写成已配置值。",
          rows(("无线", "制式", "Wi-Fi 802.11b/g/n，2.4GHz"),
               ("结构", "尺寸", "96.8×58×12.8毫米，重量40克"))),
    third("NET-02986", "随行WiFi 3（E5576-855）", "https://detail.zol.com.cn/1328/1327106/param.shtml",
          "Wi-Fi 802.11b/g/n，2.4GHz；电池1500毫安时；尺寸100×58×14毫米，重量72克",
          "中关村参数页标题带 E5576-855。对比页把 B315 的网口抄过来，不采用。最高传输速率不写成已配置值。",
          rows(("无线", "制式", "Wi-Fi 802.11b/g/n，2.4GHz"),
               ("电源", "电池", "电池1500毫安时"),
               ("结构", "尺寸", "100×58×14毫米，重量72克"))),
    third("NET-02987", "随行WiFi Plus（E5771s-852）", "https://detail.zol.com.cn/881/880580/param.shtml",
          "Wi-Fi 802.11b/g/n；内存128MB，闪存128MB；功耗4瓦；电池9600毫安时；尺寸116.69×73.45×23.38毫米",
          "中关村参数页标题带 E5771s-852。没有抄 E5771s-856。NAND 记闪存，DDR 记内存。",
          rows(("无线", "制式", "Wi-Fi 802.11b/g/n"),
               ("系统", "内存", "内存128MB"),
               ("存储", "闪存", "闪存128MB"),
               ("电源", "功耗", "功耗4瓦，电池9600毫安时"),
               ("结构", "尺寸", "116.69×73.45×23.38毫米，重量235克"))),
]

UNWRITTEN = [
    miss("NET-02938", "AR6300", C651),
    miss("NET-02939", "AR6300C-S", C651),
    miss("NET-02940", "AR6300-S", C651),
    miss("NET-02941", "AR6700", INSTALL, "已打开安装表里的 AR6710，没有标题是 AR6700 的硬件描述。"),
    miss("NET-02942", "AR8000", INSTALL, "已打开安装表里的 AR8140，没有标题是 AR8000 的硬件描述。"),
    miss("NET-02946", "AR651-LTE6EA", C651),
    miss("NET-02948", "AR651U-A4-L4EA", U4),
    miss("NET-02949", "AR651U-A4-L6EA", U4),
    miss("NET-02954", "AR657", W657),
    pending("NET-02955", "AR657W", W657, "同一节的订购描述写了 VDSL，技术指标的 WAN 只写 2 个千兆 Combo，端口对不上，整行待核，不写库。"),
    miss("NET-02958", "AR8140-12G10XG", CHASSIS, "已打开 AR8000 系列机箱目录，没有标题是 AR8140-12G10XG 的规格表。"),
    miss("NET-02960", "AR550-24FE-D-H", POWER, "已打开电源配置表，没有标题是该型号的硬件描述。"),
    miss("NET-02961", "AR550-8FE-D-H", POWER, "已打开电源配置表，没有标题是该型号的硬件描述。"),
    miss("NET-02962", "AT815SN", ATN, "已打开 ATN 900 文档目录，没有标题是 AT815SN 的硬件描述。"),
    miss("NET-02963", "ATN905", ATN),
    miss("NET-02964", "ATN905-F", ATN),
    miss("NET-02965", "ATN910", ATN),
    miss("NET-02966", "ATN910B", ATN),
    miss("NET-02967", "ATN910C", ATN),
    miss("NET-02968", "ATN910I", ATN),
    miss("NET-02969", "ATN950", ATN),
    miss("NET-02970", "ATN950B", ATN),
    miss("NET-02971", "AE901MA-LR", AE, "已打开的是 AE 905S 模块，没有标题是 AE901MA-LR 的那一节。"),
    miss("NET-02972", "AE901MX-LR", AE, "已打开的是 AE 905S 模块，没有标题是 AE901MX-LR 的那一节。"),
    miss("NET-02974", "AX3 Pro", AX3, "已打开该型号的接口说明，没有口数和内存，不从 AX2 Pro 补。"),
    miss("NET-02975", "路由AX6", AX6, "已打开标题是华为路由 AX6 (new) 的规格页，没有标题是路由AX6的那一节。"),
    miss("NET-02978", "CX6608", CX, "已打开路由器文档目录，没有标题是 CX6608 的硬件描述。"),
    miss("NET-02979", "CX6620", CX, "已打开路由器文档目录，没有标题是 CX6620 的硬件描述。"),
    miss("NET-02980", "喵王E5730s", AX2, "已打开华为消费者规格页，没有标题是喵王E5730s的那一节。"),
    miss("NET-02984", "随行WiFi 2（E5577Bs-937）", "https://detail.zol.com.cn/wireless_router/index1247844.shtml", "已打开 E5572-855 的参数页，没有标题是 E5577Bs-937 的那一节。"),
    miss("NET-02985", "随行WiFi 3 Pro", "https://consumer.huawei.com/cn/support/content/zh-cn15874755/", "兼容清单把随行WiFi 3 Pro 写成 E5783-836，不是该商品名自己的规格表，不抄订货号。"),
    miss("NET-02988", "随行WiFi Plus（E5771s-856）", "https://detail.zol.com.cn/881/880580/param.shtml", "已打开 E5771s-852 的参数页，没有标题是 E5771s-856 的那一节。"),
    miss("NET-02989", "随行WiFi Pro（E5771h-937）", "https://detail.zol.com.cn/881/880580/param.shtml", "已打开 E5771s-852 的参数页，没有标题是 E5771h-937 的那一节。"),
]
TARGETS = WRITTEN + UNWRITTEN


def blob(row: dict) -> str:
    return (row.get("summary") or "") + "".join(value for _, _, value in row["fields"])


def check_lists() -> None:
    ids = [row["standard_id"] for row in TARGETS]
    if len(ids) != 50 or len(set(ids)) != 50 or set(ids) & set(SKIPPED):
        raise RuntimeError("range")
    if int(min(ids).split("-")[1]) != 2938 or int(max(ids).split("-")[1]) != 2990:
        raise RuntimeError("ends")
    text = {row["standard_id"]: blob(row) for row in WRITTEN}
    need = {
        "NET-02944": ("02352RLG", "内存1GB", "2个千兆光口"),
        "NET-02947": ("50010484", "内存4GB"),
        "NET-02951": ("50010492", "PoE", "内存2GB"),
        "NET-02952": ("02351RHE", "4个千兆", "37瓦"),
        "NET-02953": ("02351RHF", "八核", "39瓦"),
        "NET-02956": ("02354GBG", "8个千兆"),
        "NET-02957": ("02354GBM", "万兆"),
        "NET-02959": ("02356733", "48个百兆", "40瓦"),
        "NET-02973": ("128MB", "小于12瓦", "4个千兆"),
        "NET-02976": ("小于6瓦", "10/100"),
        "NET-02987": ("闪存128MB", "内存128MB", "9600"),
        "NET-02990": ("58毫米", "75克"),
    }
    ban = {
        "NET-02944": ("内存2GB", "Combo", "万兆"),
        "NET-02947": ("50010483", "万兆", "16GB"),
        "NET-02951": ("16GB", "37瓦", "150瓦"),
        "NET-02952": ("8个千兆", "八核", "39瓦", "60瓦"),
        "NET-02953": ("Wi-Fi", "37瓦", "60瓦", "02351RHE"),
        "NET-02956": ("万兆", "02354GBM"),
        "NET-02957": ("02354GBG",),
        "NET-02959": ("02354244", "1U"),
        "NET-02973": ("256MB", "AX6", "7141"),
        "NET-02987": ("856",),
        "NET-02990": ("41.7", "1500"),
    }
    for key, words in need.items():
        if any(word not in text[key] for word in words) or any(word in text[key] for word in ban.get(key, ())):
            raise RuntimeError(key)
    if any(row.get("downlink") or row.get("uplink") for row in TARGETS):
        raise RuntimeError("ports")
    counts = {}
    for row in TARGETS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"完全匹配": 10, "三方": 7, "仍未找到": 32, "待核": 1}:
        raise RuntimeError(counts)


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


def apply(db: Session) -> None:
    check_lists()
    prices = {}
    for row in TARGETS:
        device = one(db, row["standard_id"])
        if device.model != row["model"] or device.manufacturer != HW or device.spec_product_id or device.is_archived:
            raise RuntimeError(row["standard_id"])
        prices[row["standard_id"]] = (device.template_id, device.original_price, device.rack_units, device.alias)
    kept = {}
    for skipped, spec_id in SKIPPED.items():
        device = one(db, skipped)
        if device.spec_product_id != spec_id:
            raise RuntimeError(skipped)
        kept[skipped] = (device.spec_product_id, device.alias, device.template_id, device.original_price, device.model, device.rack_units, device.spec_summary)
    neighbor = one(db, "NET-02852")
    neighbor_snap = (neighbor.spec_product_id, neighbor.model, neighbor.original_price, neighbor.template_id)
    dump_database()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=device.manufacturer, series=device.series, model=device.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site="华为", page_url=row["url"], collect_date="2026-12-16",
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"], pdf_filename=None,
        )
        db.add(spec)
        db.flush()
        for index, (section, name, value) in enumerate(row["fields"]):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        device.spec_product_id = spec.id
        device.spec_match_method = row["method"]
        device.source_level = row["level"]
        device.source_url = row["url"]
        device.evidence_file = None
        device.spec_summary = row["summary"]
        device.switching_cap_gbps = None
        device.downlink_ports = None
        device.uplink_ports = None
        if row["rack"] is not None:
            device.rack_units = row["rack"]
    db.flush()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        template_id, original_price, old_rack, alias = prices[row["standard_id"]]
        if device.template_id != template_id or device.original_price != original_price or device.alias != alias:
            raise RuntimeError(row["standard_id"])
        if device.downlink_ports or device.uplink_ports:
            raise RuntimeError(row["standard_id"])
        if row["rack"] is None and float(device.rack_units or 0) != float(old_rack or 0):
            raise RuntimeError(row["standard_id"])
        if row["rack"] is not None and float(device.rack_units or 0) != float(row["rack"]):
            raise RuntimeError(row["standard_id"])
    for skipped, snap in kept.items():
        device = one(db, skipped)
        if (device.spec_product_id, device.alias, device.template_id, device.original_price, device.model, device.rack_units, device.spec_summary) != snap:
            raise RuntimeError(skipped)
    if (one(db, "NET-02852").spec_product_id, one(db, "NET-02852").model, one(db, "NET-02852").original_price, one(db, "NET-02852").template_id) != neighbor_snap:
        raise RuntimeError("AR2201-48FE")
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, third, pending = wb["明细"], wb["参数明细"], wb["三方来源"], wb["待核"]
    if detail.max_row != 2318 or detail.cell(2318, 2).value != "NET-02937":
        raise SystemExit(f"明细边界不对 {detail.max_row}")
    if third.max_row != 382 or pending.max_row != 191 or wb["并入别名"].max_row != 31:
        raise SystemExit("附表边界不对")
    tail = [detail.cell(2318, col).value for col in range(1, 17)]
    existing = {detail.cell(row, 2).value for row in range(2, detail.max_row + 1)}
    third_added = pending_added = 0
    for row in sorted(TARGETS, key=lambda item: int(item["standard_id"].split("-")[1])):
        if row["standard_id"] in existing or row["standard_id"] in SKIPPED:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        excel_row = detail.max_row + 1
        values = [
            "网络", row["standard_id"], HW, row["model"], row["disposition"], row["model"], "",
            row.get("url"), None, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
            row.get("confidence"), row.get("source_kind"), row.get("source_name"),
            None if written else row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, excel_row, col, value)
        if written:
            for section, name, value in row["fields"]:
                excel_row = params.max_row + 1
                for col, cell in enumerate(["网络", row["standard_id"], HW, row["model"], row["disposition"], section, name, value], 1):
                    _put(params, excel_row, col, cell)
            if row["disposition"] == "三方":
                third_added += 1
                excel_row = third.max_row + 1
                for col, cell in enumerate(["网络", row["standard_id"], HW, row["model"], row["source_name"], row["url"], "低", row["basis"]], 1):
                    _put(third, excel_row, col, cell)
        if row["disposition"] == "待核":
            pending_added += 1
            excel_row = pending.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], HW, row["model"], row["url"], row["basis"]], 1):
                _put(pending, excel_row, col, cell)
    if detail.max_row != 2368 or detail.cell(2319, 2).value != "NET-02938" or detail.cell(2368, 2).value != "NET-02990":
        raise SystemExit(f"追加不对 {detail.max_row}")
    if [detail.cell(2318, col).value for col in range(1, 17)] != tail:
        raise SystemExit("2318 被改了")
    if third_added != 7 or pending_added != 1 or third.max_row != 389 or pending.max_row != 192 or wb["并入别名"].max_row != 31:
        raise SystemExit("附表行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third.auto_filter.ref = f"A1:H{third.max_row}"
    pending.auto_filter.ref = f"A1:F{pending.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-02938 至 NET-02990 跳过已有规格的 3 条后这 50 条：完全匹配 10，系列级参数 0，三方 7，仍未找到 32，待核 1，并入别名 0。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 10, 0, 7, 32, 1, 0)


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
