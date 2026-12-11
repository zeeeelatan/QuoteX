"""按 2018-08 浪潮全产品手册补天梭 M13，以及手册中能对上的无规格浪潮型号。

默认预览回滚，--apply 提交。概述和参数表冲突的容量、以及用加号另写的盘位，只记入规格，不改计价字段。
NF5280M7 不在这本 2018 年手册里，不处理。
"""
import sys, json, argparse
from pathlib import Path
from datetime import datetime
import pdfplumber
sys.path.insert(0, str(Path(__file__).parent))
from rebuild_oracle_configs_20261129 import dump, context
from app.database import SessionLocal
from app.models import server_pricing as m
from app.models.device_spec import DeviceSpecProduct, DeviceSpecField

ROOT = Path(__file__).resolve().parents[2]
PDF = ROOT / "data/device_specs/pdfs/主机-浪潮/inspur-full-catalog-201808-bj1808-210-280.pdf"
PDF_NAME = "主机-浪潮/inspur-full-catalog-201808-bj1808-210-280.pdf"
SECTION = "浪潮全产品手册（2018-08，BJ1808-210-280）"
METHOD = "原厂手册/型号精确匹配"
STATUS = "原厂产品手册已映射"
NOTE = "浪潮全产品手册 2018-08，文号 BJ1808-210-280。只录入该型号参数。与库内计价字段不一致的数量未改。"
CITE = "浪潮全产品手册（2018-08，BJ1808-210-280）"
KEEP = ("memory_slots", "max_drives", "cpu_tdp", "cpu_sockets", "template_id", "original_price",
        "generation", "machine_class", "tier", "rack_units", "node_slots", "chassis_family")
PRICES = {
    "INSP-H0373": 1006348, "INSP-H0376": 56015, "INSP-H0383": 59937, "INSP-H0384": 58054,
    "INSP-H0382": 58054, "INSP-H0381": 24407, "INSP-H0377": 56338, "INSP-H0379": 63903,
    "INSP-H0380": 61653, "INSP-H0378": 61653,
}

TARGETS = [
    {
        "sid": "INSP-H0373", "model": "天梭 M13", "basis": "本页至强与DDR4-2400未改SKL",
        "page": "印页01",
        "definition": "关键应用主机。参数表写最多 16 颗至强、内存最大 24TB DDR4-2400，概述另写高达 48TB。本地 8 盘。当前仍按库内 16 路模板计价。",
        "note": "参数表内存 24TB，概述 48TB，两处并存。本地 8 盘，扩展最多 48 盘。高度 528mm，库内 12U 未改。",
        "fields": [
            ("处理器", "参数表写最大 16 颗 Intel Xeon 系列处理器。未写具体代际。库内代际仍是 SKL，16 路未改。"),
            ("内存", "概述写高达 48TB。参数表写最大 24TB DDR4-2400。两处并存，未改库内 192 个内存槽。"),
            ("存储", "本地 8 块 2.5 寸硬盘。最大可扩展到 48 块硬盘。48 块未写入计价盘位，库内盘位仍是 8。"),
            ("扩展", "本地最大 8 个 PCIe 插槽，最大可扩展到 32 个 PCIe 插槽。"),
            ("电源与外形", "6 个 3000W 电源，N+N 冗余，N 为 2 或 3。尺寸 483mm 宽 × 528mm 高 × 919mm 深。库内 12U 未改。"),
        ],
    },
    {
        "sid": "INSP-H0376", "model": "NX5440M5", "basis": "本页Skylake与库内SKL一致",
        "page": "印页60",
        "definition": "I8020 的双路计算刀片。手册写 2 颗 Skylake Gold/Platinum、16 条 DDR4、3 块 2.5 寸盘。当前仍按库内刀片模板计价。",
        "note": "本手册列为 I8020 刀箱（8U 20 片）的双路刀片，并写可与四路刀片混插。库内家族仍是浪潮 I9000，未改。",
        "fields": [
            ("处理器", "2 颗 Intel Xeon Skylake Gold/Platinum。库内代际 SKL 未改。"),
            ("内存", "16 条 DDR4 ECC，支持四通道、高级内存纠错、内存镜像和内存热备。库内 16 槽未改。"),
            ("存储", "3 块 2.5 寸热插拔 SATA HDD/SSD，其中可支持 2 块 NVMe，另加 1 块 M.2 SATA/NVMe SSD。库内盘位 3 未改。RAID 0/1/5。"),
            ("扩展与网络", "1 个 PCIe 3.0 x16，支持 EDR/OPA Mezz。所在 I8020 机箱支持 100Gb/s EDR IB、100Gb/s Omni-Path、万兆和千兆交换，交换模块 1+1 冗余。"),
            ("机箱", "手册把该刀片放在 I8020 刀片机箱下。机箱为 8U 20 片计算节点，最大 8 组热插拔冗余电源，N+M 冗余，单模块 2200W。管理支持 IPMI 2.0 和 KVM over IP。"),
        ],
    },
    {
        "sid": "INSP-H0383", "model": "OB5161M4", "basis": "本页E5v4与库内HSW一致",
        "page": "印页24",
        "definition": "Open19 1U 全宽存储节点。手册写 2 颗 E5-2600 v4、16 条 DDR4、9 块 3.5 寸盘。当前仍按库内模板计价。",
        "note": "Open19 1U 全宽。手册最大功耗 135W，库内 TDP 145 未改。",
        "fields": [
            ("处理器", "2 颗 E5-2600 v4，最大功耗 135W。基于 Grantley。库内代际 HSW、TDP 145 未改。"),
            ("内存", "16 条 DDR4 DIMM。库内 16 槽未改。"),
            ("存储", "热插拔 9 块 3.5 寸 SAS/SATA。正文写 1U 空间提供 9 块大容量 SAS/SATA。库内盘位 9 未改。"),
            ("扩展与电源", "1 个 PCIe x8 网卡插槽，1 个 PCIe x8 SAS/RAID 子卡插槽。电源为 Open19 power shelf。"),
            ("外形", "参照 Open19 的 1U 全宽存储节点。尺寸 212mm 宽 × 41.5mm 高 × 907mm 深。整 cage 为 12U。"),
        ],
    },
    {
        "sid": "INSP-H0384", "model": "OB5162M5", "basis": "本页Skylake与库内SKL一致",
        "page": "印页25",
        "definition": "Open19 1U 半宽计算节点。手册写双路 Skylake、16 条 DDR4、4 块 2.5 寸盘。当前仍按库内模板计价。",
        "note": "正文写 1U 半宽。参数表未单列尺寸。库内 0.5U 未改。",
        "fields": [
            ("处理器", "双路 Skylake，支持 TDP 165W。基于 Purley。库内代际 SKL 未改。"),
            ("内存", "16 条 DDR4 DIMM。库内 16 槽未改。"),
            ("存储", "4 块 2.5 寸 SAS/SATA/NVMe SSD，另有 1 块 M.2。库内盘位 4 未改。"),
            ("扩展与电源", "1 个 FHHL x16 Gen3 PCIe，1 个 OCP 规格的 NIC Mezz Gen3 PCIe。电源为 Open19 power shelf。"),
            ("外形", "参照 Open19 的 1U 半宽计算节点。正文写 1U 可部署两个计算节点，整 cage 为 12U 24 节点。参数表未单列本节点尺寸。"),
        ],
    },
    {
        "sid": "INSP-H0382", "model": "ON5263M5", "basis": "本页至强可扩展未改SKL",
        "page": "印页23",
        "definition": "OCP Purley 计算节点。手册写 2 颗至强可扩展、16 条 DDR4-2666、前置 1 块 3.5 寸盘。当前仍按库内模板计价。",
        "note": "尺寸按毫米记载。手册未写 U 高，库内 1U 未改。",
        "fields": [
            ("处理器", "2 颗英特尔至强可扩展处理器，每颗最多 28 核。基于 Intel Purley，并通过 OCP-ACCEPTED。库内代际 SKL 未改。"),
            ("内存", "最多 16 条内存，最大速度 2666MT/s。库内 16 槽未改。"),
            ("存储", "前置 1 块 3.5 寸 SATA，中置 2 块 M.2。库内盘位 1 未改。"),
            ("扩展与电源", "最多 3 个 PCIe 扩展插槽，含 2 个标准插槽和 1 个 OCP 插槽。电源为机柜集中供电，整机柜采用 Bus bar。单个机柜最多 48 个节点。"),
            ("外形", "174.5mm 宽 × 91.1mm 高 × 731.4mm 深。手册未给出 U 高，库内 1U 未改。"),
        ],
    },
    {
        "sid": "INSP-H0381", "model": "SN3116M4S", "basis": "本页至强D1541未改EDGE",
        "page": "印页20",
        "definition": "InCloudRack 的 1U1N 节点。手册写 1 颗至强 D-1541、4 条 DDR4、最多 18 块 3.5 寸盘。当前仍按库内模板计价。",
        "note": "18 块 3.5 寸之外另写 2 块 NVMe 和 1 个 M.2，未写入计价盘位。",
        "fields": [
            ("处理器", "1 颗英特尔至强 D 系列 1541。库内代际 EDGE 未改。"),
            ("内存", "4 条 DDR4 DIMM。库内 4 槽未改。"),
            ("存储", "最多 18 块 3.5 寸 SATA/SAS，另加 2 块 NVMe SSD 和 1 个 SATA M.2。库内盘位 18 未改。"),
            ("扩展", "1 个 PCIe 3.0 x8，1 个 PHY/OCP 插槽。形态为 1U1N。"),
            ("机柜", "同页 InCloudRack 为 42U 机柜，最多 48 个节点，可组合 2/4/8 路、存储扩展和 PCIe 扩展节点。本节点按 1U1N 记载。"),
        ],
    },
    {
        "sid": "INSP-H0377", "model": "SN5150M4", "basis": "本页E5v4与库内HSW一致",
        "page": "印页18",
        "definition": "SR 整机柜的 1U2N 节点。手册写 2 颗 E5-2600 v4、16 条 DDR4、最多 2 块 2.5 寸盘。当前仍按库内模板计价。",
        "note": "手册形态为 1U2N。库内 0.5U 未改。",
        "fields": [
            ("处理器", "2 颗英特尔 E5-2600 v4。库内代际 HSW 未改。"),
            ("内存", "16 条 DDR4 DIMM。库内 16 槽未改。"),
            ("存储", "最多 2 块 2.5 寸 SATA/SAS/SSD。库内盘位 2 未改。"),
            ("扩展", "1 个 PCIe 3.0 x16，1 个网络子卡插槽，1 个 SAS/RAID 子卡插槽。形态为 1U2N。"),
            ("机柜", "同页 SR 整机柜型号 SR4200：宽 600mm、深 1200mm，含滚轮高 2100mm（可用 42U）。电源 N+N，220V 交流或 240V 直流，单电源 2000W 至 2500W。"),
        ],
    },
    {
        "sid": "INSP-H0379", "model": "SN5161M5", "basis": "本页至强可扩展未改SKL",
        "page": "印页19",
        "definition": "SR 整机柜的 1U1N 节点。手册写 2 颗至强可扩展、16 条 DDR4、最多 12 块硬盘并另加 SSD。当前仍按库内模板计价。",
        "note": "12 块之外另写 +4 块 SSD 和 +2 块内置盘，未写入计价盘位。",
        "fields": [
            ("处理器", "2 颗英特尔至强可扩展处理器。库内代际 SKL 未改。"),
            ("内存", "16 条 DDR4 DIMM。库内 16 槽未改。"),
            ("存储", "最多 12 块 3.5/2.5 寸 SATA/SAS/SSD，手册另写 +4 块 SSD 和 +2 块内置 2.5 寸 SATA/SAS。加号后的盘位未写入计价盘位，库内盘位仍是 12。"),
            ("扩展", "1 个 PCIe 3.0 x16，1 个 PHY/OCP 插槽，1 个 SAS/RAID 子卡插槽。形态为 1U1N。"),
        ],
    },
    {
        "sid": "INSP-H0380", "model": "SN5171M5", "basis": "本页至强可扩展未改SKL",
        "page": "印页20",
        "definition": "InCloudRack 的 1U1N 节点。手册写 2 颗至强可扩展、16 条 DDR4、最多 8 块硬盘。当前仍按库内模板计价。",
        "note": "手册形态为 1U1N。库内 8 盘未改。",
        "fields": [
            ("处理器", "2 颗英特尔至强可扩展处理器。库内代际 SKL 未改。"),
            ("内存", "16 条 DDR4 DIMM。库内 16 槽未改。"),
            ("存储", "最多 8 块 3.5/2.5 寸 SATA/SAS/SSD。库内盘位 8 未改。"),
            ("扩展", "1 个 PCIe 3.0 x16，1 个 PHY/OCP 插槽，3 个 PCIe 3.0 x8。形态为 1U1N。"),
        ],
    },
    {
        "sid": "INSP-H0378", "model": "SN6116M5", "basis": "本页至强可扩展未改SKL",
        "page": "印页19",
        "definition": "SR 整机柜的 1U1N 节点。手册写 2 颗至强可扩展、16 条 DDR4、最多 8 块硬盘。当前仍按库内模板计价。",
        "note": "手册形态为 1U1N。库内 8 盘未改。",
        "fields": [
            ("处理器", "2 颗英特尔至强可扩展处理器。库内代际 SKL 未改。"),
            ("内存", "16 条 DDR4 DIMM。库内 16 槽未改。"),
            ("存储", "最多 8 块 3.5/2.5 寸 SATA/SAS/NVMe。库内盘位 8 未改。"),
            ("扩展", "1 个 PCIe 3.0 x16，1 个 PHY/OCP 插槽。形态为 1U1N。"),
        ],
    },
]


def pages():
    with pdfplumber.open(PDF) as pdf:
        return [(p.extract_text() or "") for p in pdf.pages]


def run(apply=False):
    assert PDF.is_file()
    assert len(METHOD) <= 32 and len(STATUS) <= 64 and len(NOTE) <= 255
    text = "\n".join(pages())
    for needle in (
        "天梭M13", "48TB", "最大24T DDR4-2400", "本地8块2.5寸硬盘", "3000W",
        "NX5440M5", "OB5161M4", "OB5162M5", "ON5263M5", "SN3116M4S",
        "SN5150M4", "SN5161M5", "SN5171M5", "SN6116M5", "D系列1541",
    ):
        assert needle in text, needle
    assert "NF5280M7" not in text
    for item in TARGETS:
        assert len(item["basis"]) <= 32, item["basis"]
        assert "全高" not in item["note"]
    audit = {"status": "preview", "pdf": PDF_NAME, "models": [i["model"] for i in TARGETS]}
    with SessionLocal() as db:
        devices = []
        for item in TARGETS:
            d = db.query(m.ServerDevice).filter_by(standard_id=item["sid"]).with_for_update().one()
            assert d.model == item["model"] and d.spec_product_id is None
            devices.append(d)
        assert db.query(m.ServerDevice).filter_by(model="NF NF5280M7").count() == 0
        ctx = context(db)
        before = {d.standard_id: ctx.compute_device(d)["corrected_price"] for d in devices}
        kept = {d.standard_id: {k: getattr(d, k) for k in KEEP} for d in devices}
        touched = {d.id for d in devices}
        others = {x.id: dump(x) for x in db.query(m.ServerDevice).filter(~m.ServerDevice.id.in_(touched))}
        spec_ids = {}
        for item, d in zip(TARGETS, devices):
            sp = DeviceSpecProduct(
                batch="浪潮原厂手册_20261201", source="用户提供浪潮全产品手册 2018-08",
                product_code=d.standard_id, manufacturer=d.manufacturer, series=d.series, model=d.model,
                device_category="主机", collection_result="已提取", site="浪潮全产品手册",
                collect_date="2026-12-01", channel_type="原厂产品手册", channel_note=NOTE,
                pdf_filename=PDF_NAME, remark=item["page"],
            )
            for i, (name, value) in enumerate(item["fields"]):
                sp.fields.append(DeviceSpecField(section=SECTION, field_name=name, field_value=value, sort_order=i))
            sp.field_count = len(sp.fields)
            db.add(sp)
            db.flush()
            d.spec_product_id = sp.id
            d.spec_match_method = METHOD
            d.verify_status = STATUS
            d.generation_basis = item["basis"]
            d.source_url = f"{CITE}{item['page']}"
            d.official_definition = item["definition"]
            d.chassis_note = item["note"]
            d.correction_note = (d.correction_note or "") + f"；2026-12-01按全产品手册{item['page']}映射。未改模板、代际、内存槽、盘位和机架高度。"
            spec_ids[d.standard_id] = sp.id
        db.flush()
        after = {d.standard_id: ctx.compute_device(d)["corrected_price"] for d in devices}
        assert after == before == PRICES
        for d in devices:
            assert all(getattr(d, k) == v for k, v in kept[d.standard_id].items())
            assert "全高" not in (d.chassis_note or "")
        assert skipped.spec_product_id is None
        assert all(dump(db.get(m.ServerDevice, k)) == v for k, v in others.items())
        audit["after"] = {"prices": after, "specs": spec_ids}
        path = ROOT / "docs/数据纠偏记录" / ("Inspur_catalog201808_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
        path.write_text(json.dumps(audit, ensure_ascii=False, indent=2, default=str))
        if apply:
            db.commit()
            audit["status"] = "applied"
            path.write_text(json.dumps(audit, ensure_ascii=False, indent=2, default=str))
        else:
            db.rollback()
    print(json.dumps({"status": audit["status"], "models": len(TARGETS), "audit": str(path)}, ensure_ascii=False))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--apply", action="store_true")
    run(p.parse_args().apply)
