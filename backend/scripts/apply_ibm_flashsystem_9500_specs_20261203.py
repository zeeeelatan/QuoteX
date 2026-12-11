"""按 REDP-5742（IBM Storage FlashSystem 9500 Product Guide，Virtualize 8.7）录入单柜规格。

控制柜是 4U、48 个 NVMe 盘位、两个节点罐。内存有三档，不写入缓存。
AFF 是 2U24 SAS 闪存扩展柜，A9F 是 5U92 SAS 闪存扩展柜。9500R 是两台控制柜加交换机的机柜方案，不另建型号。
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
URL = "https://www.redbooks.ibm.com/redpapers/pdfs/redp5742.pdf"
METHOD = "原厂手册/型号精确匹配"
STATUS = "原厂手册已映射"
PDF = "存储-国际商业机器/IBM-FlashSystem-9500-Product-Guide-REDP5742.pdf"
REMARK = "IBM Storage FlashSystem 9500 Product Guide，REDP-5742，面向 Storage Virtualize 8.7。PDF 生成于 2024-10-21。原件 pilot/redp5742.pdf。"
DOC = "IBM REDP-5742，2024-10，Storage Virtualize 8.7。"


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


BASE = {
    "note": "IBM REDP-5742，2024-10。控制柜 4U、48 个 NVMe 盘位、两个节点罐。内存有 1024、2048、3096 GB 三档，未写入缓存。",
    "basis": "一台控制柜含两个节点罐。最多可再集群一台同机器类型的控制柜，未写入控制器数。",
    "fields": [
        ("规格表", "文档", DOC + "机器类型 4666-AH8、4983-AH8 和公用型号 4666-UH8 是同一台控制柜。"),
        ("规格表", "机箱", "4U、19 英寸机柜。高 17.43 cm，宽 44.6 cm，深 82.6 cm。空机约 25.18 kg，满配约 69.31 kg。已写入机架高度 4。"),
        ("规格表", "控制器", "一台控制柜有两个节点罐，组成一个 I/O 组。每个节点罐两颗 24 核处理器。已写入最大控制器数 2。集群最多再接一台相同机器类型的控制柜，4666 不能和 4983 混集群。"),
        ("介质", "介质", "控制柜最多 48 个 2.5 英寸 NVMe 盘位，正面为两排各 24 个。已写入盘位数 48 和 NVMe。可装行业标准 NVMe、FlashCore Module，或在同一批盘位里最多放 12 块 1.6 TB SCM，不是额外盘位。"),
        ("介质", "盘容量", "FlashCore Module 为 4.8、9.6、19.2、38.4 TB。行业标准盘为 1.92、3.84、7.68、15.36、30.72 TB。"),
        ("规格表", "内存", "每个节点罐最大缓存表记为 1536 GB，一台控制柜最大 3072 GB。选配表按两节点合计印出 1024、2048 和 3096 GB。三档并存，未写入缓存。概述里的“1.5 GB”与表中的 1.5 TB 不一致，以两张表为准。"),
        ("规格表", "性能", "单系统最多 630 万 IOPS，延迟低至 50 微秒，带宽最多 65 GB/s。两台控制柜的集群是 1260 万 IOPS 和 130 GB/s，不写入本机。"),
        ("规格表", "端口", "每个节点罐 6 个 PCIe 槽和两个 1 Gb 管理口。主机口随卡而变：一台控制柜最多 48 个 32 Gb FC、24 个 64 Gb FC、12 个 100 Gb 或 20 个 10/25 Gb 以太网。未写入端口数。"),
        ("规格表", "电源", "每个节点罐 2 个可热插拔电源，电压 200–240 V AC，50–60 Hz。最大功耗 3300 W，散热 11258 Btu/h。噪声空闲 8.2 bel，运行 8.8 bel。"),
        ("规格表", "环境", "运行 5–35°C，海拔 0–3048 m，900 m 以上每 300 m 降 1°C。非运行 1–45°C。湿度 8%–80% 非凝结。"),
        ("规格表", "保修", "随附一年保修，可选 Expert Care Advanced 或 Premium，时长 3–5 年。不含 Basic Expert Care。未选 Expert Care 时默认三个月软件维护。UH8 也是一年保修。"),
        ("规格表", "9500R", "9500R 是预装机柜，含一对已集群的 AH8 控制柜和两台 32 Gb FC 交换机。订购这对控制柜的名称是 9502R。扩展柜可到货后加装。不另建型号，也不把两台控制柜的盘位或高度相加。"),
        ("核实", "计价字段", "盘位 48 与模板满配盘数相同，介质已是 NVMe，价格不变。模板仍按 4 个控制器模块和自带扩展框计价。标准价 2717200，满配价 3284400。"),
    ],
}

SHELVES = [
    {
        "model": "FlashSystem 9000 SFF Expansion Enclosure AFF",
        "template": "T-JBOD-ENT",
        "rack": 2,
        "drives": 24,
        "after": (144000, 222000),
        "disk": (12, 24),
        "note": "IBM REDP-5742，2024-10。AFF 为 2U、24 个 2.5 英寸 SAS 闪存盘位。每条 SAS 链最多 3 台。",
        "basis": "两个扩展罐用于连接控制柜，不是阵列控制器。",
        "classify": "FlashSystem 9500 的 2U24 SAS 闪存扩展柜，机器类型 4666/4983 型号 AFF。",
        "fields": [
            ("规格表", "文档", DOC + "机器类型 4666 和 4983，型号 AFF。"),
            ("规格表", "机箱", "2U、19 英寸。高 8.7 cm，宽 48.3 cm，深 55.6 cm。空机约 16.7 kg，满配约 25.0 kg。已写入机架高度 2、盘位数 24。"),
            ("介质", "介质", "最多 24 块 2.5 英寸 12 Gb SAS 闪存盘，容量 1.92、3.84、7.68、15.36、30.72 TB。特性列表另写可装闪存或 HDD，但列出的选件都是闪存。不是 NVMe。"),
            ("规格表", "连接", "两个扩展罐，12 Gbps SAS 接到 9500 控制柜。SAS 链权重为 1，每条链最多 3 台，合计 72 盘。不能和 5U 扩展柜挂在同一条链。未写入控制器数。"),
            ("规格表", "电源", "100–240 V AC，50–60 Hz，800 W，散热 1037 Btu/h。噪声空闲和运行都是 6.2 bel。"),
            ("规格表", "环境", "运行 5–35°C，海拔 0–3048 m，900 m 以上每 300 m 降 1°C。非运行 1–50°C。湿度 8%–80% 非凝结。"),
            ("核实", "计价字段", "按高端扩展框的 SAS SSD 计价，标配 12、满配 24。标准价 144000，满配价 222000。"),
        ],
    },
    {
        "model": "FlashSystem 9000 LFF Expansion Enclosure A9F",
        "template": "T-JBOD-ENT",
        "rack": 5,
        "drives": 92,
        "after": (365000, 664000),
        "disk": (46, 92),
        "note": "IBM REDP-5742，2024-10。A9F 为 5U、92 个 SAS 闪存盘位，只接受 SAS SSD。每条 SAS 链 1 台。",
        "basis": "背面两个扩展罐用于连接控制柜，不是阵列控制器。",
        "classify": "FlashSystem 9500 的 5U92 SAS 闪存高密扩展柜，机器类型 4666/4983 型号 A9F。",
        "fields": [
            ("规格表", "文档", DOC + "机器类型 4666 和 4983，型号 A9F。正文一处称 FlashSystem 9500 LFF，型号表称 FlashSystem 9000 LFF。"),
            ("规格表", "机箱", "5U、19 英寸，盘从上装入。高 22.2 cm，宽 48.3 cm，深 96.8 cm。空机约 67.0 kg，满配约 135.0 kg。已写入机架高度 5、盘位数 92。"),
            ("介质", "介质", "只接受 SAS SSD。容量页写 1.92、3.84、7.66、15.36、30.72 TB；选件表写 7.68 TB。2.5 英寸盘放在 3.5 英寸托架里。不是 NVMe。"),
            ("规格表", "连接", "SAS 链权重 2.5，每条链 1 台。一台控制柜这一档最多 2.82 PB（按 30.72 TB 盘）。不能和 2U 扩展柜挂在同一条链。需要控制柜安装 AHBA SAS 扩展卡。"),
            ("规格表", "电源", "冗余 200–240 V AC，规格页电压范围印为 180–264 V AC、47–63 Hz。功耗 2400 W，散热 8189 Btu/h。需要 C19/C20 电源线。噪声 8.5 bel。"),
            ("规格表", "环境", "运行 5–35°C，海拔 0–3048 m，900 m 以上每 300 m 降 1°C。非运行 1–50°C。湿度 8%–80% 非凝结。"),
            ("核实", "计价字段", "92 个盘位写入后，SAS SSD 按标配 46、满配 92 计价。标准价 365000，满配价 664000。模板摘要仍写 24 盘。"),
        ],
    },
]


def run(apply=False):
    assert len(METHOD) <= 32 and len(STATUS) <= 64
    assert len(BASE["note"]) <= 255
    for spec in SHELVES:
        assert len(spec["note"]) <= 255, (spec["model"], len(spec["note"]))
    audit = {"status": "preview", "source": "REDP-5742 FlashSystem 9500 Product Guide", "models": []}
    with SessionLocal() as db:
        device = db.query(StorageDevice).filter_by(standard_id="STO-03470").with_for_update().one()
        assert device.model == "FlashSystem 9500" and device.spec_product_id is None
        assert db.query(StorageDevice).filter(StorageDevice.model.in_([s["model"] for s in SHELVES])).count() == 0
        keep = {x.id: dump(x) for x in db.query(StorageDevice) if x.standard_id != "STO-03470"}
        before = priced(db, device)
        device.rack_units = 4
        device.max_drives = 48
        device.media_type = "NVMe"
        device.max_controllers = 2
        device.controller_basis = BASE["basis"]
        sp = attach(db, device, BASE["fields"], BASE["note"])
        after = priced(db, device)
        disk = next(x for x in after["bom_lines"] if x["pn"] == "STO-SSD-NVME384")
        assert (after["standard_price"], after["full_price"]) == (2717200, 3284400)
        assert (disk["qty"], disk["full_qty"]) == (48, 96)
        assert device.cache_gb is None and device.controller_count is None and device.port_count is None
        audit["models"].append({"standard_id": device.standard_id, "model": device.model, "spec_id": sp.id, "before": [before["standard_price"], before["full_price"]], "after": [2717200, 3284400]})
        max_num = max(int(m.group(1)) for (sid,) in db.query(StorageDevice.standard_id).all() if (m := re.match(r"^STO-(\d+)$", sid or "")))
        next_seq = db.query(StorageDevice.seq_no).order_by(StorageDevice.seq_no.desc()).first()[0]
        for spec in SHELVES:
            max_num += 1
            next_seq += 1
            row = StorageDevice(
                seq_no=next_seq, standard_id=f"STO-{max_num:05d}",
                manufacturer=device.manufacturer, series=device.series, model=spec["model"],
                category_3="存储扩展柜", storage_family="存储扩展柜", template_id=spec["template"],
                original_price=None, classify_basis=spec["classify"], verify_status=STATUS,
                is_archived=False, rack_units=spec["rack"], max_drives=spec["drives"],
                spec_match_method=METHOD, controller_basis=spec["basis"],
            )
            db.add(row)
            db.flush()
            ssp = attach(db, row, spec["fields"], spec["note"])
            got = priced(db, row)
            sdisk = next(x for x in got["bom_lines"] if x["pn"] == "STO-SSD-SAS384")
            assert (got["standard_price"], got["full_price"]) == spec["after"], (row.model, got["standard_price"], got["full_price"])
            assert (sdisk["qty"], sdisk["full_qty"]) == spec["disk"]
            assert row.media_type is None and row.max_controllers is None and row.cache_gb is None
            audit["models"].append({"standard_id": row.standard_id, "model": row.model, "spec_id": ssp.id, "after": list(spec["after"])})
        assert all(dump(db.get(StorageDevice, k)) == v for k, v in keep.items())
        path = ROOT / "docs/数据纠偏记录" / ("IBM_FlashSystem_9500_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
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
