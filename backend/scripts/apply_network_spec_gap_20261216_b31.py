"""补 NET-02085 到 NET-02142 里还没有规格页的 50 条。

跳过已有规格的 8 条。飞鱼星后缀和斐讯 FIR/FR 后缀不混抄。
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
BATCH = "网络规格补采20261216-b31"
VL = "飞鱼星/VOLANS"
PH = "斐讯/PHICOMM"
SKIPPED = {
    "NET-02087", "NET-02090", "NET-02092", "NET-02093",
    "NET-02094", "NET-02101", "NET-02102", "NET-02127",
}


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def item(**kwargs):
    kwargs.setdefault("rack", None)
    kwargs.setdefault("pdf", None)
    kwargs.setdefault("fields", [])
    return kwargs


def exact(standard_id, model, url, summary, basis, fields):
    return item(
        standard_id=standard_id, model=model, disposition="完全匹配", url=url, brand=VL,
        source_name="360", source_kind="官网", confidence="高", channel="官网",
        level="A", method="官网文档/型号精确匹配", note="360官网规格页点名该型号。",
        basis=basis, summary=summary, fields=fields,
    )


def third(standard_id, model, url, summary, basis, fields, brand, source_name):
    return item(
        standard_id=standard_id, model=model, disposition="三方", url=url, brand=brand,
        source_name=source_name, source_kind="三方", confidence="低", channel="三方",
        level="C", method="三方页面/型号精确匹配", note="参数站页面，低置信。",
        basis=basis, summary=summary, fields=fields,
    )


def hold(standard_id, model, url, basis, brand=VL):
    return item(standard_id=standard_id, model=model, disposition="待核", url=url, basis=basis, brand=brand)


def miss(standard_id, model, basis, brand=VL, url=None):
    return item(standard_id=standard_id, model=model, disposition="仍未找到", url=url, basis=basis, brand=brand)


WRITTEN = [
    third("NET-02085", "VS1816GD", "https://detail.zol.com.cn/switches/index1180248.shtml",
          "16 个千兆电口；交换容量 32Gbps 写在规格文本里；未写 U",
          "中关村在线参数页点名 VS1816GD。16 个电口、32Gbps。没有抄 VS1824GD 的 24 个口和 48Gbps。44mm 未写成 U。",
          rows(("接口", "端口", "16个10/100/1000Mbps自适应RJ45端口"),
               ("性能", "交换", "交换容量32Gbps，MAC地址表8K，存储转发"),
               ("结构", "尺寸", "280×180×44mm")),
          VL, "中关村在线"),
    third("NET-02089", "VS-2124GS", "https://detail.zol.com.cn/switches/index168314.shtml",
          "24 个口，传输速率 10/100/1000Mbps；交换容量 48Gbps 写在规格文本里；未写 U",
          "中关村在线参数页点名 VS-2124GS。没有抄到 VS-2124G。44mm 未写成 U。上下联没有拆开，端口列留空。",
          rows(("接口", "端口", "24个口，传输速率10/100/1000Mbps"),
               ("性能", "交换", "交换容量48Gbps，MAC地址表8K，存储转发"),
               ("结构", "尺寸", "440×220×44mm；页面未写U")),
          VL, "中关村在线"),
    third("NET-02098", "VW1200", "https://detail.zol.com.cn/wireless_router/index1175113.shtml",
          "最高 1200Mbps；4 或 2 个千兆 WAN；1 个 USB 2.0",
          "中关村在线参数页点名 VW1200。WAN 写成 4/2 个，范围留在文本里。天线数量栏被截断，不记根数。没有抄 VW1200L，也没有抄 VW1900 的 1900Mbps。",
          rows(("无线", "速率", "最高1200Mbps；2.4GHz 300Mbps，5GHz 867Mbps"),
               ("接口", "端口", "4/2个1000Mbps自适应RJ45 WAN；1个USB 2.0"),
               ("无线", "天线", "天线增益7dBi，不可拆；数量栏被截断，不记根数")),
          VL, "中关村在线"),
    third("NET-02100", "VW1900", "https://detail.zol.com.cn/wireless_router/index1164912.shtml",
          "最高 1900Mbps；2 个千兆 WAN；6 根 7dBi；1 个 USB 3.0",
          "中关村在线参数页点名 VW1900。2 个千兆 WAN，不是 VW1200 的 4 或 2 个。尺寸按页面原文留下。",
          rows(("无线", "速率", "最高1900Mbps；双频"),
               ("接口", "端口", "2个1000Mbps自适应RJ45 WAN；1个USB 3.0"),
               ("无线", "天线", "6根外置全向天线，7dBi"),
               ("电源", "功耗", "不超过24W；尺寸266×162×644mm")),
          VL, "中关村在线"),
    exact("NET-02106", "安全路由2 G4", "https://luyou.360.cn/home/specification/g4",
          "无线传输率 1167Mbps；1 个千兆 WAN 和 3 个千兆 LAN；内存 128MB DDR2",
          "360 官网规格页标题写出安全路由2 G4。3 个千兆 LAN，带 1 个 USB 2.0。没有抄 P 系列，也没有抄 V5S 的 2 个 LAN。内存不记成缓存。",
          rows(("无线", "速率", "无线传输率1167Mbps；主频1GHz"),
               ("接口", "端口", "1个10/100/1000M自适应WAN，3个10/100/1000M自适应LAN，1个USB 2.0"),
               ("系统", "内存", "128MB DDR2；16MB FLASH"))),
    exact("NET-02109", "家庭防火墙V5S", "https://luyou.360.cn/home/specification/v5s",
          "无线传输率 1167Mbps；1 个千兆 WAN 和 2 个千兆 LAN；内存 128MB DDR3",
          "360 官网规格页标题写出家庭防火墙路由器 V5S。2 个千兆 LAN。没有抄 5S V2 的 4 个 LAN，也没有抄安全路由2 G4 的 USB。",
          rows(("无线", "速率", "无线传输率1167Mbps；双核880MHz"),
               ("接口", "端口", "1个10/100/1000M自适应WAN，2个10/100/1000M自适应LAN"),
               ("系统", "内存", "128MB DDR3；16MB FLASH"))),
    exact("NET-02111", "家庭防火墙路由器5C", "http://mensuo.360.cn/home/specification/f5c",
          "无线传输率 300Mbps；1 个百兆 WAN 和 2 个百兆 LAN；内存 32MB",
          "360 官网规格页标题写出家庭防火墙路由器 5C。百兆口，不是 V5S 的千兆口。内存不记成缓存。",
          rows(("无线", "速率", "无线传输率300Mbps；主频620MHz"),
               ("接口", "端口", "1个10/100M自适应WAN，2个10/100M自适应LAN"),
               ("系统", "内存", "32MB DDR SDRAM；4MB FLASH"))),
    third("NET-02116", "倪可 NC1", "https://detail.zol.com.cn/1224/1223806/param.shtml",
          "最高 300Mbps；1 个百兆 WAN 和 2 个百兆 LAN；内存 32MB DDRII",
          "中关村在线参数页点名倪可 NC1。带机量按页面写成路由器 15、扩展器 10，不收成一个数。内存不记成缓存。",
          rows(("无线", "速率", "最高300Mbps；单频2.4GHz；802.11b/g/n"),
               ("接口", "端口", "1个10/100Mbps WAN，2个10/100Mbps LAN；1个USB 2.0"),
               ("系统", "内存", "32MB DDRII；闪存4MB；MIPS 400MHz"),
               ("性能", "带机", "分体式路由器15，分体式扩展器10；内置天线")),
          VL, "中关村在线"),
    exact("NET-02119", "随身WiFi 4G版", "https://wifi.360.cn/4g.html",
          "页面写 4G 下行 150Mbps、上行 50Mbps；Wi-Fi 为 802.11b/g/n；最多 8 个 Wi-Fi 用户写在文本里",
          "360 官网规格表的产品型号是随身WiFi 4G版。下行 150Mbps 和上行 50Mbps 是最大速率，不写成已配置吞吐。没有抄 2 代、3 代、U 盘版或普通版。",
          rows(("无线", "蜂窝", "4G TD-LTE CAT4 下行150Mbps、上行50Mbps"),
               ("无线", "Wi-Fi", "802.11b/g/n；最大支持Wi-Fi用户8"),
               ("电源", "电池", "2200mAh；尺寸107.3×59.3×15.8mm；接口USB"))),
    third("NET-02128", "FIR302B", "https://detail.zol.com.cn/wireless_router/phicomm/",
          "最高 300Mbps；1 个百兆 WAN 和 4 个百兆 LAN；2 根外置天线",
          "中关村在线斐讯列表里 FIR302B 这一行写明 1 个百兆 WAN 和 4 个百兆 LAN。没有抄 FIR302C 只列出的 1 个 WAN，也没有抄 FIR312B 的尺寸。",
          rows(("无线", "速率", "最高300Mbps；单频2.4GHz；802.11n/g/b"),
               ("接口", "端口", "1个10/100Mbps WAN，4个10/100Mbps LAN"),
               ("无线", "天线", "2根外置天线")),
          PH, "中关村在线"),
    third("NET-02129", "FIR302C", "https://detail.zol.com.cn/wireless_router/index392547.shtml",
          "最高 300Mbps；页面只写 1 个百兆 WAN；2 根 5dBi",
          "中关村在线参数页点名 FIR302C。网络接口栏只写了 1 个百兆 WAN，不补 LAN 个数。没有抄 FIR302B 的 4 个 LAN。",
          rows(("无线", "速率", "最高300Mbps；单频2.4GHz；802.11n/g/b"),
               ("接口", "端口", "1个10/100Mbps WAN"),
               ("无线", "天线", "2根外置天线，5dBi")),
          PH, "中关村在线"),
    third("NET-02132", "FIR303B", "https://detail.zol.com.cn/wireless_router/index367291.shtml",
          "最高 300Mbps；页面只写 1 个百兆 WAN；3 根 5dBi",
          "中关村在线产品页点名 FIR303B。可见的网络接口栏只写了 1 个百兆 WAN，不另补 LAN 个数。天线是 3 根，不是 FIR302C 的 2 根。",
          rows(("无线", "速率", "最高300Mbps；单频2.4GHz；802.11n/g/b"),
               ("接口", "端口", "1个10/100Mbps WAN"),
               ("无线", "天线", "3根外置天线，5dBi")),
          PH, "中关村在线"),
    third("NET-02135", "FIR312B", "https://detail.zol.com.cn/1138/1137742/param.shtml",
          "最高 300Mbps；1 个百兆 WAN 和 4 个百兆 LAN；2 根 5dBi",
          "中关村在线参数页点名 FIR312B。4 个百兆 LAN，尺寸 160×123×27mm。没有抄 FIR302C 或 FIR303B。",
          rows(("无线", "速率", "最高300Mbps；单频2.4GHz；802.11n/g/b"),
               ("接口", "端口", "1个10/100Mbps WAN，4个10/100Mbps LAN"),
               ("无线", "天线", "2根外置全向天线，5dBi"),
               ("结构", "尺寸", "160×123×27mm")),
          PH, "中关村在线"),
]

UNWRITTEN = [
    miss("NET-02086", "VS1824G", "官网产品页打开后没有规格表。配置说明只讲了汇聚口，没有整机规格。没有抄 VS1824GD 的 24 个口和 48Gbps。",
         url="http://www.adslr.com/product/110.html"),
    miss("NET-02088", "VS-2124G", "官网和中关村在线没有点名 VS-2124G 的参数页。没有抄 VS-2124GS。"),
    miss("NET-02091", "VS4100-16G", "官网没有点名 VS4100-16G。没有抄 VS4100-18G-P 的 16 个 PoE 口和 2 个光口。"),
    hold("NET-02095", "VS4100-8G", "https://detail.zol.com.cn/switches/index1402718.shtml",
         "同一页写背板16Gbps，又把产品内存写成16G，端口数量只写少于10个，没有点名8个电口。不落库。"),
    miss("NET-02096", "VS4500-28G", "官网只有 VS4500-28G-E 的规格。没有把 E 款的 24 个电口和 4 个万兆光口抄到这一行。",
         url="http://www.adslr.com/product/374.html"),
    miss("NET-02097", "VS-5324GT", "官网和中关村在线没有点名 VS-5324GT 的参数页。"),
    hold("NET-02099", "VW1200L", "https://detail.zol.com.cn/1205/1204717/param.shtml",
         "同一页把网口写成42个百兆WAN和13个百兆LAN。不落库，也不改用 VW1200 的千兆口。"),
    miss("NET-02103", "安全路由 V2", "360 规格页标题没有写出安全路由 V2。地址里的 v2 不能代替标题，没有抄那一页的百兆口。",
         url="https://luyou.360.cn/home/specification/v2"),
    miss("NET-02104", "安全路由 V4", "360 规格页标题没有写出安全路由 V4。没有抄这一地址上的千兆口，也没有抄上一批 P 系列。",
         url="http://luyou.360.cn/home/specification/v4"),
    miss("NET-02105", "安全路由 V4S", "官网和参数站没有标题点名安全路由 V4S 的规格页。没有用 V4 或 V5S 补。"),
    miss("NET-02107", "安全路由mini", "官网和参数站没有标题点名安全路由mini 的规格页。"),
    miss("NET-02108", "共享云路由器 P4G", "360 规格页标题没有写出共享云路由器 P4G。没有把这一地址上的 4 个 LAN 和 32GB U 盘写上。",
         url="http://luyou.360.cn/home/specification/p4g"),
    miss("NET-02110", "家庭防火墙路由器5", "官网和参数站没有标题点名家庭防火墙路由器5。没有用 5C 或 V5S 补。"),
    miss("NET-02112", "家庭防火墙路由器5Pro", "官网和参数站没有标题点名家庭防火墙路由器5Pro。"),
    miss("NET-02113", "家庭防火墙路由器5s", "360 有标题为 5S V2 的规格页，不是家庭防火墙路由器5s。没有抄那一页的 4 个千兆 LAN。",
         url="https://luyou.360.cn/home/specification/5sv2"),
    miss("NET-02114", "家庭防火墙路由器V5", "官网和参数站没有标题点名家庭防火墙路由器V5。没有用 V5S 补。"),
    miss("NET-02115", "家庭防火墙路由器V5X", "官网和参数站没有标题点名家庭防火墙路由器V5X。"),
    miss("NET-02117", "随身WiFi 2代", "官网和参数站没有标题点名随身WiFi 2代。没有抄 4G 版。"),
    miss("NET-02118", "随身WiFi 3代", "官网和参数站没有标题点名随身WiFi 3代。没有抄 4G 版。"),
    miss("NET-02120", "随身WiFi U盘版", "官网和参数站没有标题点名随身WiFi U盘版。没有抄 4G 版。"),
    miss("NET-02121", "随身WiFi 普通版", "官网和参数站没有标题点名随身WiFi 普通版。没有抄 4G 版。"),
    miss("NET-02122", "FAG701", "官网和中关村在线没有点名 FAG701 的参数页。", brand=PH),
    miss("NET-02123", "FIR150M", "官网和中关村在线没有点名 FIR150M 的参数页。", brand=PH),
    miss("NET-02124", "FIR151M", "官网和中关村在线没有点名 FIR151M 的参数页。", brand=PH),
    miss("NET-02125", "FIR152M", "官网和中关村在线没有点名 FIR152M 的参数页。", brand=PH),
    miss("NET-02126", "FIR300M", "官网和中关村在线没有点名 FIR300M。没有抄已有规格的 FIR300MI。", brand=PH),
    miss("NET-02130", "FIR302E", "官网和中关村在线没有点名 FIR302E。没有抄 FIR302B 或 FIR302C。", brand=PH),
    miss("NET-02131", "FIR302M", "官网和中关村在线没有点名 FIR302M。没有抄 FIR302B。", brand=PH),
    miss("NET-02133", "FIR303D", "官网和中关村在线没有点名 FIR303D。没有抄 FIR303B。", brand=PH),
    miss("NET-02134", "FIR304D", "官网和中关村在线没有点名 FIR304D。", brand=PH),
    miss("NET-02136", "FIR313B", "官网和中关村在线没有点名 FIR313B。没有抄 FIR312B。", brand=PH),
    miss("NET-02137", "FR1705", "官网和中关村在线没有点名 FR1705 的参数页。", brand=PH),
    miss("NET-02138", "FR1725", "官网和中关村在线没有点名 FR1725 的参数页。", brand=PH),
    miss("NET-02139", "FR1735", "官网和中关村在线没有点名 FR1735 的参数页。", brand=PH),
    miss("NET-02140", "FR1745", "官网和中关村在线没有点名 FR1745。列表里有 FR1755，不是这一行。没有抄 FR1745-DC。", brand=PH),
    miss("NET-02141", "FR1745-DC", "官网和中关村在线没有点名 FR1745-DC。没有抄 FR1745。", brand=PH),
    miss("NET-02142", "FR1754", "官网和中关村在线没有点名 FR1754。列表里有 FR1755，不是这一行。", brand=PH),
]


def blob(row) -> str:
    parts = [row.get("summary") or ""]
    parts.extend(value for _section, _name, value in row["fields"])
    return "\n".join(parts)


def check_lists() -> None:
    rows_all = WRITTEN + UNWRITTEN
    ids = [row["standard_id"] for row in rows_all]
    expected = {f"NET-{i:05d}" for i in range(2085, 2143)} - SKIPPED
    if len(ids) != 50 or set(ids) != expected:
        raise RuntimeError(f"范围不对 {sorted(set(ids) ^ expected)}")
    text = {row["standard_id"]: blob(row) for row in rows_all}
    if "16个10/100/1000Mbps" not in text["NET-02085"] or "32Gbps" not in text["NET-02085"] or "48Gbps" in text["NET-02085"] or "24个" in text["NET-02085"]:
        raise RuntimeError("VS1816GD 抄了 24 口")
    if "24个口" not in text["NET-02089"] or "48Gbps" not in text["NET-02089"] or "32Gbps" in text["NET-02089"] or "16个" in text["NET-02089"]:
        raise RuntimeError("VS-2124GS 抄了 16 口")
    if "1200Mbps" not in text["NET-02098"] or "4/2个1000Mbps" not in text["NET-02098"] or "USB 2.0" not in text["NET-02098"] or "1900Mbps" in text["NET-02098"] or "USB 3.0" in text["NET-02098"] or "6根" in text["NET-02098"]:
        raise RuntimeError("VW1200 抄了 VW1900")
    if "1900Mbps" not in text["NET-02100"] or "2个1000Mbps" not in text["NET-02100"] or "USB 3.0" not in text["NET-02100"] or "6根" not in text["NET-02100"] or "1200Mbps" in text["NET-02100"] or "4/2个" in text["NET-02100"]:
        raise RuntimeError("VW1900 抄了 VW1200")
    if "3个10/100/1000M自适应LAN" not in text["NET-02106"] or "USB 2.0" not in text["NET-02106"] or "128MB DDR2" not in text["NET-02106"] or "2个10/100/1000M自适应LAN" in text["NET-02106"]:
        raise RuntimeError("G4 抄了 V5S")
    if "2个10/100/1000M自适应LAN" not in text["NET-02109"] or "128MB DDR3" not in text["NET-02109"] or "USB" in text["NET-02109"] or "3个10/100/1000M" in text["NET-02109"] or "300Mbps" in text["NET-02109"]:
        raise RuntimeError("V5S 抄了 G4 或 5C")
    if "300Mbps" not in text["NET-02111"] or "2个10/100M自适应LAN" not in text["NET-02111"] or "32MB" not in text["NET-02111"] or "1167Mbps" in text["NET-02111"] or "1000M" in text["NET-02111"]:
        raise RuntimeError("5C 抄了千兆款")
    if "150Mbps" not in text["NET-02119"] or "2200mAh" not in text["NET-02119"] or "1167Mbps" in text["NET-02119"] or "LAN" in text["NET-02119"]:
        raise RuntimeError("4G 版抄了路由")
    if "4个10/100Mbps LAN" not in text["NET-02128"] or "5dBi" in text["NET-02128"] or "3根" in text["NET-02128"]:
        raise RuntimeError("FIR302B 抄了别的后缀")
    if "1个10/100Mbps WAN" not in text["NET-02129"] or "2根" not in text["NET-02129"] or "5dBi" not in text["NET-02129"] or "4个10/100Mbps LAN" in text["NET-02129"] or "3根" in text["NET-02129"]:
        raise RuntimeError("FIR302C 抄了 B 或 303B")
    if "3根" not in text["NET-02132"] or "5dBi" not in text["NET-02132"] or "4个10/100Mbps LAN" in text["NET-02132"] or "2根" in text["NET-02132"]:
        raise RuntimeError("FIR303B 抄了 302")
    if "4个10/100Mbps LAN" not in text["NET-02135"] or "5dBi" not in text["NET-02135"] or "160×123×27" not in text["NET-02135"] or "3根" in text["NET-02135"]:
        raise RuntimeError("FIR312B 抄了 303B")
    counts = {}
    for row in rows_all:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        if row["rack"] is not None:
            raise RuntimeError(row["standard_id"])
        if row["fields"] and row["disposition"] in {"待核", "仍未找到"}:
            raise RuntimeError(row["standard_id"])
        if row.get("note") and len(row["note"]) > 255:
            raise RuntimeError(row["model"])
    if counts != {"完全匹配": 4, "三方": 9, "待核": 2, "仍未找到": 35}:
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
    for row in WRITTEN + UNWRITTEN:
        device = one(db, row["standard_id"])
        if device.model != row["model"] or device.manufacturer != row["brand"] or device.spec_product_id or device.is_archived:
            raise RuntimeError(f"{row['standard_id']} 不能写 {device.model!r} {device.manufacturer!r} {device.spec_product_id}")
        prices[row["standard_id"]] = (device.template_id, device.original_price, device.rack_units)
    for standard_id in SKIPPED:
        kept = one(db, standard_id)
        if not kept.spec_product_id or kept.is_archived:
            raise RuntimeError(f"{standard_id} 不是已有规格")
    dump_database()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=device.manufacturer, series=device.series, model=device.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["source_name"], page_url=row["url"], collect_date="2026-12-16",
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"],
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
    db.flush()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        template_id, original_price, old_rack = prices[row["standard_id"]]
        if device.template_id != template_id or device.original_price != original_price or float(device.rack_units or 0) != float(old_rack or 0):
            raise RuntimeError(f"{row['standard_id']} 价格或高度被改")
        if device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports:
            raise RuntimeError(row["standard_id"])
    for row in UNWRITTEN:
        if one(db, row["standard_id"]).spec_product_id:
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
    if detail.max_row != 1568 or detail.cell(1568, 2).value != "NET-02084" or detail.cell(1519, 2).value != "NET-02025":
        raise SystemExit("明细边界不对")
    if third_ws.max_row != 328 or pending.max_row != 164 or alias.max_row != 31:
        raise SystemExit("附表边界不对")
    tail = [detail.cell(1568, col).value for col in range(1, 17)]
    existing = {detail.cell(row, 2).value for row in range(2, detail.max_row + 1)}
    third_added = pending_added = 0
    for row in sorted(WRITTEN + UNWRITTEN, key=lambda item: int(item["standard_id"].split("-")[1])):
        if row["standard_id"] in existing or row["standard_id"] in SKIPPED:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        excel_row = detail.max_row + 1
        values = [
            "网络", row["standard_id"], row["brand"], row["model"], row["disposition"], row["model"], "",
            row.get("url"), None, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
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
    new_ids = [detail.cell(row, 2).value for row in range(1569, 1619)]
    if detail.max_row != 1618 or detail.cell(1569, 2).value != "NET-02085" or detail.cell(1618, 2).value != "NET-02142":
        raise SystemExit(f"追加不对 {detail.max_row} {detail.cell(1569, 2).value} {detail.cell(1618, 2).value}")
    if [detail.cell(1568, col).value for col in range(1, 17)] != tail or third_added != 9 or pending_added != 2:
        raise SystemExit(f"数量不对 三方{third_added} 待核{pending_added}")
    if any(standard_id in new_ids for standard_id in SKIPPED) or len(new_ids) != 50:
        raise SystemExit("跳过的型号被追加")
    if third_ws.max_row != 337 or pending.max_row != 166 or alias.max_row != 31:
        raise SystemExit("附表行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third_ws.auto_filter.ref = f"A1:H{third_ws.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-02085 至 NET-02142 跳过已有规格的 8 条后这 50 条：完全匹配 4，系列级参数 0，三方 9，仍未找到 35，待核 2，并入别名 0。飞鱼星后缀和斐讯 FIR、FR 后缀没有混抄。")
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
