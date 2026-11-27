"""新增惠普 DL110 Gen10 Plus（2026-11-24）。

用户给出 QuickSpecs《HPE ProLiant DL110 Gen10 Plus Telco server》（a50002566enw）。
文档型号是 Gen10 Plus，不是不带 Plus 的 Gen10。按库内 DL 命名写成 DL110 Gen10 Plus，
系列仍为 ProLiant DL。规格只取该手册：
1U 前出线短深机箱，1 路第 3 代至强可扩展，8 个 DDR4 槽，主板 4 个 M.2。
模板 T-R1-1S-D4，代际 ICX，档次标准。单路 ICX 沿用现有键 CPU-E-2336，不新建处理器键。
若裸名 DL110 仍独立存在则不动；已收成别名后重跑只核对正式型号。不写原价。默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/add_dl110_gen10_plus_20261124.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.device_inventory import DeviceInventory  # noqa: E402
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct  # noqa: E402
from app.models.lenovo_framework import LenovoFrameworkModel  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.routers.lenovo_framework import normalize_alias  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402

MFR = "惠普&慧与/HP&HPE"
MODEL = "DL110 Gen10 Plus"
STANDARD_ID = "HPHP-H0476"
BARE_ID = 966
PDF = "HPE ProLiant DL110 Gen10 Plus Telco server QuickSpecs-a50002566enw.pdf"
PDF_PATH = "/Users/yangkun/Downloads/" + PDF
RAW_ALIASES = (
    "DL110 Gen10 Plus",
    "ProLiant DL110 Gen10 Plus",
    "HPE ProLiant DL110 Gen10 Plus",
    "HPE ProLiant DL110 Gen10 Plus Telco server",
    "惠普 DL110 Gen10 Plus",
)
FIELDS = (
    ("形态", "1U 机架，前出线短深机箱。尺寸 4.29×44.16×43.18 cm（1.69×17.39×17 in）"),
    ("处理器", "最多 1 颗第 3 代英特尔至强可扩展处理器。型号第二位 x3xx 表示第 3 代"),
    (
        "内存",
        "8 个 DDR4 DIMM 槽，8 通道，每通道 1 条。"
        "LRDIMM 最大 1.0TB（8×128GB @ 3200 MT/s）；RDIMM 最大 512GB（8×64GB @ 3200 MT/s）。"
        "RDIMM 与 LRDIMM 不可混插",
    ),
    (
        "硬盘",
        "主板支持 4 个 M.2，外形 2280 或 22110，标配不带盘。"
        "SATA M.2 最大 3.84TB（4×960GB）；NVMe M.2 最大 7.68TB（4×1.92TB）",
    ),
    (
        "扩展",
        "主转接卡标配 2 个 PCIe 4.0 x16 FHHL。"
        "副转接卡为选件，可再加 1 个 PCIe 4.0 x16 FHHL。另有 1 个 OCP 3.0",
    ),
    (
        "电源",
        "最多 2 个，可冗余，反向气流。"
        "可选 700W -48VDC Flex Slot、700W Platinum 交流 Flex Slot、900W–1000W Titanium 交流",
    ),
    (
        "重量",
        "最小 9.62 kg：1 处理器、1 主转接卡、1 内存、1 块 M.2、1 电源。"
        "最大 11.4 kg：1 处理器、2 转接卡、8 内存、4 块 M.2、2 电源",
    ),
    ("管理", "板载 iLO 5"),
)
NOTE = (
    "2026-11-24 按用户提供的 QuickSpecs a50002566enw 新增。"
    "文档型号为 HPE ProLiant DL110 Gen10 Plus，不带 Plus 的 Gen10 未建。"
    "裸名 DL110 未收成别名。单路 ICX 沿用 CPU-E-2336，未新建第 3 代至强可扩展单路键"
)


def _append(note: str | None, extra: str) -> str:
    if extra in (note or ""):
        return note or extra
    return "；".join(x for x in (note, extra) if x)


def _bare(db) -> None:
    row = db.get(ServerDevice, BARE_ID)
    if row is None:
        canon = db.query(ServerDevice).filter_by(manufacturer=MFR, model=MODEL).one_or_none()
        names = [a.strip() for a in (canon.alias or "").replace(";", "；").split("；")] if canon is not None else []
        if canon is None or "DL110" not in names:
            raise SystemExit("裸名 DL110（966）不在，且未收成 DL110 Gen10 Plus 的别名，未改")
        return
    if row.manufacturer != MFR or row.model != "DL110":
        raise SystemExit("id 966 不是裸名 DL110，未改")
    if (
        row.template_id != "T-2U2S-D4"
        or row.generation != "CL"
        or row.cpu_sockets != 2
        or row.memory_slots != 24
        or row.max_drives != 4
        or row.rack_units != 2
        or row.tier != "入门"
        or row.spec_product_id != 459
        or (row.alias or "").strip()
    ):
        raise SystemExit("裸名 DL110（966）已被改动，未改")


def _wanted() -> list[str]:
    keys = []
    for raw in RAW_ALIASES:
        key = normalize_alias(raw)
        if key and key not in keys:
            keys.append(key)
    return keys


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        _bare(db)
        device = db.query(ServerDevice).filter_by(manufacturer=MFR, model=MODEL).one_or_none()
        inventory = db.query(DeviceInventory).filter_by(manufacturer=MFR, model_number=MODEL).one_or_none()
        frame = db.query(LenovoFrameworkModel).filter_by(brand=MFR, model=MODEL).one_or_none()
        spec = db.query(DeviceSpecProduct).filter_by(manufacturer=MFR, model=MODEL).one_or_none()
        present = [device is not None, inventory is not None, frame is not None, spec is not None]
        if any(present) and not all(present):
            raise SystemExit("DL110 Gen10 Plus 只建了一部分，未改")
        if device is None:
            taken = db.query(ServerDevice).filter_by(standard_id=STANDARD_ID).first()
            if taken is not None:
                raise SystemExit(f"{STANDARD_ID} 已被 {taken.model} 占用，未改")
            spec = DeviceSpecProduct(
                batch="主机-惠普慧与",
                source="用户提供",
                manufacturer=MFR,
                series="ProLiant DL",
                model=MODEL,
                device_category="主机",
                collection_result="已提取",
                site="用户提供的 QuickSpecs",
                page_url=PDF_PATH,
                collect_date="2026-11-24",
                channel_type="手册",
                channel_note="文档编号 a50002566enw，页眉为 HPE ProLiant DL110 Gen10 Plus Telco server，标注 RETIRED",
                pdf_filename=PDF,
                field_count=0,
            )
            db.add(spec)
            db.flush()
            for order, (name, value) in enumerate(FIELDS, 1):
                db.add(DeviceSpecField(product_id=spec.id, field_name=name, field_value=value, sort_order=order))
            spec.field_count = len(FIELDS)
            now = datetime.now()
            inventory = DeviceInventory(
                manufacturer_id=1121,
                manufacturer_name=MFR,
                manufacturer=MFR,
                model_number=MODEL,
                primary_category="硬件",
                secondary_category="主机设备",
                tertiary_category="X86服务器",
                device_grade="低",
                device_series="Proliant DL",
                rack_height_u=1,
                created_at=now,
                updated_at=now,
            )
            db.add(inventory)
            db.flush()
            frame = LenovoFrameworkModel(
                device_category="服务器",
                brand=MFR,
                series="Proliant DL",
                model=MODEL,
                source="user_confirmed",
                source_ref_id=inventory.id,
                aliases=[],
            )
            db.add(frame)
            device = ServerDevice(
                standard_id=STANDARD_ID,
                manufacturer=MFR,
                series="ProLiant DL",
                model=MODEL,
                alias="ProLiant DL110 Gen10 Plus",
                category_1="硬件",
                category_2="主机设备",
                category_3="X86服务器",
                machine_class="入门单路",
                template_id="T-R1-1S-D4",
                tier="标准",
                generation="ICX",
                generation_basis="规格处理器",
                rack_units=1,
                device_grade="低",
                verify_status="人工核实",
                cpu_sockets=1,
                memory_slots=8,
                max_drives=4,
                source_url=PDF_PATH,
                official_definition="1U 前出线短深机架，1 路第 3 代至强可扩展，8 个 DDR4 槽，4 个 M.2",
                spec_product_id=spec.id,
                spec_match_method="人工核对",
                machine_type="入门机架服务器",
            )
            db.add(device)
            print(f"新增 {MODEL}（{STANDARD_ID}）")
        else:
            print(f"{MODEL} 已在（{device.id}，{device.standard_id}）")
        if (
            device.template_id != "T-R1-1S-D4"
            or device.generation != "ICX"
            or device.generation_basis != "规格处理器"
            or device.cpu_sockets != 1
            or device.memory_slots != 8
            or device.max_drives != 4
            or device.rack_units != 1
            or device.tier != "标准"
            or device.machine_class != "入门单路"
            or device.spec_product_id != spec.id
        ):
            raise SystemExit("DL110 Gen10 Plus 规格与手册不一致，未改")
        if "DL110；" in (device.alias or "") or (device.alias or "").strip() in {"DL110", "ProLiant DL110 Gen10"}:
            raise SystemExit("别名把裸名或去掉 Plus 的型号收进来了，未改")
        device.correction_note = _append(device.correction_note, NOTE)
        names = [a.strip() for a in (device.alias or "").replace(";", "；").split("；") if a.strip()]
        if "ProLiant DL110 Gen10 Plus" not in names:
            device.alias = "；".join(names + ["ProLiant DL110 Gen10 Plus"])
        existing = {row.field_name for row in db.query(DeviceSpecField).filter_by(product_id=spec.id)}
        added = 0
        for order, (name, value) in enumerate(FIELDS, 1):
            if name in existing:
                continue
            db.add(DeviceSpecField(product_id=spec.id, field_name=name, field_value=value, sort_order=order))
            added += 1
        spec.field_count = len(existing) + added
        spec.collection_result = "已提取"
        spec.page_url = PDF_PATH
        spec.channel_type = "手册"
        wanted = _wanted()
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
        db.flush()
        priced = build_context(db).compute_device(device)
        if priced.get("cpu_pn") != "CPU-E-2336" or priced.get("cpu_qty") != 1:
            raise SystemExit(
                f"计价 CPU 是 {priced.get('cpu_pn')} × {priced.get('cpu_qty')}，不是现有单路 ICX 标准键，未改"
            )
        _bare(db)
        print(
            f"参考价 {priced.get('reference_price')}，"
            f"{priced.get('cpu_pn')} × {priced.get('cpu_qty')} @ {priced.get('cpu_unit_price')}"
        )
        bare = db.get(ServerDevice, BARE_ID)
        bare_note = "裸名 DL110（966）未改" if bare is not None else "裸名 DL110 已是别名"
        print(f"规格字段 {spec.field_count} 个；{bare_note}")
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
