"""按 NetApp AFF 系列页录入仍无规格的现役型号。默认预览回滚，--apply 提交。

最大 SSD 是横向扩展总数，不写入本机盘位。机内槽数按页面写入盘位上限，即使入门模板因此改价。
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
URL = "https://www.netapp.com/aff-series/"
SECTION = "NetApp AFF 系列页"
METHOD = "原厂系列页/型号精确匹配"
STATUS = "原厂系列页已映射"
NOTE = "NetApp AFF 系列页对照表。最大 SSD 是扩展总数，未写入本机盘位。机内槽数按页面写入盘位上限。"
NVME = "NVMe/FC、FC、iSCSI、NFS、SMB/CIFS、S3"
PLAIN = "FC、iSCSI、NFS、SMB/CIFS、S3"
KEEP = ("template_id", "original_price", "cache_gb", "media_type", "controller_count",
        "max_controllers", "port_count", "storage_family", "category_3")
EXPECTED = {
    "STO-03418": (2636700, 3198400),
    "STO-03465": (2636700, 3198400),
    "STO-03464": (780600, 998200),
    "STO-03417": (349800, 446600),
    "STO-03463": (349800, 446600),
    "STO-03462": (225400, 312800),
    "STO-03421": (780600, 998200),
    "STO-03420": (349800, 446600),
    "STO-03419": (225400, 312800),
}


MODELS = [
    {
        "standard_id": "STO-03418", "model": "AFF A1K",
        "rack_units": None, "max_drives": None,
        "fields": [
            ("系列", "AFF A 系列。页面写该系列面向高性能负载，最高约 4000 万 IOPS、1TB/s 吞吐。"),
            ("横向扩展", "最多 24 个节点。"),
            ("最大 SSD", "2880。这是横向扩展后的 SSD 总数，不是单台控制框盘位，未写入计价盘位。"),
            ("有效容量", "最大有效容量 330PB。"),
            ("形态", "控制框形态为 2×2U。本页未写单一机架 U 数，也未写机内 SSD 槽数，两项都未写入计价字段。"),
            ("功耗", "典型功耗 2718W，页面注明含 NS224。"),
            ("IOPS", "最高 40M。"),
            ("软件", "ONTAP。"),
            ("协议", NVME + "。"),
        ],
    },
    {
        "standard_id": "STO-03465", "model": "AFF A90",
        "rack_units": 4, "max_drives": 48,
        "fields": [
            ("系列", "AFF A 系列。页面写该系列面向高性能负载，最高约 4000 万 IOPS、1TB/s 吞吐。"),
            ("认证", "页面写 AFF A90 通过 NVIDIA DGX SuperPOD 认证。"),
            ("横向扩展", "最多 24 个节点。"),
            ("最大 SSD", "2880。这是横向扩展后的 SSD 总数，不是单台控制框盘位。"),
            ("有效容量", "最大有效容量 330PB。"),
            ("形态", "4U 控制框，机内 48 个 SSD 槽。机架高度和本机盘位按此写入。"),
            ("功耗", "典型功耗 1950W。"),
            ("IOPS", "最高 40M。"),
            ("软件", "ONTAP。"),
            ("协议", NVME + "。"),
        ],
    },
    {
        "standard_id": "STO-03464", "model": "AFF A70",
        "rack_units": 4, "max_drives": 48,
        "fields": [
            ("系列", "AFF A 系列。页面写该系列面向高性能负载，最高约 4000 万 IOPS、1TB/s 吞吐。"),
            ("横向扩展", "最多 24 个节点。"),
            ("最大 SSD", "2880。这是横向扩展后的 SSD 总数，不是单台控制框盘位。"),
            ("有效容量", "最大有效容量 330PB。"),
            ("形态", "4U 控制框，机内 48 个 SSD 槽。机架高度和本机盘位按此写入。"),
            ("功耗", "典型功耗 1232W。"),
            ("IOPS", "最高 40M。"),
            ("软件", "ONTAP。"),
            ("协议", NVME + "。"),
        ],
    },
    {
        "standard_id": "STO-03417", "model": "AFF A50",
        "rack_units": 2, "max_drives": 24,
        "fields": [
            ("系列", "AFF A 系列。页面写该系列面向高性能负载，最高约 4000 万 IOPS、1TB/s 吞吐。"),
            ("横向扩展", "最多 24 个节点。"),
            ("最大 SSD", "1440。这是横向扩展后的 SSD 总数，不是单台控制框盘位。"),
            ("有效容量", "最大有效容量 185PB。"),
            ("形态", "2U 控制框，机内 24 个 SSD 槽。机架高度和本机盘位按此写入。"),
            ("功耗", "典型功耗 512W。"),
            ("IOPS", "最高 40M。"),
            ("软件", "ONTAP。"),
            ("协议", NVME + "。"),
        ],
    },
    {
        "standard_id": "STO-03463", "model": "AFF A30",
        "rack_units": 2, "max_drives": 24,
        "fields": [
            ("系列", "AFF A 系列。页面写该系列面向高性能负载，最高约 4000 万 IOPS、1TB/s 吞吐。"),
            ("横向扩展", "最多 8 个节点。"),
            ("最大 SSD", "288。这是横向扩展后的 SSD 总数，不是单台控制框盘位。"),
            ("有效容量", "最大有效容量 36.2PB。"),
            ("形态", "2U 控制框，机内 24 个 SSD 槽。机架高度和本机盘位按此写入。"),
            ("功耗", "典型功耗 495W。"),
            ("IOPS", "页面写随配置变化，未给单一上限。"),
            ("软件", "ONTAP。"),
            ("协议", PLAIN + "。本行未列 NVMe/FC。"),
        ],
    },
    {
        "standard_id": "STO-03462", "model": "AFF A20",
        "rack_units": 2, "max_drives": 24,
        "fields": [
            ("系列", "AFF A 系列。页面写该系列面向高性能负载，最高约 4000 万 IOPS、1TB/s 吞吐。"),
            ("横向扩展", "最多 6 个节点。"),
            ("最大 SSD", "144。这是横向扩展后的 SSD 总数，不是单台控制框盘位，未写入计价盘位。"),
            ("有效容量", "最大有效容量 18.8PB。"),
            ("形态", "2U 控制框，机内 24 个 SSD 槽。机架高度和本机盘位按此写入。"),
            ("功耗", "典型功耗 432W。"),
            ("IOPS", "页面写随配置变化，未给单一上限。"),
            ("软件", "ONTAP。"),
            ("协议", PLAIN + "。本行未列 NVMe/FC。"),
        ],
    },
    {
        "standard_id": "STO-03421", "model": "AFF C80",
        "rack_units": 4, "max_drives": 48,
        "fields": [
            ("系列", "AFF C 系列。页面写该系列从 122TB 扩展到 700PB，面向通用和混合负载。"),
            ("横向扩展", "最多 24 个节点。"),
            ("原始容量", "14.7PB。"),
            ("有效容量", "最大有效容量 707PB。"),
            ("密度", "4U 内原始容量最高 3PB。"),
            ("形态", "4U 控制框，机内 48 个 SSD 槽。机架高度和本机盘位按此写入。"),
            ("功耗", "典型功耗 1654W。"),
            ("软件", "ONTAP。"),
            ("协议", NVME + "。"),
        ],
    },
    {
        "standard_id": "STO-03420", "model": "AFF C60",
        "rack_units": 2, "max_drives": 24,
        "fields": [
            ("系列", "AFF C 系列。页面写该系列从 122TB 扩展到 700PB，面向通用和混合负载。"),
            ("横向扩展", "最多 8 个节点。"),
            ("原始容量", "7.3PB。"),
            ("有效容量", "最大有效容量 118PB。"),
            ("密度", "2U 内原始容量最高 1.5PB。"),
            ("形态", "2U 控制框，机内 24 个 SSD 槽。机架高度和本机盘位按此写入。"),
            ("功耗", "典型功耗 628W。"),
            ("软件", "ONTAP。"),
            ("协议", NVME + "。"),
        ],
    },
    {
        "standard_id": "STO-03419", "model": "AFF C30",
        "rack_units": 2, "max_drives": 24,
        "fields": [
            ("系列", "AFF C 系列。页面写该系列从 122TB 扩展到 700PB，面向通用和混合负载。"),
            ("横向扩展", "最多 8 个节点。"),
            ("原始容量", "2.2PB。"),
            ("有效容量", "最大有效容量 29.4PB。"),
            ("密度", "2U 内原始容量最高 736.8TB。"),
            ("形态", "2U 控制框，机内 24 个 SSD 槽。机架高度和本机盘位按此写入。"),
            ("功耗", "典型功耗 628W。"),
            ("软件", "ONTAP。"),
            ("协议", NVME + "。"),
        ],
    },
]


def run(apply=False):
    assert len(METHOD) <= 32 and len(STATUS) <= 64 and len(NOTE) <= 255
    audit = {"status": "preview", "source": URL, "models": []}
    with SessionLocal() as db:
        targets = []
        for spec in MODELS:
            d = db.query(StorageDevice).filter_by(standard_id=spec["standard_id"]).with_for_update().one()
            assert d.model == spec["model"] and d.spec_product_id is None
            targets.append((d, spec))
        ids = {d.id for d, _ in targets}
        untouched = {
            "STO-03422": "AFF C400",
            "STO-03466": "AFF C800",
        }
        for sid, model in untouched.items():
            other = db.query(StorageDevice).filter_by(standard_id=sid).one()
            assert other.model == model and other.spec_product_id is None
        ctx = load_storage_context(db)
        before = {d.id: ctx.compute_device(d) for d, _ in targets}
        kept = {d.id: {k: getattr(d, k) for k in KEEP} for d, _ in targets}
        drives_before = {d.id: d.max_drives for d, _ in targets}
        others = {x.id: dump(x) for x in db.query(StorageDevice).filter(StorageDevice.id.notin_(ids))}
        for d, spec in targets:
            sp = DeviceSpecProduct(
                batch="NetApp原厂系列页_20261202", source="NetApp",
                product_code=d.standard_id, manufacturer=d.manufacturer, series=d.series, model=d.model,
                device_category="存储", collection_result="已补采", site="NetApp",
                page_url=URL, collect_date="2026-12-02", channel_type="原厂系列页", channel_note=NOTE,
                remark="证据 data/device_specs/web/netapp/AFF_series_netapp_20261202.html。对照表由页面实读，直链下载返回 403。",
            )
            for i, (name, value) in enumerate(spec["fields"]):
                sp.fields.append(DeviceSpecField(section=SECTION, field_name=name, field_value=value, sort_order=i))
            sp.field_count = len(sp.fields)
            db.add(sp)
            db.flush()
            d.spec_product_id = sp.id
            d.spec_match_method = METHOD
            d.verify_status = STATUS
            if spec["rack_units"] is not None:
                d.rack_units = spec["rack_units"]
            if spec["max_drives"] is not None:
                d.max_drives = spec["max_drives"]
            db.flush()
            audit["models"].append({"standard_id": d.standard_id, "spec_id": sp.id, "model": d.model})
        after_ctx = load_storage_context(db)
        for d, spec in targets:
            after = after_ctx.compute_device(d)
            std, full = EXPECTED[d.standard_id]
            assert after["standard_price"] == before[d.id]["standard_price"] == std
            assert after["full_price"] == before[d.id]["full_price"] == full
            assert all(getattr(d, k) == v for k, v in kept[d.id].items())
            if spec["max_drives"] is None:
                assert d.max_drives is None and drives_before[d.id] is None
            else:
                assert d.max_drives == spec["max_drives"]
            if spec["rack_units"] is None:
                assert d.rack_units is None
            else:
                assert d.rack_units == spec["rack_units"]
        for sid in untouched:
            still = db.query(StorageDevice).filter_by(standard_id=sid).one()
            assert still.spec_product_id is None
        assert all(dump(db.get(StorageDevice, k)) == v for k, v in others.items())
        path = ROOT / "docs/数据纠偏记录" / ("NetApp_AFF_series_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
        path.write_text(json.dumps(audit, ensure_ascii=False, indent=2, default=str))
        if apply:
            db.commit()
            audit["status"] = "applied"
            path.write_text(json.dumps(audit, ensure_ascii=False, indent=2, default=str))
        else:
            db.rollback()
    print(json.dumps({"status": audit["status"], "count": len(audit["models"]), "audit": str(path)}, ensure_ascii=False))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--apply", action="store_true")
    run(p.parse_args().apply)
