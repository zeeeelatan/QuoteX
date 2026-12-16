"""补 NET-01753 到 NET-01803 里还没有规格页的 50 条。

戴尔系列表只抄该型号自己的列。PoE、光口和 ON 后缀没有独立列时不混抄。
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
BATCH = "网络规格补采20261216-b26"
DELL = "戴尔&易安信/DELL&EMC"
TMP = Path("/tmp/spec50t")
PDF_ROOTS = [
    ROOT / "data" / "device_specs" / "pdfs",
    Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs"),
]
N2000_SRC = PDF_ROOTS[1] / "网络-戴尔_易安信/ESG-Dell-Networking-N2000-Series-Spec-Sheet-English.pdf"
PDFS = {
    "s55": (TMP / "s55.pdf", "网络-戴尔/force10-s55-install.pdf"),
    "z9000": (TMP / "z9000.pdf", "网络-戴尔/z9000-spec-sheet.pdf"),
    "z9100": (TMP / "z9100.pdf", "网络-戴尔/z9100-on-spec-sheet.pdf"),
    "mx5108": (TMP / "mx5108.pdf", "网络-戴尔/mx5108n-spec-sheet.pdf"),
    "mx7116": (TMP / "mx7116.pdf", "网络-戴尔/mx7116n-spec-sheet.pdf"),
    "mx9116": (TMP / "mx9116.pdf", "网络-戴尔/mx9116n-spec-sheet.pdf"),
    "n1500": (TMP / "n1500.pdf", "网络-戴尔/n1500-series.pdf"),
    "n2000": (N2000_SRC, "网络-戴尔_易安信/ESG-Dell-Networking-N2000-Series-Spec-Sheet-English.pdf"),
    "n3000": (TMP / "n3000b.pdf", "网络-戴尔/n3000-series.pdf"),
    "n4000": (TMP / "n4000.pdf", "网络-戴尔/n4000-series.pdf"),
    "xseries": (TMP / "xseries.pdf", "网络-戴尔/x-series.pdf"),
    "pc2800": (TMP / "pc2800.pdf", "网络-戴尔/powerconnect-2800.pdf"),
    "pc3400": (TMP / "pc3400.pdf", "网络-戴尔/powerconnect-3400.pdf"),
}
US55 = "https://dl.dell.com/manuals/all-products/esuprt_ser_stor_net/esuprt_force10/force10-s55_user%27s%20guide_en-us.pdf"
UZ9000 = "https://i.dell.com/sites/doccontent/shared-content/data-sheets/en/Documents/Dell_Force10_Z9000_Spec_Sheet.pdf"
UZ9100 = "https://i.dell.com/sites/doccontent/shared-content/data-sheets/en/documents/dell-networking-z9100-spec-sheet.pdf"
UMX5108 = "https://i.dell.com/sites/csdocuments/Product_Docs/en/DellEMCNetworkingMX5108nSpecSheet.pdf"
UMX7116 = "https://i.dell.com/sites/csdocuments/Product_Docs/en/DellEMCNetworkingMX7116nSpecSheet.pdf"
UMX9116 = "https://i.dell.com/sites/csdocuments/Product_Docs/en/DellEMCNetworkingMX9116nSpecSheet.pdf"
UN1500 = "https://i.dell.com/sites/doccontent/shared-content/data-sheets/en/Documents/Dell_Networking_N1500_Series_SpecSheet.pdf"
UN2000 = "https://i.dell.com/sites/doccontent/shared-content/data-sheets/en/Documents/ESG-Dell-Networking-N2000-Series-Spec-Sheet-English.pdf"
UN3000 = "https://cdn.accentuate.io/8186770161976/8155358527573/Dell-PowerSwitch-N3000-Series-Spec-Sheet-v1678466748796.pdf"
UN4000 = "https://i.dell.com/sites/doccontent/shared-content/data-sheets/en/Documents/Dell_Networking_N4000_Series_SpecSheet.pdf"
UX = "https://i.dell.com/sites/doccontent/shared-content/data-sheets/en/Documents/Dell_Networking_X-Series_Spec_Sheet.pdf"
U2800 = "https://i.dell.com/sites/csdocuments/Shared-Content_data-Sheets_Documents/en/Dell_PowerConnect_2800_Series_Spec_Sheet.pdf"
U3400 = "https://www.andovercg.com/datasheets/dell-powerconnect-3400-series-switches.pdf"
SKIPPED = {"NET-01763"}


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def item(**kwargs):
    kwargs.setdefault("rack", None)
    kwargs.setdefault("pdf", None)
    kwargs.setdefault("fields", [])
    kwargs.setdefault("brand", DELL)
    return kwargs


def series(standard_id, model, url, summary, basis, fields, pdf, rack=None):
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


def miss(standard_id, model, disposition, url, basis):
    return item(standard_id=standard_id, model=model, disposition=disposition, url=url, basis=basis)


WRITTEN = [
    series("NET-01753", "S55", US55,
           "1U；44 个千兆电口加 4 个 SFP，两个扩展槽是选配",
           "S55 安装指南把这台写成 44 个 10/100/1000 口、4 个 SFP，并写明标准 1U。订货号是 S55T 系列，库内型号不改。选配模块不算已配置口。",
           rows(("结构", "高度", "Standard 1U chassis height"),
                ("接口", "端口", "44 built-in 10/100/1000 Base-T ports, four SFP ports"),
                ("接口", "扩展", "two optional module slots")),
           "s55", 1.0),
    exact("NET-01754", "Z9000", UZ9000,
          "2RU；32 个 40GbE，拆成 128 个 10GbE 写在规格文本里",
          "Z9000 规格书写 2RU、32 个 40GbE QSFP+，用分支线可以扩到 128 个 10GbE。2.5Tbps 留在文本里。没有抄 Z9100。",
          rows(("结构", "高度", "2RU"),
               ("接口", "端口", "32 x 40GbE ports, expandable to 128 x 10GbE with breakout cables"),
               ("性能", "交换", "2.5Tbps full-duplex")),
          "z9000", 2.0),
    exact("NET-01755", "Z9100-ON", UZ9100,
          "1RU；最多 32 个 100GbE 等几种端口组合写在规格文本里",
          "Z9100-ON 规格书写 1RU，端口是最多 32 个 100GbE 或其他速率组合，不选成已配置口数。没有抄 Z9000 的 2.5Tbps。",
          rows(("结构", "高度", "1RU"),
               ("接口", "端口", "up to 32 ports of 100GbE, or 64 of 50GbE, or 32 of 40GbE, or 128 of 25GbE"),
               ("性能", "交换", "Up to 6.4Tbps switching I/O bandwidth")),
          "z9100", 1.0),
    exact("NET-01757", "MX5108n", UMX5108,
          "8 个内部 25GbE，另有 4 个万兆电口和上行光口；960Gbps 写在规格文本里",
          "MX5108n 规格书写 8 个内部 25GbE、4 个 10GBase-T、2 个 100GbE 和 1 个 40GbE。没有抄 MX7116n 的 16 个内部口。高度没有写成 U。",
          rows(("接口", "端口", "8 internal 25GbE ports, four 10G-BaseT, two QSFP28 100GbE, one QSFP+ 40GbE"),
               ("性能", "交换", "Up to 960Gbps switching I/O bandwidth"),
               ("结构", "形态", "PowerEdge MX Fabric A/B I/O sled")),
          "mx5108"),
    exact("NET-01758", "MX7116n", UMX7116,
          "16 个内部 25GbE 加 2 个 QSFP28-DD；不运行交换机操作系统",
          "MX7116n 规格书是光纤扩展模块，16 个内部 25GbE 和两个 QSFP28-DD。没有抄 MX9116n 的 6.4Tbps。",
          rows(("接口", "端口", "16 internal 25GbE ports, two QSFP28-DD uplink ports"),
               ("性能", "带宽", "400GbE bandwidth per MX7116n"),
               ("软件", "管理", "does not run an operating system")),
          "mx7116"),
    exact("NET-01759", "MX9116n", UMX9116,
          "16 个内部 25GbE 加 100GbE 上行；6.4Tbps 写在规格文本里",
          "MX9116n 规格书写 16 个内部 25GbE、4 个 QSFP28 100GbE 和 12 个 QSFP28-DD。交换带宽是最多 6.4Tbps。没有抄 MX5108n。",
          rows(("接口", "端口", "16 internal 25GbE ports, four QSFP28 100GbE ports, twelve QSFP28-DD ports"),
               ("性能", "交换", "Up to 6.4Tbps switching I/O bandwidth")),
          "mx9116"),
    series("NET-01761", "N1548", UN1500,
           "1RU；48 个千兆电口加 4 个 SFP+；交换容量 176Gbps 写在规格文本里",
           "N1500 规格书的 N1548 行是 48 个电口、4 个 SFP+、100W 电源。机箱栏写 1RU。没有抄 N1548P 的 600W。",
           rows(("结构", "高度", "1RU"),
                ("接口", "端口", "48x RJ45 10/100/1000Mb auto-sensing ports, 4x SFP+ ports"),
                ("电源", "电源", "1 integrated 100W PSU"),
                ("性能", "交换", "176Gbps full duplex, 164Mpps")),
           "n1500", 1.0),
    series("NET-01762", "N2024", UN2000,
           "1RU；24 个千兆电口加 2 个 SFP+；交换容量 172Gbps 写在规格文本里",
           "N2000 规格书的 N2024 行是 24 个电口和 2 个 SFP+，尺寸栏写 1RU。没有抄 N2048 的 48 口，也没有抄 N2024P 的 PoE。",
           rows(("结构", "高度", "1RU"),
                ("接口", "端口", "24x RJ45 10/100/1000 Mb auto-sensing ports, 2x SFP+"),
                ("电源", "电源", "100W AC"),
                ("性能", "交换", "172Gbps full duplex, 128Mpps")),
           "n2000", 1.0),
    series("NET-01766", "N3024", UN3000,
           "1RU；24 个千兆电口加 2 个 SFP+ 和 2 个组合口；交换容量 212Gbps 写在规格文本里",
           "N3000 规格书的 N3024 行是 24 个电口。没有抄 N3024F 的光口，也没有抄 N3024ET-ON 的 2Gb 内存。",
           rows(("结构", "高度", "1RU"),
                ("接口", "端口", "24x RJ45 10/100/1000Mb auto-sensing ports, 2x SFP+ ports, 2x GbE combo media ports"),
                ("性能", "交换", "212Gbps full duplex, 158Mpps")),
           "n3000", 1.0),
    series("NET-01767", "N3024ET-ON", UN3000,
           "1RU；24 个千兆电口，另写明 2Gb 内存；交换容量 212Gbps 写在规格文本里",
           "N3024ET-ON 行和 N3024 的端口相同，并多写了 2Gb 内存和 1Gb 闪存。内存不记成缓存。没有抄光口型号。",
           rows(("结构", "高度", "1RU"),
                ("接口", "端口", "24x RJ45 10/100/1000Mb auto-sensing ports, 2x SFP+ ports, 2x GbE combo media ports"),
                ("系统", "内存", "2Gb memory and 1Gb of flash"),
                ("性能", "交换", "212Gbps full duplex, 158Mpps")),
           "n3000", 1.0),
    series("NET-01768", "N3024F", UN3000,
           "1RU；24 个千兆 SFP 加 2 个 SFP+；交换容量 212Gbps 写在规格文本里",
           "N3024F 行是 24 个 SFP 光口，不是 N3024 的 24 个电口。",
           rows(("结构", "高度", "1RU"),
                ("接口", "端口", "24x 1000-SX or 1000-LX SFP GbE ports, 2x SFP+ ports, 2x GbE combo media ports"),
                ("性能", "交换", "212Gbps full duplex, 158Mpps")),
           "n3000", 1.0),
    series("NET-01769", "N3048", UN3000,
           "1RU；48 个千兆电口加 2 个 SFP+；交换容量 260Gbps 写在规格文本里",
           "N3048 行是 48 个电口、260Gbps。没有抄 N3024 的 24 口和 212Gbps。",
           rows(("结构", "高度", "1RU"),
                ("接口", "端口", "48x RJ45 10/100/1000Mb auto-sensing ports, 2x SFP+ ports, 2x GbE combo media ports"),
                ("性能", "交换", "260Gbps full duplex, 193Mpps")),
           "n3000", 1.0),
    series("NET-01770", "N4032", UN4000,
           "1RU；24 个万兆电口；交换容量 640Gbps 写在规格文本里",
           "N4032 行是 24 个万兆电口、640Gbps。没有抄 N4032F 的光口，也没有抄 N4064 的 1.28Tbps。",
           rows(("结构", "高度", "1RU"),
                ("接口", "端口", "24x 10GbE RJ45 auto-sensing fixed ports"),
                ("性能", "交换", "640Gbps full duplex, 476Mpps")),
           "n4000", 1.0),
    series("NET-01771", "N4032F", UN4000,
           "1RU；24 个万兆 SFP+；交换容量 640Gbps 写在规格文本里",
           "N4032F 行是 24 个 SFP+。没有抄 N4032 的电口。",
           rows(("结构", "高度", "1RU"),
                ("接口", "端口", "24x 10GbE SFP+ auto-sensing fixed ports"),
                ("性能", "交换", "640Gbps full duplex, 476Mpps")),
           "n4000", 1.0),
    series("NET-01772", "N4064", UN4000,
           "1RU；48 个万兆电口加 2 个 40GbE；交换容量 1.28Tbps 写在规格文本里",
           "N4064 行是 48 个万兆电口和 2 个 QSFP+，交换容量 1.28Tbps。没有抄 N4032 的 640Gbps。",
           rows(("结构", "高度", "1RU"),
                ("接口", "端口", "48x 10GbE RJ45 auto-sensing fixed ports, 2x 40GbE QSFP+ fixed ports"),
                ("性能", "交换", "1.28Tbps full duplex, 952Mpps")),
           "n4000", 1.0),
    series("NET-01773", "X1018", UX,
           "1RU 半宽；16 个千兆电口加 2 个 SFP；交换容量最多 36Gbps 写在规格文本里",
           "X 系列表的 X1018 列是 16 个电口和 2 个 SFP，机架栏写 1RU。PoE 只写在 X1018P 那一格，没有抄过来。",
           rows(("结构", "高度", "1RU, half width"),
                ("接口", "端口", "16 10/100/1000Base-T ports, 2 SFP"),
                ("性能", "交换", "Up to 36Gbps, 26.8Mpps")),
           "xseries", 1.0),
    series("NET-01774", "X1018P", UX,
           "1RU 半宽；16 个千兆电口，其中 PoE 预算写在规格文本里",
           "X1018P 和 X1018 的电口数相同，PoE 行单独写 16 个 PoE、最多 246W。没有抄 X1026P。",
           rows(("结构", "高度", "1RU, half width"),
                ("接口", "端口", "16 10/100/1000Base-T ports, 2 SFP"),
                ("电源", "PoE", "16 PoE, up to 246W total"),
                ("性能", "交换", "Up to 36Gbps, 26.8Mpps")),
           "xseries", 1.0),
    series("NET-01775", "X1026", UX,
           "1RU 半宽；24 个千兆电口加 2 个 SFP；交换容量最多 52Gbps 写在规格文本里",
           "X1026 列是 24 个电口和 2 个 SFP。没有抄 X1018 的 16 口，也没有写 PoE。",
           rows(("结构", "高度", "1RU, half width"),
                ("接口", "端口", "24 10/100/1000Base-T ports, 2 SFP"),
                ("性能", "交换", "Up to 52Gbps, 38.7Mpps")),
           "xseries", 1.0),
    series("NET-01776", "X1026P", UX,
           "1RU 半宽；24 个千兆电口，PoE 预算最多 369W 写在规格文本里",
           "X1026P 的 PoE 行是 24 个 PoE/PoE+、最多 369W。没有抄 X1052P 的 48 个电口。",
           rows(("结构", "高度", "1RU, half width"),
                ("接口", "端口", "24 10/100/1000Base-T ports, 2 SFP"),
                ("电源", "PoE", "24 PoE/PoE+, up to 369W total"),
                ("性能", "交换", "Up to 52Gbps, 38.7Mpps")),
           "xseries", 1.0),
    series("NET-01777", "X1052", UX,
           "1RU；48 个千兆电口加 4 个 SFP+；交换容量最多 176Gbps 写在规格文本里",
           "X1052 列是 48 个电口和 4 个 SFP/SFP+。PoE 只在 X1052P，没有抄过来。",
           rows(("结构", "高度", "1RU"),
                ("接口", "端口", "48 10/100/1000Base-T ports, 4 SFP/SFP+"),
                ("性能", "交换", "Up to 176Gbps, 131Mpps")),
           "xseries", 1.0),
    series("NET-01778", "X1052P", UX,
           "1RU；48 个千兆电口，其中 24 个 PoE；交换容量最多 176Gbps 写在规格文本里",
           "X1052P 的电口是 48 个，PoE 行是 24 个、最多 369W。没有把 48 个口都写成 PoE。",
           rows(("结构", "高度", "1RU"),
                ("接口", "端口", "48 10/100/1000Base-T ports, 4 SFP/SFP+"),
                ("电源", "PoE", "24 PoE/PoE+, up to 369W total"),
                ("性能", "交换", "Up to 176Gbps, 131Mpps")),
           "xseries", 1.0),
    series("NET-01779", "X4012", UX,
           "1RU 半宽；12 个 SFP/SFP+；交换容量最多 240Gbps 写在规格文本里",
           "X4012 列没有千兆电口，是 12 个 SFP/SFP+。没有抄 X1052 的 48 个电口。",
           rows(("结构", "高度", "1RU, half width"),
                ("接口", "端口", "12 SFP/SFP+"),
                ("性能", "交换", "Up to 240Gbps, 178.6Mpps")),
           "xseries", 1.0),
    series("NET-01794", "PowerConnect 2808", U2800,
           "1U；8 个千兆电口；交换容量 16Gbps 写在规格文本里",
           "2800 规格书的 2808 列是 8 个电口、16.0 Gbps。没有抄 2816。",
           rows(("结构", "高度", "1U"),
                ("接口", "端口", "8 10/100/1000BASE-T ports"),
                ("性能", "交换", "Switching capacity 16.0 Gbps, Forwarding Rate 11.9 Mpps")),
           "pc2800", 1.0),
    series("NET-01795", "PowerConnect 2816", U2800,
           "1U；16 个千兆电口；交换容量 32Gbps 写在规格文本里",
           "2816 列是 16 个电口、32.0 Gbps。没有抄 2824 的组合口。",
           rows(("结构", "高度", "1U"),
                ("接口", "端口", "16 10/100/1000BASE-T ports"),
                ("性能", "交换", "Switching capacity 32.0 Gbps, Forwarding Rate 23.7 Mpps")),
           "pc2800", 1.0),
    series("NET-01796", "PowerConnect 2824", U2800,
           "1U；24 个千兆电口加 2 个组合口；交换容量 48Gbps 写在规格文本里",
           "2824 列是 24 个电口和 2 个 Combo、48.0 Gbps。没有抄 2848 的 4 个 Combo 和 96 Gbps。",
           rows(("结构", "高度", "1U"),
                ("接口", "端口", "24 10/100/1000BASE-T ports, 2 Combo SFP or copper"),
                ("性能", "交换", "Switching capacity 48.0 Gbps, Forwarding Rate 35.6 Mpps")),
           "pc2800", 1.0),
    series("NET-01797", "PowerConnect 2848", U2800,
           "1U；48 个千兆电口加 4 个组合口；交换容量 96Gbps 写在规格文本里",
           "2848 列是 48 个电口和 4 个 Combo、96 Gbps。没有抄 2824 的 48.0 Gbps。",
           rows(("结构", "高度", "1U"),
                ("接口", "端口", "48 10/100/1000BASE-T ports, 4 Combo SFP or copper"),
                ("性能", "交换", "Switching capacity 96 Gbps, Forwarding Rate 71.4 Mpps")),
           "pc2800", 1.0),
    series("NET-01801", "PowerConnect 3424", U3400,
           "1U；24 个百兆电口加 2 个千兆电口和 2 个 SFP；交换容量 12.8Gbps 写在规格文本里",
           "3400 规格书把 PoE 限定在 3424P 和 3448P。3424 只写 24 个百兆口和 12.8 Gbps，不写 PoE。",
           rows(("结构", "高度", "1U"),
                ("接口", "端口", "24 10/100BASE-T ports, 2 RJ-45 10/100/1000BASE-T ports, 2 SFP slots"),
                ("性能", "交换", "Switching capacity 12.8 Gbps, Forwarding rate 9.5 Mpps")),
           "pc3400", 1.0),
    series("NET-01802", "PowerConnect 3448", U3400,
           "1U；48 个百兆电口加 2 个千兆电口和 2 个 SFP；交换容量 17.6Gbps 写在规格文本里",
           "3448 和 3448P 的端口行相同，但正文写 PoE 只在 P 款。3448 不写 PoE，也不抄 3424 的 12.8 Gbps。",
           rows(("结构", "高度", "1U"),
                ("接口", "端口", "48 10/100BASE-T ports, 2 RJ-45 10/100/1000BASE-T ports, 2 SFP slots"),
                ("性能", "交换", "Switching capacity 17.6 Gbps, Forwarding rate 13.1 Mpps")),
           "pc3400", 1.0),
    series("NET-01803", "PowerConnect 3448P", U3400,
           "1U；48 个百兆电口，并支持 802.3af PoE；交换容量 17.6Gbps 写在规格文本里",
           "3448P 使用和 3448 相同的端口行，PoE 只写在 P 款。满配 15.4W 需要 EPS-470，不写成已经带了这块电源。",
           rows(("结构", "高度", "1U"),
                ("接口", "端口", "48 10/100BASE-T ports, 2 RJ-45 10/100/1000BASE-T ports, 2 SFP slots"),
                ("电源", "PoE", "802.3af PoE; full 15.4W on every port requires EPS-470"),
                ("性能", "交换", "Switching capacity 17.6 Gbps, Forwarding rate 13.1 Mpps")),
           "pc3400", 1.0),
]

UNWRITTEN = [
    miss("NET-01756", "H9106-0PF", "待核",
         "https://i.dell.com/sites/csdocuments/shared-content_data-sheets_documents/en/dell-networking-h-series-director-class-switches-spec-sheet.pdf",
         "官方规格书型号是 H9106-OPF，库内是 H9106-0PF。0 和字母 O 对不上，不改名，也不写入。"),
    miss("NET-01760", "MXL10/40GbE", "仍未找到", None, "这次没有下载到点名 MXL 10/40GbE 的规格书。不从 MX9116n 抄。"),
    miss("NET-01764", "N2048F", "待核", UN2000, "N2000 规格书列了 N2024、N2048 和 N2048P，没有 N2048F 这一列。不把 N2048 的 48 个电口抄过来。"),
    miss("NET-01765", "N2224X", "待核",
         "https://i.dell.com/sites/csdocuments/Shared-Content_data-Sheets_Documents/en/us/dell-networking-n2200-powerswitch-specsheet.pdf",
         "规格书只列 N2224X-ON。库内型号没有 -ON，不把那一列写进来。"),
    miss("NET-01780", "Z9264-ON", "待核", None, "查到的规格书是 Z9264F-ON。库内型号没有 F，不选这一款写入。"),
]
UNWRITTEN += [
    miss(sid, model, "仍未找到", None, "没有找到这个 PowerConnect 型号自己的规格列。不从相邻口数或 PoE 款抄。")
    for sid, model in [
        ("NET-01781", "PowerConnect 2016"),
        ("NET-01782", "PowerConnect 2024"),
        ("NET-01783", "PowerConnect 2124"),
        ("NET-01784", "PowerConnect 2216"),
        ("NET-01785", "PowerConnect 2224"),
        ("NET-01786", "PowerConnect 2324"),
        ("NET-01787", "PowerConnect 2508"),
        ("NET-01788", "PowerConnect 2608"),
        ("NET-01789", "PowerConnect 2624"),
        ("NET-01790", "PowerConnect 2708"),
        ("NET-01791", "PowerConnect 2716"),
        ("NET-01792", "PowerConnect 2724"),
        ("NET-01793", "PowerConnect 2748"),
        ("NET-01798", "PowerConnect 3024"),
        ("NET-01799", "PowerConnect 3048"),
        ("NET-01800", "PowerConnect 3324"),
    ]
]


def blob(fields) -> str:
    return "\n".join(value for _, _, value in fields)


def check_lists() -> None:
    ids = [row["standard_id"] for row in WRITTEN + UNWRITTEN]
    expect = [f"NET-{num:05d}" for num in range(1753, 1804) if f"NET-{num:05d}" not in SKIPPED]
    if sorted(ids, key=lambda sid: int(sid.split("-")[1])) != expect or len(ids) != 50:
        raise RuntimeError(f"不是这 50 条: {len(ids)} {sorted(set(expect) - set(ids))} extra {sorted(set(ids) - set(expect))}")
    text = {row["standard_id"]: blob(row["fields"]) for row in WRITTEN}
    if "1U" not in text["NET-01753"] or "44" not in text["NET-01753"] or "32 x 40" in text["NET-01753"]:
        raise RuntimeError("S55 抄了 Z9000")
    if "2RU" not in text["NET-01754"] or "32 x 40GbE" not in text["NET-01754"] or "100GbE" in text["NET-01754"]:
        raise RuntimeError("Z9000 抄了 Z9100")
    if "1RU" not in text["NET-01755"] or "up to 32" not in text["NET-01755"] or "2.5Tbps" in text["NET-01755"]:
        raise RuntimeError("Z9100 抄了 Z9000")
    if "8 internal" not in text["NET-01757"] or "16 internal" in text["NET-01757"]:
        raise RuntimeError("MX5108 抄了 7116")
    if "16 internal" not in text["NET-01758"] or "6.4Tbps" in text["NET-01758"]:
        raise RuntimeError("MX7116 抄了 9116")
    if "6.4Tbps" not in text["NET-01759"] or "8 internal" in text["NET-01759"]:
        raise RuntimeError("MX9116 抄了 5108")
    if "4x SFP+" not in text["NET-01761"] or "600W" in text["NET-01761"] or "100W" not in text["NET-01761"]:
        raise RuntimeError("N1548 抄了 P 款")
    if "24x RJ45" not in text["NET-01762"] or "48x" in text["NET-01762"] or "PoE" in text["NET-01762"]:
        raise RuntimeError("N2024 抄了 48 口或 PoE")
    if "24x RJ45" not in text["NET-01766"] or "2Gb memory" in text["NET-01766"] or "1000-SX" in text["NET-01766"]:
        raise RuntimeError("N3024 抄了 ET 或 F")
    if "2Gb memory" not in text["NET-01767"] or "1000-SX" in text["NET-01767"]:
        raise RuntimeError("N3024ET 抄了光口")
    if "1000-SX" not in text["NET-01768"] or "24x RJ45" in text["NET-01768"]:
        raise RuntimeError("N3024F 抄了电口")
    if "48x RJ45" not in text["NET-01769"] or "260Gbps" not in text["NET-01769"] or "212Gbps" in text["NET-01769"]:
        raise RuntimeError("N3048 抄了 3024")
    if "24x 10GbE RJ45" not in text["NET-01770"] or "640Gbps" not in text["NET-01770"] or "1.28" in text["NET-01770"]:
        raise RuntimeError("N4032 抄了 4064")
    if "SFP+" not in text["NET-01771"] or "RJ45" in text["NET-01771"] or "1.28" in text["NET-01771"]:
        raise RuntimeError("N4032F 抄了电口")
    if "48x 10GbE RJ45" not in text["NET-01772"] or "1.28Tbps" not in text["NET-01772"] or "640Gbps" in text["NET-01772"]:
        raise RuntimeError("N4064 抄了 4032")
    if "16 10" not in text["NET-01773"] or "PoE" in text["NET-01773"] or "24 10" in text["NET-01773"]:
        raise RuntimeError("X1018 抄了 P 或 1026")
    if "16 PoE" not in text["NET-01774"] or "24 PoE" in text["NET-01774"]:
        raise RuntimeError("X1018P 抄了 1026P")
    if "24 10" not in text["NET-01775"] or "PoE" in text["NET-01775"] or "48 10" in text["NET-01775"]:
        raise RuntimeError("X1026 抄了 1052")
    if "24 PoE" not in text["NET-01776"] or "48 10" in text["NET-01776"]:
        raise RuntimeError("X1026P 抄了 1052")
    if "48 10" not in text["NET-01777"] or "PoE" in text["NET-01777"]:
        raise RuntimeError("X1052 抄了 P")
    if "24 PoE" not in text["NET-01778"] or "48 10" not in text["NET-01778"]:
        raise RuntimeError("X1052P 口数不对")
    if "12 SFP" not in text["NET-01779"] or "48 10" in text["NET-01779"]:
        raise RuntimeError("X4012 抄了电口")
    if "8 10" not in text["NET-01794"] or "16 10" in text["NET-01794"] or "16.0 Gbps" not in text["NET-01794"]:
        raise RuntimeError("2808 抄了 2816")
    if "16 10" not in text["NET-01795"] or "32.0 Gbps" not in text["NET-01795"] or "24 10" in text["NET-01795"]:
        raise RuntimeError("2816 抄了 2824")
    if "2 Combo" not in text["NET-01796"] or "48.0 Gbps" not in text["NET-01796"] or "96 Gbps" in text["NET-01796"]:
        raise RuntimeError("2824 抄了 2848")
    if "4 Combo" not in text["NET-01797"] or "96 Gbps" not in text["NET-01797"] or "48.0" in text["NET-01797"]:
        raise RuntimeError("2848 抄了 2824")
    if "24 10/100" not in text["NET-01801"] or "12.8 Gbps" not in text["NET-01801"] or "PoE" in text["NET-01801"]:
        raise RuntimeError("3424 写了 PoE")
    if "48 10/100" not in text["NET-01802"] or "17.6 Gbps" not in text["NET-01802"] or "PoE" in text["NET-01802"]:
        raise RuntimeError("3448 写了 PoE")
    if "PoE" not in text["NET-01803"] or "17.6 Gbps" not in text["NET-01803"] or "12.8" in text["NET-01803"]:
        raise RuntimeError("3448P 抄了 3424")
    counts = {}
    for row in WRITTEN + UNWRITTEN:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"完全匹配": 5, "系列级参数": 24, "待核": 4, "仍未找到": 17}:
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
    if not one(db, "NET-01763").spec_product_id:
        raise RuntimeError("N2048")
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
    kept = one(db, "NET-01763")
    if kept.spec_product_id != 44884 or kept.model != "N2048":
        raise RuntimeError("N2048 被改")
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, third_ws, pending, alias = wb["明细"], wb["参数明细"], wb["三方来源"], wb["待核"], wb["并入别名"]
    if detail.max_row != 1318 or detail.cell(1318, 2).value != "NET-01752" or detail.cell(1269, 2).value != "NET-01675":
        raise SystemExit("明细边界不对")
    if detail.cell(440, 5).value != "写法偏差改名" or alias.cell(2, 2).value != "NET-00008" or pending.cell(2, 2).value != "NET-00122":
        raise SystemExit("前序行被改")
    if third_ws.max_row != 294 or pending.max_row != 141 or alias.max_row != 31:
        raise SystemExit("附表边界不对")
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
    new_ids = {detail.cell(row, 2).value for row in range(1319, 1369)}
    if detail.max_row != 1368 or detail.cell(1319, 2).value != "NET-01753" or detail.cell(1368, 2).value != "NET-01803":
        raise SystemExit(f"追加不对 {detail.max_row} {detail.cell(1319, 2).value} {detail.cell(1368, 2).value}")
    if detail.cell(1318, 2).value != "NET-01752" or SKIPPED & new_ids or third_added != 0 or pending_added != 4:
        raise SystemExit(f"数量不对 三方{third_added} 待核{pending_added}")
    if third_ws.max_row != 294 or pending.max_row != 145 or alias.max_row != 31:
        raise SystemExit("附表行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third_ws.auto_filter.ref = f"A1:H{third_ws.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-01753 至 NET-01803 跳过已有规格的 N2048 后这 50 条：完全匹配 5，系列级参数 24，三方 0，仍未找到 17，待核 4，并入别名 0。PoE、光口和 ON 后缀没有混用。")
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
