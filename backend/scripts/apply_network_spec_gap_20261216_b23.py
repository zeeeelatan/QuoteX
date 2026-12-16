"""补 NET-01524 到 NET-01609 里还没有规格页的 50 条。

博达只抄该型号自己的列。FastIron-CX624-E 按安装指南里的 FCX 624-E 写，不抄 648。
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
BATCH = "网络规格补采20261216-b23"
BD = "博达通信/BDCOM"
BR = "博科/Brocade"
LOW = "经销商参数页，低置信。"
TMP = Path("/tmp/spec50q")
PDF_ROOTS = [
    ROOT / "data" / "device_specs" / "pdfs",
    Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs"),
]
PDFS = {
    "wap": (TMP / "wap-t.pdf", "网络-博达/wap2100-t-series.pdf"),
    "fcx": (TMP / "fcx.pdf", "网络-博科/fcx-series-installation.pdf"),
}
UWAP = "https://www.xlrsecurity.com/wp-content/uploads/2023/09/WAP2100-T-Series.pdf"
UFCX = "https://andovercg.com/datasheets/brocade-installation-manual-648s.pdf"
UGT = "https://product.myprice.cn/products/params_116188.html"
UGX = "http://product.myprice.com.cn/products/params_116189.html"
U3928GX = "https://product.myprice.cn/products/params_300438.html"
UWSC = "http://shanghai.cn360cn.com/c1594227.htm"
PC = "https://product.pconline.com.cn/switch/bdcom/{}.html"
SKIPPED = {
    "NET-01527", "NET-01528", "NET-01529", "NET-01530", "NET-01531", "NET-01532",
    "NET-01539", "NET-01540", "NET-01542", "NET-01546", "NET-01547", "NET-01549",
    "NET-01551", "NET-01552", "NET-01553", "NET-01557", "NET-01558", "NET-01559",
    "NET-01560", "NET-01561", "NET-01563", "NET-01568", "NET-01571", "NET-01573",
    "NET-01575", "NET-01576", "NET-01585", "NET-01586", "NET-01587", "NET-01588",
    "NET-01596", "NET-01597", "NET-01601", "NET-01606", "NET-01607", "NET-01608",
}


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def item(**kwargs):
    kwargs.setdefault("rack", None)
    kwargs.setdefault("pdf", None)
    kwargs.setdefault("fields", [])
    kwargs.setdefault("brand", BD)
    return kwargs


def series(standard_id, model, url, summary, basis, fields, pdf=None, rack=None, site="BDCOM", brand=BD):
    return item(
        standard_id=standard_id, model=model, brand=brand, disposition="系列级参数", url=url,
        source_name=site, source_kind="官网", pdf=pdf, rack=rack, confidence="高", channel="官网",
        level="A", method="官网文档/型号段落", note="厂商文档该型号段落。", basis=basis,
        summary=summary, fields=fields,
    )


def third(standard_id, model, url, source, summary, basis, fields, brand=BD):
    return item(
        standard_id=standard_id, model=model, brand=brand, disposition="三方", url=url,
        source_name=source, source_kind="三方", confidence="低", channel="三方", level="C",
        method="三方页面/型号精确匹配", note=LOW, basis=basis, summary=summary, fields=fields,
    )


def miss(standard_id, model, disposition, url, basis, brand=BD):
    return item(standard_id=standard_id, model=model, brand=brand, disposition=disposition, url=url, basis=basis)


WRITTEN = [
    series("NET-01592", "WAP2100-T12D", UWAP,
           "1 个百兆 PoE 上行和 1 个百兆局域网口；无线 300Mbps 写在规格文本里",
           "WAP2100-T 规格书的 T12D 列和订货行一致：百兆口、802.11b/g/n、300Mbps。没有抄 T22E 的千兆口。",
           rows(("无线", "射频", "802.11b/g/n，MIMO 2x2，300Mbps"),
                ("接口", "以太网", "1 个 100M PoE WAN，1 个 100M TX LAN"),
                ("无线", "接入", "接入用户数 60，建议 50"),
                ("无线", "天线", "内置天线 3dBi"),
                ("电源", "供电", "802.3af PoE，另可配交流适配器"),
                ("电源", "功耗", "空载 4W，满载 8W"),
                ("结构", "尺寸", "尺寸栏写成 =200，H=30")),
           "wap"),
    series("NET-01593", "WAP2100-T21D", UWAP,
           "1 个百兆 PoE 上行和 1 个百兆局域网口；无线 733Mbps 写在规格文本里",
           "T21D 列和订货行都是百兆口、802.11a/b/g/n/ac、733Mbps。没有抄 T22D-W2 的千兆局域网口。",
           rows(("无线", "射频", "802.11a/b/g/n/ac，MIMO 2x2/1x1，733Mbps"),
                ("接口", "以太网", "1 个 100M PoE WAN，1 个 100M TX LAN"),
                ("无线", "接入", "接入用户数 100，建议 60"),
                ("无线", "天线", "内置天线 3dBi"),
                ("电源", "供电", "802.3af PoE，另可配交流适配器"),
                ("电源", "功耗", "空载 4W，满载 8W")),
           "wap"),
    series("NET-01594", "WAP2100-T22D-W2", UWAP,
           "1 个千兆 PoE 上行和 2 个千兆局域网口；无线 1167Mbps 写在规格文本里",
           "T22D-W2 列和订货行都写了 2 个千兆局域网口。没有抄 T22E 的单上行。",
           rows(("无线", "射频", "802.11a/b/g/n/ac/wave2，MIMO 2x2/2x2，1167Mbps"),
                ("接口", "以太网", "1 个 GE PoE WAN，2 个 GE TX LAN"),
                ("无线", "接入", "接入用户数 200，建议 80"),
                ("无线", "天线", "内置天线 3dBi"),
                ("电源", "供电", "802.3af PoE，另可配交流适配器"),
                ("电源", "功耗", "空载 7W，满载 15W"),
                ("结构", "尺寸", "180×180×25 mm")),
           "wap"),
    series("NET-01595", "WAP2100-T22E", UWAP,
           "1 个千兆 PoE 上行；无线 1167Mbps 写在规格文本里",
           "T22E 订货行只有 1 个千兆 PoE 上行，规格表的局域网口空着。没有把 T22D-W2 的 2 个局域网口抄过来，也没有写成配交流适配器。",
           rows(("无线", "射频", "802.11a/b/g/n/ac/wave2，MIMO 2x2/2x2，1167Mbps"),
                ("接口", "以太网", "1 个 GE PoE WAN"),
                ("无线", "接入", "接入用户数 150，建议 80"),
                ("无线", "天线", "内置天线 3dBi"),
                ("电源", "供电", "802.3af PoE"),
                ("电源", "功耗", "空载 7W，满载 15W"),
                ("结构", "尺寸", "158×158×28 mm")),
           "wap"),
    series("NET-01609", "FastIron-CX624-E", UFCX,
           "24 个 10/100/1000 电口；可选模块不写成已配置",
           "安装指南把这一款写成 Brocade FCX 624-E，并说明它属于 FastIron CX。库内型号不改。可选 4 口模块两种接法都留在文本里。没有抄 648 的 48 口。规格总表写 Enclosure 1U。",
           rows(("交换", "端口", "twenty four 10/100/1000 Mbps ports；Console 和带外管理口"),
                ("交换", "可选模块", "optional four-port 1GbE SFP combo，或 optional four-port 10 Gbps SFP+；出厂不带 SFP"),
                ("电源", "供电", "出厂装 1 个交流电源，机箱可装到 2 个；该款用 210W 电源"),
                ("结构", "尺寸", "4.40 cm × 44.00 cm × 43.50 cm，与 FCX 624-I 同一尺寸行；规格总表写 1U")),
           "fcx", 1.0, "Brocade", BR),
    third("NET-01524", "S3524GT", UGT, "MyPrice",
          "24 个千兆口；背板 64Gbps 写在规格文本里",
          "MyPrice 标题是博达 S3524GT。内存栏写的是最大 512MB，不当成已配置内存。没有抄 S3524 的 20 个电口。",
          rows(("交换", "端口", "端口数 24；端口类型含 10/100/1000 Base-T 和 1000Base-FX/SFP；模块化插槽数 0"),
               ("交换", "容量", "背板 64Gbps；包转发率 36 Mpps"),
               ("交换", "地址表", "MAC地址表写成 32"),
               ("硬件", "内存", "内存栏写最大 512MB"),
               ("电源", "供电", "100-264VAC；小于 30W"),
               ("结构", "尺寸", "440×280×44.5 mm"))),
    third("NET-01525", "S3524GX", UGX, "MyPrice",
          "端口数写成 4，模块化插槽数 20；背板 64Gbps 写在规格文本里",
          "MyPrice 标题是博达 S3524GX。端口数和插槽数与 S3524GT 不同，按这一页记录。",
          rows(("交换", "端口", "端口数 4；端口类型为千兆电口和千兆光电；模块化插槽数 20"),
               ("交换", "容量", "背板 64Gbps；包转发率 36 Mpps"),
               ("交换", "地址表", "MAC地址表写成 32"),
               ("结构", "尺寸", "440×280×89 mm"))),
    third("NET-01526", "S3524H", PC.format("365166"), "太平洋电脑网",
          "24 口，速率到千兆；背板 192Gbps 写在规格文本里",
          "太平洋产品页点名博达 S3524H。没有拆出上联口，也没有抄 S3528 的 4 个光口。",
          rows(("交换", "端口", "接口数目 24口；传输速率 10M/100M/1000Mbps；1个Console口"),
               ("交换", "容量", "背板带宽 192Gbps；包转发率 96Mpps"))),
    third("NET-01533", "S3548", PC.format("356894"), "太平洋电脑网",
          "产品类型栏写了 48 个千兆口和 4 个光电复用；MAC 64K",
          "太平洋产品页点名博达 S3548，端口写在产品类型栏里。",
          rows(("交换", "端口", "产品类型栏写 48个10/100/1000M接口,4个光电复用口"),
               ("交换", "地址表", "MAC 64K"))),
    third("NET-01534", "3928P", PC.format("356887"), "太平洋电脑网",
          "24 个千兆电口加 4 个 SFP 复用，另有 1 个万兆扩展槽；背板 360Gbps 写在规格文本里",
          "太平洋产品页点名博达 3928P。扩展槽最多 4 个万兆口按最大扩容记录。没有抄到 S3928。",
          rows(("交换", "端口", "24个10/100/1000M千兆电口,4个千兆SFP复用光口,1个万兆模块扩展槽，最大可扩4个万兆口"),
               ("交换", "容量", "背板带宽 360Gbps；包转发率 155Mpps"))),
    third("NET-01535", "3948P", PC.format("356888"), "太平洋电脑网",
          "48 个千兆电口加 4 个 SFP 复用，另有 2 个万兆扩展槽；背板 420Gbps 写在规格文本里",
          "太平洋产品页点名博达 3948P。没有抄 3928P 的 24 口，也没有抄 S3948。",
          rows(("交换", "端口", "48个10/100/1000M千兆电口,4个千兆SFP复用光口,2个万兆模块扩展槽，最大可扩4个万兆口"),
               ("交换", "容量", "背板带宽 420Gbps；包转发率 201Mpps"))),
    third("NET-01544", "S3948", PC.format("278250"), "太平洋电脑网",
          "48 个千兆电口加 4 个光电复用和 2 个万兆扩展槽；背板 280Gbps 写在规格文本里",
          "太平洋产品页点名博达 S3948。规格书里的 S3948B 是另一个订货号，没有套用。",
          rows(("交换", "端口", "48个10/100/1000M千兆电口，4个千兆TX/SFP光电复用口，2个万兆模块扩展槽，1个Console口"),
               ("交换", "容量", "背板带宽 280Gbps；包转发率 36Mpps"))),
    third("NET-01545", "S3948E", PC.format("365171"), "太平洋电脑网",
          "48 口，速率栏到千兆，扩展插槽 2 个；背板 580Gbps 写在规格文本里",
          "太平洋产品页点名博达 S3948E。没有从 S3948 抄万兆扩展槽的写法。",
          rows(("交换", "端口", "接口数目 48口；传输速率 10M/100M/1000Mbps；扩展插槽 2"),
               ("交换", "容量", "背板带宽 580Gbps；包转发率 182.2Mpps"))),
    third("NET-01555", "S5048", PC.format("356899"), "太平洋电脑网",
          "48 个百兆口，另有 2 个扩展槽；背板 64G 写在规格文本里",
          "太平洋产品页点名博达 S5048，接口类型写的是百兆口。没有抄 S5024C。",
          rows(("交换", "端口", "48个10/100M RJ-45，2个千兆/百兆以太网扩展槽，可扩4个千兆口"),
               ("交换", "容量", "背板带宽 64G；包转发率 13.2Mpps"),
               ("交换", "地址表", "MAC 16K"))),
    third("NET-01569", "S6803E", PC.format("391552"), "太平洋电脑网",
          "3 个扩展插槽；最大端口数留在规格文本里",
          "太平洋产品页点名博达 S6803E，接口数目写的是最大端口数。不写成已配置端口，也不抄 S6803 的 6U。",
          rows(("交换", "槽位", "扩展插槽 3个"),
               ("交换", "端口", "最大万兆端口数 8，最大千兆端口数 96，最大百兆端口数 96"),
               ("交换", "容量", "包转发率 512Mpps"))),
    third("NET-01570", "S6803L", PC.format("391535"), "太平洋电脑网",
          "3 个扩展插槽；最大端口数留在规格文本里",
          "太平洋产品页点名博达 S6803L。最大千兆端口数是 120，没有抄 S6803E 的 96 和 512Mpps。",
          rows(("交换", "槽位", "扩展插槽 3个"),
               ("交换", "端口", "最大万兆端口数 4，最大千兆端口数 120，最大百兆端口数 96"),
               ("交换", "容量", "包转发率 179Mpps"))),
    third("NET-01572", "S6806E", PC.format("391548"), "太平洋电脑网",
          "扩展插槽 3；页面写的端口数留在规格文本里",
          "太平洋产品页点名博达 S6806E。这一行没有写最大，仍不把端口数填进已配置字段，也不抄 S6806 的 9U。",
          rows(("交换", "槽位", "扩展插槽 3"),
               ("交换", "端口", "页面写万兆端口数 16，千兆端口数 192，百兆端口数 192口"),
               ("交换", "容量", "包转发率 571Mpps"))),
    third("NET-01574", "S6810E", PC.format("356865"), "太平洋电脑网",
          "2 个主控槽加 8 个业务槽；最大端口数留在规格文本里",
          "太平洋产品页点名博达 S6810E。背板 2.4T 写在规格文本里。没有抄 S6810。",
          rows(("交换", "槽位", "2个主控板插槽+8个业务模块插槽"),
               ("交换", "端口", "32个最大万兆端口数，384个最大千兆端口数，384个最大百兆端口数"),
               ("交换", "容量", "背板带宽 2.4T；包转发率 571Mpps"),
               ("交换", "地址表", "MAC 512K"))),
    third("NET-01577", "S8510", PC.format("356814"), "太平洋电脑网",
          "2 个主控槽加 8 个业务槽；最大端口数留在规格文本里",
          "太平洋产品页点名博达 S8510。背板 3.2T。没有抄 S8506 或 S6810E 的 2.4T。",
          rows(("交换", "槽位", "2个主控板插槽+8个业务模块插槽"),
               ("交换", "端口", "64个最大万兆端口数，384个最大千兆端口数，384个最大百兆端口数"),
               ("交换", "容量", "背板带宽 3.2T；包转发率 952Mpps"))),
    third("NET-01578", "S8603", PC.format("356820"), "太平洋电脑网",
          "1 个主控槽加 2 个业务槽；最大端口数留在规格文本里",
          "太平洋产品页点名博达 S8603。没有抄到 S8603E，也没有抄 S8606。",
          rows(("交换", "槽位", "1个主控板插槽+2个业务模块插槽"),
               ("交换", "端口", "8个最大万兆端口数，96个最大千兆端口数，96个最大百兆端口数"),
               ("交换", "容量", "背板带宽 2.4T；包转发率 512Mpps"),
               ("交换", "地址表", "MAC 512K"))),
    third("NET-01579", "S8603E", PC.format("364515"), "太平洋电脑网",
          "1 个主控槽加 2 个业务槽；背板 2.4Tbps 写在规格文本里",
          "太平洋产品页点名博达 S8603E。这一页没有最大端口数，不从 S8603 补。",
          rows(("交换", "槽位", "1个主控板插槽+2个业务模块插槽"),
               ("交换", "容量", "背板带宽 2.4Tbps；包转发率 512Mpps"),
               ("交换", "地址表", "MAC 512K"))),
    third("NET-01581", "S8606E", PC.format("364518"), "太平洋电脑网",
          "2 个主控槽加 4 个业务槽；背板 1.8Tbps 写在规格文本里",
          "太平洋产品页点名博达 S8606E。没有从 S8603 抄 2.4T，也没有抄到不带 E 的 S8606。",
          rows(("交换", "槽位", "2个主控板插槽+4个业务模块插槽"),
               ("交换", "容量", "背板带宽 1.8Tbps；包转发率 571Mpps"),
               ("交换", "地址表", "MAC 512K"))),
    third("NET-01582", "S8610", PC.format("356822"), "太平洋电脑网",
          "2 个主控槽加 8 个业务槽；最大端口数留在规格文本里",
          "太平洋产品页点名博达 S8610。没有抄 S8610E 少写的端口行，也没有抄 S8510。",
          rows(("交换", "槽位", "2个主控板插槽+8个业务模块插槽"),
               ("交换", "端口", "32个最大万兆端口数，384个最大千兆端口数，384个最大百兆端口数"),
               ("交换", "容量", "背板带宽 4.8T；包转发率 1195Mpps"),
               ("交换", "地址表", "MAC 512K"))),
    third("NET-01583", "S8610E", PC.format("364520"), "太平洋电脑网",
          "2 个主控槽加 8 个业务槽；背板 4.8Tbps 写在规格文本里",
          "太平洋产品页点名博达 S8610E。这一页没有最大端口数，不从 S8610 补。",
          rows(("交换", "槽位", "2个主控板插槽+8个业务模块插槽"),
               ("交换", "容量", "背板带宽 4.8Tbps；包转发率 1195Mpps"),
               ("交换", "地址表", "MAC 512K"))),
    third("NET-01603", "WSC6100-X32B", UWSC, "cn360cn",
          "8 个千兆局域网口加 2 个光电复用；支持 32 个 AP",
          "经销商页的订货句点名 WSC6100-X32B。同页 X64B 的订货句写成 664 个 AP，这一条不跟着改。",
          rows(("无线", "容量", "支持 32 个 AP 接入"),
               ("接口", "以太网", "1个Console，1个USB，2个千兆光电复用接口，8个千兆LAN口"),
               ("电源", "供电", "220VAC"))),
]
UNWRITTEN = [
    miss("NET-01537", "S3928GX", "待核", U3928GX,
         "端口描述是 24 个 SFP、4 个复用、2 个万兆 XFP 和 1 个扩展槽，插槽数却写成 27。规格书邻近型号是 S3928GXB。不选。"),
    miss("NET-01541", "S3940-DC", "待核", "https://www.bdcom.com.cn/products/13.html",
         "官网这一页写的是 S3940，没有把直流款列成只改电源。不抄。"),
    miss("NET-01543", "S3940F-DC", "待核", "https://www.bdcom.com.cn/products/12.html",
         "官网这一页写的是 S3940F。没有直流款自己的列。"),
    miss("NET-01548", "S3956-DC", "待核", "https://www.bdcom.com.cn/products/11.html",
         "官网这一页写的是 S3956。没有直流款自己的列。"),
    miss("NET-01550", "S3956F-DC", "待核", "https://www.bdcom.com.cn/products/10.html",
         "官网这一页写的是 S3956F。没有直流款自己的列。"),
    miss("NET-01554", "S5024C", "待核", PC.format("356897"),
         "产品类型写成千兆以太网，接口类型却是 24 个百兆口。不选。"),
    miss("NET-01556", "S5308", "待核", PC.format("87082"),
         "只列了接口标准，没有端口数量。不从型号里的 8 补口数。"),
    miss("NET-01562", "S5864-DC", "待核", "https://www.bdcom.com.cn/products/603.html",
         "官网写的是 S5864。现行 S5800 规格书列的是 S5864HB，不是 S5864-DC。"),
    miss("NET-01564", "S5864H-DC", "待核", "https://www.bdcom.com.cn/products/7.html",
         "官网写的是 S5864H。没有直流款自己的列。"),
    miss("NET-01567", "S6508C", "待核", PC.format("356868"),
         "接口类型只列了 10/100、1000Base-FX 和 100Base-FX，没有数量。背板 800G 不单独拿来当端口。"),
    miss("NET-01600", "WSC6100-X128C", "待核", UWSC,
         "同一张表写到 X128B，没有 X128C 这一列。照片页写的是 WSC6100-128C。不套。"),
    miss("NET-01602", "WSC6100-X256B", "待核", UWSC,
         "容量档的端口行没有拆开，X64B 的订货句还把 64 写成 664。不从这张表抄 256 档的口数。"),
    miss("NET-01604", "WSC6100-X512B", "待核", UWSC,
         "和 X256B 一样，端口行没有拆到这一档。不抄。"),
    miss("NET-01605", "WSC6100-X64B", "待核", UWSC,
         "规格表写 64 个 AP，订货句写成 664 个 AP。不选。"),
]
UNWRITTEN += [
    miss(sid, model, "仍未找到", "", basis, brand)
    for sid, model, basis, brand in [
        ("NET-01536", "S3928", "没有找到博达 S3928 自己的端口页。规格书列的是 S3928C 和 S3928GXB。", BD),
        ("NET-01538", "S3938", "没有找到 S3938 自己的端口页。不从已有规格的 S3938F 抄。", BD),
        ("NET-01565", "S6506", "没有找到博达 S6506 自己的端口页。", BD),
        ("NET-01566", "S6508", "没有找到博达 S6508 自己的端口页。不从 S6508C 抄。", BD),
        ("NET-01580", "S8606", "没有找到博达 S8606 自己的端口页。不从 S8606E 抄。", BD),
        ("NET-01584", "S9500", "没有找到型号 S9500 自己的端口页。不从 S9506 或其他机箱抄。", BD),
        ("NET-01589", "WAP2100-I22B", "吸顶规格书只在示意图里点了这个名字，没有室外型自己的规格列。", BD),
        ("NET-01590", "WAP2100-I22E-D", "没有找到这一室外型号自己的规格列。", BD),
        ("NET-01591", "WAP2100-I23B", "没有找到这一室外型号自己的规格列。", BD),
        ("NET-01598", "WAP2100-W22B", "吸顶规格书的型号列没有 W22B。不从已有规格的 W12D 或 W21D 抄。", BD),
        ("NET-01599", "WSC6100-X1024B", "经销商规格表停在 X512B，没有 X1024B 这一列。", BD),
    ]
]
# X128C was placed in 待核 above; do not also list it as 仍未找到.


def blob(fields) -> str:
    return "\n".join(value for _, _, value in fields)


def check_lists() -> None:
    ids = [row["standard_id"] for row in WRITTEN + UNWRITTEN]
    expect = [f"NET-{num:05d}" for num in range(1524, 1610) if f"NET-{num:05d}" not in SKIPPED]
    if sorted(ids, key=lambda sid: int(sid.split("-")[1])) != expect or len(ids) != 50:
        raise RuntimeError(f"不是这 50 条: {len(ids)} {sorted(set(expect) - set(ids))} extra {sorted(set(ids) - set(expect))}")
    text = {row["standard_id"]: blob(row["fields"]) for row in WRITTEN}
    if "1167" in text["NET-01592"] or "300Mbps" not in text["NET-01592"] or "100M" not in text["NET-01592"]:
        raise RuntimeError("T12D 抄了千兆款")
    if "1167" in text["NET-01593"] or "733" not in text["NET-01593"]:
        raise RuntimeError("T21D 不对")
    if "2 个 GE TX LAN" not in text["NET-01594"] or "100M" in text["NET-01594"]:
        raise RuntimeError("T22D-W2 口数不对")
    if "2 个 GE" in text["NET-01595"] or "1 个 GE PoE WAN" not in text["NET-01595"] or "100M" in text["NET-01595"]:
        raise RuntimeError("T22E 抄了局域网口")
    if "48" in text["NET-01609"] or "twenty four" not in text["NET-01609"] or "10/100/1000" not in text["NET-01609"]:
        raise RuntimeError("FCX 624-E 抄了 48 口")
    if "端口数 24" not in text["NET-01524"] or "插槽数 20" in text["NET-01524"]:
        raise RuntimeError("S3524GT 抄了 GX")
    if "端口数 4" not in text["NET-01525"] or "端口数 24" in text["NET-01525"]:
        raise RuntimeError("S3524GX 抄了 GT")
    if "420" in text["NET-01544"] or "280" not in text["NET-01544"]:
        raise RuntimeError("S3948 抄了 3948P")
    if "512Mpps" not in text["NET-01569"] or "120" in text["NET-01569"]:
        raise RuntimeError("S6803E 抄了 L")
    if "179Mpps" not in text["NET-01570"] or "512Mpps" in text["NET-01570"]:
        raise RuntimeError("S6803L 抄了 E")
    if "96个" in text["NET-01579"] or "2.4Tbps" not in text["NET-01579"]:
        raise RuntimeError("S8603E 补了最大端口")
    if "1.8Tbps" not in text["NET-01581"] or "2.4" in text["NET-01581"]:
        raise RuntimeError("S8606E 抄了 2.4T")
    if "32 个" not in text["NET-01603"] or "64" in text["NET-01603"] or "256" in text["NET-01603"]:
        raise RuntimeError("X32B 抄了别的容量档")
    counts = {}
    for row in WRITTEN + UNWRITTEN:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"系列级参数": 5, "三方": 20, "待核": 14, "仍未找到": 11}:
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
    for sid in SKIPPED:
        if not one(db, sid).spec_product_id:
            raise RuntimeError(sid)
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
    kept = one(db, "NET-01527")
    if kept.spec_product_id != 39023 or kept.model != "S3528":
        raise RuntimeError("S3528 被改")
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, third_ws, pending, alias = wb["明细"], wb["参数明细"], wb["三方来源"], wb["待核"], wb["并入别名"]
    if detail.max_row != 1168 or detail.cell(1168, 2).value != "NET-01523" or detail.cell(1119, 2).value != "NET-01450":
        raise SystemExit("明细边界不对")
    if detail.cell(440, 5).value != "写法偏差改名" or alias.cell(2, 2).value != "NET-00008" or pending.cell(2, 2).value != "NET-00122":
        raise SystemExit("前序行被改")
    if third_ws.max_row != 265 or pending.max_row != 124 or alias.max_row != 31:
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
    new_ids = {detail.cell(row, 2).value for row in range(1169, 1219)}
    if detail.max_row != 1218 or detail.cell(1169, 2).value != "NET-01524" or detail.cell(1218, 2).value != "NET-01609":
        raise SystemExit(f"追加不对 {detail.max_row} {detail.cell(1169, 2).value} {detail.cell(1218, 2).value}")
    if detail.cell(1168, 2).value != "NET-01523" or SKIPPED & new_ids or third_added != 20 or pending_added != 14:
        raise SystemExit(f"数量不对 三方{third_added} 待核{pending_added}")
    if third_ws.max_row != 285 or pending.max_row != 138 or alias.max_row != 31:
        raise SystemExit("附表行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third_ws.auto_filter.ref = f"A1:H{third_ws.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-01524 至 NET-01609 跳过已有规格的 36 条后这 50 条：完全匹配 0，系列级参数 5，三方 20，仍未找到 11，待核 14，并入别名 0。直流后缀和无线容量档没有套到相邻型号上。")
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
