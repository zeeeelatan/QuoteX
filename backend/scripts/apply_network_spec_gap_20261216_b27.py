"""补 NET-01804 到 NET-01854 里还没有规格页的 50 条。

跳过已有规格的 S6000-ON。PoE、光口和 -ON 后缀没有独立列时不混抄。
"""
from __future__ import annotations

import os
import shutil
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
BATCH = "网络规格补采20261216-b27"
DELL = "戴尔&易安信/DELL&EMC"
DP = "迪普/Dptech"
TMP = Path("/tmp/spec50v")
PDF_ROOTS = [
    ROOT / "data" / "device_specs" / "pdfs",
    Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs"),
]
PDFS = {
    "pc3500": (TMP / "pc3500.pdf", "网络-戴尔/powerconnect-3500.pdf"),
    "pc5316": (TMP / "pc5316.pdf", "网络-戴尔/powerconnect-5316m-guide.pdf"),
    "pc5324": (TMP / "pc5324.pdf", "网络-戴尔/powerconnect-5324.pdf"),
    "pc5400": (TMP / "pc5400.pdf", "网络-戴尔/powerconnect-5400.pdf"),
    "pc5500": (TMP / "pc5500e.pdf", "网络-戴尔/powerconnect-5500.pdf"),
    "pc6024": (TMP / "pc6024.pdf", "网络-戴尔/powerconnect-6024.pdf"),
    "pc6200": (TMP / "pc6200.pdf", "网络-戴尔/powerconnect-6200.pdf"),
    "pc7000": (TMP / "pc7000.pdf", "网络-戴尔/powerconnect-7000.pdf"),
    "pc8024": (TMP / "pc8024.pdf", "网络-戴尔/powerconnect-8024.pdf"),
    "pc8100": (TMP / "pc8100d.pdf", "网络-戴尔/powerconnect-8100.pdf"),
    "s4048": (TMP / "s4048.pdf", "网络-戴尔/s4048-on-spec-sheet.pdf"),
    "s4810": (TMP / "s4810.pdf", "网络-戴尔/s4810-on-spec-sheet.pdf"),
    "s6010": (TMP / "s6010.pdf", "网络-戴尔/s6010-on-spec-sheet.pdf"),
}
U3500 = "https://i.dell.com/sites/doccontent/shared-content/data-sheets/en/Documents/dell-powerconnect-3500-series-spec-sheet-updated-sept-2010.pdf"
U5316 = "https://dl.dell.com/manuals/all-products/esuprt_ser_stor_net/esuprt_powerconnect/powerconnect-5316m_user%27s%20guide_en-us.pdf"
U5324 = "https://www.telecomdatasheets.com/ddata/456.pdf"
U5400 = "https://i.dell.com/sites/csdocuments/shared-content_data-sheets_documents/en/pwcnt-5400-specs.pdf"
U5500 = "https://www.telecomdatasheets.com/ddata/448.pdf"
U6024 = "https://www.andovercg.com/datasheets/dell_pc60xx.pdf"
U6200 = "https://i.dell.com/sites/doccontent/shared-content/data-sheets/fr/Documents/ESG-PowerConnect-6200-Series-Spec-Sheet-March2012-English.pdf"
U7000 = "https://i.dell.com/sites/csdocuments/Shared-Content_data-Sheets_Documents/en/uk/Dell_Networking_7000_7024_Series_April2013.pdf"
U8024 = "https://i.dell.com/sites/doccontent/shared-content/data-sheets/en/documents/switch-powerconnect-8024f-spec.pdf"
U8100 = "https://i.dell.com/sites/csdocuments/Shared-Content_data-Sheets_Documents/ar/dz/ESG-Dell-PowerConnect-8100-Series-Spec-Sheet.pdf"
US4048 = "https://i.dell.com/sites/doccontent/shared-content/data-sheets/en/Documents/Dell-EMC-Networking-S4048-ON-Spec-Sheet.pdf"
US4048T = "https://i.dell.com/sites/doccontent/shared-content/data-sheets/en/Documents/Dell_Networking_S4048T_ON_Spec_Sheet.pdf"
US3048 = "https://i.dell.com/sites/doccontent/shared-content/data-sheets/en/Documents/Dell-S3048-ON-Spec-Sheet.pdf"
US4810 = "https://i.dell.com/sites/csdocuments/Shared-Content_data-Sheets_Documents/en/Dell_Networking_S4810-ON_Spec_Sheet.pdf"
US6010 = "https://i.dell.com/sites/doccontent/shared-content/data-sheets/en/Documents/Dell-Networking-S-Series-S6010-ON-Spec-Sheet.pdf"
U5012 = "https://www.manualslib.com/manual/641405/Dell-Powerconnect-5012.html"
UADX = "https://www.dptech.com/uploadfile/2019/0611/%E8%BF%AA%E6%99%AE%E7%A7%91%E6%8A%80ADX3000%E5%BA%94%E7%94%A8%E4%BA%A4%E4%BB%98%E5%B9%B3%E5%8F%B0%E5%BD%A9%E9%A1%B5.pdf"
SKIPPED = {"NET-01845"}


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def item(**kwargs):
    kwargs.setdefault("rack", None)
    kwargs.setdefault("pdf", None)
    kwargs.setdefault("fields", [])
    kwargs.setdefault("brand", DELL)
    return kwargs


def series(standard_id, model, url, summary, basis, fields, pdf, rack=1.0):
    return item(
        standard_id=standard_id, model=model, disposition="系列级参数", url=url,
        source_name="Dell", source_kind="官网", pdf=pdf, rack=rack, confidence="高", channel="官网",
        level="A", method="官网文档/型号段落", note="厂商文档该型号段落。", basis=basis,
        summary=summary, fields=fields,
    )


def exact(standard_id, model, url, summary, basis, fields, pdf, rack=None):
    return item(
        standard_id=standard_id, model=model, disposition="完全匹配", url=url,
        source_name="Dell", source_kind="官网", pdf=pdf, rack=rack, confidence="高", channel="官网",
        level="A", method="官网文档/型号精确匹配", note="厂商文档点名该型号。", basis=basis,
        summary=summary, fields=fields,
    )


def third(standard_id, model, url, summary, basis, fields, rack=1.0):
    return item(
        standard_id=standard_id, model=model, disposition="三方", url=url,
        source_name="ManualsLib", source_kind="三方", pdf=None, rack=rack, confidence="低", channel="三方",
        level="C", method="三方页面/型号精确匹配", note="手册转载页，低置信。", basis=basis,
        summary=summary, fields=fields,
    )


def miss(standard_id, model, disposition, url, basis, brand=DELL):
    return item(standard_id=standard_id, model=model, disposition=disposition, url=url, basis=basis, brand=brand)


WRITTEN = [
    series("NET-01804", "PowerConnect 3524", U3500,
           "1U；24 个百兆电口加 2 个千兆口和 2 个 SFP；交换容量 12.8Gbps 写在规格文本里",
           "3500 规格书把 12.8Gbps 同时写给 3524 和 3524P。PoE 只出现在 P 款，不写到 3524。",
           rows(("结构", "高度", "1U, rack-mounting kit included"),
                ("接口", "端口", "24 10/100BASE-T ports, 2 RJ-45 10/100/1000BASE-T ports, 2 SFP slots"),
                ("性能", "交换", "Switching capacity 12.8 Gbps, Forwarding rate 9.5 Mpps")),
           "pc3500"),
    series("NET-01805", "PowerConnect 3524P", U3500,
           "1U；24 个百兆电口，并支持 802.3af PoE；交换容量 12.8Gbps 写在规格文本里",
           "PoE 句子点名 3524P。每口最多 15.4W。没有抄 3548P 需要 EPS-470 的说法。",
           rows(("结构", "高度", "1U, rack-mounting kit included"),
                ("接口", "端口", "24 10/100BASE-T ports, 2 RJ-45 10/100/1000BASE-T ports, 2 SFP slots"),
                ("电源", "PoE", "802.3af PoE, up to 15.4W per port"),
                ("性能", "交换", "Switching capacity 12.8 Gbps, Forwarding rate 9.5 Mpps")),
           "pc3500"),
    series("NET-01806", "PowerConnect 3548", U3500,
           "1U；48 个百兆电口加 2 个千兆口和 2 个 SFP；交换容量 17.6Gbps 写在规格文本里",
           "3548 与 3548P 共用 17.6Gbps。PoE 不写到没有 P 的 3548。",
           rows(("结构", "高度", "1U, rack-mounting kit included"),
                ("接口", "端口", "48 10/100BASE-T ports, 2 RJ-45 10/100/1000BASE-T ports, 2 SFP slots"),
                ("性能", "交换", "Switching capacity 17.6 Gbps, Forwarding rate 13.1 Mpps")),
           "pc3500"),
    series("NET-01807", "PowerConnect 3548P", U3500,
           "1U；48 个百兆电口，并支持 802.3af PoE；满配 15.4W 需要 EPS-470",
           "规格书写 3548P 要同时给出每口 15.4W 才需要 EPS-470。不把这块电源写成已经安装。交换容量仍是 17.6Gbps。",
           rows(("结构", "高度", "1U, rack-mounting kit included"),
                ("接口", "端口", "48 10/100BASE-T ports, 2 RJ-45 10/100/1000BASE-T ports, 2 SFP slots"),
                ("电源", "PoE", "802.3af PoE; EPS-470 is required for 15.4W on every port"),
                ("性能", "交换", "Switching capacity 17.6 Gbps, Forwarding rate 13.1 Mpps")),
           "pc3500"),
    third("NET-01808", "PowerConnect 5012", U5012,
          "1U；10 个千兆电口加 2 个 GBIC；交换容量 24Gbps 写在转载页里",
          "原厂 PDF 这次没有下到。手册站转载的戴尔简介点名 5012：10 个电口、2 个 GBIC、最大交换容量 24Gbps、1U。不把文件记成已保存。",
          rows(("结构", "高度", "1U form factor"),
               ("接口", "端口", "10 built-in Copper Gigabit Ethernet ports, two GBIC slots"),
               ("性能", "交换", "maximum switching capacity is 24 Gbps"))),
    exact("NET-01809", "PowerConnect 5316M", U5316,
          "刀片交换模块；6 个外部千兆电口和 10 个内部千兆口",
          "5316M 手册写 6 个外部 10/100/1000 口和 10 个只跑 1000Mbps 的内部口。手册没有写 U，高度不改。",
          rows(("接口", "外部", "6 external RJ-45 10/100/1000 Base-T ports"),
               ("接口", "内部", "10 internal ports fixed at 1000 Mbps"),
               ("结构", "形态", "Ethernet switch module for the modular server chassis")),
          "pc5316"),
    exact("NET-01810", "PowerConnect 5324", U5324,
          "1U；24 个千兆电口，4 个 SFP 组合槽用来替换其中最多 4 个电口；交换容量最多 48Gbps",
          "5324 规格书只写这一台：24 个电口、4 个 SFP 组合槽，组合槽占用对应电口。交换容量是最多 48Gbps。",
          rows(("结构", "高度", "1U form factor"),
               ("接口", "端口", "24 10/100/1000BASE-T ports, 4 SFP slots (combo)"),
               ("性能", "交换", "switching capacity of up to 48 Gbps, Forwarding Rate 35.6 Mpps")),
          "pc5324", 1.0),
    series("NET-01811", "PowerConnect 5424", U5400,
           "1U；24 个千兆电口，4 个 SFP 组合槽用来替换其中的电口；交换容量 48.0Gbps",
           "5400 规格书的 5424 列是 24 个电口和 48.0Gb/s。没有抄 5448 的 96.0Gb/s。",
           rows(("结构", "高度", "1U, rack-mounting kit included"),
                ("接口", "端口", "24 10/100/1000BASE-T ports, 4 SFP combo slots used instead of copper ports"),
                ("性能", "交换", "Switch Fabric Capacity 48.0 Gb/s, Forwarding Rate 35.6 Mpps")),
           "pc5400"),
    series("NET-01812", "PowerConnect 5448", U5400,
           "1U；48 个千兆电口，4 个 SFP 组合槽用来替换其中的电口；交换容量 96.0Gbps",
           "5448 列是 48 个电口和 96.0Gb/s。没有抄 5424 的 48.0Gb/s。",
           rows(("结构", "高度", "1U, rack-mounting kit included"),
                ("接口", "端口", "48 10/100/1000BASE-T ports, 4 SFP combo slots used instead of copper ports"),
                ("性能", "交换", "Switch Fabric Capacity 96.0 Gb/s, Forwarding Rate 71.2 Mpps")),
           "pc5400"),
    series("NET-01813", "PowerConnect 5524", U5500,
           "1U；24 个千兆电口加 2 个 SFP+；交换容量 128.0Gbps 写在规格文本里",
           "5500 规格书的 5524 与 5524P 共用端口和 128.0Gb/s。PoE 只写在 5524P。系列最多 176Gbps 不写到这一台。",
           rows(("结构", "高度", "1U form factor"),
                ("接口", "端口", "24 10/100/1000BASE-T ports, 2 SFP+ ports, 2 HDMI stacking ports"),
                ("性能", "交换", "Switch Fabric Capacity 128.0 Gb/s, Forwarding Rate 65.47 Mpps")),
           "pc5500"),
    series("NET-01814", "PowerConnect 5524P", U5500,
           "1U；24 个千兆电口，并支持 PoE，每口最多 15.4W；交换容量 128.0Gbps",
           "PoE 句子点名 5524P。没有抄 5548 的 48 个口和 176.0Gb/s。",
           rows(("结构", "高度", "1U, rack-mounting kit included"),
                ("接口", "端口", "24 10/100/1000BASE-T ports, 2 SFP+ ports, 2 HDMI stacking ports"),
                ("电源", "PoE", "PoE up to 15.4 watts per port on all 24 ports"),
                ("性能", "交换", "Switch Fabric Capacity 128.0 Gb/s, Forwarding Rate 65.47 Mpps")),
           "pc5500"),
    series("NET-01815", "PowerConnect 5548", U5500,
           "1U；48 个千兆电口加 2 个 SFP+；交换容量 176.0Gbps 写在规格文本里",
           "5548 与 5548P 共用 48 个电口和 176.0Gb/s。PoE 不写到 5548。",
           rows(("结构", "高度", "1U form factor"),
                ("接口", "端口", "48 10/100/1000BASE-T ports, 2 SFP+ ports, 2 HDMI stacking ports"),
                ("性能", "交换", "Switch Fabric Capacity 176.0 Gb/s, Forwarding Rate 100.2 Mpps")),
           "pc5500"),
    series("NET-01816", "PowerConnect 5548P", U5500,
           "1U；48 个千兆电口，外接电源时每口最多 15.4W PoE；交换容量 176.0Gbps",
           "PoE 句子点名 5548P，并写明要可选外接电源。没有抄 5524 的 24 口。",
           rows(("结构", "高度", "1U, rack-mounting kit included"),
                ("接口", "端口", "48 10/100/1000BASE-T ports, 2 SFP+ ports, 2 HDMI stacking ports"),
                ("电源", "PoE", "PoE up to 15.4 watts per port with optional external power supply"),
                ("性能", "交换", "Switch Fabric Capacity 176.0 Gb/s, Forwarding Rate 100.2 Mpps")),
           "pc5500"),
    series("NET-01817", "PowerConnect 6024", U6024,
           "1U；24 个千兆电口加 8 个 SFP 组合槽，可用口仍是 24 个；交换容量 48Gbps",
           "6024 规格书写 24 个电口和 8 个组合 SFP，可用口合计 24 个。没有抄 6024F 的 24 个光口。",
           rows(("结构", "高度", "1U, rack-mounting kit included"),
                ("接口", "端口", "24 10/100/1000BASE-T ports, 8 Gigabit Ethernet SFP combo slots, 24 usable ports"),
                ("性能", "交换", "switching capacity of 48 Gbps, forwarding rate 35.6 Mpps")),
           "pc6024"),
    series("NET-01818", "PowerConnect 6224", U6200,
           "1U；24 个千兆电口加 4 个 SFP 组合口；交换容量 136Gbps 写在规格文本里",
           "6224 与 6224P 共用 24 个电口和 136Gb/s。万兆上行模块是选配。没有写 PoE，也没有抄 6224F 的光口。",
           rows(("结构", "高度", "1U, rack-mounting kit included"),
                ("接口", "端口", "24 10/100/1000BASE-T ports, 4 SFP combo ports"),
                ("接口", "扩展", "10 Gigabit Ethernet uplink modules (optional)"),
                ("性能", "交换", "Switch Fabric Capacity 136 Gb/s, Forwarding Rate 95 Mpps")),
           "pc6200"),
    series("NET-01819", "PowerConnect 6224F", U6200,
           "1U；24 个 1000-SX 或 1000-LX 光口，另有组合口；最多 4 个万兆口是选配",
           "6224F 列是光口。规格书这一列没有单独印交换容量，不把 6224 的 136Gb/s 或 6248 的 184Gb/s 抄过来。",
           rows(("结构", "高度", "1U form factor"),
                ("接口", "端口", "24 1000-SX or 1000-LX ports, 4 Combo SFP or 10/100/1000 ports"),
                ("接口", "扩展", "Up to 4 10-Gigabit Ethernet Ports")),
           "pc6200"),
    series("NET-01820", "PowerConnect 6224P", U6200,
           "1U；24 个千兆电口，外接电源时每口最多 15.4W PoE；交换容量 136Gbps",
           "PoE 句子点名 6224P。端口和 136Gb/s 与 6224 相同，没有抄 6248P 的 48 口。",
           rows(("结构", "高度", "1U, rack-mounting kit included"),
                ("接口", "端口", "24 10/100/1000BASE-T ports, 4 SFP combo ports"),
                ("电源", "PoE", "PoE up to 15.4 watts per port on all 24 ports with optional external power supply"),
                ("性能", "交换", "Switch Fabric Capacity 136 Gb/s, Forwarding Rate 95 Mpps")),
           "pc6200"),
    series("NET-01821", "PowerConnect 6248", U6200,
           "1U；48 个千兆电口加 4 个 SFP 组合口；交换容量 184Gbps 写在规格文本里",
           "6248 与 6248P 共用 48 个电口和 184Gb/s。没有写 PoE，也没有抄 6224 的 136Gb/s。",
           rows(("结构", "高度", "1U, rack-mounting kit included"),
                ("接口", "端口", "48 10/100/1000BASE-T ports, 4 SFP combo ports"),
                ("接口", "扩展", "10 Gigabit Ethernet uplink modules (optional)"),
                ("性能", "交换", "Switch Fabric Capacity 184 Gb/s, Forwarding Rate 131 Mpps")),
           "pc6200"),
    series("NET-01822", "PowerConnect 6248P", U6200,
           "1U；48 个千兆电口，外接电源时每口最多 15.4W PoE；交换容量 184Gbps",
           "PoE 句子点名 6248P。没有抄 6224P 的 24 口。",
           rows(("结构", "高度", "1U, rack-mounting kit included"),
                ("接口", "端口", "48 10/100/1000BASE-T ports, 4 SFP combo ports"),
                ("电源", "PoE", "PoE up to 15.4 watts per port on all 48 ports with optional external power supply"),
                ("性能", "交换", "Switch Fabric Capacity 184 Gb/s, Forwarding Rate 131 Mpps")),
           "pc6200"),
    series("NET-01823", "PowerConnect 7048", U7000,
           "1U；48 个千兆电口加 4 个组合口；扩展模块是选配",
           "7000 规格书把 7048 写成 48 个电口和 4 个组合口。PoE+ 只写在 7048P，不抄到 7048。系列最多 224Gbps 不记成这一台的交换容量。",
           rows(("结构", "高度", "1U, rack-mounting kit included"),
                ("接口", "端口", "7048: 48 line-rate 10/100M/1GBase-T ports, 4 combo ports"),
                ("接口", "扩展", "optional dual expansion modules")),
           "pc7000"),
    series("NET-01824", "PowerConnect 8024F", U8024,
           "1U；24 个 SFP+ 加 4 个电口组合口；交换容量最多 480Gbps 写在规格文本里",
           "8000 规格书把 8024F 单独写成 24 个 SFP+。没有抄 8024 的 24 个 10GBASE-T。最多 480Gbps 是这一行的共享数字。",
           rows(("结构", "高度", "1U form factor"),
                ("接口", "端口", "8024F: 24x SFP+ 1Gb/10Gb with 4x Combo Ports of 100M/1Gb/10GBase-T"),
                ("性能", "交换", "Total Switch Fabric Capacity up to 480 Gbps, forwarding Rate 357.14 Mpps")),
           "pc8024"),
    series("NET-01825", "PowerConnect 8132", U8100,
           "1U；24 个 10GBASE-T 口；通过选配模块最多到 32 口写在规格文本里",
           "8100 订购说明把 8132 写成 24 个 10GBase-T。选配 40GbE 模块带来的最多 32 口不算已配置。没有抄 8132F 的 SFP+。",
           rows(("结构", "高度", "compact 1U form factor"),
                ("接口", "端口", "PowerConnect 8132, 24x 10GBase-T ports"),
                ("接口", "扩展", "up to 32 ports max via optional 40GbE Module")),
           "pc8100"),
    series("NET-01826", "PowerConnect 8132F", U8100,
           "1U；24 个 10GbE SFP+；通过选配模块最多到 32 口写在规格文本里",
           "8132F 的基础口是 SFP+。没有抄 8132 的 10GBase-T，也没有抄 8164 的 48 口。",
           rows(("结构", "高度", "compact 1U form factor"),
                ("接口", "端口", "PowerConnect 8132F, 24x 10GbE SFP+ base ports"),
                ("接口", "扩展", "up to 32 ports max via optional 40GbE Module")),
           "pc8100"),
    series("NET-01827", "PowerConnect 8164", U8100,
           "1U；48 个 10GBase-T 加 2 个 40GbE；通过选配模块最多到 64 口写在规格文本里",
           "8164 的基础配置写了 2 个 40GbE。最多 64 口来自选配模块，不记成已配置口数。没有抄 8132F。",
           rows(("结构", "高度", "compact 1U form factor"),
                ("接口", "端口", "PowerConnect 8164, 48x 10GBase-T + 2x 40GbE base ports"),
                ("接口", "扩展", "up to 64 ports max via optional 40GbE Module")),
           "pc8100"),
    exact("NET-01833", "S4048-ON", US4048,
          "1RU；48 个 1/10GbE SFP+ 加 6 个 40GbE；1.44Tbps 写在规格文本里",
          "规格书标题是 S4048-ON。没有抄 S4048T-ON 的电口，也没有写到库内不带 -ON 的 S4048。",
          rows(("结构", "高度", "Size: 1RU"),
               ("接口", "端口", "48 dual-speed 1/10GbE (SFP+) ports and six 40GbE QSFP+ uplinks"),
               ("性能", "交换", "1.44Tbps full-duplex non-blocking switching fabric")),
          "s4048", 1.0),
    exact("NET-01840", "S4810-ON", US4810,
          "1RU；48 个 1/10GbE SFP+ 加 4 个 40GbE；1.28Tbps 写在规格文本里",
          "规格书标题是 S4810-ON。4 个 40GbE 不改成 S4048-ON 的 6 个。库内不带 -ON 的 S4810 不写这一份。",
          rows(("结构", "高度", "1RU"),
               ("接口", "端口", "48 dual speed 1/10GbE (SFP+) ports and four 40GbE QSFP+ uplinks"),
               ("性能", "交换", "1.28Tbps full-duplex non-blocking switching fabric")),
          "s4810", 1.0),
    exact("NET-01846", "S6010-ON", US6010,
          "1RU；32 个 40GbE，或者 96 个 10GbE 再加 8 个 40GbE；2.56Tbps 写在规格文本里",
          "S6010-ON 规格书把两种端口写法并列。不选成单一已配置口数，也不抄 S6000-ON。",
          rows(("结构", "高度", "1RU"),
               ("接口", "端口", "32 ports of 40GbE or 96 ports of 10GbE and eight ports of 40GbE"),
               ("性能", "交换", "Up to 2.56Tbps of switching I/O bandwidth")),
          "s6010", 1.0),
]

UNWRITTEN = [
    miss("NET-01829", "S3048", "待核", US3048, "规格书型号是 S3048-ON。库内没有 -ON，不把 48 个电口抄过来。"),
    miss("NET-01832", "S4048", "待核", US4048, "规格书型号是 S4048-ON。库内没有 -ON，不抄 48 个 SFP+。"),
    miss("NET-01834", "S4048T", "待核", US4048T, "规格书型号是 S4048T-ON。库内没有 -ON，不抄电口。"),
    miss("NET-01839", "S4810", "待核", US4810, "规格书标题是 S4810-ON。库内型号没有 -ON，不把这一份写进来。"),
]
UNWRITTEN += [
    miss(sid, model, "仍未找到", None, "这次没有下到点名该型号的规格页。不从带 -ON、F 或 P 的相邻型号抄。")
    for sid, model in [
        ("NET-01828", "S1220"),
        ("NET-01830", "S3124"),
        ("NET-01831", "S3148"),
        ("NET-01835", "S4112F"),
        ("NET-01836", "S4128F-ON"),
        ("NET-01837", "S4128T"),
        ("NET-01838", "S4148T"),
        ("NET-01841", "S4820T"),
        ("NET-01842", "S5224F"),
        ("NET-01843", "S5232F"),
        ("NET-01844", "S5248F-ON"),
        ("NET-01847", "S6100-ON"),
        ("NET-01848", "ACS6000-BLADE-S"),
        ("NET-01849", "ACS6000-GC"),
        ("NET-01850", "ACS6000-GM"),
        ("NET-01851", "ACS6000-MS"),
    ]
]
for row in UNWRITTEN:
    if row["model"].startswith("ACS"):
        row["brand"] = DP
UNWRITTEN += [
    miss(sid, model, "仍未找到", UADX, "官网彩页列了 ADX3000-GC 等型号，没有这个 Blade 型号。不把 GC 的口数抄过来。", DP)
    for sid, model in [
        ("NET-01852", "ADX3000-Blade"),
        ("NET-01853", "ADX3000-Blade-17A"),
        ("NET-01854", "ADX3000-Blade-17E"),
    ]
]


def blob(fields) -> str:
    return "\n".join(value for _, _, value in fields)


def check_lists() -> None:
    ids = [row["standard_id"] for row in WRITTEN + UNWRITTEN]
    expect = [f"NET-{num:05d}" for num in range(1804, 1855) if f"NET-{num:05d}" not in SKIPPED]
    if sorted(ids, key=lambda sid: int(sid.split("-")[1])) != expect:
        raise RuntimeError(f"不是这 50 条: {sorted(set(expect) - set(ids))} extra {sorted(set(ids) - set(expect))}")
    text = {row["standard_id"]: blob(row["fields"]) for row in WRITTEN}
    if "24 10/100BASE-T" not in text["NET-01804"] or "12.8 Gbps" not in text["NET-01804"] or "PoE" in text["NET-01804"] or "48 10/100" in text["NET-01804"]:
        raise RuntimeError("3524 抄了 P 或 3548")
    if "PoE" not in text["NET-01805"] or "EPS-470" in text["NET-01805"] or "48 10/100" in text["NET-01805"]:
        raise RuntimeError("3524P 抄了 3548P")
    if "48 10/100BASE-T" not in text["NET-01806"] or "17.6 Gbps" not in text["NET-01806"] or "PoE" in text["NET-01806"]:
        raise RuntimeError("3548 写了 PoE")
    if "EPS-470" not in text["NET-01807"] or "PoE" not in text["NET-01807"] or "12.8" in text["NET-01807"]:
        raise RuntimeError("3548P 抄了 3524")
    if "two GBIC" not in text["NET-01808"] or "24 Gbps" not in text["NET-01808"] or "48 10" in text["NET-01808"]:
        raise RuntimeError("5012 口数不对")
    if "6 external" not in text["NET-01809"] or "10 internal" not in text["NET-01809"] or "1U" in text["NET-01809"]:
        raise RuntimeError("5316M 写成了机架高度")
    if "4 SFP" not in text["NET-01810"] or "up to 48 Gbps" not in text["NET-01810"]:
        raise RuntimeError("5324 缺交换容量")
    if "24 10/100/1000" not in text["NET-01811"] or "48.0 Gb/s" not in text["NET-01811"] or "96.0" in text["NET-01811"]:
        raise RuntimeError("5424 抄了 5448")
    if "48 10/100/1000" not in text["NET-01812"] or "96.0 Gb/s" not in text["NET-01812"] or "48.0" in text["NET-01812"]:
        raise RuntimeError("5448 抄了 5424")
    if "24 10/100/1000" not in text["NET-01813"] or "128.0 Gb/s" not in text["NET-01813"] or "PoE" in text["NET-01813"] or "176.0" in text["NET-01813"]:
        raise RuntimeError("5524 抄了 P 或 5548")
    if "PoE" not in text["NET-01814"] or "128.0 Gb/s" not in text["NET-01814"] or "48 10" in text["NET-01814"]:
        raise RuntimeError("5524P 抄了 5548")
    if "48 10/100/1000" not in text["NET-01815"] or "176.0 Gb/s" not in text["NET-01815"] or "PoE" in text["NET-01815"] or "128.0" in text["NET-01815"]:
        raise RuntimeError("5548 写了 PoE")
    if "PoE" not in text["NET-01816"] or "176.0 Gb/s" not in text["NET-01816"] or "24 10" in text["NET-01816"]:
        raise RuntimeError("5548P 抄了 5524")
    if "8 Gigabit Ethernet SFP" not in text["NET-01817"] or "48 Gbps" not in text["NET-01817"] or "6024F" in text["NET-01817"]:
        raise RuntimeError("6024 抄了光口款")
    if "24 10/100/1000" not in text["NET-01818"] or "136 Gb/s" not in text["NET-01818"] or "PoE" in text["NET-01818"] or "1000-SX" in text["NET-01818"]:
        raise RuntimeError("6224 抄了 F 或 P")
    if "1000-SX" not in text["NET-01819"] or "136 Gb/s" in text["NET-01819"] or "184 Gb/s" in text["NET-01819"] or "48 10" in text["NET-01819"]:
        raise RuntimeError("6224F 抄了电口交换容量")
    if "PoE" not in text["NET-01820"] or "136 Gb/s" not in text["NET-01820"] or "48 10" in text["NET-01820"]:
        raise RuntimeError("6224P 抄了 6248")
    if "48 10/100/1000" not in text["NET-01821"] or "184 Gb/s" not in text["NET-01821"] or "PoE" in text["NET-01821"] or "136" in text["NET-01821"]:
        raise RuntimeError("6248 写了 PoE")
    if "PoE" not in text["NET-01822"] or "184 Gb/s" not in text["NET-01822"] or "24 10" in text["NET-01822"]:
        raise RuntimeError("6248P 抄了 6224")
    if "7048:" not in text["NET-01823"] or "PoE" in text["NET-01823"] or "30.8" in text["NET-01823"]:
        raise RuntimeError("7048 抄了 PoE")
    if "8024F:" not in text["NET-01824"] or "24x SFP+" not in text["NET-01824"] or "8024: 24x 10GBASE-T" in text["NET-01824"]:
        raise RuntimeError("8024F 抄了电口款")
    if "24x 10GBase-T" not in text["NET-01825"] or "SFP+" in text["NET-01825"] or "48x" in text["NET-01825"]:
        raise RuntimeError("8132 抄了 F 或 8164")
    if "24x 10GbE SFP+" not in text["NET-01826"] or "10GBase-T" in text["NET-01826"] or "48x" in text["NET-01826"]:
        raise RuntimeError("8132F 抄了电口")
    if "48x 10GBase-T" not in text["NET-01827"] or "2x 40GbE" not in text["NET-01827"] or "SFP+" in text["NET-01827"]:
        raise RuntimeError("8164 抄了 8132F")
    if "six 40GbE" not in text["NET-01833"] or "1RU" not in text["NET-01833"] or "BASE-T" in text["NET-01833"] or "1.28Tbps" in text["NET-01833"]:
        raise RuntimeError("S4048-ON 抄了电口或 4810")
    if "four 40GbE" not in text["NET-01840"] or "1.28Tbps" not in text["NET-01840"] or "six 40" in text["NET-01840"] or "2.56" in text["NET-01840"]:
        raise RuntimeError("S4810-ON 抄了相邻型号")
    if "32 ports of 40GbE" not in text["NET-01846"] or "2.56Tbps" not in text["NET-01846"] or "48 dual" in text["NET-01846"] or "S6000" in text["NET-01846"]:
        raise RuntimeError("S6010 抄了 S6000 或 S4048")
    counts = {}
    for row in WRITTEN + UNWRITTEN:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"完全匹配": 5, "系列级参数": 21, "三方": 1, "待核": 4, "仍未找到": 19}:
        raise RuntimeError(counts)
    for row in WRITTEN + UNWRITTEN:
        if row.get("note") and len(row["note"]) > 255:
            raise RuntimeError(row["model"])


def install_pdfs() -> dict[str, str]:
    saved = {}
    for key, (source, relative) in PDFS.items():
        data = source.read_bytes()
        if not data.startswith(b"%PDF-") or len(data) < 10000:
            raise RuntimeError(relative)
        for root in PDF_ROOTS:
            dest = root / relative
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not dest.exists() or dest.read_bytes()[:5] != b"%PDF-":
                shutil.copyfile(source, dest)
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


def apply(db: Session) -> None:
    check_lists()
    pdfs = install_pdfs()
    prices = {}
    for row in WRITTEN + UNWRITTEN:
        device = one(db, row["standard_id"])
        if device.model != row["model"] or device.manufacturer != row["brand"] or device.spec_product_id or device.is_archived:
            raise RuntimeError(f"{row['standard_id']} 不能写 {device.model!r} {device.manufacturer!r}")
        prices[row["standard_id"]] = (device.template_id, device.original_price, device.rack_units)
    kept = one(db, "NET-01845")
    if kept.model != "S6000-ON" or kept.spec_product_id != 38286:
        raise RuntimeError("S6000-ON")
    dump_database()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        relative = pdfs.get(row["pdf"]) if row["pdf"] else None
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=device.manufacturer, series=device.series, model=device.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["source_name"], page_url=row["url"], collect_date="2026-12-16",
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"],
            pdf_filename=relative,
        )
        db.add(spec)
        db.flush()
        for index, (section, name, value) in enumerate(row["fields"]):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        device.spec_product_id = spec.id
        device.spec_match_method = row["method"]
        device.source_level = row["level"]
        device.source_url = row["url"]
        device.evidence_file = relative
        device.spec_summary = row["summary"]
        if row["rack"] is not None:
            device.rack_units = row["rack"]
        device.switching_cap_gbps = None
        device.downlink_ports = None
        device.uplink_ports = None
    db.flush()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        template_id, original_price, old_rack = prices[row["standard_id"]]
        expect_rack = row["rack"] if row["rack"] is not None else old_rack
        if device.template_id != template_id or device.original_price != original_price or float(device.rack_units or 0) != float(expect_rack or 0):
            raise RuntimeError(f"{row['standard_id']} 价格或高度被改")
        if device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports:
            raise RuntimeError(row["standard_id"])
    for row in UNWRITTEN:
        if one(db, row["standard_id"]).spec_product_id:
            raise RuntimeError(row["standard_id"])
    kept = one(db, "NET-01845")
    if kept.spec_product_id != 38286 or kept.model != "S6000-ON":
        raise RuntimeError("S6000-ON 被改")
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, third_ws, pending, alias = wb["明细"], wb["参数明细"], wb["三方来源"], wb["待核"], wb["并入别名"]
    if detail.max_row != 1368 or detail.cell(1368, 2).value != "NET-01803" or detail.cell(1319, 2).value != "NET-01753" or detail.cell(1318, 2).value != "NET-01752":
        raise SystemExit("明细边界不对")
    if detail.cell(440, 5).value != "写法偏差改名" or alias.cell(2, 2).value != "NET-00008" or pending.cell(2, 2).value != "NET-00122":
        raise SystemExit("前序行被改")
    if third_ws.max_row != 294 or pending.max_row != 145 or alias.max_row != 31:
        raise SystemExit("附表边界不对")
    tail = [detail.cell(1368, col).value for col in range(1, 17)]
    existing = {detail.cell(row, 2).value for row in range(2, detail.max_row + 1)}
    third_added = pending_added = 0
    for row in sorted(WRITTEN + UNWRITTEN, key=lambda item: int(item["standard_id"].split("-")[1])):
        if row["standard_id"] in existing or row["standard_id"] in SKIPPED:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        relative = PDFS[row["pdf"]][1] if row.get("pdf") else None
        excel_row = detail.max_row + 1
        values = [
            "网络", row["standard_id"], row["brand"], row["model"], row["disposition"], row["model"], "",
            row.get("url"), relative, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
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
            excel_row = third_ws.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["source_name"], row["url"], "低", row["basis"]], 1):
                _put(third_ws, excel_row, col, cell)
        elif row["disposition"] == "待核":
            pending_added += 1
            excel_row = pending.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row.get("url"), row["basis"]], 1):
                _put(pending, excel_row, col, cell)
    new_ids = [detail.cell(row, 2).value for row in range(1369, 1419)]
    if detail.max_row != 1418 or detail.cell(1369, 2).value != "NET-01804" or detail.cell(1418, 2).value != "NET-01854":
        raise SystemExit(f"追加不对 {detail.max_row} {detail.cell(1369, 2).value} {detail.cell(1418, 2).value}")
    if [detail.cell(1368, col).value for col in range(1, 17)] != tail or "NET-01845" in new_ids or third_added != 1 or pending_added != 4:
        raise SystemExit(f"数量不对 三方{third_added} 待核{pending_added}")
    if third_ws.max_row != 295 or pending.max_row != 149 or alias.max_row != 31:
        raise SystemExit("附表行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third_ws.auto_filter.ref = f"A1:H{third_ws.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-01804 至 NET-01854 跳过已有规格的 S6000-ON 后这 50 条：完全匹配 5，系列级参数 21，三方 1，仍未找到 19，待核 4，并入别名 0。PoE 和 -ON 后缀没有混用。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)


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
