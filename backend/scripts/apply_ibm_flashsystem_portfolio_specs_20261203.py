"""按 IBM FlashSystem 产品手册（2026 年 10 月）录入单柜规格。

5600 是 1U 且写明端到端 NVMe。7600、9600、C300 只给出 2U 和容量，没有盘位数。
网格里的 32 台设备和端口总数不写入本机盘位或端口数。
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
URL = "https://www.ibm.com/flashsystem"
METHOD = "原厂手册/型号精确匹配"
STATUS = "原厂手册已映射"
PDF = "存储-国际商业机器/IBM-FlashSystem-portfolio-datasheet-202610.pdf"
REMARK = "IBM FlashSystem portfolio datasheet，2026 年 10 月。原件 pilot/ibm_flashsystem_datasheet.pdf。证据 data/device_specs/pdfs/存储-国际商业机器/IBM-FlashSystem-portfolio-datasheet-202610.pdf。"
GRID = "网格按 32 台相同配置估算，也可以混用不同型号。这个总数不写入本机盘位或端口数。"


def attach(db, device, fields, note):
    sp = DeviceSpecProduct(
        batch="IBM原厂规格表_20261203", source="IBM",
        product_code=device.standard_id, manufacturer=device.manufacturer, series=device.series, model=device.model,
        device_category="存储", collection_result="已提取", site="IBM", page_url=URL,
        collect_date="2026-12-03", channel_type="原厂规格表", channel_note=note,
        pdf_filename=PDF, remark=REMARK,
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


def priced(db, device):
    return load_storage_context(db).compute_device(device)


UPDATES = {
    "STO-03454": {
        "model": "FlashSystem 5600",
        "rack": 1,
        "media": "NVMe",
        "note": "IBM FlashSystem 资料，2026-10。单柜 1U，端到端 NVMe。资料没有给出盘位数和内存容量。",
        "basis": "资料写明端到端 NVMe，没有写控制器数量。",
        "after": (372800, 481600),
        "disk_pn": "STO-SSD-NVME384",
        "disk": (12, 24),
        "fields": [
            ("规格表", "文档", "IBM FlashSystem portfolio datasheet，2026 年 10 月。"),
            ("规格表", "机箱", "单柜有效容量 2.4 PBe，标注为 1U。已写入机架高度 1。裸容量最大 633 TB。有效容量按 FlashCore Module 逻辑容量的最大缩减估算。"),
            ("规格表", "性能", "最大读带宽 30 GB/s，读响应时间小于 50 微秒。单柜最大 I/O 口 16 个，未写入端口数。"),
            ("介质", "介质", "概述写端到端 NVMe。FlashCore Module 容量为 6.6、13.2、26.4 和 52.8 TB。已写入 NVMe。资料没有给出盘位数。"),
            ("规格表", "网格", "32 台相同配置时，有效容量 77 PBe，I/O 口 512 个，读带宽 960 GB/s。" + GRID),
            ("软件", "系统", "用于混合负载、较小的 OLTP 和数据库。最新一代机型带 FlashSystem.ai。"),
            ("核实", "计价字段", "写入 NVMe 后，12/24 块盘改为 NVMe。没有盘位数，数量仍是中端全闪模板的 12/24。标准价 372800，满配价 481600。"),
        ],
    },
    "STO-03455": {
        "model": "FlashSystem 7600",
        "rack": 2,
        "media": None,
        "note": "IBM FlashSystem 资料，2026-10。单柜 2U，有效容量 7.2 PBe。资料没有给出盘位数。",
        "basis": "资料没有写控制器数量，未写入控制器数。",
        "after": (801600, 1019200),
        "disk_pn": "STO-SSD-NVME384",
        "disk": (24, 48),
        "fields": [
            ("规格表", "文档", "IBM FlashSystem portfolio datasheet，2026 年 10 月。"),
            ("规格表", "机箱", "单柜有效容量 7.2 PBe，标注为 2U。已写入机架高度 2。裸容量最大 1.6 PB。"),
            ("规格表", "性能", "最大读带宽 55 GB/s，读响应时间小于 50 微秒。单柜最大 I/O 口 32 个，未写入端口数。"),
            ("介质", "介质", "FlashCore Module 容量为 6.6、13.2、26.4 和 52.8 TB。资料没有写 NVMe，也没有给出盘位数。"),
            ("规格表", "网格", "32 台相同配置时，有效容量 230 PBe，I/O 口 1024 个，读带宽 1760 GB/s。" + GRID),
            ("软件", "系统", "用于较大的混合负载和 OLTP。"),
            ("核实", "计价字段", "没有盘位数，高端全闪模板仍是标配 24、满配 48 块 NVMe。标准价 801600，满配价 1019200。"),
        ],
    },
    "STO-03456": {
        "model": "FlashSystem 9600",
        "rack": 2,
        "media": None,
        "note": "IBM FlashSystem 资料，2026-10。单柜 2U，有效容量 11.8 PBe。资料没有给出盘位数。",
        "basis": "资料没有写控制器数量，未写入控制器数。",
        "after": (2717200, 3284400),
        "disk_pn": "STO-SSD-NVME384",
        "disk": (48, 96),
        "fields": [
            ("规格表", "文档", "IBM FlashSystem portfolio datasheet，2026 年 10 月。"),
            ("规格表", "机箱", "单柜有效容量 11.8 PBe，标注为 2U。已写入机架高度 2。裸容量最大 3.3 PB。"),
            ("规格表", "性能", "最大读带宽 86 GB/s，读响应时间小于 50 微秒。单柜最大 I/O 口 32 个，未写入端口数。"),
            ("介质", "介质", "FlashCore Module 容量为 6.6、13.2、26.4、52.8 和 105.6 TB。脚注里的 105TB 模块约 21W，是模块功耗，不是整机功耗。资料没有给出盘位数。"),
            ("规格表", "网格", "32 台相同配置时，有效容量 377 PBe，I/O 口 1024 个，读带宽 2752 GB/s。" + GRID),
            ("软件", "系统", "用于整合后的混合负载和关键 OLTP。"),
            ("核实", "计价字段", "没有盘位数，超旗舰模板仍是标配 48、满配 96 块 NVMe，并带模板里的控制框和扩展柜。标准价 2717200，满配价 3284400。"),
        ],
    },
}

C300 = {
    "model": "FlashSystem C300",
    "note": "IBM FlashSystem 资料，2026-10。容量型单柜 2U，FCM 为 52.8TB 和 105.6TB。读延迟印为 1–2 毫秒。",
    "basis": "容量型 FlashSystem。资料没有写控制器数量。",
    "classify": "FlashSystem C300，2U 容量型 FlashCore 阵列，2026 年 10 月产品手册。",
    "fields": [
        ("规格表", "文档", "IBM FlashSystem portfolio datasheet，2026 年 10 月。"),
        ("规格表", "机箱", "单柜有效容量 11.8 PBe，标注为 2U。已写入机架高度 2。裸容量最大 3.3 PB。面向归档、备份、介质库和其他可以接受较高延迟的数据。"),
        ("规格表", "性能", "最大读带宽 37 GB/s。读响应时间印为 1–2 毫秒。单柜最大 I/O 口 16 个，未写入端口数。"),
        ("介质", "介质", "FlashCore Module 容量为 52.8 TB 和 105.6 TB。资料写它的写循环次数是行业标准 QLC 的 5.5 倍。没有给出盘位数。"),
        ("规格表", "网格", "32 台相同配置时，有效容量 377 PBe，I/O 口 512 个，读带宽 1184 GB/s。" + GRID),
        ("核实", "计价字段", "没有盘位数，按 2U 高端全闪模板计价，硬盘仍是标配 24、满配 48 块 NVMe。标准价 801600，满配价 1019200。"),
    ],
}

SV3 = {
    "model": "SAN Volume Controller SV3",
    "note": "IBM FlashSystem 资料，2026-10。SV3 按 2 节点系统给出，单系统最多 48 个 I/O 口。没有机架高度。",
    "basis": "资料按 2 节点系统给出端口和纳管容量。",
    "classify": "IBM SAN Volume Controller SV3，2 节点存储虚拟化控制器，2026 年 10 月产品手册。",
    "fields": [
        ("规格表", "文档", "IBM FlashSystem portfolio datasheet，2026 年 10 月。"),
        ("规格表", "系统", "单台 SV3 最大纳管容量 32 PB。2 节点系统最多 48 个 I/O 口，已写入最大控制器数 2，未写入端口数。资料没有给出机架高度。"),
        ("规格表", "网格", "按 8 套相同配置估算时，网格最大纳管容量 256 PB，I/O 口 384 个。网格可以混用不同型号。"),
        ("软件", "系统", "可虚拟化 IBM 和其他厂商的 500 多种闪存、混合和磁盘存储。"),
        ("核实", "计价字段", "存储网关模板没有硬盘和机箱高度。标准价和满配价都是 456000。"),
    ],
}


def run(apply=False):
    assert len(METHOD) <= 32 and len(STATUS) <= 64
    for spec in list(UPDATES.values()) + [C300, SV3]:
        assert len(spec["note"]) <= 255, (spec["model"], len(spec["note"]))
    audit = {"status": "preview", "source": "IBM FlashSystem portfolio datasheet 2026-10", "models": []}
    with SessionLocal() as db:
        devices = {sid: db.query(StorageDevice).filter_by(standard_id=sid).with_for_update().one() for sid in UPDATES}
        for sid, spec in UPDATES.items():
            assert devices[sid].model == spec["model"] and devices[sid].spec_product_id is None
        assert db.query(StorageDevice).filter(StorageDevice.model.in_([C300["model"], SV3["model"]])).count() == 0
        keep = {x.id: dump(x) for x in db.query(StorageDevice) if x.standard_id not in UPDATES}
        for sid, spec in UPDATES.items():
            device = devices[sid]
            before = priced(db, device)
            device.rack_units = spec["rack"]
            device.media_type = spec["media"]
            device.controller_basis = spec["basis"]
            sp = attach(db, device, spec["fields"], spec["note"])
            after = priced(db, device)
            disk = next(x for x in after["bom_lines"] if x["pn"] == spec["disk_pn"])
            assert (after["standard_price"], after["full_price"]) == spec["after"], (device.model, after["standard_price"], after["full_price"])
            assert (disk["qty"], disk["full_qty"]) == spec["disk"]
            assert device.max_drives is None and device.cache_gb is None and device.controller_count is None and device.max_controllers is None
            audit["models"].append({"standard_id": sid, "model": device.model, "spec_id": sp.id, "before": [before["standard_price"], before["full_price"]], "after": list(spec["after"])})
        head = devices["STO-03454"]
        max_num = max(int(m.group(1)) for (sid,) in db.query(StorageDevice.standard_id).all() if (m := re.match(r"^STO-(\d+)$", sid or "")))
        next_seq = db.query(StorageDevice.seq_no).order_by(StorageDevice.seq_no.desc()).first()[0] + 1
        max_num += 1
        c300 = StorageDevice(
            seq_no=next_seq, standard_id=f"STO-{max_num:05d}",
            manufacturer=head.manufacturer, series=head.series, model=C300["model"],
            category_3="全闪阵列", storage_family="全闪阵列", template_id="T-AFA-H",
            original_price=None, classify_basis=C300["classify"], verify_status=STATUS,
            is_archived=False, rack_units=2, spec_match_method=METHOD, controller_basis=C300["basis"],
        )
        next_seq += 1
        db.add(c300)
        db.flush()
        sp = attach(db, c300, C300["fields"], C300["note"])
        after = priced(db, c300)
        disk = next(x for x in after["bom_lines"] if x["pn"] == "STO-SSD-NVME384")
        assert (after["standard_price"], after["full_price"]) == (801600, 1019200)
        assert (disk["qty"], disk["full_qty"]) == (24, 48)
        assert c300.max_drives is None and c300.media_type is None
        audit["models"].append({"standard_id": c300.standard_id, "model": c300.model, "spec_id": sp.id, "after": [801600, 1019200]})
        max_num += 1
        sv3 = StorageDevice(
            seq_no=next_seq, standard_id=f"STO-{max_num:05d}",
            manufacturer=head.manufacturer, series="TotalStorage", model=SV3["model"],
            category_3="存储网关", storage_family="存储网关", template_id="T-GW-STO",
            original_price=None, classify_basis=SV3["classify"], verify_status=STATUS,
            is_archived=False, max_controllers=2, spec_match_method=METHOD, controller_basis=SV3["basis"],
        )
        db.add(sv3)
        db.flush()
        sp = attach(db, sv3, SV3["fields"], SV3["note"])
        after = priced(db, sv3)
        assert (after["standard_price"], after["full_price"]) == (456000, 456000)
        assert sv3.rack_units is None and sv3.max_drives is None and sv3.port_count is None
        audit["models"].append({"standard_id": sv3.standard_id, "model": sv3.model, "spec_id": sp.id, "after": [456000, 456000]})
        assert all(dump(db.get(StorageDevice, k)) == v for k, v in keep.items())
        path = ROOT / "docs/数据纠偏记录" / ("IBM_FlashSystem_portfolio_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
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
