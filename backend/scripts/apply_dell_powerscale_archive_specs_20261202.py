"""按 Dell PowerScale 归档节点规格表 H16072 录入 A310，并补录 A3100。

盘位按机箱硬盘数写入：A310 为 60，A3100 为 80。两台内存都是每节点 96GB。
SSD 有 1 或 2 块两档，不选一档覆盖模板 SSD。集群 63 个机箱不写入控制器数。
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
DOC = "Dell PowerScale Archive Family Spec Sheet H16072"
METHOD = "原厂手册/型号精确匹配"
STATUS = "原厂手册已映射"
BASIS = "每个机箱 4 个节点。集群 1 至 63 个机箱、4 至 252 个节点，未写入控制器数。"
FAMILY = "单卷单命名空间。FlexProtect 支持 N+1 至 N+4 和镜像。协议含 NFS、SMB、HTTP、FTP、NDMP、HDFS、S3。在线压缩和 SmartDedupe。NDMP 另写两个 8Gb FC 口和两个 10GbE 口。"
POWER = "双冗余热插拔电源：低电压 1050W（90–130 VAC），高电压 1100W（180–264 VAC）。230V 满载效率 94.89%，功率因数 0.9982。"
ENV = "符合 ASHRAE A3。维护间距前 40 英寸（88.9cm），后 42 英寸（106.7cm）。ENERGY STAR 认证原文写 coming soon。"
NET = "前端每节点 2 个 25GbE（SFP28）或 2 个 100GbE（QSFP28）。后端每节点 2 个 25GbE、2 个 100GbE，或 2 条 InfiniBand EDR。这些是可选项，未相加写入端口数。"

A310_FIELDS = [
    ("规格表", "文档", f"{DOC}。PowerScale A310，A300 的换代归档节点。"),
    ("规格表", "机箱", "4 个节点装在一个 4U 机箱。高 7 英寸（17.8cm），宽 17.6 英寸。导轨到 SSD 盖 35.8 英寸，含面板 37.6 英寸。已写入机架高度 4。"),
    ("规格表", "硬盘", "每机箱 60 块 3.5 英寸 HDD。容量列：2TB 为 120TB，4TB 为 240TB，8TB 为 480TB，12TB 为 720TB，16TB 为 960TB，20TB 为 1.2PB，24TB 为 1.4PB，32TB 为 1.9PB。已写入盘位上限 60。概述写最高 1.4PB，32TB 列是 1.9PB。"),
    ("规格表", "内存", "每节点 ECC 96GB，概述写 DDR5。已写入缓存上限。节点模板没有缓存条，内存不改变价格。"),
    ("规格表", "缓存盘", "每节点 1 或 2 块 SSD，容量 800GB、1.6TB、3.2TB 或 7.68TB，数量和容量由硬盘规格决定。脚注写部分版本默认只有一块 800GB，并且只支持 L3 缓存。两档都保留，未选一档改模板 SSD。"),
    ("规格表", "集群", "1 至 63 个机箱，4 至 252 个节点。集群容量 120TB 至 75.6PB。机柜高度列印成 4 至 252U，未当作单台高度。"),
    ("规格表", "操作系统", "OneFS 9.11 或更高。"),
    ("介质", "介质", "归档节点，硬盘加 SSD。已写入介质 Hybrid。2TB 至 16TB 为 FIPS 140-3。20TB 和 24TB 的 FIPS 140-3 仍在 CMVP pending。规格表支持未来 HAMR 盘，当前容量列不含 HAMR。"),
    ("接口", "网络", NET),
    ("功耗", "功耗", "每机箱 200–240V 最大 1531W，典型 1134W。单节点最大风量 69 CFM，整机箱 276 CFM。"),
    ("功耗", "电源", POWER),
    ("物理", "重量", "标题写 max weights per Chassis/node，A310 为 254.2 lb（原文 115..3 kg）。按这一行记录。"),
    ("软件", "系列属性", FAMILY),
    ("环境", "环境", ENV),
    ("核实", "计价字段", "60 个机箱盘位写入后，NL-SAS 主盘为标配 30、满配 60。模板 SSD 仍是 2/4 块 SAS。标准价 215800，满配价 321800。"),
]
A3100_FIELDS = [
    ("规格表", "文档", f"{DOC}。PowerScale A3100，A3000 的换代大容量归档节点。按 A310 同档补录。"),
    ("规格表", "机箱", "4 个节点装在一个 4U 机箱。高 7 英寸（17.8cm），宽 17.6 英寸。导轨到 SSD 盖 40.4 英寸，含面板 42.2 英寸。已写入机架高度 4。"),
    ("规格表", "硬盘", "每机箱 80 块 3.5 英寸 HDD。容量列：12TB 印成 960（未带单位），16TB 为 1.28PB，20TB 为 1.6PB，24TB 为 1.9PB，32TB 为 2.5PB。集群容量从 960TB 起。已写入盘位上限 80。概述写最高 1.9PB，32TB 列是 2.5PB。"),
    ("规格表", "内存", "每节点 ECC 96GB，与 A310 相同，概述写 DDR5。已写入缓存上限。节点模板没有缓存条，内存不改变价格。"),
    ("规格表", "缓存盘", "每节点 1 或 2 块 SSD，容量 800GB、3.2TB 或 7.68TB。脚注写部分版本默认只有一块 800GB，并且只支持 L3 缓存。两档都保留，未选一档改模板 SSD。"),
    ("规格表", "集群", "1 至 63 个机箱，4 至 252 个节点。集群容量 960TB 至 100.8PB。机柜高度列印成 4 至 252U，未当作单台高度。"),
    ("规格表", "操作系统", "OneFS 9.11 或更高。"),
    ("介质", "介质", "归档节点，硬盘加 SSD。已写入介质 Hybrid。2TB 至 16TB 为 FIPS 140-3。20TB 和 24TB 的 FIPS 140-3 仍在 CMVP pending。规格表支持未来 HAMR 盘。"),
    ("接口", "网络", NET),
    ("功耗", "功耗", "每机箱 200–240V 最大 1744W，典型 1303W。单节点最大风量 59.3 CFM，整机箱 237.2 CFM。"),
    ("功耗", "电源", POWER),
    ("物理", "重量", "标题写 max weights per Chassis/node，A3100 为 305 lb（138.3kg）。按这一行记录。"),
    ("软件", "系列属性", FAMILY),
    ("环境", "环境", ENV),
    ("核实", "计价字段", "80 个机箱盘位写入后，NL-SAS 主盘为标配 40、满配 80。模板 SSD 仍是 2/4 块 SAS。标准价 246800，满配价 383800。"),
]


def attach(db, device, fields, note):
    sp = DeviceSpecProduct(
        batch="戴尔原厂规格表_20261202", source="戴尔",
        product_code=device.standard_id, manufacturer=device.manufacturer, series=device.series, model=device.model,
        device_category="存储", collection_result="已提取", site="Dell",
        collect_date="2026-12-02", channel_type="原厂规格表", channel_note=note,
        pdf_filename="存储-戴尔易安信/Dell-PowerScale-Archive-H16072.pdf",
        remark="证据 data/device_specs/pdfs/存储-戴尔易安信/Dell-PowerScale-Archive-H16072.pdf。原件 pilot/h16072-ss-powerscale-archive-nodes-en-dl1lkvw-original.pdf。",
    )
    for i, (section, name, value) in enumerate(fields):
        sp.fields.append(DeviceSpecField(section=section, field_name=name, field_value=value, sort_order=i))
    sp.field_count = len(sp.fields)
    db.add(sp)
    db.flush()
    device.spec_product_id = sp.id
    device.spec_match_method = METHOD
    device.verify_status = STATUS
    device.controller_basis = BASIS
    return sp


def priced(db, device):
    after = load_storage_context(db).compute_device(device)
    hdd = next(x for x in after["bom_lines"] if x["pn"] == "STO-HDD-NLSAS8")
    ssd = next(x for x in after["bom_lines"] if "SSD" in x["pn"])
    return after, hdd, ssd


def run(apply=False):
    assert len(METHOD) <= 32 and len(STATUS) <= 64
    notes = {
        "A310": "H16072 归档节点规格表。A310 为 4U 机箱，60 块 HDD，每节点内存 96GB。",
        "A3100": "H16072 归档节点规格表。A3100 为 4U 机箱，80 块 HDD，每节点内存 96GB。",
    }
    for note in notes.values():
        assert len(note) <= 255
    audit = {"status": "preview", "source": DOC, "models": []}
    with SessionLocal() as db:
        a310 = db.query(StorageDevice).filter_by(standard_id="STO-03444").with_for_update().one()
        assert a310.model == "PowerScale A310" and a310.spec_product_id is None
        assert a310.template_id == "T-SDS-NODE" and a310.category_3 == "分布式存储"
        assert db.query(StorageDevice).filter_by(model="PowerScale A3100").count() == 0
        others = {x.id: dump(x) for x in db.query(StorageDevice).filter(StorageDevice.id != a310.id)}
        before = load_storage_context(db).compute_device(a310)
        assert (before["standard_price"], before["full_price"]) == (160000, 210200)
        a310.rack_units = 4
        a310.max_drives = 60
        a310.cache_gb = 96
        a310.media_type = "Hybrid"
        sp = attach(db, a310, A310_FIELDS, notes["A310"])
        after, hdd, ssd = priced(db, a310)
        assert (after["standard_price"], after["full_price"]) == (215800, 321800)
        assert (hdd["qty"], hdd["full_qty"]) == (30, 60)
        assert ssd["pn"] == "STO-SSD-SAS384" and (ssd["qty"], ssd["full_qty"]) == (2, 4)
        audit["models"].append({"standard_id": "STO-03444", "spec_id": sp.id, "after": [215800, 321800]})
        max_num = 0
        for (sid,) in db.query(StorageDevice.standard_id).all():
            m = re.match(r"^STO-(\d+)$", sid or "")
            if m:
                max_num = max(max_num, int(m.group(1)))
        max_seq = db.query(StorageDevice.seq_no).order_by(StorageDevice.seq_no.desc()).first()
        a3100 = StorageDevice(
            seq_no=(max_seq[0] if max_seq and max_seq[0] is not None else 0) + 1,
            standard_id=f"STO-{max_num + 1:05d}",
            manufacturer=a310.manufacturer,
            series=a310.series,
            model="PowerScale A3100",
            category_3=a310.category_3,
            storage_family=a310.storage_family,
            template_id=a310.template_id,
            original_price=None,
            classify_basis="归档分布式节点。A310 的大容量型，手册 H16072。",
            verify_status=STATUS,
            is_archived=False,
            rack_units=4,
            max_drives=80,
            cache_gb=96,
            media_type="Hybrid",
            spec_match_method=METHOD,
            controller_basis=BASIS,
        )
        db.add(a3100)
        db.flush()
        sp2 = attach(db, a3100, A3100_FIELDS, notes["A3100"])
        after2, hdd2, ssd2 = priced(db, a3100)
        assert (after2["standard_price"], after2["full_price"]) == (246800, 383800)
        assert (hdd2["qty"], hdd2["full_qty"]) == (40, 80)
        assert ssd2["pn"] == "STO-SSD-SAS384" and (ssd2["qty"], ssd2["full_qty"]) == (2, 4)
        assert not any(x["pn"] == "STO-CACHE-32G" for x in after2["bom_lines"])
        audit["models"].append({"standard_id": a3100.standard_id, "spec_id": sp2.id, "after": [246800, 383800]})
        assert all(dump(db.get(StorageDevice, k)) == v for k, v in others.items())
        path = ROOT / "docs/数据纠偏记录" / ("Dell_PowerScale_Archive_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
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
