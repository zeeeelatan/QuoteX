"""补 NET-00756 到 NET-00806 里还没有规格页的 50 条。

跳过已有规格的 NET-00778。只抄该型号那一列。带风向或端口后缀但没有独立列的记待核。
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
SRC = Path("/tmp/spec50g/pdf")
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
BATCH = "网络规格补采20261216-b10"
ARI = "阿里斯塔/Arista"
U750 = "https://www.arista.com/assets/data/pdf/Datasheets/CCS-750-Series-Datasheet.pdf"
U7010 = "https://www.arista.com/assets/data/pdf/Datasheets/7010TX-Datasheet.pdf"
UPLAT = "https://www.arista.com/en/products/platforms"
U7050 = "https://www.arista.com/assets/data/pdf/Datasheets/7050X3-Datasheet.pdf"
U7060 = "https://www.arista.com/assets/data/pdf/Datasheets/7060X_7260X_DS.pdf"
U7064 = "https://www.arista.com/assets/data/pdf/Datasheets/7060X4-Datasheet.pdf"
U7130L = "https://www.arista.com/assets/data/pdf/Datasheets/7130L-Series-Data-Sheet.pdf"
U7130Q = "https://www.arista.com/assets/data/pdf/Datasheets/7130-Layer-1-Quick-Look.pdf"
U7130E = "https://www.arista.com/assets/data/pdf/Datasheets/7130-FPGA-Switches-Quick-Look.pdf"
U7280 = "https://www.arista.com/assets/data/pdf/Datasheets/7280R-DataSheet.pdf"
U7280R3 = "https://www.arista.com/assets/data/pdf/Datasheets/7280R3-Data-Sheet.pdf"
U7020 = "https://www.iptrading.com.au/cdn/shop/files/7020R-48_Datasheet_1.pdf?v=3851030069488318695"
U7250 = "https://www.arista.com/en/qsg-7000-series-2ru/7000-series-2ru-overview?print=1&tmpl=component"
U7010T = "https://www.arista.com/assets/data/pdf/Datasheets/7010T-48_Datasheet.pdf"
U7150 = "https://www.arista.com/assets/data/pdf/Datasheets/7150S_Datasheet.pdf"
U7170 = "https://www.arista.com/assets/data/pdf/Datasheets/7170-Series-Datasheet.pdf"
U7050SX = "https://www.arista.com/assets/data/pdf/Datasheets/7050SX-128_64_Datasheet_S.pdf"
ENVX3 = "0 to 40°C (32 to 104°F); storage -40 to 70°C; relative humidity 5 to 90%"
ENV70 = "0 to 40°C; storage -40 to 70°C; relative humidity 5 to 95%"


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def item(**kwargs):
    kwargs.setdefault("rack", None)
    kwargs.setdefault("pdf", None)
    return kwargs


def series(standard_id, model, url, pdf, summary, basis, fields, rack=None, note="厂商规格书该列。"):
    return item(standard_id=standard_id, model=model, brand=ARI, disposition="系列级参数",
                url=url, source_name="Arista", source_kind="官网", confidence="高", pdf=pdf, rack=rack,
                method="官网规格书/系列该列", note=note, basis=basis, summary=summary, fields=fields)


def third(standard_id, model, url, summary, basis, fields, rack=None):
    return item(standard_id=standard_id, model=model, brand=ARI, disposition="三方",
                url=url, source_name="IP Trading", source_kind="三方", confidence="低", rack=rack,
                method="三方页面/型号精确匹配", note="经销商转载的 Arista 7020R 规格书。官网下载返回 406，未保存 PDF。低置信。",
                basis=basis, summary=summary, fields=fields)


PDFS = {
    "750": (SRC / "ccs750.pdf", "网络-阿里斯塔/ccs-750-series-datasheet.pdf"),
    "7010": (SRC / "7010tx.pdf", "网络-阿里斯塔/7010tx-datasheet.pdf"),
    "7050": (SRC / "7050x3.pdf", "网络-阿里斯塔/7050x3-datasheet.pdf"),
    "7060": (SRC / "7060x.pdf", "网络-阿里斯塔/7060x-7260x-datasheet.pdf"),
    "7064": (SRC / "7060x4.pdf", "网络-阿里斯塔/7060x4-datasheet.pdf"),
    "7280": (SRC / "7280r2.pdf", "网络-阿里斯塔/7280r-datasheet.pdf"),
    "7283": (SRC / "7280r3.pdf", "网络-阿里斯塔/7280r3-datasheet.pdf"),
    "l1": (SRC / "7130l1.pdf", "网络-阿里斯塔/7130-layer1-quick-look.pdf"),
    "fpga": (SRC / "7130fpga.pdf", "网络-阿里斯塔/7130-fpga-quick-look.pdf"),
    "7130l": (
        Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs/网络-阿里斯塔/7130L-Series-Data-Sheet.pdf"),
        "网络-阿里斯塔/7130L-Series-Data-Sheet.pdf",
    ),
}

X4_MAX = "最大 400GbE 32、200GbE 64、100GbE 128、50GbE 128、40GbE 64、1/10GbE 130。口数是最大值。"
X4_SHARE = rows(
    ("性能", "最大端口", X4_MAX),
    ("性能", "Throughput", "25.6 Tbps"),
    ("性能", "Packets/Second", "8 Bpps"),
    ("性能", "Latency", "700 ns"),
    ("硬件", "CPU", "Multi-Core x86"),
    ("硬件", "System Memory", "8 Gigabytes"),
    ("硬件", "Flash Storage Memory", "8 Gigabytes"),
    ("硬件", "Packet Buffer Memory", "64MB (Dynamic Buffer Allocation)"),
    ("电源", "Typical/Max Power Draw", "388W/989W"),
    ("硬件", "Size (WxHxD)", "17.32 x 1.71 x 26.4 in (48.3 x 4.4 x 67 cm)"),
    ("硬件", "Weight", "21lbs (9.5kg)"),
    ("硬件", "Airflow", "Front to Rear only"),
    ("硬件", "Rack Units", "1RU"),
)


WRITTEN = [
    series("NET-00756", "750 Series 5-Slot", U750, "750", "5 槽；7RU；交换卡 1.15Tbps",
           "CCS-755 机箱列：5 个线卡槽、最大 240 口、7RU。1.15Tbps 是配套交换卡 CCS-755-X3-SC，不是已配置端口。没有抄 8 槽的 384 口和 1.6Tbps。",
           rows(
               ("硬件", "Supervisor slots", "2"),
               ("硬件", "Linecard slots", "5"),
               ("性能", "Maximum ports", "Maximum 240 ports of 10G 60W, 2.5G 60W, 1G 30W or 1/2.5/5/10G 90W"),
               ("硬件", "System Height", "7 RU"),
               ("电源", "Hot-swap Power Supplies", "6"),
               ("硬件", "Hot-swappable Fans", "6"),
               ("硬件", "Dimensions (HxWxD)", "12 x 17.4 x 16.5 in (30.5 x 44.2 x 41.2cm)"),
               ("硬件", "Weight (Empty)", "54.56 lbs (24.8 kg)"),
               ("硬件", "Acoustics measured", "69.1 dBA at 50%; 77.9 dBA at 100%"),
               ("性能", "Switch card CCS-755-X3-SC", "Throughput 1.15Tbps; 850Mpps; typical/max power 82W (160W)"),
               ("硬件", "Series packet buffer", "32MB integrated packet buffer"),
               ("硬件", "Series MAC", "160K Max"),
           ), rack=7),
    series("NET-00757", "750 Series 8-Slot", U750, "750", "8 槽；10RU；交换卡 1.6Tbps",
           "CCS-758 机箱列：8 个线卡槽、最大 384 口、10RU。1.6Tbps 是配套交换卡 CCS-758-X3-SC。没有抄 5 槽的 240 口和 1.15Tbps。",
           rows(
               ("硬件", "Supervisor slots", "2"),
               ("硬件", "Linecard slots", "8"),
               ("性能", "Maximum ports", "Maximum 384 ports of 10G 60W, 2.5G 60W, 1G 30W or 1/2.5/5/10G 90W"),
               ("硬件", "System Height", "10 RU"),
               ("电源", "Hot-swap Power Supplies", "10"),
               ("硬件", "Hot-swappable Fans", "8"),
               ("硬件", "Dimensions (HxWxD)", "17.3 x 17.4 x 16.5 in (43.9 x 44.2 x 41.2cm)"),
               ("硬件", "Weight (Empty)", "69.52 lbs (31.6 kg)"),
               ("硬件", "Acoustics measured", "69.85 dBA at 50%; 79.53 dBA at 100%"),
               ("性能", "Switch card CCS-758-X3-SC", "Throughput 1.6Tbps; 850Mpps; typical/max power 101W (174W)"),
               ("硬件", "Series packet buffer", "32MB integrated packet buffer"),
               ("硬件", "Series MAC", "160K Max"),
           ), rack=10),
    series("NET-00758", "7010TX", U7010, "7010", "48 个千兆电口；4 个 25G；296 Gbps",
           "平台页型号就是 7010TX。规格书 7010TX-48 四列的端口、296 Gbps、220 Mpps 和 2.8 微秒相同。内存和功耗各列不同，不写。",
           rows(
               ("接口", "Ports", "48 x 10/100/1000 Mb RJ-45; 4 x 1/10/25GbE SFP"),
               ("性能", "Throughput", "296 Gbps"),
               ("性能", "Packets/Second", "220 Mpps"),
               ("性能", "Latency", "From 2.8 microseconds"),
               ("硬件", "CPU", "Dual-Core x86"),
               ("硬件", "Flash Storage Memory", "8 Gigabytes"),
               ("硬件", "Packet Buffer Memory", "4 MB"),
               ("硬件", "Size (WxHxD)", "17.3 x 1.71 x 10.8 in (43.9 x 4.35 x 27.6cm)"),
               ("硬件", "Rack", "1RU"),
           ), rack=1, note="平台页与 7010TX 规格书共有行。内存和功耗未写。"),
    third("NET-00760", "7020SR-24C2", U7020, "24 个 10G；2 个 100G；880 Gbps",
          "7020SR-24C2 列：24 个 10G SFP+、2 个 100G、880 Gbps、Quad-Core、深度 15.8 英寸。没有抄 32C2 的 1.04 Tbps 和 Dual-Core。表头的 E 是停产注记。",
          rows(
              ("接口", "Ports", "24 x 10G SFP+; 2 x 100G QSFP100"),
              ("性能", "Throughput", "880 Gbps"),
              ("性能", "Packets/Second", "300 Mpps"),
              ("硬件", "CPU", "Quad-Core x86"),
              ("硬件", "System Memory", "8 Gigabytes"),
              ("硬件", "Flash Storage Memory", "4 Gigabytes"),
              ("硬件", "Packet Buffer Memory", "3 Gigabytes"),
              ("电源", "Typical/Max Power", "95W / 105W"),
              ("硬件", "Size (WxHxD)", "17.3 x 1.71 x 15.8 in (43.9 x 4.34 x 40.1cm)"),
              ("硬件", "Weight", "16.5 lbs (7.5kg)"),
              ("硬件", "Rack", "1RU"),
              ("环境", "Environment", ENV70),
          ), rack=1),
    third("NET-00761", "7020SR-32C2", U7020, "32 个 10G；2 个 100G；1.04 Tbps",
          "7020SR-32C2 列：32 个 10G SFP+、2 个 100G、1.04 Tbps、Dual-Core、深度 13.6 英寸。没有抄 24C2 的 880 Gbps 和 Quad-Core。",
          rows(
              ("接口", "Ports", "32 x 10G SFP+; 2 x 100G QSFP100"),
              ("性能", "Throughput", "1.04 Tbps"),
              ("性能", "Packets/Second", "300 Mpps"),
              ("硬件", "CPU", "Dual-Core x86"),
              ("硬件", "System Memory", "8 Gigabytes"),
              ("硬件", "Flash Storage Memory", "8 Gigabytes"),
              ("硬件", "Packet Buffer Memory", "3 Gigabytes"),
              ("电源", "Typical/Max Power", "160W / 189W"),
              ("硬件", "Size (WxHxD)", "17.3 x 1.71 x 13.6 in (43.9 x 4.34 x 34.7cm)"),
              ("硬件", "Weight", "14.4 lbs (6.4kg)"),
              ("硬件", "Rack", "1RU"),
              ("环境", "Environment", ENV70),
          ), rack=1),
    series("NET-00764", "7050CX3-32S", U7050, "7050", "32 个 100G；6.4 Tbps；1RU",
           "7050CX3-32S 列：32x QSFP100、2x SFP+、3.2 (6.4) Tbps、内存 8 GB 可选 16 GB。没有抄 32C 的 16 GB 标配，也没有写 -F 订货行。",
           rows(
               ("接口", "Ports", "32x QSFP100; 2x SFP+"),
               ("性能", "Throughput", "3.2 (6.4) Tbps"),
               ("性能", "Packets/Second", "2 Bpps"),
               ("性能", "Latency", "800 ns"),
               ("硬件", "CPU", "Quad-Core x86"),
               ("硬件", "System Memory", "8 GB (16 GB optional)"),
               ("硬件", "Flash Storage", "8 GB (32 GB optional)"),
               ("硬件", "Packet Buffer Mem", "32 MB (Dynamic Buffer Allocation)"),
               ("电源", "Typical/Max Power", "168W / 343W"),
               ("硬件", "Size (WxHxD)", "17.3 x 1.75 x 16 in (44 x 4.4 x 40.64 cm)"),
               ("硬件", "Weight", "20 lbs (9.1kgs)"),
               ("硬件", "Airflow", "Front to Rear and Rear to Front"),
               ("硬件", "Rack Units", "1RU"),
               ("环境", "Environment", ENVX3),
           ), rack=1),
    series("NET-00765", "7050QX-32S", UPLAT, None, "32 个 40G；4 个 10G；2.56 Tbps",
           "平台表 7050QX-32S 自己的一行：4 个 10G SFP+、32 个 40G QSFP+、550-650ns、1RU、2.56 Tbps。7050X 规格书没有下到，没有补其它字段。",
           rows(
               ("接口", "Ports", "4 10G SFP+; 32 40G QSFP+"),
               ("性能", "Latency", "550-650ns"),
               ("性能", "Switching Capacity", "2.56 Tbps"),
               ("硬件", "RU", "1"),
           ), rack=1, note="平台对照表该行。规格书未下载，没有扩写。"),
    series("NET-00766", "7050SX3-48YC12", U7050, "7050", "48 个 25G；12 个 100G；4.8 Tbps",
           "7050SX3-48YC12 列：48x SFP25、12x QSFP100、2.4 (4.8) Tbps、风向只有 Front to Rear。没有抄 48YC8 的 8 个 100G。",
           rows(
               ("接口", "Ports", "48x SFP25; 12x QSFP100"),
               ("性能", "Throughput", "2.4 (4.8) Tbps"),
               ("性能", "Packets/Second", "2 Bpps"),
               ("性能", "Latency", "800 ns"),
               ("硬件", "System Memory", "8 GB"),
               ("硬件", "Flash Storage", "8 GB"),
               ("硬件", "Packet Buffer Mem", "32 MB (Dynamic Buffer Allocation)"),
               ("电源", "Typical/Max Power", "170W / 325W"),
               ("硬件", "Size (WxHxD)", "17.3 x 1.75 x 17.5 in (44 x 4.4 x 44.6 cm)"),
               ("硬件", "Weight", "20.3 lbs (9.22kgs)"),
               ("硬件", "Airflow", "Front to Rear"),
               ("硬件", "Rack Units", "1RU"),
               ("环境", "Environment", ENVX3),
           ), rack=1),
    series("NET-00767", "7050SX3-48YC8", U7050, "7050", "48 个 25G；8 个 100G；4 Tbps",
           "7050SX3-48YC8 列：48x SFP25、8x QSFP100、2 (4) Tbps。没有抄 48YC12 的 12 个 100G，也没有抄 48YC8C 的 16 GB 内存。",
           rows(
               ("接口", "Ports", "48x SFP25; 8x QSFP100"),
               ("性能", "Throughput", "2 (4) Tbps"),
               ("性能", "Packets/Second", "1 Bpps"),
               ("性能", "Latency", "800 ns"),
               ("硬件", "System Memory", "8 GB"),
               ("硬件", "Flash Storage", "8 GB"),
               ("硬件", "Packet Buffer Mem", "32 MB (Dynamic Buffer Allocation)"),
               ("电源", "Typical/Max Power", "124W / 301W"),
               ("硬件", "Size (WxHxD)", "17.3 x 1.75 x 18.4 in (44 x 4.4 x 46.8 cm)"),
               ("硬件", "Airflow", "Front to Rear and Rear to Front"),
               ("硬件", "Rack Units", "1RU"),
               ("环境", "Environment", "0 to 40°C。海拔每升 1000m，-F 且 QSFP 大于 4.5W 或 -R 且 SFP 2.5W、QSFP 4.5W 时，最高温度降低 2°C。"),
           ), rack=1),
    series("NET-00772", "7060CX2-32S", U7060, "7060", "32 个 100G；6.4 Tbps；缓冲 22MB",
           "7060CX2-32S 列：32x QSFP100、2x SFP+、6.4 Tbps、内存 8 GB、缓冲 22MB。没有抄 7060CX-32S 的 4 GB 和 16MB。",
           rows(
               ("接口", "Ports", "32 x QSFP100; 2x SFP+"),
               ("性能", "Throughput", "6.4 Tbps"),
               ("性能", "Packets/Second", "3.3 Bpps"),
               ("性能", "Latency", "450ns"),
               ("硬件", "CPU", "Multi-Core x86"),
               ("硬件", "System Memory", "8 Gigabytes"),
               ("硬件", "Packet Buffer Memory", "22MB (Dynamic Buffer Allocation)"),
               ("电源", "Typical/Max Power", "187W / 333W"),
               ("硬件", "Size (WxHxD)", "19 x 1.75 x 16 inches (48.3 x 4.4 x 40.64cm)"),
               ("硬件", "Weight", "21lbs (9.5kg)"),
               ("硬件", "RU", "1"),
               ("环境", "Environment", ENV70),
           ), rack=1),
    series("NET-00773", "7060CX-32S", U7060, "7060", "32 个 100G；6.4 Tbps；缓冲 16MB",
           "7060CX-32S 列：内存 4 GB、缓冲 16MB。没有抄 CX2 的 8 GB 和 22MB。",
           rows(
               ("接口", "Ports", "32 x QSFP100; 2x SFP+"),
               ("性能", "Throughput", "6.4 Tbps"),
               ("性能", "Packets/Second", "3.3 Bpps"),
               ("性能", "Latency", "450ns"),
               ("硬件", "CPU", "Multi-Core x86"),
               ("硬件", "System Memory", "4 Gigabytes"),
               ("硬件", "Packet Buffer Memory", "16MB (Dynamic Buffer Allocation)"),
               ("电源", "Typical/Max Power", "187W / 333W"),
               ("硬件", "Size (WxHxD)", "19 x 1.75 x 16 inches (48.3 x 4.4 x 40.64cm)"),
               ("硬件", "Weight", "21lbs (9.5kg)"),
               ("硬件", "RU", "1"),
               ("环境", "Environment", ENV70),
           ), rack=1),
    series("NET-00774", "7060DX4-32", U7064, "7064", "32 个 QSFP-DD 400G；25.6 Tbps",
           "7060DX4-32 列的端口是 32 x QSFP-DD。没有抄 PX4 的 OSFP。吞吐用规格表的 25.6 Tbps，不用概述里的 12.8 Tbps。",
           rows(("接口", "Ports", "32 x QSFP-DD; 2x SFP+")) + X4_SHARE, rack=1),
    series("NET-00775", "7060PX4-32", U7064, "7064", "32 个 OSFP 400G；25.6 Tbps",
           "7060PX4-32 列的端口是 32 x OSFP。没有抄 DX4 的 QSFP-DD。通栏的功耗、尺寸和 25.6 Tbps 两列相同。",
           rows(("接口", "Ports", "32 x OSFP; 2x SFP+")) + X4_SHARE, rack=1),
    series("NET-00776", "7060SX2-48YC6", U7060, "7060", "48 个 25G；6 个 100G；3.6 Tbps",
           "7060SX2-48YC6 列：48 x SFP25、6x QSFP100、3.6 Tbps、缓冲 22MB。没有抄 32 口 100G 型号。",
           rows(
               ("接口", "Ports", "48 x SFP25; 6x QSFP100"),
               ("性能", "Throughput", "3.6 Tbps"),
               ("性能", "Packets/Second", "2.7 Bpps"),
               ("性能", "Latency", "450ns"),
               ("硬件", "System Memory", "8 Gigabytes"),
               ("硬件", "Packet Buffer Memory", "22MB (Dynamic Buffer Allocation)"),
               ("电源", "Typical/Max Power", "240W / 385W"),
               ("硬件", "Size (WxHxD)", "19 x 1.75 x 16 inches (48.3 x 4.4 x 40.64cm)"),
               ("硬件", "Weight", "19.4lbs (8.8kg)"),
               ("硬件", "RU", "1"),
               ("环境", "Environment", ENV70),
           ), rack=1),
    series("NET-00779", "7130-48EH", U7130E, "fpga", "48 个 SFP+；3 个 VU9P；1RU",
           "FPGA 速查表 48EH 行：3 个 VU9P、48 个 SFP+、1RU。没有抄 7130L 的单片 FPGA 和 5ns。",
           rows(
               ("硬件", "FPGA", "Xilinx Virtex UltraScale+ VU9P"),
               ("硬件", "FPGA Quantity", "3"),
               ("接口", "SFP+ Ports", "48"),
               ("接口", "FPGA Ports", "56 central / 14 leaf"),
               ("硬件", "RU", "1"),
           ), rack=1, note="7130 FPGA 速查表 48EH 行。"),
    series("NET-00781", "7130-48L", U7130L, "7130l", "48 个 SFP+；VU7P；5 ns；1U",
           "7130-48L 列：VU7P Speed Grade 2、5 ns、190W、1U。没有抄 48LB 的 VU9P。仅欧盟外供应。",
           rows(
               ("接口", "Ports", "48 x SFP+; 2 x RJ45"),
               ("硬件", "FPGA Model", "VU7P Speed Grade 2"),
               ("硬件", "DRAM", "32GB DDR"),
               ("性能", "Throughput", "100M-11.3Gbps"),
               ("性能", "Layer 1 Latency", "5 ns"),
               ("硬件", "System Memory", "8 GB RAM"),
               ("电源", "Max Power Draw", "190W"),
               ("硬件", "Rack Units", "1U"),
               ("硬件", "Weight", "9kg/20lbs"),
               ("硬件", "Availability", "Only available outside of the EU"),
           ), rack=1),
    series("NET-00782", "7130-48LB", U7130L, "7130l", "48 个 SFP+；VU9P；5 ns；1U",
           "7130-48LB 列：VU9P Speed Grade 3、5 ns、190W、1U。没有抄 48L 的 VU7P，也没有抄 32LB 的 SSD 盘位。",
           rows(
               ("接口", "Ports", "48 x SFP+; 2 x RJ45"),
               ("硬件", "FPGA Model", "VU9P Speed Grade 3"),
               ("硬件", "DRAM", "32GB DDR"),
               ("硬件", "SSD Drive Bays", "No"),
               ("性能", "Throughput", "100M-11.3Gbps"),
               ("性能", "Layer 1 Latency", "5 ns"),
               ("硬件", "System Memory", "8 GB RAM"),
               ("电源", "Max Power Draw", "190W"),
               ("硬件", "Rack Units", "1U"),
               ("硬件", "Weight", "9kg/20lbs"),
           ), rack=1),
    series("NET-00783", "7130-96", U7130Q, "l1", "96 个 SFP+；6 ns；2RU",
           "Layer 1 速查表平台列 7130-96：96 个 SFP+、6 ns、2RU。没有抄 7130-96L 的 FPGA。",
           rows(
               ("接口", "SFP+ Interfaces", "96"),
               ("性能", "Interface rate", "100M-11.3Gbps"),
               ("性能", "Port-to-Port Latency", "6 ns"),
               ("硬件", "RU", "2"),
               ("硬件", "Airflow", "Front-Rear or Rear-Front"),
               ("电源", "Power Supplies", "Redundant AC or DC"),
           ), rack=2, note="7130 Layer 1 速查表 7130-96 列。"),
    series("NET-00784", "7130-96L", U7130L, "7130l", "96 个 SFP+；VU7P；6 ns；2U",
           "7130-96L 列：VU7P、6 ns、388W、2U。没有抄 96LB 的 VU9P，也没有抄 48L 的 5 ns。",
           rows(
               ("接口", "Ports", "96 x SFP+; 2 x RJ45"),
               ("硬件", "FPGA Model", "VU7P Speed Grade 2"),
               ("硬件", "DRAM", "32GB DDR"),
               ("性能", "Throughput", "100M-11.3Gbps"),
               ("性能", "Layer 1 Latency", "6 ns"),
               ("硬件", "System Memory", "8 GB RAM"),
               ("电源", "Max Power Draw", "388W"),
               ("硬件", "Rack Units", "2U"),
               ("硬件", "Weight", "12kg/26lbs"),
           ), rack=2),
    series("NET-00785", "7130-96LB", U7130L, "7130l", "96 个 SFP+；VU9P；6 ns；2U",
           "7130-96LB 列：VU9P Speed Grade 3、6 ns、388W、2U。没有抄 96L 的 VU7P。",
           rows(
               ("接口", "Ports", "96 x SFP+; 2 x RJ45"),
               ("硬件", "FPGA Model", "VU9P Speed Grade 3"),
               ("硬件", "DRAM", "32GB DDR"),
               ("性能", "Throughput", "100M-11.3Gbps"),
               ("性能", "Layer 1 Latency", "6 ns"),
               ("硬件", "System Memory", "8 GB RAM"),
               ("电源", "Max Power Draw", "388W"),
               ("硬件", "Rack Units", "2U"),
               ("硬件", "Weight", "12kg/26lbs"),
           ), rack=2),
    series("NET-00792", "7250QX-64", U7250, None, "2RU；19 x 3.5 x 21.8 英寸；42 lbs",
           "2RU 安装指导列出 DCS-7250QX-64 的尺寸和重量。电源规格是电源模块输入，不写成交换机功耗。没有抄 7260QX-64。",
           rows(
               ("硬件", "Size", "48.3 x 8.9 x 55.3 cm (19 x 3.5 x 21.8 inches)"),
               ("硬件", "Weight", "19.2 kg (42 lbs)"),
               ("硬件", "Guide", "7000 Series 2RU"),
           ), rack=2, note="2RU 安装指导中的该型号尺寸和重量。"),
    series("NET-00793", "7260CX3-64", UPLAT, None, "64 个 100G；450ns；2RU；12.8 Tbps",
           "平台表 7260CX3-64 自己的一行是 450ns。没有抄 7260CX-64 的 550ns 到 1500ns，也没有抄它的功耗。",
           rows(
               ("接口", "Ports", "64 100G QSFP"),
               ("性能", "Latency", "450ns"),
               ("性能", "Switching Capacity", "12.8Tbps"),
               ("硬件", "RU", "2"),
           ), rack=2, note="平台对照表该行。没有把它写成 7260CX-64。"),
    series("NET-00794", "7260CX-64", U7060, "7060", "64 个 100G；12.8 Tbps；2RU",
           "7260CX-64 列：64x QSFP100、12.8Tbps、时延 550 到 1500ns、Dual-Core i7、44.1lbs。平台表写 2RU。没有抄 CX3 的 450ns。",
           rows(
               ("接口", "Ports", "64x QSFP100; 2x SFP+"),
               ("性能", "Throughput", "12.8Tbps"),
               ("性能", "Packets/Second", "9.52 Bpps"),
               ("性能", "Latency", "550 to 1500ns"),
               ("硬件", "CPU", "Dual-Core i7 x86"),
               ("硬件", "System Memory", "8 Gigabytes"),
               ("硬件", "Packet Buffer Memory", "64MB (Dynamic Buffer Allocation)"),
               ("电源", "Typical/Max Power", "1672W / 2090W"),
               ("硬件", "Size (WxHxD)", "19 x 3.5 x 18 inches (48.3 x 8.8 x 45.7 cm)"),
               ("硬件", "Weight", "44.1lbs (20.0kg)"),
               ("硬件", "RU", "2"),
               ("环境", "Environment", ENV70),
           ), rack=2),
    series("NET-00795", "7260QX-64", U7060, "7060", "64 个 40G；5.12 Tbps；2RU",
           "7260QX-64 列：64x QSFP+、5.12Tbps、550ns、35.5 lbs。没有抄 CX-64 的 100G 和 12.8Tbps。",
           rows(
               ("接口", "Ports", "64x QSFP+; 2x SFP+"),
               ("性能", "Throughput", "5.12Tbps"),
               ("性能", "Packets/Second", "3.3 Bpps"),
               ("性能", "Latency", "550ns"),
               ("硬件", "CPU", "Multi-Core x86"),
               ("硬件", "System Memory", "4 Gigabytes"),
               ("硬件", "Packet Buffer Memory", "16MB (Dynamic Buffer Allocation)"),
               ("电源", "Typical/Max Power", "315W / 800W"),
               ("硬件", "Size (WxHxD)", "19 x 3.5 x 18 inches (48.3 x 8.8 x 45.7 cm)"),
               ("硬件", "Weight", "35.5 lbs (16.1kg)"),
               ("硬件", "RU", "2"),
               ("环境", "Environment", ENV70),
           ), rack=2),
    series("NET-00796", "7280SR-48C6", U7280, "7280", "48 个 SFP+；6 个 100G；2.16 Tbps",
           "7280SR-48C6 列：48 x SFP+、6 x QSFP100、2.16 Tbps、缓冲 4 GB、263W/381W。表头 E 是停产注记。没有抄 SR2 的 25G 和 3.6 Tbps。",
           rows(
               ("接口", "Ports", "48 x SFP+; 6 x QSFP100"),
               ("性能", "Throughput", "2.16 Tbps"),
               ("性能", "Packets/Second", "720 Mpps"),
               ("性能", "Latency", "From 3.8 us"),
               ("硬件", "System Memory", "8 GB (32 GB optional)"),
               ("硬件", "Packet Buffer Memory", "4 GB"),
               ("电源", "Typical/Max Power", "263W / 381W"),
               ("硬件", "Size (WxHxD)", "19 x 1.75 x 16 in (48.3 x 4.4 x 40.6cm)"),
               ("硬件", "Weight", "17.8lbs (8.1kg)"),
               ("硬件", "Rack Units", "1 U"),
               ("硬件", "NEBS", "Yes"),
           ), rack=1),
    series("NET-00797", "7280TR-48C6", U7280, "7280", "48 个 10GBase-T；6 个 100G；2.16 Tbps",
           "7280TR-48C6 列：48 x 10G-T、6 x QSFP100、290W/405W、22.2lbs、NEBS 为 No。没有抄 SR 的 SFP+ 和 263W。",
           rows(
               ("接口", "Ports", "48 x 10G-T; 6 x QSFP100"),
               ("性能", "Throughput", "2.16 Tbps"),
               ("性能", "Packets/Second", "720 Mpps"),
               ("性能", "Latency", "From 3.8 us"),
               ("硬件", "System Memory", "8 GB (32 GB optional)"),
               ("硬件", "Packet Buffer Memory", "4 GB"),
               ("电源", "Typical/Max Power", "290W / 405W"),
               ("硬件", "Size (WxHxD)", "19 x 1.75 x 16 in (48.3 x 4.4 x 40.6cm)"),
               ("硬件", "Weight", "22.2lbs (10.1kg)"),
               ("硬件", "Rack Units", "1 U"),
               ("硬件", "NEBS", "No"),
           ), rack=1),
    series("NET-00799", "7280CR3-32D4", U7280R3, "7283", "32 个 100G；4 个 QSFP-DD；4.8 Tbps",
           "7280CR3-32D4 列的 400G 口是 QSFP-DD。没有抄 32P4 的 OSFP，也没有把 K 列的 64 GB 标配写进来。",
           rows(
               ("接口", "Ports", "32 x QSFP100; 4 x QSFP-DD"),
               ("性能", "Throughput (FDX)", "4.8 (9.6) Tbps"),
               ("性能", "Packets/Second", "2 Bpps"),
               ("性能", "Latency", "From 3.8 us"),
               ("硬件", "CPU", "Quad-Core x86"),
               ("硬件", "System Memory", "8 GB (64 GB optional)"),
               ("硬件", "Packet Buffer Memory", "8 GB"),
               ("电源", "Typical/Max Power", "535 W / 851 W"),
               ("硬件", "Size (WxHxD)", "17.3 x 1.72 x 22.0 in (43.99 x 4.37 x 55.83 cm)"),
               ("硬件", "Rack Units", "1 U"),
           ), rack=1),
    series("NET-00800", "7280CR3-32P4", U7280R3, "7283", "32 个 100G；4 个 OSFP；4.8 Tbps",
           "7280CR3-32P4 列的 400G 口是 OSFP。没有抄 32D4 的 QSFP-DD。",
           rows(
               ("接口", "Ports", "32 x QSFP100; 4 x OSFP"),
               ("性能", "Throughput (FDX)", "4.8 (9.6) Tbps"),
               ("性能", "Packets/Second", "2 Bpps"),
               ("性能", "Latency", "From 3.8 us"),
               ("硬件", "CPU", "Quad-Core x86"),
               ("硬件", "System Memory", "8 GB (64 GB optional)"),
               ("硬件", "Packet Buffer Memory", "8 GB"),
               ("电源", "Typical/Max Power", "535 W / 851 W"),
               ("硬件", "Size (WxHxD)", "17.3 x 1.72 x 22.0 in (43.99 x 4.37 x 55.83 cm)"),
               ("硬件", "Rack Units", "1 U"),
           ), rack=1),
    series("NET-00801", "7280CR3-36S", U7280R3, "7283", "36 个 100G 形态口；2.4 Tbps；内存 64 GB",
           "7280CR3-36S 列：28 个 QSFP100、6 个 QSFP200、2 个 QSFP-DD，内存这一格就是 64 GB。没有抄 K-36A 的 262W。",
           rows(
               ("接口", "Ports", "28 x QSFP100; 6 x QSFP200; 2 x QSFP-DD"),
               ("性能", "最大 400G 口", "2"),
               ("性能", "Throughput (FDX)", "2.4 (4.8) Tbps"),
               ("性能", "Packets/Second", "1 Bpps"),
               ("硬件", "System Memory", "64 Gigabytes"),
               ("硬件", "Packet Buffer Memory", "4 GB"),
               ("电源", "Typical/Max Power", "254 W / 423 W"),
               ("硬件", "Rack Units", "1 U"),
           ), rack=1),
    series("NET-00802", "7280CR3-96", U7280R3, "7283", "96 个 100G；9.6 Tbps；2U",
           "7280CR3-96 列：96 x QSFP100、9.6 (19.2) Tbps、2 U、1003W/1803W。没有抄 K 列以外的 1U 型号。",
           rows(
               ("接口", "Ports", "96 x QSFP100"),
               ("性能", "Throughput (FDX)", "9.6 (19.2) Tbps"),
               ("性能", "Packets/Second", "4 Bpps"),
               ("硬件", "System Memory", "64 Gigabytes"),
               ("硬件", "Packet Buffer Memory", "16 GB"),
               ("电源", "Typical/Max Power", "1003 W / 1803 W"),
               ("硬件", "Size (WxHxD)", "17.3 x 3.46 x 29.96 in (43.99 x 8.79 x 76.1 cm)"),
               ("硬件", "Weight", "52 lbs (23.6 kg)"),
               ("硬件", "Rack Units", "2 U"),
           ), rack=2),
    series("NET-00803", "7280CR3K-32P4", U7280R3, "7283", "32 个 100G；4 个 OSFP；内存 64 GB",
           "7280CR3K-32P4 有独立列，系统内存是 64 GB，不是基础列的 8 GB 可选。端口仍是 4 个 OSFP。功耗格是空的，不从旁边抄。",
           rows(
               ("接口", "Ports", "32 x QSFP100; 4 x OSFP"),
               ("性能", "Throughput (FDX)", "4.8 (9.6) Tbps"),
               ("性能", "Packets/Second", "2 Bpps"),
               ("硬件", "CPU", "Quad-Core x86"),
               ("硬件", "System Memory", "64 Gigabytes"),
               ("硬件", "Packet Buffer Memory", "8 GB"),
               ("硬件", "SSD Storage", "120 GB"),
               ("硬件", "Rack Units", "1 U"),
           ), rack=1),
    series("NET-00804", "7280CR3K-36S", U7280R3, "7283", "与 36S 相同的端口；内存 64 GB",
           "7280CR3K-36S 独立列的端口和 36S 相同，内存格是 64 GB。没有抄 36A 的八核 CPU 和 262W。",
           rows(
               ("接口", "Ports", "28 x QSFP100; 6 x QSFP200; 2 x QSFP-DD"),
               ("性能", "Throughput (FDX)", "2.4 (4.8) Tbps"),
               ("硬件", "CPU", "Quad-Core x86"),
               ("硬件", "System Memory", "64 Gigabytes"),
               ("硬件", "Packet Buffer Memory", "4 GB"),
               ("硬件", "Rack Units", "1 U"),
           ), rack=1),
    series("NET-00805", "7280DR3-24", U7280R3, "7283", "24 个 QSFP-DD；9.6 Tbps；1U",
           "7280DR3-24 列是 24 x QSFP-DD。没有抄旁边 PR3 的 OSFP，也没有写不存在的 48 口列。",
           rows(
               ("接口", "Ports", "24 x QSFP-DD"),
               ("性能", "Throughput (FDX)", "9.6 (19.2) Tbps"),
               ("性能", "Packets/Second", "4 Bpps"),
               ("性能", "Latency", "From 3.8 us"),
               ("硬件", "System Memory", "8 GB (64 GB optional)"),
               ("硬件", "Packet Buffer Memory", "16 GB"),
               ("电源", "Typical/Max Power", "650 W / 1100 W"),
               ("硬件", "Size (WxHxD)", "17.3 x 1.72 x 22.6 in (43.99 x 4.37 x 57.4 cm)"),
               ("硬件", "Weight", "28 lbs (12.7 kg)"),
               ("硬件", "Rack Units", "1 U"),
           ), rack=1),
]

UNWRITTEN = [
    item(standard_id="NET-00759", model="DCS-7010T-48-F", brand=ARI, disposition="待核", url=U7010T,
         basis="规格表列名是 7010T-48。-F 是风向后缀，没有独立列。不抄 7010T-48，也不抄 7010TX。"),
    item(standard_id="NET-00762", model="7020TR", brand=ARI, disposition="待核", url=U7020,
         basis="规格表列名是 7020TR-48，库内型号没有 48。不把 48 口列抄到 7020TR。"),
    item(standard_id="NET-00763", model="7020TRA", brand=ARI, disposition="待核", url=U7020,
         basis="规格表列名是 7020TRA-48，库内型号没有 48。不把 48 口列抄到 7020TRA。"),
    item(standard_id="NET-00768", model="DCS-7050CX3-32S-F", brand=ARI, disposition="待核", url=U7050,
         basis="规格表列名是 7050CX3-32S。-F 没有独立列。不把基础列抄到前向风订货号。"),
    item(standard_id="NET-00769", model="DCS-7050SX2-72Q-R", brand=ARI, disposition="待核", url=U7050SX,
         basis="规格表列名是 7050SX2-72Q。-R 没有独立列。不把 72Q 基础列抄到后向风订货号。"),
    item(standard_id="NET-00770", model="DCS-7050SX3-48YC12-F", brand=ARI, disposition="待核", url=U7050,
         basis="规格表列名是 7050SX3-48YC12。-F 没有独立列。不抄基础列。"),
    item(standard_id="NET-00771", model="DCS-7050TX3-48C8-F", brand=ARI, disposition="待核", url=U7050,
         basis="规格表列名是 7050TX3-48C8。-F 没有独立列。不抄基础列。"),
    item(standard_id="NET-00777", model="7130-16G3", brand=ARI, disposition="待核", url=U7130Q,
         basis="Layer 1 表只有 7130-16，没有 7130-16G3。不抄 16 口基础列。"),
    item(standard_id="NET-00780", model="7130-48G3", brand=ARI, disposition="待核", url=U7130Q,
         basis="Layer 1 表只有 7130-48，没有 7130-48G3。不抄 48 口基础列。"),
    item(standard_id="NET-00786", model="DCS-7130S-24-F", brand=ARI, disposition="仍未找到", url=U7130L,
         basis="7130L 订货表和 Layer 1、FPGA 速查表都没有 DCS-7130S-24。不新建，也不删除。"),
    item(standard_id="NET-00787", model="DCS-7150S-24-F", brand=ARI, disposition="待核", url=U7150,
         basis="规格表列名是 7150S-24。-F 没有独立列。不抄 24 口列。"),
    item(standard_id="NET-00788", model="DCS-7150S-52-CL-F", brand=ARI, disposition="待核", url=U7150,
         basis="规格表列名是 7150S-52。-CL 和 -F 没有独立列。不抄 52 口列。"),
    item(standard_id="NET-00789", model="7170-32C", brand=ARI, disposition="仍未找到", url=U7170,
         basis="7170 规格书地址返回 406。法规对照表只有 SKU 名称，没有端口和性能列。"),
    item(standard_id="NET-00790", model="7170-32CD", brand=ARI, disposition="仍未找到", url=U7170,
         basis="7170 规格书地址返回 406。法规对照表把 32CD 和 32C 列在一起，没有单独的规格列。"),
    item(standard_id="NET-00791", model="7170-64C", brand=ARI, disposition="仍未找到", url=U7170,
         basis="7170 规格书地址返回 406。法规对照表有 DCS-7170-64C 名称，没有规格列。"),
    item(standard_id="NET-00798", model="DCS-7280SR-48C6-R", brand=ARI, disposition="待核", url=U7280,
         basis="规格表列名是 7280SR-48C6。-R 没有独立列。不把基础列抄到后向风订货号。"),
    item(standard_id="NET-00806", model="7280DR3-48", brand=ARI, disposition="待核", url=U7280R3,
         basis="7280R3 规格书和平台表有 7280DR3-24，没有 7280DR3-48。不抄 24 口列。"),
]


def blob(fields) -> str:
    return "\n".join(value for _, _, value in fields)


def by_id(standard_id: str):
    for row in WRITTEN:
        if row["standard_id"] == standard_id:
            return blob(row["fields"])
    raise KeyError(standard_id)


def check_lists() -> None:
    ids = [row["standard_id"] for row in WRITTEN + UNWRITTEN]
    expect = [f"NET-{num:05d}" for num in range(756, 807) if num != 778]
    if sorted(ids, key=lambda sid: int(sid.split("-")[1])) != expect or len(ids) != 50:
        raise RuntimeError(f"不是这 50 条: {len(ids)}")
    if "NET-00778" in ids:
        raise RuntimeError("不应重写 7130-32LB")
    five, eight = by_id("NET-00756"), by_id("NET-00757")
    if "1.6Tbps" in five or "384" in five or "1.15Tbps" not in five:
        raise RuntimeError("5 槽抄了 8 槽")
    if "1.15Tbps" in eight or "240" in eight or "1.6Tbps" not in eight:
        raise RuntimeError("8 槽抄了 5 槽")
    small, large = by_id("NET-00760"), by_id("NET-00761")
    if "880 Gbps" not in small or "Quad-Core" not in small or "1.04" in small or "Dual-Core" in small:
        raise RuntimeError("7020SR-24C2 抄错列")
    if "1.04 Tbps" not in large or "Dual-Core" not in large or "880" in large or "Quad-Core" in large:
        raise RuntimeError("7020SR-32C2 抄错列")
    if "12x QSFP100" not in by_id("NET-00766") or "8x QSFP100" in by_id("NET-00766"):
        raise RuntimeError("48YC12 口数不对")
    if "8x QSFP100" not in by_id("NET-00767") or "12x QSFP100" in by_id("NET-00767"):
        raise RuntimeError("48YC8 口数不对")
    if "22MB" not in by_id("NET-00772") or "4 Gigabytes" in by_id("NET-00772"):
        raise RuntimeError("CX2 抄了 CX")
    if "16MB" not in by_id("NET-00773") or "22MB" in by_id("NET-00773") or "8 Gigabytes" in by_id("NET-00773"):
        raise RuntimeError("CX 抄了 CX2")
    if "QSFP-DD" not in by_id("NET-00774") or "OSFP" in by_id("NET-00774"):
        raise RuntimeError("DX4 抄了 PX4")
    if "OSFP" not in by_id("NET-00775") or "QSFP-DD" in by_id("NET-00775"):
        raise RuntimeError("PX4 抄了 DX4")
    if "FPGA" in by_id("NET-00783") or "6 ns" not in by_id("NET-00783"):
        raise RuntimeError("7130-96 抄了 FPGA 列")
    if "VU7P" not in by_id("NET-00781") or "VU9P" in by_id("NET-00781"):
        raise RuntimeError("48L 抄了 48LB")
    if "VU9P" not in by_id("NET-00782") or "VU7P" in by_id("NET-00782"):
        raise RuntimeError("48LB 抄了 48L")
    if "4 x QSFP-DD" not in by_id("NET-00799") or "OSFP" in by_id("NET-00799"):
        raise RuntimeError("32D4 抄了 32P4")
    if "4 x OSFP" not in by_id("NET-00800") or "QSFP-DD" in by_id("NET-00800"):
        raise RuntimeError("32P4 抄了 32D4")
    if "24 x QSFP-DD" not in by_id("NET-00805") or "24 x OSFP" in by_id("NET-00805"):
        raise RuntimeError("DR3-24 抄了 PR3")
    if "2 U" not in by_id("NET-00802"):
        raise RuntimeError("CR3-96 高度不对")
    if "64 Gigabytes" not in by_id("NET-00803") or "8 GB (64 GB optional)" in by_id("NET-00803"):
        raise RuntimeError("CR3K 抄了基础内存")
    if "450ns" not in by_id("NET-00793") or "1500" in by_id("NET-00793"):
        raise RuntimeError("CX3 抄了 CX")
    if "550 to 1500ns" not in by_id("NET-00794") or "450ns" in by_id("NET-00794"):
        raise RuntimeError("CX 抄了 CX3")
    counts = {}
    for row in WRITTEN + UNWRITTEN:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        if row.get("note") and len(row["note"]) > 255:
            raise RuntimeError(row["model"])
    if counts != {"系列级参数": 31, "三方": 2, "待核": 13, "仍未找到": 4}:
        raise RuntimeError(counts)


def install_pdfs() -> dict[str, str]:
    saved = {}
    for key, (source, relative) in PDFS.items():
        data = source.read_bytes()
        if not data.startswith(b"%PDF-"):
            raise RuntimeError(relative)
        for root in PDF_ROOTS:
            dest = root / relative
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not dest.exists() or dest.read_bytes()[:5] != b"%PDF-":
                shutil.copyfile(source, dest)
            if not dest.read_bytes().startswith(b"%PDF-"):
                raise RuntimeError(relative)
        saved[key] = relative
    text = subprocess.check_output(["pdftotext", "-f", "1", "-l", "2", str(PDFS["7010"][0]), "-"], text=True, errors="replace")
    if "7010TX" not in text:
        raise RuntimeError("7010TX 手册不对")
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
    kept = one(db, "NET-00778")
    if kept.model != "7130-32LB" or kept.spec_product_id != 44927 or kept.is_archived:
        raise RuntimeError("7130-32LB 状态不对")
    frozen = (kept.spec_product_id, kept.original_price, kept.template_id, kept.rack_units, kept.model)
    prices = {}
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        if device.model != row["model"] or device.manufacturer != row["brand"] or device.spec_product_id or device.is_archived:
            raise RuntimeError(f"{row['standard_id']} 不能写")
        prices[row["standard_id"]] = (device.template_id, device.original_price, device.rack_units)
    for row in UNWRITTEN:
        device = one(db, row["standard_id"])
        if device.model != row["model"] or device.spec_product_id or device.is_archived:
            raise RuntimeError(f"{row['standard_id']} 不应写入")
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
        device.source_level = "A" if row["source_kind"] == "官网" else "C"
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
        if device.template_id != template_id or device.original_price != original_price or device.rack_units != expect_rack or device.model != row["model"]:
            raise RuntimeError(f"{row['standard_id']} 价格、模板或高度被改")
        if device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports:
            raise RuntimeError(f"{row['standard_id']} 结构化列被写入")
    now = one(db, "NET-00778")
    if (now.spec_product_id, now.original_price, now.template_id, now.rack_units, now.model) != frozen:
        raise RuntimeError("7130-32LB 被改了")
    for row in UNWRITTEN:
        device = one(db, row["standard_id"])
        if device.spec_product_id or device.is_archived:
            raise RuntimeError(f"{row['standard_id']} 不应改")
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col, value)
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail = wb["明细"]
    if detail.max_row != 518 or detail.cell(2, 2).value != "NET-00001" or detail.cell(514, 2).value != "NET-00755" or detail.cell(518, 2).value != "NET-00626":
        raise SystemExit(f"明细边界不对: {detail.max_row} {detail.cell(518, 2).value}")
    kept = [detail.cell(row, col).value for row in (2, 514, 518) for col in range(1, 17)]
    pending, third_sheet, alias, params = wb["待核"], wb["三方来源"], wb["并入别名"], wb["参数明细"]
    pending_before, third_before, alias_before = pending.max_row, third_sheet.max_row, alias.max_row
    if pending.cell(2, 2).value != "NET-00122" or alias.cell(2, 2).value != "NET-00008":
        raise SystemExit("附表首行被改")
    existing = {detail.cell(row, 2).value for row in range(2, detail.max_row + 1)}
    rows_out = sorted(WRITTEN + UNWRITTEN, key=lambda row: int(row["standard_id"].split("-")[1]))
    pending_added = third_added = 0
    for row in rows_out:
        if row["standard_id"] in existing:
            raise SystemExit(f"明细里已经有 {row['standard_id']}")
        written = "fields" in row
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
            if row["disposition"] == "三方":
                third_added += 1
                excel_row = third_sheet.max_row + 1
                for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["source_name"], row["url"], row["confidence"], row["basis"]], 1):
                    _put(third_sheet, excel_row, col, cell)
        elif row["disposition"] == "待核":
            pending_added += 1
            excel_row = pending.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row.get("url"), row["basis"]], 1):
                _put(pending, excel_row, col, cell)
    now = [detail.cell(row, col).value for row in (2, 514, 518) for col in range(1, 17)]
    if now != kept or detail.max_row != 568 or detail.cell(519, 2).value != "NET-00756" or detail.cell(568, 2).value != "NET-00806":
        raise SystemExit(f"追加不对: {detail.max_row} {detail.cell(519, 2).value} {detail.cell(568, 2).value}")
    if pending_added != 13 or third_added != 2 or pending.max_row != pending_before + 13 or third_sheet.max_row != third_before + 2 or alias.max_row != alias_before:
        raise SystemExit(f"附表不对 待核{pending_added} 三方{third_added}")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-00756 至 NET-00806 跳过已有规格的 7130-32LB 后这 50 条：完全匹配 0，系列级参数 31，三方 2，仍未找到 4，待核 13，并入别名 0。风向和端口后缀没有独立列的没有抄基础列。原价和模板未改。")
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
