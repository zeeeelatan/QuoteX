"""其它设备定价引擎（独立模块，遵循统一架构规范）。

核心特性：
1. 三价分离：原整机价 / 标准配置参考价（半配/标配）/ 满配参考价（百元取整）。
2. 品牌系数仅作用于核心主机/机箱底座（apply_brand_coef=True），通用接口模块/通道板/天线/许可/电源恒为 1.0。
3. 型号级规格上限动态驱动（按其它设备自身规格提炼，不照抄主机/存储）：
   - KVM 切换器：核实 port_count -> 动态驱动接口模块 OTH-KVM-CIM 半配/满配数；remote_users -> 驱动 IP 并发通道数；
   - 串口管理器：核实 port_count -> 动态驱动 8口串口通道模块 OTH-SER-8P 数量；
   - 网络 USB 服务器：核实 port_count -> 动态驱动 8口 USB 通道板 OTH-USB-8P 数量。
4. 支持按型号持久化调整（OtherDeviceAdjustment）与前端非持久化报价试算（extra_adjustments）。
"""
from __future__ import annotations

import ast
import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.other_pricing import (
    OtherDevice,
    OtherDeviceAdjustment,
    OtherPricingBom,
    OtherPricingBrand,
    OtherPricingParam,
    OtherPricingPart,
    OtherPricingTemplate,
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
class OtherPricingContext:
    params: Dict[str, float] = field(default_factory=dict)
    param_rows: List[OtherPricingParam] = field(default_factory=list)
    parts: Dict[str, OtherPricingPart] = field(default_factory=dict)
    part_prices: Dict[str, float] = field(default_factory=dict)
    templates: Dict[str, OtherPricingTemplate] = field(default_factory=dict)
    boms: Dict[str, List[OtherPricingBom]] = field(default_factory=dict)
    brands: Dict[str, OtherPricingBrand] = field(default_factory=dict)
    adjustments: Dict[str, List[OtherDeviceAdjustment]] = field(default_factory=dict)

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
        device: OtherDevice,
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
                "other_family": device.other_family,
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

        # 型号级规格上限动态驱动（按其它设备自身定价因子）
        ports = device.port_count
        if ports is not None and 2 <= ports <= 64:
            p_cap = int(round(ports))
            for item in working:
                if item["pn"] == "OTH-KVM-CIM":
                    item["qty"] = float(int(math.ceil(p_cap / 2)))
                    item["full_qty"] = float(p_cap)
                    item["sizing_rule"] = f"本机{p_cap}口半配"
                elif item["pn"] == "OTH-SER-8P":
                    mods = max(1, int(math.ceil(p_cap / 8)))
                    item["qty"] = float(mods)
                    item["full_qty"] = float(mods)
                    item["sizing_rule"] = f"本机{p_cap}串口"
                elif item["pn"] == "OTH-USB-8P":
                    mods = max(1, int(math.ceil(p_cap / 8)))
                    item["qty"] = float(mods)
                    item["full_qty"] = float(mods)
                    item["sizing_rule"] = f"本机{p_cap}个USB口"

        r_usr = device.remote_users
        if r_usr is not None and 1 <= r_usr <= 16:
            u_cap = int(round(r_usr))
            for item in working:
                if item["pn"] == "OTH-KVM-IP-USR":
                    item["qty"] = float(u_cap)
                    item["full_qty"] = float(max(u_cap, int(item["full_qty"])))
                    item["sizing_rule"] = f"核实{u_cap}路IP并发"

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
        bom_lines = []
        for item in working:
            part = self.parts.get(item["pn"])
            unit_p = self.part_prices.get(item["pn"], 0.0)
            apply_bc = bool(part.apply_brand_coef) if part else False
            c = coef if apply_bc else 1.0
            q_std, q_full = float(item["qty"]), float(item["full_qty"])
            sub_std, sub_full = unit_p * q_std * c, unit_p * q_full * c
            if apply_bc:
                base_std += sub_std
                base_full += sub_full
            else:
                gen_std += sub_std
                gen_full += sub_full
            bom_lines.append({
                "pn": item["pn"],
                "part_class": part.part_class if part else "",
                "description": part.description if part else item["pn"],
                "apply_brand_coef": apply_bc,
                "brand_coef": c,
                "unit_price": round(unit_p, 2),
                "qty": q_std,
                "full_qty": q_full,
                "is_scalable": item["is_scalable"],
                "sizing_rule": item.get("sizing_rule"),
                "subtotal": round(sub_std, 2),
                "full_subtotal": round(sub_full, 2),
            })

        exact_std = base_std + gen_std
        exact_full = base_full + gen_full
        std_price = _round100(exact_std)
        full_price = _round100(exact_full)
        orig = device.original_price
        ratio = round(std_price / orig, 3) if (orig and orig > 0 and std_price is not None) else None
        dev_flag = "偏高" if (ratio is not None and ratio >= 2.0) else "偏低" if (ratio is not None and ratio <= 0.5) else "正常"

        return {
            "id": device.id,
            "standard_id": device.standard_id,
            "manufacturer": device.manufacturer,
            "series": device.series,
            "model": device.model,
            "category_3": device.category_3,
            "verified_subclass": device.verified_subclass,
            "other_family": device.other_family or tpl.family,
            "template_id": device.template_id,
            "template_name": tpl.name,
            "standard_config": tpl.standard_config,
            "official_definition": device.official_definition,
            "brand_coef": coef,
            "original_price": orig,
            "standard_price": std_price,
            "standard_exact": round(exact_std, 2),
            "full_price": full_price,
            "full_exact": round(exact_full, 2),
            "base_price": round(base_std, 2),
            "generic_price": round(gen_std, 2),
            "price_ratio": ratio,
            "price_deviation": dev_flag,
            "classify_basis": device.classify_basis,
            "verify_status": device.verify_status,
            # 规格上限
            "rack_units": device.rack_units,
            "form_factor": device.form_factor,
            "port_count": device.port_count,
            "port_spec": device.port_spec,
            "remote_users": device.remote_users,
            "concurrent_users_spec": device.concurrent_users_spec,
            "oscillator_grade": device.oscillator_grade,
            "protocol_spec": device.protocol_spec,
            "power_redundancy": device.power_redundancy,
            # 生命周期
            "release_date": device.release_date,
            "eos_date": device.eos_date,
            "eosl_date": device.eosl_date,
            "lifecycle_note": device.lifecycle_note,
            # 来源
            "source_grade": device.source_grade,
            "source_url": device.source_url,
            "evidence_file": device.evidence_file,
            "spec_product_id": device.spec_product_id,
            "spec_match_method": device.spec_match_method,
            "is_archived": False,
            "archive_reason": None,
            "bom_lines": bom_lines,
        }


def load_other_context(db: Session) -> OtherPricingContext:
    ctx = OtherPricingContext()
    param_rows = db.query(OtherPricingParam).order_by(OtherPricingParam.sort_order, OtherPricingParam.id).all()
    ctx.param_rows = param_rows

    unresolved = []
    for p in param_rows:
        if p.value is not None and not p.formula:
            ctx.params[p.name] = float(p.value)
        elif p.formula:
            unresolved.append(p)
        elif p.value is not None:
            ctx.params[p.name] = float(p.value)
    for _ in range(5):
        if not unresolved:
            break
        still = []
        for p in unresolved:
            try:
                v = _safe_eval(p.formula, ctx.params)
                if v is not None:
                    ctx.params[p.name] = float(v)
                else:
                    still.append(p)
            except Exception:
                still.append(p)
        unresolved = still

    for pt in db.query(OtherPricingPart).order_by(OtherPricingPart.sort_order, OtherPricingPart.id).all():
        ctx.parts[pt.pn] = pt
        if pt.price_formula:
            try:
                val = _safe_eval(pt.price_formula, ctx.params)
                ctx.part_prices[pt.pn] = float(val) if val is not None else float(pt.price_value or 0.0)
            except Exception:
                ctx.part_prices[pt.pn] = float(pt.price_value or 0.0)
        else:
            ctx.part_prices[pt.pn] = float(pt.price_value or 0.0)

    for t in db.query(OtherPricingTemplate).order_by(OtherPricingTemplate.sort_order, OtherPricingTemplate.id).all():
        ctx.templates[t.template_id] = t
    for b in db.query(OtherPricingBom).order_by(OtherPricingBom.sort_order, OtherPricingBom.id).all():
        ctx.boms.setdefault(b.template_id, []).append(b)
    for br in db.query(OtherPricingBrand).order_by(OtherPricingBrand.sort_order, OtherPricingBrand.id).all():
        ctx.brands[br.manufacturer] = br
    for adj in db.query(OtherDeviceAdjustment).order_by(OtherDeviceAdjustment.id).all():
        ctx.adjustments.setdefault(adj.standard_id, []).append(adj)
    return ctx
