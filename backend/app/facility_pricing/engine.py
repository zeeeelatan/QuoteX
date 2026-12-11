"""动环设备定价引擎（独立模块，遵循统一架构规范）。

核心特性：
1. 三价分离：原整机价 / 标准配置参考价（半配/标配）/ 满配参考价（百元取整）。
2. 品牌系数仅作用于核心主机/机柜底座（apply_brand_coef=True），通用电池组/功率模块/制冷核心/室外机/配电支路/软件许可恒为 1.0。
3. 动环品类原生规格上限动态驱动（不照抄主机/存储）：
   - UPS 电源主机：核实 capacity_kva -> 动态驱动功率单元（FAC-UPS-MOD-50K / FAC-UPS-PWR-10K / FAC-UPS-PWR-50K / FAC-UPS-MOD-100K）；
   - 精密空调：核实 cooling_kw -> 动态驱动制冷单元（FAC-AC-COOL-10K / FAC-AC-COOL-20K）；
   - 柴油发电机：核实 capacity_kw -> 动态驱动动力核心单元（FAC-GEN-100K / FAC-GEN-200K / FAC-GEN-250K）。
4. 支持按型号持久化调整（FacilityDeviceAdjustment）与前端非持久化报价试算（extra_adjustments）。
"""
from __future__ import annotations

import ast
import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.facility_pricing import (
    FacilityDevice,
    FacilityDeviceAdjustment,
    FacilityPricingBom,
    FacilityPricingBrand,
    FacilityPricingParam,
    FacilityPricingPart,
    FacilityPricingTemplate,
)


def _safe_eval(expr: str, env: Dict[str, float]) -> Optional[float]:
    if not expr:
        return None
    s = expr.strip()
    if s.startswith("="):
        s = s[1:].strip()

    def _round(x: float, ndigits: int = 0) -> float:
        factor = 10 ** int(ndigits)
        return math.floor(x * factor + 0.5) / factor

    allowed_funcs = {"ROUND": _round, "round": _round, "MAX": max, "MIN": min}

    def _eval_node(node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return _eval_node(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if isinstance(node, ast.Name):
            if node.id in env:
                return float(env[node.id])
            raise KeyError(f"Unknown symbol: {node.id}")
        if isinstance(node, ast.UnaryOp):
            v = _eval_node(node.operand)
            return +v if isinstance(node.op, ast.UAdd) else -v
        if isinstance(node, ast.BinOp):
            l, r = _eval_node(node.left), _eval_node(node.right)
            if isinstance(node.op, ast.Add):
                return l + r
            if isinstance(node.op, ast.Sub):
                return l - r
            if isinstance(node.op, ast.Mult):
                return l * r
            if isinstance(node.op, ast.Div):
                return l / r if r != 0 else 0.0
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            fn = allowed_funcs.get(node.func.id)
            if fn is None:
                raise ValueError(f"Unsupported function: {node.func.id}")
            return float(fn(*[_eval_node(a) for a in node.args]))
        raise ValueError(f"Unsupported AST node: {type(node).__name__}")

    return _eval_node(ast.parse(s, mode="eval"))


def _round100(val: Optional[float]) -> Optional[int]:
    if val is None:
        return None
    return int(round(val / 100.0) * 100)


@dataclass
class FacilityPricingContext:
    params: Dict[str, float] = field(default_factory=dict)
    param_rows: List[FacilityPricingParam] = field(default_factory=list)
    parts: Dict[str, FacilityPricingPart] = field(default_factory=dict)
    part_prices: Dict[str, float] = field(default_factory=dict)
    templates: Dict[str, FacilityPricingTemplate] = field(default_factory=dict)
    boms: Dict[str, List[FacilityPricingBom]] = field(default_factory=dict)
    brands: Dict[str, FacilityPricingBrand] = field(default_factory=dict)
    adjustments: Dict[str, List[FacilityDeviceAdjustment]] = field(default_factory=dict)

    def get_brand_coef(self, manufacturer: Optional[str]) -> float:
        if not manufacturer:
            return 1.0
        b = self.brands.get(manufacturer.strip())
        return float(b.coefficient) if b and b.coefficient is not None else 1.0

    def compute_template_anchor(self, template_id: str, brand_coef: float = 1.0) -> Dict[str, Any]:
        bom_rows = self.boms.get(template_id, [])
        base_std = gen_std = base_full = gen_full = 0.0
        lines = []
        for b in bom_rows:
            part = self.parts.get(b.pn)
            unit_p = self.part_prices.get(b.pn, 0.0)
            apply_bc = bool(part.apply_brand_coef) if part else False
            coef = brand_coef if apply_bc else 1.0
            std_q = float(b.qty or 0.0)
            full_q = float(b.full_qty if b.full_qty is not None else std_q)
            std_sub = unit_p * std_q * coef
            full_sub = unit_p * full_q * coef
            if apply_bc:
                base_std += std_sub
                base_full += full_sub
            else:
                gen_std += std_sub
                gen_full += full_sub
            lines.append({
                "pn": b.pn,
                "part_class": part.part_class if part else "",
                "description": part.description if part else b.pn,
                "apply_brand_coef": apply_bc,
                "brand_coef": coef,
                "unit_price": round(unit_p, 2),
                "qty": std_q,
                "full_qty": full_q,
                "is_scalable": bool(b.is_scalable),
                "sizing_rule": None,
                "subtotal": round(std_sub, 2),
                "full_subtotal": round(full_sub, 2),
            })
        exact_std = base_std + gen_std
        exact_full = base_full + gen_full
        return {
            "template_id": template_id,
            "base_price": round(base_std, 2),
            "generic_price": round(gen_std, 2),
            "standard_exact": round(exact_std, 2),
            "standard_price": _round100(exact_std),
            "full_exact": round(exact_full, 2),
            "full_price": _round100(exact_full),
            "bom_lines": lines,
        }

    def compute_device(
        self,
        device: FacilityDevice,
        extra_adjustments: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        if device.is_archived or not device.template_id or device.template_id not in self.templates:
            return {
                "id": device.id,
                "standard_id": device.standard_id,
                "manufacturer": device.manufacturer,
                "series": device.series,
                "model": device.model,
                "category_3": device.category_3,
                "verified_subclass": device.verified_subclass,
                "facility_family": device.facility_family,
                "template_id": device.template_id,
                "template_name": None,
                "brand_coef": 1.0,
                "original_price": device.original_price,
                "standard_price": None,
                "standard_exact": None,
                "full_price": None,
                "full_exact": None,
                "base_price": None,
                "generic_price": None,
                "price_ratio": None,
                "is_archived": bool(device.is_archived),
                "archive_reason": device.archive_reason,
                "bom_lines": [],
            }

        tpl = self.templates[device.template_id]
        coef = self.get_brand_coef(device.manufacturer)

        working: List[Dict[str, Any]] = []
        for b in self.boms.get(device.template_id, []):
            working.append({
                "pn": b.pn,
                "qty": float(b.qty or 0.0),
                "full_qty": float(b.full_qty if b.full_qty is not None else (b.qty or 0.0)),
                "is_scalable": bool(b.is_scalable),
                "sizing_rule": None,
            })

        # 动环品类原生规格动态驱动
        kva = device.capacity_kva
        if kva is not None and 1.0 <= kva <= 2500.0:
            for item in working:
                if item["pn"] == "FAC-UPS-PWR-10K":
                    units = max(1, min(20, int(math.ceil(kva / 10.0))))
                    item["qty"] = float(units)
                    item["full_qty"] = float(units)
                    item["sizing_rule"] = f"本机{kva:g}kVA功率"
                elif item["pn"] == "FAC-UPS-PWR-50K":
                    units = max(2, min(16, int(math.ceil(kva / 50.0))))
                    item["qty"] = float(units)
                    item["full_qty"] = float(units)
                    item["sizing_rule"] = f"本机{kva:g}kVA功率"
                elif item["pn"] == "FAC-UPS-MOD-50K":
                    full_m = max(2, min(16, int(math.ceil(kva / 50.0))))
                    std_m = max(1, int(math.ceil(full_m / 2)))
                    item["qty"] = float(std_m)
                    item["full_qty"] = float(full_m)
                    item["sizing_rule"] = f"模块化{kva:g}kVA半配"
                elif item["pn"] == "FAC-UPS-MOD-100K":
                    full_m = max(4, min(20, int(math.ceil(kva / 100.0))))
                    std_m = max(2, int(math.ceil(full_m / 2)))
                    item["qty"] = float(std_m)
                    item["full_qty"] = float(full_m)
                    item["sizing_rule"] = f"兆瓦级{kva:g}kVA半配"

        ckw = device.cooling_kw
        if ckw is not None and 3.0 <= ckw <= 300.0:
            for item in working:
                if item["pn"] == "FAC-AC-COOL-10K":
                    units = max(1, min(15, int(math.ceil(ckw / 10.0))))
                    item["qty"] = float(units)
                    item["full_qty"] = float(units)
                    item["sizing_rule"] = f"本机{ckw:g}kW冷量"
                elif item["pn"] == "FAC-AC-COOL-20K":
                    units = max(2, min(15, int(math.ceil(ckw / 20.0))))
                    item["qty"] = float(units)
                    item["full_qty"] = float(units)
                    item["sizing_rule"] = f"本机{ckw:g}kW冷量"

        gkw = device.capacity_kw
        if gkw is not None and 20.0 <= gkw <= 4000.0:
            for item in working:
                if item["pn"] == "FAC-GEN-100K":
                    units = max(1, min(10, int(math.ceil(gkw / 100.0))))
                    item["qty"] = float(units)
                    item["full_qty"] = float(units)
                    item["sizing_rule"] = f"本机{gkw:g}kW功率"
                elif item["pn"] == "FAC-GEN-200K":
                    units = max(2, min(12, int(math.ceil(gkw / 200.0))))
                    item["qty"] = float(units)
                    item["full_qty"] = float(units)
                    item["sizing_rule"] = f"本机{gkw:g}kW功率"
                elif item["pn"] == "FAC-GEN-250K":
                    units = max(4, min(16, int(math.ceil(gkw / 250.0))))
                    item["qty"] = float(units)
                    item["full_qty"] = float(units)
                    item["sizing_rule"] = f"高压{gkw:g}kW功率"

        all_adjs: List[Dict[str, Any]] = []
        for a in self.adjustments.get(device.standard_id or "", []):
            all_adjs.append({"action": a.action, "pn": a.pn, "new_pn": a.new_pn, "qty": a.qty})
        if extra_adjustments:
            all_adjs.extend(extra_adjustments)

        for adj in all_adjs:
            act = (adj.get("action") or "").strip()
            pn = adj.get("pn")
            new_pn = adj.get("new_pn")
            qty = adj.get("qty")
            if act == "改数量" and pn:
                for item in working:
                    if item["pn"] == pn:
                        item["qty"] = float(qty or 0.0)
                        break
            elif act == "替换" and pn and new_pn:
                for item in working:
                    if item["pn"] == pn:
                        item["pn"] = new_pn
                        if qty is not None:
                            item["qty"] = float(qty)
                        break
            elif act == "移除" and pn:
                working = [item for item in working if item["pn"] != pn]
            elif act == "新增" and pn:
                working.append({
                    "pn": pn,
                    "qty": float(qty if qty is not None else 1.0),
                    "full_qty": float(qty if qty is not None else 1.0),
                    "is_scalable": False,
                    "sizing_rule": "试算新增",
                })

        base_std = gen_std = base_full = gen_full = 0.0
        bom_lines: List[Dict[str, Any]] = []
        for item in working:
            pn = item["pn"]
            part = self.parts.get(pn)
            unit_p = self.part_prices.get(pn, 0.0)
            apply_bc = bool(part.apply_brand_coef) if part else False
            c = coef if apply_bc else 1.0
            std_q = float(item["qty"])
            full_q = max(std_q, float(item["full_qty"]))
            std_sub = unit_p * std_q * c
            full_sub = unit_p * full_q * c
            if apply_bc:
                base_std += std_sub
                base_full += full_sub
            else:
                gen_std += std_sub
                gen_full += full_sub
            bom_lines.append({
                "pn": pn,
                "part_class": part.part_class if part else "",
                "description": part.description if part else pn,
                "apply_brand_coef": apply_bc,
                "brand_coef": c,
                "unit_price": round(unit_p, 2),
                "qty": std_q,
                "full_qty": full_q,
                "is_scalable": item["is_scalable"],
                "sizing_rule": item["sizing_rule"],
                "subtotal": round(std_sub, 2),
                "full_subtotal": round(full_sub, 2),
            })

        exact_std = base_std + gen_std
        exact_full = base_full + gen_full
        std_price = _round100(exact_std)
        full_price = _round100(exact_full)
        orig = float(device.original_price) if device.original_price and device.original_price > 0 else None
        ratio = round(std_price / orig, 3) if (std_price is not None and orig) else None

        return {
            "id": device.id,
            "standard_id": device.standard_id,
            "source_sheet": device.source_sheet,
            "manufacturer": device.manufacturer,
            "series": device.series,
            "model": device.model,
            "category_3": device.category_3,
            "verified_subclass": device.verified_subclass,
            "facility_family": device.facility_family or tpl.family,
            "template_id": device.template_id,
            "template_name": tpl.name,
            "standard_config": tpl.standard_config,
            "brand_coef": coef,
            "original_price": orig,
            "standard_price": std_price,
            "standard_exact": round(exact_std, 2),
            "full_price": full_price,
            "full_exact": round(exact_full, 2),
            "base_price": round(base_std, 2),
            "generic_price": round(gen_std, 2),
            "price_ratio": ratio,
            "classify_basis": device.classify_basis,
            "verify_status": device.verify_status,
            "spec_product_id": device.spec_product_id,
            "rack_units": device.rack_units,
            "capacity_kva": device.capacity_kva,
            "capacity_kw": device.capacity_kw,
            "cooling_kw": device.cooling_kw,
            "phase_type": device.phase_type,
            "topology_or_cooling": device.topology_or_cooling,
            "module_spec": device.module_spec,
            "spec_summary": device.spec_summary,
            "source_level": device.source_level,
            "source_url": device.source_url,
            "evidence_file": device.evidence_file,
            "release_lifecycle": device.release_lifecycle,
            "is_archived": False,
            "archive_reason": None,
            "bom_lines": bom_lines,
        }


def load_facility_context(db: Session) -> FacilityPricingContext:
    ctx = FacilityPricingContext()
    ctx.param_rows = db.query(FacilityPricingParam).order_by(FacilityPricingParam.sort_order, FacilityPricingParam.id).all()
    env: Dict[str, float] = {}
    for p in ctx.param_rows:
        if p.value is not None:
            env[p.name] = float(p.value)
    for _ in range(3):
        for p in ctx.param_rows:
            if p.formula:
                try:
                    v = _safe_eval(p.formula, env)
                    if v is not None:
                        env[p.name] = v
                except Exception:
                    pass
    ctx.params = env

    for pt in db.query(FacilityPricingPart).order_by(FacilityPricingPart.sort_order, FacilityPricingPart.id).all():
        ctx.parts[pt.pn] = pt
        if pt.price_formula:
            try:
                v = _safe_eval(pt.price_formula, env)
                ctx.part_prices[pt.pn] = float(v) if v is not None else float(pt.price_value or 0.0)
            except Exception:
                ctx.part_prices[pt.pn] = float(pt.price_value or 0.0)
        else:
            ctx.part_prices[pt.pn] = float(pt.price_value or 0.0)

    for t in db.query(FacilityPricingTemplate).order_by(FacilityPricingTemplate.sort_order, FacilityPricingTemplate.id).all():
        ctx.templates[t.template_id] = t

    for b in db.query(FacilityPricingBom).order_by(FacilityPricingBom.sort_order, FacilityPricingBom.id).all():
        ctx.boms.setdefault(b.template_id, []).append(b)

    for br in db.query(FacilityPricingBrand).order_by(FacilityPricingBrand.sort_order, FacilityPricingBrand.id).all():
        ctx.brands[br.manufacturer] = br

    for adj in db.query(FacilityDeviceAdjustment).order_by(FacilityDeviceAdjustment.id).all():
        ctx.adjustments.setdefault(adj.standard_id, []).append(adj)

    return ctx
