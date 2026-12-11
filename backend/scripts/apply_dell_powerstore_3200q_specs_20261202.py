"""按 Dell PowerStore Gen2 规格表录入仍无规格的 PowerStore 3200Q。

基础机箱 25 个 NVMe 槽写入盘位，768GB 内存写入缓存。93 盘是整机加扩展柜上限。
500T、1200T、3200T、5200T、9200T 已有同表规格，不改。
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
DOC = "Dell PowerStore Gen 2 Spec Sheet，PowerStoreOS 3.X"
SID = "STO-03436"
METHOD = "原厂手册/型号精确匹配"
STATUS = "原厂手册已映射"
NOTE = "PowerStore Gen2 规格表。3200Q 与 3200T 同列。25 槽和 768GB 已写入。93 盘是整机上限。"
BASIS = "每台设备两个主动/主动节点（Each appliance includes two active/active nodes）"
FIELDS = [
    ("规格表", "文档", f"{DOC}。3200Q 与 3200T 共用 3200T/Q 列。脚注 6：Q 型号只用 QLC NVMe。"),
    ("规格表", "节点", "每台设备两个主动/主动节点。已写入最大控制器数 2。"),
    ("规格表", "处理器", "4 颗 Intel Xeon，64 核，2.1 GHz。按表内原文记录，未拆成单颗核数。"),
    ("规格表", "内存", "768GB。已写入缓存上限。"),
    ("规格表", "基础机箱", "2U，双主动节点，25 个 2.5 英寸 NVMe 盘位。已写入机架高度和盘位上限 25。"),
    ("规格表", "扩展柜", "2U，24 个 2.5 英寸 NVMe 盘位，每台最多 3 个扩展柜。扩展柜盘数未写入本机盘位。"),
    ("规格表", "最大盘数", "表内最大盘数 93。脚注 6 写 3200Q 最大配置可以是 52 块 30TB，或 93 块 15TB。93 是整机加扩展后的上限，未写入计价盘位。"),
    ("规格表", "NVRAM", "2 块 NVRAM 盘。"),
    ("规格表", "电源模块", "基础机箱和每个扩展柜各两块冗余电源。"),
    ("规格表", "基础机箱容量", "2.59 PBe（645TB，587TiB 原始）。脚注 7：这一档只适用于使用 30TB QLC 的 Q 型号。有效容量按平均 5:1 和双盘容错估算。"),
    ("规格表", "整机容量", "3200T/Q 列的每台最大有效容量 5.90 PBe（1,430TB，1,300TiB 原始）。单台逻辑容量上限 8EB。"),
    ("规格表", "集群", "每集群最多 4 台，可混用型号。3200 列的集群最大有效容量 23.60 PBe。"),
    ("接口", "夹层卡和 IO 模块", "最多 2 张夹层卡、4 个 IO 模块。脚注：每节点 1 张夹层卡、2 个 IO 模块，镜像配置。"),
    ("接口", "后端扩展", "3200T 已按同列记为 4 个 100GbE QSFP。本页该单元格从 1200T 列起印出，3200Q 沿用同列。"),
    ("接口", "前端端口", "全部类型最多 24。16/32Gb FC 最多 16。10GBase-T/iSCSI 最多 24。10/25GbE/iSCSI 最多 24。100GbE/iSCSI 最多 8。这些是端口上限，未写入交换机端口数。"),
    ("接口", "协议", "块：FC、NVMe/FC、iSCSI、NVMe/TCP。T/Q 型号同时支持文件和 vVols。"),
    ("介质", "QLC", "3200Q 只使用 QLC NVMe 闪存。已写入介质 NVMe。"),
    ("功耗", "交流输入", "200–240 VAC ±10%，单相，47–63 Hz。"),
    ("功耗", "26°C 典型", "电流最大 5.8A（200V）。功耗 1140.9W（1164.2VA），200–240V。散热 4.11×10^6 J/hr（3,893 Btu/hr）。"),
    ("功耗", "40°C 最大", "电流最大 7.7A（200V）。功耗 1505.1W（1535.8VA）。散热 5.42×10^6 J/hr（5,136 Btu/hr）。"),
    ("功耗", "ENERGY STAR", "表注只把 500T、1200T、3200T、5200T、9200T 列为 ENERGY STAR。3200Q 不在该名单中。"),
    ("软件", "基础软件", "PowerStore Manager、精简配置、DRE 单校验和双校验、重删压缩、QoS、快照与瘦克隆、块和文件复制。PowerStoreOS 3.5 提到已做 STIG 加固。"),
    ("核实", "计价字段", "盘位按基础机箱 25 槽写入，标准配置 13 盘、满配 25 盘。内存 768GB 按 32GB 缓存条计价。"),
]


def run(apply=False):
    assert len(METHOD) <= 32 and len(STATUS) <= 64 and len(NOTE) <= 255
    audit = {"status": "preview", "source": DOC}
    with SessionLocal() as db:
        d = db.query(StorageDevice).filter_by(standard_id=SID).with_for_update().one()
        assert d.model == "PowerStore 3200Q" and d.spec_product_id is None
        assert d.template_id == "T-AFA-M"
        kept = {}
        for sid, model in (
            ("STO-00676", "PowerStore 500T"),
            ("STO-00670", "PowerStore 1200T"),
            ("STO-00673", "PowerStore 3200T"),
            ("STO-00677", "PowerStore 5200T"),
            ("STO-00682", "PowerStore 9200T"),
        ):
            other = db.query(StorageDevice).filter_by(standard_id=sid).one()
            assert other.model == model and other.spec_product_id is not None
            kept[sid] = (other.spec_product_id, other.max_drives, other.cache_gb)
        others = {x.id: dump(x) for x in db.query(StorageDevice).filter(StorageDevice.id != d.id)}
        before = load_storage_context(db).compute_device(d)
        assert before["standard_price"] == 349800 and before["full_price"] == 446600
        sp = DeviceSpecProduct(
            batch="戴尔原厂规格表_20261202", source="戴尔",
            product_code=d.standard_id, manufacturer=d.manufacturer, series=d.series, model=d.model,
            device_category="存储", collection_result="已提取", site="Dell",
            collect_date="2026-12-02", channel_type="原厂规格表", channel_note=NOTE,
            pdf_filename="存储-戴尔易安信/Dell-PowerStore-Gen2-spec-sheet.pdf",
            remark="证据 data/device_specs/pdfs/存储-戴尔易安信/Dell-PowerStore-Gen2-spec-sheet.pdf。原件 pilot/dell-powerstore-gen2-spec-sheet-en-dl1lox2-original.pdf。",
        )
        for i, (section, name, value) in enumerate(FIELDS):
            sp.fields.append(DeviceSpecField(section=section, field_name=name, field_value=value, sort_order=i))
        sp.field_count = len(sp.fields)
        db.add(sp)
        db.flush()
        d.spec_product_id = sp.id
        d.spec_match_method = METHOD
        d.verify_status = STATUS
        d.rack_units = 2
        d.max_drives = 25
        d.cache_gb = 768
        d.media_type = "NVMe"
        d.max_controllers = 2
        d.controller_basis = BASIS
        db.flush()
        after = load_storage_context(db).compute_device(d)
        disk = next(x for x in after["bom_lines"] if "SSD" in x["pn"])
        cache = next(x for x in after["bom_lines"] if x["pn"] == "STO-CACHE-32G")
        assert after["standard_price"] == 378700 and after["full_price"] == 496900
        assert disk["pn"] == "STO-SSD-NVME384" and disk["qty"] == 13 and disk["full_qty"] == 25
        assert cache["qty"] == 12 and cache["full_qty"] == 24
        assert d.max_drives == 25 and d.cache_gb == 768 and d.media_type == "NVMe" and d.rack_units == 2
        for sid, (spec_id, drives, cache_gb) in kept.items():
            row = db.query(StorageDevice).filter_by(standard_id=sid).one()
            assert row.spec_product_id == spec_id and row.max_drives == drives and row.cache_gb == cache_gb
        assert all(dump(db.get(StorageDevice, k)) == v for k, v in others.items())
        audit.update({"standard_id": SID, "spec_id": sp.id, "field_count": sp.field_count,
                      "before": {"standard_price": 349800, "full_price": 446600},
                      "after": {"standard_price": 378700, "full_price": 496900}})
        path = ROOT / "docs/数据纠偏记录" / ("Dell_PowerStore3200Q_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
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
