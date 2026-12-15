"""网络规格补采第二批（2026-12-15）。

先落实负责人已确认的 3Com 决定，再处理 standard_id 大于 NET-00050、
还没有规格页的 50 个。不改价格、original_price、template_id。
不重写已经写入的 4 条，不改已经并入的 2 条，不改 NET-00049。
"""
from __future__ import annotations

import os
import subprocess
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy import text

from app.database import SessionLocal, engine
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct
from app.models.network_pricing import NetworkDevice

ROOT = Path(__file__).resolve().parents[2]
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_网络_20261215.xlsx"
PDF_REL = "网络-3com/c02581576-3c16470b.pdf"
PDF_PATH = ROOT / "data" / "device_specs" / "pdfs" / PDF_REL
DATE = "2026-12-15"
BATCH = "网络规格补采20261215-2"
EOS_URL = "https://support.hpe.com/hpesc/public/api/document/c04786098"
GUIDE_2024_URL = "https://support.hpe.com/hpesc/public/docDisplay?docId=c02581576&docLocale=en_US"
DS_4500 = "https://andovercg.com/datasheets/3com-4500-switch-family.pdf"
GS_5500 = "https://www.andovercg.com/datasheets/3com-5500-getting-started-guide.pdf"
SITE_HPE = "HPE支持中心（3Com手册迁入）"
SITE_4500 = "Andover 转载的 3Com Switch 4500 彩页"
SITE_5500 = "Andover 转载的 3Com Switch 5500 入门指南"

FONT = Font(name="Arial", size=10)
HEADER_FONT = Font(name="Arial", size=10, bold=True, color="FFFFFF")
HEADER_FILL = PatternFill("solid", fgColor="1F4E79")
WRAP = Alignment(wrap_text=True, vertical="top")

UNCHANGED = [
    "NET-00009", "NET-00010", "NET-00016", "NET-00028", "NET-00032", "NET-00049",
]
KEEP_SPEC = ["NET-00001", "NET-00004", "NET-00005", "NET-00006"]
KEEP_ARCHIVED = ["NET-00008", "NET-00034"]

EXPECTED = [
    "NET-00051", "NET-00052", "NET-00053", "NET-00054", "NET-00055",
    "NET-00056", "NET-00057", "NET-00058", "NET-00059", "NET-00060",
    "NET-00061", "NET-00062", "NET-00063", "NET-00064", "NET-00065",
    "NET-00066", "NET-00067", "NET-00068", "NET-00069", "NET-00070",
    "NET-00071", "NET-00072", "NET-00073", "NET-00074", "NET-00075",
    "NET-00076", "NET-00077", "NET-00078", "NET-00079", "NET-00080",
    "NET-00081", "NET-00082", "NET-00083", "NET-00084", "NET-00085",
    "NET-00086", "NET-00087", "NET-00088", "NET-00089", "NET-00090",
    "NET-00091", "NET-00092", "NET-00093", "NET-00094", "NET-00095",
    "NET-00096", "NET-00097", "NET-00098", "NET-00102", "NET-00103",
]

DECISION_BASIS = {
    "NET-00009": "负责人确认保持仍未找到。停售清单写成 2816 和 2824，规格页没印这两个订货号，未抄对不上的彩页。",
    "NET-00010": "负责人确认保持仍未找到。停售清单写成 2816 和 2824，规格页没印这两个订货号，未抄对不上的彩页。",
    "NET-00016": "负责人确认保持仍未找到。安装指南和彩页的背板、带宽对不上，未混用。",
    "NET-00028": "负责人确认保持仍未找到。停售清单的订货号和 2226 Plus 对不上。",
    "NET-00032": "负责人确认保持仍未找到。安装指南和彩页的背板、带宽对不上，未混用。",
}


def _f(*pairs: tuple[str, str], section: str) -> list[dict]:
    return [{"section": section, "name": name, "value": value} for name, value in pairs]


FIELDS_2024 = (
    _f(
        ("产品名称", "3Com Baseline Switch 2024 (3C16471B)"),
        ("端口", "The Switch has 24 (3C16471B) 10/100 Mbps auto-negotiating ports."),
        ("线缆", "Category 5 unshielded or shielded (screened) 100 Ohm TP cable (or Category 3 cable for a 10 Mbps connection). The maximum length of cable for each connection is 100m (328ft)."),
        section="端口",
    )
    + _f(
        ("Width", "440 mm (17.3 in.)"),
        ("Depth", "173 mm (6.8 in.)"),
        ("Height", "44 mm (1.7 in.) or 1U"),
        ("机架高度", "The Switch is 1U high and will fit a standard 19-inch rack."),
        ("Weight", "2.6 kg (5.8 lb)"),
        ("Mounting", "Free standing, or 19 in. rack mounted using the mounting kit supplied"),
        section="外形",
    )
    + _f(
        ("Power Inlet", "IEC 320"),
        ("AC Line Frequency", "50/60 Hz"),
        ("Input Voltage", "100–240 VAC"),
        ("Current Rating", "1 Amp (maximum)"),
        ("Maximum Power Consumption", "3C16471B: 20 VA"),
        ("Maximum Power Dissipation", "3C16471B: 68 BTU/hr"),
        section="电气",
    )
    + _f(
        ("Operating Temperature", "0–40 °C (32–104 °F)"),
        ("Humidity", "10–95% (non-condensing)"),
        section="环境",
    )
    + _f(
        ("Functional", "ISO 8802-3, IEEE 802.3 (Ethernet), IEEE 802.3u (Fast Ethernet), IEEE 802.3x (Flow Control), IEEE 802.3d (Bridging)"),
        ("Safety", "UL 60950-1, EN60950-1, CSA 22.2 No. 60950-1, IEC 60950-1"),
        ("EMC Emissions", "EN 55022 Class A, FCC Part 15 Subpart B Class A, ICES-003 Class A, VCCI Class A, AS/NZS CISPR 22 Class A"),
        ("Immunity", "EN 55024"),
        section="标准",
    )
)

HEIGHT_4500 = _f(
    ("Height", "43.6 mm (1.7 in or 1 RU)"),
    ("机架高度", "Height: 43.6 mm (1.7 in or 1 RU)。4500 10/100 家族规格写明，除非另有说明，本节适用于该家族全部型号。"),
    section="外形",
)


def ports_4500(name: str, ports: str) -> list[dict]:
    return _f(("产品名称", name), ("端口", ports), section="端口") + HEIGHT_4500


WRITES = {
    "NET-00051": {
        "fields": ports_4500(
            "3Com Switch 4500 26-Port (3CR17561-91)",
            "24 auto-negotiating 10BASE-T/100BASE-TX ports configured as auto MDI/MDIX; 2 dual-personality Gigabit port pairs, configurable as 10BASE-T/100BASE-TX/1000BASE-T or SFP",
        ),
        "page_url": DS_4500,
        "site": SITE_4500,
        "downlink": "24 10/100 auto MDI/MDIX; 2 dual-personality Gigabit pairs",
        "rack_units": 1,
        "is_poe": False,
        "summary": "26 口非 PoE：24 个 10/100，2 对双介质千兆口；高 1 RU",
        "basis": "经销商转载的 3Com 彩页订货表写 3CR17561-91 为 Switch 4500 26-Port。端口只抄 26-port non-PWR 那一节。重量、深度和功耗与入门指南数字不一致，未写。交换容量写的是 max，未收成已配置值。PDF 下载未完成，只存链接。",
    },
    "NET-00071": {
        "fields": ports_4500(
            "3Com Switch 4500 50-Port (3CR17562-91)",
            "48 auto-negotiating 10BASE-T/100BASE-TX ports configured as auto MDI/MDIX; 2 dual-personality Gigabit SFP port pairs. Units ship with two 1000BASE-T SFPs",
        ),
        "page_url": DS_4500,
        "site": SITE_4500,
        "downlink": "48 10/100 auto MDI/MDIX; 2 dual-personality Gigabit SFP pairs",
        "rack_units": 1,
        "is_poe": False,
        "summary": "50 口非 PoE：48 个 10/100，2 对千兆 SFP；高 1 RU",
        "basis": "订货表写 3CR17562-91 为 Switch 4500 50-Port。50 口那一节里的 PoE 原文只给 PWR model，没有抄到这台非 PoE。未写 max 交换容量。PDF 下载未完成，只存链接。",
    },
    "NET-00072": {
        "fields": ports_4500(
            "3Com Switch 4500 PWR 26-Port (3CR17571-91)",
            "24 auto-negotiating 10BASE-T/100BASE-TX ports configured as auto MDI/MDIX; IEEE 802.3af in-line power; 2 dual-personality Gigabit SFP port pairs. Unit ships with two 1000BASE-T SFPs",
        ),
        "page_url": DS_4500,
        "site": SITE_4500,
        "downlink": "24 10/100 802.3af; 2 dual-personality Gigabit SFP pairs",
        "rack_units": 1,
        "is_poe": True,
        "summary": "PWR 26 口：24 个 10/100 支持 802.3af，2 对千兆 SFP；高 1 RU",
        "basis": "订货表写 3CR17571-91 为 Switch 4500 PWR 26-Port。只抄 26-port PWR 那一节。PoE 预算 300 W 是 max，没有收成已配置功率。PDF 下载未完成，只存链接。",
    },
    "NET-00073": {
        "fields": ports_4500(
            "3Com Switch 4500 PWR 50-Port (3CR17572-91)",
            "48 auto-negotiating 10BASE-T/100BASE-TX ports configured as auto MDI/MDIX; IEEE 802.3af in-line power; 2 dual-personality Gigabit SFP port pairs. Units ship with two 1000BASE-T SFPs",
        ),
        "page_url": DS_4500,
        "site": SITE_4500,
        "downlink": "48 10/100 802.3af; 2 dual-personality Gigabit SFP pairs",
        "rack_units": 1,
        "is_poe": True,
        "summary": "PWR 50 口：48 个 10/100 支持 802.3af，2 对千兆 SFP；高 1 RU",
        "basis": "订货表写 3CR17572-91 为 Switch 4500 PWR 50-Port。只抄 50 口 PWR 的端口描述，没有抄 26 口。PoE 预算未收成已配置功率。PDF 下载未完成，只存链接。",
    },
    "NET-00074": {
        "fields": _f(
            ("产品名称", "Switch 5500-SI 28-Port (3CR17151-91)"),
            ("端口", "24 10BASE-T/100BASE-TX ports; 4 1000BASE-X SFP ports; 1 RJ-45 console port; 1 -48V DC RPS input"),
            ("机架高度", "The Switch 5500 is 1U high and will fit in most standard 19-inch racks."),
            section="端口",
        ),
        "page_url": GS_5500,
        "site": SITE_5500,
        "downlink": "24 10/100; 4 1000BASE-X SFP",
        "rack_units": 1,
        "is_poe": False,
        "summary": "5500-SI 28 口：24 个 10/100，4 个千兆 SFP；高 1U",
        "basis": "入门指南订货表写 3CR17151-91 为 Switch 5500-SI 28-Port。端口只抄 Table 3 里 SI 28 那一行。附录的重量和 80 watts maximum 没有按 SI 与 EI 分开，未写。PDF 下载未完成，只存链接。",
    },
    "NET-00075": {
        "fields": _f(
            ("产品名称", "Switch 5500-SI 52-Port (3CR17152-91)"),
            ("端口", "48 10BASE-T/100BASE-TX ports; 4 1000BASE-X SFP ports; 1 RJ-45 console port; 1 -48V DC RPS input"),
            ("机架高度", "The Switch 5500 is 1U high and will fit in most standard 19-inch racks."),
            section="端口",
        ),
        "page_url": GS_5500,
        "site": SITE_5500,
        "downlink": "48 10/100; 4 1000BASE-X SFP",
        "rack_units": 1,
        "is_poe": False,
        "summary": "5500-SI 52 口：48 个 10/100，4 个千兆 SFP；高 1U",
        "basis": "订货表写 3CR17152-91 为 Switch 5500-SI 52-Port。端口只抄 Table 3 里 SI 52 那一行，没有抄 28 口。未按未分开的附录抄重量。PDF 下载未完成，只存链接。",
    },
    "NET-00076": {
        "fields": _f(
            ("产品名称", "Switch 5500-EI 28-Port (3CR17161-91)"),
            ("端口", "24 10BASE-T/100BASE-TX ports; 4 1000BASE-X SFP ports; 1 RJ-45 console port; 1 -48V DC RPS input"),
            ("机架高度", "The Switch 5500 is 1U high and will fit in most standard 19-inch racks."),
            section="端口",
        ),
        "page_url": GS_5500,
        "site": SITE_5500,
        "downlink": "24 10/100; 4 1000BASE-X SFP",
        "rack_units": 1,
        "is_poe": False,
        "summary": "5500-EI 28 口：24 个 10/100，4 个千兆 SFP；高 1U",
        "basis": "订货表写 3CR17161-91 为 Switch 5500-EI 28-Port。端口只抄 Table 3 里 EI 28 那一行。附录没有把 SI 和 EI 的重量分开，未写。PDF 下载未完成，只存链接。",
    },
    "NET-00077": {
        "fields": _f(
            ("产品名称", "Switch 5500-EI 52-Port (3CR17162-91)"),
            ("端口", "48 10BASE-T/100BASE-TX ports; 4 1000BASE-X SFP ports; 1 RJ-45 console port; 1 -48V DC RPS input"),
            ("机架高度", "The Switch 5500 is 1U high and will fit in most standard 19-inch racks."),
            section="端口",
        ),
        "page_url": GS_5500,
        "site": SITE_5500,
        "downlink": "48 10/100; 4 1000BASE-X SFP",
        "rack_units": 1,
        "is_poe": False,
        "summary": "5500-EI 52 口：48 个 10/100，4 个千兆 SFP；高 1U",
        "basis": "订货表写 3CR17162-91 为 Switch 5500-EI 52-Port。端口只抄 Table 3 里 EI 52 那一行。PDF 下载未完成，只存链接。",
    },
    "NET-00078": {
        "fields": (
            _f(
                ("产品名称", "Switch 5500G-EI 24-Port (3CR17250-91)"),
                ("订货组成", "Includes 3CR17254-91 (chassis) and 3C17266 (power supply)"),
                ("端口", "Table 3 row Switch 5500G-EI 24 Port: 10/100 column empty; next column 24; PoE column 24* (depending on power supply fitted); 4 combo 1000BASE-X SFP; 2 stacking ports; 1 RJ-45 console; 1 -48V DC RPS input; 1 module slot"),
                ("机架高度", "The Switch 5500 is 1U high and will fit in most standard 19-inch racks."),
                section="端口",
            )
            + _f(
                ("Physical Dimensions", "Height: 43.6 mm (1.7 in.) x Width: 440 mm (17.32 in.) x Depth: 420 mm (16.54 in.). Weight: 8.4 kg"),
                ("Power Consumption", "170 watts maximum"),
                section="外形",
            )
        ),
        "page_url": GS_5500,
        "site": SITE_5500,
        "downlink": "24-Port; 4 combo SFP; 2 stacking; PoE depends on fitted PSU",
        "rack_units": 1,
        "is_poe": False,
        "summary": "5500G-EI 24 口，附机箱 3CR17254-91 和电源 3C17266；高 1U；8.4 kg",
        "basis": "订货表写 3CR17250-91 为 Switch 5500G-EI 24-Port，并写明附带 3C17266，不是 PoE 电源 3C17264。外形和 170 watts maximum 只抄附录里 Switch 5500G-EI (24 Port) 那一节，maximum 没有收成已配置功率。PDF 下载未完成，只存链接。",
    },
}

MERGES = {
    "NET-00057": {
        "base_id": "NET-00038",
        "base_model": "3C17206",
        "reason": "并入 3C17206（NET-00038）。停售清单写 3C17206 为 SuperStack 3 Switch 4400 SE 24-port，库内已有这条订货号。规格没有抄到基型号上。",
    },
    "NET-00059": {
        "base_id": "NET-00044",
        "base_model": "3C17700",
        "reason": "并入 3C17700（NET-00044）。停售清单写 3C17700 为 SuperStack 3 Switch 4900 12-port，库内已有这条订货号。规格没有抄到基型号上。",
    },
    "NET-00060": {
        "base_id": "NET-00046",
        "base_model": "3C17702",
        "reason": "并入 3C17702（NET-00046）。停售清单写 3C17702 为 SuperStack 3 Switch 4900SX 12-port，库内已有这条订货号。规格没有抄到基型号上。",
    },
    "NET-00066": {
        "base_id": "NET-00047",
        "base_model": "3C17707",
        "reason": "并入 3C17707（NET-00047）。停售清单写 3C17707 为 3Com Switch 4070，库内已有这条订货号。规格没有抄到基型号上。",
    },
    "NET-00067": {
        "base_id": "NET-00036",
        "base_model": "3C17203",
        "reason": "并入 3C17203（NET-00036）。停售清单写 3C17203 为 SuperStack 3 Switch 4400 24-port，库内已有这条订货号。规格没有抄到基型号上。",
    },
    "NET-00068": {
        "base_id": "NET-00037",
        "base_model": "3C17204",
        "reason": "并入 3C17204（NET-00037）。停售清单写 3C17204 为 SuperStack 3 Switch 4400 48-port，库内已有这条订货号。规格没有抄到基型号上。",
    },
    "NET-00070": {
        "base_id": "NET-00051",
        "base_model": "3CR17561-91",
        "reason": "并入 3CR17561-91（NET-00051）。彩页订货表写 3CR17561-91 为 Switch 4500 26-Port，库内已有这条订货号。规格没有从本行抄到基型号上。",
    },
}

PENDING = {
    "NET-00052": "库内写成 SuperStack 3 Switch 3800(3C17400)。停售清单写 3C17400 为 SuperStack 3 Switch 3824，不是 3800。名称和订货号对不上，不并入 NET-00043，不改名，不写。",
    "NET-00053": "库内写成 SuperStack 3 Switch 3800(3C17401)。停售清单写 3C17401 为 SuperStack 3 Switch 3812，不是 3800。不改名，不写。",
    "NET-00054": "库内写成 Switch 4226(3C17300A)。停售清单写 3C17300A 为 Switch 4200 26-Port，不带 A 的 3C17300 才是 4226T。A 后缀不是写法偏差，不改名，不写。",
    "NET-00055": "库内写成 Switch 4228(3C17304A)。停售清单写 3C17304A 为 Switch 4200 28-Port，不带 A 的 3C17304 才是 4228G。不改名，不写。",
    "NET-00056": "库内写成 Switch 4250(3C17302A)。停售清单写 3C17302A 为 Switch 4200 50-Port，不带 A 的 3C17302 才是 4250T。不改名，不写。",
    "NET-00058": "库内写成 Switch 4400(3C17210)。停售清单写 3C17210 为 Switch 4400 FX，名称少了 FX。没有该型号自己的规格表，不把其他 4400 的规格抄过来。",
    "NET-00069": "库内写成 Switch 4400(3C17205)。停售清单写 3C17205 为 Switch 4400 PWR，名称少了 PWR。不把非 PWR 的 4400 规格抄过来。",
    "NET-00079": "与仍待核的 NET-00049 是同一个订货号 3CR17251-91。入门指南订货表写 48 口，图注又写成 24 口。不并入 NET-00049，不改它的别名，不写。",
    "NET-00081": "库内订货号是 3CRWE60092A-A1。停售清单有 3CRWE60092A 和 3CRWE60092A-E1，没有 -A1。后缀对不上，不写。",
    "NET-00094": "A10 繁体彩页里能看到相近的 Thunder 旧型号，但列对不齐；现行英文彩页没有 Thunder 1030S。数字不能确定，不写。",
    "NET-00095": "官网新闻稿写过 Thunder 1040 的 15 Gbps 和 1 RU，繁体彩页的列又对不齐，两套数字不能混用。不写。",
    "NET-00096": "现行英文 Thunder ADC 彩页没有 Thunder 3030S。繁体彩页列对不齐，不写。",
    "NET-00097": "现行英文彩页没有 Thunder 3040。繁体彩页能看到名称，列对不齐，不写。",
    "NET-00098": "现行英文彩页没有 Thunder 3230。没有对得上的单列规格，不写。",
    "NET-00102": "现行英文彩页没有 Thunder 3430。没有对得上的单列规格，不写。",
    "NET-00103": "现行英文彩页没有 Thunder 4430。没有对得上的单列规格，不写。",
}

PENDING_URLS = {
    "NET-00052": EOS_URL,
    "NET-00053": EOS_URL,
    "NET-00054": EOS_URL,
    "NET-00055": EOS_URL,
    "NET-00056": EOS_URL,
    "NET-00058": EOS_URL,
    "NET-00069": EOS_URL,
    "NET-00079": GS_5500,
    "NET-00081": EOS_URL,
    "NET-00094": "https://www.a10networks.com/wp-content/uploads/A10-DS-Thunder-ADC-TW.pdf",
    "NET-00095": "https://www.a10networks.com/news/press-releases/a10-expands-thunder-portfolio-with-low-latency-solution-for-financial-applications-and-entry-level-application-delivery-controllers/",
    "NET-00096": "https://www.a10networks.com/wp-content/uploads/A10-DS-Thunder-ADC.pdf",
    "NET-00097": "https://www.a10networks.com/wp-content/uploads/A10-DS-Thunder-ADC-TW.pdf",
    "NET-00098": "https://www.a10networks.com/wp-content/uploads/A10-DS-Thunder-ADC.pdf",
    "NET-00102": "https://www.a10networks.com/wp-content/uploads/A10-DS-Thunder-ADC.pdf",
    "NET-00103": "https://www.a10networks.com/wp-content/uploads/A10-DS-Thunder-ADC.pdf",
}

NOT_FOUND = {
    "NET-00061": "停售清单写 3CR17500-91 为 SuperStack 3 Switch 3226。只有名称，没有规格表。",
    "NET-00062": "停售清单写 3CR17501-91 为 SuperStack 3 Switch 3250。只有名称，没有规格表。",
    "NET-00063": "停售清单写 3C16476CS 为 Baseline Switch 2250 Plus。这一行已是基型号，别名里已有 3C16476CS。没有该型号自己的规格表。",
    "NET-00064": "停售清单写 3C17708 为 3Com Switch 4050。只有名称，没有规格表。",
    "NET-00065": "停售清单写 3C17709 为 3Com Switch 4060。只有名称，没有规格表。",
    "NET-00080": "没有查到 3CFSU08 的官网或三方规格页。",
    "NET-00082": "停售清单写 3CRWE725075A 为 3Com AP7250。只有名称，没有规格表。",
    "NET-00083": "停售清单写 3CRWE825075A 为 3Com AP8250。只有名称，没有规格表。",
    "NET-00084": "停售清单写 3CRWE875075A 为 3Com AP8750。只有名称，没有规格表。",
    "NET-00085": "停售清单写 3CRWE454A72 为 OfficeConnect Wireless 11a/b/g Access Point。只有名称，没有规格表。",
    "NET-00086": "停售清单写 3CRWE454G72 为 OfficeConnect Wireless 11g Access Point。只有名称，没有规格表。",
    "NET-00087": "没有查到把 AX-1000 写成独立型号列的规格页。",
    "NET-00088": "没有查到把 AX-2000 写成独立型号列的规格页。",
    "NET-00089": "没有查到把 AX-2100 写成独立型号列的规格页。",
    "NET-00090": "没有查到把 AX-2200 写成独立型号列的规格页。",
    "NET-00091": "没有查到把 AX-3100 写成独立型号列的规格页。",
    "NET-00092": "安装文档里的 AX 3200-12 不是 AX-3200。没有该型号自己的规格列。",
    "NET-00093": "没有查到把 AX-5200 写成独立型号列的规格页。",
}


def snapshot(db, standard_id: str) -> tuple:
    device = db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one()
    return (
        device.model,
        device.alias or "",
        bool(device.is_archived),
        device.spec_product_id,
        device.template_id,
        device.original_price,
        device.downlink_ports or "",
        device.rack_units,
        device.archive_reason or "",
    )


def append_alias(current: str | None, extra: str) -> str:
    parts: list[str] = []
    for piece in (current or "").replace("；", ";").split(";"):
        text_piece = piece.strip()
        if text_piece and text_piece not in parts:
            parts.append(text_piece)
    if extra not in parts:
        parts.append(extra)
    return "; ".join(parts)


def dump_database() -> Path:
    dest_dir = ROOT / "backups"
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / f"device_inventory_ai_quote_test_before_spec_backfill_{datetime.now():%Y%m%d_%H%M%S}.dump"
    env = os.environ.copy()
    if engine.url.password:
        env["PGPASSWORD"] = engine.url.password
    subprocess.run(
        [
            "pg_dump", "-Fc",
            "-h", engine.url.host or "localhost",
            "-p", str(engine.url.port or 5432),
            "-U", engine.url.username or "device_inventory_user",
            "-d", engine.url.database or "device_inventory_ai_quote_test",
            "-f", str(dest),
        ],
        check=True,
        env=env,
    )
    print("backup", dest)
    return dest


def load_targets(db):
    rows = db.execute(text("""
        SELECT n.standard_id, n.manufacturer, n.model, n.template_id, n.original_price
        FROM network_device n
        LEFT JOIN device_spec_product p ON p.id = n.spec_product_id
        WHERE n.standard_id > 'NET-00050'
          AND COALESCE(n.is_archived, false) = false
          AND (
            n.spec_product_id IS NULL
            OR COALESCE(p.field_count, 0) = 0
            OR NOT EXISTS (SELECT 1 FROM device_spec_field f WHERE f.product_id = n.spec_product_id)
          )
        ORDER BY n.standard_id ASC
        LIMIT 50
    """)).mappings().all()
    ids = [row["standard_id"] for row in rows]
    if ids != EXPECTED:
        raise SystemExit(f"下一批 50 个已变化，停止。当前: {ids}")
    return rows


def verify_2024_pdf() -> None:
    if not PDF_PATH.exists() or PDF_PATH.read_bytes()[:5] != b"%PDF-":
        raise SystemExit(f"缺少已保存的手册 {PDF_PATH}")
    text_out = subprocess.run(
        ["pdftotext", "-layout", str(PDF_PATH), "-"],
        check=True, capture_output=True, text=True,
    ).stdout
    if "3C16471B: 20 VA" not in text_out or "3C16471B: 68 BTU/hr" not in text_out:
        raise SystemExit("手册里没有 3C16471B 的 20 VA / 68 BTU/hr")
    if "The Switch has 16 (3C16470B) or 24 (3C16471B)" not in text_out:
        raise SystemExit("手册里没有按订货号分开的端口句")


def write_fields(db, device: NetworkDevice, fields: list[dict], *, page_url: str, site: str,
                 channel_type: str, channel_note: str, method: str, source_level: str,
                 pdf_rel: str, downlink: str, rack_units: int, is_poe: bool, basis: str,
                 summary: str) -> int:
    if device.spec_product_id:
        raise RuntimeError(f"{device.standard_id} 已有规格产品")
    spec = DeviceSpecProduct(
        batch=BATCH,
        manufacturer=device.manufacturer,
        series=device.series,
        model=device.model,
        device_category="网络",
        collection_result="已提取",
        field_count=0,
    )
    db.add(spec)
    db.flush()
    for index, field in enumerate(fields):
        db.add(DeviceSpecField(
            product_id=spec.id,
            section=field["section"],
            field_name=field["name"],
            field_value=field["value"],
            sort_order=index,
        ))
    spec.site = site
    spec.page_url = page_url
    spec.collect_date = DATE
    spec.channel_type = channel_type
    spec.channel_note = channel_note
    spec.remark = basis
    spec.pdf_filename = pdf_rel or None
    spec.field_count = len(fields)
    device.spec_product_id = spec.id
    device.spec_match_method = method
    device.source_url = page_url
    device.source_level = source_level
    device.evidence_file = pdf_rel or None
    device.downlink_ports = downlink
    device.rack_units = rack_units
    device.is_poe = is_poe
    device.spec_summary = summary
    return len(fields)


def apply(db) -> tuple[dict, list[dict]]:
    verify_2024_pdf()
    targets = load_targets(db)
    frozen = {
        row["standard_id"]: (row["template_id"], row["original_price"])
        for row in targets
    }
    decision_ids = ["NET-00005", "NET-00012", "NET-00026", "NET-00027", *UNCHANGED, *KEEP_SPEC, *KEEP_ARCHIVED]
    for spec in MERGES.values():
        decision_ids.append(spec["base_id"])
    before = {sid: snapshot(db, sid) for sid in dict.fromkeys(decision_ids)}
    base_five = db.query(NetworkDevice).filter(NetworkDevice.standard_id == "NET-00005").one()
    if base_five.model != "3C16470B" or base_five.spec_product_id != before["NET-00005"][3]:
        raise RuntimeError("NET-00005 已变化")
    field_count = db.execute(
        text("SELECT COUNT(*) FROM device_spec_field WHERE product_id = :pid"),
        {"pid": base_five.spec_product_id},
    ).scalar()
    if field_count != 21:
        raise RuntimeError(f"NET-00005 字段数是 {field_count}，不重写")
    row_27 = db.query(NetworkDevice).filter(NetworkDevice.standard_id == "NET-00027").one()
    if row_27.model != "Baseline 2024(3C16471)":
        raise RuntimeError("NET-00027 型号已变化")
    frozen["NET-00005"] = (base_five.template_id, base_five.original_price)
    frozen["NET-00012"] = (before["NET-00012"][4], before["NET-00012"][5])
    frozen["NET-00026"] = (before["NET-00026"][4], before["NET-00026"][5])
    frozen["NET-00027"] = (row_27.template_id, row_27.original_price)
    for sid in UNCHANGED + KEEP_SPEC + KEEP_ARCHIVED:
        frozen[sid] = (before[sid][4], before[sid][5])
    for spec in MERGES.values():
        frozen[spec["base_id"]] = (before[spec["base_id"]][4], before[spec["base_id"]][5])

    dump_database()

    base_five.alias = append_alias(base_five.alias, "Baseline 2016(3C16470)")
    row_26 = db.query(NetworkDevice).filter(NetworkDevice.standard_id == "NET-00026").one()
    row_26.is_archived = True
    row_26.archive_reason = "并入 3C16470B（NET-00005）。负责人确认 Baseline 2016(3C16470) 与库内 3C16470B 是同一本手册上的 2016，不另建第二条 3C16470B。规格没有重写。"

    original_27 = row_27.model
    row_27.model = "3C16471B"
    row_27.alias = append_alias(row_27.alias, original_27)
    count_27 = write_fields(
        db, row_27, FIELDS_2024,
        page_url=GUIDE_2024_URL,
        site=SITE_HPE,
        channel_type="官网",
        channel_note="官网 写法偏差改名",
        method="官网用户手册/写法偏差改名",
        source_level="A",
        pdf_rel=PDF_REL,
        downlink="24 10/100 Mbps auto-negotiating ports",
        rack_units=1,
        is_poe=False,
        basis="负责人确认 Baseline 2024(3C16471) 的官方订货号是 3C16471B。只写手册里 3C16471B 的 24 口、20 VA 和 68 BTU/hr。没有抄 3C16470B 的 15 VA 和 52 BTU/hr，也没有抄不带 B 的 3C16471。",
        summary="Baseline Switch 2024，24 个 10/100 口；高 1U；2.6 kg；功耗 20 VA",
    )

    row_12 = db.query(NetworkDevice).filter(NetworkDevice.standard_id == "NET-00012").one()
    row_12.is_archived = True
    row_12.archive_reason = "负责人确认软删除。停售清单写 3C16791B 是 OfficeConnect Dual Speed Switch 8。带规格的经销商页是不带 B 的 3C16791（Dual Speed Switch 8 Plus）。未把 Plus 的规格写入。"

    decisions = {
        "NET-00009": {"disposition": "仍未找到", "basis": DECISION_BASIS["NET-00009"], "miss_reason": "负责人确认不写入"},
        "NET-00010": {"disposition": "仍未找到", "basis": DECISION_BASIS["NET-00010"], "miss_reason": "负责人确认不写入"},
        "NET-00012": {
            "disposition": "删除",
            "basis": row_12.archive_reason,
            "archive_reason": row_12.archive_reason,
            "manufacturer": row_12.manufacturer,
            "model": row_12.model,
        },
        "NET-00016": {"disposition": "仍未找到", "basis": DECISION_BASIS["NET-00016"], "miss_reason": "负责人确认不写入"},
        "NET-00026": {
            "disposition": "并入别名",
            "basis": row_26.archive_reason,
            "archive_reason": row_26.archive_reason,
            "alias_written": base_five.alias,
            "summary": "并入 3C16470B（NET-00005）",
            "new_model": row_26.model,
            "page_url": GUIDE_2024_URL,
            "source_kind": "官网",
            "source_name": SITE_HPE,
            "confidence": "高",
        },
        "NET-00027": {
            "disposition": "写法偏差改名",
            "new_model": "3C16471B",
            "alias_written": row_27.alias,
            "page_url": GUIDE_2024_URL,
            "pdf_filename": PDF_REL,
            "field_count": count_27,
            "summary": "Baseline Switch 2024，24 个 10/100 口；高 1U；2.6 kg；功耗 20 VA",
            "basis": "负责人确认改为 3C16471B，原型号追加别名。只写手册中 2024 / 3C16471B 的字段，功耗是 20 VA、68 BTU/hr。",
            "confidence": "高",
            "source_kind": "官网",
            "source_name": SITE_HPE,
            "fields": FIELDS_2024,
            "model": original_27,
            "manufacturer": row_27.manufacturer,
        },
        "NET-00028": {"disposition": "仍未找到", "basis": DECISION_BASIS["NET-00028"], "miss_reason": "负责人确认不写入"},
        "NET-00032": {"disposition": "仍未找到", "basis": DECISION_BASIS["NET-00032"], "miss_reason": "负责人确认不写入"},
    }

    results: list[dict] = []
    by_id = {row["standard_id"]: row for row in targets}
    for sid in EXPECTED:
        row = by_id[sid]
        device = db.query(NetworkDevice).filter(NetworkDevice.standard_id == sid).one()
        if device.model != row["model"]:
            raise RuntimeError(f"{sid} 型号已变化")
        record = {
            "standard_id": sid,
            "manufacturer": device.manufacturer,
            "model": row["model"],
            "disposition": "仍未找到",
            "new_model": device.model,
            "alias_written": "",
            "page_url": EOS_URL,
            "pdf_filename": "",
            "field_count": 0,
            "summary": "",
            "basis": "",
            "confidence": "",
            "source_kind": "",
            "source_name": "",
            "miss_reason": "",
            "fields": [],
            "archive_reason": "",
            "base_model": "",
            "base_id": "",
        }
        if sid in WRITES:
            item = WRITES[sid]
            count = write_fields(
                db, device, item["fields"],
                page_url=item["page_url"],
                site=item["site"],
                channel_type="三方",
                channel_note="三方 低置信 经销商转载",
                method="三方彩页/订货号匹配",
                source_level="C",
                pdf_rel="",
                downlink=item["downlink"],
                rack_units=item["rack_units"],
                is_poe=item["is_poe"],
                basis=item["basis"],
                summary=item["summary"],
            )
            record.update({
                "disposition": "三方",
                "page_url": item["page_url"],
                "field_count": count,
                "summary": item["summary"],
                "basis": item["basis"],
                "confidence": "低",
                "source_kind": "三方",
                "source_name": item["site"],
                "fields": item["fields"],
            })
        elif sid in MERGES:
            spec = MERGES[sid]
            base = db.query(NetworkDevice).filter(NetworkDevice.standard_id == spec["base_id"]).one()
            if base.model != spec["base_model"]:
                raise RuntimeError(f"基型号已变化: {base.standard_id} {base.model}")
            if base.is_archived:
                raise RuntimeError(f"基型号已归档: {base.standard_id}")
            base.alias = append_alias(base.alias, device.model)
            device.is_archived = True
            device.archive_reason = spec["reason"]
            record.update({
                "disposition": "并入别名",
                "alias_written": base.alias,
                "basis": spec["reason"],
                "confidence": "高",
                "source_kind": "官网",
                "source_name": "HPE 3Com 停售清单",
                "page_url": EOS_URL,
                "archive_reason": spec["reason"],
                "summary": f"并入 {base.model}（{base.standard_id}）",
                "base_model": base.model,
                "base_id": base.standard_id,
            })
        elif sid in PENDING:
            record.update({
                "disposition": "待核",
                "basis": PENDING[sid],
                "page_url": PENDING_URLS[sid],
                "confidence": "低",
                "miss_reason": "有相近资料，但不能确认可写入的规格",
            })
        else:
            record.update({
                "basis": f"仍未找到。{NOT_FOUND[sid]} 查过：{EOS_URL}",
                "miss_reason": "官网和三方库都没有该型号的规格",
                "page_url": EOS_URL,
            })
        results.append(record)

    for sid, (template_id, original_price) in frozen.items():
        device = db.query(NetworkDevice).filter(NetworkDevice.standard_id == sid).one()
        if device.template_id != template_id or device.original_price != original_price:
            raise RuntimeError(f"{sid} 价格或模板被改动")
    after_five = snapshot(db, "NET-00005")
    if after_five[0] != "3C16470B" or after_five[3] != before["NET-00005"][3]:
        raise RuntimeError("NET-00005 的型号或规格被改动")
    if after_five[1] != "Baseline 2016(3C16470)":
        raise RuntimeError(f"NET-00005 别名异常: {after_five[1]}")
    later_count = db.execute(
        text("SELECT COUNT(*) FROM device_spec_field WHERE product_id = :pid"),
        {"pid": after_five[3]},
    ).scalar()
    if later_count != 21:
        raise RuntimeError("NET-00005 的规格字段被改动")
    for sid in UNCHANGED:
        if snapshot(db, sid) != before[sid]:
            raise RuntimeError(f"{sid} 不应改库")
    for sid in ("NET-00001", "NET-00004", "NET-00006"):
        if snapshot(db, sid) != before[sid]:
            raise RuntimeError(f"{sid} 已写入规格被改动")
    for sid in KEEP_ARCHIVED:
        if snapshot(db, sid) != before[sid]:
            raise RuntimeError(f"{sid} 已并入行被改动")
    if not str(row_12.archive_reason).startswith("负责人确认软删除"):
        raise RuntimeError("软删除原因未按要求开头")
    if str(row_26.archive_reason).startswith("负责人确认软删除"):
        raise RuntimeError("并入被写成了软删除")
    db.commit()
    return decisions, results


def _cell(ws, row, col, value, header=False):
    cell = ws.cell(row, col, value)
    cell.font = HEADER_FONT if header else FONT
    cell.alignment = WRAP
    if header:
        cell.fill = HEADER_FILL
    return cell


def _append_row(ws, values: list) -> int:
    row = ws.max_row + 1
    for col, value in enumerate(values, 1):
        _cell(ws, row, col, value)
    return row


def update_excel(decisions: dict, rows: list[dict]) -> None:
    wb = load_workbook(EXCEL)
    detail = wb["明细"]
    if detail.max_row != 51:
        raise SystemExit(f"明细不是上一批的 51 行，停止。当前 {detail.max_row}")
    for excel_row in range(2, 52):
        sid = detail.cell(excel_row, 2).value
        if sid not in decisions:
            continue
        item = decisions[sid]
        detail.cell(excel_row, 5, item["disposition"]).font = FONT
        if item.get("new_model"):
            detail.cell(excel_row, 6, item["new_model"]).font = FONT
        if item.get("alias_written"):
            detail.cell(excel_row, 7, item["alias_written"]).font = FONT
        if item.get("page_url"):
            detail.cell(excel_row, 8, item["page_url"]).font = FONT
        if item.get("pdf_filename"):
            detail.cell(excel_row, 9, item["pdf_filename"]).font = FONT
        if item.get("field_count"):
            detail.cell(excel_row, 10, item["field_count"]).font = FONT
        if item.get("summary"):
            detail.cell(excel_row, 11, item["summary"]).font = FONT
        detail.cell(excel_row, 12, item["basis"]).font = FONT
        detail.cell(excel_row, 13, item.get("confidence", "")).font = FONT
        detail.cell(excel_row, 14, item.get("source_kind", "")).font = FONT
        detail.cell(excel_row, 15, item.get("source_name", "")).font = FONT
        detail.cell(excel_row, 16, item.get("miss_reason", "")).font = FONT
        for col in range(5, 17):
            detail.cell(excel_row, col).alignment = WRAP

    pending = wb["待核"]
    if pending.cell(10, 2).value != "NET-00049":
        raise SystemExit("待核表里 NET-00049 不在第 10 行，停止")
    for excel_row in range(pending.max_row, 1, -1):
        if pending.cell(excel_row, 2).value != "NET-00049":
            pending.delete_rows(excel_row)

    deleted = wb["删除"]
    item_12 = decisions["NET-00012"]
    _append_row(deleted, ["网络", "NET-00012", item_12["manufacturer"], item_12["model"], item_12["archive_reason"], item_12["basis"]])

    merged = wb["并入别名"]
    item_26 = decisions["NET-00026"]
    _append_row(merged, [
        "网络", "NET-00026", "Baseline 2016(3C16470)", "3C16470B", "NET-00005",
        item_26["alias_written"], item_26["archive_reason"],
    ])

    params = wb["参数明细"]
    item_27 = decisions["NET-00027"]
    for field in item_27["fields"]:
        _append_row(params, [
            "网络", "NET-00027", item_27["manufacturer"], item_27["model"],
            item_27["disposition"], field["section"], field["name"], field["value"],
        ])

    third = wb["三方来源"]
    for item in rows:
        values = [
            "网络", item["standard_id"], item["manufacturer"], item["model"], item["disposition"],
            item["new_model"], item["alias_written"], item["page_url"], item["pdf_filename"],
            item["field_count"], item["summary"], item["basis"], item["confidence"],
            item["source_kind"], item["source_name"], item["miss_reason"],
        ]
        _append_row(detail, values)
        if item["disposition"] == "三方":
            _append_row(third, [
                "网络", item["standard_id"], item["manufacturer"], item["model"],
                item["source_name"], item["page_url"], item["confidence"], item["basis"],
            ])
        if item["disposition"] == "待核":
            _append_row(pending, [
                "网络", item["standard_id"], item["manufacturer"], item["model"],
                item["page_url"], item["basis"],
            ])
        if item["disposition"] == "并入别名":
            _append_row(merged, [
                "网络", item["standard_id"], item["model"], item["base_model"], item["base_id"],
                item["alias_written"], item["archive_reason"],
            ])
        for field in item["fields"]:
            _append_row(params, [
                "网络", item["standard_id"], item["manufacturer"], item["model"],
                item["disposition"], field["section"], field["name"], field["value"],
            ])

    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    pending.auto_filter.ref = f"A1:F{pending.max_row}"
    merged.auto_filter.ref = f"A1:G{merged.max_row}"
    if third.max_row > 1:
        third.auto_filter.ref = f"A1:H{third.max_row}"

    summary = wb["汇总"]
    summary["A14"] = "负责人确认与下一批"
    summary["A14"].font = Font(name="Arial", size=12, bold=True)
    summary["A15"] = "明细前 50 行里，NET-00009、00010、00016、00028、00032 改为仍未找到；NET-00012 软删除；NET-00026 并入 NET-00005；NET-00027 改为 3C16471B 并写入 2024。NET-00049 仍待核。第 52 行起是 standard_id 大于 NET-00050 的 50 个。上面的合计会把这两处改动算进去。"
    summary["A15"].font = FONT
    summary["A15"].alignment = WRAP
    summary.merge_cells("A15:J15")
    summary.row_dimensions[15].height = 36
    labels = ["完全匹配", "写法偏差改名", "系列级参数", "三方", "仍未找到", "待核", "删除", "并入别名"]
    for col, label in enumerate(["下一批", *labels, "合计"], 1):
        _cell(summary, 17, col, label, header=True)
    _cell(summary, 18, 1, "网络")
    for col, label in enumerate(labels, 2):
        cell = summary.cell(18, col, f'=COUNTIF(明细!$E$52:$E$101,{get_column_letter(col)}$17)')
        cell.font = FONT
    summary.cell(18, 10, "=SUM(B18:I18)").font = FONT
    wb.save(EXCEL)
    print("excel", EXCEL)


def main() -> None:
    db = SessionLocal()
    try:
        decisions, rows = apply(db)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    update_excel(decisions, rows)
    counts: dict[str, int] = {}
    for item in rows:
        counts[item["disposition"]] = counts.get(item["disposition"], 0) + 1
    print("batch2", counts, "total", len(rows))
    print("decisions", {sid: item["disposition"] for sid, item in decisions.items()})


if __name__ == "__main__":
    main()
