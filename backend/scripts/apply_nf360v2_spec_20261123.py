"""按百度百科补浪潮 NF360V2 规格，并改挂对应模板（人工核对 1709，2026-11-23）。

页面词条名是「浪潮英信 NF360」，用户指定用该页补 id 1709。
规格：机架式，Xeon DP 3.0GHz（双路、代际 OLD），高 220mm（5U），
最多 10 个 SCSI 热插拔盘。内存只写了标配 1GB DDR，没有槽数，原 32 槽清空。
模板按形态 × 高度 × 路数 × 内存代际匹配为 T-R5-2S-D2（5U 及以上双路；
本模型没有 DDR1，OLD 使用 DDR2 模板）。默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/apply_nf360v2_spec_20261123.py [--apply]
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
from app.server_pricing.cpu_generation import classify as classify_cpu  # noqa: E402

DEVICE_ID = 1709
SPEC_ID = 2602
MODEL = "NF360V2"
URL = "https://baike.baidu.com/item/%E6%B5%AA%E6%BD%AE%E8%8B%B1%E4%BF%A1NF360/6685025"
TEMPLATE = "T-R5-2S-D2"
GENERATION = "OLD"
NOTE = ("2026-11-23 按用户指定的百度百科「浪潮英信NF360」补规格并改挂模板："
        "5U、2 路至强 DP、最多 10 个 SCSI 热插拔盘，模板 T-R2-2S-D3→T-R5-2S-D2，代际 NHM→OLD。"
        "页面未写内存槽数，原 32 槽清空。词条名是 NF360，不是 NF360V2")
FIELDS = [
    ("产品类别", "机架式"),
    ("产品类型", "企业级"),
    ("CPU型号", "Xeon DP 3.0GHz"),
    ("内存容量", "1GB DDR"),
    ("标配硬盘容量", "73GB"),
    ("热插拔盘位", "最大可扩展到10个SCSI热插拔硬盘，3个5.25”扩展槽（其中1个预装光驱），可选高性能SCSI RAID"),
    ("SCSI控制器", "集成双通道Ultra320 SCSI控制器和2个IDE通道，支持Ultra DMA/100"),
    ("网络控制器", "集成2个64位英特尔 10/100/1000Mbps自适应网络控制器"),
    ("电源", "460W单电源，支持热插拔冗余电源；电源数量 1 个"),
    ("产品尺寸", "高220mm，宽429mm，深625mm"),
    ("操作系统", "Windows NT4.0，Windows 2000 Server，Netware5.0，UnixWare7.11，Red Hat Linux7.3/8.0"),
]


def _append(note: str | None, extra: str) -> str:
    if extra in (note or ""):
        return note or extra
    return "；".join(x for x in (note, extra) if x)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    gen, _ev, strong = classify_cpu([("CPU型号", "Xeon DP 3.0GHz")])
    if gen != GENERATION or not strong:
        raise SystemExit(f"Xeon DP 判定为 {gen}（强依据 {strong}），未改")
    db = SessionLocal()
    try:
        device = db.get(ServerDevice, DEVICE_ID)
        spec = db.get(DeviceSpecProduct, SPEC_ID)
        if device is None or "浪潮" not in (device.manufacturer or "") or device.model != MODEL:
            raise SystemExit(f"id {DEVICE_ID} 不是浪潮 {MODEL}，未改")
        if spec is None or spec.model != MODEL or device.spec_product_id != SPEC_ID:
            raise SystemExit(f"规格 {SPEC_ID} 不是 {MODEL}，未改")
        before = build_context(db).compute_device(device).get("reference_price")
        existing = {f.field_name: f.field_value for f in spec.fields}
        if existing != dict(FIELDS):
            for f in list(spec.fields):
                db.delete(f)
            db.flush()
            for i, (name, value) in enumerate(FIELDS, start=1):
                db.add(DeviceSpecField(product_id=SPEC_ID, field_name=name, field_value=value, sort_order=i))
            spec.collection_result = "已提取-媒体"
            spec.field_count = len(FIELDS)
            spec.site = "百度百科"
            spec.page_url = URL
            spec.collect_date = "2026-11-23"
            spec.channel_type = "第三方汇总"
            spec.channel_note = "转引 ZOL 中关村在线，引用日期 2012-06-23。词条名为浪潮英信NF360"
            spec.remark = "用户指定用该词条补 NF360V2。页面未写内存槽数。"
            print(f"规格库 {SPEC_ID}：写入 {len(FIELDS)} 个字段")
        else:
            print(f"规格库 {SPEC_ID} 已是该页面字段")
        changes = []
        if device.template_id != TEMPLATE:
            changes.append(f"模板 {device.template_id}→{TEMPLATE}")
            device.template_id = TEMPLATE
        if device.generation != GENERATION:
            changes.append(f"代际 {device.generation}→{GENERATION}")
            device.generation = GENERATION
        if device.generation_basis != "规格处理器":
            device.generation_basis = "规格处理器"
        if device.cpu_sockets != 2:
            changes.append(f"路数 {device.cpu_sockets}→2")
            device.cpu_sockets = 2
        if device.rack_units != 5:
            changes.append(f"高度 {device.rack_units}→5")
            device.rack_units = 5
        if device.max_drives != 10:
            changes.append(f"盘位 {device.max_drives}→10")
            device.max_drives = 10
        if device.memory_slots is not None:
            changes.append(f"内存槽 {device.memory_slots:g}→空（页面未写）")
            device.memory_slots = None
        if device.verify_status != "补采核实":
            device.verify_status = "补采核实"
        if device.source_url != URL:
            device.source_url = URL
        if device.official_definition != "机架式企业级服务器":
            device.official_definition = "机架式企业级服务器"
        if changes:
            device.correction_note = _append(device.correction_note, NOTE)
            print(f"{DEVICE_ID}：" + "，".join(changes))
        else:
            print(f"{DEVICE_ID} 模板与结构字段已是目标值")
        db.flush()
        after = build_context(db).compute_device(device)
        print(f"参考价 {before} → {after.get('reference_price')}；"
              f"CPU {after.get('cpu_pn')} × {after.get('cpu_qty')} @ {after.get('cpu_unit_price')}")
        if device.template_id != TEMPLATE or after.get("cpu_qty") != 2:
            raise SystemExit("模板或路数未落到预期，未改")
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
