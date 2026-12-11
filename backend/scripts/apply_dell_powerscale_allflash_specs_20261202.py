"""按 Dell PowerScale 全闪节点规格表 H15963 录入 F210、F710、F910。

三台都已在库中。每节点盘数写入盘位，单一内存写入缓存，NVMe 写入介质。
集群 3 至 252 节点不写入控制器数。集群机柜 U 数列与节点数相同，不作为单台高度。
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
DOC = "Dell PowerScale All-Flash Specification Sheet H15963.26"
METHOD = "原厂手册/型号精确匹配"
STATUS = "原厂手册已映射"
BASIS = "规格按单节点。集群最少 3 个节点、最多 252 个节点，未写入控制器数。"
FAMILY = "产品属性适用于本系列：单卷单命名空间，FlexProtect 支持 N+1 至 N+4 和镜像，协议含 NFS、SMB、HTTP、FTP、NDMP、HDFS、S3。SmartDedupe 与在线压缩。集群最少 3 个 PowerScale 节点，Isilon 为 4 个。单集群原文最高 737PB 原始容量，对应 F910 的集群上限。"
ENV = "工作温度 10°C 至 35°C，无阳光直射。符合 ASHRAE A3。电源为 Platinum，50/60 Hz。F210、F710、F910 节点均为 ENERGY STAR。"
CLEAR = "维护间距前 40 英寸（88.9cm），后 42 英寸（106.7cm）。"

MODELS = [
    {
        "sid": "STO-03440", "model": "PowerScale F210",
        "before": (160000, 210200), "after": (131000, 152200),
        "rack_units": 1, "max_drives": 4, "cache_gb": 128,
        "hdd": (2, 4),
        "note": "H15963 全闪节点规格表。F210 为 1U，每节点 4 块 SSD，内存 128GB。",
        "fields": [
            ("规格表", "文档", f"{DOC}。型号 PowerScale F210，章节为 All-NVMe Specifications。"),
            ("规格表", "形态", "概述写 1U。高度 42.8mm（1.68 英寸），宽 482mm，含面板深 822.88mm。重量 44.8 lb（20.3kg）。已写入机架高度 1。"),
            ("规格表", "盘位", "规格表为每节点 4 块 2.5 英寸 SSD。概述写 up to 4 块 NVMe SSD。各容量列都按 4 盘，已写入盘位上限 4。"),
            ("规格表", "内存", "每节点 ECC 128GB。已写入缓存上限。本模板没有缓存条部件，内存不改变价格。"),
            ("规格表", "容量", "规格表原始容量 7.7/15/31/61TB，对应 1.92/3.84/7.68/15.36TB SSD。概述写 8TB 至 61TB，并写有 15TB QLC 选项。规格表未标明哪一档是 QLC。"),
            ("规格表", "集群", "3 至 252 节点。原始容量 23TB 至 15PB。机柜 U 数列也印成 3 至 252，与节点数相同，未当作单台高度。"),
            ("规格表", "操作系统", "操作系统单元格印的是 Yes (requires OneFS 9.7)，与 SED 行文字相同。按原文保留。"),
            ("介质", "硬盘", "章节标题为 All-NVMe，概述写 4 块 NVMe 全闪 SSD。已写入介质 NVMe。SED 需要 OneFS 9.7，并列出 FIPS 140-2 选项。"),
            ("接口", "网络", "前端可选双口 25Gb（10G 或 25G，SFP+/SFP28）或双口 100Gb（40G 或 100G）。基础网络可选双口 25Gb、双口 100Gb 或双口 200Gb InfiniBand HDR。这些是可选项，未相加写入端口数。"),
            ("功耗", "功耗", "200–240V 下每节点最大 286W（25°C）、309W（35°C）。散热 975 BTU/hr（25°C）、1054 BTU/hr（35°C）。"),
            ("功耗", "电源", "与 F710 共用一列：100–240V。F210 电流为 9.2A–4.7A。"),
            ("软件", "系列属性", FAMILY),
            ("环境", "环境", ENV + CLEAR),
            ("核实", "计价字段", "4 槽写入后，节点模板的主盘 NL-SAS 变为标配 2、满配 4。模板里的 2/4 块 SSD 改为 NVMe。标准价 131000，满配价 152200。"),
        ],
    },
    {
        "sid": "STO-03441", "model": "PowerScale F710",
        "before": (160000, 210200), "after": (140200, 170800),
        "rack_units": 1, "max_drives": 10, "cache_gb": 512,
        "hdd": (5, 10),
        "note": "H15963 全闪节点规格表。F710 为 1U，每节点 10 块 NVMe SSD，内存 512GB。",
        "fields": [
            ("规格表", "文档", f"{DOC}。型号 PowerScale F710。概述写基于 PowerEdge R660。"),
            ("规格表", "形态", "概述写 1U。高度 42.8mm（1.68 英寸），宽 482mm，含面板深 822.88mm。重量 49.6 lb（22.5kg）。已写入机架高度 1。"),
            ("规格表", "盘位", "规格表为每节点 10 块 2.5 英寸 NVMe SSD。概述写 up to 10。各容量列都按 10 盘，已写入盘位上限 10。"),
            ("规格表", "内存", "每节点 ECC 512GB。已写入缓存上限。本模板没有缓存条部件，内存不改变价格。"),
            ("规格表", "容量", "原始容量 38TB、77TB、154TB、307TB、614TB、1.2PB，对应 3.84/7.68/15.36/30.72/61.4/122TB SSD。"),
            ("规格表", "集群", "3 至 252 节点。原始容量 115TB 至 307PB。机柜 U 数列印成 3 至 252，未当作单台高度。"),
            ("规格表", "认证", "概述写这是首个通过 NVIDIA DGX SuperPOD 认证的以太网存储设备。只记在 F710。"),
            ("规格表", "操作系统", "操作系统单元格印的是 Yes (requires OneFS 9.7)，与 SED 行文字相同。按原文保留。61TB 的 ISE 需要 9.10 或更高，SED 需要 9.11 或更高。122TB 需要 OneFS 9.11.0.0。400Gb 网卡需要 OneFS 9.14。"),
            ("介质", "硬盘", "规格表写 NVMe SSD。已写入介质 NVMe。SED 需要 OneFS 9.7。"),
            ("接口", "网络", "前端可选双口 25Gb、双口 100Gb、双口 200Gb 以太网、双口 400Gb 以太网或双口 200Gb InfiniBand HDR。基础网络可选双口 100Gb、双口 200Gb 以太网、双口 400Gb 以太网或双口 200Gb InfiniBand HDR。未相加写入端口数。"),
            ("功耗", "功耗", "200–240V 下每节点最大 769W（25°C）、887W（35°C）。散热 2622 BTU/hr（25°C）、3025 BTU/hr（35°C）。"),
            ("功耗", "电源", "与 F210 共用一列：100–240V。F710 电流为 12A–8A。"),
            ("软件", "系列属性", FAMILY),
            ("环境", "环境", ENV + CLEAR),
            ("核实", "计价字段", "10 槽写入后，节点模板的主盘 NL-SAS 变为标配 5、满配 10。模板里的 2/4 块 SSD 改为 NVMe。标准价 140200，满配价 170800。"),
        ],
    },
    {
        "sid": "STO-03442", "model": "PowerScale F910",
        "before": (160000, 210200), "after": (162000, 214200),
        "rack_units": 2, "max_drives": 24, "cache_gb": 512,
        "hdd": (12, 24),
        "note": "H15963 全闪节点规格表。F910 为 2U，每节点 24 块 NVMe SSD，内存 512GB。",
        "fields": [
            ("规格表", "文档", f"{DOC}。型号 PowerScale F910。"),
            ("规格表", "形态", "概述写高密度 2U。高度 86.8mm（3.41 英寸），宽 482mm，含面板深 772.13mm。重量 72.2 lb（32.75kg）。已写入机架高度 2。"),
            ("规格表", "盘位", "规格表为每节点 24 块 2.5 英寸 NVMe SSD。已写入盘位上限 24。"),
            ("规格表", "内存", "每节点 ECC 512GB。已写入缓存上限。本模板没有缓存条部件，内存不改变价格。"),
            ("规格表", "容量", "单节点原始容量 92TB、184TB、368TB、736.8TB、1.4PB、2.9PB，对应 3.84/7.68/15.36/30.7/61.4/122TB SSD。"),
            ("规格表", "集群", "3 至 252 节点。原始容量 276TB 至 737PB。机柜 U 数列印成 3 至 252，未乘以 2U，也未当作单台高度。"),
            ("规格表", "操作系统", "PowerScale OneFS 9.8 或更高。SED 需要 OneFS 9.8。61TB 的 ISE 需要 9.10 或更高，SED 需要 9.11 或更高。122TB 需要 OneFS 9.11.0.0。400Gb 网卡需要 OneFS 9.13。"),
            ("介质", "硬盘", "规格表写 NVMe SSD，章节为 All-NVMe。已写入介质 NVMe。"),
            ("接口", "网络", "前端可选双口 25Gb、双口 100Gb、双口 200Gb 以太网、双口 400Gb 以太网或双口 200Gb InfiniBand HDR。基础网络可选双口 100Gb、双口 200Gb 以太网、双口 400Gb 以太网或双口 200Gb InfiniBand HDR。未相加写入端口数。"),
            ("功耗", "功耗", "200–240V 下最大 877W（25°C）、913W（35°C）。散热 2992 BTU/hr（25°C）、3115 BTU/hr（35°C）。"),
            ("功耗", "电源", "100–240V，电流 12A–8A。"),
            ("软件", "系列属性", FAMILY),
            ("环境", "环境", ENV + CLEAR),
            ("核实", "计价字段", "24 槽与模板主盘满配相同，NL-SAS 仍是标配 12、满配 24。模板里的 2/4 块 SSD 改为 NVMe。标准价 162000，满配价 214200。"),
        ],
    },
]


def run(apply=False):
    assert len(METHOD) <= 32 and len(STATUS) <= 64 and len(BASIS) <= 500
    for spec in MODELS:
        assert len(spec["note"]) <= 255, (spec["model"], len(spec["note"]))
    audit = {"status": "preview", "source": DOC, "models": []}
    with SessionLocal() as db:
        targets = []
        for spec in MODELS:
            d = db.query(StorageDevice).filter_by(standard_id=spec["sid"]).with_for_update().one()
            assert d.model == spec["model"] and d.spec_product_id is None
            assert d.template_id == "T-SDS-NODE"
            targets.append(d)
        ids = {d.id for d in targets}
        others = {x.id: dump(x) for x in db.query(StorageDevice).filter(~StorageDevice.id.in_(ids))}
        for d, spec in zip(targets, MODELS):
            before = load_storage_context(db).compute_device(d)
            assert (before["standard_price"], before["full_price"]) == spec["before"]
            sp = DeviceSpecProduct(
                batch="戴尔原厂规格表_20261202", source="戴尔",
                product_code=d.standard_id, manufacturer=d.manufacturer, series=d.series, model=d.model,
                device_category="存储", collection_result="已提取", site="Dell",
                collect_date="2026-12-02", channel_type="原厂规格表", channel_note=spec["note"],
                pdf_filename="存储-戴尔易安信/Dell-PowerScale-All-Flash-H15963.pdf",
                remark="证据 data/device_specs/pdfs/存储-戴尔易安信/Dell-PowerScale-All-Flash-H15963.pdf。原件 pilot/h15963-ss-powerscale-all-flash-nodes-en-dl1m3kd-original.pdf。",
            )
            for i, (section, name, value) in enumerate(spec["fields"]):
                sp.fields.append(DeviceSpecField(section=section, field_name=name, field_value=value, sort_order=i))
            sp.field_count = len(sp.fields)
            db.add(sp)
            db.flush()
            d.spec_product_id = sp.id
            d.spec_match_method = METHOD
            d.verify_status = STATUS
            d.rack_units = spec["rack_units"]
            d.max_drives = spec["max_drives"]
            d.cache_gb = spec["cache_gb"]
            d.media_type = "NVMe"
            d.controller_basis = BASIS
            db.flush()
            after = load_storage_context(db).compute_device(d)
            hdd = next(x for x in after["bom_lines"] if x["pn"] == "STO-HDD-NLSAS8")
            ssd = next(x for x in after["bom_lines"] if "SSD" in x["pn"])
            assert (after["standard_price"], after["full_price"]) == spec["after"]
            assert (hdd["qty"], hdd["full_qty"]) == spec["hdd"]
            assert ssd["pn"] == "STO-SSD-NVME384" and ssd["qty"] == 2 and ssd["full_qty"] == 4
            assert not any(x["pn"] == "STO-CACHE-32G" for x in after["bom_lines"])
            audit["models"].append({
                "standard_id": spec["sid"], "spec_id": sp.id, "field_count": sp.field_count,
                "before": list(spec["before"]), "after": list(spec["after"]),
                "max_drives": spec["max_drives"], "cache_gb": spec["cache_gb"],
            })
        assert all(dump(db.get(StorageDevice, k)) == v for k, v in others.items())
        path = ROOT / "docs/数据纠偏记录" / ("Dell_PowerScale_AllFlash_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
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
