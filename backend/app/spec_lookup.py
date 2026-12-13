"""官方规格查找：型号变体、命中分级、PDF 下载。

规则见 docs/规格采集标准.md。本模块只判断「是不是同一个型号、该记哪一档」，
不连接数据库，也不把系列页上其他型号的列抄进来。
"""
from __future__ import annotations

import re
import subprocess
import unicodedata
from pathlib import Path
from urllib.parse import unquote, urlparse

# 判定档。写入规格库的只有前三档；删除候选和仍未找到只进核对表。
EXACT = "完全匹配"
RENAME = "写法偏差改名"
SERIES = "系列级参数"
DELETE = "删除候选"
NOT_FOUND = "仍未找到"
PENDING = "待核"
DISPOSITIONS = (EXACT, RENAME, SERIES, DELETE, NOT_FOUND, PENDING)

# 只有这三种材料能证明型号不存在。官网没搜到、停产下架、页面 404 都不在里面。
DELETE_PROOFS = frozenset({"命名不符", "官方清单无此型号", "拼接错误"})

# 命中：页面或数据表能对上这个产品，可以补规格。
HIT_DISPOSITIONS = (EXACT, RENAME, SERIES)

BROWSER_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)

# 厂商字符串里出现这些片段时，搜索和变体使用对应的订货码前缀、官网域名。
# 先匹配更具体的片段。华为 S/CE 等订货码通常已经写在型号里，不额外硬加前缀。
BRAND_RULES: tuple[dict, ...] = (
    {"keys": ("arista", "阿里斯塔"), "domains": ("www.arista.com",), "prefixes": ("DCS-",)},
    {"keys": ("h3c", "新华三"), "domains": ("www.h3c.com",), "prefixes": ("LS-", "H3C ")},
    {"keys": ("huawei", "华为"), "domains": ("support.huawei.com", "e.huawei.com"), "prefixes": ()},
    {"keys": ("cisco", "思科"), "domains": ("www.cisco.com",), "prefixes": ("WS-",)},
    {"keys": ("ruijie", "锐捷"), "domains": ("www.ruijienetworks.com", "www.ruijie.com.cn"), "prefixes": ("RG-",)},
    {"keys": ("juniper", "瞻博"), "domains": ("www.juniper.net",), "prefixes": ()},
    {"keys": ("fortinet", "飞塔"), "domains": ("www.fortinet.com",), "prefixes": ("FG-", "FGT-")},
    {"keys": ("hillstone", "山石"), "domains": ("www.hillstonenet.com",), "prefixes": ("SG-",)},
    {"keys": ("sangfor", "深信服"), "domains": ("www.sangfor.com.cn",), "prefixes": ("AF-", "AC-")},
    {"keys": ("venus", "启明星辰"), "domains": ("www.venustech.com.cn",), "prefixes": ()},
    {"keys": ("leadsec", "网御星云"), "domains": ("www.leadsec.com.cn",), "prefixes": ()},
    {"keys": ("topsec", "天融信"), "domains": ("www.topsec.com.cn",), "prefixes": ()},
    {"keys": ("nsfocus", "绿盟"), "domains": ("www.nsfocus.com.cn",), "prefixes": ()},
    {"keys": ("dptech", "迪普"), "domains": ("www.dptech.com",), "prefixes": ()},
    {"keys": ("maipu", "迈普"), "domains": ("www.maipu.com",), "prefixes": ("MP",)},
    {"keys": ("tp-link", "普联"), "domains": ("www.tp-link.com.cn",), "prefixes": ("TL-",)},
    {"keys": ("d-link", "友讯"), "domains": ("www.dlink.com.cn", "www.dlink.com"), "prefixes": ("DGS-", "DES-", "DIR-")},
    {"keys": ("netgear", "网捷"), "domains": ("www.netgear.com",), "prefixes": ()},
    {"keys": ("dell", "戴尔"), "domains": ("www.dell.com",), "prefixes": ()},
    {"keys": ("hpe", "hewlett", "惠普", "慧与"), "domains": ("www.hpe.com",), "prefixes": ()},
    {"keys": ("schneider", "施耐德", "apc"), "domains": ("www.se.com", "www.apc.com"), "prefixes": ()},
    {"keys": ("eaton", "伊顿"), "domains": ("www.eaton.com",), "prefixes": ()},
    {"keys": ("vertiv", "维谛", "emerson", "艾默生"), "domains": ("www.vertiv.com",), "prefixes": ()},
    {"keys": ("rittal", "威图"), "domains": ("www.rittal.com",), "prefixes": ()},
    {"keys": ("kstar", "科士达"), "domains": ("www.kstar.com.cn",), "prefixes": ()},
    {"keys": ("santak", "山特"), "domains": ("www.santak.com",), "prefixes": ()},
    {"keys": ("ibm", "国际商业机器"), "domains": ("www.ibm.com",), "prefixes": ()},
    {"keys": ("redhat", "红帽"), "domains": ("www.redhat.com",), "prefixes": ()},
    {"keys": ("oracle", "甲骨文"), "domains": ("www.oracle.com",), "prefixes": ()},
)

# 订货码前缀压成紧凑串之后的样子。只把「多出来的这一截是已知前缀」当成写法偏差。
KNOWN_PREFIX_COMPACT = frozenset({
    "dcs", "ls", "h3c", "rg", "ws", "fg", "fgt", "sg", "tl", "dgs", "des", "dir", "af", "ac", "mp",
})

# 订货码后缀。必须带着连字符或空格出现在型号尾部，避免把型号内部的 ac 切掉。
# -AC 与 -DC 只在能确认是同一产品的电源选配写法时才改名；两款独立订货型号不在这里自动合并。
KNOWN_ORDER_SUFFIXES = frozenset({"ac", "dc", "bnd"})

# 产品页经常是前端渲染，PDF 仍优先用 curl。这些域名的 HTML 读不到正文时改用浏览器。
JS_RENDER_HOSTS = (
    "h3c.com",
    "huawei.com",
    "huawei.cn",
    "vmall.com",
)

_WS = re.compile(r"\s+")
_HYPHEN = re.compile(r"[-‐‑‒–—―＿_]+")
_COMPACT = re.compile(r"[^0-9a-z\u4e00-\u9fff]+")
# 代际写法：Gen6 / G6 / Generation 6 同代等价。数字不同（Gen6 与 Gen8）不相等。
_GEN_PHRASE = re.compile(r"(?<![a-z0-9])(?:generation|gen)\s*0*([0-9]{1,2})(?![0-9])")
_GEN_SHORT = re.compile(r"(?<![a-z])g0*([0-9]{1,2})(?![0-9a-z])")
_GEN_GLUED = re.compile(r"(?<=[0-9])g0*([0-9]{1,2})(?![0-9a-z])")
# 华为等：V2 / Ver.2 / 版本2 同代等价。V2 与 V5 不相等。
_VER_PHRASE = re.compile(r"(?<![a-z0-9])(?:版本|ver(?:sion)?)\s*\.?\s*0*([0-9]{1,2})(?![0-9])")
_VER_SHORT = re.compile(r"(?<![a-z0-9])v0*([0-9]{1,2})(?![0-9a-z])")
_ORDER_SUFFIX = re.compile(
    r"(?:[-_\s]|\()(?:" + "|".join(sorted(KNOWN_ORDER_SUFFIXES, key=len, reverse=True)) + r")\)?$"
)
_FAMILY_PREFIX = re.compile(r"^(?:proliant|secpath|quidway)\s+")


def fold(value: str | None) -> str:
    """大小写、全半角与空白折叠。连字符保留，用来区分完全匹配和写法偏差。"""
    text = unicodedata.normalize("NFKC", value or "").replace("\u3000", " ")
    return _WS.sub(" ", text).strip().casefold()


def compact(value: str | None) -> str:
    """去掉空格、连字符和其它符号，只留字母数字和汉字。"""
    return _COMPACT.sub("", fold(value))


def _normalize_generation(text: str) -> str:
    """把同一代的几种写法收成 genN / vN。不把 gen6 收成 gen8，也不删掉代际。"""
    text = _GEN_PHRASE.sub(lambda match: f"gen{match.group(1)}", text)
    text = _GEN_SHORT.sub(lambda match: f"gen{match.group(1)}", text)
    text = _GEN_GLUED.sub(lambda match: f"gen{match.group(1)}", text)
    text = _VER_PHRASE.sub(lambda match: f"v{match.group(1)}", text)
    text = _VER_SHORT.sub(lambda match: f"v{match.group(1)}", text)
    return text


def _strip_order_decorations(text: str) -> str:
    """去掉家族名前缀和尾部订货码后缀。代际数字保留。"""
    previous = None
    while text and text != previous:
        previous = text
        text = _FAMILY_PREFIX.sub("", text).strip()
        text = _ORDER_SUFFIX.sub("", text).strip(" -_")
    return text


def canonical_compact(value: str | None) -> str:
    """写法等价用的紧凑串：全半角、代际写法、订货码前后缀都折掉。"""
    text = _strip_order_decorations(_normalize_generation(fold(value)))
    packed = _COMPACT.sub("", text)
    changed = True
    while changed and packed:
        changed = False
        for prefix in sorted(KNOWN_PREFIX_COMPACT, key=len, reverse=True):
            if packed.startswith(prefix) and len(packed) - len(prefix) >= 3:
                packed = packed[len(prefix):]
                changed = True
                break
    return packed


def brand_rule(manufacturer: str | None) -> dict | None:
    blob = fold(manufacturer)
    if not blob:
        return None
    for rule in BRAND_RULES:
        if any(key in blob for key in rule["keys"]):
            return rule
    return None


def official_domains(manufacturer: str | None) -> list[str]:
    rule = brand_rule(manufacturer)
    return list(rule["domains"]) if rule else []


def order_prefixes(manufacturer: str | None) -> list[str]:
    rule = brand_rule(manufacturer)
    return list(rule["prefixes"]) if rule else []


def _brand_tokens(manufacturer: str | None) -> list[str]:
    tokens: list[str] = []
    for part in re.split(r"[/&]", manufacturer or ""):
        text = part.strip()
        if len(text) >= 2:
            tokens.append(text)
    rule = brand_rule(manufacturer)
    if rule:
        tokens.extend(key for key in rule["keys"] if not key.isascii() or len(key) >= 2)
        tokens.extend(prefix.rstrip("- ") for prefix in rule["prefixes"])
    # 去重，长的先剥，避免短词切进型号中间
    seen: set[str] = set()
    ordered: list[str] = []
    for token in sorted(tokens, key=len, reverse=True):
        key = fold(token)
        if key and key not in seen:
            seen.add(key)
            ordered.append(token)
    return ordered


def _strip_brand(model: str, manufacturer: str | None) -> str:
    text = model.strip()
    changed = True
    while changed and text:
        changed = False
        folded = fold(text)
        for token in _brand_tokens(manufacturer):
            piece = fold(token)
            if folded.startswith(piece + " ") or folded.startswith(piece + "-"):
                text = text[len(token):].lstrip(" -")
                changed = True
                break
            if folded.endswith(" " + piece) or folded.endswith("-" + piece):
                text = text[: len(text) - len(token)].rstrip(" -")
                changed = True
                break
    return text.strip()


def generate_variants(manufacturer: str | None, model: str | None, series: str | None = None) -> list[str]:
    """生成搜索用写法。不表示这些写法都可以拿来改名。

    顺序：原型号、去品牌前后缀、去空格、去连字符、加上厂商订货码前缀、带系列名。
    """
    raw = (model or "").strip()
    if not raw:
        return []
    stripped = _strip_brand(raw, manufacturer)
    no_space = _WS.sub("", raw)
    no_hyphen = _HYPHEN.sub("", no_space)
    core = _strip_brand(no_hyphen, manufacturer) or no_hyphen

    candidates = [raw, stripped, no_space, no_hyphen, core]
    for prefix in order_prefixes(manufacturer):
        head = prefix.casefold()
        for base in (stripped, core, no_hyphen):
            if not base:
                continue
            if base.casefold().startswith(head):
                continue
            candidates.append(f"{prefix}{base}")
    series_name = (series or "").strip()
    if series_name and fold(series_name) not in fold(raw):
        candidates.append(f"{series_name} {stripped or raw}")
    candidates.extend(equivalent_surface_forms(raw))

    result: list[str] = []
    seen: set[str] = set()
    for item in candidates:
        text = _WS.sub(" ", item).strip(" -")
        if len(text) < 2:
            continue
        key = fold(text)
        if key in seen:
            continue
        seen.add(key)
        result.append(text)
    return result


def search_queries(manufacturer: str | None, model: str | None, series: str | None = None) -> list[str]:
    """先给搜索引擎的查询，再收窄到官网域名。"""
    variants = generate_variants(manufacturer, model, series)
    if not variants:
        return []
    brand = (manufacturer or "").split("/")[-1].strip() or (manufacturer or "")
    series_name = (series or "").strip()
    queries = [f"{variants[0]} {brand} datasheet"]
    if series_name:
        queries.append(f"{series_name} {brand} data sheet")
    # 去连字符的写法，用来接住 7512-R3 / 7512R3 这类偏差
    hyphenless = next((item for item in variants if "-" not in item and item.casefold() != variants[0].casefold()), "")
    if hyphenless:
        queries.append(f"\"{hyphenless}\" {brand}")
    prefixed = next((item for item in variants if item not in {variants[0], hyphenless} and any(item.startswith(p) for p in order_prefixes(manufacturer))), "")
    if prefixed:
        queries.append(f"\"{prefixed}\"")
    for domain in official_domains(manufacturer)[:2]:
        queries.append(f"{variants[0]} site:{domain}")
    if series_name and official_domains(manufacturer):
        queries.append(f"{series_name} filetype:pdf site:{official_domains(manufacturer)[0]}")

    result: list[str] = []
    seen: set[str] = set()
    for query in queries:
        text = _WS.sub(" ", query).strip()
        if text and text not in seen:
            seen.add(text)
            result.append(text)
    return result


def same_exact(library_model: str | None, official_model: str | None) -> bool:
    left = fold(library_model)
    return bool(left) and left == fold(official_model)


def same_compact(library_model: str | None, official_model: str | None) -> bool:
    left = compact(library_model)
    right = compact(official_model)
    return len(left) >= 3 and left == right


def prefix_only_difference(library_model: str | None, official_model: str | None) -> bool:
    """紧凑串一个包含另一个，多出来的部分是已知订货码前缀。"""
    left = compact(library_model)
    right = compact(official_model)
    if not left or not right or left == right:
        return False
    if left in right:
        extra, short = right.replace(left, "", 1), left
    elif right in left:
        extra, short = left.replace(right, "", 1), right
    else:
        return False
    return len(short) >= 3 and extra in KNOWN_PREFIX_COMPACT


def equivalent_surface_forms(model: str | None) -> list[str]:
    """同一代际的几种表面写法，用来搜索和核对正文。不生成另一代的型号。"""
    raw = (model or "").strip()
    if not raw:
        return []
    text = fold(raw)
    forms = [raw, text]
    for pattern, spoken in (
        (_GEN_PHRASE, ("gen{n}", "g{n}", "generation {n}")),
        (_GEN_SHORT, ("gen{n}", "g{n}", "generation {n}")),
        (_GEN_GLUED, ("gen{n}", "g{n}", "generation {n}")),
        (_VER_PHRASE, ("v{n}", "版本{n}", "ver.{n}")),
        (_VER_SHORT, ("v{n}", "版本{n}", "ver.{n}")),
    ):
        for match in pattern.finditer(text):
            number = match.group(1)
            start, end = match.span()
            for template in spoken:
                forms.append(text[:start] + template.format(n=number) + text[end:])
    result: list[str] = []
    seen: set[str] = set()
    for item in forms:
        key = fold(item)
        if key and key not in seen:
            seen.add(key)
            result.append(item.strip())
    return result


def naming_equivalent(library_model: str | None, official_model: str | None) -> bool:
    """厂商命名习惯上的同一产品。

    等价：大小写、空格、连字符、全半角；Gen6 / G6 / Generation 6；V2 / 版本2 / Ver.2；
    已知订货码前缀和尾部 -AC / -DC / -BND。
    不等价：代际数字不同，槽位数不同，DL380 与 DL380p / DL380e 这种中间多出来的产品字母。
    """
    if same_compact(library_model, official_model) or prefix_only_difference(library_model, official_model):
        return True
    left = canonical_compact(library_model)
    right = canonical_compact(official_model)
    return len(left) >= 3 and left == right


def spelling_close(library_model: str | None, official_model: str | None) -> bool:
    """可以改名的写法距离。

    槽位数或代际数字不同（7512R3 与 7516R3，Gen6 与 Gen8，V2 与 V5）不在这里面。
    采集人认为是同一产品也不够，距离对不上就保持待核，不改名。
    """
    return naming_equivalent(library_model, official_model)


def confirm_delete(proof: str | None) -> str:
    """没有证明材料时，删除候选改为仍未找到，不软删除。

    证明只认三种：型号写法不符合厂商命名规律、厂商官方型号清单完整列出且明确没有这个型号、
    型号字符串明显是拼接错误。官网和检索没找到、停产下架、官网 404 都不是证明。
    """
    if (proof or "").strip() in DELETE_PROOFS:
        return DELETE
    return NOT_FOUND


def classify_match(
    library_model: str | None,
    official_model: str | None,
    *,
    in_series_table: bool,
    per_model_column: bool,
    same_product: bool,
    found_page: bool,
) -> str:
    """按文档的五档（外加待核）给一个型号下结论。

    same_product 由采集人根据页面判断。函数再用写法距离卡住：
    距离不够就落到待核，不会自动改名。
    """
    if not found_page and not in_series_table:
        return NOT_FOUND
    if official_model and same_exact(library_model, official_model):
        if in_series_table and not per_model_column:
            return SERIES
        return EXACT
    if same_product and official_model and spelling_close(library_model, official_model):
        if in_series_table and not per_model_column:
            return SERIES
        return RENAME
    if same_product and official_model and not spelling_close(library_model, official_model):
        return PENDING
    if in_series_table:
        return SERIES if not per_model_column else PENDING
    if found_page:
        return PENDING
    return NOT_FOUND


def needs_browser(url: str | None) -> bool:
    host = (urlparse(url or "").hostname or "").casefold()
    return any(host == item or host.endswith("." + item) for item in JS_RENDER_HOSTS)


def model_in_text(text: str | None, *models: str | None) -> bool:
    """正文里能否看到该型号。过短的紧凑串要求整词出现，避免一位数字误命中。

    同一代际的表面写法和订货码前后缀也算看到。DL380 不能靠这个去命中 DL380p。
    """
    folded = fold(text)
    packed = compact(text)
    if not folded:
        return False
    for model in models:
        for form in equivalent_surface_forms(model) or [model or ""]:
            token = fold(form)
            packed_model = compact(form)
            if len(packed_model) >= 4 and packed_model in packed:
                return True
            if len(token) >= 3 and re.search(rf"(?<![0-9a-z]){re.escape(token)}(?![0-9a-z])", folded):
                return True
        peeled = canonical_compact(model)
        original = compact(model)
        if peeled and peeled != original and len(peeled) >= 4 and peeled in packed:
            return True
    return False


def safe_filename(name: str) -> str:
    base = unquote(Path(name).name).strip()
    base = re.sub(r"[^\w.\-+\u4e00-\u9fff]+", "_", base, flags=re.UNICODE).strip("._")
    if not base.lower().endswith(".pdf"):
        base = (base or "datasheet") + ".pdf"
    return base[:180]


def pdf_relative_path(library: str, manufacturer: str, filename: str) -> str:
    brand = (manufacturer or "未知").split("/")[0].strip()
    brand = re.sub(r"[^\w\u4e00-\u9fff.+-]+", "_", brand).strip("_") or "未知"
    lib = re.sub(r"[^\w\u4e00-\u9fff.+-]+", "", library) or "设备"
    return f"{lib}-{brand}/{safe_filename(filename)}"


def download_pdf(url: str, dest: Path, timeout: int = 90) -> None:
    """用浏览器 UA 下载 PDF。调用方负责确认正文里有目标型号。"""
    dest.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["curl", "-fsSL", "-A", BROWSER_UA, "-L", "--retry", "2", "--max-time", str(timeout), "-o", str(dest), url],
        check=True,
        capture_output=True,
    )
    head = dest.read_bytes()[:5]
    if head != b"%PDF-":
        dest.unlink(missing_ok=True)
        raise ValueError(f"下载结果不是 PDF: {url}")


def pdf_to_text(path: Path, timeout: int = 60) -> str:
    completed = subprocess.run(
        ["pdftotext", "-layout", str(path), "-"],
        check=True,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    return completed.stdout or ""
