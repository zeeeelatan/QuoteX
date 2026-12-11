"""存储型号配置器（D-069）：选项组字典与可选件保存校验。

- 单选组：同组恰好一个默认选中项；其他选项只显示相对默认项的差价，不计入标配 / 满配。
- 数量组：默认选中项按标配数量计标配、按上限计满配；标配数量可为 0（只在满配出现）。
- 可选件只能是具体件或独有件（沿用 D-068），违规保存时直接拒绝。
"""
from __future__ import annotations

from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

from sqlalchemy.orm import Session

from app.storage_pricing.layers import StorageLayerError, check_device_option_ref

DOMAIN_STORAGE = "存储"
SELECT_SINGLE = "单选"
SELECT_QTY = "数量"
SELECT_TYPES = (SELECT_SINGLE, SELECT_QTY)

# (组名, 单选/数量, 默认归入的部件类别, 说明)；与迁移 035 的种子一致
STORAGE_OPTION_GROUPS: List[tuple] = [
    ("底座", SELECT_SINGLE, ["控制框", "控制器底座", "引擎机框", "NAS机箱", "SAN交换机", "IB交换机", "集群交换",
                            "磁带库体", "备份底座", "分布式底座", "视频存储", "光盘存储", "存储网关"], "机框 / 机箱 / 整机底座"),
    ("控制器", SELECT_SINGLE, ["控制器模块"], "控制器型号，数量为该型号控制器个数"),
    ("缓存", SELECT_QTY, ["缓存"], None),
    ("硬盘", SELECT_QTY, ["硬盘"], None),
    ("主机接口卡", SELECT_QTY, ["主机接口卡"], None),
    ("光模块", SELECT_QTY, ["光模块"], None),
    ("扩展柜", SELECT_QTY, ["扩展柜底座"], None),
    ("磁带驱动", SELECT_QTY, ["磁带驱动"], None),
    ("电源", SELECT_SINGLE, [], None),
    ("导轨", SELECT_SINGLE, [], None),
    ("软件许可", SELECT_QTY, ["软件许可", "端口许可"], None),
    ("其他", SELECT_QTY, ["备份组件"], "未归入其他组的部件"),
]


def default_option_groups() -> List[Any]:
    from app.models.pricing_catalog import DeviceOptionGroup

    return [
        DeviceOptionGroup(domain=DOMAIN_STORAGE, name=n, select_type=t, part_classes=list(c), sort_order=i * 10, note=note)
        for i, (n, t, c, note) in enumerate(STORAGE_OPTION_GROUPS, start=1)
    ]


def load_option_groups(db: Session, domain: str = DOMAIN_STORAGE) -> List[Any]:
    from app.models.pricing_catalog import DeviceOptionGroup

    return (
        db.query(DeviceOptionGroup)
        .filter(DeviceOptionGroup.domain == domain)
        .order_by(DeviceOptionGroup.sort_order, DeviceOptionGroup.id)
        .all()
    )


def group_for_class(part_class: Optional[str], groups: Sequence[Any]) -> Optional[Any]:
    """按字典把部件类别归到选项组；没有对应组时归「其他」。"""
    fallback = None
    for g in groups:
        if part_class and part_class in (g.part_classes or []):
            return g
        if g.name == "其他":
            fallback = g
    return fallback


def _num(v: Any, label: str, pn: str) -> float:
    try:
        val = float(v)
    except (TypeError, ValueError):
        raise StorageLayerError(f"可选件 {pn} 的{label}应为数值")
    if val < 0:
        raise StorageLayerError(f"可选件 {pn} 的{label}不能为负")
    return val


def validate_option_rows(
    rows: Sequence[Mapping[str, Any]],
    groups: Sequence[Any],
    lookup: Callable[[str], Any],
) -> List[Dict[str, Any]]:
    """校验并规范化一个型号的全部可选件，违规抛 StorageLayerError；返回可直接落库的行。"""
    by_name = {g.name: g for g in groups}
    out: List[Dict[str, Any]] = []
    seen = set()
    for idx, r in enumerate(rows, start=1):
        pn = (r.get("pn") or "").strip()
        if not pn:
            raise StorageLayerError(f"第 {idx} 行可选件未选择部件")
        gname = (r.get("option_group") or "").strip()
        group = by_name.get(gname)
        if group is None:
            raise StorageLayerError(f"可选件 {pn} 的选项组「{gname}」不在选项组字典中")
        stype = (r.get("select_type") or group.select_type or "").strip()
        if stype != group.select_type:
            raise StorageLayerError(f"选项组「{gname}」是{group.select_type}组，可选件 {pn} 不能标为{stype}")
        check_device_option_ref(pn, lookup(pn))
        if (gname, pn) in seen:
            raise StorageLayerError(f"选项组「{gname}」里重复出现 {pn}")
        seen.add((gname, pn))
        qty = _num(r.get("default_qty", 0) or 0, "标配数量", pn)
        raw_max = r.get("max_qty")
        max_qty = qty if raw_max is None or raw_max == "" else _num(raw_max, "上限", pn)
        if max_qty < qty:
            raise StorageLayerError(f"可选件 {pn} 的上限 {max_qty:g} 小于标配数量 {qty:g}")
        out.append({
            "option_group": gname,
            "select_type": stype,
            "pn": pn,
            "is_default": bool(r.get("is_default")),
            "default_qty": qty,
            "max_qty": max_qty,
            "sort_order": int(r.get("sort_order") or idx),
            "note": (r.get("note") or "").strip() or None,
        })

    if out and not any(o["is_default"] for o in out):
        raise StorageLayerError("配置器至少需要 1 个默认选中项")
    for gname in {o["option_group"] for o in out}:
        group = by_name[gname]
        if group.select_type != SELECT_SINGLE:
            continue
        defaults = [o for o in out if o["option_group"] == gname and o["is_default"]]
        if len(defaults) != 1:
            raise StorageLayerError(f"单选组「{gname}」必须恰好有 1 个默认选中项，当前 {len(defaults)} 个")
    return out
