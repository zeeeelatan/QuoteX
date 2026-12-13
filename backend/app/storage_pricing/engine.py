"""存储设备定价引擎（参照主机定价引擎 v0.5 设计）。

核心特性：
1. 三价分离：原整机价 / 标准配置参考价 / 满配参考价（百元取整）。
2. 品牌系数仅作用于核心底座类部件（apply_brand_coef=True），通用硬盘/SSD/缓存/LTO/许可恒为 1.0。
3. 整单二选一：型号配置器已配齐时用配置器默认选中项（标配按标配数量、满配按上限，D-069），
   否则用模板 BOM + 自动推算；只叠加前端临时试算调整（extra_adjustments），
   持久化逐行调整 storage_device_adjustment 已停用（D-068）。
4. 推算规则与服务器共用公式引擎：公式优先于固定值，循环引用与求值错误不得静默当 0。
"""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.pricing_formula import (
    MANUAL_PRICING,
    FormulaError,
    SymbolTable,
    formula_names,
)
from app.models.pricing_catalog import DeviceOptionGroup
from app.models.storage_pricing import (
    StorageDevice,
    StorageDeviceOption,
    StoragePricingBom,
    StoragePricingBrand,
    StoragePricingParam,
    StoragePricingPart,
    StoragePricingTemplate,
)


def _round100(val: Optional[float]) -> Optional[int]:
    if val is None:
        return None
    return int(round(val / 100.0) * 100)


def _safe_names(text) -> List[str]:
    try:
        return formula_names(text)
    except FormulaError:
        return []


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
    "T-HYB-E-S2A", "T-HYB-E-S2B", "T-HYB-E-S3",
    "T-HYB-E-CAP-S2A", "T-HYB-E-CAP-S2B", "T-HYB-E-CAP-S3",
    "T-HYB-M-S2", "T-HYB-M-S3",
    "T-HYB-M-CAP-S2", "T-HYB-M-CAP-S3",
    "T-AFA-E", "T-AFA-M",
    "T-AFA-M-S2", "T-AFA-M-S3",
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


SELECT_SINGLE = "单选"


def price_source_label(has_device_bom: bool, bom_complete: bool, bom_source: Optional[str]) -> str:
    if bom_source is None:
        return "未定价"
    if bom_source == "device_bom":
        return "配置器"
    return "模板（配置器未配齐）" if has_device_bom and not bom_complete else "模板"


@dataclass
class StoragePricingContext:
    params: Dict[str, float] = field(default_factory=dict)
    param_rows: List[StoragePricingParam] = field(default_factory=list)
    parts: Dict[str, StoragePricingPart] = field(default_factory=dict)
    part_prices: Dict[str, Optional[float]] = field(default_factory=dict)
    part_errors: Dict[str, str] = field(default_factory=dict)
    param_errors: Dict[str, str] = field(default_factory=dict)
    templates: Dict[str, StoragePricingTemplate] = field(default_factory=dict)
    boms: Dict[str, List[StoragePricingBom]] = field(default_factory=dict)
    brands: Dict[str, StoragePricingBrand] = field(default_factory=dict)
    device_options: Dict[str, List[StorageDeviceOption]] = field(default_factory=dict)
    option_groups: List[DeviceOptionGroup] = field(default_factory=list)
    spare_prices: Dict[str, Optional[float]] = field(default_factory=dict)
    symbols: SymbolTable = field(default_factory=SymbolTable)

    def refresh_formulas(self) -> "StoragePricingContext":
        """用共用公式引擎重算全部命名参数与部件单价。求值失败记入错误，不静默当 0。"""
        table = SymbolTable()
        for p in self.param_rows:
            table.add_param(p)
        self.symbols = table
        self.params = {}
        self.param_errors = {}
        for p in self.param_rows:
            if getattr(p, "is_section", False) or not p.name:
                continue
            val, err = table.param_value(p)
            if err:
                self.param_errors[p.name] = err
            elif val is not None:
                self.params[p.name] = val
        self.part_prices = {}
        self.part_errors = {}
        for pn, pt in self.parts.items():
            try:
                val = table.eval_cell(pt.price_formula, pt.price_value)
                if val is not None:
                    val *= table.conversion(getattr(pt, "price_nature", None))
                self.part_prices[pn] = val
            except FormulaError as exc:
                self.part_prices[pn] = None
                self.part_errors[pn] = str(exc)
        # 备件价只用于配置器展示，与新品价不互相换算（D-065）；求值失败视为缺价
        self.spare_prices = {}
        for pn, pt in self.parts.items():
            try:
                val = table.eval_cell(getattr(pt, "spare_formula", None), getattr(pt, "spare_value", None))
                if val is not None:
                    val *= table.conversion(getattr(pt, "spare_nature", None))
                self.spare_prices[pn] = val
            except FormulaError:
                self.spare_prices[pn] = None
        return self

    def known_names(self) -> List[str]:
        return self.symbols.known_names()

    def name_usage(self) -> Dict[str, int]:
        """每个名称被多少条公式引用（推算规则、部件库新品/备件价）。"""
        counter: Counter = Counter()
        for p in self.param_rows:
            for n in _safe_names(getattr(p, "formula", None)):
                counter[n] += 1
        for pt in self.parts.values():
            for n in _safe_names(pt.price_formula) + _safe_names(getattr(pt, "spare_formula", None)):
                counter[n] += 1
        return counter

    def param_out(self, p, usage: Optional[Dict[str, int]] = None) -> Dict[str, Any]:
        usage = usage if usage is not None else self.name_usage()
        row = {
            "id": p.id,
            "sort_order": p.sort_order,
            "is_section": bool(getattr(p, "is_section", False)),
            "section": p.section,
            "name": p.name,
            "label": p.label,
            "value": p.value,
            "formula": p.formula,
            "note": p.note,
        }
        if row["is_section"]:
            return row
        val, err = self.symbols.param_value(p)
        row.update(
            computed=val,
            computed_value=val,
            error=err,
            refs=_safe_names(p.formula),
            used_by=usage.get((p.name or "").upper(), 0),
        )
        return row

    def get_brand_coef(self, manufacturer: Optional[str]) -> float:
        if not manufacturer:
            return 1.0
        b = self.brands.get(manufacturer.strip())
        return float(b.coefficient) if b and b.coefficient is not None else 1.0

    @staticmethod
    def get_generation_coef(device: Any) -> float:
        val = getattr(device, "generation_coef", None)
        return float(val) if val is not None else 1.0

    def _part_class(self, pn: str) -> str:
        pt = self.parts.get(pn)
        return (pt.part_class or "") if pt else ""

    def _unit_price(self, pn: str) -> Tuple[Optional[float], Optional[str]]:
        if pn in self.part_errors:
            return None, self.part_errors[pn]
        if pn in self.part_prices:
            val = self.part_prices[pn]
            if val is None:
                return None, f"部件 {pn} 无法求值"
            return val, None
        return None, f"未知部件 {pn}"

    def default_options(self, standard_id: Optional[str]) -> List[StorageDeviceOption]:
        return [o for o in self.device_options.get(standard_id or "", []) if o.is_default]

    def configurator_view(self, device: StorageDevice) -> Dict[str, Any]:
        """按选项组展示型号配置器（Dell 式）：单选组给相对默认项的差价，数量组给每件单价与小计。

        标配 / 满配合计只算默认选中项，新品价与备件价各一组；任一默认项缺价则该组合计为空。
        """
        options = self.device_options.get(device.standard_id or "", [])
        coef = self.get_brand_coef(device.manufacturer) * self.get_generation_coef(device)
        group_meta = {g.name: g for g in self.option_groups}
        order = {g.name: i for i, g in enumerate(self.option_groups)}

        def unit_of(pn: str, spare: bool = False) -> Tuple[Optional[float], float]:
            part = self.parts.get(pn)
            c = coef if (part and part.apply_brand_coef) else 1.0
            if spare:
                return self.spare_prices.get(pn), c
            val, err = self._unit_price(pn)
            return (None if err else val), c

        groups: Dict[str, Dict[str, Any]] = {}
        raw: Dict[int, Tuple[Optional[float], Optional[float]]] = {}  # 未取整的含系数单价（新品、备件）
        for o in sorted(options, key=lambda x: (order.get(x.option_group, len(order)), x.sort_order or 0, x.id or 0)):
            g = groups.get(o.option_group)
            if g is None:
                meta = group_meta.get(o.option_group)
                g = groups[o.option_group] = {
                    "group": o.option_group,
                    "select_type": o.select_type,
                    "note": getattr(meta, "note", None),
                    "options": [],
                }
            part = self.parts.get(o.pn)
            unit, c = unit_of(o.pn)
            spare_unit, _ = unit_of(o.pn, spare=True)
            std_q = float(o.default_qty or 0.0)
            full_q = float(o.max_qty if o.max_qty is not None else std_q)
            row = {
                "id": o.id,
                "pn": o.pn,
                "part_class": part.part_class if part else "",
                "description": part.description if part else o.pn,
                "layer": getattr(part, "layer", None) if part else None,
                "is_default": bool(o.is_default),
                "default_qty": std_q,
                "max_qty": full_q,
                "sort_order": o.sort_order,
                "note": o.note,
                "apply_brand_coef": bool(part.apply_brand_coef) if part else False,
                "brand_coef": c,
                "unit_price": None if unit is None else round(unit * c, 2),
                "spare_unit_price": None if spare_unit is None else round(spare_unit * c, 2),
                "subtotal": None if unit is None else round(unit * c * std_q, 2) if o.is_default else None,
                "full_subtotal": None if unit is None else round(unit * c * full_q, 2) if o.is_default else None,
                "delta": None,
            }
            raw[id(row)] = (None if unit is None else unit * c, None if spare_unit is None else spare_unit * c)
            g["options"].append(row)

        totals = {"standard": 0.0, "full": 0.0, "spare_standard": 0.0, "spare_full": 0.0}
        missing = {"new": False, "spare": False}
        for g in groups.values():
            defaults = [x for x in g["options"] if x["is_default"]]
            g_std = g_full = 0.0
            g_missing = False
            for x in defaults:
                u, su = raw[id(x)]
                if u is None:
                    missing["new"] = g_missing = True
                else:
                    g_std += u * x["default_qty"]
                    g_full += u * x["max_qty"]
                if su is None:
                    missing["spare"] = True
                else:
                    totals["spare_standard"] += su * x["default_qty"]
                    totals["spare_full"] += su * x["max_qty"]
            totals["standard"] += g_std
            totals["full"] += g_full
            g["standard_subtotal"] = None if g_missing else round(g_std, 2)
            g["full_subtotal"] = None if g_missing else round(g_full, 2)
            if g["select_type"] == SELECT_SINGLE and defaults:
                base = defaults[0]
                base_u = raw[id(base)][0]
                for x in g["options"]:
                    u = raw[id(x)][0]
                    if x["is_default"] or u is None or base_u is None:
                        continue
                    x["delta"] = round((u - base_u) * base["default_qty"], 2)

        has_options = bool(options)
        bom_complete = getattr(device, "bom_complete", True) is not False
        std_exact = None if missing["new"] or not has_options else totals["standard"]
        full_exact = None if missing["new"] or not has_options else totals["full"]
        spare_std = None if missing["spare"] or not has_options else totals["spare_standard"]
        spare_full = None if missing["spare"] or not has_options else totals["spare_full"]
        return {
            "has_options": has_options,
            "bom_complete": bom_complete,
            "in_use": has_options and bom_complete and bool(self.default_options(device.standard_id)),
            "brand_coef": coef,
            "groups": list(groups.values()),
            "standard_exact": None if std_exact is None else round(std_exact, 2),
            "standard_price": _round100(std_exact),
            "full_exact": None if full_exact is None else round(full_exact, 2),
            "full_price": _round100(full_exact),
            "spare_standard_exact": None if spare_std is None else round(spare_std, 2),
            "spare_full_exact": None if spare_full is None else round(spare_full, 2),
        }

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

    def _deviation(self, ratio: Optional[float]) -> Optional[str]:
        if ratio is None:
            return None
        high = self.symbols.threshold("DEV_HIGH")
        low = self.symbols.threshold("DEV_LOW")
        if ratio > high:
            return "偏高"
        if ratio < low:
            return "偏低"
        return None

    def compute_template_anchor(self, template_id: str, brand_coef: float = 1.0) -> Dict[str, Any]:
        """计算模板在给定品牌系数下的标准配置价与满配价。"""
        bom_rows = self.boms.get(template_id, [])
        base_std = 0.0
        gen_std = 0.0
        base_full = 0.0
        gen_full = 0.0
        lines = []
        errors: List[str] = []
        for b in bom_rows:
            part = self.parts.get(b.pn)
            unit_p, err = self._unit_price(b.pn)
            if err:
                errors.append(err)
            unit_val = unit_p or 0.0
            apply_bc = bool(part.apply_brand_coef) if part else False
            coef = brand_coef if apply_bc else 1.0
            std_q = float(b.qty or 0.0)
            full_q = float(b.full_qty if b.full_qty is not None else std_q)
            std_sub = unit_val * std_q * coef
            full_sub = unit_val * full_q * coef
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
                "unit_price": None if unit_p is None else round(unit_p, 2),
                "qty": std_q,
                "full_qty": full_q,
                "is_scalable": bool(b.is_scalable),
                "subtotal": None if unit_p is None else round(std_sub, 2),
                "full_subtotal": None if unit_p is None else round(full_sub, 2),
                "error": err,
            })
        exact_std = base_std + gen_std
        exact_full = base_full + gen_full
        unpriced = bool(errors)
        ctl_info = self.controller_summary(lines)
        return {
            "template_id": template_id,
            "base_price": None if unpriced else round(base_std, 2),
            "generic_price": None if unpriced else round(gen_std, 2),
            "standard_exact": None if unpriced else round(exact_std, 2),
            "standard_price": None if unpriced else _round100(exact_std),
            "full_exact": None if unpriced else round(exact_full, 2),
            "full_price": None if unpriced else _round100(exact_full),
            "controller_qty": ctl_info["controller_qty"],
            "controller_full_qty": ctl_info["controller_full_qty"],
            "bom_lines": lines,
            "error": "；".join(errors) if errors else None,
            "price_basis": MANUAL_PRICING if unpriced else None,
        }

    def _unpriced_device(self, device: StorageDevice, reason: Optional[str] = None) -> Dict[str, Any]:
        archived = bool(device.is_archived)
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
            "price_deviation": None,
            "price_basis": None if archived else MANUAL_PRICING,
            "formula_error": None if archived else reason,
            "is_archived": archived,
            "archive_reason": device.archive_reason,
            "controller_qty": None,
            "controller_full_qty": None,
            "controller_count": getattr(device, "controller_count", None),
            "max_controllers": getattr(device, "max_controllers", None),
            "controller_basis": getattr(device, "controller_basis", None),
            "rack_units": getattr(device, "rack_units", None),
            "max_drives": getattr(device, "max_drives", None),
            "port_count": getattr(device, "port_count", None),
            "classify_basis": device.classify_basis,
            "verify_status": device.verify_status,
            "spec_product_id": device.spec_product_id,
            "bom_lines": [],
        }

    def compute_device(
        self,
        device: StorageDevice,
        extra_adjustments: Optional[List[Dict[str, Any]]] = None,
        force_template: bool = False,
    ) -> Dict[str, Any]:
        """计算单台存储设备的三价与 BOM 明细：配置器已配齐时用默认选中项，否则模板兜底；可附加试算调整。

        force_template=True 时忽略配置器，给出该型号的模板兜底价（详情页「标准配置模板」块）。
        """
        has_device_bom = bool(self.default_options(device.standard_id))
        bom_complete = getattr(device, "bom_complete", True) is not False
        # 配置器未配齐（如原厂盘未补）时整单退回模板价，不与模板混拼
        own_boms = self.default_options(device.standard_id) if bom_complete and not force_template else []
        if device.is_archived or ((not own_boms) and (not device.template_id or device.template_id not in self.templates)):
            reason = "已归档" if device.is_archived else "未归模板"
            res = self._unpriced_device(device, reason)
            res.update(has_device_bom=has_device_bom, bom_complete=bom_complete,
                       price_source=price_source_label(has_device_bom, bom_complete, None))
            return res

        tpl = self.templates.get(device.template_id) if device.template_id else None
        coef = self.get_brand_coef(device.manufacturer) * self.get_generation_coef(device)
        bom_source = "device_bom" if own_boms else "template"

        # 配置器默认选中项：标配按标配数量，满配按上限（只改数量不换件），不再被模板或自动规则覆盖
        working: List[Dict[str, Any]] = []
        if own_boms:
            for o in own_boms:
                pcls = self._part_class(o.pn)
                std_q = float(o.default_qty or 0.0)
                working.append({
                    "pn": o.pn,
                    "qty": std_q,
                    "full_qty": float(o.max_qty if o.max_qty is not None else std_q),
                    "is_scalable": o.select_type != SELECT_SINGLE,
                    "sizing_rule": o.note or ("每2控配1框" if pcls == ENG_FRAME_CLASS else "型号配置器"),
                    "option_group": o.option_group,
                })
        else:
            for b in self.boms.get(device.template_id, []):
                pcls = self._part_class(b.pn)
                working.append({
                    "pn": b.pn,
                    "qty": float(b.qty or 0.0),
                    "full_qty": float(b.full_qty if b.full_qty is not None else (b.qty or 0.0)),
                    "is_scalable": bool(b.is_scalable),
                    "sizing_rule": "每2控配1框" if pcls == ENG_FRAME_CLASS else None,
                })

        # 仅在「沿用模板兜底」模式下启用型号级硬件上限自动推算；已建「型号自有 BOM」时以显式 BOM 为准
        if not own_boms:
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
            elif (
                device.template_id in ("T-AFA-H", "T-HYB-H")
                and max_drv is not None
                and 48 < max_drv <= MAX_SINGLE_BOX_DRIVES
            ):
                # 高密高端控制框若本机盘位超过模板满配48盘，允许向上扩展满配上限（不向下腰斩2U24机头）
                drv_cap = int(round(max_drv))
                for item in working:
                    if self._part_class(item["pn"]) == "硬盘" and item["is_scalable"]:
                        item["full_qty"] = float(drv_cap)
                        item["sizing_rule"] = f"本机{drv_cap}盘高密满配"
                        break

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

            # 型号级硬件上限驱动 3（P1）：核实缓存容量 cache_gb -> 动态驱动 STO-CACHE-32G 并按物理上限封顶
            cache_gb = getattr(device, "cache_gb", None)
            if cache_gb is not None and 8.0 <= cache_gb <= 32768.0:
                cap_dimms = max(1, min(256, int(round(cache_gb / 32.0))))
                # ≤128GB（4条32G）多为固定内存入门/中入门机型，按实配上限计；>128GB 按半配标配 / 上限满配
                std_dimms = cap_dimms if cap_dimms <= 4 else max(2, int(math.ceil(cap_dimms / 2)))
                cache_label = f"{int(round(cache_gb))}GB" if cache_gb < 1024 else f"{round(cache_gb / 1024.0, 2):g}TB"
                for item in working:
                    if item["pn"] == "STO-CACHE-32G":
                        item["qty"] = float(std_dimms)
                        item["full_qty"] = float(cap_dimms)
                        item["sizing_rule"] = f"核实{cache_label}缓存上限" if cap_dimms <= 4 else f"核实{cache_label}缓存半配"
                        break

            # 型号级硬件上限驱动 4（P1）：介质协议 media_type='NVMe' -> 自动将 SAS SSD 切换为 NVMe SSD
            media_type = getattr(device, "media_type", None)
            if media_type == "NVMe" and "STO-SSD-NVME384" in self.parts:
                for item in working:
                    if item["pn"] == "STO-SSD-SAS384":
                        item["pn"] = "STO-SSD-NVME384"
                        prev_rule = item.get("sizing_rule")
                        item["sizing_rule"] = f"{prev_rule} · 全NVMe介质" if prev_rule else "全NVMe介质"

            # 型号级硬件上限驱动 5（P1）：磁带库驱动器数与旧代 LTO 切换
            # 模块化识别：tape_module_max_drives 有值 = 按模块堆叠扩展（如 TS4300）。
            # 模块化：标配=基础模块（半高驱动器 ≤3）；满配=基础+1 扩展模块（驱动器 ≤2×单模块）。
            # 若本 SKU 槽位正好落在 (单模块, 2×单模块]（如 TS4300-80），标配即含 1 个扩展模块。
            # 家族/满堆叠行（槽位 > 2×单模块）标配仍为基础模块，满配仍按 2 模块封顶。
            # 非模块化保持原规则：满配=tape_max_drives，标配=ceil(满配/2)。
            tape_drv = getattr(device, "tape_max_drives", None)
            tape_mod_drv = getattr(device, "tape_module_max_drives", None)
            tape_mod_slots = getattr(device, "tape_module_max_slots", None)
            tape_slots = getattr(device, "tape_max_slots", None)
            lto_gen = getattr(device, "lto_gen", None)
            if device.template_id in ("T-LIB-S", "T-LIB-M", "T-LIB-L"):
                for item in working:
                    if item["pn"] == "STO-LTO-DRV":
                        if lto_gen in ("LTO-2", "LTO-3", "LTO-4") and "STO-TAPE-OLD" in self.parts:
                            item["pn"] = "STO-TAPE-OLD"
                            item["sizing_rule"] = f"{lto_gen}旧代驱动器"
                        if tape_mod_drv is not None and tape_mod_drv >= 1:
                            d_mod = max(1, int(round(tape_mod_drv)))
                            d_std = max(1, min(3, d_mod))
                            stack_cap = (
                                int(round(tape_drv))
                                if tape_drv is not None and tape_drv >= 1
                                else d_mod * 2
                            )
                            d_full = max(d_std, min(stack_cap, d_mod * 2))
                            item["qty"] = float(d_std)
                            item["full_qty"] = float(d_full)
                            prev_rule = item.get("sizing_rule")
                            mod_rule = f"模块化单模块{d_mod}驱 · 标配{d_std}/满配{d_full}(满配≤2模块)"
                            item["sizing_rule"] = f"{prev_rule} · {mod_rule}" if prev_rule else mod_rule
                        elif tape_drv is not None and 1 <= tape_drv <= 64:
                            d_full = int(round(tape_drv))
                            d_std = max(1, int(math.ceil(d_full / 2)))
                            item["qty"] = float(d_std)
                            item["full_qty"] = float(d_full)
                            prev_rule = item.get("sizing_rule")
                            item["sizing_rule"] = f"{prev_rule} · 本机{d_full}驱半配" if prev_rule else f"本机{d_full}驱半配"
                        break

                # 模块化：注入扩展模块（STO-LIB-EXP）。满配固定 1；两模块 SKU 标配也为 1。
                if tape_mod_drv is not None and tape_mod_drv >= 1 and "STO-LIB-EXP" in self.parts:
                    two_module_sku = (
                        tape_mod_slots is not None
                        and tape_slots is not None
                        and tape_mod_slots >= 1
                        and tape_slots > tape_mod_slots
                        and tape_slots <= 2 * tape_mod_slots
                    )
                    exp_std = 1.0 if two_module_sku else 0.0
                    exp_full = 1.0
                    existing = next((x for x in working if x["pn"] == "STO-LIB-EXP"), None)
                    if existing:
                        existing["qty"] = exp_std
                        existing["full_qty"] = exp_full
                        existing["sizing_rule"] = (
                            "两模块SKU标配含扩展" if two_module_sku else "满配=基础+1扩展"
                        )
                    else:
                        working.append({
                            "pn": "STO-LIB-EXP",
                            "qty": exp_std,
                            "full_qty": exp_full,
                            "is_scalable": True,
                            "sizing_rule": (
                                "两模块SKU标配含扩展" if two_module_sku else "满配=基础+1扩展"
                            ),
                        })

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

        for item in working:
            item.setdefault("std_qty", item["qty"])
            item.setdefault("std_pn", item["pn"])

        # 持久化逐行调整已停用（D-068），个性化只在型号 BOM；这里只叠加前端临时试算
        all_adjs: List[Dict[str, Any]] = list(extra_adjustments or [])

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
                    "std_qty": 0.0,
                    "std_pn": pn,
                })

        if ctl_touched:
            self._sync_engine_frames(working, locked_pns)

        base_std = 0.0
        gen_std = 0.0
        base_full = 0.0
        gen_full = 0.0
        bom_lines = []
        errors: List[str] = []
        for item in working:
            part = self.parts.get(item["pn"])
            unit_p, err = self._unit_price(item["pn"])
            if err:
                errors.append(err)
            unit_val = unit_p or 0.0
            apply_bc = bool(part.apply_brand_coef) if part else False
            c = coef if apply_bc else 1.0
            q_std = float(item["qty"])
            q_full = float(item["full_qty"])
            sub_std = unit_val * q_std * c
            sub_full = unit_val * q_full * c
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
                "unit_price": None if unit_p is None else round(unit_p, 2),
                "qty": q_std,
                "full_qty": q_full,
                "is_scalable": item["is_scalable"],
                "sizing_rule": item.get("sizing_rule"),
                "std_qty": float(item.get("std_qty", item["qty"])),
                "std_pn": item.get("std_pn"),
                "option_group": item.get("option_group"),
                "subtotal": None if unit_p is None else round(sub_std, 2),
                "full_subtotal": None if unit_p is None else round(sub_full, 2),
                "error": err,
            })

        unpriced = bool(errors)
        exact_std = None if unpriced else base_std + gen_std
        exact_full = None if unpriced else base_full + gen_full
        std_price = None if unpriced else _round100(exact_std)
        full_price = None if unpriced else _round100(exact_full)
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
            "storage_family": device.storage_family or (tpl.family if tpl else None),
            "template_id": device.template_id,
            "template_name": tpl.name if tpl else None,
            "standard_config": (tpl.standard_config if tpl else None),
            "bom_source": bom_source,
            "has_device_bom": has_device_bom,
            "bom_complete": bom_complete,
            "price_source": price_source_label(has_device_bom, bom_complete, bom_source),
            "brand_coef": coef,
            "generation_coef": getattr(device, "generation_coef", None),
            "generation_basis": getattr(device, "generation_basis", None),
            "original_price": orig,
            "standard_price": std_price,
            "standard_exact": None if exact_std is None else round(exact_std, 2),
            "full_price": full_price,
            "full_exact": None if exact_full is None else round(exact_full, 2),
            "base_price": None if unpriced else round(base_std, 2),
            "generic_price": None if unpriced else round(gen_std, 2),
            "price_ratio": ratio,
            "price_deviation": self._deviation(ratio),
            "price_basis": MANUAL_PRICING if unpriced else None,
            "formula_error": "；".join(errors) if errors else None,
            "controller_qty": ctl_info["controller_qty"],
            "controller_full_qty": ctl_info["controller_full_qty"],
            "controller_count": getattr(device, "controller_count", None),
            "max_controllers": getattr(device, "max_controllers", None),
            "controller_basis": getattr(device, "controller_basis", None),
            "rack_units": getattr(device, "rack_units", None),
            "max_drives": getattr(device, "max_drives", None),
            "port_count": getattr(device, "port_count", None),
            "cache_gb": getattr(device, "cache_gb", None),
            "media_type": getattr(device, "media_type", None),
            "port_speed_gb": getattr(device, "port_speed_gb", None),
            "tape_max_drives": getattr(device, "tape_max_drives", None),
            "tape_max_slots": getattr(device, "tape_max_slots", None),
            "tape_module_max_drives": getattr(device, "tape_module_max_drives", None),
            "tape_module_max_slots": getattr(device, "tape_module_max_slots", None),
            "lto_gen": getattr(device, "lto_gen", None),
            "is_archived": False,
            "archive_reason": None,
            "classify_basis": device.classify_basis,
            "verify_status": device.verify_status,
            "spec_product_id": device.spec_product_id,
            "bom_lines": bom_lines,
        }


def load_storage_context(db: Session) -> StoragePricingContext:
    """一次性加载全部存储定价参数、部件、模板、BOM、品牌系数与型号 BOM。"""
    try:
        from app.storage_pricing.defaults import ensure_storage_schema
        ensure_storage_schema()
    except Exception:
        pass
    ctx = StoragePricingContext()
    ctx.param_rows = (
        db.query(StoragePricingParam)
        .order_by(
            StoragePricingParam.sort_order,
            StoragePricingParam.is_section.desc(),
            StoragePricingParam.id,
        )
        .all()
    )

    for pt in db.query(StoragePricingPart).order_by(StoragePricingPart.sort_order, StoragePricingPart.id).all():
        ctx.parts[pt.pn] = pt

    for t in db.query(StoragePricingTemplate).order_by(StoragePricingTemplate.sort_order, StoragePricingTemplate.id).all():
        ctx.templates[t.template_id] = t

    for b in db.query(StoragePricingBom).order_by(StoragePricingBom.sort_order, StoragePricingBom.id).all():
        ctx.boms.setdefault(b.template_id, []).append(b)

    for br in db.query(StoragePricingBrand).order_by(StoragePricingBrand.sort_order, StoragePricingBrand.id).all():
        ctx.brands[br.manufacturer] = br

    from app.storage_pricing.options import load_option_groups

    ctx.option_groups = load_option_groups(db)
    opts = db.query(StorageDeviceOption).order_by(
        StorageDeviceOption.standard_id, StorageDeviceOption.sort_order, StorageDeviceOption.id,
    ).all()
    for o in opts:
        ctx.device_options.setdefault(o.standard_id, []).append(o)

    return ctx.refresh_formulas()
