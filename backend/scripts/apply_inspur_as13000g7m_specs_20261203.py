"""按浪潮 AS13000G7-M（IDFS）页补五个型号。

节点规格行写 2U12、2U24、4U36、4U60，对应 MS12、MS24、MS36、MS60。
MN24 只在型号原文里出现，规格行没有第五种形态，不写盘位。
10240 节点是集群规模。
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
URL = "https://www.inspur.com/lcjtww/2526546/2526538/2526539/2025080609582237436/index.html"
METHOD = "原厂手册/型号精确匹配"
STATUS = "原厂手册已映射"
BASIS = "规格表最大 10240 节点，功能特性写支持 3–10240 节点。这是集群规模，未写入控制器数。"
NOTE = "AS13000G7-M（IDFS）。MS 型号按节点规格行的 2U12、2U24、4U36、4U60 对应。MN24 未给单独形态。"
REMARK = "产品型号原文 AS13000G7-MS12/MS24/MS36/MS60, AS13000G7-MN24。"
COMMON = [
    ("规格表", "文档", "浪潮 AS13000G7-M（IDFS）。产品型号原文是 AS13000G7-MS12/MS24/MS36/MS60, AS13000G7-MN24。"),
    ("规格表", "集群", "规格表写可横向扩展，最大 10240 节点，容量 EB 级。功能特性另写支持 3–10240 节点。未写入控制器数或整集群盘位数。"),
    ("规格表", "冗余", "2～8 个副本。纠删码 K+M 与 K+M:B，K 为 2–32，M 为 1–4。页面印成 K 大于等于 22 时 M 不能为 4，M 为 4 时要求 N 小于等于 21。最大纠删比 32+2。"),
    ("硬件", "配置", "CPU 写 Intel 第四代、第五代处理器，没有颗数。内存只写 RDIMM、NVDIMM，没有容量。主机接口为 1/10/25/100/200/400Gb 以太网和 200/400Gb IB，没有端口数。"),
    ("介质", "磁盘", "NVMe SSD、SATA SSD、SATA HDD、SAS HDD 四种并列，未写入单一介质。"),
    ("软件", "协议", "规格表的存储服务是块、文件、对象、大数据。简介另写五种服务，多了视频存储。"),
]
MODELS = [
    dict(model="AS13000G7-MS12", rack=2, drives=12, after=(128400, 160000), disk=(6, 12),
         form="节点规格行的 2U12 对应该型号。"),
    dict(model="AS13000G7-MS24", rack=2, drives=24, after=(147000, 197200), disk=(12, 24),
         form="节点规格行的 2U24 对应该型号。"),
    dict(model="AS13000G7-MS36", rack=4, drives=36, after=(165600, 234400), disk=(18, 36),
         form="节点规格行的 4U36 对应该型号。"),
    dict(model="AS13000G7-MS60", rack=4, drives=60, after=(202800, 308800), disk=(30, 60),
         form="节点规格行的 4U60 对应该型号。"),
    dict(model="AS13000G7-MN24", rack=None, drives=None, after=(147000, 197200), disk=(12, 24),
         form="型号原文有 MN24。节点规格行只有四种形态，没有把 MN24 单独写成一种机箱，未写入高度和盘位。"),
]


def attach(db, device, form):
    sp = DeviceSpecProduct(
        batch="浪潮原厂规格表_20261203", source="浪潮",
        product_code=device.standard_id, manufacturer=device.manufacturer, series=device.series, model=device.model,
        device_category="存储", collection_result="已提取", site="浪潮", page_url=URL,
        collect_date="2026-12-03", channel_type="原厂规格表", channel_note=NOTE, remark=REMARK,
    )
    fields = COMMON + [("规格表", "本型号", f"{device.model}。{form}"), ("核实", "计价字段", "磁盘四种并列。分布式单节点模板的主数据盘按 NL-SAS 计价，小容量 SAS SSD 仍是标配 2、满配 4。")]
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
    assert len(METHOD) <= 32 and len(STATUS) <= 64 and len(NOTE) <= 255
    audit = {"status": "preview", "source": "Inspur AS13000G7-M IDFS page", "models": []}
    with SessionLocal() as db:
        sibling = db.query(StorageDevice).filter_by(standard_id="STO-02209").one()
        assert sibling.model == "AS13000G7-HS60" and sibling.max_drives is None
        names = [s["model"] for s in MODELS]
        assert db.query(StorageDevice).filter(StorageDevice.model.in_(names)).count() == 0
        keep = {x.id: dump(x) for x in db.query(StorageDevice).all()}
        max_num = max(int(m.group(1)) for (sid,) in db.query(StorageDevice.standard_id).all() if (m := re.match(r"^STO-(\d+)$", sid or "")))
        next_seq = db.query(StorageDevice.seq_no).order_by(StorageDevice.seq_no.desc()).first()[0]
        for spec in MODELS:
            max_num += 1
            next_seq += 1
            row = StorageDevice(
                seq_no=next_seq, standard_id=f"STO-{max_num:05d}",
                manufacturer=sibling.manufacturer, series=sibling.series, model=spec["model"],
                category_3="分布式存储", storage_family="分布式存储", template_id="T-SDS-NODE",
                original_price=None, verify_status=STATUS, is_archived=False,
                rack_units=spec["rack"], max_drives=spec["drives"], controller_basis=BASIS,
                classify_basis="AS13000G7-M 页把该型号列在同一张规格表。节点规格行给出四种机箱，按型号后缀对应；MN24 没有单独形态。按已有单节点模板建档。",
                spec_match_method=METHOD,
            )
            db.add(row)
            db.flush()
            sp = attach(db, row, spec["form"])
            got = load_storage_context(db).compute_device(row)
            hdd = next(x for x in got["bom_lines"] if x["pn"] == "STO-HDD-NLSAS8")
            ssd = next(x for x in got["bom_lines"] if x["pn"] == "STO-SSD-SAS384")
            assert (got["standard_price"], got["full_price"]) == spec["after"], (row.model, got["standard_price"], got["full_price"])
            assert (hdd["qty"], hdd["full_qty"]) == spec["disk"]
            assert (ssd["qty"], ssd["full_qty"]) == (2, 4)
            assert row.media_type is None and row.cache_gb is None and row.max_controllers is None
            audit["models"].append({"standard_id": row.standard_id, "model": row.model, "spec_id": sp.id, "after": list(spec["after"])})
        assert all(dump(db.get(StorageDevice, k)) == v for k, v in keep.items())
        path = ROOT / "docs/数据纠偏记录" / ("Inspur_AS13000G7M_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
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
