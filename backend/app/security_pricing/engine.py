"""安全设备定价引擎（独立模块，遵循统一架构规范）。

核心特性：
1. 三价分离：原整机价 / 标准配置参考价（半配/标配）/ 满配参考价（百元取整）。
2. 品牌系数仅作用于核心安全主机/框式机箱底座（apply_brand_coef=True），
   业务板卡、接口卡、威胁情报/安全特征库许可、冗余电源、审计存储盘恒为 1.0。
3. 安全品类原生规格上限动态驱动（不照抄主机/存储/动环）：
   - 框式防火墙/旗舰设备：核实 expansion_slots -> 动态驱动业务处理板卡（SEC-MOD-SPU-40G / SEC-MOD-SPU-100G）半配/满配数量；
   - 高吞吐网关/抗DDoS：核实 fw_throughput_gbps -> 动态驱动吞吐性能许可/清洗模块（SEC-LIC-THRU-10G / SEC-MOD-DDOS-40G）；
   - 安全审计/态势感知：核实 storage_tb -> 动态驱动本地审计存储盘组（SEC-STO-4TB）；
   - 双冗余电源：核实 power_spec 含双/冗余电源 -> 自动将 SEC-PSU-RED 设为标配 1 块。
4. 支持按型号持久化调整（SecurityDeviceAdjustment）与前端非持久化报价试算（extra_adjustments）。
"""
from __future__ import annotations

import ast
import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.security_pricing import (
    SecurityDevice,
    SecurityDeviceAdjustment,
    SecurityPricingBom,
    SecurityPricingBrand,
    SecurityPricingParam,
    SecurityPricingPart,
    SecurityPricingTemplate,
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
class SecurityPricingContext:
    params: Dict[str, float] = field(default_factory=dict)
    param_rows: List[SecurityPricingParam] = field(default_factory=list)
    parts: Dict[str, SecurityPricingPart] = field(default_factory=dict)
    part_prices: Dict[str, float] = field(default_factory=dict)
    templates: Dict[str, SecurityPricingTemplate] = field(default_factory=dict)
    boms: Dict[str, List[SecurityPricingBom]] = field(default_factory=dict)
    brands: Dict[str, SecurityPricingBrand] = field(default_factory=dict)
    adjustments: Dict[str, List[SecurityDeviceAdjustment]] = field(default_factory=dict)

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
        device: SecurityDevice,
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
                "security_family": device.security_family,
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

        # 安全品类原生规格动态驱动
        slots = device.expansion_slots
        if slots is not None and 2 <= slots <= 24:
            for item in working:
                if item["pn"] in ("SEC-MOD-SPU-40G", "SEC-MOD-SPU-100G"):
                    full_s = max(2, min(16, int(slots)))
                    std_s = max(1, int(math.ceil(full_s / 2)))
                    item["qty"] = float(std_s)
                    item["full_qty"] = float(full_s)
                    item["sizing_rule"] = f"框式{slots}槽半配"

        gbps = device.fw_throughput_gbps
        if gbps is not None and 1.0 <= gbps <= 5000.0:
            for item in working:
                if item["pn"] == "SEC-LIC-THRU-10G":
                    units = max(1, min(12, int(math.ceil(gbps / 10.0))))
                    item["qty"] = float(units)
                    item["full_qty"] = float(max(units, int(item["full_qty"])))
                    item["sizing_rule"] = f"本机{gbps:g}G吞吐"
                elif item["pn"] == "SEC-MOD-DDOS-40G":
                    units = max(1, min(12, int(math.ceil(gbps / 40.0))))
                    item["qty"] = float(units)
                    item["full_qty"] = float(max(units, int(item["full_qty"])))
                    item["sizing_rule"] = f"本机{gbps:g}G清洗"

        stb = device.storage_tb
        if stb is not None and 1.0 <= stb <= 256.0:
            for item in working:
                if item["pn"] == "SEC-STO-4TB":
                    units = max(1, min(16, int(math.ceil(stb / 4.0))))
                    item["qty"] = float(units)
                    item["full_qty"] = float(max(units, int(item["full_qty"])))
                    item["sizing_rule"] = f"本机{stb:g}TB存储"

        pwr = (device.power_spec or "").lower()
        if any(k in pwr for k in ("双", "冗余", "redundant", "dual", "1+1")):
            for item in working:
                if item["pn"] == "SEC-PSU-RED" and item["qty"] < 1.0:
                    item["qty"] = 1.0
                    item["full_qty"] = max(1.0, item["full_qty"])
                    item["sizing_rule"] = "核实双冗余电源"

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
                        item["sizing_rule"] = "手工调整"
                        break
            elif act == "replace" and pn and new_pn:
                for item in working:
                    if item["pn"] == pn:
                        item["pn"] = new_pn
                        if qty is not None:
                            item["qty"] = float(qty)
                        item["sizing_rule"] = "手工替换"
                        break
            elif act == "add" and (new_pn or pn):
                target_pn = new_pn or pn
                q = float(qty if qty is not None else 1.0)
                working.append({
                    "pn": target_pn,
                    "qty": q,
                    "full_qty": q,
                    "is_scalable": False,
                    "sizing_rule": "手工新增",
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

        return {
            "id": device.id,
            "seq_no": device.seq_no,
            "standard_id": device.standard_id,
            "source_sheet": device.source_sheet,
            "manufacturer": device.manufacturer,
            "series": device.series,
            "model": device.model,
            "category_3": device.category_3,
            "verified_subclass": device.verified_subclass,
            "security_family": device.security_family,
            "template_id": device.template_id,
            "template_name": tpl.name,
            "brand_coef": coef,
            "original_price": device.original_price,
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
            "spec_match_method": device.spec_match_method,
            "rack_units": device.rack_units,
            "form_factor": device.form_factor,
            "expansion_slots": device.expansion_slots,
            "fw_throughput_gbps": device.fw_throughput_gbps,
            "threat_throughput_gbps": device.threat_throughput_gbps,
            "max_connections_w": device.max_connections_w,
            "cps_w": device.cps_w,
            "storage_tb": device.storage_tb,
            "interface_spec": device.interface_spec,
            "power_spec": device.power_spec,
            "spec_summary": device.spec_summary,
            "source_level": device.source_level,
            "source_url": device.source_url,
            "evidence_file": device.evidence_file,
            "release_lifecycle": device.release_lifecycle,
            "is_archived": bool(device.is_archived),
            "archive_reason": device.archive_reason,
            "adjustment_count": len(self.adjustments.get(device.standard_id or "", [])),
            "bom_lines": lines,
        }


def load_security_context(db: Session) -> SecurityPricingContext:
    ctx = SecurityPricingContext()
    param_rows = db.query(SecurityPricingParam).order_by(SecurityPricingParam.sort_order, SecurityPricingParam.id).all()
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
            except KeyError:
                still.append(p)
        pending = still
    ctx.params = env

    part_rows = db.query(SecurityPricingPart).order_by(SecurityPricingPart.sort_order, SecurityPricingPart.id).all()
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

    for t in db.query(SecurityPricingTemplate).order_by(SecurityPricingTemplate.sort_order, SecurityPricingTemplate.id).all():
        ctx.templates[t.template_id] = t

    for b in db.query(SecurityPricingBom).order_by(SecurityPricingBom.sort_order, SecurityPricingBom.id).all():
        ctx.boms.setdefault(b.template_id, []).append(b)

    for br in db.query(SecurityPricingBrand).order_by(SecurityPricingBrand.sort_order, SecurityPricingBrand.id).all():
        ctx.brands[br.manufacturer.strip()] = br

    for adj in db.query(SecurityDeviceAdjustment).order_by(SecurityDeviceAdjustment.id).all():
        ctx.adjustments.setdefault(adj.standard_id, []).append(adj)

    return ctx
