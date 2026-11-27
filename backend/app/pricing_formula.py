"""共用公式引擎：命名参数求值、循环检测、报价性质换算与保存前校验。

服务器与存储定价模型共用这一套规则：
- 推算规则是命名参数，固定值或以 ``=`` 开头的公式；
- 公式优先于固定值；支持四则运算、括号、乘方与 ROUND/MIN/MAX/ABS；
- 名称大小写不敏感；检测循环引用；
- 未知名称、除数为 0、语法错误必须报出，不得静默当 0。
"""
from __future__ import annotations

import ast
import operator
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple


class FormulaError(ValueError):
    pass


# 推算规则缺少这些参数时的默认值：修正价/原价 超出 DEV_LOW–DEV_HIGH 提示「偏差较大」；CALIBRATED 为校准是否达标
PARAM_DEFAULTS = {"DEV_HIGH": 2.0, "DEV_LOW": 0.5, "CALIBRATED": 0.0}

# 报价性质 → 换算为含税成交价的参数（D-041）；不在表中的性质不换算
PRICE_NATURE_CONV = {"公布价": "CONV_PUBLIC", "渠道价": "CONV_CHANNEL", "目录价": "CONV_LIST"}

MANUAL_PRICING = "需人工定价"

# 存储/服务器共用的系统推算规则（系数先为 1，偏差阈值先用 0.5–2.0，不改变当前价格）
DEFAULT_SYSTEM_PARAMS = [
    ("价格偏差提醒", "DEV_HIGH", "价格偏差上限（修正价/原价）", 2.0,
     "超过即标「偏高」，提示复核；原整机价只作参考"),
    ("价格偏差提醒", "DEV_LOW", "价格偏差下限（修正价/原价）", 0.5,
     "低于即标「偏低」，提示复核"),
    ("价格口径换算（统一为含税成交价，D-041）", "CONV_PUBLIC", "公布价 → 成交价", 1.0,
     "官网、商城公布价折算为含 13% 增值税的成交价；待校准样本标定，标定前为 1"),
    ("价格口径换算（统一为含税成交价，D-041）", "CONV_CHANNEL", "渠道价 → 成交价", 1.0,
     "待校准样本标定，标定前为 1"),
    ("价格口径换算（统一为含税成交价，D-041）", "CONV_LIST", "目录价 → 成交价", 1.0,
     "厂商目录价；待校准样本标定，标定前为 1"),
    ("可信等级（D-043、D-046）", "CALIBRATED", "校准是否达标（1 是 / 0 否）", 0.0,
     "校准样本上达到精度目标后改为 1；为 0 时整机参考价的可信等级最高标 C"),
]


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


def eval_cell(formula, value, resolve) -> Optional[float]:
    """公式优先于固定值；无公式时返回固定值（空则为 None）。"""
    if normalize_formula(formula):
        return evaluate(formula, resolve)
    return None if value is None else float(value)


def validate_formula(text: Optional[str], known_names: Iterable[str],
                     self_name: Optional[str] = None) -> None:
    """保存前校验：语法、名称存在、不引用自身。"""
    if not normalize_formula(text):
        return
    names = formula_names(text)
    known = {n.upper() for n in known_names}
    for n in names:
        if self_name and n == self_name.upper():
            raise FormulaError(f"公式不能引用自身 {n}")
        if n not in known:
            raise FormulaError(f"未知名称 {n}")


def conversion_factor(nature: Optional[str], symbols: Dict[str, Any], resolve) -> float:
    """按报价性质取 CONV_* 换算系数；未登记的性质（如「行业基准」「推算待校准」）不换算。"""
    name = PRICE_NATURE_CONV.get(nature or "")
    if not name or name not in symbols:
        return 1.0
    val = resolve(name)
    return 1.0 if val is None else val


def resolve_named(store: Any, name: str, eval_kind: Callable[[str, Any], Optional[float]]) -> Optional[float]:
    """命名参数求值并检测循环引用。store 需提供 _symbols / _sym_cache / _sym_err / _stack。"""
    name = name.upper()
    if name in store._sym_cache:
        return store._sym_cache[name]
    if name in store._sym_err:
        raise FormulaError(store._sym_err[name])
    if name not in store._symbols:
        raise FormulaError(f"未知名称 {name}")
    if name in store._stack:
        raise FormulaError("循环引用：" + " → ".join(store._stack + [name]))
    kind, obj = store._symbols[name]
    store._stack.append(name)
    try:
        val = eval_kind(kind, obj)
    except FormulaError as exc:
        store._sym_err[name] = str(exc)
        raise
    finally:
        store._stack.pop()
    store._sym_cache[name] = val
    return val


class SymbolTable:
    """命名参数表：公式优先于固定值，检测循环引用，错误不静默归零。"""

    def __init__(self):
        self._symbols: Dict[str, Tuple[str, Any]] = {}
        self._sym_cache: Dict[str, Optional[float]] = {}
        self._sym_err: Dict[str, str] = {}
        self._stack: List[str] = []

    def add_param(self, p) -> None:
        if not getattr(p, "is_section", False) and p.name:
            self._symbols[p.name.upper()] = ("param", p)

    def add_alias(self, name: Optional[str], kind: str, obj) -> None:
        if name and name.upper() not in self._symbols:
            self._symbols[name.upper()] = (kind, obj)

    def known_names(self) -> List[str]:
        return sorted(self._symbols)

    def symbol(self, name: str) -> Optional[float]:
        def ev(kind, obj):
            if kind == "param":
                return eval_cell(obj.formula, obj.value, self.symbol)
            raise FormulaError(f"未知名称 {name}")
        return resolve_named(self, name, ev)

    def eval_cell(self, formula, value) -> Optional[float]:
        return eval_cell(formula, value, self.symbol)

    def param_value(self, p) -> Tuple[Optional[float], Optional[str]]:
        try:
            if p.name:
                return self.symbol(p.name), None
            return self.eval_cell(p.formula, p.value), None
        except FormulaError as exc:
            return None, str(exc)

    def conversion(self, nature: Optional[str]) -> float:
        return conversion_factor(nature, self._symbols, self.symbol)

    def threshold(self, name: str) -> float:
        key = name.upper()
        try:
            val = self.symbol(key) if key in self._symbols else None
        except FormulaError:
            val = None
        return PARAM_DEFAULTS[key] if val is None and key in PARAM_DEFAULTS else (PARAM_DEFAULTS.get(key, 0.0) if val is None else val)


def apply_value_or_formula(data: Dict[str, Any], value_key: str = "value",
                           formula_key: str = "formula") -> Dict[str, Any]:
    """规范化参数/部件更新：公式加 ``=`` 前缀；只改固定值时清空公式。"""
    out = dict(data)
    if formula_key in out:
        out[formula_key] = normalize_formula(out[formula_key])
        if out[formula_key] is not None:
            out[formula_key] = "=" + out[formula_key]
            if value_key not in out:
                out[value_key] = None
    elif value_key in out and out[value_key] is not None:
        out[formula_key] = None
    return out
