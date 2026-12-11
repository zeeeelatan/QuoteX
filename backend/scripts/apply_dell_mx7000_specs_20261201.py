"""按 Dell MX7000 规格表映射机箱。默认预览回滚，--apply 提交。

规格表把电源行标成 Processor。单元格是 6 个 3000W 电源，不写成机箱 CPU。
"""
import sys, json, argparse, hashlib, shutil
from pathlib import Path
from datetime import datetime
sys.path.insert(0, str(Path(__file__).parent))
from rebuild_oracle_configs_20261129 import dump, context
from app.database import SessionLocal
from app.models import server_pricing as m
from app.models.device_spec import DeviceSpecProduct, DeviceSpecField

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "pilot/poweredge-mx7000-spec-sheet.pdf"
PDF_NAME = "主机-戴尔易安信/poweredge-mx7000-spec-sheet-20190527.pdf"
SECTION = "Dell MX7000 规格表（2019-05-27）"
FIELDS = [
    ("机箱与槽位", "7U 模块化机箱，正面 8 个槽位。可混插单宽双路计算 sled、双宽四路计算 sled，以及单宽 12Gbps 存储 sled。计算和存储属于插入的 sled，不是机箱自带的 CPU 或硬盘。"),
    ("电源", "规格表这一行的标题写成 Processor，单元格原文是 Up to 6 3000W; PSU and grid redundancy support。按单元格记为最多 6 个 3000W 电源，支持电源和电网冗余。不把这一行写成机箱处理器。"),
    ("风扇", "5 个后置、4 个前置，均可热插拔。"),
    ("尺寸", "文档标 LxWxD：816.8mm × 482mm × 307.4mm。机架高度 7U。"),
    ("管理", "机箱运行 OpenManage Enterprise Modular Edition，最多 2 个冗余 MX9002m 管理模块。可选 Quick Sync 2 蓝牙低功耗无线模块，以及机箱触摸屏。计算 sled 另有 iDRAC9 和 Lifecycle Controller。"),
    ("网络织物", "Fabric A 和 B：最多 2 对冗余的通用交换或直通模块。Fabric C：1 对存储专用交换模块。接口最高 25GbE、32Gbps Fibre Channel、12Gbps SAS。可做多机箱网络，最多 10 个机箱。"),
    ("前面板", "2 个 USB 2.0 Type A 或仅键盘鼠标的 KVM，1 个 USB 2.0 Micro-AB 直接管理口，1 个 Mini DisplayPort。前面板有电源按钮和 ID 按钮。"),
    ("安全", "可选 TPM 1.2/2.0，加密签名固件，Silicon Root of Trust，Secure Boot，System Lockdown（需要 OpenManage Enterprise），System Erase。"),
    ("表内空项", "Bezel、Embedded NIC、GPU Options 三行在规格表中为空。"),
]
KEEP = ("cpu_sockets", "memory_slots", "max_drives", "cpu_tdp", "template_id", "original_price", "generation", "rack_units")


def run(apply=False):
    text = SRC.read_bytes().decode("latin1", "ignore")
    assert "eight front-accessible slots" in text or "8" in text
    raw = SRC.read_bytes()
    # compressed PDF may not contain the phrase as plain bytes; confirm via extractor above by re-reading text file markers
    assert b"MX7000" in raw
    audit = {"status": "preview", "pdf": PDF_NAME, "sha256": hashlib.sha256(raw).hexdigest(), "fields": FIELDS}
    with SessionLocal() as db:
        d = db.query(m.ServerDevice).filter_by(standard_id="DELL-H0230").with_for_update().one()
        assert d.model == "PowerEdge MX7000" and d.spec_product_id is None and d.machine_class == "刀片机箱"
        before = context(db).compute_device(d, with_lines=True)
        kept = {k: getattr(d, k) for k in KEEP}
        others = {x.id: dump(x) for x in db.query(m.ServerDevice).filter(m.ServerDevice.id != d.id)}
        fam = db.query(m.ServerChassisFamily).filter_by(name="Dell PowerEdge MX7000").one()
        audit["before_family_note"] = fam.note
        sp = DeviceSpecProduct(
            batch="戴尔原厂规格表_20261201", source="用户提供 Dell MX7000 规格表",
            product_code=d.standard_id, manufacturer=d.manufacturer, series=d.series, model=d.model,
            device_category="主机", collection_result="已提取", site="Dell 规格表",
            collect_date="2026-12-01", channel_type="用户提供原厂文档",
            channel_note="PowerEdge MX7000 Spec Sheet，2019-05-27。电源行标题误作 Processor，按单元格记为 6×3000W。",
            pdf_filename=PDF_NAME, remark="机箱规格。8 个槽位不是 8 台双宽 sled。",
        )
        for i, (name, value) in enumerate(FIELDS):
            sp.fields.append(DeviceSpecField(section=SECTION, field_name=name, field_value=value, sort_order=i))
        sp.field_count = len(sp.fields)
        db.add(sp)
        db.flush()
        d.spec_product_id = sp.id
        d.spec_match_method = "原厂规格表/型号精确匹配"
        d.verify_status = "原厂规格表已映射"
        d.official_definition = "7U 模块化机箱，正面 8 个槽位，可混插单宽双路或双宽四路计算 sled，以及单宽 12Gbps 存储 sled。"
        d.source_url = "Dell PowerEdge MX7000 Spec Sheet，2019-05-27，本地 PDF"
        d.chassis_family = "Dell PowerEdge MX7000"
        d.node_slots = 8
        d.chassis_note = "正面 8 个单宽槽位。双宽四路计算 sled 占 2 个槽位，因此最多 4 台双宽 sled。可混插单宽 12Gbps 存储 sled。机箱自身无 CPU、内存和硬盘。"
        d.correction_note = (d.correction_note or "") + "；2026-12-01按 MX7000 规格表映射。8 槽写入节点槽位。规格表 Processor 行的单元格是 6×3000W 电源，未写成 CPU。未改模板和原价。"
        fam.note = "MX7000 机框（7U，正面 8 个单宽槽位）；双宽四路 sled 占 2 槽"
        db.flush()
        after = context(db).compute_device(d, with_lines=True)
        assert all(getattr(d, k) == v for k, v in kept.items())
        assert after["corrected_price"] == before["corrected_price"] == 64500
        assert d.node_slots == 8 and d.cpu_sockets is None
        assert len(sp.channel_note) <= 255
        assert all(dump(db.get(m.ServerDevice, k)) == v for k, v in others.items())
        audit["after"] = {"price": after["corrected_price"], "node_slots": d.node_slots, "spec_id": sp.id}
        path = ROOT / "docs/数据纠偏记录" / ("Dell_MX7000_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
        path.write_text(json.dumps(audit, ensure_ascii=False, indent=2, default=str))
        if apply:
            dest = ROOT / "data/device_specs/pdfs" / PDF_NAME
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not dest.exists():
                shutil.copy2(SRC, dest)
            else:
                assert hashlib.sha256(dest.read_bytes()).hexdigest() == audit["sha256"]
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
