"""宝德 PR-2908P 按天极网参数页录入（人工核对 763，2026-11-24）。

页面 https://product.yesky.com/product/1189/1189626/param.shtml
型号为 PR2908P。4U AI 加速服务器，最多 2 颗第三代至强、C621A，
最多 10 张全高全长双宽卡，最大 24 个 2.5 寸热插拔盘位。
页面没有内存槽数，槽数维持空。互斥盘位不相加。
高度 2U→4U，模板 T-R2-2S-D4→T-GPU8-D4，类别改为 AI服务器(8卡)，
代际 CL→ICX。库内没有十卡模板，10 张按 8 张以上双宽挂八卡模板，整机价不含加速卡。
PR-2906P 不改。默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/set_pr2908p_yesky_20261124.py [--apply]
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
MODEL = "PR-2908P"
DEVICE_ID = 763
STANDARD_ID = "POWE-H0098"
INVENTORY_ID = 5782104
FRAME_ID = 19458
SPEC_ID = 1402
PAGE = "https://product.yesky.com/product/1189/1189626/param.shtml"
FIELDS = (
    ("形态", "4U 机架，AI 加速计算服务器。高 178mm × 宽 437mm × 深 737mm。净重 29.7kg，毛重 45.3kg"),
    ("处理器", "最多 2 颗英特尔至强第三代可扩展处理器，TDP 最大 270W。芯片组 Intel C621A"),
    ("内存", "DDR4 3200/2933/2666 ECC RDIMM/LRDIMM，最大 12TB。支持 16 根 Intel Optane DCPMM 200 系列。页面未写内存槽数"),
    ("GPU", "最大支持 10 张全高全长双宽专业图形卡或加速卡"),
    (
        "硬盘",
        "最大支持 24 个 2.5 寸 SAS/SATA/NVMe 热插拔，默认 8 个 2.5 寸 NVMe U.2；"
        "可选内置 6 个 3.5 寸 SAS/SATA 热插拔。板载 2 个 M.2 NVMe 或 M.2 SATA。"
        "盘位按 24 个 2.5 寸热插拔记录，未把互斥配置相加",
    ),
    ("扩展", "12 个 PCI-E 4.0 x16 双宽；1 个 OCP 3.0 网卡插槽；可选 SAS RAID、HBA、HCA、HFI"),
    ("接口", "后部 2 个千兆 RJ45，1 个 VGA，2 个 USB 3.0，1 个 RJ45 管理口，1 个 COM"),
    ("电源", "2+2 冗余，96% Plus 钛金，电源数量 4 个，标配 2000W，220Vac。8 个重型风扇，电源模块自带风扇"),
    ("环境", "工作温度 10℃至 35℃，工作湿度 8%～90%。存储温度 -40℃～60℃，存储湿度 5%～95%"),
)
RAW_ALIASES = (
    "PR2908P",
    "PR-2908P",
    "PowerLeader PR2908P",
    "宝德PR2908P",
    "宝德 PR2908P",
)
NOTE = (
    "2026-11-24 按天极网参数页录入。"
    "高度 2→4，盘位 9→24，内存槽页面未写仍为空。"
    "模板 T-R2-2S-D4→T-GPU8-D4，类别改为 AI服务器(8卡)。"
    "页面最多 10 张 PCIe 双宽，库内按 8 张以上双宽挂八卡模板，整机价不含加速卡。"
    "代际 CL→ICX，依据改为规格处理器。页面型号 PR2908P 记为别名"
)


def _append(note: str | None, extra: str) -> str:
    if extra in (note or ""):
        return note or extra
    return "；".join(x for x in (note, extra) if x)


def _aliases(text: str | None) -> list[str]:
    return [a.strip() for a in (text or "").replace(";", "；").split("；") if a.strip()]


def _keep(db) -> None:
    other = db.get(ServerDevice, 762)
    if other is None or other.model != "PR-2906P" or other.generation != "SKL" or other.max_drives != 8:
        raise SystemExit("PR-2906P（762）不在，未改")
    spec = db.get(DeviceSpecProduct, 1401)
    if spec is None or (spec.field_count or 0) < 10:
        raise SystemExit("PR-2906P 规格字段不足，未改")
    later = db.get(ServerDevice, 766)
    if later is None or later.model != "PR-4036P4" or later.template_id != "T-R4-2S-D4":
        raise SystemExit("PR-4036P4（766）不在，未改")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        device = db.get(ServerDevice, DEVICE_ID)
        if device is None or device.manufacturer != MFR or device.model != MODEL or device.standard_id != STANDARD_ID:
            raise SystemExit(f"id {DEVICE_ID} 不是宝德 PR-2908P，未改")
        if (
            device.template_id not in ("T-R2-2S-D4", "T-GPU8-D4")
            or device.generation not in ("CL", "ICX")
            or device.tier != "高配"
            or device.cpu_sockets != 2
            or device.memory_slots is not None
            or device.max_drives not in (9, 24)
            or device.rack_units not in (2, 4)
            or device.spec_product_id != SPEC_ID
        ):
            raise SystemExit("PR-2908P 机箱字段已变，未改")
        inventory = db.get(DeviceInventory, INVENTORY_ID)
        spec = db.get(DeviceSpecProduct, SPEC_ID)
        frame = db.get(LenovoFrameworkModel, FRAME_ID)
        if inventory is None or (inventory.manufacturer or "").strip() != MFR or (inventory.model_number or "").strip() != MODEL:
            raise SystemExit(f"设备库 {INVENTORY_ID} 不是该型号，未改")
        if spec is None or (spec.manufacturer or "").strip() != MFR or (spec.model or "").strip() != MODEL:
            raise SystemExit(f"规格 {SPEC_ID} 不是该型号，未改")
        if frame is None or frame.brand != MFR or frame.model != MODEL or frame.device_category != "服务器":
            raise SystemExit(f"匹配表 {FRAME_ID} 不是该型号，未改")
        extras = (
            db.query(ServerDeviceAdjustment).filter_by(standard_id=STANDARD_ID).count()
            + db.query(ServerDeviceImage).filter_by(standard_id=STANDARD_ID).count()
        )
        if extras:
            raise SystemExit(f"标准ID {STANDARD_ID} 还有调整或图片，未改")
        _keep(db)

        device.template_id = "T-GPU8-D4"
        device.machine_class = "AI服务器(8卡)"
        device.generation = "ICX"
        device.generation_basis = "规格处理器"
        device.rack_units = 4
        device.max_drives = 24
        device.verify_status = "人工核实"
        device.spec_match_method = "人工核对"
        device.source_url = PAGE
        device.machine_type = "AI加速计算服务器"
        device.official_definition = "4U AI 加速计算服务器，最多 2 颗第三代至强，最多 10 张 PCIe 双宽卡。按八卡模板计价，不含加速卡"
        device.correction_note = _append(device.correction_note, NOTE)
        names = _aliases(device.alias)
        if "PR2908P" not in names:
            names.append("PR2908P")
        device.alias = "；".join(names)
        inventory.rack_height_u = 4
        if "4U" not in (inventory.remarks or ""):
            inventory.remarks = _append(inventory.remarks, "4U，最多 10 张双宽卡，24 个 2.5 寸盘位")
        spec.collection_result = "已提取"
        spec.site = "product.yesky.com"
        spec.page_url = PAGE
        spec.collect_date = "2026-11-24"
        spec.channel_type = "媒体"
        spec.channel_note = "天极网参数页，型号 PR2908P。盘位取 24 个 2.5 寸热插拔，未把互斥配置相加。页面未写内存槽数"
        existing = {row.field_name for row in db.query(DeviceSpecField).filter_by(product_id=SPEC_ID)}
        added = 0
        for order, (name, value) in enumerate(FIELDS, 1):
            if name in existing:
                continue
            db.add(DeviceSpecField(product_id=SPEC_ID, field_name=name, field_value=value, sort_order=order))
            added += 1
        spec.field_count = len(existing) + added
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
                    LenovoFrameworkModel.id != FRAME_ID,
                    LenovoFrameworkModel.aliases.contains([key]),
                )
                .first()
            )
            if occupied is not None:
                raise SystemExit(f"匹配表 {occupied.id}（{occupied.model}）已占用别名 {key}，未改")
        if missing:
            frame.aliases = current + missing
            print(f"报价匹配别名增加 {len(missing)} 条")
        if device.memory_slots is not None or device.cpu_sockets != 2 or device.tier != "高配":
            raise SystemExit("写入时改动了页面没有的机箱字段，未改")
        db.flush()
        priced = build_context(db).compute_device(device)
        if priced.get("reference_price") != 190000 or priced.get("cpu_pn") != "CPU-6330" or priced.get("cpu_qty") != 2:
            raise SystemExit(f"计价 CPU 变成 {priced.get('cpu_pn')} × {priced.get('cpu_qty')}，未改")
        _keep(db)
        index = ModelIndex(db.query(ServerDevice.id, ServerDevice.model, ServerDevice.alias).all())
        for text, how in ((MODEL, "型号"), ("PR2908P", "别名")):
            hit, got = index.match(text)
            if hit != DEVICE_ID or got != how:
                raise SystemExit(f"匹配结果 {text}={hit}/{got}，未改")
        if index.match("PR-2906P") != (762, "型号"):
            raise SystemExit("PR-2906P 匹配被误改，未改")
        print(
            f"宝德 PR-2908P：4U，盘位 24，规格字段 {spec.field_count} 个；"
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
