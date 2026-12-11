"""按 IBM overview 录入 eServer xSeries 340。默认预览回滚，--apply 提交。

本页没有机架 U 数和盘位上限。库内 3U、6 盘位、CPU 功耗保持不动。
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
URL = "https://www.ibm.com/support/pages/overview-ibm-eserver-xseries-340"
SECTION = "IBM overview"
METHOD = "原厂概述/型号精确匹配"
STATUS = "原厂概述已映射"
BASIS = "本页PIII未改OLD"
NOTE = "IBM overview（2019-01-24 修订，UID ibm1MIGR-58456）。未写 U 数和盘位上限，未改计价字段。"
FIELDS = [
    ("处理器", "Intel Pentium III，二级缓存 256KB。最多 2 颗。未改库内 CPU 路数和代际，代际仍是 OLD。"),
    ("内存", "最高 4GB。类型为 ECC SDRAM Registered DIMM，4 条非交错插槽。槽数与库内 4 一致，未另改。"),
    ("硬盘", "本页栏目是 available HDD，列的是可选硬盘，不是盘位上限。清单为 9.1GB 7200rpm、18.2GB 7200rpm、9.1GB 10000rpm、18.2B 10000rpm、9.1GB Ultra 160、18.2GB Ultra 160。原文一处写成 Hard DIsk，一处容量写成 18.2B，按原文保留。库内 6 盘位未改。"),
    ("网络", "板载双口 10/100/1000 Ethernet。"),
    ("显示", "S3 显示控制器，兼容 SVGA 和 VGA，显存 8MB SDRAM。"),
    ("电源", "270W，输入 115–230 Vac。最少 1 个，最多 2 个，第二个电源提供冗余。270W 是电源，未写入 CPU 功耗。"),
    ("形态", "Rack model。本页未写机架 U 数。页面注明规格随机器类型和具体型号而变。库内 3U 未改。"),
    ("保修", "三年上门、部件和人工有限保修。"),
    ("兼容", "xSeries 的 IBM 与非 IBM 设备、适配器、软件和网络操作系统兼容性见 ServerProven：http://www.ibm.com/servers/eserver/serverproven/compat/us/"),
]
KEEP = ("cpu_sockets", "memory_slots", "max_drives", "cpu_tdp", "template_id",
        "original_price", "generation", "machine_class", "tier", "rack_units", "node_slots")


def run(apply=False):
    assert len(BASIS) <= 32 and len(NOTE) <= 255 and len(METHOD) <= 32 and len(STATUS) <= 64
    audit = {"status": "preview", "source": URL}
    with SessionLocal() as db:
        d = db.query(m.ServerDevice).filter_by(standard_id="IBM-H0439").with_for_update().one()
        assert d.model == "eServer xSeries 340" and d.spec_product_id is None
        before = context(db).compute_device(d, with_lines=True)
        kept = {k: getattr(d, k) for k in KEEP}
        others = {x.id: dump(x) for x in db.query(m.ServerDevice).filter(m.ServerDevice.id != d.id)}
        sp = DeviceSpecProduct(
            batch="IBM原厂概述_20261202", source="IBM Support",
            product_code=d.standard_id, manufacturer=d.manufacturer, series=d.series, model=d.model,
            device_category="主机", collection_result="已补采", site="IBM",
            page_url=URL, collect_date="2026-12-02", channel_type="原厂支持页", channel_note=NOTE,
            remark="证据 data/device_specs/web/ibm/xSeries340_ibm_overview_20261202.html。文档修订日 2019-01-24，UID ibm1MIGR-58456，不是上市日。",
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
        d.official_definition = "机架式。本页写最多 2 颗 Pentium III、4 条 DIMM、最高 4GB。当前仍按库内机架模板计价。"
        d.chassis_note = "本页只写 Rack model，未写 U 数和盘位上限。库内 3U、6 盘位未改。可选硬盘是容量清单。"
        d.correction_note = (d.correction_note or "") + "；2026-12-02按 IBM overview 录入规格。未改模板、代际、路数、内存槽、盘位、U 数、CPU 功耗和原价。"
        db.flush()
        after = context(db).compute_device(d, with_lines=True)
        assert all(getattr(d, k) == v for k, v in kept.items())
        assert d.cpu_sockets == 2 and d.memory_slots == 4 and d.max_drives == 6
        assert d.rack_units == 3 and d.generation == "OLD" and d.cpu_tdp == 80
        assert after["corrected_price"] == before["corrected_price"] == 26981
        assert "全高" not in (d.chassis_note or "")
        assert all(dump(db.get(m.ServerDevice, k)) == v for k, v in others.items())
        audit["after"] = {"price": after["corrected_price"], "spec_id": sp.id, "standard_id": d.standard_id}
        path = ROOT / "docs/数据纠偏记录" / ("IBM_xSeries340_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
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
