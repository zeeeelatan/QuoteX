"""按用户提供的规格表录入曙光 X730-G30。默认预览回滚，--apply 提交。

实机配置里的内存条数、硬盘块数和 GPU 块数不写入计价字段。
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
BASIS = "本表Gold6133未改CL"
NOTE = "用户提供的规格表。内存条数、硬盘块数和 8 块 GPU 是实机配置，未写入计价字段。代际保持 CL。"
FIELDS = [
    ("产品定位", "x86 架构多卡 GPU 计算服务器，形态为 8 卡 SXM2。"),
    ("主板", "实机记录显示采用超微（Supermicro）X11DGO-T 主板。"),
    ("处理器", "双路（2 颗）Intel Xeon 可扩展处理器。实机认证与部署配置为 2 颗 Intel Xeon Gold 6133，主频 2.50GHz。该配置未改库内 GPU 模板的 CPU。代际仍是 CL。"),
    ("内存", "实机典型配置为 384GB，由 12 条 32GB 组成。这是装机容量，未写内存槽上限，未写入计价内存槽。"),
    ("GPU", "实机典型配置为 8 块 NVIDIA Tesla V100，SXM2 接口，单卡 16GB。未写入标准配置。"),
    ("存储", "实机典型配置为 2 块 480GB SSD。实机记录搭配过 MegaRAID SAS 9631-8i 阵列卡。2 块 SSD 未写入计价盘位。"),
    ("网络", "实机典型配置为 2 个 25GbE 网卡。"),
    ("系统", "官方认证兼容 OpenCloudOS 8、TencentOS Server 3。"),
]
KEEP = ("memory_slots", "max_drives", "cpu_tdp", "template_id", "original_price",
        "generation", "machine_class", "tier", "rack_units", "node_slots")


def run(apply=False):
    assert len(BASIS) <= 32 and len(NOTE) <= 255 and len(METHOD) <= 32 and len(STATUS) <= 64
    audit = {"status": "preview", "source": "用户提供规格表"}
    with SessionLocal() as db:
        d = db.query(m.ServerDevice).filter_by(standard_id="SUGO-H0137").with_for_update().one()
        assert d.model == "X730-G30" and d.spec_product_id is None
        before = context(db).compute_device(d, with_lines=True)
        kept = {k: getattr(d, k) for k in KEEP}
        others = {x.id: dump(x) for x in db.query(m.ServerDevice).filter(m.ServerDevice.id != d.id)}
        sp = DeviceSpecProduct(
            batch="曙光用户规格_20261201", source="用户提供规格表",
            product_code=d.standard_id, manufacturer=d.manufacturer, series=d.series, model=d.model,
            device_category="主机", collection_result="已补采", site="用户提供",
            collect_date="2026-12-01", channel_type="用户提供参数表", channel_note=NOTE,
            remark="表未写机架高度、内存槽上限和盘位上限。实机配置不改计价。阵列卡型号按表内 9631-8i 录入。",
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
        d.source_url = "用户提供的曙光 X730-G30 规格表（2026-12-01）"
        d.cpu_sockets = 2
        d.official_definition = "x86 多卡 GPU 服务器，8 卡 SXM2 形态。本表写双路至强可扩展，实机为 8 块 V100 SXM2。当前仍按库内 GPU 模板计价。"
        d.chassis_note = "本表未写机架高度和盘位上限。库内 4U 未改。384GB 和 2 块 SSD 是实机配置，未写入计价字段。"
        d.correction_note = (d.correction_note or "") + "；2026-12-01按用户提供规格表录入。双路写入 CPU 插槽。未改模板、代际、内存槽、盘位和原价。"
        db.flush()
        after = context(db).compute_device(d, with_lines=True)
        assert all(getattr(d, k) == v for k, v in kept.items())
        assert d.memory_slots is None and d.max_drives is None and d.cpu_sockets == 2 and d.generation == "CL"
        assert after["corrected_price"] == before["corrected_price"] == 137999
        assert "全高" not in (d.chassis_note or "")
        assert all(dump(db.get(m.ServerDevice, k)) == v for k, v in others.items())
        audit["after"] = {"price": after["corrected_price"], "spec_id": sp.id}
        path = ROOT / "docs/数据纠偏记录" / ("Sugon_X730G30_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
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
