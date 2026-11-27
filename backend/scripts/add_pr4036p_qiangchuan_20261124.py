"""按强川页新增宝德 PR4036P 主机定价（2026-11-24）。

页面 https://www.qiangchuan.com/item/2712.html 型号为 PR4036P，不是 PR-4036P4。
4U，芯片组 C621，最多 2 颗至强可扩展，16 个 DDR4 槽，最大 36 个 3.5 寸。
参数表处理器系列为铜牌 3106，档次取入门，沿用已有键 CPU-3106。
概述里的最高 28 核不改档次。促销配置和 86200 不写入原价。
挂已有库存 5782110，不改库存分类。PR-4036P4（766）不改。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/add_pr4036p_qiangchuan_20261124.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.device_inventory import DeviceInventory  # noqa: E402
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct  # noqa: E402
from app.models.lenovo_framework import LenovoFrameworkModel  # noqa: E402
from app.models.server_pricing import ServerDevice, ServerDeviceAdjustment, ServerDeviceImage  # noqa: E402
from app.routers.lenovo_framework import normalize_alias  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402
from app.server_pricing.config_parser import ModelIndex  # noqa: E402

MFR = "宝德/PowerLeader"
MODEL = "PR4036P"
HYPHEN = "PR-4036P"
STANDARD_ID = "POWE-H0151"
INVENTORY_ID = 5782110
SPEC_ID = 6537
PAGE = "https://www.qiangchuan.com/item/2712.html"
FIELDS = (
    ("形态", "4U 机架式大数据存储服务器。高 178mm × 宽 437mm × 深 700mm。最低配置毛重约 35kg"),
    ("处理器", "最多 2 颗英特尔至强可扩展处理器，单颗最高 28 核。芯片组 Intel C621。参数表处理器系列为铜牌，标配 2 颗铜牌 3106"),
    ("内存", "16 个 DIMM，支持 2133/2400/2666MHz DDR4 RDIMM，最大 2TB。标配 2 根 32GB 2666"),
    (
        "硬盘",
        "最大支持 36 个 3.5 寸 SATA/SAS/SSD：前置 24 个热插拔，后置 12 个。"
        "后置可选 4 个 NVMe；概述另写后部最多 6 个 NVMe。"
        "可选后置 2 个 2.5 寸热插拔，可选内置 2 个 2.5 寸 NVMe。"
        "盘位按 36 个 3.5 寸记录，未把可选 2.5 寸相加。标配 24 块 8TB",
    ),
    (
        "扩展",
        "最大 7 个 PCI-E 3.0 半高槽，两种布局：4 个 x16 加 2 个 x8，或 3 个 x16 加 4 个 x8。"
        "1 个 M.2（PCI-E 3.0 x4）。板载 2 个千兆网口，1 个千兆管理口",
    ),
    ("电源", "标配 2 个 1280W 白金。概述写 1+1 冗余、95% 转换效率，可选 -48V 1010W"),
    ("管理", "IPMI 2.0，1 个 1000Mbps 管理口，集成 iKVM"),
)
RAW_ALIASES = (
    "PR4036P",
    "PR-4036P",
    "PowerLeader PR4036P",
    "宝德PR4036P",
    "宝德 PR4036P",
)
NOTE = (
    "2026-11-24 按强川页新增主机定价。"
    "页面型号 PR4036P。库存原名 PR-4036P 保留为别名，库存分类未改。"
    "16 槽，盘位 36。档次按参数表铜牌取入门，最高 28 核未升档。"
    "促销价 86200 含 24 块硬盘，未写入原价。PR-4036P4 未改"
)


def _append(note: str | None, extra: str) -> str:
    if extra in (note or ""):
        return note or extra
    return "；".join(x for x in (note, extra) if x)


def _aliases(text: str | None) -> list[str]:
    return [a.strip() for a in (text or "").replace(";", "；").split("；") if a.strip()]


def _keep_p4(db) -> None:
    row = db.get(ServerDevice, 766)
    if (
        row is None
        or row.model != "PR-4036P4"
        or row.standard_id != "POWE-H0104"
        or row.template_id != "T-R4-2S-D4"
        or row.generation != "CL"
        or row.memory_slots is not None
        or row.max_drives != 9
        or row.rack_units != 4
        or row.spec_product_id != 1406
    ):
        raise SystemExit("PR-4036P4（766）被改动，未改")
    spec = db.get(DeviceSpecProduct, 1406)
    if spec is None or (spec.field_count or 0) != 0:
        raise SystemExit("PR-4036P4 规格被改动，未改")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        _keep_p4(db)
        inventory = db.get(DeviceInventory, INVENTORY_ID)
        if inventory is None or (inventory.manufacturer or "").strip() != MFR or (inventory.model_number or "").strip() != HYPHEN:
            raise SystemExit(f"库存 {INVENTORY_ID} 不是 {HYPHEN}，未改")
        if (inventory.secondary_category or "").strip() != "存储设备":
            raise SystemExit("库存分类已变，未改")
        spec = db.get(DeviceSpecProduct, SPEC_ID)
        if spec is None or (spec.manufacturer or "").strip() != MFR or (spec.model or "").strip() not in (HYPHEN, MODEL):
            raise SystemExit(f"规格 {SPEC_ID} 不是该型号，未改")
        taken = db.query(ServerDevice).filter_by(standard_id=STANDARD_ID).one_or_none()
        device = db.query(ServerDevice).filter_by(manufacturer=MFR, model=MODEL).one_or_none()
        if taken is not None and (device is None or taken.id != device.id):
            raise SystemExit(f"{STANDARD_ID} 已被 {taken.model} 占用，未改")
        other = db.query(ServerDevice).filter(ServerDevice.manufacturer == MFR, ServerDevice.model == HYPHEN).count()
        if other:
            raise SystemExit(f"已有独立的 {HYPHEN} 定价行，未改")
        storage_frame = db.get(LenovoFrameworkModel, 19464)
        if storage_frame is None or storage_frame.model != HYPHEN or storage_frame.device_category != "存储":
            raise SystemExit("存储匹配行 19464 不在，未改")

        if device is None:
            device = ServerDevice(
                standard_id=STANDARD_ID,
                manufacturer=MFR,
                series="PR",
                model=MODEL,
                alias=HYPHEN,
                category_1="硬件",
                category_2="主机设备",
                category_3="X86服务器",
                machine_class="主流机架(1-2路)",
                machine_type="机架服务器",
                template_id="T-R4-2S-D4",
                tier="入门",
                device_grade="低",
                generation="SKL",
                generation_basis="规格处理器",
                rack_units=4,
                verify_status="人工核实",
                cpu_sockets=2,
                memory_slots=16,
                max_drives=36,
                source_url=PAGE,
                official_definition="4U 机架式大数据存储服务器，最多 2 颗至强可扩展，16 个 DDR4 槽，最多 36 个 3.5 寸",
                spec_product_id=SPEC_ID,
                spec_match_method="人工核对",
                correction_note=NOTE,
            )
            db.add(device)
            db.flush()
            print(f"新增 {MODEL}（{device.id}，{STANDARD_ID}）")
        names = _aliases(device.alias)
        if HYPHEN not in names:
            names.append(HYPHEN)
        device.alias = "；".join(names)
        device.template_id = "T-R4-2S-D4"
        device.machine_class = "主流机架(1-2路)"
        device.tier = "入门"
        device.device_grade = "低"
        device.generation = "SKL"
        device.generation_basis = "规格处理器"
        device.rack_units = 4
        device.cpu_sockets = 2
        device.memory_slots = 16
        device.max_drives = 36
        device.verify_status = "人工核实"
        device.spec_match_method = "人工核对"
        device.source_url = PAGE
        device.spec_product_id = SPEC_ID
        device.official_definition = "4U 机架式大数据存储服务器，最多 2 颗至强可扩展，16 个 DDR4 槽，最多 36 个 3.5 寸"
        device.correction_note = _append(device.correction_note, NOTE)
        extras = (
            db.query(ServerDeviceAdjustment).filter_by(standard_id=STANDARD_ID).count()
            + db.query(ServerDeviceImage).filter_by(standard_id=STANDARD_ID).count()
        )
        if extras:
            raise SystemExit(f"标准ID {STANDARD_ID} 还有调整或图片，未改")

        spec.model = MODEL
        spec.collection_result = "已提取"
        spec.site = "www.qiangchuan.com"
        spec.page_url = PAGE
        spec.collect_date = "2026-11-24"
        spec.channel_type = "经销商"
        spec.channel_note = "强川页型号 PR4036P。盘位取最大 36 个 3.5 寸，未把可选 2.5 寸相加。促销价未写入"
        existing = {row.field_name for row in db.query(DeviceSpecField).filter_by(product_id=SPEC_ID)}
        added = 0
        for order, (name, value) in enumerate(FIELDS, 1):
            if name in existing:
                continue
            db.add(DeviceSpecField(product_id=SPEC_ID, field_name=name, field_value=value, sort_order=order))
            added += 1
        spec.field_count = len(existing) + added
        inventory.rack_height_u = 4
        if "4U" not in (inventory.remarks or ""):
            inventory.remarks = _append(inventory.remarks, "强川页为 4U 机架服务器，分类未改")

        frame = db.query(LenovoFrameworkModel).filter_by(brand=MFR, model=MODEL, device_category="服务器").one_or_none()
        if frame is None:
            frame = LenovoFrameworkModel(
                device_category="服务器",
                brand=MFR,
                series="PR",
                model=MODEL,
                source="user_confirmed",
                source_ref_id=INVENTORY_ID,
                aliases=[],
                notes="强川页，挂库存 5782110。存储分类的 PR-4036P 匹配行未改",
            )
            db.add(frame)
            db.flush()
            print(f"新增报价匹配 {frame.id}")
        wanted = []
        for raw in RAW_ALIASES:
            key = normalize_alias(raw)
            if key and key not in wanted:
                wanted.append(key)
        current = list(frame.aliases or [])
        missing = [key for key in wanted if key not in current]
        for key in missing:
            occupied = (
                db.query(LenovoFrameworkModel)
                .filter(
                    LenovoFrameworkModel.device_category == "服务器",
                    LenovoFrameworkModel.id != frame.id,
                    LenovoFrameworkModel.aliases.contains([key]),
                )
                .first()
            )
            if occupied is not None:
                raise SystemExit(f"匹配表 {occupied.id}（{occupied.model}）已占用别名 {key}，未改")
        if missing:
            frame.aliases = current + missing
            print(f"报价匹配别名增加 {len(missing)} 条")

        if device.memory_slots != 16 or device.max_drives != 36 or device.cpu_sockets != 2 or device.generation != "SKL" or device.tier != "入门":
            raise SystemExit("机箱字段未按页面落上，未改")
        db.flush()
        priced = build_context(db).compute_device(device)
        if priced.get("reference_price") != 66000 or priced.get("cpu_pn") != "CPU-3106" or priced.get("cpu_qty") != 2:
            raise SystemExit(f"计价 CPU 变成 {priced.get('cpu_pn')} × {priced.get('cpu_qty')}，未改")
        _keep_p4(db)
        if storage_frame.model != HYPHEN or storage_frame.device_category != "存储":
            raise SystemExit("存储匹配行被误改，未改")
        index = ModelIndex(db.query(ServerDevice.id, ServerDevice.model, ServerDevice.alias).all())
        for text, how in ((MODEL, "型号"), (HYPHEN, "别名")):
            hit, got = index.match(text)
            if hit != device.id or got != how:
                raise SystemExit(f"匹配结果 {text}={hit}/{got}，未改")
        if index.match("PR-4036P4") != (766, "型号"):
            raise SystemExit("PR-4036P4 匹配被误改，未改")
        print(
            f"宝德 {MODEL}：4U，内存槽 16，盘位 36，规格字段 {spec.field_count} 个；"
            f"参考价 {priced.get('reference_price')}，{priced.get('cpu_pn')} × {priced.get('cpu_qty')} @ {priced.get('cpu_unit_price')}"
        )
        if args.apply:
            db.commit()
            print("已写库")
        else:
            db.rollback()
            print("预览完成（未写库），加 --apply 写库")
    finally:
        db.close()


if __name__ == "__main__":
    main()
