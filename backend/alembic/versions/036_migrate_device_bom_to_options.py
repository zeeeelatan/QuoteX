"""把现有型号 BOM（storage_device_bom）迁成配置器默认选中项（D-069 第一步）。

标配数量 = qty，上限 = full_qty（空则 = qty）；按部件类别归入选项组，单选 / 数量取自组字典。
只迁还没有可选件的型号，可重跑。storage_device_bom 原样保留，作为只读旧数据。

Revision ID: 036
Revises: 035
Create Date: 2026-12-11
"""
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from alembic import op
import sqlalchemy as sa


revision = "036"
down_revision = "035"
branch_labels = None
depends_on = None

FALLBACK_GROUP = "其他"


def group_of(part_class: Optional[str], groups: Sequence[Tuple[str, str, Sequence[str]]]) -> Tuple[str, str]:
    """部件类别 -> (组名, 单选/数量)；未列入任何组的归「其他」。"""
    fallback = None
    for name, stype, classes in groups:
        if part_class and part_class in (classes or []):
            return name, stype
        if name == FALLBACK_GROUP:
            fallback = (name, stype)
    return fallback or (FALLBACK_GROUP, "数量")


def plan_options(
    bom_rows: Iterable[Mapping[str, Any]],
    part_class_by_pn: Mapping[str, Optional[str]],
    groups: Sequence[Tuple[str, str, Sequence[str]]],
    skip_standard_ids: Iterable[str] = (),
) -> List[Dict[str, Any]]:
    """把型号 BOM 行换算为可选件行（全部为默认选中项），保持原排序与备注。"""
    skip = set(skip_standard_ids)
    out: List[Dict[str, Any]] = []
    for r in bom_rows:
        if r["standard_id"] in skip:
            continue
        name, stype = group_of(part_class_by_pn.get(r["pn"]), groups)
        qty = float(r["qty"] or 0.0)
        full = r.get("full_qty")
        out.append({
            "standard_id": r["standard_id"],
            "option_group": name,
            "select_type": stype,
            "pn": r["pn"],
            "is_default": True,
            "default_qty": qty,
            "max_qty": float(full) if full is not None else qty,
            "sort_order": int(r.get("sort_order") or 0),
            "note": r.get("note"),
        })
    return out


def upgrade() -> None:
    conn = op.get_bind()
    groups = [
        (g.name, g.select_type, list(g.part_classes or []))
        for g in conn.execute(sa.text(
            "SELECT name, select_type, part_classes FROM device_option_group WHERE domain = '存储' ORDER BY sort_order, id"
        ))
    ]
    part_class_by_pn = {r.pn: r.part_class for r in conn.execute(sa.text("SELECT pn, part_class FROM storage_pricing_part"))}
    done = {r.standard_id for r in conn.execute(sa.text("SELECT DISTINCT standard_id FROM storage_device_option"))}
    bom_rows = [
        dict(r._mapping)
        for r in conn.execute(sa.text(
            "SELECT standard_id, pn, qty, full_qty, sort_order, note FROM storage_device_bom ORDER BY standard_id, sort_order, id"
        ))
    ]
    rows = plan_options(bom_rows, part_class_by_pn, groups, done)
    if rows:
        conn.execute(
            sa.text(
                "INSERT INTO storage_device_option "
                "(standard_id, option_group, select_type, pn, is_default, default_qty, max_qty, sort_order, note) "
                "VALUES (:standard_id, :option_group, :select_type, :pn, :is_default, :default_qty, :max_qty, :sort_order, :note)"
            ),
            rows,
        )


def downgrade() -> None:
    op.execute("DELETE FROM storage_device_option")
