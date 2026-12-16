"""补 NET-00983 到 NET-01042 里还没有规格页的 50 条。

跳过已经有规格页的 10 条。只抄该型号自己的列。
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
BATCH = "网络规格补采20261216-b14"
AT, AR = "安奈特/Allied", "安移通/ARUBA"
U48 = "https://docs.alliedtelesis.com/en-us/fs750-48-datasheet/fs750_48_ds.pdf"
UGS = "https://www.alliedtelesis.com/us/en/series/gs950-series/"
UX9 = "https://www.alliedtelesis.com/sites/default/files/documents/reference-guides/x900_family_hr_k_v291.pdf"
U2530 = "https://support.hpe.com/hpesc/public/api/document/c04111414"
U2540 = "https://www.hpe.com/psnow/downloadDoc/HPE+Aruba+Networking+2540+Switch+Series-c05278966.pdf"
U2930 = "https://www.hpe.com/us/en/collaterals/collateral.c05052929.html"
U6300 = "https://arubanetworking.hpe.com/techdocs/hardware/switches/6300/IGSG/igsg_6300.pdf"
SKIPPED = {
    "NET-00992", "NET-00993", "NET-00994", "NET-00995", "NET-00996",
    "NET-00998", "NET-00999", "NET-01012", "NET-01013", "NET-01014",
}
PDFS = {
    "fs48": (Path("/tmp/spec50j/fs750_48.pdf"), "网络-安奈特/at-fs750-48-datasheet.pdf"),
    "gs950": (Path("/tmp/spec50j/gs950.pdf"), "网络-安奈特/at-gs950-datasheet.pdf"),
}


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def item(**kwargs):
    kwargs.setdefault("rack", None)
    kwargs.setdefault("pdf", None)
    kwargs.setdefault("fields", [])
    return kwargs


def official(standard_id, model, disposition, url, summary, basis, fields, pdf=None, rack=None, note="厂商文档该型号段落。", site="HPE Aruba"):
    brand = AT if model.startswith("AT-") or model.startswith("Rapier") or model == "AT-SBx908" else AR
    if model.startswith("AT-") or standard_id in {"NET-00990", "NET-00991"}:
        brand = AT
        site = "Allied Telesis"
    return item(standard_id=standard_id, model=model, brand=brand, disposition=disposition, url=url,
                source_name=site, source_kind="官网", pdf=pdf, rack=rack, confidence="高",
                method="官网文档/型号段落", note=note, basis=basis, summary=summary, fields=fields)


def third(standard_id, model, brand, url, source, summary, basis, fields, rack=None, note="经销商参数页，低置信。"):
    return item(standard_id=standard_id, model=model, brand=brand, disposition="三方", url=url,
                source_name=source, source_kind="三方", rack=rack, confidence="低",
                method="三方页面/型号精确匹配", note=note, basis=basis, summary=summary, fields=fields)


def miss(standard_id, model, brand, disposition, url, basis):
    return item(standard_id=standard_id, model=model, brand=brand, disposition=disposition, url=url, basis=basis)


def aruba(standard_id, model, url, summary, basis, fields, rack=1):
    return official(standard_id, model, "系列级参数", url, summary, basis, fields, rack=rack, site="HPE Aruba")


WRITTEN = [
    third("NET-00983", "AT-FS750/24 POE", AT, "https://www.manualslib.com/manual/569927/Allied-Telesis-At-Fs750-24poe.html", "ManualsLib",
          "24 个百兆口；2 个 SFP 复用；1 到 12 口 PoE",
          "规格书型号是 AT-FS750/24POE，对应库内带空格的写法。PoE 只在 1 到 12 口。没有抄 FS750/28PS 的 193W，也没有抄正文里串进来的 FS750/48 节能句。官网 PDF 这次没有下到。",
          rows(("接口", "端口", "24个10/100TX口，2个SFP复用口"),
               ("电源", "PoE", "1到12口支持802.3af；最多6口同时15.4W，或12口Class 2"),
               ("硬件", "MAC地址", "8K"),
               ("硬件", "包缓存", "512K"),
               ("电源", "典型功耗", "12.9W；满PoE时115.5W"))),
    official("NET-00984", "AT-FS750/48", "完全匹配", U48,
             "48 个百兆口；2 个 SFP 复用；交换容量 17.6Gbps",
             "规格书订货行是 AT-FS750/48。交换容量 17.6Gbps，不是 24 口型号的 8.8Gbps。尺寸没有写 U。",
             rows(("接口", "端口", "48个10/100TX口，2个SFP复用口"),
                  ("性能", "交换容量", "17.6Gbps"),
                  ("硬件", "MAC地址", "8K"),
                  ("硬件", "包缓存", "512KB"),
                  ("硬件", "尺寸", "44.4×32.2×4.35cm")),
             pdf="fs48", note="官网规格书该型号。"),
    third("NET-00989", "AT-GS900/8 POE", AT, "https://www.manualslib.com/products/Allied-Telesis-At-Gs900-8poe-3421602.html", "ManualsLib",
          "8 口千兆 PoE；1 个 SFP",
          "手册目录把 AT-GS900/8POE 的规格书说明写成 8 口非网管 PoE 千兆交换机加 1 个 SFP。没有把这句抄到不带 PoE 的 GS900/8。规格书正文这次没有下到。",
          rows(("接口", "端口", "8口千兆PoE，1个SFP"),
               ("硬件", "类型", "非网管千兆交换机"))),
    official("NET-00990", "AT-GS950/16", "系列级参数", UGS,
             "14 个千兆电口加 2 个 Combo；交换容量 32Gbps",
             "GS950 规格表单独一行是 GS950/16，没有 PoE。没有抄 GS950/16PS 的 16 个 PoE 口。高度 44mm，没有写 U。",
             rows(("接口", "端口", "14个10/100/1000T加2个Combo，2个SFP Combo，共16口"),
                  ("性能", "交换容量", "32Gbps"),
                  ("性能", "转发率", "23.80Mpps"),
                  ("电源", "最大功耗", "12.92W，无风扇"),
                  ("硬件", "尺寸", "高44mm，宽330mm，深200mm"),
                  ("硬件", "重量", "2.10kg")),
             pdf="gs950", note="厂商系列规格书该型号行。"),
    official("NET-00991", "AT-SBx908", "系列级参数", UX9,
             "8 个 30Gbps 扩展槽；模块另选",
             "硬件参考有独立的 SwitchBlade x908 段，面板印 AT-SBx908。8 个槽可插 XEM，不是已经装上的口。没有抄 9924 的 24 个电口。PDF 没有下到。",
             rows(("硬件", "扩展槽", "8个30Gbps槽，可插XEM-1XP、XEM-12S、XEM-12T或XEM-STK"),
                  ("接口", "管理口", "带外10/100/1000BASE-T"),
                  ("电源", "电源", "支持双热插拔、负载分担电源"),
                  ("接口", "堆叠", "机箱后部2个固定堆叠口")),
             note="厂商硬件参考该型号。PDF 下载没有返回文件，只留链接。"),
    aruba("NET-01001", "2530-24", U2530, "24 个百兆口；2 个千兆电口；2 个 SFP；12.8Gbps",
          "QuickSpecs 的 Aruba 2530 24 Switch（J9782A）就是这一行。交换容量 12.8Gbps，不是 24G 的 56Gbps。内存 256MB 不是 cache。",
          rows(("接口", "端口", "24个10/100电口，2个10/100/1000电口，2个千兆SFP"),
               ("性能", "交换容量", "12.8Gbps"),
               ("性能", "吞吐", "最高9.5Mpps"),
               ("硬件", "内存", "256MB DDR3"),
               ("硬件", "包缓存", "1.5MB"),
               ("硬件", "高度", "1U"))),
    aruba("NET-01002", "2530-24G", U2530, "24 个千兆电口；4 个 SFP；56Gbps",
          "QuickSpecs 的 Aruba 2530 24G Switch（J9776A）。没有抄百兆 2530-24 的 12.8Gbps，也没有抄 PoE 的 195W。",
          rows(("接口", "端口", "24个10/100/1000电口，4个千兆SFP"),
               ("性能", "交换容量", "56Gbps"),
               ("性能", "吞吐", "最高41.6Mpps"),
               ("硬件", "高度", "1U"),
               ("硬件", "重量", "6.1lb"))),
    aruba("NET-01003", "2530-24G-PoE+", U2530, "24 个千兆 PoE+ 口；4 个 SFP；PoE 195W",
          "QuickSpecs 的 J9773A。PoE 预算 195W 只属于这一行，没有抄 48 口的 382W。",
          rows(("接口", "端口", "24个10/100/1000 PoE+电口，4个千兆SFP"),
               ("性能", "交换容量", "56Gbps"),
               ("性能", "吞吐", "最高41.6Mpps"),
               ("电源", "PoE预算", "195W"),
               ("硬件", "高度", "1U"))),
    aruba("NET-01004", "2530-48G", U2530, "48 个千兆电口；4 个 SFP；104Gbps",
          "QuickSpecs 的 J9775A。没有 PoE 预算。没有抄 48G PoE+ 的 382W。",
          rows(("接口", "端口", "48个10/100/1000电口，4个千兆SFP"),
               ("性能", "交换容量", "104Gbps"),
               ("性能", "吞吐", "最高77.3Mpps"),
               ("硬件", "高度", "1U"),
               ("硬件", "重量", "6.8lb"))),
    aruba("NET-01005", "2530-48G-PoE+", U2530, "48 个千兆 PoE+ 口；PoE 382W",
          "QuickSpecs 的 J9772A。PoE 预算 382W。内存 256MB 不是 cache。",
          rows(("接口", "端口", "48个10/100/1000 PoE+电口，4个千兆SFP"),
               ("性能", "交换容量", "104Gbps"),
               ("性能", "吞吐", "最高77.3Mpps"),
               ("电源", "PoE预算", "382W"),
               ("硬件", "内存", "256MB DDR3"),
               ("硬件", "包缓存", "3MB"),
               ("硬件", "高度", "1U"))),
    aruba("NET-01006", "2530-8G", U2530, "8 个千兆电口；2 个双介质口；20Gbps",
          "QuickSpecs 的 J9777A。双介质口的光口类型在排版后半被截断，不补。没有抄 8G PoE+ 的 67W。",
          rows(("接口", "端口", "8个10/100/1000电口，另有2个双介质口"),
               ("性能", "交换容量", "20Gbps"),
               ("性能", "吞吐", "最高14.8Mpps"),
               ("硬件", "高度", "1U"))),
    aruba("NET-01007", "2530-8G-PoE+", U2530, "8 个千兆 PoE+ 口；PoE 67W",
          "QuickSpecs 的 J9774A。PoE 预算 67W。没有抄 24G PoE+ 的 195W。",
          rows(("接口", "端口", "8个10/100/1000 PoE+电口，另有2个双介质口"),
               ("性能", "交换容量", "20Gbps"),
               ("性能", "吞吐", "最高14.8Mpps"),
               ("电源", "PoE预算", "67W"),
               ("硬件", "高度", "1U"))),
    aruba("NET-01008", "2540 24G 4SFP+", U2540, "24 个千兆电口；4 个 SFP+；128Gbps",
          "QuickSpecs 的 JL354A。交换容量 128Gbps，不是 48 口的 176Gbps。没有 PoE。",
          rows(("接口", "端口", "24个10/100/1000电口，4个SFP+ 1/10GbE"),
               ("性能", "交换容量", "128Gbps"),
               ("性能", "吞吐", "最高95.2Mpps"),
               ("硬件", "内存", "1GB DDR3"),
               ("硬件", "包缓存", "12.38MB"),
               ("硬件", "高度", "1U"))),
    aruba("NET-01009", "2540 24G PoE+4SFP+", U2540, "24 个千兆 PoE+ 口；4 个 SFP+；PoE 370W",
          "QuickSpecs 的 JL356A，不是 Central 管理的 JL356ACM。PoE 预算 370W 写在这一段。",
          rows(("接口", "端口", "24个10/100/1000 PoE+电口，4个SFP+ 1/10GbE"),
               ("性能", "交换容量", "128Gbps"),
               ("性能", "吞吐", "最高95.2Mpps"),
               ("电源", "PoE预算", "370W"),
               ("硬件", "高度", "1U"))),
    aruba("NET-01010", "2540 48G 4SFP+", U2540, "48 个千兆电口；4 个 SFP+；176Gbps",
          "QuickSpecs 的 JL355A。没有抄 24 口的 128Gbps，也没有写 PoE。",
          rows(("接口", "端口", "48个10/100/1000电口，4个SFP+ 1/10GbE"),
               ("性能", "交换容量", "176Gbps"),
               ("性能", "吞吐", "最高112.0Mpps"),
               ("硬件", "高度", "1U"))),
    aruba("NET-01011", "2540 48G POE+4SFP+", U2540, "48 个千兆 PoE+ 口；4 个 SFP+；PoE 370W",
          "QuickSpecs 的 JL357A。交换容量 176Gbps。PoE 预算 370W 写在这一段，没有抄到不带 PoE 的 48 口。",
          rows(("接口", "端口", "48个10/100/1000 PoE+电口，4个SFP+ 1/10GbE"),
               ("性能", "交换容量", "176Gbps"),
               ("性能", "吞吐", "最高112.0Mpps"),
               ("电源", "PoE预算", "370W"),
               ("硬件", "高度", "1U"))),
    aruba("NET-01019", "2930F 24G 4SFP", U2930, "24 个千兆电口；4 个 SFP；56Gbps",
          "QuickSpecs 的 JL259A。4 个 SFP 不是 SFP+。交换容量 56Gbps，不是 4SFP+ 的 128Gbps。",
          rows(("接口", "端口", "24个10/100/1000电口，4个SFP"),
               ("性能", "交换容量", "56Gbps"),
               ("性能", "吞吐", "最高41.7Mpps"),
               ("硬件", "内存", "1GB DDR3"),
               ("硬件", "高度", "1U"))),
    aruba("NET-01020", "2930F 24G 4SFP+", U2930, "24 个千兆电口；4 个 SFP+；128Gbps",
          "QuickSpecs 的 JL253A。没有抄 4SFP 的 56Gbps。",
          rows(("接口", "端口", "24个10/100/1000电口，4个SFP+ 1/10GbE"),
               ("性能", "交换容量", "128Gbps"),
               ("性能", "吞吐", "最高95.2Mpps"),
               ("硬件", "内存", "1GB DDR3"),
               ("硬件", "高度", "1U"))),
    aruba("NET-01023", "2930F 48G 4SFP SW", U2930, "48 个千兆电口；4 个 SFP；104Gbps",
          "库内 SW 对规格书里的 Switch。JL260A 是 4 个 SFP，交换容量 104Gbps，不是 4SFP+ 的 176Gbps。",
          rows(("接口", "端口", "48个10/100/1000电口，4个SFP"),
               ("性能", "交换容量", "104Gbps"),
               ("性能", "吞吐", "最高77.4Mpps"),
               ("硬件", "内存", "1GB DDR3"),
               ("硬件", "高度", "1U"))),
    aruba("NET-01024", "2930F 48G 4SPF+", U2930, "48 个千兆电口；4 个 SFP+；176Gbps",
          "库内写成 4SPF+。规格书只有 48G 4SFP+（JL254A）这一列。没有抄 4SFP 的 104Gbps，也没有抄 PoE。",
          rows(("接口", "端口", "48个10/100/1000电口，4个SFP+ 1/10GbE"),
               ("性能", "交换容量", "176Gbps"),
               ("性能", "吞吐", "最高112.0Mpps"),
               ("硬件", "内存", "1GB DDR3"),
               ("硬件", "高度", "1U"))),
    third("NET-01028", "5406R zl2", AR, "https://switch-wifi.com/wp-content/uploads/2020/07/j9821a-datasheet.pdf", "Switch-wifi",
          "6 个业务槽；4U；模块另购",
          "经销商页把 J9821A 写成 5406R zl2，含 1 个管理模块和 1 个风扇盘。144 个千兆口是最大能力，不写成已配置。规格书写 4U。没有把 6 槽抄到 5412R。",
          rows(("硬件", "槽位", "6个开放业务槽"),
               ("硬件", "随整机", "1个5400R zl2管理模块，1个风扇盘"),
               ("电源", "电源", "2个电源槽，至少另购1个电源"),
               ("性能", "最大端口", "最多144个千兆电口或144个SFP，这是上限"),
               ("硬件", "高度", "4U")),
          rack=4),
    aruba("NET-01032", "CX 6300F JL665A", U6300, "48 个千兆 CL4 PoE；4 个 SFP56",
          "安装指南端口表 JL665A 是 48 个 CL4 PoE 和 4 个 SFP56。单口最多 30W。没有抄 JL666A 的 24 口。尺寸 1.73 英寸，没有写 U。",
          rows(("接口", "端口", "48个10/100/1000 CL4 PoE口，4个SFP56"),
               ("电源", "PoE", "单口最多30W，802.3af/at"),
               ("硬件", "尺寸", "17.4×12.9×1.73英寸")),
          rack=None),
    aruba("NET-01033", "CX 6300F JL666A", U6300, "24 个千兆 CL4 PoE；4 个 SFP56",
          "安装指南端口表 JL666A 是 24 个 CL4 PoE 和 4 个 SFP56。没有抄 JL665A 的 48 口和 17.4 英寸深度。",
          rows(("接口", "端口", "24个10/100/1000 CL4 PoE口，4个SFP56"),
               ("电源", "PoE", "单口最多30W，802.3af/at")),
          rack=None),
    third("NET-01036", "Aruba AP-103", AR, "https://media.mayflex.com/downloads/SARU002/AP103.pdf", "Mayflex",
          "室内双频 2x2:2；每射频最高 300Mbps",
          "经销商转载的 103 系列规格书。AP-103 是内置天线。每射频最多 255 个客户端，没有抄 AP-103H 的 32 个。",
          rows(("无线", "类型", "室内双射频802.11n 2x2:2"),
               ("性能", "无线速率", "每射频最高300Mbps"),
               ("无线", "天线", "每射频2根内置全向天线"),
               ("性能", "客户端", "每射频最多255个"))),
    third("NET-01037", "Aruba AP-103H", AR, "https://cdn.blueally.com/securewirelessworks/datasheets/access-points/ds_ap103h.pdf", "BlueAlly",
          "墙盒双频 2x2:2；2 个下行口",
          "AP-103H 规格书单独写墙盒安装、1 个千兆上行、2 个下行交换口和 1 个直通口。每射频最多 32 个客户端，没有抄 AP-103 的 255 个。",
          rows(("无线", "类型", "室内墙盒双射频802.11n 2x2:2"),
               ("性能", "无线速率", "每射频最高300Mbps"),
               ("接口", "端口", "1个10/100/1000上行，2个下行交换口，1个无源直通RJ-45"),
               ("电源", "供电", "上行802.3af或12V直流"),
               ("性能", "客户端", "每射频最多32个"))),
    third("NET-01038", "Aruba AP-104", AR, "https://images10.newegg.com/UploadFilesForNewegg/itemintelligence/Aruba%20Networks,%20Inc/DS_AP1051445185277339.pdf", "Newegg",
          "外置天线接口；双射频 2x2；每射频最高 300Mbps",
          "同一份规格书把 AP-104 写成外置天线接口，AP-105 写成内置天线。这里只抄 104。",
          rows(("无线", "类型", "室内双射频双频802.11n"),
               ("无线", "天线", "外置天线接口"),
               ("性能", "无线速率", "每射频最高300Mbps"),
               ("接口", "端口", "1个100/1000BASE-T"),
               ("电源", "供电", "802.3af或12V直流"))),
    third("NET-01039", "Aruba AP-105", AR, "https://images10.newegg.com/UploadFilesForNewegg/itemintelligence/Aruba%20Networks,%20Inc/DS_AP1051445185277339.pdf", "Newegg",
          "内置全向下倾天线；双射频 2x2",
          "规格书把 AP-105 写成内置全向下倾天线。没有抄 AP-104 的外置天线接口。",
          rows(("无线", "类型", "室内双射频双频802.11n 2x2"),
               ("无线", "天线", "内置全向下倾天线"),
               ("性能", "无线速率", "每射频最高300Mbps"),
               ("接口", "端口", "1个100/1000BASE-T"),
               ("电源", "供电", "802.3af或12V直流"))),
]

UNWRITTEN = [
    miss("NET-00985", "AT-FSW708", AT, "仍未找到", "https://www.alliedtelesis.com/us/en/datasheet/fsw708", "官网有规格书入口，文件没有下到，正文没有读到端口。"),
    miss("NET-00986", "AT-GS900/16", AT, "仍未找到", "https://www.alliedtelesis.com/us/en/datasheet/gs900-series", "系列页没有返回各口数自己的列。不从 GS900/8 POE 的 8 口抄过来。"),
    miss("NET-00987", "AT-GS900/24", AT, "仍未找到", "https://www.alliedtelesis.com/us/en/datasheet/gs900-series", "系列页没有返回 24 口这一列。"),
    miss("NET-00988", "AT-GS900/8", AT, "仍未找到", "https://www.alliedtelesis.com/us/en/datasheet/gs900-series", "不带 PoE 的 GS900/8 没有独立段落。不抄 GS900/8 POE。"),
    miss("NET-00997", "Rapier 24i-80", AT, "待核", "https://guidessimo.com/manuals/device/allied-telesis/rapier-24i/", "能查到的是 Rapier 24i，没有 -80 独立列。不抄 24i。"),
    miss("NET-01000", "2303-17", AR, "仍未找到", "", "没有找到型号 2303-17 的规格页。"),
    miss("NET-01015", "2920-24G", AR, "仍未找到", "", "这次没有取到 2920-24G 自己的规格列。"),
    miss("NET-01016", "2920-24G POE+", AR, "仍未找到", "", "这次没有取到 2920-24G PoE+ 自己的规格列。"),
    miss("NET-01017", "2920-48G", AR, "仍未找到", "", "这次没有取到 2920-48G 自己的规格列。"),
    miss("NET-01018", "2920-48G POE+", AR, "仍未找到", "", "这次没有取到 2920-48G PoE+ 自己的规格列。"),
    miss("NET-01021", "2930F 24G POE+ 4S", AR, "待核", U2930, "规格书同时有 24G PoE+ 4SFP 和 4SFP+。库内只写到 4S，不选其中一列。"),
    miss("NET-01022", "2930F 24G POE+ 4SF", AR, "待核", U2930, "后缀停在 4SF，分不出 4SFP 和 4SFP+。"),
    miss("NET-01025", "2930F 48G POE+ 4", AR, "待核", U2930, "后缀停在 4，分不出 4SFP 和 4SFP+。"),
    miss("NET-01026", "2930F 48G POE+ SFP", AR, "待核", U2930, "没有写口数，分不出 4SFP 和 4SFP+。"),
    miss("NET-01027", "2930F 8G POE+ 2SF", AR, "待核", U2930, "后缀停在 2SF。规格书的 8 口型号是 2SFP+，不把没写全的后缀当成那一列。"),
    miss("NET-01029", "5412R zl2", AR, "仍未找到", "", "5406R 的经销商页没有 5412R 的槽位和高度。不抄 6 槽和 4U。"),
    miss("NET-01030", "6200F JL725A", AR, "仍未找到", "https://www.hpe.com/psnow/doc/a50002520enw", "官网文档入口没有返回 JL725A 的端口列。"),
    miss("NET-01031", "6200F JL727A", AR, "仍未找到", "https://www.hpe.com/psnow/doc/a50002520enw", "官网文档入口没有返回 JL727A 的端口列。不从 JL725A 推断。"),
    miss("NET-01034", "AC3400", AR, "仍未找到", "", "没有找到 AC3400 的规格页。"),
    miss("NET-01035", "AC3400-01", AR, "仍未找到", "", "没有找到 AC3400-01 的规格页。"),
    miss("NET-01040", "Aruba AP-114", AR, "待核", "https://www.corporatearmor.com/documents/Aruba_Networks_AccessPoints_Matrix.pdf", "产品矩阵把 AP-114 和 AP-115 放在同一列。不把外置天线和内置天线混抄。"),
    miss("NET-01041", "Aruba AP-115", AR, "待核", "https://www.corporatearmor.com/documents/Aruba_Networks_AccessPoints_Matrix.pdf", "和 AP-114 共用一列，分不出内置天线这一款自己的段落。"),
    miss("NET-01042", "Aruba AP-134", AR, "待核", "https://www.corporatearmor.com/documents/Aruba_Networks_AccessPoints_Matrix.pdf", "矩阵把 AP-134 和 AP-135 放在同一列。不抄内置天线的 135。"),
]


def blob(fields) -> str:
    return "\n".join(value for _, _, value in fields)


def check_lists() -> None:
    ids = [row["standard_id"] for row in WRITTEN + UNWRITTEN]
    expect = [f"NET-{num:05d}" for num in range(983, 1043) if f"NET-{num:05d}" not in SKIPPED]
    if sorted(ids, key=lambda sid: int(sid.split("-")[1])) != expect or len(ids) != 50:
        raise RuntimeError(f"不是这 50 条: {len(ids)}")
    text = {row["standard_id"]: blob(row["fields"]) for row in WRITTEN}
    if "8.8" in text["NET-00984"] or "17.6Gbps" not in text["NET-00984"] or "193" in text["NET-00983"]:
        raise RuntimeError("FS750 容量混了")
    if "56Gbps" in text["NET-01001"] or "12.8Gbps" in text["NET-01002"] or "382W" in text["NET-01003"] or "195W" in text["NET-01005"]:
        raise RuntimeError("2530 口数或 PoE 混了")
    if "176Gbps" in text["NET-01008"] or "128Gbps" in text["NET-01010"] or "PoE" in text["NET-01010"]:
        raise RuntimeError("2540 容量混了")
    if "128Gbps" in text["NET-01019"] or "56Gbps" in text["NET-01020"] or "176Gbps" in text["NET-01023"] or "104Gbps" in text["NET-01024"]:
        raise RuntimeError("2930F 光口混了")
    if "24个" in text["NET-01032"] or "48个" in text["NET-01033"] or "255" in text["NET-01037"] or "外置" in text["NET-01039"]:
        raise RuntimeError("6300 或 AP 混了")
    counts = {}
    for row in WRITTEN + UNWRITTEN:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        if row.get("note") and len(row["note"]) > 255:
            raise RuntimeError(row["model"])
    if counts != {"完全匹配": 1, "系列级参数": 19, "三方": 7, "待核": 9, "仍未找到": 14}:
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
    for sid in SKIPPED:
        if not one(db, sid).spec_product_id:
            raise RuntimeError(f"{sid} 应已有规格")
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
    if detail.max_row != 718 or detail.cell(718, 2).value != "NET-00982" or detail.cell(669, 2).value != "NET-00916":
        raise SystemExit("明细边界不对")
    if detail.cell(440, 5).value != "写法偏差改名" or wb["并入别名"].cell(2, 2).value != "NET-00008" or pending.cell(2, 2).value != "NET-00122":
        raise SystemExit("前序行被改")
    existing = {detail.cell(row, 2).value for row in range(2, detail.max_row + 1)}
    third_before, pending_before, alias_before = third_ws.max_row, pending.max_row, wb["并入别名"].max_row
    third_added = pending_added = 0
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
    if detail.max_row != 768 or detail.cell(719, 2).value != "NET-00983" or detail.cell(768, 2).value != "NET-01042":
        raise SystemExit(f"追加不对 {detail.max_row}")
    if detail.cell(718, 2).value != "NET-00982" or third_added != 7 or pending_added != 9:
        raise SystemExit(f"附表不对 三方{third_added} 待核{pending_added}")
    if third_ws.max_row != third_before + 7 or pending.max_row != pending_before + 9 or wb["并入别名"].max_row != alias_before:
        raise SystemExit("附表行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third_ws.auto_filter.ref = f"A1:H{third_ws.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-00983 至 NET-01042 跳过已有规格的 10 条后这 50 条：完全匹配 1，系列级参数 19，三方 7，仍未找到 14，待核 9，并入别名 0。PoE、SFP 和 SFP+ 没有混抄。")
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
