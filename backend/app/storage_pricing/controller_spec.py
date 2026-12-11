"""存储控制器官方规格原文解析（方案A：控制器显式计价）。

输入为任务11「控制器/引擎数」官方原文，输出：
- std_override：仅当官方明确为「单控型号」时返回 1（其余返回 None，沿用模板标配控制器数）；
- max_controllers：官方最大控制器数（仅作规格信息与试算上限提示，不改变满配价口径）。
"""
from __future__ import annotations

import re
from typing import Optional, Tuple

NO_CONTROLLER_KEYS = ("无阵列控制器", "无独立阵列控制器", "无控制器", "passive subsystem")
DUAL_KEYS = (
    "双控", "双活", "双存储处理器", "双节点", "双处理器复合体", "成对", "dual", "Dual", "DUAL",
    "Duplex", "duplex", "HA pair", "HA controllers", "two controllers", "two active", "2 node",
    "1 或 2", "1或2", "1 或2", "Single or Redundant", "single or dual", "Single or dual", "单/双控",
    "one or two",
)
PAIR_UNITS = r"(?:节点对|node pair|Brick|zBrick|V-Brick|引擎|controller block)"
MAX_ALLOWED = 64


def _valid(n: Optional[int]) -> Optional[int]:
    if n is None:
        return None
    return n if 1 <= n <= MAX_ALLOWED else None


def is_no_controller(text: str) -> bool:
    return any(k in (text or "") for k in NO_CONTROLLER_KEYS)


def parse_controller_spec(text: Optional[str]) -> Tuple[Optional[int], Optional[int]]:
    t = (text or "").strip()
    if not t or is_no_controller(t):
        return None, None

    # 1. 明确单控型号（排除「1（simplex）或 2（duplex）」等可选双控写法）
    has_multi_choice = any(k in t for k in ("或", "or", "duplex", "Duplex", "双控", "冗余", "Redundant", "2"))
    single_only = (not has_multi_choice) and (
        re.fullmatch(r"(?:Single|single|单控|单控制器|单机头)(?:[（(][^（）()]*[）)])?", t) is not None
        or re.search(r"控制器数量\s*[:：]?\s*1(?!\d)", t) is not None
        or re.fullmatch(r"1\s*(?:[（(][^（）()]*[）)])?", t) is not None
        or t.startswith("单机头")
    )
    if single_only:
        return 1, 1

    # 剥离「按2控递增」步长及「集群可扩展2–24节点 / NAS可1–24节点」等集群规模描述，避免误作单机最大控制器数
    t_clean = re.sub(r"按\s*\d{1,2}\s*控\s*递增", " ", t)
    t_clean = re.sub(
        r"(?:集群(?:可扩展|最多|最大|支持)?|scale-?out|cluster|NAS\s*可|SAN\s*可)[^，,。；;）)]*?\d{1,2}\s*(?:[–\-~～至]\s*\d{1,2})?\s*(?:个)?\s*(?:节点|nodes?)",
        " ",
        t_clean,
        flags=re.IGNORECASE,
    )

    # 2. 显式「最大/最多/最高 N 控」（含「最高12（3对DKC）」等写法）
    m = re.search(r"(?:最大|最多|最高)\s*(?:支持|可扩展到?)?\s*(\d{1,2})\s*(?:个)?\s*(?:控|控制器|节点|[（(]\s*\d+\s*对\s*(?:DKC|控制器|节点))", t_clean)
    if m:
        return None, _valid(int(m.group(1)))

    # 3. 以节点对/Brick/引擎为单位的区间（每单位 2 控）
    m = re.search(r"(\d{1,2})\s*[–\-~～至]\s*(\d{1,2})\s*(?:个\s*)?" + PAIR_UNITS, t_clean)
    if m and not re.search(r"\d+\s*[/／]\s*\d+\s*(?:/\s*\d+\s*)*控制器", t_clean):
        return None, _valid(int(m.group(2)) * 2)

    # 4. 「N控 / 4/8/12控制器」（取文中所有明确 N控 的最大值，防止「A/C630为2控；A/C650为2或4控」误取 2）
    m_list = re.search(r"((?:\d{1,2}\s*[/／]\s*)+\d{1,2})\s*(?:个)?\s*控(?:制器)?", t_clean)
    if m_list:
        return None, _valid(max(int(x) for x in re.findall(r"\d{1,2}", m_list.group(1))))
    ctl_vals = [int(m.group(1)) for m in re.finditer(r"(?<![\d.])(\d{1,2})\s*(?:个)?\s*控(?:制器)?(?!数量)", t_clean)]
    if ctl_vals:
        return None, _valid(max(ctl_vals))

    # 5. 纯区间「2-24」「2~8」「2 -16个」（使用剥离集群节点后的 t_clean）
    m = re.search(r"(?<![\d.])(\d{1,2})\s*[–\-~～]\s*(\d{1,2})(?![\d.])", t_clean)
    if m and int(m.group(1)) <= int(m.group(2)):
        return None, _valid(int(m.group(2)))

    # 6. 斜杠/或 列表「2/4/6/8」「2或4」
    m = re.fullmatch(r"\s*((?:\d{1,2}\s*(?:[/／]|或|or)\s*)+\d{1,2})\s*(?:[（(].*)?", t)
    if m:
        return None, _valid(max(int(x) for x in re.findall(r"\d{1,2}", m.group(1))))

    # 7. 纯数字（含单段括注）
    m = re.fullmatch(r"\s*(\d{1,2})\s*(?:[（(][^（）()]*[）)])?\s*", t)
    if m:
        return None, _valid(int(m.group(1)))

    # 8. 双控类关键词
    if any(k in t for k in DUAL_KEYS) or re.search(r"(?<!\d)2\s*(?:个)?\s*(?:控制器|controllers?|node canisters?|Storage Processors?)", t):
        return None, 2

    return None, None
