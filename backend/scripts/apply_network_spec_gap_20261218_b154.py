"""追加 NET-12845 到 NET-12942 这 50 条。已写入的规格、空号和待核行不改。"""
from __future__ import annotations

import os
import subprocess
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
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
BATCH = "网络规格补采20261218-b154"
START = 7569
UN = "紫光恒越/Unisyue"
SF = "深信服/SANGFOR"
SM = "西门子/Siemens"
AR = "华耀/Array"
AL = "阿尔卡特-朗讯/Alcatel-Lucent"
MP = "迈普/MAIPU"
HW = "华为/HUAWEI"
RW = "Radware/Radware"
SD = "信锐/SUNDRAY"
JN = "瞻博网络/Juniper"
FH = "烽火/FiberHome"
RC = "瑞斯康达/raisecom"
CT = "CTC/CTC"
MX = "摩莎/Moxa"
FX = "伟创力/Flextronics"
NR = "迅时科技/New Rock Technologies"
H3 = "新华三/H3C"
RJ = "锐捷/RuiJie"
AC = "光迅/ACCELINK"
FK = "福禄克网络/Fluke Networks"
MISS = "中关村检索没有打开标题正好是这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"
S106 = "https://www.unisyue.com/Autonomous_Controllable/11/UNIS-S10600X-G/1287.html"
S126A = "https://www.unisyue.com/Autonomous_Controllable/11/UNIS-S12600-G/546.html"
S126B = "https://www.unisyue.com/Autonomous_Controllable/11/UNIS-S12600-G-2/1089.html"
S660 = "https://www.unisyue.com/Commercial_Product/21/UNISS6600X-SI/1748.html"
S780A = "https://www.unisyue.com/Autonomous_Controllable/11/UNIS-S7800XP-G/735.html"
S780B = "https://www.unisyue.com/Autonomous_Controllable/11/UNIS-S7800XP-G-2/1087.html"
NOKIA = "https://www.nokia.com/asset/i/164728/"
NOKIA_PDF = "network/nokia-7750-sr.pdf"
MXPDF = "https://networkingdocs.hpe.com/documentation/en_US/release-independent/junos/information-products/topic-collections/hardware/mx-series/mx5-mx10-mx40-mx80/hwguide/mx5-mx10-mx40-mx80.pdf"
MXFILE = "network/juniper-mx5-mx80-hwguide.pdf"
NPORT = "https://www.moxa.com/en/products/industrial-edge-connectivity/serial-device-servers/general-device-servers/nport-5600-dt-series/nport-5650-8-dt-t"
NPORT_PDF = "network/moxa-nport-5600-dt.pdf"
CE = "http://www.h3c.com/cn/d_201307/790057_30005_0.htm"
CE_PDF = "network/h3c-ce3000-32f-ei-im.pdf"
SIC = "https://download.sundray.com.cn/upload/data/SIC-3100.pdf"
SIC_MAN = "https://support.sundray.com.cn/productDocument/read?category_id=2591&product_id=23&version_id=1028"
DAS = "https://download.sundray.com.cn/upload/data/SI-DAS-M1200.pdf"
DAS_MAN = "https://support.sundray.com.cn/productDocument/read?category_id=3308&product_id=24&type=1&version_id=1030"
RCZOL = "https://detail.zol.com.cn/252/251243/param.shtml"

GAPS = [46578, 46822, 46839, 46893, 46968, 46969, 47364, 47385, 47487, 47508, 47539, 47557, 47559, 47565, 47635, 47636, 47649, 47652]
HELD = (
    "NET-12112", "NET-12118", "NET-12125", "NET-12249", "NET-12268",
    "NET-12840", "NET-12841", "NET-12842",
)
STAY_MISS = (
    "NET-12107", "NET-12108", "NET-12109", "NET-12110", "NET-12111",
    "NET-12147", "NET-12148",
    "NET-12252", "NET-12253", "NET-12256", "NET-12258", "NET-12259",
    "NET-12261", "NET-12262", "NET-12263", "NET-12264",
    "NET-12272", "NET-12273", "NET-12274", "NET-12275", "NET-12301",
    "NET-12373", "NET-12374", "NET-12375",
    "NET-12428", "NET-12429", "NET-12430", "NET-12732",
    "NET-12733", "NET-12734", "NET-12735", "NET-12736", "NET-12737", "NET-12738", "NET-12739", "NET-12740",
    "NET-12742", "NET-12743", "NET-12744", "NET-12745", "NET-12746", "NET-12747",
    "NET-12758", "NET-12759", "NET-12778", "NET-12779", "NET-12780",
    "NET-12802", "NET-12803", "NET-12805", "NET-12806", "NET-12807", "NET-12808", "NET-12809",
    "NET-12810", "NET-12811", "NET-12812", "NET-12813", "NET-12814", "NET-12815", "NET-12816",
    "NET-12817", "NET-12818", "NET-12819", "NET-12820", "NET-12821", "NET-12822", "NET-12823",
    "NET-12824", "NET-12825", "NET-12826", "NET-12829", "NET-12833", "NET-12834",
)
SKIP = {
    "NET-12843": 38125, "NET-12844": 38099,
    "NET-12849": 39985, "NET-12850": 39986, "NET-12851": 39987, "NET-12852": 39988,
    "NET-12853": 39989, "NET-12854": 39990, "NET-12855": 39991, "NET-12856": 39992,
    "NET-12858": 39617, "NET-12859": 39618, "NET-12860": 39619,
    "NET-12862": 38240, "NET-12863": 38241, "NET-12864": 38150, "NET-12865": 38151,
    "NET-12866": 38106, "NET-12867": 38107, "NET-12868": 38273, "NET-12869": 38337,
    "NET-12870": 41751, "NET-12871": 43356, "NET-12872": 43347, "NET-12873": 43337, "NET-12874": 43319,
    "NET-12880": 38242, "NET-12881": 38031, "NET-12882": 38011, "NET-12883": 38006,
    "NET-12884": 39369, "NET-12885": 38766, "NET-12900": 39247, "NET-12901": 39395,
    "NET-12904": 38280, "NET-12908": 42618, "NET-12914": 41836, "NET-12915": 41800,
    "NET-12917": 39382, "NET-12918": 41570, "NET-12922": 43110, "NET-12924": 38413,
    "NET-12927": 40065, "NET-12928": 41722, "NET-12929": 41715, "NET-12936": 40147,
    "NET-12937": 42360, "NET-12938": 38847, "NET-12939": 39862, "NET-12940": 38997,
}
SKIP_RACK = {
    "NET-12849": 1, "NET-12850": 1, "NET-12851": 1, "NET-12852": 1,
    "NET-12853": 1, "NET-12854": 1, "NET-12855": 1, "NET-12856": 1,
    "NET-12858": 1, "NET-12859": 1, "NET-12860": 1,
    "NET-12862": 5, "NET-12863": 4, "NET-12864": 13, "NET-12865": 13,
    "NET-12866": 16, "NET-12867": 16, "NET-12868": 2, "NET-12869": 1, "NET-12870": 2,
    "NET-12901": 1, "NET-12904": 2, "NET-12914": 1, "NET-12915": 1,
    "NET-12917": 1, "NET-12918": 1, "NET-12922": 2, "NET-12928": 1, "NET-12929": 1,
    "NET-12936": 1, "NET-12938": 1, "NET-12939": 1, "NET-12940": 1,
}


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def exact(standard_id, model, brand, url, summary, basis, fields, site, pdf=None):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "完全匹配",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": pdf,
        "level": "A", "channel": "官网", "method": "官网文档/型号精确匹配",
        "note": "只抄标题正好是这一款的那一列或订货行。", "confidence": "高",
        "source_kind": "官网", "source_name": site, "site": site,
    }


def third(standard_id, model, brand, url, summary, basis, fields, source):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "三方",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": None,
        "level": "C", "channel": "三方", "method": "三方参数页/型号精确匹配",
        "note": "标题与型号一致，低置信度。", "confidence": "低",
        "source_kind": "三方", "source_name": source, "site": source,
    }


def miss(standard_id, model, brand, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "仍未找到",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def review(standard_id, model, brand, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "待核",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def tall(value):
    return ("外观", "机箱高度", value)


def port(value):
    return ("接口", "端口", value)


ROWS = [
    exact("NET-12845", "S10600X-12-G", UN, S106,
          "机箱高度 18RU",
          "紫光恒越产品规格这一列正好是S10600X-12-G，外型尺寸796mmx440mmx640mm，写了18RU。业务板槽位不是固定口。没有写整机功耗。没有并进已有规格的S10600X-06-G或S10600X-08-G。",
          [tall("18RU")], "紫光恒越"),
    review("NET-12846", "S12600-04-G", UN, S126A,
           "紫光恒越两页产品规格这一列都正好是S12600-04-G，都写了6RU。546.html写交换容量903Tbps/2709Tbps、包转发率230400Mpps，1089.html写交换容量387Tbps/1290Tbps、包转发率115200M/460800 Mpps。两份官网文档同一栏对不上，整条待核。没有并进S12600-08-G或S12600-16-G。"),
    review("NET-12847", "S12600-08-G", UN, S126A,
           "紫光恒越两页产品规格这一列都正好是S12600-08-G，都写了12RU。546.html写交换容量1807Tbps/5422Tbps、包转发率460800Mpps，1089.html写交换容量645Tbps/1935Tbps、包转发率230400M/760800Mpps。两份官网文档同一栏对不上，整条待核。没有并进S12600-04-G或S12600-16-G。"),
    review("NET-12848", "S12600-16-G", UN, S126B,
           "紫光恒越两页产品规格这一列都正好是S12600-16-G，都写了21RU。546.html写交换容量3615Tbps/10844Tbps、包转发率921600Mpps，1089.html写交换容量1290Tbps/3870Tbps、包转发率460800M/916800Mpps。两份官网文档同一栏对不上，整条待核。没有并进S12600-04-G或S12600-08-G。"),
    miss("NET-12857", "S5600X-54C-E1", UN, zol("S5600X-54C-E1"),
         "紫光恒越官网这次只打开了S5600X-54C-EI，没有打开标题正好是S5600X-54C-E1的规格页。E1没有改成EI，也没有并进已有规格的S5600X-54C-EI。" + MISS),
    exact("NET-12861", "S6600X-26C-SI", UN, S660,
          "24个1/2.5/10GE SFP Plus端口",
          "紫光恒越产品规格这一列正好是S6600X-26C-SI，前面板业务端口写了24个1/2.5/10GE SFP Plus端口。外形尺寸440×360×43.6，没有写U或RU，没有补机架高度。静态功耗AC 25W、DC 23W，满负荷AC 110W、DC 113W，交流和直流对不上，没有写功耗。Console、管理口、USB和扩展插槽不是固定口。没有并进相近型号。",
          [port("24个1/2.5/10GE SFP Plus端口")], "紫光恒越"),
    miss("NET-12875", "ADN600", SF, zol("ADN600"),
         "深信服官网这次没有打开标题正好是ADN600的规格页。没有并进SDW-RB1800。" + MISS),
    miss("NET-12876", "Hipath 3750", SM, zol("Hipath 3750"),
         "西门子官网这次没有打开标题正好是Hipath 3750的规格页。中关村打开的是西门子Hipath 3750（9外线，152分机），标题不是库内整串，没有采用。没有并进4000 V5。" + MISS),
    miss("NET-12877", "4000 V5", SM, zol("4000 V5"),
         "西门子官网这次没有打开标题正好是4000 V5的规格页。V5和空格都没有去掉。没有并进Hipath 3750。" + MISS),
    miss("NET-12878", "APV12650", AR, zol("APV12650"),
         "华耀官网这次没有打开标题正好是APV12650的规格页。没有并进APV8600D或Array APV8600。" + MISS),
    exact("NET-12879", "7750 SR-7", AL, NOKIA,
          "机箱高度 8RU",
          "诺基亚7750规格表这一列正好是7750 SR-7，高度写了8RU。产品组合页也写了7750 SR-7 8RU。IOM和MDA槽位不是固定口。没有并进7750SR-12，空格和连字符没有去掉。",
          [tall("8RU")], "Nokia", NOKIA_PDF),
    miss("NET-12886", "MP4320", MP, zol("MP4320"),
         "迈普官网这次没有打开标题正好是MP4320的规格页。" + MISS),
    miss("NET-12887", "QuidwayR1602", HW, zol("QuidwayR1602"),
         "华为官网这次没有打开标题正好是QuidwayR1602的规格页。没有加成空格，也没有并进QuidwayR1603或QuidwayR1604。" + MISS),
    miss("NET-12888", "QuidwayR1603", HW, zol("QuidwayR1603"),
         "华为官网这次没有打开标题正好是QuidwayR1603的规格页。没有加成空格，也没有并进QuidwayR1602或QuidwayR1604。" + MISS),
    miss("NET-12889", "QuidwayR1604", HW, zol("QuidwayR1604"),
         "华为官网这次没有打开标题正好是QuidwayR1604的规格页。没有加成空格，也没有并进QuidwayR1602或QuidwayR1603。" + MISS),
    miss("NET-12890", "QuidwayR2501", HW, zol("QuidwayR2501"),
         "华为官网这次没有打开标题正好是QuidwayR2501的规格页。没有并进QuidwayR2501E。" + MISS),
    miss("NET-12891", "QuidwayR2501E", HW, zol("QuidwayR2501E"),
         "华为官网这次没有打开标题正好是QuidwayR2501E的规格页。没有并进QuidwayR2501。" + MISS),
    miss("NET-12892", "QuidwayR2509", HW, zol("QuidwayR2509"),
         "华为官网这次没有打开标题正好是QuidwayR2509的规格页。没有并进QuidwayR2509E。" + MISS),
    miss("NET-12893", "QuidwayR2509E", HW, zol("QuidwayR2509E"),
         "华为官网这次没有打开标题正好是QuidwayR2509E的规格页。没有并进QuidwayR2509。" + MISS),
    miss("NET-12894", "QuidwayR2511", HW, zol("QuidwayR2511"),
         "华为官网这次没有打开标题正好是QuidwayR2511的规格页。没有并进QuidwayR2511E。" + MISS),
    miss("NET-12895", "QuidwayR2511E", HW, zol("QuidwayR2511E"),
         "华为官网这次没有打开标题正好是QuidwayR2511E的规格页。没有并进QuidwayR2511。" + MISS),
    miss("NET-12896", "QuidwayR2630E", HW, zol("QuidwayR2630E"),
         "华为官网这次没有打开标题正好是QuidwayR2630E的规格页。" + MISS),
    miss("NET-12897", "QuidwayR4001", HW, zol("QuidwayR4001"),
         "华为官网这次没有打开标题正好是QuidwayR4001的规格页。没有并进QuidwayR4001E。" + MISS),
    miss("NET-12898", "QuidwayR4001E", HW, zol("QuidwayR4001E"),
         "华为官网这次没有打开标题正好是QuidwayR4001E的规格页。没有并进QuidwayR4001。" + MISS),
    miss("NET-12899", "AppDirector 20016 ODS3", RW, zol("AppDirector 20016 ODS3"),
         "Radware官网这次没有打开标题正好是AppDirector 20016 ODS3、并且写了固定口或U的规格页。空格没有去掉。" + MISS),
    review("NET-12902", "SIC-3100", SD, SIC,
           "信锐彩页型号正好是SIC-3100，写了4个千兆以太网口、功耗<25w，外形尺寸430*300*44.5，没有写U或RU。支持手册前面板把这四口标成MANAGE(ETH0)、ETH1、ETH2、ETH3，并写明MANAGE是管理口。管理口不是固定口。两份官网文档同一栏对不上，整条待核。"),
    review("NET-12903", "SI-DAS-M1200", SD, DAS,
           "信锐彩页和支持手册型号都正好是SI-DAS-M1200，都写了LAN1、LAN2、WAN各1通道10/100Mbps，整机功耗≤75W，机架式标准1U。彩页Console写USB2.0，支持手册写USB2.0 TYPE-C；彩页PDI写红外探测，支持手册写人体探测。两份官网文档同一栏对不上，整条待核。"),
    exact("NET-12905", "MX5-T-AC", JN, MXPDF,
          "机箱高度 approximately 2 U",
          "瞻博硬件指南订货行正好是MX5-T-AC，写明交流机箱。同一指南写路由器高度是two rack units (U)，机箱高度3.5 in大约是approximately 2 U，每台需要2 U。MIC插槽不是固定口，指南没有给MX5-T-AC写固定口数，没有补口。没有并进仍待核的MX10。",
          [tall("approximately 2 U")], "Juniper", MXFILE),
    miss("NET-12906", "Fengine S6000-64F", FH, zol("Fengine S6000-64F"),
         "烽火官网这次没有打开标题正好是Fengine S6000-64F的规格页。退市公告写的是S6000-M，没有并进。没有并进Fengine S6000。" + MISS),
    miss("NET-12907", "Fengine S6000", FH, zol("Fengine S6000"),
         "烽火官网这次没有打开标题正好是Fengine S6000的规格页。没有并进Fengine S6000-64F。" + MISS),
    miss("NET-12909", "AR28-80", HW, zol("AR28-80"),
         "华为官网这次没有打开标题正好是AR28-80的规格页。没有并进AR28-31。" + MISS),
    miss("NET-12910", "AR28-31", HW, zol("AR28-31"),
         "华为官网退市公告写的是AR 28-31，中间有空格，不是库内整串AR28-31。中关村打开的是华为 Quidway AR28-31，标题不是库内整串，没有采用。没有并进AR28-80。" + MISS),
    miss("NET-12911", "AR46-80", HW, zol("AR46-80"),
         "华为官网这次没有打开标题正好是AR46-80的规格页。" + MISS),
    third("NET-12912", "RC953E-GESTM1", RC, RCZOL,
          "1x9/DSC或SC,2个STM-1接口,E1子接口,1个GE光口(SFP)和1个GE电口(RJ45)",
          "瑞斯康达官网这次没有打开标题正好是RC953E-GESTM1的规格页。中关村参数页标题正好是raisecom RC953E-GESTM1，接口类型写了1x9/DSC或SC,2个STM-1接口,E1子接口,1个GE光口(SFP)和1个GE电口(RJ45)。高度43.6mm，没有写U或RU，没有补机架高度。功率一栏是空的，电压不是整机功耗。三方，低置信。",
          [port("1x9/DSC或SC,2个STM-1接口,E1子接口,1个GE光口(SFP)和1个GE电口(RJ45)")], "中关村在线"),
    miss("NET-12913", "G703/FE1", CT, zol("G703/FE1"),
         "这次没有打开标题正好是G703/FE1的官网规格页。斜杠没有去掉。" + MISS),
    exact("NET-12916", "NPort 5650-8-DT-T", MX, NPORT,
          "2个10/100BaseT(X) Ports，8个RS-232/422/485串口",
          "摩莎产品页标题正好是NPort 5650-8-DT-T，写了10/100BaseT(X) Ports 2，串口No. of Ports 8，Serial Standards RS-232/422/485。规格书订货行也正好是NPort 5650-8-DT-T。页面没有写U或RU，没有补机架高度。输入电流不是整机功耗。没有并进已有规格的NPort 5610-16或NPort 5630-8。",
          [port("2个10/100BaseT(X) Ports，8个RS-232/422/485串口")], "Moxa", NPORT_PDF),
    miss("NET-12919", "SDW-RB1800", SF, zol("SDW-RB1800"),
         "深信服官网这次没有打开标题正好是SDW-RB1800的规格页。退市通知写的是SDW-R-S1800，社区写的是SDW-R-B1800，都不是库内整串，没有并进。没有并进ADN600。" + MISS),
    miss("NET-12920", "F-X430046", FX, zol("F-X430046"),
         "这次没有打开标题正好是F-X430046的官网规格页。" + MISS),
    miss("NET-12921", "TM-OM20G", NR, zol("TM-OM20G"),
         "迅时官网这次打开的是OM20G，不是库内整串TM-OM20G，没有并进。" + MISS),
    miss("NET-12923", "H3C WA6520S", H3, zol("H3C WA6520S"),
         "新华三官网这次打开的是H3C WA6520S-C、WA6520S-D、WA6520S-E，不是库内整串H3C WA6520S。H3C前缀没有去掉，也没有并进这些后缀型号。中关村打开的是H3C WA6520，标题不是库内整串，没有采用。" + MISS),
    miss("NET-12925", "Lucent 7705", AL, zol("Lucent 7705"),
         "这次没有打开标题正好是Lucent 7705的官网规格页。没有改成7705。" + MISS),
    miss("NET-12926", "SVX8032", RJ, zol("SVX8032"),
         "锐捷官网这次没有打开标题正好是SVX8032的规格页。" + MISS),
    miss("NET-12930", "APV8600D", AR, zol("APV8600D"),
         "华耀官网这次没有打开标题正好是APV8600D的规格页。没有并进APV12650或Array APV8600。" + MISS),
    miss("NET-12931", "OSP2200-AA", AC, zol("OSP2200-AA"),
         "光迅官网规格表这一列写的是OSP2200，不是库内整串OSP2200-AA，没有并进。" + MISS),
    miss("NET-12932", "7750SR-12", AL, zol("7750SR-12"),
         "诺基亚规格表这一列写的是7750 SR-12，中间有空格，不是库内整串7750SR-12。中关村打开的是Alcatel-Lucent 7750 SR-12，标题不是库内整串，没有采用。没有并进7750 SR-7。"),
    exact("NET-12933", "UNIS S7800XP-48X8C-G", H3, S780A,
          "48个10GE SFP+端口，8个100GE QSFP28端口",
          "紫光恒越两页概述这一行都正好是UNIS S7800XP-48X8C-G，都写了48个10GE SFP+端口和8个100GE QSFP28端口。735.html多写了向下兼容40GE，口数没有变。规格表这一列是S7800XP-48X8C-G，没有UNIS前缀，而且两页外形尺寸分别是440×400×44和440×400×43.6，交换容量也不一样，所以没有抄规格表高度或容量。概述没有写U或RU，没有补机架高度。Console、管理口和USB不是固定口。新华三官网这次没有打开这一款的规格表。没有并进其他S7800。",
          [port("48个10GE SFP+端口，8个100GE QSFP28端口")], "紫光恒越"),
    miss("NET-12934", "Array APV8600", AR, zol("Array APV8600"),
         "华耀官网这次没有打开标题正好是Array APV8600的规格页。Array前缀没有去掉。没有并进APV12650或APV8600D。" + MISS),
    exact("NET-12935", "CE3000-32F-EI", H3, CE,
          "24个100/1000Base-X SFP口，4个SFP+口",
          "新华三安装手册标题正好是CE3000-32F-EI，附录写了24个100/1000Base-X SFP口和4个SFP+口。网页附录和PDF正文一致。外形尺寸440×427×43.6 mm，没有写U或RU，没有补机架高度。静态功耗DC 58W、AC 67W，满负荷DC 136W、AC 146W，交流和直流对不上，没有写功耗。Console、管理口、USB和扩展卡插槽不是固定口。没有并进相近型号。",
          [port("24个100/1000Base-X SFP口，4个SFP+口")], "新华三", CE_PDF),
    miss("NET-12941", "RG-NBC256", RJ, "https://www.ruijie.com.cn/fw/xw/929867/",
         "锐捷退市公告写的是RG-NBC 256，中间有空格，不是库内整串RG-NBC256，没有并进。没有并进已有规格的RG-RAP210(V2)。" + MISS),
    miss("NET-12942", "OFP2-100-Q", FK, "https://www.flukenetworks.com/content/datasheet-optifiber-pro-series-otdrs",
         "福禄克规格页写了OFP2-100-Q的波长和OTDR指标，没有写固定网口或U。没有把OTDR口写成网口。" + MISS),
]


def check_lists() -> None:
    counts: dict[str, int] = {}
    seen = []
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        seen.append(row["standard_id"])
        if row["disposition"] not in {"完全匹配", "三方"} and row["fields"]:
            raise RuntimeError(row["standard_id"])
    if len(ROWS) != 50 or len(seen) != len(set(seen)):
        raise RuntimeError((len(ROWS), len(set(seen))))
    if counts != {"完全匹配": 7, "待核": 5, "仍未找到": 37, "三方": 1}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 8:
        raise RuntimeError("fields")
    if [row["standard_id"] for row in ROWS] != [
        "NET-12845", "NET-12846", "NET-12847", "NET-12848", "NET-12857", "NET-12861",
        "NET-12875", "NET-12876", "NET-12877", "NET-12878", "NET-12879", "NET-12886",
        "NET-12887", "NET-12888", "NET-12889", "NET-12890", "NET-12891", "NET-12892",
        "NET-12893", "NET-12894", "NET-12895", "NET-12896", "NET-12897", "NET-12898",
        "NET-12899", "NET-12902", "NET-12903", "NET-12905", "NET-12906", "NET-12907",
        "NET-12909", "NET-12910", "NET-12911", "NET-12912", "NET-12913", "NET-12916",
        "NET-12919", "NET-12920", "NET-12921", "NET-12923", "NET-12925", "NET-12926",
        "NET-12930", "NET-12931", "NET-12932", "NET-12933", "NET-12934", "NET-12935",
        "NET-12941", "NET-12942",
    ]:
        raise RuntimeError("order")
    for pdf in (NOKIA_PDF, MXFILE, NPORT_PDF, CE_PDF):
        if not (ROOT / "data" / "device_specs" / "pdfs" / pdf).is_file():
            raise RuntimeError(pdf)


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


def fields_of(db: Session, spec_id: int) -> tuple:
    rows = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == spec_id).order_by(DeviceSpecField.sort_order).all()
    return tuple((row.field_name, row.field_value) for row in rows)


def apply(db: Session) -> list[int]:
    check_lists()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47781:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47781).model != "ZXWE C510" or fields_of(db, 47781) != (("机箱高度", "1U"),):
        raise RuntimeError("47781")
    if db.get(DeviceSpecProduct, 47780).model != "T1600" or fields_of(db, 47780) != (("机箱高度", "approximately 21.4 U"),):
        raise RuntimeError("47780")
    if db.get(DeviceSpecProduct, 47770).model != "T4000" or fields_of(db, 47770) != (("机箱高度", "approximately 21.4 U"),):
        raise RuntimeError("47770")
    for spec_id in range(47764, 47782):
        if db.get(DeviceSpecProduct, spec_id) is None:
            raise RuntimeError(spec_id)
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    if unmapped(db) != 5693:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47781, True):
        raise RuntimeError("sequence")
    frozen = {spec_id: (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) for spec_id in range(47764, 47782)}
    for standard_id in HELD + STAY_MISS:
        if one(db, standard_id).spec_product_id:
            raise RuntimeError(standard_id)
    for standard_id, spec_id in SKIP.items():
        item = one(db, standard_id)
        if item.spec_product_id != spec_id or item.rack_units != SKIP_RACK.get(standard_id):
            raise RuntimeError((standard_id, item.spec_product_id, item.rack_units))
    mapped_in_window = db.execute(text(
        "SELECT standard_id, spec_product_id, rack_units FROM network_device "
        "WHERE standard_id >= 'NET-12845' AND standard_id <= 'NET-12942' AND spec_product_id IS NOT NULL "
        "ORDER BY standard_id"
    )).all()
    before = {row.standard_id: device_snapshot(row) for row in db.query(NetworkDevice).all()}
    rack_before = {row.standard_id: row.rack_units for row in db.query(NetworkDevice).all()}
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer))
        if item.rack_units is not None:
            raise RuntimeError((row["standard_id"], item.rack_units))
    dump_database()
    new_ids = []
    written_ids = []
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=item.manufacturer, series=item.series, model=item.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["site"], page_url=row["url"], collect_date="2026-12-18",
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"], pdf_filename=row["pdf"],
        )
        db.add(spec)
        db.flush()
        new_ids.append(spec.id)
        written_ids.append(row["standard_id"])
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
    if new_ids != list(range(47782, 47790)):
        raise RuntimeError(new_ids)
    written = set(written_ids)
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9] or item.rack_units != old[10]:
            raise RuntimeError(row["standard_id"])
        if item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if item.spec_summary != row["summary"] or item.rack_units is not None:
                raise RuntimeError(row["standard_id"])
        elif item.spec_product_id or item.spec_summary != old[3]:
            raise RuntimeError(row["standard_id"])
    for standard_id, snapshot in before.items():
        if standard_id in written:
            continue
        if device_snapshot(one(db, standard_id)) != snapshot:
            raise RuntimeError(standard_id)
    if {row.standard_id: row.rack_units for row in db.query(NetworkDevice).all()} != rack_before:
        raise RuntimeError("racks")
    for spec_id, snapshot in frozen.items():
        if (db.get(DeviceSpecProduct, spec_id).model, fields_of(db, spec_id)) != snapshot:
            raise RuntimeError(spec_id)
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    if unmapped(db) != 5685:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47789, True):
        raise RuntimeError("sequence")
    after_mapped = db.execute(text(
        "SELECT standard_id, spec_product_id, rack_units FROM network_device "
        "WHERE standard_id >= 'NET-12845' AND standard_id <= 'NET-12942' AND spec_product_id IS NOT NULL "
        "ORDER BY standard_id"
    )).all()
    kept = [row for row in after_mapped if row.standard_id not in written]
    if kept != mapped_in_window:
        raise RuntimeError("skip changed")
    db.commit()
    return new_ids


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def last_filled(ws) -> int:
    row = ws.max_row
    while row > 1 and not ws.cell(row, 2).value:
        row -= 1
    return row


def update_excel() -> None:
    check_lists()
    wb = load_workbook(EXCEL)
    detail, params, pending, third_sheet, alias = wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"], wb["并入别名"]
    if detail.cell(7568, 2).value != "NET-12842" or detail.cell(7568, 4).value != "R9900-16" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if detail.cell(7486, 2).value != "NET-12250" or detail.cell(7486, 5).value != "完全匹配":
        raise SystemExit("T1600被改")
    if last_filled(pending) != 579 or last_filled(third_sheet) != 714 or alias.max_row != 40 or last_filled(params) != 9895:
        raise SystemExit(f"附表边界不对 {last_filled(pending)} {last_filled(params)}")
    if params.cell(9895, 2).value != "NET-12804":
        raise SystemExit("param tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (7486, 7568)}
    existing = {detail.cell(row, 2).value for row in range(2, START)}
    param_row = last_filled(params)
    pending_row = last_filled(pending)
    third_row = last_filled(third_sheet)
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
                param_row += 1
                for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["disposition"], section, name, value], 1):
                    _put(params, param_row, col, cell)
            if row["disposition"] == "三方":
                third_row += 1
                for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["source_name"], row["url"], "低", row["basis"]], 1):
                    _put(third_sheet, third_row, col, value)
        if row["disposition"] == "待核":
            pending_row += 1
            for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending, pending_row, col, value)
    for row_index, old in kept.items():
        if [detail.cell(row_index, col).value for col in range(1, 17)] != old:
            raise SystemExit(f"已有行被改 {row_index}")
    if detail.cell(7568, 2).value != "NET-12842" or detail.cell(7569, 2).value != "NET-12845" or detail.cell(7618, 2).value != "NET-12942" or detail.cell(7619, 2).value:
        raise SystemExit("追加不对")
    if last_filled(pending) != 584 or pending.cell(580, 2).value != "NET-12846" or pending.cell(584, 2).value != "NET-12903":
        raise SystemExit(f"pending {last_filled(pending)}")
    if last_filled(params) != 9903 or params.cell(9896, 2).value != "NET-12845" or params.cell(9903, 2).value != "NET-12935":
        raise SystemExit(f"params {last_filled(params)}")
    if last_filled(third_sheet) != 715 or third_sheet.cell(715, 2).value != "NET-12912" or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P7618"
    params.auto_filter.ref = "A1:H9903"
    pending.auto_filter.ref = "A1:F584"
    third_sheet.auto_filter.ref = "A1:H715"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 7，系列级参数 0，三方 1，仍未找到 37，待核 5，并入别名 0。口数只抄标题正好是这一款的那一栏。后缀和已有规格没有互并，已有机架高度没有改。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 7, 0, 1, 37, 5, 0)


def main() -> None:
    check_lists()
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
