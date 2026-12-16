"""补 NET-02991 到 NET-03058 里还没有规格页的 50 条。

跳过已有规格的 18 条。不改 NET-02991 之前的行，也不抄 S300/S500 那份彩页。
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
BATCH = "网络规格补采20261216-b47"
HW = "华为/HUAWEI"
S600 = "https://support.huawei.com/enterprise/en/doc/EDOC1000123871/"
NE = "https://support.huawei.com/enterprise/en/doc/EDOC1100264780"
ME = "https://support.huawei.com/enterprise/en/doc/EDOC1100546045/"
CHASSIS = ME + "bd2da5e2/chassis"
X16A = ME + "6cb8ba4c/me60-x16a"
BROCHURE = "6a92c0465c414c9eb8fa9131c40eb65d"
SKIPPED = {
    "NET-02992": 40521, "NET-02993": 40852, "NET-02995": 40414, "NET-02997": 40522,
    "NET-02998": 40851, "NET-02999": 40352, "NET-03000": 40683, "NET-03001": 40684,
    "NET-03002": 40415, "NET-03003": 40853, "NET-03004": 40905, "NET-03005": 40354,
    "NET-03006": 40854, "NET-03007": 40179, "NET-03008": 40783, "NET-03009": 40149,
    "NET-03010": 40152, "NET-03011": 40906,
}


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def exact(standard_id, model, url, summary, basis, fields, rack=None, rename=None):
    return {
        "standard_id": standard_id, "model": model, "disposition": "完全匹配", "url": url,
        "summary": summary, "basis": basis, "fields": fields, "rack": rack, "rename": rename,
        "confidence": "高", "source_kind": "官网", "source_name": "华为", "channel": "官网",
        "level": "A", "method": "官网文档/型号精确匹配", "note": "官网规格页点名该型号。",
    }


def series(standard_id, model, url, basis):
    summary = "系列页，各款口数不同，没有写入某一款的口数"
    return {
        "standard_id": standard_id, "model": model, "disposition": "系列级参数", "url": url,
        "summary": summary, "basis": basis, "fields": rows(("说明", "系列", summary)), "rack": None,
        "confidence": "高", "source_kind": "官网", "source_name": "华为", "channel": "官网",
        "level": "A", "method": "官网文档/系列页", "note": "系列页，没有挑其中一款的口数。",
    }


def miss(standard_id, model, url, basis):
    return {"standard_id": standard_id, "model": model, "disposition": "仍未找到", "url": url, "basis": basis, "fields": [], "rack": None}


def pending(standard_id, model, url, basis):
    return {"standard_id": standard_id, "model": model, "disposition": "待核", "url": url, "basis": basis, "fields": [], "rack": None}


def sw(slug, ports, power, memory=True):
    fields = [("接口", "端口", ports)]
    if memory:
        fields.append(("系统", "内存", "内存512MB"))
        fields.append(("存储", "闪存", "闪存512MB"))
    fields.append(("电源", "功耗", power))
    return fields


WRITTEN = [
    series("NET-02991", "S1700", "https://support.huawei.com/enterprise/zh/doc/EDOC1100387487",
           "已打开《S1700系列交换机 硬件描述（V600版本）》。这是系列页，各款口数不同，没有挑一款写入。"),
    series("NET-02996", "S2700", "https://support.huawei.com/enterprise/en/doc/EDOC1000027458/1cd22ac7/chassis-overview",
           "已打开《S2700 Series Switches Hardware Description》的机箱概述。系列含多个子系列，没有挑一款的口数。"),
    series("NET-03012", "S5700-Switch", "https://support.huawei.com/enterprise/en/doc/DOC1000013597/85db7b7d/chassis",
           "已打开《S5700 Series Switches Hardware Description》的机箱目录。下面是多个子系列，没有挑一款的口数。"),
    series("NET-03013", "S600-Switch", S600, "已打开《S600-E Series Switches Hardware Description》。各款口数不同，没有把 S628 或 S652 的口数写到系列名上。"),
    exact("NET-03014", "S628-E", S600 + "9ec2a68d/s628-e",
          "24个千兆电口和4个千兆光口；内存512MB，闪存512MB；最大功耗20.2瓦，典型16.1瓦",
          "小节标题是 S628-E。高度写的是43.6毫米，没有写成U。没有抄 S628-PWR-E，也没有抄 S628X-E。",
          sw("9ec2a68d", "24个千兆电口和4个千兆光口", "最大功耗20.2瓦，典型功耗16.1瓦")),
    exact("NET-03015", "S628-PWR-E", S600 + "ba87a160/s628-pwr-e",
          "24个支持PoE的千兆电口和4个千兆光口；内存512MB，闪存512MB；不提供PoE时最大40.4瓦，PoE满载446.7瓦",
          "小节标题是 S628-PWR-E。370瓦是PoE供电能力，不是整机最大功耗。没有抄 S628-E。",
          sw("ba87a160", "24个支持PoE的千兆电口和4个千兆光口", "不提供PoE时最大功耗40.4瓦，PoE满载446.7瓦，典型功耗26瓦")),
    exact("NET-03016", "S628X-E", S600 + "b83d2cbd/s628x-e",
          "24个千兆电口和4个万兆光口；内存512MB，闪存512MB；最大功耗29.5瓦，典型21.4瓦",
          "小节标题是 S628X-E。没有抄 S628-E 的千兆光口，也没有抄 S628X-PWR-E。",
          sw("b83d2cbd", "24个千兆电口和4个万兆光口", "最大功耗29.5瓦，典型功耗21.4瓦")),
    exact("NET-03017", "S628X-PWR-E", S600 + "e727bf18/s628x-pwr-e",
          "24个支持PoE的千兆电口和4个万兆光口；内存512MB，闪存512MB；不提供PoE时最大42.7瓦，PoE满载448.5瓦",
          "小节标题是 S628X-PWR-E。370瓦是PoE供电能力。没有抄 S628X-E，也没有抄 S628-PWR-E。",
          sw("e727bf18", "24个支持PoE的千兆电口和4个万兆光口", "不提供PoE时最大功耗42.7瓦，PoE满载448.5瓦，典型功耗29.5瓦")),
    exact("NET-03018", "S652-E", S600 + "e821be2/s652-e",
          "48个千兆电口和4个千兆光口；内存512MB，闪存512MB；最大功耗47.3瓦，典型29.9瓦",
          "小节标题是 S652-E。没有抄 S628-E，也没有抄 S652-PWR-E。",
          sw("e821be2", "48个千兆电口和4个千兆光口", "最大功耗47.3瓦，典型功耗29.9瓦")),
    exact("NET-03019", "S652-PWR-E", S600 + "1432f737/s652-pwr-e",
          "48个支持PoE的千兆电口和4个千兆光口；不提供PoE时最大61.7瓦，PoE满载461.8瓦",
          "小节标题是 S652-PWR-E。这一节的技术指标没有单独抄出内存行。370瓦是PoE供电能力。没有抄 S652-E。",
          [("接口", "端口", "48个支持PoE的千兆电口和4个千兆光口"),
           ("电源", "功耗", "不提供PoE时最大功耗61.7瓦，PoE满载461.8瓦，典型功耗42瓦")]),
    exact("NET-03020", "S652X-E", S600 + "65a010c9/s652x-e",
          "48个千兆电口和4个万兆光口；内存512MB，闪存512MB；最大功耗50.3瓦，典型31.6瓦",
          "小节标题是 S652X-E。没有抄 S652-E 的千兆光口，也没有抄 S652X-PWR-E。",
          sw("65a010c9", "48个千兆电口和4个万兆光口", "最大功耗50.3瓦，典型功耗31.6瓦")),
    exact("NET-03021", "S652X-PWR-E", S600 + "1286ce19/s652x-pwr-e",
          "48个支持PoE的千兆电口和4个万兆光口；内存512MB；不提供PoE时最大63.5瓦，PoE满载464.3瓦",
          "小节标题是 S652X-PWR-E。370瓦是PoE供电能力。没有抄 S652X-E，也没有抄 S652-PWR-E。",
          [("接口", "端口", "48个支持PoE的千兆电口和4个万兆光口"),
           ("系统", "内存", "内存512MB"),
           ("电源", "功耗", "不提供PoE时最大功耗63.5瓦，PoE满载464.3瓦，典型功耗42.2瓦")]),
    series("NET-03022", "S6700-Switch", "https://support.huawei.com/enterprise/en/doc/EDOC1000013621",
           "已打开《S6700 Series Switches Hardware Description》。这是系列页，各款口数不同，没有挑一款写入。"),
    exact("NET-03033", "ma5620", "https://support.huawei.com/enterprise/en/optical-access/smartax-ma5620-pid-1563473",
          "官网型号是 MA5620。盒式光接入，下行口数随配置，页面写的是最多8口、16口或24口",
          "支持页标题是 SmartAX MA5620。库内小写型号按官网改成 MA5620，原型号追加为别名。最多口数没有写成已配置口数。没有抄 MA5626。",
          rows(("结构", "形态", "盒式光接入"),
               ("接口", "端口", "下行口数随配置，页面写最多8口、16口或24口")),
          rename="MA5620"),
    exact("NET-03035", "ME60-X16A", X16A,
          "业务槽16个；机箱高度40U；典型功耗随板卡为7720瓦、9040瓦或12390瓦",
          "小节标题是 ME60-X16A。五个订货号的高度和业务槽数一致。端口取决于板卡，没有写固定口数，也没有把电源输出写成整机功耗。没有抄 ME60-X16 或 ME60-X8A。",
          rows(("结构", "槽位", "业务槽16个，另有主控槽和交换网板槽"),
               ("结构", "高度", "机箱高度40U"),
               ("电源", "功耗", "典型功耗随板卡为7720瓦、9040瓦或12390瓦")),
          rack=40.0),
    exact("NET-03041", "NE05E-S2", NE,
          "2个千兆或百兆光口、2个千兆或百兆电口、1个千兆或百兆Combo、6个百兆电口；典型功耗30.9瓦；机箱高度1U",
          "硬件指南小节标题是 NE05E-S2。三个订货号的端口描述、1U 和典型功耗30.9瓦一致。没有抄 NE05E-SR。",
          rows(("接口", "端口", "2个千兆或百兆光口、2个千兆或百兆电口、1个千兆或百兆Combo、6个百兆电口"),
               ("电源", "功耗", "典型功耗30.9瓦"),
               ("结构", "高度", "机箱高度1U")),
          rack=1.0),
    exact("NET-03053", "NE05E-SR", NE,
          "2个千兆或百兆Combo、2个千兆或百兆光口、2个千兆或百兆电口；内存2GB，闪存32MB；典型功耗12.8瓦；机箱高度1U",
          "硬件指南小节标题是 NE05E-SR，只有一个订货号。没有抄 NE05E-S2 的6个百兆电口。",
          rows(("接口", "端口", "2个千兆或百兆Combo、2个千兆或百兆光口、2个千兆或百兆电口"),
               ("系统", "内存", "内存2GB，四核800MHz"),
               ("存储", "闪存", "闪存32MB"),
               ("电源", "功耗", "典型功耗12.8瓦"),
               ("结构", "高度", "机箱高度1U")),
          rack=1.0),
    exact("NET-03055", "NE08E-S6E", NE,
          "业务槽6个；机箱高度2U；带主控保护时典型113瓦，不带时58瓦",
          "硬件指南小节标题是 NE08E-S6E。两个订货号都是机箱，端口取决于板卡，没有写固定口数。两份功耗都是113瓦和58瓦。没有抄 NE08E-S6 或 NE08E-S9。",
          rows(("结构", "槽位", "业务槽6个"),
               ("结构", "高度", "机箱高度2U"),
               ("电源", "功耗", "带主控保护时典型功耗113瓦，不带时58瓦")),
          rack=2.0),
]
UNWRITTEN = [
    miss("NET-02994", "S200-24T4S-QA2", "https://support.huawei.com/enterprise/zh/doc/EDOC1000063010/f227929a",
         "已打开 S200 一节，下面是 S200-8T4S、S200-8P4S、S200-24T4S、S200-24P4S、S200-48T4S，没有标题是 S200-24T4S-QA2 的硬件描述。没有抄 S200-24T4S，也没有按型号名猜口数。"),
    miss("NET-03023", "FutureMatrix 6865-48S8CQ-SI-B", "https://support.huawei.com/enterprise/zh/x/futurematrix-58-68-88-98-pid-252837189",
         "已打开 FutureMatrix 58、68、88、98 的产品文档页。列表里有 6865-48S8CQ-SI，没有标题是 FutureMatrix 6865-48S8CQ-SI-B 的硬件描述。没有按型号名猜口数。"),
    miss("NET-03024", "路由H6（1母3子套装）", "https://consumer.huawei.com/cn/support/routers-h6-buy-guide/",
         "已打开《全屋Wi-Fi购买指南》。它点到套装，但不是硬件规格表。没有因为官网标题少了括号就改名，也没有抄 Q6。"),
    miss("NET-03025", "路由H6（子路由Pro版）", "https://consumer.huawei.com/cn/support/routers-h6-buy-guide/",
         "已打开《全屋Wi-Fi购买指南》。它点到子路由Pro版，但不是该款的硬件规格表。没有抄母路由或标准版的口数，也没有抄 Q6。"),
    miss("NET-03026", "路由H6（子路由标准版）", "https://consumer.huawei.com/cn/support/routers-h6-buy-guide/",
         "已打开《全屋Wi-Fi购买指南》。它点到子路由标准版，但不是该款的硬件规格表。没有抄母路由或 Pro 版的口数，也没有抄 Q6。"),
    miss("NET-03027", "HG231f", "https://support.huawei.com/enterprisesearch/#/index?keyword=HG231f&lang=zh&searchType=searchAll",
         "按型号检索后，没有标题是 HG231f 的硬件描述。没有抄相邻 HG 型号。"),
    miss("NET-03028", "HG232f", "https://support.huawei.com/enterprisesearch/#/index?keyword=HG232f&lang=zh&searchType=searchAll",
         "按型号检索后，没有标题是 HG232f 的硬件描述。没有抄 HG231f。"),
    miss("NET-03029", "HG520s", "https://support.huawei.com/enterprisesearch/#/index?keyword=HG520s&lang=zh&searchType=searchAll",
         "按型号检索后，没有标题是 HG520s 的硬件描述。没有抄相邻 HG 型号。"),
    miss("NET-03030", "HG532d", "https://support.huawei.com/enterprisesearch/#/index?keyword=HG532d&lang=zh&searchType=searchAll",
         "按型号检索后，没有标题是 HG532d 的硬件描述。没有抄 HG532e。"),
    miss("NET-03031", "HG532e", "https://support.huawei.com/enterprisesearch/#/index?keyword=HG532e&lang=zh&searchType=searchAll",
         "按型号检索后，没有标题是 HG532e 的硬件描述。没有抄 HG532d。"),
    miss("NET-03032", "IA5000", "https://support.huawei.com/enterprisesearch/#/index?keyword=IA5000&lang=en&searchType=searchAll",
         "按型号检索后，没有标题是 IA5000 的硬件描述。"),
    miss("NET-03034", "ME60-X16", CHASSIS, "已打开机箱目录，下面是 ME60-X8A 和 ME60-X16A，没有标题是 ME60-X16 的硬件描述。没有抄 ME60-X16A。"),
    miss("NET-03036", "ME60-X3", CHASSIS, "已打开机箱目录，没有标题是 ME60-X3 的硬件描述。没有按型号名猜槽位数。"),
    miss("NET-03037", "ME60-X8", CHASSIS, "已打开机箱目录，没有标题是 ME60-X8 的硬件描述。没有抄 ME60-X8A。"),
    miss("NET-03038", "ME60-X8A", CHASSIS, "已打开机箱目录，列表里有 ME60-X8A，打开到的高度表是 ME60-X16A 那一节。没有把 40U 或业务槽16个抄过来，也没有按型号名猜高度。"),
    miss("NET-03039", "ME60-X8A+Dr.COM", CHASSIS, "已打开的机箱目录和 ME60-X16A 硬件描述都没有同时点名 Dr.COM。没有抄 ME60-X8A。"),
    miss("NET-03040", "MT660a", "https://support.huawei.com/enterprisesearch/#/index?keyword=MT660a&lang=en&searchType=searchAll",
         "按型号检索后，没有标题是 MT660a 的硬件描述。"),
    miss("NET-03042", "NE05E-SE", NE, "已打开《NE05E, NE08E Hardware Guide》，机箱章只有 NE05E-S2、NE05E-SQ、NE05E-SR、NE08E-S6E、NE08E-S9，没有标题是 NE05E-SE 的那一节。"),
    miss("NET-03043", "NE05E-SF", NE, "已打开同一份硬件指南，没有标题是 NE05E-SF 的那一节。没有抄 NE05E-SE。"),
    miss("NET-03044", "NE05E-SG", NE, "已打开同一份硬件指南，没有标题是 NE05E-SG 的那一节。"),
    miss("NET-03045", "NE05E-SH", NE, "已打开同一份硬件指南，没有标题是 NE05E-SH 的那一节。停产公告不是硬件描述。"),
    miss("NET-03046", "NE05E-SI", NE, "已打开同一份硬件指南，没有标题是 NE05E-SI 的那一节。停产公告不是硬件描述。"),
    miss("NET-03047", "NE05E-SJ", NE, "已打开同一份硬件指南，没有标题是 NE05E-SJ 的那一节。停产公告不是硬件描述。"),
    miss("NET-03048", "NE05E-SK", NE, "已打开同一份硬件指南，没有标题是 NE05E-SK 的那一节。停产公告不是硬件描述。"),
    miss("NET-03049", "NE05E-SL", NE, "已打开同一份硬件指南，没有标题是 NE05E-SL 的那一节。"),
    miss("NET-03050", "NE05E-SM", NE, "已打开同一份硬件指南，没有标题是 NE05E-SM 的那一节。"),
    miss("NET-03051", "NE05E-SN", NE, "已打开同一份硬件指南，没有标题是 NE05E-SN 的那一节。"),
    pending("NET-03052", "NE05E-SQ", NE, "同一节四个订货号的端口描述一致，典型功耗分别是82.8瓦和85.6瓦，对不上，整行待核，不写库。"),
    miss("NET-03054", "NE08E-S6", NE, "已打开同一份硬件指南，机箱章有 NE08E-S6E，没有标题是 NE08E-S6 的那一节。没有抄 NE08E-S6E 的槽位。"),
    pending("NET-03056", "NE08E-S9", NE, "同一节直流订货号典型功耗182瓦，交流订货号254瓦，对不上，整行待核，不写库。端口取决于板卡，没有写固定口数。"),
    miss("NET-03057", "NE16EX-6", "https://support.huawei.com/enterprise/zh/routers/netengine16ex-pid-19973774",
         "已打开 NetEngine16EX 的产品文档页，列出的是补丁说明和安装指南，没有标题是 NE16EX-6 的硬件描述。没有按型号名猜槽位数，也没有抄 NE16EX-8。"),
    miss("NET-03058", "NE16EX-8", "https://support.huawei.com/enterprise/zh/routers/netengine16ex-pid-19973774",
         "已打开 NetEngine16EX 的产品文档页，没有标题是 NE16EX-8 的硬件描述。没有按型号名猜槽位数，也没有抄 NE16EX-6。"),
]
TARGETS = WRITTEN + UNWRITTEN


def blob(row: dict) -> str:
    return (row.get("summary") or "") + "".join(value for _, _, value in row["fields"])


def check_lists() -> None:
    ids = [row["standard_id"] for row in TARGETS]
    if len(ids) != 50 or len(ids) != len(set(ids)):
        raise RuntimeError("ids")
    expected = {f"NET-{number:05d}" for number in range(2991, 3059)} - set(SKIPPED)
    if set(ids) != expected:
        raise RuntimeError(set(ids) ^ expected)
    if set(ids) & set(SKIPPED):
        raise RuntimeError("skipped")
    text = "\n".join(blob(row) + (row.get("basis") or "") + (row.get("url") or "") for row in TARGETS)
    if BROCHURE in text or "S200-24T4S的口" in text:
        raise RuntimeError("brochure")
    by = {row["standard_id"]: blob(row) for row in TARGETS}
    if "24个千兆电口和4个千兆光口" not in by["NET-03014"] or "20.2瓦" not in by["NET-03014"] or "PoE" in by["NET-03014"] or "万兆" in by["NET-03014"]:
        raise RuntimeError("S628-E")
    if "支持PoE的千兆电口和4个千兆光口" not in by["NET-03015"] or "40.4瓦" not in by["NET-03015"] or "446.7瓦" not in by["NET-03015"] or "370瓦" in by["NET-03015"]:
        raise RuntimeError("S628-PWR-E")
    if "4个万兆光口" not in by["NET-03016"] or "29.5瓦" not in by["NET-03016"] or "千兆光口" in by["NET-03016"]:
        raise RuntimeError("S628X-E")
    if "48个千兆电口和4个千兆光口" not in by["NET-03018"] or "24个千兆" in by["NET-03018"] or "万兆" in by["NET-03018"]:
        raise RuntimeError("S652-E")
    if "内存512MB" in by["NET-03019"]:
        raise RuntimeError("S652-PWR-E")
    if "48个千兆电口和4个万兆光口" not in by["NET-03020"] or "千兆光口" in by["NET-03020"]:
        raise RuntimeError("S652X-E")
    if "业务槽16个" not in by["NET-03035"] or "40U" not in by["NET-03035"] or "业务槽6个" in by["NET-03035"]:
        raise RuntimeError("X16A")
    if "6个百兆电口" not in by["NET-03041"] or "30.9瓦" not in by["NET-03041"] or "12.8瓦" in by["NET-03041"]:
        raise RuntimeError("S2")
    if "12.8瓦" not in by["NET-03053"] or "内存2GB" not in by["NET-03053"] or "6个百兆电口" in by["NET-03053"]:
        raise RuntimeError("SR")
    if "业务槽6个" not in by["NET-03055"] or "2U" not in by["NET-03055"] or "40U" in by["NET-03055"] or "182瓦" in by["NET-03055"]:
        raise RuntimeError("S6E")
    if "MA5626" in by["NET-03033"] or "最多8口、16口或24口" not in by["NET-03033"]:
        raise RuntimeError("MA5620")
    for row in TARGETS:
        if row["disposition"] == "系列级参数" and ("千兆" in blob(row) or "万兆" in blob(row)):
            raise RuntimeError(row["standard_id"])
        if row.get("downlink") or row.get("uplink"):
            raise RuntimeError("ports")
    counts = {}
    for row in TARGETS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"完全匹配": 13, "系列级参数": 5, "仍未找到": 30, "待核": 2}:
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
        kept[skipped] = (device.spec_product_id, device.alias, device.template_id, device.original_price, device.model, device.rack_units)
    neighbor = one(db, "NET-02990")
    neighbor_snap = (neighbor.spec_product_id, neighbor.model, neighbor.original_price, neighbor.template_id)
    dump_database()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        model_name = row.get("rename") or device.model
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=device.manufacturer, series=device.series, model=model_name,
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
        if row.get("rename"):
            device.alias = row["model"] if not device.alias else f"{device.alias};{row['model']}"
            device.model = row["rename"]
        if row["rack"] is not None:
            device.rack_units = row["rack"]
    db.flush()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        template_id, original_price, old_rack, alias = prices[row["standard_id"]]
        if device.template_id != template_id or device.original_price != original_price:
            raise RuntimeError(row["standard_id"])
        if device.downlink_ports or device.uplink_ports or device.switching_cap_gbps:
            raise RuntimeError(row["standard_id"])
        if row["rack"] is None and float(device.rack_units or 0) != float(old_rack or 0):
            raise RuntimeError(row["standard_id"])
        if row["rack"] is not None and float(device.rack_units or 0) != float(row["rack"]):
            raise RuntimeError(row["standard_id"])
        if row.get("rename"):
            if device.model != row["rename"] or device.alias != row["model"]:
                raise RuntimeError(row["standard_id"])
        elif device.alias != alias or device.model != row["model"]:
            raise RuntimeError(row["standard_id"])
    for skipped, snap in kept.items():
        device = one(db, skipped)
        if (device.spec_product_id, device.alias, device.template_id, device.original_price, device.model, device.rack_units) != snap:
            raise RuntimeError(skipped)
    if (one(db, "NET-02990").spec_product_id, one(db, "NET-02990").model, one(db, "NET-02990").original_price, one(db, "NET-02990").template_id) != neighbor_snap:
        raise RuntimeError("neighbor")
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, third, pending = wb["明细"], wb["参数明细"], wb["三方来源"], wb["待核"]
    if detail.max_row != 2368 or detail.cell(2368, 2).value != "NET-02990" or detail.cell(2319, 2).value != "NET-02938":
        raise SystemExit(f"明细边界不对 {detail.max_row} {detail.cell(detail.max_row, 2).value}")
    if third.max_row != 389 or pending.max_row != 192 or wb["并入别名"].max_row != 31:
        raise SystemExit("附表边界不对")
    existing = {detail.cell(row, 2).value for row in range(2, detail.max_row + 1)}
    pending_added = 0
    for row in sorted(TARGETS, key=lambda item: int(item["standard_id"].split("-")[1])):
        if row["standard_id"] in existing:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        excel_row = detail.max_row + 1
        shown = row.get("rename") or row["model"]
        values = [
            "网络", row["standard_id"], HW, shown, row["disposition"], row["model"], "",
            row.get("url"), None, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
            row.get("confidence"), row.get("source_kind"), row.get("source_name"),
            None if written else row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, excel_row, col, value)
        if written:
            for section, name, value in row["fields"]:
                excel_row = params.max_row + 1
                for col, cell in enumerate(["网络", row["standard_id"], HW, shown, row["disposition"], section, name, value], 1):
                    _put(params, excel_row, col, cell)
        if row["disposition"] == "待核":
            pending_added += 1
            excel_row = pending.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], HW, row["model"], row["url"], row["basis"]], 1):
                _put(pending, excel_row, col, cell)
    if detail.max_row != 2418 or detail.cell(2368, 2).value != "NET-02990" or detail.cell(2369, 2).value != "NET-02991" or detail.cell(2418, 2).value != "NET-03058":
        raise SystemExit(f"追加不对 {detail.max_row} {detail.cell(detail.max_row, 2).value}")
    if pending_added != 2 or pending.max_row != 194 or third.max_row != 389 or wb["并入别名"].max_row != 31:
        raise SystemExit("附表追加不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    pending.auto_filter.ref = f"A1:F{pending.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-02991 至 NET-03058 跳过已有规格的 18 条后这 50 条：完全匹配 13，系列级参数 5，三方 0，仍未找到 30，待核 2，并入别名 0。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 13, 5, 0, 30, 2, 0)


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
