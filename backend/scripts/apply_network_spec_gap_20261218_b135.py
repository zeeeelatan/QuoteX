"""追加这 50 条。已写入的规格、空号和待核行不改。"""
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
BATCH = "网络规格补采20261218-b135"
START = 6619
H3 = "新华三/H3C"
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"

FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 47364)) + list(range(47365, 47385)) + list(range(47386, 47464))
)
GAPS = list(range(46555, 46572)) + [46578, 46822, 46839, 46893, 46968, 46969, 47364, 47385]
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
    "NET-08575", "NET-08583", "NET-08584", "NET-08588", "NET-08591", "NET-08592", "NET-08595", "NET-08596", "NET-08597", "NET-08598", "NET-08611", "NET-08614", "NET-08781", "NET-08840", "NET-08855",
    "NET-09043", "NET-09045", "NET-09047", "NET-09052", "NET-09060", "NET-09064", "NET-09066", "NET-09069", "NET-09070", "NET-09080", "NET-09127", "NET-09246", "NET-09251",
    "NET-09583", "NET-09613", "NET-09730", "NET-09735", "NET-09764",
    "NET-09766", "NET-09767", "NET-09780", "NET-09781",
    "NET-09824", "NET-09825", "NET-09827", "NET-09829",
    "NET-09833", "NET-09834", "NET-09835", "NET-09836", "NET-09837", "NET-09838", "NET-09839", "NET-09840",
    "NET-09849", "NET-09851", "NET-09865", "NET-09866", "NET-09868", "NET-09869", "NET-09894", "NET-09897",
    "NET-09900", "NET-09902", "NET-09906", "NET-09909", "NET-09910",
    "NET-10101", "NET-10111", "NET-10121", "NET-10125",
    "NET-10314", "NET-10320", "NET-10334", "NET-10337", "NET-10358", "NET-10359",
    "NET-10383", "NET-10386", "NET-10400", "NET-10403", "NET-10426",
    "NET-10468", "NET-10470", "NET-10478", "NET-10479", "NET-10480", "NET-10507",
)
NE = ("NET-04754", "NET-04755", "NET-04756", "NET-04757")
KEEP_FIELDS = (47288, 47315, 47322, 47323, 47324, 47355) + tuple(range(47342, 47364)) + tuple(range(47365, 47385)) + tuple(range(47386, 47464))
PORT_47322 = "千兆以太网接口GE0、GE1、GE2、GE3～GE14、GE15～GE26，光模块接口SFP27"
RACKS = {
    "S10504": 8.0, "S10506": 8.0, "S10506X": 9.0, "S10508": 14.0, "S10510": 14.0,
    "S10508-V": 20.0, "S10508X-V": 21.0, "S10510X": 15.0, "S10512": 18.0,
    "QuidwayS1216": 1.0, "QuidwayS1224": 1.0,
    "S1216": 1.0, "S1218F": 1.0, "S1218F-PWR": 1.0, "S1224": 1.0, "S1224F": 1.0,
    "S1224R": 1.0, "S1248": 1.0, "S12500R-2L": 3.0, "S12500R-2XL": 6.0,
    "S12501X-AF": 2.0, "S12502X-AF": 3.0, "S12504-S": 8.0, "S12504F-AF": 6.0,
    "S12504G-AF": 6.0, "S12504R": 6.0, "S12504X-AF": 6.0, "S12506-S": 8.0,
    "S12508-S": 20.0, "S12508F-AF": 12.0, "S12508G-AF": 12.0, "S12508G-EF": 12.0,
    "S12508MAF": 19.0, "S12508R": 12.0, "S12508X-AF": 12.0, "S12510S": 14.0,
    "S12512S": 18.0, "S12512X-AF": 17.0, "S12516F-AF": 21.0, "S12516G-AF": 21.0,
    "S12516G-EF": 22.0, "S12516R": 21.0, "S12516X-AF": 21.0,
    "S1508L": 1.0, "S1516L": 1.0, "S1850-10P": 1.0, "S1850-28P": 1.0,
    "S1850-28P-PWR": 1.0, "S1850-52P": 1.0, "LS3100V226TPPWREI": 1.0,
    "S3100-16TP-SI": None, "S3100-26TP-UM": None,
    "S5008PV5-EI": 1.0, "S5008PV5-EI-HPWR": 1.0, "S5016PV3-EI": 1.0,
    "S5024FV3-EI": 1.0, "S5024PV3-EI": 1.0, "S5024PV3-EI-HPWR": 1.0,
    "S5024PV3-EI-PWR": 1.0, "S5024PV5EI": 1.0, "S5024PV5-EI-HPWR": 1.0,
    "S5024PV5-EI-PWR": 1.0,
    "S5048PV3-EI": 1.0, "S5048PV3-EI-PWR": 1.0, "S5048PV5-EI-PWR": 1.0,
    "LS511028P": 1.0, "LS511052PSI": 1.0, "LS-5110V2-28P-SI": 1.0,
    "LSS511028PPWR": 1.0, "LSS511028PSI": 1.0,
    "S5110-10P": 1.0, "S5110-10P-PWR": 1.0, "S5110-28P": 1.0,
    "S5110-28P-PWR": 1.0, "S5110-52P": 1.0, "S5110-52P-PWR": 1.0,
    "S5100-48P-EI": None,
    "S5120-20P-SI": None, "S5120-28P-HPWR-SI": None, "S5120-28P-LI": None,
    "S5120-28P-PWR-SI": None, "S5120-28P-SI": None, "S5120-52P-LI": None,
    "S5120-52P-SI": None, "S5120-9P-PWR-SI": None, "S5120-9P-SI": None,
    "LS-5130S-28S-LI": None, "S5130-28F-EI": None, "S5130-28PS-EI": None,
    "S5130-28S-EI": None, "S5130-28S-HPWR-EI": None, "S5130-28S-PWR-EI": None,
    "S5130-28TP-EI": None, "S5130-28TP-PWR-EI": None,
    "S5120V2-10P-LI": 1.0, "S5120V2-10P-PWR-LI": 1.0, "S5120V2-10P-SI": 1.0,
    "S5120V2-20P-LI": 1.0, "S5120V2-28P-HPWR-LI": 1.0, "S5120V2-28P-LI": 1.0,
    "S5120V2-28P-PWR-LI": 1.0, "S5120V2-28P-SI": 1.0, "S5120V2-52P-LI": 1.0,
    "S5120V2-52P-PWR-LI": 1.0, "S5120V2-52P-SI": 1.0,
    "S5120V3-52S-Li": 1.0, "LS5130S28PHPWREI": 1.0,
    "S5130-52S-EI": None, "S5130-52S-PWR-EI": None, "S5130-52TP-EI": None,
    "S5130-52TP-PWR-EI": None, "S5130-28S-SI": None, "S5130-28F-SI": None,
    "S5130-28F-EI-D": None, "S5130-28S-HPWR-EI-D": None,
    "S5500-28F-EI": None, "S5500-52C-EI": None,
    "S5500v3-24P-SI": 1.0, "S5500v348PSI": 1.0,
    "S5560-30C-EI": None, "S5560-30C-PWR-EI": None,
    "S5560S-28P-EI": None, "S5560S-28S-EI": None,
    "S5560S-52P-EI": None, "S5560S-52S-EI": None,
    "S5800-32C-EI": None, "S5800-56C-EI": None, "S5800-56C-EI-M": None,
    "WS581028PWiNet": None, "S5820X-26S": None, "S5820X-28C": None, "S5820X-28S": None,
    "WS582028PWiNet": None, "WS582028XWiNet": None, "WS582052XWiNet": None,
    "WS585028XWiNet": None, "WS585052XWiNet": None,
    "S5820V2-48S": 1.0, "S5820V2-52Q": 1.0, "S5820V2-52QF": 1.0,
    "S5820V2-52QF-U": 1.0, "S5820V2-54QS-GE": 1.0, "S5830V2-24S": 1.0,
}


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def exact(standard_id, model, url, summary, basis, fields):
    return {
        "standard_id": standard_id, "model": model, "brand": H3, "disposition": "完全匹配",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": None,
        "level": "A", "channel": "官网", "method": "官网文档/型号精确匹配",
        "note": "只抄标题正好是这一款的那一列或订货行。", "confidence": "高",
        "source_kind": "官网", "source_name": "H3C", "site": "H3C",
    }


def miss(standard_id, model, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": H3, "disposition": "仍未找到",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def review(standard_id, model, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": H3, "disposition": "待核",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def gone(standard_id, model, extra):
    basis = (
        f"新华三官网检索没有打开 {model} 的规格栏。没有互抄，下划线、连字符、括号和后缀没有去掉，也没有从型号里的数字猜口数。{extra}"
        + MISS
    )
    return miss(standard_id, model, zol(model), basis)


def port(value):
    return ("接口", "端口", value)


def power(value):
    return ("功耗", "设备功耗", value)


def tall(value):
    return ("外观", "机箱高度", value)


S5600 = "http://www.h3c.com/cn/d_200802/334822_30005_0.htm"
S5800 = "https://www.h3c.com/cn/d_201807/1095705_30005_0.htm"
S5800EN = "https://www.h3c.com/en/Support/Resource_Center/HK/Switches/H3C_S5800/H3C_S5800_Series_Switches/Technical_Documents/Install___Upgrade/Installation_Guides/H3C_S5800_IM-6W111/"
S5810 = "http://www.h3c.com/cn/d_201012/703273_30005_0.htm"
WS5810 = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/WiNet/H3C_WS5810-WiNet/"
S5820X = "https://www.h3c.com/cn/d_201707/1017416_30005_0.htm"
WS5820 = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/WiNet/H3C_WS5820-WiNet/Home/Detail_Material_List/Specifications/"
WS5820HW = "https://www.h3c.com/cn/d_202206/1636072_30005_0.htm"
S5830 = "http://www.h3c.com/cn/d_201706/997320_30005_0.htm"
S5850 = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Data_Center_Switch/Access_Switch/S5800/S5850/"
S5850EN = "https://www.h3c.com/en/d_202105/1410934_294551_0.htm"
WS5850 = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/WiNet/H3C_WS5850-WiNet/"
S6300 = "https://www.h3c.com/cn/d_201907/1211957_30005_0.htm"
S6300EN = "https://www.h3c.com/en/Support/Resource_Center/EN/Switches/Catalog/S6300/S6300/Technical_Documents/Install___Upgrade/Installation_Guides/H3C_S6300_IG-6W102/201906/1192203_294551_0.htm"
S6300F = "https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Park_Switches/Access_Switch/Operator/S6300-F/"
S6520 = "https://www.h3c.com/cn/d_202407/2212878_30005_0.htm"
S6520X = "https://www.h3c.com/cn/d_202512/2715745_30005_0.htm"
P32 = "24个10/100/1000Base-T以太网口，4个SFP+口"
P56 = "48个10/100/1000Base-T以太网口，4个SFP+口"
P54 = "48个10/100/1000Base-T以太网口，6个SFP+口"
P32P = "24个10/100/1000Base-T以太网口（支持PoE功能），4个SFP+口"
P56P = "48个10/100/1000Base-T以太网口（支持PoE功能），4个SFP+口"
P60 = "48个10/100/1000Base-T以太网口（支持PoE功能），4个100/1000Base-X SFP口"
P106 = "96个10/100/1000Base-T自适应以太网口，10个SFP+口"
P52 = "48个10/100/1000Base-T自适应以太网口，2个1000Base-X SFP口，2个SFP+口，最后两个10/100/1000Base-T自适应以太网端口和对应的SFP口形成Combo口"
Q42 = "40个SFP+口，2个QSFP+口"
Q42T = "8个SFP+口，2个QSFP+口，32个1/10GBase-T自适应以太网端口"
Q48 = "48个SFP+口"
Q52 = "48个SFP+口，4个QSFP+口"
ROWS = [
    gone("NET-10521", "LSS560050C", "安装手册型号列是S5600-50C，有连字符，不是整串LSS560050C。LS前缀和连字符没有去掉。"),
    gone("NET-10522", "LSS5624F", "没有打开正好是LSS5624F的规格栏。LS前缀和连字符没有去掉，也没有并进S5600或S5620。"),
    gone("NET-10523", "LSS5624P", "停售说明把S5624P写成对应关系，停售表不是规格列。没有打开正好是LSS5624P的规格栏。"),
    gone("NET-10524", "LSS5624PPWR", "没有打开正好是LSS5624PPWR的规格栏。LS前缀、PWR和连字符没有去掉。"),
    gone("NET-10525", "LSS5648P", "没有打开正好是LSS5648P的规格栏。LS前缀和连字符没有去掉。"),
    gone("NET-10526", "LSS5648PPWR", "没有打开正好是LSS5648PPWR的规格栏。LS前缀、PWR和连字符没有去掉。"),
    gone("NET-10527", "QuidwayS5624P", "官网没有正好是QuidwayS5624P的规格栏。Quidway前缀没有去掉，也没有并进S5624P。"),
    miss("NET-10528", "S5600", S5600,
         "安装手册列出S5600-26C、S5600-50C等具体型号，不是整串S5600。没有把某一栏的口数写成系列口，也没有并进S5620。"),
    gone("NET-10529", "S560050CPWR", "安装手册型号列是S5600-50C-PWR，有连字符，不是整串S560050CPWR。没有把口数写过来。"),
    gone("NET-10530", "S5620", "没有打开正好是S5620的规格栏。没有并进S5600。"),
    miss("NET-10531", "LS580032CH3", S5800,
         "安装手册型号列是S5800-32C，有连字符，不是整串LS580032CH3。LS前缀和H3后缀没有去掉，没有把口数写过来。"),
    miss("NET-10532", "LS580032FH3", S5800,
         "安装手册型号列是S5800-32F，有连字符，不是整串LS580032FH3。LS前缀和H3后缀没有去掉，没有把口数写过来。"),
    miss("NET-10533", "LS580056CH3", S5800,
         "安装手册型号列是S5800-56C，有连字符，不是整串LS580056CH3。LS前缀和H3后缀没有去掉，没有把口数写过来。"),
    miss("NET-10534", "S5800", S5800,
         "安装手册列出S5800-32C、S5800-56C等具体型号，不是整串S5800。没有把某一栏的口数写成系列口，也没有并进S5800-EI或S5800-F。"),
    exact("NET-10535", "S5800-32C", S5800, P32,
          "安装手册表头正好是S5800-32C。这一列是24个10/100/1000Base-T以太网口、4个SFP+口。静态67W，满负荷105W。英文安装手册同一型号口数、重量、尺寸和功耗相同。接口模块扩展卡插槽、USB和Console不是固定口。页面只写了1U高挂耳，挂耳没有当成机箱高度，43.6mm没有当成机架高度。没有抄S5800-32C-EI，也没有抄到LS580032CH3或S5800。",
          [port(P32), power("静态67W"), power("满负荷105W")]),
    exact("NET-10537", "S5800-32C-PWR", S5800, P32P,
          "安装手册表头正好是S5800-32C-PWR。这一列是24个10/100/1000Base-T以太网口（支持PoE功能）、4个SFP+口。静态直流64W、交流85W，满负荷直流870W、交流598W，交流和直流不同，没有写功耗。满负荷单元格里的PoE输出没有另写成整机功耗。英文安装手册同一型号数字相同。页面只写了1U高挂耳，挂耳没有当成机箱高度。",
          [port(P32P)]),
    miss("NET-10538", "S580032F", S5800,
         "安装手册型号列是S5800-32F，有连字符，不是整串S580032F。没有把口数写过来。"),
    exact("NET-10539", "S5800-54S", S5800, P54,
          "安装手册表头正好是S5800-54S。这一列是48个10/100/1000Base-T以太网口、6个SFP+口。静态105W，满负荷交流130W、直流130W，交流和直流相同。英文安装手册同一型号口数、重量、尺寸和功耗相同。管理用以太网口、USB和Console不是固定口。页面只写了1U高挂耳，挂耳没有当成机箱高度。",
          [port(P54), power("静态105W"), power("满负荷交流130W、直流130W")]),
    exact("NET-10540", "S5800-56C", S5800, P56,
          "安装手册表头正好是S5800-56C。这一列是48个10/100/1000Base-T以太网口、4个SFP+口。静态102W，满负荷163W。英文安装手册同一型号口数、重量、尺寸和功耗相同。接口模块扩展卡插槽、USB和Console不是固定口。页面只写了1U高挂耳，挂耳没有当成机箱高度。没有抄到LS580056CH3。",
          [port(P56), power("静态102W"), power("满负荷163W")]),
    exact("NET-10543", "S5800-56C-PWR", S5800, P56P,
          "安装手册表头正好是S5800-56C-PWR。这一列是48个10/100/1000Base-T以太网口（支持PoE功能）、4个SFP+口。静态直流107W、交流131W，满负荷直流973W、交流673W，交流和直流不同，没有写功耗。满负荷单元格里的PoE输出没有另写成整机功耗。英文安装手册同一型号数字相同。页面只写了1U高挂耳，挂耳没有当成机箱高度。",
          [port(P56P)]),
    exact("NET-10544", "S5800-60C-PWR", S5800, P60,
          "安装手册表头正好是S5800-60C-PWR。这一列是48个10/100/1000Base-T以太网口（支持PoE功能）、4个100/1000Base-X SFP口。静态直流94W、交流96W，满负荷交流和直流数字不同，没有写功耗。满负荷单元格里的PoE输出没有另写成整机功耗。英文安装手册同一型号数字相同。页面只写了2U高挂耳，挂耳没有当成机箱高度，86.1mm没有当成机架高度。",
          [port(P60)]),
    miss("NET-10545", "S5800-EI", S5800,
         "S5800-EI安装指导列出S5800-32C-EI等具体型号，不是整串S5800-EI。没有把某一栏的口数写成系列口，也没有并进S5800。"),
    miss("NET-10546", "S5800-F", S5800,
         "打开的安装手册是S5800系列具体型号，不是整串S5800-F。没有把某一栏的口数写成系列口，也没有并进S5800。"),
    miss("NET-10547", "S5810", S5810,
         "安装手册列出S5810-50S等具体型号，不是整串S5810。没有把某一栏的口数写成系列口，也没有并进S581050S。"),
    miss("NET-10548", "S581050S", S5810,
         "安装手册型号列是S5810-50S，有连字符，不是整串S581050S。没有把口数写过来。"),
    miss("NET-10550", "WS5810-WiNet", WS5810,
         "产品页列出WS5810-28P-WiNet，不是整串WS5810-WiNet。没有把已有规格的WS581028PWiNet口数写过来，也没有并进WS5820-WiNet或WS5850-WiNet。"),
    gone("NET-10551", "S5820V2", "版本说明列出S5820V2具体型号，不是整串S5820V2。没有把某一栏的口数写成系列口，也没有并进S5820X。"),
    miss("NET-10557", "S5820X", S5820X,
         "安装手册列出S5820X-26S、S5820X-28S、S5820X-28C，不是整串S5820X。没有把已有规格的口数写成系列口，也没有并进S5820V2。"),
    miss("NET-10562", "WS582028TPPOEWiNet", WS5820,
         "产品规格表头是WS5820-28TP-POE-WiNet，有连字符，不是整串WS582028TPPOEWiNet。没有把口数写过来。"),
    review("NET-10563", "WS5820-28X-POE-WiNet", WS5820,
           "产品规格表头正好是WS5820-28X-POE-WiNet，业务端口描述是24个10/100/1000BASE-T PoE+电口和4个1G/10G BASE-X SFP+口，没有写Combo。硬件描述同一型号写24个10/100/1000BASE-T自适应以太网端口，最后4个和对应的SFP口形成Combo口，另有4个SFP+口。端口描述对不上，整条待核，口数没有写入。没有抄WS582028XWiNet。"),
    miss("NET-10566", "WS5820-WiNet", WS5820,
         "产品规格列出WS5820-28X-POE-WiNet等具体型号，不是整串WS5820-WiNet。没有把某一栏的口数写成系列口，也没有并进WS5810-WiNet或WS5850-WiNet。"),
    miss("NET-10567", "S5830", S5830,
         "安装指导列出S5830-52SC和S5830-106S，不是整串S5830。没有把某一栏的口数写成系列口，也没有并进S5830V2。"),
    exact("NET-10568", "S5830-106S", S5830, P106,
          "安装指导附录表头正好是S5830-106S。这一列是96个10/100/1000Base-T自适应以太网口、10个SFP+口。静态最小283.5W，满负荷最大380W。英文安装指导同一型号口数、重量、尺寸和功耗相同。风扇功耗没有当成整机功耗。管理用以太网口和Console不是固定口。页面只写了2U高挂耳，挂耳没有当成机箱高度，86mm没有当成机架高度。",
          [port(P106), power("静态最小283.5W"), power("满负荷最大380W")]),
    exact("NET-10569", "S5830-52SC", S5830, P52,
          "安装指导附录表头正好是S5830-52SC。这一列是48个10/100/1000Base-T自适应以太网口、2个1000Base-X SFP口、2个SFP+口。附录写明最后两个电口和对应的SFP口形成Combo口，Combo没有另算成额外固定口。静态最小91.2W，满负荷最大128.6W。英文安装指导同一型号口数、重量、尺寸、功耗和Combo说明相同。风扇功耗没有当成整机功耗。接口模块扩展卡插槽不是固定口。页面只写了1U高挂耳，挂耳没有当成机箱高度，43.6mm没有当成机架高度。",
          [port(P52), power("静态最小91.2W"), power("满负荷最大128.6W")]),
    gone("NET-10570", "S5830V2", "没有打开正好是S5830V2的规格栏。没有并进S5830，也没有把已有规格的S5830V2-24S口数写过来。"),
    miss("NET-10572", "S5850", S5850,
         "产品页只列出S5850-54QS，不是整串S5850。没有把这一栏的口数写成系列口。"),
    review("NET-10573", "S5850-54QS", S5850,
           "中文产品页表头正好是S5850-54QS，外形尺寸440×360×44，工作环境温度0ºC～45ºC。英文安装指导同一型号尺寸43.6×440×360 mm，工作温度–5 to +45°C。高度和温度对不上，整条待核，口数没有写入。"),
    miss("NET-10576", "WS5850-WiNet", WS5850,
         "产品页列出WS5850-28X-WiNet等具体型号，不是整串WS5850-WiNet。没有把已有规格的WS585028XWiNet口数写过来，也没有并进WS5810-WiNet或WS5820-WiNet。"),
    gone("NET-10577", "S6250X-30QC-EI", "检索打开的是S6520X-30QC-EI，不是整串S6250X-30QC-EI。没有把口数写过来。"),
    miss("NET-10578", "S6300", S6300,
         "安装指导附录列出S6300-42QF、S6300-48S等具体型号，不是整串S6300。没有把某一栏的口数写成系列口，也没有并进S6300-F。"),
    exact("NET-10579", "S6300-42QF", S6300, Q42,
          "安装指导附录表头正好是S6300-42QF。这一列是40个SFP+口、2个QSFP+口。静态和满负荷的交流、直流功耗不同，没有写功耗。英文安装指导同一型号口数、重量、尺寸、温度和湿度相同。USB、Console、管理用以太网口和插槽不是固定口。页面没有写U，43.6mm没有当成机架高度。",
          [port(Q42)]),
    exact("NET-10580", "S6300-42QT", S6300, Q42T,
          "安装指导附录表头正好是S6300-42QT。这一列是8个SFP+口、2个QSFP+口、32个1/10GBase-T自适应以太网端口。满负荷交流和直流功耗不同，没有写功耗。英文安装指导同一型号口数、重量、尺寸、温度和湿度相同。USB、Console、管理用以太网口和插槽不是固定口。页面没有写U，43.6mm没有当成机架高度。",
          [port(Q42T)]),
    exact("NET-10581", "S6300-48S", S6300, Q48,
          "安装指导附录表头正好是S6300-48S。这一列是48个SFP+口。静态和满负荷的交流、直流功耗不同，没有写功耗。英文安装指导同一型号口数、重量、尺寸、温度和湿度相同。USB、Console、管理用以太网口和插槽不是固定口。页面没有写U，43.6mm没有当成机架高度。",
          [port(Q48)]),
    exact("NET-10582", "S6300-52QF", S6300, Q52,
          "安装指导附录表头正好是S6300-52QF。这一列是48个SFP+口、4个QSFP+口。静态和满负荷的交流、直流功耗不同，没有写功耗。英文安装指导同一型号口数、重量、尺寸、温度和湿度相同。USB、Console、管理用以太网口和插槽不是固定口。页面没有写U，43.6mm没有当成机架高度。",
          [port(Q52)]),
    miss("NET-10583", "S6300-F", S6300F,
         "产品页列出S6348-F和S6348T-F，不是整串S6300-F。没有把某一栏的口数写成系列口，也没有并进S6300。"),
    miss("NET-10584", "LS-6520-30SG-SI", S6520,
         "硬件描述表头是S6520-30SG-SI，没有LS-前缀，不是整串LS-6520-30SG-SI。LS-前缀没有去掉，没有把口数写过来。"),
    miss("NET-10585", "LS6520X54QCHI", S6520X,
         "硬件描述型号是S6520X-54QC-HI，有连字符，不是整串LS6520X54QCHI。LS前缀和连字符没有去掉，没有把口数写过来。"),
    gone("NET-10586", "QuidwayS6502", "官网写的是带空格的Quidway S6502或S6502，不是整串QuidwayS6502。空格没有去掉。"),
    gone("NET-10587", "QuidwayS6503(DC)", "官网没有正好是QuidwayS6503(DC)的规格栏。Quidway前缀、括号和DC没有去掉。"),
    gone("NET-10588", "QuidwayS6506AC", "官网没有正好是QuidwayS6506AC的规格栏。Quidway前缀和AC后缀没有去掉。"),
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
        if row["disposition"] != "完全匹配" and row["fields"]:
            raise RuntimeError(row["standard_id"])
    if len(ROWS) != 50 or len(seen) != len(set(seen)):
        raise RuntimeError((len(ROWS), len(set(seen))))
    if counts != {"完全匹配": 12, "仍未找到": 36, "待核": 2}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 22:
        raise RuntimeError(sum(len(row["fields"]) for row in ROWS))
    if any(count >= 30 for count in urls.values()):
        raise RuntimeError(max(urls, key=urls.get))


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


def field_snapshot(db: Session) -> dict:
    state = {}
    for spec_id in KEEP_FIELDS:
        rows = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == spec_id).order_by(DeviceSpecField.sort_order).all()
        state[spec_id] = tuple((row.field_name, row.field_value) for row in rows)
    return state


def racks_of(db: Session) -> dict:
    found = {}
    for model, expected in RACKS.items():
        item = db.query(NetworkDevice).filter(NetworkDevice.model == model, NetworkDevice.manufacturer == H3).one()
        if item.rack_units != expected:
            raise RuntimeError((model, item.rack_units))
        found[model] = item.rack_units
    return found


def apply(db: Session) -> list[int]:
    check_lists()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47463:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47463).model != "S5560-54F-EI-G":
        raise RuntimeError("47463")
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
    if unmapped(db) != 6001:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47463, True):
        raise RuntimeError(sequence)
    before = {row.standard_id: device_snapshot(row) for row in db.query(NetworkDevice).all()}
    kept_fields = field_snapshot(db)
    if kept_fields[47322] != (("端口", PORT_47322),):
        raise RuntimeError(kept_fields[47322])
    if kept_fields[47323] != (("机箱高度", "3U"), ("设备功耗", "最大功率350W")):
        raise RuntimeError(kept_fields[47323])
    if kept_fields[47324] != (("机箱高度", "4U"), ("设备功耗", "整机最大功耗434W")):
        raise RuntimeError(kept_fields[47324])
    if kept_fields[47355] != (("机箱高度", "38RU"),):
        raise RuntimeError(kept_fields[47355])
    if kept_fields[47386][0] != ("端口", "48个10/100Base-TX电口+2个10/100/1000Base-T电口+2个100/1000Base-X SFP光口"):
        raise RuntimeError(kept_fields[47386])
    if kept_fields[47390][0] != ("端口", "24个10/100/1000Base-T电口，2个1000Base-X SFP光口"):
        raise RuntimeError(kept_fields[47390])
    if kept_fields[47391][0] != ("端口", "48个10/100M电口和4个千兆SFP口"):
        raise RuntimeError(kept_fields[47391])
    if kept_fields[47395][0] != ("端口", "48个10/100Base-TX以太网口，2个1000Base-T以太网口，4个1000Base-X SFP口（其中2个和1000Base-T以太网口组成Combo口）"):
        raise RuntimeError(kept_fields[47395])
    if kept_fields[47410][0] != ("端口", "48个10/100/1000Base-T电口+4个100/1000Base-X SFP光口"):
        raise RuntimeError(kept_fields[47410])
    if kept_fields[47418][0] != ("端口", "48个10/100/1000Base-T电口+4个100/1000Base-X SFP光口"):
        raise RuntimeError(kept_fields[47418])
    if kept_fields[47442][0] != ("端口", "12个1G/10G BASE-T自适应以太网端口，4个SFP+口"):
        raise RuntimeError(kept_fields[47442])
    if kept_fields[47458] != (("端口", "48个10/100/1000Base-T以太网口，4个千兆SFP口，后4个10/100/1000Base-T以太网端口和对应的SFP口形成Combo口"), ("设备功耗", "静态55W"), ("设备功耗", "满负荷110W")):
        raise RuntimeError(kept_fields[47458])
    if kept_fields[47459] != (("端口", "48个10/100/1000BASE-T自适应以太网口，2个SFP口，2个SFP+口"),):
        raise RuntimeError(kept_fields[47459])
    if kept_fields[47463] != (("端口", "48个1000BASE-X SFP端口，4个1G/10G BASE-X SFP+端口"), ("设备功耗", "静态37W"), ("设备功耗", "满负荷64W")):
        raise RuntimeError(kept_fields[47463])
    rack_before = racks_of(db)
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer))
        if item.rack_units is not None:
            raise RuntimeError((row["standard_id"], item.rack_units))
    dump_database()
    new_ids = []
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
    if new_ids != list(range(47464, 47476)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47464
    for row in ROWS:
        if row["fields"]:
            expected[row["standard_id"]] = cursor
            cursor += 1
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9] or item.rack_units != old[10]:
            raise RuntimeError(row["standard_id"])
        if item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if item.spec_product_id != expected[row["standard_id"]] or item.spec_summary != row["summary"] or item.rack_units is not None:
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
    if field_snapshot(db) != kept_fields:
        raise RuntimeError("kept fields")
    if racks_of(db) != rack_before:
        raise RuntimeError("racks")
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    if unmapped(db) != 5989:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47475, True):
        raise RuntimeError("sequence")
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
    if detail.cell(6618, 2).value != "NET-10520" or detail.cell(6618, 4).value != "LSS560026F" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if pending.cell(378, 2).value != "NET-10507" or pending.max_row != 378 or third_sheet.max_row != 645 or alias.max_row != 40 or params.max_row != 9455:
        raise SystemExit(f"附表边界不对 {pending.max_row} {params.max_row}")
    if params.cell(9455, 2).value != "NET-10475":
        raise SystemExit("param tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (6221, 6618)}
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
        if row["disposition"] == "待核":
            pending_row = pending.max_row + 1
            for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending, pending_row, col, value)
    for row_index, old in kept.items():
        if [detail.cell(row_index, col).value for col in range(1, 17)] != old:
            raise SystemExit(f"已有行被改 {row_index}")
    if detail.cell(6618, 2).value != "NET-10520" or detail.cell(6619, 2).value != "NET-10521" or detail.cell(6668, 2).value != "NET-10588" or detail.cell(6669, 2).value:
        raise SystemExit("追加不对")
    if pending.max_row != 380 or pending.cell(379, 2).value != "NET-10563" or pending.cell(380, 2).value != "NET-10573":
        raise SystemExit(f"pending {pending.max_row}")
    if params.max_row != 9477 or params.cell(9456, 2).value != "NET-10535" or params.cell(9477, 2).value != "NET-10582":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 645 or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P6668"
    params.auto_filter.ref = "A1:H9477"
    pending.auto_filter.ref = "A1:F380"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 12，系列级参数 0，三方 0，仍未找到 36，待核 2，并入别名 0。口数只抄标题正好是这一款的那一栏。连字符、括号和后缀没有互并，已有机架高度没有改。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 12, 0, 0, 36, 2, 0)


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
