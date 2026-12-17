"""追加这 50 条。已写入的规格、空号和待核行不改。"""
from __future__ import annotations

import os
import shutil
import subprocess
import urllib.request
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import SessionLocal, engine
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct
from app.models.network_pricing import NetworkDevice

ROOT = Path(__file__).resolve().parents[2]
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_网络_20261215.xlsx"
MAIN_PDF = Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs")
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
BATCH = "网络规格补采20261217-b109"
START = 5319
DCN = "神州数码/DCN"
CEN = "盛科/Centec"
BIL = "盛永达/Billion"
SHI = "仕/SHI"
ZOL = "中关村在线"
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"
PDFS = {
    "network/tenda-tef1016d-datasheet.pdf": "https://static.tenda.com.cn/tdeweb/download/TEF1016D/TEF1016D%20Datasheet.pdf",
    "network/tenda-tef1024d-datasheet.pdf": "https://static.tenda.com.cn/tdeweb/download/TEF1024D/TEF1024D%20Datasheet.pdf",
    "network/tenda-tef1026f-datasheet.pdf": "https://static.tenda.com.cn/tdeweb/download/TEF1026F/TEF1026F_Datasheet.pdf",
    "network/tenda-tef1105p-4-38w-datasheet.pdf": "https://static.tenda.com.cn/tdeweb/download/TEF1105P-4-38W/TEF1105P-4-38W%20Datasheet.pdf",
    "network/tenda-tef1109dt-datasheet.pdf": "https://static.tenda.com.cn/tdeweb/download/TEF1109DT/TEF1109DT_Datasheet.pdf",
    "network/tenda-tef1109p-8-102w-datasheet.pdf": "https://static.tenda.com.cn/tdeweb/download/TEF1109P-8-102W/TEF1109P-8-102W_Datasheet.pdf",
    "network/tenda-tef1109p-8-63w-datasheet.pdf": "https://static.tenda.com.cn/tdeweb/download/TEF1109P-8-63W/TEF1109P-8-63W%20Datasheet.pdf",
    "network/tenda-teg1008d-datasheet.pdf": "https://static.tenda.com.cn/tdeweb/download/TEG1008D/TEG1008D%20Datasheet.pdf",
    "network/tenda-teg1116p-16-150w-datasheet.pdf": "https://static.tenda.com.cn/tdeweb/download/TEG1116P-16-150W/TEG1116P-16-150W_Datasheet.pdf",
    "network/tenda-teg1124p-24-250w-datasheet.pdf": "https://static.tenda.com.cn/tdeweb/download/TEG1124P-24-250W/TEG1124P-24-250W_Datasheet.pdf",
}
FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 47155))
)
GAPS = list(range(46555, 46572)) + [46578, 46822, 46839, 46893, 46968, 46969]
HELD = (
    "NET-04268", "NET-04610", "NET-04614", "NET-04649", "NET-04654", "NET-04655",
    "NET-04829", "NET-04844", "NET-04946", "NET-04963", "NET-05192", "NET-05197",
    "NET-05293", "NET-05317", "NET-05343", "NET-05344", "NET-05354", "NET-05466",
    "NET-05474", "NET-05547", "NET-05659", "NET-05734", "NET-05792", "NET-05824",
    "NET-05859", "NET-05958", "NET-05974", "NET-06002", "NET-06061", "NET-06097",
    "NET-06100", "NET-06101", "NET-06148", "NET-06149", "NET-06230", "NET-06231",
    "NET-06251", "NET-06255", "NET-06274", "NET-06278", "NET-06279", "NET-06280",
    "NET-06281", "NET-06286", "NET-06344", "NET-06349", "NET-06432", "NET-06433",
    "NET-06459", "NET-06511", "NET-06549", "NET-06569", "NET-06675",
    "NET-06761", "NET-06765", "NET-06769", "NET-06773", "NET-06777",
    "NET-06838", "NET-06870", "NET-06973", "NET-06977", "NET-06978",
    "NET-07109", "NET-07111", "NET-07112", "NET-07187", "NET-07189", "NET-08081", "NET-08542",
)
NE = ("NET-04754", "NET-04755", "NET-04756", "NET-04757")


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def exact(standard_id, model, url, summary, basis, fields, brand, site, pdf=None):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "完全匹配",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": pdf,
        "level": "A", "channel": "官网", "method": "官网文档/型号精确匹配",
        "note": "只抄标题正好是这一款的那一列或订货行。", "confidence": "高",
        "source_kind": "官网", "source_name": site, "site": site,
    }


def third(standard_id, model, url, summary, basis, fields, brand=DCN, source=ZOL):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "三方",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": None,
        "level": "C", "channel": "三方", "method": "三方参数页/型号精确匹配",
        "note": "标题与型号一致，低置信度。", "confidence": "低",
        "source_kind": "三方", "source_name": source, "site": source,
    }


def miss(standard_id, model, url, basis, brand=DCN):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "仍未找到",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def review(standard_id, model, url, basis, brand=DCN):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "待核",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def gone(standard_id, model, extra, brand=DCN, who="神州数码官网检索"):
    basis = (
        f"{who}没有打开 {model} 的规格页。没有互抄，括号、版本号、空格和后缀没有去掉，也没有从型号里的数字猜口数。{extra}"
        + MISS
    )
    return miss(standard_id, model, zol(model), basis, brand)


ROWS = [
    review("NET-08575", "TEF1008P", "https://detail.zol.com.cn/393/392391/param.shtml",
           "中关村参数页标题是腾达TEF1008P。端口数量是8个，描述是4个10/100供电口和4个10/100数据口。网络标准里有IEEE 802.3z和IEEE 802.3ab。同一页百兆口和千兆标准对不上，整条待核，没有写入。",
           "腾达/Tenda"),
    gone("NET-08576", "TEF1016", "没有抄TEF1016D或TEF1024。", "腾达/Tenda", "腾达官网检索"),
    exact("NET-08577", "TEF1016D", "https://static.tenda.com.cn/tdeweb/download/TEF1016D/TEF1016D%20Datasheet.pdf",
          "16*10/100M auto-negotiation RJ45 ports (Auto MDI/MDIX)",
          "腾达数据表规格表型号栏是TEF1016D。这一列是16个10/100M自适应口，交换容量是3.2Gbps。封面把TEF1016D和TEF1024D写在一起，交换容量按这一列写入，没有把封面的最高4.8Gbps写给这一款。10/100没有加成。通用线速没有写成整机吞吐。44毫米没有写成U。没有抄TEF1024D，也没有抄S16。",
          [("接口", "端口", "16*10/100M auto-negotiation RJ45 ports (Auto MDI/MDIX)"), ("性能", "交换容量", "3.2Gbps")],
          "腾达/Tenda", "Tenda", "network/tenda-tef1016d-datasheet.pdf"),
    gone("NET-08578", "TEF1024", "没有抄TEF1024D或TEF1016。", "腾达/Tenda", "腾达官网检索"),
    exact("NET-08579", "TEF1024D", "https://static.tenda.com.cn/tdeweb/download/TEF1024D/TEF1024D%20Datasheet.pdf",
          "24*10/100M auto-negotiation RJ45 ports (Auto MDI/MDIX)",
          "腾达数据表规格表型号栏是TEF1024D。这一列是24个10/100M自适应口，交换容量是4.8Gbps。封面把两款写在一起，数字按这一列写入。10/100没有加成。通用线速没有写成整机吞吐。44毫米没有写成U。没有抄TEF1016D。",
          [("接口", "端口", "24*10/100M auto-negotiation RJ45 ports (Auto MDI/MDIX)"), ("性能", "交换容量", "4.8Gbps")],
          "腾达/Tenda", "Tenda", "network/tenda-tef1024d-datasheet.pdf"),
    exact("NET-08580", "TEF1026F", "https://static.tenda.com.cn/tdeweb/download/TEF1026F/TEF1026F_Datasheet.pdf",
          "24*10/100M and 2*10/100/1000M auto-negotiation RJ45 ports (Auto MDI/MDIX)；2*1000M SFP solts (Combo)",
          "腾达TEF1026F数据表型号栏是TEF1026F。接口是24个10/100和2个10/100/1000电口，2个千兆SFP写明Combo，没有另算成固定口。交换容量8.8Gbps。功耗最大12W。通用线速没有写成整机吞吐。44毫米没有写成U。没有抄TEF1126P-24-250W。",
          [("接口", "端口", "24*10/100M and 2*10/100/1000M auto-negotiation RJ45 ports (Auto MDI/MDIX)；2*1000M SFP solts (Combo)"), ("性能", "交换容量", "8.8Gbps"), ("电源", "设备功耗", "Maximum : 12W(220V)")],
          "腾达/Tenda", "Tenda", "network/tenda-tef1026f-datasheet.pdf"),
    gone("NET-08581", "TEF1105P", "没有抄38W或63W款。", "腾达/Tenda", "腾达官网检索"),
    exact("NET-08582", "TEF1105P-4-38W", "https://static.tenda.com.cn/tdeweb/download/TEF1105P-4-38W/TEF1105P-4-38W%20Datasheet.pdf",
          "4 10/100Mbps RJ45 Ports(Data/PoE)；1 10/100Mbps RJ45 Ports(Data)",
          "腾达数据表型号栏是TEF1105P-4-38W。接口是4个10/100 PoE和1个10/100。交换容量1Gbps。PoE供电写35W，满配功耗小于38W。适配器输出没有另写成整机功耗。38W留在型号里，没有并进TEF1105P或63W款。10/100没有加成。",
          [("接口", "端口", "4 10/100Mbps RJ45 Ports(Data/PoE)；1 10/100Mbps RJ45 Ports(Data)"), ("性能", "交换容量", "1Gbps"), ("电源", "PoE功率", "35W"), ("电源", "设备功耗", "<38W")],
          "腾达/Tenda", "Tenda", "network/tenda-tef1105p-4-38w-datasheet.pdf"),
    review("NET-08583", "TEF1105P-4-63W", "https://static.tenda.com.cn/tdeweb/download/TEF1105P-4-63W/TEF1105P-4-63W%20Datasheet.pdf",
           "数据表型号栏是TEF1105P-4-63W。正文写Ports 1-8，规格表和要点写Ports 1-4。PoE一处写58W，规格表写57.8W。同一页口数和功耗对不上，整条待核，没有写入。没有抄38W款。",
           "腾达/Tenda"),
    review("NET-08584", "TEF1106P-4-63W", "https://static.tenda.com.cn/tdeweb/download/TEF1106P-4-63W/TEF1106P-4-63W_Datasheet.pdf",
           "数据表标题是TEF1106P-4-63W。要点写PoE最大58W，规格表写整机输出63W。同一页功耗对不上，整条待核，没有写入。",
           "腾达/Tenda"),
    third("NET-08585", "TEF1108P", "https://detail.zol.com.cn/1142/1141445/param.shtml",
          "8个10/100BASE-TX 以太网端口(PoE)",
          "中关村参数页标题是腾达TEF1108P。端口数量8个，端口描述是8个10/100BASE-TX以太网端口(PoE)，数量和描述一致。背板带宽1.6Gbps。电源功率栏分开写了整机功耗小于150W和PoE最大输出123.2W。包转发率写成1.29Mbps，没有当成整机吞吐。10/100没有加成。35毫米没有写成U。没有抄TEF1109P。",
          [("接口", "端口", "8个10/100BASE-TX 以太网端口(PoE)"), ("性能", "背板带宽", "1.6Gbps"), ("电源", "设备功耗", "<150W"), ("电源", "PoE功率", "123.2W")],
          "腾达/Tenda"),
    exact("NET-08587", "TEF1109DT", "https://static.tenda.com.cn/tdeweb/download/TEF1109DT/TEF1109DT_Datasheet.pdf",
          "8 * 10/100 Mbps RJ45 port；1 * 10/100/1000 Mbps uplink port",
          "腾达数据表型号栏是TEF1109DT。8个10/100和1个千兆上联。交换容量3.6Gbps。功耗最大5W。适配器电压没有当成整机功耗。通用线速没有写成整机吞吐。毫米没有写成U。没有抄TEF1109P。",
          [("接口", "端口", "8 * 10/100 Mbps RJ45 port；1 * 10/100/1000 Mbps uplink port"), ("性能", "交换容量", "3.6 Gbps"), ("电源", "设备功耗", "Max: 5 W")],
          "腾达/Tenda", "Tenda", "network/tenda-tef1109dt-datasheet.pdf"),
    review("NET-08588", "TEF1109P", "https://detail.zol.com.cn/1142/1141438/param.shtml",
           "中关村参数页标题是腾达TEF1109P。端口数量9个，描述是8个10/100供电口和1个10/100上联。其它参数里单口供电写到40W，同一段又写802.3at是30W。同一页功耗对不上，整条待核，没有写入。没有抄TEF1109DT或带瓦数的型号。",
           "腾达/Tenda"),
    exact("NET-08589", "TEF1109P-8-102W", "https://static.tenda.com.cn/tdeweb/download/TEF1109P-8-102W/TEF1109P-8-102W_Datasheet.pdf",
          "8 10/100Base-T ports(Data/Power)；1 10/100Base-T ports(Data)",
          "腾达数据表型号栏是TEF1109P-8-102W。8个10/100 PoE和1个10/100。交换容量1.8Gbps，是这一份数据表自己写的。功耗栏写的是PoE最大92W，没有当成整机功耗，也没有把型号里的102W写成整机功耗。10/100没有加成。没有抄TEF1109P-8-63W，也没有抄TEF1109D。",
          [("接口", "端口", "8 10/100Base-T ports(Data/Power)；1 10/100Base-T ports(Data)"), ("性能", "交换容量", "1.8 Gbps"), ("电源", "PoE功率", "92W")],
          "腾达/Tenda", "Tenda", "network/tenda-tef1109p-8-102w-datasheet.pdf"),
    exact("NET-08590", "TEF1109P-8-63W", "https://static.tenda.com.cn/tdeweb/download/TEF1109P-8-63W/TEF1109P-8-63W%20Datasheet.pdf",
          "8个10/100Base-TX RJ45 Ports(Data/Power)；1个10/100Base-TX RJ45 Port(Data)",
          "腾达数据表型号栏是TEF1109P-8-63W。8个10/100 PoE和1个10/100。交换容量1.8 Gbit/s。PoE最大58W。满配小于63W写在PoE供电栏，没有当成整机功耗。没有抄102W款。10/100没有加成。",
          [("接口", "端口", "8个10/100Base-TX RJ45 Ports(Data/Power)；1个10/100Base-TX RJ45 Port(Data)"), ("性能", "交换容量", "1.8 Gbit/s"), ("电源", "PoE功率", "58W")],
          "腾达/Tenda", "Tenda", "network/tenda-tef1109p-8-63w-datasheet.pdf"),
    review("NET-08591", "TEF1110P-8-102W", "https://static.tenda.com.cn/tdeweb/download/TEF1110P-8-102W/TEF1110P-8-102W%20Datasheet.pdf",
           "数据表型号栏是TEF1110P-8-102W。要点写单口PoE最高30.8W，规格表写单口最大30W。同一页功耗对不上，整条待核，没有写入。",
           "腾达/Tenda"),
    review("NET-08592", "TEF1110P-8-63W", "https://static.tenda.com.cn/tdeweb/download/TEF1110P-8-63W/TEF1110P-8-63W_Datasheet.pdf",
           "数据表标题是TEF1110P-8-63W。要点写背板2Gbps，规格表写1.6Gbps。要点写PoE最大58W，规格表写整机输出63W。同一页容量和功耗对不上，整条待核，没有写入。",
           "腾达/Tenda"),
    review("NET-08593", "TEF1118P-16-150W", "https://static.tenda.com.cn/tdeweb/download/TEF1118P-16-150W/TEF1118P-16-150WV2Datasheet.pdf",
           "数据表标题是TEF1118P-16-150W。一处写整机最大150W，另一处写PoE最大130W。同一页功耗对不上，整条待核，没有写入。没有抄TEF1218P。",
           "腾达/Tenda"),
    review("NET-08595", "TEF1210P-8-150W", "https://detail.zol.com.cn/1229/1228853/param.shtml",
           "中关村参数页标题是腾达TEF1210P-8-150W。端口描述是8个10/100供电口、2个千兆电口、2个千兆SFP并且写了Combo。端口数量写成12个，把Combo又加了一遍。整条待核，没有写入。",
           "腾达/Tenda"),
    review("NET-08596", "TEF1218P-16-250W", "https://static.tenda.com.cn/tdeweb/download/TEF1218P-16-250W/TEF1218P-16-250W_Datasheet.pdf",
           "数据表标题是TEF1218P-16-250W。正文写PoE最大250W，后面又写230W，规格表PoE是230W、功耗栏是250W输出。同一页功耗对不上，整条待核，没有写入。",
           "腾达/Tenda"),
    review("NET-08597", "TEF1226P-24-410W", "https://detail.zol.com.cn/switches/index1319205.shtml",
           "中关村标题是腾达TEF1226P-24-410W。端口描述是24个10/100供电口，传输速率写成10/100/1000Mbps。同一页百兆和千兆对不上，整条待核，没有写入。410W留着，没有抄440W款。",
           "腾达/Tenda"),
    review("NET-08598", "TEF1226P-24-440W", "https://detail.zol.com.cn/switches/index1228850.shtml",
           "中关村标题是腾达TEF1226P-24-440W。端口数量写成28个，描述是24个10/100、2个千兆电口、2个SFP并且写了Combo。Combo被加进了口数。整条待核，没有写入。440W留着，没有抄410W款。",
           "腾达/Tenda"),
    gone("NET-08599", "TEG1005", "没有抄TEG1005D或TEG1008。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08601", "TEG1008", "没有抄TEG1008D、TEG1008M或TEG1008S。", "腾达/Tenda", "腾达官网检索"),
    exact("NET-08602", "TEG1008D", "https://static.tenda.com.cn/tdeweb/download/TEG1008D/TEG1008D%20Datasheet.pdf",
          "8*10/100/1000M auto-negotiation RJ45 ports (Auto MDI/MDIX)",
          "腾达数据表型号栏是TEG1008D。8个10/100/1000自适应口。交换容量16Gbps，是这一份数据表自己写的。功耗最大4.5W。适配器9V没有当成整机功耗。通用线速没有写成整机吞吐。没有抄TEG1008M，也没有抄TEG1008。",
          [("接口", "端口", "8*10/100/1000M auto-negotiation RJ45 ports (Auto MDI/MDIX)"), ("性能", "交换容量", "16Gbps"), ("电源", "设备功耗", "Maximum : 4.5W (220V)")],
          "腾达/Tenda", "Tenda", "network/tenda-teg1008d-datasheet.pdf"),
    gone("NET-08604", "TEG1008S", "S留着，没有抄TEG1008D，也没有把系列手册的8/16/24口写给这一款。", "腾达/Tenda", "腾达官网检索"),
    third("NET-08605", "TEG1009P-EI", "https://detail.zol.com.cn/393/392388/param.shtml",
          "8个10/100/1000BASE-TX以太网端口",
          "中关村参数页标题是腾达TEG1009P-EI。端口数量8个，端口描述是8个10/100/1000BASE-TX以太网端口。背板带宽是暂无数据，没有写入。EI留着，没有并进别的型号。包装清单是这一款。毫米没有写成U。",
          [("接口", "端口", "8个10/100/1000BASE-TX以太网端口")],
          "腾达/Tenda"),
    gone("NET-08606", "TEG1016", "没有抄TEG1016D或TEG1016G。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08609", "TEG1024", "没有抄TEG1024D、TEG1024G或TEG1024F。", "腾达/Tenda", "腾达官网检索"),
    review("NET-08611", "TEG1024F", "https://static.tenda.com.cn/tdeweb/download/TEG1024F/TEG1024F%20Datasheet.pdf",
           "数据表型号栏是TEG1024F。接口栏同时写了24个10/100/1000和24个10/100加2个千兆。MAC地址表同时写8K和16K。同一页对不上，整条待核，没有写入。没有抄TEG1024D。",
           "腾达/Tenda"),
    review("NET-08614", "TEG1109P-8-102W", "https://static.tenda.com.cn/tdeweb/download/TEG1109P-8-102W/TEG1109P-8-102W_Datasheet.pdf",
           "数据表标题是TEG1109P-8-102W。要点写8个10/100M供电口和1个10/100M口，规格表写8个10/100/1000和1个10/100/1000。同一页百兆和千兆对不上，整条待核，没有写入。没有抄TEF1109P-8-102W。",
           "腾达/Tenda"),
    exact("NET-08615", "TEG1116P-16-150W", "https://static.tenda.com.cn/tdeweb/download/TEG1116P-16-150W/TEG1116P-16-150W_Datasheet.pdf",
          "16 10/100/1000Base-T ports(Data/Power)",
          "腾达数据表型号栏是TEG1116P-16-150W。16个10/100/1000口。交换容量32Gbps，包转发率23.6Mpps。功耗栏写的是PoE最大135W，没有当成整机功耗，也没有把型号里的150W写成整机功耗。页面写了1U，只写进规格正文。44毫米没有改机架高度栏。没有抄TEG1124P-24-250W，也没有抄TEG1016D。",
          [("接口", "端口", "16 10/100/1000Base-T ports(Data/Power)"), ("性能", "交换容量", "32 Gbps"), ("性能", "包转发率", "23.6Mpps"), ("电源", "PoE功率", "135W"), ("外观", "机箱高度", "1U")],
          "腾达/Tenda", "Tenda", "network/tenda-teg1116p-16-150w-datasheet.pdf"),
    exact("NET-08616", "TEG1124P-24-250W", "https://static.tenda.com.cn/tdeweb/download/TEG1124P-24-250W/TEG1124P-24-250W_Datasheet.pdf",
          "24 10/100/1000Base-T ports(Data/Power)",
          "腾达数据表型号栏是TEG1124P-24-250W。24个10/100/1000口。交换容量48Gbps，包转发率35.6Mpps。满配功耗小于250W，PoE最大225W，两栏分开写入。页面写了1U，只写进规格正文。没有抄TEG1024D或TEG1024G，也没有抄TEG1116P。",
          [("接口", "端口", "24 10/100/1000Base-T ports(Data/Power)"), ("性能", "交换容量", "48 Gbps"), ("性能", "包转发率", "35.6Mpps"), ("电源", "设备功耗", "<250W"), ("电源", "PoE功率", "225W"), ("外观", "机箱高度", "1U")],
          "腾达/Tenda", "Tenda", "network/tenda-teg1124p-24-250w-datasheet.pdf"),
    gone("NET-08617", "TEG1208", "没有抄TEG3216T或TEG3224T。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08618", "TEG3216T", "没有抄TEG3224T或TEG1208。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08619", "TEG3224T", "没有抄TEG3216T。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08620", "TEH1016", "没有抄TEH1024或TEH1048。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08621", "TEH1024", "没有抄TEH1016或TEH1026G 24+2G。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08622", "TEH1026G 24+2G", "空格、加号和G留着，没有从24+2G猜口数。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08623", "TEH1048", "没有抄TEH1024或TEH108SK。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08624", "TEH108SK", "没有抄TEH1048或TEH1208。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08625", "TEH1208", "没有抄TEH1216或TEH1224。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08626", "TEH1216", "没有抄TEH1208或TEH1224。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08627", "TEH1224", "没有抄TEH1216或TEH1226G 24+2G。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08628", "TEH1226G 24+2G", "空格、加号和G留着，没有从24+2G猜口数，也没有并进TEH1026G 24+2G。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08629", "TEH1600M", "没有并进TEH1600S或TEH160SK。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08630", "TEH1600S", "没有并进TEH1600M。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08631", "TEH160SK", "没有并进TEH1600M或TEH1600S。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08632", "TEH2400M", "没有并进TEH2400S。", "腾达/Tenda", "腾达官网检索"),
    gone("NET-08633", "TEH2400S", "没有并进TEH2400M。", "腾达/Tenda", "腾达官网检索"),
]

def check_lists() -> None:
    counts: dict[str, int] = {}
    seen, urls = [], {}
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        seen.append(row["standard_id"])
        urls[row["url"]] = urls.get(row["url"], 0) + 1
        blob = row["basis"] + (row.get("summary") or "") + " ".join(value for _, _, value in row["fields"])
        if "电源功率没有写" in blob:
            raise RuntimeError(row["standard_id"])
        if row["disposition"] == "待核" and row["fields"]:
            raise RuntimeError(row["standard_id"])
    if len(ROWS) != 50 or len(seen) != len(set(seen)):
        raise RuntimeError((len(ROWS), len(set(seen))))
    if counts != {"完全匹配": 10, "三方": 2, "仍未找到": 25, "待核": 13}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 39:
        raise RuntimeError(sum(len(row["fields"]) for row in ROWS))
    if any(count >= 30 for count in urls.values()):
        raise RuntimeError(max(urls, key=urls.get))


def install_pdfs() -> None:
    for relative, url in PDFS.items():
        dests = [ROOT / "data" / "device_specs" / "pdfs" / relative, MAIN_PDF / relative]
        for dest in dests:
            dest.parent.mkdir(parents=True, exist_ok=True)
        target = dests[0]
        if not target.exists() or target.stat().st_size < 1000:
            request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(request, timeout=180) as response, target.open("wb") as handle:
                shutil.copyfileobj(response, handle)
        if target.read_bytes()[:4] != b"%PDF":
            raise RuntimeError(relative)
        if dests[1].resolve() != target.resolve():
            shutil.copy2(target, dests[1])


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


def device_snapshot(item: NetworkDevice) -> tuple:
    return (
        item.model, item.alias, item.spec_product_id, item.spec_summary, item.spec_match_method,
        item.source_level, item.source_url, item.evidence_file, item.original_price, item.template_id,
        item.rack_units, item.switching_cap_gbps, item.downlink_ports, item.uplink_ports,
        item.is_archived, item.archive_reason, item.manufacturer,
    )


def unmapped(db: Session) -> int:
    return db.execute(text(
        "SELECT count(*) FROM network_device WHERE spec_product_id IS NULL AND is_archived IS NOT TRUE"
    )).scalar()


def apply(db: Session) -> list[int]:
    check_lists()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47154:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47154).model != "S16":
        raise RuntimeError("47154")
    if db.get(DeviceSpecProduct, 47025).model != "G2124T":
        raise RuntimeError("47025")
    if one(db, "NET-06839").model != "DCS-4500-26T" or one(db, "NET-06839").spec_product_id != 44925:
        raise RuntimeError("DCS-4500-26T")
    if db.get(DeviceSpecProduct, 47024).model != "SJJ1823":
        raise RuntimeError("47024")
    if db.get(DeviceSpecProduct, 47023).model != "SG-6000-AX500":
        raise RuntimeError("47023")
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    frozen = {}
    for spec_id in FROZEN:
        product = db.get(DeviceSpecProduct, spec_id)
        if product is None:
            raise RuntimeError(spec_id)
        frozen[spec_id] = (product.model, product.remark)
    for standard_id in HELD + NE:
        if one(db, standard_id).spec_product_id:
            raise RuntimeError(standard_id)
    if unmapped(db) != 6308:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47154, True):
        raise RuntimeError(sequence)
    before = {row.standard_id: device_snapshot(row) for row in db.query(NetworkDevice).all()}
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived or item.rack_units is not None:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer))
    dump_database()
    new_ids = []
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=item.manufacturer, series=item.series, model=item.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["site"], page_url=row["url"], collect_date="2026-12-17",
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"], pdf_filename=row["pdf"],
        )
        db.add(spec)
        db.flush()
        new_ids.append(spec.id)
        for index, (section, name, value) in enumerate(row["fields"]):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        item.spec_product_id = spec.id
        item.spec_match_method = row["method"]
        item.source_level = row["level"]
        item.source_url = row["url"]
        item.evidence_file = row["pdf"]
        item.spec_summary = row["summary"]
        item.switching_cap_gbps = None
        item.downlink_ports = None
        item.uplink_ports = None
    db.flush()
    if new_ids != list(range(47155, 47167)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47155
    for row in ROWS:
        if row["fields"]:
            expected[row["standard_id"]] = cursor
            cursor += 1
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9]:
            raise RuntimeError(row["standard_id"])
        if item.rack_units is not None or item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if item.spec_product_id != expected[row["standard_id"]] or item.spec_summary != row["summary"]:
                raise RuntimeError(row["standard_id"])
        elif item.spec_product_id or item.spec_summary != old[3]:
            raise RuntimeError(row["standard_id"])
    written = set(expected)
    for standard_id, snapshot in before.items():
        if standard_id in written:
            continue
        if device_snapshot(one(db, standard_id)) != snapshot:
            raise RuntimeError(standard_id)
    for spec_id, snapshot in frozen.items():
        product = db.get(DeviceSpecProduct, spec_id)
        if (product.model, product.remark) != snapshot:
            raise RuntimeError(spec_id)
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    if unmapped(db) != 6296:
        raise RuntimeError(unmapped(db))
    db.commit()
    return new_ids


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    check_lists()
    wb = load_workbook(EXCEL)
    detail, params, pending, third_sheet, alias = wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"], wb["并入别名"]
    if detail.cell(5318, 2).value != "NET-08573" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if detail.cell(4776, 2).value != "NET-06690" or detail.cell(4776, 5).value != "完全匹配":
        raise SystemExit("G2124T")
    if detail.cell(4761, 2).value != "NET-06675" or detail.cell(4761, 5).value != "待核":
        raise SystemExit("F1024")
    if detail.cell(4725, 2).value != "NET-06638" or detail.cell(4725, 5).value != "完全匹配":
        raise SystemExit("SJJ")
    if detail.cell(4678, 2).value != "NET-06583" or detail.cell(4678, 5).value != "完全匹配":
        raise SystemExit("AX500")
    if detail.cell(4674, 2).value != "NET-06569" or detail.cell(4674, 5).value != "待核":
        raise SystemExit("A22")
    if pending.cell(295, 2).value != "NET-08542" or pending.max_row != 295 or third_sheet.max_row != 617 or alias.max_row != 40 or params.max_row != 8825:
        raise SystemExit(f"附表边界不对 {pending.max_row} {params.max_row} {third_sheet.max_row}")
    if params.cell(8825, 2).value != "NET-08571" or third_sheet.cell(617, 2).value != "NET-08550":
        raise SystemExit("params tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (4674, 4678, 4725, 4761, 4776, 4870, 5218, 5318)}
    existing = {detail.cell(row, 2).value for row in range(2, START)}
    for offset, row in enumerate(ROWS):
        if row["standard_id"] in existing:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        values = [
            "网络", row["standard_id"], row["brand"], row["model"], row["disposition"], row["model"], None,
            row["url"], row.get("pdf"), len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
            row.get("confidence"), row.get("source_kind"), row.get("source_name"),
            None if written else row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, START + offset, col, value)
        if written:
            for section, name, value in row["fields"]:
                param_row = params.max_row + 1
                for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["disposition"], section, name, value], 1):
                    _put(params, param_row, col, cell)
            if row["disposition"] == "三方":
                third_row = third_sheet.max_row + 1
                for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["source_name"], row["url"], "低", row["basis"]], 1):
                    _put(third_sheet, third_row, col, value)
        if row["disposition"] == "待核":
            pending_row = pending.max_row + 1
            for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending, pending_row, col, value)
    for row_index, old in kept.items():
        if [detail.cell(row_index, col).value for col in range(1, 17)] != old:
            raise SystemExit(f"已有行被改 {row_index}")
    if detail.cell(5318, 2).value != "NET-08573" or detail.cell(START, 2).value != "NET-08575" or detail.cell(5368, 2).value != "NET-08633" or detail.cell(5369, 2).value:
        raise SystemExit("追加不对")
    if detail.cell(5321, 2).value != "NET-08577" or detail.cell(5321, 5).value != "完全匹配":
        raise SystemExit("TEF1016D")
    if detail.cell(5329, 2).value != "NET-08585" or detail.cell(5329, 5).value != "三方":
        raise SystemExit("TEF1108P")
    if detail.cell(5351, 2).value != "NET-08616" or detail.cell(5351, 5).value != "完全匹配":
        raise SystemExit("TEG1124")
    if detail.cell(5235, 2).value != "NET-08482" or detail.cell(5235, 5).value != "完全匹配":
        raise SystemExit("AC15")
    if detail.cell(4870, 2).value != "NET-06803" or detail.cell(4870, 5).value != "三方":
        raise SystemExit("DCS-1026+")
    if pending.max_row != 308 or pending.cell(295, 2).value != "NET-08542" or pending.cell(308, 2).value != "NET-08614":
        raise SystemExit(f"pending {pending.max_row}")
    if params.max_row != 8864 or params.cell(8825, 2).value != "NET-08571" or params.cell(8826, 2).value != "NET-08577" or params.cell(8864, 2).value != "NET-08616":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 619 or third_sheet.cell(617, 2).value != "NET-08550" or third_sheet.cell(618, 2).value != "NET-08585" or third_sheet.cell(619, 2).value != "NET-08605" or alias.max_row != 40:
        raise SystemExit(f"third {third_sheet.max_row}")
    detail.auto_filter.ref = "A1:P5368"
    params.auto_filter.ref = "A1:H8864"
    pending.auto_filter.ref = "A1:F308"
    third_sheet.auto_filter.ref = "A1:H619"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 10，系列级参数 0，三方 2，仍未找到 25，待核 13，并入别名 0。口数只抄标题正好是这一款的数据表或参数页。同一页口数或功耗对不上的没有写入。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 10, 0, 2, 25, 13, 0)


def main() -> None:
    check_lists()
    install_pdfs()
    db = SessionLocal()
    try:
        new_ids = apply(db)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    update_excel()
    print("specs", new_ids[0], new_ids[-1])


if __name__ == "__main__":
    main()
