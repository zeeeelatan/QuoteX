#!/usr/bin/env python3
"""负责人确认后写库：其余容量名型号归并（含 PowerScale *PB*，共约 47 条）。

IBM 高端三档（负责人改定）：
- 5200 新建 T-AFA-M（预览标准价约 318400）
- 7300 对齐后继 7600 → T-AFA-H（约 80 万；cache 不强制 1536，避免前代高于 7600）
- 9500 对齐后继 9600 → T-AFA-ENT（约 271.7 万；不升 ULTRA）

Dell / 火蓝 / 其它按预览。容量行写入平台 alias 后归档，可恢复。

默认 dry-run；加 --apply 时先 pg_dump 再提交。
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import text  # noqa: E402

from app.database import SessionLocal, engine  # noqa: E402
from app.models.storage_pricing import StorageDevice  # noqa: E402
from app.storage_pricing.engine import load_storage_context  # noqa: E402

ARCHIVE_REASON = "官网/价目示例配置，已并入 {platform} 别名"

# 平台字段：IBM 三档已按负责人口径改模板
PLATFORM_SPEC: Dict[str, Dict[str, Any]] = {
    "FlashSystem 5200": {
        "manufacturer": "国际商业机器/IBM",
        "series": "Storage FlashSystem",
        "category_3": "SAN存储",
        "template_id": "T-AFA-M",
        "storage_family": "全闪阵列",
        "media_type": "NVMe",
        "rack_units": 1.0,
        "max_drives": 12.0,
        "cache_gb": 256.0,
        "max_controllers": 2.0,
        "controller_basis": "双节点罐（官方 Two Node Canisters）",
        "original_price": 400_000.0,
        "verify_status": "官网部分核实",
        "classify_basis": (
            "新建平台。官方 1U/双控/12×NVMe；挂 T-AFA-M。"
            "max_drives=12 控制框上限；cache_gb=256 常用档。"
            "档位：低于 7300(T-AFA-H) 与 5600 后继。"
        ),
    },
    "FlashSystem 7300": {
        "existing": True,
        "template_id": "T-AFA-H",
        "storage_family": "全闪阵列",
        "media_type": "NVMe",
        "rack_units": 2.0,
        "max_drives": 24.0,
        # 不写 cache_gb：与后继 7600 同模板默认缓存条数，避免前代标准价高于 7600
        "cache_gb": None,
        "max_controllers": 2.0,
        "controller_basis": "双节点罐（官方 Two Node Canisters）",
        "verify_status": "官网部分核实",
        "classify_basis": (
            "对齐后继 FlashSystem 7600：挂 T-AFA-H（约 80 万档）。"
            "官方 2U/双控/24×NVMe、缓存最高 1.5TB；缓存上限留给配置器，"
            "本机 cache_gb 置空以与 7600 模板默认对齐，保证前代不高于后继。"
        ),
    },
    "FlashSystem 9500": {
        "existing": True,
        "template_id": "T-AFA-ENT",
        "storage_family": "全闪阵列",
        "media_type": "NVMe",
        "rack_units": 4.0,
        "max_drives": 48.0,
        "cache_gb": None,  # 对齐 9600，不升 ULTRA
        "max_controllers": 2.0,
        "controller_basis": "双节点罐（官方 Two Node Canisters）",
        "verify_status": "官网部分核实",
        "classify_basis": (
            "对齐后继 FlashSystem 9600：挂 T-AFA-ENT（约 271.7 万），不升 T-AFA-ULTRA。"
            "官方 4U/双控/48×NVMe；缓存上限留给配置器。"
        ),
    },
    "PowerScale A200": {
        "manufacturer": "戴尔&易安信/DELL&EMC",
        "series": "PowerScale",
        "category_3": "分布式存储",
        "template_id": "T-SDS-NODE",
        "storage_family": "分布式存储",
        "media_type": "NL-SAS",
        "rack_units": 4.0,
        "max_drives": 60.0,
        "cache_gb": 64.0,
        "original_price": 400_000.0,
        "verify_status": "模型初算",
        "classify_basis": "PowerScale A200 归档节点平台；容量括号配置已并入别名。",
    },
    "PowerScale A2000": {
        "manufacturer": "戴尔&易安信/DELL&EMC",
        "series": "PowerScale",
        "category_3": "分布式存储",
        "template_id": "T-SDS-NODE",
        "storage_family": "分布式存储",
        "media_type": "NL-SAS",
        "rack_units": 4.0,
        "max_drives": 80.0,
        "cache_gb": 64.0,
        "original_price": 600_000.0,
        "verify_status": "模型初算",
        "classify_basis": "PowerScale A2000 高密归档节点平台；容量/PB 配置并入别名。",
    },
    "PowerScale A300": {
        "manufacturer": "戴尔&易安信/DELL&EMC",
        "series": "PowerScale",
        "category_3": "分布式存储",
        "template_id": "T-SDS-CLU3",
        "storage_family": "分布式存储",
        "media_type": "Hybrid",
        "rack_units": 4.0,
        "max_drives": 60.0,
        "cache_gb": 96.0,
        "original_price": 450_000.0,
        "verify_status": "模型初算",
        "classify_basis": "PowerScale A300 平台；容量括号配置并入别名。",
    },
    "PowerScale A3000": {
        "manufacturer": "戴尔&易安信/DELL&EMC",
        "series": "PowerScale",
        "category_3": "分布式存储",
        "template_id": "T-SDS-CLU3",
        "storage_family": "分布式存储",
        "media_type": "Hybrid",
        "rack_units": 4.0,
        "max_drives": 80.0,
        "cache_gb": 96.0,
        "original_price": 800_000.0,
        "verify_status": "模型初算",
        "classify_basis": "PowerScale A3000 高密平台；容量/PB 配置并入别名。",
    },
    "X2-R": {
        "manufacturer": "戴尔&易安信/DELL&EMC",
        "series": "XtremIO",
        "category_3": "SAN存储",
        "template_id": "T-AFA-M",
        "storage_family": "全闪阵列",
        "media_type": "SAS",
        "rack_units": 1.0,
        "original_price": 600_000.0,
        "verify_status": "模型初算",
        "classify_basis": "XtremIO X2-R 砖平台；括号盘容量为配置 SKU，已并入别名。",
    },
    "X2-T": {
        "manufacturer": "戴尔&易安信/DELL&EMC",
        "series": "XtremIO",
        "category_3": "SAN存储",
        "template_id": "T-AFA-M",
        "storage_family": "全闪阵列",
        "media_type": "SAS",
        "rack_units": 1.0,
        "original_price": 600_000.0,
        "verify_status": "模型初算",
        "classify_basis": "XtremIO X2-T 砖平台；括号盘容量为配置 SKU，已并入别名。",
    },
    "TS5012": {
        "manufacturer": "火蓝存储/hoodblue",
        "series": "TS",
        "category_3": "SAN存储",
        "template_id": "T-HYB-M",
        "storage_family": "混合阵列",
        "media_type": "Hybrid",
        "rack_units": 2.0,
        "max_drives": 12.0,
        "cache_gb": 32.0,
        "original_price": 50_000.0,
        "verify_status": "模型初算",
        "classify_basis": "火蓝 TS5012 12 盘位平台；TB 后缀为配置示例。",
    },
    "TS5024": {
        "manufacturer": "火蓝存储/hoodblue",
        "series": "TS",
        "category_3": "SAN存储",
        "template_id": "T-HYB-M",
        "storage_family": "混合阵列",
        "media_type": "Hybrid",
        "rack_units": 4.0,
        "max_drives": 24.0,
        "cache_gb": 256.0,
        "original_price": 90_000.0,
        "verify_status": "模型初算",
        "classify_basis": "火蓝 TS5024 24 盘位平台。",
    },
    "TS5036": {
        "manufacturer": "火蓝存储/hoodblue",
        "series": "TS",
        "category_3": "SAN存储",
        "template_id": "T-HYB-M",
        "storage_family": "混合阵列",
        "media_type": "Hybrid",
        "rack_units": 4.0,
        "max_drives": 36.0,
        "cache_gb": 256.0,
        "original_price": 120_000.0,
        "verify_status": "模型初算",
        "classify_basis": "火蓝 TS5036 36 盘位平台。",
    },
    "TS5048": {
        "manufacturer": "火蓝存储/hoodblue",
        "series": "TS",
        "category_3": "SAN存储",
        "template_id": "T-HYB-M",
        "storage_family": "混合阵列",
        "media_type": "Hybrid",
        "rack_units": 4.0,
        "max_drives": 48.0,
        "cache_gb": 256.0,
        "original_price": 160_000.0,
        "verify_status": "模型初算",
        "classify_basis": "火蓝 TS5048 48 盘位平台。",
    },
    "TS5060": {
        "manufacturer": "火蓝存储/hoodblue",
        "series": "TS",
        "category_3": "SAN存储",
        "template_id": "T-HYB-M-CAP",
        "storage_family": "混合阵列",
        "media_type": "Hybrid",
        "rack_units": 4.0,
        "max_drives": 60.0,
        "cache_gb": 256.0,
        "original_price": 180_000.0,
        "verify_status": "模型初算",
        "classify_basis": "火蓝 TS5060 60 盘位大容量平台；纠正原 720TB 行误挂 T-NAS-RACK。",
    },
    "FA-X20R2-ETH": {
        "manufacturer": "Pure Storage/Pure storage",
        "series": "FA",
        "category_3": "SAN存储",
        "template_id": "T-AFA-M",
        "storage_family": "全闪阵列",
        "media_type": "NVMe",
        "rack_units": 3.0,
        "original_price": 140_000.0,
        "verify_status": "模型初算",
        "classify_basis": "Pure FlashArray X20 R2 ETH 平台；去掉 19.2TB 容量后缀。",
    },
    "DXi V1000": {
        "manufacturer": "昆腾/Quantum",
        "series": "DXi-V",
        "category_3": "备份一体机",
        "template_id": "T-BKP-E",
        "storage_family": "备份一体机",
        "original_price": 14_175.0,
        "verify_status": "模型初算",
        "classify_basis": "Quantum DXi V1000 平台；去掉 1TB 容量后缀。",
    },
    "StorCenter px4-300d": {
        "manufacturer": "艾美加/Aimeijia",
        "series": "StorCenter",
        "category_3": "SAN存储",
        "template_id": "T-HYB-E",
        "storage_family": "混合阵列",
        "original_price": 68_000.0,
        "verify_status": "模型初算",
        "classify_basis": "StorCenter px4-300d 平台；去掉 12TB；由 T-HYB-M 降为入门混合 T-HYB-E。",
    },
}


def map_capacity_to_platform(model: str) -> str:
    m = model.strip()
    if m.startswith("FlashSystem 5200"):
        return "FlashSystem 5200"
    if m.startswith("FlashSystem 7300"):
        return "FlashSystem 7300"
    if m.startswith("FlashSystem 9500"):
        return "FlashSystem 9500"
    if m.startswith("PowerScale A2000"):
        return "PowerScale A2000"
    if m.startswith("PowerScale A200"):
        return "PowerScale A200"
    if m.startswith("PowerScale A3000"):
        return "PowerScale A3000"
    if m.startswith("PowerScale A300"):
        return "PowerScale A300"
    if m.startswith("X2-R"):
        return "X2-R"
    if m.startswith("X2-T"):
        return "X2-T"
    mm = re.match(r"(TS50(?:12|24|36|48|60))-RP-", m)
    if mm:
        return mm.group(1)
    if m.startswith("FA-X20R2"):
        return "FA-X20R2-ETH"
    if m.startswith("DXi V1000"):
        return "DXi V1000"
    if m.startswith("StorCenter px4-300d"):
        return "StorCenter px4-300d"
    raise RuntimeError(f"unmapped capacity model: {m}")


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


def load_capacity_rows(db) -> List[StorageDevice]:
    """44 TB 类 + PowerScale *PB* 未归档行。"""
    rows = (
        db.query(StorageDevice)
        .filter(
            StorageDevice.is_archived.is_(False),
            text(
                "model ~* '([[:digit:]]+(\\.[[:digit:]]+)?[[:space:]]*TB|"
                "全闪存[[:digit:]]|混合[[:digit:]]|硬盘[[:digit:]]|"
                "\\([[:digit:].]+PB\\))'"
            ),
            ~StorageDevice.model.op("~*")("FlashSystem 5015|FlashSystem 5045"),
        )
        .order_by(StorageDevice.id)
        .all()
    )
    return rows


def is_pure_platform_name(model: str) -> bool:
    """容量行：名称本身不是裸平台名。"""
    return model not in PLATFORM_SPEC


def next_ids(db) -> Tuple[int, str]:
    max_seq = db.execute(text("SELECT COALESCE(MAX(seq_no), 0) FROM storage_device")).scalar()
    max_sid_n = db.execute(text(
        "SELECT COALESCE(MAX(CAST(substring(standard_id from 5) AS int)), 0) "
        "FROM storage_device WHERE standard_id ~ '^STO-[0-9]+$'"
    )).scalar()
    return int(max_seq) + 1, f"STO-{int(max_sid_n) + 1:05d}"


def find_platform(db, name: str) -> Optional[StorageDevice]:
    # 精确平台名且未归档；不要命中容量行
    rows = (
        db.query(StorageDevice)
        .filter(StorageDevice.model == name, StorageDevice.is_archived.is_(False))
        .all()
    )
    for d in rows:
        if d.model == name and name in PLATFORM_SPEC:
            # 若 name 本身是平台规划名，且行不是「带容量」的，直接用
            if not re.search(
                r"(\d+(\.\d+)?\s*TB|全闪存\d|混合\d|硬盘\d|\(\d+(\.\d+)?PB\))",
                d.model,
                re.I,
            ):
                return d
    # 精确匹配裸名
    return (
        db.query(StorageDevice)
        .filter(StorageDevice.model == name, StorageDevice.is_archived.is_(False))
        .first()
    )


def ensure_platform(db, name: str, spec: Dict[str, Any]) -> StorageDevice:
    existing = find_platform(db, name)
    if existing is not None and not re.search(
        r"(\d+(\.\d+)?\s*TB|全闪存\d|混合\d|硬盘\d|\(\d+(\.\d+)?PB\))",
        existing.model,
        re.I,
    ):
        d = existing
    else:
        seq, sid = next_ids(db)
        d = StorageDevice(
            seq_no=seq,
            standard_id=sid,
            manufacturer=spec["manufacturer"],
            series=spec.get("series") or "",
            model=name,
            category_3=spec.get("category_3") or "SAN存储",
            is_archived=False,
            bom_complete=True,
            alias=None,
        )
        db.add(d)
        db.flush()
        print(f"created platform {name} id={d.id} {d.standard_id}")

    for k in (
        "template_id", "storage_family", "media_type", "rack_units",
        "max_drives", "cache_gb", "max_controllers", "controller_basis",
        "classify_basis", "verify_status",
    ):
        if k in spec:
            setattr(d, k, spec[k])
    if "original_price" in spec and (d.original_price is None or spec.get("existing") is not True):
        # 新建行写原价；已存在平台保留原价
        if existing is None or existing.id != d.id:
            d.original_price = spec["original_price"]
    return d


def merge_alias(plat: StorageDevice, names: List[str]) -> None:
    existing = [x for x in (plat.alias or "").split(";") if x.strip()]
    merged: List[str] = []
    seen = set()
    for n in existing + names:
        n = n.strip()
        if n and n not in seen and n != plat.model:
            seen.add(n)
            merged.append(n)
    plat.alias = ";".join(merged)


def price_of(ctx, d: StorageDevice) -> Dict[str, Any]:
    r = ctx.compute_device(d)
    return {
        "id": d.id,
        "model": d.model,
        "template_id": d.template_id,
        "std": r.get("standard_price"),
        "full": r.get("full_price"),
        "bom_source": r.get("bom_source"),
    }


def apply_all(db) -> Dict[str, Any]:
    caps = load_capacity_rows(db)
    # 分组
    groups: Dict[str, List[StorageDevice]] = {}
    for d in caps:
        plat = map_capacity_to_platform(d.model)
        groups.setdefault(plat, []).append(d)

    missing = set(groups) - set(PLATFORM_SPEC)
    if missing:
        raise RuntimeError(f"platforms missing from PLATFORM_SPEC: {sorted(missing)}")

    # before snapshots for platforms we care about
    ctx0 = load_storage_context(db)
    before: Dict[str, Any] = {}
    for name in PLATFORM_SPEC:
        ex = find_platform(db, name)
        if ex and not re.search(r"(TB|PB|全闪存\d)", ex.model, re.I):
            before[name] = price_of(ctx0, ex)
        else:
            before[name] = None

    # also successor refs
    for name in ("FlashSystem 5600", "FlashSystem 7600", "FlashSystem 9600"):
        ex = db.query(StorageDevice).filter(StorageDevice.model == name, StorageDevice.is_archived.is_(False)).first()
        if ex:
            before[name] = price_of(ctx0, ex)

    platforms: Dict[str, StorageDevice] = {}
    for name, spec in PLATFORM_SPEC.items():
        platforms[name] = ensure_platform(db, name, spec)

    archived = []
    for pname, devices in groups.items():
        plat = platforms[pname]
        names = []
        for d in devices:
            # 若某行 model 恰好等于平台名（不应发生），跳过归档
            if d.model == pname:
                continue
            d.is_archived = True
            d.archive_reason = ARCHIVE_REASON.format(platform=pname)
            names.append(d.model)
            archived.append({"id": d.id, "model": d.model, "platform": pname})
        merge_alias(plat, names)

    db.flush()
    ctx = load_storage_context(db)
    after = {name: price_of(ctx, platforms[name]) for name in platforms}
    for name in ("FlashSystem 5600", "FlashSystem 7600", "FlashSystem 9600"):
        ex = db.query(StorageDevice).filter(StorageDevice.model == name, StorageDevice.is_archived.is_(False)).first()
        if ex:
            after[name] = price_of(ctx, ex)

    return {
        "before": before,
        "after": after,
        "archived": archived,
        "platforms": platforms,
        "groups": {k: [x.model for x in v] for k, v in groups.items()},
    }


def verify_tiers(after: Dict[str, Any]) -> List[str]:
    errors = []
    s5200 = after["FlashSystem 5200"]["std"]
    s7300 = after["FlashSystem 7300"]["std"]
    s9500 = after["FlashSystem 9500"]["std"]
    if not (s5200 < s7300 < s9500):
        errors.append(f"IBM ladder fail: 5200={s5200} 7300={s7300} 9500={s9500}")
    # 前代不高于后继
    s5600 = (after.get("FlashSystem 5600") or {}).get("std")
    s7600 = (after.get("FlashSystem 7600") or {}).get("std")
    s9600 = (after.get("FlashSystem 9600") or {}).get("std")
    if s5600 is not None and s5200 > s5600:
        errors.append(f"5200 {s5200} > 5600 {s5600}")
    if s7600 is not None and s7300 > s7600:
        errors.append(f"7300 {s7300} > 7600 {s7600}")
    if s9600 is not None and s9500 > s9600:
        errors.append(f"9500 {s9500} > 9600 {s9600}")
    # 期望量级
    if abs(s5200 - 318400) > 1:
        errors.append(f"5200 expected ~318400 got {s5200}")
    if abs(s7300 - 801600) > 1:
        errors.append(f"7300 expected ~801600 got {s7300}")
    if abs(s9500 - 2717200) > 1:
        errors.append(f"9500 expected ~2717200 got {s9500}")
    return errors


def print_report(result: Dict[str, Any]) -> None:
    print("\n=== PLATFORM BEFORE -> AFTER ===")
    for name in sorted(PLATFORM_SPEC):
        b = result["before"].get(name)
        a = result["after"][name]
        if b:
            print(
                f"{name}: id {b['id']}->{a['id']} tpl {b['template_id']}->{a['template_id']} "
                f"std {b['std']}->{a['std']} full {b['full']}->{a['full']}"
            )
        else:
            print(
                f"{name}: NEW id={a['id']} tpl={a['template_id']} std={a['std']} full={a['full']}"
            )
    print("\n=== SUCCESSORS ===")
    for name in ("FlashSystem 5600", "FlashSystem 7600", "FlashSystem 9600"):
        a = result["after"].get(name)
        if a:
            print(f"{name}: tpl={a['template_id']} std={a['std']}")
    print(f"\narchived={len(result['archived'])}")


def write_result_xlsx(result: Dict[str, Any], path: Path) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Font

    wb = Workbook()
    ws = wb.active
    ws.title = "平台改前改后"
    ws.append(["平台", "动作", "id前", "id后", "模板前", "模板后", "标准价前", "标准价后", "满配前", "满配后"])
    for name in sorted(PLATFORM_SPEC):
        b = result["before"].get(name) or {}
        a = result["after"][name]
        ws.append([
            name,
            "新建" if not b else "更新",
            b.get("id"), a["id"],
            b.get("template_id"), a["template_id"],
            b.get("std"), a["std"],
            b.get("full"), a["full"],
        ])
    ws2 = wb.create_sheet("归档容量行")
    ws2.append(["id", "model", "platform", "archive_reason"])
    for r in result["archived"]:
        ws2.append([r["id"], r["model"], r["platform"], ARCHIVE_REASON.format(platform=r["platform"])])
    ws3 = wb.create_sheet("档位校验")
    ws3.append(["检查", "结果"])
    a = result["after"]
    checks = [
        ("5200<7300<9500", f"{a['FlashSystem 5200']['std']} < {a['FlashSystem 7300']['std']} < {a['FlashSystem 9500']['std']}"),
        ("5200<=5600", f"{a['FlashSystem 5200']['std']} <= {(a.get('FlashSystem 5600') or {}).get('std')}"),
        ("7300<=7600", f"{a['FlashSystem 7300']['std']} <= {(a.get('FlashSystem 7600') or {}).get('std')}"),
        ("9500<=9600", f"{a['FlashSystem 9500']['std']} <= {(a.get('FlashSystem 9600') or {}).get('std')}"),
        ("归档条数", len(result["archived"])),
    ]
    for k, v in checks:
        ws3.append([k, v])
    for col in ws.columns:
        for cell in col:
            cell.font = Font(name="Arial", size=10)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    print(f"wrote {path}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        if not args.apply:
            result = apply_all(db)
            print_report(result)
            errs = verify_tiers(result["after"])
            if errs:
                print("VERIFY FAIL:")
                for e in errs:
                    print(" ", e)
                db.rollback()
                return 2
            print("VERIFY OK (dry-run)")
            db.rollback()
            return 0

        dump_dir = ROOT / "backups"
        dump_dir.mkdir(parents=True, exist_ok=True)
        pg_dump(dump_dir / "device_inventory_ai_quote_test_before_capacity47_20261213.dump")

        result = apply_all(db)
        db.commit()
        print("committed")
        # re-read after commit
        db.expire_all()
        ctx = load_storage_context(db)
        for name, plat in result["platforms"].items():
            d = db.get(StorageDevice, plat.id)
            result["after"][name] = price_of(ctx, d)
        for name in ("FlashSystem 5600", "FlashSystem 7600", "FlashSystem 9600"):
            ex = db.query(StorageDevice).filter(StorageDevice.model == name, StorageDevice.is_archived.is_(False)).first()
            if ex:
                result["after"][name] = price_of(ctx, ex)

        print_report(result)
        errs = verify_tiers(result["after"])
        write_result_xlsx(result, ROOT / "outputs" / "容量型号归并写库结果_20261213.xlsx")
        if errs:
            print("VERIFY FAIL:")
            for e in errs:
                print(" ", e)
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
