"""服务器商品标题解析：标题文本 → 机型、CPU、内存、硬盘、RAID、GPU、电源。

纯函数，不连接数据库。解析顺序固定：先剥离容易被误认成 CPU/内存/硬盘的片段
（机型、显卡及显存、阵列卡及缓存、电源瓦数、网口、主频与核数），再识别 CPU，
最后把剩余的容量片段分给内存和硬盘。CPU 代际代码与 CPU 对照表一致
（OLD/NHM/SNB/HSW/SKL/CL/ICX/SPR/XEON6/AMD/AMD9/HYGON…），EMR 并入 SPR。
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import asdict, dataclass, field
from typing import Iterable, Optional

MEM_SIZES = {4, 8, 16, 24, 32, 48, 64, 96, 128, 192, 256, 384, 512, 768,
             1024, 1536, 2048, 3072, 4096}
GPU_MEM_SIZES = {2, 4, 6, 8, 10, 12, 16, 20, 24, 32, 40, 48, 80, 84, 94, 96, 141}
SSD_SIZES_GB = {120, 128, 150, 240, 256, 400, 480, 512, 800, 960, 1600, 1920,
                3200, 3840, 6400, 7680, 15360, 30720}
SAS_SIZES_GB = {300, 600, 900, 1200, 1800, 2400}

GEN_LABELS = {
    "OLD": "2008 前", "NHM": "Nehalem/Westmere", "SNB": "Sandy/Ivy Bridge",
    "HSW": "Haswell/Broadwell", "SKL": "Skylake", "CL": "Cascade Lake",
    "ICX": "Ice Lake", "SPR": "Sapphire/Emerald Rapids", "XEON6": "至强 6",
    "AMD": "EPYC 7002/7003", "AMD9": "EPYC 9004/9005", "HYGON": "海光",
    "FT64": "飞腾 FT-2000+/64", "S2500": "飞腾 S2500", "S5000C": "飞腾 S5000C",
    "D2000": "飞腾 D2000", "KP": "鲲鹏", "LS3B": "龙芯 3B", "LS3C": "龙芯 3C/3D",
    "ZX": "兆芯", "CORE": "酷睿",
}
SCALABLE_GEN = {"1": "SKL", "2": "CL", "3": "ICX", "4": "SPR", "5": "SPR"}
SCALABLE_FAMILY = {"3": "铜牌", "4": "银牌", "5": "金牌5", "6": "金牌6",
                   "8": "铂金8", "9": "铂金9"}
SCALABLE_TIER = {"3": "入门", "4": "入门", "5": "标准", "6": "高配",
                 "8": "高配", "9": "高配"}
CN_NUM = {"一": 1, "单": 1, "两": 2, "二": 2, "双": 2, "四": 4, "八": 8}

SEP = " | "


@dataclass
class Cpu:
    model: str
    vendor: str
    family: str
    generation: Optional[str]
    tier: Optional[str]
    qty: int = 1
    qty_default: bool = False
    note: str = ""

    @property
    def generation_label(self) -> str:
        return GEN_LABELS.get(self.generation or "", self.generation or "")


@dataclass
class Disk:
    qty: int
    size_gb: float
    kind: str

    @property
    def label(self) -> str:
        return f"{self.qty}×{_size_label(self.size_gb)} {self.kind}"


@dataclass
class Gpu:
    model: str
    qty: int = 1
    mem_gb: Optional[int] = None

    @property
    def label(self) -> str:
        mem = f" {self.mem_gb}G" if self.mem_gb else ""
        return f"{self.qty}×{self.model}{mem}"


@dataclass
class ParsedConfig:
    title: str
    kind: str = "其他"
    model: Optional[str] = None
    declared_sockets: Optional[int] = None
    cpu: Optional[Cpu] = None
    memory_total_gb: Optional[float] = None
    memory_dimms: Optional[int] = None
    memory_dimm_gb: Optional[float] = None
    disks: list[Disk] = field(default_factory=list)
    raid: Optional[str] = None
    raid_level: Optional[str] = None
    gpus: list[Gpu] = field(default_factory=list)
    psu_watts: Optional[int] = None
    psu_qty: Optional[int] = None
    nic: Optional[str] = None
    residual: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    confidence: str = "—"

    @property
    def disk_summary(self) -> str:
        return " + ".join(d.label for d in self.disks)

    @property
    def disk_count(self) -> int:
        return sum(d.qty for d in self.disks)

    @property
    def disk_total_tb(self) -> float:
        return round(sum(d.qty * d.size_gb for d in self.disks) / 1000, 2)

    @property
    def gpu_summary(self) -> str:
        return " + ".join(g.label for g in self.gpus)

    def to_dict(self) -> dict:
        data = asdict(self)
        data["disk_summary"] = self.disk_summary
        data["gpu_summary"] = self.gpu_summary
        if self.cpu:
            data["cpu"]["generation_label"] = self.cpu.generation_label
        return data


def _size_label(gb: float) -> str:
    if gb < 1000:
        return f"{gb:g}G"
    return f"{round(gb / 1000, 2):g}T"


def _clean(text: str) -> str:
    s = unicodedata.normalize("NFKC", text or "")
    s = s.translate(str.maketrans({
        "丨": "|", "×": "*", "＊": "*", "、": "/", ",": "/", "【": " ", "】": " ",
        "[": " ", "]": " ", "“": " ", "”": " ",
    }))
    s = re.sub(r"(?<=[VG]\d)(?=[1-8]U(?![A-Z0-9]))", " ", s.upper())
    return re.sub(r"\s+", " ", s).strip()


def _consume(regex: re.Pattern, s: str, handler) -> str:
    """handler(m) 返回要吃掉的结束位置（None 表示不吃），被吃掉的片段替换为分隔符。"""
    out, pos = [], 0
    for m in regex.finditer(s):
        if m.start() < pos:
            continue
        end = handler(m)
        if end is None:
            continue
        out.append(s[pos:m.start()])
        out.append(SEP)
        pos = end
    out.append(s[pos:])
    return "".join(out)


# ---------- 商品类型 ----------

SOLUTION_RE = re.compile(r"解决方案|云桌面|云教室|\d+\s*个?点(?:标准|基础|高级)|虚拟化方案")
STORAGE_RE = re.compile(r"(?<![A-Z0-9])(?:DE[246]\d{3}[A-Z]?|DM\d{4}[A-Z]?|DG\d{4})|磁盘阵列|存储阵列")
WORKSTATION_RE = re.compile(r"工作站|(?<![A-Z0-9])P[3-9][2-6]0(?![0-9])|\d{4}WX|THREADRIPPER")
SOFTWARE_RE = re.compile(r"操作系统|WINDOWS\s*SERVER|许可|LICENSE|CAL(?![A-Z])|软件")
PART_RE = re.compile(
    r"电源|硬盘|内存条|内存(?!\d)|导轨|阵列卡|RAID\s*卡|网卡|风扇|背板|显卡|GPU\s*卡|"
    r"光模块|线缆|散热|升级|扩展|模组|托架|机柜|配件|SSD|固态|适配"
)
BAREBONE_RE = re.compile(r"无\s*CPU|准系统")
DESKTOP_RE = re.compile(r"台式机|一体机电脑|笔记本")

# ---------- 机型 ----------

MODEL_RE = re.compile(
    r"(?<![A-Z0-9])((?:SR|ST|SD|SE|SN|HR|WR|WA|KR|TS|RD|RQ|TD|RS)\d{2,4}[A-Z]{0,2}"
    r"(?:-[A-Z]\d?)?)(?:\s*(V\d|G\d)(?:-S)?)?(?![A-Z0-9])|"
    r"(?<![A-Z0-9])(DN\d{4}|T100)(?:\s*(V\d))?(?![A-Z0-9])"
)
SYSTEM_X_RE = re.compile(r"(?<![A-Z0-9])(X3\d{3})\s*(M\d)?(?![A-Z0-9])")
NOISE_RE = re.compile(
    r"THINK\s*SYSTEM|THINK\s*SERVER|LENOVO|联想|问天|开天|万全|DEEPSEEK|"
    r"(?<![\d.*])[1-8]\s*U(?![A-Z0-9])|\d+\s*卡|\d+\s*盘位"
)
SOCKET_RE = re.compile(r"(单|双|四|八|[1248])\s*路")

# ---------- GPU / RAID / 电源 / 网口 / 主频 ----------

QTY_X_OK = r"(?<![A-WYZ0-9])(?<![A-Z]X)"
GPU_NAME = (
    r"(?:RTX\s*)?PRO\s*\d{4}\s*(?:D|BLACKWELL)?|RTX\s*\d{4}\s*ADA|RTX\s*A\d{4}|RTXA\d{4}|"
    r"RTX\s*\d{4}\s*(?:TI|SUPER|D)?|GTX\s*\d{3,4}\s*(?:TI)?|[345]0[6-9]0\s*(?:TI|SUPER|D)?|"
    r"A[1-6]000\s*ADA|A[1-6]000|A4500|[2-6]\d{3}\s*ADA|"
    r"A100|A800|A40|A30|A10|H100|H800|H200|H20|L40S|L40|L20|L4|V100S?|"
    r"T1000|T400|T600|T4|P2200|P620|P400|MI\d{3}X?|"
    r"ATLAS\s*300[IV]?(?:\s*(?:PRO|DUO))?|(?:ASCEND\s*|昇腾\s*)?910[BC]?\d?"
)
GPU_RE = re.compile(
    rf"(?:(\d{{1,2}})\s*[*X]\s*)?{QTY_X_OK}({GPU_NAME})(?![A-Z0-9])"
    rf"(\s*-?\s*(\d{{1,3}})\s*GB?(?![A-Z0-9]))?"
    rf"(\s*[*X]\s*(\d{{1,2}})(?![\d.]*\s*[GT]))?"
)
DGPU_RE = re.compile(r"(\d{1,2})\s*GB?\s*独(?:立)?显(?:卡)?")
RAID_RE = re.compile(
    r"板载\s*(?!网)(?:阵列|RAID\s*\d*)?|"
    r"(?<![A-Z0-9])(?:R|RAID\s*)?((?:3S)?\d{3,4})\s*-\s*(\d{1,2})\s*I(?![A-Z0-9])"
    r"(?:\s*-?\s*\(?(\d)\s*GB?\)?(?![A-Z0-9]))?|"
    r"(?<![A-Z0-9])R?(9\d{3}|5350|[57]30)\s*(?:-\s*|\s+)(\d)\s*G(?![A-Z0-9])|"
    r"(?<![A-Z0-9])R(\d{3,4})(?![A-Z0-9])|"
    r"\d\s*G\s*缓存|(?<![A-Z0-9.])\d\s*GB?\s*RAID(?:\s*卡)?|"
    r"阵列卡|RAID\s*卡|(?<![A-Z0-9])RAID\s*(\d{1,2})(?![0-9])|"
    r"(?<![A-Z0-9.])R?(5350|9350|9361|940|[57]30)\s*(?:-?\s*(\d{1,2}))?I?(?![A-Z0-9])"
)
PSU_RE = re.compile(
    r"(?:(\d)\s*[*X]\s*)?(?<![\d.])(\d{3,4})\s*W(?![A-Z0-9])"
    r"(?:\s*[*X]\s*(\d))?(?:\s*(双电源?|冗余))?"
)
PSU_DUAL_RE = re.compile(r"双电源?|冗余电源")
NIC_RE = re.compile(
    r"(?:(?:单|双|四|[1-8])\s*(?:口|[*X])\s*)?(?:千兆|万兆|1000M|1GE|10GE|25GE|100GE)"
    r"(?:\s*(?:网卡|网口|电口|光口|SFP\+?))?|"
    r"(?:单|双|四)\s*网口|"
    r"(?<![A-Z0-9])(?:\d\s*[*X]\s*)?(?:10|25|40|100)\s*GB?\s*(?:ISCSI|SFP\+?|光口|网卡|电口)|"
    r"(?<![A-Z0-9])(?:\d\s*[*X]\s*)?(?:8|16|32)\s*GB?\s*FC"
)
FREQ_RE = re.compile(
    r"\d+(?:\.\d+)?\s*GHZ|(?<![\d.*X+])\d\.\d{1,2}\s*G(?![A-Z0-9])|"
    r"\d+\s*核(?:心)?|\d+\s*线程"
)

# ---------- CPU ----------

# 鲲鹏 920 按核数分档：≤32 核入门、48 核标准、64 核高配
KP_CORES_RE = re.compile(r"(?:鲲鹏|KUNPENG)\s*920\D{0,12}?(\d{2})\s*(?:核|CORE)")

BRAND_RE = re.compile(
    r"英特尔|INTEL|至强|XEON|金牌|银牌|铜牌|铂金|GOLD|SILVER|BRONZE|PLATINUM|"
    r"海光|HYGON|AMD|EPYC|霄龙|奔腾|PENTIUM|飞腾|PHYTIUM|腾云|鲲鹏|KUNPENG|龙芯|兆芯|酷睿|CORE|"
    r"处理器|CPU|®|™"
)
CPU_TOKEN_RE = re.compile(
    QTY_X_OK + r"(?<!\.)("
    r"E[357]\s*-\s*\d{4}[A-Z]?(?:\s*V\d)?|"
    r"E-?\s*2[1-4]\d{2}[A-Z]{0,2}|"
    r"W-\s*\d{4}[A-Z]{0,2}|"
    r"[XELW]5[4-6]\d{2}|X7\d{3}|"
    r"G\d{4}[A-Z]?|"
    r"S[25]\d{3}C?|FT-?\s*\d{4}\+?(?:/\d{2})?|D2000|"
    r"KH-?\s*\d{5}D?|\d{5}D|"
    r"I[3579]-\s*\d{4,5}[A-Z]{0,2}|"
    r"3[ABC]\d{4}|"
    r"9[12][06]|"
    r"\d{4}[A-Z+]{0,3}"
    r")(?![A-Z0-9])"
)
CPU_GLUE_RE = re.compile(r"(\d{4}[A-Z]{1,2})(?=\d{1,2}\s*[*X]|\d{2,4}\s*G)")
QTY_BEFORE_RE = re.compile(r"(\d{1,2}|[一两二双四八])\s*(?:颗|个|[*X])\s*$")
QTY_AFTER_RE = re.compile(r"^\s*[*X]\s*(\d{1,2})(?![\d.]*\s*(?:TB|T|GB|G)(?![A-Z]))")


def _flags(s: str) -> dict:
    return {
        "hygon": bool(re.search(r"海光|HYGON|SR658H|C86", s)),
        "pentium": bool(re.search(r"奔腾|PENTIUM", s)),
        "phytium": bool(re.search(r"飞腾|PHYTIUM|腾云", s)),
        "kunpeng": bool(re.search(r"鲲鹏|KUNPENG", s)),
        "loongson": bool(re.search(r"龙芯|LOONGSON", s)),
        "zhaoxin": bool(re.search(r"兆芯|ZHAOXIN|KH-", s)),
        "amd": bool(re.search(r"AMD|EPYC|霄龙", s)),
    }


def classify_cpu(token: str, flags: Optional[dict] = None, before: str = "") -> Optional[Cpu]:
    """把单个 CPU 型号片段识别为厂商/系列/代际/档次；不是 CPU 时返回 None。"""
    flags = flags or {}
    t = re.sub(r"\s+", "", token.upper())

    m = re.fullmatch(r"E([357])-(\d{4})[A-Z]?(?:V(\d))?", t)
    if m:
        line, num, ver = m.group(1), m.group(2), int(m.group(3) or 1)
        gen = {1: "SNB", 2: "SNB", 3: "HSW", 4: "HSW"}.get(ver, "SKL")
        tier = "高配" if line == "7" else ("标准" if line == "3" or num[1] == "6" else "入门")
        return Cpu(f"E{line}-{num}" + (f" V{ver}" if m.group(3) else ""), "Intel",
                   f"至强E{line}", gen, tier)

    m = re.fullmatch(r"(E-?)?(2[1-4])(\d)(\d)([A-Z]{0,2})", t)
    # 鲲鹏标题里的裸 2280 / 2480 是 TaiShan 机型号
    if m and not m.group(1) and flags.get("kunpeng"):
        m = None
    if m and (m.group(1) or m.group(5) or not re.search(r"DDR\d?\s*-?\s*$", before)):
        if m.group(3) + m.group(4) != "00":
            gen = {"21": "SKL", "22": "CL", "23": "ICX", "24": "SPR"}[m.group(2)]
            tier = "入门" if m.group(4) in "0124" else "标准"
            model = f"E-{m.group(2)}{m.group(3)}{m.group(4)}{m.group(5)}"
            note = "" if m.group(1) else "未写 E- 前缀，按至强 E 识别"
            return Cpu(model, "Intel", "至强E", gen, tier, note=note)

    m = re.fullmatch(r"W-(\d)(\d)(\d{2})([A-Z]{0,2})", t)
    if m:
        gen = {"1": "SKL", "2": "CL", "3": "ICX", "4": "SPR"}.get(m.group(2), "SKL")
        return Cpu(f"W-{m.group(1)}{m.group(2)}{m.group(3)}{m.group(4)}", "Intel", "至强W", gen, "标准")

    m = re.fullmatch(r"([XELW])5([4-6])(\d{2})", t)
    if m:
        gen = "OLD" if m.group(2) == "4" else "NHM"
        return Cpu(t, "Intel", "至强(旧)", gen, "入门" if m.group(1) == "L" else "标准")
    if re.fullmatch(r"X7\d{3}", t):
        return Cpu(t, "Intel", "至强(旧)", "NHM" if t[2] == "5" else "OLD", "高配")

    m = re.fullmatch(r"G(\d)(\d)(\d{2})[A-Z]?", t)
    if m and (flags.get("pentium") or m.group(1) in "4567"):
        d1, d2 = m.group(1), m.group(2)
        gen = "SPR" if d1 == "7" else ("CL" if d1 == "6" or (d1 == "5" and d2 == "9") else "SKL")
        return Cpu(t, "Intel", "奔腾", gen, "入门")

    if re.fullmatch(r"S[25]\d{3}C?|FT-?\d{4}\+?(?:/\d{2})?|D2000", t):
        gen = ("S5000C" if t.startswith("S5") else "S2500" if t.startswith("S2")
               else "D2000" if t == "D2000" else "FT64")
        return Cpu(t, "飞腾", "飞腾", gen, "标准")
    if re.fullmatch(r"KH-?\d{5}D?|\d{5}D", t):
        return Cpu("KH-" + t.replace("KH", "").lstrip("-"), "兆芯", "兆芯", "ZX", "标准")
    m = re.fullmatch(r"I([3579])-(\d{4,5})[A-Z]{0,2}", t)
    if m:
        return Cpu(t, "Intel", f"酷睿i{m.group(1)}", "CORE", "入门")
    if re.fullmatch(r"3[ABC]\d{4}", t):
        return Cpu(t, "龙芯", "龙芯", "LS3B" if t[1] == "B" else "LS3C", "标准")
    if re.fullmatch(r"9[12][06]", t):
        return Cpu(t, "鲲鹏", "鲲鹏", "KP", "标准") if flags.get("kunpeng") else None

    m = re.fullmatch(r"(\d)(\d)(\d)(\d)([A-Z+]{0,3})", t)
    if not m:
        return None
    d1, d2, d3, d4, suf = m.groups()
    num = d1 + d2 + d3 + d4

    if suf.startswith("WX"):
        return Cpu(t, "AMD", "线程撕裂者", "AMD", "高配")
    if flags.get("hygon") and d1 in "357" and d4 in "05":
        return Cpu(f"海光{num}", "海光", f"海光{d1}000", "HYGON", "标准" if d1 == "7" else "入门")
    if d1 == "7" and d4 in "123":
        tier = "入门" if d2 in "123" else ("标准" if d2 in "45" else "高配")
        return Cpu(f"EPYC {t}", "AMD", "EPYC 7002/7003", "AMD", tier)
    if d1 == "7" and d4 in "05":
        return Cpu(f"海光{num}", "海光", "海光7000", "HYGON", "标准",
                   note="未写海光，按型号规律判为海光")
    if d1 == "9" and d4 in "45":
        tier = "入门" if d2 in "12" else ("标准" if d2 in "34" else "高配")
        return Cpu(f"EPYC {t}", "AMD", "EPYC 9004/9005", "AMD9", tier)
    if d1 == "4" and d4 == "4" and suf.startswith("P"):
        return Cpu(f"EPYC {t}", "AMD", "EPYC 4004", "AMD", "入门" if d2 in "12" else "标准")
    if d1 == "8" and d4 == "4" and suf.startswith("P"):
        return Cpu(f"EPYC {t}", "AMD", "EPYC 8004", "AMD9", "标准")
    if d1 == "6" and suf == "P" and d2 == "3":
        return Cpu(t, "Intel", "至强6 6300", "XEON6", "标准", note="单路入门平台（接替至强 E）")
    if d1 == "6" and suf in ("P", "E") and d2 in "456789":
        return Cpu(t, "Intel", "至强6", "XEON6", "高配" if d2 in "789" else "标准")
    if d1 in SCALABLE_FAMILY and d2 in SCALABLE_GEN and d3 + d4 != "00":
        if d1 == "9" and d2 != "2":
            return None
        if flags.get("amd") and not flags.get("hygon"):
            return None
        gen = SCALABLE_GEN[d2]
        note = "Emerald Rapids，按 SPR 档计" if d2 == "5" else ""
        return Cpu(t, "Intel", SCALABLE_FAMILY[d1], gen, SCALABLE_TIER[d1], note=note)
    return None


def _parse_qty(text: str) -> Optional[int]:
    if text.isdigit():
        return int(text)
    return CN_NUM.get(text)


# ---------- 内存 / 硬盘 ----------

UNITLESS_SSD_RE = re.compile(r"(?<![\d.])((?:\d{1,2}\s*(?:[*X]|块)\s*)?\d{3,4})\s*(?=固态|SSD)")
ITEM_RE = re.compile(
    r"(?<![\d.A-Z])(?:(\d{1,2})\s*(?:[*X]|块|条|根|个)\s*)?"
    r"(\d+(?:\.\d+)?)\s*(TB|T|GB|G)(?![A-Z]*HZ)"
    r"(?:\s*[*X]\s*(\d{1,2})(?![\d.]*\s*(?:TB|T|GB|G)(?![A-Z])))?"
)
MEM_KW_RE = re.compile(r"\s*(?:DDR\d|RDIMM|UDIMM|LRDIMM|ECC|内存)")
SSD_KW_RE = re.compile(r"\s*(?:企业级)?\s*(?:SSD|固态|NVME|M\.?2|U\.?2)")
SAS_KW_RE = re.compile(r"\s*(?:企业级)?\s*(?:SAS|10K|15K)")
HDD_KW_RE = re.compile(r"\s*(?:SATA|HDD|机械|硬盘|7\.2K|盘|企业级)")


def _disk_kind(size_gb: float, after: str) -> str:
    if SSD_KW_RE.match(after):
        return "NVMe" if re.match(r"\s*(?:企业级)?\s*NVME", after) else "SSD"
    if SAS_KW_RE.match(after):
        return "SAS"
    if re.match(r"\s*(?:SATA|HDD|机械|7\.2K)", after):
        return "SATA"
    if size_gb in SAS_SIZES_GB:
        return "SAS"
    if size_gb in SSD_SIZES_GB:
        return "SSD"
    return "SATA" if size_gb >= 500 else "SSD"


def _parse_capacity(s: str, cfg: ParsedConfig) -> None:
    s = UNITLESS_SSD_RE.sub(lambda m: m.group(1) + "G", s)
    mem_items: list[tuple[int, float]] = []
    explicit_qty = False
    for m in ITEM_RE.finditer(s):
        pre_qty, val, unit, post_qty = m.groups()
        qty = int(pre_qty or post_qty or 1)
        if not mem_items:
            explicit_qty = bool(pre_qty or post_qty)
        value = float(val)
        after = s[m.end():m.end() + 12]
        before = s[max(0, m.start() - 4):m.start()]
        joined = s[:m.start()].rstrip().endswith("+") and bool(cfg.disks)
        is_tb = unit.startswith("T")
        if qty == 0 or value == 0:
            continue
        if not mem_items and re.search(r"内存\s*$", before):
            mem_items.append((qty, value * 1024 if is_tb else value))
            continue
        if re.search(r"硬盘\s*$", before):
            after = after if (SSD_KW_RE.match(after) or SAS_KW_RE.match(after)) else " SATA"

        if MEM_KW_RE.match(after) and not SSD_KW_RE.match(after):
            mem_items.append((qty, value * 1024 if is_tb else value))
            continue
        disk_kw = SSD_KW_RE.match(after) or SAS_KW_RE.match(after) or HDD_KW_RE.match(after)
        if (not is_tb and not disk_kw and not joined and not mem_items
                and value in MEM_SIZES and not cfg.disks):
            mem_items.append((qty, value))
            continue
        size_gb = value * 1000 if is_tb else value
        if is_tb or disk_kw or size_gb >= 120:
            cfg.disks.append(Disk(qty, size_gb, _disk_kind(size_gb, after)))
            continue
        cfg.residual.append(m.group(0).strip())

    if mem_items:
        cfg.memory_total_gb = sum(q * v for q, v in mem_items)
        if len(mem_items) == 1:
            q, v = mem_items[0]
            if q > 1 or explicit_qty:
                cfg.memory_dimms, cfg.memory_dimm_gb = q, v
        else:
            cfg.memory_dimms = sum(q for q, _ in mem_items)
            cfg.warnings.append("内存为多种规格混插")


# ---------- 主流程 ----------

def parse_title(title: str) -> ParsedConfig:
    cfg = ParsedConfig(title=title or "")
    s = _clean(title)
    flags = _flags(s)
    kp_cores = KP_CORES_RE.search(s) if flags.get("kunpeng") else None

    m = SOCKET_RE.search(s)
    if m:
        cfg.declared_sockets = _parse_qty(m.group(1))

    def take_model(mm: re.Match) -> int:
        if cfg.model is None:
            groups = [g for g in mm.groups() if g]
            cfg.model = " ".join(groups[:2])
        return mm.end()

    upgraded = re.search(r"升级\s*", s)
    if upgraded:
        target = MODEL_RE.match(s, upgraded.end())
        if target:
            take_model(target)
    s = _consume(MODEL_RE, s, take_model)
    if cfg.model is None:
        s = _consume(SYSTEM_X_RE, s, take_model)
    s = NOISE_RE.sub(SEP, s)
    s = SOCKET_RE.sub(SEP, s)

    cfg.kind = _kind(cfg, s, flags)

    def take_gpu(mm: re.Match) -> int:
        name = re.sub(r"\s+", "", mm.group(2))
        name = re.sub(r"^RTXA", "RTX A", name)
        mem = int(mm.group(4)) if mm.group(4) else None
        if mem is not None and mem not in GPU_MEM_SIZES:
            mem, end, post = None, mm.end(2), None
        else:
            end, post = mm.end(), mm.group(6)
        qty = int(mm.group(1) or post or 1)
        cfg.gpus.append(Gpu(name, qty, mem))
        return end

    s = _consume(GPU_RE, s, take_gpu)
    s = _consume(DGPU_RE, s, lambda mm: (cfg.gpus.append(Gpu("独立显卡", 1, int(mm.group(1)))), mm.end())[1])

    def take_raid(mm: re.Match) -> int:
        text = mm.group(0)
        if text.startswith("板载"):
            cfg.raid = cfg.raid or "板载RAID"
            lv = re.search(r"\d+", text)
            if lv:
                cfg.raid_level = f"RAID{lv.group(0)}"
        elif mm.group(1):
            cache = f" {mm.group(3)}G" if mm.group(3) else ""
            cfg.raid = f"{mm.group(1)}-{mm.group(2)}i{cache}"
        elif mm.group(4):
            cfg.raid = f"{mm.group(4)} {mm.group(5)}G"
        elif mm.group(6):
            cfg.raid = mm.group(6)
        elif mm.group(7):
            cfg.raid_level = f"RAID{mm.group(7)}"
        elif mm.group(8):
            cfg.raid = f"{mm.group(8)}-{mm.group(9)}i" if mm.group(9) else mm.group(8)
        else:
            cfg.raid = cfg.raid or "阵列卡"
        return mm.end()

    s = _consume(RAID_RE, s, take_raid)

    def take_psu(mm: re.Match) -> Optional[int]:
        watts = int(mm.group(2))
        if not 150 <= watts <= 5000:
            return None
        qty = int(mm.group(1) or mm.group(3) or 0) or (2 if mm.group(4) else 1)
        if cfg.psu_watts is None:
            cfg.psu_watts, cfg.psu_qty = watts, qty
        return mm.end()

    s = _consume(PSU_RE, s, take_psu)
    if PSU_DUAL_RE.search(s):
        cfg.psu_qty = max(cfg.psu_qty or 0, 2)
        s = PSU_DUAL_RE.sub(SEP, s)

    nics: list[str] = []
    s = _consume(NIC_RE, s, lambda mm: (nics.append(mm.group(0).strip()), mm.end())[1])
    cfg.nic = "；".join(nics) or None
    s = FREQ_RE.sub(SEP, s)

    s = BRAND_RE.sub(" ", s)
    s = CPU_GLUE_RE.sub(r"\1 ", s)
    s = _take_cpu(s, cfg, flags)
    if cfg.cpu and cfg.cpu.generation == "KP" and kp_cores:
        n = int(kp_cores.group(1))
        cfg.cpu.tier = "高配" if n >= 64 else "入门" if n <= 32 else "标准"
        cfg.cpu.note = f"{n} 核"
    _parse_capacity(s, cfg)
    _finalize(cfg)
    return cfg


def _kind(cfg: ParsedConfig, s: str, flags: dict) -> str:
    title = _clean(cfg.title)
    has_cpu = any(classify_cpu(m.group(1), flags) for m in CPU_TOKEN_RE.finditer(BRAND_RE.sub(" ", s)))
    if BAREBONE_RE.search(title):
        return "准系统"
    if cfg.model is None and DESKTOP_RE.search(title):
        return "台式机"
    if cfg.model is None and WORKSTATION_RE.search(title):
        return "工作站"
    if cfg.model is None and STORAGE_RE.search(title):
        return "存储"
    if cfg.model is None and SOLUTION_RE.search(title):
        return "方案"
    if not has_cpu and SOFTWARE_RE.search(title):
        return "软件"
    if not has_cpu and PART_RE.search(title) and not re.search(r"服务器主机|机架式服务器\s", title):
        return "配件"
    if cfg.model or has_cpu:
        return "整机"
    if SOLUTION_RE.search(title):
        return "方案"
    return "其他"


def _take_cpu(s: str, cfg: ParsedConfig, flags: dict) -> str:
    for m in CPU_TOKEN_RE.finditer(s):
        cpu = classify_cpu(m.group(1), flags, before=s[:m.start()])
        if not cpu:
            continue
        start, end = m.start(), m.end()
        qb = QTY_BEFORE_RE.search(s[:start])
        qa = QTY_AFTER_RE.match(s[end:])
        if qb:
            cpu.qty, start = _parse_qty(qb.group(1)) or 1, qb.start()
        elif qa:
            cpu.qty, end = int(qa.group(1)), end + qa.end()
        else:
            cpu.qty, cpu.qty_default = 1, True
        cfg.cpu = cpu
        rest = s[:start] + SEP + s[end:]
        for other in CPU_TOKEN_RE.finditer(rest):
            extra = classify_cpu(other.group(1), flags, before=rest[:other.start()])
            if extra and extra.model != cpu.model:
                cfg.warnings.append(f"标题含第二个 CPU 型号 {extra.model}，未计入")
                break
        return rest
    return s


def _finalize(cfg: ParsedConfig) -> None:
    for chunk in re.split(r"[|/+]", SEP.join(cfg.residual)):
        if chunk.strip():
            cfg.warnings.append(f"未解析片段：{chunk.strip()}")
    if cfg.kind != "整机":
        return
    if cfg.model is None:
        cfg.warnings.append("未识别机型")
    if cfg.cpu is None:
        cfg.warnings.append("未识别 CPU")
    elif cfg.cpu.qty_default:
        cfg.warnings.append("CPU 数量未写明，按 1 颗")
    if cfg.cpu and cfg.declared_sockets and cfg.cpu.qty > cfg.declared_sockets:
        cfg.warnings.append(f"CPU 数量 {cfg.cpu.qty} 超过标称 {cfg.declared_sockets} 路")
    title = _clean(cfg.title)
    if cfg.memory_total_gb is None and not re.search(r"无内存", title):
        cfg.warnings.append("未识别内存")
    if not cfg.disks and not re.search(r"无硬盘", title):
        cfg.warnings.append("未识别硬盘")

    core = [cfg.model, cfg.cpu, cfg.memory_total_gb or "无内存" in title,
            cfg.disks or "无硬盘" in title]
    hits = sum(1 for x in core if x)
    hard = [w for w in cfg.warnings if w.startswith(("未解析", "标题含第二个", "CPU 数量 "))]
    if hits == 4 and not hard:
        cfg.confidence = "高"
    elif cfg.model and cfg.cpu:
        cfg.confidence = "中"
    else:
        cfg.confidence = "低"


# ---------- 设备库型号匹配 ----------

LIB_NOISE_RE = re.compile(r"THINK\s*SYSTEM|THINK\s*SERVER|SYSTEM|问天|开天|万全|LENOVO|联想|\s+")


def model_key(text: str) -> str:
    return LIB_NOISE_RE.sub("", unicodedata.normalize("NFKC", text or "").upper())


class ModelIndex:
    """设备库型号/别名 → 设备 ID。型号优先；别名只在唯一时采用。"""

    def __init__(self, rows: Iterable[tuple[int, str, Optional[str]]]):
        self.primary: dict[str, set[int]] = {}
        self.alias: dict[str, set[int]] = {}
        self.names: dict[int, str] = {}
        for dev_id, model, alias in rows:
            self.names[dev_id] = model
            self.primary.setdefault(model_key(model), set()).add(dev_id)
            for a in re.split(r"[；;|/,，、]+", alias or ""):
                key = model_key(a)
                if len(key) >= 3:
                    self.alias.setdefault(key, set()).add(dev_id)

    def match(self, model: Optional[str]) -> tuple[Optional[int], str]:
        if not model:
            return None, "无机型"
        key = model_key(model)
        ids = self.primary.get(key)
        if ids:
            return min(ids), "型号" if len(ids) == 1 else "型号重复"
        ids = self.alias.get(key)
        if ids and len(ids) == 1:
            return next(iter(ids)), "别名"
        if ids:
            return None, "别名歧义"
        return None, "库外"
