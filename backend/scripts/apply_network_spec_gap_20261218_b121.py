"""追加这 50 条。已写入的规格、空号和待核行不改。"""
from __future__ import annotations

import os
import subprocess
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import SessionLocal, engine
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct
from app.models.network_pricing import NetworkDevice

ROOT = Path(__file__).resolve().parents[2]
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_网络_20261215.xlsx"
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
BATCH = "网络规格补采20261218-b121"
START = 5919
H3 = "新华三/H3C"
ZOL = "中关村在线"
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"
MS4000 = "https://www.h3c.com/cn/d_201811/1124743_30005_0.htm"
MS4100 = "http://www.h3c.com/cn/d_201705/995449_30005_0.htm"

FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 47294))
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
    "NET-06281", "NET-06286", "NET-06344", "NET-06349", "NET-06432", "NET-06433",
    "NET-06459", "NET-06511", "NET-06549", "NET-06569", "NET-06675",
    "NET-06761", "NET-06765", "NET-06769", "NET-06773", "NET-06777",
    "NET-06838", "NET-06870", "NET-06973", "NET-06977", "NET-06978",
    "NET-07109", "NET-07111", "NET-07112", "NET-07187", "NET-07189", "NET-08081", "NET-08542",
    "NET-08575", "NET-08583", "NET-08584", "NET-08588", "NET-08591", "NET-08592", "NET-08595", "NET-08596", "NET-08597", "NET-08598", "NET-08611", "NET-08614", "NET-08781", "NET-08840", "NET-08855",
    "NET-09043", "NET-09045", "NET-09047", "NET-09052", "NET-09060", "NET-09064", "NET-09066", "NET-09069", "NET-09070", "NET-09080", "NET-09127", "NET-09246", "NET-09251",
)
NE = ("NET-04754", "NET-04755", "NET-04756", "NET-04757")
KEEP_FIELDS = (47288, 47289, 47290, 47291, 47292, 47293)


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def exact(standard_id, model, url, summary, basis, fields):
    return {
        "standard_id": standard_id, "model": model, "brand": H3, "disposition": "完全匹配",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": None,
        "level": "A", "channel": "官网", "method": "官网文档/型号精确匹配",
        "note": "只抄标题正好是这一款的那一列或订货行。", "confidence": "高",
        "source_kind": "官网", "source_name": "H3C", "site": "H3C",
    }


def miss(standard_id, model, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": H3, "disposition": "仍未找到",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def gone(standard_id, model, extra):
    basis = (
        f"新华三官网检索没有打开 {model} 的规格栏。没有互抄，空格、方括号、千兆版和后缀没有去掉，也没有从型号里的数字猜口数。{extra}"
        + MISS
    )
    return miss(standard_id, model, zol(model), basis)


def port(value):
    return ("接口", "端口", value)


def power(value):
    return ("功耗", "设备功耗", value)


def poe(value):
    return ("功耗", "PoE功率", value)


ROWS = [
    miss("NET-09404", "Magic R300千兆版", "https://www.h3c.com/cn/Service/Document_Software/Document_Center/IntelligentTerminal/Intelligence-Net/H3C_Magic_R/R300_QZB/Quick_Starts/Quick_Installation/H3C_Magic_R300_QS-5PW106/",
         "快速入门标题是H3C Magic R300千兆版无线路由器。整本手册没有抽出端口文字，没有写入。没有抄Magic R200千兆版。"),
    exact("NET-09405", "Magic S005", "https://www.h3c.com/cn/Products___Technology/IntelligentTerminalProducts/Standard-Network/S/S005/",
          "5个10/100Base-TX电口（Auto MDI/MDIX）",
          "产品页标题是H3C Magic S005。固定接口是5个10/100Base-TX电口。功耗≦2W。5V直流是电源输入，没有当成整机功耗。没有抄MagicS008或Mini S005。",
          [port("5个10/100Base-TX电口（Auto MDI/MDIX）"), power("≦2W")]),
    miss("NET-09406", "MagicS008", "https://www.h3c.com/cn/Products___Technology/IntelligentTerminalProducts/Standard-Network/",
         "打开的型号是Magic S008，中间有空格，不是整串MagicS008。没有抄Mini S005[S008]，也没有从Mini手册的S008抄口数。"),
    miss("NET-09407", "MagicS1E", "http://www.h3c.com/cn/Products___Technology/IntelligentTerminalProducts/Standard-Network/S/Magic_S1E/",
         "产品页标题是H3C Magic S1E，中间有空格，不是整串MagicS1E。没有抄Mini S1E整串。"),
    miss("NET-09408", "MagicS1G", "https://www.h3c.com/cn/Magic/Star/",
         "页面写的是H3C Magic S1G，中间有空格，不是整串MagicS1G。没有抄MagicS1E。"),
    miss("NET-09409", "MagicS2", "http://www.h3c.com/cn/d_201812/1142294_30005_0.htm",
         "快速入门标题是H3C Magic S2，中间有空格，不是整串MagicS2。没有抄MagicS2E。"),
    miss("NET-09410", "MagicS2E", "https://www.h3c.com/cn/Magic/Star/",
         "页面写的是H3C Magic S2E，中间有空格，不是整串MagicS2E。没有抄MagicS2。"),
    miss("NET-09411", "MagicS2G", "https://www.h3c.com/cn/Magic/Star/",
         "页面写的是H3C Magic S2G，中间有空格，不是整串MagicS2G。没有抄MagicS2E。"),
    gone("NET-09412", "MagicS9EP", "打开的是Magic S9E-P和Magic S9G-P，连字符和字母都不一样。没有互抄。"),
    miss("NET-09413", "魔术家 Magic R160", "http://www.h3c.com/cn/Service/Document_Software/Software_Download/Consume_product/Catalog/H3C_Magic_R/R160/",
         "打开的是H3C Magic R160，标题没有整串里的魔术家。没有把Magic R160的口数写过来。"),
    miss("NET-09414", "魔术家 Magic R2+ PRO", "https://www.h3c.com/cn/Products_And_Solution/IntelligentTerminalProducts/Star_Products/Home_Network/R/Magic_R2+Pro/",
         "产品页标题是H3C Magic R2+Pro千兆版。PRO的大小写、空格和千兆版都不一样，标题也没有魔术家。没有写入。"),
    exact("NET-09436", "Mini AX60", "https://www.h3c.com/cn/Products_And_Solution/SMB/products/Mini/Wlan/Mini_AX60/",
          "1个10/100/1000Base-T以太网上行端口，1个10/100/1000Base-T以太网下行端口",
          "产品页标题是H3C Mini AX60。固定接口是1个上行和1个下行10/100/1000Base-T。用户手册写成2个LAN，和这一页是同一组口。功耗8.5W。3000Mbps是无线速率，没有写成网口。86mm没有写成U。没有抄Mini AX60-S。",
          [port("1个10/100/1000Base-T以太网上行端口，1个10/100/1000Base-T以太网下行端口"), power("8.5W")]),
    exact("NET-09437", "Mini AX60-S", "https://www.h3c.com/cn/Products_And_Solution/SMB/products/Mini/Wlan/AX60_S/",
          "1个10/100/1000Base-T以太网上行端口（背面）",
          "产品页标题是H3C Mini AX60-S。固定接口是1个10/100/1000Base-T上行端口。功耗8.5W。3000Mbps是无线速率，没有写成网口。86mm没有写成U。没有抄Mini AX60的下行口。",
          [port("1个10/100/1000Base-T以太网上行端口（背面）"), power("8.5W")]),
    exact("NET-09438", "Mini AX61", "https://www.h3c.com/cn/Products_And_Solution/SMB/products/Mini/Wlan/Mini_AX61/",
          "1个10/100/1000Base-T以太网端口",
          "产品页标题是H3C Mini AX61。固定接口是1个10/100/1000Base-T以太网端口。功耗≦12W。12V直流是供电输入，没有当成整机功耗。3000Mbps是无线速率，没有写成网口。44mm没有写成U。没有抄Mini AX71。",
          [port("1个10/100/1000Base-T以太网端口"), power("≦12W")]),
    exact("NET-09439", "Mini AX71", "http://www.h3c.com/cn/Products_And_Solution/SMB/products/Mini/Wlan/Mini_AX71/",
          "1个10/100/1000/2500Base-T以太网端口",
          "产品页标题是H3C Mini AX71。固定接口是1个10/100/1000/2500Base-T以太网端口。功耗≦14W。5400Mbps是无线速率，没有写成网口。44mm没有写成U。没有抄Mini AX61。",
          [port("1个10/100/1000/2500Base-T以太网端口"), power("≦14W")]),
    gone("NET-09441", "Mini M20", "文档中心有这一款的名字，用户手册没有写出固定口数量。没有从Mini M30-P抄口数。"),
    exact("NET-09442", "Mini M30-P", "https://www.h3c.com/cn/Products_And_Solution/IntelligentTerminalProducts/Star_Products/Magic/Controller/Mini_M30-P/",
          "WAN口：1个10/100/1000Base-T以太网端口，LAN口：4个10/100/1000Base-T以太网端口",
          "产品页标题是H3C Mini M30-P。固定端口是1个千兆WAN和4个千兆LAN。整机功耗小于8W。PoE供电是整机54W、单端口30W，和整机功耗分列。54V是电源输入，没有当成整机功耗。27mm没有写成U。没有抄Mini M50。",
          [port("WAN口：1个10/100/1000Base-T以太网端口，LAN口：4个10/100/1000Base-T以太网端口"),
           power("整机功耗<8W"), poe("整机54W，单端口30W")]),
    exact("NET-09443", "Mini M50", "https://www.h3c.com/cn/Products_And_Solution/IntelligentTerminalProducts/Star_Products/Magic/Controller/Mini_M50/",
          "WAN口：2个10/100/1000Base-T以太网端口，LAN口：3个10/100/1000Base-T以太网端口（其中1个WAN口和2个LAN口支持LAN/WAN自由切换）",
          "产品页标题是H3C Mini M50。固定端口是2个千兆WAN和3个千兆LAN，其中1个WAN和2个LAN可以切换。最多4个WAN是这些口切换后的广域网数，没有另写一套口数。整机功耗≤12W。44mm没有写成U。没有抄Mini M60。",
          [port("WAN口：2个10/100/1000Base-T以太网端口，LAN口：3个10/100/1000Base-T以太网端口（其中1个WAN口和2个LAN口支持LAN/WAN自由切换）"),
           power("整机功耗≤12W")]),
    exact("NET-09444", "Mini M60", "http://www.h3c.com/cn/Products_And_Solution/IntelligentTerminalProducts/Star_Products/Magic/Controller/Mini_M60/",
          "WAN口：2个10/100/1000Base-T以太网端口，LAN口：3个10/100/1000Base-T以太网端口（其中1个WAN口和2个LAN口支持LAN/WAN自由切换）",
          "产品页标题是H3C Mini M60。固定端口是2个千兆WAN和3个千兆LAN，其中1个WAN和2个LAN可以切换。整机功耗≤25W。44mm没有写成U。没有抄Mini M50的12W。",
          [port("WAN口：2个10/100/1000Base-T以太网端口，LAN口：3个10/100/1000Base-T以太网端口（其中1个WAN口和2个LAN口支持LAN/WAN自由切换）"),
           power("整机功耗≤25W")]),
    gone("NET-09445", "Mini NW8321C", "文档中心有这一款的名字，没有打开写出固定口数量的规格栏。300Mbps一类无线速率没有写成网口。"),
    gone("NET-09446", "Mini S005[S008]", "方括号整串没有拆开。没有把Magic S005或MagicS008的口数写到这一条。"),
    gone("NET-09447", "Mini S1024[S1024R]", "方括号整串没有拆开。手册把S1024和S1024R分成两列，没有写入这一条。"),
    exact("NET-09457", "Mini S1226FX 万兆上行交换机", "https://www.h3c.com/cn/Products_And_Solution/SMB/products/Mini/Switches/S1226FX/",
          "24个10/100/1000Base-T电口(包含两个uplink口，可作为上行口)，2个10G Base-X SFP+光口",
          "产品页标题是H3C Mini S1226FX 万兆上行交换机。固定端口是24个10/100/1000Base-T电口和2个10G SFP+光口。安装指导型号列是H3C Mini S1226FX，静态20W，满负荷≤30W。USB不是业务口。44mm没有写成U。没有抄Mini S1226FX-HPWR或已有的Mini S1226F-HPWR。",
          [port("24个10/100/1000Base-T电口(包含两个uplink口，可作为上行口)，2个10G Base-X SFP+光口"),
           power("功耗（静态）20W"), power("功耗（满负荷时）≤30W")]),
    exact("NET-09458", "Mini S1226FX-HPWR 万兆上行POE交换机", "https://www.h3c.com/cn/Products_And_Solution/SMB/products/Mini/Switches/S1226FX-HPWR/",
          "24个10/100/1000Base-T电口(包含两个uplink口，可作为上行口)，2个10G Base-X SFP+光口",
          "产品页标题是H3C Mini S1226FX-HPWR。固定端口是24个10/100/1000Base-T电口和2个10G SFP+光口。安装指导这一列静态20W，满负荷含PoE ≤400W，其中PoE总功率370W，单端口30W。PoE和整机功耗分列。USB不是业务口。44mm没有写成U。没有抄Mini S1226FX或Mini S1226FX-PWR。",
          [port("24个10/100/1000Base-T电口(包含两个uplink口，可作为上行口)，2个10G Base-X SFP+光口"),
           power("功耗（静态）20W"),
           power("功耗（满负荷时，包含PoE供电功率）≤400W（其中PoE供电总功率为370W）"),
           poe("单端口PoE供电最大功率30W")]),
    exact("NET-09459", "Mini S1226FX-PWR 万兆上行POE交换机", "http://www.h3c.com/cn/Products_And_Solution/SMB/products/Mini/Switches/S1226FX-PWR/",
          "24个10/100/1000Base-T电口(包含两个uplink口，可作为上行口)，2个10G Base-X SFP+光口",
          "产品页标题是H3C Mini S1226FX-PWR。固定端口是24个10/100/1000Base-T电口和2个10G SFP+光口。安装指导这一列静态20W，满负荷含PoE ≤255W，其中PoE总功率225W，单端口30W。PoE和整机功耗分列。USB不是业务口。44mm没有写成U。没有抄Mini S1226FX-HPWR的370W。",
          [port("24个10/100/1000Base-T电口(包含两个uplink口，可作为上行口)，2个10G Base-X SFP+光口"),
           power("功耗（静态）20W"),
           power("功耗（满负荷时，包含PoE供电功率）≤255W（其中PoE供电总功率为225W）"),
           poe("单端口PoE供电最大功率30W")]),
    gone("NET-09466", "Mini S1E[S2E][S1G][S2G]", "方括号整串没有拆开。四款口数不一样，没有写入这一条，也没有抄MagicS1E。"),
    gone("NET-09477", "Mini S9G[S26][S26G]", "方括号整串没有拆开。没有把已有的Mini S26或Mini S26G口数写到这一条。"),
    miss("NET-09479", "MiniMR1200W", "https://www.h3c.com/cn/Products_And_Solution/IntelligentTerminalProducts/Star_Products/Magic/Controller/MR1200W/",
         "产品页标题是H3C MR1200W，不是整串MiniMR1200W。没有把那一页的口数写过来。"),
    gone("NET-09481", "4050", "没有打开标题正好是4050的规格栏。没有从型号数字猜口数。"),
    gone("NET-09482", "4060", "没有打开标题正好是4060的规格栏。没有抄4050。"),
    gone("NET-09483", "LSMS4016", "没有打开标题正好是LSMS4016的规格栏。没有抄MS4016。"),
    gone("NET-09484", "LSMS4016PWR", "没有打开标题正好是LSMS4016PWR的规格栏。没有抄LSMS4016或MS4016。"),
    miss("NET-09485", "MS4000", MS4000,
         "快速入门标题是MS4000系列，型号列是MS4005-PWR到MS4024P-PWR，没有整串MS4000。没有把那些口数写过来。"),
    miss("NET-09486", "MS4000-EI", "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/MS/MS4000-EI/",
         "页面是MS4000-EI系列，型号列是MS4016P-EI等带后缀的型号，不是整串MS4000-EI。没有互抄。"),
    exact("NET-09487", "MS4005-PWR", MS4000,
          "5个10/100/1000Base-T电口",
          "快速入门型号列是MS4005-PWR。端口是5个10/100/1000Base-T电口。PoE只给1到4号口，单端口30W，整机最大总功率32W。静态2W，满负荷≤40W。54V是电源输入，没有当成整机功耗。27mm没有写成U。没有抄MS4008-PWR。",
          [port("5个10/100/1000Base-T电口"),
           poe("支持（仅1～4号端口），单端口PoE供电最大功率为30W，整机最大总功率为32W"),
           power("功耗（静态）2W"), power("功耗（满负荷时）≤40W")]),
    exact("NET-09488", "MS4008", MS4000,
          "8个10/100/1000Base-T电口",
          "快速入门型号列是MS4008。8个10/100/1000Base-T电口和MS4008-PWR同一栏，是同一个口数。这一列不支持PoE。静态1W，满负荷≤6W。44mm没有写成U。机柜安装没有写成U。没有抄MS4008-PWR的功耗。",
          [port("8个10/100/1000Base-T电口"), power("功耗（静态）1W"), power("功耗（满负荷时）≤6W")]),
    exact("NET-09489", "MS4008-PWR", MS4000,
          "8个10/100/1000Base-T电口",
          "快速入门型号列是MS4008-PWR。8个10/100/1000Base-T电口和MS4008同一栏。PoE单端口30W，整机最大总功率124W。静态9W，满负荷≤160W。44mm没有写成U。没有抄MS4008的6W。",
          [port("8个10/100/1000Base-T电口"),
           poe("单端口PoE供电最大功率为30W，整机最大总功率为124W"),
           power("功耗（静态）9W"), power("功耗（满负荷时）≤160W")]),
    exact("NET-09493", "MS4016", MS4000,
          "16个10/100/1000Base-T电口+2个100/1000Base-X SFP光口",
          "快速入门型号列是MS4016。端口是16个10/100/1000Base-T电口加2个100/1000Base-X SFP光口。这一列不支持PoE。静态7.2W，满负荷≤13.5W。44mm没有写成U。没有抄MS4016-PWR或MS4016P-EI。",
          [port("16个10/100/1000Base-T电口+2个100/1000Base-X SFP光口"),
           power("功耗（静态）7.2W"), power("功耗（满负荷时）≤13.5W")]),
    miss("NET-09494", "MS4016-PWR", MS4000,
         "快速入门型号列没有MS4016-PWR。产品手册是多型号对照，没有当成这一款的规格栏。没有抄MS4016。"),
    exact("NET-09495", "MS4024", MS4000,
          "24个10/100/1000Base-T电口+2个1000Base-X SFP/10GBase-SR/LR SFP+光口",
          "快速入门型号列是MS4024。端口是24个10/100/1000Base-T电口加2个1000Base-X SFP/10GBase-SR/LR SFP+光口，这两个速率是同一对光口的模块。静态7W和满负荷≤18W与MS4024P同一栏，是同一个数字。这一列不支持PoE。44mm没有写成U。没有抄MS4024P的百兆千兆SFP。",
          [port("24个10/100/1000Base-T电口+2个1000Base-X SFP/10GBase-SR/LR SFP+光口"),
           power("功耗（静态）7W"), power("功耗（满负荷时）≤18W")]),
    exact("NET-09496", "MS4024P", MS4000,
          "24个10/100/1000Base-T电口+2个100/1000Base-X SFP光口",
          "快速入门型号列是MS4024P。24个10/100/1000Base-T电口加2个100/1000Base-X SFP光口，和MS4024P-PWR同一栏。静态7W和满负荷≤18W与MS4024同一栏，是同一个数字。这一列不支持PoE。44mm没有写成U。没有抄MS4024的万兆光口，也没有抄MS4024P-PWR的190W。",
          [port("24个10/100/1000Base-T电口+2个100/1000Base-X SFP光口"),
           power("功耗（静态）7W"), power("功耗（满负荷时）≤18W")]),
    exact("NET-09497", "MS4024P-PWR", MS4000,
          "24个10/100/1000Base-T电口+2个100/1000Base-X SFP光口",
          "快速入门型号列是MS4024P-PWR。端口和MS4024P同一栏。PoE单端口30W，整机最大总功率190W。静态15.6W，满负荷≤230W。44mm没有写成U。没有抄MS4024P的18W。",
          [port("24个10/100/1000Base-T电口+2个100/1000Base-X SFP光口"),
           poe("单端口PoE供电最大功率为30W，整机最大总功率为190W"),
           power("功耗（静态）15.6W"), power("功耗（满负荷时）≤230W")]),
    miss("NET-09498", "MS4048", "http://www.h3c.com/cn/d_201901/1142918_30005_0.htm",
         "安装指导型号是MS4048，面板只标了电口、SFP和SFP+的种类，没有写出个数。没有从型号数字猜48口，产品手册的对照表也没有写入。"),
    miss("NET-09499", "MS4048P", "http://www.h3c.com/cn/d_201901/1142918_30005_0.htm",
         "安装指导型号是MS4048P，面板没有写出个数。没有抄MS4048，也没有从型号数字猜口数。"),
    miss("NET-09500", "MS4100", MS4100,
         "快速入门标题是MS4100系列，型号列是MS4100-10TP、MS4100-10TP-PWR、MS4100-26TP、MS4100-26TP-PWR，没有整串MS4100。没有把那些口数写过来。"),
    exact("NET-09501", "MS4100-10TP", MS4100,
          "8个10/100Base-TX电口+2个Combo口",
          "快速入门型号列是MS4100-10TP。端口是8个10/100Base-TX电口加2个Combo口。Combo没有再算成额外固定口。静态4W，满负荷≤8W。Console不是业务口。44mm没有写成U。没有抄MS4100-10TP-PWR，也没有抄MS4100V2。",
          [port("8个10/100Base-TX电口+2个Combo口"), power("功耗（静态）4W"), power("功耗（满负荷时）≤8W")]),
    exact("NET-09502", "MS4100-10TP-PWR", MS4100,
          "8个10/100Base-TX电口+2个Combo口",
          "快速入门型号列是MS4100-10TP-PWR。端口是8个10/100Base-TX电口加2个Combo口。静态13W，满负荷≤215W，其中PoE供电总功率190W，单端口30W。PoE和整机功耗分列。Console不是业务口。44mm没有写成U。没有抄MS4100-10TP的8W。",
          [port("8个10/100Base-TX电口+2个Combo口"),
           power("功耗（静态）13W"),
           power("功耗（满负荷时）≤215W（满负荷，其中包含PoE供电总功率190W）"),
           poe("单端口PoE供电最大功率为30W")]),
    exact("NET-09503", "MS4100-26TP", MS4100,
          "24个10/100Base-TX电口+2个Combo口",
          "快速入门型号列是MS4100-26TP。端口是24个10/100Base-TX电口加2个Combo口。静态8W，满负荷≤12W。Console不是业务口。44mm没有写成U。没有抄MS4100-26TP-PWR。",
          [port("24个10/100Base-TX电口+2个Combo口"), power("功耗（静态）8W"), power("功耗（满负荷时）≤12W")]),
    exact("NET-09504", "MS4100-26TP-PWR", MS4100,
          "24个10/100Base-TX电口+2个Combo口",
          "快速入门型号列是MS4100-26TP-PWR。端口是24个10/100Base-TX电口加2个Combo口。满负荷一栏交流470W和直流810W没有写入，静态也没有写入。Console不是业务口。44mm没有写成U。没有抄MS4100-26TP的12W。",
          [port("24个10/100Base-TX电口+2个Combo口")]),
    miss("NET-09505", "MS4100V2", "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/MS/MS4100v2/",
         "页面是MS4100V2系列，型号列是MS4100V2-10P、MS4100V2-28P等带后缀的型号，口数不一样。没有把那些口数写到整串MS4100V2，也没有抄MS4100。"),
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
        if row["disposition"] != "完全匹配" and row["fields"]:
            raise RuntimeError(row["standard_id"])
    if len(ROWS) != 50 or len(seen) != len(set(seen)):
        raise RuntimeError((len(ROWS), len(set(seen))))
    if counts != {"完全匹配": 22, "仍未找到": 28}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 63:
        raise RuntimeError(sum(len(row["fields"]) for row in ROWS))
    if any(count >= 30 for count in urls.values()):
        raise RuntimeError(max(urls, key=urls.get))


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
        item.is_archived, item.archive_reason, item.manufacturer,
    )


def unmapped(db: Session) -> int:
    return db.execute(text(
        "SELECT count(*) FROM network_device WHERE spec_product_id IS NULL AND is_archived IS NOT TRUE"
    )).scalar()


def field_snapshot(db: Session) -> dict:
    state = {}
    for spec_id in KEEP_FIELDS:
        rows = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == spec_id).order_by(DeviceSpecField.sort_order).all()
        state[spec_id] = tuple((row.field_name, row.field_value) for row in rows)
    return state


def apply(db: Session) -> list[int]:
    check_lists()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47293:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47293).model != "IE4300-28P-M":
        raise RuntimeError("47293")
    if db.get(DeviceSpecProduct, 47288).model != "IE4100-12TP-LI":
        raise RuntimeError("47288")
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    frozen = {}
    for spec_id in FROZEN:
        product = db.get(DeviceSpecProduct, spec_id)
        if product is None:
            raise RuntimeError(spec_id)
        frozen[spec_id] = (product.model, product.remark)
    for standard_id in HELD + NE:
        if one(db, standard_id).spec_product_id:
            raise RuntimeError(standard_id)
    if unmapped(db) != 6169:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47293, True):
        raise RuntimeError(sequence)
    before = {row.standard_id: device_snapshot(row) for row in db.query(NetworkDevice).all()}
    kept_fields = field_snapshot(db)
    if kept_fields[47288][0] != ("端口", "8个10/100Base-TX电口+2个100/1000Base-X SFP光口+2个10/100/1000Base-TX电口"):
        raise RuntimeError(kept_fields[47288])
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived or item.rack_units is not None:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer))
    dump_database()
    new_ids = []
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=item.manufacturer, series=item.series, model=item.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["site"], page_url=row["url"], collect_date="2026-12-18",
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"], pdf_filename=row["pdf"],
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
        item.evidence_file = row["pdf"]
        item.spec_summary = row["summary"]
        item.switching_cap_gbps = None
        item.downlink_ports = None
        item.uplink_ports = None
    db.flush()
    if new_ids != list(range(47294, 47316)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47294
    for row in ROWS:
        if row["fields"]:
            expected[row["standard_id"]] = cursor
            cursor += 1
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9]:
            raise RuntimeError(row["standard_id"])
        if item.rack_units is not None or item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if item.spec_product_id != expected[row["standard_id"]] or item.spec_summary != row["summary"]:
                raise RuntimeError(row["standard_id"])
        elif item.spec_product_id or item.spec_summary != old[3]:
            raise RuntimeError(row["standard_id"])
    written = set(expected)
    for standard_id, snapshot in before.items():
        if standard_id in written:
            continue
        if device_snapshot(one(db, standard_id)) != snapshot:
            raise RuntimeError(standard_id)
    for spec_id, snapshot in frozen.items():
        product = db.get(DeviceSpecProduct, spec_id)
        if (product.model, product.remark) != snapshot:
            raise RuntimeError(spec_id)
    if field_snapshot(db) != kept_fields:
        raise RuntimeError("kept fields")
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    if unmapped(db) != 6147:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47315, True):
        raise RuntimeError("sequence")
    db.commit()
    return new_ids


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    check_lists()
    wb = load_workbook(EXCEL)
    detail, params, pending, third_sheet, alias = wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"], wb["并入别名"]
    if detail.cell(5918, 2).value != "NET-09403" or detail.cell(5918, 4).value != "Magic R200千兆版" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if detail.cell(5876, 2).value != "NET-09347" or detail.cell(5876, 11).value != "8个10/100Base-TX电口+2个100/1000Base-X SFP光口+2个10/100/1000Base-TX电口":
        raise SystemExit("LI")
    if detail.cell(5879, 2).value != "NET-09353" or detail.cell(5879, 5).value != "完全匹配":
        raise SystemExit("28P")
    if pending.cell(323, 2).value != "NET-09251" or pending.max_row != 323 or third_sheet.max_row != 645 or alias.max_row != 40 or params.max_row != 9057:
        raise SystemExit(f"附表边界不对 {pending.max_row} {params.max_row} {third_sheet.max_row}")
    if params.cell(9057, 2).value != "NET-09353" or params.cell(9056, 8).value != "20个10/100/1000Base-T自适应以太网端口":
        raise SystemExit("params tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (5876, 5878, 5879, 5880, 5918)}
    existing = {detail.cell(row, 2).value for row in range(2, START)}
    for offset, row in enumerate(ROWS):
        if row["standard_id"] in existing:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        values = [
            "网络", row["standard_id"], row["brand"], row["model"], row["disposition"], row["model"], None,
            row["url"], row.get("pdf"), len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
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
    for row_index, old in kept.items():
        if [detail.cell(row_index, col).value for col in range(1, 17)] != old:
            raise SystemExit(f"已有行被改 {row_index}")
    if detail.cell(5918, 2).value != "NET-09403" or detail.cell(5919, 2).value != "NET-09404" or detail.cell(5968, 2).value != "NET-09505" or detail.cell(5969, 2).value:
        raise SystemExit("追加不对")
    if pending.max_row != 323 or pending.cell(323, 2).value != "NET-09251":
        raise SystemExit(f"pending {pending.max_row}")
    if params.max_row != 9120 or params.cell(9057, 2).value != "NET-09353" or params.cell(9058, 2).value != "NET-09405" or params.cell(9120, 2).value != "NET-09504":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 645 or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P5968"
    params.auto_filter.ref = "A1:H9120"
    pending.auto_filter.ref = "A1:F323"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 22，系列级参数 0，三方 0，仍未找到 28，待核 0，并入别名 0。口数只抄标题正好是这一款的那一栏。空格、方括号和交流直流两套功耗没有写入。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 22, 0, 0, 28, 0, 0)


def main() -> None:
    check_lists()
    db = SessionLocal()
    try:
        new_ids = apply(db)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    update_excel()
    print("specs", new_ids[0], new_ids[-1])


if __name__ == "__main__":
    main()
