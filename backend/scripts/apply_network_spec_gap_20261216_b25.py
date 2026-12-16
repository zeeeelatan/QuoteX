"""补 NET-01675 到 NET-01752 里还没有规格页的 50 条。

光端机不混路数和电话/网络。大唐 LS 的 ST 与 TS、5112 与 5124 分开抄。
大洲 D3O 同一页口数冲突，只记待核。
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
BATCH = "网络规格补采20261216-b25"
CZ = "川正/CIZI-OP"
CJ = "创景/ChuangJing"
XS = "创实讯联/X-SPEED"
DH = "大华/DAHUA"
DT = "大唐电信/Datang Telecom"
DZ = "大洲/DaZhou"
DELL = "戴尔&易安信/DELL&EMC"
LOW = "经销商参数页，低置信。"
TMP = Path("/tmp/spec50s")
PDF_ROOTS = [
    ROOT / "data" / "device_specs" / "pdfs",
    Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs"),
]
PDFS = {
    "c150": (TMP / "c150-es.pdf", "网络-戴尔/c-series-specsheet-es.pdf"),
}
UC150 = "https://i.dell.com/sites/csdocuments/Shared-Content_data-Sheets_Documents/es/es/Dell-Networking-C-Series-SpecSheet-Aug2013-ES.pdf"
UAW = "https://product.pconline.com.cn/wireless_router/chuangjing/1028159.html"
UEW = "https://product.pconline.com.cn/wireless_router/chuangjing/578856_detail.html"
UEL = "https://product.pconline.com.cn/wireless_router/chuangjing/578866_detail.html"
UD3 = "https://www.idazoo.com/cn_product-210.html"
UD3C = "https://www.idazoo.com/cn_product/details-55.html"
UD9 = "https://www.idazoo.com/cn_product/details-43.html"
UD9O = "https://www.idazoo.com/cn_product-190.html"
UD3O = "https://www.idazoo.com/cn_product/details-64.html"
SKIPPED = {
    "NET-01685", "NET-01686", "NET-01687", "NET-01688",
    "NET-01690", "NET-01691", "NET-01692", "NET-01693",
    "NET-01695", "NET-01696",
    "NET-01721", "NET-01722",
    "NET-01724", "NET-01725", "NET-01726", "NET-01727", "NET-01728", "NET-01729", "NET-01730",
    "NET-01733", "NET-01734",
    "NET-01739", "NET-01740",
    "NET-01742", "NET-01743", "NET-01744", "NET-01745", "NET-01746",
}


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def item(**kwargs):
    kwargs.setdefault("rack", None)
    kwargs.setdefault("pdf", None)
    kwargs.setdefault("fields", [])
    kwargs.setdefault("brand", DT)
    return kwargs


def series(standard_id, model, url, summary, basis, fields, pdf=None, rack=None, site="Dell", brand=DELL):
    return item(
        standard_id=standard_id, model=model, brand=brand, disposition="系列级参数", url=url,
        source_name=site, source_kind="官网", pdf=pdf, rack=rack, confidence="高", channel="官网",
        level="A", method="官网文档/型号段落", note="厂商文档该型号段落。", basis=basis,
        summary=summary, fields=fields,
    )


def exact(standard_id, model, url, summary, basis, fields, site, brand):
    return item(
        standard_id=standard_id, model=model, brand=brand, disposition="完全匹配", url=url,
        source_name=site, source_kind="官网", confidence="高", channel="官网", level="A",
        method="官网文档/型号精确匹配", note="厂商页面点名该型号。", basis=basis,
        summary=summary, fields=fields,
    )


def third(standard_id, model, url, source, summary, basis, fields, brand):
    return item(
        standard_id=standard_id, model=model, brand=brand, disposition="三方", url=url,
        source_name=source, source_kind="三方", confidence="低", channel="三方", level="C",
        method="三方页面/型号精确匹配", note=LOW, basis=basis, summary=summary, fields=fields,
    )


def miss(standard_id, model, disposition, url, basis, brand):
    return item(standard_id=standard_id, model=model, brand=brand, disposition=disposition, url=url, basis=basis)


WRITTEN = [
    third("NET-01689", "AW930_F", UAW, "太平洋电脑网",
          "3G 无线路由器，802.11b/g/n，2.4GHz，内置天线",
          "创景 AW930_F 产品页参数区写出这四项。列表卡上的下行 42Mbps 没有出现在这次打开的参数区，不写入，也不抄 AW930 的 5000mAH。",
          rows(("无线", "类型", "3G无线路由器"),
               ("无线", "标准", "IEEE 802.11b、IEEE 802.11g、IEEE 802.11n"),
               ("无线", "频段", "2.4GHz"),
               ("无线", "天线", "内置式")),
          CJ),
    third("NET-01697", "EW937", UEW, "太平洋电脑网",
          "3G 无线路由器，下行 21Mbps、上行 5.76Mbps，电池 1500mAH",
          "太平洋参数表的产品型号是 EW937。没有抄 EW936，也没有抄 AW930_F 的 2.4GHz 参数区。",
          rows(("无线", "类型", "3G无线路由器，IEEE 802.11b/g/n，单频"),
               ("无线", "速率", "下行21Mbps 上行5.76Mbps"),
               ("电源", "电池", "1500mAH"),
               ("结构", "尺寸", "96×58×16.5mm")),
          CJ),
    third("NET-01723", "LS 1016V", "https://detail.zol.com.cn/166/165318/param.shtml", "中关村在线",
          "16 个 10/100 口；背板 3.2Gbps 写在规格文本里",
          "ZOL 参数页产品型号是 LS 1016V，端口数量 16 个、传输速率 10/100Mbps。没有抄已有规格的 LS 1016。",
          rows(("接口", "端口", "端口数量 16个，非模块化"),
               ("接口", "速率", "10/100Mbps"),
               ("性能", "背板", "背板带宽 3.2Gbps"),
               ("性能", "地址", "MAC地址表 4K"),
               ("结构", "尺寸", "440×220×47mm")),
          DT),
    third("NET-01732", "LS-2326SG", "http://techxinwen.myprice.com.cn/products/params_43115.html", "MyPrice",
          "24 个千兆电口加 2 个插槽；背板 9.6Gbps 写在规格文本里",
          "MyPrice 参数页写的是大唐电信 LS 2326SG。库内型号带连字符，不改名。没有抄 5124 的 64Gbps。",
          rows(("接口", "端口", "端口数 24，10/100/1000Base-TX"),
               ("接口", "插槽", "模块化插槽数 2"),
               ("性能", "背板", "背板带宽 9.6Gbps"),
               ("电源", "功耗", "额定功率 30W")),
          DT),
    third("NET-01735", "LS 5112ST", "https://product.myprice.cn/products/params_160714.html", "MyPrice",
          "端口数 4，模块化插槽 8；千兆线速转发率写在规格文本里",
          "MyPrice 把 LS 5112ST 写成端口数 4、插槽 8。没有抄 LS 5112TS 的端口数 8、插槽 4。",
          rows(("接口", "端口", "端口数 4，1000Base-TX,GBIC"),
               ("接口", "插槽", "模块化插槽数 8"),
               ("性能", "转发", "1000 Mbps: 1,488,100 pps"),
               ("性能", "地址", "MAC地址表 8K")),
          DT),
    third("NET-01736", "LS 5112TS", "https://product.myprice.cn/products/params_160717.html", "MyPrice",
          "端口数 8，模块化插槽 4；千兆线速转发率写在规格文本里",
          "MyPrice 把 LS 5112TS 写成端口数 8、插槽 4。没有抄 LS 5112ST 的端口数 4、插槽 8。",
          rows(("接口", "端口", "端口数 8，1000Base-TX,GBIC"),
               ("接口", "插槽", "模块化插槽数 4"),
               ("性能", "转发", "1000 Mbps: 1,488,100 pps"),
               ("性能", "地址", "MAC地址表 8k")),
          DT),
    third("NET-01737", "LS 5124ST", "https://product.myprice.cn/products/params_160721.html", "MyPrice",
          "端口数 4，模块化插槽 24；背板 64Gbps 写在规格文本里",
          "MyPrice 把 LS 5124ST 写成端口数 4、插槽 24、背板 64Gbps。没有抄 LS 5124TS 的端口数 24。",
          rows(("接口", "端口", "端口数 4，1000Base-TX,GBIC"),
               ("接口", "插槽", "模块化插槽数 24"),
               ("性能", "背板", "背板带宽 64Gbps，包转发率 35.7Mpps"),
               ("性能", "地址", "MAC地址表 32K")),
          DT),
    third("NET-01738", "LS 5124TS", "https://product.myprice.cn/products/params_160722.html", "MyPrice",
          "端口数 24，模块化插槽 4；背板 64Gbps 写在规格文本里",
          "MyPrice 把 LS 5124TS 写成端口数 24、插槽 4、背板 64Gbps。没有抄 LS 5124ST 的插槽 24。",
          rows(("接口", "端口", "端口数 24，1000Base-TX, GBIC"),
               ("接口", "插槽", "模块化插槽数 4"),
               ("性能", "背板", "背板带宽 64Gbps，包转发率 35.7Mpps"),
               ("性能", "地址", "MAC地址表 32K")),
          DT),
    third("NET-01741", "LS-5108G", "http://techxinwen.myprice.com.cn/products/params_43116.html", "MyPrice",
          "端口数 8，模块化插槽 8；背板 16Gbps 写在规格文本里",
          "MyPrice 写的是大唐电信 LS 5108G，端口数 8、插槽 8、背板 16Gbps。库内型号带连字符，不改名。没有抄 5112 或 5124。",
          rows(("接口", "端口", "端口数 8，1000Base-FX，1000Base-TX"),
               ("接口", "插槽", "模块化插槽数 8"),
               ("性能", "背板", "背板带宽 16Gbps")),
          DT),
    exact("NET-01747", "D3", UD3,
          "企业无线路由；覆盖 500 平方米写在规格文本里",
          "大洲产品页的 D3 卡片只写了 500 平方米和百人同刷视频。没有把 D3C 的 PoE 和两个电口抄过来。",
          rows(("无线", "类型", "企业无线路由 D3"),
               ("无线", "覆盖", "500m²覆盖面积"),
               ("无线", "并发", "百人同刷视频不卡")),
          "大洲智创", DZ),
    exact("NET-01748", "D3C", UD3C,
          "吸顶 AP，AC1300，2 个千兆电口；最大覆盖 500 平方米写在规格文本里",
          "大洲 D3C 参数表写 AC1300、并发 100 台、以太网口 2 个。最大覆盖和每射频最大用户数留在文本里。没有抄 D3 或 D3O。",
          rows(("无线", "速率", "AC1300兆，11ac Wave2"),
               ("无线", "并发", "无线视频并发量 100台"),
               ("无线", "覆盖", "最大覆盖面积 500m²"),
               ("接口", "以太网", "10/100/1000M Base-TX 自适应端口*2"),
               ("电源", "供电", "802.3at PoE，另支持 48V DC"),
               ("结构", "安装", "吸顶")),
          "大洲智创", DZ),
    exact("NET-01750", "D9", UD9,
          "企业无线路由，AC3000，4 个千兆电口；最大覆盖 500 平方米写在规格文本里",
          "大洲 D9 参数表写 AC3000、并发 200 台、以太网口 4 个。没有抄 D3C 的两个电口。",
          rows(("无线", "速率", "AC3000兆"),
               ("无线", "并发", "无线视频并发量 200台"),
               ("无线", "覆盖", "最大覆盖面积 500m²"),
               ("接口", "以太网", "10/100/1000M Base-TX 自适应端口*4"),
               ("无线", "天线", "内置 6 根"),
               ("电源", "供电", "12V DC")),
          "大洲智创", DZ),
    exact("NET-01751", "D9O", UD9O,
          "室外 AP；三频 3000Mbps，覆盖 20000 平方米写在规格文本里",
          "大洲 D9O 产品卡写室外 AP、覆盖 20000 平方米、三频 3000Mbps。没有抄 D9 的 4 个电口，也没有抄 D3O。",
          rows(("无线", "类型", "室外AP D9O"),
               ("无线", "速率", "三频3000Mbps"),
               ("无线", "覆盖", "覆盖20000m²")),
          "大洲智创", DZ),
    series("NET-01752", "C150", UC150,
           "9RU，4 个线卡槽；交换容量 768Gbps 写在规格文本里",
           "戴尔 C 系列规格书的 C150 段写 4 个线卡槽、9 RU、768 Gb/s。电源有 1 个或 3 个两种订货，不选成已配置数量。没有抄 C300 的 8 槽。",
           rows(("结构", "高度", "9 RU，39.88 x 44.45 x 38.86 cm"),
                ("接口", "槽位", "4 个线卡槽，另有 6 个电源槽"),
                ("性能", "交换", "768 Gb/s（476 Mp/s）"),
                ("性能", "地址", "MAC 地址 256000")),
           "c150", 9.0, "Dell", DELL),
]

UNWRITTEN = [
    miss("NET-01694", "EL976", "待核", UEL, "太平洋打开的型号是 EL976-L，不是 EL976。不把 -L 的速率和电池写进来。", CJ),
    miss("NET-01749", "D3O", "待核", UD3O, "官网参数表写无线视频并发 150 台，正文又写 100 台。两处都留下核对，不选一个入库。", DZ),
]
UNWRITTEN += [
    miss(sid, model, "仍未找到", None, basis, brand)
    for sid, model, basis, brand in [
        ("NET-01675", "CZ-TL3124 纯电话", "没有找到把 24 路纯电话和电话加网络分开写清的规格页。不从路数名字推断。", CZ),
        ("NET-01676", "CZ-TL3132 纯电话", "没有找到 32 路纯电话自己的规格页。不从 24 路抄。", CZ),
        ("NET-01677", "CZ-TL320", "没有找到 CZ-TL320 自己的规格页。不从电话加网络的那一条抄。", CZ),
        ("NET-01678", "CZ-TL320 电话+1路网络", "没有找到电话加 1 路网络自己的规格页。不从纯电话抄。", CZ),
        ("NET-01679", "CZ-TL340 纯电话", "没有找到 4 路纯电话自己的规格页。", CZ),
        ("NET-01680", "CZ-TL340 电话+1路网络", "没有找到这一条电话加网络的规格页。", CZ),
        ("NET-01681", "CZ-TL380 纯电话", "没有找到 8 路纯电话自己的规格页。", CZ),
        ("NET-01682", "CZ-TL380 电话+1路网络", "没有找到这一条电话加网络的规格页。", CZ),
        ("NET-01683", "SC1310", "没有找到 SC1310 自己的规格页。不从 2 公里那一条抄。", CZ),
        ("NET-01684", "SC1310 2公里 SC接口", "没有找到写明 2 公里和 SC 接口的规格页。", CZ),
        ("NET-01698", "SAG-200-N8L", "没有找到创实讯联 SAG-200-N8L 自己的规格页。", XS),
        ("NET-01699", "DH-S3000C-24T", "只找到 DH-S3000C-24GT。不把千兆 24GT 抄到 24T。", DH),
        ("NET-01700", "MG3000-16O", "没有找到 MG3000-16O 自己的规格页。不从 24O 或 32O 抄。", DT),
        ("NET-01701", "MG3000-24O", "没有找到 MG3000-24O 自己的规格页。", DT),
        ("NET-01702", "MG3000-32O", "没有找到 MG3000-32O 自己的规格页。不从 R32 抄。", DT),
        ("NET-01703", "MG3000-D100-32O", "没有找到 D100-32O 自己的规格页。", DT),
        ("NET-01704", "MG3000-D100-32S", "没有找到 D100-32S 自己的规格页。不从 32O 抄。", DT),
        ("NET-01705", "MG3000-D100-4S4O", "没有找到 D100-4S4O 自己的规格页。", DT),
        ("NET-01706", "MG3000-D100-8S", "没有找到 D100-8S 自己的规格页。", DT),
        ("NET-01707", "MG3000--D100-8S8O", "没有找到这个双横线订货号自己的规格页。", DT),
        ("NET-01708", "MG3000-D300", "没有找到 MG3000-D300 自己的规格页。", DT),
        ("NET-01709", "MG3000-D50-8FXO", "没有找到 D50-8FXO 自己的规格页。", DT),
        ("NET-01710", "MG3000-R32", "驻地网关介绍列过 R32 这个名字，但不是可引用的规格页。不写入口数。", DT),
        ("NET-01711", "MG3000-R32-16S", "没有找到 R32-16S 自己的规格页。不从 R32 抄。", DT),
        ("NET-01712", "MG3000-R32-16S16O", "没有找到 R32-16S16O 自己的规格页。", DT),
        ("NET-01713", "MG3000-R32-24S", "没有找到 R32-24S 自己的规格页。", DT),
        ("NET-01714", "MG3000-R32-32S", "没有找到 R32-32S 自己的规格页。", DT),
        ("NET-01715", "MG3000-R32-4S4O子卡", "没有找到这块子卡自己的规格页。不建成整机口数。", DT),
        ("NET-01716", "MG3000-R32-8O子卡", "没有找到这块子卡自己的规格页。", DT),
        ("NET-01717", "MG3000-R32-8S8O", "没有找到 R32-8S8O 自己的规格页。", DT),
        ("NET-01718", "MG3000-R32-8S子卡", "没有找到这块子卡自己的规格页。", DT),
        ("NET-01719", "SS-3000-I", "没有找到 SS-3000-I 自己的规格页。", DT),
        ("NET-01720", "MSS300-I", "没有找到 MSS300-I 自己的规格页。", DT),
        ("NET-01731", "LS 2350G", "MyPrice 产品列表出现过这个名字，没有打开到参数表。不从 2326SG 抄。", DT),
    ]
]


def blob(fields) -> str:
    return "\n".join(value for _, _, value in fields)


def check_lists() -> None:
    ids = [row["standard_id"] for row in WRITTEN + UNWRITTEN]
    expect = [f"NET-{num:05d}" for num in range(1675, 1753) if f"NET-{num:05d}" not in SKIPPED]
    if sorted(ids, key=lambda sid: int(sid.split("-")[1])) != expect or len(ids) != 50:
        raise RuntimeError(f"不是这 50 条: {len(ids)} {sorted(set(expect) - set(ids))} extra {sorted(set(ids) - set(expect))}")
    text = {row["standard_id"]: blob(row["fields"]) for row in WRITTEN}
    if "21Mbps" in text["NET-01689"] or "2.4GHz" not in text["NET-01689"]:
        raise RuntimeError("AW930_F 抄了 EW937")
    if "42" in text["NET-01697"] or "21Mbps" not in text["NET-01697"] or "1500mAH" not in text["NET-01697"]:
        raise RuntimeError("EW937 抄了别的创景")
    if "16个" not in text["NET-01723"] or "3.2Gbps" not in text["NET-01723"] or "1000Base" in text["NET-01723"]:
        raise RuntimeError("1016V 抄了千兆")
    if "9.6" not in text["NET-01732"] or "64" in text["NET-01732"] or "端口数 24" not in text["NET-01732"]:
        raise RuntimeError("2326SG 抄了 5124")
    if "端口数 4" not in text["NET-01735"] or "插槽数 8" not in text["NET-01735"] or "端口数 8" in text["NET-01735"]:
        raise RuntimeError("5112ST 抄了 TS")
    if "端口数 8" not in text["NET-01736"] or "插槽数 4" not in text["NET-01736"] or "插槽数 8" in text["NET-01736"]:
        raise RuntimeError("5112TS 抄了 ST")
    if "插槽数 24" not in text["NET-01737"] or "端口数 24" in text["NET-01737"] or "64Gbps" not in text["NET-01737"]:
        raise RuntimeError("5124ST 抄了 TS")
    if "端口数 24" not in text["NET-01738"] or "插槽数 4" not in text["NET-01738"] or "插槽数 24" in text["NET-01738"]:
        raise RuntimeError("5124TS 抄了 ST")
    if "16Gbps" not in text["NET-01741"] or "64" in text["NET-01741"] or "插槽数 8" not in text["NET-01741"]:
        raise RuntimeError("5108G 抄了 5124")
    if "PoE" in text["NET-01747"] or "500m²" not in text["NET-01747"] or "1300" in text["NET-01747"]:
        raise RuntimeError("D3 抄了 D3C")
    if "端口*2" not in text["NET-01748"] or "AC1300" not in text["NET-01748"] or "端口*4" in text["NET-01748"]:
        raise RuntimeError("D3C 抄了 D9")
    if "端口*4" not in text["NET-01750"] or "AC3000" not in text["NET-01750"] or "端口*2" in text["NET-01750"]:
        raise RuntimeError("D9 抄了 D3C")
    if "3000Mbps" not in text["NET-01751"] or "20000" not in text["NET-01751"] or "端口*4" in text["NET-01751"]:
        raise RuntimeError("D9O 抄了 D9")
    if "9 RU" not in text["NET-01752"] or "768" not in text["NET-01752"] or "1.536" in text["NET-01752"] or "C300" in text["NET-01752"]:
        raise RuntimeError("C150 抄了 C300")
    counts = {}
    for row in WRITTEN + UNWRITTEN:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"完全匹配": 4, "系列级参数": 1, "三方": 9, "待核": 2, "仍未找到": 34}:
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
    kept = one(db, "NET-01734")
    if kept.spec_product_id != 38607 or kept.model != "LS 5112S":
        raise RuntimeError("LS 5112S 被改")
    sibling = one(db, "NET-01688")
    if sibling.spec_product_id != 42130 or sibling.model != "AW930":
        raise RuntimeError("AW930 被改")
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, third_ws, pending, alias = wb["明细"], wb["参数明细"], wb["三方来源"], wb["待核"], wb["并入别名"]
    if detail.max_row != 1268 or detail.cell(1268, 2).value != "NET-01674" or detail.cell(1219, 2).value != "NET-01610":
        raise SystemExit("明细边界不对")
    if detail.cell(440, 5).value != "写法偏差改名" or alias.cell(2, 2).value != "NET-00008" or pending.cell(2, 2).value != "NET-00122":
        raise SystemExit("前序行被改")
    if third_ws.max_row != 285 or pending.max_row != 139 or alias.max_row != 31:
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
    new_ids = {detail.cell(row, 2).value for row in range(1269, 1319)}
    if detail.max_row != 1318 or detail.cell(1269, 2).value != "NET-01675" or detail.cell(1318, 2).value != "NET-01752":
        raise SystemExit(f"追加不对 {detail.max_row} {detail.cell(1269, 2).value} {detail.cell(1318, 2).value}")
    if detail.cell(1268, 2).value != "NET-01674" or SKIPPED & new_ids or third_added != 9 or pending_added != 2:
        raise SystemExit(f"数量不对 三方{third_added} 待核{pending_added}")
    if third_ws.max_row != 294 or pending.max_row != 141 or alias.max_row != 31:
        raise SystemExit("附表行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third_ws.auto_filter.ref = f"A1:H{third_ws.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-01675 至 NET-01752 跳过已有规格的 28 条后这 50 条：完全匹配 4，系列级参数 1，三方 9，仍未找到 34，待核 2，并入别名 0。光端机路数和 LS 的 ST/TS 没有混用。")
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
