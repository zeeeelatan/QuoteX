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
BATCH = "网络规格补采20261218-b123"
START = 6019
H3 = "新华三/H3C"
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"
MSR50 = "https://www.h3c.com/cn/d_201012/705349_30005_0.htm"
MSR56 = "https://www.h3c.com/en/d_202103/1393940_294551_0.htm"
MSR56W = "http://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Routers/Products/Enterprise/Winet/MSR5600-WiNet/"
MSR5680 = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Routers/Products/Wan_Router/MSR/MSR_5680-X3/"
MSR800 = "http://www.h3c.com/cn/d_201705/991880_30005_0.htm"
MSR830 = "https://www.h3c.com/cn/d_201906/1198534_30005_0.htm"
MSR83W = "https://www.h3c.com/cn/d_201810/1115881_30005_0.htm"
MSR86 = "https://www.h3c.com/cn/d_202105/1411478_30005_0.htm"
MSR900 = "http://www.h3c.com/cn/d_201012/705385_30005_0.htm"
MSR930 = "https://www.h3c.com/cn/d_202001/1262222_30005_0.htm"
MSV50 = "https://www.h3c.com/cn/d_201307/790249_30005_0.htm"
N12 = "https://www.h3c.com/cn/Products_And_Solution/IntelligentTerminalProducts/Star_Products/Home_Network/N/N12/"
N21 = "https://www.h3c.com/cn/Products_And_Solution/IntelligentTerminalProducts/Star_Products/Home_Network/N/H3C_N21/"
NER214 = "http://www.h3c.com/cn/d_201705/995583_30005_0.htm"
NER324 = "https://www.h3c.com/cn/d_201810/1118072_30005_0.htm"
NR1200 = "https://www.h3c.com/cn/Service/Document_Software/Document_Center/Routers/Catalog/H3C_NR/H3C_NR-1200W/Quick_Starts/Quick_Configuration/H3C_NR-1200W_QS-5PW100/"
NW8321 = "http://www.h3c.com/cn/d_201707/1017858_30005_0.htm"
NX18 = "https://www.h3c.com/cn/Products_And_Solution/IntelligentTerminalProducts/Star_Products/Home_Network/N/NX18_Plus/"
OPNDW = "http://www.h3c.com/cn/d_201812/1139962_30005_0.htm"
OPNW = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Transmission/Products/OPN/W5100_W5200/W5200/"
VLNS = "https://www.h3c.com/cn/Service/Document_Software/Document_Center/Routers/Catalog/NFV/H3C_vLNS_L2TP/Configure/Operation_Manual/H3C_vLNS_L2TP_E1116LXX-3457/"

FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 47323))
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
    "NET-09583", "NET-09613",
)
NE = ("NET-04754", "NET-04755", "NET-04756", "NET-04757")
KEEP_FIELDS = (47288, 47315, 47322)
PORT_47322 = "千兆以太网接口GE0、GE1、GE2、GE3～GE14、GE15～GE26，光模块接口SFP27"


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
        f"新华三官网检索没有打开 {model} 的规格栏。没有互抄，大小写、连字符、方括号、&、WiNet 和空格没有去掉，也没有从型号里的数字猜口数。{extra}"
        + MISS
    )
    return miss(standard_id, model, zol(model), basis)


def port(value):
    return ("接口", "端口", value)


def power(value):
    return ("功耗", "设备功耗", value)


def tall(value):
    return ("外观", "机箱高度", value)


P800 = "千兆以太网LAN接口GE1～GE4，千兆以太网WAN接口GE0，千兆光纤以太网WAN接口SFP0（Combo）"
P80010 = "千兆以太网LAN接口GE2～GE9，千兆以太网WAN接口GE0，千兆以太网WAN接口GE1，千兆光纤以太网WAN接口SFP1（Combo）"
B800 = "安装指导前视图标了WAN和LAN。SFP在规格表里是Combo，没有另算成一个固定口。产品页最大功耗与交流电源额定功率的瓦数相同，只写了最大功耗。43.6mm没有写成U。Console、USB、RESET不是业务口。没有抄MSR810，也没有写成RT-800。"

ROWS = [
    exact("NET-09632", "MSR 50-40", MSR50,
          "整机高3U，最大功率350W",
          "安装指导型号列是MSR 50-40，空格留着。正文写整机高3U。最大功率350W这一格同时覆盖MSR 50-40和MSR 50-60，数字是同一个350W。前面板是SIC槽和FIC槽，不是固定口。主控板MPUF和MPU-G2的口数不一样，没有写成固定口。没有抄MSR 50-60。",
          [tall("3U"), power("最大功率350W")]),
    miss("NET-09633", "MSR5060", MSR50,
         "安装指导写的是MSR 50-60，中间有空格和连字符，不是整串MSR5060。没有把MSR 50-60的槽位和4U写过来。"),
    miss("NET-09634", "MSR5600", MSR56,
         "硬件描述标题是MSR 5600，型号列是MSR5620、MSR 56-60、MSR 56-80。没有整串MSR5600，没有抄这三款已有的口数和机架高度。"),
    miss("NET-09635", "MSR5610WiNet", MSR56W,
         "产品页写的是MSR5610-WiNet，中间有连字符，不是整串MSR5610WiNet。WiNet的连字符没有去掉。"),
    miss("NET-09639", "RT-5620", MSR56,
         "硬件描述型号列是MSR5620，不是RT-5620。没有抄已有的MSR5620。"),
    exact("NET-09640", "MSR5680-X3", MSR5680,
          "整机高4U，整机最大功耗434W",
          "产品页型号列是MSR5680-X3。外形尺寸写了4U，整机最大功耗434W。业务板10/8、主控、XMIM和SIC是槽位或选配件，没有当成固定口。接口类型只写了支持的种类，没有写成口数。交流和直流是输入范围，没有当成整机功耗。",
          [tall("4U"), power("整机最大功耗434W")]),
    exact("NET-09641", "MSR800", MSR800,
          P800,
          "安装指导前视图型号是MSR800。" + B800 + "最大功耗12W。",
          [port(P800), power("最大功耗12W")]),
    exact("NET-09642", "MSR800-10", MSR800,
          P80010,
          "安装指导前视图型号是MSR800-10。" + B800 + "最大功耗24W。没有抄MSR800。",
          [port(P80010), power("最大功耗24W")]),
    exact("NET-09643", "MSR800-10-W", MSR800,
          P80010,
          "安装指导前视图型号是MSR800-10-W。" + B800 + "最大功耗24W。WLAN天线不是业务口。没有抄MSR800-10。",
          [port(P80010), power("最大功耗24W")]),
    exact("NET-09644", "MSR800-W", MSR800,
          P800,
          "安装指导前视图型号是MSR800-W。" + B800 + "最大功耗12W。WLAN天线不是业务口。没有抄MSR800。",
          [port(P800), power("最大功耗12W")]),
    miss("NET-09649", "MSR830", MSR830,
         "安装指导标题是MSR830-xEI、BEI、BHI、LM WiNet系列，型号列都带后缀。没有把那些口数写到整串MSR830。"),
    exact("NET-09650", "MSR830-10BEI-WiNet", MSR830,
          "千兆以太网LAN/WAN口GE4～GE9，千兆以太网WAN口GE0～GE3",
          "安装指导前视图型号是MSR830-10BEI-WiNet。规格表GE接口10，和GE0到GE3、GE4到GE9对得上。产品页最大功耗20W。44mm没有写成U。Console和USB不是业务口。没有抄MSR830-10BHI-WiNet。",
          [port("千兆以太网LAN/WAN口GE4～GE9，千兆以太网WAN口GE0～GE3"), power("最大功耗20W")]),
    exact("NET-09651", "MSR830-10BHI-WiNet", MSR830,
          "千兆以太网WAN口GE0～GE2，Combo口3，千兆以太网LAN/WAN口GE4～GE9",
          "安装指导前视图型号是MSR830-10BHI-WiNet。规格表是10个GE接口和1个SFP，Combo口3没有另算成第11个口。产品页最大功耗20W。44mm没有写成U。Console、USB、Micro SD不是业务口。没有抄MSR830-10BEI-WiNet。",
          [port("千兆以太网WAN口GE0～GE2，Combo口3，千兆以太网LAN/WAN口GE4～GE9"), power("最大功耗20W")]),
    exact("NET-09652", "MSR830-10-WiNet", MSR83W,
          "千兆以太网LAN接口GE2～GE7，千兆以太网WAN接口GE8，千兆以太网WAN接口GE9，千兆以太网WAN接口GE0，千兆以太网WAN接口GE1",
          "用户手册前视图型号是MSR830-10-WiNet。规格表是4个GE WAN和6个GE LAN，和面板分组对得上。AC电源最大功率24W是电源输出，没有当成整机功耗。44mm没有写成U。Console和USB不是业务口。没有抄MSR830-WiNet。",
          [port("千兆以太网LAN接口GE2～GE7，千兆以太网WAN接口GE8，千兆以太网WAN接口GE9，千兆以太网WAN接口GE0，千兆以太网WAN接口GE1")]),
    exact("NET-09653", "MSR830-4LM-WiNet", MSR830,
          "百兆以太网接口FE0～FE3",
          "安装指导前视图型号是MSR830-4LM-WiNet。面板写百兆以太网接口FE0到FE3，规格表FE接口4，页面没有标成WAN或LAN。产品页最大功耗10W，和设备额定功率10W是同一个数。35mm没有写成U。Console、USB、SIM和天线不是业务口。",
          [port("百兆以太网接口FE0～FE3"), power("最大功耗10W")]),
    exact("NET-09654", "MSR830-5BEI-WiNet", MSR830,
          "千兆以太网LAN/WAN口GE2～GE4，千兆以太网WAN口GE0～GE1",
          "安装指导前视图型号是MSR830-5BEI-WiNet。规格表GE接口5，和GE0到GE1、GE2到GE4对得上。产品页最大功耗20W。44mm没有写成U。Console和USB不是业务口。",
          [port("千兆以太网LAN/WAN口GE2～GE4，千兆以太网WAN口GE0～GE1"), power("最大功耗20W")]),
    exact("NET-09655", "MSR830-6BHI-WiNet", MSR830,
          "千兆以太网WAN口GE1，千兆以太网WAN口GE2～GE5，Combo口0",
          "安装指导前视图型号是MSR830-6BHI-WiNet。规格表是6个GE接口和1个SFP，Combo口0没有另算。产品页最大功耗20W。44mm没有写成U。Console、USB、Micro SD不是业务口。没有改成产品页的LAN字样。",
          [port("千兆以太网WAN口GE1，千兆以太网WAN口GE2～GE5，Combo口0"), power("最大功耗20W")]),
    exact("NET-09656", "MSR830-6EI-WiNet", MSR830,
          "千兆以太网LAN/WAN口GE2～GE5，千兆以太网WAN口GE0～GE1",
          "安装指导前视图型号是MSR830-6EI-WiNet。规格表GE接口6，和GE0到GE1、GE2到GE5对得上。产品页最大功耗20W。44mm没有写成U。Console不是业务口。没有抄MSR830-6BHI-WiNet。",
          [port("千兆以太网LAN/WAN口GE2～GE5，千兆以太网WAN口GE0～GE1"), power("最大功耗20W")]),
    exact("NET-09657", "MSR830-WiNet", MSR83W,
          "千兆以太网LAN接口GE1～GE3，千兆以太网WAN接口GE4，千兆以太网WAN接口GE0",
          "用户手册前视图型号是MSR830-WiNet。规格表是2个GE WAN和3个GE LAN，和面板分组对得上。AC电源最大功率12W是电源输出，没有当成整机功耗。44mm没有写成U。Console和USB不是业务口。没有抄MSR830-10-WiNet，也没有并到MSR830。",
          [port("千兆以太网LAN接口GE1～GE3，千兆以太网WAN接口GE4，千兆以太网WAN接口GE0")]),
    miss("NET-09658", "MSR860-XS", MSR86,
         "硬件描述型号列是MSR860-6EI-XS和MSR860-6HI-XS，没有整串MSR860-XS。没有把那两列的口数写过来。"),
    miss("NET-09659", "RT-800", MSR800,
         "安装指导型号列是MSR800，不是RT-800。没有把MSR800的口数写过来。"),
    miss("NET-09660", "RT-800-10", MSR800,
         "安装指导型号列是MSR800-10，不是RT-800-10。没有把MSR800-10的口数写过来。"),
    miss("NET-09661", "RT-800-10-W", MSR800,
         "安装指导型号列是MSR800-10-W，不是RT-800-10-W。没有把MSR800-10-W的口数写过来。"),
    miss("NET-09662", "RT-800-W", MSR800,
         "安装指导型号列是MSR800-W，不是RT-800-W。没有把MSR800-W的口数写过来。"),
    miss("NET-09669", "MSR900", MSR900,
         "安装指导写的是MSR 900，中间有空格，不是整串MSR900。没有抄已有的MSR900-E。"),
    miss("NET-09672", "MSR920", MSR900,
         "安装指导写的是MSR 920，中间有空格，不是整串MSR920。后面板的交换口没有写过来。"),
    miss("NET-09673", "MSR930", MSR930,
         "安装指导前视图写的是MSR 930，中间有空格，不是整串MSR930。没有把GE0和GE1到GE4写过来。"),
    miss("NET-09674", "MSR930 WiNet", MSR83W,
         "用户手册写的是MSR 930-WiNet，930前面有空格，WiNet前面是连字符，不是整串MSR930 WiNet。没有把那一列的口数写过来。"),
    miss("NET-09677", "RT-930", MSR930,
         "安装指导写的是MSR 930，不是RT-930。没有把那一列的口数写过来。"),
    miss("NET-09678", "RT-930-DG", MSR930,
         "安装指导写的是MSR 930-DG，不是RT-930-DG。没有把那一列的口数写过来。"),
    miss("NET-09679", "RT-930-GT", MSR930,
         "安装指导写的是MSR 930-GT，不是RT-930-GT。没有把那一列的口数写过来。"),
    miss("NET-09680", "RT-930-SA", MSR930,
         "安装指导写的是MSR 930-SA，不是RT-930-SA。没有把那一列的口数写过来。"),
    miss("NET-09681", "RT-930-W", MSR930,
         "安装指导写的是MSR 930-W，不是RT-930-W。没有把那一列的口数写过来。"),
    miss("NET-09682", "RT-930-WiNet-W", MSR83W,
         "用户手册写的是MSR 930-WiNet-W，不是RT-930-WiNet-W。没有把那一列的口数写过来。"),
    miss("NET-09683", "MSR930-WintW", MSR83W,
         "用户手册写的是MSR 930-WiNet-W。WintW和WiNet-W没有互并，空格也没有去掉。没有把那一列的口数写过来。"),
    miss("NET-09684", "MSV50VPN", MSV50,
         "用户手册写的是MSV 50，中间有空格，不是整串MSV50VPN。没有把GE0和GE1到GE4写过来。"),
    exact("NET-09685", "N12", N12,
          "3个10/100/1000Base-T以太网端口",
          "产品页标题是H3C N12。固定接口是3个10/100/1000Base-T以太网端口，页面没有分成WAN或LAN。功耗≦8W。22mm没有写成U。天线不是业务口。订货行N12-802.11ac 1200M没有并进来。",
          [port("3个10/100/1000Base-T以太网端口"), power("功耗≦8W")]),
    miss("NET-09686", "N21 2100M", N21,
         "产品页标题是N21，订货行是N21-802.11ac 2100M，不是整串N21 2100M。空格和连字符没有互并，没有把3个电口写过来。"),
    exact("NET-09687", "NER214W", NER214,
          "LAN接口：4个10/100Base-TX电口，WAN接口：1个10/100Base-TX电口",
          "快速入门技术规格型号是NER214W。LAN是4个10/100Base-TX电口，WAN是1个10/100Base-TX电口。功耗<12W。44mm没有写成U。Console和WLAN天线不是业务口。没有把10/100写成10/100/1000。",
          [port("LAN接口：4个10/100Base-TX电口，WAN接口：1个10/100Base-TX电口"), power("功耗<12W")]),
    exact("NET-09688", "NER324", NER324,
          "LAN接口：1个10/100/1000Base-T电口，WAN/LAN接口：3个10/100/1000Base-T电口，WAN接口：2个10/100/1000Base-T电口",
          "快速入门技术规格型号是NER324。LAN 1个、WAN/LAN 3个、WAN 2个，都是10/100/1000Base-T电口。功耗<20W。44mm没有写成U。机柜安装没有写成U。USB和Console不是业务口。",
          [port("LAN接口：1个10/100/1000Base-T电口，WAN/LAN接口：3个10/100/1000Base-T电口，WAN接口：2个10/100/1000Base-T电口"), power("功耗<20W")]),
    miss("NET-09689", "NFV", VLNS,
         "打开的是vLNS系列配置指导，没有整串NFV的固定口规格栏。没有从虚拟接口举例里猜口数。"),
    miss("NET-09690", "vLNS", VLNS,
         "文档标题是vLNS系列虚拟L2TP网络服务器，没有整串vLNS的固定以太网口数量。没有把配置举例里的接口写成固定口。"),
    gone("NET-09691", "VSR", "打开的是VSR1000配置举例，不是整串VSR。没有把举例里的GigabitEthernet写成固定口。"),
    exact("NET-09692", "NR-1200W", NR1200,
          "LAN接口：1个10/100/1000Base-T电口，LAN/WAN接口：3个10/100/1000Base-T电口，WAN接口：1个10/100/1000Base-T电口",
          "快速入门技术规格型号是NR-1200W。LAN 1个、LAN/WAN 3个、WAN 1个，都是10/100/1000Base-T电口。用户手册的1个固定LAN、1个固定WAN、3个WAN/LAN和全千兆与这个数对得上。功耗≤18W。43mm没有写成U。USB、RESET和天线不是业务口。无线速率没有写成吞吐。",
          [port("LAN接口：1个10/100/1000Base-T电口，LAN/WAN接口：3个10/100/1000Base-T电口，WAN接口：1个10/100/1000Base-T电口"), power("功耗≤18W")]),
    miss("NET-09693", "NW8321C", NW8321,
         "版本配套表的型号是Mini NW8321C，不是整串NW8321C。没有把那一列的1个电口写过来。"),
    exact("NET-09694", "NX18 Plus", NX18,
          "4个10/100/1000Base-T以太网端口",
          "产品页标题是H3C NX18 Plus。固定接口是4个10/100/1000Base-T以太网端口，页面没有分成WAN或LAN。功耗≦18W。46.5mm没有写成U。12V是输入电压，没有当成整机功耗。Reset和天线不是业务口。订货行里的802.11ax 1800M没有并进来。",
          [port("4个10/100/1000Base-T以太网端口"), power("功耗≦18W")]),
    miss("NET-09695", "OPN DW500", OPNDW,
         "用户指南目录页标题是OPN DW500，正文要下载整本手册，页面上没有这一款的固定口数量。没有从槽位或业务种类猜口数。"),
    miss("NET-09696", "OPN-W5100-AC", OPNW,
         "产品页写的是OPN W5200和OPN W5100，中间是空格，没有-AC。没有把槽位数写成固定口，也没有互并。"),
    miss("NET-09697", "OPN-W5200-AC", OPNW,
         "产品页写的是OPN W5200，中间是空格，没有-AC，不是整串OPN-W5200-AC。业务槽位不是固定口。"),
    gone("NET-09698", "PE501", "没有打开整串PE501的规格栏。没有从型号里的数字猜口数。"),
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
    if counts != {"完全匹配": 19, "仍未找到": 31}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 36:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47322:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47322).model != "MSR3600-28-WiNet":
        raise RuntimeError("47322")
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
    if unmapped(db) != 6140:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47322, True):
        raise RuntimeError(sequence)
    before = {row.standard_id: device_snapshot(row) for row in db.query(NetworkDevice).all()}
    kept_fields = field_snapshot(db)
    if kept_fields[47288][0] != ("端口", "8个10/100Base-TX电口+2个100/1000Base-X SFP光口+2个10/100/1000Base-TX电口"):
        raise RuntimeError(kept_fields[47288])
    if kept_fields[47315] != (("端口", "24个10/100Base-TX电口+2个Combo口"),):
        raise RuntimeError(kept_fields[47315])
    if kept_fields[47322] != (("端口", PORT_47322),):
        raise RuntimeError(kept_fields[47322])
    rt3640 = db.query(NetworkDevice).filter(NetworkDevice.model == "RT-3640").one()
    rt3660 = db.query(NetworkDevice).filter(NetworkDevice.model == "RT-3660").one()
    if rt3640.rack_units != 2.0 or rt3660.rack_units != 3.0:
        raise RuntimeError((rt3640.rack_units, rt3660.rack_units))
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer, item.rack_units))
        if item.rack_units is not None:
            raise RuntimeError((row["standard_id"], item.rack_units))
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
    if new_ids != list(range(47323, 47342)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47323
    for row in ROWS:
        if row["fields"]:
            expected[row["standard_id"]] = cursor
            cursor += 1
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9] or item.rack_units != old[10]:
            raise RuntimeError(row["standard_id"])
        if item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if item.spec_product_id != expected[row["standard_id"]] or item.spec_summary != row["summary"] or item.rack_units is not None:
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
    if unmapped(db) != 6121:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47341, True):
        raise RuntimeError("sequence")
    if rt3640.rack_units != 2.0 or rt3660.rack_units != 3.0:
        raise RuntimeError("rack")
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
    if detail.cell(6018, 2).value != "NET-09617" or detail.cell(6018, 4).value != "MSR3660-WiNet" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if pending.cell(325, 2).value != "NET-09613" or pending.max_row != 325 or third_sheet.max_row != 645 or alias.max_row != 40 or params.max_row != 9139:
        raise SystemExit(f"附表边界不对 {pending.max_row} {params.max_row}")
    if params.cell(9139, 2).value != "NET-09597" or params.cell(9139, 8).value != PORT_47322:
        raise SystemExit("09597")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (6011, 6018)}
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
    if detail.cell(6018, 2).value != "NET-09617" or detail.cell(6019, 2).value != "NET-09632" or detail.cell(6068, 2).value != "NET-09698" or detail.cell(6069, 2).value:
        raise SystemExit("追加不对")
    if pending.max_row != 325 or pending.cell(325, 2).value != "NET-09613":
        raise SystemExit(f"pending {pending.max_row}")
    if params.max_row != 9175 or params.cell(9139, 2).value != "NET-09597" or params.cell(9140, 2).value != "NET-09632" or params.cell(9175, 2).value != "NET-09694":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 645 or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P6068"
    params.auto_filter.ref = "A1:H9175"
    pending.auto_filter.ref = "A1:F325"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 19，系列级参数 0，三方 0，仍未找到 31，待核 0，并入别名 0。口数只抄标题正好是这一款的那一栏。空格和连字符没有互并。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 19, 0, 0, 31, 0, 0)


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
