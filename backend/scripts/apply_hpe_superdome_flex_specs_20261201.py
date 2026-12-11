"""按 HPE 商店产品页映射 Superdome Flex。默认预览回滚，--apply 提交。

产品页给出 4 到 32 路的平台上限。当前按 8 路模板计价，不把 32 写入路数。
本页没有内存槽数、盘位数和机箱高度，这些字段不改。
"""
import sys, json, argparse
from pathlib import Path
from datetime import datetime
sys.path.insert(0, str(Path(__file__).parent))
from rebuild_oracle_configs_20261129 import dump, context
from app.database import SessionLocal
from app.models import server_pricing as m
from app.models.device_spec import DeviceSpecProduct, DeviceSpecField

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / "data/device_specs/web/hp/SuperdomeFlex_buyhpe_1010323140_20261201.html"
URL = "https://buy.hpe.com/us/en/compute/mission-critical-x86-servers/superdome-flex-servers/hpe-superdome-flex-server/p/1010323140"
SECTION = "HPE 商店产品页 1010323140"
FIELDS = [
    ("规模", "单系统从 4 路按 4 路递增扩到 32 路，最多 32 路 / 896 核。入门是 4 路，处理器可选至强可扩展 Gold 或 Platinum。库内仍按 8 路模板计价，不把 32 写入路数。"),
    ("内存", "共享内存从 768GB 到 48TB。可以只用 DRAM，也可以 DRAM 加 HPE 用的 Intel Optane Persistent Memory 100 系列。本页没有给出内存槽数，不改计价槽位。"),
    ("扩展", "最多 128 张直立 PCIe 卡。本页 What's New 写已刷新硬盘，并支持 A100-80GB。没有给出盘位数量，不改计价盘位，也不把 A100 写成标准配置。"),
    ("管理与分区", "管理可选 Redfish、OpenStack 和 HPE OneView。支持 x86 硬分区 nPars，可以单独维护一个分区。HPE Serviceguard for Linux 是可选的高可用软件，不是这台机器的产品形态。"),
    ("本页未给出", "产品页没有机箱 U 高、内存槽数、盘位数和处理器功耗。页面链接了 QuickSpecs a00026242enw（2026-09-21 的 version 44），这次没有打开该文件，所以没有用它补这些数字。库内机架高度保持 5U。"),
]
KEEP = ("cpu_sockets", "memory_slots", "max_drives", "cpu_tdp", "template_id", "original_price", "generation", "rack_units", "machine_class")


def run(apply=False):
    text = EVIDENCE.read_text("utf-8", "replace")
    assert "4- to 32-sockets" in text
    assert "32 sockets/896 cores" in text
    assert "768 GB up to 48 TB" in text
    assert "128 PCIe standup cards" in text
    assert "A100-80GB" in text
    audit = {"status": "preview", "source": URL, "evidence": str(EVIDENCE)}
    with SessionLocal() as db:
        d = db.query(m.ServerDevice).filter_by(standard_id="HPHP-H0477").with_for_update().one()
        assert d.model == "Superdome Flex" and d.spec_product_id is None
        before = context(db).compute_device(d, with_lines=True)
        kept = {k: getattr(d, k) for k in KEEP}
        others = {x.id: dump(x) for x in db.query(m.ServerDevice).filter(m.ServerDevice.id != d.id)}
        sp = DeviceSpecProduct(
            batch="惠普官网产品页_20261201", source="用户提供 HPE 商店产品页",
            product_code=d.standard_id, manufacturer=d.manufacturer, series=d.series, model=d.model,
            device_category="主机", collection_result="已补采", site="buy.hpe.com",
            collect_date="2026-12-01", channel_type="官网产品页",
            channel_note="buy.hpe.com 产品页 1010323140。4 到 32 路只记规格，不改 8 路模板。本页无槽数和盘位数。",
            remark="链接的 QuickSpecs a00026242enw version 44 本次未打开。",
        )
        for i, (name, value) in enumerate(FIELDS):
            sp.fields.append(DeviceSpecField(section=SECTION, field_name=name, field_value=value, sort_order=i))
        sp.field_count = len(sp.fields)
        db.add(sp)
        db.flush()
        d.spec_product_id = sp.id
        d.spec_match_method = "官网产品页/型号精确匹配"
        d.verify_status = "官网产品页已映射"
        d.official_definition = "单系统可从 4 路按 4 路递增扩到 32 路，最多 896 核；共享内存 768GB 到 48TB。当前仍按 8 路模板计价。"
        d.source_url = URL
        d.generation_basis = "本页至强可扩展与Optane100"
        d.chassis_note = "平台上限是 32 路。本行按 8 路模板计价，路数、内存槽和盘位未改。"
        d.correction_note = (d.correction_note or "") + "；2026-12-01按 HPE 商店产品页映射。未把 32 路写入计价路数。QuickSpecs 未打开，未补槽数、盘位和机箱高度。"
        db.flush()
        after = context(db).compute_device(d, with_lines=True)
        assert all(getattr(d, k) == v for k, v in kept.items())
        assert d.cpu_sockets is None and d.memory_slots is None and d.max_drives is None
        assert after["corrected_price"] == before["corrected_price"] == 485514
        assert len(sp.channel_note) <= 255 and len(d.generation_basis) <= 32
        assert all(dump(db.get(m.ServerDevice, k)) == v for k, v in others.items())
        audit["after"] = {"price": after["corrected_price"], "spec_id": sp.id}
        path = ROOT / "docs/数据纠偏记录" / ("HPE_SuperdomeFlex_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
        path.write_text(json.dumps(audit, ensure_ascii=False, indent=2, default=str))
        if apply:
            db.commit()
            audit["status"] = "applied"
            path.write_text(json.dumps(audit, ensure_ascii=False, indent=2, default=str))
        else:
            db.rollback()
    print(json.dumps({"status": audit["status"], **audit["after"], "audit": str(path)}, ensure_ascii=False))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--apply", action="store_true")
    run(p.parse_args().apply)
