"""补 NET-02497 到 NET-02550 里还没有规格页的 50 条。

跳过已有规格的 4 条。灵耀不抄 TUF，WL 后缀、华宋口数和华为 Pro 不混抄。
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
MAIN_PDF = Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs")
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
BATCH = "网络规格补采20261216-b38"
AS = "华硕/ASUS"
HS = "华宋/HVASSOU"
HW = "华为/HUAWEI"
SKIPPED = {"NET-02499", "NET-02500", "NET-02527", "NET-02541"}
PDFS = {
    "wl300g": "网络-华硕/wl-300g.pdf",
    "wl330g": "网络-华硕/wl-330g.pdf",
    "wl330ge": "网络-华硕/wl-330ge.pdf",
    "wl330n": "网络-华硕/wl-330n.pdf",
    "wl520gu": "网络-华硕/wl-520gu.pdf",
    "wl530g": "网络-华硕/wl-530g.pdf",
}


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def item(**kwargs):
    kwargs.setdefault("rack", None)
    kwargs.setdefault("fields", [])
    kwargs.setdefault("pdf", None)
    kwargs.setdefault("brand", AS)
    return kwargs


def exact(standard_id, model, url, summary, basis, fields, pdf=None, brand=AS, source="华硕", note="官网文档标题点名该型号。"):
    return item(
        standard_id=standard_id, model=model, disposition="完全匹配", url=url, brand=brand,
        source_name=source, source_kind="官网", confidence="高", channel="官网",
        level="A", method="官网文档/型号精确匹配", note=note,
        basis=basis, summary=summary, fields=fields, pdf=pdf,
    )


def third(standard_id, model, url, summary, basis, fields, brand, source):
    return item(
        standard_id=standard_id, model=model, disposition="三方", url=url, brand=brand,
        source_name=source, source_kind="三方", confidence="低", channel="三方",
        level="C", method="三方页面/型号精确匹配", note="智慧城市网产品页，低置信。",
        basis=basis, summary=summary, fields=fields,
    )


def hold(standard_id, model, url, basis, brand=AS):
    return item(standard_id=standard_id, model=model, disposition="待核", url=url, basis=basis, brand=brand)


def miss(standard_id, model, basis, brand=AS, url=None):
    return item(standard_id=standard_id, model=model, disposition="仍未找到", url=url, basis=basis, brand=brand)


WRITTEN = [
    exact("NET-02503", "WL-300g",
          "https://www.asus.com/supportonly/wl-300g/helpdesk_manual/",
          "802.11g；外接天线接口；电源5伏1安",
          "英文手册封面是 WL-300g。电源要求写 UL 认证 5 伏 1 安。正文写拨开侧盖露出外接天线接口。没有写口速率，也没有抄 WL-300G Antenna。",
          rows(("无线", "标准", "IEEE 802.11g"),
               ("天线", "接口", "外接天线接口"),
               ("电源", "供电", "5伏1安")),
          pdf="wl300g"),
    exact("NET-02508", "WL-330g",
          "https://www.asus.com/supportonly/wl-330g/helpdesk_manual/",
          "802.11g最高54Mbps；两根内置3D倒F天线；86×62×17毫米；可用USB或直流供电，手册没有写电压",
          "英文规格摘要标题是 WL-330g specifications summary。两根内置 3D 倒 F 天线，尺寸 86×62×17 毫米，供电写随附直流线或 USB，没有写电压。没有抄 WL-330gE 的 10/100 口和 5 伏 2 安。",
          rows(("无线", "速率", "802.11g最高54Mbps，可回落到48、36、24、18、12、9和6Mbps；802.11b最高11Mbps"),
               ("天线", "配置", "两根内置3D倒F天线"),
               ("结构", "尺寸", "86×62×17毫米"),
               ("电源", "供电", "随附直流线或USB总线供电，手册没有写电压")),
          pdf="wl330g"),
    exact("NET-02509", "WL-330gE",
          "https://www.asus.com/supportonly/wl-330ge/helpdesk_manual/",
          "1个10/100 RJ45口；两根内置IFA天线，增益1.25dBi；直流5伏最大2安；86×62×17毫米，62克",
          "英文规格摘要标题是 WL-330gE specifications summary。1 个 RJ45 10/100，两根内置 IFA，增益 1.25dBi，直流 5 伏最大 2 安。没有抄 WL-330g 的 3D 天线。",
          rows(("接口", "局域网", "1个RJ45 10/100 BaseT，自动MDI-X，最高10/100Mbps"),
               ("天线", "配置", "两根内置IFA天线，增益1.25dBi"),
               ("电源", "供电", "交流100到240伏，直流5伏最大2安"),
               ("结构", "尺寸", "86×62×17毫米，不含适配器和线材62克")),
          pdf="wl330ge"),
    exact("NET-02510", "WL-330N",
          "https://www.asus.com/supportonly/wl-330n/helpdesk_manual/",
          "802.11n最高150Mbps，向下兼容802.11g；交流100到240伏；Micro USB直流或USB供电",
          "简体手册标题是 WL-330N。正文写 802.11n 最高 150Mbps，向下兼容 802.11g，适配器交流 100 到 240 伏，Micro USB 可直流或 USB 供电。没有写网口速率，也没有抄 WL-330N3G 或 WL-330NUL。",
          rows(("无线", "速率", "IEEE 802.11n，最高150Mbps，向下兼容802.11g"),
               ("电源", "供电", "通用电源适配器交流100到240伏；Micro USB直流或USB供电"),
               ("无线", "覆盖", "室内最远130英尺（40米），室外最远1000英尺（310米）")),
          pdf="wl330n"),
    exact("NET-02521", "WL-520gU",
          "https://www.asus.com/supportonly/wl-520gu/helpdesk_manual/",
          "WAN口和LAN1到LAN4；一个USB 2.0口；前面板印125M High Speed；适配器电压手册没有写",
          "英文手册只出现 WL-520GU。前面板印 125M High Speed，后面板是 WAN、LAN1 到 LAN4 和 USB 2.0。没有写口速率，也没有抄 WL-520gC。",
          rows(("接口", "端口", "1个WAN口，LAN1到LAN4，均为RJ-45，手册没有写口速率"),
               ("接口", "USB", "1个USB 2.0口"),
               ("无线", "面板", "前面板印有125M High Speed")),
          pdf="wl520gu"),
    exact("NET-02522", "WL-530g",
          "https://www.asus.com/supportonly/wl-530g/helpdesk_manual/",
          "4个10/100Base-T局域网口，另有宽带口但没有写该口速率；802.11g最高54Mbps；电源5伏2安",
          "英文手册封面写 WL-530g for 802.11g/b。正文写 4 个 10/100Base-T 局域网口，另有宽带口但没有写速率，电源 5 伏 2 安。没有抄 WL-530gV2。",
          rows(("接口", "局域网", "4个10/100Base-T以太网口"),
               ("接口", "宽带", "另有宽带口，手册没有写该口速率"),
               ("无线", "速率", "IEEE 802.11g最高54Mbps，向下兼容802.11b"),
               ("电源", "供电", "5伏2安")),
          pdf="wl530g"),
    third("NET-02528", "GD-PG501MN",
          "https://www.afzhan.com/st177769/product_14292093.html",
          "4个千兆PoE电口，1个千兆SC光口；背板带宽10Gbps写在规格文本里；2K MAC；190×130×35毫米",
          "智慧城市网产品页标题点名 GD-PG501MN。参数写 4 个千兆 PoE 电口和 1 个千兆 SC 光口。相关产品里的 GD-PG2602 没有抄。",
          rows(("接口", "端口", "4个10/100/1000M PoE供电口，1个千兆SC光口"),
               ("性能", "交换", "背板带宽10Gbps；MAC地址表2K；缓存8Mb"),
               ("电源", "供电", "交流110到240伏；PoE输出48伏；空载5瓦，4口PoE供电时65瓦"),
               ("结构", "尺寸", "190×130×35毫米，1.0千克")),
          HS, "智慧城市网"),
    third("NET-02534", "SG2602",
          "https://www.afzhan.com/st177769/product_14292092.html",
          "24个千兆电口，2个千兆SFP光口；交换容量52Gbps写在规格文本里；8K MAC；440×180×44毫米",
          "智慧城市网产品页标题点名 SG2602，特征段和规格段都是 24 个千兆电口加 2 个千兆 SFP。没有抄 SGW2804，也没有抄 SGW703。",
          rows(("接口", "端口", "24个10/100/1000M自适应电口，2个千兆SFP光口"),
               ("性能", "交换", "交换容量52Gbps；MAC地址表8K"),
               ("电源", "供电", "交流100到240伏；工作电压直流12伏3安"),
               ("结构", "尺寸", "440×180×44毫米")),
          HS, "智慧城市网"),
    exact("NET-02548", "5G CPE Pro 2",
          "https://consumer.huawei.com/cn/routers/5g-cpe-pro-2/specs/",
          "5G CPE Pro 2：1个WAN/LAN自适应千兆口和1个千兆LAN口；5G理论最高下行3.6Gbps、上行250Mbps；Wi-Fi 6双频并发理论最高2976Mbps；90×96.6×178毫米",
          "华为官网规格页标题是华为 5G CPE Pro 2。速率都按页面写成理论最高。WAN/LAN 自适应口没有拆进上下联列。没有抄 5G CPE Pro、5G随行Wi-Fi 或 5G随行WiFi Pro。",
          rows(("接口", "端口", "1个WAN/LAN自适应千兆口，1个千兆LAN口，1个电源口，1个Nano-SIM口"),
               ("无线", "蜂窝", "5G理论最高下行3.6Gbps、上行250Mbps；4G理论最高下行1.6Gbps、上行150Mbps"),
               ("无线", "Wi-Fi", "Wi-Fi 6，双频并发理论最高2976Mbps；5GHz理论最高2402Mbps，2.4GHz理论最高574Mbps"),
               ("结构", "尺寸", "90×96.6×178毫米，不含适配器约600克"),
               ("电源", "供电", "小于24瓦；交流100到240伏；直流12伏2安")),
          brand=HW, source="华为", note="官网规格页点名该型号。"),
]

UNWRITTEN = [
    miss("NET-02497", "AX6600M", "没有找到标题点名 AX6600M 的规格页。库内系列栏是 TUF Gaming，没有据此抄 TUF AX5400 或 TUF Gaming AX3000，也没有抄灵耀或 XD4。"),
    miss("NET-02498", "AX6600M国潮定制版", "没有找到标题点名 AX6600M国潮定制版 的规格页。没有抄 AX6600M。"),
    miss("NET-02501", "XD4灵耀小魔方", "没有找到标题点名 XD4灵耀小魔方 的规格页。没有抄 TUF AX5400 或 TUF Gaming AX3000。"),
    miss("NET-02502", "灵耀AX5400", "没有找到标题点名 灵耀AX5400 的规格页。没有抄 TUF AX5400 或 TUF Gaming AX3000。"),
    miss("NET-02504", "WL-300G Antenna", "没有找到标题点名 WL-300G Antenna 的规格页。WL-300g 手册里的外接天线接口不是这款天线，没有抄。"),
    hold("NET-02505", "WL-320gE",
         "https://www.asus.com/supportonly/wl-320ge/helpdesk_manual/",
         "包装清单写电源适配器直流5伏1安，技术规格写直流5伏最大2安。同一本手册冲突，不写入。没有抄 WL-320gP。"),
    miss("NET-02506", "WL-320gP", "没有拿到标题点名 WL-320gP 的手册。没有抄 WL-320gE。"),
    miss("NET-02507", "WL-330", "没有下载到标题点名 WL-330 的手册正文。没有抄 WL-330g。"),
    miss("NET-02511", "WL-330N3G", "没有下载到标题点名 WL-330N3G 的手册正文。没有抄 WL-330N。"),
    miss("NET-02512", "WL-330NUL", "华硕支持站能认出 WL-330NUL，但没有手册文件。没有抄 WL-330N。"),
    miss("NET-02513", "WL-500g", "支持站列出的是 Premium 手册，以及和 Deluxe 合订的简体手册。合订本没有拆出 WL-500g 自己的端口表，不写入。没有抄 WL-500G (Deluxe)。"),
    miss("NET-02514", "WL-500G (Deluxe)", "简体合订手册文件名带 Deluxe，但抽出来的正文没有分开 WL-500g 和 Deluxe 的端口表。不写入。"),
    miss("NET-02515", "WL-500g-C", "支持站只列出 WL-5XX 上网配置说明，不是该型号规格。没有抄 WL-500g。"),
    miss("NET-02516", "WL-500gP", "支持站没有英文或简体规格手册，只有韩文和 WL-5XX 通用说明。没有抄 WL-500gP V2。"),
    miss("NET-02517", "WL-500gP V2", "没有找到标题点名 WL-500gP V2 的规格页。没有抄 WL-500gP。"),
    miss("NET-02518", "WL-500g-x", "支持站把一份英文快启标成 WL-500g-X，解压后封面是 WL-520g。对不上，不写入。"),
    miss("NET-02519", "WL-500W", "支持站有英文手册条目，这次没有下载到正文。没有抄 WL-500g。"),
    miss("NET-02520", "WL-520gC", "英文 WL-520GU 手册没有出现 WL-520gC。和 GU 合订的快启没有拆开抄。"),
    miss("NET-02523", "WL-530gV2", "没有找到标题点名 WL-530gV2 的规格页。没有抄 WL-530g。"),
    miss("NET-02524", "WL-550gE", "简体手册抽不出规格正文。没有抄 WL-566gM。"),
    miss("NET-02525", "WL-566gM", "没有拿到标题点名 WL-566gM 的规格手册。没有抄 WL-550gE。"),
    miss("NET-02526", "GD-PG1000N", "华宋店铺页没有标题点名 GD-PG1000N 的产品。没有抄 GD-PG501MN 或 GD-PG2602。", HS),
    miss("NET-02529", "GD-PG901MN", "华宋店铺页没有标题点名 GD-PG901MN 的产品。没有抄 GD-PG501MN。", HS),
    miss("NET-02530", "SF1701G", "华宋店铺页没有标题点名 SF1701G 的产品。", HS),
    miss("NET-02531", "SFG901", "华宋店铺页没有标题点名 SFG901 的产品。店内 SFG201 不是这个型号，没有抄。", HS),
    miss("NET-02532", "SFW2626G2", "华宋店铺页没有标题点名 SFW2626G2 的产品。没有抄 SFW2828G4。", HS),
    hold("NET-02533", "SFW2828G4",
         "https://www.afzhan.com/st177769/product_11340749.html",
         "同一页指示灯写到 1-26，固定端口写 24 个百兆 SFP 加 4 个千兆光电复用口。口径对不上，不写入。", HS),
    miss("NET-02535", "SG501", "华宋店铺页没有标题点名 SG501 的产品。没有抄 SG2602。", HS),
    miss("NET-02536", "SG704", "华宋店铺页没有标题点名 SG704 的产品。没有抄 SG2602。", HS),
    miss("NET-02537", "SGW1002", "华宋店铺页没有标题点名 SGW1002 的产品。没有抄 SGW703 或 SGW2804。", HS),
    miss("NET-02538", "SGW2602", "华宋店铺页没有标题点名 SGW2602 的产品。没有抄 SGW2804。", HS),
    hold("NET-02539", "SGW2804",
         "https://www.afzhan.com/st177769/product_9667241.html",
         "同一页特征段写 2 个千兆 SFP，规格段写 4 个千兆 SFP。口径冲突，不写入。没有抄 SGW703。", HS),
    miss("NET-02540", "SGW2804T4", "华宋店铺页没有标题点名 SGW2804T4 的产品。没有抄 SGW2804。", HS),
    hold("NET-02542", "SYW2424G8",
         "https://www.afzhan.com/st177769/product_12007406.html",
         "产品页标题写 24光16光8电，正文固定端口写 24 个千兆 SFP 加 8 个千兆 COMBO。另一页标题是 24光8电。标题和正文冲突，不写入。", HS),
    miss("NET-02543", "SYW2812G24", "华宋店铺页没有标题点名 SYW2812G24 的产品。没有抄 SYW2424G8。", HS),
    miss("NET-02544", "SYW2828G8", "华宋店铺页没有标题点名 SYW2828G8 的产品。没有抄 SFW2828G4。", HS),
    miss("NET-02545", "4G路由 2", "华为官网现有路由器目录和按型号打开的地址都没有标题点名「4G路由 2」的参数。没有抄不带这个空格的 4G路由2 Pro。", HW),
    miss("NET-02546", "4G路由2 Pro", "没有找到标题点名 4G路由2 Pro 的官网参数页。没有抄带空格的 4G路由 2。", HW),
    miss("NET-02547", "5G CPE Pro", "没有找到标题点名 5G CPE Pro、且不带 Pro 2 的官网参数页。没有抄 5G CPE Pro 2。", HW),
    miss("NET-02549", "5G随行Wi-Fi", "没有找到标题点名 5G随行Wi-Fi 的官网参数页。没有抄不带连字符的 5G随行WiFi Pro。", HW),
    miss("NET-02550", "5G随行WiFi Pro", "没有找到标题点名 5G随行WiFi Pro 的官网参数页。没有抄 5G随行Wi-Fi，也没有抄 5G CPE Pro 2。", HW),
]


def blob(row: dict) -> str:
    return (row.get("summary") or "") + "".join(value for _, _, value in row["fields"])


def check_lists() -> None:
    rows_all = WRITTEN + UNWRITTEN
    ids = [row["standard_id"] for row in rows_all]
    if len(ids) != len(set(ids)) or len(ids) != 50:
        raise RuntimeError(f"条数 {len(ids)}")
    expected = {f"NET-{number:05d}" for number in range(2497, 2551)} - SKIPPED
    if set(ids) != expected or SKIPPED & set(ids):
        raise RuntimeError("编号范围不对")
    text = {row["standard_id"]: blob(row) for row in WRITTEN}
    if "5伏1安" not in text["NET-02503"] or "2安" in text["NET-02503"] or "330" in text["NET-02503"]:
        raise RuntimeError("WL-300g")
    if "3D" not in text["NET-02508"] or "10/100" in text["NET-02508"] or "2安" in text["NET-02508"] or "150" in text["NET-02508"]:
        raise RuntimeError("WL-330g")
    if "10/100" not in text["NET-02509"] or "3D" in text["NET-02509"] or "1.25" not in text["NET-02509"] or "1安" in text["NET-02509"]:
        raise RuntimeError("WL-330gE")
    if "150Mbps" not in text["NET-02510"] or "10/100" in text["NET-02510"] or "N3G" in text["NET-02510"] or "NUL" in text["NET-02510"]:
        raise RuntimeError("WL-330N")
    if "LAN1到LAN4" not in text["NET-02521"] or "125M" not in text["NET-02521"] or "520gC" in text["NET-02521"] or "10/100" in text["NET-02521"]:
        raise RuntimeError("WL-520gU")
    if "4个10/100" not in text["NET-02522"] or "V2" in text["NET-02522"] or "8个" in text["NET-02522"]:
        raise RuntimeError("WL-530g")
    if "4个10/100/1000M PoE" not in text["NET-02528"] or "2602" in text["NET-02528"] or "901" in text["NET-02528"] or "1U" in text["NET-02528"]:
        raise RuntimeError("GD-PG501MN")
    if "2个千兆SFP" not in text["NET-02534"] or "4个千兆SFP" in text["NET-02534"] or "703" in text["NET-02534"] or "1U" in text["NET-02534"]:
        raise RuntimeError("SG2602")
    if "Pro 2" not in text["NET-02548"] or "理论" not in text["NET-02548"] or "随行" in text["NET-02548"] or "路由" in text["NET-02548"]:
        raise RuntimeError("5G CPE Pro 2")
    counts = {}
    for row in rows_all:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        if row["fields"] and row["disposition"] not in {"完全匹配", "三方"}:
            raise RuntimeError(row["standard_id"])
        if row.get("note") and len(row["note"]) > 255:
            raise RuntimeError(row["model"])
    if counts != {"完全匹配": 7, "三方": 2, "待核": 4, "仍未找到": 37}:
        raise RuntimeError(counts)


def install_pdfs() -> dict[str, str]:
    saved = {}
    for key, relative in PDFS.items():
        src = ROOT / "data" / "device_specs" / "pdfs" / relative
        data = src.read_bytes()
        if not data.startswith(b"%PDF-") or len(data) < 10000:
            raise RuntimeError(relative)
        dest = MAIN_PDF / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.exists() or dest.read_bytes()[:5] != b"%PDF-":
            dest.write_bytes(data)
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


def apply(db: Session) -> None:
    check_lists()
    pdfs = install_pdfs()
    prices = {}
    for row in WRITTEN + UNWRITTEN:
        device = one(db, row["standard_id"])
        if device.model != row["model"] or device.manufacturer != row["brand"] or device.spec_product_id or device.is_archived:
            raise RuntimeError(f"{row['standard_id']} 不能写 {device.model!r} {device.manufacturer!r}")
        prices[row["standard_id"]] = (device.template_id, device.original_price, device.rack_units, device.alias)
    kept = {}
    for skipped in SKIPPED:
        device = one(db, skipped)
        if not device.spec_product_id:
            raise RuntimeError(skipped)
        kept[skipped] = (device.spec_product_id, device.alias, device.template_id, device.original_price, device.rack_units)
    dump_database()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        relative = pdfs.get(row["pdf"]) if row["pdf"] else None
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=device.manufacturer, series=device.series, model=device.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["source_name"], page_url=row["url"], collect_date="2026-12-16",
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"],
            pdf_filename=relative,
        )
        db.add(spec)
        db.flush()
        for index, (section, name, value) in enumerate(row["fields"]):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        device.spec_product_id = spec.id
        device.spec_match_method = row["method"]
        device.source_level = row["level"]
        device.source_url = row["url"]
        device.evidence_file = relative
        device.spec_summary = row["summary"]
        if row["rack"] is not None:
            device.rack_units = row["rack"]
        device.switching_cap_gbps = None
        device.downlink_ports = None
        device.uplink_ports = None
    db.flush()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        template_id, original_price, old_rack, alias = prices[row["standard_id"]]
        expect_rack = row["rack"] if row["rack"] is not None else old_rack
        if device.template_id != template_id or device.original_price != original_price or device.alias != alias:
            raise RuntimeError(row["standard_id"])
        if float(device.rack_units or 0) != float(expect_rack or 0):
            raise RuntimeError(row["standard_id"])
        if device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports:
            raise RuntimeError(row["standard_id"])
    for skipped, snap in kept.items():
        device = one(db, skipped)
        if (device.spec_product_id, device.alias, device.template_id, device.original_price, device.rack_units) != snap:
            raise RuntimeError(skipped)
    for row in UNWRITTEN:
        device = one(db, row["standard_id"])
        if device.spec_product_id or device.alias != prices[row["standard_id"]][3]:
            raise RuntimeError(row["standard_id"])
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, third_ws, pending, alias = wb["明细"], wb["参数明细"], wb["三方来源"], wb["待核"], wb["并入别名"]
    if detail.max_row != 1918 or detail.cell(1918, 2).value != "NET-02496" or detail.cell(1869, 2).value != "NET-02427":
        raise SystemExit(f"明细边界不对 {detail.max_row} {detail.cell(1918, 2).value}")
    if third_ws.max_row != 379 or pending.max_row != 179 or alias.max_row != 31:
        raise SystemExit("附表边界不对")
    tail = [detail.cell(1918, col).value for col in range(1, 17)]
    existing = {detail.cell(row, 2).value for row in range(2, detail.max_row + 1)}
    third_added = pending_added = 0
    for row in sorted(WRITTEN + UNWRITTEN, key=lambda item: int(item["standard_id"].split("-")[1])):
        if row["standard_id"] in existing or row["standard_id"] in SKIPPED:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        relative = PDFS.get(row["pdf"]) if row.get("pdf") else None
        excel_row = detail.max_row + 1
        values = [
            "网络", row["standard_id"], row["brand"], row["model"], row["disposition"], row["model"], "",
            row.get("url"), relative, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
            row.get("confidence"), row.get("source_kind"), row.get("source_name"),
            None if written else row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, excel_row, col, value)
        if written:
            for section, name, value in row["fields"]:
                excel_row = params.max_row + 1
                for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["disposition"], section, name, value], 1):
                    _put(params, excel_row, col, cell)
        if row["disposition"] == "三方":
            third_added += 1
            excel_row = third_ws.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["source_name"], row["url"], "低", row["basis"]], 1):
                _put(third_ws, excel_row, col, cell)
        elif row["disposition"] == "待核":
            pending_added += 1
            excel_row = pending.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row.get("url"), row["basis"]], 1):
                _put(pending, excel_row, col, cell)
    if detail.max_row != 1968 or detail.cell(1919, 2).value != "NET-02497" or detail.cell(1968, 2).value != "NET-02550":
        raise SystemExit(f"追加不对 {detail.max_row} {detail.cell(1919, 2).value} {detail.cell(1968, 2).value}")
    if [detail.cell(1918, col).value for col in range(1, 17)] != tail or third_added != 2 or pending_added != 4:
        raise SystemExit(f"数量不对 三方{third_added} 待核{pending_added}")
    if third_ws.max_row != 381 or pending.max_row != 183 or alias.max_row != 31:
        raise SystemExit("附表行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third_ws.auto_filter.ref = f"A1:H{third_ws.max_row}"
    pending.auto_filter.ref = f"A1:F{pending.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-02497 至 NET-02550 跳过已有规格的 4 条后这 50 条：完全匹配 7，系列级参数 0，三方 2，仍未找到 37，待核 4，并入别名 0。灵耀没有抄成 TUF，WL 后缀、华宋口数和华为 Pro 没有混抄。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)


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
