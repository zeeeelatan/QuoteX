"""写入 NET-00518 到 NET-00578 里能对上型号列的规格。

SMC8150L2 只写 50 口和 1.3W。斜线容量和没有独立列的不写入。
不改 original_price、template_id，也不回写 NET-00517 或 NET-00431。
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
PDF_ROOT = ROOT / "data" / "device_specs" / "pdfs"
PDF_MIRROR = Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs")
SRC = Path("/tmp/spec50d")
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
BATCH = "网络规格补采20261216-b7"
NET = "10Base-T, UTP/ STP category 3 or 5 cable; 100Base-TX UTP/ STP category 3 or 5 cable; 1000Base-T, UTP/ STP category 5 cable, 4 pairs"
IEEE_GE = "IEEE802.3; IEEE802.3u; IEEE802.3ab; IEEE802.3x"


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def shared_8500() -> list[tuple[str, str, str]]:
    return rows(
        ("接口", "Network Interface", NET),
        ("硬件", "Switching Database", "8K MAC address entries"),
        ("环境", "Temperature", "Operating: 0 ~ 40 oC, 98 ~ 104oF; Storage: -40 ~ 70 oC, -40 ~ 158 oF"),
        ("环境", "Humidity", "5% to 95% non-condensing"),
        ("硬件", "MTBF", "8 years"),
        ("合规", "Compatibility", IEEE_GE),
        ("合规", "Compliances", "CE Mark; EU RoHS Compliant"),
    )


PDFS = {
    "8500": ("8505.pdf", "网络-SMC/smc8505t-smc8508t-datasheet.pdf"),
    "8708": ("8708.pdf", "网络-SMC/smc8708l2-datasheet.pdf"),
    "gs": ("gs.pdf", "网络-SMC/smcgs5-smcgs8-datasheet.pdf"),
    "n2": ("n2.pdf", "网络-SMC/smcwbr14s-n2-datasheet.pdf"),
    "es": ("es46.pdf", "网络-SMC/es4624-sfp-es4626-sfp-datasheet.pdf"),
}


def item(**kwargs):
    kwargs.setdefault("rack", None)
    kwargs.setdefault("pdf", None)
    return kwargs


WRITTEN = [
    item(standard_id="NET-00518", model="8150L2", brand="SMC/SMC", disposition="三方",
         url="https://www.manualslib.com/manual/366449/Smc-Networks-Smc8126l2.html",
         source_name="ManualsLib", source_kind="三方", confidence="低", rack=None,
         note="说明书转载，低置信。本次打开返回 403。",
         basis="同一页写明 50 口和 1.3W 属于 SMC8150L2。没有回写 NET-00517 的 26 口、38W 和 1.4W。",
         summary="三方；50 口；1.3W",
         fields=rows(("接口", "Ports", "50 port"), ("电源", "Power per port", "approximately 1.3W per port for the 50 port"))),
    item(standard_id="NET-00519", model="8505T", brand="SMC/SMC", disposition="系列级参数",
         url="https://www.telecomdatasheets.com/ddata/781.pdf", source_name="SMC", source_kind="官网",
         confidence="高", pdf="8500", method="官网规格书/系列该列",
         note="转载地址上的 SMC 2009 规格书。",
         basis="SMC8505T 自己的端口、10Gbits、80KBytes、9 Watts 和尺寸。8K MAC 是两列通栏。没有抄 8508T 的 16Gbits 和 15 Watts。没有写 U。",
         summary="5 口千兆；10Gbits；9 Watts",
         fields=shared_8500() + rows(
             ("接口", "Ports", "5 x 10/100/1000 BASE-T; DC power socket"),
             ("性能", "Switch Fabric", "10Gbits; 7.4Mpps"),
             ("硬件", "Buffer Architecture", "80KBytes"),
             ("电源", "Power Consumption", "9 Watts"),
             ("电源", "Power Requirement", "DC input; 9/12V, 1A"),
             ("硬件", "Dimensions", "19.64 x 11.65 x 3.66 cm; 7.76 x 4.6 x 1.44 in"),
             ("硬件", "Weight", "0.60Kg; 1.323lbs"))),
    item(standard_id="NET-00520", model="8508T", brand="SMC/SMC", disposition="系列级参数",
         url="https://www.telecomdatasheets.com/ddata/781.pdf", source_name="SMC", source_kind="官网",
         confidence="高", pdf="8500", method="官网规格书/系列该列",
         note="转载地址上的 SMC 2009 规格书。",
         basis="SMC8508T 自己的 8 口、16Gbits、128KBytes 和 15 Watts。重量按规格书原文 0.65Kg、0.433lbs。没有抄 8505T。没有写 U。",
         summary="8 口千兆；16Gbits；15 Watts",
         fields=shared_8500() + rows(
             ("接口", "Ports", "8 x 10/100/1000 BASE-T; DC power socket"),
             ("性能", "Switch Fabric", "16Gbits; 11.9Mpps"),
             ("硬件", "Buffer Architecture", "128KBytes"),
             ("电源", "Power Consumption", "15 Watts"),
             ("电源", "Power Requirement", "DC input; 9/12V, 1/1.25A"),
             ("硬件", "Dimensions", "18.9 x 9.0 x 3.7 cm; 7.4 x 3.5 x 1.47 in"),
             ("硬件", "Weight", "0.65Kg; 0.433lbs"))),
    item(standard_id="NET-00521", model="8612XL3", brand="SMC/SMC", disposition="完全匹配",
         url="https://www.manuallib.com/download/pdf7/SMC-TIGERSWITCH-10-100-1000-MANUAL.PDF",
         source_name="SMC", source_kind="官网", confidence="高", method="官网文档/型号精确匹配",
         note="SMC 管理手册没有保存成本地文件，只保留链接。",
         basis="封面点名 SMC8612XL3：12 个 1000BASE-X SFP，4 个 RJ45 与其中 4 个 SFP 共用。队列数前后不一致，不写。没有写 U。",
         summary="12 个 SFP；4 个共用 RJ45",
         fields=rows(
             ("接口", "Ports", "12 1000BASE-X SFP ports"),
             ("接口", "Shared Ports", "4 RJ45 ports shared with 4 SFP transceiver slots"),
             ("硬件", "Architecture", "Non-blocking switching architecture"),
             ("电源", "Power", "Support for a redundant power unit"),
             ("性能", "Jumbo Frames", "Support for jumbo frames up to 9 KB"),
             ("硬件", "Address Table", "Up to 16K MAC addresses in the forwarding table"),
             ("硬件", "Management", "Manageable via console, Web, SNMP/RMON"))),
    item(standard_id="NET-00522", model="8708L2", brand="SMC/SMC", disposition="完全匹配",
         url="http://www.telkolink.com/downloads/SMC8708L2.pdf", source_name="SMC", source_kind="官网",
         confidence="高", pdf="8708", rack=1, method="官网规格书/型号精确匹配",
         note="经销商站点上的 SMC8708L2 规格书。",
         basis="规格书写明 1RU 和 8 个 10G-BASE 口。160Gbps 留在文本里，没有写入交换容量列，也没有拆成下行和上行。",
         summary="1RU；8 个 10G；160Gbps",
         fields=rows(
             ("硬件", "Form factor", "Only 1 rack unit (1RU) high"),
             ("接口", "Ports", "SMC8708L2: 8 10G-BASE ports"),
             ("接口", "Network Interface", "XFP Transceiver slots supporting SR, LR and ER XFP"),
             ("性能", "Switch fabric", "160Gbps; 120Mpps"),
             ("硬件", "Buffer Architecture", "8Mbytes"),
             ("硬件", "Switching Database", "16K MAC address entries"),
             ("硬件", "Weight", "5.84kg; 12.87lbs"),
             ("硬件", "Dimension", "440 x 415 x 43 mm; 17.3 x 16.3 x 1.8 in"),
             ("硬件", "Forwarding Mode", "Store-and-forward"),
             ("硬件", "VLAN", "Up to 255 groups; port-based or with 802.1Q"),
             ("电源", "Power Consumption", "150 Watts maximum"),
             ("电源", "AC Input", "100 to 240 V, 50-60 Hz, 2A"),
             ("环境", "Temperature", "Operating: 0 to 50 °C; Storage: -40 to 70 °C"),
             ("环境", "Humidity", "Operating: 5% to 95% (non-condensing)"))),
    item(standard_id="NET-00527", model="ES3628EA", brand="SMC/SMC", disposition="三方",
         url="https://www.manualsdir.com/manuals/46889/accton-technology-es3628ea.html?page=51",
         source_name="Accton", source_kind="三方", confidence="低",
         note="Accton 手册，型号是 ES3628EA。低置信。",
         basis="端口是 24 个 100BASE-TX、2 个 1000BASE-T 和 2 个 SFP。12.8 Gbps 留在文本里。高度是 4.4 cm，没有写 U。模板仍是接入交换机。",
         summary="三方；24 个百兆；2 个千兆；2 个 SFP",
         fields=rows(
             ("接口", "Ports", "24 100BASE-TX RJ-45 ports, 2 1000BASE-T RJ-45 ports, 2 SFP slots"),
             ("性能", "Aggregate Bandwidth", "12.8 Gbps"),
             ("硬件", "Buffer Architecture", "32 Mbyte"),
             ("硬件", "Switching Database", "16K MAC address entries"),
             ("硬件", "Weight", "3.1 kg (6.86 lbs)"),
             ("硬件", "Size", "44.0 x 23.0 x 4.4 cm (17.4 x 9.1 x 1.7 in.)"),
             ("环境", "Temperature", "Operating: 0 to 50 °C; Storage: -40 to 70 °C"))),
    item(standard_id="NET-00528", model="ES4624-SFP", brand="SMC/SMC", disposition="三方",
         url="http://www.telkolink.com/downloads/ES4626-SFP.pdf", source_name="Edge-Core",
         source_kind="三方", confidence="低", pdf="es", rack=1,
         note="库里厂商是 SMC，规格书是 Edge-Core 同型号。低置信。",
         basis="16 个 SFP 加 8 个 Combo 是两列共用。10G XFP 只写在 ES4626-SFP。48Gbps/88Gbps 没有拆开，不写。尺寸写了 1RU。",
         summary="三方；16 个 SFP；8 个 Combo；1RU",
         fields=rows(
             ("接口", "Physical Ports", "16 1000BaseX-SFP ports; 8 Combo GE (RJ-45/SFP) ports; 1 USB console port"),
             ("硬件", "MAC Address Table Size", "16K"),
             ("硬件", "Packet Buffer Size", "2MB"),
             ("性能", "Jumbo Frame", "Supports jumbo frame up to 9KB"),
             ("硬件", "Dimensions", "4.4 x 43.6 x 42.0 cm (1RU)"),
             ("环境", "Temperature", "0℃ to 40℃ (Standard Operating); -40℃ to 70℃ (Non-Operating)"),
             ("环境", "Humidity", "10% to 90% (Non-condensing)"))),
    item(standard_id="NET-00530", model="ES4626-SFP", brand="SMC/SMC", disposition="三方",
         url="http://www.telkolink.com/downloads/ES4626-SFP.pdf", source_name="Edge-Core",
         source_kind="三方", confidence="低", pdf="es", rack=1,
         note="库里厂商是 SMC，规格书是 Edge-Core 同型号。低置信。",
         basis="在共用的 16 个 SFP 和 8 个 Combo 之外，只加规格书点名 ES4626-SFP 的 2 个 10G XFP。没有写 88Gbps。没有抄不带 SFP 的 ES4626。",
         summary="三方；16 个 SFP；8 个 Combo；2 个 XFP；1RU",
         fields=rows(
             ("接口", "Physical Ports", "16 1000BaseX-SFP ports; 8 Combo GE (RJ-45/SFP) ports; 1 USB console port"),
             ("接口", "10G Ports", "2 10Gigabit XFP ports for 10G uplink (ES4626-SFP)"),
             ("硬件", "MAC Address Table Size", "16K"),
             ("硬件", "Packet Buffer Size", "2MB"),
             ("性能", "Jumbo Frame", "Supports jumbo frame up to 9KB"),
             ("硬件", "Dimensions", "4.4 x 43.6 x 42.0 cm (1RU)"),
             ("环境", "Temperature", "0℃ to 40℃ (Standard Operating); -40℃ to 70℃ (Non-Operating)"),
             ("环境", "Humidity", "10% to 90% (Non-condensing)"))),
    item(standard_id="NET-00531", model="EZ1016DT", brand="SMC/SMC", disposition="三方",
         url="https://www.manualzz.com/doc/65081996/smc-networks-smc-ez1024dt-features",
         source_name="Manualzz", source_kind="三方", confidence="低",
         note="说明书转载，低置信。",
         basis="SMC-EZ1016DT 自己的 16 口、3.2 Gbps 和 6.831 Watts。没有抄 EZ1024DT，也没有抄 EZ1024R。高度没有写 U。",
         summary="三方；16 个百兆；3.2 Gbps",
         fields=rows(
             ("接口", "Physical Ports", "16 RJ-45 10/100 BASE-T ports"),
             ("硬件", "Memory Buffer", "160Kbytes"),
             ("电源", "Power Consumption", "6.831 Watts"),
             ("性能", "Performance", "Switch Fabric: 3.2 Gbps (non-blocking); Throughput: 2.4Mpps"),
             ("硬件", "Dimensions and Weight", "21.6 x 13.3 x 4.2 cm (8.5 x 5.2 x 1.7 in); 870g (1.9 lbs)"),
             ("硬件", "Address Table", "8 K entries"),
             ("环境", "Environmental", "Temperature: Operating: 0 ~ 40 ºC; Humidity: 10% to 90% non-condensing"))),
    item(standard_id="NET-00532", model="EZ1024DT", brand="SMC/SMC", disposition="三方",
         url="https://www.manualzz.com/doc/65081996/smc-networks-smc-ez1024dt-features",
         source_name="Manualzz", source_kind="三方", confidence="低",
         note="说明书转载，低置信。",
         basis="SMC-EZ1024DT 自己的 24 口、4.8 Gbps 和 8.514 Watts。没有抄 EZ1016DT 或 EZ1026CGT。高度没有写 U。",
         summary="三方；24 个百兆；4.8 Gbps",
         fields=rows(
             ("接口", "Physical Ports", "24 RJ-45 10/100 BASE-T ports"),
             ("硬件", "Memory Buffer", "160Kbytes"),
             ("电源", "Power Consumption", "8.514 Watts"),
             ("性能", "Performance", "Switch Fabric: 4.8 Gbps (non-blocking); Throughput: 3.6Mpps"),
             ("硬件", "Dimensions and Weight", "26.7 x 16.1 x 4.2 cm (10.5 x 6.3 x 1.7 in); 1376g (3.0 lbs)"),
             ("硬件", "Address Table", "8 K entries"),
             ("环境", "Environmental", "Temperature: Operating: 0 ~ 40 ºC; Humidity: 10% to 90% non-condensing"))),
    item(standard_id="NET-00534", model="EZ1026CGT", brand="SMC/SMC", disposition="三方",
         url="https://detail.zol.com.cn/83/82166/param.shtml", source_name="中关村在线",
         source_kind="三方", confidence="低",
         note="参数站，低置信。页面声明仅供参考。",
         basis="页面点名 EZ1026CGT：24 个百兆加 2 个千兆 Combo。8.8Gbps 留在文本里。尺寸 43 mm，没有写 U。没有抄 EZ1024DT。",
         summary="三方；24 个百兆；2 个千兆 Combo",
         fields=rows(
             ("接口", "端口描述", "24个10/100Mbps端口，2个千兆Combo（RJ45+SFP）口"),
             ("性能", "背板带宽", "8.8Gbps"),
             ("硬件", "MAC地址表", "4K"),
             ("硬件", "交换方式", "存储-转发"),
             ("硬件", "产品尺寸", "440×172×43mm"),
             ("硬件", "产品重量", "1.79kg"),
             ("电源", "电源电压", "AC 100-240V，50-60Hz"),
             ("环境", "环境标准", "工作温度：0-50℃；工作湿度：10%-90%（无冷凝）；存储温度：-40-70℃"))),
    item(standard_id="NET-00538", model="GS8", brand="SMC/SMC", disposition="系列级参数",
         url="https://support.asti-usa.com/media/pdf/appnotes/76/GS5_8_tech_specs.pdf",
         source_name="SMC", source_kind="官网", confidence="高", pdf="gs", method="官网规格书/系列该列",
         note="规格书型号是 SMCGS8，库内型号是 GS8，不改名。",
         basis="只抄 SMCGS8 的 8 口、16Gbits、11.9Mpps 和 144Kbits。8K MAC 和 All 9 Watts 是两列通栏。没有抄 SMCGS5，也没有抄 GS8P-Smart。没有写 U。",
         summary="8 口千兆；16Gbits；144Kbits",
         fields=rows(
             ("接口", "Ports", "8 x 10/100/1000 BASE-T; DC power socket"),
             ("接口", "Network Interface", NET),
             ("性能", "Switch Fabric", "16Gbits; 11.9Mpps"),
             ("硬件", "Buffer Architecture", "144Kbits"),
             ("硬件", "Switching Database", "8K MAC address entries"),
             ("硬件", "Weight", "285g; 0.58lbs"),
             ("硬件", "Dimensions", "18.9 x 9.0 x 3.7 cm; 7.4 x 3.5 x 1.47 in"),
             ("电源", "Power Consumption", "All 9 Watts"),
             ("环境", "Temperature", "Operating: 0 ~ 40 ºC, 32 ~ 98 ºF; Storage: -40 ~ 70 ºC"),
             ("环境", "Humidity", "5% to 95% non-condensing"),
             ("合规", "Compatibility", IEEE_GE))),
    item(standard_id="NET-00539", model="GS8P-Smart", brand="SMC/SMC", disposition="三方",
         url="https://www.manualslib.com/manual/315636/Smc-Networks-Ez-Switch-Smcgs8p-Smart.html",
         source_name="ManualsLib", source_kind="三方", confidence="低",
         note="说明书转载，低置信。",
         basis="8 个千兆口加 1 个 Combo。16Gbps 留在文本里。同一页还有 62W 和 165W 两种功耗写法，都按原文留下。高度没有写 U。没有抄 GS8。",
         summary="三方；8 口千兆；1 个 Combo",
         fields=rows(
             ("接口", "Ports", "8 Auto-MDIX 10BASE-T/100BASE-TX/1000BASE-T RJ-45 ports; 1 Combo SFP ports"),
             ("性能", "Switch Fabric", "16Gbps"),
             ("硬件", "Switching Database", "4K MAC address entries"),
             ("硬件", "Memory Buffer", "144 Kbits"),
             ("硬件", "Weight", "2.06Kg; 4.54lbs"),
             ("硬件", "Size", "33.0 x 20.3 x 4.4 cm; 12.99 x 7.99 x 1.73in"),
             ("电源", "Power Consumption", "165W (full PoE Load) Maximum"),
             ("电源", "PoE", "Maximum of 62W per device"),
             ("电源", "AC Input", "100 to 240V, 50-60Hz, 1.5A"),
             ("环境", "Temperature", "Operating: 0 to 45 °C; Storage: -40 to 70 °C"),
             ("环境", "Humidity", "10% to 90% (non-condensing)"))),
    item(standard_id="NET-00541", model="WBR14-G", brand="SMC/SMC", disposition="完全匹配",
         url="https://fcc.report/FCC-ID/RAXWG4005D01-17/497351.pdf", source_name="SMC",
         source_kind="官网", confidence="高", method="官网规格书/型号精确匹配",
         note="SMC 规格书下载返回 403，只保留链接。",
         basis="规格书写明 SMCWBR14-G。天线增益是 1.43 dBi，不是 WBR14-G2 的 2 dBi。140Mbps 是 Nitro 上限，留在文本里。没有写 U。",
         summary="4 个百兆 LAN；1.43 dBi",
         fields=rows(
             ("无线", "Standards", "IEEE 802.3 10BASE-T; IEEE 802.3u 100BASE-TX; IEEE 802.11b; IEEE 802.11g"),
             ("接口", "WAN Interface", "10BASE-T/100BASE-TX"),
             ("接口", "LAN Interfaces", "4 RJ-45 ports"),
             ("无线", "Data Rates", "1/2/5.5/6/9/11/12/18/24/36/48/54 Mbps; Supports Nitro Lite turbo mode (data rate upto 140Mbps)"),
             ("接口", "Antenna", "1 Dipole antenna with RP-SMA connector; Antenna Gain 1.43 dBi"),
             ("硬件", "Dimensions", "155 x 130 x 26 mm (6.10 x 5.12 x 1.02 in.)"),
             ("硬件", "Weight", "410 g (14.46 oz)"),
             ("电源", "Input Power", "9 VDC, 1 A"),
             ("电源", "Power Consumption", "5 Watts max. @ 100-240 VAC"))),
    item(standard_id="NET-00542", model="WBR14-G2", brand="SMC/SMC", disposition="三方",
         url="https://www.manualslib.com/manual/366616/Smc-Networks-Wbr14-G2-Fiche-Technique.html?page=2",
         source_name="ManualsLib", source_kind="三方", confidence="低",
         note="说明书转载，低置信。本次打开返回 403。",
         basis="SMCWBR14-G2 的天线是 2 dBi，尺寸 119 x 108 x 28 mm。没有抄 WBR14-G 的 1.43 dBi。没有写 U。",
         summary="三方；4 个百兆 LAN；2 dBi",
         fields=rows(
             ("无线", "Standards", "IEEE 802.3, IEEE 802.3u, IEEE 802.11b, IEEE 802.11g"),
             ("接口", "WAN Interface", "10BASE-T/100BASE-TX"),
             ("接口", "LAN Interfaces", "Four 10/100Mbps auto MDI/MDIX RJ-45 ports"),
             ("无线", "Data Rates", "1/2/5.5/6/9/11/12/18/24/36/48/54 Mbps with Automatic Fallback"),
             ("接口", "Antenna", "Fixed dipole antenna; 2 dBi"),
             ("硬件", "Dimensions", "119 x 108 x 28 mm; 4.68 x 4.25 x 1.1 in"),
             ("硬件", "Weight", "410 g; 14.46 oz"),
             ("电源", "Input Power", "9V, 1A"),
             ("电源", "Power Consumption", "5 Watts max. @ 100-240 VAC"))),
    item(standard_id="NET-00545", model="WBR14S-N2", brand="SMC/SMC", disposition="完全匹配",
         url="https://www.192-168-1-1-ip.co/datasheet/3806.pdf", source_name="SMC", source_kind="官网",
         confidence="高", pdf="n2", method="官网规格书/型号精确匹配",
         note="转载地址上的 SMC Asia 规格书。",
         basis="规格书只写 SMCWBR14S-N2。无线速率 up to 300Mbps 留在文本里。没有写 U，也没有抄 N3 或 N4。",
         summary="1 个 WAN；4 个百兆 LAN；最大 300Mbps",
         fields=rows(
             ("接口", "Physical", "One 10/100Mbps WAN port; 4-port 10/100Mbps LAN switch; Two 2dBi fixed antennas"),
             ("无线", "Wireless", "With wireless speeds up to 300Mbps"),
             ("无线", "Standards", "IEEE802.3 (10Base-T), IEEE802.3u (100Base-TX); IEEE802.11b, IEEE802.11g, IEEE802.11n draft v2.0"),
             ("无线", "RF Output Power", "11n Mode: 14dBm; 11g Mode: 17dBm; 11b Mode: 20dBm"),
             ("硬件", "Dimensions", "189 x 154 x 30 mm; 7.4 x 6.06 x 1.18 in"),
             ("硬件", "Weight", "0.285Kg; 0.63 Ibs"),
             ("电源", "Power Input", "9V/1A"),
             ("环境", "Temperature", "Operating: 0 degrees C to 40 degrees C; Storage: -20 degrees C to 70 degrees C"),
             ("环境", "Humidity", "Operating: 10% to 85% Non-condensing; Storage: 5% to 95% Non-condensing"))),
    item(standard_id="NET-00547", model="WBR14S-N4", brand="SMC/SMC", disposition="三方",
         url="https://www.alza.de/EN/smc-wbr14s-n4-d193905.htm", source_name="Alza",
         source_kind="三方", confidence="低",
         note="卖场页面，低置信。",
         basis="卖场页点名 WBR14S-N4：1 个百兆 WAN、4 个百兆 LAN，速率 up to 150 Mb/s。没有抄 N2 的 300Mbps。没有写 U。",
         summary="三方；4 个百兆 LAN；最大 150 Mb/s",
         fields=rows(
             ("接口", "Ports", "1x WAN 10/100 Mbps; 4x LAN 10/100 Mbps; 1x 2dBi antenna"),
             ("无线", "Standards", "IEEE 802.11n, IEEE 802.11g, IEEE 802.11b"),
             ("无线", "Data Rate", "transfer speeds up to 150 Mb/s"),
             ("无线", "TX Output power", "802.11n: 17 +/- 1 dBm; 802.11g: 17 +/- 1 dBm; 802.11b: 20 +/- 1 dBm"),
             ("硬件", "Dimensions", "90.8 x 135.5 x 28.5 mm"),
             ("硬件", "Weight", "157 g"),
             ("电源", "Power", "Output: 5 V/1"),
             ("环境", "Temperature", "Operating: 0 to 40 °C; Storage: -20 to 60 °C"),
             ("环境", "Humidity", "Operating: 10-85%; Storage: 5-90%"))),
    item(standard_id="NET-00552", model="WGBR14-N", brand="SMC/SMC", disposition="三方",
         url="https://www.manualslib.com/manual/366655/Smc-Networks-Wgbr14-N-Fiche-Technique.html",
         source_name="ManualsLib", source_kind="三方", confidence="低",
         note="说明书转载，低置信。",
         basis="页面点名 SMCWGBR14-N：4 个千兆 LAN，无线 up to 300Mbps，USB2.0。没有写明独立 WAN 口数量，不补。没有写 U。",
         summary="三方；4 个千兆 LAN；最大 300Mbps",
         fields=rows(
             ("接口", "LAN", "4-port 10/100/1000Mbps LAN switch with auto MDI-MDIX"),
             ("无线", "Wireless", "wireless speeds up to 300Mbps"),
             ("无线", "Standards", "802.11n, 802.11g, 802.11b"),
             ("接口", "USB", "USB2.0 Multi-function print server"),
             ("硬件", "Security", "WPA/WPA2 Encryption; Wi-Fi Protected Setup (WPS)"))),
    item(standard_id="NET-00554", model="WX-6615GS", brand="SparkLAN/SparkLAN", disposition="三方",
         url="https://manualzz.com/doc/63076084/sparklan-communications-super-g-wx-6615gs-wireless-router",
         source_name="Manualzz", source_kind="三方", confidence="低",
         note="说明书转载，低置信。",
         basis="用户指南的规格表点名 WX-6615GS。Super G 的 108Mbps 和 802.11g 的 54Mbps 都留在文本里。没有写 U。",
         summary="三方；1 个 WAN；4 个百兆 LAN",
         fields=rows(
             ("接口", "Network Interface", "4 * 10/100BaseT (RJ45) LAN connection; 1 * 10/100BaseT (RJ45) for WAN"),
             ("硬件", "Dimensions", "141mm(W) * 100mm(D) * 27mm(H)"),
             ("环境", "Temperature", "Operating Temperature 0 C to 40 C; Storage Temperature -10 C to 70 C"),
             ("电源", "Power Adapter", "12 V DC External"),
             ("无线", "Standards", "IEEE802.11g WLAN"),
             ("无线", "Data Rate", "Atheros clients can connect at up to 108Mbps; 802.11g clients can connect at up to 54Mbps"),
             ("无线", "Frequency", "2.4 to 2.4835GHz"))),
    item(standard_id="NET-00562", model="A3004NS", brand="TOTOLINK/TOTOLINK", disposition="三方",
         url="https://product.yesky.com/product/1051/1051125/param.shtml", source_name="天极网",
         source_kind="三方", confidence="低",
         note="参数站，低置信。",
         basis="天极网点名 A3004NS。最大传输速率 1267Mbps 留在文本里。256MB 记在内存，不写成 cache。没有写 U。模板仍是 SOHO 路由器。",
         summary="三方；1 个千兆 WAN；4 个千兆 LAN",
         fields=rows(
             ("无线", "网络标准", "IEEE 802.11n、IEEE 802.11g、IEEE 802.11b、IEEE 802.11a、IEEE 802.11ac"),
             ("无线", "最大传输速率", "1267Mbps"),
             ("无线", "频率范围", "双频(2.4GHz，5.8GHz)"),
             ("接口", "WAN接口", "1个10/100/1000Mbps WAN口，4个10/100/1000Mbps LAN口"),
             ("接口", "其他接口", "1个USB3.0接口"),
             ("接口", "天线增益", "5dBi"),
             ("硬件", "其它性能", "双核CPU，单核880M 256MB DDR"),
             ("电源", "额定电压", "DC 12V，2A"),
             ("环境", "环境", "工作温度 0-40℃；工作湿度 10%-90%(无冷凝)；存储温度 -40-70℃；存储湿度 5%-95%(无冷凝)"))),
    item(standard_id="NET-00566", model="A810R", brand="TOTOLINK/TOTOLINK", disposition="完全匹配",
         url="https://m.totolink.net/portal/article/index/id/121/cid/18.html", source_name="TOTOLINK",
         source_kind="官网", confidence="高", method="官网规格书/型号精确匹配",
         note="官网规格页。规格书 PDF 没有下载成功，只保留页面链接。",
         basis="官网规格表点名 A810R。2.4GHz Up to 300Mbps 和 5GHz Up to 867Mbps 留在文本里。接口是 2 个百兆 LAN 和 1 个百兆 WAN。没有写 U。",
         summary="2 个百兆 LAN；1 个百兆 WAN；最大 1167Mbps",
         fields=rows(
             ("接口", "Interface", "2 * 100Mbps LAN Ports; 1 * 100Mbps WAN Port"),
             ("电源", "Power Supply", "9 VDC / 0.8A"),
             ("接口", "Antenna", "3 * 5dBi fixed antennas (2.4GHz); 2 * 5dBi fixed antennas (5GHz)"),
             ("硬件", "Dimensions", "190 x 131 x 36mm (not including antennas)"),
             ("无线", "Standards", "IEEE 802.11ac; IEEE 802.11a; IEEE 802.11b; IEEE 802.11g; IEEE 802.11n"),
             ("无线", "Data Rate", "2.4GHz: Up to 300Mbps; 5GHz: Up to 867Mbps"),
             ("无线", "Simultaneous Rate", "Simultaneous 867Mbps on 5GHz and 300Mbps on 2.4GHz for a total of 1167Mbps"),
             ("环境", "Environment", "Operating Temperature: 0℃~50℃; Storage Temperature: -40℃~70℃; Operating Humidity: 10%~90% non-condensing"))),
    item(standard_id="NET-00578", model="N100R+", brand="TOTOLINK/TOTOLINK", disposition="三方",
         url="https://product.pconline.com.cn/wireless_router/totolink/414774_detail.html",
         source_name="太平洋", source_kind="三方", confidence="低",
         note="参数站，低置信。页面没有端口表。",
         basis="太平洋页点名 N100R+。没有端口数量，不补。135Mbps 是灵敏度对应的速率，留在文本里。没有抄 N100R V3。没有写 U。",
         summary="三方；2.4GHz；1 根 5dBi 天线",
         fields=rows(
             ("无线", "无线标准", "IEEE 802.11n, IEEE 802.11g, IEEE 802.11b"),
             ("无线", "工作频段", "2.4GHz"),
             ("无线", "灵敏度", "135Mbps：-65dBm；54Mbps：-74dBm；11Mbps：-84dBm"),
             ("接口", "天线", "外置5dBi全向可拆卸天线；1根"),
             ("环境", "工作环境", "工作温度：0-40℃；工作湿度：90%（无冷凝）；存储温度：20-70℃"))),
]
PENDING = [
    ("NET-00523", "8824M", "SMC/SMC", "https://www.manualslib.com/manual/315650/Smc-Networks-Smc8848m.html", "SMC8824M/SMC8848M 写成 24 或 48 口和 up to 176Gbps，没有分开的列。不写。"),
    ("NET-00524", "8848M", "SMC/SMC", "https://www.manualslib.com/manual/315650/Smc-Networks-Smc8848m.html", "和 8824M 在同一段，没有 8848 自己的列。不抄 24 口型号。"),
    ("NET-00535", "FS5", "SMC/SMC", "https://www.yumpu.com/en/document/view/7026466/product-catalog-smc", "产品目录把 FS5/FS8 的容量写成 1/1.6Gbits，摘录对不齐。不写。"),
    ("NET-00536", "FS8", "SMC/SMC", "https://www.yumpu.com/en/document/view/7026466/product-catalog-smc", "和 FS5 写在一起，没有单独列。不抄 FS5。"),
    ("NET-00537", "GS24", "SMC/SMC", "https://www.yumpu.com/en/document/view/7026466/product-catalog-smc", "目录把 GS16/GS24 写成 32/48Gbps，没有分开。不写。"),
    ("NET-00555", "S4108E", "TCL/TCL", "https://www.manuallib.com/download/named/c3/tcl-communication-equipment-huizhou-s4108m-user-manual.pdf", "手册是 S4108M，不是 S4108E。不抄 8 口和 1.8G。"),
    ("NET-00561", "A2500R", "TOTOLINK/TOTOLINK", "https://product.pconline.com.cn/wireless_router/totolink/1107824_detail.html", "同一页写了 802.11ax 和 1167Mbps，对不上。不写。"),
    ("NET-00567", "CA1200", "TOTOLINK/TOTOLINK", "https://totolink.net/networks/ap/ca1200-poe", "官网型号是 CA1200-PoE，不是 CA1200。不抄。"),
    ("NET-00569", "CA600", "TOTOLINK/TOTOLINK", "https://m.totolink.net/portal/list/index/id/49.html", "官网列出的是 CA600-PoE，不是 CA600。不抄。"),
    ("NET-00570", "CA750", "TOTOLINK/TOTOLINK", "https://m.totolink.net/portal/list/index/id/49.html", "官网列出的是 CA750-PoE，不是 CA750。不抄。"),
]
MISSING = [
    ("NET-00525", "CPE", "SMC/SMC", None, "没有找到型号就是 CPE 的规格页。目录里的 Extended Ethernet CPE 不是这一行。"),
    ("NET-00529", "ES4626", "SMC/SMC", "http://www.telkolink.com/downloads/ES4626-SFP.pdf", "规格书是 ES4626-SFP，不是 ES4626。不抄 SFP 型号。"),
    ("NET-00533", "EZ1024R", "SMC/SMC", None, "没有找到 EZ1024R 的规格页。不抄 EZ1024DT。"),
    ("NET-00540", "WBR11-G", "SMC/SMC", None, "没有找到 WBR11-G 的规格页。"),
    ("NET-00543", "WBR14-G3", "SMC/SMC", None, "只看到用户手册标题，没有规格表。不抄 WBR14-G2。"),
    ("NET-00544", "WBR14-N", "SMC/SMC", None, "没有找到 WBR14-N 的规格表。不抄 WBR14S-N2。"),
    ("NET-00546", "WBR14S-N3", "SMC/SMC", None, "没有找到 WBR14S-N3 的规格页。不抄 N2 或 N4。"),
    ("NET-00548", "WBR14S-NL", "SMC/SMC", None, "没有找到 WBR14S-NL 的规格页。"),
    ("NET-00549", "WBR14T-G", "SMC/SMC", None, "没有找到 WBR14T-G 的规格页。"),
    ("NET-00550", "WEB-N", "SMC/SMC", None, "没有找到 WEB-N 的规格表。"),
    ("NET-00565", "A700R", "TOTOLINK/TOTOLINK", "https://m.totolink.net/portal/list/index/id/18.html", "官网当前列表是 A702R，不是 A700R。不抄。"),
    ("NET-00568", "CA300", "TOTOLINK/TOTOLINK", "https://m.totolink.net/portal/list/index/id/49.html", "吸顶 AP 列表里没有 CA300。不抄 CA600 或 CA750。"),
    ("NET-00571", "G100R+", "TOTOLINK/TOTOLINK", None, "没有找到 G100R+ 的规格页。"),
    ("NET-00572", "G3R", "TOTOLINK/TOTOLINK", None, "没有找到 G3R 的规格页。"),
    ("NET-00573", "M665W", "TOTOLINK/TOTOLINK", None, "没有找到 M665W 的规格页。"),
    ("NET-00574", "M985W", "TOTOLINK/TOTOLINK", None, "没有找到 M985W 的规格页。"),
    ("NET-00575", "M995W", "TOTOLINK/TOTOLINK", None, "没有找到 M995W 的规格页。"),
    ("NET-00577", "N100R V3", "TOTOLINK/TOTOLINK", "https://product.pconline.com.cn/wireless_router/totolink/414774_detail.html", "找到的是 N100R+，不是 N100R V3。不抄。"),
]
UNWRITTEN = [
    {"standard_id": sid, "model": model, "brand": brand, "disposition": "待核", "url": url, "basis": why, "why": why,
     "confidence": None, "source_kind": None, "source_name": None, "summary": None}
    for sid, model, brand, url, why in PENDING
] + [
    {"standard_id": sid, "model": model, "brand": brand, "disposition": "仍未找到", "url": url, "basis": why, "why": why,
     "confidence": None, "source_kind": None, "source_name": None, "summary": None}
    for sid, model, brand, url, why in MISSING
]
EXPECTED = [
    518, 519, 520, 521, 522, 523, 524, 525, 527, 528, 529, 530, 531, 532, 533, 534, 535, 536, 537, 538, 539,
    540, 541, 542, 543, 544, 545, 546, 547, 548, 549, 550, 552, 554, 555, 561, 562, 565, 566, 567, 568, 569,
    570, 571, 572, 573, 574, 575, 577, 578,
]


def blob(fields) -> str:
    return "\n".join(value for _, _, value in fields)


def check_lists() -> None:
    ids = [row["standard_id"] for row in WRITTEN + UNWRITTEN]
    numbers = [int(sid.split("-")[1]) for sid in sorted(set(ids), key=lambda sid: int(sid.split("-")[1]))]
    if numbers != EXPECTED or len(ids) != 50:
        raise RuntimeError(f"不是这 50 条: {numbers}")
    sample = {row["standard_id"]: row for row in WRITTEN}
    if "1.4" in blob(sample["NET-00518"]["fields"]) or "26" in blob(sample["NET-00518"]["fields"]) or "38" in blob(sample["NET-00518"]["fields"]):
        raise RuntimeError("8150 抄了 8126")
    if "16Gbits" in blob(sample["NET-00519"]["fields"]) or "15 Watts" in blob(sample["NET-00519"]["fields"]):
        raise RuntimeError("8505 抄了 8508")
    if "10Gbits" in blob(sample["NET-00520"]["fields"]) or "9 Watts" in blob(sample["NET-00520"]["fields"]) or "80KBytes" in blob(sample["NET-00520"]["fields"]):
        raise RuntimeError("8508 抄了 8505")
    if "XFP" in blob(sample["NET-00528"]["fields"]) or "88Gbps" in blob(sample["NET-00528"]["fields"]) or "48Gbps" in blob(sample["NET-00528"]["fields"]):
        raise RuntimeError("4624 抄了相邻容量")
    if "XFP" not in blob(sample["NET-00530"]["fields"]) or "88Gbps" in blob(sample["NET-00530"]["fields"]):
        raise RuntimeError("4626-SFP 列不对")
    if "5 x 10" in blob(sample["NET-00538"]["fields"]) or "112Kbits" in blob(sample["NET-00538"]["fields"]):
        raise RuntimeError("GS8 抄了 GS5")
    if "1.43" in blob(sample["NET-00542"]["fields"]) or "2 dBi" in blob(sample["NET-00541"]["fields"]):
        raise RuntimeError("WBR14 天线抄串了")
    if "802.11ax" in blob(sample["NET-00578"]["fields"]):
        raise RuntimeError("N100R+ 不该有 ax")
    counts = {}
    for row in WRITTEN + UNWRITTEN:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"完全匹配": 5, "系列级参数": 3, "三方": 14, "待核": 10, "仍未找到": 18}:
        raise RuntimeError(counts)
    for row in WRITTEN:
        if len(row["note"]) > 255:
            raise RuntimeError(row["standard_id"])


def install_pdfs() -> dict[str, str]:
    ready = {}
    for key, (source_name, relative) in PDFS.items():
        source = SRC / source_name
        data = source.read_bytes()
        if not data.startswith(b"%PDF-"):
            raise RuntimeError(source_name)
        for root in (PDF_ROOT, PDF_MIRROR):
            dest = root / relative
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, dest)
            if dest.read_bytes()[:5] != b"%PDF-" or dest.stat().st_size != len(data):
                raise RuntimeError(relative)
        ready[key] = relative
    return ready


def peek_excel() -> None:
    wb = load_workbook(EXCEL, read_only=True)
    detail = wb["明细"]
    if detail.max_row != 354 or detail.cell(2, 2).value != "NET-00001" or detail.cell(354, 2).value != "NET-00517" or detail.cell(291, 2).value != "NET-00431" or detail.cell(291, 5).value != "仍未找到":
        raise RuntimeError(f"明细边界不对: {detail.max_row}")
    wb.close()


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


def snap(device: NetworkDevice) -> tuple:
    return (device.model, device.template_id, device.original_price, device.spec_product_id,
            device.alias or "", device.is_archived, device.rack_units)


def apply(db: Session) -> None:
    check_lists()
    peek_excel()
    pdfs = install_pdfs()
    frozen = {sid: snap(one(db, sid)) for sid in ("NET-00431", "NET-00517")}
    if frozen["NET-00431"][0] != "NG 5224XL-5G" or frozen["NET-00431"][3] or frozen["NET-00517"][0] != "8126L2" or not frozen["NET-00517"][3]:
        raise RuntimeError("冻结行状态不对")
    prices = {}
    for item_row in WRITTEN:
        device = one(db, item_row["standard_id"])
        if device.model != item_row["model"] or device.manufacturer != item_row["brand"] or device.spec_product_id or device.is_archived:
            raise RuntimeError(f"{item_row['standard_id']} 不能写")
        if device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports:
            raise RuntimeError(f"{item_row['standard_id']} 已有端口或交换容量")
        prices[item_row["standard_id"]] = (device.template_id, device.original_price, device.rack_units)
    for item_row in UNWRITTEN:
        device = one(db, item_row["standard_id"])
        if device.model != item_row["model"] or device.spec_product_id or device.is_archived:
            raise RuntimeError(f"{item_row['standard_id']} 不应写入")
    unwritten_snap = {item_row["standard_id"]: snap(one(db, item_row["standard_id"])) for item_row in UNWRITTEN}
    dump_database()
    for item_row in WRITTEN:
        device = one(db, item_row["standard_id"])
        relative = pdfs.get(item_row["pdf"]) if item_row["pdf"] else None
        method = item_row.get("method") or "三方页面/型号精确匹配"
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=device.manufacturer, series=device.series, model=device.model,
            device_category="网络", collection_result="已提取", field_count=len(item_row["fields"]),
            site=item_row["source_name"], page_url=item_row["url"], collect_date="2026-12-16",
            channel_type=item_row["source_kind"], channel_note=item_row["note"], remark=item_row["basis"],
            pdf_filename=relative,
        )
        db.add(spec)
        db.flush()
        for index, (section, name, value) in enumerate(item_row["fields"]):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        device.spec_product_id = spec.id
        device.spec_match_method = method
        device.source_level = "A" if item_row["source_kind"] == "官网" else "C"
        device.source_url = item_row["url"]
        device.evidence_file = relative
        device.spec_summary = item_row["summary"]
        if item_row["rack"] is not None:
            device.rack_units = item_row["rack"]
        device.switching_cap_gbps = None
        device.downlink_ports = None
        device.uplink_ports = None
    db.flush()
    for item_row in WRITTEN:
        device = one(db, item_row["standard_id"])
        template_id, original_price, old_rack = prices[item_row["standard_id"]]
        expect_rack = item_row["rack"] if item_row["rack"] is not None else old_rack
        relative = pdfs.get(item_row["pdf"]) if item_row["pdf"] else None
        if device.template_id != template_id or device.original_price != original_price or device.model != item_row["model"] or device.rack_units != expect_rack:
            raise RuntimeError(f"{item_row['standard_id']} 价格、模板、型号或高度被改")
        if device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports or device.evidence_file != relative:
            raise RuntimeError(f"{item_row['standard_id']} 结构化列或 PDF 不对")
    for sid, before in frozen.items():
        if snap(one(db, sid)) != before:
            raise RuntimeError(f"{sid} 被改了")
    for sid, before in unwritten_snap.items():
        if snap(one(db, sid)) != before:
            raise RuntimeError(f"{sid} 不应改")
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col, value)
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail = wb["明细"]
    if detail.max_row != 354 or detail.cell(354, 2).value != "NET-00517" or detail.cell(291, 5).value != "仍未找到":
        raise SystemExit("明细边界不对")
    kept = [detail.cell(row, col).value for row in (2, 291, 354) for col in range(1, 17)]
    pending = wb["待核"]
    if pending.cell(2, 2).value != "NET-00122":
        raise SystemExit("待核首行被改")
    pending_before = pending.max_row
    params = wb["参数明细"]
    third = wb["三方来源"]
    third_before = third.max_row
    existing = {detail.cell(row, 2).value for row in range(2, detail.max_row + 1)}
    rows_out = sorted(WRITTEN + UNWRITTEN, key=lambda item_row: int(item_row["standard_id"].split("-")[1]))
    for item_row in rows_out:
        if item_row["standard_id"] in existing:
            raise SystemExit(f"明细里已经有 {item_row['standard_id']}")
        written = "fields" in item_row
        relative = PDFS[item_row["pdf"]][1] if item_row.get("pdf") else None
        excel_row = detail.max_row + 1
        values = [
            "网络", item_row["standard_id"], item_row["brand"], item_row["model"], item_row["disposition"],
            item_row["model"], "", item_row.get("url"), relative, len(item_row["fields"]) if written else 0,
            item_row.get("summary"), item_row["basis"], item_row.get("confidence"), item_row.get("source_kind"),
            item_row.get("source_name"), None if written else item_row["why"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, excel_row, col, value)
        if written:
            for section, name, value in item_row["fields"]:
                excel_row = params.max_row + 1
                for col, cell in enumerate(["网络", item_row["standard_id"], item_row["brand"], item_row["model"], item_row["disposition"], section, name, value], 1):
                    _put(params, excel_row, col, cell)
            if item_row["disposition"] == "三方":
                excel_row = third.max_row + 1
                for col, cell in enumerate(["网络", item_row["standard_id"], item_row["brand"], item_row["model"], item_row["source_name"], item_row["url"], item_row["confidence"], item_row["basis"]], 1):
                    _put(third, excel_row, col, cell)
        elif item_row["disposition"] == "待核":
            excel_row = pending.max_row + 1
            for col, cell in enumerate(["网络", item_row["standard_id"], item_row["brand"], item_row["model"], item_row.get("url"), item_row["basis"]], 1):
                _put(pending, excel_row, col, cell)
    now = [detail.cell(row, col).value for row in (2, 291, 354) for col in range(1, 17)]
    if now != kept or detail.max_row != 404 or detail.cell(404, 2).value != "NET-00578" or detail.cell(355, 2).value != "NET-00518":
        raise SystemExit(f"映射追加不对: {detail.max_row} {detail.cell(355, 2).value}")
    if pending.max_row != pending_before + 10 or third.max_row != third_before + 14 or pending.cell(2, 2).value != "NET-00122":
        raise SystemExit("待核或三方行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-00518 至 NET-00578 这 50 条：完全匹配 5，系列级参数 3，三方 14，仍未找到 18，待核 10。8150L2 只写 50 口和 1.3W，没有回写 8126L2。NET-00431 仍是仍未找到。模板和原价未改。")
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
