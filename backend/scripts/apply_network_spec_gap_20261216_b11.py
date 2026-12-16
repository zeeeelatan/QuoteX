"""补 NET-00807 到 NET-00865 里还没有规格页的 50 条。

跳过已有规格的 NET-00829 到 NET-00837。只抄该型号那一列。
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
BATCH = "网络规格补采20261216-b11"
ARI = "阿里斯塔/Arista"
UTT = "艾泰/UTT"
U7280 = "https://www.arista.com/assets/data/pdf/Datasheets/7280R-DataSheet.pdf"
U7283 = "https://www.arista.com/assets/data/pdf/Datasheets/7280R3-Data-Sheet.pdf"
U7368 = "https://www.arista.com/assets/data/pdf/Datasheets/7368X4-Datasheet.pdf"
U7388 = "https://www.arista.com/assets/data/pdf/Datasheets/7388X5-Datasheet.pdf"
U7500 = "https://www.arista.com/assets/data/pdf/Datasheets/7500RDataSheet.pdf"
U7503 = "https://www.arista.com/assets/data/pdf/Datasheets/7500R3-Data-Sheet.pdf"
U7300 = "https://www.arista.com/assets/data/pdf/Datasheets/7300X3-Datasheet.pdf"
U2620 = "https://www.utt.com.cn/productdetail.php?modelid=266"
U640 = "https://www.utt.com.cn/productdetail.php?modelid=229"
U521 = "https://www.utt.com.cn/productdetail.php?modelid=202"
U510 = "http://utt.com.cn/productdetail.php?modelid=141"
U651 = "http://www.utt.com.cn/download.php?f=1&file=%2Fdownload%2Fdocuments%2F20170614165405.pdf&id=2209"
UUTT = "https://www.utt.com.cn/h-col-107.html"


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def item(**kwargs):
    kwargs.setdefault("rack", None)
    kwargs.setdefault("pdf", None)
    kwargs.setdefault("confidence", "高")
    return kwargs


def series(standard_id, model, brand, url, pdf, summary, basis, fields, rack=None, note="厂商规格书该列。"):
    return item(standard_id=standard_id, model=model, brand=brand, disposition="系列级参数",
                url=url, source_name="Arista" if brand == ARI else "UTT", source_kind="官网", pdf=pdf, rack=rack,
                method="官网规格书/系列该列", note=note, basis=basis, summary=summary, fields=fields)


def exact(standard_id, model, brand, url, source, summary, basis, fields, pdf=None, note="官网该型号页面。"):
    return item(standard_id=standard_id, model=model, brand=brand, disposition="完全匹配",
                url=url, source_name=source, source_kind="官网", pdf=pdf,
                method="官网文档/型号精确匹配", note=note, basis=basis, summary=summary, fields=fields)


PDFS = {
    "7280": (Path("/tmp/spec50g/pdf/7280r2.pdf"), "网络-阿里斯塔/7280r-datasheet.pdf"),
    "7283": (Path("/tmp/spec50g/pdf/7280r3.pdf"), "网络-阿里斯塔/7280r3-datasheet.pdf"),
    "7368": (Path("/tmp/spec50h/7368.pdf"), "网络-阿里斯塔/7368x4-datasheet.pdf"),
    "7503": (Path("/tmp/spec50h/7500r3.pdf"), "网络-阿里斯塔/7500r3-datasheet.pdf"),
}

WRITTEN = [
    series("NET-00807", "7280PR3-24", ARI, U7283, "7283", "24 个 OSFP；9.6 Tbps；1U",
           "7280PR3-24 列是 24 x OSFP、内存 8 GB 可选 64 GB、650W/1100W。没有抄旁边 DR3 的 QSFP-DD，也没有写不存在的 48 口列。",
           rows(
               ("接口", "Ports", "24 x OSFP"),
               ("性能", "Throughput (FDX)", "9.6 (19.2) Tbps"),
               ("性能", "Packets/Second", "4 Bpps"),
               ("硬件", "System Memory", "8 GB (64 GB optional)"),
               ("硬件", "Packet Buffer Memory", "16 GB"),
               ("电源", "Typical/Max Power", "650 W / 1100 W"),
               ("硬件", "Size (WxHxD)", "17.3 x 1.72 x 22.6 in (43.99 x 4.37 x 57.4 cm)"),
               ("硬件", "Weight", "28 lbs (12.7 kg)"),
               ("硬件", "Rack Units", "1 U"),
           ), rack=1),
    series("NET-00809", "7280PR3K-24", ARI, U7283, "7283", "24 个 OSFP；内存 64 GB；1U",
           "7280PR3K-24 独立列的系统内存是 64 GB，端口仍是 24 x OSFP。功耗格为空，不从 PR3-24 抄 650W。",
           rows(
               ("接口", "Ports", "24 x OSFP"),
               ("性能", "Throughput (FDX)", "9.6 (19.2) Tbps"),
               ("性能", "Packets/Second", "4 Bpps"),
               ("硬件", "CPU", "Quad-Core x86"),
               ("硬件", "System Memory", "64 Gigabytes"),
               ("硬件", "Packet Buffer Memory", "16 GB"),
               ("硬件", "SSD Storage", "120 GB"),
               ("硬件", "Rack Units", "1 U"),
           ), rack=1),
    series("NET-00810", "7280QR-C36", ARI, U7280, "7280", "24 个 40G 加 12 个 100G；4.32 Tbps",
           "7280QR-C36 列：36 个 QSFP，其中 24 个 QSFP+ 和 12 个 QSFP100，吞吐 4.32 Tbps。表头 E 是停产注记。没有抄 C72 的 72 口和 6.4 Tbps。",
           rows(
               ("接口", "Ports", "36 x QSFP (24x QSFP+ and 12x QSFP100)"),
               ("性能", "Throughput", "4.32 Tbps"),
               ("性能", "Packets/Second", "1.44 Bpps"),
               ("硬件", "System Memory", "8 GB (32 GB optional)"),
               ("硬件", "Packet Buffer Memory", "8 GB"),
               ("电源", "Typical/Max Power", "324W / 499W"),
               ("硬件", "Size (WxHxD)", "19 x 1.75 x 20.6 in (48.3 x 4.4 x 52.3cm)"),
               ("硬件", "Weight", "21lbs (9.7kg)"),
               ("硬件", "Rack Units", "1 U"),
           ), rack=1),
    series("NET-00811", "7280SR2-48YC6", ARI, U7280, "7280", "48 个 25G；6 个 100G；3.6 Tbps",
           "7280SR2-48YC6 列：48 x SFP25、6 x QSFP100、3.6 Tbps、425W/647W、AlgoMatch 为 No。没有抄 SR2A 的 450W。",
           rows(
               ("接口", "Ports", "48 x SFP25; 6 x QSFP100"),
               ("性能", "Throughput", "3.6 Tbps"),
               ("性能", "Packets/Second", "1.67 Bpps"),
               ("硬件", "System Memory", "8 GB (32 GB optional)"),
               ("硬件", "Packet Buffer Memory", "8 GB"),
               ("电源", "Typical/Max Power", "425W / 647W"),
               ("硬件", "Weight", "22.9lbs (10.4kg)"),
               ("硬件", "AlgoMatch", "No"),
               ("硬件", "Rack Units", "1 U"),
           ), rack=1),
    series("NET-00812", "7280SR2A-48YC6", ARI, U7280, "7280", "48 个 25G；6 个 100G；450W/685W",
           "7280SR2A-48YC6 列的端口和 3.6 Tbps 与 SR2 相同，功耗是 450W/685W，AlgoMatch 为 Yes。没有抄 SR2 的 425W。",
           rows(
               ("接口", "Ports", "48 x SFP25; 6 x QSFP100"),
               ("性能", "Throughput", "3.6 Tbps"),
               ("性能", "Packets/Second", "1.67 Bpps"),
               ("硬件", "System Memory", "8 GB (32 GB optional)"),
               ("硬件", "Packet Buffer Memory", "8 GB"),
               ("电源", "Typical/Max Power", "450W / 685W"),
               ("硬件", "Weight", "22.9lbs (10.4kg)"),
               ("硬件", "AlgoMatch", "Yes"),
               ("硬件", "Rack Units", "1 U"),
           ), rack=1),
    series("NET-00813", "7280SR2K-48C6", ARI, U7280, "7280", "24 个 25G 加 24 个 10G；2.88 Tbps",
           "7280SR2K-48C6 独立列：24 x SFP25、24 x SFP+、6 x QSFP100、2.88 Tbps、内存 32 GB。没有抄 SR2-48YC6 的 48 个 25G 和 3.6 Tbps。",
           rows(
               ("接口", "Ports", "24 x SFP25; 24 x SFP+; 6 x QSFP100"),
               ("性能", "Throughput", "2.88 Tbps"),
               ("性能", "Packets/Second", "835 Mpps"),
               ("硬件", "System Memory", "32 Gigabytes"),
               ("硬件", "Packet Buffer Memory", "4 GB"),
               ("电源", "Typical/Max Power", "215W / 370W"),
               ("硬件", "Size (WxHxD)", "19 x 1.75 x 16 in (48.3 x 4.4 x 40.6cm)"),
               ("硬件", "Weight", "20lbs (9kg)"),
               ("硬件", "Rack Units", "1 U"),
           ), rack=1),
    series("NET-00814", "7280SR3-48YC8", ARI, U7283, "7283", "48 个 25G；8 个 100G；内存 8 GB",
           "7280SR3-48YC8 列：48 个 1/10/25G、8 个 100G、2.0 (4.0) Tbps、系统内存 8 GB。没有抄 K 列的 64 GB。",
           rows(
               ("接口", "Ports", "48 x SFP 1/10/25G; 8 x QSFP100"),
               ("性能", "Throughput (FDX)", "2.0 (4.0) Tbps"),
               ("性能", "Packets/Second", "1 Bpps"),
               ("硬件", "CPU", "Quad-Core x86"),
               ("硬件", "System Memory", "8 Gigabytes"),
               ("硬件", "Packet Buffer Memory", "4 GB"),
               ("电源", "Typical/Max Power", "154 W / 324 W"),
               ("硬件", "Rack Units", "1 U"),
           ), rack=1),
    series("NET-00815", "7280SR3K-48YC8", ARI, U7283, "7283", "48 个 25G；8 个 100G；内存 64 GB",
           "7280SR3K-48YC8 独立列的系统内存是 64 GB，CPU 仍是四核。没有抄 48YC8A 的八核，也没有把基础列的 8 GB 写进来。",
           rows(
               ("接口", "Ports", "48 x SFP 1/10/25G; 8 x QSFP100"),
               ("性能", "Throughput (FDX)", "2.0 (4.0) Tbps"),
               ("硬件", "CPU", "Quad-Core x86"),
               ("硬件", "System Memory", "64 Gigabytes"),
               ("硬件", "Packet Buffer Memory", "4 GB"),
               ("硬件", "SSD Storage", "120 GB"),
               ("电源", "Typical/Max Power", "154 W / 324 W"),
               ("硬件", "Rack Units", "1 U"),
           ), rack=1),
    series("NET-00818", "7368X4", ARI, U7368, "7368", "4RU；最大 32 个 400G；12.8 Tbps",
           "概述写明 7368X4 最多 32 个 400G 或 128 个 100G 或 128 个 25G，系统转发 12.8 Tbps。机箱列 DCS-7368-CH 是 4RU。没有把线卡的 16 口写成整机端口，也没有采用平台表里的 25.6 Tbps。",
           rows(
               ("性能", "Maximum interfaces", "Up to 32 ports of 400G, 128 ports of 100G, or 128 ports of 25G"),
               ("性能", "System forwarding", "12.8 Tbps / 8 Bpps"),
               ("性能", "Latency", "From 700 ns"),
               ("硬件", "Packet Buffer", "64 MB"),
               ("硬件", "Interface module slots", "8"),
               ("硬件", "Rack Space", "4RU"),
               ("硬件", "Chassis size excluding handles", "7 x 17.4 x 22 in"),
               ("硬件", "Weight", "Chassis only 30 lbs (13.6 kg); fully configured 85 lbs (38.6 kg)"),
               ("电源", "Typical/Max Power", "810 W / 1526 W"),
           ), rack=4),
    series("NET-00819", "7388X5", ARI, U7388, None, "4RU；最大 64 个 400G；25.6 Tbps",
           "7388X5 规格书概述：最多 64 个 400G、128 个 200G 或 128 个 100G，系统 25.6 Tbps，4RU。PDF 下载返回 406，未保存文件。没有抄 7368X4 的 12.8 Tbps。",
           rows(
               ("性能", "Maximum interfaces", "Up to 64 ports of 400G, 128 ports of 200G, or 128 ports of 100G"),
               ("性能", "System forwarding", "25.6 Tbps and up to 10.66 Bpps"),
               ("性能", "Latency", "From 825 ns"),
               ("硬件", "Packet Buffer", "114 MB"),
               ("硬件", "Interface module slots", "8"),
               ("硬件", "Rack Space", "4RU"),
               ("硬件", "Weight", "Chassis only 36 lbs (16.3 kg); fully configured 109 lbs (49.44 kg)"),
               ("电源", "Max System Power", "3458 W"),
           ), rack=4, note="官网规格书。PDF 下载返回 406，只留链接。"),
    series("NET-00820", "7504R", ARI, U7500, None, "4 槽；7RU；最大 38 Tbps",
           "概述写明 7504R 是 4 槽 7RU。机箱表 DCS-7504N 列：最大 10GbE 576、100GbE 144、吞吐 38 Tbps/17.3Bpps。没有抄 7504R3 的 76.8 Tbps。PDF 下载返回 406。",
           rows(
               ("硬件", "Linecard slots", "4"),
               ("硬件", "Supervisor slots", "2"),
               ("硬件", "Rack", "7RU"),
               ("性能", "Maximum density", "Maximum 576x10GbE, 576x25GbE, 144x40GbE, 288x50GbE, 144x100GbE"),
               ("性能", "Maximum throughput", "38 Tbps / 17.3 Bpps"),
               ("硬件", "Dimensions", "12.25 x 19 x 31.3 in (31.2 x 48.3 x 79.5 cm) / 7RU"),
               ("硬件", "Weight", "Chassis only 76.5 lbs (34.7 kg); full system 222 lbs (101 kg)"),
               ("电源", "Max Power Consumption", "5640W"),
           ), rack=7, note="官网规格书该列。PDF 下载返回 406，只留链接。"),
    series("NET-00821", "7508R", ARI, U7500, None, "8 槽；13RU；最大 75 Tbps",
           "概述写明 7508R 是 8 槽 13RU。机箱表对应列最大吞吐 75 Tbps/34.5Bpps。没有抄 12 槽或 16 槽。PDF 下载返回 406。",
           rows(
               ("硬件", "Linecard slots", "8"),
               ("硬件", "Rack", "13RU"),
               ("性能", "Maximum density", "Maximum 1152x10GbE, 1152x25GbE, 288x40GbE, 576x50GbE, 288x100GbE"),
               ("性能", "Maximum throughput", "75 Tbps / 34.5 Bpps"),
               ("硬件", "Dimensions", "22.75 x 19 x 31.3 in (57.8 x 48.3 x 79.5 cm) / 13RU"),
               ("硬件", "Weight", "Chassis only 95 lbs (43.1 kg); full system 400 lbs (182 kg)"),
               ("电源", "Max Power Consumption", "11000W"),
           ), rack=13, note="官网规格书该列。PDF 下载返回 406，只留链接。"),
    series("NET-00822", "7512R", ARI, U7500, None, "12 槽；18RU；最大 115 Tbps",
           "概述写明 7512R 是 12 槽 18RU。机箱表对应列最大吞吐 115 Tbps/51Bpps。没有抄 16 槽的 150 Tbps。PDF 下载返回 406。",
           rows(
               ("硬件", "Linecard slots", "12"),
               ("硬件", "Rack", "18RU"),
               ("性能", "Maximum density", "Maximum 1728x10GbE, 1728x25GbE, 432x40GbE, 864x50GbE, 432x100GbE"),
               ("性能", "Maximum throughput", "115 Tbps / 51 Bpps"),
               ("硬件", "Dimensions", "31.5 x 19 x 33.4 in (80.1 x 48.3 x 84.8 cm) / 18RU"),
               ("硬件", "Weight", "Chassis only 185 lbs (84 kg); full system 661 lbs (300 kg)"),
               ("电源", "Max Power Consumption", "16600W"),
           ), rack=18, note="官网规格书该列。PDF 下载返回 406，只留链接。"),
    series("NET-00823", "7516R", ARI, U7500, None, "16 槽；29RU；最大 150 Tbps",
           "概述写明 7516R 是 16 槽 29RU。机箱表 DCS-7516NE 列最大吞吐 150 Tbps/69Bpps。没有抄 12 槽。PDF 下载返回 406。",
           rows(
               ("硬件", "Linecard slots", "16"),
               ("硬件", "Rack", "29RU"),
               ("性能", "Maximum density", "Maximum 2304x10GbE, 2304x25GbE, 576x40GbE, 1152x50GbE, 576x100GbE"),
               ("性能", "Maximum throughput", "150 Tbps / 69 Bpps"),
               ("硬件", "Dimensions", "50.3 x 19 x 37.1 in (128.9 x 48.3 x 94.1 cm) / 29RU"),
               ("硬件", "Weight", "Chassis only 295 lbs (134 kg); full system 1025 lbs (465 kg)"),
               ("电源", "Max Power Consumption", "22000W"),
           ), rack=29, note="官网规格书该列。PDF 下载返回 406，只留链接。"),
    series("NET-00824", "DCS-7504N-CH", ARI, U7500, None, "空机箱；2 主控槽、4 线卡槽、6 交换槽",
           "订货行写明 DCS-7504N-CH 是 7504N 空机箱，电源另购。不把满配最大口数和 38 Tbps 写到这一行。",
           rows(
               ("订货", "Description", "Arista 7504N chassis, 2 supervisor slots, 4 line card slots, 6 fabric slots, AC or DC power ordered separately"),
           ), note="官网订货行。PDF 下载返回 406，只留链接。"),
    series("NET-00825", "DCS-7504R-BND", ARI, U7500, None, "7504N 机箱加 4 个 3kW 电源、6 个交换模块、1 个 Sup2",
           "订货行只描述这一套捆绑：7504N 机箱、4 个 3kW 电源、6 个 FM-R、1 个 Sup2。不写满配最大口数。",
           rows(
               ("订货", "Bundle", "7504N chassis, 4x3kW PS, 6xFM-R, 1xSup2"),
           ), note="官网订货行。PDF 下载返回 406，只留链接。"),
    series("NET-00826", "7504R3", ARI, U7503, "7503", "4 槽；7RU；最大 76.8 Tbps",
           "7500R3 机箱表 DCS-7504N 列对应 4 槽 7RU，最大吞吐 76.8 Tbps/16 Bpps，最大 400G 96。没有抄 7504R 的 38 Tbps 和 576 个 10G。",
           rows(
               ("硬件", "Linecard slots", "4"),
               ("硬件", "Rack Units", "7"),
               ("性能", "Maximum density", "Maximum 768x10G, 768x25G, 144x40G, 768x50G, 384x100G, 96x400G"),
               ("性能", "Maximum throughput", "76.8 Tbps / 16 Bpps"),
               ("硬件", "Dimensions", "12.25 x 17.3 x 31.3 in (31.2 x 44.1 x 79.5 cm)"),
               ("硬件", "Weight", "Chassis only 76.5 lbs (34.7 kg); full system 222 lbs (101 kg)"),
               ("电源", "Max Power Consumption", "4827 W"),
           ), rack=7),
    series("NET-00827", "7508R3", ARI, U7503, "7503", "8 槽；13RU；最大 153 Tbps",
           "7500R3 机箱表 DCS-7508N 列：8 槽、13RU、最大 153 Tbps/32 Bpps、最大 400G 192。没有抄 7508R 的 75 Tbps。",
           rows(
               ("硬件", "Linecard slots", "8"),
               ("硬件", "Rack Units", "13"),
               ("性能", "Maximum density", "Maximum 1536x10G, 1536x25G, 288x40G, 1536x50G, 768x100G, 192x400G"),
               ("性能", "Maximum throughput", "153 Tbps / 32 Bpps"),
               ("硬件", "Dimensions", "22.75 x 17.3 x 31.3 in (57.8 x 44.1 x 79.5 cm)"),
               ("硬件", "Weight", "Chassis only 95 lbs (43.1 kg); full system 400 lbs (182 kg)"),
               ("电源", "Max Power Consumption", "9024 W"),
           ), rack=13),
    series("NET-00828", "7512R3", ARI, U7503, "7503", "12 槽；18RU；最大 230 Tbps",
           "7500R3 机箱表 DCS-7512N 列：12 槽、18RU、最大 230 Tbps/48 Bpps、最大 400G 288。没有抄 8 槽或 4 槽。",
           rows(
               ("硬件", "Linecard slots", "12"),
               ("硬件", "Rack Units", "18"),
               ("性能", "Maximum density", "Maximum 2304x10G, 2304x25G, 432x40G, 2304x50G, 1152x100G, 288x400G"),
               ("性能", "Maximum throughput", "230 Tbps / 48 Bpps"),
               ("硬件", "Dimensions", "31.5 x 17.3 x 33.4 in (80.1 x 44.1 x 84.8 cm)"),
               ("硬件", "Weight", "Chassis only 185 lbs (84 kg); full system 661 lbs (300 kg)"),
               ("电源", "Max Power Consumption", "14601 W"),
           ), rack=18),
    exact("NET-00850", "A651W", UTT, U651, "UTT", "1 个百兆 WAN；4 个百兆 LAN；1200Mbps",
          "艾泰 A651W 产品介绍写明 1 个 10/100M WAN、4 个 10/100M LAN、4 根 7dBi、最高 1200Mbps。内存 64M 记在系统内存，不是 cache。直接下载返回 404，未保存 PDF。没有写 U。",
          rows(
              ("接口", "WAN", "1 个 RJ-45（10/100M 自适应）"),
              ("接口", "LAN", "4 个 RJ-45（10/100M 自适应）"),
              ("无线", "天线", "2.4GHz 2x7dBi；5GHz 2x7dBi"),
              ("性能", "无线传输速率", "最高 1200Mbps"),
              ("硬件", "CPU", "MTK 580MHz"),
              ("硬件", "FLASH", "8M"),
              ("硬件", "内存", "64M"),
              ("电源", "电源", "DC 12V 0.5A；功耗小于 6W"),
              ("环境", "工作温度", "0-40℃"),
          ), note="官网产品介绍。PDF 下载返回 404，只留链接。"),
    exact("NET-00860", "HiPER 2620G", UTT, U2620, "UTT", "默认 2 个千兆 WAN；3 个千兆 LAN",
          "官网产品页标题是 HiPER 2620G，正文写默认 2 个千兆 WAN 和 3 个千兆 LAN，可动态互换。页面参数表是乱码模板，不采用。没有写 U。",
          rows(
              ("接口", "WAN", "默认 2 个千兆 WAN 口，支持动态互换"),
              ("接口", "LAN", "默认 3 个千兆 LAN 口"),
              ("软件", "行为管理", "第二代上网行为管理"),
              ("软件", "VPN", "PPTP/L2TP、IPsec VPN"),
              ("软件", "无线控制器", "可对艾泰 AP 统一管理"),
          ), note="官网产品页可见条目。参数表模板未采用。"),
]

UNWRITTEN = [
    item(standard_id="NET-00808", model="7280PR3-48", brand=ARI, disposition="待核", url=U7283,
         basis="7280R3 规格书有 7280PR3-24，没有 7280PR3-48。不抄 24 口列。"),
    item(standard_id="NET-00816", model="7304X", brand=ARI, disposition="待核", url=U7300,
         basis="现行规格书是 7300X3，机箱列吞吐是 25.6 Tbps。旧架构说明的列名是 7304 不是 7304X。不把 X3 或 7304 列抄过来。"),
    item(standard_id="NET-00817", model="7308X", brand=ARI, disposition="待核", url=U7300,
         basis="现行规格书是 7300X3，机箱列吞吐是 51.2 Tbps。旧架构说明的列名是 7308 不是 7308X。不抄这两列。"),
    item(standard_id="NET-00838", model="520W", brand=UTT, disposition="仍未找到", url=UUTT,
         basis="官网只有 520W 无线桥接的操作说明，没有该型号的端口和性能表。"),
    item(standard_id="NET-00839", model="521GW", brand=UTT, disposition="待核", url=U521,
         basis="官网产品页是进取 521G，不是 521GW。不把 521G 的口数抄过来。"),
    item(standard_id="NET-00840", model="640E", brand=UTT, disposition="仍未找到", url=U640,
         basis="查到的官网页是 HiPER 640G，没有 640E。"),
    item(standard_id="NET-00841", model="640G", brand=UTT, disposition="待核", url=U640,
         basis="官网标题是 HiPER 640G，库内型号是 640G。不把 HiPER 640G 的 2 个 WAN 和 3 个 LAN 写到 640G。"),
    item(standard_id="NET-00842", model="842W", brand=UTT, disposition="仍未找到", url=UUTT,
         basis="官网产品列表和下载页没有 842W 的规格表。"),
    item(standard_id="NET-00843", model="A307W", brand=UTT, disposition="仍未找到", url=UUTT,
         basis="官网没有 A307W 的规格页。"),
    item(standard_id="NET-00844", model="A308W", brand=UTT, disposition="仍未找到", url=UUTT,
         basis="官网没有 A308W 的规格页。文库目录混有多个型号，不采用。"),
    item(standard_id="NET-00845", model="A309W", brand=UTT, disposition="仍未找到", url=UUTT,
         basis="官网没有 A309W 的规格页。"),
    item(standard_id="NET-00846", model="A30W", brand=UTT, disposition="仍未找到", url=UUTT,
         basis="官网没有 A30W 的规格页。"),
    item(standard_id="NET-00847", model="A310W", brand=UTT, disposition="仍未找到", url=UUTT,
         basis="官网没有 A310W 的规格页。"),
    item(standard_id="NET-00848", model="A312W", brand=UTT, disposition="仍未找到", url=UUTT,
         basis="官网下载区有 A312W 的软件名，没有规格表。"),
    item(standard_id="NET-00849", model="A650W", brand=UTT, disposition="仍未找到", url=U651,
         basis="找到的是 A651W 产品介绍，没有 A650W。不抄 A651W。"),
    item(standard_id="NET-00851", model="A652GW", brand=UTT, disposition="仍未找到", url=UUTT,
         basis="官网没有 A652GW 的规格页。"),
    item(standard_id="NET-00852", model="A652W", brand=UTT, disposition="仍未找到", url=UUTT,
         basis="官网没有 A652W 的规格页。"),
    item(standard_id="NET-00853", model="A655W", brand=UTT, disposition="仍未找到", url=UUTT,
         basis="官网没有 A655W 的规格页。"),
    item(standard_id="NET-00854", model="A755W", brand=UTT, disposition="仍未找到", url=UUTT,
         basis="官网没有 A755W 的规格页。"),
    item(standard_id="NET-00855", model="A908", brand=UTT, disposition="仍未找到", url=UUTT,
         basis="官网只有 A908 V3.0 的软件下载，没有规格表。"),
    item(standard_id="NET-00856", model="D904W", brand=UTT, disposition="仍未找到", url=UUTT,
         basis="官网没有 D904W 的规格页。"),
    item(standard_id="NET-00857", model="D908W", brand=UTT, disposition="仍未找到", url=UUTT,
         basis="官网没有 D908W 的规格页。"),
    item(standard_id="NET-00858", model="D910", brand=UTT, disposition="仍未找到", url=UUTT,
         basis="官网没有 D910 的规格页。"),
    item(standard_id="NET-00859", model="D915W", brand=UTT, disposition="仍未找到", url=UUTT,
         basis="官网没有 D915W 的规格页。"),
    item(standard_id="NET-00861", model="HiPER 4240G", brand=UTT, disposition="仍未找到", url=UUTT,
         basis="官网有 4240G 的软件下载和操作说明，没有端口和性能表。"),
    item(standard_id="NET-00862", model="HiPER 510W", brand=UTT, disposition="待核", url=U510,
         basis="官网产品页标题是进取 510W。下载区同时有 HiPER 510W 的手册名，页面规格没有单独列出 HiPER 510W。不抄进取 510W。"),
    item(standard_id="NET-00863", model="HiPER 6550G", brand=UTT, disposition="仍未找到", url=UUTT,
         basis="官网有 6550G 的软件下载和恢复出厂说明，没有规格表。"),
    item(standard_id="NET-00864", model="HiPER 850G", brand=UTT, disposition="仍未找到", url=UUTT,
         basis="官网产品列表没有 HiPER 850G 的规格页。"),
    item(standard_id="NET-00865", model="S1018GPF-AI", brand=UTT, disposition="仍未找到", url="https://www.utt.com.cn/h-col-105.html",
         basis="官网下载页有 S1026GPF-AI，没有 S1018GPF-AI。不抄 26 口型号。"),
]


def blob(fields) -> str:
    return "\n".join(value for _, _, value in fields)


def by_id(standard_id: str) -> str:
    for row in WRITTEN:
        if row["standard_id"] == standard_id:
            return blob(row["fields"])
    raise KeyError(standard_id)


def check_lists() -> None:
    ids = [row["standard_id"] for row in WRITTEN + UNWRITTEN]
    expect = [f"NET-{num:05d}" for num in range(807, 866) if not 829 <= num <= 837]
    if sorted(ids, key=lambda sid: int(sid.split("-")[1])) != expect or len(ids) != 50:
        raise RuntimeError(f"不是这 50 条: {len(ids)}")
    if any(f"NET-008{num}" in ids for num in range(29, 38)):
        raise RuntimeError("不应重写已有规格")
    pr, pk = by_id("NET-00807"), by_id("NET-00809")
    if "QSFP-DD" in pr or "24 x OSFP" not in pr or "650 W" not in pr:
        raise RuntimeError("PR3-24 抄错列")
    if "64 Gigabytes" not in pk or "650 W" in pk or "8 GB (64 GB optional)" in pk:
        raise RuntimeError("PR3K 抄了基础列")
    if "4.32" not in by_id("NET-00810") or "6.4" in by_id("NET-00810"):
        raise RuntimeError("QR-C36 抄了 C72")
    if "425W" not in by_id("NET-00811") or "450W" in by_id("NET-00811"):
        raise RuntimeError("SR2 抄了 SR2A")
    if "450W" not in by_id("NET-00812") or "425W" in by_id("NET-00812"):
        raise RuntimeError("SR2A 抄了 SR2")
    if "2.88" not in by_id("NET-00813") or "3.6" in by_id("NET-00813") or "48 x SFP25" in by_id("NET-00813"):
        raise RuntimeError("SR2K 抄了 YC6")
    if "8 Gigabytes" not in by_id("NET-00814") or "64 Gigabytes" in by_id("NET-00814"):
        raise RuntimeError("SR3 抄了 K")
    if "64 Gigabytes" not in by_id("NET-00815") or "Eight-Core" in by_id("NET-00815"):
        raise RuntimeError("SR3K 抄了 A")
    if "12.8 Tbps" not in by_id("NET-00818") or "25.6" in by_id("NET-00818"):
        raise RuntimeError("7368 用了平台表吞吐")
    if "25.6 Tbps" not in by_id("NET-00819") or "12.8" in by_id("NET-00819"):
        raise RuntimeError("7388 抄了 7368")
    if "38 Tbps" not in by_id("NET-00820") or "76.8" in by_id("NET-00820"):
        raise RuntimeError("7504R 抄了 R3")
    if "76.8 Tbps" not in by_id("NET-00826") or "38 Tbps" in by_id("NET-00826") or "576x10G" in by_id("NET-00826"):
        raise RuntimeError("7504R3 抄了 R")
    if "29RU" not in by_id("NET-00823") or "18RU" in by_id("NET-00823"):
        raise RuntimeError("7516R 槽位不对")
    if "4 line card" not in by_id("NET-00824") or "38 Tbps" in by_id("NET-00824"):
        raise RuntimeError("空机箱抄了满配")
    if "1200Mbps" not in by_id("NET-00850") or "千兆 WAN" in by_id("NET-00850"):
        raise RuntimeError("A651W 口数不对")
    counts = {}
    for row in WRITTEN + UNWRITTEN:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        if row.get("note") and len(row["note"]) > 255:
            raise RuntimeError(row["model"])
    if counts != {"系列级参数": 19, "完全匹配": 2, "待核": 6, "仍未找到": 23}:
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
    kept = {f"NET-008{num:02d}": one(db, f"NET-008{num:02d}") for num in range(29, 38)}
    frozen = {sid: (device.spec_product_id, device.original_price, device.template_id, device.model) for sid, device in kept.items()}
    if any(spec is None for spec, _, _, _ in frozen.values()):
        raise RuntimeError("00829 到 00837 应已有规格")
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
        if device.template_id != template_id or device.original_price != original_price or device.rack_units != expect_rack or device.model != row["model"]:
            raise RuntimeError(f"{row['standard_id']} 价格、模板或高度被改")
        if device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports:
            raise RuntimeError(f"{row['standard_id']} 结构化列被写入")
    for sid, before in frozen.items():
        device = one(db, sid)
        if (device.spec_product_id, device.original_price, device.template_id, device.model) != before:
            raise RuntimeError(f"{sid} 已有规格被改了")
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
    if detail.max_row != 568 or detail.cell(2, 2).value != "NET-00001" or detail.cell(568, 2).value != "NET-00806":
        raise SystemExit(f"明细边界不对: {detail.max_row}")
    kept = [detail.cell(row, col).value for row in (2, 568) for col in range(1, 17)]
    pending, third_sheet, alias, params = wb["待核"], wb["三方来源"], wb["并入别名"], wb["参数明细"]
    pending_before, third_before, alias_before = pending.max_row, third_sheet.max_row, alias.max_row
    if pending.cell(2, 2).value != "NET-00122" or alias.cell(2, 2).value != "NET-00008":
        raise SystemExit("附表首行被改")
    existing = {detail.cell(row, 2).value for row in range(2, detail.max_row + 1)}
    rows_out = sorted(WRITTEN + UNWRITTEN, key=lambda row: int(row["standard_id"].split("-")[1]))
    pending_added = 0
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
        elif row["disposition"] == "待核":
            pending_added += 1
            excel_row = pending.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row.get("url"), row["basis"]], 1):
                _put(pending, excel_row, col, cell)
    now = [detail.cell(row, col).value for row in (2, 568) for col in range(1, 17)]
    if now != kept or detail.max_row != 618 or detail.cell(569, 2).value != "NET-00807" or detail.cell(618, 2).value != "NET-00865":
        raise SystemExit(f"追加不对: {detail.max_row}")
    if pending_added != 6 or pending.max_row != pending_before + 6 or third_sheet.max_row != third_before or alias.max_row != alias_before:
        raise SystemExit(f"附表不对 待核{pending_added}")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-00807 至 NET-00865 跳过已有规格的 NET-00829 到 NET-00837 后这 50 条：完全匹配 2，系列级参数 19，三方 0，仍未找到 23，待核 6，并入别名 0。R 与 R3、PR3 与 DR3、空机箱与满配没有混用。原价和模板未改。")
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
