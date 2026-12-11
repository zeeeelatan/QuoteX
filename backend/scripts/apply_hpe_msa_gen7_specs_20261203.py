"""按 HPE MSA Gen7 QuickSpecs Version 6 录入。

2070 同时有 24 盘 SFF 和 12 盘 LFF，不写入单一盘位。2072 只有 SFF 24 盘。
阵列缓存是 48GB。扩展柜最多 9 个，不写入本机盘位。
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
DOC = "HPE MSA Gen7 Storage QuickSpecs"
URL = "https://www.hpe.com/us/en/collaterals/collateral.a50009222enw.html"
METHOD = "原厂手册/型号精确匹配"
STATUS = "原厂手册已映射"
REMARK = "页面 Version 6，2026-07-20。原厂 PDF 下载被拦，证据是该页渲染文本 data/device_specs/web/HPE-MSA-Gen7-Storage-QuickSpecs-a50009222enw-v6.txt。"
ENV = "工作温度按 ASHRAE A3 为 5°C 至 40°C，海拔 900m 以上每 175m 降 1°C。运输温度 -40°C 至 70°C。工作湿度最高 85% RH。工作海拔最高 3000m。"
PHYS = "高 3.5 英寸 / 8.9cm / 2U。机箱宽 17.5 英寸 / 44.5cm，带耳朵 19.0 英寸 / 48.3cm。深 20.0 英寸到控制器锁扣，26.4 英寸到线缆弯曲处。空柜重 11 lb / 5kg。"
DRIVES = "SFF SSD：1.92/3.84/7.68TB。LFF SSD：1.92TB。SFF 10K HDD：1.2/1.8/2.4TB。LFF 7.2K HDD：8/12/16/20/24TB。自加密盘另有 SFF SSD 至 30.72TB，以及 SFF 2.4TB、LFF 12TB 硬盘。"
POWER = "典型运行功耗：120VAC 为 293–361W，220VAC 为 289–352W。最大输入 100–240VAC，50/60Hz。另有 48–60VDC。标配电源是 2U Flex 580W 白金，额定输出 584W。若用直流，每个阵列和扩展柜要配 2 个 764W -48VDC 电源。"


def attach(db, device, fields, note):
    sp = DeviceSpecProduct(
        batch="慧与原厂规格表_20261203", source="慧与",
        product_code=device.standard_id, manufacturer=device.manufacturer, series=device.series, model=device.model,
        device_category="存储", collection_result="已提取", site="HPE", page_url=URL,
        collect_date="2026-12-03", channel_type="原厂规格表", channel_note=note,
        pdf_filename=None, remark=REMARK,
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
    "STO-03468": {
        "model": "MSA 2070",
        "note": "MSA Gen7 QuickSpecs v6。2U，SFF 24 盘或 LFF 12 盘。阵列缓存 48GB。两种盘位都保留，未写入单一盘位。",
        "basis": "双控主动/主动，不支持单控。SFF 24 盘或 LFF 12 盘，未写入单一盘位。",
        "max_drives": None,
        "after": (86000, 95000),
        "disk": (8, 12),
        "fields": [
            ("规格表", "文档", f"{DOC}，Version 6（2026-07-20）。2070 按主机口分成 16/32Gb FC、10/25GbE、10GBase-T 和 12Gb SAS，并有对应的 TAA 型号。"),
            ("规格表", "机箱", PHYS + " LFF 满配控制器柜重 71 lb / 32kg，SFF 重 66 lb / 30kg。已写入机架高度 2。"),
            ("规格表", "盘位", "2U 阵列机箱是 24 个 SFF 或 12 个 LFF，随型号选择。两种都保留，未写入盘位上限。闪存套装在 24 盘 SFF 里出厂装 12 块 SSD，裸容量 23TB、46TB 或 92TB，不是另一种盘位数。"),
            ("规格表", "缓存", "每台阵列的数据缓存加系统内存是 48GB，已写入缓存上限。最大读缓存是 8.34TB，那是 SSD 读缓存，未并入内存。"),
            ("规格表", "扩展", "可接 0 至 9 个扩展柜，LFF 和 SFF 可以混接。全 SFF 最多 240 块盘、7.37PB；全 LFF 最多 120 块盘、2.88PB。这些是整套上限，未写入本机盘位。"),
            ("介质", "介质", DRIVES + " 2070 和 TAA 型号支持自加密盘。"),
            ("接口", "主机端口", "每个控制器 4 个主机口，每台阵列 8 个。口类型随订购型号选择，未写入端口数。磁盘扩展是 12Gb SAS。"),
            ("功耗", "电源", POWER),
            ("环境", "环境", ENV),
            ("软件", "系统", "块存储。RAID 0 只用于读缓存，另支持 1、5、6、10 和 MSA-DP+。高级数据服务在 2070 上是选件。Energy Star 认证。"),
            ("核实", "计价字段", "写入 48GB 后，32GB 缓存条的标配和满配都是 2 条。硬盘仍是入门混闪模板的标配 8、满配 12。标准价 86000，满配价 95000。"),
        ],
    },
    "STO-03469": {
        "model": "MSA 2072",
        "note": "MSA Gen7 QuickSpecs v6。2072 只有 SFF，2U、24 盘。出厂带 2 块 1.92TB SSD。阵列缓存 48GB。",
        "basis": "双控主动/主动。手册只列出 SFF 机箱，本机 24 个盘位。",
        "max_drives": 24,
        "after": (95000, 122000),
        "disk": (12, 24),
        "fields": [
            ("规格表", "文档", f"{DOC}，Version 6（2026-07-20）。订购号 S2C83A、S3T81A、S2C84A、S2C85A、S2C86A，分别对应 16Gb FC、32Gb FC、10/25GbE、10GBase-T 和 12Gb SAS。"),
            ("规格表", "机箱", PHYS + " 2072 的型号都是 SFF。已写入机架高度 2 和盘位上限 24。"),
            ("规格表", "出厂盘", "每台出厂集成 2 块 SFF 1.92TB 读密集 SSD，并带 1 个高级数据服务许可。2 块是出厂盘，不是盘位上限。"),
            ("规格表", "缓存", "与 2070 相同，每台阵列数据缓存加系统内存 48GB，已写入缓存上限。最大读缓存 8.34TB 是 SSD 读缓存。"),
            ("规格表", "扩展", "可接 0 至 9 个 LFF 或 SFF 扩展柜。全 SFF 最多 240 块盘。未把扩展总数写入本机盘位。"),
            ("介质", "介质", DRIVES + " 2072 支持全部硬盘和 SSD，但不支持自加密盘。"),
            ("接口", "主机端口", "每个控制器 4 个主机口，每台阵列 8 个。口类型随上面的订购号选择，未写入端口数。"),
            ("功耗", "电源", POWER),
            ("环境", "环境", ENV),
            ("软件", "系统", "块存储。2072 含高级数据服务，快照许可是 512 个。RAID 与 2070 相同。Energy Star 认证。"),
            ("核实", "计价字段", "24 个盘位按入门混闪模板写成标配 12、满配 24 块 SAS。48GB 缓存使缓存条标配和满配都是 2 条。标准价 95000，满配价 122000。"),
        ],
    },
}

SHELVES = [
    {
        "model": "MSA 2U 12-drive LFF",
        "sku": "S1H54A",
        "template": "T-JBOD-12",
        "max_drives": 12,
        "after": (35800, 54400),
        "pn": "STO-HDD-NLSAS8",
        "disk": (6, 12),
        "note": "MSA Gen7 QuickSpecs v6。2U、12 个 LFF。可接全部 Gen7 阵列，最多 9 个扩展柜。",
        "basis": "扩展柜，含 2 个 I/O 模块，不是存储控制器。",
        "classify": "MSA Gen7 2U12 LFF 扩展柜，订购号 S1H54A，QuickSpecs a50009222enw。",
        "media": "接受双端口 12Gb SAS SSD 和 SAS 中线 HDD。满配扩展柜重 62 lb / 28kg。单柜最大裸容量 288TB。",
        "price_note": "12 个盘位按 12 盘扩展柜模板写成标配 6、满配 12 块 NL-SAS。标准价 35800，满配价 54400。",
    },
    {
        "model": "MSA 2U 24-drive SFF",
        "sku": "S1H55A",
        "template": "T-JBOD-24",
        "max_drives": 24,
        "after": (50000, 77000),
        "pn": "STO-HDD-SAS24",
        "disk": (12, 24),
        "note": "MSA Gen7 QuickSpecs v6。2U、24 个 SFF。可接全部 Gen7 阵列，最多 9 个扩展柜。",
        "basis": "扩展柜，含 2 个 I/O 模块，不是存储控制器。",
        "classify": "MSA Gen7 2U24 SFF 扩展柜，订购号 S1H55A，QuickSpecs a50009222enw。",
        "media": "接受双端口 12Gb SAS SSD 和企业级 SAS HDD。满配扩展柜重 55 lb / 25kg。单柜最大裸容量 737TB。",
        "price_note": "24 个盘位按 24 盘扩展柜模板写成标配 12、满配 24 块 SAS。标准价 50000，满配价 77000。",
    },
]


def shelf_fields(spec):
    return [
        ("规格表", "文档", f"{DOC}，Version 6（2026-07-20）。订购号 {spec['sku']}。"),
        ("规格表", "机箱", PHYS + f" 已写入机架高度 2 和盘位上限 {spec['max_drives']}。标配 1 套导轨和 2 根 0.5m mini-SAS HD 线。"),
        ("规格表", "连接", "可接任意 MSA Gen7 阵列。每台阵列最多 9 个扩展柜，LFF 和 SFF 可以混接。"),
        ("介质", "介质", spec["media"]),
        ("功耗", "电源", POWER),
        ("环境", "环境", ENV),
        ("核实", "计价字段", spec["price_note"]),
    ]


def run(apply=False):
    assert len(METHOD) <= 32 and len(STATUS) <= 64
    for spec in list(UPDATES.values()) + SHELVES:
        assert len(spec["note"]) <= 255, (spec["model"], len(spec["note"]))
    audit = {"status": "preview", "source": DOC, "models": []}
    with SessionLocal() as db:
        devices = {sid: db.query(StorageDevice).filter_by(standard_id=sid).with_for_update().one() for sid in UPDATES}
        for sid, spec in UPDATES.items():
            assert devices[sid].model == spec["model"] and devices[sid].spec_product_id is None
            assert devices[sid].template_id == "T-HYB-E"
        assert db.query(StorageDevice).filter(StorageDevice.model.in_([s["model"] for s in SHELVES])).count() == 0
        keep = {x.id: dump(x) for x in db.query(StorageDevice) if x.standard_id not in UPDATES}
        for sid, spec in UPDATES.items():
            device = devices[sid]
            before = priced(db, device)
            device.rack_units = 2
            device.max_drives = spec["max_drives"]
            device.cache_gb = 48
            device.max_controllers = 2
            device.media_type = "Hybrid"
            device.controller_basis = spec["basis"]
            sp = attach(db, device, spec["fields"], spec["note"])
            after = priced(db, device)
            disk = next(x for x in after["bom_lines"] if x["pn"] == "STO-HDD-SAS24")
            cache = next(x for x in after["bom_lines"] if x["pn"] == "STO-CACHE-32G")
            assert (after["standard_price"], after["full_price"]) == spec["after"], (device.model, after["standard_price"], after["full_price"])
            assert (disk["qty"], disk["full_qty"]) == spec["disk"]
            assert (cache["qty"], cache["full_qty"]) == (2, 2)
            assert device.controller_count is None
            audit["models"].append({"standard_id": sid, "model": device.model, "spec_id": sp.id, "before": [before["standard_price"], before["full_price"]], "after": list(spec["after"])})
        head = devices["STO-03468"]
        max_num = max(int(m.group(1)) for (sid,) in db.query(StorageDevice.standard_id).all() if (m := re.match(r"^STO-(\d+)$", sid or "")))
        next_seq = db.query(StorageDevice.seq_no).order_by(StorageDevice.seq_no.desc()).first()[0] + 1
        for spec in SHELVES:
            max_num += 1
            device = StorageDevice(
                seq_no=next_seq, standard_id=f"STO-{max_num:05d}",
                manufacturer=head.manufacturer, series=head.series, model=spec["model"],
                category_3="存储扩展柜", storage_family="存储扩展柜", template_id=spec["template"],
                original_price=None, classify_basis=spec["classify"], verify_status=STATUS,
                is_archived=False, rack_units=2, max_drives=spec["max_drives"],
                spec_match_method=METHOD, controller_basis=spec["basis"],
            )
            next_seq += 1
            db.add(device)
            db.flush()
            sp = attach(db, device, shelf_fields(spec), spec["note"])
            after = priced(db, device)
            disk = next(x for x in after["bom_lines"] if x["pn"] == spec["pn"])
            assert (after["standard_price"], after["full_price"]) == spec["after"]
            assert (disk["qty"], disk["full_qty"]) == spec["disk"]
            assert device.cache_gb is None and device.controller_count is None and device.media_type is None
            audit["models"].append({"standard_id": device.standard_id, "model": device.model, "spec_id": sp.id, "after": list(spec["after"])})
        assert all(dump(db.get(StorageDevice, k)) == v for k, v in keep.items())
        path = ROOT / "docs/数据纠偏记录" / ("HPE_MSA_Gen7_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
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
