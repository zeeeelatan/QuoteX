"""按《H3C CR16000-F路由器 硬件描述-5W107》产品介绍补录机箱。

业务板槽写入 expansion_slots。总槽位、主控槽、交换网板槽、电源槽和风扇槽不并入。
高度使用表内 RU。两种款型高度不同的 CR16010-F 原行不选一个 RU。
电源槽数量写入电源配置，不把「双风扇」「N+N」写成冗余电源。
手册点名而库中没有的整机新建。CR16018（无 -F）不套用 F 款规格。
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

HTML_SRC = Path("/tmp/cr16000f.html")
HTML_REL = "网络-新华三/H3C-CR16000-F-硬件描述-5W107-产品介绍.html"
HTML_DEST = ROOT / "data/device_specs/html" / HTML_REL
SOURCE_URL = "https://www.h3c.com/cn/d_202508/2613581_30005_0.htm"
MFR = "新华三/H3C"
SECTION = "硬件描述5W107"
BATCH = "新华三硬件描述补录_20261204"
TRIGGERS = ("双", "冗余", "redundant", "dual", "1+1")
ENV = "工作 0℃～45℃，非工作 -40℃～70℃。湿度工作 10%～95%RH、非工作 5%～95%RH，无冷凝。海拔 ≤5000m。可用度 99.999%。19 英寸机柜。系统风冷。"

# slots, rack, power, want_lc (std, full). rack None 表示两种款型高度不同，不选一个。
UPDATES = {
    "CR16006-F": (4, 8, "4个电源槽", (2.0, 4.0)),
    "CR16005E-F": (4, 6, "4个电源槽", (2.0, 4.0)),
    "CR16010E-F": (8, 13, "6个电源槽", (4.0, 8.0)),
    "CR16010-F": (8, None, "6个电源槽", (4.0, 8.0)),
    "CR16010H-F": (8, 21, "8个电源槽", (4.0, 8.0)),
    "CR16014-F": (12, 18, "6个电源槽", (6.0, 12.0)),
    "CR16018- F": (16, 38, "16个电源槽", (8.0, 16.0)),
}

NOTES = {
    "CR16006-F": "业务板 4（Slot2～Slot5）。主控 2（Slot0、Slot1）。交换网板 4（Slot6～Slot9）。电源槽 4。风扇框 1。总槽位 15，不并入业务槽。8RU，353×440×660mm（高×宽×深），最大满配 ≤76kg。气流左进右出。常温噪声 62.3dBA，全速 75.5dBA。",
    "CR16005E-F": "业务板 4（Slot2～Slot5）。主控 2（Slot0、Slot1）。交换网板槽为「/」，没有网板槽。电源槽 4。风扇框 2。总槽位 12。6RU，267×440×602mm，最大满配 ≤100kg。气流前进后出。常温噪声 56.5dBA，全速 77.9dBA。",
    "CR16010E-F": "业务板 8（Slot0～Slot7）。主控 2（Slot8、Slot9）。交换网板 2（Slot10、Slot11）。电源槽 6。风扇框表内 3 个；面板图写默认 2 个、最大 3 个。总槽位 21。13RU，578×440×602mm，最大满配 ≤200kg。气流前进后出。常温噪声 60.2dBA，全速 77.4dBA。",
    "CR16010-F": "单风扇框与双风扇框的业务板都是 8，主控 2，交换网板 4，电源槽 6。单风扇框 20RU、886×440×660mm、≤120kg、总槽位 21、风扇框 1。双风扇框 21RU、930×440×660mm、≤170kg、总槽位 22、风扇框 2。原行不选一个高度。两种款型已分别建档。",
    "CR16010H-F": "4 网板款、5 网板款和 CR16010H-FA 的业务板都是 8（Slot2～Slot9），主控 2，电源槽 8，风扇槽 8。21RU，931×440×640mm，最大满配 ≤245kg。4 网板款交换网板 4、总槽位 30；5 网板款和 FA 交换网板 5、总槽位 31。11 号槽仅满配 5 块交换网板时可用。气流前进后出。常温噪声 66.4dBA，全速 84.0dBA。",
    "CR16014-F": "业务板 12（Slot0～Slot5、Slot8～Slot13）。主控 2（Slot6、Slot7）。交换网板 4（Slot14～Slot17）。电源槽 6。风扇框 2。总槽位 26。18RU，797×440×660mm，最大满配 ≤174kg。气流左进右出。常温噪声 66dBA，全速 79dBA。",
    "CR16018- F": "4 网板款、5 网板款和 CR16018-FA 的业务板都是 16（Slot0～Slot15），主控 2（Slot16、Slot17），电源槽 16，风扇槽 15。38RU，1687×440×640mm，最大满配 ≤440kg。4 网板款交换网板 4、总槽位 53；5 网板款和 FA 交换网板 5、总槽位 54。19 号槽仅满配 5 块交换网板时可用。气流前进后出。常温噪声 75.9dBA，全速 91dBA。库内型号带空格，不改名。",
}

CREATES = {
    "CR16003E-F": dict(slots=2, rack=5, power="4个电源槽", lc=(1.0, 2.0), note="业务板 2（Slot2、Slot3）。主控 2（Slot0、Slot1）。交换网板槽为「/」。电源槽 4。风扇框槽 3；安装 CSR05SRP051E3-G 主控时仅支持 2 个风扇框。总槽位 11。5RU，220×440×480mm，最大满配 ≤62.7kg。气流前进后出。常温噪声 70.4dBA，全速 77.5dBA。"),
    "CR16010-F（单风扇框款型）": dict(slots=8, rack=20, power="6个电源槽", lc=(4.0, 8.0), note="业务板 8，主控 2，交换网板 4，电源槽 6，风扇框 1。总槽位 21。20RU，886×440×660mm，最大满配 ≤120kg。气流前进后出。常温噪声 61.6dBA，全速 72.6dBA。"),
    "CR16010-F（双风扇框款型）": dict(slots=8, rack=21, power="6个电源槽", lc=(4.0, 8.0), note="业务板 8，主控 2，交换网板 4，电源槽 6，风扇框 2。总槽位 22。21RU，930×440×660mm，最大满配 ≤170kg。气流前进后出。常温噪声 65.7dBA，全速 73.3dBA。风扇框数量不写入电源配置。"),
    "CR16010H-F（4网板款型）": dict(slots=8, rack=21, power="8个电源槽", lc=(4.0, 8.0), note="业务板 8，主控 2，交换网板 4（Slot10～Slot13），电源槽 8，风扇槽 8。总槽位 30。21RU，931×440×640mm，最大满配 ≤245kg。"),
    "CR16010H-F（5网板款型）": dict(slots=8, rack=21, power="8个电源槽", lc=(4.0, 8.0), note="业务板 8，主控 2，交换网板 5（Slot10～Slot14）。11 号槽仅满配 5 块交换网板时可用。电源槽 8，风扇槽 8。总槽位 31。21RU，931×440×640mm，最大满配 ≤245kg。"),
    "CR16010H-FA": dict(slots=8, rack=21, power="8个电源槽", lc=(4.0, 8.0), note="与 CR16010H-F（5网板款型）同列：业务板 8，主控 2，交换网板 5，电源槽 8，风扇槽 8，总槽位 31。21RU，931×440×640mm，最大满配 ≤245kg。11 号槽仅满配 5 块交换网板时可用。"),
    "CR16018-F（4网板款型）": dict(slots=16, rack=38, power="16个电源槽", lc=(8.0, 16.0), note="业务板 16，主控 2，交换网板 4（Slot18～Slot21），电源槽 16，风扇槽 15。总槽位 53。38RU，1687×440×640mm，最大满配 ≤440kg。"),
    "CR16018-F（5网板款型）": dict(slots=16, rack=38, power="16个电源槽", lc=(8.0, 16.0), note="业务板 16，主控 2，交换网板 5（Slot18～Slot22）。19 号槽仅满配 5 块交换网板时可用。电源槽 16，风扇槽 15。总槽位 54。38RU，1687×440×640mm，最大满配 ≤440kg。"),
    "CR16018-FA": dict(slots=16, rack=38, power="16个电源槽", lc=(8.0, 16.0), note="与 CR16018-F（5网板款型）同列：业务板 16，主控 2，交换网板 5，电源槽 16，风扇槽 15，总槽位 54。38RU，1687×440×640mm，最大满配 ≤440kg。19 号槽仅满配 5 块交换网板时可用。"),
}

KEEP_STATUS = {"官网已核实", "官方规格已补充"}
CONTROLS = ("CR16018", "CR16016-X", "CR16000-M16")


def price_of(ctx, device):
    res = ctx.compute_device(device)
    lc = next(x for x in res["bom_lines"] if x["pn"] == "NET-RTR-LC")
    return res["standard_price"], res["full_price"], lc["qty"], lc["full_qty"]


def snapshot(device):
    return (device.expansion_slots, device.rack_units, device.power_spec, device.form_factor, device.verify_status)


def alloc_ids(db):
    used = set()
    max_seq = 0
    for sid, seq in db.query(NetworkDevice.standard_id, NetworkDevice.seq_no).all():
        if seq:
            max_seq = max(max_seq, int(seq))
        tail = (sid or "").split("-")[-1]
        if tail.isdigit():
            used.add(int(tail))
    number = max(used or {0}) + 1
    return number, max_seq + 1, used


def add_fields(db, product, pairs):
    existing = {
        (f.section, f.field_name)
        for f in db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).all()
    }
    order = len(existing)
    for name, value in pairs:
        if (SECTION, name) in existing:
            continue
        db.add(DeviceSpecField(
            product_id=product.id, section=SECTION, field_name=name, field_value=value, sort_order=order,
        ))
        order += 1
    db.flush()
    product.field_count = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).count()


def ensure_product(db, device, remark):
    product = db.get(DeviceSpecProduct, device.spec_product_id) if device.spec_product_id else None
    if product is None:
        product = DeviceSpecProduct(
            batch=BATCH,
            source="原厂硬件描述",
            manufacturer=MFR,
            series=device.series,
            model=device.model,
            device_category="网络",
            collection_result="已提取",
            site="H3C官网",
            page_url=SOURCE_URL,
            collect_date="2025-08",
            channel_type="原厂硬件描述",
            channel_note="CR16000-F 硬件描述 5W107 产品介绍",
            field_count=0,
            remark=remark,
        )
        db.add(product)
        db.flush()
        device.spec_product_id = product.id
    elif not product.page_url:
        product.page_url = SOURCE_URL
    return product


def apply_columns(device, slots, rack, power, note):
    if device.expansion_slots is None:
        device.expansion_slots = slots
    if device.rack_units is None and rack is not None:
        device.rack_units = rack
    if device.form_factor in (None, ""):
        device.form_factor = "框式"
    if device.power_spec in (None, ""):
        device.power_spec = power
    if not device.spec_summary:
        device.spec_summary = "硬件描述5W107：" + note
    elif "5W107" not in device.spec_summary:
        device.spec_summary = device.spec_summary.rstrip() + " | 硬件描述5W107：" + note
    if device.verify_status not in KEEP_STATUS:
        if not device.spec_match_method:
            device.spec_match_method = "原厂手册/型号精确匹配"
        if device.verify_status in (None, "", "模型初算"):
            device.verify_status = "原厂手册已映射"
    if not device.source_level:
        device.source_level = "A"
    if not device.source_url:
        device.source_url = SOURCE_URL
    if not device.evidence_file:
        device.evidence_file = HTML_REL


def main():
    apply = "--apply" in sys.argv
    for power in [v[2] for v in UPDATES.values()] + [v["power"] for v in CREATES.values()]:
        if any(word in power.lower() for word in TRIGGERS):
            raise SystemExit(power)
    db = SessionLocal()
    try:
        devices = []
        for name in UPDATES:
            device = db.query(NetworkDevice).filter(
                NetworkDevice.manufacturer == MFR,
                NetworkDevice.model == name,
                NetworkDevice.is_archived == False,
            ).one()
            devices.append(device)
        controls = [
            db.query(NetworkDevice).filter(
                NetworkDevice.manufacturer == MFR,
                NetworkDevice.model == name,
                NetworkDevice.is_archived == False,
            ).one()
            for name in CONTROLS
        ]
        ctx = load_network_context(db)
        before = {d.id: price_of(ctx, d) for d in devices}
        before_controls = {c.model: (snapshot(c), price_of(ctx, c)[:2]) for c in controls}
        for device in devices:
            slots, rack, power, _lc = UPDATES[device.model]
            note = NOTES[device.model]
            product = ensure_product(db, device, "业务板槽写入设备槽位。总槽位、主控槽和交换网板槽不并入。")
            add_fields(db, product, [("机箱", note), ("环境", ENV), ("页面存档", HTML_REL)])
            apply_columns(device, slots, rack, power, note)
        number, seq_no, used = alloc_ids(db)
        created = []
        for name, spec in CREATES.items():
            exists = db.query(NetworkDevice).filter(
                NetworkDevice.manufacturer == MFR,
                NetworkDevice.model == name,
                NetworkDevice.is_archived == False,
            ).one_or_none()
            if exists:
                raise SystemExit(f"already exists {name}")
            while number in used:
                number += 1
            device = NetworkDevice(
                seq_no=seq_no,
                standard_id=f"NET-{number:05d}",
                source_sheet="B_路由器",
                manufacturer=MFR,
                series="CR16000-F",
                model=name,
                category_3="路由器",
                network_family="路由器",
                template_id="T-RTR-CORE",
                classify_basis="运营商/核心集群框式路由器",
                is_poe=False,
            )
            db.add(device)
            db.flush()
            used.add(number)
            number += 1
            seq_no += 1
            product = ensure_product(db, device, "手册点名的整机。只写该款自己的槽位和高度。")
            add_fields(db, product, [("机箱", spec["note"]), ("环境", ENV), ("页面存档", HTML_REL)])
            apply_columns(device, spec["slots"], spec["rack"], spec["power"], spec["note"])
            created.append(device)
        db.flush()
        ctx2 = load_network_context(db)
        bad = []
        changed = []
        for device in devices:
            after = price_of(ctx2, device)
            slots, rack, power, lc = UPDATES[device.model]
            if device.expansion_slots != slots:
                bad.append((device.model, "slots", device.expansion_slots))
            if rack is not None and device.rack_units != rack:
                bad.append((device.model, "rack", device.rack_units))
            if rack is None and device.rack_units is not None:
                bad.append((device.model, "rack-should-stay-empty", device.rack_units))
            if (after[2], after[3]) != lc:
                bad.append((device.model, "lc", after[2:], lc))
            if any(word in (device.power_spec or "").lower() for word in TRIGGERS):
                bad.append((device.model, "power", device.power_spec))
            if device.verify_status == "官网已核实" and device.model != "CR16014-F":
                bad.append((device.model, "status"))
            if device.model == "CR16014-F" and device.verify_status != "官网已核实":
                bad.append((device.model, "downgraded", device.verify_status))
            if after[:2] != before[device.id][:2]:
                changed.append((device.model, before[device.id][:2], after[:2], after[2:]))
            print(device.standard_id, device.model, "slots", device.expansion_slots, "rack", device.rack_units, "price", before[device.id][:2], "->", after[:2])
        for device in created:
            spec = CREATES[device.model]
            after = price_of(ctx2, device)
            if device.expansion_slots != spec["slots"] or device.rack_units != spec["rack"]:
                bad.append((device.model, "new", device.expansion_slots, device.rack_units))
            if (after[2], after[3]) != spec["lc"]:
                bad.append((device.model, "lc", after[2:], spec["lc"]))
            changed.append((device.model, None, after[:2], after[2:]))
            print("NEW", device.standard_id, device.model, "slots", device.expansion_slots, "rack", device.rack_units, after[:2])
        for control in controls:
            now = (snapshot(control), price_of(ctx2, control)[:2])
            if now != before_controls[control.model]:
                bad.append((control.model, "control", now))
        if bad:
            print("unexpected", bad)
            raise SystemExit("spec mismatch")
        audit = {
            "url": SOURCE_URL,
            "updated": [d.model for d in devices],
            "created": [d.standard_id + " " + d.model for d in created],
            "price_changed": [
                {"model": a, "before": b, "after": c, "line_cards": d} for a, b, c, d in changed
            ],
            "left_unchanged": list(CONTROLS),
        }
        out = ROOT / "docs/数据纠偏记录" / f"H3C_CR16000F_hw_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
        if apply:
            if not HTML_SRC.is_file():
                raise SystemExit(f"missing html {HTML_SRC}")
            HTML_DEST.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(HTML_SRC, HTML_DEST)
            out.write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
            db.commit()
            print("applied", out)
        else:
            db.rollback()
            print("preview rollback")
    finally:
        db.close()


if __name__ == "__main__":
    main()
