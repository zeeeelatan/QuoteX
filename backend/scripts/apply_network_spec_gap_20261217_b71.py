"""追加联想和领势这 50 条。已写入的规格、46578 和待核行不改。"""
from __future__ import annotations

import os
import shutil
import subprocess
import urllib.request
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
MAIN_PDF = Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs")
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
BATCH = "网络规格补采20261217-b71"
START = 3419
LV = "联想/Lenovo"
LK = "领势/LINKSYS"
ZOL = "中关村在线"
FROZEN = list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46693))
GAPS = list(range(46555, 46572)) + [46578]
TARGET_IDS = [f"NET-{n:05d}" for n in (
    [4740, 4741] + list(range(4748, 4752)) + list(range(4754, 4765)) + list(range(4765, 4798))
)]
URL_1032 = "https://lenovopress.lenovo.com/lp0605-thinksystem-ne1032-rackswitch"
URL_1032T = "https://lenovopress.lenovo.com/lp0606-thinksystem-ne1032t-rackswitch"
URL_8124 = "https://lenovopress.lenovo.com/sg247960.pdf"
PDFS = {"8124": ("网络-联想/lenovo-g8124-redbook.pdf", URL_8124)}


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def zparam(path: str) -> str:
    return "https://detail.zol.com.cn/" + path + "/param.shtml"


def exact(standard_id, model, url, summary, basis, fields, pdf=None):
    return {
        "standard_id": standard_id, "model": model, "brand": LV, "disposition": "完全匹配",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": pdf,
        "level": "A", "channel": "官网", "method": "官网文档/型号精确匹配",
        "note": "只抄这一款自己的那一节。", "confidence": "高",
        "source_kind": "官网", "source_name": "联想", "site": "联想",
    }


def third(standard_id, model, brand, url, summary, basis, fields):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "三方",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": None,
        "level": "C", "channel": "三方", "method": "三方参数页/型号精确匹配",
        "note": "标题与型号一致，低置信度。", "confidence": "低",
        "source_kind": "三方", "source_name": ZOL, "site": ZOL,
    }


def miss(standard_id, model, brand, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "仍未找到",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def sw(standard_id, model, path, ports, cap, power, poe, basis):
    fields = [("接口", "端口", ports), ("性能", "交换容量", cap)]
    summary = f"{ports}；交换容量{cap}"
    if poe:
        fields.append(("电源", "PoE功率", poe))
        summary += f"；PoE {poe}"
    if power:
        fields.append(("电源", "设备功耗", power))
        summary += f"；功耗{power}"
    return third(standard_id, model, LK, zparam(path), summary, basis, fields)


GIGA = "1个10/100/1000Mbps WAN口，4个10/100M/1000Mbps LAN口"
ROWS = [
    miss("NET-04740", "LSA-800R", LV, zol("联想 LSA-800R"),
         "联想官网和中关村都没有标题正好是 LSA-800R 的规格。没有编成交换机口。"),
    miss("NET-04741", "R2105", LV, zparam("1208/1207408"),
         "中关村参数页标题是 lenovo R2105。网络接口只写了1个10/100/100Mbps WAN，没有 LAN 个数。没有写入，也没有抄 R3220。"),
    exact("NET-04748", "G8124", URL_8124, "24个10G SFP+，2个千兆管理口；标称115瓦到168瓦",
          "红皮书第1.4节标题是 RackSwitch G8124。接口写24个10G SFP+和2个千兆管理口。标称功耗115瓦到168瓦，随端口速率和光模块变化。没有抄 G8124E，也没有从24猜口数。",
          [("接口", "端口", "24个10G SFP+口，2个10/100/1000管理口"),
           ("电源", "设备功耗", "标称115瓦到168瓦，随端口速率和光模块变化")],
          pdf="8124"),
    exact("NET-04749", "G8124E", "https://lenovopress.lenovo.com/tips1271-lenovo-rackswitch-g8124e",
          "24个SFP/SFP+口；交换容量480Gbps；高度1U",
          "产品指南标题是 RackSwitch G8124E。规格表是24个SFP/SFP+口，另有2个千兆管理口。交换容量最大480Gbps。外形是1U，机箱高度栏没有改。275瓦是固定电源模块，没有写成整机功耗。没有抄 G8124。",
          [("接口", "端口", "24个SFP/SFP+口，2个10/100/1000管理口"),
           ("性能", "交换容量", "480Gbps"), ("结构", "高度", "1U")]),
    miss("NET-04750", "G8246", LV, zol("联想 G8246"),
         "联想产品指南没有标题正好是 G8246 的端口表。没有从46猜口数，也没有抄 G8264、G8272 或 G8296。"),
    exact("NET-04751", "G8264", "https://lenovopress.lenovo.com/tips1272-lenovo-rackswitch-g8264",
          "48个SFP/SFP+口，4个QSFP+口；交换容量1.28Tbps；高度1U",
          "产品指南标题是 RackSwitch G8264。规格表是48个SFP/SFP+和4个QSFP+。交换容量最大1.28Tbps。外形是1U。没有抄已经有规格的 G8272 或 G8296。",
          [("接口", "端口", "48个SFP/SFP+口，4个QSFP+口"),
           ("性能", "交换容量", "1.28Tbps"), ("结构", "高度", "1U")]),
    miss("NET-04754", "NE1032 7159A1X", LV, URL_1032,
         "产品指南型号表这一行是 7159A1X，只写了后到前风向，没有口数。没有把 NE1032 的32口抄过来。原摘要是电源模块典型值，保留，没有写成整机功耗。"),
    miss("NET-04755", "NE1032 7159A2X", LV, URL_1032,
         "产品指南型号表这一行是 7159A2X，只写了前到后风向，没有口数。没有把 NE1032 的32口抄过来。原摘要保留。"),
    miss("NET-04756", "NE1032T 7159B1X", LV, URL_1032T,
         "产品指南型号表这一行是 7159B1X，没有口数。没有把 NE1032T 的24个电口抄过来，也没有抄不带 T 的 NE1032。原摘要保留。"),
    miss("NET-04757", "NE1032T 7159B2X", LV, URL_1032T,
         "产品指南型号表这一行是 7159B2X，没有口数。没有抄 NE1032T 的端口表。原摘要保留。"),
    exact("NET-04758", "NE0152T", "https://lenovopress.lenovo.com/lp0965-lenovo-thinksystem-ne0152t-gigabit-ethernet-switch",
          "48个千兆电口，4个SFP/SFP+口；交换容量176Gbps；典型71瓦，最大77瓦",
          "产品指南标题是 NE0152T。规格表是48个千兆RJ-45和4个SFP/SFP+。交换容量最大176Gbps。功耗典型71瓦、最大77瓦。外形是1U。没有抄已经写入的 CE0152T。",
          [("接口", "端口", "48个10/100/1000电口，4个SFP/SFP+口"),
           ("性能", "交换容量", "176Gbps"),
           ("电源", "设备功耗", "典型71瓦，最大77瓦"), ("结构", "高度", "1U")]),
    exact("NET-04759", "NE1032", URL_1032, "32个SFP/SFP+口；交换容量640Gbps；高度1U",
          "产品指南规格表标题是 NE1032。端口是32个SFP/SFP+，交换容量最大640Gbps。外形是1U，44毫米没有换成U。770瓦是电源模块。原摘要里的96瓦是电源模块典型值，没有写成整机功耗。订货号 7159A1X 和 7159A2X 那两行没有口数，没有抄过去。",
          [("接口", "端口", "32个SFP/SFP+口"), ("性能", "交换容量", "640Gbps"), ("结构", "高度", "1U")]),
    exact("NET-04760", "NE1032T", URL_1032T, "24个10GbE电口，8个SFP/SFP+口；交换容量640Gbps；典型130瓦，最大184瓦",
          "产品指南规格表标题是 NE1032T。端口是24个10GbE RJ-45和8个SFP/SFP+。交换容量最大640Gbps。功耗典型130瓦、最大184瓦，不是原摘要里的96瓦。外形是1U。没有抄不带 T 的 NE1032。订货号两行没有口数，没有抄过去。",
          [("接口", "端口", "24个10GbE RJ-45口，8个SFP/SFP+口"),
           ("性能", "交换容量", "640Gbps"),
           ("电源", "设备功耗", "典型130瓦，最大184瓦"), ("结构", "高度", "1U")]),
    exact("NET-04761", "NE1072T", "https://lenovopress.lenovo.com/lp0607-lenovo-thinksystem-ne1072t-rackswitch",
          "48个10GbE电口，6个QSFP+口；交换容量1.44Tbps；高度1U",
          "产品指南规格表标题是 NE1072T。端口是48个10GBASE-T和6个QSFP+。交换容量最大1.44Tbps。外形是1U。原摘要里的202瓦是电源模块典型值，没有写成整机功耗。没有抄 NE1032T 或 NE2572。",
          [("接口", "端口", "48个10GBASE-T口，6个QSFP+口"),
           ("性能", "交换容量", "1.44Tbps"), ("结构", "高度", "1U")]),
    miss("NET-04762", "NE1080E", LV, zol("联想 NE1080E"),
         "联想产品指南没有标题正好是 NE1080E 的端口表。没有抄 NE1072T 或 NE2572。"),
    exact("NET-04763", "NE2572", "https://lenovopress.lenovo.com/lp0608-lenovo-thinksystem-ne2572-rackswitch",
          "48个SFP28/SFP+口，6个QSFP28/QSFP+口；交换容量3.6Tbps；高度1U",
          "产品指南规格表标题是 NE2572。端口是48个SFP28/SFP+和6个QSFP28/QSFP+。交换容量最大3.6Tbps。外形是1U。原摘要里的213瓦是电源模块典型值，没有写成整机功耗。分接缆的72口没有写成固定口。没有抄 NE1072T 或 BES-53248。",
          [("接口", "端口", "48个SFP28/SFP+口，6个QSFP28/QSFP+口"),
           ("性能", "交换容量", "3.6Tbps"), ("结构", "高度", "1U")]),
    third("NET-04764", "WP6018", LV, zparam("1136/1135461"), "1个WAN口，1个LAN口",
          "中关村参数页标题是 lenovo WP6018。网络接口是1个WAN口和1个LAN口，没有写速率。300Mbps是无线速率。没有编成交换机口。",
          [("接口", "端口", "1个WAN口，1个LAN口")]),
    third("NET-04765", "AC2200", LK, zparam("1400/1399206"), "2个千兆以太网端口，WAN/LAN自动感应",
          "中关村参数页标题是 LINKSYS AC2200。网络接口是2个千兆以太网端口，WAN和LAN自动感应。没有把它拆成更多口。",
          [("接口", "端口", "2个千兆以太网端口，WAN/LAN自动感应")]),
    miss("NET-04766", "BEFW11S4", LK, zol("领势 BEFW11S4"),
         "中关村用这个型号检索，打开到的参数页标题是天敏S4，不是领势 BEFW11S4。没有写入。"),
    third("NET-04767", "E7350", LK, zparam("1400/1399203"), GIGA,
          f"中关村参数页标题是 LINKSYS E7350。网络接口是{GIGA}。没有抄 E8450 或 E9450。",
          [("接口", "端口", GIGA)]),
    third("NET-04768", "E8450", LK, zparam("1370/1369797"), GIGA,
          f"中关村参数页标题是 LINKSYS E8450。网络接口是{GIGA}。无线速率和 E7350 不同，口数按这一页自己的接口栏写入。",
          [("接口", "端口", GIGA)]),
    third("NET-04769", "E9450", LK, zparam("1370/1369810"), GIGA,
          f"中关村参数页标题是 LINKSYS E9450。网络接口是{GIGA}。没有抄 E7350。",
          [("接口", "端口", GIGA)]),
    miss("NET-04770", "EA7500", LK, zol("领势 EA7500"),
         "中关村没有标题正好是 EA7500 的参数页。没有并进 EA7500S。"),
    miss("NET-04771", "EA7500S", LK, zparam("1370/1369833"),
         "中关村参数页标题是 LINKSYS EA7500S。网络接口是暂无数据，没有从型号猜口数，也没有并进 EA7500。"),
    miss("NET-04772", "EA8100", LK, zparam("1370/1369839"),
         "中关村参数页标题是 LINKSYS EA8100。网络接口是暂无数据，没有写入。"),
    miss("NET-04773", "EA8500", LK, zol("领势 EA8500"),
         "中关村没有标题正好是 EA8500 的参数页。没有抄 EA9500。"),
    miss("NET-04774", "EA9500", LK, zol("领势 EA9500"),
         "中关村用这个型号检索，打开到的参数页标题是三星 GALAXY S4，不是领势 EA9500。没有写入。"),
    sw("NET-04775", "LGS105-CN", "1369/1368874", "5个千兆以太网端口", "10Gbps", "空闲0.42瓦，使用2.01瓦", None,
       "中关村参数页标题是 LINKSYS LGS105-CN。端口描述是5个千兆以太网端口，背板10Gbps。电源功率一栏是0.42瓦和2.01瓦。5V是适配器，没有写成功耗。没有从5猜口数。"),
    sw("NET-04776", "LGS108-CN", "1369/1368873", "8个千兆以太网端口", "16Gbps", "空闲0.997瓦，使用3.355瓦", None,
       "中关村参数页标题是 LINKSYS LGS108-CN。端口描述是8个千兆以太网端口，背板16Gbps。电源功率一栏是0.997瓦和3.355瓦。没有抄 LGS105-CN，也没有抄带 P 的型号。"),
    sw("NET-04777", "LGS108P-CN", "1369/1368734", "8个千兆端口，其中端口1到4为PoE+", "16Gbps",
       "使用50.8瓦，空闲1.71瓦", "专用50瓦，端口1到4",
       "中关村参数页标题是 LINKSYS LGS108P-CN。端口描述是8口交换机，端口1到4为PoE+，专用PoE预算50瓦。背板16Gbps。电源功率一栏写使用50.8瓦、空闲1.71瓦。54伏是适配器。没有抄不带 P 的 LGS108-CN。"),
    sw("NET-04778", "LGS116-CN", "1369/1368872", "16个千兆以太网端口", "32Gbps", "空闲2.36瓦，使用8.01瓦", None,
       "中关村参数页标题是 LINKSYS LGS116-CN。端口描述是16个千兆以太网端口，背板32Gbps。电源功率一栏是2.36瓦和8.01瓦。12伏是适配器。没有抄 LGS108-CN，也没有抄带 P 的型号。"),
    sw("NET-04779", "LGS116P-CN", "1369/1368875", "16个千兆端口，其中端口1到8为PoE+", "32Gbps",
       "最大5.18瓦和13.41瓦", "专用80瓦，端口1到8",
       "中关村参数页标题是 LINKSYS LGS116P-CN。端口描述是16口交换机，端口1到8为PoE+，专用PoE预算80瓦。背板32Gbps。电源功率一栏是5.18瓦和13.41瓦。没有抄 LGS116-CN。"),
    sw("NET-04780", "LGS124-CN", "1369/1368871", "24个千兆以太网端口", "48Gbps", "空闲3.62瓦，使用11.89瓦", None,
       "中关村参数页标题是 LINKSYS LGS124-CN。端口描述是24个千兆以太网端口，背板48Gbps。电源功率一栏是3.62瓦和11.89瓦。交流电压不是整机功耗。没有从24猜口数，也没有抄带 P 的型号。"),
    sw("NET-04781", "LGS124P-CN", "1369/1368870", "24个千兆端口，其中12个PoE+（端口1到6和13到18）", "48Gbps",
       "最大8.69瓦和19.27瓦", "专用120瓦",
       "中关村参数页标题是 LINKSYS LGS124P-CN。端口描述是24口交换机，12个PoE+在端口1到6和13到18，专用PoE预算120瓦。背板48Gbps。电源功率一栏是8.69瓦和19.27瓦。没有抄 LGS124-CN。"),
    miss("NET-04782", "MR6350", LK, zparam("1370/1369817"),
         "中关村参数页标题是 LINKSYS MR6350。网络接口是暂无数据，没有从型号猜口数，也没有抄 MR7350。"),
    third("NET-04783", "MR7350", LK, zparam("1394/1393876"), "1个10/100Mbps WAN口，4个10/100Mbps LAN口",
          "中关村参数页标题是 LINKSYS MR7350。网络接口是1个10/100Mbps WAN和4个10/100Mbps LAN。没有抄 E7350 的千兆口。",
          [("接口", "端口", "1个10/100Mbps WAN口，4个10/100Mbps LAN口")]),
    miss("NET-04784", "MR9600", LK, zol("领势 MR9600"),
         "中关村用这个型号检索，打开到的参数页标题是摩飞MR9600料理机，不是领势 MR9600。没有写入。"),
    third("NET-04785", "MX10600", LK, zparam("1394/1393872"), "1个10/100Mbps WAN口，4个10/100Mbps LAN口",
          "中关村参数页标题是 LINKSYS MX10600。网络接口是1个10/100Mbps WAN和4个10/100Mbps LAN。没有抄 MX4200 的3个LAN。",
          [("接口", "端口", "1个10/100Mbps WAN口，4个10/100Mbps LAN口")]),
    miss("NET-04786", "MX12600（MX4200三只装)", LK, zol("领势 MX12600"),
         "中关村没有标题正好是 MX12600 的参数页。没有把 MX4200 一只的口数乘以3，也没有并进 MX4200。"),
    third("NET-04787", "MX4200", LK, zparam("1394/1393814"), "1个10/100Mbps WAN口，3个10/100Mbps LAN口",
          "中关村参数页标题是 LINKSYS MX4200。网络接口是1个10/100Mbps WAN和3个10/100Mbps LAN。这是一只的口数，没有乘以3。",
          [("接口", "端口", "1个10/100Mbps WAN口，3个10/100Mbps LAN口")]),
    third("NET-04788", "MX5300", LK, zparam("1307/1306820"), "1个10/100Mbps WAN口，4个10/100Mbps LAN口",
          "中关村参数页标题是 Linksys MX5300。网络接口是1个10/100Mbps WAN和4个10/100Mbps LAN。没有抄 MX4200 的3个LAN。",
          [("接口", "端口", "1个10/100Mbps WAN口，4个10/100Mbps LAN口")]),
    third("NET-04789", "MX8400", LK, zparam("1394/1393811"), "1个10/100Mbps WAN口，3个10/100Mbps LAN口",
          "中关村参数页标题是 LINKSYS MX8400。网络接口是1个10/100Mbps WAN和3个10/100Mbps LAN。没有抄 MX5300 的4个LAN。",
          [("接口", "端口", "1个10/100Mbps WAN口，3个10/100Mbps LAN口")]),
    miss("NET-04790", "RE7000", LK, zol("领势 RE7000"),
         "中关村没有标题正好是 RE7000 的参数页。没有把扩展器编成交换机口。"),
    third("NET-04791", "RVS4000", LK, zparam("222/221839"), "1个WAN口，4个LAN口，传输速率10/100/1000Mbps",
          "中关村参数页标题是 LINKSYS RVS4000。广域网接口1个，局域网接口4个，传输速率10/100/1000Mbps。",
          [("接口", "端口", "1个WAN口，4个LAN口，传输速率10/100/1000Mbps")]),
    sw("NET-04792", "SLM2008", "191/190388", "8个10/100/1000Mbps端口", "16Gbps", None, None,
       "中关村参数页标题是 LINKSYS SLM2008。端口描述是8个千兆端口，背板16Gbps。电源功率是暂无数据，没有写功耗。没有从8猜口数，也没有抄 SLM224P。"),
    sw("NET-04793", "SLM224P", "190/189681", "24个10/100Mbps端口，2个10/100/1000Mbps端口", "8.8Gbps", None, None,
       "中关村参数页标题是 LINKSYS SLM224P。端口描述是24个百兆口和2个千兆口，背板8.8Gbps。页面没有写出PoE瓦数。交流电压不是整机功耗。没有从24猜口数。"),
    sw("NET-04794", "SLM248P", "191/190393", "48个10/100Mbps端口，2个10/100/1000Mbps端口", "13.6Gbps", None, None,
       "中关村参数页标题是 LINKSYS SLM248P。端口描述是48个百兆口和2个千兆口，背板13.6Gbps。没有抄 SLM224P，也没有从48猜口数。"),
    miss("NET-04795", "Velop", LK, zol("领势 Velop"),
         "没有打开到 Velop 的系列规格页。没有把某一只的口数写成系列口数。"),
    miss("NET-04796", "WAP11", LK, zol("领势 WAP11"),
         "中关村用这个型号检索，打开到的参数页标题是 ADZ P11 手环，不是领势 WAP11。没有写入。"),
    miss("NET-04797", "WAP51AB", LK, zol("领势 WAP51AB"),
         "中关村没有标题正好是 WAP51AB 的参数页。没有抄 WAP11。"),
]


def check_lists() -> None:
    counts: dict[str, int] = {}
    seen = []
    urls: dict[str, int] = {}
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        seen.append(row["standard_id"])
        urls[row["url"]] = urls.get(row["url"], 0) + 1
        blob = row["basis"] + row.get("summary", "") + " ".join(value for _, _, value in row["fields"])
        if "电源功率没有写" in blob:
            raise RuntimeError(row["standard_id"])
    if seen != TARGET_IDS or len(ROWS) != 50:
        raise RuntimeError((len(ROWS), [a for a, b in zip(seen, TARGET_IDS) if a != b][:6]))
    if counts != {"完全匹配": 8, "三方": 21, "仍未找到": 21}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 66:
        raise RuntimeError(sum(len(row["fields"]) for row in ROWS))
    if any(count >= 30 for count in urls.values()):
        raise RuntimeError(max(urls.values()))


def install_pdfs() -> dict[str, str]:
    saved = {}
    for key, (relative, url) in PDFS.items():
        dests = [ROOT / "data" / "device_specs" / "pdfs" / relative, MAIN_PDF / relative]
        for dest in dests:
            dest.parent.mkdir(parents=True, exist_ok=True)
        target = dests[0]
        if not target.exists() or target.stat().st_size < 1000:
            urllib.request.urlretrieve(url, target)
        if target.read_bytes()[:4] != b"%PDF":
            raise RuntimeError(relative)
        if dests[1].resolve() != target.resolve():
            shutil.copy2(target, dests[1])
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


def device_snapshot(item: NetworkDevice) -> tuple:
    return (
        item.model, item.alias, item.spec_product_id, item.spec_summary, item.spec_match_method,
        item.source_level, item.source_url, item.evidence_file, item.original_price, item.template_id,
        item.rack_units, item.switching_cap_gbps, item.downlink_ports, item.uplink_ports,
        item.is_archived, item.archive_reason,
    )


def apply(db: Session, pdfs: dict[str, str]) -> None:
    check_lists()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46692:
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
    for standard_id in ("NET-04268", "NET-04610", "NET-04614", "NET-04649", "NET-04654", "NET-04655"):
        if one(db, standard_id).spec_product_id:
            raise RuntimeError(standard_id)
    if not one(db, "NET-04728").is_archived:
        raise RuntimeError("archived")
    before = {row.standard_id: device_snapshot(row) for row in db.query(NetworkDevice).all()}
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError(row["standard_id"])
    dump_database()
    new_ids = []
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        relative = pdfs.get(row["pdf"]) if row.get("pdf") else None
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=item.manufacturer, series=item.series, model=item.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["site"], page_url=row["url"], collect_date="2026-12-17",
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"], pdf_filename=relative,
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
        item.evidence_file = relative
        item.spec_summary = row["summary"]
        item.switching_cap_gbps = None
        item.downlink_ports = None
        item.uplink_ports = None
    db.flush()
    written = {row["standard_id"] for row in ROWS if row["fields"]}
    if len(new_ids) != 29 or new_ids[0] <= 46692 or new_ids != list(range(new_ids[0], new_ids[0] + 29)):
        raise RuntimeError(new_ids)
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9]:
            raise RuntimeError(row["standard_id"])
        if item.rack_units != old[10] or item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if not item.spec_product_id or item.spec_product_id <= 46692:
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


def update_excel(pdfs: dict[str, str]) -> None:
    check_lists()
    wb = load_workbook(EXCEL)
    detail, params, pending, third_sheet, alias = wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"], wb["并入别名"]
    if detail.cell(3418, 2).value != "NET-04739" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if detail.cell(3075, 2).value != "NET-04268" or detail.cell(3075, 5).value != "待核":
        raise SystemExit("待核行")
    if [pending.cell(row, 2).value for row in (229, 230, 231)] != ["NET-04649", "NET-04654", "NET-04655"]:
        raise SystemExit("已有待核")
    if pending.max_row != 231 or third_sheet.max_row != 512 or alias.max_row != 38 or params.max_row != 7949:
        raise SystemExit(f"附表边界不对 {pending.max_row} {third_sheet.max_row} {params.max_row}")
    existing = {detail.cell(row, 2).value for row in range(2, START)}
    held = [detail.cell(3075, col).value for col in range(1, 17)]
    for offset, row in enumerate(ROWS):
        if row["standard_id"] in existing:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        relative = pdfs.get(row["pdf"]) if row.get("pdf") else None
        values = [
            "网络", row["standard_id"], row["brand"], row["model"], row["disposition"], row["model"], None,
            row["url"], relative, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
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
            if row["disposition"] == "三方":
                third_row = third_sheet.max_row + 1
                for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], ZOL, row["url"], "低", row["basis"]], 1):
                    _put(third_sheet, third_row, col, value)
    if [detail.cell(3075, col).value for col in range(1, 17)] != held:
        raise SystemExit("待核行被改")
    if detail.cell(3418, 2).value != "NET-04739" or detail.cell(START, 2).value != "NET-04740" or detail.cell(3468, 2).value != "NET-04797":
        raise SystemExit("追加不对")
    if detail.cell(3469, 2).value:
        raise SystemExit("多了一行")
    if pending.max_row != 231 or third_sheet.max_row != 533 or alias.max_row != 38 or params.max_row != 8015:
        raise SystemExit(f"params {params.max_row} third {third_sheet.max_row}")
    detail.auto_filter.ref = "A1:P3468"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third_sheet.auto_filter.ref = f"A1:H{third_sheet.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 8，系列级参数 0，三方 21，仍未找到 21，待核 0，并入别名 0。订货号那一行没有口数的没有写入，96瓦、202瓦和213瓦没有写成整机功耗。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 8, 0, 21, 21, 0, 0)


def main() -> None:
    pdfs = install_pdfs()
    db = SessionLocal()
    try:
        apply(db, pdfs)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    update_excel(pdfs)


if __name__ == "__main__":
    main()
