"""按 EF 系列手册 DS-4082-0326 录入仍无规格的 EF50、EF80。默认预览回滚，--apply 提交。

机内 24 个 NVMe SSD 槽写入盘位上限，控制器内存写入缓存。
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
DOC = "EF-Series All Flash Arrays Datasheet DS-4082-0326"
METHOD = "原厂手册/型号精确匹配"
STATUS = "原厂手册已映射"
NOTE = "EF 手册 DS-4082-0326。2U 与 24 个机内 NVMe 槽已写入。控制器内存已写入缓存。"
BASIS = "双活控制器（手册：Dual active controller with automated I/O path failover）"
HOSTS = "Windows Server、Linux、MacOS、VMware"
COMMON = (
    "SANtricity。双活控制器，控制器、硬盘、电源、风扇可热插拔。"
    "发布时 EF50 与 EF80 不支持 iSCSI。新系统的 NVIDIA DGX SuperPOD 认证仍为 pending。"
    "异步镜像只列在 EF300、EF300C、EF600、EF600C。"
)


def fields(m):
    return [
        ("手册", "文档", f"{DOC}。© 2025 NetApp，文件生成于 2026-03-16。{COMMON}"),
        ("手册", "形态", "2U，机内 24 个 NVMe SSD 槽。脚注写基础系统可以少配 SSD，未给最少盘数。已写入机架高度和盘位上限 24。"),
        ("手册", "扩展柜", "SAS 扩展为 N/A。扩展后最大原始容量仍是 1.5PB。"),
        ("手册", "控制器内存", m["memory"] + "。已写入缓存上限。"),
        ("手册", "最大 SSD", "24 个 NVMe SSD。与机内槽数相同。"),
        ("手册", "原始容量", "基础系统 1.5PB。"),
        ("手册", "性能", m["perf"] + "。脚注写这是峰值，随负载、协议、连接和介质变化。"),
        ("手册", "功耗", m["power"]),
        ("接口", "每台阵列", m["io"]),
        ("接口", "存储协议", m["proto"] + "。"),
        ("软件", "操作系统", "SANtricity OS 12.0 或更高。"),
        ("软件", "主机操作系统", HOSTS),
        ("核实", "介质", "机内盘为 NVMe SSD。已写入介质 NVMe。"),
        ("核实", "控制器", "已写入最大控制器数 2。未覆盖模板标配控制器数。"),
    ]


MODELS = [
    {
        "standard_id": "STO-03434", "model": "EF50", "template_id": "T-AFA-M",
        "cache_gb": 32, "std": 345400, "full": 435400,
        "disk_pn": "STO-SSD-NVME384", "disk_qty": 12, "disk_full": 24,
        "cache_qty": 1, "cache_full": 1,
        "fields": fields({
            "memory": "32GB",
            "perf": "最高 1,700,000 IOPS；读带宽 41GBps；写带宽 30GBps",
            "power": "典型 1041W，最大 1451W。",
            "io": "16 个 64Gb NVMe/FC；16 个 64Gb SCSI FC。",
            "proto": "NVMe/FC、FC",
        }),
    },
    {
        "standard_id": "STO-03435", "model": "EF80", "template_id": "T-AFA-H",
        "cache_gb": 64, "std": 747700, "full": 927700,
        "disk_pn": "STO-SSD-NVME384", "disk_qty": 24, "disk_full": 48,
        "cache_qty": 2, "cache_full": 2,
        "fields": fields({
            "memory": "64GB",
            "perf": "最高 5,000,000 IOPS；读带宽 110GBps；写带宽 57GBps",
            "power": "典型 1235W，最大 1758W。",
            "io": "12 个 200Gb NVMe/IB 或 NVMe/RoCE；24 个 64Gb NVMe/FC；24 个 64Gb SCSI FC。",
            "proto": "NVMe/IB、NVMe/RoCE、NVMe/FC、FC",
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
            assert d.model == spec["model"] and d.template_id == spec["template_id"]
            assert d.spec_product_id is None and d.max_drives is None and d.cache_gb is None and d.media_type is None
            targets.append((d, spec))
        ids = {d.id for d, _ in targets}
        others = {x.id: dump(x) for x in db.query(StorageDevice).filter(StorageDevice.id.notin_(ids))}
        for d, spec in targets:
            sp = DeviceSpecProduct(
                batch="NetApp原厂手册_20261202", source="NetApp",
                product_code=d.standard_id, manufacturer=d.manufacturer, series=d.series, model=d.model,
                device_category="存储", collection_result="已提取", site="NetApp",
                collect_date="2026-12-02", channel_type="原厂手册", channel_note=NOTE,
                pdf_filename="存储-NetApp/NetApp-EF-DS-4082-0326.pdf",
                remark="证据 data/device_specs/pdfs/存储-NetApp/NetApp-EF-DS-4082-0326.pdf。原件 pilot/NetApp-DS-4082-0326-EF-Series-All-Flash-Array-Datasheet.pdf。",
            )
            for i, (section, name, value) in enumerate(spec["fields"]):
                sp.fields.append(DeviceSpecField(section=section, field_name=name, field_value=value, sort_order=i))
            sp.field_count = len(sp.fields)
            db.add(sp)
            db.flush()
            d.spec_product_id = sp.id
            d.spec_match_method = METHOD
            d.verify_status = STATUS
            d.rack_units = 2
            d.max_drives = 24
            d.cache_gb = spec["cache_gb"]
            d.media_type = "NVMe"
            d.max_controllers = 2
            d.controller_basis = BASIS
            db.flush()
            audit["models"].append({"standard_id": d.standard_id, "model": d.model, "spec_id": sp.id})
        after_ctx = load_storage_context(db)
        for d, spec in targets:
            after = after_ctx.compute_device(d)
            assert after["standard_price"] == spec["std"] and after["full_price"] == spec["full"]
            disk = next(x for x in after["bom_lines"] if "SSD" in x["pn"])
            cache = next(x for x in after["bom_lines"] if x["pn"] == "STO-CACHE-32G")
            assert disk["pn"] == spec["disk_pn"] and disk["qty"] == spec["disk_qty"] and disk["full_qty"] == spec["disk_full"]
            assert cache["qty"] == spec["cache_qty"] and cache["full_qty"] == spec["cache_full"]
            assert d.rack_units == 2 and d.max_drives == 24 and d.media_type == "NVMe"
            assert d.cache_gb == spec["cache_gb"] and d.max_controllers == 2 and d.controller_count is None
        assert all(dump(db.get(StorageDevice, k)) == v for k, v in others.items())
        path = ROOT / "docs/数据纠偏记录" / ("NetApp_EF_datasheet_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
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
