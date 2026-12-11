"""按《H3C S12500系列路由交换机 安装指导-6W204》附录 A 补主机。

主机参数表的 6 个交直流机箱按各自的行写入。业务板槽写入 expansion_slots。
主控槽、交换网板槽、风扇框和电源模块槽不并入业务槽。
电源模块是选配，电源字段不写「双」或「冗余」。
-1/-2/-3 只出现在交换网板适用主机一列，主机参数表没有它们的尺寸和槽位，不从 S12508/S12518 抄。
单板、风扇框、电源模块、电源线和电源系统不建成整机。
不改不带交直流后缀的 S12504、S12508、S12518。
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

HTML_SRC = Path("/tmp/s12500-6w204-a.html")
HTML_REL = "网络-新华三/H3C-S12500-安装指导-6W204-附录A.html"
HTML_DEST = ROOT / "data/device_specs/html" / HTML_REL
SOURCE_URL = "https://www.h3c.com/cn/d_202006/1308153_30005_0.htm#_Toc43391469"
MFR = "新华三/H3C"
SECTION = "安装指导6W204附录A"
BATCH = "新华三安装指导补录_20261205"
AC_POWER = "交流机箱，电源模块选配"
DC_POWER = "直流机箱，电源模块选配"
TRIGGERS = ("双", "冗余", "redundant", "dual", "1+1")
CONTROLS = ("S12504", "S12508", "S12518", "S12504-S", "S12508-S")

# slots, rack, template, power, note. Dimensions in the table are H×W×D.
HOSTS = {
    "S12504-AC": (4, 10, "T-SW-CHASSIS-M", "中大型园区框式交换机", AC_POWER,
                  "业务板槽 2～5 号共 4 个。主控槽 0～1 号共 2 个，交换网板槽 6～9 号共 4 个，都不并入业务槽。"
                  "尺寸 442mm×442mm×734mm（高×宽×深），10RU。净重 56.5kg，满配 ≤105kg。"
                  "整机最大输入功耗 3260W，单板/风扇最大功耗 2933W，热耗散 10008 BTU/H，最大输入电流 14.8A@220V AC。"
                  "交流电源框集成在机箱上，交流电源模块选配，每个电源框最多 6 个。适用交换网板 LST2SF08C1，建议配置 3～4 块。"),
    "S12504-DC": (4, 10, "T-SW-CHASSIS-M", "中大型园区框式交换机", DC_POWER,
                  "业务板槽 2～5 号共 4 个。主控槽 0～1 号共 2 个，交换网板槽 6～9 号共 4 个，都不并入业务槽。"
                  "外观与 S12504-AC 同类，本文不另附图。尺寸 442mm×442mm×734mm（高×宽×深），10RU。净重 58.5kg，满配 ≤105kg。"
                  "整机最大输入功耗 3300W，单板/风扇最大功耗 2933W，热耗散 10008 BTU/H，最大输入电流 68.8A@48V DC。"
                  "直流电源框集成在机箱上，直流电源模块选配，最多 6 个。适用交换网板 LST2SF08C1。"),
    "S12508-AC": (8, 22, "T-SW-CHASSIS-H", "旗舰数据中心/核心框式交换机", AC_POWER,
                  "业务板槽 2～9 号共 8 个。主控槽 0～1 号共 2 个，交换网板槽 10～18 号共 9 个，都不并入业务槽。"
                  "尺寸 975mm×442mm×740mm（高×宽×深），22RU。净重 110.0kg，满配 ≤200kg。"
                  "整机最大输入功耗 9110W，单板/风扇最大功耗 8206W，热耗散 28002 BTU/H，最大输入电流 41.4A@220V AC。"
                  "交流电源框集成在机箱上，交流电源模块选配，每个电源框最多 8 个。建议配置 6～9 块交换网板。"),
    "S12508-DC": (8, 22, "T-SW-CHASSIS-H", "旗舰数据中心/核心框式交换机", DC_POWER,
                  "业务板槽 2～9 号共 8 个。主控槽 0～1 号共 2 个，交换网板槽 10～18 号共 9 个，都不并入业务槽。"
                  "外观与交流机箱同类，本文不另附图。尺寸 975mm×442mm×740mm（高×宽×深），22RU。净重 111.4kg，满配 ≤200kg。"
                  "整机最大输入功耗 9210W，单板/风扇最大功耗 8206W，热耗散 28002 BTU/H，最大输入电流 191.9A@48V DC。"
                  "直流电源模块选配，最多 8 个。"),
    "S12518-AC": (18, 38, "T-SW-CHASSIS-H", "旗舰数据中心/核心框式交换机", AC_POWER,
                  "业务板槽 2～19 号共 18 个。主控槽 0～1 号共 2 个，交换网板槽 20～28 号共 9 个，都不并入业务槽。"
                  "尺寸 1686mm×442mm×740mm（高×宽×深），38RU。净重 176.8kg，满配 ≤335kg。"
                  "整机最大输入功耗 17190W，单板/风扇最大功耗 15486W，热耗散 52844 BTU/H，最大输入电流 78.1A@220V AC。"
                  "交流电源模块选配，最多 16 个。建议配置 6～9 块交换网板。"),
    "S12518-DC": (18, 38, "T-SW-CHASSIS-H", "旗舰数据中心/核心框式交换机", DC_POWER,
                  "业务板槽 2～19 号共 18 个。主控槽 0～1 号共 2 个，交换网板槽 20～28 号共 9 个，都不并入业务槽。"
                  "外观与交流机箱同类，本文不另附图。尺寸 1686mm×442mm×740mm（高×宽×深），38RU。净重 179.6kg，满配 ≤335kg。"
                  "整机最大输入功耗 17380W，单板/风扇最大功耗 15486W，热耗散 52844 BTU/H，最大输入电流 362.1A@48V DC。"
                  "直流电源模块选配，最多 16 个。"),
}
# Named only as the fabric board's applicable host. No own row in table A-1.
VARIANTS = {
    "S12508-AC-1": "交换网板 LST1SF08B1 的适用主机。主机参数表没有该型号单独一行，未写入高度、尺寸、重量、功耗和业务槽。",
    "S12508-DC-1": "交换网板 LST1SF08B1 的适用主机。主机参数表没有该型号单独一行，未写入高度、尺寸、重量、功耗和业务槽。",
    "S12518-AC-1": "交换网板 LST1SF18B1 的适用主机。主机参数表没有该型号单独一行，未写入高度、尺寸、重量、功耗和业务槽。",
    "S12518-DC-1": "交换网板 LST1SF18B1 的适用主机。主机参数表没有该型号单独一行，未写入高度、尺寸、重量、功耗和业务槽。",
    "S12508-AC-2": "交换网板 LST2SF08C1 的适用主机。主机参数表没有该型号单独一行，未写入高度、尺寸、重量、功耗和业务槽。",
    "S12508-DC-2": "交换网板 LST2SF08C1 的适用主机。主机参数表没有该型号单独一行，未写入高度、尺寸、重量、功耗和业务槽。",
    "S12518-AC-2": "交换网板 LST2SF18C1 的适用主机。主机参数表没有该型号单独一行，未写入高度、尺寸、重量、功耗和业务槽。",
    "S12518-DC-2": "交换网板 LST2SF18C1 的适用主机。主机参数表没有该型号单独一行，未写入高度、尺寸、重量、功耗和业务槽。",
    "S12508-AC-3": "交换网板 LST1SF08E1 的适用主机。主机参数表没有该型号单独一行，未写入高度、尺寸、重量、功耗和业务槽。",
    "S12508-DC-3": "交换网板 LST1SF08E1 的适用主机。主机参数表没有该型号单独一行，未写入高度、尺寸、重量、功耗和业务槽。",
    "S12518-AC-3": "交换网板 LST1SF18E1 的适用主机。主机参数表没有该型号单独一行，未写入高度、尺寸、重量、功耗和业务槽。",
    "S12518-DC-3": "交换网板 LST1SF18E1 的适用主机。主机参数表没有该型号单独一行，未写入高度、尺寸、重量、功耗和业务槽。",
}


def next_standard_id(db) -> tuple[str, int]:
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
    pn = "NET-LC-48G" if device.template_id == "T-SW-CHASSIS-M" else "NET-LC-100G"
    lc = next(x for x in res["bom_lines"] if x["pn"] == pn)
    return res["standard_price"], res["full_price"], lc["qty"], lc["full_qty"]


def snapshot(device):
    return (
        device.expansion_slots, device.rack_units, device.power_spec,
        device.form_factor, device.verify_status, device.template_id,
        device.downlink_ports, device.uplink_ports,
    )


def attach_spec(db, device, note):
    product = db.get(DeviceSpecProduct, device.spec_product_id) if device.spec_product_id else None
    if product is None:
        product = DeviceSpecProduct(
            batch=BATCH, source="原厂安装指导", manufacturer=MFR, series="S12500",
            model=device.model, device_category="网络", collection_result="已提取",
            site="H3C官网", page_url=SOURCE_URL, collect_date="2020-06",
            channel_type="原厂安装指导", channel_note="6W204 附录A，只写该主机自己的规格。",
            field_count=0, remark="业务槽不含主控槽和网板槽。电源模块选配。",
        )
        db.add(product)
        db.flush()
        device.spec_product_id = product.id
    elif not product.page_url:
        product.page_url = SOURCE_URL
    existing = {(f.section, f.field_name) for f in db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).all()}
    order = len(existing)
    for name, value in (("型号规格", note), ("页面存档", HTML_REL), ("页面地址", SOURCE_URL)):
        if (SECTION, name) in existing:
            continue
        db.add(DeviceSpecField(product_id=product.id, section=SECTION, field_name=name, field_value=value, sort_order=order))
        order += 1
    db.flush()
    product.field_count = order
    if not device.spec_summary:
        device.spec_summary = "安装指导6W204附录A：" + note
    elif "6W204" not in device.spec_summary:
        device.spec_summary = device.spec_summary.rstrip() + " | 安装指导6W204附录A：" + note
    if not device.source_url:
        device.source_url = SOURCE_URL
    if not device.evidence_file:
        device.evidence_file = HTML_REL
    if not device.source_level:
        device.source_level = "A"


def make_device(db, model, template_id, basis):
    standard_id, seq_no = next_standard_id(db)
    device = NetworkDevice(
        seq_no=seq_no, standard_id=standard_id, source_sheet="A_以太网交换机",
        manufacturer=MFR, series="S12500", model=model, category_3="以太网交换机",
        network_family="以太网交换机", template_id=template_id, classify_basis=basis,
        is_poe=False, spec_match_method="原厂手册/型号精确匹配",
        verify_status="原厂手册已映射", source_level="A",
        source_url=SOURCE_URL, evidence_file=HTML_REL,
    )
    db.add(device)
    db.flush()
    return device


def main():
    apply = "--apply" in sys.argv
    for power in (AC_POWER, DC_POWER):
        if any(word in power.lower() for word in TRIGGERS):
            raise SystemExit(power)
    db = SessionLocal()
    try:
        controls = [db.query(NetworkDevice).filter(
            NetworkDevice.manufacturer == MFR, NetworkDevice.model == name, NetworkDevice.is_archived == False,
        ).one() for name in CONTROLS]
        ctx = load_network_context(db)
        before_controls = {c.model: (snapshot(c), price_of(ctx, c)) for c in controls}
        created = []
        for model, (slots, rack, template_id, basis, power, note) in HOSTS.items():
            found = db.query(NetworkDevice).filter(
                NetworkDevice.manufacturer == MFR, NetworkDevice.model == model, NetworkDevice.is_archived == False,
            ).one_or_none()
            if found is not None:
                raise SystemExit(f"already exists {model}")
            device = make_device(db, model, template_id, basis)
            device.expansion_slots = slots
            device.rack_units = rack
            device.power_spec = power
            device.form_factor = "框式"
            attach_spec(db, device, note)
            created.append(device)
        for model, note in VARIANTS.items():
            found = db.query(NetworkDevice).filter(
                NetworkDevice.manufacturer == MFR, NetworkDevice.model == model, NetworkDevice.is_archived == False,
            ).one_or_none()
            if found is not None:
                raise SystemExit(f"already exists {model}")
            template_id = "T-SW-CHASSIS-H"
            device = make_device(db, model, template_id, "旗舰数据中心/核心框式交换机")
            attach_spec(db, device, note)
            created.append(device)
        db.flush()
        ctx2 = load_network_context(db)
        bad = []
        report = []
        for device in created:
            after = price_of(ctx2, device)
            if device.model in HOSTS:
                slots, rack, template_id, _, power, _ = HOSTS[device.model]
                if device.expansion_slots != slots or device.rack_units != rack or device.power_spec != power:
                    bad.append((device.model, "host fields"))
                full = float(min(16, slots))
                std = float((min(16, slots) + 1) // 2)
                if (after[2], after[3]) != (std, full):
                    bad.append((device.model, "lc", after))
            else:
                if device.expansion_slots is not None or device.rack_units is not None or device.power_spec:
                    bad.append((device.model, "variant copied"))
                if (after[2], after[3]) != (4.0, 8.0):
                    bad.append((device.model, "variant price", after))
            if device.downlink_ports or device.uplink_ports or device.switching_cap_gbps is not None:
                bad.append((device.model, "ports"))
            if any(word in (device.power_spec or "").lower() for word in TRIGGERS):
                bad.append((device.model, "trigger"))
            report.append((device.standard_id, device.model, after, device.expansion_slots, device.rack_units, device.power_spec))
            print(device.standard_id, device.model, after[:2], "lc", after[2:], "slots", device.expansion_slots, "ru", device.rack_units, device.power_spec)
        for control in controls:
            now = (snapshot(control), price_of(ctx2, control))
            if now != before_controls[control.model]:
                bad.append((control.model, "control"))
            print("control", control.standard_id, control.model, price_of(ctx2, control)[:2], "slots", control.expansion_slots)
        if bad:
            print("unexpected", bad)
            raise SystemExit("spec mismatch")
        out = ROOT / "docs/数据纠偏记录" / f"H3C_S12500_ig_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
        audit = {
            "url": SOURCE_URL,
            "created": [{"standard_id": d.standard_id, "model": d.model, "slots": d.expansion_slots, "rack": d.rack_units, "price": price_of(ctx2, d)[:2]} for d in created],
            "not_created": ["LST1*", "LST2*", "LST3*", "CR-IM-MAC1A", "风扇框", "PSE9000", "PSE20K", "电源模块", "0404A*"],
            "left_unchanged": list(CONTROLS),
        }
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
            print("preview rollback", len(created))
    finally:
        db.close()


if __name__ == "__main__":
    main()
