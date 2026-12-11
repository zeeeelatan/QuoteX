"""按新一代 OceanStor Dorado 融合全闪彩页（V700R001C01，2025H2）录入规格。

控制器数、缓存和盘数都是区间或系统容量，不写入本机计价字段。
3000、5000、6000 同时有 SAS 与 NVMe 控制框。8000、18000 只列 NVMe 盘。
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
URL = "http://e.huawei.com/en/"
METHOD = "原厂手册/型号精确匹配"
STATUS = "原厂手册已映射"
PDF = "存储-华为/OceanStor-Dorado-NewGen-V700R001C01-DataSheet-2025H2.pdf"
REMARK = "New-Gen OceanStor Dorado Converged All-Flash Storage Systems，V700R001C01，Data Sheet 3.0，PDF 生成于 2025-09-15。文件名带 2025H2。原件 pilot 目录下同名 PDF。"
DOC = "新一代 OceanStor Dorado 融合全闪彩页，V700R001C01，2025H2。"
STAR = "带星号的规格需联络华为销售。"
ENV = "海拔 -60 m 至 +1800 m：5°C 至 35°C（柜）或 40°C（框）。1800 m 至 3000 m，每升高 220 m 降低 1°C。湿度 10% RH 至 90% RH。"
FRONT = "前端速率 16/32/64 Gbit/s FC、10/25/40/100 GbE、25/100G RoCE。协议含 FC、FC-NVMe、iSCSI、NVMe over RoCE、NVMe over TCP、NFS、SMB、NFS over RDMA、S3。未写入端口数。"

MODELS = [
    {
        "sid": "STO-03458", "model": "OceanStor Dorado 3000 V7", "sheet": "OceanStor Dorado 3000",
        "media": None, "after": (327800, 424600), "disk": ("STO-SSD-SAS384", 12, 24),
        "note": "新一代 Dorado 彩页 2025H2。3000 同时有 SAS 与 NVMe 控制框。控制器 2–16，缓存 128–256 GB，盘数 200 未写入。",
        "basis": "控制器数印为 2–16。不是单一控制框控制器数。",
        "fields": [
            ("规格表", "文档", DOC + "表中型号印为 OceanStor Dorado 3000。"),
            ("规格表", "控制器", "控制器数 2–16。缓存（单控制框规格标题下）128 GB–256 GB。都是区间，未写入。"),
            ("规格表", "容量", "同一标题下盘数 200、有效容量 1 PiB。控制框高度只有 86.1 mm，200 盘不是框内槽位数，未写入最大盘位数。"),
            ("规格表", "接口", "I/O 模块槽 6。板载前端 8×10 Gb 加 8×1 Gb。板载后端 4×SAS 3.0 或 N/A。后端类型 SAS 3.0 和 100 Gbit/s RDMA。" + FRONT),
            ("介质", "介质", "同时支持 960 GB 至 7.68 TB SAS SSD，以及 3.84 TB 至 30.72 TB NVMe SSD 和 NVMe SED。两种介质并存，未写入 NVMe。"),
            ("规格表", "机箱", "SAS 控制框 86.1×447×520 mm，重量不超过 30 kg。NVMe 控制框 86.1×447×620 mm，不超过 32 kg。彩页没有写 U。"),
            ("规格表", "扩展框", "SAS 硬盘框 86.1×447×410 mm，不超过 20 kg。Smart NVMe SSD 框 86.1×447×620 mm，不超过 35 kg。没有盘位数和独立型号，未另建。"),
            ("规格表", "电源", "控制框、SAS 硬盘框和 Smart NVMe 框都是 100–240 V AC±10%，以及 192–288 V DC。"),
            ("规格表", "环境", ENV),
            ("软件", "系统", "RAID 5、6、10、RAID-TP。这一列没有跨框 RAID。功能模块为数据缩减模块。"),
            ("核实", "计价字段", "没有单一盘位数、缓存或介质。中端全闪模板仍是标配 12、满配 24 块 SAS SSD。标准价 327800，满配价 424600。"),
        ],
    },
    {
        "sid": "STO-03471", "model": "OceanStor Dorado 5000 V7", "sheet": "OceanStor Dorado 5000",
        "media": None, "after": (738600, 956200), "disk": ("STO-SSD-NVME384", 24, 48),
        "note": "新一代 Dorado 彩页 2025H2。5000 与 6000 共用 SAS/NVMe 两种控制框。控制器 2–32，缓存 256–768 GB，盘数 400 未写入。",
        "basis": "控制器数印为 2–32。不是单一控制框控制器数。",
        "fields": [
            ("规格表", "文档", DOC + "表中型号印为 OceanStor Dorado 5000。5000 与 6000 的机箱、重量和后端口是合并单元格。"),
            ("规格表", "控制器", "控制器数 2–32。缓存 256 GB–768 GB。未写入。"),
            ("规格表", "容量", "盘数 400，有效容量 3 PiB。控制框高 86.1 mm，400 不是框内槽位，未写入最大盘位数。"),
            ("规格表", "接口", "I/O 模块槽 12。板载前端 N/A。板载后端 4×SAS 3.0 或 4×100 Gbit/s RDMA。后端类型 SAS 3.0 和 100 Gbit/s RDMA。" + FRONT),
            ("介质", "介质", "与 3000、6000 合并列出 SAS SSD、NVMe SSD 和 NVMe SED。两种介质并存，未写入 NVMe。"),
            ("规格表", "机箱", "SAS 控制框 86.1×447×820 mm，不超过 45 kg。NVMe 控制框 86.1×447×920 mm，不超过 50 kg。没有写 U。"),
            ("规格表", "扩展框", "与 3000、6000 共用 SAS 硬盘框 86.1×447×410 mm（不超过 20 kg）和 Smart NVMe 框 86.1×447×620 mm（不超过 35 kg）。未另建。"),
            ("规格表", "电源", "控制框与 3000 合并为 100–240 V AC±10% 和 192–288 V DC。硬盘框电压相同。"),
            ("规格表", "环境", ENV),
            ("软件", "系统", "RAID 5、6、10、RAID-TP，以及跨框 RAID。跨框 RAID 带星号。" + STAR),
            ("核实", "计价字段", "没有单一盘位数或缓存。高端全闪模板仍是标配 24、满配 48 块 NVMe。标准价 738600，满配价 956200。"),
        ],
    },
    {
        "sid": "STO-03472", "model": "OceanStor Dorado 6000 V7", "sheet": "OceanStor Dorado 6000",
        "media": None, "after": (738600, 956200), "disk": ("STO-SSD-NVME384", 24, 48),
        "note": "新一代 Dorado 彩页 2025H2。6000 与 5000 共用机箱。控制器 2–32，缓存 1024–2048 GB，盘数 600 未写入。",
        "basis": "控制器数印为 2–32。不是单一控制框控制器数。",
        "fields": [
            ("规格表", "文档", DOC + "表中型号印为 OceanStor Dorado 6000。"),
            ("规格表", "控制器", "控制器数 2–32。缓存 1024 GB–2048 GB。未写入。"),
            ("规格表", "容量", "盘数 600，有效容量 8 PiB。未写入最大盘位数。"),
            ("规格表", "接口", "I/O 模块槽 12。板载前端 N/A。板载后端与 5000 合并为 4×SAS 3.0 或 4×100 Gbit/s RDMA。" + FRONT),
            ("介质", "介质", "与 3000、5000 合并列出 SAS SSD、NVMe SSD 和 NVMe SED。未写入单一介质。"),
            ("规格表", "机箱", "与 5000 相同：SAS 控制框 86.1×447×820 mm、不超过 45 kg；NVMe 控制框 86.1×447×920 mm、不超过 50 kg。"),
            ("规格表", "电源", "控制框与 8000、18000 合并为 200–240 V AC±10% 和 192–288 V DC。SAS 硬盘框和 Smart NVMe 框与 3000、5000 相同。"),
            ("规格表", "环境", ENV),
            ("软件", "系统", "RAID 与 5000 相同，含带星号的跨框 RAID。" + STAR),
            ("核实", "计价字段", "高端全闪模板仍是标配 24、满配 48 块 NVMe。标准价 738600，满配价 956200。"),
        ],
    },
    {
        "sid": "STO-03473", "model": "OceanStor Dorado 8000 V7", "sheet": "OceanStor Dorado 8000",
        "media": "NVMe", "after": (2475700, 3026400), "disk": ("STO-SSD-NVME384", 48, 96),
        "note": "新一代 Dorado 彩页 2025H2。8000 只列 NVMe 盘。控制器 2–64，缓存 1–4 TB，盘数 1200 未写入。",
        "basis": "控制器数印为 2–64，带星号。不是单一控制框控制器数。",
        "fields": [
            ("规格表", "文档", DOC + "表中型号印为 OceanStor Dorado 8000。8000 与 18000 的机箱和盘类型是合并单元格。"),
            ("规格表", "控制器", "控制器数 2–64，带星号。缓存 1 TB–4 TB。未写入。" + STAR),
            ("规格表", "容量", "盘数 1200，有效容量 16 PiB。控制框高 175 mm，另有机柜最大尺寸，1200 不是框内槽位，未写入最大盘位数。"),
            ("规格表", "接口", "I/O 模块槽 28。板载前端和板载后端都是 N/A。后端类型只有 100 Gbit/s RDMA，没有 SAS 3.0。" + FRONT),
            ("介质", "介质", "只列出 3.84 TB 至 30.72 TB NVMe SSD 和 NVMe SED。已写入 NVMe。"),
            ("规格表", "机箱", "控制框 175×447×865 mm，不超过 97 kg。系统机柜不超过 700 kg，硬盘机柜不超过 600 kg。机柜最大尺寸 2000×600×1200 mm。彩页没有写 U。"),
            ("规格表", "扩展框", "只列 Smart NVMe SSD 框：86.1×447×620 mm，不超过 35 kg。没有 SAS 硬盘框。未另建。"),
            ("规格表", "电源", "控制框 200–240 V AC±10% 和 192–288 V DC。Smart NVMe 框 100–240 V AC±10% 和 192–288 V DC。"),
            ("规格表", "环境", ENV),
            ("软件", "系统", "RAID 5、6、10、RAID-TP 和带星号的跨框 RAID。" + STAR),
            ("核实", "计价字段", "超旗舰模板本来就是 NVMe。标配 48、满配 96 块不变。标准价 2475700，满配价 3026400。"),
        ],
    },
    {
        "sid": "STO-03459", "model": "OceanStor Dorado 18000 V7", "sheet": "OceanStor Dorado 18000",
        "media": "NVMe", "after": (2475700, 3026400), "disk": ("STO-SSD-NVME384", 48, 96),
        "note": "新一代 Dorado 彩页 2025H2。18000 只列 NVMe 盘。控制器 2–128，缓存 2–6 TB，盘数 1600 未写入。",
        "basis": "控制器数印为 2–128，带星号。不是单一控制框控制器数。",
        "fields": [
            ("规格表", "文档", DOC + "表中型号印为 OceanStor Dorado 18000。"),
            ("规格表", "控制器", "控制器数 2–128，带星号。缓存 2 TB–6 TB，带星号。未写入。" + STAR),
            ("规格表", "容量", "盘数 1600，有效容量 24 PiB。未写入最大盘位数。"),
            ("规格表", "接口", "I/O 模块槽 28。板载前端和后端都是 N/A。后端只有 100 Gbit/s RDMA。" + FRONT),
            ("介质", "介质", "与 8000 相同，只有 NVMe SSD 和 NVMe SED。已写入 NVMe。"),
            ("规格表", "机箱", "与 8000 相同：控制框 175×447×865 mm、不超过 97 kg；系统机柜不超过 700 kg；硬盘机柜不超过 600 kg。"),
            ("规格表", "扩展框", "与 8000 相同，只有 Smart NVMe SSD 框。"),
            ("规格表", "电源", "与 8000 相同。"),
            ("规格表", "环境", ENV),
            ("软件", "系统", "RAID 与 8000 相同。" + STAR),
            ("核实", "计价字段", "超旗舰模板仍是标配 48、满配 96 块 NVMe。标准价 2475700，满配价 3026400。"),
        ],
    },
]


def run(apply=False):
    assert len(METHOD) <= 32 and len(STATUS) <= 64
    for spec in MODELS:
        assert len(spec["note"]) <= 255, (spec["model"], len(spec["note"]))
    audit = {"status": "preview", "source": "New-Gen Dorado V700R001C01 Data Sheet 2025H2", "models": []}
    with SessionLocal() as db:
        devices = {s["sid"]: db.query(StorageDevice).filter_by(standard_id=s["sid"]).with_for_update().one() for s in MODELS}
        for spec in MODELS:
            device = devices[spec["sid"]]
            assert device.model == spec["model"] and device.spec_product_id is None
        keep = {x.id: dump(x) for x in db.query(StorageDevice) if x.standard_id not in {s["sid"] for s in MODELS}}
        for spec in MODELS:
            device = devices[spec["sid"]]
            before = load_storage_context(db).compute_device(device)
            device.media_type = spec["media"]
            device.controller_basis = spec["basis"]
            sp = DeviceSpecProduct(
                batch="华为原厂规格表_20261203", source="华为",
                product_code=device.standard_id, manufacturer=device.manufacturer, series=device.series, model=device.model,
                device_category="存储", collection_result="已提取", site="华为", page_url=URL,
                collect_date="2026-12-03", channel_type="原厂规格表", channel_note=spec["note"],
                pdf_filename=PDF, remark=REMARK,
            )
            for i, (section, name, value) in enumerate(spec["fields"]):
                sp.fields.append(DeviceSpecField(section=section, field_name=name, field_value=value, sort_order=i))
            sp.field_count = len(sp.fields)
            db.add(sp)
            db.flush()
            device.spec_product_id = sp.id
            device.spec_match_method = METHOD
            device.verify_status = STATUS
            after = load_storage_context(db).compute_device(device)
            pn, qty, full = spec["disk"]
            disk = next(x for x in after["bom_lines"] if x["pn"] == pn)
            assert (after["standard_price"], after["full_price"]) == spec["after"], (device.model, after["standard_price"], after["full_price"])
            assert (disk["qty"], disk["full_qty"]) == (qty, full)
            assert device.rack_units is None and device.max_drives is None and device.cache_gb is None
            assert device.controller_count is None and device.max_controllers is None and device.port_count is None
            audit["models"].append({"standard_id": device.standard_id, "model": device.model, "spec_id": sp.id, "before": [before["standard_price"], before["full_price"]], "after": list(spec["after"])})
        assert all(dump(db.get(StorageDevice, k)) == v for k, v in keep.items())
        path = ROOT / "docs/数据纠偏记录" / ("Huawei_Dorado_NewGen_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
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
