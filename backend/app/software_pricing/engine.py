"""软件定价引擎（独立模块，遵循统一架构规范）。

核心特性：
1. 三价分离：原表价格 / 标准配置参考价（默认起配口径）/ 企业规模参考价（集群/高可用规模，百元取整）。
2. 厂商系数隔离：仅商业授权软件的「版本/平台基础包」乘厂商梯队系数（apply_brand_coef=True）；
   可伸缩核数/路数/容量/网元/并发用户扩展包及全部开源技术支持基准包恒为 1.0。
3. 四类软件属性分流：
   - 商业授权软件：计算企业级等效含税成交基准原值；
   - 开源软件·支持基准：原厂许可费=0，按商业技术支持订阅等效基准核定维保计费基数；
   - 随硬件附带·不独立计价 / 跨类硬件一体机待归并：保留全量台账可检索可审计，参考价返回 None 不虚构软件价。
4. 支持按型号持久化调整（SoftwareDeviceAdjustment）与前端非持久化报价试算（extra_adjustments）。
"""
from __future__ import annotations

import ast
import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.software_pricing import (
    SoftwareDevice,
    SoftwareDeviceAdjustment,
    SoftwarePricingBom,
    SoftwarePricingBrand,
    SoftwarePricingParam,
    SoftwarePricingPart,
    SoftwarePricingTemplate,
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
class SoftwarePricingContext:
    params: Dict[str, float] = field(default_factory=dict)
    param_rows: List[SoftwarePricingParam] = field(default_factory=list)
    parts: Dict[str, SoftwarePricingPart] = field(default_factory=dict)
    part_prices: Dict[str, float] = field(default_factory=dict)
    templates: Dict[str, SoftwarePricingTemplate] = field(default_factory=dict)
    boms: Dict[str, List[SoftwarePricingBom]] = field(default_factory=dict)
    brands: Dict[str, SoftwarePricingBrand] = field(default_factory=dict)
    adjustments: Dict[str, List[SoftwareDeviceAdjustment]] = field(default_factory=dict)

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
                "metric_unit": part.metric_unit if part else "",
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

    def _base_device_payload(self, device: SoftwareDevice) -> Dict[str, Any]:
        return {
            "id": device.id,
            "seq_no": device.seq_no,
            "standard_id": device.standard_id,
            "orig_row": device.orig_row,
            "group_id": device.group_id,
            "manufacturer": device.manufacturer,
            "series": device.series,
            "model": device.model,
            "canonical_name": device.canonical_name,
            "scenario": device.scenario,
            "category_2": device.category_2,
            "category_3": device.category_3,
            "device_grade": device.device_grade,
            "orig_remark": device.orig_remark,
            "software_nature": device.software_nature,
            "in_standalone_pricing": bool(device.in_standalone_pricing),
            "software_family": device.software_family,
            "template_id": device.template_id,
            "original_price": device.original_price,
            "license_mode": device.license_mode,
            "metric_unit": device.metric_unit,
            "std_scope_desc": device.std_scope_desc,
            "serviceability": device.serviceability,
            "root_cause_tag": device.root_cause_tag,
            "classify_basis": device.classify_basis,
            "verify_status": device.verify_status,
            "spec_product_id": device.spec_product_id,
            "spec_match_method": device.spec_match_method,
            "ga_date": device.ga_date,
            "eos_date": device.eos_date,
            "eosl_date": device.eosl_date,
            "lifecycle_status": device.lifecycle_status,
            "lifecycle_basis": device.lifecycle_basis,
            "spec_summary": device.spec_summary,
            "source_level": device.source_level,
            "source_url": device.source_url,
            "evidence_file": device.evidence_file,
            "is_archived": bool(device.is_archived),
            "archive_reason": device.archive_reason,
            "adjustment_count": len(self.adjustments.get(device.standard_id or "", [])),
        }

    def compute_device(
        self,
        device: SoftwareDevice,
        extra_adjustments: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        payload = self._base_device_payload(device)
        if (
            device.is_archived
            or not device.in_standalone_pricing
            or not device.template_id
            or device.template_id not in self.templates
        ):
            payload.update({
                "template_name": None,
                "full_scope_desc": None,
                "brand_coef": None,
                "standard_price": None,
                "standard_exact": None,
                "full_price": None,
                "full_exact": None,
                "base_price": None,
                "generic_price": None,
                "price_ratio": None,
                "est_annual_maint": None,
                "non_pricing_label": device.software_nature or "非独立计价软件",
                "bom_lines": [],
            })
            return payload

        tpl = self.templates[device.template_id]
        coef = self.get_brand_coef(device.manufacturer)

        working: List[Dict[str, Any]] = []
        for b in self.boms.get(device.template_id, []):
            working.append({
                "pn": b.pn,
                "qty": float(b.qty or 0.0),
                "full_qty": float(b.full_qty if b.full_qty is not None else (b.qty or 0.0)),
                "is_scalable": bool(b.is_scalable),
                "sizing_rule": "可扩展授权/支持单元" if b.is_scalable else "平台基础底座",
            })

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
            if act == "set_qty" and pn is not None and qty is not None:
                for item in working:
                    if item["pn"] == pn:
                        item["qty"] = float(qty)
                        item["sizing_rule"] = "手工调整规模"
                        break
            elif act == "replace" and pn and new_pn:
                for item in working:
                    if item["pn"] == pn:
                        item["pn"] = new_pn
                        if qty is not None:
                            item["qty"] = float(qty)
                        item["sizing_rule"] = "手工替换组件"
                        break
            elif act == "add" and (new_pn or pn):
                target_pn = new_pn or pn
                q = float(qty if qty is not None else 1.0)
                working.append({
                    "pn": target_pn,
                    "qty": q,
                    "full_qty": q,
                    "is_scalable": True,
                    "sizing_rule": "手工新增选件",
                })
            elif act == "remove" and pn:
                working = [item for item in working if item["pn"] != pn]

        base_std = gen_std = base_full = gen_full = 0.0
        lines = []
        for item in working:
            pn = item["pn"]
            part = self.parts.get(pn)
            unit_p = self.part_prices.get(pn, 0.0)
            apply_bc = bool(part.apply_brand_coef) if part else False
            line_coef = coef if apply_bc else 1.0
            q_std = float(item["qty"])
            q_full = float(item["full_qty"])
            sub_std = unit_p * q_std * line_coef
            sub_full = unit_p * q_full * line_coef
            if apply_bc:
                base_std += sub_std
                base_full += sub_full
            else:
                gen_std += sub_std
                gen_full += sub_full
            lines.append({
                "pn": pn,
                "part_class": part.part_class if part else "",
                "description": part.description if part else pn,
                "metric_unit": part.metric_unit if part else "",
                "apply_brand_coef": apply_bc,
                "brand_coef": line_coef,
                "unit_price": round(unit_p, 2),
                "qty": q_std,
                "full_qty": q_full,
                "is_scalable": bool(item["is_scalable"]),
                "sizing_rule": item["sizing_rule"],
                "subtotal": round(sub_std, 2),
                "full_subtotal": round(sub_full, 2),
            })

        exact_std = base_std + gen_std
        exact_full = base_full + gen_full
        std_price = _round100(exact_std)
        full_price = _round100(exact_full)
        ratio = None
        if device.original_price and device.original_price > 0 and std_price is not None:
            ratio = round(std_price / device.original_price, 3)

        est_maint = round(std_price * 0.08 * 1.06, -1) if std_price is not None else None

        payload.update({
            "template_name": tpl.name,
            "metric_unit": device.metric_unit or tpl.metric_unit,
            "std_scope_desc": device.std_scope_desc or tpl.standard_config,
            "full_scope_desc": tpl.full_config,
            "brand_coef": coef,
            "standard_price": std_price,
            "standard_exact": round(exact_std, 2),
            "full_price": full_price,
            "full_exact": round(exact_full, 2),
            "base_price": round(base_std, 2),
            "generic_price": round(gen_std, 2),
            "price_ratio": ratio,
            "est_annual_maint": int(est_maint) if est_maint is not None else None,
            "non_pricing_label": None,
            "bom_lines": lines,
        })
        return payload


def load_software_context(db: Session) -> SoftwarePricingContext:
    ctx = SoftwarePricingContext()
    param_rows = db.query(SoftwarePricingParam).order_by(SoftwarePricingParam.sort_order, SoftwarePricingParam.id).all()
    ctx.param_rows = param_rows

    env: Dict[str, float] = {}
    pending = []
    for p in param_rows:
        if p.value is not None and not p.formula:
            env[p.name] = float(p.value)
        elif p.formula:
            pending.append(p)
        elif p.value is not None:
            env[p.name] = float(p.value)

    for _ in range(5):
        if not pending:
            break
        still = []
        for p in pending:
            try:
                val = _safe_eval(p.formula, env)
                if val is not None:
                    env[p.name] = val
                else:
                    still.append(p)
            except Exception:
                if p.value is not None:
                    env[p.name] = float(p.value)
                else:
                    still.append(p)
        pending = still
    ctx.params = env

    part_rows = db.query(SoftwarePricingPart).order_by(SoftwarePricingPart.sort_order, SoftwarePricingPart.id).all()
    for pt in part_rows:
        ctx.parts[pt.pn] = pt
        if pt.price_formula:
            try:
                val = _safe_eval(pt.price_formula, env)
                ctx.part_prices[pt.pn] = float(val) if val is not None else float(pt.price_value or 0.0)
            except Exception:
                ctx.part_prices[pt.pn] = float(pt.price_value or 0.0)
        else:
            ctx.part_prices[pt.pn] = float(pt.price_value or 0.0)

    for t in db.query(SoftwarePricingTemplate).order_by(SoftwarePricingTemplate.sort_order, SoftwarePricingTemplate.id).all():
        ctx.templates[t.template_id] = t

    for b in db.query(SoftwarePricingBom).order_by(SoftwarePricingBom.sort_order, SoftwarePricingBom.id).all():
        ctx.boms.setdefault(b.template_id, []).append(b)

    for br in db.query(SoftwarePricingBrand).order_by(SoftwarePricingBrand.sort_order, SoftwarePricingBrand.id).all():
        ctx.brands[br.manufacturer.strip()] = br

    for adj in db.query(SoftwareDeviceAdjustment).order_by(SoftwareDeviceAdjustment.id).all():
        ctx.adjustments.setdefault(adj.standard_id, []).append(adj)

    return ctx
