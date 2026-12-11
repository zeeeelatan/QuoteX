"""按用户提供的规格表录入曙光 X580-G30。默认预览回滚，--apply 提交。

部署案例里的 CPU 型号、内存容量和 GPU 块数不写入计价字段。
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
SECTION = "用户提供规格表"
METHOD = "用户参数表/型号精确匹配"
STATUS = "用户提供规格已录入"
BASIS = "本表SKL与CL并存未改CL"
NOTE = "用户提供的规格表。CPU 型号、内存容量和 GPU 块数是部署案例，未写入计价字段。代际保持 CL。"
FIELDS = [
    ("产品定位", "属于曙光 XMachine 系列异构计算 / GPU 服务器，面向 AI 与高性能计算（HPC）。"),
    ("上市时间", "约 2018 年底至 2019 年。"),
    ("处理器", "双路（2 颗）Intel Xeon 可扩展处理器，架构写 Skylake / Cascade Lake。实机部署案例包括 2 颗 Xeon Gold 6142（16 核，2.6GHz）、2 颗 Xeon Gold 6230（20 核，2.1GHz），以及 Xeon Silver 4116（2.1GHz，表中未写颗数）。这些是案例，未改库内 GPU 模板的 CPU。代际仍是 CL。"),
    ("内存", "DDR4 ECC REG，支持 2666 / 2933MHz。实机部署配置有 128GB（32GB×4）、192GB、256GB 等。这些是容量案例，未写内存槽数量，未写入计价内存槽。"),
    ("GPU", "官方认证支持 NVIDIA Tesla T4。实机部署为每台 4 块 Tesla V100（16GB），或每台 2 块 Tesla T4。两种部署不合并，未写入标准配置。"),
    ("系统", "实机部署案例使用 CentOS 7.4。"),
]
KEEP = ("memory_slots", "max_drives", "cpu_tdp", "template_id", "original_price",
        "generation", "machine_class", "tier", "rack_units", "node_slots")


def run(apply=False):
    assert len(BASIS) <= 32 and len(NOTE) <= 255 and len(METHOD) <= 32 and len(STATUS) <= 64
    assert "全高" not in NOTE
    audit = {"status": "preview", "source": "用户提供规格表"}
    with SessionLocal() as db:
        d = db.query(m.ServerDevice).filter_by(standard_id="SUGO-H0136").with_for_update().one()
        assert d.model == "X580-G30" and d.spec_product_id is None
        before = context(db).compute_device(d, with_lines=True)
        kept = {k: getattr(d, k) for k in KEEP}
        others = {x.id: dump(x) for x in db.query(m.ServerDevice).filter(m.ServerDevice.id != d.id)}
        sp = DeviceSpecProduct(
            batch="曙光用户规格_20261201", source="用户提供规格表",
            product_code=d.standard_id, manufacturer=d.manufacturer, series=d.series, model=d.model,
            device_category="主机", collection_result="已补采", site="用户提供",
            collect_date="2026-12-01", channel_type="用户提供参数表", channel_note=NOTE,
            remark="表未写机架高度、内存槽和盘位。部署案例不改计价。",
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
        d.source_url = "用户提供的曙光 X580-G30 规格表（2026-12-01）"
        d.cpu_sockets = 2
        d.official_definition = "XMachine 系列 GPU 服务器。本表写双路至强可扩展（Skylake 与 Cascade Lake），官方认证 Tesla T4。当前仍按库内 GPU 模板计价。"
        d.chassis_note = "本表未写机架高度和盘位。库内 4U 未改。部署内存和 GPU 块数未写入计价字段。"
        if not d.release_date:
            d.release_date = "约2018年底至2019年"
            d.date_basis = "用户提供规格表"
        d.correction_note = (d.correction_note or "") + "；2026-12-01按用户提供规格表录入。双路写入 CPU 插槽。未改模板、代际、内存槽、盘位和原价。"
        db.flush()
        after = context(db).compute_device(d, with_lines=True)
        assert all(getattr(d, k) == v for k, v in kept.items())
        assert d.memory_slots is None and d.max_drives is None and d.cpu_sockets == 2 and d.generation == "CL"
        assert after["corrected_price"] == before["corrected_price"] == 103789
        assert "全高" not in (d.chassis_note or "")
        assert len(d.release_date or "") <= 32 and len(d.date_basis or "") <= 64
        assert all(dump(db.get(m.ServerDevice, k)) == v for k, v in others.items())
        audit["after"] = {"price": after["corrected_price"], "spec_id": sp.id}
        path = ROOT / "docs/数据纠偏记录" / ("Sugon_X580G30_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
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
