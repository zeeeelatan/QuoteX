"""按浪潮 HF5000G7 产品页录入控制柜和扩展柜。

NVMe 页控制柜是 HF5000G7-F-AN25，SAS 页是 HF5000G7-AS12。两页都没有写控制柜盘位数。
缓存有四档。最大 32 控和 4096 盘是扩展上限。扩展柜按页面写明的 2U 和盘位数录入。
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
URL = "https://www.ieisystem.com/product/storage/23837.html"
SAS_URL = "https://www.ieisystem.com/product/storage/23839.html"
METHOD = "原厂手册/型号精确匹配"
STATUS = "原厂手册已映射"
REMARK = "NVMe 全闪页 23837.html，同页切换到的 SAS 全闪页 23839.html。两页型号都印 HF5000G7。"
DOC = "浪潮 HF5000G7 产品页。NVMe 版 https://www.ieisystem.com/product/storage/23837.html ，SAS 版 https://www.ieisystem.com/product/storage/23839.html 。"

BASE = {
    "note": "HF5000G7 产品页。NVMe 控制柜 HF5000G7-F-AN25，SAS 控制柜 HF5000G7-AS12。缓存四档，未写入。双控 Active-Active。",
    "basis": "页面写双控间采用 Active-Active。最大 32 控是横向扩展，未写入控制器数。",
    "fields": [
        ("规格表", "文档", DOC),
        ("规格表", "控制柜", "NVMe 页控制柜型号 HF5000G7-F-AN25。SAS 页控制柜型号 HF5000G7-AS12。两页都写 2 颗多核处理器。都没有写控制柜的 U 数和盘位数，型号后缀未当成盘位数。"),
        ("规格表", "控制器", "双控间采用 Active-Active。已写入最大控制器数 2。Scale-Out 最大 32 控，是横向扩展，未写入。"),
        ("规格表", "缓存", "整机缓存 256GB、512GB、1TB、1.5TB 四档。正文另写横向扩展后 TB 级缓存。未写入缓存。支持连续 2 次 BBU 掉电保护，闪断 2 秒内业务不中断。"),
        ("规格表", "容量", "最大硬盘数 4096，含扩展。未写入本机盘位数。"),
        ("规格表", "接口", "主机通道 16/32/64Gb FC，1/10/25/100/200Gb 以太网。最大主机接口 32，未写入端口数。协议包括 NVMe、SAS、PCIe、FC、iSCSI。"),
        ("介质", "介质", "同一型号下有 NVMe 和 SAS 两种全闪控制柜。扩展侧 JBOD 为 SAS，JBOF 为 NVMe。未写入单一介质。"),
        ("软件", "系统", "RAID 三校验，可容忍三块硬盘故障。SAN 和 NAS 统一，无需 NAS 网关。RPO=0，RTO 约等于 0。"),
        ("核实", "计价字段", "没有单一盘位数、缓存或介质。中端全闪模板仍是标配 12、满配 24 块 SAS SSD。标准价 305800，满配价 402600。"),
    ],
}

SHELVES = [
    {
        "model": "HF5000G7 JBOD 2U12",
        "template": "T-JBOD-12",
        "rack": 2,
        "drives": 12,
        "media": None,
        "after": (32800, 51400),
        "pn": "STO-HDD-NLSAS8",
        "disk": (6, 12),
        "note": "HF5000G7 SAS 页。JBOD 有 2U12 和 2U25 两种，这一行是 2U12、SAS。NVMe 页没有写 2U12。",
        "basis": "扩展柜，页面没有写控制器。",
        "classify": "HF5000G7 的 2U12 SAS 扩展柜，只出现在 SAS 全闪页。",
        "fields": [
            ("规格表", "文档", "只在 SAS 全闪页列出：https://www.ieisystem.com/product/storage/23839.html 。写法是“JBOD：2U12/2U25盘位，SAS协议”。"),
            ("规格表", "机箱", "2U、12 盘位、SAS。已写入机架高度 2、盘位数 12。"),
            ("核实", "计价字段", "2U12 扩展柜模板计价。标配 6、满配 12 块 NL-SAS。页面只写 SAS 协议。标准价 32800，满配价 51400。"),
        ],
    },
    {
        "model": "HF5000G7 JBOD 2U25",
        "template": "T-JBOD-24",
        "rack": 2,
        "drives": 25,
        "media": None,
        "after": (48200, 75200),
        "pn": "STO-HDD-SAS24",
        "disk": (13, 25),
        "note": "HF5000G7 两页都列出 JBOD 2U25、SAS。NVMe 页只有这一档 JBOD，SAS 页还有 2U12。",
        "basis": "扩展柜，页面没有写控制器。",
        "classify": "HF5000G7 的 2U25 SAS 扩展柜。",
        "fields": [
            ("规格表", "文档", DOC + "两页都写 JBOD 2U25、SAS。"),
            ("规格表", "机箱", "2U、25 盘位、SAS。已写入机架高度 2、盘位数 25。"),
            ("核实", "计价字段", "25 盘写入后，SAS 硬盘为标配 13、满配 25。标准价 48200，满配价 75200。"),
        ],
    },
    {
        "model": "HF5000G7 JBOF 2U25",
        "template": "T-JBOD-ENT",
        "rack": 2,
        "drives": 25,
        "media": "NVMe",
        "after": (149800, 239800),
        "pn": "STO-SSD-NVME384",
        "disk": (13, 25),
        "note": "HF5000G7 两页都列出 JBOF 2U25、NVMe。与 JBOD 的 SAS 分开。",
        "basis": "扩展柜，页面没有写控制器。",
        "classify": "HF5000G7 的 2U25 NVMe 扩展柜。",
        "fields": [
            ("规格表", "文档", DOC + "两页都写 JBOF 2U25、NVMe。"),
            ("规格表", "机箱", "2U、25 盘位、NVMe。已写入机架高度 2、盘位数 25 和 NVMe。"),
            ("核实", "计价字段", "25 盘写入后，NVMe SSD 为标配 13、满配 25。标准价 149800，满配价 239800。"),
        ],
    },
]


def attach(db, device, fields, note):
    sp = DeviceSpecProduct(
        batch="浪潮原厂规格表_20261203", source="浪潮",
        product_code=device.standard_id, manufacturer=device.manufacturer, series=device.series, model=device.model,
        device_category="存储", collection_result="已提取", site="浪潮", page_url=URL,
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
    for spec in SHELVES:
        assert len(spec["note"]) <= 255, (spec["model"], len(spec["note"]))
    audit = {"status": "preview", "source": "Inspur HF5000G7 pages 23837 and 23839", "models": []}
    with SessionLocal() as db:
        device = db.query(StorageDevice).filter_by(standard_id="STO-03460").with_for_update().one()
        assert device.model == "HF5000G7" and device.spec_product_id is None
        assert db.query(StorageDevice).filter(StorageDevice.model.in_([s["model"] for s in SHELVES])).count() == 0
        keep = {x.id: dump(x) for x in db.query(StorageDevice) if x.standard_id != "STO-03460"}
        before = load_storage_context(db).compute_device(device)
        device.max_controllers = 2
        device.controller_basis = BASE["basis"]
        sp = attach(db, device, BASE["fields"], BASE["note"])
        after = load_storage_context(db).compute_device(device)
        disk = next(x for x in after["bom_lines"] if x["pn"] == "STO-SSD-SAS384")
        assert (after["standard_price"], after["full_price"]) == (305800, 402600)
        assert (disk["qty"], disk["full_qty"]) == (12, 24)
        assert device.cache_gb is None and device.max_drives is None and device.rack_units is None
        assert device.media_type is None and device.controller_count is None and device.port_count is None
        audit["models"].append({"standard_id": device.standard_id, "model": device.model, "spec_id": sp.id, "before": [before["standard_price"], before["full_price"]], "after": [305800, 402600]})
        max_num = max(int(m.group(1)) for (sid,) in db.query(StorageDevice.standard_id).all() if (m := re.match(r"^STO-(\d+)$", sid or "")))
        next_seq = db.query(StorageDevice.seq_no).order_by(StorageDevice.seq_no.desc()).first()[0]
        for spec in SHELVES:
            max_num += 1
            next_seq += 1
            row = StorageDevice(
                seq_no=next_seq, standard_id=f"STO-{max_num:05d}",
                manufacturer=device.manufacturer, series=device.series, model=spec["model"],
                category_3="存储扩展柜", storage_family="存储扩展柜", template_id=spec["template"],
                original_price=None, classify_basis=spec["classify"], verify_status=STATUS,
                is_archived=False, rack_units=spec["rack"], max_drives=spec["drives"], media_type=spec["media"],
                spec_match_method=METHOD, controller_basis=spec["basis"],
            )
            db.add(row)
            db.flush()
            ssp = attach(db, row, spec["fields"], spec["note"])
            got = load_storage_context(db).compute_device(row)
            sdisk = next(x for x in got["bom_lines"] if x["pn"] == spec["pn"])
            assert (got["standard_price"], got["full_price"]) == spec["after"], (row.model, got["standard_price"], got["full_price"])
            assert (sdisk["qty"], sdisk["full_qty"]) == spec["disk"]
            audit["models"].append({"standard_id": row.standard_id, "model": row.model, "spec_id": ssp.id, "after": list(spec["after"])})
        assert all(dump(db.get(StorageDevice, k)) == v for k, v in keep.items())
        path = ROOT / "docs/数据纠偏记录" / ("Inspur_HF5000G7_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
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
