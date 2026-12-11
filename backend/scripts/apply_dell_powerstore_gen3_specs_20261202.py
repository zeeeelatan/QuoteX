"""按 Dell PowerStore Gen3 规格表录入 1500、5500、9500。

三台都已在库中。基础机箱盘位、单一内存和 NVMe 介质写入计价字段。
扩展柜尚未发售，不把未来扩展算进盘位。集群 4 台不写入控制器数。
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
DOC = "Dell PowerStore Gen 3 Spec Sheet"
METHOD = "原厂手册/型号精确匹配"
STATUS = "原厂手册已映射"
BASIS = "每台设备两个主动/主动节点（Each appliance includes two active/active nodes）"
MEDIA = "基础机箱支持 NVMe TLC 3.84/7.68/15.36TB 和 NVMe QLC 30.72TB，接口 PCIe 5.0，512 字节扇区。全部为 SED，FIPS 140-3 Level 2 为可选项。已写入介质 NVMe。"
PROTO = "块：FC、NVMe/FC、iSCSI、NVMe/TCP。文件：NFSv3/v4/v4.1/v4.2，SMB 1 至 3.1.1，FTP 和 SFTP。支持 vVols 2.0。"
SOFT = "基础软件含 PowerStore Manager、精简配置、DRE 单校验和双校验、重删压缩、QoS、快照与瘦克隆、块和文件复制。PowerStoreOS 已做 STIG 加固。数据在途加密需后续软件版本才启用。"
DRIVE_NOTE = "扩展柜脚注写将在后续版本提供。当前最大盘数等于基础机箱槽数，未把未发售的扩展柜计入。"

MODELS = [
    {
        "sid": "STO-03437", "model": "PowerStore 1500",
        "before": (349800, 446600), "after": (361800, 470600),
        "rack_units": 3, "max_drives": 24, "cache_gb": 512,
        "disk": ("STO-SSD-NVME384", 12, 24), "cache": (8, 16),
        "note": "PowerStore Gen3 规格表。3U、24 个 E3 NVMe 槽和 512GB 已写入。",
        "fields": [
            ("规格表", "文档", f"{DOC}。型号列 PowerStore 1500。"),
            ("规格表", "节点", "每台设备两个主动/主动节点。已写入最大控制器数 2。每集群最多 4 台，未写入控制器数。"),
            ("规格表", "处理器", "2 颗 Intel Xeon，48 核（2×24），1.9 GHz。"),
            ("规格表", "内存", "512GB。已写入缓存上限。对应 8 条标配、16 条满配，与写入前相同。"),
            ("规格表", "基础机箱", "3U，双主动节点，24 个 E3 NVMe 盘位。已写入机架高度和盘位上限 24。"),
            ("规格表", "最大盘数", "24。" + DRIVE_NOTE),
            ("规格表", "电源模块", "基础机箱 4 块冗余电源，每节点 2 块。"),
            ("规格表", "整机容量", "3.43 PBe（737TB，670TiB 原始）。有效容量按平均 6:1 和双盘容错估算。单台逻辑容量上限 8EB。"),
            ("规格表", "集群容量", "13.72 PBe（2,948TB，2,681TiB 原始）。"),
            ("接口", "OCP 模块", "表内最多 6 个 OCP 3.0 IO 模块。功耗小节的满配机箱同样是 6 个模块。连接性说明称表中数字为每节点支持数。按表内 6 记录，不再乘以节点数。"),
            ("接口", "后端扩展", "4 个 100GbE QSFP。扩展柜后续才提供。"),
            ("接口", "前端端口", "全部类型最多 24。32/64Gb FC 最多 16。10GBase-T/iSCSI 最多 24。25GbE/iSCSI 最多 24。100GbE/iSCSI 最多 8。未写入交换机端口数。"),
            ("接口", "协议", PROTO),
            ("介质", "硬盘", MEDIA),
            ("功耗", "交流输入", "200–240 VAC ±10%，单相，47–63 Hz。进线 IEC320-C14。"),
            ("功耗", "26°C 典型", "电流最大 4.6A（200V）。功耗 915.4W（932.3VA），200–240V。散热 3.30×10^6 J/hr（3,123 Btu/hr）。"),
            ("功耗", "40°C 最大", "电流最大 4.7A（200V）。功耗 926.1W（941.9VA）。散热 3.33×10^6 J/hr（3,160 Btu/hr）。满配机箱测得。"),
            ("物理", "重量和尺寸", "空机 49.29kg / 108.66lb，满配 53.2kg / 117.3lb。高 13.34cm，宽 44.72cm，到后部 79.1cm，含锁扣 91.2cm。"),
            ("软件", "基础软件", SOFT),
            ("核实", "计价字段", "24 槽按半配 12 盘、满配 24 盘。介质改为 NVMe 后标准价 361800、满配价 470600。"),
        ],
    },
    {
        "sid": "STO-03438", "model": "PowerStore 5500",
        "before": (780600, 998200), "after": (780600, 998200),
        "rack_units": 3, "max_drives": 40, "cache_gb": 1024,
        "disk": ("STO-SSD-NVME384", 24, 48), "cache": (16, 32),
        "note": "PowerStore Gen3 规格表。3U、40 个 E3 NVMe 槽和 1024GB 已写入。高端模板满配仍按 48 盘。",
        "fields": [
            ("规格表", "文档", f"{DOC}。型号列 PowerStore 5500。"),
            ("规格表", "节点", "每台设备两个主动/主动节点。已写入最大控制器数 2。每集群最多 4 台，未写入控制器数。"),
            ("规格表", "处理器", "4 颗 Intel Xeon，96 核（4×24），1.8 GHz。"),
            ("规格表", "内存", "1024GB。已写入缓存上限。对应 16 条标配、32 条满配，与写入前相同。"),
            ("规格表", "基础机箱", "3U，双主动节点，40 个 E3 NVMe 盘位。已写入机架高度和盘位上限 40。"),
            ("规格表", "最大盘数", "40。" + DRIVE_NOTE),
            ("规格表", "电源模块", "基础机箱 4 块冗余电源，每节点 2 块。"),
            ("规格表", "整机容量", "5.81 PBe（1,229TB，1,117TiB 原始）。有效容量按平均 6:1 和双盘容错估算。单台逻辑容量上限 8EB。"),
            ("规格表", "集群容量", "23.24 PBe（4,916TB，4,471TiB 原始）。"),
            ("接口", "OCP 模块", "表内最多 10 个 OCP 3.0 IO 模块。功耗小节的满配机箱同样是 10 个模块。连接性说明称表中数字为每节点支持数。按表内 10 记录，不再乘以节点数。"),
            ("接口", "后端扩展", "4 个 100GbE QSFP。扩展柜后续才提供。"),
            ("接口", "前端端口", "全部类型最多 40。32/64Gb FC 最多 32。10GBase-T/iSCSI 最多 40。25GbE/iSCSI 最多 40。100GbE/iSCSI 最多 16。未写入交换机端口数。"),
            ("接口", "协议", PROTO),
            ("介质", "硬盘", MEDIA),
            ("功耗", "交流输入", "200–240 VAC ±10%，单相，47–63 Hz。进线 IEC320-C22。"),
            ("功耗", "26°C 典型", "电流最大 8.2A（200V）。功耗 1621W（1640.7VA），200–240V ±10%。散热 5.84×10^6 J/hr（5,531 Btu/hr）。"),
            ("功耗", "40°C 最大", "电流最大 8.7A（200V）。功耗 1728.7W（1748.1VA）。散热 6.22×10^6 J/hr（5,898 Btu/hr）。满配机箱测得。"),
            ("物理", "重量和尺寸", "空机 61.05kg / 134.6lb，满配 67.6kg / 149lb。高 13.34cm，宽 44.72cm，到后部 89.1cm，含锁扣 101.2cm。"),
            ("软件", "基础软件", SOFT),
            ("核实", "计价字段", "40 槽已写入盘位上限。高端全闪模板在盘位不超过 48 时仍按 24 盘标配、48 盘满配，价格保持 780600 / 998200。"),
        ],
    },
    {
        "sid": "STO-03439", "model": "PowerStore 9500",
        "before": (2636700, 3198400), "after": (2636700, 3198400),
        "rack_units": 3, "max_drives": 40, "cache_gb": 2048,
        "disk": ("STO-SSD-NVME384", 48, 96), "cache": (32, 64),
        "note": "PowerStore Gen3 规格表。3U、40 个 E3 NVMe 槽和 2048GB 已写入。旗舰模板不按本机盘位改盘数。",
        "fields": [
            ("规格表", "文档", f"{DOC}。型号列 PowerStore 9500。"),
            ("规格表", "节点", "每台设备两个主动/主动节点。已写入最大控制器数 2。每集群最多 4 台，未写入控制器数。"),
            ("规格表", "处理器", "4 颗 Intel Xeon，128 核（4×32），2.2 GHz。"),
            ("规格表", "内存", "2048GB。已写入缓存上限。对应 32 条标配、64 条满配，与写入前相同。"),
            ("规格表", "基础机箱", "3U，双主动节点，40 个 E3 NVMe 盘位。已写入机架高度和盘位上限 40。"),
            ("规格表", "最大盘数", "40。" + DRIVE_NOTE),
            ("规格表", "电源模块", "基础机箱 4 块冗余电源，每节点 2 块。"),
            ("规格表", "整机容量", "5.81 PBe（1,229TB，1,117TiB 原始）。有效容量按平均 6:1 和双盘容错估算。单台逻辑容量上限 8EB。"),
            ("规格表", "集群容量", "23.24 PBe（4,916TB，4,471TiB 原始）。"),
            ("接口", "OCP 模块", "表内最多 10 个 OCP 3.0 IO 模块。功耗小节的满配机箱同样是 10 个模块。连接性说明称表中数字为每节点支持数。按表内 10 记录，不再乘以节点数。"),
            ("接口", "后端扩展", "4 个 100GbE QSFP。扩展柜后续才提供。"),
            ("接口", "前端端口", "全部类型最多 40。32/64Gb FC 最多 32。10GBase-T/iSCSI 最多 40。25GbE/iSCSI 最多 40。100GbE/iSCSI 最多 16。未写入交换机端口数。"),
            ("接口", "协议", PROTO),
            ("介质", "硬盘", MEDIA),
            ("功耗", "交流输入", "200–240 VAC ±10%，单相，47–63 Hz。进线 IEC320-C22。"),
            ("功耗", "26°C 典型", "电流最大 10A（200V）。功耗 1976.9W（2000.9VA），200–240V ±10%。散热 7.12×10^6 J/hr（6,745 Btu/hr）。"),
            ("功耗", "40°C 最大", "电流最大 10.7A（200V）。功耗 2108.1W（2131.8VA）。散热 7.59×10^6 J/hr（7,193 Btu/hr）。满配机箱测得。"),
            ("物理", "重量和尺寸", "空机 61.05kg / 134.6lb，满配 67.6kg / 149lb。高 13.34cm，宽 44.72cm，到后部 89.1cm，含锁扣 101.2cm。"),
            ("软件", "基础软件", SOFT),
            ("核实", "计价字段", "40 槽已写入盘位上限。旗舰全闪模板不按本机盘位改盘数，仍按 48 盘标配、96 盘满配。价格保持 2636700 / 3198400。"),
        ],
    },
]


def run(apply=False):
    assert len(METHOD) <= 32 and len(STATUS) <= 64
    for spec in MODELS:
        assert len(spec["note"]) <= 255, len(spec["note"])
    audit = {"status": "preview", "source": DOC, "models": []}
    with SessionLocal() as db:
        targets = []
        for spec in MODELS:
            d = db.query(StorageDevice).filter_by(standard_id=spec["sid"]).with_for_update().one()
            assert d.model == spec["model"] and d.spec_product_id is None
            assert d.template_id in ("T-AFA-M", "T-AFA-H", "T-AFA-ENT")
            targets.append(d)
        ids = {d.id for d in targets}
        others = {x.id: dump(x) for x in db.query(StorageDevice).filter(~StorageDevice.id.in_(ids))}
        ctx = load_storage_context(db)
        for d, spec in zip(targets, MODELS):
            before = ctx.compute_device(d)
            assert (before["standard_price"], before["full_price"]) == spec["before"]
            sp = DeviceSpecProduct(
                batch="戴尔原厂规格表_20261202", source="戴尔",
                product_code=d.standard_id, manufacturer=d.manufacturer, series=d.series, model=d.model,
                device_category="存储", collection_result="已提取", site="Dell",
                collect_date="2026-12-02", channel_type="原厂规格表", channel_note=spec["note"],
                pdf_filename="存储-戴尔易安信/Dell-PowerStore-Gen3-spec-sheet.pdf",
                remark="证据 data/device_specs/pdfs/存储-戴尔易安信/Dell-PowerStore-Gen3-spec-sheet.pdf。原件 pilot/dell-powerstore-gen3-spec-sheet-en-dl112568-original.pdf。",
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
            d.max_controllers = 2
            d.controller_basis = BASIS
            db.flush()
            after = load_storage_context(db).compute_device(d)
            disk = next(x for x in after["bom_lines"] if "SSD" in x["pn"])
            cache = next(x for x in after["bom_lines"] if x["pn"] == "STO-CACHE-32G")
            assert (after["standard_price"], after["full_price"]) == spec["after"]
            assert (disk["pn"], disk["qty"], disk["full_qty"]) == spec["disk"]
            assert (cache["qty"], cache["full_qty"]) == spec["cache"]
            audit["models"].append({
                "standard_id": spec["sid"], "spec_id": sp.id, "field_count": sp.field_count,
                "before": spec["before"], "after": spec["after"], "max_drives": spec["max_drives"],
            })
        assert all(dump(db.get(StorageDevice, k)) == v for k, v in others.items())
        path = ROOT / "docs/数据纠偏记录" / ("Dell_PowerStoreGen3_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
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
