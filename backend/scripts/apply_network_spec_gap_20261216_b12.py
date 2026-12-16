"""补 NET-00866 到 NET-00915 的 50 条艾泰型号。

官网没有规格页时用三方参数页。邻近型号不混用。
"""
from __future__ import annotations

import os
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
BATCH = "网络规格补采20261216-b12"
UTT = "艾泰/UTT"
NOTE = "经销商参数页，低置信。"
DOC = "https://www.renrendoc.com/paper/239454257.html"


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def hit(standard_id, model, url, source, summary, basis, fields):
    return {"standard_id": standard_id, "model": model, "disposition": "三方", "url": url,
            "source_name": source, "summary": summary, "basis": basis, "fields": fields, "confidence": "低"}


def miss(standard_id, model, disposition, url, basis):
    return {"standard_id": standard_id, "model": model, "disposition": disposition, "url": url, "basis": basis}


HITS = [
    hit("NET-00870", "S1026PF-AI", "https://detail.zol.com.cn/1334/1333206/param.shtml", "中关村在线",
        "24 个百兆口；1 个千兆电口；1 个千兆光口",
        "ZOL 参数页型号是 S1026PF-AI。没有抄 S1026GP 的 24 个千兆口和 52Gbps，也没有抄带 H 的 S1026GPFH-AI。",
        rows(("接口", "端口描述", "24个百兆自适应RJ-45端口，1个千兆自适应RJ-45端口，1个千兆SFP光口"),
             ("接口", "端口数量", "26个"),
             ("性能", "背板带宽", "8.8Gbps"),
             ("性能", "包转发率", "6.5472Mpps"),
             ("硬件", "MAC地址表", "16K"),
             ("电源", "PoE", "1-24口供电，最大450W，单口最大30W"),
             ("硬件", "产品尺寸", "440×293×44mm"))),
    hit("NET-00873", "S1088GP", "https://detail.zol.com.cn/378/377684/param.shtml", "中关村在线",
        "8 个千兆口；内置电源 150W",
        "ZOL 参数页型号是 S1088GP。没有抄 S108GP 的直流 48V 电源。",
        rows(("接口", "端口描述", "8个10/100/1000M自适应RJ-45端口"),
             ("性能", "背板带宽", "16Gbps"),
             ("硬件", "MAC地址表", "1K"),
             ("电源", "电源", "AC 100-240V，内置电源输出150W"),
             ("硬件", "产品尺寸", "280×180×44mm"))),
    hit("NET-00875", "S108GP", "https://detail.zol.com.cn/switches/index1333169.shtml", "中关村在线",
        "8 个千兆口；PoE 最大小于 96W",
        "ZOL 产品页型号是 S108GP，电源是 DC 48V。没有抄 S1088GP 的 150W 内置电源。",
        rows(("接口", "端口描述", "8个10/100/1000M自协商RJ45口"),
             ("接口", "端口数量", "8个"),
             ("性能", "背板带宽", "16Gbps"),
             ("性能", "包转发率", "11.904Mpps"),
             ("硬件", "MAC地址表", "4K"),
             ("电源", "电源", "DC 48V 2A，PoE最大输出功耗小于96W"),
             ("硬件", "产品尺寸", "220×125×27mm"))),
    hit("NET-00877", "S125P", "https://detail.zol.com.cn/1344/1343697/param.shtml", "中关村在线",
        "24 个百兆口；PoE 交换机",
        "ZOL 参数页型号是 S125P。标准格写了 802.11，和交换机不符，不采用。",
        rows(("接口", "端口数量", "24个"),
             ("性能", "传输速率", "10/100Mbps"),
             ("硬件", "产品类型", "POE交换机"),
             ("硬件", "产品重量", "2.2kg"))),
    hit("NET-00880", "S3326GP", "https://detail.zol.com.cn/1334/1333188/param.shtml", "中关村在线",
        "24 个千兆电口；4 个千兆 SFP",
        "ZOL 参数页型号是 S3326GP。PoE 写的是 24 口 af 或 12 口 at，不写成同时满配。",
        rows(("接口", "端口描述", "24个10/100/1000M自适应RJ-45端口，4个1000Mbps SFP接口，另有1个RJ-45 Console口"),
             ("性能", "背板带宽", "56Gbps"),
             ("性能", "包转发率", "41.66Mpps"),
             ("硬件", "MAC地址表", "8K"),
             ("电源", "PoE", "24口af（15.4W）或12口at（30W），PoE最大输出370W"),
             ("硬件", "产品尺寸", "440×330×44mm"),
             ("硬件", "包缓存", "4.1Mbit"))),
    hit("NET-00881", "S4024", "https://detail.zol.com.cn/358/357689/param.shtml", "中关村在线",
        "24 个百兆口；背板 4.8Gbps",
        "ZOL 参数页型号是 S4024。页面没写 U。",
        rows(("接口", "端口描述", "24个10/100M自适应RJ-45接口"),
             ("接口", "端口数量", "24个"),
             ("性能", "背板带宽", "4.8Gbps"),
             ("硬件", "MAC地址表", "8K"),
             ("电源", "电源功率", "10W"),
             ("硬件", "产品尺寸", "440×184×44mm"))),
    hit("NET-00882", "S7026F", "http://detail.zol.com.cn/switches/index357695.shtml", "中关村在线",
        "24 个千兆光口；4 个复用电口；2 个万兆口",
        "ZOL 产品页型号是 S7026F。4 个电口写的是复用，不另加成 28 个独立业务口之外的口。",
        rows(("接口", "端口描述", "24个1000Base-X SFP光口，4个1000M RJ-45复用端口，2个万兆SFP+光口"),
             ("接口", "端口数量", "28个"),
             ("接口", "控制端口", "1个Console口"),
             ("性能", "背板带宽", "88Gbps"))),
    hit("NET-00884", "S7328F", "https://product.pconline.com.cn/switch/utt/546955_detail.html", "太平洋产品报价",
        "24 个千兆光口；4 个 Combo；2 个万兆口",
        "太平洋详情页型号是 S7328F。扩展卡槽是可选，不写成已安装端口。没有抄 S7026F 的 88Gbps。",
        rows(("接口", "接口类型", "24个千兆SFP，4个千兆Combo，2个固定万兆口；背板另有1个扩展卡槽"),
             ("性能", "背板带宽", "128Gbps"),
             ("性能", "包转发率", "96Mpps"),
             ("电源", "最大功率", "100W"),
             ("硬件", "外形尺寸", "440mm×230mm×44mm"))),
    hit("NET-00886", "SF105", "https://detail.zol.com.cn/1344/1343688/param.shtml", "中关村在线",
        "5 个百兆口；背板 1.0Gbps",
        "ZOL 参数页型号是 SF105。包转发率按页面原文 0.7Mbps 记录。没有抄 SF108 的 8 口。",
        rows(("接口", "端口数量", "5个"),
             ("性能", "传输速率", "10/100Mbps"),
             ("性能", "背板带宽", "1.0Gbps"),
             ("性能", "包转发率", "页面写0.7Mbps"),
             ("硬件", "MAC地址表", "1K"),
             ("硬件", "缓存", "448Kbits"),
             ("硬件", "产品尺寸", "110×75×23mm"))),
    hit("NET-00887", "SF108", "https://detail.zol.com.cn/1344/1343684/param.shtml", "中关村在线",
        "8 个百兆口",
        "ZOL 参数页型号是 SF108。没有抄 SF105 的 5 口，也没有抄 SF108L 的尺寸。",
        rows(("接口", "端口数量", "8个"),
             ("性能", "传输速率", "10/100Mbps"),
             ("硬件", "MAC地址表", "1k"),
             ("硬件", "缓存", "448Kbits"),
             ("硬件", "产品尺寸", "110×75×23mm"),
             ("硬件", "产品重量", "1.5kg"))),
    hit("NET-00888", "SF108L", "https://detail.zol.com.cn/1344/1343641/param.shtml", "中关村在线",
        "8 个百兆口",
        "ZOL 参数页型号是 SF108L。尺寸和 SF108 不同，没有混用。",
        rows(("接口", "端口数量", "8个"),
             ("性能", "传输速率", "10/100Mbps"),
             ("硬件", "产品尺寸", "124×59×21mm"))),
    hit("NET-00890", "SF124", "http://detail.zol.com.cn/switches/index266378.shtml", "中关村在线",
        "24 个百兆口；背板 4.8Gbps",
        "ZOL 产品页型号是 SF124。",
        rows(("接口", "端口描述", "24个10/100Mbps自适应RJ-45端口"),
             ("接口", "端口数量", "24个"),
             ("性能", "背板带宽", "4.8Gbps"),
             ("硬件", "MAC地址表", "8K"),
             ("电源", "电源功率", "最大9W"),
             ("硬件", "产品尺寸", "283×178×44mm"))),
    hit("NET-00894", "SG1016", "https://detail.zol.com.cn/1334/1333177/param.shtml", "中关村在线",
        "16 个千兆口；背板 32Gbps",
        "ZOL 参数页型号是 SG1016。",
        rows(("接口", "端口描述", "16个10/100M/1000M自适应RJ-45端口"),
             ("接口", "端口数量", "16个"),
             ("性能", "背板带宽", "32Gbps"),
             ("硬件", "MAC地址表", "8K"),
             ("电源", "电源功率", "最大12W"),
             ("硬件", "产品尺寸", "440×178×44mm"))),
    hit("NET-00895", "SG1224", "https://detail.zol.com.cn/142/141341/param.shtml", "中关村在线",
        "24 个千兆电口；背板 48Gbps",
        "ZOL 参数页型号是 SG1224，没有光口。没有抄 SG1224F。",
        rows(("接口", "端口描述", "24个10/100/1000M自适应RJ-45端口"),
             ("接口", "端口数量", "24个"),
             ("性能", "背板带宽", "48Gbps"),
             ("性能", "包转发率", "36Mpps"),
             ("硬件", "MAC地址表", "8K"),
             ("电源", "电源功率", "最大20W"),
             ("硬件", "产品尺寸", "440×230×44mm"))),
    hit("NET-00898", "SG2124F", "https://detail.zol.com.cn/switches/index236249.shtml", "中关村在线",
        "24 个千兆电口；2 个复用 SFP",
        "ZOL 产品页型号是 SG2124F。2 个 SFP 写的是复用。没有抄 SG2126F。",
        rows(("接口", "端口描述", "24个10/100/1000Mbps自协商以太网端口，2个复用1000Mbps SFP光纤接口"),
             ("接口", "端口数量", "26个"),
             ("性能", "背板带宽", "48Gbps"),
             ("性能", "包转发率", "36Mpps"),
             ("硬件", "MAC地址表", "8K"))),
    hit("NET-00899", "SG2126F", "https://detail.zol.com.cn/switches/index1343637.shtml", "中关村在线",
        "页面只写了 24 个千兆电口",
        "ZOL 产品页型号是 SG2126F，端口数量和网络标准格都只写 24 个千兆电口，没有光口描述。不按型号里的 26 补口。",
        rows(("接口", "端口数量", "24个"),
             ("接口", "端口描述", "页面网络标准格写24个10/100/1000M自适应RJ45端口"),
             ("硬件", "MAC地址表", "8k"),
             ("硬件", "缓存", "4.1Mbit"),
             ("硬件", "产品尺寸", "440×208×44mm"),
             ("硬件", "产品重量", "3.6kg"))),
    hit("NET-00903", "SL110V", "https://detail.zol.com.cn/switches/index1343617.shtml", "中关村在线",
        "8 个百兆口；带 VLAN 拨动开关",
        "ZOL 产品页型号是 SL110V。8 个百兆口写在网络标准格里，按原文记录。",
        rows(("接口", "端口", "8个10/100M自适应RJ-45端口"),
             ("性能", "传输速率", "10/100Mbps"),
             ("硬件", "VLAN", "物理一键VLAN拨动开关"),
             ("硬件", "产品尺寸", "220×135×30mm"),
             ("硬件", "产品重量", "1.5kg"))),
    hit("NET-00904", "SL1126", "https://detail.zol.com.cn/switches/index141339.shtml", "中关村在线",
        "26 个口；背板 8.8Gbps",
        "ZOL 产品页型号是 SL1126。页面没有拆开电口和光口，不补上联口数量。",
        rows(("接口", "端口数量", "26"),
             ("性能", "传输速率", "10/100/1000Mbps"),
             ("性能", "背板带宽", "8.8Gbps"),
             ("硬件", "MAC地址表", "8K"))),
    hit("NET-00907", "ST3628F", DOC, "人人文库",
        "24 个千兆 SFP；4 个 Combo；2 个万兆口",
        "人人文库产品线介绍里 ST3628F 概述单独写了端口和 88Gbps。后面另一段 8 口 PoE 没有型号，不抄进来。",
        rows(("接口", "端口", "24个千兆SFP光口，4个千兆RJ-45接口（Combo口），2个万兆光口"),
             ("性能", "背板带宽", "88Gbps"),
             ("硬件", "包缓存", "32Mbps"))),
    hit("NET-00908", "WA1700N", "https://detail.zol.com.cn/wireless_adapter/index1166108.shtml", "中关村在线",
        "最高 300Mbps；2 个百兆口",
        "ZOL 和太平洋都写 2 个百兆口、最高 300Mbps。天线增益两边不一致，按两边原文留下。",
        rows(("接口", "网络接口", "2×10/100M Base-T RJ-45"),
             ("性能", "最高传输速率", "300Mbps"),
             ("无线", "频率范围", "2.4GHz"),
             ("无线", "天线", "ZOL写2根内置3dBi；太平洋列表写内置2根5dBi"),
             ("电源", "供电方式", "DC 12V 1A"))),
    hit("NET-00910", "WA2000N", DOC, "人人文库",
        "最高 300Mbps；1 个千兆口；2 根 5dBi",
        "人人文库对比表单独一行是 WA2000N：吸顶、1 个千兆口、2 根 5dBi。没有抄 WA1900N。",
        rows(("接口", "端口", "LAN 1个1000M"),
             ("性能", "无线传输速率", "300Mbps"),
             ("无线", "天线", "2根内置5dBi定向天线"),
             ("电源", "供电", "PoE供电和DC供电"),
             ("硬件", "部署", "吸顶式"))),
    hit("NET-00911", "WA2500N", "https://product.pconline.com.cn/ap/utt/600894_detail.html", "太平洋产品报价",
        "最高 750Mbps；双频；3 根天线",
        "太平洋详情页型号是 WA2500N。主要参数格还写了 2 个 LAN 和 3dBi，同时传输标准只列到 802.11n，按原文留下。",
        rows(("性能", "无线速率", "750Mbps"),
             ("无线", "工作频段", "双频(2.4GHz,5GHz)"),
             ("无线", "天线数量", "3"),
             ("电源", "PoE供电", "支持PoE供电"),
             ("接口", "主要参数", "页面写2个LAN口、天线不可拆、增益3dBi，传输标准只列IEEE 802.11b/g/n"))),
    hit("NET-00912", "WA2520N", "https://detail.zol.com.cn/wireless_adapter/index1109545.shtml", "中关村在线",
        "最高 750Mbps；2 个百兆口",
        "ZOL 产品页型号是 WA2520N。没有抄 WA2500N 的 3 根天线。",
        rows(("接口", "网络接口", "2个10/100M自适应RJ-45接口"),
             ("性能", "最高传输速率", "750Mbps"),
             ("无线", "频率范围", "双频（2.4GHz，5GHz）"),
             ("无线", "天线", "2个内置天线，3dBi，不可拆"),
             ("电源", "电源功率", "DC 12V，1.5A"),
             ("硬件", "产品尺寸", "195×175×46mm(含底座)"))),
    hit("NET-00914", "WX100", DOC, "人人文库",
        "1 个千兆 WAN；4 个千兆 LAN；管控 64 个 AP",
        "人人文库对比表型号是 WX100，不是 WX100S。尺寸写 11 英寸，没有写 U。",
        rows(("接口", "接口", "1个千兆WAN口，4个千兆LAN口，1个外置USB口"),
             ("硬件", "尺寸", "11英寸"),
             ("性能", "管控AP数", "64个"),
             ("性能", "带机量", "80到120台"))),
]

MISSES = [
    miss("NET-00866", "S1018P", "仍未找到", "https://product.chinabyte.com/switchboard/utt/", "比特网只有报价，没有端口和性能。ZOL、太平洋没有该型号参数页。"),
    miss("NET-00867", "S1018PF-AI", "仍未找到", "https://product.chinabyte.com/switchboard/utt/", "只有报价。不把 S1018GPF-AI 的 16 个千兆 PoE 口抄过来。"),
    miss("NET-00868", "S1026GPF-AI", "待核", "https://uttat.com/sys-pd/21.html", "查到的规格页型号是 S1026GPFH-AI，多了 H。不抄 24 个千兆口和 256Gbps。"),
    miss("NET-00869", "S1026P", "仍未找到", "https://detail.zol.com.cn/switches/", "ZOL 有 S1026PF-AI 和 S1026GP，没有 S1026P。"),
    miss("NET-00871", "S106GP", "待核", "https://detail.zol.com.cn/switches/index1333166.shtml", "同一页端口数量写 6 个，端口描述只写 5 个千兆口。不选其中一个。"),
    miss("NET-00872", "S1084P", "仍未找到", "https://detail.zol.com.cn/switches/", "ZOL 和太平洋没有 S1084P 参数页。"),
    miss("NET-00874", "S1088P", "仍未找到", "https://detail.zol.com.cn/378/377684/param.shtml", "查到的是 S1088GP，不是 S1088P。"),
    miss("NET-00876", "S1098P", "仍未找到", "https://detail.zol.com.cn/switches/", "没有 S1098P 参数页。"),
    miss("NET-00878", "S1588GP", "仍未找到", "https://detail.zol.com.cn/switches/", "没有 S1588GP 参数页。"),
    miss("NET-00879", "S1624P", "仍未找到", "https://detail.zol.com.cn/switches/", "没有 S1624P 参数页。"),
    miss("NET-00883", "S7128F", "仍未找到", DOC, "产品线介绍只把 S7128F 列在万兆管理型名单里，没有单独参数。"),
    miss("NET-00885", "S908P-24V", "仍未找到", "https://detail.zol.com.cn/switches/", "没有 S908P-24V 参数页。"),
    miss("NET-00889", "SF116", "仍未找到", DOC, "产品线介绍只列了型号名，没有 SF116 的端口表。"),
    miss("NET-00891", "SF1016", "仍未找到", DOC, "产品线介绍只列了型号名，没有 SF1016 的端口表。"),
    miss("NET-00892", "SF1024", "仍未找到", DOC, "产品线介绍只列了型号名。不抄 SF124 的 24 口。"),
    miss("NET-00893", "SG108V", "仍未找到", "https://detail.zol.com.cn/switches/", "没有 SG108V 参数页。"),
    miss("NET-00896", "SG1224F", "仍未找到", "https://detail.zol.com.cn/142/141341/param.shtml", "查到的是 SG1224，不是 SG1224F。"),
    miss("NET-00897", "SG2024TF", "仍未找到", DOC, "只出现在型号名单，没有单独参数。"),
    miss("NET-00900", "SG3124R", "仍未找到", DOC, "只出现在型号名单，没有单独参数。"),
    miss("NET-00901", "SG3126F", "仍未找到", "https://detail.zol.com.cn/switches/", "没有 SG3126F 参数页。不抄 SG2126F。"),
    miss("NET-00902", "SG3224F", "仍未找到", DOC, "只出现在型号名单，没有单独参数。"),
    miss("NET-00905", "SL1628F", "仍未找到", "https://detail.zol.com.cn/switches/", "没有 SL1628F 参数页。"),
    miss("NET-00906", "ST3528F", "仍未找到", DOC, "产品线介绍写了 ST3628F，没有 ST3528F 的端口。"),
    miss("NET-00909", "WA1900N", "待核", "https://detail.zol.com.cn/wireless_adapter/index1166096.shtml", "ZOL 写 2 个百兆口和 3dBi，太平洋列表写 1 个千兆口和 2 根 5dBi。不选其中一个。"),
    miss("NET-00913", "WA2530N", "待核", "https://detail.zol.com.cn/switches/index1343710.shtml", "ZOL 把它放在交换机分类，只写了尺寸和塑料机身，没有无线参数，也没有端口。不把邻近 AP 的参数抄过来。"),
    miss("NET-00915", "WX100S", "仍未找到", DOC, "对比表只有 WX100 和 WX2000，没有 WX100S。"),
]


def blob(fields) -> str:
    return "\n".join(value for _, _, value in fields)


def check_lists() -> None:
    ids = [row["standard_id"] for row in HITS + MISSES]
    expect = [f"NET-{num:05d}" for num in range(866, 916)]
    if sorted(ids, key=lambda sid: int(sid.split("-")[1])) != expect:
        raise RuntimeError("不是 866 到 915")
    text = {row["standard_id"]: blob(row["fields"]) for row in HITS}
    if "52Gbps" in text["NET-00870"] or "256Gbps" in text["NET-00870"] or "24个10/100/1000" in text["NET-00870"]:
        raise RuntimeError("S1026PF-AI 抄了别的 26 口")
    if "48V" in text["NET-00873"] or "150W" in text["NET-00875"]:
        raise RuntimeError("S108 电源混了")
    if "88Gbps" in text["NET-00884"] or "128Gbps" in text["NET-00882"]:
        raise RuntimeError("光交换机吞吐混了")
    if "5个" in text["NET-00887"]:
        raise RuntimeError("SF108 抄了 SF105")
    if "光口" in text["NET-00895"]:
        raise RuntimeError("SG1224 抄了带 F 的型号")
    if any(row["model"] == "WX100S" and row["disposition"] == "三方" for row in HITS):
        raise RuntimeError("WX100S 不应写入")
    counts = {}
    for row in HITS + MISSES:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"三方": 24, "待核": 4, "仍未找到": 22}:
        raise RuntimeError(counts)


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
    prices = {}
    for row in HITS + MISSES:
        device = one(db, row["standard_id"])
        if device.model != row["model"] or device.manufacturer != UTT or device.spec_product_id or device.is_archived:
            raise RuntimeError(f"{row['standard_id']} 不能写")
        prices[row["standard_id"]] = (device.template_id, device.original_price, device.rack_units)
    kept = one(db, "NET-00865")
    before = (kept.spec_product_id, kept.model, kept.original_price)
    dump_database()
    for row in HITS:
        device = one(db, row["standard_id"])
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=device.manufacturer, series=device.series, model=device.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["source_name"], page_url=row["url"], collect_date="2026-12-16",
            channel_type="三方", channel_note=NOTE, remark=row["basis"],
        )
        db.add(spec)
        db.flush()
        for index, (section, name, value) in enumerate(row["fields"]):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        device.spec_product_id = spec.id
        device.spec_match_method = "三方页面/型号精确匹配"
        device.source_level = "C"
        device.source_url = row["url"]
        device.spec_summary = row["summary"]
        device.switching_cap_gbps = None
        device.downlink_ports = None
        device.uplink_ports = None
    db.flush()
    for row in HITS:
        device = one(db, row["standard_id"])
        template_id, original_price, rack = prices[row["standard_id"]]
        if (device.template_id, device.original_price, device.rack_units, device.model) != (template_id, original_price, rack, row["model"]):
            raise RuntimeError(f"{row['standard_id']} 价格或高度被改")
    for row in MISSES:
        device = one(db, row["standard_id"])
        if device.spec_product_id:
            raise RuntimeError(row["standard_id"])
    again = one(db, "NET-00865")
    if (again.spec_product_id, again.model, again.original_price) != before:
        raise RuntimeError("上一批被改了")
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col, value)
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, third, pending = wb["明细"], wb["参数明细"], wb["三方来源"], wb["待核"]
    if detail.max_row != 618 or detail.cell(618, 2).value != "NET-00865" or detail.cell(618, 5).value != "三方":
        raise SystemExit("明细边界不对")
    existing = {detail.cell(row, 2).value for row in range(2, detail.max_row + 1)}
    third_before, pending_before = third.max_row, pending.max_row
    pending_added = 0
    for row in sorted(HITS + MISSES, key=lambda item: int(item["standard_id"].split("-")[1])):
        if row["standard_id"] in existing:
            raise SystemExit(row["standard_id"])
        written = row["disposition"] == "三方"
        excel_row = detail.max_row + 1
        values = ["网络", row["standard_id"], UTT, row["model"], row["disposition"], row["model"], "",
                  row.get("url"), None, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
                  "低" if written else None, "三方" if written else None, row.get("source_name"),
                  None if written else row["basis"]]
        for col, value in enumerate(values, 1):
            _put(detail, excel_row, col, value)
        if written:
            for section, name, value in row["fields"]:
                excel_row = params.max_row + 1
                for col, cell in enumerate(["网络", row["standard_id"], UTT, row["model"], "三方", section, name, value], 1):
                    _put(params, excel_row, col, cell)
            excel_row = third.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], UTT, row["model"], row["source_name"], row["url"], "低", row["basis"]], 1):
                _put(third, excel_row, col, cell)
        elif row["disposition"] == "待核":
            pending_added += 1
            excel_row = pending.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], UTT, row["model"], row.get("url"), row["basis"]], 1):
                _put(pending, excel_row, col, cell)
    if detail.max_row != 668 or detail.cell(619, 2).value != "NET-00866" or detail.cell(668, 2).value != "NET-00915":
        raise SystemExit(f"追加不对 {detail.max_row}")
    if detail.cell(618, 5).value != "三方" or pending_added != 4 or third.max_row != third_before + 24 or pending.max_row != pending_before + 4:
        raise SystemExit("附表或前序行不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third.auto_filter.ref = f"A1:H{third.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-00866 至 NET-00915 共 50 条：三方 24，仍未找到 22，待核 4，完全匹配 0，系列级参数 0，并入别名 0。S1026PF-AI 没有抄千兆或带 H 的型号，WX100S 没有抄 WX100。")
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
