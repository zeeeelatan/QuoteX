"""追加这 50 条。只写标题正好是该型号或该系列的小节。"""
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
BATCH = "网络规格补采20261216-b56"


def zh(doc: str, section: str) -> str:
    return f"https://support.huawei.com/enterprise/zh/doc/{doc}/{section}"


def en(section: str, slug: str) -> str:
    return f"https://support.huawei.com/enterprise/en/doc/EDOC1000013597/{section}/{slug}"


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + urllib.parse.quote(keyword)


def exact(standard_id, model, url, summary, basis, fields, rack=None):
    row = {
        "standard_id": standard_id, "model": model, "disposition": "完全匹配", "url": url,
        "summary": summary, "basis": basis, "fields": fields, "level": "A", "channel": "官网",
        "method": "官网文档/型号精确匹配", "note": "硬件描述标题是该型号。",
        "confidence": "高", "source_kind": "官网", "source_name": "华为",
    }
    if rack is not None:
        row["rack"] = rack
    return row


def series(standard_id, model, url, summary, basis):
    return {
        "standard_id": standard_id, "model": model, "disposition": "系列级参数", "url": url,
        "summary": summary, "basis": basis,
        "fields": [("系列", "系列说明", summary)], "level": "A", "channel": "官网",
        "method": "官网文档/系列级参数", "note": "系列页没有某一款的口数或槽位。",
        "confidence": "高", "source_kind": "官网", "source_name": "华为",
    }


def third(standard_id, model, url, summary, basis, fields):
    return {
        "standard_id": standard_id, "model": model, "disposition": "三方", "url": url,
        "summary": summary, "basis": basis, "fields": fields, "level": "C", "channel": "三方",
        "method": "三方渠道/型号精确匹配", "note": "中关村店铺标题是该型号。",
        "confidence": "低", "source_kind": "三方", "source_name": "中关村在线",
    }


def pending(standard_id, model, url, basis):
    return {"standard_id": standard_id, "model": model, "disposition": "待核", "url": url, "basis": basis, "fields": []}


def miss(standard_id, model, url, basis):
    return {"standard_id": standard_id, "model": model, "disposition": "仍未找到", "url": url, "basis": basis, "fields": []}


def ports(text):
    return ("接口", "端口", text)


def power(text):
    return ("电源", "功耗", text)


S5700 = "EDOC1000013512"
ROWS = [
    exact("NET-03691", "S5720-52X-LI-DC", en("75f8da0f", "s5720-52x-li-dc"),
          "48个千兆电口，4个万兆光口；不支持PoE；最大功耗51.6瓦",
          "小节标题是 S5720-52X-LI-DC。外观是48个千兆电口和4个万兆光口。不支持PoE，最大功耗51.6瓦。43.6毫米没有写成U。12伏是内置电源输出。没有抄交流款。",
          [ports("48个千兆电口，4个万兆光口，不支持PoE"), power("最大功耗51.6瓦")]),
    exact("NET-03693", "S5720-52X-PWR-LI-ACF", en("159404ff", "s5720-52x-pwr-li-acf"),
          "48个PoE+千兆电口，4个万兆光口；不用PoE最大功耗52.1瓦，PoE满载977瓦，其中设备237.8瓦、PoE 739.2瓦",
          "小节标题是 S5720-52X-PWR-LI-ACF。外观是48个PoE+千兆电口和4个万兆光口。不用PoE最大功耗52.1瓦，PoE满载977瓦，其中设备237.8瓦、PoE 739.2瓦。740瓦是内置电源能供给PoE的功率。12伏和-53伏是内置电源输出。",
          [ports("48个PoE+千兆电口，4个万兆光口"), power("不用PoE最大功耗52.1瓦，PoE满载977瓦，其中设备237.8瓦、PoE 739.2瓦")]),
    exact("NET-03695", "S5720-52X-PWR-SI-AC(DC)", en("a3f3c66e", "s5720-52x-pwr-si-ac"),
          "不用PoE最大功耗93.1瓦，PoE满载943.2瓦，其中设备203.2瓦、PoE 740瓦",
          "交流小节和直流小节的功耗都是不用PoE 93.1瓦、PoE满载943.2瓦，其中设备203.2瓦、PoE 740瓦。500瓦和650瓦是电源模块。直流页是 EDOC1000013512/de84322b。这次打开的正文没有单独列出外观口数，没有从 ACF 抄口数。",
          [power("不用PoE最大功耗93.1瓦，PoE满载943.2瓦，其中设备203.2瓦、PoE 740瓦")]),
    exact("NET-03696", "S5720-52X-PWR-SI-ACF", zh(S5700, "e714b4b1"),
          "48个PoE+千兆电口，4个万兆光口；不用PoE最大功耗94.8瓦，PoE满载1631.5瓦，其中设备191.5瓦、PoE 1440瓦",
          "小节标题是 S5720-52X-PWR-SI-ACF。外观是48个PoE+千兆电口和4个万兆光口。不用PoE最大功耗94.8瓦，PoE满载1631.5瓦，其中设备191.5瓦、PoE 1440瓦。1150瓦和1000瓦是电源模块。没有抄不带 ACF 的型号。",
          [ports("48个PoE+千兆电口，4个万兆光口"), power("不用PoE最大功耗94.8瓦，PoE满载1631.5瓦，其中设备191.5瓦、PoE 1440瓦")]),
    miss("NET-03698", "S5720-52X-SI", zol("S5720-52X-SI"),
         "目录只有 S5720-52X-SI-AC 和 S5720-52X-SI-DC。交流最大功耗56.8瓦，直流57.9瓦。没有挑一款。"),
    pending("NET-03701", "S5720-52X-SI-AC(DC)", zol("S5720-52X-SI-AC(DC)"),
            "交流小节 EDOC1000013512/ea3f2e19 最大功耗56.8瓦，直流小节 EDOC1000013597/9748da5c 最大功耗57.9瓦。两边都是48个千兆电口和4个万兆光口，功耗对不上，没有写入。"),
    exact("NET-03702", "S5720-52X-SI-DC", en("9748da5c", "s5720-52x-si-dc"),
          "48个千兆电口，4个万兆光口；不支持PoE；最大功耗57.9瓦",
          "小节标题是 S5720-52X-SI-DC。外观是48个千兆电口和4个万兆光口。不支持PoE，最大功耗57.9瓦。44.4毫米没有写成U。60瓦和150瓦是电源模块。没有抄交流款的56.8瓦。",
          [ports("48个千兆电口，4个万兆光口，不支持PoE"), power("最大功耗57.9瓦")]),
    exact("NET-03705", "S5720-56C-EI-48S-DC", zh(S5700, "308c6cca"),
          "48个百兆或千兆光口，4个万兆光口，后插卡槽；不支持PoE；最大功耗104瓦",
          "小节标题是 S5720-56C-EI-48S-DC。外观是48个百兆或千兆光口、4个万兆光口和后插卡槽。不支持PoE，最大功耗104瓦。44.4毫米没有写成U。150瓦是电源模块。没有抄不带 48S 的型号。",
          [ports("48个百兆或千兆光口，4个万兆光口，另有后插卡槽，不支持PoE"), power("最大功耗104瓦")]),
    exact("NET-03708", "S5720-56C-HI-AC", en("1c9c4e44", "s5720-56c-hi-ac"),
          "48个千兆电口，4个万兆光口，后插卡槽；不支持PoE；最大功耗183.3瓦",
          "小节标题是 S5720-56C-HI-AC。外观是48个千兆电口、4个万兆光口和后插卡槽。不支持PoE，最大功耗183.3瓦。44.4毫米没有写成U。600瓦和350瓦是电源模块。没有抄 PWR，也没有抄 EI。",
          [ports("48个千兆电口，4个万兆光口，另有后插卡槽，不支持PoE"), power("最大功耗183.3瓦")]),
    exact("NET-03712", "S5720-56C-PWR-HI-AC", en("3a12180d", "s5720-56c-pwr-hi-ac"),
          "48个PoE+千兆电口，4个万兆光口，后插卡槽；PoE满载最大功耗1739瓦，其中设备299瓦、PoE 1440瓦",
          "小节标题是 S5720-56C-PWR-HI-AC。外观是48个PoE+千兆电口、4个万兆光口和后插卡槽。PoE满载最大功耗1739瓦，其中设备299瓦、PoE 1440瓦。1150瓦是电源模块。没有抄 AC1 的 1036 瓦。",
          [ports("48个PoE+千兆电口，4个万兆光口，另有后插卡槽"), power("PoE满载最大功耗1739瓦，其中设备299瓦、PoE 1440瓦")]),
    exact("NET-03713", "S5720-56C-PWR-HI-AC1", en("fd578112", "s5720-56c-pwr-hi-ac1"),
          "48个PoE+千兆电口，4个万兆光口，后插卡槽；不用PoE最大功耗188.74瓦，PoE满载1036瓦，其中设备296瓦、PoE 740瓦",
          "小节标题是 S5720-56C-PWR-HI-AC1。外观是48个PoE+千兆电口、4个万兆光口和后插卡槽。不用PoE最大功耗188.74瓦，PoE满载1036瓦，其中设备296瓦、PoE 740瓦。580瓦是电源模块。没有抄不带 AC1 的 1739 瓦。",
          [ports("48个PoE+千兆电口，4个万兆光口，另有后插卡槽"), power("不用PoE最大功耗188.74瓦，PoE满载1036瓦，其中设备296瓦、PoE 740瓦")]),
    exact("NET-03724", "S5720S-28P-SI-AC", zh(S5700, "40e812f0"),
          "24个千兆电口，4个千兆光口；不支持PoE；最大功耗29.1瓦",
          "小节标题是 S5720S-28P-SI-AC。外观是24个千兆电口和4个千兆光口。不支持PoE，最大功耗29.1瓦。43.6毫米没有写成U。12伏是内置电源输出。没有抄 S5720，也没有抄 52 口。",
          [ports("24个千兆电口，4个千兆光口，不支持PoE"), power("最大功耗29.1瓦")]),
    exact("NET-03726", "S5720S-28TP-PWR-LI-ACL", en("36e59869", "s5720s-28tp-pwr-li-acl"),
          "8个PoE+千兆电口，16个千兆电口，2个千兆Combo口，2个千兆光口；不用PoE最大功耗24.4瓦，PoE满载165.6瓦，其中设备42.4瓦、PoE 123.2瓦",
          "小节标题是 S5720S-28TP-PWR-LI-ACL。外观是8个PoE+千兆电口、16个千兆电口、2个Combo和2个千兆光口。不用PoE最大功耗24.4瓦，PoE满载165.6瓦，其中设备42.4瓦、PoE 123.2瓦。124瓦是内置电源能供给PoE的功率。没有抄不带 S 的型号。",
          [ports("8个PoE+千兆电口，16个千兆电口，2个千兆Combo口，2个千兆光口"), power("不用PoE最大功耗24.4瓦，PoE满载165.6瓦，其中设备42.4瓦、PoE 123.2瓦")]),
    exact("NET-03731", "S5720S-28X-SI-DC", en("e70a8d2", "s5720s-28x-si-dc"),
          "24个千兆电口，4个万兆光口；不支持PoE；最大功耗33瓦",
          "小节标题是 S5720S-28X-SI-DC。外观是24个千兆电口和4个万兆光口。不支持PoE，最大功耗33瓦。43.6毫米没有写成U。12伏是内置电源输出。没有抄交流款，也没有抄 S5720。",
          [ports("24个千兆电口，4个万兆光口，不支持PoE"), power("最大功耗33瓦")]),
    exact("NET-03734", "S5720S-52P-SI-AC", en("b54963f1", "s5720s-52p-si-ac"),
          "48个千兆电口，4个千兆光口；不支持PoE；最大功耗51.5瓦",
          "小节标题是 S5720S-52P-SI-AC。外观是48个千兆电口和4个千兆光口。不支持PoE，最大功耗51.5瓦。43.6毫米没有写成U。12伏是内置电源输出。没有抄 28 口，也没有抄 EI。",
          [ports("48个千兆电口，4个千兆光口，不支持PoE"), power("最大功耗51.5瓦")]),
    miss("NET-03735", "S5720S-52X-LI-24S-AC1", zol("S5720S-52X-LI-24S-AC1"),
         "S5720S-LI 目录里有 S5720S-52X-LI-AC，没有标题正好是 S5720S-52X-LI-24S-AC1 的小节。没有抄不带 24S 的型号，也没有抄 AC。"),
    exact("NET-03739", "S5720S-52X-SI-DC", zh(S5700, "fbd1d9d3"),
          "48个千兆电口，4个万兆光口；不支持PoE；最大功耗59.7瓦",
          "小节标题是 S5720S-52X-SI-DC。外观是48个千兆电口和4个万兆光口，电源端子是直流。不支持PoE，最大功耗59.7瓦。43.6毫米没有写成U。12伏是内置电源输出。没有抄 28 口，也没有抄 S5720。",
          [ports("48个千兆电口，4个万兆光口，不支持PoE"), power("最大功耗59.7瓦")]),
    miss("NET-03741", "S5720S - 52P - EI - AC", zh(S5700, "3670025c"),
         "打开的小节标题是 S5720-52P-EI-AC，不是 S5720S-52P-EI-AC。没有改名，没有并进 SI 或 LI，也没有抄这一节的口数。"),
    exact("NET-03742", "S5721-28X-SI-24S-AC", zh(S5700, "21e6e049"),
          "16个百兆或千兆光口，8个千兆Combo口，4个万兆光口；不支持PoE；最大功耗41瓦",
          "小节标题是 S5721-28X-SI-24S-AC。外观是16个百兆或千兆光口、8个Combo和4个万兆光口。不支持PoE，最大功耗41瓦。44.4毫米没有写成U。60瓦和150瓦是电源模块。没有抄 S5720。",
          [ports("16个百兆或千兆光口，8个千兆Combo口，4个万兆光口，不支持PoE"), power("最大功耗41瓦")]),
    miss("NET-03751", "S5730-48C-SI", en("92f8a2c9", "s5730-48c-si-ac"),
         "打开的小节标题是 S5730-48C-SI-AC，不是 S5730-48C-SI。没有抄交流款的口数和62.4瓦。"),
    exact("NET-03777", "S5731-H48T4XC-B", zh(S5700, "efbde9ef"),
          "48个千兆电口，4个万兆光口；不支持PoE；最大功耗130瓦",
          "小节标题是 S5731-H48T4XC-B。外观是48个千兆电口和4个万兆光口。不支持PoE，最大功耗130瓦。43.6毫米没有写成U。150瓦和180瓦是电源模块。没有抄不带 B 的型号。",
          [ports("48个千兆电口，4个万兆光口，不支持PoE"), power("最大功耗130瓦")]),
    series("NET-03806", "S5735", zh(S5700, "85db7b7d"),
           "S5735 分成 L、S 等子系列，各型号口数不同",
           "机箱目录把 S5735-L、S5735-S 等分成不同子系列。没有写入某一款的口数。"),
    series("NET-03807", "S5735-L", zh(S5700, "189bb6b5"),
           "S5735-L 包含多种型号，各型号口数不同",
           "小节标题是 S5735-L，下面列出多种型号。没有写入某一款的口数。"),
    series("NET-03835", "S5735-S", zh(S5700, "9593bb40"),
           "S5735-S 包含多种型号，各型号口数不同",
           "小节标题是 S5735-S，下面列出多种型号。没有写入某一款的口数，也没有抄 S5735-L。"),
    series("NET-03858", "S5735S-L", zh(S5700, "34f2213f"),
           "S5735S-L 包含多种型号，各型号口数不同",
           "小节标题是 S5735S-L，下面列出多种型号。没有写入某一款的口数，也没有抄 S5735-L。"),
    series("NET-03893", "S5735S-S Switch", "https://support.huawei.com/enterprise/en/doc/EDOC1000013597/b9fa2cca/s5735s-s",
           "S5735S-S 包含多种型号，各型号口数不同",
           "小节标题是 S5735S-S。没有写入某一款的口数，也没有抄 S5735-S。"),
    series("NET-03904", "S5736-S", zh(S5700, "97d50519"),
           "S5736-S 包含多种型号，各型号口数不同",
           "小节标题是 S5736-S，下面列出多种型号。没有写入某一款的口数。"),
    third("NET-03912", "S5820EC-10P", "http://shop.zol.com/shop_182585/33505066.html",
          "8个千兆电口，2个千兆光口；最大功耗11.86瓦；背板带宽68Gbps",
          "官网文档合集没有这一款的硬件小节。中关村店铺标题是华为 S5820EC-10P。8个千兆电口、2个千兆光口，最大功耗11.86瓦，背板带宽68Gbps。43.6毫米没有写成U。没有抄 PWR。",
          [ports("8个千兆电口，2个千兆光口"), power("最大功耗11.86瓦"), ("性能", "背板带宽", "68Gbps")]),
    third("NET-03913", "S5820EC-10P-PWR", "http://shop.zol.com/shop_182585/33505067.html",
          "8个千兆电口，2个千兆光口；不用PoE最大功耗14.63瓦，使用PoE 159.2瓦，其中PoE 123.2瓦；背板带宽68Gbps",
          "中关村店铺标题是华为 S5820EC-10P-PWR。8个千兆电口、2个千兆光口。不用PoE最大功耗14.63瓦，使用PoE 159.2瓦，其中PoE 123.2瓦。背板带宽68Gbps。没有抄不带 PWR 的11.86瓦。",
          [ports("8个千兆电口，2个千兆光口"), power("不用PoE最大功耗14.63瓦，使用PoE 159.2瓦，其中PoE 123.2瓦"), ("性能", "背板带宽", "68Gbps")]),
    miss("NET-03914", "S5820EC-28P", zol("S5820EC-28P"),
         "官网文档合集没有 S5820EC-28P 的硬件小节。中关村打开的标题不是这一款。没有抄 10P。"),
    miss("NET-03915", "S5820EC-28P-PWR", zol("S5820EC-28P-PWR"),
         "官网文档合集没有 S5820EC-28P-PWR 的硬件小节。中关村打开的标题不是这一款。没有抄 10P-PWR，也没有抄不带 PWR 的型号。"),
    miss("NET-03916", "S6324-EI", zol("S6324-EI"),
         "现行 S5700 硬件描述目录里没有 S6324-EI。中关村打开的标题是综合搜索。没有抄 S6348。"),
    miss("NET-03917", "S6348-EI", zol("S6348-EI"),
         "现行 S5700 硬件描述目录里没有 S6348-EI。中关村打开的标题是综合搜索。没有抄 S6324。"),
    miss("NET-03918", "Quidway S6506", zol("Quidway S6506"),
         "中关村打开的标题是综合搜索。没有并进 S6506R 或 S6502。"),
    miss("NET-03919", "Quidway S6506R", zol("Quidway S6506R"),
         "中关村打开的标题是综合搜索。没有并进 Quidway S6506，也没有并进 S6506R-AC。"),
    miss("NET-03920", "Quidway S6506R-DC48", zol("Quidway S6506R-DC48"),
         "中关村打开的标题是综合搜索。没有并进不带 DC48 的 S6506R。"),
    miss("NET-03921", "S6502", zol("S6502"),
         "中关村打开的标题是综合搜索。没有抄 S6506。"),
    miss("NET-03922", "S6506R", zol("S6506R"),
         "中关村打开的标题是综合搜索。没有并进带 Quidway 的那一条，也没有并进 S6506R-AC。"),
    miss("NET-03923", "S6506R-AC", zol("S6506R-AC"),
         "中关村打开的标题是综合搜索。没有并进不带 AC 的 S6506R。"),
    series("NET-03926", "S6720", zh("EDOC1000013560", "85db7b7d"),
           "S6720 分成 LI、SI、EI、HI 等子系列，各型号口数不同",
           "S6700 机箱目录把 S6720-LI、S6720-SI、S6720-EI、S6720-HI 分成不同子系列。没有写入某一款的口数。"),
    series("NET-03968", "S7700", zh("EDOC1000013717", "7acb3cd6"),
           "S7700 包含多种机框，槽位数不同",
           "机框页列出 S7703、S7706、S7710、S7712 等机框，槽位数不同。没有写入某一款的槽位。没有并进 S7700-Switch。"),
    miss("NET-03969", "S7700-Switch", zol("S7700-Switch"),
         "打开的是 S7700 机框页，标题不是 S7700-Switch。没有并进 S7700，也没有抄槽位数。"),
    miss("NET-03976", "S7802", zol("S7802"),
         "中关村打开的标题是综合搜索。没有抄 S7803、S7806 或 S7810 的槽位。"),
    miss("NET-03977", "S7803", zol("S7803"),
         "中关村打开的标题是综合搜索。没有抄 S7802 或 S7806 的槽位。"),
    miss("NET-03978", "S7806", zol("S7806"),
         "中关村打开的标题是综合搜索。没有抄 S7803 或 S7810 的槽位。"),
    miss("NET-03979", "S7810", zol("S7810"),
         "中关村打开的标题是综合搜索。没有抄 S7806 的槽位。"),
    exact("NET-03980", "S7905", zh("EDOC1000166612", "47b066ed"),
          "3个业务板槽，2个主控槽；业务口在线卡上；满配最大功耗900瓦；高度4U",
          "小节标题是 S7905。3个业务板槽、2个主控槽，业务口在线卡上。满配最大功耗900瓦。页面写了4U。2200瓦和3000瓦是电源模块。没有抄 S7908。",
          [ports("3个业务板槽，2个主控槽，业务口在线卡上"), power("满配最大功耗900瓦")], rack=4),
    exact("NET-03981", "S7908", zh("EDOC1000166612", "39011a50"),
          "6个业务板槽，2个主控槽；业务口在线卡上；满配最大功耗1900瓦；高度10U",
          "小节标题是 S7908。6个业务板槽、2个主控槽，业务口在线卡上。满配最大功耗1900瓦。页面写了10U。2200瓦和3000瓦是电源模块。没有抄 S7905 的3个业务槽。",
          [ports("6个业务板槽，2个主控槽，业务口在线卡上"), power("满配最大功耗1900瓦")], rack=10),
    miss("NET-03982", "S8505", zol("S8505"),
         "中关村打开的标题是综合搜索。没有抄 S7905，也没有抄 S8508。"),
    miss("NET-03983", "S8508", zol("S8508"),
         "中关村打开的标题是综合搜索。没有抄 S8505，也没有抄 S7908。"),
]


def check_lists() -> None:
    counts = {}
    urls = []
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        urls.append(row["url"])
        if "电源功率没有写" in row["basis"] or "电源功率没有写" in (row.get("summary") or ""):
            raise RuntimeError(row["standard_id"])
    if len(ROWS) != 50 or len(set(urls)) != 50 or len({row["standard_id"] for row in ROWS}) != 50:
        raise RuntimeError("rows")
    if counts != {"完全匹配": 18, "系列级参数": 8, "三方": 2, "仍未找到": 21, "待核": 1}:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46464:
        raise RuntimeError("spec id")
    if one(db, "NET-03419").spec_product_id != 46429 or one(db, "NET-03420").spec_product_id != 46437:
        raise RuntimeError("frozen")
    frozen = {}
    for spec_id in range(46438, 46465):
        product = db.get(DeviceSpecProduct, spec_id)
        frozen[spec_id] = (product.model, product.remark)
    kept = {sid: one(db, sid).spec_summary for sid in ("NET-03419", "NET-03420")}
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
        if row.get("rack") is not None:
            item.rack_units = row["rack"]
    db.flush()
    for row in ROWS:
        item = one(db, row["standard_id"])
        template_id, original_price, old_rack, alias = prices[row["standard_id"]]
        if item.template_id != template_id or item.original_price != original_price or item.alias != alias:
            raise RuntimeError(row["standard_id"])
        expected_rack = row["rack"] if row.get("rack") is not None else old_rack
        if float(item.rack_units or 0) != float(expected_rack or 0):
            raise RuntimeError(row["standard_id"])
        if item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if not item.spec_product_id or item.spec_product_id <= 46464:
                raise RuntimeError(row["standard_id"])
        elif item.spec_product_id:
            raise RuntimeError(row["standard_id"])
    for spec_id, snapshot in frozen.items():
        product = db.get(DeviceSpecProduct, spec_id)
        if (product.model, product.remark) != snapshot:
            raise RuntimeError(spec_id)
    for standard_id, summary in kept.items():
        if one(db, standard_id).spec_summary != summary:
            raise RuntimeError(standard_id)
    db.commit()


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    check_lists()
    wb = load_workbook(EXCEL)
    detail, params, pending_sheet, third_sheet = wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"]
    if detail.cell(2818, 2).value != "NET-03689" or detail.cell(2819, 2).value:
        raise SystemExit("明细边界不对")
    if pending_sheet.max_row != 224 or third_sheet.max_row != 427 or wb["并入别名"].max_row != 37 or params.max_row != 7512:
        raise SystemExit("附表边界不对")
    existing = {detail.cell(row, 2).value for row in range(2, 2819)}
    pending_added = third_added = 0
    for offset, row in enumerate(ROWS):
        if row["standard_id"] in existing:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        excel_row = 2819 + offset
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
        if row["disposition"] == "三方":
            third_added += 1
            third_row = third_sheet.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], HW, row["model"], row["source_name"], row["url"], "低", row["basis"]], 1):
                _put(third_sheet, third_row, col, cell)
    if detail.cell(2818, 2).value != "NET-03689" or detail.cell(2819, 2).value != "NET-03691" or detail.cell(2868, 2).value != "NET-03983":
        raise SystemExit("追加不对")
    if pending_added != 1 or third_added != 2 or pending_sheet.max_row != 225 or third_sheet.max_row != 429 or wb["并入别名"].max_row != 37:
        raise SystemExit("附表被改")
    if params.max_row != 7561:
        raise SystemExit(params.max_row)
    detail.auto_filter.ref = "A1:P2868"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    pending_sheet.auto_filter.ref = f"A1:F{pending_sheet.max_row}"
    third_sheet.auto_filter.ref = f"A1:H{third_sheet.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 18，系列级参数 8，三方 2，仍未找到 21，待核 1，并入别名 0。交流和直流功耗对不上的没有写入。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 18, 8, 2, 21, 1, 0)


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
