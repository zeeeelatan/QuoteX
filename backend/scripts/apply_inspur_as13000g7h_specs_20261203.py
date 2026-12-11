"""按浪潮 AS13000G7-H（IDFS）页补页面点名、库中还没有的型号。

HS60 与 HN24 已挂这页，不改。页面没有单机 U、盘位、内存容量。
型号后缀不当成盘位数。3–10240 节点是集群规模，不写控制器数。
"""
import sys, json, re, argparse
from pathlib import Path
from datetime import datetime
sys.path.insert(0, str(Path(__file__).parent))
from rebuild_oracle_configs_20261129 import dump
from app.database import SessionLocal
from app.models.storage_pricing import StorageDevice
from app.models.device_spec import DeviceSpecProduct, DeviceSpecField
from app.storage_pricing.engine import load_storage_context

ROOT = Path(__file__).resolve().parents[2]
URL = "https://www.inspur.com/lcjtww/2526546/2526538/2526539/2025080610011376181/index.html"
METHOD = "原厂手册/型号精确匹配"
STATUS = "原厂手册已映射"
CLASSIFY = "AS13000G7-H 页把该型号与 HS60 列在同一张规格表。表内没有单机盘位，也没有写成 3 节点或 8 节点集群，按已有 HS60 的单节点模板建档。"
BASIS = "规格表写最大 10240 节点，功能特性写支持 3–10240 节点。这是集群规模，未写入控制器数。"
NOTE = "AS13000G7-H（IDFS）技术规格表点名。未给单机 U、盘位和内存容量。磁盘四种并存，未写入单一介质。"
REMARK = "HS60、HN24 已有同一页面的规格，本次只补 HS12、HS36、224。"
FIELDS = [
    ("规格表", "文档", "浪潮 AS13000G7-H（IDFS）。产品系列下的型号原文是 AS13000G7-HS12/HS36/HS60, AS13000G7-HN24, AS13000G7-224。"),
    ("规格表", "本型号", "页面没有把该型号单独写成机箱。没有 U 数、盘位数和内存容量。型号后缀未当成盘位数。"),
    ("规格表", "集群", "规格表写可横向扩展，最大 10240 节点，容量 EB 级。功能特性另写支持 3–10240 节点。未写入控制器数或盘位数。"),
    ("规格表", "冗余", "2～8 个副本。纠删码 K+M 与 K+M:B，K 为 2–32，M 为 1–4；K 大于等于 22 时 M 不能为 4，M 为 4 时 K 须小于等于 21。最大纠删比 32+2。同一系统可同时设置副本和纠删。"),
    ("硬件", "配置", "CPU 为 C86 架构多核处理器，没有颗数。内存只写 RDIMM、NVDIMM，没有容量。主机接口为 1/10/25/100Gb 以太网，没有端口数。"),
    ("介质", "磁盘", "NVMe SSD、SATA SSD、SATA HDD、SAS HDD 四种并列，未写入单一介质。"),
    ("软件", "协议", "块、文件、对象、大数据。访问协议包括 POSIX、NFS、CIFS/SMB、FTP、S3、HDFS、iSCSI、NVMe-oF、RoCE v2、XBD、CSI、Cinder。"),
    ("核实", "计价字段", "没有单一盘位数或介质。分布式单节点模板仍是 NL-SAS 标配 12、满配 24，另有 SAS SSD 标配 2、满配 4。标准价 147000，满配价 197200。"),
]
MODELS = ["AS13000G7-HS12", "AS13000G7-HS36", "AS13000G7-224"]


def attach(db, device):
    sp = DeviceSpecProduct(
        batch="浪潮原厂规格表_20261203", source="浪潮",
        product_code=device.standard_id, manufacturer=device.manufacturer, series=device.series, model=device.model,
        device_category="存储", collection_result="已提取", site="浪潮", page_url=URL,
        collect_date="2026-12-03", channel_type="原厂规格表", channel_note=NOTE, remark=REMARK,
    )
    for i, (section, name, value) in enumerate(FIELDS):
        text = value if name != "本型号" else f"{device.model}。" + value
        sp.fields.append(DeviceSpecField(section=section, field_name=name, field_value=text, sort_order=i))
    sp.field_count = len(sp.fields)
    db.add(sp)
    db.flush()
    device.spec_product_id = sp.id
    device.spec_match_method = METHOD
    device.verify_status = STATUS
    return sp


def run(apply=False):
    assert len(METHOD) <= 32 and len(STATUS) <= 64 and len(NOTE) <= 255
    audit = {"status": "preview", "source": "Inspur AS13000G7-H IDFS page", "models": []}
    with SessionLocal() as db:
        sibling = db.query(StorageDevice).filter_by(standard_id="STO-02209").one()
        assert sibling.model == "AS13000G7-HS60" and sibling.template_id == "T-SDS-NODE"
        assert db.query(StorageDevice).filter(StorageDevice.model.in_(MODELS)).count() == 0
        keep = {x.id: dump(x) for x in db.query(StorageDevice).all()}
        max_num = max(int(m.group(1)) for (sid,) in db.query(StorageDevice.standard_id).all() if (m := re.match(r"^STO-(\d+)$", sid or "")))
        next_seq = db.query(StorageDevice.seq_no).order_by(StorageDevice.seq_no.desc()).first()[0]
        for model in MODELS:
            max_num += 1
            next_seq += 1
            row = StorageDevice(
                seq_no=next_seq, standard_id=f"STO-{max_num:05d}",
                manufacturer=sibling.manufacturer, series=sibling.series, model=model,
                category_3="分布式存储", storage_family="分布式存储", template_id="T-SDS-NODE",
                original_price=None, classify_basis=CLASSIFY, verify_status=STATUS,
                is_archived=False, controller_basis=BASIS, spec_match_method=METHOD,
            )
            db.add(row)
            db.flush()
            sp = attach(db, row)
            got = load_storage_context(db).compute_device(row)
            hdd = next(x for x in got["bom_lines"] if x["pn"] == "STO-HDD-NLSAS8")
            ssd = next(x for x in got["bom_lines"] if x["pn"] == "STO-SSD-SAS384")
            assert (got["standard_price"], got["full_price"]) == (147000, 197200)
            assert (hdd["qty"], hdd["full_qty"]) == (12, 24)
            assert (ssd["qty"], ssd["full_qty"]) == (2, 4)
            assert row.rack_units is None and row.max_drives is None and row.cache_gb is None
            assert row.media_type is None and row.max_controllers is None and row.controller_count is None and row.port_count is None
            audit["models"].append({"standard_id": row.standard_id, "model": row.model, "spec_id": sp.id, "after": [147000, 197200]})
        assert all(dump(db.get(StorageDevice, k)) == v for k, v in keep.items())
        path = ROOT / "docs/数据纠偏记录" / ("Inspur_AS13000G7H_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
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
