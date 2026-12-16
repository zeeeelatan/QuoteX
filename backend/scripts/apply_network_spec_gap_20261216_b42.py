"""补 NET-02722 到 NET-02773 里还没有规格页的 50 条华为 AP 和 AR。

跳过已有规格的 AR121-S、AR1220-S。FAT 不抄基型号，AR 后缀各自用点名小节。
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
BATCH = "网络规格补采20261216-b42"
HW = "华为/HUAWEI"
INTRO = "https://support.huawei.com/enterprise/zh/doc/EDOC1100064370/4b64c2cb"
SDOC = "https://support.huawei.com/enterprise/zh/doc/EDOC1000009812/"
EDOC = "https://support.huawei.com/enterprise/en/doc/EDOC1000009848/"
SKIPPED = {"NET-02745", "NET-02763"}


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def item(**kwargs):
    kwargs.setdefault("rack", None)
    kwargs.setdefault("fields", [])
    kwargs.setdefault("brand", HW)
    kwargs.setdefault("downlink", None)
    kwargs.setdefault("uplink", None)
    return kwargs


def exact(standard_id, model, url, summary, basis, fields):
    return item(
        standard_id=standard_id, model=model, disposition="完全匹配", url=url,
        source_name="华为", source_kind="官网", confidence="高", channel="官网",
        level="A", method="官网文档/型号精确匹配", note="官网规格页点名该型号。",
        basis=basis, summary=summary, fields=fields,
    )


def radio(standard_id, model, summary, basis):
    return exact(standard_id, model, INTRO, summary, basis, rows(("无线", "规格", summary)))


def miss(standard_id, model, basis, url):
    return item(standard_id=standard_id, model=model, disposition="仍未找到", url=url, basis=basis)


WRITTEN = [
    radio("NET-02723", "AP9131DN",
          "802.11a/b/g/n/ac；2.4G 25dBm，5G 25dBm；外置双频合路天线，QMA乘3；PoE受电仅802.3at",
          "轨交表单独一行是 AP9131DN。没有抄 AP9132DN 的 26dBm，也没有抄 FAT。"),
    radio("NET-02725", "AP9132DN",
          "802.11a/b/g/n/ac；2.4G 26dBm，5G 25dBm；外置天线分路或合路都是QMA乘3；PoE受电仅802.3at",
          "轨交表单独一行是 AP9132DN，2.4G 是 26dBm。没有抄 AP9131DN，也没有抄 FAT。"),
    radio("NET-02727", "AP9330DN",
          "802.11a/b/g/n/ac；2.4G 25dBm，5G 21dBm；外置天线，射频口是RP-SMA-K，共12个；PoE受电仅802.3at",
          "室内分布表单独一行是 AP9330DN。没有抄 AP9131DN。"),
    exact("NET-02729", "AR101GW-Lc-S", SDOC + "f1314a18",
          "WAN 1个千兆电口加2个LTE天线口，LAN 4个千兆电口；内存256MB，闪存256MB；最大功耗15瓦；双核1GHz",
          "小节标题是 AR101GW-Lc-S。LTE 速率按制式分列，不写成单一已配置值。没有抄 AR101-S 或 AR101W-S。",
          rows(("接口", "端口", "标配：WAN 1个千兆电口和2个LTE天线口，LAN 4个千兆电口"),
               ("系统", "内存", "内存256MB"),
               ("存储", "闪存", "闪存256MB"),
               ("电源", "功耗", "最大功耗15瓦"),
               ("无线", "Wi-Fi", "802.11a/b/g/n/ac，2×2"))),
    exact("NET-02730", "AR101-S", SDOC + "815bbe97",
          "WAN 1个千兆电口，LAN 4个千兆电口；内存256MB，闪存256MB；最大功耗15瓦；双核900MHz",
          "小节标题是 AR101-S。没有抄 AR101W-S 或 AR101GW-Lc-S。",
          rows(("接口", "端口", "标配：WAN 1个千兆电口，LAN 4个千兆电口"),
               ("系统", "内存", "内存256MB，双核900MHz"),
               ("存储", "闪存", "闪存256MB"),
               ("电源", "功耗", "最大功耗15瓦"))),
    exact("NET-02731", "AR101W-S", SDOC + "f65c8e01",
          "标配业务接口写WAN 1个千兆电口、LAN 4个千兆电口；内存256MB，闪存256MB；最大功耗15瓦；双核900MHz",
          "小节标题是 AR101W-S。标配业务接口这一行没有写天线口，不从型号名补Wi-Fi。没有抄 AR101GW-Lc-S。",
          rows(("接口", "端口", "标配：WAN 1个千兆电口，LAN 4个千兆电口"),
               ("系统", "内存", "内存256MB，双核900MHz"),
               ("存储", "闪存", "闪存256MB"),
               ("电源", "功耗", "最大功耗15瓦"))),
    exact("NET-02733", "AR109GW-L", EDOC + "337fbcee/ar109gw-l",
          "内存256MB，闪存256MB；最大功耗15瓦；尺寸30×230×130毫米；双核1GHz",
          "英文硬件描述标题是 AR109GW-L，部件号 50010366。摘录没有标配口数，不从 AR101GW-Lc-S 补端口。",
          rows(("系统", "内存", "内存256MB，双核1GHz"),
               ("存储", "闪存", "闪存256MB"),
               ("电源", "功耗", "最大功耗15瓦"),
               ("结构", "尺寸", "30×230×130毫米"))),
    exact("NET-02737", "AR111EC-S", SDOC + "4e0848ab",
          "WAN 1个千兆电口，LAN 4个千兆电口；内存256MB，闪存256MB；最大功耗15瓦；双核900MHz",
          "小节标题是 AR111EC-S。没有抄 AR111-S 或 AR111EC。",
          rows(("接口", "端口", "标配：WAN 1个千兆电口，LAN 4个千兆电口"),
               ("系统", "内存", "内存256MB，双核900MHz"),
               ("存储", "闪存", "闪存256MB"),
               ("电源", "功耗", "最大功耗15瓦"))),
    exact("NET-02743", "AR121", EDOC + "b9f5b909/ar121",
          "WAN 1个百兆电口，LAN 4个百兆电口；内存256MB，闪存256MB；最大功耗9.3瓦",
          "英文硬件描述标题是 AR121，部件号 50010217。口是百兆，不是已有 AR121-S 的千兆和 512MB 内存。",
          rows(("接口", "端口", "标配：WAN 1个百兆电口，LAN 4个百兆电口"),
               ("系统", "内存", "内存256MB"),
               ("存储", "闪存", "闪存256MB"),
               ("电源", "功耗", "最大功耗9.3瓦"))),
    exact("NET-02744", "AR121GW-L", EDOC + "5b46960b/ar121gw-l",
          "内存256MB，闪存256MB；最大功耗13.26瓦；高度44.0毫米，页面没有写U",
          "英文硬件描述标题是 AR121GW-L，部件号 50010240。摘录没有标配口数，不从 AR121 或 AR121-S 补端口。",
          rows(("系统", "内存", "内存256MB"),
               ("存储", "闪存", "闪存256MB"),
               ("电源", "功耗", "最大功耗13.26瓦"))),
    exact("NET-02746", "AR121W", EDOC + "498d2d7d/ar121w",
          "内存256MB，闪存256MB；最大功耗11.32瓦；部件号50010237",
          "英文硬件描述标题是 AR121W。摘录的规格表没有写到标配口数，不从 AR121W-S 的千兆口和 512MB 内存补。",
          rows(("系统", "内存", "内存256MB"),
               ("存储", "闪存", "闪存256MB"),
               ("电源", "功耗", "最大功耗11.32瓦"))),
    exact("NET-02747", "AR121W-S", SDOC + "7bbd07e9",
          "WAN 1个千兆电口，LAN 4个千兆电口加2个Wi-Fi天线口；内存512MB，闪存512MB；最大功耗11.32瓦",
          "小节标题是 AR121W-S。V200R007 之前 WAN 和 LAN 写成百兆，之后是千兆，不能靠软件把百兆改成千兆。没有抄 AR121 或 AR121W。",
          rows(("接口", "端口", "V200R007及以后标配：WAN 1个千兆电口，LAN 4个千兆电口和2个Wi-Fi天线口；更早版本是百兆"),
               ("系统", "内存", "内存512MB"),
               ("存储", "闪存", "闪存512MB"),
               ("电源", "功耗", "最大功耗11.32瓦"))),
    exact("NET-02752", "AR1220C-S", SDOC + "d7011911",
          "WAN 4个千兆电口加1个千兆光口，LAN 8个千兆电口且可改成WAN；内存512MB，闪存512MB；最大功耗15瓦，典型14瓦",
          "小节标题是 AR1220C-S。LAN 可以改成 WAN，所以上下联口数留空。没有抄 AR1220 或 AR1220-S。",
          rows(("接口", "端口", "标配：WAN 4个千兆电口和1个千兆光口，LAN 8个千兆电口，这些LAN口可以改成WAN"),
               ("系统", "内存", "内存512MB，双核1GHz"),
               ("存储", "闪存", "闪存512MB"),
               ("电源", "功耗", "最大功耗15瓦，典型功耗14瓦"))),
    exact("NET-02754", "AR1220E", EDOC + "81d13b8b/ar1220e",
          "WAN 2个千兆Combo，LAN 8个千兆电口；Combo光电不能同时工作",
          "英文硬件描述标题是 AR1220E。摘录没有最大功耗，不从 AR1220E-S 的 20 瓦补。",
          rows(("接口", "端口", "标配：WAN 2个千兆Combo，LAN 8个千兆电口；Combo光电二选一"))),
    exact("NET-02756", "AR1220E-S", SDOC + "7d12a9c7",
          "WAN 2个千兆Combo，LAN 8个千兆电口；内存1GB，闪存512MB；最大功耗20瓦，典型18瓦",
          "小节标题是 AR1220E-S。Combo 光电不能同时工作。没有抄 AR1220E 或 AR1220-S。",
          rows(("接口", "端口", "标配：WAN 2个千兆Combo，LAN 8个千兆电口；Combo光电二选一"),
               ("系统", "内存", "内存1GB，双核1GHz"),
               ("存储", "闪存", "闪存512MB"),
               ("电源", "功耗", "最大功耗20瓦，典型功耗18瓦"))),
    exact("NET-02757", "AR1220EV", EDOC + "76c46be6/ar1220ev",
          "WAN 2个千兆Combo，LAN 8个千兆电口",
          "英文硬件描述标题是 AR1220EV。摘录没有最大功耗，不从 AR1220E 或 AR1220V 补。",
          rows(("接口", "端口", "标配：WAN 2个千兆Combo，LAN 8个千兆电口"))),
    exact("NET-02759", "AR1220F", EDOC + "2928804b/ar1220f",
          "WAN 1个千兆电口加1个千兆Combo，LAN 8个百兆电口；V200R007以后这些LAN口可以改成WAN",
          "英文硬件描述标题是 AR1220F。摘录没有最大功耗，不从 AR1220F-S 的 25 瓦补。",
          rows(("接口", "端口", "标配：WAN 1个千兆电口和1个千兆Combo，LAN 8个百兆电口"))),
    exact("NET-02760", "AR1220F-S", SDOC + "431c1995",
          "WAN 1个千兆电口加1个千兆Combo，LAN 8个百兆电口；内存512MB，闪存512MB；最大功耗25瓦，典型20瓦",
          "小节标题是 AR1220F-S。没有抄 AR1220F 或 AR1220-S。",
          rows(("接口", "端口", "标配：WAN 1个千兆电口和1个千兆Combo，LAN 8个百兆电口"),
               ("系统", "内存", "内存512MB，双核1GHz"),
               ("存储", "闪存", "闪存512MB"),
               ("电源", "功耗", "最大功耗25瓦，典型功耗20瓦"))),
    exact("NET-02761", "AR1220L", EDOC + "27f30879/ar1220l",
          "标配业务接口只写WAN 2个千兆电口；不支持AUX登录",
          "英文硬件描述标题是 AR1220L。密度表没有写LAN口数，不从 AR1220L-S 以外的型号补，也不把S款的功耗抄过来。",
          rows(("接口", "端口", "标配只写WAN 2个千兆电口"))),
    exact("NET-02762", "AR1220L-S", SDOC + "b3648de1",
          "标配业务接口只写WAN 2个千兆电口，扩展槽2个SIC",
          "小节标题是 AR1220L-S。密度表没有写LAN口和最大功耗，不从 AR1220-S 的 8 个百兆LAN和 32 瓦补。",
          rows(("接口", "端口", "标配只写WAN 2个千兆电口，扩展2个SIC"))),
    exact("NET-02764", "AR1220V", EDOC + "d181d698/ar1220v",
          "WAN 2个千兆电口，LAN 8个百兆电口；内存512MB，闪存256MB；最大功耗34瓦，典型29瓦；PoE供电在FE4到FE7",
          "英文硬件描述标题是 AR1220V，部件号 02352933。没有抄 AR1220W 的 42 瓦，也没有抄 AR1220-S。",
          rows(("接口", "端口", "标配：WAN 2个千兆电口，LAN 8个百兆电口"),
               ("系统", "内存", "内存512MB，双核500MHz"),
               ("存储", "闪存", "闪存256MB"),
               ("电源", "功耗", "最大功耗34瓦，典型功耗29瓦"),
               ("电源", "PoE", "PoE供电支持，接口是FE4到FE7"))),
    exact("NET-02766", "AR1220W", EDOC + "12a8aee2/ar1220w",
          "WAN 2个千兆电口，LAN 8个百兆电口加2个Wi-Fi天线口；内存512MB，闪存256MB；最大功耗42瓦，典型36瓦",
          "英文硬件描述标题是 AR1220W。没有抄 AR1220V 的 34 瓦，也没有抄 AR1220W-S。",
          rows(("接口", "端口", "标配：WAN 2个千兆电口，LAN 8个百兆电口和2个Wi-Fi天线口"),
               ("系统", "内存", "内存512MB，双核500MHz"),
               ("存储", "闪存", "闪存256MB"),
               ("电源", "功耗", "最大功耗42瓦，典型功耗36瓦"))),
    exact("NET-02767", "AR1220W-S", SDOC + "daf2f002",
          "WAN 2个千兆电口，LAN 8个百兆电口加2个Wi-Fi天线口；内存512MB，闪存256MB；最大功耗42瓦，典型36瓦；PoE供电在FE4到FE7",
          "小节标题是 AR1220W-S，部件编码 02353524。指标按这一节抄，没有用 AR1220W 或 AR1220-S 代替。",
          rows(("接口", "端口", "标配：WAN 2个千兆电口，LAN 8个百兆电口和2个Wi-Fi天线口"),
               ("系统", "内存", "内存512MB，双核500MHz"),
               ("存储", "闪存", "闪存256MB"),
               ("电源", "功耗", "最大功耗42瓦，典型功耗36瓦"),
               ("电源", "PoE", "PoE供电支持，接口是FE4到FE7"))),
    exact("NET-02768", "AR129", EDOC + "b72e313b/ar129",
          "WAN 1个VDSL口，LAN 4个百兆电口；内存256MB，闪存256MB；最大功耗9.7瓦",
          "英文硬件描述标题是 AR129，部件号 50010219。没有抄 AR129W、AR129GW-L 或 AR121。",
          rows(("接口", "端口", "标配：WAN 1个VDSL口，LAN 4个百兆电口"),
               ("系统", "内存", "内存256MB"),
               ("存储", "闪存", "闪存256MB"),
               ("电源", "功耗", "最大功耗9.7瓦"))),
    exact("NET-02772", "AR129GW-L", EDOC + "559d1e39/ar129gw-l",
          "内存256MB，闪存256MB；最大功耗12.95瓦；高度44.0毫米，页面没有写U",
          "英文硬件描述标题是 AR129GW-L。摘录没有标配口数，不从 AR129 的 VDSL 口或 AR109GW-L 补。",
          rows(("系统", "内存", "内存256MB"),
               ("存储", "闪存", "闪存256MB"),
               ("电源", "功耗", "最大功耗12.95瓦"))),
]

UNWRITTEN = [
    miss("NET-02722", "AP9130DN-FAT", "轨交表没有 AP9130DN-FAT。没有用别的 9130 型号代替。", INTRO),
    miss("NET-02724", "AP9131DN-FAT", "轨交表没有点名 AP9131DN-FAT。没有抄 AP9131DN。", INTRO),
    miss("NET-02726", "AP9132DN-FAT", "轨交表没有点名 AP9132DN-FAT。没有抄 AP9132DN。", INTRO),
    miss("NET-02728", "AR1000V", "这两份硬件描述目录没有点名 AR1000V。", EDOC),
    miss("NET-02732", "AR109", "目录有 AR109，这次没有打开到它自己的规格表。没有抄 AR109W 或 AR109GW-L。", EDOC + "618e5789/ar100-series"),
    miss("NET-02734", "AR109W", "目录有 AR109W，这次没有打开到它自己的规格表。没有抄 AR109 或 AR109GW-L。", EDOC + "618e5789/ar100-series"),
    miss("NET-02735", "AR110EC", "S 款和非 S 款目录都没有点名 AR110EC。", SDOC),
    miss("NET-02736", "AR111EC", "目录没有点名不带 S 的 AR111EC。没有抄 AR111EC-S。", SDOC),
    miss("NET-02738", "AR111-S", "目录有 AR111-S，这次没有打开到它自己的规格表。没有抄 AR111EC-S。", SDOC + "7524d34d"),
    miss("NET-02739", "AR111 - H - V2", "没有找到标题写成 AR111-H-V2 的规格页，所以不改型号、不加别名。没有抄 AR111-S。", EDOC),
    miss("NET-02740", "AR122 - H - V2", "没有找到标题写成 AR122-H-V2 的规格页，所以不改型号、不加别名。没有抄 AR1220。", EDOC),
    miss("NET-02741", "AR1200", "AR1200 系列目录没有单独点名 AR1200 主机的规格表。没有抄 AR1220。", EDOC),
    miss("NET-02742", "AR1200EC", "目录没有点名 AR1200EC。没有抄 AR1220EC。", EDOC),
    miss("NET-02748", "AR1220", "没有打开到标题是 AR1220 的规格表。没有抄已有的 AR1220-S。", EDOC),
    miss("NET-02749", "AR1220-8GE", "目录没有点名 AR1220-8GE。没有抄 AR1220 或 AR1220C-S 的 8 个千兆LAN。", EDOC),
    miss("NET-02750", "AR1220-AC", "目录没有点名 AR1220-AC。没有抄 AR1220。", EDOC),
    miss("NET-02751", "AR1220C", "没有打开到不带 S 的 AR1220C 规格表。没有抄 AR1220C-S。", EDOC),
    miss("NET-02753", "AR1220-DC", "旁侧目录出现过 AR1220-DC，这次没有打开到它的规格表。没有抄交流款。", EDOC + "12a8aee2/ar1220w"),
    miss("NET-02755", "AR1220EC", "目录没有点名 AR1220EC。没有抄 AR1220E 或 AR1220C。", EDOC),
    miss("NET-02758", "AR1220EVW", "旁侧目录出现过 AR1220EVW，这次没有打开到它的规格表。没有抄 AR1220EV 或 AR1220W。", EDOC + "12a8aee2/ar1220w"),
    miss("NET-02765", "AR1220VW", "旁侧目录出现过 AR1220VW，这次没有打开到它的规格表。没有抄 AR1220V 或 AR1220W。", EDOC + "12a8aee2/ar1220w"),
    miss("NET-02769", "AR129CGVW-L", "AR120 目录有 AR129CGVW-L，这次没有打开到它的规格表。没有抄 AR129 或 AR129GW-L。", EDOC + "cef2899f/ar120-series"),
    miss("NET-02770", "AR129CV", "AR120 目录有 AR129CV，这次没有打开到它的规格表。没有抄 AR129。", EDOC + "cef2899f/ar120-series"),
    miss("NET-02771", "AR129CVW", "AR120 目录有 AR129CVW，这次没有打开到它的规格表。没有抄 AR129CV 或 AR129W。", EDOC + "cef2899f/ar120-series"),
    miss("NET-02773", "AR129W", "这次打开的 AR120 目录没有 AR129W 这一节。没有抄 AR129 或 AR121W。", EDOC + "cef2899f/ar120-series"),
]


def blob(row: dict) -> str:
    return (row.get("summary") or "") + "".join(value for _, _, value in row["fields"])


def check_lists() -> None:
    rows_all = WRITTEN + UNWRITTEN
    ids = [row["standard_id"] for row in rows_all]
    if len(ids) != len(set(ids)) or len(ids) != 50:
        raise RuntimeError(f"条数 {len(ids)}")
    expected = {f"NET-{number:05d}" for number in range(2722, 2774)} - SKIPPED
    if set(ids) != expected or SKIPPED & set(ids):
        raise RuntimeError(set(ids) ^ expected)
    text = {row["standard_id"]: blob(row) for row in WRITTEN}
    if "25dBm" not in text["NET-02723"] or "26dBm" in text["NET-02723"] or "FAT" in text["NET-02723"]:
        raise RuntimeError("AP9131DN")
    if "26dBm" not in text["NET-02725"] or "QMA" not in text["NET-02725"]:
        raise RuntimeError("AP9132DN")
    if "12个" not in text["NET-02727"] or "21dBm" not in text["NET-02727"]:
        raise RuntimeError("AP9330DN")
    if "LTE" not in text["NET-02729"] or "1GHz" not in text["NET-02729"]:
        raise RuntimeError("AR101GW-Lc-S")
    if "900MHz" not in text["NET-02730"] or "LTE" in text["NET-02730"] or "Wi-Fi" in text["NET-02730"]:
        raise RuntimeError("AR101-S")
    if "900MHz" not in text["NET-02731"] or "LTE" in text["NET-02731"]:
        raise RuntimeError("AR101W-S")
    if "30×230×130" not in text["NET-02733"] or "千兆电口" in text["NET-02733"]:
        raise RuntimeError("AR109GW-L")
    if "百兆" not in text["NET-02743"] or "9.3" not in text["NET-02743"] or "512" in text["NET-02743"] or "千兆" in text["NET-02743"]:
        raise RuntimeError("AR121")
    if "13.26" not in text["NET-02744"] or "千兆" in text["NET-02744"] or "VDSL" in text["NET-02744"]:
        raise RuntimeError("AR121GW-L")
    if "11.32" not in text["NET-02746"] or "256MB" not in text["NET-02746"] or "512" in text["NET-02746"] or "Wi-Fi" in text["NET-02746"]:
        raise RuntimeError("AR121W")
    if "512MB" not in text["NET-02747"] or "Wi-Fi" not in text["NET-02747"] or "百兆" not in text["NET-02747"]:
        raise RuntimeError("AR121W-S")
    if "4个千兆电口" not in text["NET-02752"] or "15瓦" not in text["NET-02752"] or "20瓦" in text["NET-02752"]:
        raise RuntimeError("AR1220C-S")
    if "Combo" not in text["NET-02754"] or "20瓦" in text["NET-02754"] or "15瓦" in text["NET-02754"]:
        raise RuntimeError("AR1220E")
    if "1GB" not in text["NET-02756"] or "20瓦" not in text["NET-02756"]:
        raise RuntimeError("AR1220E-S")
    if "8个百兆" not in text["NET-02759"] or "25瓦" in text["NET-02759"]:
        raise RuntimeError("AR1220F")
    if "25瓦" not in text["NET-02760"] or "8个百兆" not in text["NET-02760"]:
        raise RuntimeError("AR1220F-S")
    if "只写WAN" not in text["NET-02761"] or "34瓦" in text["NET-02761"] or "8个" in text["NET-02761"]:
        raise RuntimeError("AR1220L")
    if "只写WAN" not in text["NET-02762"] or "32瓦" in text["NET-02762"] or "8个百兆" in text["NET-02762"]:
        raise RuntimeError("AR1220L-S")
    if "34瓦" not in text["NET-02764"] or "42瓦" in text["NET-02764"] or "Wi-Fi" in text["NET-02764"]:
        raise RuntimeError("AR1220V")
    if "42瓦" not in text["NET-02766"] or "34瓦" in text["NET-02766"] or "Wi-Fi" not in text["NET-02766"]:
        raise RuntimeError("AR1220W")
    if "42瓦" not in text["NET-02767"] or "FE4" not in text["NET-02767"]:
        raise RuntimeError("AR1220W-S")
    if "VDSL" not in text["NET-02768"] or "9.7" not in text["NET-02768"] or "12.95" in text["NET-02768"]:
        raise RuntimeError("AR129")
    if "12.95" not in text["NET-02772"] or "VDSL" in text["NET-02772"] or "9.7" in text["NET-02772"]:
        raise RuntimeError("AR129GW-L")
    if any(row.get("downlink") or row.get("uplink") or row.get("rack") for row in rows_all):
        raise RuntimeError("ports")
    counts = {}
    for row in rows_all:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        if row["fields"] and row["disposition"] != "完全匹配":
            raise RuntimeError(row["standard_id"])
        if row.get("note") and len(row["note"]) > 255:
            raise RuntimeError(row["model"])
    if counts.get("完全匹配") != len(WRITTEN) or counts.get("仍未找到") != len(UNWRITTEN):
        raise RuntimeError(counts)
    if sum(counts.values()) != 50:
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
            raise RuntimeError(f"{row['standard_id']} 不能写 {device.model!r}")
        prices[row["standard_id"]] = (device.template_id, device.original_price, device.rack_units, device.alias)
    kept = {}
    for skipped in SKIPPED:
        device = one(db, skipped)
        if not device.spec_product_id:
            raise RuntimeError(skipped)
        kept[skipped] = (device.spec_product_id, device.alias, device.template_id, device.original_price, device.model)
    dump_database()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=device.manufacturer, series=device.series, model=device.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["source_name"], page_url=row["url"], collect_date="2026-12-16",
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"],
            pdf_filename=None,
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
        template_id, original_price, old_rack, alias = prices[row["standard_id"]]
        if device.template_id != template_id or device.original_price != original_price or device.alias != alias:
            raise RuntimeError(row["standard_id"])
        if float(device.rack_units or 0) != float(old_rack or 0):
            raise RuntimeError(row["standard_id"])
        if device.model != row["model"] or device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports:
            raise RuntimeError(row["standard_id"])
    for skipped, snap in kept.items():
        device = one(db, skipped)
        if (device.spec_product_id, device.alias, device.template_id, device.original_price, device.model) != snap:
            raise RuntimeError(skipped)
    for row in UNWRITTEN:
        device = one(db, row["standard_id"])
        if device.spec_product_id or device.model != row["model"] or device.alias != prices[row["standard_id"]][3]:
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
    if detail.max_row != 2118 or detail.cell(2118, 2).value != "NET-02721" or detail.cell(2069, 2).value != "NET-02672":
        raise SystemExit(f"明细边界不对 {detail.max_row} {detail.cell(2118, 2).value}")
    if third_ws.max_row != 382 or pending.max_row != 189 or alias.max_row != 31:
        raise SystemExit("附表边界不对")
    tail = [detail.cell(2118, col).value for col in range(1, 17)]
    existing = {detail.cell(row, 2).value for row in range(2, detail.max_row + 1)}
    third_added = pending_added = 0
    ordered = sorted(WRITTEN + UNWRITTEN, key=lambda item: int(item["standard_id"].split("-")[1]))
    for row in ordered:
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
        elif row["disposition"] == "待核":
            pending_added += 1
    if detail.max_row != 2168 or detail.cell(2119, 2).value != "NET-02722" or detail.cell(2168, 2).value != "NET-02773":
        raise SystemExit(f"追加不对 {detail.max_row} {detail.cell(2119, 2).value} {detail.cell(2168, 2).value}")
    if [detail.cell(2118, col).value for col in range(1, 17)] != tail or third_added or pending_added:
        raise SystemExit(f"数量不对 三方{third_added} 待核{pending_added}")
    if third_ws.max_row != 382 or pending.max_row != 189 or alias.max_row != 31:
        raise SystemExit("附表行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    summary = wb["汇总"]
    exact_n = len(WRITTEN)
    miss_n = len(UNWRITTEN)
    cell = summary.cell(summary.max_row + 2, 1, f"NET-02722 至 NET-02773 跳过已有规格的 2 条后这 50 条：完全匹配 {exact_n}，系列级参数 0，三方 0，仍未找到 {miss_n}，待核 0，并入别名 0。FAT 和 AR 后缀没有混抄。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", exact_n, miss_n)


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
