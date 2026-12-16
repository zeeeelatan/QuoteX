"""补 NET-01855 到 NET-01927 里还没有规格页的 50 条迪普型号。

跳过已有规格的 23 条。彩页没有独立列、或两份官网数字冲突时不写库。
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
BATCH = "网络规格补采20261216-b28"
DP = "迪普/Dptech"
TMP = Path("/tmp/spec50x")
PDF_ROOTS = [
    ROOT / "data" / "device_specs" / "pdfs",
    Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs"),
]
PDFS = {
    "lsw3600": (TMP / "lsw3600cn.pdf", "网络-迪普/lsw3600-series-cn.pdf"),
    "dpx8000": (TMP / "dpx8000.pdf", "网络-迪普/dpx8000-series.pdf"),
}
U3600 = "http://www.dptech.com/uploadfile/datasheet/DPtech%20LSW3600%20%E7%B3%BB%E5%88%97%E4%BB%A5%E5%A4%AA%E7%BD%91%E4%BA%A4%E6%8D%A2%E6%9C%BA%E5%BD%A9%E9%A1%B5.pdf"
U3600EN = "https://www.dptech.com/uploadfile/2024/0806/20240806040120682.pdf"
UDPX = "http://www.dptech.com/upload/201802/DPtech%20DPX8000%E7%B3%BB%E5%88%97%E6%B7%B1%E5%BA%A6%E4%B8%9A%E5%8A%A1%E4%BA%A4%E6%8D%A2%E7%BD%91%E5%85%B3%E4%BA%A7%E5%93%81%E5%BD%A9%E9%A1%B5.pdf"
U5600 = "http://www.dptech.com/upload/201802/DPtech%20LSW5600%E7%B3%BB%E5%88%97%E4%BB%A5%E5%A4%AA%E7%BD%91%E4%BA%A4%E6%8D%A2%E6%9C%BA%E4%BA%A7%E5%93%81%E5%BD%A9%E9%A1%B5.pdf"
UADX = "https://www.dptech.com/uploadfile/2019/0803/DPtech%20ADX3000%E5%BA%94%E7%94%A8%E4%BA%A4%E4%BB%98%E5%B9%B3%E5%8F%B0%E4%BA%A7%E5%93%81%E5%BD%A9%E9%A1%B5.pdf"
U1000 = "https://www.dptech.com/index.php?a=lists&c=index&catid=595&m=content"
U3000 = "https://www.dptech.com/upload/201612/DPtechLSW3000%E7%B3%BB%E5%88%97%E5%B7%A5%E4%B8%9A%E4%BB%A5%E5%A4%AA%E7%BD%91%E4%BA%A4%E6%8D%A2%E6%9C%BA.pdf"
UZOL4 = "https://detail.zol.com.cn/1278/1277794/param.shtml"
UZOL2 = "https://detail.zol.com.cn/switches/index1277797.shtml"
UAP = "https://www.v-network.net/zh/products/ap1000-1c"
U2C = "https://detail.zol.com.cn/wireless_adapter/index1352756.shtml"
U2W = "https://detail.zol.com.cn/wireless_adapter/index1352759.shtml"
U3C = "https://detail.zol.com.cn/wireless_adapter/index1352757.shtml"
SKIPPED = {
    "NET-01861", "NET-01866", "NET-01869",
    "NET-01877", "NET-01878", "NET-01879", "NET-01880", "NET-01881", "NET-01882",
    "NET-01888", "NET-01893", "NET-01894", "NET-01895", "NET-01897",
    "NET-01907", "NET-01908",
    "NET-01910", "NET-01911", "NET-01912", "NET-01913", "NET-01914", "NET-01915",
    "NET-01917",
}


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def item(**kwargs):
    kwargs.setdefault("rack", None)
    kwargs.setdefault("pdf", None)
    kwargs.setdefault("fields", [])
    kwargs.setdefault("brand", DP)
    return kwargs


def series(standard_id, model, url, summary, basis, fields, pdf):
    return item(
        standard_id=standard_id, model=model, disposition="系列级参数", url=url,
        source_name="迪普科技", source_kind="官网", pdf=pdf, confidence="高", channel="官网",
        level="A", method="官网文档/型号段落", note="厂商彩页该型号列。", basis=basis,
        summary=summary, fields=fields,
    )


def third(standard_id, model, url, source_name, summary, basis, fields):
    return item(
        standard_id=standard_id, model=model, disposition="三方", url=url,
        source_name=source_name, source_kind="三方", confidence="低", channel="三方",
        level="C", method="三方页面/型号精确匹配", note="参数站或经销商页面，低置信。", basis=basis,
        summary=summary, fields=fields,
    )


def miss(standard_id, model, basis, url=None, disposition="仍未找到"):
    return item(standard_id=standard_id, model=model, disposition=disposition, url=url, basis=basis)


ADX_MISS = "2019 年 ADX3000 彩页只列了 GC、GA-XE、TA-XF、TE-XF。没有这个型号，不把已有规格的 GA-XE、TA-XF、TE-XF 抄过来。"
WRITTEN = [
    third("NET-01872", "AP1000-1C", UAP, "v-network",
          "吸顶或壁挂；2.4GHz 802.11n，300Mbps；2 个 RJ45；发射功率 22dBm；虚拟 AP 32 个",
          "经销商转载的规格表把 AP1000-1C 和 AP1000-1W 分成两列。1C 是吸顶或壁挂，发射功率 22dBm，尺寸 200×200×35.4 mm，虚拟 AP 32 个。35.4 mm 不是 U，高度不改。没有抄 1W 的 17dBm 和 86 mm 面板尺寸。",
          rows(("结构", "形态", "吸顶/壁挂式 AP，尺寸 200×200×35.4 mm"),
               ("无线", "射频", "2.4GHz，802.11b/g/n，传输速率 300Mbps，发射功率 22dBm"),
               ("接口", "端口", "2 个 RJ45"),
               ("电源", "功耗", "802.3af/at，功耗不超过 7.5W，支持本地电源"),
               ("无线", "虚拟AP", "32 个虚拟 AP"))),
    third("NET-01873", "AP1000-1W", UAP, "v-network",
          "面板或嵌入式；2.4GHz 802.11n，300Mbps；2 个 RJ45；发射功率 17dBm；虚拟 AP 16 个",
          "同一张经销商规格表的 1W 列是面板或嵌入式，发射功率 17dBm，尺寸 86×86×31 mm，虚拟 AP 16 个。没有抄 1C 的 22dBm 和 200 mm 吸顶尺寸。高度不改。",
          rows(("结构", "形态", "面板/嵌入式 AP，尺寸 86×86×31 mm"),
               ("无线", "射频", "2.4GHz，802.11b/g/n，传输速率 300Mbps，发射功率 17dBm"),
               ("接口", "端口", "2 个 RJ45"),
               ("电源", "功耗", "802.3af/at，功耗不超过 7.5W"),
               ("无线", "虚拟AP", "16 个虚拟 AP"))),
    third("NET-01874", "AP2000-2C", U2C, "中关村在线",
          "吸顶或壁挂双频 AP；最高 1.167Gbps；2 个 RJ45；2x2；功耗不超过 12W",
          "中关村在线的 AP2000-2C 页面写吸顶或壁挂、双频、最高 1.167Gbps、2 个 RJ45、2 空间流、尺寸 200×200×35.4 mm。没有抄 2W 的 4 个下行口，也没有抄 3C 的 1.75Gbps。高度不改。",
          rows(("结构", "形态", "吸顶/壁挂式 AP，尺寸 200×200×35.4 mm"),
               ("无线", "射频", "双频 2.4GHz 和 5GHz，最高传输速率 1.167Gbps，2x2 MU-MIMO"),
               ("接口", "端口", "2 个 RJ45"),
               ("电源", "功耗", "本地供电或 802.3af/at，功耗不超过 12W"))),
    third("NET-01875", "AP2000-2W", U2W, "中关村在线",
          "嵌墙 AP；最高 1.167Gbps；4 个千兆下行口加 1 个千兆上行口；功耗不超过 12W",
          "中关村在线的 AP2000-2W 页面写嵌墙、4 个千兆下行口、1 个千兆上行口和 1 对电话直通口，尺寸 86×115×44.5 mm。没有抄 2C 的 2 个 RJ45。高度不改。",
          rows(("结构", "形态", "嵌墙式 AP，尺寸 86×115×44.5 mm"),
               ("无线", "射频", "双频 2.4GHz 和 5GHz，最高传输速率 1.167Gbps，2x2 MU-MIMO"),
               ("接口", "端口", "4 个千兆 RJ45 下行口，1 个千兆 RJ45 上行口，1 对电话直通 RJ45"),
               ("电源", "功耗", "本地供电或 802.3af/at，功耗不超过 12W"))),
    third("NET-01876", "AP2000-3C", U3C, "中关村在线",
          "吸顶或壁挂双频 AP；最高 1.75Gbps；2 个 RJ45；3x3；功耗不超过 12W",
          "中关村在线的 AP2000-3C 页面写最高 1.75Gbps 和 3 空间流。没有抄 2C 的 1.167Gbps。高度不改。",
          rows(("结构", "形态", "吸顶/壁挂式 AP，尺寸 200×200×35.4 mm"),
               ("无线", "射频", "双频 2.4GHz 和 5GHz，最高传输速率 1.75Gbps，3x3 MU-MIMO"),
               ("接口", "端口", "2 个 RJ45"),
               ("电源", "功耗", "本地供电或 802.3af/at，功耗不超过 12W"))),
    series("NET-01886", "DPX8000-A3", UDPX,
           "2 个主控槽和 2 个业务槽；交换容量 19.2Tbps/48Tbps 写在规格文本里；高度按毫米，不改 U",
           "彩页写系列只有 A3、A5、A12。A3 列是 2 个业务槽、19.2Tbps/48Tbps、2880Mpps/16560Mpps、业务处理 80Gbps、供电 2400W、27kg、436×178×480 mm。接口板是可选清单，不写成已配置端口。两个数字都保留。",
           rows(("结构", "槽位", "主控槽位 2，业务槽位 2"),
                ("性能", "交换", "交换容量 19.2Tbps/48Tbps，包转发率 2880Mpps/16560Mpps，业务处理能力 80 Gbps"),
                ("电源", "供电", "整机供电能力 2400W"),
                ("结构", "外形", "436×178×480 mm，27kg")),
           "dpx8000"),
    series("NET-01887", "DPX8000-A5", UDPX,
           "2 个主控槽和 4 个业务槽；交换容量 25.6Tbps/86.4Tbps 写在规格文本里；高度按毫米，不改 U",
           "A5 列是 4 个业务槽、25.6Tbps/86.4Tbps、4800Mpps/26400Mpps、业务处理 160Gbps、供电 2400W、45kg、436×283×480 mm。没有抄 A3 的 2 个业务槽，也没有抄 A12 的 10 个业务槽。",
           rows(("结构", "槽位", "主控槽位 2，业务槽位 4"),
                ("性能", "交换", "交换容量 25.6Tbps/86.4Tbps，包转发率 4800Mpps/26400Mpps，业务处理能力 160 Gbps"),
                ("电源", "供电", "整机供电能力 2400W"),
                ("结构", "外形", "436×283×480 mm，45kg")),
           "dpx8000"),
    series("NET-01884", "DPX8000-A12", UDPX,
           "2 个主控槽和 10 个业务槽；交换容量 38.4Tbps/153.6Tbps 写在规格文本里；高度按毫米，不改 U",
           "A12 列是 10 个业务槽、38.4Tbps/153.6Tbps、11520Mpps/48960Mpps、业务处理 400Gbps、供电 4800W、95kg、436×666×480 mm。没有抄 A3 或 A5。",
           rows(("结构", "槽位", "主控槽位 2，业务槽位 10"),
                ("性能", "交换", "交换容量 38.4Tbps/153.6Tbps，包转发率 11520Mpps/48960Mpps，业务处理能力 400 Gbps"),
                ("电源", "供电", "整机供电能力 4800W"),
                ("结构", "外形", "436×666×480 mm，95kg")),
           "dpx8000"),
    third("NET-01891", "LSW2300-8GT2GP-I-PWR", UZOL2, "中关村在线",
          "8 个百兆或千兆电口加 2 个光口；背板 128Gbps，转发不低于 15Mpps；电源 150W",
          "官网规格表有不带 -PWR 的 LSW2300-8GT2GP-I，没有这一台。中关村在线产品页点名 LSW2300-8GT2GP-I-PWR：8 个电口加 2 个光口，转发不低于 15Mpps，电源 150W。不采用官网非 PoE 款的 15W，也不采用行情稿里贴过来的 4 光口参数。",
          rows(("接口", "端口", "8 个 FE/GE 电口加 2 个 FE/GE 光口"),
               ("性能", "交换", "背板带宽 128Gbps，包转发率不低于 15Mpps"),
               ("电源", "功率", "150W，交流 90V 到 264V"),
               ("结构", "外形", "95×130×175 mm，2.0kg"))),
    third("NET-01892", "LSW2300-8GT4GP-I-PWR", UZOL4, "中关村在线",
          "8 个百兆或千兆电口加 4 个光口；背板 128Gbps，转发不低于 18Mpps；电源 150W",
          "官网列了不带 -PWR 的 LSW2300-8GT4GP-I，功率是 15W。中关村在线参数页点名带 -PWR 的这一台：8 个电口加 4 个光口，转发不低于 18Mpps，电源 150W。不把官网 15W 和 2 光口款的 15Mpps 抄过来。",
          rows(("接口", "端口", "8 个 FE/GE 电口加 4 个 FE/GE 光口"),
               ("性能", "交换", "背板带宽 128Gbps，包转发率不低于 18Mpps"),
               ("电源", "功率", "150W，交流 90V 到 264V，直流 48V 到 60V"),
               ("结构", "外形", "95×130×175 mm，2.0kg"))),
    series("NET-01900", "LSW3600-24T2GP2GC-PWR", U3600,
           "24 个百兆电口、2 个千兆光口和 2 个千兆组合口；交换容量 64Gbps 写在规格文本里；彩页没有写 U",
           "中文彩页这一列的端口是 24 个百兆电口、2 个千兆光口和 2 个千兆组合口，同列还有 64Gbps 和 14.1Mpps。行标题印错了，数字仍按这一列写入。没有抄旁边型号的 336Gbps/3.36Tbps。44 mm 不写成 U。",
           rows(("接口", "端口", "24 个百兆 RJ45，2 个千兆光口，2 个千兆 Combo"),
                ("性能", "交换", "交换容量 64Gbps，包转发率 14.1Mpps"),
                ("结构", "外形", "440×340×44 mm，5.1kg"),
                ("电源", "PoE", "不含 PoE 的功耗 16W；PoE 供电交流输入 330W，直流输入 780W")),
           "lsw3600"),
    series("NET-01901", "LSW3600-48GT4GP-PWR", U3600,
           "48 个千兆电口加 4 个千兆 SFP，并支持 PoE；彩页没有写 U",
           "中文彩页的 48GT4GP-PWR 列是 48 个千兆电口加 4 个千兆 SFP，尺寸 440×383×44 mm，PoE 交流 370W、直流 740W。交换容量行在多个型号上印了同一个 336Gbps/3.36Tbps，而且行标题错位，这一行不写入。英文规格书的 48GT4GP 没有 -PWR，104Gbps 不抄到这一台。",
           rows(("接口", "端口", "48 个千兆 RJ45 加 4 个千兆 SFP"),
                ("结构", "外形", "440×383×44 mm，7.5kg"),
                ("电源", "PoE", "不含 PoE 的功耗 30W；PoE 供电交流输入 370W，直流输入 740W")),
           "lsw3600"),
    series("NET-01904", "LSW3600-8GT2GC-PWR", U3600,
           "8 个千兆电口加 2 个千兆组合口，并支持 PoE；不支持 RPS；彩页没有写 U",
           "中文彩页的 8GT2GC-PWR 列是 8 个千兆电口加 2 个千兆 Combo，尺寸 320×225×44 mm，PoE 交流 125W，并写明不支持 RPS。没有抄 8GT2GP-PWR 的 2 个光口。交换容量行的 336Gbps/3.36Tbps 在多个型号上重复且行标题错位，不写入。",
           rows(("接口", "端口", "8 个千兆 RJ45 加 2 个千兆 Combo"),
                ("结构", "外形", "320×225×44 mm，2.3kg"),
                ("电源", "PoE", "不含 PoE 的功耗 8W；PoE 供电交流输入 125W；不支持 RPS")),
           "lsw3600"),
]
UNWRITTEN = [
    miss(sid, model, ADX_MISS, UADX)
    for sid, model in [
        ("NET-01855", "ADX3000-Blade-17X"),
        ("NET-01856", "ADX3000-Blade-17XA"),
        ("NET-01857", "ADX3000-Blade-17XE"),
        ("NET-01858", "ADX3000-Blade-X"),
        ("NET-01859", "ADX3000-GA"),
        ("NET-01860", "ADX3000-GA-E"),
        ("NET-01862", "ADX3000-GC-XE"),
        ("NET-01863", "ADX3000-GE-L"),
        ("NET-01864", "ADX3000-TA"),
        ("NET-01865", "ADX3000-TA-XE"),
        ("NET-01867", "ADX3000-TE"),
        ("NET-01868", "ADX3000-TE-XE"),
        ("NET-01870", "ADX3000-TM"),
        ("NET-01871", "ADX3000-TS-XE"),
    ]
]
UNWRITTEN += [
    miss("NET-01883", "DPX8000", "彩页写 DPX8000 系列只有 A3、A5、A12，没有不带后缀的 DPX8000。不把 A12 抄过来。", UDPX),
    miss("NET-01885", "DPX8000-A12-PWR", "彩页没有 DPX8000-A12-PWR。不把 A12 的槽位和供电抄到带 -PWR 的型号。", UDPX),
    miss("NET-01889", "LSW1000-8T2GP-IW", "官网规格表只点名 LSW1000-8GT2GP-IW。没有这个百兆型号，不把千兆款抄过来。", U1000),
    miss("NET-01890", "LSW1000-8T-IW", "官网规格表只点名 LSW1000-8GT2GP-IW。没有 LSW1000-8T-IW。", U1000),
    miss("NET-01896", "LSW3003-4GT-I-R", "LSW3000 彩页没有 LSW3003，也没有 4GT。不把已有规格的 4GP 抄过来。", U3000),
    miss("NET-01898", "LSW3600-24GT4GP-PWR",
         "2024 英文规格书该列是 24 个千兆电口、4 个 SFP、交换 56Gbps、转发 41.6Mpps、尺寸 440×244×44 mm。中文彩页同一型号写成 336Gbps/3.36Tbps、96/126Mpps、440×383×44 mm。两份官网对不上，不写入。",
         U3600EN, "待核"),
    miss("NET-01899", "LSW3600-24GT5GP-PWR", "中文彩页和 2024 英文规格书都没有 24GT5GP-PWR。不把 24GT4GP 抄过来。", U3600),
    miss("NET-01902", "LSW3600-48GT4GP-SI", "两份 LSW3600 规格书都没有 -SI。不把 48GT4GP 或 48GT4GP-PWR 抄过来。", U3600),
    miss("NET-01903", "LSW3600-48T2GP2GC-SI", "两份 LSW3600 规格书都没有这个 -SI 型号。", U3600),
    miss("NET-01905", "LSW3600-8GT2GP-PWR",
         "2024 英文规格书该列是交换 20Gbps、转发 14.9Mpps、尺寸 280×180×44 mm、满载 145W。中文彩页同一型号写成 336Gbps/3.36Tbps、25/80Mpps、320×230×44 mm。两份官网对不上，不写入。",
         U3600EN, "待核"),
    miss("NET-01906", "LSW3600-8T2GP2GC", "两份 LSW3600 规格书都没有不带 -PWR 的 8T2GP2GC。不把 24T2GP2GC-PWR 抄过来。", U3600),
    miss("NET-01909", "LSW3600-48GT4GP-PWR-SE", "LSW3600 彩页没有 -SE。不把 48GT4GP-PWR 抄到 SE 款。", U3600),
    miss("NET-01916", "LSW5000-20GT4GP4GC-I", "没有查到点名 LSW5000-20GT4GP4GC-I 的规格列。不把已有规格的 LSW5003 抄过来。"),
    miss("NET-01918", "LSW5602-44GT4GC",
         "LSW5600 彩页的型号是 LSW5602-44GT4GC，业务接口栏却写 48 个千兆电口加 4 个千兆光口。44 和 48 对不上，不选一个写入。交换容量 598Gbps/5.98Tbps 也先留在待核。",
         U5600, "待核"),
    miss("NET-01919", "LSW5602-44GT4GC-PWR",
         "LSW5600 彩页的 LSW5602-44GT4GC-PWR 同样把业务接口写成 48 个千兆电口加 4 个千兆光口，并写了 PoE。型号里的 44 和端口栏的 48 对不上，不写入。",
         U5600, "待核"),
]
UNWRITTEN += [
    miss(sid, model, "没有下到点名该型号的官方规格列。LSW3600 彩页页眉里的 LSW5662-G 不是这台交换机的规格表，不抄。")
    for sid, model in [
        ("NET-01920", "LSW5662-24GP4XGS"),
        ("NET-01921", "LSW5662-28GT4XGS"),
        ("NET-01922", "LSW5662-48GP4XG"),
        ("NET-01923", "LSW5662-48GT4XGS"),
        ("NET-01924", "LSW5662-24GP4XGS-SE"),
        ("NET-01925", "LSW5662-28GT4XGS-SE"),
        ("NET-01926", "LSW5662-48GP4XGS-SE"),
        ("NET-01927", "LSW5662-48GT4XGS-SE"),
    ]
]


def blob(fields) -> str:
    return "\n".join(value for _, _, value in fields)


def check_lists() -> None:
    ids = [row["standard_id"] for row in WRITTEN + UNWRITTEN]
    expect = [f"NET-{num:05d}" for num in range(1855, 1928) if f"NET-{num:05d}" not in SKIPPED]
    if len(expect) != 50 or sorted(ids, key=lambda sid: int(sid.split("-")[1])) != expect:
        raise RuntimeError(f"不是这 50 条: {sorted(set(expect) - set(ids))} extra {sorted(set(ids) - set(expect))}")
    if len(SKIPPED) != 23:
        raise RuntimeError("跳过行不是 23 条")
    text = {row["standard_id"]: blob(row["fields"]) for row in WRITTEN}
    if "22dBm" not in text["NET-01872"] or "32 个" not in text["NET-01872"] or "86×86" in text["NET-01872"] or "17dBm" in text["NET-01872"]:
        raise RuntimeError("AP1000-1C 抄了 1W")
    if "17dBm" not in text["NET-01873"] or "16 个" not in text["NET-01873"] or "200×200" in text["NET-01873"] or "22dBm" in text["NET-01873"]:
        raise RuntimeError("AP1000-1W 抄了 1C")
    if "1.167Gbps" not in text["NET-01874"] or "2 个 RJ45" not in text["NET-01874"] or "1.75Gbps" in text["NET-01874"] or "4 个千兆" in text["NET-01874"]:
        raise RuntimeError("AP2000-2C 抄了 3C 或 2W")
    if "4 个千兆" not in text["NET-01875"] or "1.167Gbps" not in text["NET-01875"] or "2 个 RJ45" in text["NET-01875"] or "1.75Gbps" in text["NET-01875"]:
        raise RuntimeError("AP2000-2W 抄了 2C")
    if "1.75Gbps" not in text["NET-01876"] or "3x3" not in text["NET-01876"] or "1.167Gbps" in text["NET-01876"] or "4 个千兆" in text["NET-01876"]:
        raise RuntimeError("AP2000-3C 抄了 2C")
    if "业务槽位 2" not in text["NET-01886"] or "19.2Tbps/48Tbps" not in text["NET-01886"] or "153.6Tbps" in text["NET-01886"] or "86.4Tbps" in text["NET-01886"] or "4800W" in text["NET-01886"]:
        raise RuntimeError("DPX8000-A3 抄了 A5 或 A12")
    if "业务槽位 4" not in text["NET-01887"] or "25.6Tbps/86.4Tbps" not in text["NET-01887"] or "19.2Tbps" in text["NET-01887"] or "153.6Tbps" in text["NET-01887"] or "4800W" in text["NET-01887"]:
        raise RuntimeError("DPX8000-A5 抄了相邻型号")
    if "业务槽位 10" not in text["NET-01884"] or "38.4Tbps/153.6Tbps" not in text["NET-01884"] or "19.2Tbps" in text["NET-01884"] or "86.4Tbps" in text["NET-01884"] or "2400W" in text["NET-01884"]:
        raise RuntimeError("DPX8000-A12 抄了 A3")
    if "2 个 FE/GE 光口" not in text["NET-01891"] or "15Mpps" not in text["NET-01891"] or "150W" not in text["NET-01891"] or "4 个 FE/GE 光口" in text["NET-01891"] or "18Mpps" in text["NET-01891"]:
        raise RuntimeError("LSW2300-8GT2GP-I-PWR 抄了 4 光口")
    if "4 个 FE/GE 光口" not in text["NET-01892"] or "18Mpps" not in text["NET-01892"] or "2 个 FE/GE 光口" in text["NET-01892"] or "15Mpps" in text["NET-01892"]:
        raise RuntimeError("LSW2300-8GT4GP-I-PWR 抄了 2 光口")
    if "24 个百兆" not in text["NET-01900"] or "64Gbps" not in text["NET-01900"] or "336Gbps" in text["NET-01900"] or "48 个千兆" in text["NET-01900"]:
        raise RuntimeError("24T2GP2GC-PWR 抄了相邻列")
    if "48 个千兆" not in text["NET-01901"] or "370W" not in text["NET-01901"] or "336Gbps" in text["NET-01901"] or "64Gbps" in text["NET-01901"] or "24 个百兆" in text["NET-01901"]:
        raise RuntimeError("48GT4GP-PWR 抄了交换容量或百兆款")
    if "2 个千兆 Combo" not in text["NET-01904"] or "不支持 RPS" not in text["NET-01904"] or "336Gbps" in text["NET-01904"] or "2 个千兆光口" in text["NET-01904"]:
        raise RuntimeError("8GT2GC-PWR 抄了光口款")
    for row in WRITTEN:
        if row["rack"] is not None:
            raise RuntimeError(f"{row['model']} 不应改高度")
    counts = {}
    for row in WRITTEN + UNWRITTEN:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"系列级参数": 6, "三方": 7, "待核": 4, "仍未找到": 33}:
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
    for standard_id in SKIPPED:
        kept = one(db, standard_id)
        if not kept.spec_product_id or kept.is_archived:
            raise RuntimeError(f"{standard_id} 不是已有规格")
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
        device.switching_cap_gbps = None
        device.downlink_ports = None
        device.uplink_ports = None
    db.flush()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        template_id, original_price, old_rack = prices[row["standard_id"]]
        if device.template_id != template_id or device.original_price != original_price or float(device.rack_units or 0) != float(old_rack or 0):
            raise RuntimeError(f"{row['standard_id']} 价格或高度被改")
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
    detail, params, third_ws, pending, alias = wb["明细"], wb["参数明细"], wb["三方来源"], wb["待核"], wb["并入别名"]
    if detail.max_row != 1418 or detail.cell(1418, 2).value != "NET-01854" or detail.cell(1369, 2).value != "NET-01804" or detail.cell(1368, 2).value != "NET-01803":
        raise SystemExit("明细边界不对")
    if third_ws.max_row != 295 or pending.max_row != 154 or alias.max_row != 31 or detail.cell(440, 5).value != "写法偏差改名":
        raise SystemExit("附表边界不对")
    tail = [detail.cell(1418, col).value for col in range(1, 17)]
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
    new_ids = [detail.cell(row, 2).value for row in range(1419, 1469)]
    if detail.max_row != 1468 or detail.cell(1419, 2).value != "NET-01855" or detail.cell(1468, 2).value != "NET-01927":
        raise SystemExit(f"追加不对 {detail.max_row} {detail.cell(1419, 2).value} {detail.cell(1468, 2).value}")
    if [detail.cell(1418, col).value for col in range(1, 17)] != tail or third_added != 7 or pending_added != 4:
        raise SystemExit(f"数量不对 三方{third_added} 待核{pending_added}")
    if any(standard_id in new_ids for standard_id in SKIPPED):
        raise SystemExit("跳过的型号被追加")
    if third_ws.max_row != 302 or pending.max_row != 158 or alias.max_row != 31:
        raise SystemExit("附表行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third_ws.auto_filter.ref = f"A1:H{third_ws.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-01855 至 NET-01927 跳过已有规格的 23 条后这 50 条：完全匹配 0，系列级参数 6，三方 7，仍未找到 33，待核 4，并入别名 0。彩页冲突的交换容量和 44/48 口没有写入。")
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
