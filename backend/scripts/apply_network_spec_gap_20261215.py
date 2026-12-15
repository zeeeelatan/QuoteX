"""网络设备库前 50 个无规格页型号的补采（2026-12-15）。

只处理 standard_id 从小到大的前 50 个：没有规格产品，或规格字段数为 0。
价格、original_price、template_id 不改。存储设备不改。
"""
from __future__ import annotations

import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy import text

from app.database import SessionLocal, engine
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct
from app.models.network_pricing import NetworkDevice

ROOT = Path(__file__).resolve().parents[2]
PDF_ROOT = ROOT / "data" / "device_specs" / "pdfs"
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_网络_20261215.xlsx"
DATE = "2026-12-15"
BATCH = "网络规格补采20261215"
METHOD = "官网用户手册/型号精确匹配"
SITE = "HPE支持中心（3Com手册迁入）"
EOS_URL = "https://support.hpe.com/hpesc/public/api/document/c04786098"
SRC = Path("/tmp/netspec")

EXPECTED = [
    "NET-00001", "NET-00002", "NET-00003", "NET-00004", "NET-00005",
    "NET-00006", "NET-00007", "NET-00008", "NET-00009", "NET-00010",
    "NET-00011", "NET-00012", "NET-00013", "NET-00014", "NET-00015",
    "NET-00016", "NET-00017", "NET-00018", "NET-00019", "NET-00020",
    "NET-00021", "NET-00022", "NET-00023", "NET-00024", "NET-00025",
    "NET-00026", "NET-00027", "NET-00028", "NET-00029", "NET-00030",
    "NET-00031", "NET-00032", "NET-00033", "NET-00034", "NET-00035",
    "NET-00036", "NET-00037", "NET-00038", "NET-00039", "NET-00040",
    "NET-00041", "NET-00042", "NET-00043", "NET-00044", "NET-00045",
    "NET-00046", "NET-00047", "NET-00048", "NET-00049", "NET-00050",
]

FONT = Font(name="Arial", size=10)
HEADER_FONT = Font(name="Arial", size=10, bold=True, color="FFFFFF")
HEADER_FILL = PatternFill("solid", fgColor="1F4E79")
WRAP = Alignment(wrap_text=True, vertical="top")


def _f(*pairs: tuple[str, str], section: str) -> list[dict]:
    return [{"section": section, "name": name, "value": value} for name, value in pairs]


HUB_FIELDS = (
    _f(
        ("产品名称", "SuperStack 3 Baseline Dual Speed Hub 16-Port TP (3C16410)"),
        ("端口", "16-Port TP (3C16410). Ports 1–15 (3C16410) are fixed as MDIX ports. This switch affects port 16 (3C16410)."),
        ("双工", "All ports on the Baseline Dual Speed Hub are half duplex, autosensing 10 Mbps and 100 Mbps."),
        section="端口",
    )
    + _f(
        ("Width", "440 mm (17.3 in.)"),
        ("Depth", "173 mm (6.8 in.)"),
        ("Height", "44 mm (1.7 in.) or 1 U"),
        ("机架高度", "The Baseline Dual Speed Hub is 1U high and will fit a standard 19-inch rack."),
        ("Weight", "3C16410: 2.22 kg (4.90 lb)"),
        ("Mounting", "Free standing, or 19 in. rack mounted using the mounting kit supplied"),
        section="外形",
    )
    + _f(
        ("Power Inlet", "IEC 320"),
        ("AC Line Frequency", "50/60 Hz"),
        ("Input Voltage", "100–240 V AC"),
        ("Power Consumption", "3C16410: 8.5 VA"),
        ("Power Dissipation", "3C16410: 29 BTU/hr"),
        ("Current Rating", "3C16410: 1.0 A (maximum)"),
        section="电气",
    )
    + _f(
        ("Operating Temperature", "0–40 °C (32–104 °F)"),
        ("Humidity", "0–95 % (non-condensing)"),
        section="环境",
    )
    + _f(
        ("Functional", "ISO/IEC 8802-3, IEEE 802.3, IEEE 802.3u, IEEE 802.1D"),
        ("Safety", "UL 1950, EN 60950, CSA 22.2 #950, IEC 60950"),
        ("EMC Emissions", "EN 55022 Class A, VCCI Class A, AS/NZS 3548 Class A, FCC Part 15 Class A, ICES-003 Class A, CNS 13438, EN61000-3-3, EN61000-3-2"),
        ("Immunity", "EN55024"),
        section="标准",
    )
)

SWITCH_SHARED = (
    _f(
        ("Width", "440 mm (17.3 in.)"),
        ("Depth", "173 mm (6.8 in.)"),
        ("Height", "44 mm (1.7 in.) or 1U"),
        ("机架高度", "The Baseline 10/100 Switch is 1U high and will fit a standard 19-inch rack."),
        ("Weight", "2.6 kg (5.8 lb)"),
        ("Mounting", "Free standing, or 19 in. rack mounted using the mounting kit supplied"),
        section="外形",
    )
    + _f(
        ("Power Inlet", "IEC 320"),
        ("AC Line Frequency", "50/60 Hz"),
        ("Input Voltage", "100–240 VAC"),
        ("Current Rating", "1 Amps (maximum)"),
        section="电气",
    )
    + _f(
        ("Operating Temperature", "0–40 °C (32–104 °F)"),
        ("Humidity", "10–95% (non-condensing)"),
        section="环境",
    )
    + _f(
        ("Functional", "ISO 8802-3, IEEE 802.3 (Ethernet), IEEE 802.3u (Fast Ethernet), IEEE 802.3x (Flow Control), IEEE 802.3d (Bridging)"),
        ("Safety", "UL 1950, EN 60950, CSA 22.2 #950, IEC 60950"),
        ("EMC Emissions", "EN 55022 Class A, FCC Part 15 Subpart B Class A, ICES-003 Class A, VCCI Class A, AS/NZS 3548 Class A, CNS 13438 Class A"),
        ("Immunity", "EN 55024"),
        section="标准",
    )
)

GUIDE_2016_SHARED = (
    _f(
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


def switch_fields(sku: str, ports: str, va: str, btu: str) -> list[dict]:
    head = _f(
        ("产品名称", f"SuperStack 3 Baseline 10/100 Switch {ports}-Port ({sku})"),
        ("端口", f"The Baseline 10/100 Switch has {ports} ({sku}) 10/100 Mbps auto-negotiating ports."),
        ("自动协商", "Each port on the Baseline 10/100 Switch is auto-negotiating: its speed and duplex mode (half duplex or full duplex) are automatically determined by the capabilities of the connected device."),
        ("线缆", "Category 5 unshielded or shielded (screened) 100 Ohm TP cable (or Category 3 cable for a 10 Mbps connection). The maximum length of cable for each connection is 100m (328ft)."),
        ("优先级", "The traffic prioritization feature supported by the Switch is compatible with the relevant sections of the IEEE 802.1D standard (incorporating IEEE 802.1p)."),
        section="端口",
    )
    power = _f(
        ("Maximum Power Consumption", f"{sku}: {va}"),
        ("Maximum Power Dissipation", f"{sku}: {btu}"),
        section="电气",
    )
    return head + SWITCH_SHARED + power


def guide_2016_fields() -> list[dict]:
    head = _f(
        ("产品名称", "3Com Baseline Switch 2016 (3C16470B)"),
        ("端口", "The Switch has 16 (3C16470B) 10/100 Mbps auto-negotiating ports."),
        ("线缆", "Category 5 unshielded or shielded (screened) 100 Ohm TP cable (or Category 3 cable for a 10 Mbps connection). The maximum length of cable for each connection is 100m (328ft)."),
        section="端口",
    )
    power = _f(
        ("Maximum Power Consumption", "3C16470B: 15 VA"),
        ("Maximum Power Dissipation", "3C16470B: 52 BTU/hr"),
        section="电气",
    )
    return head + GUIDE_2016_SHARED + power


WRITES = {
    "NET-00001": {
        "pdf_src": "c02581534.pdf",
        "pdf_rel": "网络-3com/c02581534-3c16410.pdf",
        "page_url": "https://support.hpe.com/hpesc/public/docDisplay?docId=c02581534&docLocale=en_US",
        "must_contain": "3C16410",
        "fields": HUB_FIELDS,
        "downlink": "16-Port TP; ports 1-15 fixed MDIX; port 16 switchable MDI/MDIX; half duplex",
        "summary": "16 口 10/100 半双工集线器；高 1U；2.22 kg；功耗 8.5 VA",
        "basis": "HPE 迁入的 3Com 用户手册标题即 SuperStack 3 Baseline Dual Speed Hub 16-Port TP (3C16410)。端口、重量、功耗按 3C16410 那一行抄。外形、半双工和环境是该手册覆盖 3C16410 与 3C16411 的通栏，功耗和重量已按订货号分开，没有抄 3C16411。高度原文写 1 U。",
    },
    "NET-00004": {
        "pdf_src": "c02582721.pdf",
        "pdf_rel": "网络-3com/c02582721-3c16470-3c16471.pdf",
        "page_url": "https://support.hpe.com/hpesc/public/docDisplay?docId=c02582721&docLocale=en_US",
        "must_contain": "3C16470",
        "fields": switch_fields("3C16470", "16", "15 VA", "52 BTU/hr"),
        "downlink": "16 10/100 Mbps auto-negotiating ports",
        "summary": "16 口 10/100 自适应；高 1U；最大功耗 15 VA",
        "basis": "HPE 用户手册标题写明 16-Port (3C16470)。端口数和功耗只抄 3C16470 行。外形、重量 2.6 kg、环境和标准是本手册两款的通栏，手册没有再按型号拆开。没有把 24 口（3C16471）的功耗写进来。高度原文写 1U。",
    },
    "NET-00006": {
        "pdf_src": "c02582721.pdf",
        "pdf_rel": "网络-3com/c02582721-3c16470-3c16471.pdf",
        "page_url": "https://support.hpe.com/hpesc/public/docDisplay?docId=c02582721&docLocale=en_US",
        "must_contain": "3C16471",
        "fields": switch_fields("3C16471", "24", "20 VA", "68 BTU/hr"),
        "downlink": "24 10/100 Mbps auto-negotiating ports",
        "summary": "24 口 10/100 自适应；高 1U；最大功耗 20 VA",
        "basis": "同一本 HPE 用户手册写明 24-Port (3C16471)。端口数和功耗只抄 3C16471 行。外形和重量是两款通栏。没有抄 16 口的 15 VA。高度原文写 1U。",
    },
    "NET-00005": {
        "pdf_src": "c02581576.pdf",
        "pdf_rel": "网络-3com/c02581576-3c16470b.pdf",
        "page_url": "https://support.hpe.com/hpesc/public/docDisplay?docId=c02581576&docLocale=en_US",
        "must_contain": "3C16470B",
        "fields": guide_2016_fields(),
        "downlink": "16 10/100 Mbps auto-negotiating ports",
        "summary": "Baseline Switch 2016；16 口 10/100；高 1U；最大功耗 15 VA",
        "basis": "HPE 用户手册封面订货号是 3C16470B/3C16471B，正文写 The Switch has 16 (3C16470B)。这是 Baseline Switch 2016，不是不带 B 的 3C16470。功耗只抄 3C16470B。外形和重量是 2016/2024 通栏。没有改型号字符串，库内型号已经是订货号。",
    },
}

MERGES = {
    "NET-00008": {
        "base_id": "NET-00063",
        "base_model": "Switch 2250 Plus(3C16476CS)",
        "reason": "并入 Switch 2250 Plus(3C16476CS)（NET-00063）。HPE 停售清单写 3C16476CS 为 Baseline Switch 2250 Plus，库内已有这条命名行。规格没有抄到基型号上。",
    },
    "NET-00034": {
        "base_id": "NET-00050",
        "base_model": "3CR17451-91",
        "reason": "并入 3CR17451-91（NET-00050）。HPE 停售清单写 3CR17451-91 为 SuperStack 3 Switch 3870 48-Port，当前行是同一订货号加上 3870 前缀。规格没有抄到基型号上。",
    },
}

PENDING = {
    "NET-00009": "HPE 规格页 c02633707 有 Switch 2816 列，但页面没有印 3C16478。另一份 Baseline Switch 2816 彩页的订货号是 3CBLUG16A，MAC 和功耗与 c02633707 对不上。停售清单把 3C16478 写成 Baseline Switch 2816。不能确定抄哪一列，不写。",
    "NET-00010": "与 3C16478 相同。c02633707 的 Switch 2824 列没有印 3C16479，彩页订货号是 3CBLUG24A，两套数字不一致。不写。",
    "NET-00012": "停售清单里 3C16791B 是 OfficeConnect Dual Speed Switch 8。经销商彩页写的是 3C16791（Dual Speed Switch 8 Plus），不是 B。不把 Plus 的规格写入 B。",
    "NET-00016": "停售清单写 3C16852 为 Switch 7700R 8-slot Starter Kit。安装指南和家族彩页对 7700 的背板、带宽和吞吐不一致（64 Gbps / 48 Mpps 与 96 Gbps、240 Gbps max、177 Mpps max）。不混用，不写。",
    "NET-00026": "库内写成 Baseline 2016(3C16470)。HPE 手册 c02581576 写 Baseline Switch 2016 的订货号是 3C16470B。c02582721 写 3C16470 是 SuperStack 3 Baseline 10/100 Switch 16-Port。2016 与不带 B 的订货号不是同一条，不并入，也不把 2016 的规格写入 3C16470。",
    "NET-00027": "库内写成 Baseline 2024(3C16471)。c02581576 写 2024 的订货号是 3C16471B，c02582721 写 3C16471 是 24 口 Baseline 10/100。不并入，不改名。",
    "NET-00028": "库内写成 Baseline 2226(3C16475A)。停售清单写 3C16475A 为 24 PORT SWITCH WITH GIGABIT，Baseline Switch 2226 Plus 的订货号是 3C16475CS。名称和订货号对不上，不改名。",
    "NET-00032": "停售清单写 3C16850 为 Switch 7700 7-slot Starter Kit w/64Gbps Fabric。安装指南写 7 槽系统交换 64 Gbps、包处理 48 Mpps；家族彩页写背板 96 Gbps、带宽 240 Gbps max、吞吐 177 Mpps max。数字冲突，不写。最大端口数也没有当成已配置端口。",
    "NET-00049": "经销商转载的 Switch 5500 Getting Started Guide 订货表写 Switch 5500G-EI 48-Port 为 3CR17251-91，同一份正文图注又写成 3CR17251-91 SuperStack 4 Switch 5500G-EI 24-Port。24 口和 48 口不能确定，不写。",
}

PENDING_URLS = {
    "NET-00009": "https://support.hpe.com/hpesc/public/docDisplay?docId=c02633707&docLocale=en_US",
    "NET-00010": "https://support.hpe.com/hpesc/public/docDisplay?docId=c02633707&docLocale=en_US",
    "NET-00012": "https://www.mtmnet.com/PDF_FILES/3COM_officeconnect_switch_dsheet.pdf",
    "NET-00016": "https://manuzoid.com/manuals/xaQ6b-3com%20Switch%207700%207-Slot%20Gigabit%20Ethernet%20Fabric%20Module",
    "NET-00026": "https://support.hpe.com/hpesc/public/docDisplay?docId=c02581576&docLocale=en_US",
    "NET-00027": "https://support.hpe.com/hpesc/public/docDisplay?docId=c02581576&docLocale=en_US",
    "NET-00028": EOS_URL,
    "NET-00032": "https://manuzoid.com/manuals/xaQ6b-3com%20Switch%207700%207-Slot%20Gigabit%20Ethernet%20Fabric%20Module",
    "NET-00049": "https://www.andovercg.com/datasheets/3com-5500-getting-started-guide.pdf",
}

EOS = {
    "NET-00002": "3C16464B SS3 BASELINE 10/100 SW 12PT，停售 2001-08-20。转载手册把标题写成 SuperStack 4，并出现 3C16364B 笔误，不采用。",
    "NET-00003": "3C16465 SUPERSTACK II BASELINE 10/100 SWITCH 24，停售 1998-10-31。3C16465B 是另一条 SS3，不把 B 的手册抄过来。",
    "NET-00007": "3C16475A 24 PORT SWITCH WITH GIGABIT，停售 2005-05-20。停售清单不是规格表，没有另找到印有该订货号的规格页。",
    "NET-00011": "3C16671 LinkBuilder FMS II 24PORT TP HUB，停售 1996-12-31。没有规格表。",
    "NET-00013": "3C16792 OC Dual Speed Switch 16 Plus，停售 2005-05-09。经销商彩页下载超时，没有落到规格表。",
    "NET-00014": "3C16794 OfficeConnect Switch 8，停售 2006-09-13。经销商彩页下载超时。",
    "NET-00015": "3C16818 3Com Switch 4007R Layer 3 Gigabit Starter Kit，停售 2003-10-16。没有规格表。",
    "NET-00017": "3C16951 SUPERSTACK II SWITCH 1100 12 PORT，停售 2003-10-31。没有打开到规格表。",
    "NET-00018": "3C16980 SUPER STACK II 3300，停售 2000-10-27。3C16980A 是 SuperStack 3，不抄 A。",
    "NET-00019": "3C16981 SSII SWITCH 3300 12 PORT，停售 2000-10-27。不抄 3C16981A。",
    "NET-00020": "3C16982 SuperStack II Switch 3300 FX，停售 2003-11-20。没有规格表。",
    "NET-00021": "3C16985 SS II SWITCH 3300 XM 24 PORT，停售 2000-09-11。3C16985A 是另一行，不混用。",
    "NET-00022": "3C16985A SS II SWITCH 3300 XM 24 PORT，停售 2000-10-27。没有规格表。不抄 3C16985B。",
    "NET-00023": "3C16986 ASSY,TOP,SSII SW 3300 TM，停售 2000-10-27。这是装配件描述，不把 3C16986A 的 24 口交换机规格抄过来。",
    "NET-00024": "3C16988 ASSY,TOP SSII SWITCH 3300 MM，停售 2000-10-27。不抄 3C16988A。",
    "NET-00025": "3C16477 Baseline 10/100/1000 Switch 8-Port，停售 2004-08-09。3C16477A 才是 Baseline Switch 2808，不抄 2808 列。",
    "NET-00029": "3C16475CS 3Com Baseline Switch 2226 Plus，停售 2008-07-18。名称对得上，但没有规格表，不改名。",
    "NET-00030": "3C16475 SuperStack 3 Baseline, 24 port 10/100 with two Gigabit Uplinks，停售 2004-03-24。库内只写 Baseline，没有规格表，不改名。",
    "NET-00031": "3C16476 SuperStack 3 Baseline Switch, 48 port 10/100 plus two gigabit uplinks，停售 2004-02-02。不是 Baseline Switch 2250，不抄 2250。",
    "NET-00033": "3CR17450-91 SuperStack 3 Switch 3870 24-Port，停售 2008-09-26。管理快速参考不是规格表。库内型号多了 3870()，不算写法偏差，不改名。",
    "NET-00035": "3C17100 SuperStack 3 Switch 4300, 48 10/100 ports, 2 Expansion slots，停售 2004-03-31。停售描述不是规格表。",
    "NET-00036": "3C17203 SuperStack 3 Switch 4400 24-port，停售 2008-05-31。家族彩页把 24 口型号合成一行，没有核对到单独列，不写。",
    "NET-00037": "3C17204 SuperStack 3 Switch 4400 48-port，停售 2009-08-30。不把 24 口行抄过来。",
    "NET-00038": "3C17206 SuperStack 3 Switch 4400 SE 24-port，停售 2006-06-02。没有单独的 SE 规格列。",
    "NET-00039": "3C17221 SuperStack 3 Switch 4400 1000BASE-SX module，停售 2008-05-31。这是模块。不把 4400 交换机的规格写成这一行。",
    "NET-00040": "3C17300 SuperStack 3 Switch 4226T 24-Port Plus 2，停售 2006-06-02。3C17300A 是 Switch 4200 26-Port，不抄 A。",
    "NET-00041": "3C17302 SuperStack 3 Switch 4250T 48-Port Plus 2，停售 2006-06-02。不抄 3C17302A。",
    "NET-00042": "3C17304 SuperStack 3 Switch 4228G 24 ports Plus 2，停售 2006-06-02。不抄 3C17304A。",
    "NET-00043": "3C17400 SuperStack 3 Switch 3824 (24-port Gigabit, managed)，停售 2006-12-15。没有规格表。",
    "NET-00044": "3C17700 SuperStack 3 Switch 4900 12-port 100/1000，停售 2006-04-28。没有规格表。",
    "NET-00045": "3C17701 SuperStack 3 Switch 4924 24-port 10/100/1000，停售 2006-10-27。没有规格表。",
    "NET-00046": "3C17702 SuperStack 3 Switch 4900SX, 12-port，停售 2006-04-28。只检索到波兰语入门指南标题，没有规格表。",
    "NET-00047": "3C17707 3Com Switch 4070，停售 2006-10-27。没有规格表。",
    "NET-00048": "3C39036 SSII SWITCH 3900 36 10/100，停售 2001-10-11。3C39036-DC 是直流电源款，不合并。",
    "NET-00050": "3CR17451-91 SuperStack 3 Switch 3870 48-Port，停售 2007-11-02。这一行是官方订货号，保留。没有规格表，不把并入行的内容抄上来。",
}


def load_targets(db):
    rows = db.execute(text("""
        SELECT n.standard_id, n.manufacturer, n.model, n.alias, n.template_id, n.original_price,
               n.spec_product_id, COALESCE(p.field_count, 0) AS field_count
        FROM network_device n
        LEFT JOIN device_spec_product p ON p.id = n.spec_product_id
        WHERE COALESCE(n.is_archived, false) = false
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
        raise SystemExit(f"前 50 个已变化，停止。当前: {ids}")
    return rows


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


def install_pdf(src_name: str, rel: str, must_contain: str) -> None:
    src = SRC / src_name
    blob = src.read_bytes()
    if blob[:5] != b"%PDF-":
        raise SystemExit(f"{src_name} 不是 PDF")
    text_out = subprocess.run(
        ["pdftotext", "-layout", str(src), "-"],
        check=True, capture_output=True, text=True,
    ).stdout
    if must_contain not in text_out:
        raise SystemExit(f"{src_name} 正文没有 {must_contain}")
    dest = PDF_ROOT / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        shutil.copyfile(src, dest)
    other = Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs") / rel
    if other.parent.parent.exists():
        other.parent.mkdir(parents=True, exist_ok=True)
        if not other.exists():
            shutil.copyfile(src, other)


def append_alias(current: str | None, extra: str) -> str:
    parts: list[str] = []
    for piece in (current or "").replace("；", ";").split(";"):
        text_piece = piece.strip()
        if text_piece and text_piece not in parts:
            parts.append(text_piece)
    if extra not in parts:
        parts.append(extra)
    return "; ".join(parts)


def write_spec(db, device: NetworkDevice, item: dict, pdf_rel: str) -> int:
    if device.spec_product_id:
        raise RuntimeError(f"{device.standard_id} 已有规格产品 {device.spec_product_id}")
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
    for index, field in enumerate(item["fields"]):
        db.add(DeviceSpecField(
            product_id=spec.id,
            section=field["section"],
            field_name=field["name"],
            field_value=field["value"],
            sort_order=index,
        ))
    spec.site = SITE
    spec.page_url = item["page_url"]
    spec.collect_date = DATE
    spec.channel_type = "官网"
    spec.channel_note = "官网 完全匹配"
    spec.remark = item["basis"]
    spec.pdf_filename = pdf_rel
    spec.field_count = len(item["fields"])
    device.spec_product_id = spec.id
    device.spec_match_method = METHOD
    device.source_url = item["page_url"]
    device.source_level = "A"
    device.evidence_file = pdf_rel
    device.downlink_ports = item["downlink"]
    device.rack_units = 1
    device.spec_summary = item["summary"]
    return len(item["fields"])


def apply() -> list[dict]:
    db = SessionLocal()
    results: list[dict] = []
    try:
        targets = load_targets(db)
        frozen = {
            row["standard_id"]: (row["template_id"], row["original_price"])
            for row in targets
        }
        dump_database()
        installed: dict[str, str] = {}
        for sid, item in WRITES.items():
            if item["pdf_rel"] not in installed:
                install_pdf(item["pdf_src"], item["pdf_rel"], item["must_contain"])
                installed[item["pdf_rel"]] = item["pdf_src"]
        by_id = {row["standard_id"]: row for row in targets}
        for sid in EXPECTED:
            row = by_id[sid]
            device = db.query(NetworkDevice).filter(NetworkDevice.standard_id == sid).one()
            if device.model != row["model"]:
                raise RuntimeError(f"{sid} 型号已变化")
            record = {
                "standard_id": sid,
                "manufacturer": device.manufacturer,
                "model": device.model,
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
            }
            if sid in WRITES:
                item = WRITES[sid]
                count = write_spec(db, device, item, item["pdf_rel"])
                record.update({
                    "disposition": "完全匹配",
                    "page_url": item["page_url"],
                    "pdf_filename": item["pdf_rel"],
                    "field_count": count,
                    "summary": item["summary"],
                    "basis": item["basis"],
                    "confidence": "高",
                    "source_kind": "官网",
                    "source_name": SITE,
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
                })
            elif sid in PENDING:
                record.update({
                    "disposition": "待核",
                    "basis": PENDING[sid],
                    "page_url": PENDING_URLS[sid],
                    "confidence": "低",
                    "miss_reason": "有相近页面，但不能确认是同一个产品",
                })
            else:
                note = EOS[sid]
                record.update({
                    "basis": f"停产或没有规格表。{note} 查过：{EOS_URL}",
                    "miss_reason": "官网和三方库都没有该型号的规格",
                    "page_url": EOS_URL,
                })
            results.append(record)
        for sid, (template_id, original_price) in frozen.items():
            device = db.query(NetworkDevice).filter(NetworkDevice.standard_id == sid).one()
            if device.template_id != template_id or device.original_price != original_price:
                raise RuntimeError(f"{sid} 价格或模板被改动")
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    return results


def _cell(ws, row, col, value, header=False):
    cell = ws.cell(row, col, value)
    cell.font = HEADER_FONT if header else FONT
    cell.alignment = WRAP
    if header:
        cell.fill = HEADER_FILL
    return cell


def write_excel(rows: list[dict]) -> None:
    wb = Workbook()
    summary = wb.active
    summary.title = "汇总"
    detail = wb.create_sheet("明细")
    params = wb.create_sheet("参数明细")
    third = wb.create_sheet("三方来源")
    pending = wb.create_sheet("待核")
    deleted = wb.create_sheet("删除")
    merged = wb.create_sheet("并入别名")

    detail_headers = [
        "设备库", "standard_id", "品牌", "原型号", "处理方式", "新型号", "写入的别名",
        "规格来源链接", "PDF文件名", "补了多少个参数字段", "关键参数摘要", "判定依据", "置信度",
        "来源类型", "来源名称", "未命中原因",
    ]
    for col, header in enumerate(detail_headers, 1):
        _cell(detail, 1, col, header, header=True)
    for index, item in enumerate(rows, 2):
        values = [
            "网络", item["standard_id"], item["manufacturer"], item["model"], item["disposition"],
            item["new_model"], item["alias_written"], item["page_url"], item["pdf_filename"],
            item["field_count"], item["summary"], item["basis"], item["confidence"],
            item["source_kind"], item["source_name"], item["miss_reason"],
        ]
        for col, value in enumerate(values, 1):
            _cell(detail, index, col, value)
    detail.auto_filter.ref = f"A1:P{len(rows) + 1}"
    detail.freeze_panes = "A2"
    detail.page_setup.orientation = "landscape"
    detail.page_setup.fitToPage = True
    detail.page_setup.fitToWidth = 1
    detail.page_setup.fitToHeight = 0
    detail.page_setup.paperSize = detail.PAPERSIZE_A4
    detail.oddFooter.right.text = "第 &P 页"
    detail.sheet_properties.pageSetUpPr.fitToPage = True
    widths = [10, 14, 16, 36, 14, 28, 36, 42, 42, 18, 36, 64, 10, 12, 28, 36]
    for index, width in enumerate(widths, 1):
        detail.column_dimensions[get_column_letter(index)].width = width

    param_headers = ["设备库", "standard_id", "品牌", "原型号", "处理方式", "规格小节", "字段名", "字段值"]
    for col, header in enumerate(param_headers, 1):
        _cell(params, 1, col, header, header=True)
    param_row = 2
    for item in rows:
        for field in item["fields"]:
            values = ["网络", item["standard_id"], item["manufacturer"], item["model"], item["disposition"], field["section"], field["name"], field["value"]]
            for col, value in enumerate(values, 1):
                _cell(params, param_row, col, value)
            param_row += 1
    params.freeze_panes = "A2"
    params.auto_filter.ref = f"A1:H{max(2, param_row - 1)}"
    params.page_setup.orientation = "landscape"
    params.page_setup.fitToPage = True
    params.page_setup.fitToWidth = 1
    params.page_setup.fitToHeight = 0
    params.page_setup.paperSize = params.PAPERSIZE_A4
    params.oddFooter.right.text = "第 &P 页"
    for index, width in enumerate([10, 14, 16, 28, 14, 16, 32, 72], 1):
        params.column_dimensions[get_column_letter(index)].width = width

    third_headers = ["设备库", "standard_id", "品牌", "原型号", "来源名称", "完整地址", "置信度", "判定依据"]
    for col, header in enumerate(third_headers, 1):
        _cell(third, 1, col, header, header=True)
    third.freeze_panes = "A2"
    third.page_setup.orientation = "landscape"
    third.page_setup.fitToWidth = 1
    third.page_setup.fitToHeight = 0
    third.page_setup.paperSize = third.PAPERSIZE_A4
    third.sheet_properties.pageSetUpPr.fitToPage = True

    pending_headers = ["设备库", "standard_id", "品牌", "原型号", "查过的地址", "判定依据"]
    for col, header in enumerate(pending_headers, 1):
        _cell(pending, 1, col, header, header=True)
    pending_row = 2
    for item in rows:
        if item["disposition"] != "待核":
            continue
        values = ["网络", item["standard_id"], item["manufacturer"], item["model"], item["page_url"], item["basis"]]
        for col, value in enumerate(values, 1):
            _cell(pending, pending_row, col, value)
        pending_row += 1
    pending.auto_filter.ref = f"A1:F{max(2, pending_row - 1)}"
    pending.freeze_panes = "A2"
    pending.page_setup.orientation = "landscape"
    pending.page_setup.fitToPage = True
    pending.page_setup.fitToWidth = 1
    pending.page_setup.fitToHeight = 0
    pending.page_setup.paperSize = pending.PAPERSIZE_A4
    pending.oddFooter.right.text = "第 &P 页"
    for index, width in enumerate([10, 14, 16, 36, 64, 72], 1):
        pending.column_dimensions[get_column_letter(index)].width = width

    delete_headers = ["设备库", "standard_id", "品牌", "原型号", "归档原因", "判定依据"]
    for col, header in enumerate(delete_headers, 1):
        _cell(deleted, 1, col, header, header=True)
    deleted.freeze_panes = "A2"
    deleted.page_setup.orientation = "landscape"
    deleted.page_setup.paperSize = deleted.PAPERSIZE_A4

    merge_headers = ["设备库", "standard_id", "原型号", "并入目标", "目标standard_id", "写入的别名", "归档原因"]
    for col, header in enumerate(merge_headers, 1):
        _cell(merged, 1, col, header, header=True)
    merge_row = 2
    for item in rows:
        if item["disposition"] != "并入别名":
            continue
        spec = MERGES[item["standard_id"]]
        values = ["网络", item["standard_id"], item["model"], spec["base_model"], spec["base_id"], item["alias_written"], item["archive_reason"]]
        for col, value in enumerate(values, 1):
            _cell(merged, merge_row, col, value)
        merge_row += 1
    merged.auto_filter.ref = f"A1:G{max(2, merge_row - 1)}"
    merged.freeze_panes = "A2"
    merged.page_setup.orientation = "landscape"
    merged.page_setup.fitToPage = True
    merged.page_setup.fitToWidth = 1
    merged.page_setup.fitToHeight = 0
    merged.page_setup.paperSize = merged.PAPERSIZE_A4
    merged.oddFooter.right.text = "第 &P 页"
    for index, width in enumerate([10, 14, 36, 36, 18, 36, 72], 1):
        merged.column_dimensions[get_column_letter(index)].width = width

    summary["A1"] = "规格补采 · 网络 · 前 50 个无规格页型号"
    summary["A1"].font = Font(name="Arial", size=14, bold=True)
    summary["A2"] = "按 standard_id 从小到大。完全匹配来自 HPE 迁入的 3Com 用户手册。查不到、停产、404 记仍未找到。这一轮没有软删除。价格和 template_id 未改。"
    summary["A2"].font = Font(name="Arial", size=10)
    summary.merge_cells("A2:H2")
    labels = ["完全匹配", "写法偏差改名", "系列级参数", "三方", "仍未找到", "待核", "删除", "并入别名"]
    for col, label in enumerate(["处理方式", *labels, "合计"], 1):
        _cell(summary, 4, col, label, header=True)
    _cell(summary, 5, 1, "网络")
    for col, label in enumerate(labels, 2):
        cell = summary.cell(5, col, f"=COUNTIF(明细!$E:$E,{get_column_letter(col)}$4)")
        cell.font = FONT
    summary.cell(5, 10, "=SUM(B5:I5)").font = FONT
    summary["A7"] = "写入规格的型号"
    summary["B7"] = '=COUNTIF(明细!E:E,"完全匹配")'
    summary["A8"] = "并入别名"
    summary["B8"] = '=COUNTIF(明细!E:E,"并入别名")'
    summary["A9"] = "待核"
    summary["B9"] = '=COUNTIF(明细!E:E,"待核")'
    summary["A10"] = "仍未找到"
    summary["B10"] = '=COUNTIF(明细!E:E,"仍未找到")'
    summary["A11"] = "三方来源"
    summary["B11"] = '=COUNTA(三方来源!B:B)-1'
    summary["A12"] = "删除"
    summary["B12"] = '=COUNTA(删除!B:B)-1'
    for row in range(7, 13):
        summary.cell(row, 1).font = FONT
        summary.cell(row, 2).font = FONT
    summary.column_dimensions["A"].width = 22
    for letter in "BCDEFGHIJ":
        summary.column_dimensions[letter].width = 16
    summary.row_dimensions[2].height = 32
    summary.freeze_panes = "A5"
    summary.page_setup.orientation = "landscape"
    summary.page_setup.fitToPage = True
    summary.page_setup.fitToWidth = 1
    summary.page_setup.fitToHeight = 0
    summary.page_setup.paperSize = summary.PAPERSIZE_A4
    summary.oddFooter.right.text = "第 &P 页"
    summary.sheet_properties.pageSetUpPr.fitToPage = True

    EXCEL.parent.mkdir(parents=True, exist_ok=True)
    wb.save(EXCEL)
    print("excel", EXCEL)


def main() -> None:
    rows = apply()
    write_excel(rows)
    counts: dict[str, int] = {}
    for item in rows:
        counts[item["disposition"]] = counts.get(item["disposition"], 0) + 1
    print("counts", counts, "total", len(rows))


if __name__ == "__main__":
    main()
