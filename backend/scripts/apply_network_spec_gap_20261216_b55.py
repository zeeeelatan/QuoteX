"""追加这 50 条华为交换机。只写标题正好是该型号的硬件描述小节。"""
from __future__ import annotations

import os
import subprocess
import urllib.parse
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
HW = "华为/HUAWEI"
BATCH = "网络规格补采20261216-b55"


def zh(section: str) -> str:
    return f"https://support.huawei.com/enterprise/zh/doc/EDOC1000013512/{section}"


def en(section: str, slug: str) -> str:
    return f"https://support.huawei.com/enterprise/en/doc/EDOC1000013597/{section}/{slug}"


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + urllib.parse.quote(keyword)


def exact(standard_id, model, url, summary, basis, fields):
    return {
        "standard_id": standard_id, "model": model, "disposition": "完全匹配", "url": url,
        "summary": summary, "basis": basis, "fields": fields, "level": "A", "channel": "官网",
        "method": "官网文档/型号精确匹配", "note": "硬件描述标题是该型号。",
        "confidence": "高", "source_kind": "官网", "source_name": "华为",
    }


def series(standard_id, model, url, summary, basis, fields):
    return {
        "standard_id": standard_id, "model": model, "disposition": "系列级参数", "url": url,
        "summary": summary, "basis": basis, "fields": fields, "level": "A", "channel": "官网",
        "method": "官网文档/系列级参数", "note": "系列页没有某一款的口数。",
        "confidence": "高", "source_kind": "官网", "source_name": "华为",
    }


def pending(standard_id, model, url, basis):
    return {"standard_id": standard_id, "model": model, "disposition": "待核", "url": url, "basis": basis, "fields": []}


def miss(standard_id, model, url, basis):
    return {"standard_id": standard_id, "model": model, "disposition": "仍未找到", "url": url, "basis": basis, "fields": []}


def ports(text):
    return ("接口", "端口", text)


def power(text):
    return ("电源", "功耗", text)


ROWS = [
    miss("NET-03559", "S5352C-PWR-SI", zol("S5352C-PWR-SI"),
         "S5700 硬件描述目录里没有 S5352C-PWR-SI。中关村打开的标题是综合搜索。没有抄 SI，也没有抄 EI。"),
    miss("NET-03560", "S5352C-SI", zol("S5352C-SI"),
         "S5700 硬件描述目录里没有 S5352C-SI。中关村打开的标题是综合搜索。没有抄 PWR，也没有并进带 Quidway 的那一条。"),
    miss("NET-03561", "Quidway S5516", zol("Quidway S5516"),
         "中关村打开的标题是综合搜索。没有并进 Quidway S5516-DC48。"),
    miss("NET-03562", "Quidway S5516-DC48", zol("Quidway S5516-DC48"),
         "中关村打开的标题是综合搜索。没有并进不带直流的 Quidway S5516。"),
    miss("NET-03563", "S5624P-PWR", zol("S5624P-PWR"),
         "中关村打开的标题是综合搜索。没有抄 S5648，也没有抄不带 PWR 的型号。"),
    miss("NET-03564", "S5648P", zol("S5648P"),
         "中关村打开的标题是综合搜索。没有抄 S5624，也没有抄 S5648P-PWR。"),
    miss("NET-03565", "S5648P-PWR", zol("S5648P-PWR"),
         "中关村打开的标题是综合搜索。没有抄不带 PWR 的 S5648P。"),
    series("NET-03566", "S5700", zh("1cd22ac7"),
           "S5700 系列包含多种子系列，各型号口数不同",
           "机箱概述写 S5700 系列包含 LI、SI、EI、HI 等多个子系列，有的是二层，有的是三层。没有写入某一款的口数。",
           [("系列", "系列说明", "S5700 系列包含多种子系列，各型号口数不同，没有写入某一款的口数")]),
    miss("NET-03570", "S5700-24TP-SI", zol("S5700-24TP-SI"),
         "目录只有 S5700-24TP-SI-AC 和 S5700-24TP-SI-DC，没有标题正好是 S5700-24TP-SI 的小节。没有挑交流或直流。"),
    exact("NET-03572", "S5700-24TP-SI-DC", zh("d36c3c10"),
          "20个千兆电口，4个千兆Combo口；不支持PoE；最大功耗40瓦",
          "小节标题是 S5700-24TP-SI-DC。外观是20个千兆电口和4个Combo。不支持PoE，最大功耗40瓦。43.6毫米没有写成U。备份电源要求的100瓦不是整机功耗。没有抄交流款。",
          [ports("20个千兆电口，4个千兆Combo口，不支持PoE"), power("最大功耗40瓦")]),
    exact("NET-03573", "S5700-26X-SI-12S-AC", zh("ff584ad2"),
          "12个百兆或千兆光口，12个千兆电口，2个万兆光口；不支持PoE；最大功耗42.3瓦",
          "小节标题是 S5700-26X-SI-12S-AC。外观是12个百兆或千兆光口、12个千兆电口和2个万兆光口。不支持PoE，最大功耗42.3瓦。43.6毫米没有写成U。",
          [ports("12个百兆或千兆光口，12个千兆电口，2个万兆光口，不支持PoE"), power("最大功耗42.3瓦")]),
    exact("NET-03575", "S5700-28C-EI-24S", zh("91d8a942"),
          "20个百兆或千兆光口，4个千兆Combo口；不支持PoE；最大功耗63瓦",
          "小节标题是 S5700-28C-EI-24S。外观是20个百兆或千兆光口和4个Combo。不支持PoE，最大功耗63瓦。43.6毫米没有写成U。150瓦是电源模块。没有抄不带 24S 的型号。",
          [ports("20个百兆或千兆光口，4个千兆Combo口，不支持PoE"), power("最大功耗63瓦")]),
    exact("NET-03579", "S5700-28C-PWR-SI", zh("eeeb4314"),
          "20个PoE+千兆电口，4个PoE+千兆Combo口；PoE满载最大功耗466瓦，其中设备96瓦、PoE 370瓦",
          "小节标题是 S5700-28C-PWR-SI。外观是20个PoE+千兆电口和4个PoE+ Combo。PoE满载最大功耗466瓦，其中设备96瓦、PoE 370瓦。250瓦和500瓦是电源模块。没有抄 EI，也没有抄 52 口。",
          [ports("20个PoE+千兆电口，4个PoE+千兆Combo口"), power("PoE满载最大功耗466瓦，其中设备96瓦、PoE 370瓦")]),
    miss("NET-03581", "S5700-28P-LI-24S-4AH", zol("S5700-28P-LI-24S-4AH"),
         "目录里没有 S5700-28P-LI-24S-4AH。中关村打开的标题是综合搜索。没有抄 24S-AC，也没有抄不带 24S 的型号。"),
    miss("NET-03583", "S5700-28P-LI-4AH", zol("S5700-28P-LI-4AH"),
         "目录里没有 S5700-28P-LI-4AH。中关村打开的标题是综合搜索。没有抄 24S，也没有抄带 AC 的型号。"),
    exact("NET-03586", "S5700-28P-LI-DC", en("5f8d7bf6", "s5700-28p-li-dc"),
          "24个千兆电口，4个千兆光口；不支持PoE；最大功耗24瓦",
          "小节标题是 S5700-28P-LI-DC。外观是24个千兆电口和4个千兆光口。不支持PoE，最大功耗24瓦。43.6毫米没有写成U。12伏是内置电源输出。没有抄交流款。",
          [ports("24个千兆电口，4个千兆光口，不支持PoE"), power("最大功耗24瓦")]),
    exact("NET-03593", "S5700-28X-LI-DC", en("6c623591", "s5700-28x-li-dc"),
          "24个千兆电口，4个万兆光口；不支持PoE；最大功耗42瓦",
          "小节标题是 S5700-28X-LI-DC。外观是24个千兆电口和4个万兆光口。不支持PoE，最大功耗42瓦。43.6毫米没有写成U。12伏是内置电源输出。没有抄交流款，也没有抄 24S。",
          [ports("24个千兆电口，4个万兆光口，不支持PoE"), power("最大功耗42瓦")]),
    exact("NET-03601", "S5700-52C-PWR-SI", zh("9919d2f3"),
          "48个PoE+千兆电口，前插卡槽；PoE满载最大功耗917瓦，其中设备177瓦、PoE 740瓦",
          "小节标题是 S5700-52C-PWR-SI。外观是48个PoE+千兆电口和前插卡槽。PoE满载最大功耗917瓦，其中设备177瓦、PoE 740瓦。250瓦和500瓦是电源模块。没有抄 28 口，也没有抄 EI。",
          [ports("48个PoE+千兆电口，另有前插卡槽"), power("PoE满载最大功耗917瓦，其中设备177瓦、PoE 740瓦")]),
    exact("NET-03604", "S5700-52P-LI-DC", en("aa2c0af7", "s5700-52p-li-dc"),
          "48个千兆电口，4个千兆光口；不支持PoE；最大功耗48.3瓦",
          "小节标题是 S5700-52P-LI-DC。外观是48个千兆电口和4个千兆光口。不支持PoE，最大功耗48.3瓦。43.6毫米没有写成U。没有抄 28 口，也没有抄交流款。",
          [ports("48个千兆电口，4个千兆光口，不支持PoE"), power("最大功耗48.3瓦")]),
    exact("NET-03606", "S5700-52X-LI-48CS-AC", en("4d7c120c", "s5700-52x-li-48cs-ac"),
          "44个百兆或千兆CSFP光口，插满SFP时按22个光口计，另有4个千兆Combo口和4个万兆光口；不支持PoE；最大功耗79.93瓦",
          "小节标题是 S5700-52X-LI-48CS-AC。外观写44个CSFP光口，并说明插满SFP时这些光口按22个计，另有4个Combo和4个万兆光口。不支持PoE，最大功耗79.93瓦。43.6毫米没有写成U。",
          [ports("44个百兆或千兆CSFP光口，插满SFP时按22个光口计，另有4个千兆Combo口和4个万兆光口，不支持PoE"), power("最大功耗79.93瓦")]),
    miss("NET-03610", "S5700-8P-G", zol("S5700-8P-G"),
         "S5700 硬件描述目录里没有 S5700-8P-G。中关村打开的标题是综合搜索。没有抄 28 口或 52 口。"),
    miss("NET-03611", "S5700S-28P-LI", zol("S5700S-28P-LI"),
         "目录只有 S5700S-28P-LI-AC，没有标题正好是 S5700S-28P-LI 的小节。没有抄带 AC 的口数，也没有抄 S5700。"),
    miss("NET-03615", "S5700S-52P-LI", zol("S5700S-52P-LI"),
         "目录只有 S5700S-52P-LI-AC，没有标题正好是 S5700S-52P-LI 的小节。没有抄带 AC 的口数，也没有抄 28 口。"),
    exact("NET-03618", "S5701-28TP-PWR-LI-AC", en("8965c1ef", "s5701-28tp-pwr-li-ac"),
          "12个PoE+千兆电口，12个千兆电口，2个千兆光口，2个千兆Combo口；PoE满载最大功耗238.7瓦，其中设备53.9瓦、PoE 184.8瓦",
          "小节标题是 S5701-28TP-PWR-LI-AC。外观是12个PoE+千兆电口、12个千兆电口、2个千兆光口和2个Combo。PoE满载最大功耗238.7瓦，其中设备53.9瓦、PoE 184.8瓦。没有抄 S5700-28TP-PWR-LI-AC。",
          [ports("12个PoE+千兆电口，12个千兆电口，2个千兆光口，2个千兆Combo口"), power("PoE满载最大功耗238.7瓦，其中设备53.9瓦、PoE 184.8瓦")]),
    miss("NET-03619", "S5701-28X-LI-24S-AC", zol("S5701-28X-LI-24S-AC"),
         "目录有这个型号。这次没有打开到该小节的正文页，没有抄不带 24S 的 S5701-28X-LI-AC。"),
    exact("NET-03620", "S5701-28X-LI-AC", en("d09b1e14", "s5701-28x-li-ac"),
          "24个千兆电口，4个万兆光口；不支持PoE；最大功耗41瓦",
          "小节标题是 S5701-28X-LI-AC。外观是24个千兆电口和4个万兆光口。不支持PoE，最大功耗41瓦。43.6毫米没有写成U。没有抄 24S，也没有抄 S5700。",
          [ports("24个千兆电口，4个万兆光口，不支持PoE"), power("最大功耗41瓦")]),
    miss("NET-03621", "S5706", zol("S5706"),
         "S5700 硬件描述目录里没有 S5706。中关村打开的标题是综合搜索。没有把它当成 S5700 的某一款。"),
    exact("NET-03622", "S5710-108C-PWR-HI", en("4be9cb77", "s5710-108c-pwr-hi"),
          "48个PoE+千兆电口，8个万兆光口，3个前插卡槽；支持PoE",
          "小节标题是 S5710-108C-PWR-HI。外观是48个PoE+千兆电口、8个万兆光口和3个前插卡槽。1150瓦是电源模块。规格表的整机功耗这一行这次没有看全，没有另写功耗。",
          [ports("48个PoE+千兆电口，8个万兆光口，3个前插卡槽，支持PoE")]),
    pending("NET-03625", "S5710-28C-LI", en("79d6cc3e", "s5710-28c-li"),
            "同一节外观把4个Combo电口写成PoE+，规格表又写不支持PoE。两处对不上，没有写入。"),
    miss("NET-03628", "S5710-28C-PWR-LI", zol("S5710-28C-PWR-LI"),
         "目录有这个型号。这次没有打开到该小节的正文页，没有抄不带 PWR 的 S5710-28C-LI。"),
    exact("NET-03629", "S5710-28X-LI-AC", en("8ab08dbb", "s5710-28x-li-ac"),
          "24个千兆电口，4个万兆光口；不支持PoE；最大功耗32瓦",
          "小节标题是 S5710-28X-LI-AC。外观是24个千兆电口和4个万兆光口。不支持PoE，最大功耗32瓦。43.6毫米没有写成U。没有抄 S5700，也没有抄 52 口。",
          [ports("24个千兆电口，4个万兆光口，不支持PoE"), power("最大功耗32瓦")]),
    exact("NET-03631", "S5710-52C-LI", en("2e63e427", "s5710-52c-li"),
          "48个千兆电口，前插卡槽；不支持PoE；最大功耗78瓦",
          "小节标题是 S5710-52C-LI。外观是48个千兆电口和前插卡槽，上行口在插卡上，没有写成固定光口。不支持PoE，最大功耗78瓦。150瓦是电源模块。没有抄 PWR。",
          [ports("48个千兆电口，另有前插卡槽，不支持PoE"), power("最大功耗78瓦")]),
    exact("NET-03634", "S5710-52C-PWR-LI", en("89d505e8", "s5710-52c-pwr-li"),
          "48个PoE+千兆电口；PoE满载最大功耗917瓦，其中设备177瓦、PoE 740瓦",
          "小节标题是 S5710-52C-PWR-LI。外观是48个PoE+千兆电口。PoE满载最大功耗917瓦，其中设备177瓦、PoE 740瓦。没有抄不带 PWR 的型号，也没有抄 28 口。",
          [ports("48个PoE+千兆电口"), power("PoE满载最大功耗917瓦，其中设备177瓦、PoE 740瓦")]),
    miss("NET-03635", "S5710-52X-LI-AC", zol("S5710-52X-LI-AC"),
         "目录有这个型号。这次没有打开到该小节的正文页，没有抄 28 口，也没有抄 S5700。"),
    series("NET-03636", "S5720", zh("85db7b7d"),
           "S5720 分成 LI、SI、EI、HI 等子系列，各型号口数不同",
           "机箱目录把 S5720-LI、S5720-SI、S5720-EI、S5720-HI 分开列。没有标题是 S5720 的单型号小节，没有写入某一款的口数。",
           [("系列", "系列说明", "S5720 分成多个子系列，各型号口数不同，没有写入某一款的口数")]),
    miss("NET-03642", "S5720-28P-LIC-AC", zol("S5720-28P-LIC-AC"),
         "目录里没有 S5720-28P-LIC-AC。没有猜成 S5720-28P-LI-AC 或 S5720-28P-SI-AC。"),
    miss("NET-03647", "S5720-28TP-PWR-LI-ACL", zol("S5720-28TP-PWR-LI-ACL"),
         "目录有这个型号。这次没有打开到该小节的正文页，没有抄不带 ACL 的型号。"),
    miss("NET-03649", "S5720-28X-LI-24S-DC", zol("S5720-28X-LI-24S-DC"),
         "目录有这个型号。这次没有打开到该小节的正文页，没有抄交流款，也没有抄不带 24S 的型号。"),
    exact("NET-03651", "S5720-28X-LI-DC", en("8059ab0e", "s5720-28x-li-dc"),
          "24个千兆电口，4个万兆光口；不支持PoE；最大功耗31瓦",
          "小节标题是 S5720-28X-LI-DC。外观是24个千兆电口和4个万兆光口，电源端子是直流。不支持PoE，最大功耗31瓦。12伏是内置电源输出。没有抄交流款，也没有抄 24S。",
          [ports("24个千兆电口，4个万兆光口，不支持PoE"), power("最大功耗31瓦")]),
    exact("NET-03654", "S5720-28X-PWR-LI-ACF", en("4a06c819", "s5720-28x-pwr-li-acf"),
          "24个PoE+千兆电口，4个万兆光口；不用PoE最大功耗45瓦，PoE满载984瓦，其中PoE 739.2瓦",
          "小节标题是 S5720-28X-PWR-LI-ACF。固定口是24个PoE+千兆电口和4个万兆光口。不用PoE最大功耗45瓦，PoE满载984瓦，其中PoE 739.2瓦。12伏和-53伏是电源输出，不是整机功耗。没有抄不带 PWR 的型号。",
          [ports("24个PoE+千兆电口，4个万兆光口"), power("不用PoE最大功耗45瓦，PoE满载984瓦，其中PoE 739.2瓦")]),
    pending("NET-03656", "S5720-28X-PWR-SI-AC(DC)", zol("S5720-28X-PWR-SI-AC(DC)"),
            "没有标题是 S5720-28X-PWR-SI-AC(DC) 的小节。交流款不用PoE为56.1瓦、PoE满载913瓦，直流款不用PoE为56.3瓦、PoE满载887瓦。功耗对不上，没有写入。"),
    exact("NET-03659", "S5720-28X-SI-24S-DC", zh("e56acfe4"),
          "16个百兆或千兆光口，8个千兆Combo口，4个万兆光口；不支持PoE；最大功耗42.7瓦",
          "小节标题是 S5720-28X-SI-24S-DC。外观是16个百兆或千兆光口、8个Combo和4个万兆光口。不支持PoE，最大功耗42.7瓦。43.6毫米没有写成U。12伏是内置电源输出。没有抄交流款，也没有抄 LI。",
          [ports("16个百兆或千兆光口，8个千兆Combo口，4个万兆光口，不支持PoE"), power("最大功耗42.7瓦")]),
    pending("NET-03661", "S5720-28X-SI-AC(DC)", zol("S5720-28X-SI-AC(DC)"),
            "没有标题是 S5720-28X-SI-AC(DC) 的小节。交流款最大功耗37.5瓦，直流款最大功耗36.9瓦。功耗对不上，没有写入。"),
    miss("NET-03663", "S5720-32C-HI-24S", zol("S5720-32C-HI-24S"),
         "目录只有 S5720-32C-HI-24S-AC，没有标题正好是 S5720-32C-HI-24S 的小节。没有抄带 AC 的口数。"),
    exact("NET-03664", "S5720-32C-HI-24S-AC", zh("cfe9566"),
          "16个百兆或千兆光口，8个千兆Combo口，4个万兆光口；不支持PoE；最大功耗172.7瓦",
          "小节标题是 S5720-32C-HI-24S-AC。外观是16个百兆或千兆光口、8个Combo和4个万兆光口。不支持PoE，最大功耗172.7瓦。350瓦和600瓦是电源模块。44.4毫米没有写成U。",
          [ports("16个百兆或千兆光口，8个千兆Combo口，4个万兆光口，不支持PoE"), power("最大功耗172.7瓦")]),
    miss("NET-03670", "S5720-36C-EI", zol("S5720-36C-EI"),
         "目录只有 S5720-36C-EI-AC 和 S5720-36C-EI-DC，没有标题正好是 S5720-36C-EI 的小节。没有挑交流或直流，也没有抄 28S。"),
    exact("NET-03672", "S5720-36C-EI-28S-DC", zh("4630500a"),
          "24个百兆或千兆光口，4个千兆Combo口，4个万兆光口；不支持PoE；最大功耗83.9瓦",
          "小节标题是 S5720-36C-EI-28S-DC。外观是24个百兆或千兆光口、4个Combo和4个万兆光口。不支持PoE，最大功耗83.9瓦。150瓦是电源模块。没有抄交流款，也没有抄不带 28S 的型号。",
          [ports("24个百兆或千兆光口，4个千兆Combo口，4个万兆光口，不支持PoE"), power("最大功耗83.9瓦")]),
    miss("NET-03686", "S5720-52X-LI-24S-AC1", zol("S5720-52X-LI-24S-AC1"),
         "目录里没有带 AC1 的这一条。没有抄 48S，也没有抄不带 AC1 的型号。"),
    miss("NET-03688", "S5720-52X-LI-48S-AC1", zol("S5720-52X-LI-48S-AC1"),
         "目录里是 S5720-52X-LI-48S-AC，没有带 AC1 的标题。没有把不带 AC1 的口数写进来，也没有抄 24S。"),
    miss("NET-03689", "S5720-52X-LI-48S-DC1", zol("S5720-52X-LI-48S-DC1"),
         "目录里没有带 DC1 的这一条。没有抄 AC1，也没有抄不带 DC1 的型号。"),
]


def check_lists() -> None:
    if len(ROWS) != 50 or len({row["standard_id"] for row in ROWS}) != 50:
        raise RuntimeError("count")
    urls = [row["url"] for row in ROWS]
    if len(urls) != len(set(urls)):
        raise RuntimeError("links")
    counts = {}
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        if "电源功率没有写" in row["basis"] or "1U" in (row.get("summary") or ""):
            raise RuntimeError(row["standard_id"])
    if counts != {"完全匹配": 20, "系列级参数": 2, "仍未找到": 25, "待核": 3}:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46437:
        raise RuntimeError("spec id")
    kept_pwr = one(db, "NET-03419")
    kept_si = one(db, "NET-03420")
    if kept_pwr.spec_product_id != 46429 or kept_si.spec_product_id != 46437:
        raise RuntimeError("frozen")
    pwr_summary, si_summary = kept_pwr.spec_summary, kept_si.spec_summary
    prices = {}
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != HW or item.spec_product_id or item.is_archived:
            raise RuntimeError(row["standard_id"])
        prices[row["standard_id"]] = (item.template_id, item.original_price, item.rack_units, item.alias)
    dump_database()
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=item.manufacturer, series=item.series, model=item.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site="华为", page_url=row["url"], collect_date="2026-12-16",
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"], pdf_filename=None,
        )
        db.add(spec)
        db.flush()
        for index, (section, name, value) in enumerate(row["fields"]):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        item.spec_product_id = spec.id
        item.spec_match_method = row["method"]
        item.source_level = row["level"]
        item.source_url = row["url"]
        item.evidence_file = None
        item.spec_summary = row["summary"]
        item.switching_cap_gbps = None
        item.downlink_ports = None
        item.uplink_ports = None
    db.flush()
    for row in ROWS:
        item = one(db, row["standard_id"])
        template_id, original_price, old_rack, alias = prices[row["standard_id"]]
        if item.template_id != template_id or item.original_price != original_price or item.alias != alias:
            raise RuntimeError(row["standard_id"])
        if float(item.rack_units or 0) != float(old_rack or 0):
            raise RuntimeError(row["standard_id"])
        if item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if not item.spec_product_id or item.spec_product_id <= 46437:
                raise RuntimeError(row["standard_id"])
        elif item.spec_product_id:
            raise RuntimeError(row["standard_id"])
    if one(db, "NET-03419").spec_summary != pwr_summary or one(db, "NET-03420").spec_summary != si_summary:
        raise RuntimeError("frozen")
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    check_lists()
    wb = load_workbook(EXCEL)
    detail, params, pending_sheet = wb["明细"], wb["参数明细"], wb["待核"]
    if detail.cell(2768, 2).value != "NET-03558" or detail.cell(2719, 2).value != "NET-03487":
        raise SystemExit("明细边界不对")
    if detail.cell(2769, 2).value:
        raise SystemExit("2769 已有内容")
    if pending_sheet.max_row != 221 or wb["三方来源"].max_row != 427 or wb["并入别名"].max_row != 37 or params.max_row != 7461:
        raise SystemExit(f"附表边界不对 {pending_sheet.max_row} {params.max_row}")
    existing = {detail.cell(row, 2).value for row in range(2, 2769)}
    pending_added = 0
    for offset, row in enumerate(ROWS):
        if row["standard_id"] in existing:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        excel_row = 2769 + offset
        values = [
            "网络", row["standard_id"], HW, row["model"], row["disposition"], row["model"], "",
            row["url"], None, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
            row.get("confidence"), row.get("source_kind"), row.get("source_name"),
            None if written else row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, excel_row, col, value)
        if written:
            for section, name, value in row["fields"]:
                param_row = params.max_row + 1
                for col, cell in enumerate(["网络", row["standard_id"], HW, row["model"], row["disposition"], section, name, value], 1):
                    _put(params, param_row, col, cell)
        if row["disposition"] == "待核":
            pending_added += 1
            pending_row = pending_sheet.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], HW, row["model"], row["url"], row["basis"]], 1):
                _put(pending_sheet, pending_row, col, cell)
    if detail.cell(2768, 2).value != "NET-03558" or detail.cell(2769, 2).value != "NET-03559" or detail.cell(2818, 2).value != "NET-03689":
        raise SystemExit("追加不对")
    if pending_added != 3 or pending_sheet.max_row != 224 or wb["三方来源"].max_row != 427 or wb["并入别名"].max_row != 37:
        raise SystemExit("附表被改")
    ids = [detail.cell(row, 2).value for row in range(2769, 2819)]
    if ids != [row["standard_id"] for row in ROWS]:
        raise SystemExit("顺序不对")
    detail.auto_filter.ref = "A1:P2818"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    pending_sheet.auto_filter.ref = f"A1:F{pending_sheet.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 20，系列级参数 2，三方 0，仍未找到 25，待核 3，并入别名 0。交流和直流功耗对不上的没有写入。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 20, 2, 0, 25, 3, 0)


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
