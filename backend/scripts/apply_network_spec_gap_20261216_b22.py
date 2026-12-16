"""补 NET-01450 到 NET-01523 里还没有规格页的 50 条博达交换机。

只抄规格书里该型号自己的列。S2226 的电源后缀、S2728F 和 S2936F 都不从相邻型号套。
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
BATCH = "网络规格补采20261216-b22"
BD = "博达通信/BDCOM"
LOW = "经销商参数页，低置信。"
TMP = Path("/tmp/spec50p")
PDF_ROOTS = [
    ROOT / "data" / "device_specs" / "pdfs",
    Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs"),
]
PDFS = {
    "pb": (TMP / "s2200pb.pdf", "网络-博达/s2200pb-series.pdf"),
    "b": (TMP / "s2500b.pdf", "网络-博达/s2500-b-series.pdf"),
    "n": (TMP / "s2900.pdf", "网络-博达/s2900-series-v2.pdf"),
}
UPB = "https://www.miro.co.za/storage/media/documents/d6/d60e344dd46db7e0f5c4b9c6dda32f41445257b9.pdf"
UB = "https://www.simet.com.tr/documents/product/62934903-9EEB-6503-19DA657A3CA9FAA7.pdf"
UN = "https://www.alief-dz.com/wp-content/uploads/2020/08/BDCOM-S2900-Series_V2.0.pdf"
U2228 = "https://www.baudcom.com.cn/24ports-sfp-fiber-ethernet-switch.html"
U2226G = "https://www.baudcom.com.cn/100m-manageable-ethernet-switch.html"
UIB = "https://cnttshop.vn/switch-bdcom-s2226ib"
U2752 = "https://www.xwboo.com/gongying/188400-17567105.html"
UDC = "http://product.myprice.com.cn/products/params_39143.html"
U3224 = "http://product.myprice.com.cn/products/params_51111.html"
U2936 = "https://detail.zol.com.cn/switches/index1326443.shtml"
PC = "https://product.pconline.com.cn/switch/bdcom/{}.html"
SKIPPED = {
    "NET-01457", "NET-01460", "NET-01461", "NET-01474", "NET-01475", "NET-01479",
    "NET-01481", "NET-01482", "NET-01483", "NET-01484", "NET-01485", "NET-01488",
    "NET-01489", "NET-01492", "NET-01494", "NET-01500", "NET-01501", "NET-01502",
    "NET-01503", "NET-01504", "NET-01505", "NET-01506", "NET-01507", "NET-01518",
}


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def item(**kwargs):
    kwargs.setdefault("rack", None)
    kwargs.setdefault("pdf", None)
    kwargs.setdefault("fields", [])
    return kwargs


def series(standard_id, model, url, summary, basis, fields, pdf=None, rack=None, site="bdcom.com.cn"):
    return item(
        standard_id=standard_id, model=model, brand=BD, disposition="系列级参数", url=url,
        source_name=site, source_kind="官网", pdf=pdf, rack=rack, confidence="高", channel="官网",
        level="A", method="官网文档/型号段落", note="厂商文档该型号段落。", basis=basis,
        summary=summary, fields=fields,
    )


def third(standard_id, model, url, source, summary, basis, fields, rack=None):
    return item(
        standard_id=standard_id, model=model, brand=BD, disposition="三方", url=url,
        source_name=source, source_kind="三方", confidence="低", channel="三方", level="C",
        method="三方页面/型号精确匹配", note=LOW, basis=basis, summary=summary, fields=fields, rack=rack,
    )


def miss(standard_id, model, disposition, url, basis):
    return item(standard_id=standard_id, model=model, brand=BD, disposition=disposition, url=url, basis=basis)


WRITTEN = [
    series("NET-01458", "S2226PB", UPB,
           "24 个百兆 PoE 口加 2 个千兆光电复用；背板 8.8Gbps 写在规格文本里",
           "S2200PB 规格书的 S2226PB 列是 24 个百兆 PoE 和 2 个千兆光电复用。订货行写 1U、交流 400W。中关村在线的 64Gbps 没有覆盖这份规格书。",
           rows(("交换", "端口", "24 100M POE ports，2 GE TX/SFP combo ports，1 RJ45 console"),
                ("交换", "容量", "背板 8.8 Gbps；转发 6.6Mpps"),
                ("电源", "供电", "AC 100-240V；电源 400W；空载小于 15W；满载 393.5W"),
                ("硬件", "内存", "DRAM 128MB，通栏"),
                ("交换", "地址表", "MAC 8K，通栏"),
                ("结构", "尺寸", "440x230x44；订货行写 1U")),
           "pb", 1.0, "BDCOM"),
    series("NET-01459", "S2228", U2228,
           "24 个百兆电口，另有 2 个千兆电口和 2 个光电复用；背板 36Gbps 写在规格文本里",
           "baudcom 页面规格表的 S2228 列。概述把 36Gbps 和 9.5Mpps 写给 S2228、S2228F、S2228PoE。没有改用太平洋的 4 个复用口和 32Gbps。",
           rows(("交换", "端口", "24 * 10/100M TX；2 * 10/100/1000M TX；2 * GSFP/TX combo；1 Console"),
                ("交换", "容量", "概述写交换容量 36Gbps、转发 9.5Mpps；规格表转发写成全线速"),
                ("硬件", "内存", "64 MB"),
                ("硬件", "缓冲", "队列缓冲 64 MB"),
                ("结构", "尺寸", "442×225×44 mm")),
           site="baudcom.com.cn"),
    series("NET-01462", "S2228F", U2228,
           "24 个百兆 SFP，另有 2 个千兆电口和 2 个光电复用；背板 36Gbps 写在规格文本里",
           "同一页的 S2228F 列写的是 24 个百兆 SFP。太平洋把这一行写成 24 个百兆电口，没有采用。",
           rows(("交换", "端口", "24 * 100M SFP slots；2 * 10/100/1000M TX；2 * GSFP/TX combo；1 Console"),
                ("交换", "容量", "概述写交换容量 36Gbps、转发 9.5Mpps；规格表转发写成全线速"),
                ("硬件", "内存", "64 MB"),
                ("结构", "尺寸", "442×225×44 mm")),
           site="baudcom.com.cn"),
    series("NET-01463", "S2228POE", U2228,
           "24 个百兆电口加 4 个光电复用；背板 36Gbps 写在规格文本里",
           "规格表该列标题是 S2228PoE，库内型号是 S2228POE。端口按这一列，不改型号。没有改用太平洋的 2 个千兆电口加 2 个复用口。",
           rows(("交换", "端口", "24 * 10/100M TX；4 * GSFP/TX combo；1 Console"),
                ("交换", "容量", "概述写交换容量 36Gbps、转发 9.5Mpps；规格表转发写成全线速"),
                ("硬件", "内存", "64 MB"),
                ("结构", "尺寸", "442×225×44 mm")),
           site="baudcom.com.cn"),
    series("NET-01480", "S2528-B", UB,
           "24 个千兆电口加 4 个千兆 SFP；转发 42Mpps 写在规格文本里",
           "S2500-B 规格书的 S2528-B 列和订货行都是 24 个千兆电口加 4 个 SFP，订货行写 1U。交换容量 56Gbps 落在中间列，没有抄。",
           rows(("交换", "端口", "24 10/100/1000M Base-T ports + 4 gigabit SFP ports"),
                ("交换", "容量", "转发 42Mpps"),
                ("电源", "供电", "24W；AC 100-240V，通栏"),
                ("结构", "尺寸", "440.5×230×44.5；订货行写 1U")),
           "b", 1.0, "BDCOM"),
    series("NET-01499", "S2928", UN,
           "20 个千兆电口、4 个光电复用和 4 个万兆口；背板 128Gbps 写在规格文本里",
           "S2900 规格书的 S2928 列。订货行把上行写成 10GE/GE，规格表写成 10GE SFP+，口数都是 4 个。没有抄 S2928C 或 S2928P。",
           rows(("交换", "端口", "20 GE TX，4 GE TX/SFP combo，4 10GE SFP+；订货行写成 4 10GE/GE SFP+"),
                ("交换", "容量", "背板 128 Gbps；转发 96 Mpps"),
                ("硬件", "内存", "DRAM 128MB"),
                ("交换", "地址表", "MAC 16K"),
                ("电源", "供电", "空载小于 22W；满载 35W；电源 45W"),
                ("结构", "尺寸", "440x180x44；订货行写 1U")),
           "n", 1.0, "BDCOM"),
    third("NET-01455", "S2226IB", UIB, "cnttshop",
          "24 个百兆电口加 2 个千兆光电复用；背板 24Gbps 写在规格文本里",
          "经销商页的订货号是 S2226IB。没有从 S2226I 规格书抄 8.8Gbps。",
          rows(("交换", "端口", "24 10/100 Base-T ports，2 gigabit combo ports"),
               ("交换", "容量", "背板 24Gbps；转发 6.6Mpps"),
               ("交换", "地址表", "MAC 16K"),
               ("电源", "供电", "小于 20W；AC 100-240V"),
               ("结构", "尺寸", "440×162×44；页面写 1U")),
          1.0),
    third("NET-01464", "S2248", PC.format("70267"), "太平洋电脑网",
          "48 口；背板 13.6Gbps 写在规格文本里",
          "太平洋产品页点名博达 S2248，接口数目 48 口。速率栏同时写了百兆和千兆，没有拆成端口数。",
          rows(("交换", "端口", "48口；RJ45；1个Console"),
               ("交换", "容量", "背板带宽13.6Gbps"),
               ("交换", "速率", "10M/100Mbps,1000Mbps，页面没有拆开"))),
    third("NET-01468", "S2448E", PC.format("365225"), "太平洋电脑网",
          "48 个百兆口；背板 36Gbps 写在规格文本里",
          "太平洋产品页点名博达 S2448E。没有从 2448EMI 或 S2448C 抄上联口。",
          rows(("交换", "端口", "48口；10M/100Mbps；1个Console口"),
               ("交换", "容量", "背板带宽36Gbps；包转发率13.2Mpps"))),
    third("NET-01469", "S2508", PC.format("356907"), "太平洋电脑网",
          "8 个千兆电口加 2 个光电复用；MAC 8K",
          "太平洋产品页点名博达 S2508。百科表里的 S2508B 是另一个订货号，没有套用。",
          rows(("交换", "端口", "8个10/100/1000M Base-T以太网端口,2个可选双介质光电复用接口"),
               ("交换", "地址表", "MAC 8K"))),
    third("NET-01473", "S2516", PC.format("278248"), "太平洋电脑网",
          "16 个千兆电口，前 4 口可光电复用；背板 48Gbps 写在规格文本里",
          "太平洋产品页点名博达 S2516。复用口按页面写成与前 4 口复用。",
          rows(("交换", "端口", "16个10/100/1000M RJ-45，4个光电复用与前4个口复用，1个Console"),
               ("交换", "容量", "背板带宽48Gbps；包转发率36Mpps"))),
    third("NET-01476", "S2524", PC.format("278241"), "太平洋电脑网",
          "24 个千兆电口，前 4 口可光电复用；背板 64Gbps 写在规格文本里",
          "太平洋产品页点名博达 S2524。没有抄 S2524GX 的光口。",
          rows(("交换", "端口", "24个10/100/1000M RJ-45，4个光电复用与前4个口复用，1个Console"),
               ("交换", "容量", "背板带宽64Gbps；包转发率36Mpps"))),
    third("NET-01477", "S2524GX", PC.format("356909"), "太平洋电脑网",
          "24 个千兆 SFP 加 4 个光电复用；MAC 8K",
          "太平洋产品页点名博达 S2524GX。没有抄 S2524 的电口。",
          rows(("交换", "端口", "24个1000M SFP插槽,4个10/100/1000M光电复用接口"),
               ("交换", "地址表", "MAC 8K"))),
    third("NET-01486", "S2548GX", PC.format("356911"), "太平洋电脑网",
          "48 个千兆 SFP 加 4 个光电复用；MAC 8K",
          "太平洋产品页点名博达 S2548GX。没有抄 S2552 的电口。",
          rows(("交换", "端口", "48个1000M SFP插槽,4个10/100/1000M光电复用接口"),
               ("交换", "地址表", "MAC 8K"))),
    third("NET-01487", "S2552", PC.format("356912"), "太平洋电脑网",
          "48 个千兆电口加 4 个千兆 SFP；MAC 8K",
          "太平洋产品页点名博达 S2552。没有抄 S2548GX 的 SFP 下联。",
          rows(("交换", "端口", "48个10/100/1000M 以太网端口,4个千兆SFP光口"),
               ("交换", "地址表", "MAC 8K"))),
    third("NET-01493", "S2752", U2752, "北京同迈科技",
          "48 个千兆电口加 4 个光电复用，另有万兆扩展卡；背板 192Gbps 写在规格文本里",
          "经销商页的 S2752 列。同表的 S2728 是 24 口，没有抄到 S2728F 或 S2728P。",
          rows(("交换", "端口", "48个千兆电口+4个千兆Combo口+万兆SFP+光口扩展卡，1个Console口"),
               ("交换", "容量", "背板带宽192Gbps"),
               ("电源", "供电", "交流110-240V，通栏"))),
    third("NET-01514", "S3424", PC.format("356879"), "太平洋电脑网",
          "24 个百兆口，另有 2 个光电复用和 1 个扩展槽；背板 36Gbps 写在规格文本里",
          "太平洋产品页点名博达 S3424。没有抄 S3424C 的 4 个光口。",
          rows(("交换", "端口", "24个10/100M RJ-45，2个10/100/1000M光电复用口，1个千兆/百兆以太网扩展槽"),
               ("交换", "容量", "背板带宽36Gbps；包转发率9.6Mpps"))),
    third("NET-01515", "S3424C", PC.format("356875"), "太平洋电脑网",
          "24 个百兆口，另有 4 个 SFP 和 4 个千兆电口；背板 36Gbps 写在规格文本里",
          "太平洋产品页点名博达 S3424C。已有规格的 S3448C 没有套过来。",
          rows(("交换", "端口", "24个10/100M RJ-45，4个1000Base-X SFP，4个10/100/1000M Base-T"),
               ("交换", "容量", "背板带宽36Gbps；包转发率9.6Mpps"))),
    third("NET-01517", "S3448", PC.format("356880"), "太平洋电脑网",
          "48 个百兆口，另有 2 个扩展槽；背板 36Gbps 写在规格文本里",
          "太平洋产品页点名博达 S3448。没有抄 S3448E 的 4 个扩展槽，也没有抄已有规格的 S3448C。",
          rows(("交换", "端口", "48个10/100M RJ-45，2个千兆/百兆以太网扩展槽"),
               ("交换", "容量", "背板带宽36Gbps；包转发率13.2Mpps"))),
    third("NET-01519", "S3448E", PC.format("356904"), "太平洋电脑网",
          "48 个百兆口，另有 4 个扩展槽；背板 36Gbps 写在规格文本里",
          "太平洋产品页点名博达 S3448E。没有抄 S3448 的 2 个扩展槽。",
          rows(("交换", "端口", "48个10/100M RJ-45，4个千兆以太网扩展槽"),
               ("交换", "容量", "背板带宽36Gbps；包转发率13.1Mpps"))),
    third("NET-01521", "S3512GT", PC.format("87080"), "太平洋电脑网",
          "8 个千兆电口加 4 个光电组合口；背板 24Gbps 写在规格文本里",
          "太平洋产品页点名博达 S3512GT，接口数目 12 口。没有抄到 S3512G 或 S3512GX。",
          rows(("交换", "端口", "8 个千兆电口＋4 个千兆光电组合口；1个Console；接口数目12口"),
               ("交换", "容量", "背板带宽24Gbps；包转发率18Mpps"))),
    third("NET-01523", "S3524", PC.format("278214"), "太平洋电脑网",
          "20 个千兆电口加 4 个光电复用；背板 64Gbps 写在规格文本里",
          "太平洋产品页点名博达 S3524。没有从 S3512GT 抄 8 个电口。",
          rows(("交换", "端口", "20个10/100/1000M以太网电口，4个千兆RJ45电+SFP复用接口，1个CONSOLE"),
               ("交换", "容量", "背板带宽64Gbps；包转发率36Mpps"))),
]
UNWRITTEN = [
    miss("NET-01450", "S2226-DC", "待核", UDC,
         "太平洋写 24 个百兆口。MyPrice 写成 24 口加 2 个槽、背板 13Gbps，电压却是 110-240V 交流。不选。"),
    miss("NET-01451", "S2226FI-AC", "待核", "https://www.konturm.ru/catalogy/openg/BDCOM-S2200I-Series(S2226I_S2226FI).pdf",
         "规格书订货名是 S2226FI，不是 S2226FI-AC。文件没有下下来，不把交流款套到这个后缀上。"),
    miss("NET-01452", "S2226FI-DC", "待核", "https://cnttshop.vn/switch-bdcom-s2226fi-dc",
         "规格书摘要里 S2226FI 的背板是 8.8Gbps，经销商页写成 24Gbps。规格书文件没有下下来核对，不选。"),
    miss("NET-01453", "S2226G", "待核", U2226G,
         "页面简介写 BD-S2226G，规格表标题却是 S2226I，订货表也只有 S2226I。不选。"),
    miss("NET-01454", "S2226I-AC", "待核", "https://www.konturm.ru/catalogy/openg/BDCOM-S2200I-Series(S2226I_S2226FI).pdf",
         "规格书订货名是 S2226I，不是 S2226I-AC。不把交流款套到这个后缀上。"),
    miss("NET-01456", "S2226I-DC", "待核", "https://www.konturm.ru/catalogy/openg/BDCOM-S2200I-Series(S2226I_S2226FI).pdf",
         "订货摘要里有 S2226I-DC，但规格书没有下下来。同系列经销商页的背板和规格书摘要不一致，不写。"),
    miss("NET-01465", "2448EMI", "待核", PC.format("356923"),
         "太平洋上 2448EMI 和 S2448C 的端口句、36Gbps 和 13.1Mpps 完全一样。分不清是不是套用的模板，不选。"),
    miss("NET-01467", "S2448C", "待核", PC.format("356915"),
         "和 2448EMI 的端口句相同。不从这两条里硬选。"),
    miss("NET-01471", "S2510-B", "待核", UB,
         "规格表写 8 个千兆电口加 2 个 SFP，订货行括号里又写成 4 个 SFP。不选。"),
    miss("NET-01478", "S2524WS", "待核", PC.format("586014"),
         "太平洋有博达 S2524WS 这一条，参数是空的。不从 S2524 补。"),
    miss("NET-01495", "2936F", "待核", U2936,
         "中关村在线标题是博达 2936F，端口描述写成 24 个千兆电口。规格书型号是 S2936F，列的是 8 个电口加 24 个光口。不套。"),
    miss("NET-01508", "S3224", "待核", U3224,
         "太平洋写背板 13Gbps，MyPrice 写成 24Gbps。不选。"),
    miss("NET-01509", "S3224-2AC", "待核", PC.format("70271"),
         "太平洋只写 24 个百兆口，没有说明相对 S3224 只是电源不同。不套用。"),
    miss("NET-01510", "S3224-2DC", "待核", PC.format("70274"),
         "太平洋只写 24 个百兆口。不从 S3224 抄背板。"),
    miss("NET-01511", "S3224-AC_DC", "待核", PC.format("70273"),
         "太平洋只写 24 个百兆口。不从 S3224 抄背板。"),
    miss("NET-01512", "S3224-DC", "待核", PC.format("70270"),
         "太平洋只写 24 个百兆口。不从 S3224 抄背板。"),
    miss("NET-01513", "S3224M", "待核", PC.format("70275"),
         "太平洋只写 24 个百兆口。不从 S3224 抄背板。"),
]
UNWRITTEN += [
    miss(sid, model, "仍未找到", "", basis)
    for sid, model, basis in [
        ("NET-01466", "S2448", "手册只把 S2448 列在功能表里，没有端口数。不从 S2448E 抄。"),
        ("NET-01470", "S2510", "没有找到博达 S2510 自己的端口页。不从 S2510-B 抄。"),
        ("NET-01472", "S2510PB", "没有找到 S2510PB 自己的端口页。"),
        ("NET-01490", "S2728F", "S2700 经销商表只有 S2728 和 S2752。没有 S2728F 这一列。"),
        ("NET-01491", "S2728P", "没有找到 S2728P 自己的列。不从已有规格的 S2728P-800 抄。"),
        ("NET-01496", "S2926", "S2900 规格书型号是 S2928、S2928PB、S2936F、S2952C、S2952P。没有 S2926。"),
        ("NET-01497", "S2926GX", "没有找到 S2926GX 自己的列。"),
        ("NET-01498", "S2926POE", "没有找到 S2926POE 自己的列。不从 S2928P 抄。"),
        ("NET-01516", "S3424H", "没有找到 S3424H 自己的端口页。不从 S3424 抄。"),
        ("NET-01520", "S3512G", "没有找到 S3512G 自己的端口页。不从 S3512GT 抄。"),
        ("NET-01522", "S3512GX", "没有找到 S3512GX 自己的端口页。不从 S3512GT 抄。"),
    ]
]


def blob(fields) -> str:
    return "\n".join(value for _, _, value in fields)


def check_lists() -> None:
    ids = [row["standard_id"] for row in WRITTEN + UNWRITTEN]
    expect = [f"NET-{num:05d}" for num in range(1450, 1524) if f"NET-{num:05d}" not in SKIPPED]
    if sorted(ids, key=lambda sid: int(sid.split("-")[1])) != expect or len(ids) != 50:
        raise RuntimeError(f"不是这 50 条: {len(ids)} {set(expect) - set(ids)}")
    text = {row["standard_id"]: blob(row["fields"]) for row in WRITTEN}
    if "100M SFP" in text["NET-01459"] or "36Gbps" not in text["NET-01459"]:
        raise RuntimeError("S2228 抄了光口列")
    if "100M SFP" not in text["NET-01462"] or "RJ-45" in text["NET-01462"]:
        raise RuntimeError("S2228F 被写成电口")
    if "4 * GSFP" not in text["NET-01463"] or "100M SFP" in text["NET-01463"]:
        raise RuntimeError("S2228POE 口数不对")
    if "8.8" not in text["NET-01458"] or "64" in text["NET-01458"]:
        raise RuntimeError("S2226PB 用了 64Gbps")
    if "56" in text["NET-01480"] or "4 gigabit SFP" not in text["NET-01480"]:
        raise RuntimeError("S2528-B 抄了中间列")
    if "20 GE" not in text["NET-01499"] or "336" in text["NET-01499"] or "24 100" in text["NET-01499"]:
        raise RuntimeError("S2928 抄了别的列")
    if "48个千兆电口" not in text["NET-01493"] or "24个千兆电口" in text["NET-01493"]:
        raise RuntimeError("S2752 抄了 24 口")
    if "8 个千兆电口" not in text["NET-01521"] or "20个" in text["NET-01521"]:
        raise RuntimeError("S3512GT 口数不对")
    if "20个" not in text["NET-01523"] or "8 个" in text["NET-01523"]:
        raise RuntimeError("S3524 抄了 12 口")
    if "4个1000Base-X" in text["NET-01514"] or "2个10/100/1000M光电复用口" not in text["NET-01514"]:
        raise RuntimeError("S3424 抄了 C")
    if "4个千兆以太网扩展槽" in text["NET-01517"] or "2个千兆/百兆" not in text["NET-01517"]:
        raise RuntimeError("S3448 抄了 E")
    counts = {}
    for row in WRITTEN + UNWRITTEN:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"系列级参数": 6, "三方": 16, "待核": 17, "仍未找到": 11}:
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
            raise RuntimeError(f"{row['standard_id']} 不能写 {device.model!r}")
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
    kept = one(db, "NET-01500")
    if kept.spec_product_id != 40899 or kept.switching_cap_gbps != 336:
        raise RuntimeError("S2928C 被改")
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, third_ws, pending, alias = wb["明细"], wb["参数明细"], wb["三方来源"], wb["待核"], wb["并入别名"]
    if detail.max_row != 1118 or detail.cell(1118, 2).value != "NET-01449" or detail.cell(1069, 2).value != "NET-01396":
        raise SystemExit("明细边界不对")
    if detail.cell(440, 5).value != "写法偏差改名" or alias.cell(2, 2).value != "NET-00008" or pending.cell(2, 2).value != "NET-00122":
        raise SystemExit("前序行被改")
    if third_ws.max_row != 249 or pending.max_row != 107 or alias.max_row != 31:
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
    new_ids = {detail.cell(row, 2).value for row in range(1119, 1169)}
    if detail.max_row != 1168 or detail.cell(1119, 2).value != "NET-01450" or detail.cell(1168, 2).value != "NET-01523":
        raise SystemExit(f"追加不对 {detail.max_row} {detail.cell(1119, 2).value} {detail.cell(1168, 2).value}")
    if detail.cell(1118, 2).value != "NET-01449" or SKIPPED & new_ids or third_added != 16 or pending_added != 17:
        raise SystemExit(f"数量不对 三方{third_added} 待核{pending_added}")
    if third_ws.max_row != 265 or pending.max_row != 124 or alias.max_row != 31:
        raise SystemExit("附表行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third_ws.auto_filter.ref = f"A1:H{third_ws.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-01450 至 NET-01523 跳过已有规格的 24 条后这 50 条：完全匹配 0，系列级参数 6，三方 16，仍未找到 11，待核 17，并入别名 0。S2226 的电源后缀和 S2936F 没有套到不带后缀的型号上。")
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
