"""按 S9500E 安装手册 6PW107 附录 A，把四台整机的业务槽和高度写入已有行。

LPU 槽写入 expansion_slots。主控、电源槽、风扇框不并入。
S9508E-V 与库内 S9508EV 归一后是同一型号，不另建一行。
1+1、N+1、N+M 是订购建议，电源配置留空。
S9505E 保持数据中心盒式叶模板，5 槽不缩放线卡。系列行不写。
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
PDF = ROOT / "pilot/H3C S9500E Installation Guide-6PW107-Appendix A Technical Specifications.pdf"
PDF_REL = "网络-新华三/H3C-S9500E-安装手册-6PW107-附录A.pdf"
URL = "https://www.h3c.com/en/d_201208/751736_294551_0.htm"
SECTION = "安装手册6PW107附录A"
TRIGGERS = ("双", "冗余", "redundant", "dual", "1+1")
CONTROLS = ("S9500E", "S9500", "S9505", "S9508", "S9512", "S9508V", "S9505N", "S9512N")

# library model, slots, ru, price, note
JOBS = [
    ("S9505E", 5, 11, (63500, 76300),
     "业务板 LPU 5 槽。主控 2、电源槽 2、风扇框 1，不并入业务槽。水平插槽。高×宽×深 486×442×450mm，11RU。净重 40kg（含假面板，不含风扇、板卡和电源），满配不大于 80kg。系统最大输入 1690W（交流）/1510W（直流）。板卡和风扇最大 1435W。模板保持数据中心盒式叶，5 槽不改变光模块数量。"),
    ("S9508E", 8, 14, (184500, 282900),
     "业务板 LPU 8 槽。主控 2、电源槽 2、风扇框 1，不并入业务槽。水平插槽。620×442×450mm，14RU。净重 50kg，满配不大于 100kg。系统最大输入 2510W（交流）/2250W（直流）。板卡和风扇最大 2135W。"),
    ("S9508EV", 8, 22, (184500, 282900),
     "手册型号 S9508E-V，与库内 S9508EV 为同一型号，不另建。业务板 LPU 8 槽。主控 2、电源槽 2、风扇框 1。垂直插槽。975×436×451mm，22RU。净重 58kg，满配不大于 110kg。系统最大输入 2530W（交流）/2270W（直流）。板卡和风扇最大 2150W。"),
    ("S9512E", 12, 17, (232500, 378900),
     "业务板 LPU 12 槽。主控 2、电源槽 2、风扇框 2，不并入业务槽。水平插槽。753×442×450mm，17RU。净重 60kg，满配不大于 120kg。系统最大输入 3650W（交流）/3270W（直流）。板卡和风扇最大 3100W。"),
]
COMMON = (
    "长期工作温度 0℃～45℃，短期 -10℃～55℃（一年内连续不超过 96 小时，且累计少于 15 天）。"
    "湿度 5%～95% 无冷凝。贮存 -40℃～70℃。可用海拔不高于 4000m，认证海拔不高于 3000m。"
    "交流或直流可选。手册建议配置两块主控和两块电源做 1+1，并建议 N+1 或 N+M，电源配置留空。"
    "线卡、主控、底座卡、子卡、风扇框和电源模块不建成整机。"
)


def price_of(ctx, device):
    res = ctx.compute_device(device)
    return res["standard_price"], res["full_price"]


def snapshot(device):
    return (
        device.template_id, device.expansion_slots, device.rack_units, device.form_factor,
        device.verify_status, device.power_spec, device.model,
    )


def main():
    apply = "--apply" in sys.argv
    db = SessionLocal()
    try:
        controls = [db.query(NetworkDevice).filter(
            NetworkDevice.manufacturer == MFR, NetworkDevice.model == name, NetworkDevice.is_archived == False,
        ).one() for name in CONTROLS]
        ctx = load_network_context(db)
        before_controls = {c.id: (snapshot(c), price_of(ctx, c)) for c in controls}
        touched = []
        for model, slots, ru, expect, note in JOBS:
            device = db.query(NetworkDevice).filter(
                NetworkDevice.manufacturer == MFR, NetworkDevice.model == model, NetworkDevice.is_archived == False,
            ).one()
            if device.expansion_slots is not None or device.rack_units is not None or device.form_factor or device.power_spec:
                raise SystemExit(f"{model} already has physical fields")
            old_price = price_of(ctx, device)
            old_tpl = device.template_id
            product = DeviceSpecProduct(
                batch="新华三未映射补录_20261207", source="原厂安装手册", manufacturer=MFR,
                series=device.series or "S9500", model=model, device_category="网络",
                collection_result="已提取", site="H3C官网", page_url=URL, collect_date="2012-08",
                channel_type="原厂安装手册", channel_note="只写该机型自己的槽位和尺寸。",
                pdf_filename=PDF_REL, field_count=0,
                remark="主控、电源槽和风扇框不并入业务槽。",
            )
            db.add(product)
            db.flush()
            device.spec_product_id = product.id
            for order, (name, value) in enumerate((
                ("型号规格", note), ("系列共性", COMMON), ("手册存档", PDF_REL), ("页面地址", URL),
            )):
                db.add(DeviceSpecField(product_id=product.id, section=SECTION, field_name=name, field_value=value, sort_order=order))
            product.field_count = 4
            device.expansion_slots = slots
            device.rack_units = ru
            device.form_factor = "框式"
            device.evidence_file = PDF_REL
            device.source_url = URL
            device.spec_match_method = "原厂手册/型号精确匹配"
            device.verify_status = "原厂手册已映射"
            device.source_level = "A"
            device.spec_summary = f"{SECTION}：业务板{slots}槽，{ru}RU"
            touched.append((device, old_price, old_tpl, expect, slots, ru))
        ctx2 = load_network_context(db)
        bad = []
        for device, old_price, old_tpl, expect, slots, ru in touched:
            after = price_of(ctx2, device)
            if after != expect:
                bad.append((device.model, "price", old_price, after, expect))
            if device.template_id != old_tpl or device.expansion_slots != slots or float(device.rack_units) != float(ru):
                bad.append((device.model, "frozen", device.template_id, device.expansion_slots, device.rack_units))
            if device.form_factor != "框式" or device.verify_status != "原厂手册已映射":
                bad.append((device.model, "status", device.form_factor, device.verify_status))
            if device.power_spec or any(word in (device.power_spec or "").lower() for word in TRIGGERS):
                bad.append((device.model, "power", device.power_spec))
            print("UPD", device.standard_id, device.model, device.template_id, old_price, "->", after, "slots", slots, "ru", ru)
        for control in controls:
            if (snapshot(control), price_of(ctx2, control)) != before_controls[control.id]:
                bad.append((control.model, "control"))
            print("control", control.standard_id, control.model, control.verify_status, price_of(ctx2, control)[0], "slots", control.expansion_slots)
        if bad:
            print("unexpected", bad)
            raise SystemExit("spec mismatch")
        out = ROOT / "docs/数据纠偏记录" / f"H3C_S9500E_ig_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
        if apply:
            dest = ROOT / "data/device_specs/pdfs" / PDF_REL
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(PDF, dest)
            out.write_text(json.dumps({
                "updated": [
                    {"model": device.model, "standard_id": device.standard_id, "template": device.template_id,
                     "before": list(old_price), "after": list(expect), "slots": slots, "ru": ru}
                    for device, old_price, _tpl, expect, slots, ru in touched
                ],
                "left_unchanged": list(CONTROLS),
            }, ensure_ascii=False, indent=2), encoding="utf-8")
            db.commit()
            print("applied", out)
        else:
            db.rollback()
            print("preview rollback", len(touched))
    finally:
        db.close()


if __name__ == "__main__":
    main()
