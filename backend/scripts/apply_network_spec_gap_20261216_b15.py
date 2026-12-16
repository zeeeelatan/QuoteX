"""补 NET-01043 到 NET-01093 里还没有规格页的 50 条。

跳过已经有规格页的 NET-01074。只抄该型号自己的列。
外置天线和内置天线、PoE 出电和区域后缀没有混抄。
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
PDF_ROOTS = [
    ROOT / "data" / "device_specs" / "pdfs",
    Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs"),
]
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
BATCH = "网络规格补采20261216-b15"
AR = "安移通/ARUBA"
SKIPPED = {"NET-01074"}
SRC = Path("/tmp/spec50k")
PDFS = {
    "ap103": (SRC / "ap103.pdf", "网络-安移通/ds-ap103-series.pdf"),
    "ap100": (SRC / "ap100.pdf", "网络-安移通/ds-ap100-series.pdf"),
    "ap110": (SRC / "ap110.pdf", "网络-安移通/ds-ap110-series.pdf"),
    "ap130": (SRC / "ap130.pdf", "网络-安移通/ds-ap130-series.pdf"),
    "ap175": (SRC / "ap175d.pdf", "网络-安移通/ds-ap175-series.pdf"),
    "ap200": (SRC / "ap200d.pdf", "网络-安移通/ds-ap200-series.pdf"),
    "ap207": (SRC / "ap207.pdf", "网络-安移通/ds-ap207-series.pdf"),
    "ap210": (SRC / "ap210.pdf", "网络-安移通/ds-ap210-series.pdf"),
    "ap220": (SRC / "ap220d.pdf", "网络-安移通/ds-ap220-series.pdf"),
    "ap228": (SRC / "ap228.pdf", "网络-安移通/ds-ap228.pdf"),
    "ap270": (SRC / "ap270.pdf", "网络-安移通/ds-ap270-series.pdf"),
    "ap320": (SRC / "ap320d.pdf", "网络-安移通/ds-ap320-series.pdf"),
    "ap500": (SRC / "ap500.pdf", "网络-安移通/ds-ap500-series.pdf"),
    "ap530": (SRC / "ap530.pdf", "网络-安移通/ds-ap530-series.pdf"),
    "rap100": (SRC / "rap100.pdf", "网络-安移通/ds-rap100-series.pdf"),
    "rap155": (SRC / "rap155.pdf", "网络-安移通/ds-rap155.pdf"),
    "rap3": (SRC / "rap3.pdf", "网络-安移通/ds-rap3.pdf"),
    "rap5": (SRC / "rap5.pdf", "网络-安移通/ds-rap5wn.pdf"),
    "rap2": (SRC / "rap2.pdf", "网络-安移通/ds-rap2wg.pdf"),
    "c7000": (SRC / "c7000.pdf", "网络-安移通/ds-7000-series.pdf"),
    "c7200": (SRC / "c7200.pdf", "网络-安移通/ds-7200-series.pdf"),
    "oc1420": (SRC / "oc1420.pdf", "网络-安移通/ds-officeconnect-1420.pdf"),
    "aio11d": (SRC / "aio11d.pdf", "网络-安移通/ds-instant-on-ap11d.pdf"),
    "aio12": (SRC / "aio12.pdf", "网络-安移通/ds-instant-on-ap12.pdf"),
}
U103 = "https://www.securewirelessworks.co.uk/datasheets/ds_ap103series.pdf"
U100 = "https://revspace.nl/images/e/e1/DS_AP100Series.pdf"
U110 = "https://support.ocr.ca/Data/aruba/ap110series.pdf"
U130 = "https://www.gammasolutions.com/wp-content/uploads/pdf/DS_AP130Series.pdf"
U175 = "https://www.securewirelessworks.co.uk/datasheets/ds_ap175series.pdf"
U200 = "https://www.securewirelessworks.co.uk/datasheets/ds_ap200series.pdf"
U207 = "https://www.barcodesinc.com/media/pdf/Aruba/207.pdf"
U210 = "https://media.mayflex.com/downloads/SARU002/DS_AP210Series.pdf"
U220 = "https://media.mayflex.com/downloads/SARU002/DS_AP220Series.pdf"
U228 = "https://www.also.com/ec/cms5/media/img/2800_hpe_portal/documents_1/access_points/ds_ap228.pdf"
U270 = "https://cipam.com/wp-content/uploads/2023/10/ARUBA_AP270.pdf"
U320 = "https://media.mayflex.com/downloads/SARU002/DS_AP320Series.pdf"
U500 = "https://media.dustin.eu/media/d200001004274049/aruba-ap-505-rw-80211ax-poe-document.pdf"
U530 = "https://www.also.com/ec/cms5/media/img/2800_hpe_portal/documents_1/access_points/ds_ap530series.pdf"
U108 = "https://gzhls.at/blob/ldb/a/2/5/d/a2a087c2719c83551b0118461acd515ea980.pdf"
U155 = "https://isp.it-dialog.com.ua/assets/files/wlan/aruba/rap155/aruba-rap155-datasheet.pdf"
U3 = "https://www.securewirelessworks.co.uk/datasheets/ds_rap3.pdf"
U5 = "http://www.structuredweb.com/sw/swchannel/images/ProductCatalog/ProductPage/File/DS_RAP5WN.pdf"
U2 = "https://www.barcodesinc.com/media/pdf/Aruba/rap-2wg.pdf"
U7K = "https://cdn.blueally.com/securewirelessworks/datasheets/ds_7000series.pdf"
U72 = "https://buyrouterswitch.com/media/download_pdf/JW783A-brochure-datasheet-2.pdf"
U1420 = "https://www.dsd-dataservice.de/media/products/HPE%201420.pdf"
U1820 = "https://www.hpe.com/psnow/doc/c04518995.pdf"
U11 = "https://arubainstanton.com/files/DS_AIO_AP11.pdf"
U11D = "https://cdnssl.productinformation.net/images/BrandResources/5456/AP11D_Datasheet.pdf"
U12 = "https://cdnssl.productinformation.net/images/BrandResources/5456/AP12_Datasheet.pdf"
SAME = "规格书写明该 AP 与对应 IAP 的射频和天线相同，差别在 Instant 软件。"


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def item(**kwargs):
    kwargs.setdefault("rack", None)
    kwargs.setdefault("pdf", None)
    kwargs.setdefault("fields", [])
    return kwargs


def official(standard_id, model, disposition, url, summary, basis, fields, pdf=None, rack=None, site="Aruba"):
    return item(
        standard_id=standard_id, model=model, brand=AR, disposition=disposition, url=url,
        source_name=site, source_kind="官网", pdf=pdf, rack=rack, confidence="高",
        method="官网文档/型号段落", note="厂商文档该型号段落。", basis=basis, summary=summary, fields=fields,
    )


def series(standard_id, model, url, summary, basis, fields, pdf=None, rack=None, site="Aruba"):
    return official(standard_id, model, "系列级参数", url, summary, basis, fields, pdf, rack, site)


def exact(standard_id, model, url, summary, basis, fields, pdf=None, site="Aruba"):
    return official(standard_id, model, "完全匹配", url, summary, basis, fields, pdf, None, site)


def miss(standard_id, model, url, basis):
    return item(standard_id=standard_id, model=model, brand=AR, disposition="仍未找到", url=url, basis=basis)


WRITTEN = [
    series("NET-01043", "Aruba AP-135", U130, "3x3:3；内置下倾天线；2 个千兆口",
           "130 系列规格书把 AP-135 写成 6 根内置下倾天线。没有抄 AP-134 的 3 个 RP-SMA。802.3af 时第二个电口关闭。",
           rows(("无线", "射频", "双射频 802.11n 3x3，每射频最高 450Mbps"),
                ("无线", "天线", "6根内置下倾全向天线，2.4GHz 3.5dBi，5GHz 4.5dBi"),
                ("接口", "以太网", "2个10/100/1000BASE-T；802.3af 时第二口关闭"),
                ("电源", "供电", "802.3af/at PoE 或 12V 直流"),
                ("电源", "最大功耗", "12.5W")),
           "ap130"),
    series("NET-01044", "Aruba AP-175AC", U175, "室外 2x2:2；外置天线；交流供电",
           "订货行 AP-175AC 是外置天线和 100-240V 交流。电口可对外做 802.3af。没有抄 AP-175P 的 PoE+ 受电。",
           rows(("无线", "射频", "室外双射频 802.11n 2x2:2"),
                ("无线", "天线", "外置天线座"),
                ("电源", "供电", "100-240V 交流"),
                ("接口", "PoE出", "交流款的电口可对外提供 802.3af"),
                ("电源", "最大功耗", "18W，不含向外供电")),
           "ap175"),
    series("NET-01045", "Aruba AP-175P", U175, "室外 2x2:2；外置天线；802.3at 受电",
           "订货行 AP-175P 是外置天线和 802.3at PoE+。没有抄交流款的 100-240V，也没有写成对外供电。",
           rows(("无线", "射频", "室外双射频 802.11n 2x2:2"),
                ("无线", "天线", "外置天线座"),
                ("电源", "供电", "802.3at PoE+"),
                ("接口", "以太网", "1个10/100/1000BASE-T"),
                ("电源", "最大功耗", "18W")),
           "ap175"),
    series("NET-01046", "Aruba AP-204", U200, "2x2:2；2 个 RP-SMA",
           "200 系列把 AP-204 写成 2 个 RP-SMA。没有抄 AP-205 的 4 根内置天线和 4.0dBi。",
           rows(("无线", "天线", "2个RP-SMA，外置双频天线"),
                ("无线", "射频", "2.4GHz 最高 300Mbps，5GHz 最高 867Mbps，各 2x2 MIMO"),
                ("接口", "以太网", "1个10/100/1000BASE-T"),
                ("电源", "供电", "802.3af PoE 或 12V 直流"),
                ("电源", "最大功耗", "12.5W")),
           "ap200"),
    series("NET-01047", "Aruba AP-205", U200, "2x2:2；4 根内置下倾天线",
           "200 系列把 AP-205 写成 4 根内置下倾天线。没有抄 AP-204 的 RP-SMA。",
           rows(("无线", "天线", "4根内置下倾全向天线，2.4GHz 4.0dBi，5GHz 6.0dBi"),
                ("无线", "射频", "2.4GHz 最高 300Mbps，5GHz 最高 867Mbps，各 2x2 MIMO"),
                ("接口", "以太网", "1个10/100/1000BASE-T"),
                ("电源", "供电", "802.3af PoE 或 12V 直流"),
                ("电源", "最大功耗", "12.5W")),
           "ap200"),
    series("NET-01048", "Aruba AP-214", U210, "3x3:3；3 个 RP-SMA",
           "210 系列把 AP-214 写成 3 个 RP-SMA。没有抄 AP-215 的 6 根内置天线。",
           rows(("无线", "天线", "3个RP-SMA，外置双频天线"),
                ("无线", "射频", "2.4GHz 最高 450Mbps，5GHz 最高 1.3Gbps，各 3x3 MIMO"),
                ("接口", "以太网", "1个10/100/1000BASE-T"),
                ("电源", "供电", "802.3af/at PoE 或直流"),
                ("电源", "最大功耗", "14.9W")),
           "ap210"),
    series("NET-01049", "Aruba AP-215", U210, "3x3:3；6 根内置下倾天线",
           "210 系列把 AP-215 写成 6 根内置下倾天线。没有抄 AP-214 的 RP-SMA。",
           rows(("无线", "天线", "6根内置下倾全向天线"),
                ("无线", "射频", "2.4GHz 最高 450Mbps，5GHz 最高 1.3Gbps，各 3x3 MIMO"),
                ("接口", "以太网", "1个10/100/1000BASE-T"),
                ("电源", "供电", "802.3af/at PoE 或直流"),
                ("电源", "最大功耗", "14.9W")),
           "ap210"),
    series("NET-01050", "Aruba AP-224", U220, "3x3:3；3 个 RP-SMA；2 个千兆口",
           "220 系列把 AP-224 写成 3 个 RP-SMA。没有抄 AP-225 的 6 根内置天线。",
           rows(("无线", "天线", "3个RP-SMA，外置双频天线"),
                ("无线", "射频", "2.4GHz 最高 600Mbps，5GHz 最高 1.3Gbps，各 3x3 MIMO"),
                ("接口", "以太网", "2个10/100/1000BASE-T"),
                ("电源", "供电", "802.3af/at PoE 或 12V 直流"),
                ("电源", "最大功耗", "PoE 不受限 17W；直流不受限 15.5W")),
           "ap220"),
    series("NET-01051", "Aruba AP-225", U220, "3x3:3；6 根内置下倾天线；2 个千兆口",
           "220 系列把 AP-225 写成 6 根内置下倾天线。没有抄 AP-224 的 RP-SMA。",
           rows(("无线", "天线", "6根内置下倾全向天线"),
                ("无线", "射频", "2.4GHz 最高 600Mbps，5GHz 最高 1.3Gbps，各 3x3 MIMO"),
                ("接口", "以太网", "2个10/100/1000BASE-T"),
                ("电源", "供电", "802.3af/at PoE 或 12V 直流"),
                ("电源", "最大功耗", "PoE 不受限 17W；直流不受限 15.5W")),
           "ap220"),
    series("NET-01052", "Aruba AP-228", U228, "加固型；3x3:3；6 个 RP-SMA",
           "228 规格书是外置天线的加固型，不是 225 的内置天线。供电写的是 802.3at。",
           rows(("无线", "天线", "6个RP-SMA，外置天线"),
                ("无线", "射频", "2.4GHz 最高 600Mbps，5GHz 最高 1.3Gbps，各 3x3 MIMO"),
                ("接口", "以太网", "2个10/100/1000BASE-T"),
                ("电源", "供电", "802.3at PoE+"),
                ("电源", "最大功耗", "23W")),
           "ap228"),
    series("NET-01053", "Aruba AP-274", U270, "室外 3x3:3；6 个 N 型外置天线座",
           "270 系列把 AP-274 写成 6 个 N 型外置天线座。没有抄 275 的全向天线，也没有抄 277 的定向天线。",
           rows(("无线", "天线", "型号段写 3 个外置天线座，天线段写 6 个 N 型母头"),
                ("无线", "射频", "室外双射频 802.11ac 3x3:3"),
                ("接口", "以太网", "1个PoE+受电千兆口，另 1 个千兆口"),
                ("电源", "供电", "802.3at PoE+，另有交流接口"),
                ("电源", "最大功耗", "23W")),
           "ap270"),
    series("NET-01054", "Aruba AP-275", U270, "室外 3x3:3；6 根内置全向天线",
           "270 系列把 AP-275 写成 6 根内置全向天线。没有抄 274 的 N 型座，也没有抄 277 的定向天线。",
           rows(("无线", "天线", "型号段写 3 根内置全向，天线段写 6 根内置全向"),
                ("无线", "射频", "室外双射频 802.11ac 3x3:3"),
                ("接口", "以太网", "1个PoE+受电千兆口，另 1 个千兆口"),
                ("电源", "供电", "802.3at PoE+，另有交流接口"),
                ("电源", "最大功耗", "23W")),
           "ap270"),
    series("NET-01055", "Aruba AP-277", U270, "室外 3x3:3；内置 80 度定向天线",
           "270 系列把 AP-277 写成 6 根内置定向天线，水平垂直波束都是 80 度。没有抄 275 的全向天线。",
           rows(("无线", "天线", "型号段写 3 根内置 80度定向，天线段写 6 根内置定向"),
                ("无线", "射频", "室外双射频 802.11ac 3x3:3"),
                ("接口", "以太网", "1个PoE+受电千兆口，另 1 个千兆口"),
                ("电源", "供电", "802.3at PoE+，另有交流接口"),
                ("电源", "最大功耗", "23W")),
           "ap270"),
    series("NET-01056", "Aruba AP-325", U320, "4x4；8 根内置下倾天线",
           "320 系列把 AP-325 写成 8 根内置下倾天线。没有抄 AP-324 的外置 RP-SMA。",
           rows(("无线", "天线", "8根内置下倾全向天线"),
                ("无线", "射频", "5GHz 最高 1733Mbps，2.4GHz 最高 800Mbps，各 4x4 MIMO"),
                ("接口", "以太网", "2个10/100/1000BASE-T"),
                ("电源", "最大功耗", "20W"),
                ("无线", "客户端", "每射频最多 255 个关联客户端")),
           "ap320"),
    series("NET-01057", "Aruba IAP-103-RW", U103, "2x2:2；内置下倾天线；-RW 为订货域",
           "订货行 IAP-103-RW 写的是内置天线。-RW 只是 Rest of World，没有另一套射频。没有抄 AP-104 的外置天线。",
           rows(("无线", "射频", "室内双射频 802.11n 2x2:2，每射频最高 300Mbps"),
                ("无线", "天线", "2根内置下倾全向天线"),
                ("接口", "以太网", "1个10/100/1000BASE-T"),
                ("电源", "供电", "802.3af/at PoE 或 12V 直流"),
                ("电源", "最大功耗", "PoE 9.5W，直流 8W")),
           "ap103"),
    series("NET-01058", "Aruba IAP-104", U100, "2x2:2；4 个 RP-SMA",
           "100 系列把 IAP-104 写成 4 个 RP-SMA。" + SAME + "没有抄 IAP-105 的内置天线。",
           rows(("无线", "天线", "4个RP-SMA，外置天线"),
                ("无线", "射频", "双射频 802.11n 2x2，每射频最高 300Mbps"),
                ("接口", "以太网", "1个10/100/1000BASE-T"),
                ("电源", "供电", "802.3af PoE 或 12V 直流"),
                ("电源", "最大功耗", "12.5W")),
           "ap100"),
    series("NET-01059", "Aruba IAP-105", U100, "2x2:2；4 根内置下倾天线",
           "100 系列把 IAP-105 写成 4 根内置下倾天线。" + SAME + "没有抄 IAP-104 的 RP-SMA。",
           rows(("无线", "天线", "4根内置下倾全向天线，2.4GHz 3.0dBi，5GHz 4.5dBi"),
                ("无线", "射频", "双射频 802.11n 2x2，每射频最高 300Mbps"),
                ("接口", "以太网", "1个10/100/1000BASE-T"),
                ("电源", "供电", "802.3af PoE 或 12V 直流"),
                ("电源", "最大功耗", "12.5W")),
           "ap100"),
    series("NET-01060", "Aruba IAP-114-RW", U110, "3x3:3；3 个 RP-SMA；-RW 为订货域",
           "订货行 IAP-114-RW 写的是外置天线座。没有抄 IAP-115 的内置天线。",
           rows(("无线", "天线", "3个RP-SMA，外置双频天线"),
                ("无线", "射频", "双射频 802.11n 3x3:3，最高 450Mbps"),
                ("接口", "以太网", "1个10/100/1000BASE-T"),
                ("电源", "供电", "802.3af/at PoE"),
                ("电源", "最大功耗", "13W，另加最多 2.5W")),
           "ap110"),
    series("NET-01061", "Aruba IAP-115-RW", U110, "3x3:3；6 根内置下倾天线",
           "订货行 IAP-115-RW 写的是内置天线。没有抄 IAP-114 的 RP-SMA。",
           rows(("无线", "天线", "6根内置下倾全向天线"),
                ("无线", "射频", "双射频 802.11n 3x3:3，最高 450Mbps"),
                ("接口", "以太网", "1个10/100/1000BASE-T"),
                ("电源", "供电", "802.3af/at PoE"),
                ("电源", "最大功耗", "13W，另加最多 2.5W")),
           "ap110"),
    series("NET-01062", "Aruba IAP-224-RW", U220, "3x3:3；3 个 RP-SMA",
           "订货行 IAP-224-RW 写的是外置天线座。没有抄 IAP-225 的内置天线。",
           rows(("无线", "天线", "3个RP-SMA，外置双频天线"),
                ("无线", "射频", "2.4GHz 最高 600Mbps，5GHz 最高 1.3Gbps，各 3x3 MIMO"),
                ("接口", "以太网", "2个10/100/1000BASE-T"),
                ("电源", "供电", "802.3af/at PoE 或 12V 直流"),
                ("电源", "最大功耗", "PoE 不受限 17W；直流不受限 15.5W")),
           "ap220"),
    series("NET-01063", "Aruba IAP-225-RW", U220, "3x3:3；6 根内置下倾天线",
           "订货行 IAP-225-RW 写的是内置天线。没有抄 IAP-224 的 RP-SMA。",
           rows(("无线", "天线", "6根内置下倾全向天线"),
                ("无线", "射频", "2.4GHz 最高 600Mbps，5GHz 最高 1.3Gbps，各 3x3 MIMO"),
                ("接口", "以太网", "2个10/100/1000BASE-T"),
                ("电源", "供电", "802.3af/at PoE 或 12V 直流"),
                ("电源", "最大功耗", "PoE 不受限 17W；直流不受限 15.5W")),
           "ap220"),
    series("NET-01064", "Aruba IAP-274-RW", U270, "室外 3x3:3；外置天线；-RW 为订货域",
           "订货行把 Rest of World 的 IAP-274 写成外置天线座。没有抄 IAP-275 的内置全向天线。",
           rows(("无线", "天线", "外置天线座；型号段写 3 个，天线段对 AP-274 写 6 个 N 型"),
                ("无线", "射频", "室外双射频 802.11ac 3x3:3"),
                ("接口", "以太网", "1个PoE+受电千兆口，另 1 个千兆口"),
                ("电源", "供电", "802.3at PoE+"),
                ("电源", "最大功耗", "23W")),
           "ap270"),
    series("NET-01065", "Aruba IAP-275-RW", U270, "室外 3x3:3；内置全向天线",
           "订货行把 Rest of World 的 IAP-275 写成内置天线。没有抄 IAP-274 的外置天线座，也没有抄 277 的定向天线。",
           rows(("无线", "天线", "内置全向；型号段写 3 根，天线段写 6 根"),
                ("无线", "射频", "室外双射频 802.11ac 3x3:3"),
                ("接口", "以太网", "1个PoE+受电千兆口，另 1 个千兆口"),
                ("电源", "供电", "802.3at PoE+"),
                ("电源", "最大功耗", "23W")),
           "ap270"),
    series("NET-01066", "RAP-108", U108, "2x2:2；2 个 RP-SMA；1 个上联千兆加 1 个百兆",
           "RAP-100 规格书把 RAP-108 写成 2 个 RP-SMA。本地口只有 1 个 10/100，没有抄 RAP-155 的 4 个本地千兆口。",
           rows(("无线", "天线", "2个RP-SMA，外置双频天线"),
                ("无线", "射频", "双射频 802.11n 2x2，每射频最高 300Mbps"),
                ("接口", "以太网", "上联 1个10/100/1000BASE-T，本地 1个10/100BASE-T"),
                ("接口", "USB", "1个USB 2.0"),
                ("电源", "最大功耗", "不接 USB 12.5W，接 USB 15W")),
           "rap100"),
    series("NET-01067", "RAP-109", U108, "2x2:2；4 根内置全向天线",
           "RAP-100 规格书把 RAP-109 写成 4 根内置全向天线。没有抄 RAP-108 的 RP-SMA。",
           rows(("无线", "天线", "4根内置全向天线，2.4GHz 和 5GHz 都是 5.0dBi"),
                ("无线", "射频", "双射频 802.11n 2x2，每射频最高 300Mbps"),
                ("接口", "以太网", "上联 1个10/100/1000BASE-T，本地 1个10/100BASE-T"),
                ("接口", "USB", "1个USB 2.0"),
                ("电源", "最大功耗", "不接 USB 12.5W，接 USB 15W")),
           "rap100"),
    exact("NET-01068", "RAP-155", U155, "1 个上联千兆加 4 个本地千兆；不出 PoE",
          "订货号就是 RAP-155。PoE 出电只写在 RAP-155P，没有抄过来。",
          rows(("无线", "射频", "双射频 802.11n，2.4GHz 两流、5GHz 三流，最高 450Mbps"),
               ("无线", "天线", "2.4GHz 2根内置全向，5GHz 3根内置全向，增益 3.0dBi"),
               ("接口", "以太网", "上联 1个千兆，本地 4个千兆"),
               ("接口", "USB", "1个USB 2.0"),
               ("电源", "最大功耗", "不接 USB 15.5W，接 USB 18W")),
          "rap155"),
    exact("NET-01069", "RAP-2WG", U2, "单射频 802.11b/g；2 个百兆口",
          "订货号 RAP-2WG 就是这一行。只有 2.4GHz，没有抄成双频。",
          rows(("无线", "射频", "单射频 802.11b/g，只支持 2.4GHz"),
               ("无线", "天线", "1个RP-SMA，可拆全向天线，标称 1.5dBi"),
               ("接口", "以太网", "2个10/100BASE-T"),
               ("电源", "供电", "12V/1A 直流"),
               ("电源", "最大功耗", "6.5W")),
          "rap2"),
    exact("NET-01070", "RAP-3WN", U3, "2x2；3 个百兆口；不出 PoE",
          "订货号 RAP-3WN 没有 PoE 出电。出电和 48V 适配器只在 RAP-3WNP。",
          rows(("无线", "射频", "802.11n 2x2，最高 300Mbps"),
               ("无线", "天线", "2根内置全向天线，增益 2.0dBi"),
               ("接口", "以太网", "1个WAN加 2个LAN，都是 10/100BASE-T"),
               ("接口", "USB", "1个USB 2.0"),
               ("电源", "最大功耗", "不含 USB 4.0W，使用 USB 6.5W")),
          "rap3"),
    exact("NET-01071", "RAP-3WNP", U3, "2x2；E2 可出 802.3af",
          "订货号 RAP-3WNP 写明 PoE out。没有把出电抄到 RAP-3WN。",
          rows(("无线", "射频", "802.11n 2x2，最高 300Mbps"),
               ("无线", "天线", "2根内置全向天线，增益 2.0dBi"),
               ("接口", "以太网", "1个WAN加 2个LAN，都是 10/100BASE-T"),
               ("接口", "PoE出", "E2 可出 802.3af，15.4W"),
               ("电源", "最大功耗", "不含 USB 和 PoE 5.5W；USB 且满 PoE 26W")),
          "rap3"),
    exact("NET-01072", "RAP-5WN", U5, "单射频；1 个千兆加 4 个百兆",
          "订货号就是 RAP-5WN。页首写 2x3、3x3，无线规格段写 2 个空间流，两处都保留。",
          rows(("无线", "射频", "单射频，软件选择 2.4GHz 或 5GHz"),
               ("无线", "天线", "3根内置全向偶极子，2.4GHz 2.9dBi，5GHz 4.9dBi"),
               ("无线", "速率", "页首写 2x3 和 3x3 MIMO；规格段写 2x2 两个空间流，最高 300Mbps"),
               ("接口", "以太网", "1个10/100/1000BASE-T，4个10/100BASE-T"),
               ("电源", "最大功耗", "12W")),
          "rap5"),
    series("NET-01073", "ARCN0103", U7K, "监管订货号对应 7010；16 个电口加 2 个 SFP",
           "7000 规格书监管订货号写 ARCN0103(7010)。抄的是 7010 列。没有抄 7030 的 8 个 Combo 和 64 个 AP 许可。",
           rows(("性能", "容量", "园区 AP 许可 32，并发用户 2048，防火墙 4Gbps"),
                ("接口", "端口", "16个10/100/1000BASE-T，2个SFP"),
                ("硬件", "高度", "1机架单元"),
                ("电源", "最大功耗", "含 PoE 190W"),
                ("硬件", "尺寸", "4.42×31.75×33.7cm")),
           "c7000", rack=1),
    series("NET-01075", "Aruba 7030", U7K, "64 个 AP 许可；8 个 Combo；1U",
           "7000 规格书 7030 列是 8 个 Combo 和 8Gbps。没有抄 7010 的 16 个电口。",
           rows(("性能", "容量", "园区 AP 许可 64，并发用户 4096，防火墙 8Gbps"),
                ("接口", "端口", "8个10/100/1000 与 SFP Combo"),
                ("硬件", "高度", "1机架单元"),
                ("电源", "最大功耗", "55W"),
                ("硬件", "尺寸", "4.4×30.5×21.1cm")),
           "c7000", rack=1),
    series("NET-01076", "Aruba 7205", U72, "256 个 AP 许可；2 个 SFP+；1U",
           "7200 规格书 7205 列是 2 个 SFP+ 和 4 个 Combo。没有抄 7210 的 4 个 SFP+。",
           rows(("性能", "容量", "AP 许可 256，并发用户 8192，防火墙 12Gbps"),
                ("接口", "端口", "4个10/100/1000 与 1000BASE-X Combo，2个SFP+"),
                ("硬件", "高度", "1xRU"),
                ("接口", "USB", "2个USB 2.0"),
                ("硬件", "尺寸", "4.4×44.2×33.4cm")),
           "c7200", rack=1),
    series("NET-01077", "Aruba 7210", U72, "512 个 AP 许可；4 个 SFP+；1U",
           "7200 规格书 7210 列是 4 个 SFP+ 和 2 个 Combo。没有抄 7205 的 2 个 SFP+，也没有抄 7220 的 1024 个许可。",
           rows(("性能", "容量", "AP 许可 512，并发用户 16384，防火墙 20Gbps"),
                ("接口", "端口", "2个Combo，4个SFP+"),
                ("硬件", "高度", "1xRU"),
                ("接口", "USB", "1个USB 2.0")),
           "c7200", rack=1),
    series("NET-01078", "Aruba 7220", U72, "1024 个 AP 许可；4 个 SFP+；1U",
           "7200 规格书 7220 列是 1024 个 AP 许可和 40Gbps。端口和 7210 一样是 4 个 SFP+，容量没有混用。",
           rows(("性能", "容量", "AP 许可 1024，并发用户 24576，防火墙 40Gbps"),
                ("接口", "端口", "2个Combo，4个SFP+"),
                ("硬件", "高度", "1xRU"),
                ("接口", "USB", "1个USB 2.0")),
           "c7200", rack=1),
    series("NET-01080", "Aruba 7240XM-RW", U72, "7240XM 的 RW 订货；4 个 SFP+；1U",
           "订货行 JW783A 是 Aruba 7240XM (RW)，端口说明是 4 个 10GBASE-X 加 2 个双介质口。没有抄 7280 的 8 个 SFP+。",
           rows(("性能", "容量", "AP 许可 2048，并发用户 32768，防火墙 40Gbps"),
                ("接口", "端口", "2个Combo，4个SFP+"),
                ("硬件", "高度", "1xRU"),
                ("接口", "USB", "1个USB 2.0")),
           "c7200", rack=1),
    series("NET-01081", "Aruba HP1420 16G", U1420, "16 个千兆电口；交换容量 32Gbps",
           "1420 规格书 JH016A 这一列是 16 个电口。没有抄 8G 的 16Gbps，也没有抄 PoE 型号。高度 1.73 英寸，没有写 U。",
           rows(("接口", "端口", "16个10/100/1000电口"),
                ("性能", "交换容量", "32Gbps"),
                ("性能", "吞吐", "最高 23.8Mpps"),
                ("硬件", "包缓存", "512KB"),
                ("硬件", "尺寸", "26.6×16.2×4.4cm")),
           "oc1420", site="HPE"),
    series("NET-01082", "Aruba HP1420 8G", U1420, "8 个千兆电口；交换容量 16Gbps",
           "1420 规格书 JH329A 这一列是 8 个电口、16Gbps、4.5W。没有抄 8G PoE+ 的 64W，也没有抄 16G 的 32Gbps。",
           rows(("接口", "端口", "8个10/100/1000电口"),
                ("性能", "交换容量", "16Gbps"),
                ("性能", "吞吐", "最高 11.8Mpps"),
                ("电源", "最大功耗", "4.5W"),
                ("硬件", "尺寸", "15.77×10.49×2.69cm")),
           "oc1420", site="HPE"),
    series("NET-01083", "HP1820 24G", U1820, "24 个千兆电口加 2 个 SFP；1U",
           "1820 QuickSpecs 的 J9980A 列是 24 个电口加 2 个 SFP，并写明 1U。没有抄 24G PoE+ 的 185W。PDF 没有下到。",
           rows(("接口", "端口", "24个10/100/1000电口，2个SFP"),
                ("性能", "交换容量", "52Gbps"),
                ("性能", "吞吐", "最高 38.6Mpps"),
                ("硬件", "高度", "1U"),
                ("硬件", "内存", "128MB SDRAM，包缓存 1.5MB，闪存 16MB"),
                ("电源", "最大功耗", "22W")),
           rack=1, site="HPE"),
    exact("NET-01084", "AP-103", U103, "2x2:2；2 根内置下倾天线",
          "订货号就是 AP-103，内置天线。没有并入已有的 Aruba AP-103，也没有抄 AP-104 的外置天线。",
          rows(("无线", "射频", "室内双射频 802.11n 2x2:2，每射频最高 300Mbps"),
               ("无线", "天线", "2根内置下倾全向天线，2.44GHz 3.9dBi，5.2GHz 4.1dBi，5.8GHz 4.3dBi"),
               ("接口", "以太网", "1个10/100/1000BASE-T"),
               ("电源", "供电", "802.3af/at PoE 或 12V 直流"),
               ("电源", "最大功耗", "PoE 9.5W，直流 8W")),
          "ap103"),
    exact("NET-01085", "AP-205", U200, "2x2:2；4 根内置下倾天线",
          "订货号就是 AP-205。没有并入 Aruba AP-205，也没有抄 AP-204 的 RP-SMA。",
          rows(("无线", "天线", "4根内置下倾全向天线，2.4GHz 4.0dBi，5GHz 6.0dBi"),
               ("无线", "射频", "2.4GHz 最高 300Mbps，5GHz 最高 867Mbps，各 2x2 MIMO"),
               ("接口", "以太网", "1个10/100/1000BASE-T"),
               ("电源", "供电", "802.3af PoE 或 12V 直流"),
               ("电源", "最大功耗", "12.5W")),
          "ap200"),
    series("NET-01086", "AP-207", U207, "2x2:2；2 根内置下倾天线",
           "207 规格书把 AP-207 写成 2 根内置天线。没有外置天线型号可混。",
           rows(("无线", "天线", "2根内置下倾全向天线，2.4GHz 3.4dBi，5GHz 6.6dBi"),
                ("无线", "射频", "5GHz 最高 867Mbps，2.4GHz 最高 400Mbps，各 2x2 MIMO"),
                ("接口", "以太网", "1个10/100/1000BASE-T"),
                ("电源", "供电", "802.3af/at PoE 或 12V 直流"),
                ("电源", "最大功耗", "PoE 12.3W，直流 10.1W")),
           "ap207"),
    series("NET-01087", "AP325", U320, "对应规格书 AP-325；8 根内置天线",
           "库内写法是 AP325，规格书型号是 AP-325。抄的是内置天线这一列。没有改名，也没有并入 Aruba AP-325。",
           rows(("无线", "天线", "8根内置下倾全向天线"),
                ("无线", "射频", "5GHz 最高 1733Mbps，2.4GHz 最高 800Mbps，各 4x4 MIMO"),
                ("接口", "以太网", "2个10/100/1000BASE-T"),
                ("电源", "最大功耗", "20W")),
           "ap320"),
    series("NET-01088", "AP505", U500, "对应规格书 AP-505；内置天线",
           "库内写法是 AP505，规格书型号是 AP-505。抄的是内置天线列。没有抄 AP-504 的 RP-SMA。",
           rows(("无线", "天线", "2根内置下倾全向天线，2.4GHz 4.9dBi，5GHz 5.7dBi"),
                ("无线", "射频", "802.11ax 2x2；5GHz 最高 1.2Gbps，2.4GHz 最高 574Mbps"),
                ("接口", "以太网", "1个10/100/1000BASE-T，802.3af/at 受电"),
                ("硬件", "尺寸", "160×161×37mm"),
                ("电源", "供电", "直流或 802.3at 时不受限")),
           "ap500"),
    series("NET-01089", "AP-535", U530, "802.11ax 4x4；4 根内置天线",
           "530 系列把 AP-535 写成内置天线。没有抄 AP-534 的 RP-SMA。",
           rows(("无线", "天线", "4根内置下倾全向天线，2.4GHz 3.5dBi，5GHz 5.4dBi"),
                ("无线", "射频", "802.11ax 4x4；5GHz 最高 2.4Gbps，2.4GHz 最高 1147Mbps"),
                ("接口", "以太网", "2个以太网口可受电；单路 802.3at 且关闭 IPM 时会关掉另一个电口"),
                ("硬件", "尺寸", "240×240×57mm"),
                ("硬件", "重量", "1270g")),
           "ap530"),
    series("NET-01090", "IAP-207", U207, "与 AP-207 相同的内置天线",
           "订货行 IAP-207 都写 Integrated Antenna。" + SAME + "没有按区域后缀拆成另一套射频。",
           rows(("无线", "天线", "2根内置下倾全向天线，2.4GHz 3.4dBi，5GHz 6.6dBi"),
                ("无线", "射频", "5GHz 最高 867Mbps，2.4GHz 最高 400Mbps，各 2x2 MIMO"),
                ("接口", "以太网", "1个10/100/1000BASE-T"),
                ("电源", "供电", "802.3af/at PoE 或 12V 直流"),
                ("电源", "最大功耗", "PoE 12.3W，直流 10.1W")),
           "ap207"),
    series("NET-01091", "Instant On AP11", U11, "2x2:2；1 个上联千兆；内置下倾天线",
           "Instant On AP11 规格书是 2x2 和 1 个上联口。没有抄 AP11D 的 3 个下联口。PDF 没有下完整，只留链接。",
           rows(("无线", "射频", "5GHz 802.11ac 2x2 最高 867Mbps，2.4GHz 802.11n 2x2 最高 300Mbps"),
                ("无线", "天线", "内置下倾全向天线，2.4GHz 3.3dBi，5GHz 5.8dBi"),
                ("接口", "以太网", "1个上联千兆口，802.3af 受电"),
                ("电源", "供电", "12V 直流"),
                ("电源", "最大功耗", "PoE 10.1W，直流 8.8W"),
                ("硬件", "尺寸", "152×152×34mm，193g"))),
    series("NET-01092", "Instant On AP11D", U11D, "桌面墙面；E0 上联，E1 到 E3 下联",
           "AP11D 规格书有 3 个下联口，E3 可出 802.3af。没有抄 AP11 的单上联和 12V。",
           rows(("无线", "射频", "5GHz 802.11ac 2x2 最高 867Mbps，2.4GHz 802.11n 2x2 最高 300Mbps"),
                ("无线", "天线", "内置定向天线"),
                ("接口", "以太网", "E0 上联千兆，E1到E3 下联千兆"),
                ("接口", "PoE出", "E3 可出 802.3af；E0 只用 802.3af 受电时出电关闭"),
                ("电源", "供电", "E0 支持 802.3af/at，直流 48V"),
                ("硬件", "尺寸", "86×40×150mm，313g")),
           "aio11d"),
    series("NET-01093", "Instant On AP12", U12, "5GHz 3x3；1 个上联千兆",
           "AP12 规格书的 5GHz 是 3x3、最高 1300Mbps。没有抄 AP11 的 2x2，也没有抄 AP11D 的下联口。",
           rows(("无线", "射频", "5GHz 802.11ac 3x3 最高 1300Mbps，2.4GHz 802.11n 2x2 最高 300Mbps"),
                ("无线", "天线", "内置下倾全向天线，2.4GHz 3.9dBi，5GHz 5.4dBi"),
                ("接口", "以太网", "1个上联千兆口，802.3af 受电"),
                ("电源", "供电", "12V 直流"),
                ("硬件", "尺寸", "157×157×34mm，483g")),
           "aio12"),
]
UNWRITTEN = [
    miss("NET-01079", "Aruba 7224", U72, "7200 规格书的列是 7205、7210、7220、7240XM 和 7280，订货表里也没有 7224。"),
]


def blob(fields) -> str:
    return "\n".join(value for _, _, value in fields)


def check_lists() -> None:
    ids = [row["standard_id"] for row in WRITTEN + UNWRITTEN]
    expect = [f"NET-{num:05d}" for num in range(1043, 1094) if f"NET-{num:05d}" not in SKIPPED]
    if sorted(ids, key=lambda sid: int(sid.split("-")[1])) != expect or len(ids) != 50:
        raise RuntimeError(f"不是这 50 条: {len(ids)}")
    text = {row["standard_id"]: blob(row["fields"]) for row in WRITTEN}
    if "RP-SMA" in text["NET-01043"] or "内置" not in text["NET-01043"]:
        raise RuntimeError("135 天线混了")
    if "100-240" in text["NET-01045"] or "802.3at" in text["NET-01044"]:
        raise RuntimeError("175 供电混了")
    if "4.0dBi" in text["NET-01046"] or "RP-SMA" in text["NET-01047"]:
        raise RuntimeError("204 和 205 混了")
    if "RP-SMA" in text["NET-01049"] or "内置" in text["NET-01048"]:
        raise RuntimeError("214 和 215 混了")
    if "RP-SMA" in text["NET-01051"] or "内置" in text["NET-01050"]:
        raise RuntimeError("224 和 225 混了")
    if "全向" in text["NET-01055"] or "定向" in text["NET-01054"] or "N型" in text["NET-01054"]:
        raise RuntimeError("270 天线混了")
    if "外置" in text["NET-01065"] or "全向" not in text["NET-01065"]:
        raise RuntimeError("IAP-275 天线混了")
    if "RP-SMA" in text["NET-01067"] or "内置" in text["NET-01066"]:
        raise RuntimeError("108 和 109 混了")
    if "PoE" in text["NET-01070"] or "26W" not in text["NET-01071"] or "155P" in text["NET-01068"]:
        raise RuntimeError("RAP PoE 混了")
    if "5GHz" in text["NET-01069"]:
        raise RuntimeError("RAP-2 被写成双频")
    if "64" in text["NET-01073"] or "8Gbps" in text["NET-01073"] or "16个" in text["NET-01075"]:
        raise RuntimeError("7010 和 7030 混了")
    if "4个SFP+" in text["NET-01076"] or "2个SFP+" in text["NET-01077"] or "8个SFP+" in text["NET-01080"]:
        raise RuntimeError("7200 端口混了")
    if "32Gbps" in text["NET-01082"] or "16Gbps" in text["NET-01081"] or "PoE" in text["NET-01082"]:
        raise RuntimeError("1420 口数混了")
    if "185" in text["NET-01083"] or "E1" in text["NET-01091"] or "2x2 最高 867" in text["NET-01093"]:
        raise RuntimeError("1820 或 Instant On 混了")
    if "RP-SMA" in text["NET-01088"] or "2x2" in text["NET-01089"] or "4x4" in text["NET-01088"]:
        raise RuntimeError("505 和 535 混了")
    counts = {}
    for row in WRITTEN + UNWRITTEN:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        if row.get("note") and len(row["note"]) > 255:
            raise RuntimeError(row["model"])
    if counts != {"完全匹配": 7, "系列级参数": 42, "仍未找到": 1}:
        raise RuntimeError(counts)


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
    if not one(db, "NET-01074").spec_product_id:
        raise RuntimeError("NET-01074 应已有规格")
    dump_database()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        relative = pdfs.get(row["pdf"]) if row["pdf"] else None
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=device.manufacturer, series=device.series, model=device.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["source_name"], page_url=row["url"], collect_date="2026-12-16",
            channel_type=row["source_kind"], channel_note=row["note"], remark=row["basis"],
            pdf_filename=relative,
        )
        db.add(spec)
        db.flush()
        for index, (section, name, value) in enumerate(row["fields"]):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        device.spec_product_id = spec.id
        device.spec_match_method = row["method"]
        device.source_level = "A"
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
            raise RuntimeError(f"{row['standard_id']} 价格或高度被改 {device.rack_units} {expect_rack}")
        if device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports:
            raise RuntimeError(row["standard_id"])
    for row in UNWRITTEN:
        if one(db, row["standard_id"]).spec_product_id:
            raise RuntimeError(row["standard_id"])
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, third_ws, pending = wb["明细"], wb["参数明细"], wb["三方来源"], wb["待核"]
    if detail.max_row != 768 or detail.cell(768, 2).value != "NET-01042" or detail.cell(719, 2).value != "NET-00983":
        raise SystemExit("明细边界不对")
    if detail.cell(440, 5).value != "写法偏差改名" or wb["并入别名"].cell(2, 2).value != "NET-00008" or pending.cell(2, 2).value != "NET-00122":
        raise SystemExit("前序行被改")
    existing = {detail.cell(row, 2).value for row in range(2, detail.max_row + 1)}
    third_before, pending_before, alias_before = third_ws.max_row, pending.max_row, wb["并入别名"].max_row
    for row in sorted(WRITTEN + UNWRITTEN, key=lambda item: int(item["standard_id"].split("-")[1])):
        if row["standard_id"] in existing or row["standard_id"] in SKIPPED:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        relative = PDFS[row["pdf"]][1] if row.get("pdf") else None
        excel_row = detail.max_row + 1
        values = ["网络", row["standard_id"], row["brand"], row["model"], row["disposition"], row["model"], "",
                  row.get("url"), relative, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
                  row.get("confidence"), row.get("source_kind"), row.get("source_name"),
                  None if written else row["basis"]]
        for col, value in enumerate(values, 1):
            _put(detail, excel_row, col, value)
        if written:
            for section, name, value in row["fields"]:
                excel_row = params.max_row + 1
                for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["disposition"], section, name, value], 1):
                    _put(params, excel_row, col, cell)
    if detail.max_row != 818 or detail.cell(769, 2).value != "NET-01043" or detail.cell(818, 2).value != "NET-01093":
        raise SystemExit(f"追加不对 {detail.max_row}")
    if detail.cell(768, 2).value != "NET-01042" or "NET-01074" in {detail.cell(row, 2).value for row in range(769, 819)}:
        raise SystemExit("跳过行被写入")
    if third_ws.max_row != third_before or pending.max_row != pending_before or wb["并入别名"].max_row != alias_before:
        raise SystemExit("附表行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-01043 至 NET-01093 跳过已有规格的 NET-01074 后这 50 条：完全匹配 7，系列级参数 42，三方 0，仍未找到 1，待核 0，并入别名 0。外置天线和内置天线没有混抄。")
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
