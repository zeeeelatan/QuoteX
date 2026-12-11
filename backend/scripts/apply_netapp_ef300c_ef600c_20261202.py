"""按 EF300 / EF600 的档位补录 EF300C、EF600C，并用 DS-4082-0326 写入规格。

两台都用中端全闪模板 T-AFA-M。EF600C 的内存有 32GB 和 128GB 两档，不写入单一缓存。
"""
import sys, json, argparse, re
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
NOTE = "EF 手册 DS-4082-0326。按 EF300/EF600 同档 T-AFA-M 补录。2U 与 24 个机内 NVMe 槽已写入。"
BASIS = "双活控制器（手册：Dual active controller with automated I/O path failover）"
HOSTS = "Windows Server、Linux、MacOS、VMware"


def fields(m):
    return [
        ("手册", "文档", f"{DOC}。容量型，与 {m['sibling']} 同为 EF 系列、SAN 存储、全闪阵列、中端全闪模板。"),
        ("手册", "形态", "2U，机内 24 个 NVMe SSD 槽。脚注写基础系统可以少配 SSD，未给最少盘数。已写入机架高度和盘位上限 24。"),
        ("手册", "扩展柜", "SAS 扩展为 N/A。扩展后最大原始容量仍是 1.5PB。"),
        ("手册", "控制器内存", m["memory"]),
        ("手册", "最大 SSD", "24 个 NVMe SSD。与机内槽数相同。"),
        ("手册", "原始容量", "基础系统 1.5PB。"),
        ("手册", "性能", m["perf"] + "。脚注写这是峰值，随负载、协议、连接和介质变化。"),
        ("手册", "功耗", m["power"]),
        ("接口", "每台阵列", m["io"]),
        ("接口", "存储协议", m["proto"] + "。"),
        ("软件", "操作系统", "SANtricity OS 11.90 GA 或更高。"),
        ("软件", "主机操作系统", HOSTS),
        ("软件", "数据保护", "支持 SANtricity 异步镜像。手册把 EF300、EF300C、EF600、EF600C 列在该项下。"),
        ("核实", "介质", "机内盘为 NVMe SSD。已写入介质 NVMe。"),
        ("核实", "控制器", "已写入最大控制器数 2。未覆盖模板标配控制器数。"),
        ("核实", "缓存", m["cache_note"]),
    ]


MODELS = [
    {
        "model": "EF300C", "sibling": "EF300", "cache_gb": 16,
        "std": 345400, "full": 435400, "cache_qty": 1, "cache_full": 1,
        "fields": fields({
            "sibling": "EF300",
            "memory": "16GB。已写入缓存上限。",
            "perf": "最高 350,000 IOPS；读带宽 20GBps；写带宽 7GBps",
            "power": "典型 643W，最大 870W。",
            "io": "4 个 100Gb NVMe/IB 或 NVMe/RoCE；4 个 100Gb iSER/IB 或 SRP/IB；8 个 32Gb NVMe/FC；8 个 32Gb SCSI FC；8 个 25Gb iSCSI。",
            "proto": "NVMe/IB、iSER/IB、SRP/IB、NVMe/RoCE、NVMe/FC、FC、iSCSI",
            "cache_note": "控制器内存 16GB 已写入。缓存部件是 32GB，按 1 条计价。",
        }),
    },
    {
        "model": "EF600C", "sibling": "EF600", "cache_gb": None,
        "std": 361800, "full": 470600, "cache_qty": 8, "cache_full": 16,
        "fields": fields({
            "sibling": "EF600",
            "memory": "32GB 或 128GB。两档都保留，未选一档写入缓存上限。",
            "perf": "最高 1,000,000 IOPS；读带宽 44GBps；写带宽 13GBps",
            "power": "典型 979W，最大 1128W。",
            "io": "4 个 200Gb NVMe/IB 或 NVMe/RoCE；4 个 200Gb iSER/IB；8 个 100Gb NVMe/IB 或 NVMe/RoCE；8 个 100Gb iSER/IB 或 SRP/IB；16 个 32Gb NVMe/FC；16 个 32Gb SCSI FC；16 个 25Gb iSCSI。",
            "proto": "NVMe/IB、iSER/IB、SRP/IB、NVMe/RoCE、NVMe/FC、FC、iSCSI",
            "cache_note": "内存有两档，缓存上限仍为空，沿用中端全闪模板缓存。",
        }),
    },
]


def run(apply=False):
    assert len(METHOD) <= 32 and len(STATUS) <= 64 and len(NOTE) <= 255
    audit = {"status": "preview", "source": DOC, "models": []}
    with SessionLocal() as db:
        for name in ("EF300C", "EF600C"):
            assert db.query(StorageDevice).filter_by(manufacturer="NetApp/NetApp", model=name).count() == 0
        siblings = {}
        for sid, model in (("STO-00073", "EF300"), ("STO-00077", "EF600")):
            row = db.query(StorageDevice).filter_by(standard_id=sid).one()
            assert row.model == model and row.template_id == "T-AFA-M"
            assert row.series == "EF" and row.category_3 == "SAN存储" and row.storage_family == "全闪阵列"
            siblings[sid] = row.spec_product_id
        max_num = 0
        for (sid,) in db.query(StorageDevice.standard_id).all():
            m = re.match(r"^STO-(\d+)$", sid or "")
            if m:
                max_num = max(max_num, int(m.group(1)))
        max_seq = db.query(StorageDevice.seq_no).order_by(StorageDevice.seq_no.desc()).first()
        next_seq = (max_seq[0] if max_seq and max_seq[0] is not None else 0) + 1
        created = []
        for spec in MODELS:
            max_num += 1
            d = StorageDevice(
                seq_no=next_seq,
                standard_id=f"STO-{max_num:05d}",
                manufacturer="NetApp/NetApp",
                series="EF",
                model=spec["model"],
                category_3="SAN存储",
                storage_family="全闪阵列",
                template_id="T-AFA-M",
                original_price=None,
                classify_basis=f"中端全闪双控阵列。{spec['sibling']} 的容量型，手册 DS-4082-0326。",
                verify_status=STATUS,
                is_archived=False,
                rack_units=2,
                max_drives=24,
                cache_gb=spec["cache_gb"],
                media_type="NVMe",
                max_controllers=2,
                controller_basis=BASIS,
                spec_match_method=METHOD,
            )
            next_seq += 1
            db.add(d)
            db.flush()
            sp = DeviceSpecProduct(
                batch="NetApp原厂手册_20261202", source="NetApp",
                product_code=d.standard_id, manufacturer=d.manufacturer, series=d.series, model=d.model,
                device_category="存储", collection_result="已提取", site="NetApp",
                collect_date="2026-12-02", channel_type="原厂手册", channel_note=NOTE,
                pdf_filename="存储-NetApp/NetApp-EF-DS-4082-0326.pdf",
                remark="证据 data/device_specs/pdfs/存储-NetApp/NetApp-EF-DS-4082-0326.pdf。",
            )
            for i, (section, name, value) in enumerate(spec["fields"]):
                sp.fields.append(DeviceSpecField(section=section, field_name=name, field_value=value, sort_order=i))
            sp.field_count = len(sp.fields)
            db.add(sp)
            db.flush()
            d.spec_product_id = sp.id
            created.append((d, spec, sp.id))
            audit["models"].append({"standard_id": d.standard_id, "model": d.model, "spec_id": sp.id, "seq_no": d.seq_no})
        ids = {d.id for d, _, _ in created}
        others = {x.id: dump(x) for x in db.query(StorageDevice).filter(StorageDevice.id.notin_(ids))}
        ctx = load_storage_context(db)
        for d, spec, _ in created:
            after = ctx.compute_device(d)
            assert after["standard_price"] == spec["std"] and after["full_price"] == spec["full"]
            disk = next(x for x in after["bom_lines"] if "SSD" in x["pn"])
            cache = next(x for x in after["bom_lines"] if x["pn"] == "STO-CACHE-32G")
            assert disk["pn"] == "STO-SSD-NVME384" and disk["qty"] == 12 and disk["full_qty"] == 24
            assert cache["qty"] == spec["cache_qty"] and cache["full_qty"] == spec["cache_full"]
            assert d.category_3 == "SAN存储" and d.storage_family == "全闪阵列" and d.template_id == "T-AFA-M"
        for sid, spec_id in siblings.items():
            assert db.query(StorageDevice).filter_by(standard_id=sid).one().spec_product_id == spec_id
        assert all(dump(db.get(StorageDevice, k)) == v for k, v in others.items())
        path = ROOT / "docs/数据纠偏记录" / ("NetApp_EF300C_EF600C_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
        path.write_text(json.dumps(audit, ensure_ascii=False, indent=2))
        if apply:
            db.commit()
            audit["status"] = "applied"
            path.write_text(json.dumps(audit, ensure_ascii=False, indent=2))
        else:
            db.rollback()
    print(json.dumps({"status": audit["status"], "models": audit["models"], "audit": str(path)}, ensure_ascii=False))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--apply", action="store_true")
    run(p.parse_args().apply)
