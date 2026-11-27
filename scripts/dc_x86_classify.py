#!/usr/bin/env python3
"""把非联想主机设备归到现有标准配置模板。

对得上形态和代际的，给出模板、档次、代际，核实状态为官方型号。
对不上的不定价，核实状态为待核，价格由上层保留原价。
发布日期只给代际代表年，不编停产和停保。
"""
from __future__ import annotations

import re

GEN_YEAR = {
    "OLD": 2006, "NHM": 2010, "SNB": 2012, "HSW": 2015, "SKL": 2017,
    "CL": 2019, "ICX": 2021, "SPR": 2023, "XEON6": 2024, "E": 2019,
    "AMD": 2019, "AMD9": 2023, "HYGON": 2020, "FT": 2020, "EDGE": 2018,
    "KP": 2019, "KP916": 2019, "ALTRA": 2020, "FT64": 2019, "S2500": 2020, "LS3B": 2019,
}
D5 = {"SPR", "XEON6", "AMD9"}
SOCKETS = {
    "T-1U2S-D4": 2, "T-2U2S-D4": 2, "T-1U2S-D5": 2, "T-2U2S-D5": 2,
    "T-4S-2U": 4, "T-4S-4U": 4, "T-4S-2U-D5": 4, "T-4S-4U-D5": 4,
    "T-8S": 8, "T-8S-D5": 8, "T-GPU-ICX": 2, "T-GPU-D5": 2, "T-GPU8-D5": 2,
    "T-1U1S-E": 1, "T-TWR1S": 1, "T-TWR2S": 2, "T-TWR2S-D5": 2,
    "T-1U1S-AMD": 1, "T-2U1S-AMD": 1, "T-1U1S-AMD-D5": 1, "T-2U1S-AMD-D5": 1,
    "T-HD": 2, "T-HD-D5": 2, "T-LC": 2, "T-LC-D5": 2,
    "T-BL2": 2, "T-BL4": 4, "T-BL2-D5": 2, "T-BL4-D5": 4,
    "T-EDGE": 1, "T-WS1": 1, "T-WS2": 2,
}
CAT = {
    "1u2s": "主流机架(1-2路)", "2u2s": "主流机架(1-2路)", "2u4u": "主流机架(1-2路)",
    "1u1s": "入门单路", "twr1": "塔式", "twr2": "塔式",
    "4s2u": "多路(4/8路)", "4s4u": "多路(4/8路)", "8s": "多路(4/8路)",
    "gpu": "GPU", "hd": "高密", "bl2": "刀片", "bl4": "刀片",
    "1u1a": "入门单路", "2u1a": "主流机架(1-2路)",
    "ws1": "工作站", "ws2": "工作站", "edge": "边缘",
}
U_OF = {
    "1u2s": 1, "1u1s": 1, "1u1a": 1, "2u2s": 2, "2u1a": 2, "2u4u": 4,
    "4s2u": 2, "4s4u": 4, "gpu": 4, "bl2": None, "bl4": None,
    "twr1": None, "twr2": None, "hd": None, "8s": None, "ws1": None, "ws2": None, "edge": None,
}

# 原表里已经出现过该系列时，列出中间缺的代际。不把没出现的系列整表补进来。
SEQUENCES = {
    "联想/Lenovo": [
        ("ThinkSystem SR630", ["SR630", "SR630 V2", "SR630 V3"]),
        ("ThinkSystem SR650", ["SR650", "SR650 V2", "SR650 V3", "SR650 V4"]),
        ("ThinkSystem SR850", ["SR850", "SR850 V2", "SR850 V3"]),
        ("ThinkSystem SR860", ["SR860", "SR860 V2", "SR860 V3"]),
    ],
    "惠普&慧与/HP&HPE": [
        ("ProLiant DL360", ["DL360 Gen8", "DL360 Gen9", "DL360 Gen10", "DL360 Gen10 Plus", "DL360 Gen11"]),
        ("ProLiant DL380", ["DL380 Gen8", "DL380 Gen9", "DL380 Gen10", "DL380 Gen10 Plus", "DL380 Gen11"]),
    ],
    "戴尔&易安信/DELL&EMC": [
        ("PowerEdge R640/R650/R660", ["R640", "R650", "R660"]),
        ("PowerEdge R740/R750/R760", ["R740", "R750", "R760"]),
    ],
    "浪潮/Inspur": [
        ("NF5180", ["NF5180M5", "NF5180M6", "NF5180M7"]),
        ("NF5280", ["NF5280M5", "NF5280M6", "NF5280M7"]),
    ],
    "华为/HUAWEI": [
        ("FusionServer 2288H", ["2288H V3", "2288H V5", "2288H V6"]),
    ],
    "超聚变/XFusion": [
        ("FusionServer 2288H", ["2288H V5", "2288H V6", "2288H V7"]),
    ],
    "新华三/H3C": [
        ("UniServer R4900", ["R4900 G2", "R4900 G3", "R4900 G5", "R4900 G6"]),
    ],
}

DELL_GEN = {0: "NHM", 1: "NHM", 2: "SNB", 3: "HSW", 4: "SKL", 5: "ICX", 6: "SPR", 7: "XEON6"}
LATEST = "未写明代际，按该型号支持的最后一代"
HPE_GEN = {
    "G5": "OLD", "G6": "NHM", "G7": "NHM", "G8": "SNB", "GEN8": "SNB",
    "G9": "HSW", "GEN9": "HSW", "GEN10": "SKL", "GEN10PLUS": "ICX",
    "GEN11": "SPR", "GEN12": "XEON6",
}
INSPUR_M = {1: "NHM", 2: "SNB", 3: "HSW", 4: "SKL", 5: "CL", 6: "ICX", 7: "SPR"}
HUAWEI_V = {1: "NHM", 2: "SNB", 3: "HSW", 5: "CL", 6: "ICX", 7: "SPR"}
H3C_G = {2: "HSW", 3: "CL", 5: "ICX", 6: "SPR", 7: "XEON6"}
SUGON_G = {10: "SNB", 15: "HSW", 20: "SKL", 25: "SKL", 30: "CL", 35: "ICX", 40: "SPR"}
FUJI_M = {1: "SNB", 2: "HSW", 3: "HSW", 4: "SKL", 5: "CL", 6: "ICX", 7: "SPR"}
CISCO_M = {1: "NHM", 2: "SNB", 3: "HSW", 4: "HSW", 5: "SKL", 6: "ICX", 7: "SPR"}
ZTE_G = {2: "SNB", 3: "HSW", 4: "CL", 5: "ICX"}
QCT_D = {43: "SNB", 44: "HSW", 51: "HSW", 52: "SKL", 53: "CL", 54: "ICX"}


def sockets_of(tid):
    return SOCKETS.get(tid or "")


def release_of(gen):
    year = GEN_YEAR.get(gen or "")
    if not year:
        return "", ""
    return f"{year}-01", "代际推算"


def _pack(series, model, full, form, tier, gen, note, l3="X86服务器", cat=None, verify="官方型号", year=None):
    tid = _template(form, gen) if form and gen else ""
    if form and gen and not tid:
        verify, tid, note = "待核", "", (note + "；" if note else "") + "没有对应模板"
    if not tid:
        verify = verify if verify == "待核" else "待核"
    rel, basis = ("", "")
    if year:
        rel, basis = f"{year}-01", "代际推算"
    elif gen and tid:
        rel, basis = release_of(gen)
    return {
        "series": series, "model": model, "full": full or model, "l3": l3,
        "cat": cat or CAT.get(form, "主流机架(1-2路)"),
        "tid": tid, "tier": tier or "", "gen": gen or "",
        "u": U_OF.get(form), "verify": "官方型号" if tid else "待核",
        "note": note, "release": rel, "date_basis": basis, "drop": "",
        "sockets": sockets_of(tid),
    }


def _pending(series, model, l3, cat, note, year=None):
    rel, basis = (f"{year}-01", "代际推算") if year else ("", "")
    return {
        "series": series, "model": model, "full": model, "l3": l3, "cat": cat,
        "tid": "", "tier": "", "gen": "", "u": None, "verify": "待核",
        "note": note, "release": rel, "date_basis": basis, "drop": "", "sockets": None,
    }


def _template(form, gen):
    d5 = gen in D5
    if form == "1u1s" and gen in {"AMD", "AMD9"}:
        form = "1u1a"
    if form == "2u2s" and gen == "AMD9":
        return "T-2U2S-D5"
    if form == "2u2s" and gen in {"AMD", "HYGON"}:
        return "T-2U2S-D4"
    table = {
        "1u2s": "T-1U2S-D5" if d5 else "T-1U2S-D4",
        "2u2s": "T-2U2S-D5" if d5 else "T-2U2S-D4",
        "2u4u": "T-2U2S-D5" if d5 else "T-2U2S-D4",
        "4s2u": "T-4S-2U-D5" if d5 else "T-4S-2U",
        "4s4u": "T-4S-4U-D5" if d5 else "T-4S-4U",
        "8s": "T-8S-D5" if d5 else "T-8S",
        "gpu": "T-GPU-D5" if gen in D5 or gen == "AMD9" else "T-GPU-ICX",
        "1u1s": "T-1U1S-E",
        "1u1a": "T-1U1S-AMD-D5" if d5 else "T-1U1S-AMD",
        "2u1a": "T-2U1S-AMD-D5" if d5 else "T-2U1S-AMD",
        "twr1": "T-TWR1S",
        "twr2": "T-TWR2S-D5" if d5 else "T-TWR2S",
        "hd": "T-HD-D5" if d5 else "T-HD",
        "bl2": "T-BL2-D5" if d5 else "T-BL2",
        "bl4": "T-BL4-D5" if d5 else "T-BL4",
        "ws1": "T-WS1",
        "ws2": "T-WS2",
    }
    return table.get(form, "")


def _hpe_gen(text):
    t = re.sub(r"[\s\-]", "", text).upper()
    if "GEN10PLUS" in t or "G10PLUS" in t:
        return "ICX"
    if "GEN12" in t or re.search(r"G12(?!\d)", t):
        return "XEON6"
    if "GEN11" in t or re.search(r"G11(?!\d)", t):
        return "SPR"
    if "GEN10" in t or re.search(r"G10(?!\d)", t):
        return "SKL"
    if "GEN9" in t or re.search(r"G9(?!\d)", t):
        return "HSW"
    if "GEN8" in t or re.search(r"G8(?!\d)", t):
        return "SNB"
    # 库里的 Gen7 就是惠普的 G7。GEN10 已在上面返回，不会被 GEN1 截走。
    if re.search(r"GEN7(?!\d)", t) or re.search(r"G7(?!\d)", t):
        return "NHM"
    if re.search(r"GEN6(?!\d)", t) or re.search(r"G6(?!\d)", t):
        return "NHM"
    if re.search(r"GEN5(?!\d)", t) or re.search(r"G5(?!\d)", t):
        return "OLD"
    if re.search(r"GEN[1-4](?!\d)", t) or re.search(r"G[1-4](?!\d)", t):
        return "OLD"
    return None


def _year_non_x86(text):
    t = text.upper()
    rules = [
        (r"POWER\s*10|P10\b|E1080|E1050", 2022),
        (r"POWER\s*9|P9\b|E980|E950", 2016),
        (r"POWER\s*8|P8\b|E870|E850", 2014),
        (r"POWER\s*7|P7\b", 2010),
        (r"POWER\s*6|P6\b", 2007),
        (r"POWER\s*5|P5\b", 2004),
        (r"\bZ16\b", 2022), (r"\bZ15\b", 2019), (r"\bZ14\b", 2017), (r"\bZ13\b", 2015),
        (r"SPARC\s*M8|T8\b", 2017), (r"SPARC\s*M7|T7\b", 2015),
        (r"SPARC\s*T5|M6\b|M5\b", 2013), (r"SPARC\s*T4", 2011),
        (r"TAISHAN\s*200|KUNPENG\s*920", 2020), (r"TAISHAN\s*100|KUNPENG\s*916", 2019),
    ]
    for pat, year in rules:
        if re.search(pat, t):
            return year
    return None


def _non_x86(series, model, l3, text):
    year = _year_non_x86(text)
    cat = "非x86"
    if l3 == "刀箱" or re.search(r"刀箱|机箱|CHASSIS", text, re.I):
        cat = "刀箱/机箱"
    return _pending(series, model, l3, cat, "非 x86 或机箱，保留原价", year)


def _dell_form(first, amd, gpu):
    if gpu:
        return "gpu", "标准"
    if amd:
        if first in {2, 3, 4, 6}:
            return ("1u1a" if first in {2, 3, 4, 6} and amd == 1 else "2u2s"), "标准"
        if first in {5, 7}:
            return ("2u1a" if amd == 1 else "2u2s"), "标准"
        if first in {8, 9}:
            return ("4s2u" if first == 8 else "4s4u"), "标准"
    if first in {2, 3}:
        return "1u1s", "入门"
    if first in {4, 6}:
        return "1u2s", "标准" if first == 6 else "入门"
    if first in {5, 7}:
        return "2u2s", "标准" if first == 7 else "入门"
    if first == 8:
        return "4s2u", "标准"
    if first == 9:
        return "4s4u", "标准"
    return None, None


def classify_hpe(series, model, l3):
    text = f"{series} {model}"
    if re.search(r"ALPHA|INTEGRITY|HP9000|SUPERDOME", text, re.I):
        if l3 in {"", "X86服务器"}:
            l3 = "Alpha服务器" if re.search(r"ALPHA", text, re.I) else "小型机"
        return _non_x86(series, model, l3, text)
    if re.search(r"C7000|C3000|BLADE.?SYSTEM", text, re.I) and not re.search(r"\bBL\s*\d", text, re.I):
        return _pending(series, model, "刀箱", "刀箱/机箱", "刀箱，保留原价")
    if re.search(r"MOONSHOT|APOLLO\s*2000|APOLLO\s*6000", text, re.I):
        return _pending("Apollo", model, l3 if l3 != "小型机" else "X86服务器", "高密", "整柜或托盘，不按单节点定价")
    gen = _hpe_gen(text)
    apollo_gpu = re.search(r"APOLLO\s*6500|XL675|XL645", text, re.I)
    if apollo_gpu and gen:
        return _pack("Apollo", model, f"Apollo {model}", "gpu", "标准", gen, "")
    m = re.search(r"\b(DL|ML|BL|XL)\s*(\d{2,4})", text, re.I)
    if not m:
        if re.search(r"MICROSERVER", text, re.I) and gen:
            return _pack("ProLiant", model, f"ProLiant {model}", "twr1", "入门", gen, "")
        if re.search(r"12000", text, re.I):
            return _pending("Synergy", model, "刀箱", "刀箱/机箱", "刀箱，保留原价")
        syn = re.search(r"(?:SYNERGY|SY)\s*(480|660)|WS460", text, re.I)
        if syn and gen:
            form = "bl4" if syn.group(1) == "660" else "bl2"
            return _pack("Synergy", model, model, form, "标准", gen, "刀片工作站或计算节点按刀片")
        if re.search(r"APOLLO\s*(?:R)?(?:4200|4510|2600)", text, re.I) and gen:
            return _pack("Apollo", model, f"Apollo {model}", "2u4u", "标准", gen, "4U 或 2U 存储型，底座按 2U 双路")
        return None
    kind, num = m.group(1).upper(), int(m.group(2))
    note = ""
    if kind == "DL":
        amd_models = {325, 345, 365, 385}
        form = {
            20: "1u1s", 120: "1u1s", 160: "1u2s", 180: "2u2s", 320: "1u1s",
            325: "1u1a", 360: "1u2s", 365: "1u1a", 380: "2u2s", 385: "2u2s",
            388: "2u2s", 345: "2u1a", 560: "4s2u", 580: "4s4u",
        }.get(num)
        tier = "入门" if num in {20, 120, 160, 180, 320} else "标准"
        series_out = "ProLiant DL"
        if num == 385:
            gen = "AMD9" if gen in D5 else "AMD"
        elif num in amd_models and num != 385:
            gen = "AMD9" if gen in D5 else "AMD"
        if num == 388:
            note = "中国区机型，按 DL380 同档"
    elif kind == "ML":
        form = "twr1" if num in {10, 30, 110, 150} else "twr2" if num in {350, 370} else None
        tier = "入门" if form == "twr1" else "标准"
        series_out = "ProLiant ML"
    elif kind == "BL":
        form = "bl4" if num in {660, 680} else "bl2"
        tier = "标准"
        series_out = "ProLiant BL"
        if num in {465, 685}:
            gen = "AMD9" if gen in D5 else "AMD"
    else:
        form = "hd" if num in {170, 190, 220, 230} else "2u2s" if num in {270, 290} else None
        tier = "标准"
        series_out = "ProLiant XL"
    if not form or not gen:
        return _pending(series_out if m else series, model, "X86服务器", CAT.get(form, "主流机架(1-2路)"),
                        "代际未识别，不定价" if form else "形态未识别，不定价")
    if form == "2u4u":
        note = (note + "；" if note else "") + "4U 双路，底座按 2U 双路"
    return _pack(series_out, model, f"{series_out} {model}", form, tier, gen, note)


def classify_dell(series, model, l3):
    text = f"{series} {model}"
    if re.search(r"NETWORKING|交换机", text, re.I):
        return {**_pending(series, model, l3, "非x86", ""), "drop": "非服务器：网络设备，应从主机设备剔除"}
    if series.strip().lower() == "precision" or re.search(r"\bPRECISION\b", text, re.I):
        return _classify_precision(model, text)
    if re.search(r"\b(MX7000|M1000E|FX2|VRTX)\b", text, re.I):
        return _pending("PowerEdge", model, "刀箱", "刀箱/机箱", "机箱，保留原价")
    if re.search(r"XE9680|XE8640|XE9780|XE9785", text, re.I):
        return _pending("PowerEdge", model, "X86服务器", "GPU", "八卡，不套四卡模板，保留原价")
    if re.search(r"XE8545", text, re.I):
        return _pack("PowerEdge", model, f"PowerEdge {model}", "gpu", "标准", "AMD", "四卡，CPU 为 EPYC 7003")
    if re.search(r"\b650\s*xs\b", text, re.I):
        return _pack("PowerEdge", model, f"PowerEdge {model}", "1u2s", "标准", "ICX", "")
    if re.search(r"\bT20\b", text, re.I):
        return _pack("PowerEdge", model, f"PowerEdge {model}", "twr1", "入门", "HSW", "至强 E3 v3")
    if re.search(r"\bT30\b", text, re.I):
        return _pack("PowerEdge", model, f"PowerEdge {model}", "twr1", "入门", "SKL", "至强 E3 v5")
    gpu = bool(re.search(r"XE\d|XA\b|C4140|DSS8440", text, re.I))
    mx = re.search(r"\bMX(\d{3})C", text, re.I)
    if mx:
        num = mx.group(1)
        gen = DELL_GEN.get(int(num[1]))
        form = "bl4" if num.startswith("8") else "bl2"
        if not gen:
            return _pending("PowerEdge", model, "X86服务器", "刀片", "代际未识别，不定价")
        return _pack("PowerEdge", model, f"PowerEdge {model}", form, "标准", gen, "")
    fc = re.search(r"\bFC(\d{3})", text, re.I)
    if fc:
        num = fc.group(1)
        gen = DELL_GEN.get(int(num[1]))
        form = "bl4" if num.startswith("8") else "bl2"
        if not gen:
            return _pending("PowerEdge", model, "X86服务器", "刀片", "代际未识别，不定价")
        return _pack("PowerEdge", model, f"PowerEdge {model}", form, "标准", gen, "")
    m = re.search(r"\b([RTMC])(\d{3})(\d)?(xd|xa|xs)?", text, re.I)
    if not m and re.search(r"POWEREDGE", text, re.I):
        m = re.search(r"\b(\d{4})\b", text)
        if m and m.group(1) in {"1950", "2950", "6950", "2970"}:
            form = "2u2s" if m.group(1) != "6950" else "4s4u"
            return _pack("PowerEdge", model, f"PowerEdge {model}", form, "标准", "OLD", "")
        old = {
            "1600": "twr2", "1800": "twr2", "1850": "1u2s", "2650": "2u2s", "2850": "2u2s",
            "2900": "twr2", "4600": "twr2", "6650": "4s4u", "6800": "4s4u", "6850": "4s4u",
        }
        if m and m.group(1) in old:
            return _pack("PowerEdge", model, f"PowerEdge {model}", old[m.group(1)], "标准", "OLD", "2006 年前的至强")
        return None
    if not m:
        return None
    letter, num, extra, suffix = m.group(1).upper(), m.group(2), m.group(3), (m.group(4) or "").lower()
    first, gdigit = int(num[0]), int(num[1])
    amd = 1 if extra == "5" and num.endswith("1") else 2 if extra == "5" else 0
    if letter == "C":
        gen = DELL_GEN.get(gdigit)
        if not gen:
            return _pending("PowerEdge", model, "X86服务器", "高密", "代际未识别，不定价")
        return _pack("PowerEdge", model, f"PowerEdge {model}", "hd", "标准", gen, "高密按单节点")
    if letter == "M" or letter == "T" and False:
        pass
    if letter == "M":
        gen = DELL_GEN.get(gdigit)
        form = "bl4" if first in {8, 9} else "bl2"
        if not gen:
            return _pending("PowerEdge", model, "X86服务器", "刀片", "代际未识别，不定价")
        return _pack("PowerEdge", model, f"PowerEdge {model}", form, "标准", gen, "")
    if gpu or suffix == "xa":
        gen = "AMD9" if amd and gdigit >= 6 else "AMD" if amd else DELL_GEN.get(gdigit)
        if not gen:
            return None
        return _pack("PowerEdge", model, f"PowerEdge {model}", "gpu", "标准", gen, "")
    if letter == "T":
        gen = DELL_GEN.get(gdigit)
        if amd:
            form, tier = ("twr1", "入门") if amd == 1 else ("twr2", "标准")
            gen = "AMD9" if gdigit >= 6 else "AMD"
        elif first in {1, 2, 3}:
            form, tier = "twr1", "入门"
        elif first in {4, 5, 6, 7}:
            form, tier = "twr2", "标准"
        else:
            return None
        if not gen:
            return _pending("PowerEdge", model, "X86服务器", "塔式", "代际未识别，不定价")
        return _pack("PowerEdge", model, f"PowerEdge {model}", form, tier, gen, "")
    gen = DELL_GEN.get(gdigit)
    if amd:
        gen = "AMD9" if gdigit >= 6 else "AMD"
        if first in {4, 6} and amd == 1:
            form, tier = "1u1a", "标准"
        elif first in {5, 7} and amd == 1:
            form, tier = "2u1a", "标准"
        elif first in {4, 6}:
            form, tier = "1u2s", "标准"
        elif first in {5, 7}:
            form, tier = "2u2s", "标准"
        elif first == 8:
            form, tier = "4s2u", "标准"
        elif first == 9:
            form, tier = "4s4u", "标准"
        else:
            form, tier = None, None
    else:
        form, tier = _dell_form(first, 0, False)
    if not form or not gen:
        return _pending("PowerEdge", model, "X86服务器", "主流机架(1-2路)", "形态或代际未识别，不定价")
    note = "存储型，底座仍按同路数机架" if suffix in {"xd", "xs"} else ""
    if form == "2u4u":
        note = "4U 双路，底座按 2U 双路"
    return _pack("PowerEdge", model, f"PowerEdge {model}", form, tier, gen, note)


def _classify_precision(model, text):
    gen = None
    dual = bool(re.search(r"T58|T78|T79|R79|7910|7920|5820", text, re.I))
    if re.search(r"T7960|T7865", text, re.I):
        gen = "SPR"
    elif re.search(r"T7920|T7820", text, re.I):
        gen = "SKL"
    elif re.search(r"T5810|T7810|T7910|7910", text, re.I):
        gen = "HSW"
    elif re.search(r"T3600|T3610|T5600|T5610|T7600|T7610", text, re.I):
        gen = "SNB"
    elif re.search(r"T3500|T5500|T7500|690", text, re.I):
        gen = "NHM"
    elif re.search(r"T3660|T3680|T7865", text, re.I):
        gen = "SPR" if dual else "E"
    else:
        gen = "SKL" if dual else "E"
    form = "ws2" if dual else "ws1"
    if form == "ws1" and gen not in {"OLD", "NHM", "SNB", "HSW", "SKL", "E", "CL", "ICX", "SPR", "XEON6"}:
        gen = "E"
    return _pack("Precision", model, f"Precision {model}", form, "标准" if dual else "入门", gen, "", cat="工作站")


def classify_inspur(series, model, l3):
    text = f"{series} {model}"
    if l3 == "ARM服务器":
        return None
    if re.search(r"K1|OPENPOWER|K800|K910|K930|K950|小型机|大型机", text, re.I) and not re.search(r"\bNF|\bSA", text, re.I):
        nl3 = "大型机" if re.search(r"K800|K910|K930|K950", text, re.I) else l3
        return _non_x86(series, model, nl3 if nl3 in {"大型机", "小型机", "Power服务器"} else "小型机", text)
    old = re.search(r"\bNF\s*(\d{3})(?:\s*([DG])\s*(\d)?|\s*V\s*(\d))?", text, re.I)
    if old and not re.search(r"M\s*\d", text, re.I):
        num = int(old.group(1))
        if old.group(4):
            gen = {"2": "NHM", "3": "SNB"}.get(old.group(4), "OLD")
        else:
            gen = "OLD"
        if num < 200:
            form, tier = "1u2s", "入门"
        else:
            form, tier = "2u2s", "标准"
        return _pack("NF", model, model, form, tier, gen, "代际按公开规格" if num == 280 and gen == "OLD" else "")
    if re.search(r"\bi24\b", text, re.I):
        gen = "ICX" if re.search(r"M\s*6", text, re.I) else "CL" if re.search(r"M\s*5", text, re.I) else "ICX"
        note = "" if re.search(r"M\s*[56]", text, re.I) else LATEST
        return _pack("i24", model, model, "hd", "标准", gen, note or "高密按单节点")
    cs = re.search(r"\bCS\s*(5250|5260|5280|5420|5698|8468)", text, re.I)
    if cs:
        num = cs.group(1)
        form = "4s4u" if num == "8468" else "1u2s" if num in {"5250", "5260"} else "2u4u" if num == "5420" else "2u2s"
        note = "4U 双路，底座按 2U 双路" if form == "2u4u" else LATEST
        return _pack("英政", model, model, form, "标准", "SPR", note)
    if re.search(r"600s\s*-?\s*M\s*5", text, re.I):
        return _pack("NF", model, model, "2u2s", "标准", "CL", "")
    m = re.search(r"\b(NF|SA|NP)\s*(\d{4})\s*M\s*(\d)\b", text, re.I)
    if not m:
        return None
    family, num, mv = m.group(1).upper(), int(m.group(2)), int(m.group(3))
    gen = INSPUR_M.get(mv)
    if not gen:
        return None
    gpu = bool(re.search(r"AGX|5488|5468", text, re.I))
    if gpu:
        form, tier = "gpu", "标准"
    elif num in {8260, 8480}:
        form, tier = ("4s2u" if num == 8260 else "4s4u"), "标准"
    elif str(num).startswith("51") or num in {3120, 3110, 2180}:
        form, tier = "1u2s", "标准" if str(num).startswith("51") else "入门"
    elif str(num).startswith("52") or num in {5270, 5280}:
        form, tier = "2u2s", "标准"
    elif str(num).startswith("54"):
        form, tier = "2u4u", "标准"
    else:
        form, tier = "2u2s", "标准"
    if form == "2u4u":
        note = "4U 双路，底座按 2U 双路"
    elif num not in {5270, 5280, 8260, 8480} and not str(num).startswith(("51", "52", "54")):
        note = "路数按双路"
    else:
        note = ""
    shown = re.sub(r"\s+", "", m.group(0)).upper()
    return _pack(family, shown, f"{family} {shown}", form, tier, gen, note)


def classify_huawei(series, model, l3, vendor):
    text = f"{series} {model}"
    if re.search(r"TAISHAN|KUNPENG|鲲鹏", text, re.I):
        return _non_x86(series, model, "ARM服务器", text)
    if re.search(r"ATLAS|集群|POD", text, re.I):
        return _pending(series, model, "ARM服务器" if "ARM" in l3 else l3, "GPU", "训练集群或推理一体机，不按四卡模板")
    if re.search(r"X6000|X6800|X8000|E6000|E9000", text, re.I):
        return _pending(series, model, "刀箱", "刀箱/机箱", "机箱，保留原价")
    v = re.search(r"V\s*(\d)", text, re.I)
    gen = HUAWEI_V.get(int(v.group(1))) if v else None
    blade = re.search(r"\b(CH|BH|DH)\s*(\d{3})", text, re.I)
    if blade:
        kind, num = blade.group(1).upper(), blade.group(2)
        if kind == "DH":
            form = "hd"
        elif kind == "BH":
            form = "bl4" if num.startswith("64") else "bl2"
        elif num.startswith(("22", "24")) and not num.startswith("222"):
            form = "bl4"
        else:
            form = "bl2"
        if not gen:
            gen = "SNB" if kind in {"BH", "DH"} else "CL"
            note = LATEST
        else:
            note = "高密按单节点" if form == "hd" else ""
        return _pack(series or "FusionServer", model, model, form, "标准", gen, note)
    if re.search(r"\bG560\b", text, re.I):
        return _pack("FusionServer", model, model, "gpu", "标准", gen or "CL", "" if gen else LATEST)
    if re.search(r"\bXH\s*3", text, re.I):
        if not gen:
            return _pending(series, model, "X86服务器", "高密", "代际未识别，不定价")
        return _pack(series, model, model, "hd", "标准", gen, "高密按单节点")
    km = re.search(r"KUNLUN\s*(G?\d{4})", text, re.I)
    if km:
        num = km.group(1).upper().lstrip("G")
        if num in {"9016", "9032"}:
            return _pending("KunLun", model, "X86服务器", "多路(4/8路)", "超过八路，没有模板，保留原价", _year_non_x86(text) or (2019 if gen == "CL" else None))
        form = {"2280": "2u2s", "2480": "4s2u", "5280": "2u4u", "5580": "4s4u", "9008": "8s"}.get(num)
        if form:
            if not gen:
                gen = "CL"
                note = LATEST + "（二代至强可扩展）"
            else:
                note = ""
            if form == "2u4u":
                note = (note + "；" if note else "") + "4U 双路，底座按 2U 双路"
            return _pack("KunLun", model, model, form, "标准", gen, note)
        return _pending("KunLun", model, "X86服务器", "多路(4/8路)", "代际未识别，不定价")
    m = re.search(r"(?:RH|CH)?(1288|2268|2285|2288|2485|2488|2448|5288|5485|5885|2298|8100)\s*[A-Z]?(?!\d)", text, re.I)
    if not m:
        return None
    num = m.group(1)
    form = {
        "1288": "1u2s", "2268": "2u2s", "2285": "2u2s", "2288": "2u2s", "2298": "2u2s",
        "2485": "4s2u", "2488": "4s2u", "2448": "4s2u", "5485": "4s4u",
        "5288": "2u4u", "5885": "4s4u", "8100": "8s",
    }[num]
    note = ""
    if not gen:
        gen = "CL"
        note = LATEST + "（二代至强可扩展）"
    if form == "2u4u":
        note = (note + "；" if note else "") + "4U 双路，底座按 2U 双路"
    out_series = "FusionServer" if "KUNLUN" not in series.upper() else series
    if "超聚变" in vendor or "XFusion" in vendor:
        out_series = "FusionServer"
    return _pack(out_series, model, model, form, "标准", gen, note)


def classify_h3c(series, model, l3):
    text = f"{series} {model}"
    if not re.search(r"UNISERVER|\bR\d{4}", text, re.I):
        return None
    m = re.search(r"\bR(\d{4})", text, re.I)
    g = re.search(r"G\s*(\d)", text, re.I)
    if not m:
        return None
    num = int(m.group(1))
    gen = H3C_G.get(int(g.group(1))) if g else None
    amd = num in {4930, 4950, 5350}
    if amd:
        gen = "AMD9" if gen in D5 else "AMD" if gen else None
        form = "2u2s"
    elif num in {6900, 8900, 8800}:
        form = "4s4u"
    elif num in {2700, 4700, 4100, 4600}:
        form = "1u2s"
    elif num in {2900, 4900, 4800}:
        form = "2u2s"
    elif num in {4300, 5200, 5300, 5500}:
        form = "2u4u"
    else:
        form = None
    tier = "入门" if num in {2700, 2900} else "标准"
    if form and not gen and num in {4700, 4900, 4300, 5300}:
        gen = "XEON6" if num in {4700, 4900} else "ICX"
        note = LATEST
    else:
        note = ""
    if not form or not gen:
        return _pending("UniServer", model, "X86服务器", CAT.get(form, "主流机架(1-2路)"), "形态或代际未识别，不定价")
    if form == "2u4u":
        note = (note + "；" if note else "") + "4U 双路，底座按 2U 双路"
    return _pack("UniServer", model, f"UniServer {model}", form, tier, gen, note)


def classify_sugon(series, model, l3):
    text = f"{series} {model}"
    if re.search(r"I980-FT|飞腾|FT\b", text, re.I):
        return _non_x86(series, model, "ARM服务器", text)
    if re.search(r"刀箱|TC6600|TC4600|TC5600", text, re.I):
        return _pending(series, model, "刀箱", "刀箱/机箱", "刀箱，保留原价")
    m = re.search(r"\b([IAH])\s*(\d{3})", text, re.I)
    g = re.search(r"-G\s*(\d{2})", text, re.I)
    if not m:
        return None
    num = int(m.group(2))
    guessed = False
    gen = SUGON_G.get(int(g.group(1))) if g else None
    if not gen and num in {610, 620, 640, 820, 840, 210, 420}:
        gen = "CL"
        guessed = True
    if re.search(r"-HY\b", text, re.I):
        gen = "HYGON"
    tail = num % 100
    if num in {820, 830, 840, 850, 980}:
        form, tier = ("8s" if num == 980 else "4s4u"), "标准"
    elif tail in {10}:
        form, tier = "1u2s", "入门"
    elif tail in {20}:
        form, tier = "2u2s", "标准"
    elif tail in {40}:
        form, tier = "2u4u", "标准"
    elif num in {210, 410, 420}:
        form, tier = "1u2s", "入门"
    else:
        form, tier = None, None
    if not form or not gen:
        return None
    note = LATEST + "（G30）" if guessed else ""
    if form == "2u4u":
        note = (note + "；" if note else "") + "4U 双路，底座按 2U 双路"
    return _pack(series, model, model, form, tier, gen, note)


def classify_ibm(series, model, l3):
    text = f"{series} {model}"
    if re.search(r"POWER|RS/?6000|SYSTEM\s*I|AS/?400|ZSERIES|\bZ1[3-6]\b|\bP[4-9]\b|JS\d|PS70", text, re.I):
        nl3 = l3 if l3 not in {"", "X86服务器"} else "小型机"
        if re.search(r"ZSERIES|\bZ1[3-6]\b", text, re.I) and l3 in {"", "X86服务器"}:
            nl3 = "大型机"
        return _non_x86(series, model, nl3, text)
    if re.search(r"BLADECENTER\s*[HEST]|ENTERPRISE CHASSIS|刀箱", text, re.I) and not re.search(r"\bHS\d|\bLS\d|\bx2", text, re.I):
        return _pending(series, model, "刀箱", "刀箱/机箱", "机箱，保留原价")
    hm = re.search(r"\b(HS|LS)\s*(\d{2})", text, re.I)
    if hm:
        n = int(hm.group(2))
        gen = {12: "OLD", 20: "OLD", 21: "NHM", 22: "NHM", 23: "SNB"}.get(n)
        form = "bl4" if n in {41, 42, 43} else "bl2"
        if n in {41, 42}:
            gen = "NHM"
        if n == 43:
            gen = "SNB"
        if not gen:
            return _pending("BladeCenter", model, "X86服务器", "刀片", "代际未识别，不定价")
        return _pack("BladeCenter", model, model, form, "标准", gen, "")
    fm = re.search(r"\bx\s*(240|440|220|222|280|480)\b", text, re.I)
    if fm and re.search(r"FLEX", text, re.I):
        num = fm.group(1)
        form = "bl4" if num in {"440", "480"} else "bl2"
        gen = "HSW" if re.search(r"M5", text, re.I) else "SNB"
        return _pack("Flex System", model, model, form, "标准", gen, "")
    xs = re.search(r"(?:xSeries|eServer)\s*(\d{3})", text, re.I)
    if xs:
        num = xs.group(1)
        if num in {"100", "200", "205", "206"}:
            form = "twr1"
        elif num in {"335", "336", "330", "326", "325", "306", "305", "300"}:
            form = "1u2s"
        elif num in {"360", "365", "366", "380", "440", "445", "450", "455", "460"}:
            form = "4s4u"
        else:
            form = "2u2s"
        return _pack("eServer xSeries", model, model, form, "标准", "OLD", "代际按公开规格，2008 年前的至强")
    dx = re.search(r"\b([DN]X)360(?:\s*M\s*(\d))?", text, re.I)
    if dx:
        mv = dx.group(2)
        gen = {"1": "NHM", "2": "NHM", "3": "SNB", "4": "SNB", "5": "HSW"}.get(mv or "", "SNB")
        note = "" if mv else LATEST
        return _pack("System x", model, model, "hd", "标准", gen, note or "高密按单节点")
    xm = re.search(r"\bx\s*(\d{3,4})\s*(?:M\s*(\d))?", text, re.I)
    if not xm:
        return None
    num, mv = xm.group(1), xm.group(2)
    gen = {"2": "NHM", "3": "NHM", "4": "SNB", "5": "HSW"}.get(mv or "", "OLD" if not mv else None)
    if mv is None and num in {"336", "346", "236", "226", "206", "306", "445", "460", "366"}:
        gen = "OLD"
    form = None
    if num in {"3250"}:
        form = "1u1s"
    elif num in {"3550", "336"}:
        form = "1u2s"
    elif num in {"3650", "3630", "346", "3950"}:
        form = "4s4u" if num == "3950" else "2u2s"
    elif num in {"3500", "3400", "3200", "3100", "236", "226"}:
        form = "twr1" if num in {"3100", "226"} else "twr2"
    elif num in {"3850", "3950"}:
        form = "4s4u"
    elif num in {"3755"}:
        form = "2u2s"
        gen = "AMD" if gen == "OLD" else gen
    if not form or not gen:
        return _pending("System x" if num.startswith("3") else series, model, "X86服务器", "主流机架(1-2路)", "形态或代际未识别，不定价")
    out = "System x" if len(num) == 4 else "eServer xSeries"
    return _pack(out, model, model, form, "标准", gen, "")


def classify_fujitsu(series, model, l3):
    text = f"{series} {model}"
    if re.search(r"PRIMEPOWER|SPARC", text, re.I):
        return _non_x86(series, model, "小型机", text)
    m = re.search(r"\b(RX|TX|CX)\s*(\d{4})\s*M\s*(\d)\b", text, re.I)
    if not m:
        return None
    kind, num, mv = m.group(1).upper(), int(m.group(2)), int(m.group(3))
    gen = FUJI_M.get(mv)
    if not gen:
        return None
    if kind == "CX":
        return _pack("PRIMERGY", model, f"PRIMERGY {model}", "hd", "标准", gen, "高密按单节点")
    if kind == "TX":
        form = "twr1" if num < 2000 else "twr2"
        return _pack("PRIMERGY", model, f"PRIMERGY {model}", form, "入门" if form == "twr1" else "标准", gen, "")
    if num in {1330, 1310}:
        form, tier = "1u1s", "入门"
    elif num in {2530, 2520, 2510}:
        form, tier = "1u2s", "标准" if num == 2530 else "入门"
    elif num in {2540, 2560, 4770}:
        form, tier = ("4s2u" if num == 4770 else "2u2s"), "标准"
    else:
        return None
    return _pack("PRIMERGY", model, f"PRIMERGY {model}", form, tier, gen, "")


def classify_cisco(series, model, l3):
    text = f"{series} {model}"
    if re.search(r"\bAPIC\b|\bDCM\b|6454|6300|FI\b", text, re.I):
        return {**_pending(series, model, l3, "非x86", ""), "drop": "非服务器：交换或控制器，应从主机设备剔除"}
    if re.search(r"5108|刀箱", text, re.I):
        return _pending("UCS", model, "刀箱", "刀箱/机箱", "机箱，保留原价")
    m = re.search(r"\b([BC])\s*-?\s*(\d{3})\s*M\s*(\d)", text, re.I)
    if not m:
        return None
    kind, num, mv = m.group(1).upper(), int(m.group(2)), int(m.group(3))
    gen = CISCO_M.get(mv)
    if not gen:
        return None
    if kind == "B":
        form = "bl4" if num in {440, 460, 480} else "bl2"
    else:
        form = {22: "1u1s", 24: "1u1s", 220: "1u2s", 240: "2u2s", 460: "4s4u", 480: "4s4u"}.get(num)
        if num in {22, 24}:
            form = "1u1s"
    if not form:
        return None
    tier = "入门" if num in {22, 24} else "标准"
    return _pack("UCS", model, f"UCS {model}", form, tier, gen, "")


def classify_zte(series, model, l3):
    text = f"{series} {model}"
    if re.search(r"E9000|刀箱", text, re.I):
        return _pending(series, model, "刀箱", "刀箱/机箱", "机箱，保留原价")
    m = re.search(r"\bR(\d{4})\s*G\s*(\d)", text, re.I)
    if not m:
        return None
    num, gv = int(m.group(1)), int(m.group(2))
    gen = ZTE_G.get(gv)
    if num in {5310, 5350, 5930}:
        gen = "AMD9" if gv >= 5 else "AMD"
    if not gen:
        return None
    if num in {8500, 8600}:
        form = "4s4u"
    elif num in {5300, 5200}:
        form = "2u2s"
    elif num in {5500}:
        form = "2u4u"
    elif num in {2200, 2300}:
        form = "1u2s"
    else:
        form = "2u2s"
    note = "4U 双路，底座按 2U 双路" if form == "2u4u" else ""
    return _pack("ZXCLOUD", model, model, form, "标准", gen, note)


def classify_qct(series, model, l3):
    text = f"{series} {model}"
    m = re.search(r"\bD(\d{2})[A-Z].*?(\d)\s*U\b", text, re.I)
    if not m:
        m = re.search(r"\bD(\d{2}).*?-(\d)U\b", text, re.I)
    if not m:
        return None
    gen = QCT_D.get(int(m.group(1)))
    u = int(m.group(2))
    if not gen:
        return None
    form = {1: "1u2s", 2: "2u2s", 3: "2u4u", 4: "2u4u"}.get(u, "2u2s")
    note = "4U 双路，底座按 2U 双路" if form == "2u4u" else ""
    return _pack(series or "QuantaGrid", model, model, form, "标准", gen, note)


def classify_supermicro(series, model, l3):
    text = f"{series} {model}"
    if re.search(r"TWIN|SUPERCHASSIS|HGX|SUPERSTORAGE", text, re.I):
        return _pending(series, model, "X86服务器", "高密" if re.search(r"TWIN|HGX", text, re.I) else "主流机架(1-2路)",
                        "多节点、机箱或八卡，不套单机模板，保留原价")
    if re.search(r"SUPERBLADE|SBA-|SBI-", text, re.I):
        return _pending(series, model, "X86服务器", "刀片", "刀片代数未按官方规则锁定，保留原价")
    m = re.search(r"\b([1248])0(\d{2})", text)
    if not m:
        return None
    u, gcode = int(m.group(1)), int(m.group(2))
    gen = {25: "NHM", 26: "SNB", 27: "HSW", 28: "SKL", 29: "CL"}.get(gcode)
    if not gen:
        return None
    gpu = bool(re.search(r"G[PQR]", text, re.I))
    form = "gpu" if gpu else {1: "1u2s", 2: "2u2s"}.get(u, "2u4u")
    note = "4U 双路，底座按 2U 双路" if form == "2u4u" else ""
    return _pack(series or "SuperServer", model, model, form, "标准", gen, note)


def _generic(series, model, l3, rack_u):
    text = f"{series} {model}"
    if l3 in {"小型机", "ARM服务器", "Power服务器", "Alpha服务器", "大型机", "MIPS服务器"}:
        return _non_x86(series, model, l3, text)
    if l3 == "刀箱" or re.search(r"刀箱|机箱", text):
        return _pending(series, model, "刀箱", "刀箱/机箱", "机箱，保留原价")
    gen = _hpe_gen(text)
    um = re.search(r"(\d)\s*U\b", text, re.I)
    u = int(um.group(1)) if um else None
    if u is None and rack_u in {1, 2, 4}:
        u = rack_u
    sockets = None
    if re.search(r"八路|8路", text):
        sockets = 8
    elif re.search(r"四路|4路", text):
        sockets = 4
    elif re.search(r"双路|2路", text):
        sockets = 2
    elif re.search(r"单路|1路", text):
        sockets = 1
    if re.search(r"塔式|塔式服务器", text):
        form = "twr2" if sockets == 2 else "twr1" if sockets == 1 else None
    elif sockets == 8:
        form = "8s"
    elif sockets == 4:
        form = "4s2u" if u == 2 else "4s4u"
    elif sockets == 1 and u == 1:
        form = "1u1s"
    elif sockets == 2 and u == 1:
        form = "1u2s"
    elif sockets == 2 and u in {2, 4}:
        form = "2u4u" if u == 4 else "2u2s"
    else:
        form = None
    if form and gen:
        note = "4U 双路，底座按 2U 双路" if form == "2u4u" else "按型号中的 U 数、路数和代际归类"
        return _pack(series, model, model, form, "标准", gen, note, l3=l3 if l3 == "X86服务器" else "X86服务器")
    return _pending(series, model, l3 if l3 else "X86服务器", "主流机架(1-2路)", "型号或代际未能对应官方规则，保留原价")


def classify_powerleader(series, model, l3):
    text = f"{series} {model}"
    if not re.search(r"PR-?\s*2280", text, re.I):
        return None
    return _pack("PR", model, model, "2u1a", "标准", "CL",
                 "未写明代际，按 PR2280P 支持的最后一代（二代至强可扩展，单路）")


def classify_oracle(series, model, l3):
    text = f"{series} {model}"
    m = re.search(r"X\s*(\d)\s*-\s*(\d)\s*(L|B)?", text, re.I)
    if m and not re.search(r"SPARC", text, re.I):
        gen = {2: "NHM", 3: "SNB", 4: "HSW", 5: "HSW", 6: "SKL", 7: "CL", 8: "ICX", 9: "SPR"}.get(int(m.group(1)))
        sock, kind = m.group(2), (m.group(3) or "").upper()
        if kind == "B":
            form = "bl4" if sock in {"4", "8"} else "bl2"
        elif sock == "8":
            form = "8s"
        elif sock == "4":
            form = "4s4u"
        elif kind == "L":
            form = "2u2s"
        else:
            form = "1u2s"
        if gen:
            nl3 = "X86服务器" if l3 in {"", "小型机"} else l3
            return _pack("Oracle Server", model, model, form, "标准", gen, "", l3=nl3)
    if re.search(r"SPARC|T[3-8]\b|M[5-8]\b|M10|NETRA|FIRE|ULTRA|ENTERPRISE", text, re.I):
        nl3 = l3 if l3 not in {"", "X86服务器"} else "小型机"
        return _non_x86(series, model, nl3, text)
    return None


def _model_key(model):
    return re.sub(r"[\s\-_]", "", model or "").upper()


# 形态已经能套现有模板，只差这颗 CPU 的单价。申威 3231 没有公开成交价，不在这里。
# 值：形态, 代际组, 三级分类, 是否官方型号, 说明
ANCHORED_CPU = {
    "TAISHAN1002280": ("2u2s", "KP916", "ARM服务器", True, "鲲鹏 916 5130，单颗 3500。品牌系数按 1"),
    "TAISHAN1002280K": ("2u2s", "KP916", "ARM服务器", False, "鲲鹏 916 5130，单颗 3500。官网只列 2280，K 按同一形态"),
    "TAISHAN1002280V2": ("2u2s", "KP916", "ARM服务器", False, "鲲鹏 916 5130，单颗 3500。官网只列 2280，V2 按同一形态"),
    "TAISHAN1005280": ("2u4u", "KP916", "ARM服务器", True, "鲲鹏 916 5130，单颗 3500。4U 双路，底座按 2U 双路"),
    "TAISHAN1005280V2": ("2u4u", "KP916", "ARM服务器", False, "鲲鹏 916 5130，单颗 3500。官网只列 5280，V2 按同一形态；4U 双路，底座按 2U 双路"),
    "NF5280R6": ("2u2s", "ALTRA", "ARM服务器", True, "Ampere Altra Q80-30 标准档，单颗 11500。80 核与 128 核不拆"),
    "NF2180M3": ("2u1a", "FT64", "ARM服务器", True, "飞腾 FT-2000+/64，单颗 18000。单路"),
    "TC327": ("2u1a", "FT64", "ARM服务器", True, "飞腾 FT-2000+/64，单颗 18000。单路"),
    "TC627": ("2u2s", "S2500", "ARM服务器", True, "飞腾腾云 S2500，单颗 25000"),
    "TU627V2": ("2u2s", "S2500", "ARM服务器", False, "备注为 2U 双路飞腾。CPU 按同号 TC627 的腾云 S2500，单颗 25000"),
    "TC827": ("4s2u", "S2500", "ARM服务器", True, "飞腾腾云 S2500，单颗 25000。2U 四路"),
    "TC857": ("4s4u", "S2500", "ARM服务器", True, "飞腾腾云 S2500，单颗 25000。4U 四路"),
    "L620G35": ("2u2s", "LS3B", "MIPS服务器", True, "龙芯 3B4000，单颗 2200"),
    "L820G30": ("4s2u", "LS3B", "MIPS服务器", True, "龙芯 3B4000，单颗 2200。2U 四路"),
    "NF3200L": ("2u2s", "LS3B", "MIPS服务器", True, "龙芯 3B4000，单颗 2200。型号里的 320 不再当成老至强"),
}


def classify_anchored_cpu(series, model, l3, vendor):
    spec = ANCHORED_CPU.get(_model_key(model))
    if not spec:
        return None
    form, gen, out_l3, official, note = spec
    hit = _pack(series or model, model, model, form, "标准", gen, note, l3=out_l3)
    if not official:
        hit["verify"] = "待核"
    return hit


def kunpeng_form(text):
    """鲲鹏 920 机架。只认能对上 TaiShan 形态的型号，不把推理机和机箱算进来。"""
    t = re.sub(r"[\s\-]", "", text).upper()
    if "X6000" in t:
        return None
    if "1280" in t or "R721" in t:
        return "1u2s"
    if "2180" in t:
        return "2u1a"
    if "2480" in t:
        return "4s2u"
    if any(n in t for n in ("5280", "5290", "5180")):
        return "2u4u"
    if any(n in t for n in ("2280", "2268", "K22R", "R722", "R220K", "R221K")):
        return "2u2s"
    return None


def classify_kunpeng(series, model, l3, vendor):
    text = f"{series} {model}"
    if re.search(r"飞腾|PHYTIUM|FT-?2000|NF\d|AMPERE|ALTRA|申威|龙芯|LOONGSON|ATLAS|OCEAN|IPU|集群|POD|A924|A722|A222|A989|AT800|AT500|G\d{3}K", text, re.I):
        return None
    if re.search(r"TAISHAN\s*100|TAISHAN100|(?<!\d)100-\d{4}", text, re.I):
        return None
    armed = l3 == "ARM服务器" or re.search(r"TAISHAN|KUNPENG|鲲鹏|黄河|HUANGHE|KUNTAI|K22R", text, re.I)
    if not armed:
        return None
    form = kunpeng_form(text)
    if not form:
        return None
    note = "鲲鹏 920 标准档按 5250，单颗 14500。品牌系数按 1"
    if form == "2u4u":
        note += "；4U 双路，底座按 2U 双路"
    elif form == "2u1a":
        note += "；单路"
    elif form == "1u2s":
        note += "；1U 双路"
    elif form == "4s2u":
        note += "；2U 四路"
    hit = _pack(series or "TaiShan", model, model, form, "标准", "KP", note, l3="ARM服务器")
    official = vendor.startswith("华为") and re.search(r"TAISHAN|K22R|鲲鹏", text, re.I)
    if not official:
        hit["verify"] = "待核"
    return hit


def classify(vendor, series, model, l3, rack_u=None):
    series, model = series or "", model or ""
    routed = classify_anchored_cpu(series, model, l3, vendor)
    if routed is None:
        routed = classify_kunpeng(series, model, l3, vendor)
    if routed is None:
        if vendor.startswith("惠普"):
            routed = classify_hpe(series, model, l3)
        elif vendor.startswith("戴尔"):
            routed = classify_dell(series, model, l3)
        elif vendor.startswith("浪潮"):
            routed = classify_inspur(series, model, l3)
        elif vendor.startswith("华为") or vendor.startswith("超聚变"):
            routed = classify_huawei(series, model, l3, vendor)
        elif vendor.startswith("新华三"):
            routed = classify_h3c(series, model, l3)
        elif vendor.startswith("宝德"):
            routed = classify_powerleader(series, model, l3)
        elif vendor.startswith("曙光") or vendor.startswith("中科可控"):
            routed = classify_sugon(series, model, l3)
        elif vendor.startswith("国际商业机器"):
            routed = classify_ibm(series, model, l3)
        elif vendor.startswith("富士通"):
            routed = classify_fujitsu(series, model, l3)
        elif vendor.startswith("思科"):
            routed = classify_cisco(series, model, l3)
        elif vendor.startswith("中兴"):
            routed = classify_zte(series, model, l3)
        elif vendor.startswith("云达") or vendor.startswith("广达"):
            routed = classify_qct(series, model, l3)
        elif vendor.startswith("甲骨文"):
            routed = classify_oracle(series, model, l3)
        elif vendor.startswith("超微"):
            routed = classify_supermicro(series, model, l3)
        if routed is None:
            routed = _generic(series, model, l3, rack_u)
    if routed["series"] != series and series and "原表系列" not in (routed["note"] or "") and not routed["drop"]:
        extra = f"原表系列 {series}"
        routed["note"] = (routed["note"] + "；" + extra) if routed["note"] else extra
    if routed["l3"] != l3 and l3:
        extra = f"原表三级 {l3}"
        routed["note"] = (routed["note"] + "；" + extra) if routed["note"] else extra
    return routed


def _norm(s):
    return re.sub(r"[\s\-_]", "", str(s)).upper()


def _has(models, token):
    nt = _norm(token)
    for raw in models:
        nm = _norm(raw)
        if nm == nt or nm.endswith(nt):
            return True
        if nm.startswith(nt) and nm[len(nt):].startswith(("XD", "XA", "XS")):
            return True
    return False


def missing_for(vendor, models):
    rows = []
    for family, tokens in SEQUENCES.get(vendor, []):
        present = [t for t in tokens if _has(models, t)]
        if not present:
            continue
        for token in tokens:
            if token not in present:
                rows.append((vendor, family, token, "同系列代际在原表中缺失，本批不新增设备行"))
    return rows
