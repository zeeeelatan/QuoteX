"""按 NetApp FAS 手册 DS-4020-0425 录入仍无规格的 FAS90、FAS70、FAS50、FAS2820。

每 HA 对最大盘数不是机箱内盘位，不写入计价盘位。
FAS90、FAS70 表内同时印着 4U 和 2x2U，不选单一机架高度。
"""
import sys, json, argparse
from pathlib import Path
from datetime import datetime
sys.path.insert(0, str(Path(__file__).parent))
from rebuild_oracle_configs_20261129 import dump
from app.database import SessionLocal
from app.models.storage_pricing import StorageDevice
from app.models.device_spec import DeviceSpecProduct, DeviceSpecField
from app.storage_pricing.engine import load_storage_context

ROOT = Path(__file__).resolve().parents[2]
DOC = "NetApp FAS Storage Arrays Datasheet DS-4020-0425"
METHOD = "原厂手册/型号精确匹配"
STATUS = "原厂手册已映射"
NOTE = "FAS 手册 DS-4020-0425。HA 对最大盘数未写入本机盘位。FAS90 与 FAS70 同时印有 4U 和 2x2U，未选单一高度。"
BASIS = "双控主动-主动（手册：dual controller, active-active；每 HA 对为 2 nodes）"
SERIES = "混合闪存，面向二级存储。正文写可从 2 节点扩展到 24 节点、176PB，这是系列上限；各型号以技术表为准。"


def fields(m):
    return [
        ("手册", "文档", f"{DOC}。© 2025 NetApp。{SERIES}"),
        ("手册", "定位", m["role"]),
        ("手册", "形态", m["form"]),
        ("手册", "可用性", "全部型号设计目标至少 99.9999% 可用性。"),
        ("单 HA 对", "最大盘数", m["ha_drives"] + "。表头为 Maximum Drives per HA pair (2 nodes)。本页未写控制器机箱内盘位数，未写入计价盘位。"),
        ("单 HA 对", "最大原始容量", m["ha_raw"] + "。脚注写原始容量取决于可选硬盘，当前信息以 netapp.com 为准。"),
        ("集群", "横向扩展", m["scale"] + "。节点数和 HA 对数量未写入本机控制器数。"),
        ("核实", "控制器", "手册注明 HA 对规格按双控主动-主动配置。已写入最大控制器数 2。"),
        ("核实", "计价字段", m["pricing_note"]),
    ]


MODELS = [
    {
        "standard_id": "STO-03467", "model": "FAS90",
        "rack_units": None, "std": 1556100, "full": 1828200, "disk_qty": 48, "disk_full": 96,
        "fields": fields({
            "role": "新的高阶系统。性能约为 FAS9500 的 1.35 倍。这是相对性能，不是 FAS9500 的硬件规格。",
            "form": "正文写 4U form factor。技术表同一列印着「4U 2x2U」。两种写法都保留，未写入单一机架高度。",
            "ha_drives": "1440", "ha_raw": "14.7PB",
            "scale": "最多 24 个节点（12 个 HA 对）",
            "pricing_note": "未写入机架高度和盘位上限。模板价格不变。",
        }),
    },
    {
        "standard_id": "STO-03432", "model": "FAS70",
        "rack_units": None, "std": 486800, "full": 559600, "disk_qty": 24, "disk_full": 48,
        "fields": fields({
            "role": "新的中阶整合系统。二次负载性能约为 FAS8300 的 1.85 倍。",
            "form": "正文写 consolidated 4U system。技术表同一列印着「4U 2x2U」。两种写法都保留，未写入单一机架高度。",
            "ha_drives": "1440", "ha_raw": "14.7PB",
            "scale": "最多 24 个节点（12 个 HA 对）",
            "pricing_note": "未写入机架高度和盘位上限。模板价格不变。",
        }),
    },
    {
        "standard_id": "STO-03431", "model": "FAS50",
        "rack_units": 2, "std": 220400, "full": 256800, "disk_qty": 12, "disk_full": 24,
        "fields": fields({
            "role": "新的中阶 2U 系统。二次负载性能约为 FAS8300 的 1.5 倍。",
            "form": "2U。已写入机架高度。",
            "ha_drives": "480", "ha_raw": "10.6PB",
            "scale": "最多 8 个节点（4 个 HA 对）",
            "pricing_note": "机架高度已写入。本页没有机箱内盘位数，盘位上限仍为空。价格不变。",
        }),
    },
    {
        "standard_id": "STO-03430", "model": "FAS2820",
        "rack_units": 2, "std": 86000, "full": 99600, "disk_qty": 8, "disk_full": 12,
        "fields": fields({
            "role": "面向需要简单部署和运维的中小企业，适合大容量场景。",
            "form": "2U。已写入机架高度。",
            "ha_drives": "144", "ha_raw": "2.3PB",
            "scale": "最多 24 个节点（12 个 HA 对）",
            "pricing_note": "机架高度已写入。本页没有机箱内盘位数，盘位上限仍为空。价格不变。",
        }),
    },
]


def run(apply=False):
    assert len(METHOD) <= 32 and len(STATUS) <= 64 and len(NOTE) <= 255
    audit = {"status": "preview", "source": DOC, "models": []}
    with SessionLocal() as db:
        targets = []
        for spec in MODELS:
            d = db.query(StorageDevice).filter_by(standard_id=spec["standard_id"]).with_for_update().one()
            assert d.model == spec["model"] and d.spec_product_id is None
            assert d.rack_units is None and d.max_drives is None and d.media_type is None
            targets.append((d, spec))
        untouched = {
            "STO-03433": "FAS9500",
            "STO-00100": "FAS-2750",
        }
        for sid, model in untouched.items():
            other = db.query(StorageDevice).filter_by(standard_id=sid).one()
            assert other.model == model
        fas2750_spec = db.query(StorageDevice).filter_by(standard_id="STO-00100").one().spec_product_id
        fas9500_spec = db.query(StorageDevice).filter_by(standard_id="STO-03433").one().spec_product_id
        assert fas2750_spec is not None and fas9500_spec is None
        ids = {d.id for d, _ in targets}
        others = {x.id: dump(x) for x in db.query(StorageDevice).filter(StorageDevice.id.notin_(ids))}
        before = {d.id: load_storage_context(db).compute_device(d) for d, _ in targets}
        for d, spec in targets:
            sp = DeviceSpecProduct(
                batch="NetApp原厂手册_20261202", source="NetApp",
                product_code=d.standard_id, manufacturer=d.manufacturer, series=d.series, model=d.model,
                device_category="存储", collection_result="已提取", site="NetApp",
                collect_date="2026-12-02", channel_type="原厂手册", channel_note=NOTE,
                pdf_filename="存储-NetApp/NetApp-FAS-DS-4020-0425.pdf",
                remark="证据 data/device_specs/pdfs/存储-NetApp/NetApp-FAS-DS-4020-0425.pdf。原件 pilot/TASK-152030-NetApp-DS-4020-0425-FAS-Storage-Arrays-Datasheet.pdf。",
            )
            for i, (section, name, value) in enumerate(spec["fields"]):
                sp.fields.append(DeviceSpecField(section=section, field_name=name, field_value=value, sort_order=i))
            sp.field_count = len(sp.fields)
            db.add(sp)
            db.flush()
            d.spec_product_id = sp.id
            d.spec_match_method = METHOD
            d.verify_status = STATUS
            d.max_controllers = 2
            d.controller_basis = BASIS
            if spec["rack_units"] is not None:
                d.rack_units = spec["rack_units"]
            db.flush()
            audit["models"].append({"standard_id": d.standard_id, "model": d.model, "spec_id": sp.id})
        after_ctx = load_storage_context(db)
        for d, spec in targets:
            after = after_ctx.compute_device(d)
            assert before[d.id]["standard_price"] == after["standard_price"] == spec["std"]
            assert before[d.id]["full_price"] == after["full_price"] == spec["full"]
            disk = next(x for x in after["bom_lines"] if "HDD" in x["pn"] or "SSD" in x["pn"])
            assert disk["pn"] == "STO-HDD-SAS24"
            assert disk["qty"] == spec["disk_qty"] and disk["full_qty"] == spec["disk_full"]
            assert d.max_drives is None and d.cache_gb is None and d.media_type is None
            assert d.controller_count is None and d.max_controllers == 2
            if spec["rack_units"] is None:
                assert d.rack_units is None
            else:
                assert d.rack_units == spec["rack_units"]
        assert db.query(StorageDevice).filter_by(standard_id="STO-03433").one().spec_product_id is None
        assert db.query(StorageDevice).filter_by(standard_id="STO-00100").one().spec_product_id == fas2750_spec
        assert all(dump(db.get(StorageDevice, k)) == v for k, v in others.items())
        path = ROOT / "docs/数据纠偏记录" / ("NetApp_FAS_datasheet_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
        path.write_text(json.dumps(audit, ensure_ascii=False, indent=2))
        if apply:
            db.commit()
            audit["status"] = "applied"
            path.write_text(json.dumps(audit, ensure_ascii=False, indent=2))
        else:
            db.rollback()
    print(json.dumps({"status": audit["status"], "count": len(audit["models"]), "audit": str(path)}, ensure_ascii=False))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--apply", action="store_true")
    run(p.parse_args().apply)
