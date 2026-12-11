"""按 S3100 安装手册 V1.12 和 S3100-UM 安装手册 6W101 补未映射整机。

只写手册点名的型号。系列行、S3100-52P 和去掉连字符的订货代码不写。
42mm、43.6mm 不写成 U。C-SI 的扩展槽不写入业务槽。
同一型号同时有交流和直流机型时，电源配置留空。
PoE 总功率有两套数字时不写入 poe_power_w。
"""
from __future__ import annotations

import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.database import SessionLocal  # noqa: E402
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct  # noqa: E402
from app.models.network_pricing import NetworkDevice  # noqa: E402
from app.network_pricing.engine import load_network_context  # noqa: E402

MFR = "新华三/H3C"
AC = "100V～240V AC，50/60Hz"
COMBO2 = "2对千兆Combo，SFP与千兆电口同一时刻只用一个"
COMBO1 = "1对千兆Combo，SFP与千兆电口同一时刻只用一个"
GE2 = "2个千兆电口；2个千兆SFP"
TRIGGERS = ("双", "冗余", "redundant", "dual", "1+1")
V112 = ROOT / "pilot/H3C S3100系列以太网交换机安装手册-V1.12.html"
V112_REL = "网络-新华三/H3C-S3100-安装手册-V1.12.html"
V112_URL = "http://www.h3c.com/cn/d_201108/722283_30005_0.htm"
UM = ROOT / "pilot/H3C S3100-UM系列以太网交换机安装手册-6W101.html"
UM_REL = "网络-新华三/H3C-S3100-UM-安装手册-6W101.html"
UM_URL = "https://www.h3c.com/cn/d_201108/722278_30005_0.htm"
CONTROLS = ("S3100", "S3100-SI", "S3100-EI", "S3100-UM", "S3100-52P", "S310026TPSI")

# model, down, up, power or None, poe_w or None, is_poe, section, note, html, url, poe_template
JOBS = [
    ("S3100-52TP-SI", "48个10/100Base-TX", GE2, AC, None, False, "安装手册S3100V112",
     "440×230×43.6mm，＜4.5kg。最大功耗 24W。无风扇。这一列不是 Combo。43.6mm 未标 U。", V112_REL, V112_URL, False),
    ("S3100-26TP-SI", "24个10/100Base-TX", COMBO2, AC, None, False, "安装手册S3100V112",
     "440×160×43.6mm。重量 ≤3kg 从本列起向右空白，16TP、8TP 按合并格记入。最大功耗 16W。无风扇。", V112_REL, V112_URL, False),
    ("S3100-16TP-SI", "16个10/100Base-TX", COMBO2, AC, None, False, "安装手册S3100V112",
     "360×160×43.6mm。最大功耗 14W。无风扇。运行 0℃～45℃，湿度 10%～90%。", V112_REL, V112_URL, False),
    ("S3100-8TP-SI", "8个10/100Base-TX", COMBO1, AC, None, False, "安装手册S3100V112",
     "230×160×43.6mm。最大功耗 10W。无风扇。", V112_REL, V112_URL, False),
    ("S3100-26T-SI", "24个10/100Base-TX", "2个10/100/1000Base-T", AC, None, False, "安装手册S3100V112",
     "436×240×42mm。重量 ≤3.2kg 向右空白，三列按合并格记入。最大功耗 20W。上行是独立千兆电口，不是 Combo。42mm 未标 U。", V112_REL, V112_URL, False),
    ("S3100-16T-SI", "16个10/100Base-TX", "1个10/100/1000Base-T", AC, None, False, "安装手册S3100V112",
     "436×200×42mm。最大功耗 12W。无风扇。", V112_REL, V112_URL, False),
    ("S3100-8T-SI", "8个10/100Base-TX", "1个10/100/1000Base-T", AC, None, False, "安装手册S3100V112",
     "326×200×42mm。最大功耗 10W。无风扇。", V112_REL, V112_URL, False),
    ("S3100-26C-SI", "24个10/100Base-TX", "无", None, None, False, "安装手册S3100V112",
     "436×240×42mm，≤3.2kg。2 个扩展槽，只允许插 1 块 ONU 子卡，不写入业务槽。交流和直流各有一款，电源配置留空。最大功耗 20W。", V112_REL, V112_URL, False),
    ("S3100-16C-SI", "16个10/100Base-TX", "无", None, None, False, "安装手册S3100V112",
     "436×200×42mm。2 个扩展槽不写入业务槽。交流、直流各一款。直流机型可插 1 块 PD 模块受电，这不是本机对外 PoE。最大功耗 12W。", V112_REL, V112_URL, False),
    ("S3100-8C-SI", "8个10/100Base-TX", "无", None, None, False, "安装手册S3100V112",
     "326×200×42mm。1 个扩展槽不写入业务槽。交流、直流各一款。最大功耗 10W。", V112_REL, V112_URL, False),
    ("S3100-26TP-EI", "24个10/100Base-TX", COMBO2, AC, None, False, "安装手册S3100V112",
     "440×160×43.6mm，≤3kg。最大功耗 17W。无风扇。", V112_REL, V112_URL, False),
    ("S3100-16TP-EI", "16个10/100Base-TX", COMBO2, AC, None, False, "安装手册S3100V112",
     "360×160×43.6mm。最大功耗 15W。无风扇。", V112_REL, V112_URL, False),
    ("S3100-8TP-EI", "8个10/100Base-TX", COMBO1, AC, None, False, "安装手册S3100V112",
     "230×160×43.6mm。最大功耗 12W。无风扇。", V112_REL, V112_URL, False),
    ("S3100-26TP-PWR-EI", "24个10/100Base-TX", COMBO2, None, 370, True, "安装手册S3100V112",
     "440×420×43.6mm，＜6.5kg。PoE 总功率 370W。对外型号有两款直流范围，电源配置留空。4 个风扇。整机功耗交流 465W、直流 400W，不是 PoE 总功率。", V112_REL, V112_URL, True),
    ("S3100-16TP-PWR-EI", "16个10/100Base-TX", COMBO2, AC, 135, True, "安装手册S3100V112",
     "300×260×43.6mm，＜3.5kg。PoE 总功率 135W。这一列没有直流输入。2 个风扇。整机最大功耗 160W。", V112_REL, V112_URL, True),
    ("S3100-16TP-PWR-EI-F", "16个10/100Base-TX", COMBO2, None, 250, True, "安装手册S3100V112",
     "440×420×43.6mm，＜6.0kg。PoE 总功率 250W。交流和直流都支持，电源配置留空。3 个风扇。", V112_REL, V112_URL, True),
    ("S3100-8TP-PWR-EI", "8个10/100Base-TX", COMBO1, None, None, True, "安装手册S3100V112",
     "300×220×43.6mm，＜3.0kg。交流满供和直流满供 PoE 125W，交流半供 70W，不取单一总功率。对外型号 LS-3100-8TP-PWR-EI-F-H3 与 LS-3100-8TP-PWR-EI-H3 不另建整机。", V112_REL, V112_URL, True),
    ("S3100-26C-EPON-EI", "24个10/100Base-TX", "1个千兆PON", AC, None, False, "安装手册S3100V112",
     "436×240×42mm，≤3.2kg。1 个扩展槽可选 ONU 子卡，不写入业务槽。1 个风扇。最大功耗 20W。", V112_REL, V112_URL, False),
    ("S3100-16C-EPON-EI", "16个10/100Base-TX", "1个千兆PON", AC, None, False, "安装手册S3100V112",
     "436×200×42mm，≤3.2kg。扩展槽禁用。无风扇。最大功耗 13W。", V112_REL, V112_URL, False),
    ("S3100-8C-EPON-EI", "8个10/100Base-TX", "1个千兆PON", AC, None, False, "安装手册S3100V112",
     "326×200×42mm，≤3.2kg。无扩展槽。无风扇。最大功耗 11W。", V112_REL, V112_URL, False),
    ("S3100-52TP-UM", "48个10/100Base-TX", GE2, AC, None, False, "安装手册6W101",
     "与 S3100-52TP-SI(UM) 同一列。440×230×43.6mm，<4.5kg。最大功耗 24W。无风扇。不是 Combo。", UM_REL, UM_URL, False),
    ("S3100-52TP-SI(UM)", "48个10/100Base-TX", GE2, AC, None, False, "安装手册6W101",
     "与 S3100-52TP-UM 同一列。440×230×43.6mm，<4.5kg。最大功耗 24W。无风扇。", UM_REL, UM_URL, False),
    ("S3100-26TP-UM", "24个10/100Base-TX", COMBO2, AC, None, False, "安装手册6W101",
     "与 S3100-26TP-SI(UM) 同一列。440×160×43.6mm，≤3kg。最大功耗 17W，不同于 S3100-26TP-SI 的 16W。无风扇。", UM_REL, UM_URL, False),
    ("S3100-26TP-SI(UM)", "24个10/100Base-TX", COMBO2, AC, None, False, "安装手册6W101",
     "与 S3100-26TP-UM 同一列。440×160×43.6mm，≤3kg。最大功耗 17W。无风扇。", UM_REL, UM_URL, False),
]


def next_standard_id(db):
    used = set()
    max_seq = 0
    for sid, seq in db.query(NetworkDevice.standard_id, NetworkDevice.seq_no).all():
        if seq:
            max_seq = max(max_seq, int(seq))
        tail = (sid or "").split("-")[-1]
        if tail.isdigit():
            used.add(int(tail))
    number = max(used or {0}) + 1
    while number in used:
        number += 1
    return f"NET-{number:05d}", max_seq + 1


def price_of(ctx, device):
    res = ctx.compute_device(device)
    return res["standard_price"], res["full_price"]


def snapshot(device):
    return (device.template_id, device.expansion_slots, device.rack_units, device.power_spec, device.downlink_ports, device.poe_power_w, device.verify_status)


def main():
    apply = "--apply" in sys.argv
    for job in JOBS:
        if job[3] and any(word in job[3].lower() for word in TRIGGERS):
            raise SystemExit(job[0])
    db = SessionLocal()
    try:
        controls = [db.query(NetworkDevice).filter(
            NetworkDevice.manufacturer == MFR, NetworkDevice.model == name, NetworkDevice.is_archived == False,
        ).one() for name in CONTROLS]
        base = db.query(NetworkDevice).filter(
            NetworkDevice.manufacturer == MFR, NetworkDevice.model == "S3100-52TP-SI", NetworkDevice.is_archived == False,
        ).one()
        poe_sib = db.query(NetworkDevice).filter(
            NetworkDevice.manufacturer == MFR, NetworkDevice.model == "S5120-28P-PWR-SI", NetworkDevice.is_archived == False,
        ).one()
        ctx = load_network_context(db)
        before_controls = {c.id: (snapshot(c), price_of(ctx, c)) for c in controls}
        touched = []
        created_names = []
        for model, down, up, power, poe_w, is_poe, section, note, html_rel, url, use_poe_tpl in JOBS:
            device = db.query(NetworkDevice).filter(
                NetworkDevice.manufacturer == MFR, NetworkDevice.model == model, NetworkDevice.is_archived == False,
            ).one_or_none()
            created = device is None
            if created:
                tpl_src = poe_sib if use_poe_tpl else base
                standard_id, seq_no = next_standard_id(db)
                device = NetworkDevice(
                    seq_no=seq_no, standard_id=standard_id, source_sheet=base.source_sheet,
                    manufacturer=MFR, series=base.series, model=model,
                    category_3=base.category_3, network_family=base.network_family,
                    template_id=tpl_src.template_id, classify_basis=tpl_src.classify_basis,
                    is_poe=is_poe, spec_match_method="原厂手册/型号精确匹配",
                    verify_status="原厂手册已映射", source_level="A",
                    source_url=url, evidence_file=html_rel,
                )
                db.add(device)
                db.flush()
                created_names.append(model)
            old_price = price_of(ctx, device)
            old_tpl = device.template_id
            old_ru = device.rack_units
            old_slots = device.expansion_slots
            product = db.get(DeviceSpecProduct, device.spec_product_id) if device.spec_product_id else None
            if product is None:
                product = DeviceSpecProduct(
                    batch="新华三未映射补录_20261206", source="原厂安装手册", manufacturer=MFR,
                    series=device.series or "S3100", model=model, device_category="网络",
                    collection_result="已提取", site="H3C官网", page_url=url, collect_date="2011-08-10",
                    channel_type="原厂安装手册", channel_note="只写该型号自己的列。",
                    field_count=0, remark="毫米不写成 U。扩展槽不写入业务槽。",
                )
                db.add(product)
                db.flush()
                device.spec_product_id = product.id
            elif not product.page_url:
                product.page_url = url
            existing = {(f.section, f.field_name) for f in db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).all()}
            order = len(existing)
            fields = [("型号规格", note), ("页面存档", html_rel), ("页面地址", url)]
            if power:
                fields.insert(1, ("输入电压", power))
            for name, value in fields:
                if (section, name) in existing:
                    continue
                db.add(DeviceSpecField(product_id=product.id, section=section, field_name=name, field_value=value, sort_order=order))
                order += 1
            db.flush()
            product.field_count = order
            if not device.downlink_ports and not device.uplink_ports:
                device.downlink_ports = down
                device.uplink_ports = up
            if power and device.power_spec in (None, ""):
                device.power_spec = power
            if poe_w is not None and device.poe_power_w is None:
                device.poe_power_w = poe_w
            if is_poe and not device.is_poe:
                device.is_poe = True
            if not device.evidence_file:
                device.evidence_file = html_rel
            if not device.source_url:
                device.source_url = url
            if not device.spec_match_method:
                device.spec_match_method = "原厂手册/型号精确匹配"
            if device.verify_status in (None, "", "模型初算"):
                device.verify_status = "原厂手册已映射"
            if not device.source_level:
                device.source_level = "A"
            summary = device.spec_summary or ""
            if section not in summary:
                device.spec_summary = (summary.rstrip() + " | " + section + "：" + down + "；" + up).strip(" |")
            touched.append((device, created, old_price, old_tpl, old_ru, old_slots, poe_w))
        ctx2 = load_network_context(db)
        bad = []
        for device, created, old_price, old_tpl, old_ru, old_slots, poe_w in touched:
            after = price_of(ctx2, device)
            if not created and after != old_price:
                bad.append((device.model, "price", old_price, after))
            if device.template_id != old_tpl or device.rack_units != old_ru or device.expansion_slots is not None:
                bad.append((device.model, "frozen", device.expansion_slots, device.rack_units))
            if poe_w is None and device.model == "S3100-8TP-PWR-EI" and device.poe_power_w is not None:
                bad.append((device.model, "poe"))
            if any(word in (device.power_spec or "").lower() for word in TRIGGERS):
                bad.append((device.model, "trigger"))
            print(("NEW " if created else "UPD "), device.standard_id, device.model, device.template_id, after, "w", device.poe_power_w, device.power_spec)
        for control in controls:
            now = (snapshot(control), price_of(ctx2, control))
            if now != before_controls[control.id]:
                bad.append((control.model, "control"))
            print("control", control.standard_id, control.model, price_of(ctx2, control)[0])
        if bad:
            print("unexpected", bad)
            raise SystemExit("spec mismatch")
        out = ROOT / "docs/数据纠偏记录" / f"H3C_unmapped_S3100_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
        if apply:
            for src, rel in ((V112, V112_REL), (UM, UM_REL)):
                dest = ROOT / "data/device_specs/html" / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, dest)
            out.write_text(json.dumps({"created": created_names, "left_unchanged": list(CONTROLS)}, ensure_ascii=False, indent=2), encoding="utf-8")
            db.commit()
            print("applied", out, "created", len(created_names))
        else:
            db.rollback()
            print("preview rollback", len(touched))
    finally:
        db.close()


if __name__ == "__main__":
    main()
