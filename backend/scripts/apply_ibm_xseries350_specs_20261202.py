"""按 IBM overview 录入 eServer xSeries 350。默认预览回滚，--apply 提交。

本页的 4 路、16 槽、4U 和 3+3 热插拔与库内计价字段一致，不改这些字段。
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
URL = "https://www.ibm.com/support/pages/overview-ibm-eserver-xseries-350"
SECTION = "IBM overview"
METHOD = "原厂概述/型号精确匹配"
STATUS = "原厂概述已映射"
BASIS = "本页PIIIXeon未改OLD"
NOTE = "IBM overview（2019-01-24 修订，UID ibm1MIGR-58458）。4 路、16 槽、4U 和 6 盘位与库内一致，未改计价字段。"
FIELDS = [
    ("处理器", "Intel Pentium III Xeon。一级缓存 32KB。二级缓存按具体型号为 1MB 或 2MB。前端总线 100MHz。最多 4 颗。未改库内 CPU 路数和代际，代际仍是 OLD。"),
    ("内存", "最高 16GB。类型为 ECC SDRAM Registered DIMM，16 条插槽，4 路交错。槽数与库内 16 一致，未另改。"),
    ("硬盘", "热插拔：标配 3 块瘦型，另可选 3 块瘦型。库内 6 盘位未改。"),
    ("网络", "板载双口 10/100/1000 Ethernet。"),
    ("显示", "S3 显示控制器，兼容 SVGA 和 VGA，显存 8MB SDRAM。"),
    ("电源", "270W，输入 115–230 Vac。最少 1 个，最多 3 个。270W 是电源，未写入 CPU 功耗。"),
    ("形态", "4U Rack model。页面注明规格随机器类型和具体型号而变。库内 4U 未改。"),
    ("保修", "三年上门、部件和人工有限保修。"),
    ("兼容", "xSeries 的 IBM 与非 IBM 设备、适配器、软件和网络操作系统兼容性见 ServerProven：http://www.ibm.com/servers/eserver/serverproven/compat/us/"),
]
KEEP = ("cpu_sockets", "memory_slots", "max_drives", "cpu_tdp", "template_id",
        "original_price", "generation", "machine_class", "tier", "rack_units", "node_slots")


def run(apply=False):
    assert len(BASIS) <= 32 and len(NOTE) <= 255 and len(METHOD) <= 32 and len(STATUS) <= 64
    audit = {"status": "preview", "source": URL}
    with SessionLocal() as db:
        d = db.query(m.ServerDevice).filter_by(standard_id="IBM-H0440").with_for_update().one()
        assert d.model == "eServer xSeries 350" and d.spec_product_id is None
        before = context(db).compute_device(d, with_lines=True)
        kept = {k: getattr(d, k) for k in KEEP}
        others = {x.id: dump(x) for x in db.query(m.ServerDevice).filter(m.ServerDevice.id != d.id)}
        sp = DeviceSpecProduct(
            batch="IBM原厂概述_20261202", source="IBM Support",
            product_code=d.standard_id, manufacturer=d.manufacturer, series=d.series, model=d.model,
            device_category="主机", collection_result="已补采", site="IBM",
            page_url=URL, collect_date="2026-12-02", channel_type="原厂支持页", channel_note=NOTE,
            remark="证据 data/device_specs/web/ibm/xSeries350_ibm_overview_20261202.html。文档修订日 2019-01-24，UID ibm1MIGR-58458，不是上市日。",
        )
        for i, (name, value) in enumerate(FIELDS):
            sp.fields.append(DeviceSpecField(section=SECTION, field_name=name, field_value=value, sort_order=i))
        sp.field_count = len(sp.fields)
        db.add(sp)
        db.flush()
        d.spec_product_id = sp.id
        d.spec_match_method = METHOD
        d.verify_status = STATUS
        d.generation_basis = BASIS
        d.source_url = URL
        d.official_definition = "4U 机架。本页写最多 4 颗 Pentium III Xeon、16 条 DIMM、最高 16GB。当前仍按库内四路机架模板计价。"
        d.chassis_note = "热插拔为标配 3 块瘦型加可选 3 块瘦型。库内 4U、6 盘位未改。270W 是电源。"
        d.correction_note = (d.correction_note or "") + "；2026-12-02按 IBM overview 录入规格。未改模板、代际、路数、内存槽、盘位、U 数、CPU 功耗和原价。"
        db.flush()
        after = context(db).compute_device(d, with_lines=True)
        assert all(getattr(d, k) == v for k, v in kept.items())
        assert d.cpu_sockets == 4 and d.memory_slots == 16 and d.max_drives == 6
        assert d.rack_units == 4 and d.generation == "OLD" and d.cpu_tdp == 80 and d.original_price == 28000
        assert after["corrected_price"] == before["corrected_price"] == 116394
        assert "全高" not in (d.chassis_note or "")
        assert all(dump(db.get(m.ServerDevice, k)) == v for k, v in others.items())
        audit["after"] = {"price": after["corrected_price"], "spec_id": sp.id, "standard_id": d.standard_id}
        path = ROOT / "docs/数据纠偏记录" / ("IBM_xSeries350_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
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
