"""按设备规格中的处理器描述判定计价代际（与 CPU 对照表的代际编码一致）。

规则按「越新越先判」排列：同一规格页常同时列出新旧两代（如 E5-2600 / E5-2600 v2），
取能支持的最新一代，与库内其他设备的代际口径一致。
强依据（明确的处理器代次 / 型号）优先；只有芯片组、笼统系列名等弱依据时，
仅在与库内代际不属同一平台时才采用。
"""
from __future__ import annotations

import re
from typing import Iterable, Optional, Tuple

_I = re.I
_XEON = r"(?:Xeon|至强)\S*\s*"
_TIER = r"(?:Gold|Silver|Platinum|Bronze|金牌|银牌|铂金|铜牌)\s*"


def _scalable(gen_cn: str, gen_en: str, digit: str) -> str:
    """第 N 代可扩展处理器的中英文多种语序，以及带档次前缀的四位型号。"""
    return (rf"{gen_en}[\s-]*Gen\S*\s*(?:Intel\S*\s*)?Xeon"
            rf"|Xeon[®™]?\s+(?:(?:Bronze|Silver|Gold|Platinum|Scalable|or|and)[,\s]+)*Gen(?:eration)?\s+{digit}\b"
            rf"|第\s*{gen_cn}\s*代\S*\s*(?:智能)?\s*(?:英特尔\S*\s*)?至强|至强\S*\s*第\s*{gen_cn}\s*代"
            rf"|可\S展处理器\s*{gen_cn}代|{_TIER}[3-8]{digit}\d\d|Xeon\S*\s*8{digit}\d\d\b"
            rf"|[3-8]{digit}00[^。|]{{0,20}}可扩展")


STRONG: Tuple[Tuple[str, re.Pattern], ...] = (
    ("GRACE", re.compile(r"Grace\s+(?:CPU|Hopper|Blackwell)|GH200|GB200", _I)),
    ("ALTRA", re.compile(r"Ampere|Altra", _I)),
    ("S2500", re.compile(r"S2500", _I)),
    ("FT64", re.compile(r"S5000C|FT-?2000\+?/64|腾云\s*S", _I)),
    ("D2000", re.compile(r"\bD2000\b(?!\s*system)|FT-?2000/4", _I)),
    ("FT1500", re.compile(r"FT-?1500|飞腾\s*1500|飞腾\s*1000A", _I)),
    ("KP916", re.compile(r"鲲鹏\s*916|Kunpeng\s*916|Hi1616", _I)),
    ("KP", re.compile(r"鲲鹏|Kunpeng", _I)),
    ("HYGON", re.compile(r"海光|Hygon|C86-", _I)),
    ("ZX", re.compile(r"兆芯|Zhaoxin|KH-\d{5}", _I)),
    ("LS3C", re.compile(r"3C5000|3C6000|3D5000", _I)),
    ("LS3B", re.compile(r"Loongson\s*3[AB]|龙芯\s*3[AB]|3B4000|3A4000", _I)),
    ("AMD9", re.compile(r"EPYC\S*\s*(?:第\s*\d\s*代\s*|\d\w*\s*Gen\w*\s*)?(?:9[0-9]{3}|8004|8005|4004|4005)"
                        r"|(?:4th|5th)\s*Gen\w*\s*(?:AMD\s*)?EPYC|第[四五]代\s*EPYC|\bGenoa\b|\bTurin\b|\bBergamo\b|\bSiena\b|\bSP5\b", _I)),
    ("AMD", re.compile(r"EPYC|\bRome\b|\bMilan\b|\bNaples\b", _I)),
    ("NHM", re.compile(r"Opteron\S*\s*(?:processor\s*)?(?:Model\s*)?[46][1-3]\d\d|Opteron.{0,30}?[46][012]00\s*(?:processor\s*)?(?:系列|series)", _I)),
    ("OLD", re.compile(r"Opteron", _I)),
    ("E", re.compile(r"Xeon\S*\s*63\d\d", _I)),
    ("XEON6", re.compile(rf"{_XEON}6\s*(?:series|系列|处理器|\d{{4}}[A-Z]?\b)|{_XEON}6900|LGA-?7529"
                         r"|Granite\s*Rapids|Sierra\s*Forest|Birch\s*Stream", _I)),
    ("SPR", re.compile(_scalable("[四五45]", "(?:4th|5th|fourth|fifth)", "[45]") +
                       r"|Sapphire\s*Rapids|Emerald\s*Rapids|Eagle\s*Stream|C741|Emmitsburg|LGA-?4677|W-?[23][45]\d\d", _I)),
    ("ICX", re.compile(_scalable("[三3]", "(?:3rd|third)", "3") + r"|Ice\s*Lake|Whitley|C62[12]A|LGA-?4189", _I)),
    ("CL", re.compile(_scalable("[二2]", "(?:2nd|second)", "2") + r"|Cascade\s*Lake", _I)),
    ("SKL", re.compile(_scalable("[一1]", "(?:1st|first)", "1") + r"|Skylake-?SP|[3-8]100[^。|]{0,20}可扩展|Xeon\S*\s*81\d\d\b", _I)),
    ("E", re.compile(rf"{_XEON}E-?2[1-4]\d\d|\bE-2[1-4]\d\dG?\b|E3-?12\d\d\s*v[56]|Coffee\s*Lake|Rocket\s*Lake", _I)),
    ("HSW", re.compile(r"E[57]-?\d{4}\s*v[34]|E[57]-?\d{4}\s*v2\s*/\s*v?[34]|E7-?\d{4}/\d{4}\s*v[34]|E[57]-?\d{2}(?:\*\*|XX)\s*v[34]|E3-?12\d\d\s*v[34]|Haswell|Broadwell"
                       r"|Grantley|Wellsburg|Knights\s*Landing|Xeon\s*Phi|LGA\s*1150|第\s*4\s*代\s*英特尔\S*\s*酷睿"
                       r"|4th/5th\s*Gen\s*Core", _I)),
    ("ATOM", re.compile(r"Atom|Baytrail|J1900", _I)),
    ("SNB", re.compile(r"E[57]-?\d{4}\s*v2|E[57]-?\d{2}00\s*v2|E5-?2[46]\d\d|E5-?4[56]\d\d|E5-2[46]XX|E3-?12\d\d"
                       r"|Sandy\s*-?Bridge|Ivy\s*Bridge|\bIVB\b|Romley|Itanium\S*\s*9[57]\d\d|第三代酷睿", _I)),
    # E7520 / E7320 等同时是早期芯片组名，与 Nehalem-EX 至强 E7520 处理器区分
    ("OLD", re.compile(r"(?:chipset\s*(?:is\s*)?[:：]?\s*|芯片组\S*\s*)(?:Intel\S*\s*)?E7[2-5][0-3]\d"
                       r"|E7[2-5][0-3]\d\s*(?:chipset|芯片组)", _I)),
    ("NHM", re.compile(rf"{_XEON}(?:processor\s*)?[EXLW]?5[56]\d\d|[EXLW]5[56]\d\d|\b5[56]00\s*(?:series|系列)"
                       r"|[EXL]?34\d\d\s*(?:系列|series)|X34\d\d|34xx|E7-?\s*[48]8\d\d(?!\s*v)|E75\d\d"
                       r"|7500\s*(?:series|系列|/E7)|Nehalem|Westmere|Itanium\S*\s*93\d\d"
                       r"|Opteron\S*\s*(?:processor\s*)?[46][123]\d\d|[46][12]00\s*系列", _I)),
    ("OLD", re.compile(r"Opteron|Itanium|UltraSPARC|Pentium\S*\s*(?:4|D\b|Dual)|奔腾\S*\s*4|LGA\s*775|Celeron\s*D"
                       r"|Core\s*2|Xeon\s*(?:MP|DP)|Xeon\s*[357][0-4]\d\d|至强\S*\s*[357][0-4]\d\d|[EXL][357][0-4]\d\d"
                       r"|\b[357][0-4]00\s*(?:系列|series|sequence)|Gallatin", _I)),
)

WEAK: Tuple[Tuple[str, re.Pattern], ...] = (
    ("SKL", re.compile(r"Xeon\S*\s*Scalable|至强\S*\s*可扩展|Purley|C62[0-9]\b", _I)),
    ("HSW", re.compile(r"C61[02]\b", _I)),
    ("SNB", re.compile(r"Patsburg|C60[0-9]\b|C20[46]\b|QM77|E5\s*系列", _I)),
    ("NHM", re.compile(r"Tylersberg|Boxboro|\b55[02]0\b|E7\s*(?:系列|series)|3420", _I)),
    ("OLD", re.compile(r"5000P|E7520|E7230|800\s*MHz\s*FSB|\bFSB\b|前端总线", _I)),
)

# 同一平台（同代内存、同插槽）的代际：弱依据不在平台内改动
PLATFORM = {"SKL": "LGA3647", "CL": "LGA3647", "HSW": "LGA2011-3", "SNB": "LGA2011", "NHM": "LGA1366", "OLD": "OLD"}

# 代际 → 合理的内存代际；规格提到的内存代际不在其中时视为规格页疑误
GEN_DDR_ALLOWED = {
    "OLD": {2}, "NHM": {3}, "SNB": {3}, "ATOM": {3}, "HSW": {3, 4}, "SKL": {4}, "CL": {4}, "ICX": {4},
    "SPR": {5}, "XEON6": {5}, "AMD": {4}, "AMD9": {5}, "E": {4, 5}, "KP": {4, 5}, "KP916": {4},
    "HYGON": {4, 5}, "FT64": {4, 5}, "FT1500": {3}, "D2000": {4}, "ZX": {4}, "S2500": {4, 5},
    "LS3B": {3, 4}, "LS3C": {4}, "ALTRA": {4, 5}, "GRACE": {5},
}
GEN_DDR_DEFAULT = {"OLD": 2, "NHM": 3, "SNB": 3, "ATOM": 3, "FT1500": 3, "SPR": 5, "XEON6": 5, "AMD9": 5, "GRACE": 5}

CPU_FIELD = re.compile(r"处理器|CPU|Processor|芯片组|chipset|平台|微处理器|中央处理器|架构|Architecture", _I)


def _first(rules, text):
    for gen, rx in rules:
        m = rx.search(text)
        if m:
            return gen, re.sub(r"\s+", " ", text[max(0, m.start() - 20): m.end() + 20]).strip()
    return None, None


def classify_text(text: str) -> Tuple[Optional[str], Optional[str], bool]:
    """返回 (代际, 依据片段, 是否强依据)。"""
    gen, ev = _first(STRONG, text)
    if gen:
        return gen, ev, True
    gen, ev = _first(WEAK, text)
    return gen, ev, False


def classify(fields: Iterable[Tuple[str, str]]) -> Tuple[Optional[str], Optional[str], bool]:
    """只看处理器 / 芯片组相关字段。"""
    texts = [f"{n}：{v}" for n, v in fields if CPU_FIELD.search(n or "")]
    if not texts:
        return None, None, False
    return classify_text(" | ".join(texts))


def proposed_generation(current: Optional[str], fields) -> Tuple[Optional[str], Optional[str]]:
    """应改成的代际（无需改动时返回 None）及依据。"""
    gen, ev, strong = classify(fields)
    if gen is None or gen == current:
        return None, None
    if not strong and current and PLATFORM.get(current) and PLATFORM.get(current) == PLATFORM.get(gen):
        return None, None
    if not strong and current in ("SKL", "CL", "ICX", "SPR", "XEON6") and gen == "SKL":
        return None, None
    return gen, ev
