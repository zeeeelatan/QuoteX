"""按 HPE Alletra Storage MP X10000 QuickSpecs 录入。

控制器机箱是 2U，盘位空着，数据盘在 JBOF。节点数是 3 至 16，不写入单一缓存或控制器数。
JBOF 按 2U、24 个 NVMe 补录。数据保护加速节点按 2U、8 块 SSD 补录。
数据智能节点是 2U 或 4U 的 ProLiant，只记在规格里。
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
DOC = "HPE Alletra Storage MP X10000 QuickSpecs"
URL = "https://www.hpe.com/us/en/collaterals/collateral.a50009215enw.html"
METHOD = "原厂手册/型号精确匹配"
STATUS = "原厂手册已映射"
PDF = "存储-惠普慧与/HPE-Alletra-Storage-MP-X10000-QuickSpecs-a50009215enw.pdf"
REMARK = "证据 data/device_specs/pdfs/存储-惠普慧与/HPE-Alletra-Storage-MP-X10000-QuickSpecs-a50009215enw.pdf。Version 13，2026-11-02。原件 pilot/HPE Alletra Storage MP X10000 QuickSpecs-a50009215enw.pdf。"
ENV = "工作温度 5°C 至 35°C，海拔每 1000 英尺降 1°F。使用 R8M61A 光模块时上限降到 30°C。运输温度 -30°C 至 60°C。工作海拔最高 10000 英尺 / 3048m。湿度 10% 至 90%，非凝露。"
DRIVES = "JBOF 使用 NVMe SFF。TLC：3.84/7.68/15.36/30.72TB。QLC：15.36/30.72/61.44TB。同一集群不能混用 TLC 和 QLC。同一柜必须同一容量，不同柜的容量比不超过 2。"


def attach(db, device, fields, note):
    sp = DeviceSpecProduct(
        batch="慧与原厂规格表_20261202", source="慧与",
        product_code=device.standard_id, manufacturer=device.manufacturer, series=device.series, model=device.model,
        device_category="存储", collection_result="已提取", site="HPE", page_url=URL,
        collect_date="2026-12-02", channel_type="原厂规格表", channel_note=note,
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


SYSTEM = {
    "note": "X10000 QuickSpecs v13。控制器机箱 2U，数据盘为 NVMe 且装在 JBOF。节点数 3 至 16，未写入单一缓存。",
    "basis": "最少 3 个、最多 16 个控制器节点，最少 2 台、最多 8 台控制器机箱。节点数是范围，未写入控制器数。",
    "fields": [
        ("规格表", "文档", f"{DOC}，Version 13（2026-11-02）。控制器节点订购号印为 S3L12A。"),
        ("规格表", "机箱", "控制器机箱 2U，可装 1 或 2 个控制器节点。配置说明写机箱带 24 个盘位，但控制器配置不安装 SSD。已写入机架高度 2，未把空盘位写入盘位上限。"),
        ("规格表", "处理器", "每节点 1 颗 64 核 CPU，512GB DDR4。手册没有写 CPU 型号。节点数最少 3、最多 16，未写入单一缓存上限。"),
        ("规格表", "扩展", "规格表写每集群 1 至 16 个 JBOF、最多 384 块盘。配置节另写最多 8 个存储柜。两处都保留，都未写入本机盘位。最小配置是 3 个节点、1 个 JBOF 和 2 台交换机。"),
        ("规格表", "容量", "规格表写集群最大裸容量 23592.96TB，有效容量 35106.32TB。有效容量按 2:1 和三校验 RAID（20+3+1）估算。What's New 另写约 23.5PB。"),
        ("介质", "介质", DRIVES),
        ("接口", "主机端口", "控制器没有板载主机口。每节点后端固定 2 块 100GbE 双口适配器。前端是 100GbE 每节点 2 或 4 口，或者 10/25GbE 每节点 4 或 8 口，两种不能混用。另有 32 口 400GbE 或 100GbE 交换机，每套 2 台，只用于节点和 JBOF 互连。未写入交换机端口数。"),
        ("功耗", "电源", "基础柜交流 200–240VAC，50–60Hz。配置节写每柜含 2 个 1600W 高压电源，另可选 2200W 或用于 110VAC 的 1500W/1800W。空柜最大 1072W、空闲 780W，散热 3658 和 2662 BTU/h。"),
        ("物理", "尺寸", "基础柜宽 19.00 英寸 / 483mm，深 33.11 英寸 / 841mm，高 3.44 英寸 / 87.5mm / 2U。不含硬盘和 HBA 时重 74.0 lb / 33.6kg。"),
        ("软件", "系统", "对象存储，并支持 NFSv4.1。保修 1 年，仅部件。不能自行安装。"),
        ("环境", "环境", ENV),
        ("规格表", "选配节点", "数据保护加速节点 S5S80A 已单独录入。数据智能节点有两款：DL380 Gen11 为 2U、2 块 L40S；DL380a Gen12 为 4U，GPU 可以是 2、4、6 或 8 块。高度和 GPU 数都不是单一配置，未另建存储型号。RTX PRO 6000 不在中国大陆、香港和澳门销售，这些地区用 6000D。"),
        ("核实", "计价字段", "写入 NVMe 后，2/4 块缓存盘改为 NVMe。主数据盘仍按分布式节点模板的 NL-SAS，标配 12、满配 24。标准价 162000，满配价 214200。"),
    ],
}

JBOF = {
    "model": "Alletra Storage MP X10000 JBOF",
    "note": "X10000 QuickSpecs。JBOF 为 2U、24 个 NVMe，必须装满。规格表把订购号也印成控制器的 S3L12A。",
    "basis": "扩展柜。每柜 2 个冗余 IOM，不是存储控制器。",
    "classify": "X10000 2U24 NVMe 扩展柜。必须装满 24 块，QuickSpecs a50009215enw。",
    "fields": [
        ("规格表", "文档", f"{DOC}。JBOF 规格表的 Ordering SKU 与控制器节点一样印成 S3L12A。"),
        ("规格表", "机箱", "2U，24 个 NVMe SFF 盘位，要求装满 24 块。已写入机架高度 2 和盘位上限 24。每柜 2 个冗余 IOM，每个 IOM 1 块 100GbE 双口适配器。"),
        ("规格表", "容量", "单柜最大裸容量 1474.56TB，有效容量 2194.14TB。有效容量按 2:1 和三校验 RAID（20+3+1）估算。"),
        ("规格表", "连接", "规格表写每集群 1 至 16 个 JBOF。配置节另写最多 8 个存储柜。两处都保留。"),
        ("介质", "介质", DRIVES),
        ("环境", "环境", ENV),
        ("核实", "计价字段", "按企业级扩展柜模板，24 槽为标配 12、满配 24 块 NVMe。手册要求必须装满 24 块，标配仍按模板的一半。标准价 153200，满配价 243200。"),
    ],
}

DPA = {
    "model": "Alletra Storage MP X10000 DPA",
    "note": "X10000 QuickSpecs。数据保护加速节点 S5S80A，2U，8 块 15.36TB SSD。加速节点数量几处不一致，未写入单一上限。",
    "basis": "基于 StoreOnce Gen5 的加速节点。手册同时写最多 4、8 或 10 个，未写入控制器数。",
    "classify": "X10000 数据保护加速节点，订购号 S5S80A，2U、8 块 SSD，QuickSpecs a50009215enw。",
    "fields": [
        ("规格表", "文档", f"{DOC}。订购号 S5S80A，全称 HPE Storage Data Protection Platform 7720 92TB Accelerator for HPE Alletra Storage MP X10000。"),
        ("规格表", "机箱", "2U。本地盘为 8 块 15.36TB SFF SSD，RAID 6 后提供 92TB 缓存。已写入机架高度 2 和盘位上限 8。手册没有把这 8 块写成 NVMe。"),
        ("规格表", "数量", "硬件概述写最多 4 个。规格表写每集群 8 个，注释又分成容量型最多 4 个、性能型最多 8 个。配置节写容量型最多 4 个、性能型最多 10 个运行节点，并可再加 1 或 2 个做高可用。这些数字都保留，未写入控制器数。"),
        ("规格表", "容量", "每个加速节点许可 2PB。容量型注释一处写集群最大可用容量 9PB，配置节写 8PB。"),
        ("接口", "端口", "8 个 25GbE 口，由 4 块双口适配器提供。未写入交换机端口数。"),
        ("功耗", "电源", "交流 200–240VAC，50–60Hz。功耗表这一行没有瓦数。"),
        ("物理", "尺寸", "宽 17.63 英寸 / 448mm，深 32.00 英寸 / 813mm，高 3.44 英寸 / 88mm / 2U。重 47 lb / 21kg。配置为 StoreOnce G5、8 块 15.36TB SSD、2 个电源和 4 块 HBA。"),
        ("核实", "计价字段", "按中档备份模板。满配 8 块与本机 8 块 SSD 一致，标配仍是该模板的 5 块。写入 8 个盘位不改变这个模板的数量。标准价 209800，满配价 284800。"),
    ],
}


def priced(db, device):
    return load_storage_context(db).compute_device(device)


def run(apply=False):
    assert len(METHOD) <= 32 and len(STATUS) <= 64
    for spec in (SYSTEM, JBOF, DPA):
        assert len(spec["note"]) <= 255, (spec.get("model", "system"), len(spec["note"]))
    audit = {"status": "preview", "source": DOC, "models": []}
    with SessionLocal() as db:
        system = db.query(StorageDevice).filter_by(standard_id="STO-03449").with_for_update().one()
        assert system.model == "Alletra Storage MP X10000" and system.spec_product_id is None
        assert system.template_id == "T-SDS-NODE"
        for spec in (JBOF, DPA):
            assert db.query(StorageDevice).filter_by(model=spec["model"]).count() == 0
        others = {x.id: dump(x) for x in db.query(StorageDevice).filter(StorageDevice.id != system.id)}
        before = priced(db, system)
        assert (before["standard_price"], before["full_price"]) == (160000, 210200)
        system.rack_units = 2
        system.media_type = "NVMe"
        system.controller_basis = SYSTEM["basis"]
        sp = attach(db, system, SYSTEM["fields"], SYSTEM["note"])
        after = priced(db, system)
        hdd = next(x for x in after["bom_lines"] if x["pn"] == "STO-HDD-NLSAS8")
        ssd = next(x for x in after["bom_lines"] if x["pn"] == "STO-SSD-NVME384")
        assert (after["standard_price"], after["full_price"]) == (162000, 214200)
        assert (hdd["qty"], hdd["full_qty"]) == (12, 24)
        assert (ssd["qty"], ssd["full_qty"]) == (2, 4)
        assert system.max_drives is None and system.cache_gb is None and system.controller_count is None
        audit["models"].append({"standard_id": system.standard_id, "model": system.model, "spec_id": sp.id, "after": [162000, 214200]})
        max_num = 0
        for (sid,) in db.query(StorageDevice.standard_id).all():
            m = re.match(r"^STO-(\d+)$", sid or "")
            if m:
                max_num = max(max_num, int(m.group(1)))
        max_seq = db.query(StorageDevice.seq_no).order_by(StorageDevice.seq_no.desc()).first()
        next_seq = (max_seq[0] if max_seq and max_seq[0] is not None else 0) + 1
        max_num += 1
        shelf = StorageDevice(
            seq_no=next_seq, standard_id=f"STO-{max_num:05d}",
            manufacturer=system.manufacturer, series=system.series, model=JBOF["model"],
            category_3="存储扩展柜", storage_family="存储扩展柜", template_id="T-JBOD-ENT",
            original_price=None, classify_basis=JBOF["classify"], verify_status=STATUS,
            is_archived=False, rack_units=2, max_drives=24, media_type="NVMe",
            spec_match_method=METHOD, controller_basis=JBOF["basis"],
        )
        next_seq += 1
        db.add(shelf)
        db.flush()
        sp = attach(db, shelf, JBOF["fields"], JBOF["note"])
        after = priced(db, shelf)
        disk = next(x for x in after["bom_lines"] if x["pn"] == "STO-SSD-NVME384")
        assert (after["standard_price"], after["full_price"]) == (153200, 243200)
        assert (disk["qty"], disk["full_qty"]) == (12, 24)
        audit["models"].append({"standard_id": shelf.standard_id, "model": shelf.model, "spec_id": sp.id, "after": [153200, 243200]})
        max_num += 1
        dpa = StorageDevice(
            seq_no=next_seq, standard_id=f"STO-{max_num:05d}",
            manufacturer=system.manufacturer, series=system.series, model=DPA["model"],
            category_3="备份一体机", storage_family="备份一体机", template_id="T-BKP-M",
            original_price=None, classify_basis=DPA["classify"], verify_status=STATUS,
            is_archived=False, rack_units=2, max_drives=8,
            spec_match_method=METHOD, controller_basis=DPA["basis"],
        )
        db.add(dpa)
        db.flush()
        sp = attach(db, dpa, DPA["fields"], DPA["note"])
        after = priced(db, dpa)
        disk = next(x for x in after["bom_lines"] if x["pn"] == "STO-BKP-DISK")
        assert (after["standard_price"], after["full_price"]) == (209800, 284800)
        assert (disk["qty"], disk["full_qty"]) == (5, 8)
        assert dpa.cache_gb is None and dpa.media_type is None and dpa.controller_count is None
        audit["models"].append({"standard_id": dpa.standard_id, "model": dpa.model, "spec_id": sp.id, "after": [209800, 284800]})
        assert all(dump(db.get(StorageDevice, k)) == v for k, v in others.items())
        path = ROOT / "docs/数据纠偏记录" / ("HPE_Alletra_X10000_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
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
