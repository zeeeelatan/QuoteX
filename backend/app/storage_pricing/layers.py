"""存储部件库两层粒度（D-068）：层级约束、类别参数校验与规格件命名。

- 规格件：一类部件的描述，只写决定价格的属性，供模板 BOM 引用；无品牌、不挂规格件。
- 具体件：可下单的原厂 SKU，必须经 spec_pn 挂到一个同类别的规格件，供型号 BOM 引用。
- 独有件：没有对应规格件的具体件，必须有新品价与来源，只出现在型号 BOM。

约束在 ORM flush 前统一检查（API、工作簿导入与走 ORM 的写库脚本共用），违反即抛
StorageLayerError，整次 flush 不落库。
"""
from __future__ import annotations

from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence

from sqlalchemy import event
from sqlalchemy.orm import Session

LAYER_SPEC = "规格件"
LAYER_CONCRETE = "具体件"
LAYER_UNIQUE = "独有件"
LAYERS = (LAYER_SPEC, LAYER_CONCRETE, LAYER_UNIQUE)
DEVICE_BOM_LAYERS = (LAYER_CONCRETE, LAYER_UNIQUE)

VALUE_TYPES = ("数值", "枚举", "文本", "布尔")


class StorageLayerError(ValueError):
    """部件层级或类别参数不合规。"""


# ---------------------------------------------------------------------------
# 类别参数定义（种子）：(part_class, key, label, unit, type, enum, required, spec_basis, note)
# 规格依据参数决定规格件名称；规格依据一律必填。
# ---------------------------------------------------------------------------
_TIER = ["入门", "中端", "高端", "旗舰"]
_ARRAY = ["混合", "全闪"]
_BACKEND = ["通用", "SAS-2", "SAS-2后继", "SAS-3", "NVMe"]
_FORM = ["标准", "高密4U60"]


def _p(part_class, key, label, unit=None, vtype="文本", enum=None, required=False, basis=False, note=None):
    return (part_class, key, label, unit, vtype, enum, required or basis, basis, note)


CLASS_PARAMS: List[tuple] = [
    _p("硬盘", "capacity_gb", "容量", "GB", "数值", basis=True),
    _p("硬盘", "media", "介质", None, "枚举", ["HDD", "SSD"], basis=True),
    _p("硬盘", "interface", "接口", None, "枚举", ["SAS", "NL-SAS", "SATA", "NVMe"], basis=True),
    _p("硬盘", "form_factor", "尺寸", "英寸", "枚举", ["2.5", "3.5"]),
    _p("硬盘", "rpm", "转速", "rpm", "数值"),

    _p("控制器模块", "tier", "档位", None, "枚举", _TIER, basis=True),
    _p("控制器模块", "backend_gen", "后端代际", None, "枚举", _BACKEND, basis=True),
    _p("控制器模块", "array_type", "阵列类型", None, "枚举", _ARRAY, basis=True),
    _p("控制器模块", "memory_gb", "控制器内存", "GB", "数值"),
    _p("控制器模块", "host_ports", "板载主机接口", None, "文本"),

    _p("控制框", "tier", "档位", None, "枚举", _TIER, basis=True),
    _p("控制框", "backend_gen", "后端代际", None, "枚举", _BACKEND, basis=True),
    _p("控制框", "array_type", "阵列类型", None, "枚举", _ARRAY, basis=True),
    _p("控制框", "frame_form", "形态", None, "枚举", _FORM, basis=True),
    _p("控制框", "drive_bays", "盘位数", "盘", "数值"),
    _p("控制框", "rack_units", "高度", "U", "数值"),

    _p("控制器底座", "tier", "档位", None, "枚举", _TIER, basis=True),
    _p("控制器底座", "array_type", "阵列类型", None, "枚举", _ARRAY, basis=True),
    _p("控制器底座", "frame_form", "形态", None, "枚举", _FORM, basis=True),
    _p("控制器底座", "controllers", "控制器数", "控", "数值"),

    _p("引擎机框", "tier", "档位", None, "枚举", _TIER, basis=True),
    _p("引擎机框", "array_type", "阵列类型", None, "枚举", _ARRAY, basis=True),
    _p("引擎机框", "controller_slots", "控制器槽位", "控", "数值"),

    _p("扩展柜底座", "shelf_spec", "盘框规格", None, "枚举", ["2U12", "2U24", "4U24", "4U60", "高端专用", "桌面"], basis=True),
    _p("扩展柜底座", "interface", "接口", None, "枚举", ["SAS", "NVMe", "SATA", "USB"]),
    _p("扩展柜底座", "drive_bays", "盘位数", "盘", "数值"),

    _p("NAS机箱", "bay_class", "盘位档", None, "枚举", ["桌面2盘", "桌面4盘", "桌面8盘及以上", "机架"], basis=True),
    _p("NAS机箱", "drive_bays", "盘位数", "盘", "数值"),
    _p("NAS机箱", "rack_units", "高度", "U", "数值"),

    _p("SAN交换机", "switch_class", "交换机档", None, "枚举",
       ["16口级", "24口级", "48口级", "中型导向器", "大型导向器", "协议桥接器"], basis=True),
    _p("SAN交换机", "port_count", "端口数", "口", "数值"),
    _p("SAN交换机", "speed_gb", "端口速率", "Gb", "数值"),
    _p("SAN交换机", "sfp_included", "含光模块", None, "布尔"),

    _p("主机接口卡", "protocol", "协议", None, "枚举", ["FC", "以太网", "SAS", "IB"], basis=True),
    _p("主机接口卡", "speed_gb", "速率", "Gb", "数值", basis=True),
    _p("主机接口卡", "ports", "端口数", "口", "数值"),

    _p("缓存", "capacity_gb", "容量", "GB", "数值", basis=True),

    _p("磁带驱动", "drive_class", "驱动器档", None, "枚举", ["主流LTO", "旧代"], basis=True),
    _p("磁带驱动", "lto_gen", "LTO 代际", None, "文本"),
    _p("磁带驱动", "mount", "安装方式", None, "枚举", ["内置", "外置", "库内"]),

    _p("软件许可", "license_type", "许可类型", None, "文本", basis=True),
    _p("端口许可", "license_type", "许可类型", None, "文本", basis=True),
    _p("端口许可", "ports", "端口数", "口", "数值"),
    _p("光模块", "module_type", "模块类型", None, "文本", basis=True),
    _p("光模块", "speed_gb", "速率", "Gb", "数值"),
]

# 其余类别只有一个必填的「规格档」文本参数作为规格依据
for _cls in ("备份底座", "备份组件", "磁带库体", "光盘存储", "视频存储", "存储网关",
             "分布式底座", "集群交换", "IB交换机"):
    CLASS_PARAMS.append(_p(_cls, "spec_level", "规格档", None, "文本", basis=True))


class ParamDef:
    __slots__ = ("part_class", "key", "label", "unit", "value_type", "enum_values",
                 "is_required", "is_spec_basis", "sort_order")

    def __init__(self, part_class, key, label, unit=None, value_type="文本", enum_values=None,
                 is_required=False, is_spec_basis=False, sort_order=0):
        self.part_class = part_class
        self.key = key
        self.label = label
        self.unit = unit
        self.value_type = value_type
        self.enum_values = list(enum_values) if enum_values else None
        self.is_required = bool(is_required or is_spec_basis)
        self.is_spec_basis = bool(is_spec_basis)
        self.sort_order = sort_order

    @classmethod
    def from_row(cls, row) -> "ParamDef":
        return cls(row.part_class, row.param_key, row.label, row.unit, row.value_type,
                   row.enum_values, row.is_required, row.is_spec_basis, row.sort_order or 0)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "part_class": self.part_class, "param_key": self.key, "label": self.label,
            "unit": self.unit, "value_type": self.value_type, "enum_values": self.enum_values,
            "is_required": self.is_required, "is_spec_basis": self.is_spec_basis,
            "sort_order": self.sort_order,
        }


def default_param_defs() -> Dict[str, List[ParamDef]]:
    out: Dict[str, List[ParamDef]] = {}
    for idx, (cls, key, label, unit, vtype, enum, req, basis, _note) in enumerate(CLASS_PARAMS, start=1):
        out.setdefault(cls, []).append(ParamDef(cls, key, label, unit, vtype, enum, req, basis, idx))
    return out


def load_param_defs(db: Session) -> Dict[str, List[ParamDef]]:
    from app.models.storage_pricing import StoragePartClassParam

    out: Dict[str, List[ParamDef]] = {}
    rows = db.query(StoragePartClassParam).order_by(
        StoragePartClassParam.part_class, StoragePartClassParam.sort_order, StoragePartClassParam.id,
    ).all()
    for r in rows:
        out.setdefault(r.part_class, []).append(ParamDef.from_row(r))
    return out


def ensure_class_params(db: Session) -> int:
    """只补缺失的类别参数定义，不覆盖已有行。"""
    from app.models.storage_pricing import StoragePartClassParam

    present = {(c, k) for c, k in db.query(StoragePartClassParam.part_class, StoragePartClassParam.param_key).all()}
    added = 0
    for idx, (cls, key, label, unit, vtype, enum, req, basis, note) in enumerate(CLASS_PARAMS, start=1):
        if (cls, key) in present:
            continue
        db.add(StoragePartClassParam(
            part_class=cls, param_key=key, label=label, unit=unit, value_type=vtype,
            enum_values=enum, is_required=req, is_spec_basis=basis, sort_order=idx, note=note,
        ))
        added += 1
    if added:
        db.flush()
    return added


# ---------------------------------------------------------------------------
# 校验
# ---------------------------------------------------------------------------
def _blank(v) -> bool:
    return v is None or (isinstance(v, str) and not v.strip())


def normalize_attrs(attrs: Optional[Mapping[str, Any]], defs: Sequence[ParamDef]) -> Dict[str, Any]:
    """按定义清洗并校验类别参数，返回规范化后的 attrs；不合规抛 StorageLayerError。"""
    attrs = dict(attrs or {})
    by_key = {d.key: d for d in defs}
    unknown = sorted(k for k in attrs if k not in by_key)
    if unknown:
        raise StorageLayerError(f"未定义的类别参数：{'、'.join(unknown)}")
    out: Dict[str, Any] = {}
    for d in defs:
        raw = attrs.get(d.key)
        if _blank(raw):
            if d.is_required:
                raise StorageLayerError(f"类别参数「{d.label}」必填")
            continue
        if d.value_type == "数值":
            if isinstance(raw, bool):
                raise StorageLayerError(f"类别参数「{d.label}」应为数值")
            try:
                val = float(raw)
            except (TypeError, ValueError):
                raise StorageLayerError(f"类别参数「{d.label}」应为数值，收到 {raw!r}")
            if val < 0:
                raise StorageLayerError(f"类别参数「{d.label}」不能为负")
            out[d.key] = int(val) if val.is_integer() else val
        elif d.value_type == "枚举":
            val = str(raw).strip()
            if d.enum_values and val not in d.enum_values:
                raise StorageLayerError(f"类别参数「{d.label}」取值 {val} 不在 {'/'.join(d.enum_values)} 中")
            out[d.key] = val
        elif d.value_type == "布尔":
            if isinstance(raw, bool):
                out[d.key] = raw
            elif str(raw).strip() in ("是", "true", "True", "1"):
                out[d.key] = True
            elif str(raw).strip() in ("否", "false", "False", "0"):
                out[d.key] = False
            else:
                raise StorageLayerError(f"类别参数「{d.label}」应为是/否")
        else:
            out[d.key] = str(raw).strip()
    return out


def _fmt_value(d: ParamDef, v: Any) -> str:
    if d.key == "capacity_gb" and isinstance(v, (int, float)):
        return f"{v / 1000:g}TB" if v >= 1000 else f"{v:g}GB"
    if isinstance(v, bool):
        return d.label if v else ""
    if isinstance(v, (int, float)) and d.unit:
        return f"{v:g}{d.unit}"
    return str(v)


def spec_name(part_class: Optional[str], attrs: Optional[Mapping[str, Any]], defs: Sequence[ParamDef]) -> Optional[str]:
    """规格件名称：按排序拼接规格依据参数值，再加类别名，避免同一规格两种写法。"""
    attrs = attrs or {}
    basis = [d for d in sorted(defs, key=lambda d: d.sort_order) if d.is_spec_basis]
    parts = [_fmt_value(d, attrs[d.key]) for d in basis if not _blank(attrs.get(d.key))]
    if not parts or len(parts) < len(basis):
        return None
    return " ".join(parts + [part_class or ""]).strip()


def spec_key(attrs: Optional[Mapping[str, Any]], defs: Sequence[ParamDef]) -> tuple:
    attrs = attrs or {}
    return tuple((d.key, attrs.get(d.key)) for d in sorted(defs, key=lambda d: d.sort_order) if d.is_spec_basis)


def _has_price(part) -> bool:
    return not _blank(getattr(part, "price_formula", None)) or getattr(part, "price_value", None) is not None


def validate_part(
    part,
    lookup: Callable[[str], Any],
    defs_by_class: Mapping[str, Sequence[ParamDef]],
) -> Dict[str, Any]:
    """校验单个部件的层级、归属与类别参数，返回规范化后的 attrs。"""
    pn = getattr(part, "pn", None) or "?"
    layer = (getattr(part, "layer", None) or "").strip()
    spec_pn = (getattr(part, "spec_pn", None) or "").strip()
    brand = (getattr(part, "brand", None) or "").strip()
    if layer not in LAYERS:
        raise StorageLayerError(f"部件 {pn} 层级必须是 {'/'.join(LAYERS)}")
    if layer == LAYER_SPEC:
        if spec_pn:
            raise StorageLayerError(f"规格件 {pn} 不能挂所属规格件")
        if brand:
            raise StorageLayerError(f"规格件 {pn} 不写品牌，品牌只在具体件/独有件")
    elif layer == LAYER_CONCRETE:
        if not spec_pn:
            raise StorageLayerError(f"具体件 {pn} 必须填写所属规格件 spec_pn")
        if spec_pn == pn:
            raise StorageLayerError(f"具体件 {pn} 不能挂自己")
        spec = lookup(spec_pn)
        if spec is None:
            raise StorageLayerError(f"具体件 {pn} 的所属规格件 {spec_pn} 不存在")
        if (getattr(spec, "layer", None) or "") != LAYER_SPEC:
            raise StorageLayerError(f"具体件 {pn} 的所属规格件 {spec_pn} 不是规格件")
        if (spec.part_class or "") != (getattr(part, "part_class", None) or ""):
            raise StorageLayerError(
                f"具体件 {pn}（{part.part_class}）与所属规格件 {spec_pn}（{spec.part_class}）类别不一致"
            )
    else:
        if spec_pn:
            raise StorageLayerError(f"独有件 {pn} 没有对应规格件，spec_pn 应为空")
        if not _has_price(part):
            raise StorageLayerError(f"独有件 {pn} 必须有新品价")
        if _blank(getattr(part, "price_source", None)):
            raise StorageLayerError(f"独有件 {pn} 必须注明新品价来源")
    defs = defs_by_class.get(getattr(part, "part_class", None) or "")
    if not defs:
        raise StorageLayerError(f"部件 {pn} 的类别「{part.part_class}」没有类别参数定义")
    try:
        return normalize_attrs(getattr(part, "attrs", None), defs)
    except StorageLayerError as exc:
        raise StorageLayerError(f"部件 {pn}：{exc}")


def check_template_bom_ref(pn: str, part) -> None:
    if part is None:
        raise StorageLayerError(f"模板 BOM 引用的部件 {pn} 不存在")
    if (getattr(part, "layer", None) or "") != LAYER_SPEC:
        raise StorageLayerError(f"模板 BOM 只能引用规格件，{pn} 是{part.layer or '未标注层级'}")


def check_device_bom_ref(pn: str, part) -> None:
    if part is None:
        raise StorageLayerError(f"型号 BOM 引用的部件 {pn} 不存在")
    if (getattr(part, "layer", None) or "") not in DEVICE_BOM_LAYERS:
        raise StorageLayerError(f"型号 BOM 只能引用具体件或独有件，{pn} 是{part.layer or '未标注层级'}")


def check_device_option_ref(pn: str, part) -> None:
    if part is None:
        raise StorageLayerError(f"配置器可选件 {pn} 不在部件库中")
    if (getattr(part, "layer", None) or "") not in DEVICE_BOM_LAYERS:
        raise StorageLayerError(f"配置器可选件只能是具体件或独有件，{pn} 是{part.layer or '未标注层级'}")


def check_evidence_ref(part, kind: str, evidence) -> None:
    """部件记录的价格证据必须存在、属于存储、对应本部件且价格类型一致。"""
    label = "新品价" if kind == "新品" else "备件价"
    if evidence is None:
        raise StorageLayerError(f"部件 {part.pn} 的{label}证据不存在")
    if evidence.domain != "存储" or evidence.pn != part.pn:
        raise StorageLayerError(f"部件 {part.pn} 的{label}证据 #{evidence.id} 不是该部件的存储证据")
    if evidence.price_kind != kind:
        raise StorageLayerError(f"部件 {part.pn} 的{label}证据 #{evidence.id} 是{evidence.price_kind}价")


# ---------------------------------------------------------------------------
# flush 前统一检查
# ---------------------------------------------------------------------------
def _guard_enabled(session: Session) -> bool:
    return not session.info.get("skip_storage_layer_guard")


def _collect(session: Session, cls) -> List[Any]:
    return [o for o in list(session.new) + list(session.dirty) if isinstance(o, cls)]


def check_session(session: Session) -> None:
    from app.models.pricing_catalog import PartPriceEvidence
    from app.models.storage_pricing import (
        StorageDeviceBom,
        StorageDeviceOption,
        StoragePricingBom,
        StoragePricingPart,
    )

    parts = _collect(session, StoragePricingPart)
    tpl_rows = _collect(session, StoragePricingBom)
    dev_rows = _collect(session, StorageDeviceBom)
    opt_rows = _collect(session, StorageDeviceOption)
    deleted_parts = [o for o in session.deleted if isinstance(o, StoragePricingPart)]
    if not (parts or tpl_rows or dev_rows or opt_rows or deleted_parts):
        return

    with session.no_autoflush:
        pending = {p.pn: p for p in parts if p.pn}
        deleted_pns = {p.pn for p in deleted_parts}
        cache: Dict[str, Any] = {}

        def lookup(pn: str):
            if pn in pending:
                return pending[pn]
            if pn in deleted_pns:
                return None
            if pn not in cache:
                cache[pn] = session.query(StoragePricingPart).filter(StoragePricingPart.pn == pn).first()
            return cache[pn]

        defs = load_param_defs(session)
        for p in parts:
            p.attrs = validate_part(p, lookup, defs)
            for kind, attr in (("新品", "price_evidence_id"), ("备件", "spare_evidence_id")):
                ev_id = getattr(p, attr, None)
                if ev_id is not None:
                    check_evidence_ref(p, kind, session.get(PartPriceEvidence, ev_id))

        for b in tpl_rows:
            check_template_bom_ref(b.pn, lookup(b.pn))
        for b in dev_rows:
            check_device_bom_ref(b.pn, lookup(b.pn))
        for o in opt_rows:
            check_device_option_ref(o.pn, lookup(o.pn))

        # 层级变动或删除后，既有引用仍须合规
        touched = [p.pn for p in parts if p.pn] + list(deleted_pns)
        if not touched:
            return
        for p in parts:
            if p.layer != LAYER_SPEC:
                child = session.query(StoragePricingPart.pn).filter(StoragePricingPart.spec_pn == p.pn).first()
                if child and child[0] not in pending:
                    raise StorageLayerError(f"{p.pn} 仍有具体件 {child[0]} 挂在其下，不能改为{p.layer}")
        for pn in deleted_pns:
            child = session.query(StoragePricingPart.pn).filter(StoragePricingPart.spec_pn == pn).first()
            if child and child[0] not in deleted_pns:
                raise StorageLayerError(f"规格件 {pn} 仍有具体件 {child[0]} 挂在其下，不能删除")
        deleted_tpl = {id(o) for o in session.deleted if isinstance(o, StoragePricingBom)}
        deleted_dev = {id(o) for o in session.deleted if isinstance(o, StorageDeviceBom)}
        for b in session.query(StoragePricingBom).filter(StoragePricingBom.pn.in_(touched)).all():
            if id(b) not in deleted_tpl:
                check_template_bom_ref(b.pn, lookup(b.pn))
        for b in session.query(StorageDeviceBom).filter(StorageDeviceBom.pn.in_(touched)).all():
            if id(b) not in deleted_dev:
                check_device_bom_ref(b.pn, lookup(b.pn))
        deleted_opt = {id(o) for o in session.deleted if isinstance(o, StorageDeviceOption)}
        for o in session.query(StorageDeviceOption).filter(StorageDeviceOption.pn.in_(touched)).all():
            if id(o) not in deleted_opt:
                check_device_option_ref(o.pn, lookup(o.pn))


@event.listens_for(Session, "before_flush")
def _storage_layer_before_flush(session: Session, flush_context, instances) -> None:
    if _guard_enabled(session):
        check_session(session)


def iter_layer_errors(
    parts: Iterable[Any],
    template_boms: Iterable[Any],
    device_boms: Iterable[Any],
    defs_by_class: Mapping[str, Sequence[ParamDef]],
    device_options: Iterable[Any] = (),
) -> List[str]:
    """全库体检：返回所有违规描述（不抛异常），供脚本预览与验收。"""
    by_pn = {p.pn: p for p in parts}
    errors: List[str] = []
    for p in by_pn.values():
        try:
            validate_part(p, by_pn.get, defs_by_class)
        except StorageLayerError as exc:
            errors.append(str(exc))
    for b in template_boms:
        try:
            check_template_bom_ref(b.pn, by_pn.get(b.pn))
        except StorageLayerError as exc:
            errors.append(f"模板 {b.template_id}：{exc}")
    for b in device_boms:
        try:
            check_device_bom_ref(b.pn, by_pn.get(b.pn))
        except StorageLayerError as exc:
            errors.append(f"型号 {b.standard_id}：{exc}")
    for o in device_options:
        try:
            check_device_option_ref(o.pn, by_pn.get(o.pn))
        except StorageLayerError as exc:
            errors.append(f"型号 {o.standard_id}：{exc}")
    return errors
