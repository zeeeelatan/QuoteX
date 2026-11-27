"""X86 服务器“形态 + 代际”标注与模板统计（1.3a-3 ②③）。

按主要品牌的命名规则，为清洗后 DC 表中的 X86 服务器型号标注形态、平台代际，
统计每个“形态 × 代际”模板的现有价格分布，并输出标准配置草案供业务确认。

用法：python scripts/x86_template_tagging.py
"""

import os
import re

import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "data", "数据治理", "DC基础数据_清洗后_20260929.xlsx")
OUT_DIR = os.path.join(ROOT, "data", "数据治理", "配置模板")
OUT = os.path.join(OUT_DIR, "X86服务器_形态代际标注_20260929.xlsx")

GENS = {
    "P1": "P1 ≤2008 早期至强",
    "P2": "P2 2009-2011 Nehalem/Westmere",
    "P3": "P3 2012-2013 Sandy/Ivy Bridge",
    "P4": "P4 2014-2016 Haswell/Broadwell",
    "P5": "P5 2017-2020 Skylake/Cascade Lake",
    "P6": "P6 2021-2022 Ice Lake/Milan",
    "P7": "P7 2023-2024 Sapphire/Emerald Rapids/Genoa",
    "P8": "P8 2025+ Granite Rapids/Turin",
}
ON_SALE = {"P7", "P8"}

F1S, F1U, F2U, FTWR, F4S, F8S = "单路", "1U双路", "2U双路", "塔式双路", "四路", "八路及以上"
FBL2, FBL4, FHD, FGPU, FSTO = "刀片节点(双路)", "刀片节点(四路)", "高密多节点", "GPU/AI服务器(不含GPU卡)", "存储型服务器"


def g(code):
    return GENS[code]


VIDEO_BRANDS = {"海康威视/HIKVISION", "大华/DAHUA", "当虹科技/Arcvideo", "易联易通/CDELINKS"}


def reclass(brand, series, m, remark):
    s = f"{series} {m}".upper()
    if brand in VIDEO_BRANDS:
        return "视频监控/音视频专用设备"
    if re.search(r"UCS ?6[2-4]\d\d", s):
        return "网络设备(Fabric Interconnect)"
    if re.search(r"UCS ?5108|UCS-SP-MINI|B5000.*机箱", s):
        return "刀箱"
    if re.search(r"^ULTRA \d|ULTRA ULTRA|PRIMEPOWER|^E2900", s) or (brand.startswith("甲骨文") and re.search(r"^ULTRA", str(m).upper())):
        return "小型机(安腾/SPARC)"
    if brand == "联想/Lenovo" and re.match(r"KR\d", str(m).upper()):
        return "ARM/Power/其他架构服务器"
    if re.search(r"PRECISION|THINKSTATION|工作站|RACK 7910|^R7610$|^T79[12]0$", s):
        return "工作站"
    if re.search(r"JBOD|JBD|D3284", s):
        return "存储扩展柜"
    mu = str(m).upper()
    if re.search(r"C7000|C3000|BLADESYSTEM|E9000|M1000E|MX7000|\bFX2|CHASSIS|SBE-|^X6000|^X6800|^X8000|^XH6000|B16000|B10000|B7800|^BLADECENTER|^S2[24]$|^T8730", mu):
        return "刀箱"
    if re.search(r"BL8[679]0|INTEGRITY|SUPERDOME|^RX\d|SPARC|NETRA|ULTRA ?TM|^T\d{4}|BLADE T\d", s) and "SUPERSERVER" not in s:
        return "小型机(安腾/SPARC)"
    if re.search(r"SRE-|BE[67]M|^CTI-|^DCM-|APIC|^UCS ?108", s):
        return "其他设备(模块/应用设备)"
    if re.search(r"APOLLO ?70|ATLAS|TAISHAN|KUNLUN G?2280|^2280|鲲鹏|飞腾|^JS\d|^QS\d|^PS\d|CS52\d0", s):
        return "ARM/Power/其他架构服务器"
    if re.search(r"\bUIS\b|UIS ", s) and re.search(r"UIS", str(m).upper()):
        return "超融合一体机"
    if "工控机" in str(remark):
        return "工控机"
    return ""


def hp(m):
    u = m.upper().replace(" ", "")
    gen = None
    mt = re.search(r"GEN(\d+)(PLUS)?|G(\d+)(P)?(?![A-Z0-9])", u)
    if mt:
        n = int(mt.group(1) or mt.group(3))
        plus = bool(mt.group(2))
        gen = {**{i: "P1" for i in range(1, 6)}, 6: "P2", 7: "P2", 8: "P3", 9: "P4", 10: "P5", 11: "P7", 12: "P8"}.get(n)
        if n == 10 and plus:
            gen = "P6"
    elif re.search(r"DL3[68]0P|DL388P|E5", u):
        gen = "P3"
    form = None
    if re.search(r"DL380A|XL2[79]0|XL675|XD\d|APOLLO6500", u):
        form = FGPU
    elif re.search(r"APOLLO4[25]\d\d|SL4540", u):
        form = FSTO
    elif re.search(r"^XL|APOLLO2000|^SL|^M\d00|MOONSHOT", u):
        form = FHD
    elif re.match(r"BL6\d\d", u):
        form = FBL4
    elif re.match(r"BL", u):
        form = FBL2
    elif re.match(r"DL(20|120|320|325|345)", u):
        form = F1S
    elif re.match(r"DL(60|160|165|360|365)", u):
        form = F1U
    elif re.match(r"DL(80|180|380|385|388|480)", u):
        form = F2U
    elif re.match(r"DL5\d\d", u):
        form = F4S
    elif re.match(r"DL(680|980)", u):
        form = F8S
    elif re.match(r"ML(10|30|110|310)", u):
        form = F1S
    elif re.match(r"ML(150|350|370)", u):
        form = FTWR
    return form, gen


DELL_GEN = {0: "P1", 1: "P2", 2: "P3", 3: "P4", 4: "P5", 5: "P6", 6: "P7", 7: "P8"}


def dell(m):
    u = m.upper().replace("POWEREDGE", "").replace(" ", "")
    mt = re.search(r"POWEREDGE ?(\d{4})", m.upper())
    if mt or re.fullmatch(r"(SC)?\d{4}", u):
        d = (mt.group(1) if mt else re.sub(r"\D", "", u))
        form = {"1": F1U, "2": F2U, "6": F4S}.get(d[0], None)
        if d in ("2900", "2800"):
            form = FTWR
        return form, "P1"
    mt = re.search(r"(MX|FC|XE|XR|R|T|M|C)(\d{3,4})", u)
    if not mt:
        return None, None
    p, d = mt.group(1), mt.group(2)
    gen = DELL_GEN.get(int(d[1])) if len(d) >= 2 else None
    a = d[0]
    if p == "R":
        if len(d) == 4:
            form = F1S if d[2] == "1" else ({"6": F1U, "7": F2U}.get(a, F2U))
        else:
            form = {"1": F1S, "2": F1S, "3": F1S, "4": F1U, "5": F2U, "6": F1U, "7": F2U, "8": F4S, "9": F4S}.get(a)
    elif p == "T":
        form = F1S if a in "123" else FTWR
    elif p in ("M", "MX", "FC"):
        form = FBL4 if (p == "M" and a in "89") or (p == "FC" and a == "8") else FBL2
    elif p == "C":
        form = FGPU if d.startswith("41") else FHD
    elif p == "XE":
        form = F2U if d.startswith("2") else FGPU
    else:
        form = F2U
    if p == "R" and re.search(rf"R{d}XA", u):
        form = FGPU
    elif p == "R" and re.search(rf"R{d}XD2", u):
        form = FSTO
    return form, gen


def lenovo_ibm(m, series):
    u = m.upper().replace(" ", "")
    s = str(series).upper()
    if re.search(r"XSERIES|NETFINITY|ESERVER", s + u):
        return (F2U, "P1")
    mt = re.search(r"X(3\d{3})(M(\d)|X([56]))?", u)
    if mt and ("SYSTEM X" in s or u.startswith("X3")):
        n = mt.group(1)
        form = {"10": F1S, "20": F1S, "25": F1S, "30": FTWR, "40": FTWR, "50": FTWR, "55": F1U, "53": F1U,
                "62": F2U, "63": F2U, "65": F2U, "66": F2U, "69": F2U, "75": F4S, "85": F4S, "95": F4S}.get(n[1:3])
        if mt.group(3):
            gen = {"2": "P2", "3": "P2", "4": "P3", "5": "P4", "6": "P4"}.get(mt.group(3))
        elif mt.group(4):
            gen = "P2" if mt.group(4) == "5" else "P3"
        else:
            gen = "P1"
        return form, gen
    mt = re.search(r"S([RT])(\d{2,3})(V(\d))?", u)
    if mt and ("THINKSYSTEM" in s or u.startswith(("SR", "ST"))):
        kind, n = mt.group(1), mt.group(2)
        gen = {None: "P5", "2": "P6", "3": "P7", "4": "P8"}.get(mt.group(4))
        if kind == "T":
            form = F1S if n in ("50", "58", "250", "258") else FTWR
        elif n in ("150", "250", "635", "655"):
            form = F1S
        elif n in ("530", "570", "630", "645"):
            form = F1U
        elif n in ("850", "860"):
            form = F4S
        elif n == "950":
            form = F8S
        elif n in ("670", "680", "780"):
            form = FGPU
        else:
            form = F2U
        return form, gen
    mt = re.search(r"RD(\d)(\d)(\d)", u)
    if mt:
        gen = {"3": "P3", "4": "P3", "5": "P4"}.get(mt.group(2))
        return (F1U if mt.group(1) in "34" else F2U), gen
    mt = re.search(r"HR6([35])0X", u)
    if mt:
        return (F1U if mt.group(1) == "3" else F2U), "P5"
    mt = re.search(r"^(HS|HX|LS)(\d+)", u)
    if mt:
        n = int(mt.group(2))
        gen = {20: "P1", 21: "P1", 22: "P2", 23: "P3", 41: "P1", 42: "P2"}.get(n, "P2" if mt.group(1) == "HX" else None)
        return FBL2, gen
    mt = re.search(r"^X(2[248]0|440|480|880|222|220)(M5)?(X6)?", u)
    if mt and ("FLEX" in s or "X6" in u or "M5" in u or u.startswith("X2")):
        gen = "P4" if mt.group(2) else "P3"
        return (FBL4 if mt.group(1) in ("440", "480", "880") else FBL2), gen
    mt = re.search(r"(NX|DX)360M(\d)", u)
    if mt:
        return FHD, {"2": "P2", "3": "P2", "4": "P3", "5": "P4"}.get(mt.group(2))
    fixed = {"SD330": (FHD, "P4"), "SD340": (FHD, "P4"), "SD350": (FHD, "P4"), "SD530": (FHD, "P5"), "SD630": (FHD, "P6"),
             "SD650": (FHD, "P5"), "SN550": (FBL2, "P5"), "SN850": (FBL4, "P5"), "TS140": (F1S, "P4"), "TS150": (F1S, "P5"),
             "TS250": (F1S, "P5"), "TD340": (FTWR, "P3"), "TD350": (FTWR, "P4"), "RS140": (F1S, "P4"), "RS160": (F1S, "P5"),
             "SE350": (F1S, "P5")}
    for k, v in fixed.items():
        if u.startswith(k):
            return v
    mt = re.match(r"W([AR])\d{4}G(\d)", u)
    if mt:
        return (FGPU if mt.group(1) == "A" else F2U), {"3": "P6", "5": "P7"}.get(mt.group(2))
    mt = re.match(r"(万全)?([RT])\d{3,4}.*G(\d)", u)
    if mt and ("万全" in s + u or s in ("THINKSYSTEM", "万全")):
        return (FTWR if mt.group(2) == "T" else None), {"4": "P1", "5": "P1", "6": "P2", "7": "P2"}.get(mt.group(3))
    return None, None


HW_GEN = {"2": "P3", "3": "P4", "5": "P5", "6": "P6", "7": "P7", "8": "P8"}


def huawei(m):
    u = m.upper().replace(" ", "").replace("-", "")
    mv = re.search(r"V(\d)", u)
    gen = HW_GEN.get(mv.group(1)) if mv else "P2"
    if u.startswith("H22H05"):
        return F2U, "P5"
    if re.match(r"G\d{3,4}|G560", u):
        return FGPU, gen
    if re.match(r"(CH|BH)2[24]2|CH242", u):
        return FBL4, gen
    if re.match(r"(CH|BH)\d", u):
        return FBL2, gen
    if re.match(r"(XH|DH)\d", u):
        return FHD, gen
    if "KUNLUN" in u or re.match(r"9\d{3}", u):
        return F8S, gen
    mt = re.search(r"(1288|2288|2285|2265|2298|2488|2485|2448|5288|5285|5885|5485|8100)", u)
    if not mt:
        return None, gen
    n = mt.group(1)
    form = {"1288": F1U, "2288": F2U, "2285": F2U, "2265": F2U, "2298": F2U, "5288": FSTO, "5285": FSTO,
            "2488": F4S, "2485": F4S, "2448": F4S, "5885": F4S, "5485": F4S, "8100": F8S}[n]
    return form, gen


def inspur(m):
    u = m.upper().replace(" ", "")
    mt = re.search(r"M(\d)", u)
    gen = {"2": "P2", "3": "P3", "4": "P4", "5": "P5", "6": "P6", "7": "P7", "8": "P8"}.get(mt.group(1)) if mt else None
    if re.search(r"A5\b|A5$", u):
        gen = "P6"
    ms = re.search(r"[AG]([67])$", u)
    if not gen and ms:
        gen = "P" + ms.group(1)
    if not gen and re.fullmatch(r"(NF|NP|NL)\d{2,4}[A-Z]{0,2}\d?(-[A-Z]+)?", u) and not re.match(r"SA", u):
        gen = "P1*"
    mt = re.match(r"(NF|SA|NP|NE|OB|SN)(\d)(\d)(\d{2})", u)
    if re.match(r"I\d{2}", u):
        return FHD, gen
    if re.match(r"NX\d", u):
        return FBL2, gen
    if not mt:
        return None, gen
    p, a, b = mt.group(1), mt.group(2), mt.group(3)
    if p == "NF" and a == "5" and b in ("4", "5", "6"):
        form = FGPU
    elif a == "8" or (p == "SA" and b == "4"):
        form = F4S
    elif a == "5" and b == "1":
        form = F1U
    elif a == "5" and b == "2":
        form = F2U
    elif a == "3":
        form = F1S
    else:
        form = None
    return form, gen


H3C_GEN = {"2": "P4", "3": "P5", "5": "P6", "6": "P7", "7": "P8"}


def h3c(m):
    u = m.upper().replace(" ", "")
    mg = re.search(r"G(\d)", u)
    mt = re.match(r"([RB])(\d{4})", u)
    if not mt:
        return None, None
    gen = H3C_GEN.get(mg.group(1)) if mg else "P4"
    p, n = mt.group(1), mt.group(2)
    if p == "B":
        return FBL2, gen
    form = {"2700": F1U, "2900": F2U, "4300": FSTO, "4400": FSTO, "4700": F1U, "4900": F2U, "4950": F2U,
            "4930": F2U, "5200": FGPU, "5300": FGPU, "5500": FGPU, "5350": FGPU, "6700": F4S, "6900": F4S,
            "6800": F4S, "6600": F4S, "8900": F8S}.get(n)
    return form, gen


def supermicro(m):
    u = m.upper().replace(" ", "")
    form = None
    if re.search(r"SBI|SBA|PROCESSORBLADE", u):
        form = FBL2
    elif re.search(r"SSG|STORAGE", u):
        form = FSTO
    elif re.search(r"\d{3,4}G[RPTAOUS]|GPU", u):
        form = FGPU
    elif re.search(r"TP|BT|TWIN", u):
        form = FHD
    gen = None
    amd = re.search(r"(?:AS|A\+SYS)-?[A-Z]?(\d)(\d)(\d)(\d)", u)
    if amd:
        a3, a4 = amd.group(3), amd.group(4)
        gen = {"5": "P7", "6": "P8"}.get(a4) or ({"1": "P5", "2": "P6"}.get(a3) if a4 == "4" else None)
        return form, gen
    mt = re.search(r"(\d)0(\d)(\d)[A-Z]", u)
    if mt:
        gen = {"7": "P3", "8": "P4", "9": "P5"}.get(mt.group(3))
    else:
        mt = re.search(r"(?:SYS|SSG|SBI|SERVER)-?[A-Z]?(\d)(\d)(\d)[A-Z]", u)
        if mt:
            gen = {"0": "P6", "1": "P7", "2": "P8"}.get(mt.group(3))
    return form, gen


M_GEN = {"1": "P1", "2": "P2", "3": "P3", "4": "P4", "5": "P5", "6": "P6", "7": "P7", "8": "P8"}


def cisco(m):
    u = m.upper().replace(" ", "").replace("-", "")
    mg = re.search(r"M(\d)", u)
    gen = M_GEN.get(mg.group(1)) if mg else None
    mt = re.search(r"([BCX])(\d{3})", u)
    if not mt:
        return None, gen
    p, n = mt.group(1), mt.group(2)
    if p == "B":
        return (FBL4 if n.startswith("4") else FBL2), gen
    if p == "X":
        return FBL2, gen
    form = {"220": F1U, "225": F1U, "240": F2U, "245": F2U, "250": F2U, "260": F2U, "460": F4S, "480": FGPU, "125": FHD}.get(n)
    return form, gen


def fujitsu(m):
    u = m.upper().replace(" ", "")
    mg = re.search(r"(S|M)(\d)$|(S|M)(\d)(?![0-9])", u)
    gen = None
    if mg:
        k, n = (mg.group(1) or mg.group(3)), (mg.group(2) or mg.group(4))
        gen = {"S": {"5": "P2", "6": "P2", "7": "P3", "8": "P4"}, "M": {"1": "P4", "2": "P4", "4": "P5", "5": "P5", "6": "P6", "7": "P7"}}[k].get(n)
    mt = re.search(r"(RX|TX|BX|CX)(\d+)", u)
    if not mt:
        return None, gen
    p, n = mt.group(1), mt.group(2)
    if p in ("BX",):
        return FBL2, gen
    if p == "CX":
        return FHD, gen
    if p == "TX":
        return (F1S if n[0] in "12" else FTWR), gen
    if n.startswith(("100", "13", "1330")):
        form = F1S
    elif n.startswith(("200", "2530", "25")) and not n.startswith("2540"):
        form = F1U
    elif n.startswith(("300", "350", "2540", "2520")):
        form = F2U
    elif n.startswith(("4", "6")):
        form = F4S
    else:
        form = None
    return form, gen


def oracle(m):
    u = m.upper().replace(" ", "")
    mt = re.search(r"X(\d)-(\d)(L)?", u)
    if mt:
        gen = {"2": "P2", "3": "P3", "4": "P3", "5": "P4", "6": "P4", "7": "P5", "8": "P5", "9": "P6"}.get(mt.group(1))
        s = mt.group(2)
        form = {"2": F2U if mt.group(3) else F1U, "4": F4S, "8": F8S}.get(s)
        return form, gen
    mt = re.search(r"X4(\d)(\d)0(M(\d))?", u)
    if mt:
        gen = {"2": "P2", "3": "P3"}.get(mt.group(4) or "", "P1")
        form = {"1": F1U, "2": F2U, "4": F4S, "5": F4S, "6": F4S, "8": F8S}.get(mt.group(1))
        return form, gen
    return None, None


def sugon(m):
    u = m.upper().replace(" ", "")
    mg = re.search(r"G(\d{2})", u)
    gen = {"10": "P3", "20": "P4", "30": "P5"}.get(mg.group(1)) if mg else None
    mt = re.search(r"([IAHWX]|CB|CX|TC|BX)(\d)(\d)(\d)", u.replace("天阔", ""))
    if not mt:
        return None, gen
    p, a, b = mt.group(1), mt.group(2), mt.group(3)
    if p in ("CB", "CX", "TC", "BX"):
        return FBL2, gen
    if p == "W":
        return FTWR, gen
    if p == "X":
        return FGPU, gen
    if a == "9":
        return F8S, gen
    if a == "8":
        return F4S, gen
    if b == "4":
        return FSTO, gen
    if b == "1":
        return F1U, gen
    if b == "2":
        return F2U, gen
    return None, gen


def nettrix(m):
    u = m.upper().replace(" ", "")
    mg = re.search(r"G(\d)\d", u)
    gen = {"3": "P5", "4": "P6", "5": "P7"}.get(mg.group(1)) if mg else None
    if re.match(r"BX", u):
        return FBL2, gen
    if re.match(r"X6", u):
        return FGPU, gen
    mt = re.match(r"[RE](\d)(\d)0", u)
    if not mt:
        return None, gen
    if mt.group(1) == "8":
        return F4S, gen
    return (F1U if mt.group(2) == "1" or u.startswith("R42") else F2U), gen


def qct(m):
    u = m.upper().replace(" ", "")
    gen = None
    mt = re.match(r"D(\d)(\d)", u)
    if mt:
        gen = {("5", "1"): "P4", ("5", "2"): "P5", ("5", "3"): "P6", ("5", "4"): "P7",
               ("4", "3"): "P6", ("4", "4"): "P7"}.get((mt.group(1), mt.group(2)))
    if re.match(r"(T4|S\d{3}|X1\d)", u) or "NODE" in u:
        return FHD, gen
    if re.search(r"D\d\dG|D7\d", u):
        return FGPU, gen
    if "-1U" in u or u.endswith("1U"):
        return F1U, gen
    if "-2U" in u:
        return F2U, gen
    return None, gen


def yunke(m):
    u = m.upper().replace("YK", "").strip()
    mt = re.search(r"SR(\d{3,4}[A-Z]*\d?)", u.replace(" ", ""))
    return dell("R" + mt.group(1)) if mt else (None, None)


def zte(m):
    u = m.upper().replace(" ", "")
    mg = re.search(r"G(\d)", u)
    gen = {"2": "P4", "3": "P4", "4": "P5", "5": "P6"}.get(mg.group(1)) if mg else None
    if re.match(r"EC\d", u):
        return FBL2, gen
    mt = re.match(r"R(\d)(\d)", u)
    if not mt:
        return None, gen
    form = {"52": F1U, "53": F2U, "85": F4S, "89": F4S}.get(mt.group(1) + mt.group(2))
    return form, gen


def by_remark(remark):
    r = str(remark)
    if "刀片" in r:
        return FBL2
    if "塔式" in r:
        return FTWR
    if re.search(r"AI|GPU|人工智能", r, re.I):
        return FGPU
    if re.search(r"4U|4路", r):
        return F4S if "4路" in r else FSTO
    if "1U" in r:
        return F1U
    if "2U" in r:
        return F2U
    return None


RULES = {
    "惠普&慧与/HP&HPE": lambda m, s: hp(m),
    "戴尔&易安信/DELL&EMC": lambda m, s: dell(m),
    "联想/Lenovo": lenovo_ibm,
    "国际商业机器/IBM": lenovo_ibm,
    "华为/HUAWEI": lambda m, s: huawei(m),
    "超聚变/XFusion": lambda m, s: huawei(m),
    "浪潮/Inspur": lambda m, s: inspur(m),
    "新华三/H3C": lambda m, s: h3c(m),
    "超微/SuperMicro": lambda m, s: supermicro(m),
    "思科/Cisco": lambda m, s: cisco(m),
    "富士通/Fujitsu": lambda m, s: fujitsu(m),
    "甲骨文&SUN/ORACLE&SUN": lambda m, s: oracle(m),
    "曙光/Sugon": lambda m, s: sugon(m),
    "中科可控/Suma": lambda m, s: (sugon(m)[0], None),
    "宁畅/Nettrix": lambda m, s: nettrix(m),
    "云达/QCT": lambda m, s: qct(m),
    "神州云科/Yunke China": lambda m, s: yunke(m),
    "中兴/ZTE": lambda m, s: zte(m),
}


def tag(row):
    brand, series, m, remark = row["厂商"], row["设备系列"] or "", str(row["设备型号"]), row["备注"]
    rc = reclass(brand, series, m, remark)
    form = gen = None
    basis = []
    if brand in RULES:
        form, gen = RULES[brand](m, series)
        if form or gen:
            basis.append("品牌命名规则")
    inferred = bool(gen and gen.endswith("*"))
    if inferred:
        gen = gen.rstrip("*")
        basis.append("代际为推断（无代际后缀的早期型号）")
    if not form:
        form = by_remark(remark)
        if form:
            basis.append("备注关键字")
    conf = "高" if form and gen and not inferred else ("中" if form or gen else "未识别")
    if rc:
        conf = "建议改类"
    return pd.Series({
        "建议改类": rc, "形态": form or "", "代际": g(gen) if gen else "",
        "在售/停产": ("在售" if gen in ON_SALE else "停产") if gen else "",
        "识别依据": "、".join(basis), "识别结果": conf,
    })


# 标准配置草案：形态 × 代际 → 部件与数量（规格为该代主流中端档，价格在部件全新价格表中取）
CPU = {
    "P1": "Xeon E5430 4核", "P2": "Xeon X5650 6核", "P3": "Xeon E5-2620 v2 6核", "P4": "Xeon E5-2650 v4 12核",
    "P5": "Xeon Gold 5218 16核", "P6": "Xeon Gold 5318Y 24核", "P7": "Xeon Gold 6430 32核", "P8": "Xeon 6 6530P 32核",
}
CPU_1S = {
    "P1": "Xeon 3000系列 4核", "P2": "Xeon X3430 4核", "P3": "Xeon E3-1220 v2 4核", "P4": "Xeon E3-1230 v5 4核",
    "P5": "Xeon E-2224 4核", "P6": "Xeon E-2314 4核", "P7": "Xeon E-2434 4核", "P8": "Xeon 6300系列 4核",
}
CPU_4S = {
    "P1": "Xeon 7400系列 6核", "P2": "Xeon E7-4820 8核", "P3": "Xeon E7-4820 v2 8核", "P4": "Xeon E7-4830 v4 14核",
    "P5": "Xeon Gold 6230 20核", "P6": "Xeon Gold 6330H 24核", "P7": "Xeon Platinum 8444H 16核", "P8": "Xeon 6 6724P 16核",
}
MEM = {
    "P1": ("DDR2 FB-DIMM 2GB", 8), "P2": ("DDR3 RDIMM 8GB", 6), "P3": ("DDR3 RDIMM 16GB", 8),
    "P4": ("DDR4-2400 RDIMM 16GB", 8), "P5": ("DDR4-2933 RDIMM 32GB", 8), "P6": ("DDR4-3200 RDIMM 32GB", 8),
    "P7": ("DDR5-4800 RDIMM 32GB", 8), "P8": ("DDR5-6400 RDIMM 32GB", 8),
}
HDD = {
    "P1": ("2.5寸 SAS 146GB 10K", 2), "P2": ("2.5寸 SAS 300GB 10K", 3), "P3": ("2.5寸 SAS 600GB 10K", 4),
    "P4": ("2.5寸 SAS 1.2TB 10K", 4), "P5": ("2.5寸 SAS 2.4TB 10K", 4), "P6": ("2.5寸 SAS 2.4TB 10K", 4),
    "P7": ("2.5寸 SAS 2.4TB 10K", 4), "P8": ("2.5寸 NVMe SSD 3.84TB", 4),
}
BOOT = {"P5": "2.5寸 SATA SSD 480GB", "P6": "M.2 SATA SSD 480GB", "P7": "M.2 NVMe SSD 480GB", "P8": "M.2 NVMe SSD 960GB"}
RAID = {"P1": "RAID卡 256MB缓存", "P2": "RAID卡 512MB缓存", "P3": "RAID卡 1GB缓存", "P4": "RAID卡 2GB缓存",
        "P5": "RAID卡 2GB缓存", "P6": "RAID卡 4GB缓存", "P7": "RAID卡 4GB缓存", "P8": "RAID卡 8GB缓存"}
NIC = {"P1": "板载千兆×2", "P2": "板载千兆×4", "P3": "板载千兆×4", "P4": "万兆双口网卡", "P5": "万兆双口网卡",
       "P6": "25G双口网卡", "P7": "25G双口网卡", "P8": "25G双口网卡"}
PSU = {"P1": "电源 800W", "P2": "电源 750W", "P3": "电源 750W", "P4": "电源 750W", "P5": "电源 800W",
       "P6": "电源 1200W", "P7": "电源 1400W", "P8": "电源 1500W"}


def std_config(form, gen):
    cpu, cpu_n = CPU[gen], 2
    mem, mem_n = MEM[gen]
    hdd, hdd_n = HDD[gen]
    boot_n, psu_n, raid_n = (2 if gen in BOOT else 0), 2, 1
    note = ""
    if form == F1S:
        cpu, cpu_n, mem_n, hdd_n, psu_n = CPU_1S[gen], 1, 2, 2, 1
        boot_n = 0
    elif form == F1U:
        hdd_n = 2
    elif form in (F4S, F8S):
        cpu, cpu_n = CPU_4S[gen], 4 if form == F4S else 8
        mem_n = mem_n * (2 if form == F4S else 4)
        psu_n = 2 if form == F4S else 4
    elif form in (FBL2, FBL4, FHD):
        hdd, hdd_n, psu_n = HDD["P3"][0] if gen in ("P1", "P2", "P3") else "2.5寸 SATA SSD 480GB", 2, 0
        boot_n = 0
        if form == FBL4:
            cpu, cpu_n, mem_n = CPU_4S[gen], 4, mem_n * 2
        note = "电源、风扇、管理与交换模块计入刀箱/机框；高密机型按单节点计"
    elif form == FGPU:
        mem_n = mem_n * 2
        psu_n = 4
        note = "GPU 卡另按 gpu_price 计价"
    elif form == FSTO:
        hdd, hdd_n = "3.5寸 NL-SAS 8TB 7.2K" if gen not in ("P1", "P2", "P3") else "3.5寸 NL-SAS 2TB 7.2K", 12
    return {
        "CPU规格": cpu, "CPU数量": cpu_n, "内存规格": mem, "内存数量": mem_n,
        "数据盘规格": hdd, "数据盘数量": hdd_n, "系统盘规格": BOOT.get(gen, ""), "系统盘数量": boot_n,
        "RAID卡": RAID[gen] if raid_n and hdd_n else "", "网卡": NIC[gen], "电源规格": PSU[gen], "电源数量": psu_n,
        "准系统": "机箱+主板+风扇+背板（按形态一个价）", "备注": note,
    }


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    d = pd.read_excel(SRC)
    x = d[d["设备三级分类"] == "X86服务器"].copy()
    x["设备系列"] = x["设备系列"].where(x["设备系列"].notna(), None)
    t = x.apply(tag, axis=1)
    x = pd.concat([x, t], axis=1)

    cols = ["厂商", "设备系列", "设备型号", "备注", "整机价格", "设备档次", "建议改类", "形态", "代际", "在售/停产", "识别依据", "识别结果"]
    tagged = x[cols].sort_values(["识别结果", "厂商", "设备型号"])

    ok = x[(x["建议改类"] == "") & (x["形态"] != "") & (x["代际"] != "")]
    tpl = ok.groupby(["形态", "代际"]).agg(
        型号数=("设备型号", "size"),
        P10=("整机价格", lambda s: s.quantile(0.1)),
        中位价=("整机价格", "median"),
        P90=("整机价格", lambda s: s.quantile(0.9)),
        不同价格个数=("整机价格", "nunique"),
        示例型号=("设备型号", lambda s: "、".join(s.drop_duplicates().head(6).astype(str))),
    ).reset_index()
    tpl = tpl.sort_values(["形态", "代际"])

    form_price = ok.groupby("形态")["整机价格"].median()
    cfg_rows = []
    for _, r in tpl.iterrows():
        gen = r["代际"][:2]
        cfg_rows.append({"模板编号": f"X86-{r['形态']}-{gen}", "形态": r["形态"], "代际": r["代际"],
                         "型号数": r["型号数"], "现有价格中位数": r["中位价"], **std_config(r["形态"], gen),
                         "确认意见": ""})
    cfg = pd.DataFrame(cfg_rows)

    ok = ok.assign(产品线=ok["设备型号"].astype(str).str.upper().str.replace(
        r"[\s-]*(GEN\s?\d+(\s?PLUS)?|G\d+P?|V\d|M\d|X[56])(?![A-Z0-9])", "", regex=True).str.strip())
    same_price = ok.groupby(["厂商", "产品线"]).agg(
        代际数=("代际", "nunique"), 不同价格个数=("整机价格", "nunique"), 型号数=("设备型号", "size"),
        价格=("整机价格", lambda s: "、".join(str(int(v)) for v in sorted(s.unique())[:5])),
        涉及代际=("代际", lambda s: "、".join(sorted({v[:2] for v in s}))),
    ).reset_index()
    same_price = same_price[(same_price["代际数"] >= 2) & (same_price["不同价格个数"] == 1)].sort_values(["代际数", "型号数"], ascending=False)

    summary = pd.DataFrame([
        ("X86服务器行数", len(x)),
        ("形态与代际均已识别", int(((x["识别结果"] == "高")).sum())),
        ("只识别出形态或代际", int((x["识别结果"] == "中").sum())),
        ("未识别", int((x["识别结果"] == "未识别").sum())),
        ("建议改类（非X86服务器）", int((x["识别结果"] == "建议改类").sum())),
        ("模板数（形态 × 代际，有型号的组合）", len(tpl)),
        ("跨代同价的产品线（跨 2 代以上、只有 1 个价格）", len(same_price)),
        ("其中涉及型号数", int(same_price["型号数"].sum())),
    ], columns=["项目", "数量"])
    rc_sum = x[x["建议改类"] != ""].groupby("建议改类").size().rename("行数").reset_index()
    brand_cov = x.groupby("厂商")["识别结果"].value_counts().unstack(fill_value=0)
    brand_cov["合计"] = brand_cov.sum(axis=1)
    brand_cov = brand_cov.sort_values("合计", ascending=False).reset_index()

    todo = x[x["识别结果"].isin(["未识别", "中"])][cols].sort_values("整机价格", ascending=False).copy()
    todo["确认形态"] = ""
    todo["确认代际"] = ""
    todo["确认意见"] = ""

    gen_legend = pd.DataFrame([(k, v, "在售" if k in ON_SALE else "停产") for k, v in GENS.items()], columns=["代码", "平台代际", "在售/停产"])

    with pd.ExcelWriter(OUT, engine="openpyxl") as w:
        summary.to_excel(w, sheet_name="汇总", index=False)
        rc_sum.to_excel(w, sheet_name="汇总", index=False, startrow=len(summary) + 2)
        gen_legend.to_excel(w, sheet_name="代际说明", index=False)
        cfg.to_excel(w, sheet_name="标准配置草案", index=False)
        tpl.to_excel(w, sheet_name="模板价格分布", index=False)
        same_price.to_excel(w, sheet_name="跨代同价系列", index=False)
        todo.to_excel(w, sheet_name="待人工确认", index=False)
        brand_cov.to_excel(w, sheet_name="按厂商识别情况", index=False)
        tagged.to_excel(w, sheet_name="型号标注明细", index=False)

    wb = load_workbook(OUT)
    yellow = PatternFill("solid", fgColor="FFF2CC")
    for ws in wb.worksheets:
        ws.freeze_panes = "A2"
        for c in ws[1]:
            c.font = Font(name="Arial", bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="1F4E78")
            c.alignment = Alignment(vertical="center", wrap_text=True)
        for i, col in enumerate(ws.columns, 1):
            width = max(len(str(c.value)) if c.value is not None else 0 for c in col)
            ws.column_dimensions[get_column_letter(i)].width = min(max(10, width * 1.4), 50)
        if ws.title in ("标准配置草案", "型号标注明细", "模板价格分布", "待人工确认"):
            ws.auto_filter.ref = ws.dimensions
    ws = wb["待人工确认"]
    head = [c.value for c in ws[1]]
    forms = [F1S, F1U, F2U, FTWR, F4S, F8S, FBL2, FBL4, FHD, FGPU, FSTO, "非X86服务器"]
    dv_form = DataValidation(type="list", formula1='"' + ",".join(forms) + '"', allow_blank=True)
    dv_gen = DataValidation(type="list", formula1='"' + ",".join(GENS) + ',无法确定"', allow_blank=True)
    ws.add_data_validation(dv_form)
    ws.add_data_validation(dv_gen)
    last = ws.max_row
    for name, dv in (("确认形态", dv_form), ("确认代际", dv_gen), ("确认意见", None)):
        col = get_column_letter(head.index(name) + 1)
        if dv:
            dv.add(f"{col}2:{col}{last}")
        for r in range(2, last + 1):
            ws[f"{col}{r}"].fill = yellow
    ws = wb["标准配置草案"]
    ci = [c.value for c in ws[1]].index("确认意见") + 1
    for r in range(2, ws.max_row + 1):
        ws.cell(r, ci).fill = yellow
    for name in ("模板价格分布", "标准配置草案"):
        ws = wb[name]
        for c in ws[1]:
            if c.value in ("P10", "中位价", "P90", "现有价格中位数"):
                for r in range(2, ws.max_row + 1):
                    ws.cell(r, c.column).number_format = "#,##0"
    wb.save(OUT)

    print(OUT)
    print(summary.to_string(index=False))
    print(rc_sum.to_string(index=False))
    print(brand_cov.head(15).to_string(index=False))
    print(tpl.drop(columns="示例型号").to_string(index=False))
    print(same_price.head(15).to_string(index=False))


if __name__ == "__main__":
    main()
