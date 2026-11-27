"""服务器定价模型公式引擎。

复刻《主机设备-满配-设备库》工作簿的计算链：
推算规则（命名参数） → 部件库单价 → 标准配置模板（底座 + BOM 汇总） → 设备库锚价。
所有公式只允许四则运算、括号、数字、命名参数与 ROUND/MIN/MAX/ABS。
"""
from __future__ import annotations

import ast
import math
import operator
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from types import SimpleNamespace
from typing import Any, Dict, Iterable, List, Optional, Tuple

from app.server_pricing.chassis import full_box_spec

# 国产 CPU 代际：锚价已含品牌差异，品牌系数固定为 1
BRAND_NEUTRAL_GENERATIONS = {
    "KP", "KP916", "ALTRA", "GRACE", "FT64", "FT1500", "D2000", "S2500", "LS3B", "LS3C", "SW", "HI3559A",
}

# 这几类机器后期单独建定价模型，当前标「需人工定价（专属定价模型待建）」（D-035 / D-045 / D-047）；
# 工控机不属于服务器，标「需人工定价（不属于服务器定价范围）」；小型机已有专属模型（D-062），按模板计价。
# 一体机四类已入库但整机系数、品牌系数未标定（D-065），不挂服务器模板，旧库整机价只作参考。
OUT_OF_SCOPE_CLASS = "工控机"
APPLIANCE_CLASSES = {"数据库一体机", "中间件一体机", "超融合一体机", "备份一体机"}
LARGE_SYSTEM_CLASSES = {"大型机", "整机柜"}
NOT_APPLICABLE_CLASSES = {"机框/刀箱", "专用加速设备", OUT_OF_SCOPE_CLASS} | APPLIANCE_CLASSES | LARGE_SYSTEM_CLASSES
# 专属定价模型模板前缀（大型机 T-MF-*、整机柜 T-RACK-*、一体机 T-APP-*）：
# 仅挂专属模板时放行计价，误挂普通 x86 模板仍按不适用拦截（守住 test_appliance_scope 安全边界）。
DEDICATED_MODEL_PREFIXES = ("T-MF-", "T-RACK-", "T-APP-")
# 专属锚定模型品牌系数固定为 1（锚定价已含品牌定位，不重复乘 x86 品牌系数）
BRAND_NEUTRAL_CLASSES = {"大型机", "整机柜", "数据库一体机", "中间件一体机", "超融合一体机", "备份一体机"}
PENDING_MODEL = "专属定价模型待建"
OUT_OF_SCOPE = "不属于服务器定价范围"

# 官网价 CPU 是厂商统一定价，不乘品牌系数（D-052）
OFFICIAL_NATURE = "官网价"

# 同一插座类、同一代际下，高档 CPU 计价单价不低于低档（档次倒挂时取低档价）
TIER_ORDER = ("入门", "标准", "高配")

# 代际没有规格、官方规则或补采依据时，可信等级降为 D（阶段 4）
GEN_UNVERIFIED = "未核实"

# 内存槽数超过 路数 × 32 + 8 视为规格可疑，只提示不改计价
SLOTS_PER_SOCKET_MAX = 32

# 推算规则缺少这些参数时的默认值：修正价/原价 超出 DEV_LOW–DEV_HIGH 提示「偏差较大」；CALIBRATED 为校准是否达标
PARAM_DEFAULTS = {"DEV_HIGH": 2.0, "DEV_LOW": 0.5, "CALIBRATED": 0.0}

# 报价性质 → 换算为含税成交价的参数（D-041）；不在表中的性质不换算
PRICE_NATURE_CONV = {"公布价": "CONV_PUBLIC", "渠道价": "CONV_CHANNEL", "目录价": "CONV_LIST"}

# 高配暂无专属 CPU 选择规则时沿用标准档（D-034、D-042）
TIER_FALLBACK = {"高配": "标准"}

# 无 CPU 模板（机箱、扩展柜、专属平台）不分代际档次，统一查这一行 CPU 对照（CPU-NONE × 0）
NO_CPU_SOCKET = "0S"
NO_CPU_KEY = "0S|通用|通用"
# 规格与代际维护脚本跳过的类别：机箱类没有代际、路数可核对；小型机与 HMC 的代际、路数由小型机模型维护（D-062）；大型机与整机柜由专属模型维护
NO_CPU_CLASSES = {"刀片机箱", "多节点机箱", "存储扩展柜", "其他机箱", "小型机", "小型机管理控制台（HMC）"} | LARGE_SYSTEM_CLASSES
# 模板底座参数尚无价格样本、待采集校准：计价但给出警告（可信等级 D）
PROVISIONAL_EVIDENCE = "推算待校准"

MANUAL_PRICING = "需人工定价"

# BOM 数量规则：按设备自身规格计量（内存槽数、最大硬盘位）；规则为空的行按 BOM 数量固定计
QTY_RULE_MEM = "内存半槽"      # 内存条数 = 内存槽数 ÷ 2（向上取整）
QTY_RULE_DATA = "数据盘"       # 硬盘总数 = max(2, 硬盘位 ÷ 4 取整)，扣除固定盘后为数据盘
QTY_RULE_RAID = "盘位≥8"       # 硬盘位 ≥ 8 才计入
QTY_RULES = (QTY_RULE_MEM, QTY_RULE_DATA, QTY_RULE_RAID)

# 配置类型 = 模板 × 代际 × 档次（D-040）；ID 形如 CFG-R2-2S-D4-CL-STD
TIER_CODE = {"入门": "ENT", "标准": "STD", "高配": "HIGH"}
# 型号层 / 报价层调整（第 9.1 节）。CPU 只能替换或改数量；底座不能调整
ADJUST_ACTIONS = ("改数量", "替换", "新增", "移除")
CPU_CLASSES = {"CPU", "计算模块"}
# BOM 里有专属金额列的部件类；其余部件类（机箱部件等）计入「其他部件」
BUCKET_CLASSES = {"内存", "硬盘", "RAID/HBA"} | CPU_CLASSES
BASE_LINE = "底座"
LAYER_MODEL, LAYER_QUOTE = "型号", "报价"


def config_type_id(template_id: Optional[str], generation: Optional[str], tier: Optional[str]) -> Optional[str]:
    tid = (template_id or "").strip()
    if not tid:
        return None
    body = tid[2:] if tid.startswith("T-") else tid
    tier = (tier or "").strip()
    return f"CFG-{body}-{(generation or '').strip() or '无代际'}-{TIER_CODE.get(tier, tier or '无档次')}"


class FormulaError(ValueError):
    pass


def excel_round(value: float, digits: int = 0) -> float:
    """Excel ROUND：四舍五入远离零。

    二进制浮点会把恰好的 n.5 算成 n.49999999999，先补 1e-9 再取整，与工作簿一致。
    """
    quant = Decimal(1).scaleb(-int(digits))
    adjusted = Decimal(str(value))
    adjusted += Decimal("1e-9") if adjusted >= 0 else Decimal("-1e-9")
    return float(adjusted.quantize(quant, rounding=ROUND_HALF_UP))


def _round(value, digits=0):
    return excel_round(value, digits)


_FUNCS = {
    "ROUND": _round,
    "MIN": min,
    "MAX": max,
    "ABS": abs,
}

_BINOPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
}


def normalize_formula(text: Optional[str]) -> Optional[str]:
    if text is None:
        return None
    s = str(text).strip()
    if s.startswith("="):
        s = s[1:].strip()
    return s or None


def parse_formula(text: str) -> ast.Expression:
    expr = normalize_formula(text)
    if not expr:
        raise FormulaError("公式为空")
    try:
        tree = ast.parse(expr.replace("^", "**"), mode="eval")
    except SyntaxError as exc:
        raise FormulaError(f"公式语法错误：{exc.msg}") from exc
    for node in ast.walk(tree):
        if isinstance(node, (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Constant,
                             ast.Name, ast.Load, ast.Call, ast.USub, ast.UAdd)):
            continue
        if type(node) in _BINOPS:
            continue
        raise FormulaError(f"公式包含不支持的写法：{type(node).__name__}")
    return tree


def formula_names(text: Optional[str]) -> List[str]:
    """公式里引用的命名参数（不含函数名）。"""
    if not normalize_formula(text):
        return []
    tree = parse_formula(text)
    funcs = {id(n.func) for n in ast.walk(tree) if isinstance(n, ast.Call)}
    names = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and id(node) not in funcs:
            up = node.id.upper()
            if up not in names:
                names.append(up)
    return names


def _num(v) -> float:
    # Excel 中空单元格参与运算按 0 处理
    return 0.0 if v is None else float(v)


def _num_or_none(v) -> Optional[float]:
    try:
        return None if v is None or v == "" else float(v)
    except (TypeError, ValueError):
        return None


def evaluate(text: str, resolve) -> float:
    tree = parse_formula(text)

    def ev(node):
        if isinstance(node, ast.Expression):
            return ev(node.body)
        if isinstance(node, ast.Constant):
            if isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
                return float(node.value)
            raise FormulaError("公式只能包含数字")
        if isinstance(node, ast.Name):
            return _num(resolve(node.id.upper()))
        if isinstance(node, ast.UnaryOp):
            v = ev(node.operand)
            return -v if isinstance(node.op, ast.USub) else v
        if isinstance(node, ast.BinOp):
            left, right = ev(node.left), ev(node.right)
            if isinstance(node.op, ast.Div) and right == 0:
                raise FormulaError("除数为 0")
            return _BINOPS[type(node.op)](left, right)
        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name) or node.func.id.upper() not in _FUNCS:
                raise FormulaError("只支持 ROUND / MIN / MAX / ABS 函数")
            args = [ev(a) for a in node.args]
            return float(_FUNCS[node.func.id.upper()](*args))
        raise FormulaError("无法计算的公式")

    return ev(tree)


def _is_blank(v) -> bool:
    return v is None or (isinstance(v, str) and v.strip() == "")


@dataclass
class TemplateAmounts:
    base: Optional[float] = None
    memory: float = 0.0
    disk: float = 0.0
    raid: float = 0.0
    gpu: float = 0.0
    ssd: float = 0.0
    other: float = 0.0   # 内存 / 硬盘 / RAID / GPU 以外的 BOM 部件（如机箱部件），按统一价计入
    std_dimms: float = 0.0
    std_drives: float = 0.0
    error: Optional[str] = None
    # 按规格计量（BOM 含数量规则）时使用；模板金额按 BOM 默认数量计，仅作展示与规格缺失时兜底
    by_spec: bool = False
    mem_unit: float = 0.0
    data_disk_qty: float = 0.0
    data_disk_unit: float = 0.0
    raid_rule: float = 0.0


@dataclass
class DeviceAmounts:
    memory: float
    disk: float
    raid: float
    full_memory: float
    full_disk: float


@dataclass
class PricingContext:
    params: List[Any]
    parts: List[Any]
    cpu_maps: List[Any]
    templates: List[Any]
    boms: List[Any]
    brands: List[Any]
    today: date = field(default_factory=date.today)
    adjustments: List[Any] = field(default_factory=list)

    def __post_init__(self):
        self._adjust: Dict[str, List[Any]] = {}
        for a in self.adjustments:
            self._adjust.setdefault(a.standard_id, []).append(a)
        self._symbols: Dict[str, Tuple[str, Any]] = {}
        for p in self.params:
            if not getattr(p, "is_section", False) and p.name:
                self._symbols[p.name.upper()] = ("param", p)
        for part in self.parts:
            if part.alias and part.alias.upper() not in self._symbols:
                self._symbols[part.alias.upper()] = ("part", part)
        self._parts = {p.pn: p for p in self.parts}
        self._templates = {t.template_id: t for t in self.templates}
        self._cpu = {}
        for c in self.cpu_maps:
            key = f"{c.socket}|{c.generation}|{c.tier}"
            self._cpu.setdefault(key, c)
        self._brands = {}
        for b in self.brands:
            self._brands.setdefault(b.manufacturer, b)
        self._bom_by_tpl: Dict[str, List[Any]] = {}
        for b in self.boms:
            self._bom_by_tpl.setdefault(b.template_id, []).append(b)
        self._sym_cache: Dict[str, Optional[float]] = {}
        self._sym_err: Dict[str, str] = {}
        self._part_cache: Dict[str, Optional[float]] = {}
        self._part_err: Dict[str, str] = {}
        self._tpl_cache: Dict[str, TemplateAmounts] = {}
        self._stack: List[str] = []

    # ---------- 命名参数 / 部件单价 ----------
    def known_names(self) -> List[str]:
        return sorted(self._symbols)

    def symbol(self, name: str) -> Optional[float]:
        name = name.upper()
        if name in self._sym_cache:
            return self._sym_cache[name]
        if name in self._sym_err:
            raise FormulaError(self._sym_err[name])
        if name not in self._symbols:
            raise FormulaError(f"未知名称 {name}")
        if name in self._stack:
            raise FormulaError("循环引用：" + " → ".join(self._stack + [name]))
        kind, obj = self._symbols[name]
        self._stack.append(name)
        try:
            if kind == "param":
                val = self._eval_cell(obj.formula, obj.value)
            else:
                val = self.part_price(obj.pn, strict=True)
        except FormulaError as exc:
            self._sym_err[name] = str(exc)
            raise
        finally:
            self._stack.pop()
        self._sym_cache[name] = val
        return val

    def _eval_cell(self, formula, value) -> Optional[float]:
        if normalize_formula(formula):
            return evaluate(formula, self.symbol)
        return None if value is None else float(value)

    def part_price(self, pn: Optional[str], strict: bool = False) -> Optional[float]:
        if not pn:
            return None
        if pn in self._part_cache:
            return self._part_cache[pn]
        if pn in self._part_err:
            if strict:
                raise FormulaError(self._part_err[pn])
            return None
        part = self._parts.get(pn)
        if part is None:
            return None
        try:
            val = self._eval_cell(part.price_formula, part.price_value)
            if val is not None:
                val *= self.conversion(getattr(part, "price_nature", None))
        except FormulaError as exc:
            self._part_err[pn] = str(exc)
            if strict:
                raise
            return None
        self._part_cache[pn] = val
        return val

    def conversion(self, nature: Optional[str]) -> float:
        name = PRICE_NATURE_CONV.get(nature or "")
        if not name or name not in self._symbols:
            return 1.0
        val = self.symbol(name)
        return 1.0 if val is None else val

    def spare_price(self, part) -> Optional[float]:
        try:
            return self._eval_cell(getattr(part, "spare_formula", None), getattr(part, "spare_value", None))
        except FormulaError:
            return None

    def sample_price(self, pn: Optional[str]) -> Optional[float]:
        """成交 / 公布样本里部件的成交时点价：有备件价（停产件的现行市场价）取备件价，否则取新品价。
        样本反推底座时用它扣减，避免把新品口径的停产 CPU 价从现时成交价里扣掉（D-065）。"""
        spare = self.spare_price(self._parts.get(pn)) if pn in self._parts else None
        return spare if spare is not None else self.part_price(pn)

    def raw_part_price(self, part) -> Optional[float]:
        try:
            return self._eval_cell(part.price_formula, part.price_value)
        except FormulaError:
            return None

    def param_value(self, p) -> Tuple[Optional[float], Optional[str]]:
        try:
            if p.name:
                return self.symbol(p.name), None
            return self._eval_cell(p.formula, p.value), None
        except FormulaError as exc:
            return None, str(exc)

    def part_value(self, part) -> Tuple[Optional[float], Optional[str]]:
        val = self.part_price(part.pn)
        return val, self._part_err.get(part.pn)

    # ---------- 模板 ----------
    def template_amounts(self, template_id: str) -> Optional[TemplateAmounts]:
        tpl = self._templates.get(template_id)
        if tpl is None:
            return None
        if template_id in self._tpl_cache:
            return self._tpl_cache[template_id]
        amt = TemplateAmounts()
        try:
            amt.base = self._eval_cell(tpl.base_formula, tpl.base_value)
        except FormulaError as exc:
            amt.error = f"底座公式：{exc}"
        for row in self._bom_by_tpl.get(template_id, []):
            line = self.bom_line(row)
            qty = row.qty or 0
            amt.memory += line["memory"]
            amt.disk += line["disk"]
            amt.raid += line["raid"]
            amt.gpu += line["gpu"]
            amt.ssd += line["ssd"]
            amt.other += line["other"]
            if line["part_class"] == "内存":
                amt.std_dimms += qty
            elif line["part_class"] == "硬盘":
                amt.std_drives += qty
            rule = (getattr(row, "qty_rule", None) or "").strip()
            if rule in QTY_RULES:
                amt.by_spec = True
                unit = line["unit_price"] or 0.0
                if rule == QTY_RULE_MEM:
                    amt.mem_unit += unit
                elif rule == QTY_RULE_DATA:
                    amt.data_disk_qty += qty
                    amt.data_disk_unit += unit
                else:
                    amt.raid_rule += line["subtotal"]
        self._tpl_cache[template_id] = amt
        return amt

    def device_amounts(self, amt: TemplateAmounts, d) -> DeviceAmounts:
        """内存 / 硬盘 / RAID 金额。按规格计量的模板用设备自身的内存槽数、硬盘位；缺规格时取模板默认数量。"""
        slots, bays = _num_or_none(d.memory_slots), _num_or_none(d.max_drives)
        if not amt.by_spec:
            # 满配只放大不缩小：设备槽位少于模板标准时满配取标准金额
            return DeviceAmounts(amt.memory, amt.disk, amt.raid,
                                 max(amt.memory, self._scaled(slots, amt.memory, amt.std_dimms)),
                                 max(amt.disk, self._scaled(bays, amt.disk, amt.std_drives)))
        memory, full_memory = amt.memory, amt.memory
        if slots is not None:
            memory = math.ceil(slots / 2) * amt.mem_unit
            full_memory = max(memory, excel_round(slots * amt.mem_unit, 0))
        disk, raid, full_disk = amt.disk, amt.raid, amt.disk
        if bays is not None:
            fixed_qty = amt.std_drives - amt.data_disk_qty
            fixed_amount = amt.disk - amt.data_disk_qty * amt.data_disk_unit
            disk = fixed_amount + max(0.0, max(2, math.floor(bays / 4)) - fixed_qty) * amt.data_disk_unit
            full_disk = max(disk, excel_round(fixed_amount + max(0.0, bays - fixed_qty) * amt.data_disk_unit, 0))
            raid = amt.raid - amt.raid_rule + (amt.raid_rule if bays >= 8 else 0.0)
        return DeviceAmounts(memory, disk, raid, full_memory, full_disk)

    def bom_line(self, row) -> Dict[str, Any]:
        part = self._parts.get(row.pn)
        part_class = (part.part_class if part else None) or ""
        flag = (part.exclusion_flag if part else None) or ""
        price = self.part_price(row.pn) if part else None
        subtotal = (row.qty or 0) * price if (row.qty is not None and price is not None) else 0.0
        return {
            "part_class": part_class,
            "part_subclass": (part.part_subclass if part else None) or "",
            "description": (part.description if part else None) or "",
            "exclusion_flag": flag,
            "unit_price": price,
            "subtotal": subtotal,
            "memory": subtotal if part_class == "内存" else 0.0,
            "disk": subtotal if part_class == "硬盘" else 0.0,
            "raid": subtotal if part_class == "RAID/HBA" else 0.0,
            "gpu": subtotal if flag == "GPU" else 0.0,
            "ssd": subtotal if flag == "SSD" else 0.0,
            "other": subtotal if part_class not in BUCKET_CLASSES and flag != "GPU" else 0.0,
            "part_found": part is not None,
        }

    def cpu_for(self, socket, generation, tier):
        if socket == NO_CPU_SOCKET and NO_CPU_KEY in self._cpu:
            return self._cpu[NO_CPU_KEY]
        hit = self._cpu.get(f"{socket}|{generation}|{tier}")
        if hit is None and tier in TIER_FALLBACK:
            hit = self._cpu.get(f"{socket}|{generation}|{TIER_FALLBACK[tier]}")
        return hit

    def has_exact_cpu(self, socket, generation, tier) -> bool:
        if socket == NO_CPU_SOCKET and NO_CPU_KEY in self._cpu:
            return True
        return f"{socket}|{generation}|{tier}" in self._cpu

    def is_official(self, pn: Optional[str]) -> bool:
        part = self._parts.get(pn) if pn else None
        return (getattr(part, "price_nature", None) or "") == OFFICIAL_NATURE

    def map_unit_price(self, m) -> Tuple[Optional[float], Optional[str]]:
        """CPU 对照行的计价单价：不低于同插座类、同代际低档行的单价。返回 (单价, 被抬价时所依据的 PN)。"""
        own = self.part_price(m.pn)
        if own is None or m.tier not in TIER_ORDER:
            return own, None
        best, src = own, None
        for lower in TIER_ORDER[:TIER_ORDER.index(m.tier)]:
            c = self._cpu.get(f"{m.socket}|{m.generation}|{lower}")
            p = self.part_price(c.pn) if c is not None else None
            if p is not None and p > best:
                best, src = p, c.pn
        return best, src

    def brand_coefficient(self, manufacturer: str) -> float:
        b = self._brands.get(manufacturer)
        if b is None or b.coefficient is None:
            return 1.0
        return float(b.coefficient)

    # ---------- 设备 ----------
    def compute_device(self, d, extra_adjustments: Optional[List[Any]] = None,
                       with_lines: bool = False, bare_chassis: bool = False) -> Dict[str, Any]:
        """按「配置类型标准配置 → 型号默认配置 → 报价实际配置」三层计价（D-040）。

        extra_adjustments 为报价层调整，格式同型号层，只警告不阻断；with_lines 时附带逐行配置。
        """
        out: Dict[str, Any] = {
            "cpu_pn": None, "cpu_qty": None, "cpu_unit_price": None, "cpu_subtotal": None,
            "memory_price": None, "disk_price": None, "raid_price": None, "gpu_price": None, "other_price": None,
            "base_price": None, "anchor_price": None, "brand_coefficient": None,
            "corrected_price": None, "corrected_ratio": None, "price_basis": None,
            "full_memory_price": None, "full_disk_price": None, "full_price": None,
            "pricing_scope": "适用", "price_status": "已计价", "reference_price": None,
            "confidence": None, "confidence_note": None,
            "price_deviation": None, "cpu_source": None, "warnings": [],
            "config_type_id": None, "adjust_price": 0.0, "adjust_full_price": 0.0,
            "adjustments": [], "config_adjusted": None,
        }
        warnings: List[str] = out["warnings"]
        q = d.original_price
        tid = (d.template_id or "").strip()
        out.update(self._lifecycle(d))
        # 算不出模型价时不回退到原整机价（D-045）
        mclass = (d.machine_class or "").strip()
        is_dedicated = bool(tid) and tid.startswith(DEDICATED_MODEL_PREFIXES) and mclass != OUT_OF_SCOPE_CLASS
        if mclass in NOT_APPLICABLE_CLASSES and not is_dedicated:
            out["pricing_scope"] = "不适用本模型"
            return self._manual(out, OUT_OF_SCOPE if mclass == OUT_OF_SCOPE_CLASS else PENDING_MODEL)
        if not tid:
            return self._manual(out, "未归模板")
        out["config_type_id"] = config_type_id(tid, d.generation, d.tier)

        tpl = self._templates.get(tid)
        amt = self.template_amounts(tid) if tpl else None
        if tpl is None:
            warnings.append(f"模板 {tid} 不存在")
        elif amt and amt.error:
            warnings.append(amt.error)

        cpu = self._standard_cpu(d, tpl)
        lines = self.config_lines(d, amt, cpu) if amt is not None else []
        adjs = [(LAYER_MODEL, a) for a in self._adjust.get(d.standard_id, [])] \
            + [(LAYER_QUOTE, a) for a in (extra_adjustments or [])]
        res = self.apply_adjustments(d, lines, cpu, adjs)
        out["adjustments"] = res["items"]
        out["config_adjusted"] = "有型号调整" if any(i["layer"] == LAYER_MODEL for i in res["items"]) else "无"
        for msg in res["errors"]:
            warnings.append(msg)
        if with_lines:
            out["config_lines"] = res["lines"]

        cpu = res["cpu"]
        out["cpu_pn"] = cpu["pn"] or "缺CPU键"
        out["cpu_qty"], out["cpu_unit_price"], out["cpu_source"] = cpu["qty"], cpu["unit"], cpu["source"]
        if cpu["pn"] and out["cpu_unit_price"] is None:
            warnings.append(f"部件库缺少 {out['cpu_pn']} 单价")
        if out["cpu_qty"] is not None and out["cpu_unit_price"] is not None:
            out["cpu_subtotal"] = float(out["cpu_qty"]) * out["cpu_unit_price"]

        if amt is not None:
            dev_amt = self.device_amounts(amt, d)
            out["memory_price"] = dev_amt.memory
            out["disk_price"] = dev_amt.disk
            out["raid_price"] = dev_amt.raid
            out["gpu_price"] = amt.gpu
            out["other_price"] = amt.other
            out["base_price"] = amt.base
            out["full_memory_price"] = dev_amt.full_memory
            out["full_disk_price"] = dev_amt.full_disk
        out["adjust_price"], out["adjust_full_price"] = res["delta"], res["full_delta"]

        gen = (d.generation or "").strip()
        k = 1.0 if (gen in BRAND_NEUTRAL_GENERATIONS or mclass in BRAND_NEUTRAL_CLASSES) else self.brand_coefficient(d.manufacturer)
        out["brand_coefficient"] = k

        no_cpu = tpl is not None and tpl.socket == NO_CPU_SOCKET
        if (getattr(d, "generation_basis", None) or "") == GEN_UNVERIFIED and not no_cpu:
            warnings.append(f"代际 {gen or '空'} 未核实（无规格或官方依据）")
        if tpl is not None and (tpl.evidence or "") == PROVISIONAL_EVIDENCE:
            warnings.append(f"模板 {tid} 底座参数为推算值，待采集校准")
        slots, sockets = _num_or_none(d.memory_slots), _num_or_none(d.cpu_sockets)
        if slots is not None and sockets and slots > sockets * SLOTS_PER_SOCKET_MAX + 8:
            warnings.append(f"规格可疑：{sockets:g} 路 {slots:g} 个内存槽")

        if amt is not None and out["cpu_subtotal"] is not None:
            # 品牌系数只作用于国内价 CPU 和底座（D-033）；官网价 CPU、内存、硬盘、型号调整部件按统一价计入（D-052）
            official = out["cpu_subtotal"] if self.is_official(out["cpu_pn"]) else 0.0
            branded = out["cpu_subtotal"] - official + _num(out["base_price"])
            common = official + _num(out["raid_price"]) + _num(out["gpu_price"]) + _num(out["other_price"])
            adjust, adjust_full = out["adjust_price"], out["adjust_full_price"]
            out["anchor_price"] = branded + common + _num(out["memory_price"]) + _num(out["disk_price"]) + adjust
            out["corrected_price"] = excel_round(
                branded * k + common + _num(out["memory_price"]) + _num(out["disk_price"]) + adjust, 0)
            # 满配只放大不缩小
            out["full_price"] = max(out["corrected_price"], excel_round(
                branded * k + common + _num(out["full_memory_price"]) + _num(out["full_disk_price"])
                + adjust_full, 0))
        else:
            return self._manual(out, "缺CPU键" if out["cpu_pn"] == "缺CPU键" else "部件缺价")
        out["corrected_ratio"] = self._ratio(out["corrected_price"], q)
        direct = self._is_direct(d, tpl)
        out["price_basis"] = (tpl.evidence or "标准配置") if direct else "标准配置"
        out["price_deviation"] = self._deviation(out["anchor_price"], out["corrected_ratio"])
        out["reference_price"] = excel_round(out["corrected_price"], -2)
        out["confidence"], out["confidence_note"] = self._confidence(direct, warnings)
        if not bare_chassis:
            self._apply_full_box(d, out)
        return out

    def _apply_full_box(self, d, out: Dict[str, Any]) -> None:
        """整箱型号：参考价 = 空机箱 + 节点数 × 节点满配。节点规格来自 FULL_BOXES，不把节点价写进机箱模板。"""
        spec = full_box_spec(getattr(d, "manufacturer", None), getattr(d, "model", None),
                             getattr(d, "machine_class", None))
        n = int(d.node_slots) if getattr(d, "node_slots", None) else 0
        if spec is None or n <= 0 or out.get("corrected_price") is None:
            return
        node = SimpleNamespace(
            id=None, standard_id=None, manufacturer=d.manufacturer, model=spec.node_model, alias=None,
            machine_class=spec.node_class, template_id=spec.node_template, tier=d.tier or "标准",
            generation=spec.node_generation, generation_basis="补采核实", original_price=None,
            memory_slots=spec.node_memory_slots, max_drives=spec.node_drives, cpu_sockets=spec.node_sockets,
            eos_date=None, eosl_date=None, date_basis=None, release_date=None,
        )
        node_out = self.compute_device(node, with_lines=False, bare_chassis=True)
        node_price = node_out.get("full_price")
        if node_price is None:
            out["warnings"].append(f"{spec.node_model} 无满配价，整箱未合成")
            out["confidence"], out["confidence_note"] = self._confidence(False, out["warnings"])
            return
        chassis_price = out["corrected_price"]
        total = excel_round(chassis_price + n * node_price, 0)
        out["corrected_price"] = total
        out["full_price"] = total
        out["anchor_price"] = total
        out["reference_price"] = excel_round(total, -2)
        out["corrected_ratio"] = self._ratio(total, d.original_price)
        out["price_deviation"] = self._deviation(total, out["corrected_ratio"])
        out["price_basis"] = (f"整箱：空机箱 {chassis_price:.0f} + {n} × {spec.node_model} 满配 {node_price:.0f}"
                              "（内存槽插满；节点硬盘按模板标准配置）")
        for w in node_out["warnings"]:
            msg = f"节点：{w}"
            if msg not in out["warnings"]:
                out["warnings"].append(msg)
        out["confidence"], out["confidence_note"] = self._confidence(False, out["warnings"])

    # ---------- 配置行与调整（D-040） ----------
    def _standard_cpu(self, d, tpl) -> Dict[str, Any]:
        mapped = self.cpu_for(tpl.socket, d.generation, d.tier) if tpl else None
        if mapped is None:
            return {"pn": None, "qty": None, "unit": None, "source": None, "std_qty": None}
        unit, lifted = self.map_unit_price(mapped)
        source = "CPU对照" if self.has_exact_cpu(tpl.socket, d.generation, d.tier) \
            else f"CPU对照（{d.tier}沿用{TIER_FALLBACK.get(d.tier, '')}档）"
        if lifted:
            source += f"（单价低于低档，按 {lifted} 计）"
        return {"pn": mapped.pn, "qty": mapped.qty, "unit": unit, "source": source, "std_qty": mapped.qty}

    def _line(self, kind: str, pn: str, qty: float, full_qty: float, unit: Optional[float],
              rule: str = "") -> Dict[str, Any]:
        part = self._parts.get(pn)
        return {
            "kind": kind, "pn": pn, "part_class": (part.part_class if part else None) or kind,
            "part_subclass": (part.part_subclass if part else None) or "",
            "description": (part.description if part else None) or "",
            "gpu": bool(part and (part.exclusion_flag or "") == "GPU"),
            "qty": qty, "full_qty": full_qty, "unit_price": unit,
            "subtotal": None if unit is None else qty * unit, "rule": rule,
            "std_qty": qty, "std_pn": pn, "change": None,
        }

    def config_lines(self, d, amt: TemplateAmounts, cpu: Dict[str, Any]) -> List[Dict[str, Any]]:
        """标准配置逐行展开：CPU 行 + BOM 行（数量按本机规格计）+ 底座。各行小计之和等于引擎的标准配置金额。"""
        lines: List[Dict[str, Any]] = []
        if cpu["pn"]:
            q = float(cpu["qty"] or 0)
            lines.append(self._line("CPU", cpu["pn"], q, q, cpu["unit"]))
        slots, bays = _num_or_none(d.memory_slots), _num_or_none(d.max_drives)
        fixed_qty = amt.std_drives - amt.data_disk_qty
        for row in self._bom_by_tpl.get((d.template_id or "").strip(), []):
            info = self.bom_line(row)
            q = float(row.qty or 0)
            rule = (getattr(row, "qty_rule", None) or "").strip()
            qty, full = q, q
            if amt.by_spec:
                if rule == QTY_RULE_MEM and slots is not None:
                    qty = float(math.ceil(slots / 2))
                    full = max(qty, slots)
                elif rule == QTY_RULE_DATA and bays is not None:
                    qty = max(0.0, max(2, math.floor(bays / 4)) - fixed_qty)
                    full = max(qty, max(0.0, bays - fixed_qty))
                elif rule == QTY_RULE_RAID and bays is not None:
                    qty = full = q if bays >= 8 else 0.0
            elif info["part_class"] == "内存" and slots and amt.std_dimms:
                full = max(q, q * slots / amt.std_dimms)
            elif info["part_class"] == "硬盘" and bays and amt.std_drives:
                full = max(q, q * bays / amt.std_drives)
            lines.append(self._line("BOM", row.pn, qty, full, info["unit_price"], rule))
        lines.append(self._line(BASE_LINE, BASE_LINE, 1.0, 1.0, amt.base))
        return lines

    def apply_adjustments(self, d, lines: List[Dict[str, Any]], cpu: Dict[str, Any],
                          adjs: List[Tuple[str, Any]]) -> Dict[str, Any]:
        """在标准配置行上依次应用调整。CPU 调整改 CPU 行（参与品牌系数），其余按统一价计差额。
        无效调整不计价，原因写入 items[].error 与 errors（可信等级降为 D）。"""
        cpu = dict(cpu)
        lines = [dict(x) for x in lines]
        items: List[Dict[str, Any]] = []
        errors: List[str] = []
        delta = full_delta = 0.0
        touched: Dict[str, str] = {}
        for layer, a in adjs:
            action = (getattr(a, "action", None) or "").strip()
            pn = (getattr(a, "pn", None) or "").strip()
            new_pn = (getattr(a, "new_pn", None) or "").strip()
            qty = _num_or_none(getattr(a, "qty", None))
            cls_pn = new_pn if action == "替换" else pn
            cls_pn = new_pn if action == "替换" else pn
            item = {"id": getattr(a, "id", None), "layer": layer, "action": action, "pn": pn,
                    "new_pn": new_pn, "qty": qty, "reason": getattr(a, "reason", None),
                    "part_class": getattr(self._parts.get(cls_pn), "part_class", None),
                    "part_class": getattr(self._parts.get(cls_pn), "part_class", None),
                    "operator": getattr(a, "operator", None), "delta": 0.0, "full_delta": 0.0,
                    "std_qty": None, "full_qty": None, "error": None}
            items.append(item)
            target = next((x for x in lines if x["pn"] == pn and x["change"] != "移除"), None) if pn else None
            if target is None and action == "改数量" and \
                    getattr(self._parts.get(pn), "part_class", None) in CPU_CLASSES:
                target = next((x for x in lines if x["kind"] == "CPU"), None)
            # 「替换」不写被替换 PN、新部件为 CPU：即指定 CPU，覆盖 CPU 对照给出的 CPU（与工作簿「指定CPU PN」一致）
            if target is None and action == "替换" and not pn and \
                    getattr(self._parts.get(new_pn), "part_class", None) in CPU_CLASSES:
                target = next((x for x in lines if x["kind"] == "CPU"), None)
            err = self._adjust_error(action, pn, new_pn, qty, target, cpu, touched, layer)
            if err:
                item["error"] = err
                errors.append(f"{layer}调整无效：{action} {pn or new_pn}（{err}）")
                continue
            touched[pn or new_pn] = layer
            part_pn = new_pn if action == "替换" else pn
            is_cpu = (target is not None and target["kind"] == "CPU") or \
                (getattr(self._parts.get(part_pn), "part_class", None) in CPU_CLASSES)
            if target is not None:
                item["std_qty"], item["full_qty"] = target["qty"], target["full_qty"]
            if is_cpu:
                self._adjust_cpu(d, action, new_pn, qty, cpu, lines, layer)
                continue
            unit = self.part_price(part_pn)
            if action == "新增":
                item["delta"] = item["full_delta"] = qty * unit
                line = self._line("调整", pn, qty, qty, unit)
                line.update(std_qty=0.0, std_pn=None, change="新增")
                lines.insert(len(lines) - 1, line)
            elif action == "移除":
                item["delta"] = -target["qty"] * target["unit_price"]
                item["full_delta"] = -target["full_qty"] * target["unit_price"]
                target.update(qty=0.0, full_qty=0.0, subtotal=0.0, change="移除")
            elif action == "改数量":
                item["delta"] = (qty - target["qty"]) * target["unit_price"]
                new_full = max(qty, target["full_qty"])
                item["full_delta"] = (new_full - target["full_qty"]) * target["unit_price"]
                target.update(qty=qty, full_qty=new_full, subtotal=qty * target["unit_price"], change="改数量")
            else:
                diff = unit - target["unit_price"]
                item["delta"], item["full_delta"] = target["qty"] * diff, target["full_qty"] * diff
                new = self._line(target["kind"], new_pn, target["qty"], target["full_qty"], unit, target["rule"])
                new.update(std_qty=target["std_qty"], std_pn=target["std_pn"], change="替换")
                target.clear()
                target.update(new)
            delta += item["delta"]
            full_delta += item["full_delta"]
        errors += self._capacity_errors(d, lines, cpu)
        return {"cpu": cpu, "lines": lines, "items": items, "errors": errors,
                "delta": delta, "full_delta": full_delta}

    def _adjust_error(self, action, pn, new_pn, qty, target, cpu, touched, layer) -> Optional[str]:
        if action not in ADJUST_ACTIONS:
            return "调整类型只能是 " + " / ".join(ADJUST_ACTIONS)
        if pn == BASE_LINE:
            return "底座不能调整"
        key = pn or new_pn
        if key in touched and touched[key] == layer:
            return f"{key} 已有一条{layer}调整，请合并"
        if action == "新增":
            if not pn:
                return "缺少新增部件 PN"
            if pn not in self._parts:
                return f"部件库没有 {pn}"
            if target is not None:
                return f"{pn} 已在配置中，请用「改数量」"
            if getattr(self._parts[pn], "part_class", None) in CPU_CLASSES:
                return "CPU 不能新增，请用「改数量」"
        elif action == "替换":
            if not new_pn or new_pn not in self._parts:
                return f"部件库没有 {new_pn or '替换部件'}"
            new_cls = getattr(self._parts[new_pn], "part_class", None)
            if target is None and not (new_cls in CPU_CLASSES and not pn and not cpu["pn"]):
                return f"配置中没有 {pn or '被替换部件'}"
            if target is not None:
                old_cls = target["part_class"]
                same = (old_cls in CPU_CLASSES and new_cls in CPU_CLASSES) or old_cls == new_cls
                if not same:
                    return f"部件类不一致（{old_cls} → {new_cls}）"
        else:
            if target is None:
                return f"配置中没有 {pn or '该部件'}"
            if action == "移除" and target["kind"] == "CPU":
                return "CPU 不能移除"
        if action in ("改数量", "新增") and (qty is None or qty < 0 or (action == "新增" and qty == 0)):
            return "数量必须为正数" if action == "新增" else "数量不能为负"
        if action == "改数量" and target is not None and target["kind"] == "CPU" and qty == 0:
            return "CPU 数量不能为 0"
        price_pn = new_pn if action == "替换" else pn
        if action in ("新增", "替换") and self.part_price(price_pn) is None:
            return f"部件库缺少 {price_pn} 单价"
        if action in ("改数量", "移除") and target is not None and target["unit_price"] is None:
            return f"部件库缺少 {pn} 单价"
        return None

    def _adjust_cpu(self, d, action, new_pn, qty, cpu, lines, layer) -> None:
        line = next((x for x in lines if x["kind"] == "CPU"), None)
        if action == "替换":
            cpu["pn"], cpu["unit"] = new_pn, self.part_price(new_pn)
            if cpu["qty"] is None:
                cpu["qty"] = _num_or_none(d.cpu_sockets)
            cpu["source"] = f"{layer}调整（替换为 {new_pn}）"
        else:
            cpu["qty"] = qty
            cpu["source"] = (cpu["source"] or "") + f"；{layer}调整数量 {qty:g}"
        q = float(cpu["qty"] or 0)
        new = self._line("CPU", cpu["pn"], q, q, cpu["unit"])
        new.update(std_qty=line["std_qty"] if line else 0.0, std_pn=line["std_pn"] if line else None,
                   change="替换" if action == "替换" or (line and line["change"] == "替换") else "改数量")
        if line is None:
            lines.insert(0, new)
        else:
            line.clear()
            line.update(new)

    @staticmethod
    def _capacity_errors(d, lines, cpu) -> List[str]:
        """调整后的配置超出本机规格（第 7 节硬约束）。"""
        out = []
        sockets, slots, bays = (_num_or_none(d.cpu_sockets), _num_or_none(d.memory_slots),
                                _num_or_none(d.max_drives))
        changed = any(x["change"] for x in lines)
        if not changed:
            return out
        if sockets and cpu["qty"] and float(cpu["qty"]) > sockets:
            out.append(f"配置超出规格：CPU {float(cpu['qty']):g} 颗 > {sockets:g} 路")
        mem = sum(x["qty"] for x in lines if x["part_class"] == "内存")
        if slots and mem > slots:
            out.append(f"配置超出规格：内存 {mem:g} 条 > {slots:g} 个槽")
        disks = sum(x["qty"] for x in lines if x["part_class"] == "硬盘")
        if bays and disks > bays:
            out.append(f"配置超出规格：硬盘 {disks:g} 块 > {bays:g} 个盘位")
        return out

    @staticmethod
    def _manual(out: Dict[str, Any], reason: str) -> Dict[str, Any]:
        out["price_status"] = MANUAL_PRICING
        out["price_basis"] = f"{MANUAL_PRICING}（{reason}）"
        return out

    def _confidence(self, direct: bool, warnings: List[str]) -> Tuple[str, str]:
        """A 校准样本命中（待建）· B 模板锚点型号 · C 同模板推算 · D 部件数据有缺口。"""
        if warnings:
            return "D", "部件数据有缺口：" + "；".join(warnings)
        grade, note = ("B", "模板锚点直接引用的型号") if direct else ("C", "按同模板标准配置推算")
        if grade < "C" and self.threshold("CALIBRATED") != 1:
            return "C", note + "；校准达标前最高标 C 级（D-043）"
        return grade, note

    def threshold(self, name: str) -> float:
        try:
            val = self.symbol(name) if name in self._symbols else None
        except FormulaError:
            val = None
        return PARAM_DEFAULTS[name] if val is None else val

    def _deviation(self, anchor, ratio) -> Optional[str]:
        """原整机价只作参考：新价与原价悬殊时提示复核。"""
        if anchor is None:
            return None
        if ratio is None:
            return "无原价参考"
        if ratio > self.threshold("DEV_HIGH"):
            return "偏高"
        if ratio < self.threshold("DEV_LOW"):
            return "偏低"
        return "正常"

    @staticmethod
    def _scaled(slots, amount, std) -> float:
        if slots is None or not std:
            return amount
        return excel_round(float(slots) * amount / std, 0)

    @staticmethod
    def _ratio(price, q):
        if price is None or not q:
            return None
        return price / q

    @staticmethod
    def _is_direct(d, tpl) -> bool:
        if tpl is None or TIER_FALLBACK.get(d.tier, d.tier) != "标准" or d.generation != tpl.base_generation:
            return False
        listed = (tpl.direct_models or "").upper()
        candidates = [d.model or ""] + (d.alias or "").split("；")[:4]
        return any(c.strip() and f"|{c.strip().upper()}|" in listed for c in candidates)

    def _lifecycle(self, d) -> Dict[str, Any]:
        eos, eosl = d.eos_date, d.eosl_date
        discontinued = None if eos is None else ("是" if eos <= self.today else "否")
        if eos is None and eosl is None:
            status = None
        elif eosl is not None and eosl <= self.today:
            status = "已停保"
        elif eos is not None and eos <= self.today:
            status = "停产仍在保"
        else:
            status = "在售"
        # 推算日期只作提示，不参与停产/停保判断（D-036）
        if status is not None and "推算" in (d.date_basis or ""):
            return {"is_discontinued": None, "lifecycle_status": "待核（日期推算）",
                    "lifecycle_hint": status, "date_reliable": False}
        return {"is_discontinued": discontinued, "lifecycle_status": status,
                "lifecycle_hint": None, "date_reliable": status is not None}

    # ---------- 整框 ----------
    def compute_frame(self, f) -> Dict[str, Any]:
        out = {"frame_price": None, "node_cpu": None, "node_memory": None, "node_disk": None,
               "node_raid": None, "node_gpu": None, "node_base": None, "node_anchor": None,
               "frame_total": None, "error": None}
        try:
            out["frame_price"] = self._eval_cell(f.frame_price_formula, f.frame_price_value)
        except FormulaError as exc:
            out["error"] = f"机框公式：{exc}"
        tid = (f.node_template or "").strip()
        tpl = self._templates.get(tid) if tid else None
        if tpl is None:
            return out
        amt = self.template_amounts(tid)
        cpu = self.cpu_for(tpl.socket, f.generation, f.tier)
        if cpu is not None:
            price, _ = self.map_unit_price(cpu)
            if price is not None and cpu.qty is not None:
                out["node_cpu"] = float(cpu.qty) * price
        out["node_memory"] = amt.memory
        out["node_disk"] = amt.disk
        out["node_raid"] = amt.raid
        out["node_gpu"] = amt.gpu
        out["node_base"] = amt.base
        if out["node_cpu"] is not None:
            out["node_anchor"] = (out["node_cpu"] + amt.memory + amt.disk + amt.raid
                                  + amt.gpu + _num(amt.base))
        n, fp = f.node_count, out["frame_price"]
        if n and n > 0 and fp and fp > 0 and out["node_anchor"] is not None:
            out["frame_total"] = n * out["node_anchor"] + fp
        return out


def validate_formula(text: Optional[str], ctx: PricingContext, self_name: Optional[str] = None) -> None:
    """保存前校验：语法、名称存在、不引用自身。"""
    if not normalize_formula(text):
        return
    names = formula_names(text)
    known = set(ctx.known_names())
    for n in names:
        if self_name and n == self_name.upper():
            raise FormulaError(f"公式不能引用自身 {n}")
        if n not in known:
            raise FormulaError(f"未知名称 {n}")


def price_snapshot(ctx: PricingContext, devices: Iterable[Any]) -> Dict[int, Optional[float]]:
    return {d.id: ctx.compute_device(d)["corrected_price"] for d in devices}
