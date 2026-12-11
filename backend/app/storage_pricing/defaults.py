"""存储推算规则的系统参数、分组标题行与存量整理。"""
from __future__ import annotations

from typing import Any, Dict, Optional, Set

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import engine
from app.models.storage_pricing import StoragePricingParam
from app.pricing_formula import DEFAULT_SYSTEM_PARAMS, validate_formula, FormulaError

# 原先误放在「阵列底座」分组下的软件许可，整理到独立分组（不改单价）
LICENSE_PARAM_NAMES = ("P_STO_SW_HIGH", "P_STO_SW_ENT", "P_STO_SW_AFA_ENT")
LICENSE_SECTION = "软件许可"


_SCHEMA_VERIFIED = False


def ensure_storage_schema() -> None:
    """补 is_section 列，并把参数名改为可空（分组标题行没有名称）。仅在缺失时执行 DDL，避免与活跃事务死锁。"""
    global _SCHEMA_VERIFIED
    if _SCHEMA_VERIFIED:
        return
    with engine.connect() as conn:
        row = conn.execute(text(
            "SELECT is_nullable FROM information_schema.columns "
            "WHERE table_name = 'storage_pricing_param' AND column_name = 'is_section'"
        )).first()
        name_row = conn.execute(text(
            "SELECT is_nullable FROM information_schema.columns "
            "WHERE table_name = 'storage_pricing_param' AND column_name = 'name'"
        )).first()
        if row is not None and (name_row is None or name_row[0] == "YES"):
            _SCHEMA_VERIFIED = True
            return
    with engine.begin() as conn:
        conn.execute(text(
            "ALTER TABLE storage_pricing_param "
            "ADD COLUMN IF NOT EXISTS is_section BOOLEAN NOT NULL DEFAULT FALSE"
        ))
        conn.execute(text(
            "ALTER TABLE storage_pricing_param ALTER COLUMN name DROP NOT NULL"
        ))
    _SCHEMA_VERIFIED = True


def _has_section_row(db: Session, label: str) -> bool:
    return db.query(StoragePricingParam).filter(
        StoragePricingParam.is_section.is_(True),
        StoragePricingParam.label == label,
    ).first() is not None


def _next_sort(db: Session) -> int:
    last = db.query(StoragePricingParam).order_by(StoragePricingParam.sort_order.desc()).first()
    return (last.sort_order if last and last.sort_order is not None else 0) + 1


def ensure_storage_defaults(db: Session) -> Dict[str, int]:
    """补齐 CONV_*/DEV_*/CALIBRATED、分组标题行，并整理软件许可分组。不改现有单价。"""
    stats = {"params_added": 0, "sections_added": 0, "license_regrouped": 0}
    for p in db.query(StoragePricingParam).filter(StoragePricingParam.name.in_(LICENSE_PARAM_NAMES)).all():
        if p.section == "阵列底座":
            p.section = LICENSE_SECTION
            stats["license_regrouped"] += 1

    present: Set[str] = {n for (n,) in db.query(StoragePricingParam.name).all() if n}
    order = _next_sort(db)
    for section, name, label, value, note in DEFAULT_SYSTEM_PARAMS:
        if name in present:
            continue
        if not _has_section_row(db, section):
            db.add(StoragePricingParam(sort_order=order, is_section=True, label=section, section=section))
            db.flush()
            order += 1
            stats["sections_added"] += 1
        db.add(StoragePricingParam(
            sort_order=order, is_section=False, section=section,
            name=name, label=label, value=value, note=note,
        ))
        order += 1
        stats["params_added"] += 1
        present.add(name)

    # 为已有分组补标题行（与同组首条相同 sort_order，列表按 is_section DESC 排在前面）
    sections = [
        s for (s,) in db.query(StoragePricingParam.section)
        .filter(StoragePricingParam.is_section.is_(False), StoragePricingParam.section.isnot(None))
        .distinct().all()
        if s
    ]
    for section in sections:
        if _has_section_row(db, section):
            continue
        first = (
            db.query(StoragePricingParam)
            .filter(StoragePricingParam.is_section.is_(False), StoragePricingParam.section == section)
            .order_by(StoragePricingParam.sort_order, StoragePricingParam.id)
            .first()
        )
        sort_order = first.sort_order if first else _next_sort(db)
        db.add(StoragePricingParam(sort_order=sort_order, is_section=True, label=section, section=section))
        stats["sections_added"] += 1
    if any(stats.values()):
        db.flush()

    # 补齐档位/代数拆分模板（只插入缺失项，不改既有 P_STO_*，不改挂设备）
    from app.storage_pricing.layers import ensure_class_params
    stats["class_params_added"] = ensure_class_params(db)

    from app.storage_pricing.tier_templates import ensure_tier_templates
    tier_stats = ensure_tier_templates(db)
    for key, val in tier_stats.items():
        stats[f"tier_{key}"] = val
    return stats


def assert_param_mutable(ctx, name: Optional[str], action: str = "删除") -> None:
    """仍被引用的参数不能改名或删除。"""
    if not name:
        return
    used = ctx.name_usage().get(name.upper(), 0)
    if used:
        raise ValueError(f"{name} 仍被 {used} 条公式引用，不能{action}")


def validate_param_formula(ctx, formula: Optional[str], self_name: Optional[str] = None) -> None:
    if not formula:
        return
    known = set(ctx.known_names())
    if self_name:
        known.add(self_name.upper())
    validate_formula(formula, known, self_name)
    # 再走一遍求值，把循环引用和除零暴露出来
    from types import SimpleNamespace
    from app.pricing_formula import SymbolTable

    table = SymbolTable()
    for p in ctx.param_rows:
        if getattr(p, "is_section", False) or not p.name:
            continue
        if self_name and p.name.upper() == self_name.upper():
            table.add_param(SimpleNamespace(
                name=p.name, formula=formula, value=None, is_section=False,
            ))
        else:
            table.add_param(p)
    if self_name and self_name.upper() not in table._symbols:
        table.add_param(SimpleNamespace(name=self_name, formula=formula, value=None, is_section=False))
    try:
        if self_name:
            table.symbol(self_name)
        else:
            table.eval_cell(formula, None)
    except FormulaError:
        raise
