"""华为 RS221G1-NSH2212 按 eSight 硬件安装指南录入（人工核对 488，2026-11-24）。

用户指定页面是后面板接口说明。同一手册的物理规格给出机箱尺寸和满配盘数：
2.5 英寸硬盘机箱 86.1mm×447mm×748mm（2U），满配 25×2.5 英寸。
盘位 12→25。路数、内存槽、代际、模板和档次维持原值：页面没有处理器和内存槽。
标配编码 02314EEB，功耗按页面原文记录。默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/set_rs221g1_nsh2212_20261124.py [--apply]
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

DEVICE_ID = 488
SPEC_ID = 1235
MFR = "华为/HUAWEI"
MODEL = "RS221G1-NSH2212"
PAGE = "https://support.huawei.com/enterprise/zh/doc/EDOC1100264278/f025d066"
PHYSICAL = "https://support.huawei.com/enterprise/zh/doc/EDOC1100264278/8722e0f0"
FIELDS = (
    ("形态", "2U 机架。2.5英寸硬盘机箱 86.1mm×447mm×748mm"),
    ("编码", "02314EEB（标配）"),
    ("硬盘", "满配为 25×2.5英寸硬盘配置，最大重量 40kg。包装材料重量 5kg"),
    ("功耗", "标配最小交流功耗 109.79W、最大 281.06W；高配最小交流功耗 126.86W、最大 432.26W"),
    (
        "后面板",
        "千兆以太网口连接业务网络；板载网口连接扩展网络；编号 3/7 光模块暂不使用、预留；"
        "VGA 接口连接显示器；USB 接口连接鼠标、键盘及其他设备；iBMC 管理接口用于管理服务器；"
        "串口用于调测。手册范围为 eSight 发货的 4×2 网口网卡配置",
    ),
)
NOTE = (
    "2026-11-24 用户确认按 eSight 21.2.0 RS221G1 硬件安装指南录入。"
    "高度维持 2U，盘位 12→25。页面没有处理器和内存槽，路数、内存槽、代际和模板未改。"
    "标配编码 02314EEB"
)


def _append(note: str | None, extra: str) -> str:
    if extra in (note or ""):
        return note or extra
    return "；".join(x for x in (note, extra) if x)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        device = db.get(ServerDevice, DEVICE_ID)
        if device is None or device.manufacturer != MFR or device.model != MODEL:
            raise SystemExit(f"id {DEVICE_ID} 不是华为 RS221G1-NSH2212，未改")
        if (
            device.template_id != "T-2U2S-D4"
            or device.generation != "CL"
            or device.cpu_sockets != 2
            or device.memory_slots != 24
            or device.max_drives not in (12, 25)
            or device.rack_units != 2
            or device.tier != "标准"
            or device.machine_class != "主流机架(1-2路)"
            or device.spec_product_id != SPEC_ID
        ):
            raise SystemExit(f"id {DEVICE_ID} 规格已变，未改")
        spec = db.get(DeviceSpecProduct, SPEC_ID)
        if spec is None or spec.manufacturer != MFR or spec.model != MODEL:
            raise SystemExit(f"规格 {SPEC_ID} 不是 RS221G1-NSH2212，未改")

        before = build_context(db).compute_device(device).get("reference_price")
        device.max_drives = 25
        device.rack_units = 2
        device.official_definition = "2U 机架，2.5英寸硬盘机箱 86.1mm×447mm×748mm，满配 25×2.5英寸"
        device.verify_status = "人工核实"
        device.source_url = PAGE
        device.spec_match_method = "人工核对"
        device.correction_note = _append(device.correction_note, NOTE)
        spec.page_url = PAGE
        spec.site = "support.huawei.com"
        spec.channel_type = "手册"
        spec.channel_note = f"物理规格 {PHYSICAL}"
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
        cpu_ok = after.get("cpu_pn") == "CPU-5218R" and after.get("cpu_qty") == 2
        if (
            price != 71300
            or not cpu_ok
            or device.max_drives != 25
            or device.rack_units != 2
            or device.cpu_sockets != 2
            or device.memory_slots != 24
            or device.generation != "CL"
            or device.template_id != "T-2U2S-D4"
            or device.tier != "标准"
        ):
            raise SystemExit(
                f"计价结果是 {before} → {price} / {after.get('cpu_pn')} × {after.get('cpu_qty')} @ {after.get('cpu_unit_price')}，未改"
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
