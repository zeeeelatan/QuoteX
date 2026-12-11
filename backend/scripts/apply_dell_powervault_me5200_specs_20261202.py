"""按 Dell PowerVault ME5200 规格表录入 ME5212、ME5224、ME5284，并补录扩展柜。

本机盘位写入盘位上限。加扩展后的 264、276、336 不写入。
首页写每控制器 16GB，规格表写 24GB，两档都保留，不写入单一缓存。
ME5284 原模板 T-HYB-MC 没有配置清单，改用上一代 5U84 的 T-HYB-M-CAP。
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
DOC = "PowerVault ME5200 Series Specification Sheet"
METHOD = "原厂手册/型号精确匹配"
STATUS = "原厂手册已映射"
PDF = "存储-戴尔易安信/Dell-PowerVault-ME5200-spec-sheet.pdf"
REMARK = "证据 data/device_specs/pdfs/存储-戴尔易安信/Dell-PowerVault-ME5200-spec-sheet.pdf。原件 pilot/powervault-me52xx-spec-sheet-en-dl1m58r-original.pdf。"
MEDIA = "同一系统可混用 SAS、NL-SAS 和 SSD。NLSAS 7.2K 3.5 英寸：4/8/12/16/20/24TB，含 8TB 和 16TB FIPS。SAS 10K 2.5 英寸：1.2TB、2.4TB，含 2.4TB FIPS。SSD：1.6TB MU、1.92TB RI、3.84TB RI、3.2TB FIPS MU、7.68TB RI。阵列可以是全闪、混闪或纯硬盘，未选一种写入介质。"
MEM = "首页写每个控制器 16GB。规格表写每个控制器 24GB，双控合计 48GB。两档都保留，未写入单一缓存上限。"
SOFT = "RAID 1、5、6、10 或 ADAPT，可在一台里混用。精简配置默认开启。每台最多 1024 个快照。支持 FC 或 iSCSI 异步复制，ME50XX 与 ME52XX 之间可以互为复制端。SED 支持 FIPS 140-3 Level 2，AES-256 FDE。"
HOST = "Windows Server 2025 和 2022（含 Hyper-V）、RHEL 9.5 和 8.10、SLES 15 SP6、SLES 12 SP8、VMware 9.0 和 8.0 U3。"
ENV = "工作温度 5°C 至 35°C，海拔 900m 以上每 300m 降 1°C。非工作温度 -40°C 至 70°C。工作湿度 8% 至 85%，非凝露。"

BASES = [
    {
        "sid": "STO-03445", "model": "ME5212",
        "before": (86000, 99600), "after": (81400, 99600),
        "rack_units": 2, "max_drives": 12, "template": "T-HYB-E",
        "disk": ("STO-HDD-SAS24", 6, 12), "cache": (2, 4),
        "note": "ME5200 规格表。ME5212 为 2U、12 个 3.5 英寸盘位。16GB 与 24GB 两档内存都保留。",
        "basis": "2U 支持单控或双控。规格表同时写每个机箱 2 个热插拔双主动控制器。最大控制器数记为 2，未覆盖模板标配。",
        "fields": [
            ("规格表", "文档", f"{DOC}。基础阵列 ME5212。"),
            ("规格表", "机箱", "2U，12 个 3.5 英寸盘位，可用 2.5 英寸托架。高 8.79cm，宽 48.30cm。深度原文印成 61.87mm（24.36 英寸）。已写入机架高度 2 和盘位上限 12。"),
            ("规格表", "盘数范围", "最少 2 盘，加扩展最多 264 盘。264 含扩展柜，未写入本机盘位。"),
            ("规格表", "容量", "配 9 个 ME512 最高 2.64PB，配 9 个 ME524 最高 1.92PB，配 3 个 ME584 最高 5.80PB。系列概述另写最高 8PB。"),
            ("规格表", "内存", MEM),
            ("规格表", "控制器", "Intel Xeon。2U 支持单控或双控。规格表另写每个机箱 2 个热插拔双主动控制器。"),
            ("规格表", "扩展", "ME512 和 ME524 只能接在 ME5212 或 ME5224 后面。ME584 可以接在任一 ME5 基础阵列后面。2U 基础阵列最多 9 个 2U 扩展柜，或 3 个 5U 扩展柜。"),
            ("介质", "介质", MEDIA),
            ("接口", "主机端口", "主机接口为 FC、iSCSI 或 SAS，三者是可选项。32Gb FC 最多 8 口，可协商到 16Gb。25Gb iSCSI 最多 8 个 SFP+ 或 SFP28。10Gb iSCSI 最多 8 个 BaseT，只协商到 1Gb。12Gb SAS 最多 8 口。管理口每台 2 个 1Gb Base-T。未写入交换机端口数。"),
            ("接口", "扩展口", "每台 2 个 12Gb SAS 宽端口，每个控制器 1 个。后端协议 12Gb SAS。"),
            ("功耗", "功耗", "580W，另有 764W DC。散热 1980 BTU。基础阵列电源小节没有电压和电流。"),
            ("物理", "重量", "满配 32.00kg（71.00 lb）。空机不含硬盘 4.80kg（10.56 lb）。"),
            ("软件", "功能", SOFT),
            ("软件", "主机", HOST),
            ("环境", "环境", ENV),
            ("性能", "吞吐", "系列概述写读 12GB/s、写 10GB/s。这是 ME5 系列数字，不是单独测得的 ME5212。"),
            ("核实", "计价字段", "12 个本机盘位写入后，SAS 硬盘标配 6、满配 12。缓存仍按模板 2/4 条。标准价 81400，满配价 99600。"),
        ],
    },
    {
        "sid": "STO-03446", "model": "ME5224",
        "before": (86000, 99600), "after": (95000, 126600),
        "rack_units": 2, "max_drives": 24, "template": "T-HYB-E",
        "disk": ("STO-HDD-SAS24", 12, 24), "cache": (2, 4),
        "note": "ME5200 规格表。ME5224 为 2U、24 个 2.5 英寸盘位。16GB 与 24GB 两档内存都保留。",
        "basis": "2U 支持单控或双控。规格表同时写每个机箱 2 个热插拔双主动控制器。最大控制器数记为 2，未覆盖模板标配。",
        "fields": [
            ("规格表", "文档", f"{DOC}。基础阵列 ME5224。"),
            ("规格表", "机箱", "2U，24 个 2.5 英寸盘位。高 8.79cm，宽 48.30cm。深度原文印成 54.78mm（21.56 英寸）。已写入机架高度 2 和盘位上限 24。"),
            ("规格表", "盘数范围", "最少 2 盘，加扩展最多 276 盘。276 含扩展柜，未写入本机盘位。"),
            ("规格表", "容量", "配 9 个 ME512 最高 2.56PB，配 9 个 ME524 最高 1.83PB，配 3 个 ME584 最高 5.72PB。"),
            ("规格表", "内存", MEM),
            ("规格表", "控制器", "Intel Xeon。2U 支持单控或双控。规格表另写每个机箱 2 个热插拔双主动控制器。"),
            ("规格表", "扩展", "ME512 和 ME524 只能接在 ME5212 或 ME5224 后面。ME584 可以接在任一 ME5 基础阵列后面。2U 基础阵列最多 9 个 2U 扩展柜，或 3 个 5U 扩展柜。"),
            ("介质", "介质", MEDIA),
            ("接口", "主机端口", "主机接口为 FC、iSCSI 或 SAS。32Gb FC、25Gb iSCSI、10Gb iSCSI、12Gb SAS 都是每台最多 8 口。管理口每台 2 个 1Gb Base-T。未写入交换机端口数。"),
            ("接口", "扩展口", "每台 2 个 12Gb SAS 宽端口，每个控制器 1 个。"),
            ("功耗", "功耗", "580W，另有 764W DC。散热 1980 BTU。"),
            ("物理", "重量", "满配 30.00kg（66.00 lb）。空机不含硬盘 4.80kg（10.56 lb）。"),
            ("软件", "功能", SOFT),
            ("软件", "主机", HOST),
            ("环境", "环境", ENV),
            ("核实", "计价字段", "24 个本机盘位写入后，SAS 硬盘标配 12、满配 24。标准价 95000，满配价 126600。"),
        ],
    },
    {
        "sid": "STO-03447", "model": "ME5284",
        "before": (None, None), "after": (346600, 486200),
        "rack_units": 5, "max_drives": 84, "template": "T-HYB-M-CAP",
        "change_template": True,
        "disk": ("STO-HDD-NLSAS8", 42, 84), "cache": (4, 8),
        "note": "ME5200 规格表。ME5284 为 5U、84 个 3.5 英寸盘位。模板改为上一代 5U84 的 T-HYB-M-CAP。",
        "basis": "5U 只支持双控。规格表写每个机箱 2 个热插拔双主动控制器。最大控制器数记为 2。",
        "fields": [
            ("规格表", "文档", f"{DOC}。基础阵列 ME5284。原模板 T-HYB-MC 没有配置清单，改用 ME5084 同档的 T-HYB-M-CAP。"),
            ("规格表", "机箱", "5U，84 个 3.5 英寸盘位，可用 2.5 英寸托架。高 22.23cm，宽 48.30cm，深 981mm（38.62 英寸）。已写入机架高度 5 和盘位上限 84。"),
            ("规格表", "盘数范围", "最少 28 盘，加扩展最多 336 盘。336 含扩展柜，未写入本机盘位。"),
            ("规格表", "容量", "配 3 个 ME584 最高 7.39PB，配 2 个 ME584 最高 5.54PB。"),
            ("规格表", "内存", MEM),
            ("规格表", "控制器", "Intel Xeon。5U 只支持双控，每个机箱 2 个热插拔双主动控制器。"),
            ("规格表", "扩展", "5U 基础阵列最多 3 个 5U 扩展柜。ME584 可以接在任一 ME5 基础阵列后面。"),
            ("介质", "介质", MEDIA),
            ("接口", "主机端口", "主机接口为 FC、iSCSI 或 SAS。32Gb FC、25Gb iSCSI、10Gb iSCSI、12Gb SAS 都是每台最多 8 口。管理口每台 2 个 1Gb Base-T。"),
            ("接口", "扩展口", "每台 2 个 12Gb SAS 宽端口，每个控制器 1 个。"),
            ("功耗", "功耗", "2200W。散热 7507 BTU。基础阵列电源小节没有电压和电流。"),
            ("物理", "重量", "满配 135.00kg（298.00 lb）。空机不含硬盘 64.00kg（141.00 lb）。"),
            ("软件", "功能", SOFT),
            ("软件", "主机", HOST),
            ("环境", "环境", ENV),
            ("核实", "计价字段", "84 个本机盘位写入后，NL-SAS 硬盘标配 42、满配 84。缓存按该模板 4/8 条。标准价 346600，满配价 486200。"),
        ],
    },
]
SHELVES = [
    {
        "model": "ME512", "template": "T-JBOD-12", "rack_units": 2, "max_drives": 12,
        "after": (35800, 54400), "disk": ("STO-HDD-NLSAS8", 6, 12),
        "note": "ME5200 规格表。ME512 为 2U12 扩展柜，只接 ME5212 或 ME5224。",
        "basis": "扩展柜，没有控制器。只接 ME5212 或 ME5224。",
        "classify": "ME5 2U12 扩展柜。只接 ME5212 或 ME5224，手册 ME5200。",
        "fields": [
            ("规格表", "文档", f"{DOC}。扩展柜 ME512。按 ME412 同档 T-JBOD-12 补录。"),
            ("规格表", "机箱", "2U，12 个 3.5 英寸盘位，12Gb SAS。高 8.79cm，宽 48.30cm，深 60.29cm。已写入机架高度 2 和盘位上限 12。"),
            ("规格表", "连接", "只能接在 ME5212 或 ME5224 后面。"),
            ("功耗", "电源", "580W，散热 1980 BTU。100–240 VAC，7.6–3.0A，乘以 2。频率 50/60 Hz。"),
            ("物理", "重量", "满配 28.00kg（62.00 lb）。空机不含硬盘 4.80kg（10.56 lb）。"),
            ("核实", "计价字段", "12 槽按标配 6、满配 12 块 NL-SAS。标准价 35800，满配价 54400。"),
        ],
    },
    {
        "model": "ME524", "template": "T-JBOD-24", "rack_units": 2, "max_drives": 24,
        "after": (50000, 77000), "disk": ("STO-HDD-SAS24", 12, 24),
        "note": "ME5200 规格表。ME524 为 2U24 扩展柜，只接 ME5212 或 ME5224。",
        "basis": "扩展柜，没有控制器。只接 ME5212 或 ME5224。",
        "classify": "ME5 2U24 扩展柜。只接 ME5212 或 ME5224，手册 ME5200。",
        "fields": [
            ("规格表", "文档", f"{DOC}。扩展柜 ME524。按 2U24 扩展柜模板 T-JBOD-24 补录。"),
            ("规格表", "机箱", "2U，24 个 2.5 英寸盘位，12Gb SAS。高 8.79cm，宽 48.30cm，深 60.29cm。已写入机架高度 2 和盘位上限 24。"),
            ("规格表", "连接", "只能接在 ME5212 或 ME5224 后面。"),
            ("功耗", "电源", "580W，散热 1980 BTU。100–240 VAC，7.6–3.0A，乘以 2。频率 50/60 Hz。"),
            ("物理", "重量", "满配 25.00kg（55.00 lb）。空机不含硬盘 4.80kg（10.56 lb）。"),
            ("核实", "计价字段", "24 槽按标配 12、满配 24 块 SAS。标准价 50000，满配价 77000。"),
        ],
    },
    {
        "model": "ME584", "template": "T-JBOD-60", "rack_units": 5, "max_drives": 84,
        "after": (185400, 315600), "disk": ("STO-HDD-NLSAS8", 42, 84),
        "note": "ME5200 规格表。ME584 为 5U84 扩展柜，可接任一 ME5 基础阵列。",
        "basis": "扩展柜，没有控制器。可接在任一 ME5 基础阵列后面。",
        "classify": "ME5 5U84 扩展柜。可接任一 ME5 基础阵列，手册 ME5200。",
        "fields": [
            ("规格表", "文档", f"{DOC}。扩展柜 ME584。按 ME484 同档 T-JBOD-60 补录，盘位按 84 写入。"),
            ("规格表", "机箱", "5U，84 个 3.5 英寸盘位，12Gb SAS。高 22.23cm，宽 48.30cm，深 97.47cm。已写入机架高度 5 和盘位上限 84。"),
            ("规格表", "连接", "可以接在 ME5212、ME5224 或 ME5284 后面。2U 基础阵列最多 3 个 5U 扩展柜，5U 基础阵列也最多 3 个。"),
            ("功耗", "电源", "2200W，散热 7507 BTU。200–240 VAC，11.07–9.23A，乘以 2。频率 50/60 Hz。"),
            ("物理", "重量", "满配 130.00kg（287.00 lb）。空机不含硬盘 64.00kg（141.00 lb）。"),
            ("核实", "计价字段", "84 槽按标配 42、满配 84 块 NL-SAS。标准价 185400，满配价 315600。"),
        ],
    },
]


def attach(db, device, fields, note):
    sp = DeviceSpecProduct(
        batch="戴尔原厂规格表_20261202", source="戴尔",
        product_code=device.standard_id, manufacturer=device.manufacturer, series=device.series, model=device.model,
        device_category="存储", collection_result="已提取", site="Dell",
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


def priced_disk(db, device):
    after = load_storage_context(db).compute_device(device)
    disk = next(x for x in after["bom_lines"] if x["pn"] == device._expect_disk[0])
    return after, disk


def run(apply=False):
    assert len(METHOD) <= 32 and len(STATUS) <= 64
    for spec in BASES + SHELVES:
        assert len(spec["note"]) <= 255, (spec["model"], len(spec["note"]))
        assert len(spec["basis"]) <= 500
    audit = {"status": "preview", "source": DOC, "models": []}
    with SessionLocal() as db:
        bases = []
        for spec in BASES:
            d = db.query(StorageDevice).filter_by(standard_id=spec["sid"]).with_for_update().one()
            assert d.model == spec["model"] and d.spec_product_id is None
            if spec.get("change_template"):
                assert d.template_id == "T-HYB-MC"
            else:
                assert d.template_id == spec["template"]
            bases.append(d)
        for spec in SHELVES:
            assert db.query(StorageDevice).filter_by(model=spec["model"]).count() == 0
        ids = {d.id for d in bases}
        others = {x.id: dump(x) for x in db.query(StorageDevice).filter(~StorageDevice.id.in_(ids))}
        for d, spec in zip(bases, BASES):
            before = load_storage_context(db).compute_device(d)
            assert (before["standard_price"], before["full_price"]) == spec["before"]
            if spec.get("change_template"):
                d.template_id = spec["template"]
            d.rack_units = spec["rack_units"]
            d.max_drives = spec["max_drives"]
            d.max_controllers = 2
            d.controller_basis = spec["basis"]
            sp = attach(db, d, spec["fields"], spec["note"])
            d._expect_disk = spec["disk"]
            after, disk = priced_disk(db, d)
            cache = next(x for x in after["bom_lines"] if x["pn"] == "STO-CACHE-32G")
            assert (after["standard_price"], after["full_price"]) == spec["after"]
            assert (disk["pn"], disk["qty"], disk["full_qty"]) == spec["disk"]
            assert (cache["qty"], cache["full_qty"]) == spec["cache"]
            assert d.cache_gb is None and d.media_type is None and d.controller_count is None
            audit["models"].append({"standard_id": spec["sid"], "spec_id": sp.id, "after": list(spec["after"])})
        max_num = 0
        for (sid,) in db.query(StorageDevice.standard_id).all():
            m = re.match(r"^STO-(\d+)$", sid or "")
            if m:
                max_num = max(max_num, int(m.group(1)))
        max_seq = db.query(StorageDevice.seq_no).order_by(StorageDevice.seq_no.desc()).first()
        next_seq = (max_seq[0] if max_seq and max_seq[0] is not None else 0) + 1
        parent = bases[0]
        for spec in SHELVES:
            max_num += 1
            d = StorageDevice(
                seq_no=next_seq,
                standard_id=f"STO-{max_num:05d}",
                manufacturer=parent.manufacturer,
                series=parent.series,
                model=spec["model"],
                category_3="存储扩展柜",
                storage_family="存储扩展柜",
                template_id=spec["template"],
                original_price=None,
                classify_basis=spec["classify"],
                verify_status=STATUS,
                is_archived=False,
                rack_units=spec["rack_units"],
                max_drives=spec["max_drives"],
                media_type="Hybrid",
                spec_match_method=METHOD,
                controller_basis=spec["basis"],
            )
            next_seq += 1
            db.add(d)
            db.flush()
            sp = attach(db, d, spec["fields"], spec["note"])
            d._expect_disk = spec["disk"]
            after, disk = priced_disk(db, d)
            assert (after["standard_price"], after["full_price"]) == spec["after"]
            assert (disk["qty"], disk["full_qty"]) == spec["disk"][1:]
            audit["models"].append({"standard_id": d.standard_id, "model": spec["model"], "spec_id": sp.id, "after": list(spec["after"])})
        assert all(dump(db.get(StorageDevice, k)) == v for k, v in others.items())
        path = ROOT / "docs/数据纠偏记录" / ("Dell_PowerVault_ME5200_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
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
