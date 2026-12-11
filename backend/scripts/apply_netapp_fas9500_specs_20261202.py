"""按 FAS9500/8700/8300 技术表 DS-4316-0125 录入仍无规格的 FAS9500。

控制框 8U 写入机架高度。每 HA 对 1440 盘不是机箱内盘位，不写入计价盘位。
FAS8700、FAS8300 已有规格，不改。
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
DOC = "FAS9500, FAS8700, and FAS8300 Techsheet DS-4316-0125"
SID = "STO-03433"
METHOD = "原厂手册/型号精确匹配"
STATUS = "原厂手册已映射"
NOTE = "FAS 技术表 DS-4316-0125。控制框 8U 已写入。每 HA 对 1440 盘未写入本机盘位。"
BASIS = "双控 HA 对（技术表：Maximum Drives per HA Pair (2 nodes)）"
FIELDS = [
    ("技术表", "文档", f"{DOC}。© 2025 NetApp。页面日期 2025-01-24。本页同时列出 FAS8700、FAS8300，这两条已有规格，未改。"),
    ("技术表", "形态", "Controller chassis form factor：8U。已写入机架高度。"),
    ("技术表", "功耗", "中位功耗 1919W；配 DS224C 时 2084W。"),
    ("单 HA 对", "最大盘数", "1440。表头为 Maximum Drives per HA Pair (2 nodes)。本页未写控制器机箱内盘位数，未写入计价盘位。"),
    ("单 HA 对", "最大原始容量", "14.7PB。"),
    ("集群", "横向扩展", "最多 24 个节点（12 个 HA 对）。节点数未写入本机控制器数。"),
    ("接口", "PCIe 扩展槽", "20。"),
    ("接口", "FC 64Gb 自适应", "n/a。"),
    ("接口", "FC 32Gb 自适应", "64。"),
    ("接口", "FC 16Gb 自适应", "64。"),
    ("接口", "FCoE UTA2", "64。"),
    ("接口", "200GbE", "n/a。表头注明可在 100GbE/40GbE 自适应，本型号为 n/a。"),
    ("接口", "100GbE", "32。可在 40GbE 自适应。"),
    ("接口", "25GbE", "64。可在 10GbE 自适应。"),
    ("接口", "10GbE", "64。"),
    ("接口", "10GBASE-T", "64。可在 1GbE 自适应。"),
    ("接口", "SAS", "64 个 12Gb/6Gb SAS 端口。以上端口数是目标端口上限，未写入交换机端口数。"),
    ("软件", "存储协议", "NVMe/TCP、NVMe/FC、FC、iSCSI、NFS、pNFS、CIFS/SMB、Amazon S3。"),
    ("软件", "操作系统", "ONTAP 9.10.1 RC2 或更高。"),
    ("软件", "主机操作系统", "Windows Server、Linux、Oracle Solaris、IBM AIX、HP-UX、macOS、VMware ESX。"),
    ("扩展柜", "盘柜和介质", "DS212C（2U，12，12Gbps SATA/SAS）、DS224C（2U，24，12Gbps SAS）、DS460C（4U，60，12Gbps SATA/SAS）。这些是扩展柜，未写入本机盘位。"),
    ("核实", "控制器", "已写入最大控制器数 2。模板本身已是多控计价，未再覆盖标配控制器数。"),
    ("核实", "计价字段", "机架高度 8U 已写入。本页没有机箱内盘位数和内存容量，盘位上限与缓存仍为空。价格不变。"),
]


def run(apply=False):
    assert len(METHOD) <= 32 and len(STATUS) <= 64 and len(NOTE) <= 255
    audit = {"status": "preview", "source": DOC}
    with SessionLocal() as db:
        d = db.query(StorageDevice).filter_by(standard_id=SID).with_for_update().one()
        assert d.model == "FAS9500" and d.spec_product_id is None
        assert d.rack_units is None and d.max_drives is None and d.media_type is None
        kept = {}
        for sid, model in (("STO-00148", "FAS-8700"), ("STO-00146", "FAS-8300")):
            other = db.query(StorageDevice).filter_by(standard_id=sid).one()
            assert other.model == model and other.spec_product_id is not None
            kept[sid] = other.spec_product_id
        others = {x.id: dump(x) for x in db.query(StorageDevice).filter(StorageDevice.id != d.id)}
        before = load_storage_context(db).compute_device(d)
        assert before["standard_price"] == 1556100 and before["full_price"] == 1828200
        sp = DeviceSpecProduct(
            batch="NetApp原厂手册_20261202", source="NetApp",
            product_code=d.standard_id, manufacturer=d.manufacturer, series=d.series, model=d.model,
            device_category="存储", collection_result="已提取", site="NetApp",
            collect_date="2026-12-02", channel_type="原厂手册", channel_note=NOTE,
            pdf_filename="存储-NetApp/NetApp-FAS-DS-4316-0125.pdf",
            remark="证据 data/device_specs/pdfs/存储-NetApp/NetApp-FAS-DS-4316-0125.pdf。原件 pilot/DS-4316-0125-FAS-Techsheet.pdf。",
        )
        for i, (section, name, value) in enumerate(FIELDS):
            sp.fields.append(DeviceSpecField(section=section, field_name=name, field_value=value, sort_order=i))
        sp.field_count = len(sp.fields)
        db.add(sp)
        db.flush()
        d.spec_product_id = sp.id
        d.spec_match_method = METHOD
        d.verify_status = STATUS
        d.rack_units = 8
        d.max_controllers = 2
        d.controller_basis = BASIS
        db.flush()
        after = load_storage_context(db).compute_device(d)
        disk = next(x for x in after["bom_lines"] if "HDD" in x["pn"] or "SSD" in x["pn"])
        assert after["standard_price"] == 1556100 and after["full_price"] == 1828200
        assert disk["pn"] == "STO-HDD-SAS24" and disk["qty"] == 48 and disk["full_qty"] == 96
        assert d.rack_units == 8 and d.max_drives is None and d.cache_gb is None and d.media_type is None
        assert d.controller_count is None and d.max_controllers == 2 and d.port_count is None
        assert d.template_id == "T-HYB-ENT"
        for sid, spec_id in kept.items():
            assert db.query(StorageDevice).filter_by(standard_id=sid).one().spec_product_id == spec_id
        assert all(dump(db.get(StorageDevice, k)) == v for k, v in others.items())
        audit.update({"standard_id": SID, "spec_id": sp.id, "field_count": sp.field_count, "rack_units": 8})
        path = ROOT / "docs/数据纠偏记录" / ("NetApp_FAS9500_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
        path.write_text(json.dumps(audit, ensure_ascii=False, indent=2))
        if apply:
            db.commit()
            audit["status"] = "applied"
            path.write_text(json.dumps(audit, ensure_ascii=False, indent=2))
        else:
            db.rollback()
    print(json.dumps({"status": audit["status"], "audit": str(path), "spec_id": audit.get("spec_id")}, ensure_ascii=False))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--apply", action="store_true")
    run(p.parse_args().apply)
