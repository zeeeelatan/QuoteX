"""共用公式引擎：求值、循环检测、校验与「改固定值清空公式」。"""
from types import SimpleNamespace

import pytest

from app.pricing_formula import (
    FormulaError,
    SymbolTable,
    apply_value_or_formula,
    conversion_factor,
    evaluate,
    formula_names,
    normalize_formula,
    validate_formula,
)


@pytest.fixture(scope="session", autouse=True)
def setup_database():
    yield


def test_evaluate_arithmetic_functions_and_case():
    env = {"P_STO_CACHE32": 2350.0, "K": 1.5}

    def resolve(name):
        return env[name]

    assert evaluate("=1+2*3", resolve) == 7
    assert evaluate("=(1+2)*3", resolve) == 9
    assert evaluate("=ROUND(2.5,0)", resolve) == 3
    assert evaluate("=MIN(3,1,2)", resolve) == 1
    assert evaluate("=MAX(3,1,2)", resolve) == 3
    assert evaluate("=ABS(-4)", resolve) == 4
    assert evaluate("=p_sto_cache32*k", resolve) == 3525
    assert evaluate("=2^3", resolve) == 8
    assert formula_names("=p_sto_cache32*K + ROUND(1,0)") == ["P_STO_CACHE32", "K"]


def test_evaluate_errors_are_not_silent_zero():
    def resolve(name):
        raise FormulaError(f"未知名称 {name}")

    with pytest.raises(FormulaError, match="未知名称"):
        evaluate("=MISSING", resolve)
    with pytest.raises(FormulaError, match="除数为 0"):
        evaluate("=1/0", lambda n: 0)
    with pytest.raises(FormulaError, match="语法错误"):
        evaluate("=1+", lambda n: 0)
    with pytest.raises(FormulaError, match="只支持"):
        evaluate("=IF(1,2,3)", lambda n: 0)


def test_formula_overrides_fixed_value_and_cycle_is_detected():
    a = SimpleNamespace(name="A", value=10.0, formula="=B+1", is_section=False)
    b = SimpleNamespace(name="B", value=5.0, formula=None, is_section=False)
    table = SymbolTable()
    table.add_param(a)
    table.add_param(b)
    assert table.symbol("A") == 6
    assert table.param_value(a) == (6, None)
    # 固定值被公式覆盖
    a.formula = None
    table = SymbolTable()
    table.add_param(a)
    table.add_param(b)
    assert table.symbol("A") == 10

    a.formula = "=B"
    b.formula = "=A"
    table = SymbolTable()
    table.add_param(a)
    table.add_param(b)
    with pytest.raises(FormulaError, match="循环引用"):
        table.symbol("A")
    val, err = table.param_value(a)
    assert val is None and "循环引用" in err


def test_validate_formula_and_conversion_skips_industry_basis():
    known = ["P_STO_CACHE32", "CONV_PUBLIC"]
    validate_formula("=P_STO_CACHE32*2", known)
    with pytest.raises(FormulaError, match="未知名称"):
        validate_formula("=NOT_THERE", known)
    with pytest.raises(FormulaError, match="不能引用自身"):
        validate_formula("=FOO+1", ["FOO"], "FOO")

    symbols = {"CONV_PUBLIC": object()}
    assert conversion_factor("公布价", symbols, lambda n: 1.0) == 1.0
    assert conversion_factor("行业基准", symbols, lambda n: 0) == 1.0
    assert conversion_factor("推算待校准", symbols, lambda n: 0) == 1.0


def test_apply_value_or_formula_clears_formula():
    assert apply_value_or_formula({"value": 100}) == {"value": 100, "formula": None}
    assert apply_value_or_formula({"formula": "=A+1"}) == {"formula": "=A+1", "value": None}
    assert apply_value_or_formula({"formula": "B*2"}) == {"formula": "=B*2", "value": None}
    # 同时传公式时保留公式，不因旧值清掉
    assert apply_value_or_formula({"value": 100, "formula": "=A"}) == {"value": 100, "formula": "=A"}
    # 只改备注不影响公式
    assert apply_value_or_formula({"note": "x"}) == {"note": "x"}
    assert apply_value_or_formula(
        {"price_value": 12, "description": "d"}, value_key="price_value", formula_key="price_formula",
    ) == {"price_value": 12, "description": "d", "price_formula": None}
    assert normalize_formula("= A + 1 ") == "A + 1"
