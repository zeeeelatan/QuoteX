"""存储 Dell 价只落 Dell 自有件：试算预览（事务内改会话后回滚，不写库）。

落法（D-068）：
1. 共用规格件 STO-CTL-MOD-HYB-E* / STO-FRM-HYB-E* 恢复写 Dell 价之前的 =P_STO_* 公式。
2. Dell 含税配置器价只挂在具体件 403-BCPD、DELL-FRM-ME5012、DELL-FRM-ME5024。
3. ME5 在售与 ME4012/ME4024 走型号配置器默认项（具体件），不改模板、不用逐行调整；
   ME4 保留 generation_coef=0.7416。更老 MD3/PS4/SCv 仍走模板，随共用规格件回原价。

  cd backend && python -m scripts.dell_storage_own_parts_trial_20261213
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

BACKEND = Path(__file__).resolve().parents[1]
ROOT = BACKEND.parent
sys.path.insert(0, str(BACKEND))

from openpyxl import Workbook  # noqa: E402
from openpyxl.styles import Alignment, Font, PatternFill  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models.storage_pricing import (  # noqa: E402
    StorageDevice,
    StorageDeviceOption,
    StoragePricingPart,
)
from app.storage_pricing.engine import load_storage_context  # noqa: E402

TODAY = date.today().strftime("%Y%m%d")
OUT = ROOT / "outputs" / f"存储Dell价只落Dell自有件_试算_{TODAY}.xlsx"
VAT = 1.13
DELL_COEF = 1.15
CTL_TAX = 31914.58  # ME5212 默认配置器拆出含税
FRM_TAX = 28574.74
GEN_COEF = 0.7416
DELL_MFR = "戴尔&易安信/DELL&EMC"

# 写 Dell 价之前（before_writeback_150438.dump）的规格件公式
RESTORE_SPECS: Dict[str, Dict[str, Any]] = {
    "STO-CTL-MOD-HYB-E": {
        "price_formula": "=P_STO_CTL_MOD_HYB_E", "price_value": None,
        "price_nature": "行业基准", "price_source": "单控模块(可调1/2控)",
        "price_date": "2026-11-27", "price_evidence_id": None,
        "remark": "恢复写 Dell 价之前：=P_STO_CTL_MOD_HYB_E（参数 20000）",
    },
    "STO-CTL-MOD-HYB-E-S3": {
        "price_formula": "=P_STO_CTL_MOD_HYB_E_S3", "price_value": None,
        "price_nature": "推算待校准", "price_source": "E2800 级入门 SAS-3 控制器，公式引用入门控制器×1.5",
        "price_date": None, "price_evidence_id": None,
        "remark": "恢复写 Dell 价之前：=P_STO_CTL_MOD_HYB_E_S3",
    },
    "STO-CTL-MOD-HYB-E-S2": {
        "price_formula": "=P_STO_CTL_MOD_HYB_E", "price_value": None,
        "price_nature": "行业基准", "price_source": "拆细自 STO-CTL-MOD-HYB-E，沿用其单价公式",
        "price_date": "2026-11-27", "price_evidence_id": None,
        "remark": "恢复写 Dell 价之前：=P_STO_CTL_MOD_HYB_E（D-068 拆细）",
    },
    "STO-CTL-MOD-HYB-E-G2": {
        "price_formula": "=P_STO_CTL_MOD_HYB_E_G2", "price_value": None,
        "price_nature": "推算待校准", "price_source": "E2700 级入门后继控制器，公式引用入门控制器×1.3",
        "price_date": None, "price_evidence_id": None,
        "remark": "恢复写 Dell 价之前：=P_STO_CTL_MOD_HYB_E_G2",
    },
    "STO-FRM-HYB-E": {
        "price_formula": "=P_STO_FRM_HYB_E", "price_value": None,
        "price_nature": "行业基准", "price_source": "含机箱背板双电源BBU(不含控制器)",
        "price_date": "2026-11-27", "price_evidence_id": None,
        "remark": "恢复写 Dell 价之前：=P_STO_FRM_HYB_E（参数 15000）",
    },
    "STO-FRM-HYB-E-S3": {
        "price_formula": "=P_STO_FRM_HYB_E_S3", "price_value": None,
        "price_nature": "推算待校准", "price_source": "入门 2U SAS-3 盘框，公式引用入门混合框×1.1",
        "price_date": None, "price_evidence_id": None,
        "remark": "恢复写 Dell 价之前：=P_STO_FRM_HYB_E_S3",
    },
    "STO-FRM-HYB-E-S2": {
        "price_formula": "=P_STO_FRM_HYB_E", "price_value": None,
        "price_nature": "行业基准", "price_source": "拆细自 STO-FRM-HYB-E，沿用其单价公式",
        "price_date": "2026-11-27", "price_evidence_id": None,
        "remark": "恢复写 Dell 价之前：=P_STO_FRM_HYB_E（D-068 拆细）",
    },
}

# 写 Dell 价之前的 Dell 具体件（dump）
RESTORE_DELL_BEFORE: Dict[str, Dict[str, Any]] = {
    "403-BCPD": {
        "price_formula": None, "price_value": None, "price_nature": None,
        "price_source": None, "price_date": None, "price_evidence_id": None,
        "apply_brand_coef": True,
        "remark": "D-069 新建。原厂 PN 即 Dell SKU 403-BCPD。本步不定价。",
    },
    "DELL-FRM-ME5012": {
        "price_formula": "=P_DELL_FRM_ME5012", "price_value": None,
        "price_nature": "C级目录价折算",
        "price_source": "C级GPL(210-BBII) https://itprice.com/dell/210-bbii.html",
        "price_date": "2026-11-28", "price_evidence_id": None,
        "apply_brand_coef": False,
        "remark": "itprice GPL $2,888.30×8.023×P_STO_CONV_LIST；2U12空框，控制器403-BCPF另计",
    },
    "DELL-FRM-ME5024": {
        "price_formula": "=P_DELL_FRM_ME5024", "price_value": None,
        "price_nature": "C级目录价折算",
        "price_source": "C级GPL(210-BBOO) https://itprice.com/dell/210-bboo.html",
        "price_date": "2026-11-28", "price_evidence_id": None,
        "apply_brand_coef": False,
        "remark": "itprice GPL $4,167.80×8.023×P_STO_CONV_LIST；2U24空框，控制器403-BCPF另计",
    },
}

# Dell 自有件挂配置器含税价；机框也 apply_brand_coef，便于 ME4 generation_coef 同时乘控+框
DELL_OWN_PRICES: Dict[str, Dict[str, Any]] = {
    "403-BCPD": {
        "price_formula": f"={CTL_TAX}/{DELL_COEF}", "price_value": None,
        "apply_brand_coef": True, "price_nature": "A级官网实价",
        "price_source": "Dell.com en-us ME5212 默认配置器 promo_me5212_1 拆出含税（证据 #9107）",
        "price_date": "2026-12-11", "price_evidence_id": 9107,
        "remark": f"Dell 自有件：含税 {CTL_TAX}，公式除以品牌系数 {DELL_COEF}。",
    },
    "DELL-FRM-ME5012": {
        "price_formula": f"={FRM_TAX}/{DELL_COEF}", "price_value": None,
        "apply_brand_coef": True, "price_nature": "A级官网实价",
        "price_source": "Dell.com en-us ME5212 默认配置器 promo_me5212_1 拆出含税（证据 #9108）",
        "price_date": "2026-12-11", "price_evidence_id": 9108,
        "remark": (
            f"Dell 自有件：含税 {FRM_TAX}。改为乘品牌系数（公式 /{DELL_COEF}），"
            "与 403-BCPD 同构，使 ME4 generation_coef 同时作用于控+框。"
        ),
    },
    "DELL-FRM-ME5024": {
        "price_formula": f"={FRM_TAX}/{DELL_COEF}", "price_value": None,
        "apply_brand_coef": True, "price_nature": "A级官网实价",
        "price_source": "暂用 ME5212 默认配置器拆机框含税（同 DELL-FRM-ME5012；24 盘框待独立证据）",
        "price_date": "2026-12-11", "price_evidence_id": None,
        "remark": (
            f"Dell 自有件试算：24 盘框暂与 12 盘框同价 {FRM_TAX}（与此前写到共用规格件口径一致）。"
            "待 ME5024/ME5224 默认配置器证据后再拆；写库时再挂本 PN 证据行。"
        ),
    },
}

ME5_LIVE = ("ME5012", "ME5024", "ME5212", "ME5224")
ME4_GEN = {"ME4012": "ME5012", "ME4024": "ME5024"}
# 更老线：只恢复共用规格，不建配置器
OLD_LINES_PREFIX = ("MD3", "PS4", "SCv")

FONT = Font(name="Arial", size=10)
FONT_H = Font(name="Arial", size=12, bold=True)
FILL_H = PatternFill("solid", fgColor="DDE6F0")
FILL_NOTE = PatternFill("solid", fgColor="FFF2CC")
WRAP = Alignment(wrap_text=True, vertical="top")


def style_header(ws, ncol: int) -> None:
    for c in range(1, ncol + 1):
        cell = ws.cell(1, c)
        cell.font = Font(name="Arial", size=10, bold=True)
        cell.fill = FILL_H
        cell.alignment = WRAP
    ws.freeze_panes = "A2"


def is_dell(mfr: Optional[str]) -> bool:
    return bool(mfr) and ("dell" in mfr.lower() or "戴尔" in mfr or "emc" in mfr.lower())


def is_old_dell_line(model: str) -> bool:
    return model.startswith(OLD_LINES_PREFIX) or model.startswith("PS4") or model.startswith("SCv")


def compute_all(db: Session) -> Dict[int, Dict[str, Any]]:
    ctx = load_storage_context(db)
    out = {}
    devices = (
        db.query(StorageDevice)
        .filter(StorageDevice.is_archived.is_(False))
        .order_by(StorageDevice.id)
        .all()
    )
    for d in devices:
        r = ctx.compute_device(d)
        std = r.get("standard_price")
        if std is None:
            std = r.get("standard_exact")
        full = r.get("full_price")
        if full is None:
            full = r.get("full_exact")
        out[d.id] = {
            "std": std, "full": full,
            "status": r.get("price_status"),
            "source": r.get("price_source"),
            "bom_complete": r.get("bom_complete"),
            "error": r.get("formula_error"),
        }
    return out


def apply_part_fields(part: StoragePricingPart, fields: Dict[str, Any]) -> None:
    for k, v in fields.items():
        setattr(part, k, v)


def restore_shared_specs(db: Session) -> List[str]:
    touched = []
    for pn, fields in RESTORE_SPECS.items():
        part = db.query(StoragePricingPart).filter(StoragePricingPart.pn == pn).one()
        apply_part_fields(part, fields)
        touched.append(pn)
    db.flush()
    return touched


def apply_dell_own_prices(db: Session) -> List[str]:
    touched = []
    for pn, fields in DELL_OWN_PRICES.items():
        part = db.query(StoragePricingPart).filter(StoragePricingPart.pn == pn).one()
        apply_part_fields(part, fields)
        touched.append(pn)
    db.flush()
    return touched


def restore_dell_before(db: Session) -> List[str]:
    touched = []
    for pn, fields in RESTORE_DELL_BEFORE.items():
        part = db.query(StoragePricingPart).filter(StoragePricingPart.pn == pn).one()
        apply_part_fields(part, fields)
        touched.append(pn)
    db.flush()
    return touched


def _upsert_default_option(
    db: Session, standard_id: str, group: str, select_type: str, pn: str,
    default_qty: float, max_qty: float, sort_order: int, note: str,
) -> None:
    # 同组其他默认项关掉，保证单选组只有一个默认
    if select_type == "单选":
        for o in db.query(StorageDeviceOption).filter(
            StorageDeviceOption.standard_id == standard_id,
            StorageDeviceOption.option_group == group,
            StorageDeviceOption.is_default.is_(True),
        ).all():
            if o.pn != pn:
                o.is_default = False
    row = (
        db.query(StorageDeviceOption)
        .filter(
            StorageDeviceOption.standard_id == standard_id,
            StorageDeviceOption.option_group == group,
            StorageDeviceOption.pn == pn,
        )
        .one_or_none()
    )
    if row is None:
        db.add(StorageDeviceOption(
            standard_id=standard_id, option_group=group, select_type=select_type,
            pn=pn, is_default=True, default_qty=default_qty, max_qty=max_qty,
            sort_order=sort_order, note=note,
        ))
    else:
        row.select_type = select_type
        row.is_default = True
        row.default_qty = default_qty
        row.max_qty = max_qty
        row.sort_order = sort_order
        row.note = note


def _clone_disk_options(db: Session, src_sid: str, dst_sid: str, max_drives: float) -> int:
    """从源型号复制硬盘组；按目标盘位改默认/上限数量。已有同 PN 则更新数量。"""
    src = (
        db.query(StorageDeviceOption)
        .filter(
            StorageDeviceOption.standard_id == src_sid,
            StorageDeviceOption.option_group == "硬盘",
        )
        .order_by(StorageDeviceOption.sort_order, StorageDeviceOption.id)
        .all()
    )
    if not src:
        return 0
    cap = float(max_drives or 12)
    std = float(int(round(cap / 2)))
    n = 0
    for o in src:
        row = (
            db.query(StorageDeviceOption)
            .filter(
                StorageDeviceOption.standard_id == dst_sid,
                StorageDeviceOption.option_group == "硬盘",
                StorageDeviceOption.pn == o.pn,
            )
            .one_or_none()
        )
        dq = std if o.is_default else 0.0
        mq = cap
        if row is None:
            db.add(StorageDeviceOption(
                standard_id=dst_sid, option_group="硬盘", select_type="数量",
                pn=o.pn, is_default=o.is_default, default_qty=dq, max_qty=mq,
                sort_order=o.sort_order,
                note="试算：自 ME5 同源型号复制硬盘选项",
            ))
        else:
            row.is_default = o.is_default
            row.default_qty = dq if o.is_default else row.default_qty
            row.max_qty = mq
        n += 1
    return n


def apply_me_configurators(db: Session) -> Dict[str, Any]:
    """给 ME5/ME4 配齐配置器默认控+框（具体件），ME4 写代际系数。"""
    devices = {
        d.model: d
        for d in db.query(StorageDevice).filter(StorageDevice.model.in_(list(ME5_LIVE) + list(ME4_GEN))).all()
    }
    stats: Dict[str, Any] = {"models": {}, "missing": []}

    def frm_pn(model: str) -> str:
        return "DELL-FRM-ME5012" if model.endswith("12") else "DELL-FRM-ME5024"

    # 硬盘模板源
    src_12 = devices.get("ME5012")
    src_24 = devices.get("ME5024")

    for model in list(ME5_LIVE) + list(ME4_GEN):
        d = devices.get(model)
        if d is None:
            stats["missing"].append(model)
            continue
        ctl_qty = 2.0
        max_drv = float(d.max_drives or (12 if model.endswith("12") else 24))
        std_drv = float(int(round(max_drv / 2)))
        note = "试算：Dell 价只落自有件，配置器默认控/框"
        _upsert_default_option(
            db, d.standard_id, "控制器", "单选", "403-BCPD",
            ctl_qty, ctl_qty, 10, note,
        )
        _upsert_default_option(
            db, d.standard_id, "底座", "单选", frm_pn(model),
            1.0, 1.0, 20, note,
        )
        # 硬盘：已有则保留；没有则从同源 ME5012/ME5024 复制
        has_disk = (
            db.query(StorageDeviceOption)
            .filter(
                StorageDeviceOption.standard_id == d.standard_id,
                StorageDeviceOption.option_group == "硬盘",
                StorageDeviceOption.is_default.is_(True),
            )
            .count()
        )
        cloned = 0
        if not has_disk:
            src = src_12 if model.endswith("12") else src_24
            if src is not None and src.standard_id != d.standard_id:
                cloned = _clone_disk_options(db, src.standard_id, d.standard_id, max_drv)
            if not cloned:
                # 兜底：若源也没有，不造假盘；配置器仍可仅控+框计价（与现 ME5012 结构一致需有盘）
                pass
        else:
            # 已有默认盘：把满配对齐到本机盘位
            for o in db.query(StorageDeviceOption).filter(
                StorageDeviceOption.standard_id == d.standard_id,
                StorageDeviceOption.option_group == "硬盘",
                StorageDeviceOption.is_default.is_(True),
            ).all():
                o.max_qty = max_drv
                if o.default_qty and o.default_qty > max_drv:
                    o.default_qty = std_drv

        if model in ME4_GEN:
            d.generation_coef = GEN_COEF
            d.generation_basis = (
                f"停产型号，与在售 {ME4_GEN[model]} 共用 Dell 自有控/框。"
                f"代际系数 {GEN_COEF} 乘在 apply_brand_coef 的控+框上。"
            )
        else:
            # ME5 在售不乘代际
            if d.generation_coef is not None and model in ME5_LIVE:
                d.generation_coef = None
                d.generation_basis = None

        d.bom_complete = True
        stats["models"][model] = {
            "standard_id": d.standard_id,
            "frm": frm_pn(model),
            "ctl": "403-BCPD",
            "max_drives": max_drv,
            "cloned_disks": cloned,
            "had_disk_default": bool(has_disk),
            "generation_coef": d.generation_coef,
        }
    db.flush()
    return stats


def clear_me4_gen_for_before(db: Session) -> int:
    n = 0
    for d in db.query(StorageDevice).filter(StorageDevice.model.in_(list(ME4_GEN))).all():
        d.generation_coef = None
        d.generation_basis = None
        n += 1
    db.flush()
    return n


def brand_bucket(mfr: Optional[str]) -> str:
    return "Dell" if is_dell(mfr) else "其他品牌"


def write_workbook(
    devices: List[StorageDevice],
    current: Dict[int, Dict[str, Any]],
    proposed: Dict[int, Dict[str, Any]],
    before: Dict[int, Dict[str, Any]],
    meta: Dict[str, Any],
) -> Path:
    wb = Workbook()

    # 口径
    ws = wb.active
    ws.title = "口径与落法"
    lines = [
        "存储 Dell 价只落 Dell 自有件 — 试算预览（未写库）",
        f"日期 {TODAY}；库 device_inventory_ai_quote_test；备份 pilot/Dell价格基准_20261213/before_dell_own_parts_*.dump",
        "",
        "【落法理由】D-068：模板只能引用规格件，型号配置器只能引用具体件/独有件，逐行调整已停用。",
        "因此不能把 Dell 价写在共用规格件上，也不能用调整表把模板里的 STO-* 换成 Dell 件。",
        "最干净做法：共用规格件恢复 =P_STO_*；Dell ME4/ME5 用配置器默认具体件 403-BCPD + DELL-FRM-ME5012/ME5024；",
        "更老 MD3xxx / EqualLogic PS4xxx / Storage Center SCv 继续走模板，随共用规格回原价，不乘代际系数。",
        "",
        f"Dell 含税锚点：控制器 {CTL_TAX}、机框 {FRM_TAX}（ME5212 promo_me5212_1；证据 #9107/#9108）。",
        f"ME4012/ME4024 generation_coef={GEN_COEF}；机框改为 apply_brand_coef=True（公式 /{DELL_COEF}），与控同构以便代际系数同时作用。",
        "DELL-FRM-ME5024 试算暂与 ME5012 同价（与此前写共用规格件时一致）；24 盘框待独立配置器证据。",
        "ME5012/ME5024 已有配置器：默认控制器由 DELL-CTL-ME5-10G-PAIR-CTL 改为 403-BCPD。",
        "ME5212/ME5224/ME4012/ME4024：补配置器默认控+框，硬盘从同源 ME5012/ME5024 复制（若原先没有）。",
        "",
        "列说明：",
        "- 相对当前库：proposed − current（当前库已含写到共用规格件的 Dell 价）",
        "- 相对写 Dell 价之前：proposed − before（before = 共用规格恢复 + Dell 具体件回 GPL/未定价 + 清 ME4 代际；配置器结构保持试算前库内现状，硬盘补件导致的差单独标记）",
        "- 硬盘补件标记：相对写 Dell 价之前非零，且厂商非 Dell、取价来源为配置器 → 多半是补硬盘具体件后的结构差，不是本次 Dell 价外溢",
    ]
    for i, t in enumerate(lines, 1):
        cell = ws.cell(i, 1, t)
        cell.font = FONT_H if i == 1 else FONT
        cell.alignment = WRAP
        if i <= 2:
            cell.fill = FILL_NOTE
    ws.column_dimensions["A"].width = 140

    # 部件计划
    pws = wb.create_sheet("部件计划")
    pheads = ["pn", "动作", "price_formula", "price_value", "apply_brand_coef", "说明"]
    for c, h in enumerate(pheads, 1):
        pws.cell(1, c, h)
    r = 2
    for pn, f in RESTORE_SPECS.items():
        vals = [pn, "恢复共用规格", f["price_formula"], f["price_value"], True, f["remark"]]
        for c, v in enumerate(vals, 1):
            pws.cell(r, c, v)
        r += 1
    for pn, f in DELL_OWN_PRICES.items():
        vals = [pn, "Dell自有件挂含税价", f["price_formula"], f["price_value"], f["apply_brand_coef"], f["remark"]]
        for c, v in enumerate(vals, 1):
            pws.cell(r, c, v)
        r += 1
    style_header(pws, len(pheads))

    # 型号配置器计划
    ows = wb.create_sheet("配置器计划")
    oheads = ["model", "standard_id", "ctl", "frm", "max_drives", "generation_coef", "had_disk", "cloned_disks"]
    for c, h in enumerate(oheads, 1):
        ows.cell(1, c, h)
    for i, (model, info) in enumerate(sorted(meta.get("config", {}).get("models", {}).items()), 2):
        vals = [model, info["standard_id"], info["ctl"], info["frm"], info["max_drives"],
                info["generation_coef"], info["had_disk_default"], info["cloned_disks"]]
        for c, v in enumerate(vals, 1):
            ows.cell(i, c, v)
    style_header(ows, len(oheads))

    # 全库型号
    mws = wb.create_sheet("全库型号")
    heads = [
        "id", "标准号", "厂商", "品牌分组", "系列", "型号", "模板", "取价来源_现", "取价来源_新",
        "标配现价", "标配试算价", "相对当前变化额", "相对当前变化率",
        "满配现价", "满配试算价", "满配相对当前变化额",
        "写Dell前标配", "相对写Dell前变化额", "相对写Dell前变化率",
        "硬盘补件标记", "备注",
    ]
    for c, h in enumerate(heads, 1):
        mws.cell(1, c, h)

    disk_flagged = 0
    rows_out = []
    for d in devices:
        cur, prop, bef = current[d.id], proposed[d.id], before[d.id]
        cstd, pstd, bstd = cur["std"], prop["std"], bef["std"]
        d_cur = None if cstd is None or pstd is None else float(pstd) - float(cstd)
        d_bef = None if bstd is None or pstd is None else float(pstd) - float(bstd)
        rate_cur = None if not cstd or d_cur is None else d_cur / float(cstd)
        rate_bef = None if not bstd or d_bef is None else d_bef / float(bstd)
        disk_flag = ""
        if (
            d_bef is not None and abs(d_bef) >= 0.5
            and not is_dell(d.manufacturer)
            and (prop.get("source") or "").startswith("配置器")
        ):
            disk_flag = "疑似补硬盘件/配置器结构差"
            disk_flagged += 1
        note = ""
        if d.model in ME5_LIVE or d.model in ME4_GEN:
            note = "Dell ME 自有件配置器"
        elif is_dell(d.manufacturer) and is_old_dell_line(d.model or ""):
            note = "更老 Dell 线：随共用规格回原价"
        rows_out.append({
            "d": d, "cur": cur, "prop": prop, "bef": bef,
            "d_cur": d_cur, "d_bef": d_bef, "rate_cur": rate_cur, "rate_bef": rate_bef,
            "disk_flag": disk_flag, "note": note,
        })

    for i, row in enumerate(rows_out, 2):
        d = row["d"]
        vals = [
            d.id, d.standard_id, d.manufacturer, brand_bucket(d.manufacturer), d.series, d.model,
            d.template_id, row["cur"]["source"], row["prop"]["source"],
            row["cur"]["std"], row["prop"]["std"], row["d_cur"], row["rate_cur"],
            row["cur"]["full"], row["prop"]["full"],
            None if row["cur"]["full"] is None or row["prop"]["full"] is None
            else float(row["prop"]["full"]) - float(row["cur"]["full"]),
            row["bef"]["std"], row["d_bef"], row["rate_bef"],
            row["disk_flag"], row["note"],
        ]
        for c, v in enumerate(vals, 1):
            mws.cell(i, c, v)
        for c in (10, 11, 12, 14, 15, 16, 17, 18):
            mws.cell(i, c).number_format = "#,##0.00"
        for c in (13, 19):
            mws.cell(i, c).number_format = "0.00%"
    style_header(mws, len(heads))

    def summary_sheet(title: str, key_fn, delta_key: str):
        s = wb.create_sheet(title)
        heads2 = ["分组", "台数", "现价合计", "试算合计", "变化额", "变化率",
                  "写Dell前合计", "相对写Dell前变化额", "相对写Dell前变化率"]
        for c, h in enumerate(heads2, 1):
            s.cell(1, c, h)
        g: Dict[str, List[float]] = defaultdict(lambda: [0, 0.0, 0.0, 0.0])
        # [n, cur_sum, prop_sum, bef_sum]
        for row in rows_out:
            cstd, pstd, bstd = row["cur"]["std"], row["prop"]["std"], row["bef"]["std"]
            if cstd is None or pstd is None or bstd is None:
                continue
            k = key_fn(row) or "（空）"
            g[k][0] += 1
            g[k][1] += float(cstd)
            g[k][2] += float(pstd)
            g[k][3] += float(bstd)
        items = sorted(g.items(), key=lambda kv: -abs(kv[1][2] - kv[1][1]))
        for r_i, (k, v) in enumerate(items, 2):
            d_cur = v[2] - v[1]
            d_bef = v[2] - v[3]
            vals = [k, int(v[0]), v[1], v[2], d_cur, d_cur / v[1] if v[1] else None,
                    v[3], d_bef, d_bef / v[3] if v[3] else None]
            for c, x in enumerate(vals, 1):
                s.cell(r_i, c, x)
            for c in (3, 4, 5, 7, 8):
                s.cell(r_i, c).number_format = "#,##0.00"
            for c in (6, 9):
                s.cell(r_i, c).number_format = "0.00%"
        t = len(items) + 2
        tot = [sum(v[i] for v in g.values()) for i in range(4)]
        d_cur = tot[2] - tot[1]
        d_bef = tot[2] - tot[3]
        vals = ["合计", int(tot[0]), tot[1], tot[2], d_cur, d_cur / tot[1] if tot[1] else None,
                tot[3], d_bef, d_bef / tot[3] if tot[3] else None]
        for c, x in enumerate(vals, 1):
            s.cell(t, c, x)
            s.cell(t, c).font = Font(name="Arial", size=10, bold=True)
        for c in (3, 4, 5, 7, 8):
            s.cell(t, c).number_format = "#,##0.00"
        for c in (6, 9):
            s.cell(t, c).number_format = "0.00%"
        style_header(s, len(heads2))
        return {"groups": g, "total": tot, "d_cur": d_cur, "d_bef": d_bef}

    tot_sum = summary_sheet("总计", lambda r: "全库", "d_cur")
    brand_sum = summary_sheet("品牌汇总", lambda r: brand_bucket(r["d"].manufacturer), "d_cur")

    # 变化额前 20（相对当前）
    top = wb.create_sheet("变化额前20_相对当前")
    theads = ["名次", "id", "品牌分组", "厂商", "型号", "模板", "现价", "试算", "变化额", "变化率", "相对写Dell前", "标记"]
    for c, h in enumerate(theads, 1):
        top.cell(1, c, h)
    ranked = [r for r in rows_out if r["d_cur"] is not None]
    ranked.sort(key=lambda r: (-abs(r["d_cur"]), r["d"].id))
    for i, row in enumerate(ranked[:20], 1):
        d = row["d"]
        vals = [i, d.id, brand_bucket(d.manufacturer), d.manufacturer, d.model, d.template_id,
                row["cur"]["std"], row["prop"]["std"], row["d_cur"], row["rate_cur"],
                row["d_bef"], row["disk_flag"] or row["note"]]
        for c, x in enumerate(vals, 1):
            top.cell(i + 1, c, x)
        for c in (7, 8, 9, 11):
            top.cell(i + 1, c).number_format = "#,##0.00"
        top.cell(i + 1, 10).number_format = "0.00%"
    style_header(top, len(theads))

    # 其他品牌相对写 Dell 前非零
    other = wb.create_sheet("其他品牌_相对写Dell前非零")
    oheads = ["id", "厂商", "型号", "取价来源", "写Dell前", "试算", "差额", "标记"]
    for c, h in enumerate(oheads, 1):
        other.cell(1, c, h)
    oi = 2
    other_nonzero = 0
    for row in sorted(rows_out, key=lambda r: -abs(r["d_bef"] or 0)):
        if is_dell(row["d"].manufacturer):
            continue
        if row["d_bef"] is None or abs(row["d_bef"]) < 0.5:
            continue
        other_nonzero += 1
        d = row["d"]
        vals = [d.id, d.manufacturer, d.model, row["prop"]["source"],
                row["bef"]["std"], row["prop"]["std"], row["d_bef"], row["disk_flag"]]
        for c, x in enumerate(vals, 1):
            other.cell(oi, c, x)
        for c in (5, 6, 7):
            other.cell(oi, c).number_format = "#,##0.00"
        oi += 1
    style_header(other, len(oheads))

    # ME 焦点
    me = wb.create_sheet("ME焦点型号")
    mheads = ["model", "现价", "试算", "相对当前", "写Dell前", "相对写Dell前", "取价来源_新", "generation_coef"]
    for c, h in enumerate(mheads, 1):
        me.cell(1, c, h)
    focus = list(ME5_LIVE) + list(ME4_GEN) + ["MD3200", "PS4100E", "SCv3000"]
    mi = 2
    by_model = {r["d"].model: r for r in rows_out}
    for model in focus:
        row = by_model.get(model)
        if not row:
            continue
        d = row["d"]
        vals = [model, row["cur"]["std"], row["prop"]["std"], row["d_cur"],
                row["bef"]["std"], row["d_bef"], row["prop"]["source"], d.generation_coef]
        for c, x in enumerate(vals, 1):
            me.cell(mi, c, x)
        for c in (2, 3, 4, 5, 6):
            me.cell(mi, c).number_format = "#,##0.00"
        mi += 1
    style_header(me, len(mheads))

    OUT.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT)

    summary = {
        "out": str(OUT),
        "priced_rows": len([r for r in rows_out if r["cur"]["std"] is not None and r["prop"]["std"] is not None]),
        "total_d_cur": tot_sum["d_cur"],
        "total_d_bef": tot_sum["d_bef"],
        "brand": {
            k: {
                "n": int(v[0]),
                "d_cur": v[2] - v[1],
                "d_bef": v[2] - v[3],
            }
            for k, v in brand_sum["groups"].items()
        },
        "other_brand_nonzero_vs_before": other_nonzero,
        "disk_flagged": disk_flagged,
        "top20": [
            {
                "model": r["d"].model, "mfr": r["d"].manufacturer,
                "d_cur": r["d_cur"], "d_bef": r["d_bef"],
            }
            for r in ranked[:20]
        ],
    }
    return OUT, summary


def main() -> None:
    db = SessionLocal()
    summary: Dict[str, Any] = {}
    try:
        devices = (
            db.query(StorageDevice)
            .filter(StorageDevice.is_archived.is_(False))
            .order_by(StorageDevice.id)
            .all()
        )
        current = compute_all(db)

        # --- proposed (transaction, will rollback) ---
        restore_shared_specs(db)
        apply_dell_own_prices(db)
        cfg = apply_me_configurators(db)
        proposed = compute_all(db)

        # --- before Dell writeback proxy inside same txn ---
        # revert Dell concrete to pre-writeback; clear ME4 gen; keep shared restored;
        # do NOT undo configurator structural adds (disk flags catch those)
        restore_dell_before(db)
        clear_me4_gen_for_before(db)
        # Also revert ME default ctl back? For before proxy on ME5012: it used
        # DELL-CTL-ME5-10G-PAIR-CTL + GPL frame. Revert default ctl/frm for fair before.
        for model, ctl_pn, frm_pn in (
            ("ME5012", "DELL-CTL-ME5-10G-PAIR-CTL", "DELL-FRM-ME5012"),
            ("ME5024", "DELL-CTL-ME5-10G-PAIR-CTL", "DELL-FRM-ME5024"),
        ):
            d = db.query(StorageDevice).filter(StorageDevice.model == model).one_or_none()
            if not d:
                continue
            _upsert_default_option(
                db, d.standard_id, "控制器", "单选", ctl_pn, 2.0, 2.0, 10,
                "before 代理：写 Dell 价前默认控",
            )
            _upsert_default_option(
                db, d.standard_id, "底座", "单选", frm_pn, 1.0, 1.0, 20,
                "before 代理：写 Dell 价前默认框",
            )
        # ME5212/ME5224/ME4012/ME4024 在写 Dell 前无配置器 → 去掉本次新增的默认控框，退回模板
        for model in ("ME5212", "ME5224", "ME4012", "ME4024"):
            d = db.query(StorageDevice).filter(StorageDevice.model == model).one_or_none()
            if not d:
                continue
            for o in db.query(StorageDeviceOption).filter(
                StorageDeviceOption.standard_id == d.standard_id,
                StorageDeviceOption.option_group.in_(("控制器", "底座")),
                StorageDeviceOption.note.like("试算：%"),
            ).all():
                db.delete(o)
            # 若硬盘也是本次克隆且 note 标记，删掉以免 before 误走配置器
            for o in db.query(StorageDeviceOption).filter(
                StorageDeviceOption.standard_id == d.standard_id,
                StorageDeviceOption.note == "试算：自 ME5 同源型号复制硬盘选项",
            ).all():
                db.delete(o)
            # 若删完默认项则 before 走模板
            db.flush()
        before = compute_all(db)

        # rollback everything — 不写库
        db.rollback()

        out, xlsx_summary = write_workbook(devices, current, proposed, before, {"config": cfg})
        summary = {
            "wrote_db": False,
            "xlsx": str(out),
            "config": cfg,
            "xlsx_summary": xlsx_summary,
            "approach": (
                "恢复共用规格件公式；Dell ME4/ME5 配置器引用 403-BCPD + DELL-FRM-ME5012/ME5024；"
                "更老线随模板回原价"
            ),
        }
        print(json.dumps(summary, ensure_ascii=False, indent=1, default=str))
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
