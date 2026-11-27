"""刀片 / 多节点整框组合计价（D-064，2026-11-20）。

整框价 = 机箱 × 台数 + Σ 刀片 / 节点数 × 单机价 + 互联模块；机箱外必配件（UCS Fabric Interconnect、
Synergy Composer）多机箱共享，单列「另需」不计入。机箱、刀片 / 节点都取设备库单机价（compute_device），
不重复算。互联模块有家族专属部件（部件类「刀箱互联模块」）时按部件计价，否则按机箱价 × K_ICM_* 推算（D 级）。
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence, Tuple

from app.server_pricing.chassis import (BLADE_CHASSIS, CHASSIS_CLASSES, compatible, external_parts, full_box_spec,
                                        module_bays, norm, slot_width)
from app.server_pricing.engine import FormulaError, PricingContext, excel_round

INTERCONNECT_CLASS = "刀箱互联模块"
MODULE_TYPES = {"以太网交换": "K_ICM_ETH", "直通": "K_ICM_PT", "FC": "K_ICM_FC"}
DEFAULT_MODULE = ("以太网交换", 2)
CONF_ORDER = ["A", "B", "C", "D"]


def _weakest(levels: Sequence[Optional[str]]) -> Optional[str]:
    known = [x for x in levels if x in CONF_ORDER]
    if len(known) < len(levels):
        return None
    return max(known, key=CONF_ORDER.index) if known else None


def _price(ctx: PricingContext, d, bare_chassis: bool = False, use_full: bool = False
           ) -> Tuple[Optional[float], Optional[str], str]:
    res = ctx.compute_device(d, with_lines=False, bare_chassis=bare_chassis)
    price = res.get("full_price") if use_full else res.get("corrected_price")
    if price is None:
        price = res.get("corrected_price")
    return price, res.get("confidence"), res.get("price_status") or ""


def family_modules(ctx: PricingContext, family: str) -> List[Any]:
    """家族专属互联模块部件：部件类「刀箱互联模块」，关键参数写家族名。"""
    return [p for p in ctx.parts if (p.part_class or "") == INTERCONNECT_CLASS and (p.key_param or "") == family]


def compose(ctx: PricingContext, chassis, members: Sequence[Tuple[Any, float]],
            modules: Optional[Sequence[Dict[str, Any]]] = None, chassis_qty: int = 1) -> Dict[str, Any]:
    warnings: List[str] = []
    family = chassis.chassis_family
    blade = chassis.machine_class == BLADE_CHASSIS
    chassis_qty = max(int(chassis_qty or 1), 1)
    if chassis.machine_class not in CHASSIS_CLASSES or not family:
        raise ValueError("请选择刀片机箱或多节点机箱（需已归入机箱家族）")

    unit, conf, status = _price(ctx, chassis, bare_chassis=True)
    use_full = full_box_spec(chassis.manufacturer, chassis.model, chassis.machine_class) is not None
    if unit is None:
        warnings.append(f"机箱 {chassis.model} {status or '无价'}")
    out_chassis = {"id": chassis.id, "model": chassis.model, "manufacturer": chassis.manufacturer,
                   "qty": chassis_qty, "unit_price": unit,
                   "subtotal": None if unit is None else unit * chassis_qty, "confidence": conf}
    levels = [conf]

    capacity = int(chassis.node_slots) if chassis.node_slots else None
    used = 0
    out_members = []
    for d, qty in members:
        qty = float(qty or 0)
        if qty <= 0:
            continue
        width = slot_width(d.chassis_note, d.template_id)
        m_unit, m_conf, m_status = _price(ctx, d, use_full=use_full)
        item = {"id": d.id, "model": d.model, "manufacturer": d.manufacturer, "qty": qty, "slot_width": width,
                "unit_price": m_unit, "subtotal": None if m_unit is None else m_unit * qty, "confidence": m_conf,
                "chassis_note": d.chassis_note}
        if d.chassis_family != family:
            warnings.append(f"{d.model} 不属于 {family}，不能插入该机箱")
            item["subtotal"] = None
        elif not compatible(family, d.model, chassis.model):
            warnings.append(f"{d.model} 不支持 {chassis.model}（{d.chassis_note or '家族排除规则'}）")
            item["subtotal"] = None
        else:
            used += int(width * qty)
            levels.append(m_conf)
            if m_unit is None:
                warnings.append(f"{d.model} {m_status or '无价'}，未计入合计")
        out_members.append(item)
    if not out_members:
        warnings.append("未配刀片 / 节点")
    min_chassis = None
    if capacity:
        min_chassis = max(math.ceil(used / capacity), 1) if used else 1
        if used > capacity * chassis_qty:
            warnings.append(f"槽位不足：刀片 / 节点共占 {used} 个槽位，每台机箱 {capacity} 个，至少需 {min_chassis} 台机箱")
    elif out_members:
        warnings.append("机箱槽位数未知，未校验槽位")

    if modules is None:
        modules = [{"type": DEFAULT_MODULE[0], "qty": DEFAULT_MODULE[1] * chassis_qty}] if blade else []
    parts = {p.pn: p for p in family_modules(ctx, family)}
    out_modules, module_count = [], 0
    for m in modules:
        qty = float(m.get("qty") or 0)
        if qty <= 0:
            continue
        module_count += int(qty)
        pn, mtype = m.get("pn"), m.get("type")
        if pn:
            part = parts.get(pn)
            if part is None:
                warnings.append(f"互联模块 {pn} 不属于 {family}")
                continue
            m_unit = ctx.part_price(pn)
            out_modules.append({"pn": pn, "type": part.part_subclass, "name": part.description or pn, "qty": qty,
                                "unit_price": m_unit, "subtotal": None if m_unit is None else m_unit * qty,
                                "basis": part.price_type or "部件库", "confidence": None})
            levels.append("C" if m_unit is not None else None)
            continue
        if mtype not in MODULE_TYPES:
            warnings.append(f"未知互联模块类型 {mtype}")
            continue
        try:
            k = ctx.symbol(MODULE_TYPES[mtype])
        except FormulaError:
            k = None
        m_unit = None if (k is None or unit is None) else excel_round(unit * k, 0)
        out_modules.append({"pn": None, "type": mtype, "name": f"{mtype}模块（推算，家族部件待采集）", "qty": qty,
                            "unit_price": m_unit, "subtotal": None if m_unit is None else m_unit * qty,
                            "basis": f"机箱价 × {MODULE_TYPES[mtype]}（{k:g}）" if k is not None else "缺参数",
                            "confidence": "D"})
        levels.append("D")
    bays = module_bays(family, chassis.model)
    if blade and not out_modules:
        warnings.append("未配互联模块：刀片需经机箱互联模块（交换或直通）连接网络")
    if bays and module_count > bays * chassis_qty:
        warnings.append(f"互联模块 {module_count} 个，超过机箱模块位（每台 {bays} 个）")

    subtotals = [out_chassis["subtotal"]] + [x["subtotal"] for x in out_members] + [x["subtotal"] for x in out_modules]
    total = sum(x for x in subtotals if x is not None)
    complete = all(x is not None for x in subtotals)
    return {
        "family": family, "chassis_type": chassis.machine_class, "chassis": out_chassis,
        "members": out_members, "modules": out_modules,
        "external": external_parts(family, chassis.model),
        "slots": {"capacity": capacity, "used": used, "min_chassis": min_chassis},
        "bays": {"capacity": bays, "used": module_count},
        "total": excel_round(total, 0), "reference_total": excel_round(total, -2) if complete else None,
        "confidence": _weakest(levels) if complete else None, "warnings": warnings,
    }


def example_for(ctx: PricingContext, device, peers: Sequence[Any]) -> Optional[Dict[str, Any]]:
    """设备详情的整框示例：刀片 / 节点取槽位最多（同槽位取最便宜）的兼容机箱插满本机；机箱只给机箱 + 默认互联模块。"""
    if device.machine_class in CHASSIS_CLASSES:
        spec = full_box_spec(device.manufacturer, device.model, device.machine_class)
        if spec is not None and device.node_slots:
            node = next((p for p in peers if norm(p.model) == norm(spec.node_model)), None)
            if node is not None:
                result = compose(ctx, device, [(node, int(device.node_slots))], modules=[])
                result["kind"] = f"满配整箱：{int(device.node_slots)} × {spec.node_model}"
                return result
        result = compose(ctx, device, [])
        result["warnings"] = [w for w in result["warnings"] if w != "未配刀片 / 节点"]
        result["kind"] = "空机箱 + 默认互联模块"
        return result
    options = [p for p in peers if p.machine_class in CHASSIS_CLASSES and compatible(device.chassis_family,
                                                                                      device.model, p.model)]
    if not options:
        return None
    priced = [(int(p.node_slots or 0), _price(ctx, p)[0], p) for p in options]
    priced.sort(key=lambda x: (-x[0], x[1] if x[1] is not None else float("inf"), x[2].id))
    slots, _, chassis = priced[0]
    width = slot_width(device.chassis_note, device.template_id)
    count = slots // width if slots else 1
    result = compose(ctx, chassis, [(device, max(count, 1))])
    result["kind"] = f"满配整框示例：{chassis.model} 插满 {max(count, 1)} 台本机"
    return result
