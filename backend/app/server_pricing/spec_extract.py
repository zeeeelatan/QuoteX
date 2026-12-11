"""从设备规格库（device_spec_field）的自由文本中提取服务器结构参数。

提取项：形态、U 数、CPU 最大路数、内存槽数、最大盘位、内存代际、双宽 GPU 卡位。
每项记录取值依据（字段名: 原文片段），便于人工复核。
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Tuple

RACK_U_MM = 44.45

CN_NUM = {"一": 1, "单": 1, "两": 2, "二": 2, "双": 2, "三": 3, "四": 4, "六": 6, "八": 8, "十六": 16}
EN_NUM = {"one": 1, "single": 1, "two": 2, "dual": 2, "three": 3, "four": 4, "five": 5, "six": 6, "eight": 8,
          "ten": 10, "twelve": 12, "fourteen": 14, "sixteen": 16, "eighteen": 18, "twenty": 20,
          "twenty-four": 24, "twenty four": 24, "thirty-two": 32}
EN_WORD = r"twenty[- ]four|thirty-two|one|two|three|four|five|six|eight|ten|twelve|fourteen|sixteen|eighteen|twenty"

FORM_KEY = re.compile(r"form|形态|机箱|结构|外形|height unit|rack unit|产品类型|server type|chassis|类型", re.I)
CPU_KEY = re.compile(r"processor|cpu|处理器|chipset", re.I)
MEM_KEY = re.compile(r"memory|dimm|内存", re.I)
DRIVE_KEY = re.compile(r"drive|bay|storage|disk|硬盘|存储|盘位|盘", re.I)
GPU_KEY = re.compile(r"gpu|加速|accelerat|图形|显卡", re.I)
DIM_KEY = re.compile(r"dimension|height|尺寸|高度|size", re.I)
PACKAGE_RE = re.compile(r"包装|箱外|运输|packag|shipping|carton", re.I)

U_RE = re.compile(r"(?<![A-Z0-9.])(\d{1,2}(?:\.\d)?)\s?U(?![A-Z0-9])", re.I)
TOWER_RE = re.compile(r"塔式|立式|tower|pedestal", re.I)
BLADE_RE = re.compile(r"刀片|blade(?!\s*system)", re.I)
NODE_RE = re.compile(r"计算节点|服务器节点|节点服务器|半宽|高密|multi-?node|compute node|server node|sled|half-width|\bnode\b", re.I)
RACK_RE = re.compile(r"机架|rack", re.I)

_SN = r"(?<![A-Za-z0-9.\-])(\d{1,2}|[一二两四八]|one|two|four|eight)(?![A-Za-z0-9.])"
# 「每节点 2 路 × 节点数」：路数 = 节点数 × 2
SOCKET_NODE = re.compile(r"\b(two|four|eight|\d)\s+(?:dual|2-socket|two-socket)\s+(?:\S+\s+)?nodes?", re.I)
# 「1 颗或 2 颗」「one or two」「two (2) and four (4)」「Upgradeable to 2」：取最大
_SN_SEP = r"\s*(?:\(\d\)\s*)?(?:个|颗|路)?\s*(?:或|/|or|and|、)\s*"
SOCKET_ALT = [
    re.compile(rf"(?P<chain>{_SN}(?:{_SN_SEP}{_SN})+)\s*(?:\(\d\)\s*)?(?:个|颗|路)?[^。.]{{0,40}}?(?:CPU|处理器|processor)",
               re.I),
    re.compile(rf"upgradeable to\s+{_SN}\s+processors?", re.I),
]
# 顺带提到处理器的短语，不是路数
SOCKET_INCIDENTAL = re.compile(r"per\s+(?:processor|cpu|socket)|with one processor|processor only|one of the following"
                               r"|select one|if only|processors?\s+(?:are\s+)?installed|a single cpu provides|minimum"
                               r"|across the|\((?:one|two|four)\s+processors?\)|only supported in single",
                               re.I)
# 睿频档位（Turbo 1/2/3/4）、风扇数量等，任何写法都不是路数
SOCKET_NOISE = re.compile(r"turbo|fans?\b|风扇", re.I)
SOCKET_CONFIG = re.compile(r"([1248])\s*(?:x|×|\*)\s*(?:Intel|AMD|Xeon|EPYC|鲲鹏|海光|飞腾)", re.I)

SOCKET_PATTERNS = [
    re.compile(r"最大\s*(?:CPU|处理器)\s*(?:数量|颗数|个数)\D{0,6}(\d{1,2})", re.I),
    re.compile(r"(\d)\s*-\s*(\d)\s*x\s*(?:Intel|AMD)", re.I),
    re.compile(r"\bup to\s+(\w+)\s+(?:\w+\s+){0,6}?processors?", re.I),
    re.compile(r"\b(one|two|four|eight|single|dual)(?:\s+or\s+(two|four|eight))?\s+(?:\S+\s+){0,8}?(?:processors?|CPUs?|sockets?)\b", re.I),
    re.compile(r"(\d)\s*/\s*(\d)\s*(?:个|颗|路)[^，。；,;]{0,40}?(?:CPU|处理器)", re.I),
    re.compile(r"(?:支持|最多|最大|配置|可配)\s*(\d|[一二两四八])\s*(?:个|颗|路)[^，。；,;]{0,40}?(?:CPU|处理器)", re.I),
    re.compile(r"(\d|[一二两四八])\s*(?:个|颗|路)[^，。；,;]{0,40}?(?:CPU|处理器)", re.I),
    SOCKET_CONFIG,
    re.compile(r"(双|四|八|单)路", re.I),
    re.compile(r"(?:最高|最多|最大)?支持\s*([一二两四八]|\d)\s*颗", re.I),
]

MEM_SLOT_PATTERNS = [
    re.compile(r"(\d{1,3})\s*(?:个|条|根)?\s*(?:DDR\d\s*)?(?:RDIMM|LRDIMM|DIMM)\s*(?:内存)?(?:插槽|slots?|sockets?)", re.I),
    re.compile(r"(\d{1,3})\s*(?:个|条|根)\s*(?:DDR\d[\w\-]*\s*)?(?:ECC\s*)?(?:RDIMM\s*|DIMM\s*)?(?:内存)?(?:插槽|槽位)", re.I),
    re.compile(r"\((\d{1,3})\)\s*(?:total\s+)?(?:DIMM\s+|memory\s+)?slots", re.I),
    re.compile(r"slots available\s*[:：]?\s*(\d{1,3})", re.I),
    re.compile(r"(?:内存插槽(?:数|数量)?|memory slots?|DIMM slots?)\s*[:：]?\s*(?:共|total|最大|最多|up to)?\s*"
               r"(\d{1,3})(?!\s*[,，;；.\d])", re.I),
    re.compile(r"(\d{1,3})\s*(?:个|条|根)?\s*(?:内存)?插槽", re.I),
    re.compile(r"(?:maximum|max\.?|up to)\s+(?:of\s+)?(\d{1,3})\s*(?:x\s*)?(?:DDR\d\s*)?(?:RDIMMs?|LRDIMMs?|DIMMs?)", re.I),
    re.compile(r"(\d{1,3})\s*(?:x\s*)?(?:DDR\d)\s*(?:RDIMMs?|LRDIMMs?|DIMMs?|内存)", re.I),
]

DRIVE_PATTERNS = [
    # 明确的整机盘位上限优先于下面逐项列出的前置/后置盘笼数量。
    re.compile(r"(?:up to|maximum|max\.?)\s+(\d{1,3})\s+(?:SFF\s+|LFF\s+)?"
               r"(?:hot[- ]swap\s+|simple[- ]swap\s+)?drive bays?\b", re.I),
    re.compile(rf"(\d{{1,3}}|{EN_WORD})\s*(?:x|×|个|块)?\s*(?:\d\.\d|2\.5|3\.5)\s*(?:-|\s)?(?:inch|in\.?|英寸|\"|”|寸)",
               re.I),
    re.compile(r"(\d{1,3})\s*(?:个|块)?\s*(?:热插拔)?\s*(?:硬盘(?:槽位|位|架位|槽)|盘位|drive bays?|bays)", re.I),
    re.compile(r"(?:最大|最多|支持)\s*(\d{1,3})\s*(?:个|块)\s*(?:\S{0,10}?)(?:硬盘|盘)", re.I),
    re.compile(r"(?:up to|max(?:imum)?\.?)\s*(\d{1,3})\s*(?:x\s*)?(?:\S+\s+){0,3}?(?:drives?|disks?|SSDs?|HDDs?)", re.I),
]

GPU_PATTERNS = [
    re.compile(r"(\d{1,2})\s*(?:x|×|张|块|个)?\s*(?:FHFL\s*)?(?:double|dual|双)\s*-?\s*(?:wide|width|slot|宽)", re.I),
    re.compile(r"(?:up to|最大|最多|支持)\s*(\d{1,2})\s*(?:x|×|张|块|个)?\s*(?:\S+\s+){0,3}?(?:GPUs?|GPU卡|加速卡|显卡)", re.I),
]

NOT_SOCKET_RE = re.compile(r"cores?|channels?|threads?|DIMM|slots?|memory|核|通道|线程|内存|插槽", re.I)
NOT_DRIVE_CTX = re.compile(r"cm|mm|length|width|height|depth|宽|深|长|高|显示|屏|logical|逻辑|M\.2|optical|光驱",
                           re.I)

DDR_RE = re.compile(r"DDR\s?-?(II|III|[2-5])", re.I)
DDR_ROMAN = {"II": 2, "III": 3}


@dataclass
class SpecFacts:
    form: Optional[str] = None          # 机架 / 塔式 / 刀片 / 节点
    rack_units: Optional[float] = None
    cpu_sockets: Optional[int] = None
    memory_slots: Optional[int] = None
    max_drives: Optional[int] = None
    ddr: Optional[int] = None
    gpu_double: Optional[int] = None
    evidence: Dict[str, str] = field(default_factory=dict)


def _num(token: str) -> Optional[int]:
    t = token.strip().lower()
    if t.isdigit():
        return int(t)
    return EN_NUM.get(t) or CN_NUM.get(t)


def _snip(name: str, value: str, m: re.Match) -> str:
    a, b = max(0, m.start() - 20), min(len(value), m.end() + 20)
    return f"{name}: …{value[a:b]}…"


def _norm(fields: Iterable[Tuple[str, str]]) -> List[Tuple[str, str]]:
    out = []
    for name, value in fields:
        v = re.sub(r"\s+", " ", (value or "").replace("\u00a0", " ")).strip()
        if v:
            out.append(((name or "").strip(), v))
    return out


def _form(fields, facts: SpecFacts) -> None:
    scored = []
    for name, value in fields:
        text = f"{name} {value}"
        keyed = bool(FORM_KEY.search(name))
        for rx, label in ((BLADE_RE, "刀片"), (TOWER_RE, "塔式"), (NODE_RE, "节点"), (RACK_RE, "机架")):
            m = rx.search(text)
            if m:
                # 形态字段里最先出现的形态词为准（如「Rack (2U)…BladeSystem」取机架）
                scored.append((0 if keyed else 1, m.start() if keyed else 0,
                               ("刀片", "塔式", "节点", "机架").index(label), label, _snip(name, text, m)))
    if scored:
        scored.sort()
        _, _, _, facts.form, facts.evidence["形态"] = scored[0]


def _units(fields, facts: SpecFacts) -> None:
    keyed, loose = [], []
    for name, raw in fields:
        value = f"{name}：{raw}"
        for m in U_RE.finditer(value):
            u = float(m.group(1))
            if not 0.5 <= u <= 12:
                continue
            ctx = value[max(0, m.start() - 12): m.end() + 14]
            if re.search(r"rack|机架|服务器|server|chassis|机箱|高度|height|形态|form", ctx + name, re.I) or FORM_KEY.search(name):
                (keyed if FORM_KEY.search(name) or re.search(r"height|高度", name, re.I) else loose).append(
                    (u, _snip(name, value, m)))
    pick = keyed or loose
    if pick:
        # 同一规格页常并列多个机型（如 1U/2U 两款），取出现次数最多的 U 数，并列取小
        counts: Dict[float, int] = {}
        for u, _ in pick:
            counts[u] = counts.get(u, 0) + 1
        best = sorted(counts, key=lambda u: (-counts[u], u))[0]
        facts.rack_units = best
        facts.evidence["U数"] = next(s for u, s in pick if u == best)
        return
    if facts.form in ("刀片", "节点"):
        return  # 刀片 / 节点的外形尺寸不是机柜 U 高
    for name, value in fields:
        if PACKAGE_RE.search(name):
            continue
        if not DIM_KEY.search(name) and not re.search(r"高\s*[×xX*]|height", value, re.I):
            continue
        m = (re.search(r"(?:高(?:度)?|(?<![A-Za-z])(?:height|H)(?![A-Za-z]))\s*[:：(（]?\s*(\d{2,3}(?:\.\d+)?)\s*mm",
                       value, re.I)
             or re.search(r"(\d{2,3}(?:\.\d+)?)\s*(?:mm)?\s*(?:\(|（)?\s*(?:高|(?<![A-Za-z])H(?![A-Za-z])|height)",
                          value, re.I))
        if m:
            h = float(m.group(1))
            if 40 <= h <= 540:
                facts.rack_units = max(1.0, round(h / RACK_U_MM))
                facts.evidence["U数"] = f"高度 {h:g}mm 折算；" + _snip(name, value, m)
                return


def _sockets(fields, facts: SpecFacts) -> None:
    best = None
    for name, raw in fields:
        if not CPU_KEY.search(name) and not re.search(r"processor|处理器|CPU", raw, re.I):
            continue
        value = f"{name}：{raw}"
        for rank, rx in enumerate([SOCKET_NODE, *SOCKET_ALT, *SOCKET_PATTERNS]):
            plain = rank > len(SOCKET_ALT)
            for m in rx.finditer(value):
                if NOT_SOCKET_RE.search(m.group(0)) or NOT_SOCKET_RE.match(value[m.end():m.end() + 12].strip()):
                    continue
                around = value[max(0, m.start() - 30): m.end() + 30]
                if SOCKET_NOISE.search(around) or (plain and SOCKET_INCIDENTAL.search(around)):
                    continue
                chain = m.groupdict().get("chain")
                groups = re.findall(_SN, chain, re.I) if chain else m.groups()
                nums = [_num(g) for g in groups if g]
                if chain and max(nums) not in (2, 4, 8):
                    continue
                nums = [n for n in nums if n]
                if not nums:
                    continue
                n = nums[0] * 2 if rx is SOCKET_NODE else max(nums)
                if rx is SOCKET_CONFIG and n == 1:
                    continue  # 「1 x Xeon」是标配清单，不代表最大路数
                if n not in (1, 2, 4, 8, 16):
                    continue
                key = (0 if CPU_KEY.search(name) else 1, rank)
                if best is None or key < best[0] or (key == best[0] and n > best[1]):
                    best = (key, n, _snip(name, value, m))
    if best:
        facts.cpu_sockets, facts.evidence["CPU路数"] = best[1], best[2]


def _max_from(fields, patterns, key_rx, lo, hi, label, facts: SpecFacts, attr: str,
              skip_before: Optional[re.Pattern] = None, skip_around: Optional[re.Pattern] = None) -> None:
    best = None
    for name, raw in fields:
        keyed = bool(key_rx.search(name))
        if not keyed and not key_rx.search(raw):
            continue
        value = f"{name}：{raw}"
        for rank, rx in enumerate(patterns):
            for m in rx.finditer(value):
                n = _num(m.group(1))
                if n is None or not lo <= n <= hi:
                    continue
                if skip_before and skip_before.search(value[max(0, m.start() - 30):m.start()]):
                    continue
                if skip_around and skip_around.search(value[max(0, m.start() - 15):m.end() + 12]):
                    continue
                if value[m.end(1):m.end(1) + 2].upper() == "DS":
                    continue
                key = (0 if keyed else 1, rank)
                if best is None or key < best[0] or (key == best[0] and n > best[1]):
                    best = (key, n, _snip(name, value, m))
    if best:
        setattr(facts, attr, best[1])
        facts.evidence[label] = best[2]


def _ddr(fields, facts: SpecFacts) -> None:
    found = []
    for name, value in fields:
        if not MEM_KEY.search(name) and not MEM_KEY.search(value):
            continue
        for m in DDR_RE.finditer(value):
            g = m.group(1).upper()
            found.append((DDR_ROMAN.get(g) or int(g), _snip(name, value, m)))
    if found:
        facts.ddr, facts.evidence["内存代际"] = max(found)


def extract(fields: Iterable[Tuple[str, str]]) -> SpecFacts:
    fields = _norm(fields)
    facts = SpecFacts()
    _form(fields, facts)
    _units(fields, facts)
    _sockets(fields, facts)
    # CXL 扩展槽不计入主板标配内存槽；「每颗 CPU N 槽」不是整机槽数
    _max_from(fields, MEM_SLOT_PATTERNS, MEM_KEY, 1, 192, "内存槽数", facts, "memory_slots",
              skip_before=re.compile(r"CXL|扩展最多|可扩展|可达|每颗|每个\s*(?:CPU|处理器)|单(?:颗|路)", re.I),
              skip_around=re.compile(r"per\s+(?:proc|cpu|socket|node)|每(?:颗|个)?\s*(?:CPU|处理器)", re.I))
    _max_from(fields, DRIVE_PATTERNS, DRIVE_KEY, 1, 120, "最大盘位", facts, "max_drives",
              skip_around=NOT_DRIVE_CTX)
    _max_from(fields, GPU_PATTERNS, GPU_KEY, 1, 16, "双宽GPU", facts, "gpu_double")
    _ddr(fields, facts)
    if facts.form is None and facts.rack_units:
        facts.form = "机架"
    _plausibility(facts)
    return facts


def _plausibility(facts: SpecFacts) -> None:
    """明显不合理的提取值视为未取到（多为插槽编号、表格行号等误识别）。"""
    min_slots = {1: 1, 2: 4, 4: 8, 8: 16}.get(facts.cpu_sockets or 0, 2)
    if facts.memory_slots is not None and facts.memory_slots < min_slots:
        facts.evidence["内存槽数"] = f"已舍弃 {facts.memory_slots}（少于 {min_slots}）；" + facts.evidence.get("内存槽数", "")
        facts.memory_slots = None
    if (facts.max_drives is not None and facts.max_drives < 4 and facts.form == "机架"
            and (facts.rack_units or 0) >= 2):
        facts.evidence["最大盘位"] = f"已舍弃 {facts.max_drives}（2U 以上机架少于 4）；" + facts.evidence.get("最大盘位", "")
        facts.max_drives = None
