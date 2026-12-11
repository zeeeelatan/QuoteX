"""配置类型与三层配置（阶段 5，D-040）。

- 配置类型 = 模板 × 代际 × 档次，由模板底座、BOM 与 CPU 对照实时组合，不单独存储：
  改模板或 CPU 对照，所有引用它的配置类型和型号自动跟着变；
- 型号默认配置 = 配置类型 + 型号层调整（server_device_adjustment，必须写明原因）；
- 报价实际配置 = 型号默认配置 + 报价层调整，或按询价配置文本解析计价，只警告不阻断，不回写型号目录。
"""
from __future__ import annotations

from collections import defaultdict
from types import SimpleNamespace
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.server_pricing import ServerDevice, ServerDeviceAdjustment
from .calibration import ConfigPricer
from .config_parser import parse_title
from . import official_config
from .engine import (
    ADJUST_ACTIONS, BASE_LINE, CPU_CLASSES, LAYER_MODEL, LAYER_QUOTE, PricingContext, config_type_id, excel_round,
)

MIGRATED_REASON = "迁移自设备库「指定 CPU」列（阶段 5 前的 CPU 覆盖）"
IMPORTED_REASON = "工作簿导入（设备库 BH / BI 列）"
ADJUST_FIELDS = ["id", "standard_id", "action", "pn", "new_pn", "qty", "reason", "operator"]


class AdjustmentError(ValueError):
    pass


# ---------------- 配置类型 ----------------

def config_types(ctx: PricingContext, devices: List[Any]) -> List[Dict[str, Any]]:
    """按设备实际使用的「模板 × 代际 × 档次」组合列出配置类型（不适用本模型的不计）。"""
    groups: Dict[str, List[Any]] = defaultdict(list)
    for d in devices:
        out = ctx.compute_device(d)
        if out["config_type_id"]:
            groups[out["config_type_id"]].append((d, out))
    rows = []
    for cfg_id, members in groups.items():
        d0 = members[0][0]
        tpl = ctx._templates.get((d0.template_id or "").strip())
        amt = ctx.template_amounts(tpl.template_id) if tpl else None
        cpu = ctx._standard_cpu(d0, tpl)
        prices = sorted(o["corrected_price"] for _, o in members if o["corrected_price"] is not None)
        rows.append({
            "config_type_id": cfg_id, "template_id": d0.template_id, "generation": d0.generation,
            "tier": d0.tier, "form": tpl.form if tpl else None, "socket": tpl.socket if tpl else None,
            "standard_config": tpl.standard_config if tpl else None,
            "cpu_pn": cpu["pn"], "cpu_qty": cpu["qty"], "cpu_unit_price": cpu["unit"], "cpu_source": cpu["source"],
            "base": amt.base if amt else None, "memory": amt.memory if amt else None,
            "disk": amt.disk if amt else None, "raid": amt.raid if amt else None, "gpu": amt.gpu if amt else None,
            "other": amt.other if amt else None,
            "by_spec": bool(amt and amt.by_spec),
            "standard_amount": _standard_amount(cpu, amt),
            "device_count": len(members),
            "adjusted_count": sum(1 for _, o in members if o["config_adjusted"] == "有型号调整"),
            "manual_count": sum(1 for _, o in members if o["corrected_price"] is None),
            "price_min": prices[0] if prices else None, "price_max": prices[-1] if prices else None,
            "sample_models": "、".join(m.model.replace("\n", " ") for m, _ in members[:3]),
        })
        if official_config.applies(d0):
            calculated = ctx.compute_device(d0)
            rows[-1].update({key: calculated[value] for key,value in {"base":"base_price","memory":"memory_price","disk":"disk_price","raid":"raid_price","gpu":"gpu_price","other":"other_price","standard_amount":"anchor_price"}.items()})
    rows.sort(key=lambda r: (-r["device_count"], r["config_type_id"]))
    return rows


def _standard_amount(cpu, amt) -> Optional[float]:
    """模板默认数量下的部件合计（未乘品牌系数），只作配置类型之间的横向比较。"""
    if amt is None or amt.base is None or cpu["unit"] is None or cpu["qty"] is None:
        return None
    return excel_round(cpu["unit"] * cpu["qty"] + amt.base + amt.memory + amt.disk + amt.raid + amt.gpu + amt.other, 0)


def config_type_detail(ctx: PricingContext, devices: List[Any], cfg_id: str) -> Optional[Dict[str, Any]]:
    members = [d for d in devices
               if config_type_id(d.template_id, d.generation, d.tier) == cfg_id
               and ctx.compute_device(d)["config_type_id"] == cfg_id]
    if not members:
        return None
    d0 = members[0]
    tpl = ctx._templates.get((d0.template_id or "").strip())
    amt = ctx.template_amounts(tpl.template_id) if tpl else None
    cpu = ctx._standard_cpu(d0, tpl)
    lines = []
    if cpu["pn"]:
        lines.append(_type_line(ctx, "CPU", cpu["pn"], cpu["qty"], cpu["unit"], "", cpu["source"]))
    for row in ctx._bom_by_tpl.get(tpl.template_id if tpl else "", []):
        info = ctx.bom_line(row)
        lines.append(_type_line(ctx, "BOM", row.pn, row.qty, info["unit_price"], row.qty_rule or "", ""))
    if amt is not None:
        lines.append(_type_line(ctx, BASE_LINE, BASE_LINE, 1, amt.base, "", tpl.base_formula or ""))
    out_devices = []
    for d in members:
        o = ctx.compute_device(d)
        out_devices.append({
            "id": d.id, "standard_id": d.standard_id, "manufacturer": d.manufacturer, "model": d.model,
            "memory_slots": d.memory_slots, "max_drives": d.max_drives, "cpu_sockets": d.cpu_sockets,
            "corrected_price": o["corrected_price"], "confidence": o["confidence"],
            "adjust_price": o["adjust_price"],
            "adjustments": [f"{i['action']} {i['new_pn'] or i['pn']}" for i in o["adjustments"]],
        })
    return {"config_type_id": cfg_id, "template_id": d0.template_id, "generation": d0.generation,
            "tier": d0.tier, "form": tpl.form if tpl else None, "socket": tpl.socket if tpl else None,
            "standard_config": tpl.standard_config if tpl else None, "lines": lines,
            "standard_amount": (ctx.compute_device(d0)["anchor_price"] if official_config.applies(d0) else _standard_amount(cpu, amt)), "devices": out_devices}


def _type_line(ctx, kind, pn, qty, unit, rule, note):
    part = ctx._parts.get(pn)
    return {"kind": kind, "pn": pn, "qty": qty, "unit_price": unit,
            "subtotal": None if unit is None or qty is None else unit * qty,
            "part_class": (part.part_class if part else None) or kind,
            "description": (part.description if part else None) or "", "rule": rule, "note": note}


# ---------------- 型号层调整 ----------------

def adjustment_out(a) -> Dict[str, Any]:
    row = {f: getattr(a, f) for f in ADJUST_FIELDS}
    row["updated_at"] = a.updated_at.isoformat() if getattr(a, "updated_at", None) else None
    return row


def clean_adjustment(payload: Dict[str, Any]) -> Dict[str, Any]:
    data: Dict[str, Any] = {}
    for k in ("action", "pn", "new_pn", "reason", "operator"):
        v = payload.get(k)
        data[k] = (str(v).strip() or None) if v is not None else None
    qty = payload.get("qty")
    try:
        data["qty"] = None if qty in (None, "") else float(qty)
    except (TypeError, ValueError):
        raise AdjustmentError("数量必须是数字")
    if data["action"] not in ADJUST_ACTIONS:
        raise AdjustmentError("调整类型只能是 " + " / ".join(ADJUST_ACTIONS))
    if not data["reason"]:
        raise AdjustmentError("型号层调整必须写明原因（只记录该型号的平台事实）")
    if data["action"] != "替换":
        data["new_pn"] = None
    if data["action"] in ("替换", "移除"):
        data["qty"] = None
    return data


def check_model_adjustments(ctx: PricingContext, device, proposed: List[Any], focus) -> List[str]:
    """用拟保存的整套型号层调整重算，返回本次新增 / 修改的那条（focus）引入的错误，阻断保存。"""
    tpl = ctx._templates.get((device.template_id or "").strip())
    amt = ctx.template_amounts(tpl.template_id) if tpl else None
    if amt is None:
        return ["设备未归模板，不能做型号层调整"]
    cpu = ctx._standard_cpu(device, tpl)
    lines = ctx.config_lines(device, amt, cpu)
    before = ctx.apply_adjustments(device, lines, cpu,
                                   [(LAYER_MODEL, a) for a in proposed if a is not focus])
    after = ctx.apply_adjustments(device, lines, cpu, [(LAYER_MODEL, a) for a in proposed])
    old = set(before["errors"])
    return [e for e in after["errors"] if e not in old]


def model_warnings(ctx: PricingContext, device, data: Dict[str, Any]) -> List[str]:
    """可保存但需留意的情况：内存代与模板不符等。"""
    out = []
    pn = data["new_pn"] if data["action"] == "替换" else data["pn"]
    part = ctx._parts.get(pn or "")
    tid = (device.template_id or "").strip()
    if part is not None and part.part_class == "内存" and tid[-2:] in ("D2", "D3", "D4", "D5"):
        ddr = (part.part_subclass or "").upper()
        if ddr.startswith("DDR") and ddr[-1] != tid[-1]:
            out.append(f"{pn} 为 {ddr}，模板 {tid} 为 DDR{tid[-1]}")
    return out


def migrate_cpu_overrides(db: Session, ctx: PricingContext) -> int:
    """把设备库「指定 CPU PN / 数量」两列迁移为型号层 CPU 调整，迁移后清空两列。"""
    count = 0
    for d in db.query(ServerDevice).filter((ServerDevice.cpu_pn_override.isnot(None))
                                           | (ServerDevice.cpu_qty_override.isnot(None))).all():
        count += sync_cpu_adjustments(db, ctx, d, d.cpu_pn_override, d.cpu_qty_override, MIGRATED_REASON)
        d.cpu_pn_override = None
        d.cpu_qty_override = None
    return count


def sync_cpu_adjustments(db: Session, ctx: PricingContext, d, pn: Optional[str], qty: Optional[float],
                         reason: str) -> int:
    """按「指定 CPU PN / 数量」重建该型号的 CPU 调整；PN、数量未变的保留原有原因。"""
    existing = [a for a in db.query(ServerDeviceAdjustment).filter_by(standard_id=d.standard_id).all()
                if _is_cpu_adjustment(ctx, a)]
    old = {a.action: a for a in existing}
    tpl = ctx._templates.get((d.template_id or "").strip())
    std = ctx._standard_cpu(d, tpl)
    wanted = []
    if pn and pn != std["pn"]:
        wanted.append(("替换", std["pn"], pn, None))
    base_qty = std["qty"] if std["pn"] else d.cpu_sockets
    if qty is not None and qty != base_qty:
        wanted.append(("改数量", pn or std["pn"], None, qty))
    keep = set()
    for action, a_pn, new_pn, a_qty in wanted:
        a = old.get(action)
        if a is not None and a.new_pn == new_pn and a.qty == a_qty:
            keep.add(a.id)
            continue
        db.add(ServerDeviceAdjustment(standard_id=d.standard_id, action=action, pn=a_pn, new_pn=new_pn,
                                      qty=a_qty, reason=reason, operator="系统"))
    for a in existing:
        if a.id not in keep:
            db.delete(a)
    return len(wanted)


def _is_cpu_adjustment(ctx: PricingContext, a) -> bool:
    pn = a.new_pn if a.action == "替换" else a.pn
    return getattr(ctx._parts.get(pn or ""), "part_class", None) in CPU_CLASSES


def cpu_override_columns(ctx: PricingContext, adjustments: List[Any]) -> Dict[str, tuple]:
    """导出工作簿 BH / BI 列：{标准ID: (替换后的 CPU PN, CPU 数量)}。"""
    out: Dict[str, list] = {}
    for a in adjustments:
        if not _is_cpu_adjustment(ctx, a):
            continue
        cur = out.setdefault(a.standard_id, [None, None])
        if a.action == "替换":
            cur[0] = a.new_pn
        elif a.action == "改数量":
            cur[1] = a.qty
    return {k: tuple(v) for k, v in out.items()}


# ---------------- 报价实际配置 ----------------

def quote_price(ctx: PricingContext, device, adjustments: Optional[List[Dict[str, Any]]] = None,
                text: Optional[str] = None, pricer: Optional[ConfigPricer] = None) -> Dict[str, Any]:
    """报价层计价：只警告不阻断，不回写型号目录。

    adjustments：在型号默认配置上叠加的调整（格式同型号层）；
    text：询价单 / 资产清单里的配置描述，解析后 CPU / 内存 / 硬盘 / RAID / GPU 按实际配置计价，
    没写到的部件沿用型号默认配置。
    """
    model = ctx.compute_device(device, with_lines=True)
    result: Dict[str, Any] = {"model_price": model["corrected_price"], "model_confidence": model["confidence"],
                              "model": model, "quote_price": None, "basis": None, "warnings": [],
                              "items": [], "lines": None, "parsed": None, "notes": []}
    from .official_config import applies as explicit_config
    if model["corrected_price"] is None and not (explicit_config(device) and not (text and text.strip())):
        result["warnings"].append(f"型号默认配置无法计价：{model['price_basis']}")
        return result
    if text and text.strip():
        return _quote_from_text(ctx, device, model, text, pricer, result)
    extra = [SimpleNamespace(id=None, **{k: a.get(k) for k in ("action", "pn", "new_pn", "qty", "reason")})
             for a in (adjustments or [])]
    out = ctx.compute_device(device, extra_adjustments=extra, with_lines=True)
    result.update(quote_price=out["corrected_price"], basis="型号默认配置 + 报价层调整",
                  items=[i for i in out["adjustments"] if i["layer"] == LAYER_QUOTE],
                  lines=out.get("config_lines"), quote=out)
    if explicit_config(device):
        result["warnings"] = out["warnings"]
        return result
    result["warnings"] = [w + ("（报价层只提示，请复核型号规格）" if w.startswith("配置超出规格") else "")
                          for w in out["warnings"] if w not in model["warnings"]]
    return result


def _quote_from_text(ctx, device, model, text, pricer, result):
    cfg = parse_title(text)
    result["parsed"] = cfg.to_dict()
    pricer = pricer or ConfigPricer(ctx)
    price = pricer.price(device, cfg)
    notes = result["notes"]
    k = model["brand_coefficient"] or 1.0
    official = ctx.is_official(model["cpu_pn"])
    if cfg.cpu is None or price.cpu_unit is None:
        cpu_branded = 0.0 if official else model["cpu_subtotal"]
        cpu_unbranded = model["cpu_subtotal"] if official else 0.0
        notes.append("CPU 未写明或无价，沿用型号默认配置" if cfg.cpu is None
                     else f"CPU {cfg.cpu.model} 无价（{price.cpu_basis}），沿用型号默认配置")
    else:
        cpu_branded, cpu_unbranded = price.cpu_branded, price.cpu_unbranded
        notes.append(f"CPU {cfg.cpu.qty or 1} × {cfg.cpu.model}：{price.cpu_basis}")
    adj_by_class = defaultdict(float)
    for i in model["adjustments"]:
        if i["layer"] == LAYER_MODEL and not i["error"] and i["part_class"] not in CPU_CLASSES:
            adj_by_class[_bucket(ctx, i)] += i["delta"]

    def part(name, given, value, model_value):
        if given:
            return value
        notes.append(f"{name}未写明，沿用型号默认配置")
        return model_value + adj_by_class.pop(name, 0.0)

    memory = part("内存", bool(cfg.memory_total_gb), price.memory, model["memory_price"] or 0.0)
    disk = part("硬盘", bool(cfg.disks), price.disk, model["disk_price"] or 0.0)
    raid = part("RAID", cfg.raid is not None, price.raid, model["raid_price"] or 0.0)
    gpus_ok = bool(cfg.gpus) and not any(g.startswith("显卡") for g in price.gaps)
    gpu = part("GPU", gpus_ok, price.gpu, model["gpu_price"] or 0.0)
    for g in price.gaps:
        if g.startswith("显卡"):
            result["warnings"].append(f"{g}，GPU 沿用型号默认配置")
    other = (model.get("other_price") or 0.0) + adj_by_class.pop("其他", 0.0)
    total = (cpu_branded + (model["base_price"] or 0.0)) * k + cpu_unbranded + memory + disk + raid + gpu + other
    result["warnings"] += cfg.warnings
    _spec_warnings(device, cfg, result["warnings"])
    result.update(quote_price=excel_round(total, 0), basis="询价配置文本",
                  breakdown={"cpu": cpu_branded + cpu_unbranded, "base": model["base_price"], "brand": k,
                             "memory": memory, "disk": disk, "raid": raid, "gpu": gpu, "other": other})
    return result


def _bucket(ctx, item) -> str:
    cls = item["part_class"] or ""
    part = ctx._parts.get((item["new_pn"] if item["action"] == "替换" else item["pn"]) or "")
    if part is not None and (part.exclusion_flag or "") == "GPU":
        return "GPU"
    return {"内存": "内存", "硬盘": "硬盘", "RAID/HBA": "RAID"}.get(cls, "其他")


def _spec_warnings(device, cfg, warnings: List[str]) -> None:
    """报价层只警告：客户设备真实存在，校验不通过时优先怀疑型号规格数据。"""
    sockets, slots, bays = device.cpu_sockets, device.memory_slots, device.max_drives
    if cfg.cpu is not None and sockets and (cfg.cpu.qty or 1) > sockets:
        warnings.append(f"CPU {cfg.cpu.qty} 颗超过型号规格 {sockets:g} 路，请复核型号规格")
    if cfg.memory_dimms and slots and cfg.memory_dimms > slots:
        warnings.append(f"内存 {cfg.memory_dimms} 条超过型号规格 {slots:g} 个槽，请复核型号规格")
    if cfg.disk_count and bays and cfg.disk_count > bays:
        warnings.append(f"硬盘 {cfg.disk_count} 块超过型号规格 {bays:g} 个盘位，请复核型号规格")
