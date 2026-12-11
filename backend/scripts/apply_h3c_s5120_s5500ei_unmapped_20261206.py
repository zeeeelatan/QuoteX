"""补未映射的 S5120-SI/LI 和 S5500-EI 整机。

S5120 取安装手册 6W108 附录 A。S5500-EI 取安装指导 V1.05 表 1-1、表 1-2。
只写手册点名的整机。系列行、LS 订货代码和带 -D 的型号不写。
43.6mm 不写成 U。盒式交换机的扩展卡槽不写入业务槽。
PoE 有两套总功率时不写 poe_power_w。电源字段不写「双」或「冗余」。
已有模板不改。S5120-28P-HPWR-SI 仍留在千兆接入模板。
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
DC = "-48V～-60V DC"
ONE_PSU = "标配1个可插拔电源模块"
TRIGGERS = ("双", "冗余", "redundant", "dual", "1+1")
S5120_HTML = ROOT / "pilot/H3C S5120-SI[LI]系列以太网交换机安装手册-6W108-附录.html"
S5120_REL = "网络-新华三/H3C-S5120-SI-LI-安装手册-6W108-附录.html"
S5120_URL = "https://www.h3c.com/cn/d_201708/1022039_30005_0.htm"
S5500_HTML = ROOT / "pilot/H3C S5500-EI系列以太网交换机安装指导-V1.05.html"
S5500_REL = "网络-新华三/H3C-S5500-EI-安装指导-V1.05.html"
S5500_URL = "https://www.h3c.com/cn/d_201307/790223_30005_0.htm"
CONTROLS = ("S5120-SI", "S5120-LI", "S5500-EI", "S5500-28C-EI-D", "S5500-52C-EI-D", "S5500-28F-EI-D")

# model, down, up, power, poe_w, is_poe, section, note, html, url, sibling for create or None
# poe_w None means leave empty.
JOBS = [
    ("S5120-9P-SI", "8个10/100/1000Base-T", "1个千兆SFP", AC, None, False,
     "安装手册6W108", "210×43.6×210mm，≤2kg。静态 8.7W，满负荷 14.4W。无风扇。运行 0℃～50℃，湿度 10%～90%。43.6mm 未标 U。",
     S5120_REL, S5120_URL, None),
    ("S5120-20P-SI", "16个10/100/1000Base-T", "4个千兆SFP", AC, None, False,
     "安装手册6W108", "440×43.6×160mm，≤3kg。静态 11.9W，满负荷 25.1W。1 个内置风扇。运行 0℃～45℃，湿度 10%～90%。",
     S5120_REL, S5120_URL, None),
    ("S5120-28P-SI", "24个10/100/1000Base-T", "4个千兆SFP", AC, None, False,
     "安装手册6W108", "440×43.6×160mm，≤3kg。静态 13.4W，满负荷 31.5W。1 个内置风扇。运行 0℃～45℃。",
     S5120_REL, S5120_URL, None),
    ("S5120-52P-SI", "48个10/100/1000Base-T", "4个千兆SFP", AC, None, False,
     "安装手册6W108", "440×43.6×260mm，≤5kg。静态 25.7W，满负荷 59.8W。1 个内置风扇。运行 0℃～45℃。",
     S5120_REL, S5120_URL, None),
    ("S5120-28P-LI", "24个10/100/1000Base-T", "4个千兆SFP", AC, None, False,
     "安装手册6W108", "440×43.6×160mm，≤3kg。静态 13.4W，满负荷 31.5W。1 个内置风扇。运行 0℃～45℃。",
     S5120_REL, S5120_URL, None),
    ("S5120-52P-LI", "48个10/100/1000Base-T", "4个千兆SFP", AC, None, False,
     "安装手册6W108", "440×43.6×260mm，≤5kg。静态 25.7W，满负荷 59.8W。1 个内置风扇。运行 0℃～45℃。",
     S5120_REL, S5120_URL, None),
    ("S5120-9P-PWR-SI", "8个10/100/1000Base-T", "1个千兆SFP", AC, 65, True,
     "安装手册6W108", "300×43.6×260mm，≤3kg。PoE 总功率 65W，单端口最大 30W。系统功耗 30W。无风扇。运行 0℃～45℃。",
     S5120_REL, S5120_URL, None),
    ("S5120-28P-PWR-SI", "24个10/100/1000Base-T", "4个千兆SFP", AC, 170, True,
     "安装手册6W108", "440×43.6×420mm，≤7kg。PoE 总功率 170W，单端口最大 30W。系统功耗 85W。3 个内置风扇。",
     S5120_REL, S5120_URL, None),
    ("S5120-28P-HPWR-SI", "24个10/100/1000Base-T", "4个千兆SFP", AC, None, True,
     "安装手册6W108", "同一型号有深度 420mm（≤7kg）和 360mm（≤6kg）两款。PoE 交流 370W、直流 740W，不取单一总功率。单端口最大 30W。模板不改。",
     S5120_REL, S5120_URL, None),
    ("S5120-9P-HPWR-SI", "8个10/100/1000Base-T", "1个千兆SFP", AC, 180, True,
     "安装手册6W108", "与 S5120-9P-PWR-SI 同一尺寸列：300×43.6×260mm，≤3kg。PoE 总功率 180W，单端口最大 30W。系统功耗 50W。3 个内置风扇。",
     S5120_REL, S5120_URL, "S5120-9P-PWR-SI"),
    ("S5500-52C-EI", "48个10/100/1000Base-T", "4个千兆SFP，与后4个电口为Combo", AC, None, False,
     "安装指导S5500-EI", "440×43.6×300mm，<5kg。静态 63W，满负荷 155W。后面板 2 个可选扩展卡槽，不写入业务槽。交流和 RPS 两路可互为备份，不写入电源配置。",
     S5500_REL, S5500_URL, None),
    ("S5500-28F-EI", "8个10/100/1000Base-T", "24个千兆SFP，后8个与电口为Combo", ONE_PSU, None, False,
     "安装指导S5500-EI", "440×43.6×360mm，<6kg。静态功耗随电源模块而异。标配 1 个可插拔电源，可选再配 1 个，手册称为冗余备份，不写入电源配置。2 个扩展卡槽不写入业务槽。",
     S5500_REL, S5500_URL, None),
    ("S5500-28C-EI", "24个10/100/1000Base-T", "4个千兆SFP，与后4个电口为Combo", AC, None, False,
     "安装指导S5500-EI", "440×43.6×300mm，<5kg。静态 36W，满负荷 110W。4 个风扇。后面板 2 个可选扩展卡槽，不写入业务槽。",
     S5500_REL, S5500_URL, "S5500-52C-EI"),
    ("S5500-28C-EI-DC", "24个10/100/1000Base-T", "4个千兆SFP，与后4个电口为Combo", DC, None, False,
     "安装指导S5500-EI", "440×43.6×300mm，<5kg。静态 27W，满负荷 105W。输入为 -48V 直流和 RPS，不把交流列抄到本型号。2 个扩展卡槽不写入业务槽。",
     S5500_REL, S5500_URL, "S5500-52C-EI"),
    ("S5500-28C-PWR-EI", "24个10/100/1000Base-T", "4个千兆SFP，与后4个电口为Combo", AC, 370, True,
     "安装指导S5500-EI", "440×43.6×420mm。PoE 与 PoE+ 两种机型的 PoE 总功率都是 370W。单端口最大 15.4W 或 30W，不是总功率。2 个扩展卡槽不写入业务槽。",
     S5500_REL, S5500_URL, "S5500-28C-PWR-SI"),
    ("S5500-52C-PWR-EI", "48个10/100/1000Base-T", "4个千兆SFP，与后4个电口为Combo", AC, None, True,
     "安装指导S5500-EI", "440×43.6×420mm。交流 PoE 总功率 370W，RPS 为 740W，不取单一总功率。单端口最大 15.4W 或 30W。2 个扩展卡槽不写入业务槽。",
     S5500_REL, S5500_URL, "S5500-52C-PWR-SI"),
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
    return (
        device.template_id, device.expansion_slots, device.rack_units, device.switching_cap_gbps,
        device.downlink_ports, device.uplink_ports, device.power_spec, device.poe_power_w,
        device.is_poe, device.verify_status,
    )


def main():
    apply = "--apply" in sys.argv
    for job in JOBS:
        if any(word in job[3].lower() for word in TRIGGERS):
            raise SystemExit(job[0])
    db = SessionLocal()
    try:
        controls = [db.query(NetworkDevice).filter(
            NetworkDevice.manufacturer == MFR, NetworkDevice.model == name, NetworkDevice.is_archived == False,
        ).one() for name in CONTROLS]
        ctx = load_network_context(db)
        before_controls = {c.id: (snapshot(c), price_of(ctx, c)) for c in controls}
        touched = []
        created_names = []
        for model, down, up, power, poe_w, is_poe, section, note, html_rel, url, sibling_name in JOBS:
            device = db.query(NetworkDevice).filter(
                NetworkDevice.manufacturer == MFR, NetworkDevice.model == model, NetworkDevice.is_archived == False,
            ).one_or_none()
            created = device is None
            if created:
                sibling = db.query(NetworkDevice).filter(
                    NetworkDevice.manufacturer == MFR, NetworkDevice.model == sibling_name, NetworkDevice.is_archived == False,
                ).one()
                standard_id, seq_no = next_standard_id(db)
                device = NetworkDevice(
                    seq_no=seq_no, standard_id=standard_id, source_sheet=sibling.source_sheet,
                    manufacturer=MFR, series=sibling.series, model=model,
                    category_3=sibling.category_3, network_family=sibling.network_family,
                    template_id=sibling.template_id, classify_basis=sibling.classify_basis,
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
                    series=device.series, model=model, device_category="网络", collection_result="已提取",
                    site="H3C官网", page_url=url, collect_date="2026-12-06",
                    channel_type="原厂安装手册", channel_note="只写该型号自己的列。",
                    field_count=0, remark="43.6mm 不写成 U。扩展卡槽不写入业务槽。",
                )
                db.add(product)
                db.flush()
                device.spec_product_id = product.id
            elif not product.page_url:
                product.page_url = url
            existing = {(f.section, f.field_name) for f in db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).all()}
            order = len(existing)
            for name, value in (("型号规格", note), ("输入电压", power), ("页面存档", html_rel), ("页面地址", url)):
                if (section, name) in existing:
                    continue
                db.add(DeviceSpecField(product_id=product.id, section=section, field_name=name, field_value=value, sort_order=order))
                order += 1
            db.flush()
            product.field_count = order
            if not device.downlink_ports and not device.uplink_ports:
                device.downlink_ports = down
                device.uplink_ports = up
            if device.power_spec in (None, ""):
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
            marker = "6W108" if "6W108" in section else "S5500-EI安装指导"
            if marker not in summary:
                device.spec_summary = (summary.rstrip() + " | " + marker + "：" + down + "；" + up).strip(" |")
            touched.append((device, created, old_price, old_tpl, old_ru, old_slots))
        ctx2 = load_network_context(db)
        bad = []
        for device, created, old_price, old_tpl, old_ru, old_slots in touched:
            after = price_of(ctx2, device)
            if not created and after != old_price:
                bad.append((device.model, "price", old_price, after))
            if device.template_id != old_tpl or device.rack_units != old_ru or device.expansion_slots != old_slots:
                bad.append((device.model, "frozen"))
            if any(word in (device.power_spec or "").lower() for word in TRIGGERS):
                bad.append((device.model, "trigger"))
            print(("NEW " if created else "UPD "), device.standard_id, device.model, device.template_id, after, "w", device.poe_power_w, "poe", device.is_poe, "ru", device.rack_units)
            print(" ", device.downlink_ports, "|", device.uplink_ports, "|", device.power_spec)
        for control in controls:
            now = (snapshot(control), price_of(ctx2, control))
            if now != before_controls[control.id]:
                bad.append((control.model, "control"))
            print("control", control.standard_id, control.model, price_of(ctx2, control))
        if bad:
            print("unexpected", bad)
            raise SystemExit("spec mismatch")
        out = ROOT / "docs/数据纠偏记录" / f"H3C_unmapped_S5120_S5500EI_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
        if apply:
            for src, rel in ((S5120_HTML, S5120_REL), (S5500_HTML, S5500_REL)):
                dest = ROOT / "data/device_specs/html" / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, dest)
            out.write_text(json.dumps({"created": created_names, "updated": [j[0] for j in JOBS if j[0] not in created_names], "left_unchanged": list(CONTROLS)}, ensure_ascii=False, indent=2), encoding="utf-8")
            db.commit()
            print("applied", out)
        else:
            db.rollback()
            print("preview rollback", len(touched))
    finally:
        db.close()


if __name__ == "__main__":
    main()
