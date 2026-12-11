"""按 HPE Alletra Storage 5000 QuickSpecs Version 11 录入。

5010、5030、5050 的本机容量盘是 21 个 LFF。5010H 出厂 11 块、可再加 11 块，不写入单一盘位。
扩展柜数量和两处功耗只记在规格里。SSD 缓存不是内存，不写入缓存上限。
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
DOC = "HPE Alletra Storage 5000 QuickSpecs"
URL = "https://www.hpe.com/us/en/collaterals/collateral.a50004287enw.html"
METHOD = "原厂手册/型号精确匹配"
STATUS = "原厂手册已映射"
REMARK = "页面 Version 11，2026-09-21。原厂 PDF 下载被拦，证据是该页渲染文本 data/device_specs/web/HPE-Alletra-Storage-5000-QuickSpecs-a50004287enw-v11.txt。"
ENV = "工作温度 10°C 至 35°C，海拔每 1000 英尺降 1°F。运输温度 0°C 至 40°C。工作海拔最高 10000 英尺 / 3048m。湿度 8% 至 90%，非凝露。"
CHASSIS = "配置说明写全部 Alletra 5000 都是 4U 机箱，含 2 个带 NVDIMM 的控制器和 2 个电源。尺寸表给 5010/5030/5050：宽 17.3 英寸 / 439mm，深 35 英寸 / 890mm，高 6.92 英寸 / 175.8mm / 4U，重 135 lb / 65kg。5010H 没有单独的宽深重量。"
PORTS = "每台阵列板载 4 个 1/10GbE 口，每个控制器 2 个 10GbaseT，用于 iSCSI 或管理。可选口按型号是一组范围，规格表注明所列口数含主备控制器，活动口是一半。未写入端口数。"
MEDIA = "容量盘是 SAS 12G LFF，可选 21x2TB、21x4TB、21x6TB、21x14TB。缓存是 SATA SSD，不是内存：5010/5030/5050 要选两组 3 块缓存盘，单盘 480GB、960GB、1.92TB、3.84TB 或 7.68TB。概述写 3 个盘位装 Dual Flash Carrier，配置节写 6 个 Dual Flash Carrier。"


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
    "STO-03450": {
        "note": "Alletra 5000 QuickSpecs v11。4U 双控，本机 21 个 LFF SAS 盘位。SSD 缓存不是内存，未写入缓存上限。",
        "basis": "双控制器。扩展柜型号表写最多 4 个，配置节另写最多 6 个，未写入盘位。",
        "after": (218200, 250000),
        "disk": (11, 21),
        "fields": [
            ("规格表", "文档", f"{DOC}，Version 11（2026-09-21）。订购号 R4U33A。"),
            ("规格表", "机箱", CHASSIS + " 本机容量盘位是 21 个 LFF，已写入盘位上限 21。"),
            ("规格表", "容量", "型号表裸容量 42–210TB / 38–191TiB，可用 33–169TB / 30–153TiB，有效 165–845TB / 150–768TiB。有效容量含满配扩展柜，按 5:1 缩减估算。"),
            ("规格表", "扩展", "型号表写最多 4 个扩展柜。配置节写 Alletra 5000 最多接 6 个扩展柜。两处都保留。可以在系列内升级到其他型号。"),
            ("介质", "介质", MEDIA),
            ("接口", "主机端口", PORTS + " 5010 可选 1/10GbE 或 16/32Gb FC 为 4 至 16 口，25GbE 为 4 或 8 口。建议至少 2 个主机口，主机网卡最多 2 块。"),
            ("功耗", "电源", "最大 750W / 0.833 kVA，散热 2460 BTU/h。电源套件是 2 个 1200W，白金或钛金。3000W 套件不用于 5010。"),
            ("环境", "环境", ENV),
            ("软件", "系统", "混合阵列，Triple+ Parity RAID，可同时容忍 3 块盘故障。概述写可用性 6 个 9。主机系统见 SPOCK。"),
            ("核实", "计价字段", "21 个盘位按中端混闪模板写成标配 11、满配 21 块 SAS。缓存条仍是模板的 4/8，因为手册没有给出内存容量。标准价 218200，满配价 250000。"),
        ],
    },
    "STO-03451": {
        "note": "Alletra 5000 QuickSpecs v11。4U 双控，本机 21 个 LFF SAS 盘位。SSD 缓存不是内存，未写入缓存上限。",
        "basis": "双控制器。型号表写最多 6 个扩展柜。",
        "after": (218200, 250000),
        "disk": (11, 21),
        "fields": [
            ("规格表", "文档", f"{DOC}，Version 11（2026-09-21）。订购号 R4U34A。"),
            ("规格表", "机箱", CHASSIS + " 本机容量盘位是 21 个 LFF，已写入盘位上限 21。"),
            ("规格表", "容量", "型号表裸容量 42–504TB / 38–458TiB，可用 33–406TB / 30–369TiB，有效 165–2030TB / 150–1846TiB。有效容量含满配扩展柜，按 5:1 缩减估算。"),
            ("规格表", "扩展", "型号表写最多 6 个扩展柜。可以在系列内升级到其他型号。"),
            ("介质", "介质", MEDIA),
            ("接口", "主机端口", PORTS + " 5030 可选 1/10GbE 或 16/32Gb FC 为 4 至 24 口，25GbE 为 4、8 或 12 口。建议至少 4 个主机口，主机网卡最多 2 块。"),
            ("功耗", "电源", "最大 850W / 0.944 kVA，散热 2788 BTU/h。电源套件是 2 个 1200W，白金或钛金。3000W 套件不用于 5030。"),
            ("环境", "环境", ENV),
            ("软件", "系统", "混合阵列，Triple+ Parity RAID，可同时容忍 3 块盘故障。概述写可用性 6 个 9。主机系统见 SPOCK。"),
            ("核实", "计价字段", "21 个盘位按中端混闪模板写成标配 11、满配 21 块 SAS。缓存条仍是模板的 4/8，因为手册没有给出内存容量。标准价 218200，满配价 250000。"),
        ],
    },
    "STO-03452": {
        "note": "Alletra 5000 QuickSpecs v11。4U 双控，本机 21 个 LFF。高端混闪模板在 21 盘时仍按 24/48 块计价。",
        "basis": "双控制器。可横向扩展到 4 台阵列，未把 4 台写入控制器数。",
        "after": (486800, 559600),
        "disk": (24, 48),
        "fields": [
            ("规格表", "文档", f"{DOC}，Version 11（2026-09-21）。订购号 R4U35A。"),
            ("规格表", "机箱", CHASSIS + " 本机容量盘位是 21 个 LFF，已写入盘位上限 21。"),
            ("规格表", "容量", "单台裸容量 42–1260TB / 38–1146TiB，可用 33–1016TB / 30–924TiB，有效 165–5080TB / 150–4621TiB。型号表另有 4 台 5050 的横向扩展行，裸容量 5040TB / 4584TiB。那是 4 台满配阵列，不是另一款机箱。"),
            ("规格表", "扩展", "型号表写单台最多 6 个扩展柜，4 台横向扩展合计 24 个。概述写性能和容量可以横向扩展到 4 台阵列。"),
            ("介质", "介质", MEDIA),
            ("接口", "主机端口", PORTS + " 5050 可选 1/10GbE 或 16/32Gb FC 为 4 至 24 口，25GbE 为 4、8 或 12 口。4 台合计是单台的 4 倍。建议至少 8 个主机口。32Gb 四口适配器最多 2 块。"),
            ("功耗", "电源", "最大 900W / 1.000 kVA，散热 2952 BTU/h。5050 使用 2 个 3000W 电源，白金或钛金，不用 1200W 套件。4 台合计 3600W / 4.000 kVA。"),
            ("环境", "环境", ENV),
            ("软件", "系统", "混合阵列，Triple+ Parity RAID，可同时容忍 3 块盘故障。概述写可用性 6 个 9。主机系统见 SPOCK。"),
            ("核实", "计价字段", "已写入盘位上限 21。高端混闪模板只在盘位超过 48 时提高满配，所以硬盘仍是标配 24、满配 48。标准价 486800，满配价 559600。"),
        ],
    },
}

NEW_HEAD = {
    "model": "Alletra 5010H",
    "note": "Alletra 5000 QuickSpecs v11。4U 双控。出厂支持 11 块 LFF，可再加 11 块，未写入单一盘位。",
    "basis": "双控制器。出厂 11 块容量盘，现场可再加 11 块，未写入单一盘位。",
    "classify": "Alletra 5000 入门双控，订购号 S0U33A，4U，QuickSpecs a50004287enw。",
    "fields": [
        ("规格表", "文档", f"{DOC}，Version 11（2026-09-21）。订购号 S0U33A，What's New 列为系列的低端入门型号。"),
        ("规格表", "机箱", "配置说明写全部 Alletra 5000 都是 4U 双控机箱。尺寸表没有单独列出 5010H 的宽、深和重量，已写入机架高度 4。"),
        ("规格表", "盘位", "5010H 支持 11 个 LFF 容量盘和 2 个 Dual Flash Carrier。现场可以再加 1 组 11 块硬盘和 1 组缓存。11 和 22 都保留，未写入盘位上限。容量包目前只有 11x2TB，订购号 S0U34A。"),
        ("规格表", "容量", "型号表裸容量 22–212TB / 20–193TiB，可用 14–163TB / 13–149TiB，有效 72–818TB / 65–744TiB。闪存缓存容量 1.4–28TB / 1.3–25TiB。"),
        ("规格表", "扩展", "型号表写最多 4 个扩展柜。配置节写 Alletra 5000 最多接 6 个扩展柜。两处都保留。"),
        ("介质", "介质", "出厂缓存包是 2x960GB SATA，订购号 S0U36A，并可再加一组。容量盘是 SAS HDD。"),
        ("接口", "主机端口", PORTS + " 5010H 的可选口范围与 5010 相同。建议至少 2 个主机口，主机网卡最多 2 块。"),
        ("功耗", "电源", "最大 650W / 0.722 kVA，散热 2132 BTU/h。电源套件是 2 个 1200W，白金或钛金。3000W 套件不用于 5010H。"),
        ("环境", "环境", ENV),
        ("核实", "计价字段", "盘位有 11 和再加 11 两档，未写入盘位上限。中端混闪模板仍按标配 12、满配 24 块 SAS。标准价 220400，满配价 256800。"),
    ],
}

SHELF = {
    "model": "Alletra 2120",
    "note": "Alletra 5000 QuickSpecs v11。扩展柜 4U、21 块 SAS。规格表另称 ES3，两处功耗不一致。",
    "basis": "扩展柜，没有控制器。规格表称 ES3，订购型号是 Alletra 2120。",
    "classify": "Alletra 5000 的 4U21 SAS 扩展柜，QuickSpecs a50004287enw。",
    "fields": [
        ("规格表", "文档", f"{DOC}，Version 11（2026-09-21）。配置节型号为 Alletra 2120，规格表标题写 ES3 Expansion Shelf。"),
        ("规格表", "机箱", "4U。宽 17.3 英寸 / 439mm，深 35 英寸 / 890mm，高 6.92 英寸 / 175.8mm，重 115 lb / 52kg。容量配置是 21 块 SAS LFF，已写入盘位上限 21。"),
        ("规格表", "容量", "可选 21x2TB、21x4TB、21x6TB、21x14TB。现场升级清单仍印有 21x10TB（R6F58B），版本 11 变更写明移除 R6F58A 和 R6F58B。"),
        ("介质", "介质", "SAS 12G HDD。缓存另选 1 或 2 组 SATA SSD，每组 3 块，单盘 960GB、1.92TB、3.84TB 或 7.68TB。缓存容量应不高于机头。"),
        ("功耗", "电源", "技术规格写 2120 最大 350W / 0.389 kVA，散热 1147 BTU/h。ES3 规格表写 500W / 0.56 kVA，散热 1638 BTU/h。电源套件是 2120 专用的 2x1200W，订购号 S2V20A。"),
        ("环境", "环境", ENV),
        ("核实", "计价字段", "21 个 SAS 盘位按 2U24 扩展柜模板写成标配 11、满配 21。订购包本身是 21 块。标准价 47800，满配价 70200。"),
    ],
}


def run(apply=False):
    assert len(METHOD) <= 32 and len(STATUS) <= 64
    for spec in list(UPDATES.values()) + [NEW_HEAD, SHELF]:
        assert len(spec["note"]) <= 255, (spec.get("model"), len(spec["note"]))
    audit = {"status": "preview", "source": DOC, "models": []}
    with SessionLocal() as db:
        devices = {sid: db.query(StorageDevice).filter_by(standard_id=sid).with_for_update().one() for sid in UPDATES}
        assert devices["STO-03450"].model == "Alletra 5010" and devices["STO-03450"].spec_product_id is None
        assert devices["STO-03451"].model == "Alletra 5030" and devices["STO-03451"].template_id == "T-HYB-M"
        assert devices["STO-03452"].model == "Alletra 5050" and devices["STO-03452"].template_id == "T-HYB-H"
        assert db.query(StorageDevice).filter(StorageDevice.model.in_(["Alletra 5010H", "Alletra 2120"])).count() == 0
        keep = {x.id: dump(x) for x in db.query(StorageDevice) if x.standard_id not in UPDATES}
        for sid, spec in UPDATES.items():
            device = devices[sid]
            before = priced(db, device)
            device.rack_units = 4
            device.max_drives = 21
            device.max_controllers = 2
            device.controller_basis = spec["basis"]
            sp = attach(db, device, spec["fields"], spec["note"])
            after = priced(db, device)
            disk = next(x for x in after["bom_lines"] if x["pn"] == "STO-HDD-SAS24")
            assert (after["standard_price"], after["full_price"]) == spec["after"], (device.model, before["standard_price"], after["standard_price"], after["full_price"])
            assert (disk["qty"], disk["full_qty"]) == spec["disk"]
            assert device.cache_gb is None and device.controller_count is None and device.media_type is None
            audit["models"].append({"standard_id": sid, "model": device.model, "spec_id": sp.id, "before": [before["standard_price"], before["full_price"]], "after": list(spec["after"])})
        head = devices["STO-03450"]
        max_num = max(int(m.group(1)) for (sid,) in db.query(StorageDevice.standard_id).all() if (m := re.match(r"^STO-(\d+)$", sid or "")))
        next_seq = db.query(StorageDevice.seq_no).order_by(StorageDevice.seq_no.desc()).first()[0] + 1
        created = []
        for spec, extra in (
            (NEW_HEAD, dict(category_3="混合阵列", storage_family="混合阵列", template_id="T-HYB-M", rack_units=4, max_drives=None, max_controllers=2)),
            (SHELF, dict(category_3="存储扩展柜", storage_family="存储扩展柜", template_id="T-JBOD-24", rack_units=4, max_drives=21, max_controllers=None)),
        ):
            max_num += 1
            device = StorageDevice(
                seq_no=next_seq, standard_id=f"STO-{max_num:05d}",
                manufacturer=head.manufacturer, series=head.series, model=spec["model"],
                original_price=None, classify_basis=spec["classify"], verify_status=STATUS,
                is_archived=False, spec_match_method=METHOD, controller_basis=spec["basis"], **extra,
            )
            next_seq += 1
            db.add(device)
            db.flush()
            sp = attach(db, device, spec["fields"], spec["note"])
            after = priced(db, device)
            created.append((device, sp, after))
        h5010 = created[0][2]
        disk = next(x for x in h5010["bom_lines"] if x["pn"] == "STO-HDD-SAS24")
        assert (h5010["standard_price"], h5010["full_price"]) == (220400, 256800)
        assert (disk["qty"], disk["full_qty"]) == (12, 24)
        shelf_price = created[1][2]
        disk = next(x for x in shelf_price["bom_lines"] if x["pn"] == "STO-HDD-SAS24")
        assert (shelf_price["standard_price"], shelf_price["full_price"]) == (47800, 70200)
        assert (disk["qty"], disk["full_qty"]) == (11, 21)
        for device, sp, after in created:
            audit["models"].append({"standard_id": device.standard_id, "model": device.model, "spec_id": sp.id, "after": [after["standard_price"], after["full_price"]]})
        assert all(dump(db.get(StorageDevice, k)) == v for k, v in keep.items())
        path = ROOT / "docs/数据纠偏记录" / ("HPE_Alletra_5000_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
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
