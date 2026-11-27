"""鑫昊翔 HS-RS4804G 按页面规格图录入（人工核对 2349，2026-11-24）。

用户指定 cn-africa 页面中的规格图。图中为 4U 尺寸、1/2 路海光 5000/7000、
16 条 DIMM、12 个 3.5 或 2.5 盘位，最大 4 片双宽 GPU。
代际 CL→HYGON，内存槽 24→16，高度 2U→4U，模板 T-2U2S-D4→T-R4-2S-D4。
1/2 路按最大 2 路。12 个盘位是 3.5 或 2.5，不叠加。4 片 GPU 是最大支持，不改 GPU 模板和档次。
1024GB 只记入规格，不换算槽数。页面价格面议，不改原价。
默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/set_hs_rs4804g_20261124.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402
from app.server_pricing.cpu_generation import classify_text  # noqa: E402

DEVICE_ID = 2349
SPEC_ID = 2220
MFR = "鑫昊翔/Hiserver"
MODEL = "HS-RS4804G"
PAGE = "https://www.cn-africa.cn/gongying/28639-8520073.html"
CPU_TEXT = "1/2个。国产海光5000/7000系列处理器"
FIELDS = (
    ("形态", "高177mm，宽435mm，深670mm"),
    ("处理器", CPU_TEXT),
    ("内存", "16 DIMM插槽，最大支持1024GB"),
    ("硬盘", "支持12个3.5或2.5硬盘"),
    ("阵列", "可选支持RAID0、1、10、5、50、6、60等，RAID 4GB Cache，可选缓存掉电保护"),
    ("网络", "集成2个千兆网口"),
    ("扩展", "提供10个PCI-E扩展插槽（4个PCI-E 4.0 x16，6个PCI-E 4.0 x8）。最大支持4片双宽GPU"),
    ("端口", "1个VGA、1个COM口、2个USB3.0、1个管理网口、2个RJ45网口"),
    ("电源", "2000W冗余1+1电源"),
    ("管理", "支持IPMI2.0，对外提供1个100/1000Mbps RJ45管理网口，集成iKVM，支持远程管理"),
    ("环境", "运行时温度10℃～35℃、相对湿度40%～80%；非运行时温度-40℃～55℃、相对湿度20%～93%。运行模式噪声值96dB"),
    ("静电", "每项英特尔环境温度测试规范15KV"),
    ("安规", "安全标准（中国）CCC"),
)
NOTE = (
    "2026-11-24 用户确认按 cn-africa 规格图录入。代际 CL→HYGON，内存槽 24→16，"
    "高度 2U→4U，模板改为 T-R4-2S-D4。1/2路按最大2路。12盘位为3.5或2.5。"
    "4片双宽GPU为最大支持，未改档次"
)


def _append(note: str | None, extra: str) -> str:
    if extra in (note or ""):
        return note or extra
    return "；".join(x for x in (note, extra) if x)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    gen, _evidence, strong = classify_text(CPU_TEXT)
    if gen != "HYGON" or not strong:
        raise SystemExit(f"海光 5000/7000 未判为 HYGON 强依据（{gen}），未改")
    db = SessionLocal()
    try:
        device = db.get(ServerDevice, DEVICE_ID)
        if device is None or device.manufacturer != MFR or device.model != MODEL:
            raise SystemExit(f"id {DEVICE_ID} 不是鑫昊翔 HS-RS4804G，未改")
        if (
            device.template_id not in ("T-2U2S-D4", "T-R4-2S-D4")
            or device.generation not in ("CL", "HYGON")
            or device.cpu_sockets != 2
            or device.memory_slots not in (24, 16)
            or device.max_drives != 12
            or device.rack_units not in (2, 4)
            or device.tier != "标准"
            or device.machine_class != "主流机架(1-2路)"
        ):
            raise SystemExit(f"id {DEVICE_ID} 规格已变，未改")
        spec = db.get(DeviceSpecProduct, SPEC_ID)
        if spec is None or spec.manufacturer != MFR or spec.model != MODEL:
            raise SystemExit(f"规格 {SPEC_ID} 不是 HS-RS4804G，未改")

        before = build_context(db).compute_device(device).get("reference_price")
        device.template_id = "T-R4-2S-D4"
        device.generation = "HYGON"
        device.generation_basis = "规格处理器"
        device.memory_slots = 16
        device.rack_units = 4
        device.official_definition = "高177mm，宽435mm，深670mm"
        device.verify_status = "人工核实"
        device.spec_product_id = SPEC_ID
        device.spec_match_method = "人工核对"
        device.correction_note = _append(device.correction_note, NOTE)
        spec.page_url = PAGE
        spec.site = "cn-africa.cn"
        spec.channel_type = "经销商"
        spec.collection_result = "已提取"
        spec.collect_date = "2026-11-24"
        existing = {row.field_name for row in db.query(DeviceSpecField).filter_by(product_id=SPEC_ID).all()}
        new_fields = 0
        for order, (name, value) in enumerate(FIELDS, 1):
            if name in existing:
                continue
            db.add(DeviceSpecField(product_id=SPEC_ID, field_name=name, field_value=value, sort_order=order))
            new_fields += 1
        if new_fields:
            print(f"规格 {SPEC_ID} 写入字段 {new_fields} 个")
        else:
            print(f"规格 {SPEC_ID} 字段已在")
        spec.field_count = db.query(DeviceSpecField).filter_by(product_id=SPEC_ID).count() + new_fields
        db.flush()
        after = build_context(db).compute_device(device)
        price = after.get("reference_price")
        cpu_ok = after.get("cpu_pn") == "CPU-7280" and after.get("cpu_qty") == 2
        if (
            price != 62500
            or not cpu_ok
            or device.cpu_sockets != 2
            or device.memory_slots != 16
            or device.max_drives != 12
            or device.rack_units != 4
            or device.tier != "标准"
            or spec.field_count != 13
        ):
            raise SystemExit(
                f"计价结果是 {before} → {price} / {after.get('cpu_pn')} × {after.get('cpu_qty')} @ {after.get('cpu_unit_price')}，"
                f"字段 {spec.field_count}，未改"
            )
        print(
            f"参考价 {before} → {price}；CPU {after.get('cpu_pn')} × {after.get('cpu_qty')} @ {after.get('cpu_unit_price')}"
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
