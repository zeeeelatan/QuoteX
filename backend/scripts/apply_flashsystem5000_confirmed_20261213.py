#!/usr/bin/env python3
"""负责人确认后写库：FlashSystem 5000 系列分档 + 5015 新建 + 容量行归档。

口径：
- 5000/5010/5015/5030/5045 挂 T-HYB-E；5000 EXP 保持 T-JBOD-24。
- 5030/5045 用型号配置器（device options）替换控制器为 6 核入门件，整机标准价约贵 17%。
- 两层规则：新建规格件 STO-CTL-MOD-HYB-E6；配置器引用具体件/独有件。

默认 dry-run；加 --apply 时先 pg_dump 再提交。
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal, engine  # noqa: E402
from app.models.pricing_catalog import PartPriceEvidence  # noqa: E402
from app.models.storage_pricing import (  # noqa: E402
    StorageDevice,
    StorageDeviceOption,
    StoragePricingParam,
    StoragePricingPart,
)
from app.storage_pricing.engine import load_storage_context  # noqa: E402
from app.storage_pricing.layers import LAYER_CONCRETE, LAYER_SPEC  # noqa: E402

# --- 定价常数 ---
IBM_5015_NLSAS70 = 247_900.0
IBM_5045_NLSAS70 = 288_700.0
IBM_RATIO = IBM_5045_NLSAS70 / IBM_5015_NLSAS70  # ≈1.1646
TARGET_MACHINE_RATIO = 1.17  # 15%–20% 中位
BASE_STD = 97_700.0  # T-HYB-E + IBM 品牌系数下 5010/5015 标准价
CTL_PARAM = "P_STO_CTL_MOD_HYB_E6"
CTL_SPEC_PN = "STO-CTL-MOD-HYB-E6"
CTL_CONCRETE_PN = "IBM-CTL-FS50X5-E6"
FRM_PN = "IBM-FRM-FS50XX-E"
CACHE_PN = "IBM-CACHE-32G"
HDD_PN = "IBM-HDD-SAS24"
# 反推：非控部分固定，控溢价承担整机 17%
# exact = 18000 + 2*u*1.2 + 4700 + 27000；取 u=26900 → round100=114300（约 +17.0%）
CTL_UNIT = 26_900.0

CAPACITY_TO_PLATFORM = {
    993: "FlashSystem 5015",
    994: "FlashSystem 5015",
    995: "FlashSystem 5015",
    996: "FlashSystem 5015",
    997: "FlashSystem 5015",
    998: "FlashSystem 5015",
    999: "FlashSystem 5015",
    1002: "FlashSystem 5045",
    1003: "FlashSystem 5045",
    1004: "FlashSystem 5045",
    1005: "FlashSystem 5045",
    1006: "FlashSystem 5045",
    1007: "FlashSystem 5045",
    1008: "FlashSystem 5045",
}

PLATFORM_FIELDS = {
    "FlashSystem 5000": {
        "id": 990,
        "template_id": "T-HYB-E",
        "storage_family": "混合阵列",
        "media_type": "Hybrid",
        "rack_units": 2.0,
        "max_drives": 24.0,
        "cache_gb": 64.0,
        "max_controllers": 2.0,
        "controller_basis": "双节点罐（官方 Two Node Canisters forming a redundant I/O Group）",
        "classify_basis": (
            "FlashSystem 5000 为 5015/5045 家族总称；挂入门混合 T-HYB-E。"
            "官方：入门家族支持 SSD+HDD+NL-SAS；本行不单独升档。"
            "max_drives=24 为 2U24 控制框上限；cache_gb=64 为推荐每控 32GiB×2。"
        ),
        "verify_status": "官网部分核实",
        "use_e6_ctl": False,
    },
    "FlashSystem 5000 EXP": {
        "id": 991,
        "template_id": "T-JBOD-24",
        "storage_family": "存储扩展柜",
        "media_type": "Hybrid",
        "rack_units": 2.0,
        "max_drives": 24.0,
        "cache_gb": None,
        "max_controllers": None,
        "controller_basis": None,
        "classify_basis": (
            "FlashSystem 5000 2U24 SAS 扩展柜；保持 T-JBOD-24；max_drives=24 为扩展框盘位上限。"
        ),
        "verify_status": "官网部分核实",
        "use_e6_ctl": False,
    },
    "FlashSystem 5010": {
        "id": 992,
        "template_id": "T-HYB-E",
        "storage_family": "混合阵列",
        "media_type": "Hybrid",
        "rack_units": 2.0,
        "max_drives": 24.0,
        "cache_gb": 64.0,
        "max_controllers": 2.0,
        "controller_basis": "双节点罐（官方 two node canisters，构成一个 I/O group）",
        "classify_basis": (
            "FlashSystem 5010（2072-2H2/2H4）：每控约 2 核档、无压缩去重、不能集群；"
            "入门混合 T-HYB-E；2U24/双控/64GB。"
        ),
        "verify_status": "官网已核实",
        "use_e6_ctl": False,
    },
    "FlashSystem 5015": {
        "id": None,  # 新建
        "template_id": "T-HYB-E",
        "storage_family": "混合阵列",
        "media_type": "Hybrid",
        "rack_units": 2.0,
        "max_drives": 24.0,
        "cache_gb": 64.0,
        "max_controllers": 2.0,
        "controller_basis": "双节点罐（官方 Two Node Canisters forming a redundant I/O Group）",
        "classify_basis": (
            "IBM Storage FlashSystem 5015（4680-2P4 2U24）：每控约 2 核、无压缩去重、不能集群；"
            "入门混合 T-HYB-E；平台支持 HDD+SSD，全闪示例留给配置器。"
            "max_drives=24；cache_gb=64。"
        ),
        "verify_status": "官网部分核实",
        "use_e6_ctl": False,
        "original_price": 200_000.0,
    },
    "FlashSystem 5030": {
        "id": 1000,
        "template_id": "T-HYB-E",
        "storage_family": "混合阵列",
        "media_type": "Hybrid",
        "rack_units": 2.0,
        "max_drives": 24.0,
        "cache_gb": 64.0,
        "max_controllers": 2.0,
        "controller_basis": "双节点罐（官方 two node canisters，构成一个 I/O group）",
        "classify_basis": (
            "FlashSystem 5030（2072-3H2/3H4）：与 5035/5045 同档特征（约每控 6 核、压缩去重加密、可双机集群）；"
            "仍挂入门混合 T-HYB-E，控制器用型号配置器换成 STO-CTL-MOD-HYB-E6 对应具体件（整机约 +17%）。"
        ),
        "verify_status": "官网已核实",
        "use_e6_ctl": True,
    },
    "FlashSystem 5045": {
        "id": 1001,
        "template_id": "T-HYB-E",
        "storage_family": "混合阵列",
        "media_type": "Hybrid",
        "rack_units": 2.0,
        "max_drives": 24.0,
        "cache_gb": 64.0,
        "max_controllers": 2.0,
        "controller_basis": "双节点罐（官方 Two Node Canisters forming a redundant I/O Group）",
        "classify_basis": (
            "IBM Storage FlashSystem 5045（4680-3P4 2U24）：每控约 6 核、有压缩去重加密、支持双机集群；"
            "挂入门混合 T-HYB-E，控制器用型号配置器换成 E6 具体件（相对 5010/5015 整机标准价约 +17%，"
            f"对齐官网同配置 NL-SAS70TB 差价率 {IBM_RATIO:.3f}）。"
        ),
        "verify_status": "官网部分核实",
        "use_e6_ctl": True,
    },
}

ARCHIVE_REASON = "IBM 官网示例配置，已并入 {platform} 别名"


def pg_dump(path: Path) -> None:
    url = engine.url
    env = dict(os.environ)
    if url.password:
        env["PGPASSWORD"] = url.password
    cmd = ["pg_dump", "-h", url.host or "localhost", "-p", str(url.port or 5432), "-Fc", "-f", str(path)]
    if url.username:
        cmd += ["-U", url.username]
    cmd.append(url.database)
    print("pg_dump:", " ".join(cmd))
    subprocess.run(cmd, check=True, env=env)
    print(f"backup -> {path} ({path.stat().st_size} bytes)")


def _next_sort(db, model) -> int:
    row = db.query(model).order_by(model.sort_order.desc()).first()
    return (row.sort_order if row and row.sort_order is not None else 0) + 1


def upsert_e6_parts(db) -> PartPriceEvidence:
    derivation = (
        f"IBM官网同配置 NL-SAS 70TB：5015 ¥{IBM_5015_NLSAS70:.0f}、5045 ¥{IBM_5045_NLSAS70:.0f}，"
        f"差价率 {IBM_RATIO:.4f}（约 +{ (IBM_RATIO-1)*100:.1f}%）。"
        f"负责人定 5030/5045 相对 5010/5015 整机标准价取 15%–20% 中位约 {TARGET_MACHINE_RATIO:.0%}；"
        f"在 T-HYB-E+IBM 品牌系数下基准标准价 ¥{BASE_STD:.0f}，目标约 ¥{BASE_STD*TARGET_MACHINE_RATIO:.0f}；"
        f"溢价全部落在 2 只 apply_brand_coef 控制器上，反推单控目录价 "
        f"(目标−非控部分)/2/1.2 ≈ 26920 → 取整 ¥{CTL_UNIT:.0f}（={CTL_PARAM}）。"
        "不改 T-HYB-E 模板；5030/5045 用型号配置器引用具体件。"
    )
    title = "IBM FlashSystem 5045 vs 5015 同配置差价反推 6 核入门混合控制器"
    # 证据 pn 必须与挂接的部件 pn 一致；配置器引用具体件，证据挂具体件。
    ev = (
        db.query(PartPriceEvidence)
        .filter(
            PartPriceEvidence.domain == "存储",
            PartPriceEvidence.pn == CTL_CONCRETE_PN,
            PartPriceEvidence.price_kind == "新品",
            PartPriceEvidence.source_type == "推算",
            PartPriceEvidence.title == title,
        )
        .first()
    )
    if ev is None:
        ev = PartPriceEvidence(
            domain="存储",
            pn=CTL_CONCRETE_PN,
            price_kind="新品",
            source_type="推算",
            site="ibm.com/cn-zh",
            url="https://www.ibm.com/products/flashsystem/pricing/cn-zh",
            title=title,
            raw_price=IBM_5045_NLSAS70 - IBM_5015_NLSAS70,
            currency="CNY",
            tax_included=True,
            price_cny_ex_tax=CTL_UNIT,
            derivation=derivation,
            collected_at=date(2026, 12, 13),
            confidence="中",
            note="官网差价作分档依据；控制器单价按整机 +17% 反推；规格件同价公式引用参数",
        )
        db.add(ev)
        db.flush()
    else:
        ev.raw_price = IBM_5045_NLSAS70 - IBM_5015_NLSAS70
        ev.price_cny_ex_tax = CTL_UNIT
        ev.derivation = derivation

    param = db.query(StoragePricingParam).filter(StoragePricingParam.name == CTL_PARAM).first()
    if param is None:
        param = StoragePricingParam(
            sort_order=_next_sort(db, StoragePricingParam),
            section="分档代差（推算待校准）",
            name=CTL_PARAM,
            label="入门混合控制器（6 核档，FlashSystem 5030/5045）",
            value=CTL_UNIT,
            formula=None,
            note="IBM 官网 5015/5045 同配置差价 → 整机约 +17% 反推单控",
            is_section=False,
        )
        db.add(param)
    else:
        param.value = CTL_UNIT

    spec = db.query(StoragePricingPart).filter(StoragePricingPart.pn == CTL_SPEC_PN).first()
    spec_attrs = {
        "tier": "入门",
        "backend_gen": "通用",
        "array_type": "混合",
        "memory_gb": 32,
        "host_ports": "6核档(相对2核入门)",
    }
    if spec is None:
        spec = StoragePricingPart(
            sort_order=_next_sort(db, StoragePricingPart),
            pn=CTL_SPEC_PN,
            part_class="控制器模块",
            description="入门混合单控制器（6 核档，FlashSystem 503x/5045）",
            apply_brand_coef=True,
            price_formula=f"={CTL_PARAM}",
            price_nature="推算",
            price_source="IBM官网5015/5045同配置差价反推整机+17%",
            layer=LAYER_SPEC,
            attrs=spec_attrs,
            price_evidence_id=None,
        )
        db.add(spec)
    else:
        spec.price_formula = f"={CTL_PARAM}"
        spec.price_nature = "推算"
        spec.price_source = "IBM官网5015/5045同配置差价反推整机+17%"
        spec.price_evidence_id = None
        spec.apply_brand_coef = True
        spec.layer = LAYER_SPEC
        spec.attrs = spec_attrs
    db.flush()

    # 具体件：配置器引用
    concrete_defs = [
        (CTL_CONCRETE_PN, "控制器模块", CTL_SPEC_PN, f"={CTL_PARAM}", True, spec_attrs,
         "IBM FlashSystem 5030/5045 6 核入门混合控制器（具体件）"),
        (FRM_PN, "控制框", "STO-FRM-HYB-E", "=P_STO_FRM_HYB_E", True,
         {"tier": "入门", "array_type": "混合", "frame_form": "标准", "backend_gen": "通用"},
         "IBM FlashSystem 50xx 入门混合控制框（挂规格件 STO-FRM-HYB-E）"),
        (CACHE_PN, "缓存", "STO-CACHE-32G", "=P_STO_CACHE32", False,
         {"capacity_gb": 32},
         "IBM FlashSystem 50xx 32GB 缓存条（挂规格件 STO-CACHE-32G）"),
        (HDD_PN, "硬盘", "STO-HDD-SAS24", "=P_STO_HDD_SAS24", False,
         {"rpm": 10000, "media": "HDD", "interface": "SAS", "capacity_gb": 2400, "form_factor": "2.5"},
         "IBM FlashSystem 50xx 2.4TB SAS HDD（挂规格件 STO-HDD-SAS24）"),
    ]
    for pn, pcls, spec_pn, formula, brand_coef, attrs, desc in concrete_defs:
        part = db.query(StoragePricingPart).filter(StoragePricingPart.pn == pn).first()
        if part is None:
            part = StoragePricingPart(
                sort_order=_next_sort(db, StoragePricingPart),
                pn=pn,
                part_class=pcls,
                description=desc,
                apply_brand_coef=brand_coef,
                price_formula=formula,
                price_nature="推算" if pn == CTL_CONCRETE_PN else "行业基准",
                price_source=(
                    "IBM官网差价反推" if pn == CTL_CONCRETE_PN else f"挂规格件 {spec_pn}"
                ),
                layer=LAYER_CONCRETE,
                spec_pn=spec_pn,
                brand="IBM",
                attrs=attrs,
                price_evidence_id=ev.id if pn == CTL_CONCRETE_PN else None,
            )
            db.add(part)
        else:
            part.price_formula = formula
            part.apply_brand_coef = brand_coef
            part.layer = LAYER_CONCRETE
            part.spec_pn = spec_pn
            part.brand = "IBM"
            part.attrs = attrs
            if pn == CTL_CONCRETE_PN:
                part.price_evidence_id = ev.id
                part.price_nature = "推算"
                part.price_source = "IBM官网差价反推"
    db.flush()
    return ev


def _upsert_option(
    db,
    standard_id: str,
    group: str,
    select_type: str,
    pn: str,
    default_qty: float,
    max_qty: float,
    sort_order: int,
    note: str,
) -> None:
    row = (
        db.query(StorageDeviceOption)
        .filter(
            StorageDeviceOption.standard_id == standard_id,
            StorageDeviceOption.option_group == group,
            StorageDeviceOption.pn == pn,
        )
        .first()
    )
    if row is None:
        db.add(StorageDeviceOption(
            standard_id=standard_id,
            option_group=group,
            select_type=select_type,
            pn=pn,
            is_default=True,
            default_qty=default_qty,
            max_qty=max_qty,
            sort_order=sort_order,
            note=note,
        ))
    else:
        row.is_default = True
        row.default_qty = default_qty
        row.max_qty = max_qty
        row.select_type = select_type
        row.sort_order = sort_order
        row.note = note


def ensure_e6_options(db, device: StorageDevice) -> None:
    """5030/5045：完整默认配置器 = 模板构成，仅控制器换成 E6 具体件。"""
    note = "写库：FlashSystem 6 核档用 E6 控制器具体件，其余挂入门规格件对应具体件"
    # 清掉同组其他默认，避免多默认
    for group in ("底座", "控制器", "缓存", "硬盘"):
        for o in db.query(StorageDeviceOption).filter(
            StorageDeviceOption.standard_id == device.standard_id,
            StorageDeviceOption.option_group == group,
            StorageDeviceOption.is_default.is_(True),
        ).all():
            if o.pn not in {FRM_PN, CTL_CONCRETE_PN, CACHE_PN, HDD_PN}:
                o.is_default = False

    _upsert_option(db, device.standard_id, "底座", "单选", FRM_PN, 1.0, 1.0, 10, note)
    _upsert_option(db, device.standard_id, "控制器", "单选", CTL_CONCRETE_PN, 2.0, 2.0, 20, note)
    _upsert_option(db, device.standard_id, "缓存", "数量", CACHE_PN, 2.0, 2.0, 30, note)
    _upsert_option(db, device.standard_id, "硬盘", "数量", HDD_PN, 12.0, 24.0, 40, note)
    device.bom_complete = True


def ensure_5015(db) -> StorageDevice:
    existing = (
        db.query(StorageDevice)
        .filter(StorageDevice.model == "FlashSystem 5015", StorageDevice.is_archived.is_(False))
        .first()
    )
    if existing and existing.id not in CAPACITY_TO_PLATFORM:
        return existing
    # 也接受已存在但未归档的平台（非容量名）
    for d in db.query(StorageDevice).filter(StorageDevice.model == "FlashSystem 5015").all():
        if d.id not in CAPACITY_TO_PLATFORM:
            return d

    from sqlalchemy import text
    max_seq = db.execute(text("SELECT COALESCE(MAX(seq_no), 0) FROM storage_device")).scalar()
    max_sid_n = db.execute(text(
        "SELECT COALESCE(MAX(CAST(substring(standard_id from 5) AS int)), 0) "
        "FROM storage_device WHERE standard_id ~ '^STO-[0-9]+$'"
    )).scalar()
    seq = int(max_seq) + 1
    sid = f"STO-{int(max_sid_n) + 1:05d}"
    spec = PLATFORM_FIELDS["FlashSystem 5015"]
    d = StorageDevice(
        seq_no=seq,
        standard_id=sid,
        manufacturer="国际商业机器/IBM",
        series="Storage FlashSystem",
        model="FlashSystem 5015",
        category_3="SAN存储",
        storage_family=spec["storage_family"],
        template_id=spec["template_id"],
        original_price=spec["original_price"],
        classify_basis=spec["classify_basis"],
        verify_status=spec["verify_status"],
        rack_units=spec["rack_units"],
        max_drives=spec["max_drives"],
        cache_gb=spec["cache_gb"],
        media_type=spec["media_type"],
        max_controllers=spec["max_controllers"],
        controller_basis=spec["controller_basis"],
        is_archived=False,
        bom_complete=True,
        alias=None,
    )
    db.add(d)
    db.flush()
    print(f"created FlashSystem 5015 id={d.id} standard_id={d.standard_id} seq={d.seq_no}")
    return d


def apply_platforms(db) -> Dict[str, StorageDevice]:
    out: Dict[str, StorageDevice] = {}
    d5015 = ensure_5015(db)
    out["FlashSystem 5015"] = d5015

    for name, spec in PLATFORM_FIELDS.items():
        if name == "FlashSystem 5015":
            d = d5015
        else:
            d = db.get(StorageDevice, spec["id"])
            if d is None:
                raise RuntimeError(f"missing platform id={spec['id']} {name}")
            out[name] = d

        for k in (
            "template_id", "storage_family", "media_type", "rack_units",
            "max_drives", "cache_gb", "max_controllers", "controller_basis",
            "classify_basis", "verify_status",
        ):
            if k in spec:
                setattr(d, k, spec[k])

        if spec.get("use_e6_ctl"):
            ensure_e6_options(db, d)
        out[name] = d
    return out


def apply_capacity_archive(db, platforms: Dict[str, StorageDevice]) -> List[Dict[str, Any]]:
    # build alias lists
    aliases: Dict[str, List[str]] = {"FlashSystem 5015": [], "FlashSystem 5045": []}
    rows = []
    for did, pname in CAPACITY_TO_PLATFORM.items():
        d = db.get(StorageDevice, did)
        if d is None:
            raise RuntimeError(f"missing capacity id={did}")
        aliases[pname].append(d.model)
        d.is_archived = True
        d.archive_reason = ARCHIVE_REASON.format(platform=pname)
        rows.append({"id": did, "model": d.model, "platform": pname})

    for pname, names in aliases.items():
        plat = platforms[pname]
        # merge unique, semicolon
        existing = [x for x in (plat.alias or "").split(";") if x.strip()]
        merged = []
        seen = set()
        for n in existing + names:
            n = n.strip()
            if n and n not in seen and n != plat.model:
                seen.add(n)
                merged.append(n)
        plat.alias = ";".join(merged)
    return rows


def snapshot_prices(db, platform_ids: Dict[str, int]) -> Dict[str, Dict[str, Any]]:
    ctx = load_storage_context(db)
    out = {}
    for name, did in platform_ids.items():
        d = db.get(StorageDevice, did) if did else None
        if d is None and name == "FlashSystem 5015":
            d = db.query(StorageDevice).filter(StorageDevice.model == "FlashSystem 5015").first()
        if d is None:
            out[name] = {"id": None, "std": None, "full": None, "template_id": None}
            continue
        r = ctx.compute_device(d)
        out[name] = {
            "id": d.id,
            "std": r.get("standard_price"),
            "full": r.get("full_price"),
            "template_id": d.template_id,
            "bom_source": r.get("bom_source"),
            "price_source": r.get("price_source"),
        }
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    db = SessionLocal()
    try:
        before_ids = {
            "FlashSystem 5000": 990,
            "FlashSystem 5000 EXP": 991,
            "FlashSystem 5010": 992,
            "FlashSystem 5015": None,
            "FlashSystem 5030": 1000,
            "FlashSystem 5045": 1001,
        }
        before = snapshot_prices(db, before_ids)
        print("BEFORE:")
        for k, v in before.items():
            print(f"  {k}: {v}")

        if not args.apply:
            # dry-run in transaction then rollback
            upsert_e6_parts(db)
            platforms = apply_platforms(db)
            apply_capacity_archive(db, platforms)
            db.flush()
            after_ids = {n: platforms[n].id for n in platforms}
            after = snapshot_prices(db, after_ids)
            print("AFTER (dry-run, will rollback):")
            for k, v in after.items():
                b = before.get(k) or {}
                print(
                    f"  {k}: id={v['id']} std {b.get('std')}->{v['std']} "
                    f"full {b.get('full')}->{v['full']} src={v.get('bom_source')}"
                )
            # ratio check
            s15 = after["FlashSystem 5015"]["std"]
            s10 = after["FlashSystem 5010"]["std"]
            s30 = after["FlashSystem 5030"]["std"]
            s45 = after["FlashSystem 5045"]["std"]
            print(f"ratio 5030/5010={s30/s10:.4f} 5045/5015={s45/s15:.4f} (expect ~1.15-1.20)")
            db.rollback()
            print("dry-run only; pass --apply to write")
            return 0

        dump_dir = ROOT / "backups"
        dump_dir.mkdir(parents=True, exist_ok=True)
        dump = dump_dir / "device_inventory_ai_quote_test_before_fs5000_merge_20261213.dump"
        pg_dump(dump)

        before = snapshot_prices(db, before_ids)
        upsert_e6_parts(db)
        platforms = apply_platforms(db)
        archived = apply_capacity_archive(db, platforms)
        db.flush()
        db.commit()
        print(f"committed; archived {len(archived)} capacity rows; created/updated platforms")

        after_ids = {n: platforms[n].id for n in platforms}
        after = snapshot_prices(db, after_ids)
        print("AFTER:")
        for k, v in after.items():
            b = before.get(k) or {}
            print(
                f"  {k}: id={v['id']} std {b.get('std')}->{v['std']} "
                f"full {b.get('full')}->{v['full']} tpl={v['template_id']} src={v.get('bom_source')}"
            )

        s10 = float(after["FlashSystem 5010"]["std"])
        s15 = float(after["FlashSystem 5015"]["std"])
        s30 = float(after["FlashSystem 5030"]["std"])
        s45 = float(after["FlashSystem 5045"]["std"])
        r30 = s30 / s10
        r45 = s45 / s15
        print(f"ratio 5030/5010={r30:.4f} 5045/5015={r45:.4f}")
        if not (1.15 - 0.01 <= r30 <= 1.20 + 0.01 and 1.15 - 0.01 <= r45 <= 1.20 + 0.01):
            print("VERIFY WARN: ratios outside 1.15–1.20 band")
            return 2
        if after["FlashSystem 5000"]["template_id"] != "T-HYB-E":
            print("VERIFY FAIL: 5000 template")
            return 2
        print("VERIFY OK")
        return 0
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
