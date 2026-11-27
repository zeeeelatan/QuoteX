"""存储设备定价引擎（参照主机定价引擎 v0.5 设计）。

核心特性：
1. 三价分离：原整机价 / 标准配置参考价 / 满配参考价（百元取整）。
2. 品牌系数仅作用于核心底座类部件（apply_brand_coef=True），通用硬盘/SSD/缓存/LTO/许可恒为 1.0。
3. 支持按型号持久化调整（StorageDeviceAdjustment）和前端临时试算调整（extra_adjustments）。
"""
from __future__ import annotations

import ast
import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.storage_pricing import (
    StorageDevice,
    StorageDeviceAdjustment,
    StoragePricingBom,
    StoragePricingBrand,
    StoragePricingParam,
    StoragePricingPart,
    StoragePricingTemplate,
)


def _safe_eval(expr: str, env: Dict[str, float]) -> Optional[float]:
    """安全求值简单算术公式（支持 + - * / () 和 ROUND）。"""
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
            if isinstance(node.op, ast.UAdd):
                return +v
            if isinstance(node.op, ast.USub):
                return -v
        if isinstance(node, ast.BinOp):
            l = _eval_node(node.left)
            r = _eval_node(node.right)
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
            args = [_eval_node(a) for a in node.args]
            return float(fn(*args))
        raise ValueError(f"Unsupported AST node: {type(node).__name__}")

    tree = ast.parse(s, mode="eval")
    return _eval_node(tree)


def _round100(val: Optional[float]) -> Optional[int]:
    if val is None:
        return None
    return int(round(val / 100.0) * 100)


# 方案A：控制器显式计价
CTL_MODULE_CLASS = "控制器模块"   # 单个控制器（按台数计价，可调 1/2/4/8/16…）
CTL_FRAME_CLASS = "控制框"        # 双控控制框（机箱/中板/电源/BBU，固定 1 框）
ENG_FRAME_CLASS = "引擎机框"      # 多控旗舰引擎机框（每框容纳 CTL_PER_ENGINE 个控制器，随控制器数自动联动）
CTL_PER_ENGINE = 2

# 型号级硬件上限动态驱动（对齐主机引擎：单框盘位数 max_drives / 交换机端口数 port_count）
# 口径 1（选项 A）：高端双控阵列（T-HYB-H / T-AFA-H）保留模板标准 24 盘标配 / 48 盘满配（含外接扩展框），
# 不按单框本机盘位数覆盖，避免 2U24 机头被腰斩。
SINGLE_BOX_DRIVE_TEMPLATES = {
    "T-HYB-E", "T-HYB-M", "T-HYB-M-CAP",
    "T-AFA-E", "T-AFA-M",
    "T-JBOD-12", "T-JBOD-24", "T-JBOD-4U24", "T-JBOD-60", "T-JBOD-ENT",
    "T-NAS-DT2", "T-NAS-DT4", "T-NAS-DT8", "T-NAS-RACK", "T-NVR-STO",
    "T-SDS-NODE",
}
FULL_BY_DEFAULT_DRIVE_TEMPLATES = {"T-NAS-DT2", "T-NAS-DT4"}
FC_BOX_TEMPLATES = {"T-FC-16", "T-FC-24", "T-FC-48"}
FC_DIR_TEMPLATES = {"T-FC-DIR-M", "T-FC-DIR-H"}
# 按 FC 模板档位设定合理的端口数保护区间（防止误提取单刀片口数或起配口数拉低满配）
FC_PORT_BOUNDS = {
    "T-FC-16": (8, 128),
    "T-FC-24": (16, 128),
    "T-FC-48": (32, 128),
    "T-FC-DIR-M": (96, 768),
    "T-FC-DIR-H": (192, 768),
}
MAX_SINGLE_BOX_DRIVES = 108


@dataclass
class StoragePricingContext:
    params: Dict[str, float] = field(default_factory=dict)
    param_rows: List[StoragePricingParam] = field(default_factory=list)
    parts: Dict[str, StoragePricingPart] = field(default_factory=dict)
    part_prices: Dict[str, float] = field(default_factory=dict)
    templates: Dict[str, StoragePricingTemplate] = field(default_factory=dict)
    boms: Dict[str, List[StoragePricingBom]] = field(default_factory=dict)
    brands: Dict[str, StoragePricingBrand] = field(default_factory=dict)
    adjustments: Dict[str, List[StorageDeviceAdjustment]] = field(default_factory=dict)

    def get_brand_coef(self, manufacturer: Optional[str]) -> float:
        if not manufacturer:
            return 1.0
        b = self.brands.get(manufacturer.strip())
        return float(b.coefficient) if b and b.coefficient is not None else 1.0

    def _part_class(self, pn: str) -> str:
        pt = self.parts.get(pn)
        return (pt.part_class or "") if pt else ""

    def _sync_engine_frames(self, working: List[Dict[str, Any]], locked_pns: set) -> None:
        """引擎机框数量 = ceil(控制器数 / 每框控制器数)；被显式调整过的机框不自动联动。"""
        ctl_std = sum(i["qty"] for i in working if self._part_class(i["pn"]) == CTL_MODULE_CLASS)
        ctl_full = sum(i["full_qty"] for i in working if self._part_class(i["pn"]) == CTL_MODULE_CLASS)
        has_ctl = any(self._part_class(i["pn"]) == CTL_MODULE_CLASS for i in working)
        if not has_ctl:
            return
        for item in working:
            if self._part_class(item["pn"]) == ENG_FRAME_CLASS and item["pn"] not in locked_pns:
                item["qty"] = float(math.ceil(ctl_std / CTL_PER_ENGINE))
                item["full_qty"] = float(max(item["qty"], math.ceil(ctl_full / CTL_PER_ENGINE)))

    def controller_summary(self, lines: List[Dict[str, Any]]) -> Dict[str, Optional[float]]:
        ctl = [ln for ln in lines if ln.get("part_class") == CTL_MODULE_CLASS]
        if not ctl:
            return {"controller_qty": None, "controller_full_qty": None}
        return {
            "controller_qty": sum(float(ln["qty"]) for ln in ctl),
            "controller_full_qty": sum(float(ln["full_qty"]) for ln in ctl),
        }

    def compute_template_anchor(self, template_id: str, brand_coef: float = 1.0) -> Dict[str, Any]:
        """计算模板在给定品牌系数下的标准配置价与满配价。"""
        bom_rows = self.boms.get(template_id, [])
        base_std = 0.0
        gen_std = 0.0
        base_full = 0.0
        gen_full = 0.0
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
                "subtotal": round(std_sub, 2),
                "full_subtotal": round(full_sub, 2),
            })
        exact_std = base_std + gen_std
        exact_full = base_full + gen_full
        ctl_info = self.controller_summary(lines)
        return {
            "template_id": template_id,
            "base_price": round(base_std, 2),
            "generic_price": round(gen_std, 2),
            "standard_exact": round(exact_std, 2),
            "standard_price": _round100(exact_std),
            "full_exact": round(exact_full, 2),
            "full_price": _round100(exact_full),
            "controller_qty": ctl_info["controller_qty"],
            "controller_full_qty": ctl_info["controller_full_qty"],
            "bom_lines": lines,
        }

    def compute_device(
        self,
        device: StorageDevice,
        extra_adjustments: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """计算单台存储设备的三价与 BOM 明细，支持附加试算调整。"""
        if device.is_archived or not device.template_id or device.template_id not in self.templates:
            return {
                "id": device.id,
                "standard_id": device.standard_id,
                "manufacturer": device.manufacturer,
                "series": device.series,
                "model": device.model,
                "category_3": device.category_3,
                "storage_family": device.storage_family,
                "template_id": device.template_id,
                "template_name": None,
                "brand_coef": 1.0,
                "original_price": device.original_price,
                "standard_price": None,
                "standard_exact": None,
                "full_price": None,
                "base_price": None,
                "generic_price": None,
                "price_ratio": None,
                "is_archived": bool(device.is_archived),
                "archive_reason": device.archive_reason,
                "bom_lines": [],
            }

        tpl = self.templates[device.template_id]
        coef = self.get_brand_coef(device.manufacturer)

        # Build mutable BOM list from template
        working: List[Dict[str, Any]] = []
        for b in self.boms.get(device.template_id, []):
            pcls = self._part_class(b.pn)
            working.append({
                "pn": b.pn,
                "qty": float(b.qty or 0.0),
                "full_qty": float(b.full_qty if b.full_qty is not None else (b.qty or 0.0)),
                "is_scalable": bool(b.is_scalable),
                "sizing_rule": "每2控配1框" if pcls == ENG_FRAME_CLASS else None,
            })

        # 型号级硬件上限驱动 1：单框盘位数 max_drives -> 动态计算半配(标配)与满配盘数
        max_drv = getattr(device, "max_drives", None)
        if (
            device.template_id in SINGLE_BOX_DRIVE_TEMPLATES
            and max_drv is not None
            and 2 <= max_drv <= MAX_SINGLE_BOX_DRIVES
        ):
            drv_cap = int(round(max_drv))
            is_full_default = device.template_id in FULL_BY_DEFAULT_DRIVE_TEMPLATES
            drv_std = drv_cap if is_full_default else int(math.ceil(drv_cap / 2))
            for item in working:
                if self._part_class(item["pn"]) == "硬盘" and item["is_scalable"]:
                    item["qty"] = float(drv_std)
                    item["full_qty"] = float(drv_cap)
                    item["sizing_rule"] = f"本机{drv_cap}盘满配" if is_full_default else f"本机{drv_cap}盘半配"
                    break  # 仅作用于主数据盘（如 T-SDS-NODE 不覆盖 SSD 缓存盘）

        # 型号级硬件上限驱动 2：SAN 交换机核实端口数 port_count -> 动态驱动满配光模块数（按模板档位下限保护）
        port_cnt = getattr(device, "port_count", None)
        if port_cnt is not None and device.template_id in FC_PORT_BOUNDS:
            p_cap = int(round(port_cnt))
            lo, hi = FC_PORT_BOUNDS[device.template_id]
            if lo <= p_cap <= hi:
                for item in working:
                    if item["pn"] == "STO-SFP-FC":
                        item["full_qty"] = float(p_cap)
                        item["sizing_rule"] = f"本机{p_cap}口满配"
                        break

        # 方案A：型号级控制器数覆盖（官方规格核实的单控型号等），引擎机框随之联动
        ctl_override = getattr(device, "controller_count", None)
        if ctl_override is not None:
            for item in working:
                if self._part_class(item["pn"]) == CTL_MODULE_CLASS:
                    item["qty"] = float(ctl_override)
                    item["full_qty"] = float(max(item["full_qty"], ctl_override))
                    item["sizing_rule"] = f"官方{int(round(ctl_override))}控"
            # 单控/少控型号：满配不超过官方最大控制器数
            max_ctl = getattr(device, "max_controllers", None)
            if max_ctl:
                for item in working:
                    if self._part_class(item["pn"]) == CTL_MODULE_CLASS:
                        item["full_qty"] = float(max(item["qty"], min(item["full_qty"], max_ctl)))
            self._sync_engine_frames(working, set())

        # Apply persisted adjustments + extra trial adjustments
        all_adjs: List[Dict[str, Any]] = []
        for a in self.adjustments.get(device.standard_id or "", []):
            all_adjs.append({
                "action": a.action,
                "pn": a.pn,
                "new_pn": a.new_pn,
                "qty": a.qty,
            })
        if extra_adjustments:
            all_adjs.extend(extra_adjustments)

        locked_pns = set()
        ctl_touched = False
        for adj in all_adjs:
            act = (adj.get("action") or "").strip()
            pn = adj.get("pn")
            new_pn = adj.get("new_pn")
            qty = adj.get("qty")
            if pn and self._part_class(pn) == ENG_FRAME_CLASS:
                locked_pns.add(pn)
            if pn and self._part_class(pn) == CTL_MODULE_CLASS:
                ctl_touched = True
            if act == "改数量" and pn:
                for item in working:
                    if item["pn"] == pn:
                        item["qty"] = float(qty or 0.0)
                        break
            elif act == "替换" and pn and new_pn:
                if self._part_class(new_pn) == CTL_MODULE_CLASS:
                    ctl_touched = True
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

        if ctl_touched:
            self._sync_engine_frames(working, locked_pns)

        base_std = 0.0
        gen_std = 0.0
        base_full = 0.0
        gen_full = 0.0
        bom_lines = []
        for item in working:
            part = self.parts.get(item["pn"])
            unit_p = self.part_prices.get(item["pn"], 0.0)
            apply_bc = bool(part.apply_brand_coef) if part else False
            c = coef if apply_bc else 1.0
            q_std = float(item["qty"])
            q_full = float(item["full_qty"])
            sub_std = unit_p * q_std * c
            sub_full = unit_p * q_full * c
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
        ctl_info = self.controller_summary(bom_lines)

        return {
            "id": device.id,
            "standard_id": device.standard_id,
            "manufacturer": device.manufacturer,
            "series": device.series,
            "model": device.model,
            "category_3": device.category_3,
            "storage_family": device.storage_family or tpl.family,
            "template_id": device.template_id,
            "template_name": tpl.name,
            "standard_config": tpl.standard_config,
            "brand_coef": coef,
            "original_price": orig,
            "standard_price": std_price,
            "standard_exact": round(exact_std, 2),
            "full_price": full_price,
            "base_price": round(base_std, 2),
            "generic_price": round(gen_std, 2),
            "price_ratio": ratio,
            "controller_qty": ctl_info["controller_qty"],
            "controller_full_qty": ctl_info["controller_full_qty"],
            "controller_count": getattr(device, "controller_count", None),
            "max_controllers": getattr(device, "max_controllers", None),
            "controller_basis": getattr(device, "controller_basis", None),
            "rack_units": getattr(device, "rack_units", None),
            "max_drives": getattr(device, "max_drives", None),
            "port_count": getattr(device, "port_count", None),
            "is_archived": False,
            "archive_reason": None,
            "classify_basis": device.classify_basis,
            "verify_status": device.verify_status,
            "spec_product_id": device.spec_product_id,
            "bom_lines": bom_lines,
        }


def load_storage_context(db: Session) -> StoragePricingContext:
    """一次性加载全部存储定价参数、部件、模板、BOM、品牌系数与设备调整。"""
    ctx = StoragePricingContext()
    param_rows = db.query(StoragePricingParam).order_by(StoragePricingParam.sort_order, StoragePricingParam.id).all()
    ctx.param_rows = param_rows

    # Resolve params (multi-pass for formulas referencing other params)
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

    # Resolve parts
    part_rows = db.query(StoragePricingPart).order_by(StoragePricingPart.sort_order, StoragePricingPart.id).all()
    for pt in part_rows:
        ctx.parts[pt.pn] = pt
        if pt.price_formula:
            try:
                val = _safe_eval(pt.price_formula, ctx.params)
                ctx.part_prices[pt.pn] = float(val) if val is not None else float(pt.price_value or 0.0)
            except Exception:
                ctx.part_prices[pt.pn] = float(pt.price_value or 0.0)
        else:
            ctx.part_prices[pt.pn] = float(pt.price_value or 0.0)

    for t in db.query(StoragePricingTemplate).order_by(StoragePricingTemplate.sort_order, StoragePricingTemplate.id).all():
        ctx.templates[t.template_id] = t

    for b in db.query(StoragePricingBom).order_by(StoragePricingBom.sort_order, StoragePricingBom.id).all():
        ctx.boms.setdefault(b.template_id, []).append(b)

    for br in db.query(StoragePricingBrand).order_by(StoragePricingBrand.sort_order, StoragePricingBrand.id).all():
        ctx.brands[br.manufacturer] = br

    for adj in db.query(StorageDeviceAdjustment).order_by(StorageDeviceAdjustment.id).all():
        ctx.adjustments.setdefault(adj.standard_id, []).append(adj)

    return ctx
