"""追加这 50 条。已写入的规格、空号和待核行不改。"""
from __future__ import annotations

import os
import subprocess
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
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
BATCH = "网络规格补采20261217-b92"
START = 4469
RUIJIE = "锐捷/RuiJie"
FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 46991))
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
    "NET-06281", "NET-06286",
)
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"
BOOK = (
    "https://image.ruijie.com.cn/Upload/Article/dafaf217-c9d7-47bd-8bbb-abb48f85b7a0/"
    "RAL-0040%20%E9%94%90%E6%8D%B7%E4%BA%A7%E5%93%81%E5%B8%B8%E8%A7%81%E9%97%AE%E9%A2%98%E4%B8%80%E6%9C%AC%E9%80%9A"
    "%EF%BC%88V5.1%EF%BC%89/RAL-0040%20%E9%94%90%E6%8D%B7%E4%BA%A7%E5%93%81%E5%B8%B8%E8%A7%81%E9%97%AE%E9%A2%98"
    "%E4%B8%80%E6%9C%AC%E9%80%9A%EF%BC%88V5.1%EF%BC%89/cpmv.31c5/1/0/2/"
)
P_S2000 = BOOK + "S2000.html"
P_S2300 = BOOK + "S2300.html"
P_S2600 = BOOK + "S2600.html"
P_GS = BOOK + "S2600G-S.html"
P_S1920 = "https://www.ruijie.com.cn/cp/jh-yqw-jrjh/s19208t2gt2s/"
P_EOM_I = "https://www.ruijie.com.cn/fw/xw/84177/"
P_EOM_P = "https://www.ruijie.com.cn/fw/xw/61633/"


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def exact(standard_id, model, url, summary, basis, fields):
    return {
        "standard_id": standard_id, "model": model, "brand": RUIJIE, "disposition": "完全匹配",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": None,
        "level": "A", "channel": "官网", "method": "官网文档/型号精确匹配",
        "note": "只抄这一款自己的那一列。", "confidence": "高",
        "source_kind": "官网", "source_name": "锐捷", "site": "锐捷",
    }


def miss(standard_id, model, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": RUIJIE, "disposition": "仍未找到",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def review(standard_id, model, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": RUIJIE, "disposition": "待核",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def gone(standard_id, model, basis):
    return miss(standard_id, model, zol(model), basis)


def ports(text):
    return [("接口", "端口", text)]


def port_power(port, power):
    return [("接口", "端口", port), ("电源", "设备功耗", power)]


def port_poe(port, poe):
    return [("接口", "端口", port), ("电源", "PoE功率", poe)]


ROWS = [
    gone("NET-06307", "RG-S1826R", "没有标题正好是 RG-S1826R 的端口列。没有抄 RG-S1826T，也没有从26猜口数。" + MISS),
    gone("NET-06309", "RG-S1848", "没有标题正好是 RG-S1848 的端口列。没有抄 RG-S1850T 或 RG-S1850G，也没有从48猜口数。" + MISS),
    gone("NET-06311", "RG-S1850T", "没有标题正好是 RG-S1850T 的端口列。T没有去掉，没有抄 RG-S1848 或 RG-S1850G。" + MISS),
    gone("NET-06313", "RG-S1908+", "没有标题正好是 RG-S1908+ 的端口列。加号没有去掉，没有抄 RG-S1908S，也没有从8猜口数。" + MISS),
    gone("NET-06314", "RG-S1908S", "没有标题正好是 RG-S1908S 的端口列。S没有去掉，没有抄 RG-S1908+，也没有从8猜口数。" + MISS),
    gone("NET-06315", "RG-S1916+", "没有标题正好是 RG-S1916+ 的端口列。加号没有去掉，没有抄 S1816+，也没有从16猜口数。" + MISS),
    miss("NET-06316", "RG-S1920", P_S1920,
         "产品页没有单独的 RG-S1920 列。各款口数不一样，没有写成系列口数，所以没有写系列级参数。没有从1920猜口数。" + MISS),
    review("NET-06317", "RG-S1920-16T2GT2SFP", P_S1920,
           "产品页把 RG-S1920-16T2GT2SFP 和另外几款叠在右边同一个标题格里。交换容量右边一格是64Gbps，盖住这一整组，不能确定只属于这一款。整条待核，没有留下这一款旁边写的口数和功耗。没有从16猜口数，也没有抄左边那一组。"),
    review("NET-06318", "RG-S1920-18GT2SFP", P_S1920,
           "产品页把 RG-S1920-18GT2SFP 和另外几款叠在左边同一个标题格里。交换容量左边一格是192Gbps，盖住这一整组，不能确定只属于这一款。整条待核，没有留下这一款旁边写的口数和功耗。没有从18猜口数。"),
    miss("NET-06319", "RG-S1920-24GT-4SFP2GT", P_S1920,
         "产品页写的是 RG-S1920-24GT4SFP/2GT，连字符和斜杠对不上 RG-S1920-24GT-4SFP2GT。没有抄那一格的口数，也没有从24猜口数。" + MISS),
    miss("NET-06320", "RG-S1920-24GT-4SFP2GT-P", P_S1920,
         "产品页写的是 RG-S1920-24GT4SFP/2GT-P，不是 RG-S1920-24GT-4SFP2GT-P。P没有去掉，没有抄那一格的口数和PoE。" + MISS),
    miss("NET-06321", "RG-S192024T4SFP2GT", P_S1920,
         "产品页写的是带连字符的 RG-S1920-24T4SFP/2GT，不是没有连字符的 RG-S192024T4SFP2GT。没有并进去，也没有抄口数。" + MISS),
    miss("NET-06322", "RG-S192024T4SFP2GTP", P_S1920,
         "产品页写的是带连字符的 RG-S1920-24T4SFP/2GT-P，不是没有连字符的 RG-S192024T4SFP2GTP。P没有去掉，没有抄口数。" + MISS),
    review("NET-06323", "RG-S1920-8GT2SFP", P_S1920,
           "产品页把 RG-S1920-8GT2SFP 和另外几款叠在左边同一个标题格里。交换容量左边一格是192Gbps，盖住这一整组，不能确定只属于这一款。整条待核，没有留下这一款旁边写的口数和功耗。没有从8猜口数，P没有从型号里去掉。"),
    review("NET-06324", "RG-S1920-8GT2SFP-P", P_S1920,
           "产品页把 RG-S1920-8GT2SFP-P 和另外几款叠在左边同一个标题格里。交换容量和功耗都写在这一整组里，PoE瓦数和设备功耗叠在同一句。整条待核，没有留下口数、功耗或PoE。P没有去掉，没有从8猜口数。"),
    miss("NET-06325", "RG-S1920-8T2GT2SFP", P_S1920,
         "产品页写的是 RG-S1920-8T2GT/2SFP，中间有斜杠，不是 RG-S1920-8T2GT2SFP。没有抄那一格的口数，也没有从8猜口数。" + MISS),
    miss("NET-06326", "RG-S1920-8T2GT2SFP-P", P_S1920,
         "产品页写的是 RG-S1920-8T2GT/2SFP-P，不是 RG-S1920-8T2GT2SFP-P。P没有去掉，没有抄口数和PoE。" + MISS),
    gone("NET-06327", "RG-S1924GT", "没有标题正好是 RG-S1924GT 的端口列。没有抄 RG-S1926GS、RG-S1926S 或 RG-S1926S+，也没有从24猜口数。" + MISS),
    gone("NET-06328", "RG-S1926GS", "没有标题正好是 RG-S1926GS 的端口列。GS没有去掉，没有抄 RG-S1926S，也没有从26猜口数。" + MISS),
    gone("NET-06329", "RG-S1926S", "没有标题正好是 RG-S1926S 的端口列。S没有去掉，没有抄 RG-S1926S+ 或 RG-S1926GS。" + MISS),
    gone("NET-06330", "RG-S1926S+", "没有标题正好是 RG-S1926S+ 的端口列。加号没有去掉，没有抄 RG-S1926S，也没有从26猜口数。" + MISS),
    exact("NET-06331", "RG-S2026F", P_S2000,
          "24个10/100M电口；设备功耗25W",
          "锐捷常见问题一本通规格表列标题是 RG-S2026F。固定端口这一格同时盖住 RG-S2026G 和 RG-S2026F，写的是同一句24端口10/100M自适应端口。功耗这一行单独是25W。扩展槽是模块口，没有写成固定口。RG-S2052G 的千兆电口和复用SFP没有抄过来。F没有去掉。440×240×44毫米没有写成1U。页面写10/100，没有加成10/100/1000。输入电压没有当成整机功耗。机架高度仍空。",
          port_power("24个10/100M电口", "25W")),
    exact("NET-06332", "RG-S2026G", P_S2000,
          "24个10/100M电口；设备功耗30W",
          "锐捷常见问题一本通规格表列标题是 RG-S2026G。固定端口这一格同时盖住 RG-S2026G 和 RG-S2026F，写的是同一句24端口10/100M自适应端口。功耗这一行单独是30W。扩展槽是模块口，没有写成固定口。没有抄 RG-S2052G 的千兆电口，也没有抄 RG-S2026F 的25W。G没有去掉。44毫米没有写成1U。机架高度仍空。",
          port_power("24个10/100M电口", "30W")),
    exact("NET-06333", "RG-S2052G", P_S2000,
          "48个10/100M电口，2个10/100/1000M电口，2个复用SFP千兆光口；设备功耗47W",
          "锐捷常见问题一本通规格表列标题是 RG-S2052G。固定端口是48端口10/100M自适应端口，2个10/100/1000M电口和2个复用的SFP千兆光纤接口。复用没有另算成固定口。功耗这一行是47W。扩展槽没有写成固定口。没有抄给 RG-S2026G 或 RG-S2026F。440×260×44毫米没有写成1U。48个电口保持10/100，没有加成10/100/1000。机架高度仍空。",
          port_power("48个10/100M电口，2个10/100/1000M电口，2个复用SFP千兆光口", "47W")),
    miss("NET-06334", "RG-S2126", P_EOM_I,
         "停售公告这一行写的是 S2126，没有 RG- 前缀，描述只有二层百兆接入交换机，没有口数。替代型号 RG-S2628G-I 的口数没有抄过来。没有从26猜口数。" + MISS),
    gone("NET-06335", "RG-S2126S", "没有标题正好是 RG-S2126S 的端口列。S没有去掉，没有抄 RG-S2126，也没有从26猜口数。" + MISS),
    gone("NET-06336", "RG-S2312G-P", "没有标题正好是 RG-S2312G-P 的端口列。P没有去掉，没有抄 RG-S2328G，也没有从12猜口数。" + MISS),
    gone("NET-06337", "RG-S2320G-P", "没有标题正好是 RG-S2320G-P 的端口列。P没有去掉，没有并进没有连字符的 RG2320GP，也没有从20猜口数。" + MISS),
    exact("NET-06338", "RG-S2328G", P_S2300,
          "24个10/100M电口，2个10/100/1000M电口，2个千兆SFP光口复用",
          "锐捷常见问题一本通订货行标题是 RG-S2328G。这一行是24口10/100M，2个10/100/1000M端口和2个千兆SFP光口复用。规格表列标题写成 RG-2328G，口数和这一行一致。扩展槽没有写成固定口。复用没有另算成固定口。没有抄 RG-S2352G，也没有抄没有连字符的 RG2328G。页面没有写功耗。440×260×44毫米没有写成1U。机架高度仍空。",
          ports("24个10/100M电口，2个10/100/1000M电口，2个千兆SFP光口复用")),
    exact("NET-06339", "RG-S2352G", P_S2300,
          "48个10/100M电口，2个10/100/1000M电口，2个千兆SFP光口复用",
          "锐捷常见问题一本通订货行标题是 RG-S2352G。这一行是48口10/100M，2个10/100/1000M端口和2个千兆SFP光口复用。规格表列标题写成 RG-2352G，口数和这一行一致。扩展槽没有写成固定口。没有抄 RG-S2328G，也没有抄没有连字符的 RG2352G。页面没有写功耗，也没有写U。机架高度仍空。",
          ports("48个10/100M电口，2个10/100/1000M电口，2个千兆SFP光口复用")),
    gone("NET-06340", "RG2320GP", "没有标题正好是 RG2320GP 的端口列。没有 RG- 前缀，没有连字符，没有并进 RG-S2320G-P。P没有去掉，也没有从20猜口数。" + MISS),
    miss("NET-06341", "RG2328G", P_S2300,
         "打开的手册订货行是 RG-S2328G，规格表列标题是 RG-2328G，都不是没有连字符的 RG2328G。没有并进去，也没有抄那一行的口数。" + MISS),
    miss("NET-06342", "RG2352G", P_S2300,
         "打开的手册订货行是 RG-S2352G，规格表列标题是 RG-2352G，都不是没有连字符的 RG2352G。没有并进去，也没有抄那一行的口数。" + MISS),
    gone("NET-06343", "RG-S2600G-I", "没有标题正好是 RG-S2600G-I 的端口列。I没有去掉，没有抄 RG-S2628G 或 RG-S2652G，也没有从2600猜口数。" + MISS),
    review("NET-06344", "RG-S2628G", P_S2600,
           "规格表列标题是 RG-S2628G 和 RG-S2652G。固定端口写在同一格，是24/48口10/100M，不能确定这一款是24还是48。功耗虽然分成30W和40W，整条待核，没有只留下功耗。没有从28猜口数，也没有抄 RG-S2628G-I、RG-S2628GE 或 RG-S2628GS。"),
    miss("NET-06345", "RG-S2628GE", P_EOM_P,
         "停售公告这一行的型号是 RG-S2628G-E，中间有连字符，不是 RG-S2628GE。没有抄那一行的口数，E没有去掉，也没有并进去。" + MISS),
    exact("NET-06346", "RG-S2628G-I", P_EOM_I,
          "24个10/100M电口，2个10/100/1000M电口，2个千兆SFP光口（非复用）",
          "停售公告替代产品这一行的型号是 RG-S2628G-I。描述是24口10/100M自适应电口，2个10/100/1000M自适应电口，2个千兆SFP光口（非复用）。同一页多次出现，口数相同。没有抄给 RG-S2628G、RG-S2628GE 或 RG-S2126。I没有去掉。页面没有写功耗，也没有写U。机架高度仍空。",
          ports("24个10/100M电口，2个10/100/1000M电口，2个千兆SFP光口（非复用）")),
    exact("NET-06347", "RG-S2628G-P", P_EOM_P,
          "24个10/100M电口，2个SFP/GT光电复用口；PoE功率370W",
          "停售公告这一行的型号是 RG-S2628G-P。24口10/100M自适应电口，2个SFP/GT光电复用口。扩展槽没有写成固定口。复用没有另算成固定口。机内电源支持最大PoE功率370W，这一栏是PoE功率，没有写成设备功耗。15.4W是802.3af单口供电，没有当成整机功耗。没有抄 RG-S2628G-E，也没有并进 RG-S2628GE。P没有去掉。页面没有写U。机架高度仍空。",
          port_poe("24个10/100M电口，2个SFP/GT光电复用口", "370W")),
    miss("NET-06348", "RG-S2628GS", P_GS,
         "打开的手册列标题是 RG-S2628G-S，不是 RG-S2628GS。库里的32G、14M对不上这一页，没有写入，也没有抄给旁边的型号。没有从28猜口数。" + MISS),
    review("NET-06349", "RG-S2652G", P_S2600,
           "规格表列标题是 RG-S2628G 和 RG-S2652G。固定端口写在同一格，是24/48口10/100M，不能确定这一款是48还是24。功耗虽然分成30W和40W，整条待核，没有只留下40W。没有从52猜口数，也没有抄 RG-S2652G-I、RG-S2652GE 或 RG-S2652GS。"),
    miss("NET-06350", "RG-S2652GE", P_EOM_P,
         "停售公告这一行的型号是 RG-S2652G-E，中间有连字符，不是 RG-S2652GE。没有抄那一行的口数，E没有去掉，也没有并进去。" + MISS),
    exact("NET-06351", "RG-S2652G-I", P_EOM_I,
          "48个10/100M电口，2个10/100/1000M电口，2个千兆SFP光口（非复用）",
          "停售公告替代产品这一行的型号是 RG-S2652G-I。描述是48口10/100M自适应电口，2个10/100/1000M自适应电口，2个千兆SFP光口（非复用）。同一页多次出现，口数相同。没有抄给 RG-S2652G、RG-S2652GE 或 RG-S2628G-I。I没有去掉。页面没有写功耗，也没有写U。机架高度仍空。",
          ports("48个10/100M电口，2个10/100/1000M电口，2个千兆SFP光口（非复用）")),
    miss("NET-06352", "RG-S2652GS", P_GS,
         "打开的手册列标题是 RG-S2652G-S，不是 RG-S2652GS。库里的32G、17.6M对不上这一页，没有写入，也没有抄给旁边的型号。没有从52猜口数。" + MISS),
    gone("NET-06353", "RG-S2724G", "没有标题正好是 RG-S2724G 的端口列。没有抄 RG-S2628G 或 RG-S2652G，也没有从24猜口数。" + MISS),
    gone("NET-06354", "S2800", "没有标题正好是 S2800 的端口列。没有 RG- 前缀，没有并进带 RG- 的型号，也没有从2800猜口数。" + MISS),
    gone("NET-06355", "RG-S2910", "没有标题正好是 RG-S2910 的端口列。没有抄带后缀的 RG-S2910-24GT4XS 这一类，也没有抄336Gbps、598Gbps、672Gbps、368Gbps、432Gbps。" + MISS),
    gone("NET-06364", "RG-S291024GT4XSPSE", "没有标题正好是 RG-S291024GT4XSPSE 的端口列。没有连字符，没有并进 RG-S2910-24GT4XS-P 或 RG-S2910-24GT4XS-E，也没有抄那些容量。" + MISS),
    gone("NET-06370", "RG-S2910C24GT2XSPE", "没有标题正好是 RG-S2910C24GT2XSPE 的端口列。没有连字符，没有并进 RG-S2910C-24GT2XS-HP-E，也没有抄那一款的容量。" + MISS),
    gone("NET-06372", "RG-S2924G", "没有标题正好是 RG-S2924G 的端口列。没有抄 RG-S2924GT，也没有抄 RG-S2924GT/8SFP-XS-P。G没有去掉。" + MISS),
    gone("NET-06373", "RG-S2924GT", "没有标题正好是 RG-S2924GT 的端口列。GT没有去掉，没有抄 RG-S2924G，也没有抄 RG-S2924GT/8SFP-XS-P。" + MISS),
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
    if len(ROWS) != 50 or len(seen) != len(set(seen)):
        raise RuntimeError(len(ROWS))
    if counts != {"完全匹配": 8, "仍未找到": 36, "待核": 6}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 12:
        raise RuntimeError(sum(len(row["fields"]) for row in ROWS))
    if any(count >= 30 for count in urls.values()):
        raise RuntimeError(max(urls.values()))
    written = {row["standard_id"] for row in ROWS if row["fields"]}
    if written != {
        "NET-06331", "NET-06332", "NET-06333", "NET-06338", "NET-06339",
        "NET-06346", "NET-06347", "NET-06351",
    }:
        raise RuntimeError(written)
    if any(row["fields"] for row in ROWS if row["standard_id"] in {"NET-06348", "NET-06352"}):
        raise RuntimeError("fragment")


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


def apply(db: Session) -> None:
    check_lists()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46990:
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
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived or item.rack_units is not None:
            raise RuntimeError(row["standard_id"])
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
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"], pdf_filename=None,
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
        item.evidence_file = None
        item.spec_summary = row["summary"]
        item.switching_cap_gbps = None
        item.downlink_ports = None
        item.uplink_ports = None
    db.flush()
    written = {row["standard_id"] for row in ROWS if row["fields"]}
    if len(new_ids) != 8 or new_ids[0] <= 46990 or new_ids != list(range(new_ids[0], new_ids[0] + 8)):
        raise RuntimeError(new_ids)
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9]:
            raise RuntimeError(row["standard_id"])
        if item.rack_units != old[10] or item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if not item.spec_product_id or item.spec_product_id <= 46990:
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
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    db.commit()
    print("specs", new_ids[0], new_ids[-1])


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    check_lists()
    wb = load_workbook(EXCEL)
    detail, params, pending, third_sheet, alias = wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"], wb["并入别名"]
    held_rows = {
        3075: "NET-04268", 4081: "NET-05734", 4169: "NET-05824", 4183: "NET-05859",
        4249: "NET-05958", 4254: "NET-05974", 4280: "NET-06002", 4334: "NET-06061",
        4359: "NET-06097", 4361: "NET-06100", 4362: "NET-06101", 4380: "NET-06148",
        4381: "NET-06149", 4410: "NET-06230", 4411: "NET-06231", 4423: "NET-06251",
        4427: "NET-06255", 4443: "NET-06274", 4446: "NET-06278", 4447: "NET-06279",
        4448: "NET-06280", 4449: "NET-06281", 4452: "NET-06286",
    }
    for row_index, standard_id in held_rows.items():
        if detail.cell(row_index, 2).value != standard_id or detail.cell(row_index, 5).value != "待核":
            raise SystemExit(standard_id)
    if detail.cell(4428, 2).value != "NET-06256" or detail.cell(4428, 5).value != "完全匹配" or detail.cell(4428, 10).value != 2:
        raise SystemExit("06256")
    if detail.cell(4441, 2).value != "NET-06271" or detail.cell(4441, 5).value != "完全匹配" or detail.cell(4441, 10).value != 3:
        raise SystemExit("06271")
    if detail.cell(4468, 2).value != "NET-06306" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if pending.cell(269, 2).value != "NET-06286" or pending.max_row != 269 or third_sheet.max_row != 561 or alias.max_row != 40 or params.max_row != 8548:
        raise SystemExit(f"附表边界不对 {pending.max_row} {third_sheet.max_row} {alias.max_row} {params.max_row}")
    if params.cell(8548, 2).value != "NET-06271":
        raise SystemExit("params tail")
    held_values = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in held_rows}
    kept = {
        4428: [detail.cell(4428, col).value for col in range(1, 17)],
        4441: [detail.cell(4441, col).value for col in range(1, 17)],
    }
    existing = {detail.cell(row, 2).value for row in range(2, START)}
    for offset, row in enumerate(ROWS):
        if row["standard_id"] in existing:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        values = [
            "网络", row["standard_id"], row["brand"], row["model"], row["disposition"], row["model"], None,
            row["url"], None, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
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
        if row["disposition"] == "待核":
            pending_row = pending.max_row + 1
            for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending, pending_row, col, value)
    for row_index, old in held_values.items():
        if [detail.cell(row_index, col).value for col in range(1, 17)] != old:
            raise SystemExit(f"待核行被改 {row_index}")
    for row_index, old in kept.items():
        if [detail.cell(row_index, col).value for col in range(1, 17)] != old:
            raise SystemExit(f"已写入行被改 {row_index}")
    if detail.cell(4468, 2).value != "NET-06306" or detail.cell(START, 2).value != "NET-06307" or detail.cell(4518, 2).value != "NET-06373" or detail.cell(4519, 2).value:
        raise SystemExit("追加不对")
    if pending.max_row != 275 or pending.cell(269, 2).value != "NET-06286" or pending.cell(270, 2).value != "NET-06317" or pending.cell(275, 2).value != "NET-06349":
        raise SystemExit(f"pending {pending.max_row} {pending.cell(pending.max_row, 2).value}")
    if params.max_row != 8560 or params.cell(8548, 2).value != "NET-06271" or params.cell(8549, 2).value != "NET-06331" or params.cell(8560, 2).value != "NET-06351":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 561 or alias.max_row != 40:
        raise SystemExit("third alias")
    detail.auto_filter.ref = "A1:P4518"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    pending.auto_filter.ref = f"A1:F{pending.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 8，系列级参数 0，三方 0，仍未找到 36，待核 6，并入别名 0。口数只抄列标题或订货行正好是这一款的那一列。标题格叠在一起、24/48写在同一格的整条待核，没有只留下对得上的功耗。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 8, 0, 0, 36, 6, 0)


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
