"""按 NetApp ASA 手册 DS-4254-1225 录入 7 个现役型号。默认预览回滚，--apply 提交。

本机盘位只取基础机箱盘数。HA 对扩展盘数和集群节点不写入计价字段。
手册写明 NVMe 盘，介质写入 NVMe。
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
DOC = "NetApp ASA Datasheet DS-4254-1225"
METHOD = "原厂手册/型号精确匹配"
STATUS = "原厂手册已映射"
NOTE = "ASA 手册 DS-4254-1225。本机盘位按基础机箱盘数写入。HA 对扩展盘数未写入计价盘位。NVMe 盘已写入介质。"
BASIS = "双活控制器（手册写 both active controllers，集群按 HA Pair 计数）"
HOSTS = "Windows Server、Linux、Oracle Solaris、AIX、HP-UX、VMware、macOS、ESX"
PROTO = "NVMe/TCP、NVMe/FC、FC、iSCSI"
DRIVES_A = "1.92TB、3.84TB、7.68TB、15.3TB、30.7TB"
DRIVES_C = "15.3TB、30.7TB"
EFF = "有效容量按最高 SSD 数量、5:1 效率估算，实际节省随负载变化。"


def fields(m):
    rows = [
        ("手册", "文档", f"{DOC}。© 2025 NetApp。块存储，ONTAP，端到端 NVMe，双活控制器。"),
        ("手册", "形态", m["form"]),
        ("手册", "基础机箱盘数", m["base_drives"]),
        ("手册", "典型功耗", m["power"]),
        ("单 HA 对扩展", "最大 NVMe 盘数", m["ha_drives"] + "。这是单 HA 对扩展后的上限，不是基础机箱盘数，未写入计价盘位。"),
        ("单 HA 对扩展", "最大原始容量", m["ha_raw"]),
        ("单 HA 对扩展", "最大有效容量", m["ha_eff"] + "。" + EFF),
        ("单 HA 对扩展", "支持的 NVMe 盘", m["drive_sku"]),
        ("集群", "节点", m["cluster"] + "。节点数和 HA 对数量未写入本机控制器数。"),
        ("集群", "最大原始容量", m["cl_raw"]),
        ("集群", "最大有效容量", m["cl_eff"] + "。" + EFF),
        ("接口", "PCIe 扩展槽", m["pcie"]),
        ("接口", "最大 FC 端口", m["fc"] + "，速率最高 64Gbps。这是端口上限，未写入交换机端口数。"),
        ("接口", "最大以太网端口", m["eth_ports"] + "，速率 " + m["eth_speed"] + "。"),
        ("接口", "扩展柜", "NS224（2U，24 盘，100Gbps NVMe）。"),
        ("接口", "存储协议", PROTO + "。"),
        ("软件", "操作系统", m["os"]),
        ("软件", "主机操作系统", HOSTS),
        ("软件", "高可用", "双活控制器；FCP、iSCSI、NVMe 对称双活多路径；无损维护、升级和横向扩展；多站点持续访问。"),
        ("核实", "计价字段", m["pricing_note"]),
    ]
    return rows


MODELS = [
    {
        "standard_id": "STO-03428", "model": "ASA A1K",
        "rack_units": None, "max_drives": None,
        "std": 2636700, "full": 3198400, "disk_pn": "STO-SSD-NVME384", "disk_qty": 48, "disk_full": 96,
        "fields": fields({
            "form": "2×2U 模块化。未给出单一机架 U 数，未写入机架高度。",
            "base_drives": "需要 NS224，本页未写控制器机箱内的盘位数。盘位上限仍为空。",
            "power": "2718W，含 NS224。",
            "ha_drives": "240", "ha_raw": "2.67 PB", "ha_eff": "11.4 PB", "drive_sku": DRIVES_A,
            "cluster": "12 个节点（6 个 HA 对）", "cl_raw": "16 PB", "cl_eff": "69 PB",
            "pcie": "18", "fc": "56", "eth_ports": "56", "eth_speed": "最高 200Gbps",
            "os": "ONTAP 9.16.0 GA 或更高。",
            "pricing_note": "介质按 NVMe 写入。模板原本已是 NVMe 盘，价格不变。机架高度和盘位上限仍为空。",
        }),
    },
    {
        "standard_id": "STO-03427", "model": "ASA A90",
        "rack_units": 4, "max_drives": 48,
        "std": 2636700, "full": 3198400, "disk_pn": "STO-SSD-NVME384", "disk_qty": 48, "disk_full": 96,
        "fields": fields({
            "form": "4U。已写入机架高度。",
            "base_drives": "48。已写入盘位上限。",
            "power": "1950W。",
            "ha_drives": "240", "ha_raw": "2.67 PB", "ha_eff": "11.4 PB", "drive_sku": DRIVES_A,
            "cluster": "12 个节点（6 个 HA 对）", "cl_raw": "16 PB", "cl_eff": "69 PB",
            "pcie": "18", "fc": "56", "eth_ports": "56", "eth_speed": "最高 200Gbps",
            "os": "ONTAP 9.16.0 GA 或更高。",
            "pricing_note": "介质按 NVMe 写入。旗舰模板不按本机盘位改盘数，价格不变。",
        }),
    },
    {
        "standard_id": "STO-03426", "model": "ASA A70",
        "rack_units": 4, "max_drives": 48,
        "std": 780600, "full": 998200, "disk_pn": "STO-SSD-NVME384", "disk_qty": 24, "disk_full": 48,
        "fields": fields({
            "form": "4U。已写入机架高度。",
            "base_drives": "48。已写入盘位上限。",
            "power": "1232W。",
            "ha_drives": "240", "ha_raw": "2.67 PB", "ha_eff": "11.4 PB", "drive_sku": DRIVES_A,
            "cluster": "12 个节点（6 个 HA 对）", "cl_raw": "16 PB", "cl_eff": "69 PB",
            "pcie": "18", "fc": "56", "eth_ports": "56", "eth_speed": "最高 200Gbps",
            "os": "ONTAP 9.16.0 GA 或更高。",
            "pricing_note": "介质按 NVMe 写入。模板满配已是 48 盘，盘数和价格不变。",
        }),
    },
    {
        "standard_id": "STO-03425", "model": "ASA A50",
        "rack_units": 2, "max_drives": 24,
        "std": 361800, "full": 470600, "disk_pn": "STO-SSD-NVME384", "disk_qty": 12, "disk_full": 24,
        "fields": fields({
            "form": "2U。已写入机架高度。",
            "base_drives": "24。已写入盘位上限。",
            "power": "512W。",
            "ha_drives": "120", "ha_raw": "2.67 PB", "ha_eff": "11.4 PB", "drive_sku": DRIVES_A,
            "cluster": "12 个节点（6 个 HA 对）", "cl_raw": "16 PB", "cl_eff": "69 PB",
            "pcie": "8", "fc": "24", "eth_ports": "32", "eth_speed": "最高 100Gbps",
            "os": "ONTAP 9.16.1 或更高。",
            "pricing_note": "基础机箱 24 盘与模板满配相同。介质由 SAS 改为 NVMe，价格随之变化。",
        }),
    },
    {
        "standard_id": "STO-03424", "model": "ASA A30",
        "rack_units": 2, "max_drives": 24,
        "std": 361800, "full": 470600, "disk_pn": "STO-SSD-NVME384", "disk_qty": 12, "disk_full": 24,
        "fields": fields({
            "form": "2U。已写入机架高度。",
            "base_drives": "24。已写入盘位上限。",
            "power": "495W。",
            "ha_drives": "72", "ha_raw": "2.21 PB", "ha_eff": "9.47 PB", "drive_sku": DRIVES_A,
            "cluster": "8 个节点（4 个 HA 对）", "cl_raw": "8.84 PB", "cl_eff": "37.9 PB",
            "pcie": "8", "fc": "24", "eth_ports": "32", "eth_speed": "最高 100Gbps",
            "os": "ONTAP 9.16.1 或更高。",
            "pricing_note": "基础机箱 24 盘与模板满配相同。介质由 SAS 改为 NVMe，价格随之变化。",
        }),
    },
    {
        "standard_id": "STO-03423", "model": "ASA A20",
        "rack_units": 2, "max_drives": 24,
        "std": 237400, "full": 336800, "disk_pn": "STO-SSD-NVME384", "disk_qty": 12, "disk_full": 24,
        "fields": fields({
            "form": "2U。已写入机架高度。",
            "base_drives": "24。已写入盘位上限。",
            "power": "432W。",
            "ha_drives": "48",
            "ha_raw": "1.47 TB。表内原文单位是 TB；同表 ASA C30 为 1.47PB，本型号有效容量为 6.26PB。未把 TB 改写成 PB。",
            "ha_eff": "6.26 PB", "drive_sku": DRIVES_A,
            "cluster": "6 个节点（3 个 HA 对）", "cl_raw": "4.42 PB", "cl_eff": "18.8 PB",
            "pcie": "8", "fc": "24", "eth_ports": "32", "eth_speed": "最高 100Gbps",
            "os": "ONTAP 9.16.1 或更高。",
            "pricing_note": "基础机箱 24 盘已写入，标准配置按 12 盘、满配按 24 盘。介质由 SAS 改为 NVMe。",
        }),
    },
    {
        "standard_id": "STO-03429", "model": "ASA C30",
        "rack_units": 2, "max_drives": 24,
        "std": 237400, "full": 336800, "disk_pn": "STO-SSD-NVME384", "disk_qty": 12, "disk_full": 24,
        "fields": fields({
            "form": "2U。已写入机架高度。",
            "base_drives": "24。已写入盘位上限。",
            "power": "495W。",
            "ha_drives": "48", "ha_raw": "1.47PB", "ha_eff": "6PB", "drive_sku": DRIVES_C,
            "cluster": "8 个节点（4 个 HA 对）", "cl_raw": "5.8 PB", "cl_eff": "24 PB",
            "pcie": "8", "fc": "24", "eth_ports": "32", "eth_speed": "最高 100Gbps",
            "os": "ONTAP 9.16.1 P3 或更高。",
            "pricing_note": "基础机箱 24 盘已写入，标准配置按 12 盘、满配按 24 盘。介质由 SAS 改为 NVMe。支持盘型按表内 C30 列为 15.3TB、30.7TB。",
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
            assert d.max_drives is None and d.rack_units is None and d.media_type is None
            targets.append((d, spec))
        ids = {d.id for d, _ in targets}
        others = {x.id: dump(x) for x in db.query(StorageDevice).filter(StorageDevice.id.notin_(ids))}
        before = {d.id: load_storage_context(db).compute_device(d) for d, _ in targets}
        for d, spec in targets:
            sp = DeviceSpecProduct(
                batch="NetApp原厂手册_20261202", source="NetApp",
                product_code=d.standard_id, manufacturer=d.manufacturer, series=d.series, model=d.model,
                device_category="存储", collection_result="已提取", site="NetApp",
                page_url=None, collect_date="2026-12-02", channel_type="原厂手册", channel_note=NOTE,
                pdf_filename="存储-NetApp/NetApp-ASA-DS-4254-1225.pdf",
                remark="证据 data/device_specs/pdfs/存储-NetApp/NetApp-ASA-DS-4254-1225.pdf。原件 pilot/NetApp-ASA-DS-4254-1225-Datasheet.pdf。",
            )
            for i, (section, name, value) in enumerate(spec["fields"]):
                sp.fields.append(DeviceSpecField(section=section, field_name=name, field_value=value, sort_order=i))
            sp.field_count = len(sp.fields)
            db.add(sp)
            db.flush()
            d.spec_product_id = sp.id
            d.spec_match_method = METHOD
            d.verify_status = STATUS
            d.media_type = "NVMe"
            d.max_controllers = 2
            d.controller_basis = BASIS
            if spec["rack_units"] is not None:
                d.rack_units = spec["rack_units"]
            if spec["max_drives"] is not None:
                d.max_drives = spec["max_drives"]
            db.flush()
            audit["models"].append({"standard_id": d.standard_id, "model": d.model, "spec_id": sp.id})
        after_ctx = load_storage_context(db)
        for d, spec in targets:
            after = after_ctx.compute_device(d)
            assert after["standard_price"] == spec["std"]
            assert after["full_price"] == spec["full"]
            disk = next(x for x in after["bom_lines"] if "SSD" in x["pn"])
            assert disk["pn"] == spec["disk_pn"]
            assert disk["qty"] == spec["disk_qty"] and disk["full_qty"] == spec["disk_full"]
            assert d.cache_gb is None and d.controller_count is None and d.port_count is None
            assert d.media_type == "NVMe" and d.max_controllers == 2
            if spec["max_drives"] is None:
                assert d.max_drives is None and d.rack_units is None
            else:
                assert d.max_drives == spec["max_drives"] and d.rack_units == spec["rack_units"]
            assert d.template_id == before[d.id]["template_id"]
        assert all(dump(db.get(StorageDevice, k)) == v for k, v in others.items())
        path = ROOT / "docs/数据纠偏记录" / ("NetApp_ASA_datasheet_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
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
