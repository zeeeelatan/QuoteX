"""按 OceanStor 5x10 V6 产品页录入 5210、5310、5510、5610。

5210 的双控缓存是单一的 128GB。其余型号是两档缓存。页面没有机箱高度和盘位数。
5310 及以上同时列出 NVMe 和 SAS，不写入单一介质。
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
URL = "https://e.huawei.com/cn/products/storage/hybrid-flash-storage/oceanstor-5x10-v6"
METHOD = "原厂手册/型号精确匹配"
STATUS = "原厂手册已映射"
REMARK = "产品页技术规格表。页面标题还出现 5810，规格表只有 5210、5310、5510、5610。没有可下载的彩页。"
DOC = "OceanStor 5x10 V6 产品页，2026-12-03 读取。规格表型号为 OceanStor 5210、5310、5510、5610。"
RAID = "RAID 5、RAID 6、RAID-TP，以及带星号的 RAID 10。星号规格需联系华为销售。"
SOFT = "增值软件含 Smart 系列、HyperSnap、HyperReplication、HyperClone、HyperMetro、HyperCDP、HyperLock、HyperEncryption。HyperDetect、CloudBackup、HyperLink、HyperDetect for SAN 带星号。"

BASE = {
    "note": "OceanStor 5x10 V6 产品页。5210 双控缓存 128GB。硬盘为 SAS SSD、SAS、NL-SAS，不支持 SCM。没有盘位数和机箱高度。",
    "basis": "规格写多控制器架构。缓存行按双控制器给出 128GB，未给出最大控制器数。",
    "fields": [
        ("规格表", "文档", DOC),
        ("规格表", "控制器", "控制器架构为多控制器。缓存行标题是“双控制器缓存（随控制器数量扩展）”，5210 这一格是 128GB。已写入缓存 128。没有最大控制器数。"),
        ("介质", "介质", "SAS SSD、SAS、NL-SAS。不支持 SCM。已写入 Hybrid。5310 及以上才列出 NVMe SSD。"),
        ("规格表", "接口", "协议 FC、iSCSI、NFS、CIFS、S3。前端 16/32/64 Gbps FC，1/10/25/40/100 Gbps 以太网，25 Gbps RoCE。未写入端口数。"),
        ("软件", "系统", RAID + SOFT),
        ("核实", "计价字段", "128GB 缓存对应 4 条 32GB，标配和满配都是 4 条。硬盘仍是标配 12、满配 24 块 SAS。标准价 204400，满配价 231400。"),
    ],
}

NEWS = [
    {
        "model": "OceanStor 5310",
        "note": "OceanStor 5x10 V6 产品页。5310 双控缓存为 128GB 或 256GB。硬盘含 NVMe SSD、SAS SSD、SAS、NL-SAS。",
        "basis": "多控制器架构。双控缓存有 128GB 和 256GB 两档，未写入缓存。",
        "classify": "OceanStor 5310，5x10 V6 产品页，中端混合闪存。",
        "fields": [
            ("规格表", "文档", DOC),
            ("规格表", "控制器", "多控制器架构。双控制器缓存为 128GB 或 256GB，随控制器数量扩展。两档并存，未写入缓存，也没有最大控制器数。"),
            ("介质", "介质", "NVMe SSD、SAS SSD、SAS、NL-SAS。SCM 为 800GB 或 1.6TB，带星号。多种介质并存，未写入单一介质。"),
            ("规格表", "接口", "协议 FC、iSCSI、NFS、CIFS、NDMP、FC-NVMe、NVMe over RoCE、NFS over RDMA、S3、NVMe over TCP。前端比 5210 增加 100 Gbps RoCE。未写入端口数。"),
            ("软件", "系统", RAID + SOFT),
            ("核实", "计价字段", "按 5210 同档中端混合模板。缓存和盘位都没有单一数值。标准价 204400，满配价 240800。硬盘仍是标配 12、满配 24 块 SAS。"),
        ],
    },
    {
        "model": "OceanStor 5510",
        "note": "OceanStor 5x10 V6 产品页。5510 双控缓存为 384GB 或 512GB。协议与 5610 合并，含带星号的 FTP 和 HTTP。",
        "basis": "多控制器架构。双控缓存有 384GB 和 512GB 两档，未写入缓存。",
        "classify": "OceanStor 5510，5x10 V6 产品页，中高端混合闪存。",
        "fields": [
            ("规格表", "文档", DOC + "5510 与 5610 的协议和前端端口是合并单元格。"),
            ("规格表", "控制器", "多控制器架构。双控制器缓存为 384GB 或 512GB。未写入缓存。"),
            ("介质", "介质", "与 5310、5610 合并：NVMe SSD、SAS SSD、SAS、NL-SAS。SCM 800GB 或 1.6TB，带星号。未写入单一介质。"),
            ("规格表", "接口", "协议在 5310 的基础上增加带星号的 FTP、HTTP。前端 16/32/64 Gbps FC，1/10/25/40/100 Gbps 以太网，25/100 Gbps RoCE。未写入端口数。"),
            ("软件", "系统", RAID + SOFT),
            ("核实", "计价字段", "中端混合模板。标准价 204400，满配价 240800。"),
        ],
    },
    {
        "model": "OceanStor 5610",
        "note": "OceanStor 5x10 V6 产品页。5610 双控缓存为 768GB 或 1TB。页面标题另有 5810，规格表没有这一列。",
        "basis": "多控制器架构。双控缓存有 768GB 和 1TB 两档，未写入缓存。",
        "classify": "OceanStor 5610，5x10 V6 产品页，高端混合闪存。",
        "fields": [
            ("规格表", "文档", DOC + "浏览器标题写有 5810，规格表没有 5810，未另建。"),
            ("规格表", "控制器", "多控制器架构。双控制器缓存为 768GB 或 1TB。未写入缓存。"),
            ("介质", "介质", "与 5310、5510 相同，含 NVMe SSD 和 NL-SAS。未写入单一介质。"),
            ("规格表", "接口", "与 5510 合并。未写入端口数。"),
            ("软件", "系统", RAID + SOFT),
            ("核实", "计价字段", "中端混合模板。标准价 204400，满配价 240800。模板满配缓存仍是 8 条，因为没有单一缓存数值。"),
        ],
    },
]


def attach(db, device, fields, note):
    sp = DeviceSpecProduct(
        batch="华为原厂规格表_20261203", source="华为",
        product_code=device.standard_id, manufacturer=device.manufacturer, series=device.series, model=device.model,
        device_category="存储", collection_result="已提取", site="华为", page_url=URL,
        collect_date="2026-12-03", channel_type="原厂规格表", channel_note=note, remark=REMARK,
    )
    for i, (section, name, value) in enumerate(fields):
        sp.fields.append(DeviceSpecField(section=section, field_name=name, field_value=value, sort_order=i))
    sp.field_count = len(sp.fields)
    db.add(sp)
    db.flush()
    device.spec_product_id = sp.id
    device.spec_match_method = METHOD
    device.verify_status = STATUS
    return sp


def run(apply=False):
    assert len(METHOD) <= 32 and len(STATUS) <= 64 and len(BASE["note"]) <= 255
    for spec in NEWS:
        assert len(spec["note"]) <= 255, (spec["model"], len(spec["note"]))
    audit = {"status": "preview", "source": "OceanStor 5x10 V6 product page", "models": []}
    with SessionLocal() as db:
        device = db.query(StorageDevice).filter_by(standard_id="STO-03474").with_for_update().one()
        assert device.model == "OceanStor 5210" and device.spec_product_id is None
        assert db.query(StorageDevice).filter(StorageDevice.model.in_([s["model"] for s in NEWS])).count() == 0
        keep = {x.id: dump(x) for x in db.query(StorageDevice) if x.standard_id != "STO-03474"}
        before = load_storage_context(db).compute_device(device)
        device.cache_gb = 128
        device.media_type = "Hybrid"
        device.controller_basis = BASE["basis"]
        sp = attach(db, device, BASE["fields"], BASE["note"])
        after = load_storage_context(db).compute_device(device)
        cache = next(x for x in after["bom_lines"] if x["pn"] == "STO-CACHE-32G")
        disk = next(x for x in after["bom_lines"] if x["pn"] == "STO-HDD-SAS24")
        assert (after["standard_price"], after["full_price"]) == (204400, 231400)
        assert (cache["qty"], cache["full_qty"]) == (4, 4)
        assert (disk["qty"], disk["full_qty"]) == (12, 24)
        assert device.max_drives is None and device.rack_units is None and device.max_controllers is None and device.controller_count is None
        audit["models"].append({"standard_id": device.standard_id, "model": device.model, "spec_id": sp.id, "before": [before["standard_price"], before["full_price"]], "after": [204400, 231400]})
        max_num = max(int(m.group(1)) for (sid,) in db.query(StorageDevice.standard_id).all() if (m := re.match(r"^STO-(\d+)$", sid or "")))
        next_seq = db.query(StorageDevice.seq_no).order_by(StorageDevice.seq_no.desc()).first()[0]
        for spec in NEWS:
            max_num += 1
            next_seq += 1
            row = StorageDevice(
                seq_no=next_seq, standard_id=f"STO-{max_num:05d}",
                manufacturer=device.manufacturer, series=device.series, model=spec["model"],
                category_3="混合阵列", storage_family="混合阵列", template_id="T-HYB-M",
                original_price=None, classify_basis=spec["classify"], verify_status=STATUS,
                is_archived=False, spec_match_method=METHOD, controller_basis=spec["basis"],
            )
            db.add(row)
            db.flush()
            ssp = attach(db, row, spec["fields"], spec["note"])
            got = load_storage_context(db).compute_device(row)
            assert (got["standard_price"], got["full_price"]) == (204400, 240800), (row.model, got["standard_price"], got["full_price"])
            assert row.cache_gb is None and row.media_type is None and row.max_drives is None and row.rack_units is None
            audit["models"].append({"standard_id": row.standard_id, "model": row.model, "spec_id": ssp.id, "after": [204400, 240800]})
        assert all(dump(db.get(StorageDevice, k)) == v for k, v in keep.items())
        path = ROOT / "docs/数据纠偏记录" / ("Huawei_OceanStor_5x10_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
        path.write_text(json.dumps(audit, ensure_ascii=False, indent=2))
        if apply:
            db.commit()
            audit["status"] = "applied"
            path.write_text(json.dumps(audit, ensure_ascii=False, indent=2))
        else:
            db.rollback()
    print(json.dumps({"status": audit["status"], "audit": str(path), "models": audit["models"]}, ensure_ascii=False))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--apply", action="store_true")
    run(p.parse_args().apply)
