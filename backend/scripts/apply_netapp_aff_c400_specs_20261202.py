"""按 docs.netapp.com AFF C400 概述页录入规格。默认预览回滚，--apply 提交。

内存 256GB 写入缓存上限。本页未写机内盘位，不填盘位上限。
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
URL = "https://docs.netapp.com/us-en/ontap-systems/c400/overview.html"
SID = "STO-03422"
METHOD = "原厂概述/型号精确匹配"
STATUS = "原厂概述已映射"
NOTE = "AFF C400 概述页。内存 256GB 已写入缓存。本页未写机内盘位。"
BASIS = "双控制器 HA 对（官方 4U chassis with 2 HA controllers / Single Chassis HA Pair）"
PROTOCOLS = (
    "CIFS、FC、iSCSI、NFS v3、NFS v4.0、NFS v4.1、NFS v4.2、"
    "NFSv3/RDMA、NFSv4/RDMA、NVMe/FC、NVMe/TCP、S3、S3 with NAS、"
    "SMB 2.0、SMB 2.1、SMB 2.x、SMB 3.0、SMB 3.1、SMB 3.1.1"
)
FIELDS = [
    ("Key specifications", "Platform Configuration", "AFF C400 Single Chassis HA Pair, Ethernet Bundle"),
    ("Key specifications", "Max Raw Capacity", "2.9472 PB"),
    ("Key specifications", "Memory", "256.0000 GB"),
    ("Key specifications", "Form Factor", "4U chassis with 2 HA controllers"),
    ("Key specifications", "PCIe Expansion Slots", "10"),
    ("Key specifications", "Minimum ONTAP Version", "ONTAP 9.10.1P15"),
    ("Scaleout Maximums", "NAS", "HA Pairs: 12；Raw Capacity: 35.4 PB / 31.4 PiB；Max Memory: 3072 GB"),
    ("Scaleout Maximums", "SAN", "HA Pairs: 6；Raw Capacity: 17.7 PB / 15.7 PiB；Max Memory: 1536 GB"),
    ("Scaleout Maximums", "HA Pair", "Raw Capacity: 2.9 PB / 2.6 PiB；Max Memory: 256.0000（本行未写单位）"),
    ("Onboard IO", "Ethernet 100 Gbps", "4"),
    ("Onboard IO", "Ethernet 25 Gbps", "12"),
    ("Total IO", "Ethernet 100 Gbps", "24"),
    ("Total IO", "Ethernet 25 Gbps", "28"),
    ("Total IO", "Ethernet 10 Gbps", "32"),
    ("Total IO", "FC 32 Gbps", "40"),
    ("Total IO", "NVMe/FC 32 Gbps", "40"),
    ("Total IO", "空协议行", "端口 0。协议单元格为空，不作为端口规格。"),
    ("Management Ports", "Ethernet 1 Gbps", "2"),
    ("Management Ports", "RS-232 115 Kbps", "4"),
    ("Management Ports", "USB 12 Mbps", "4"),
    ("Storage Networking Supported", "协议", PROTOCOLS),
    ("System Environment Specifications", "Typical Power", "4209 BTU/hr"),
    ("System Environment Specifications", "Worst-case Power", "5215 BTU/hr"),
    ("System Environment Specifications", "Weight", "110.0 lb，49.9 kg"),
    ("System Environment Specifications", "Height", "4U"),
    ("System Environment Specifications", "Width", "19” IEC rack-compliant（17.6” / 44.7 cm）"),
    ("System Environment Specifications", "Depth", "32.6”（带理线架 34.7”）"),
    ("System Environment Specifications", "Operating Temp/Altitude/Humidity", "10°C to 35°C（50°F to 95°F），海拔最高 3048m（10000 ft）；相对湿度 8% to 80%，非凝结"),
    ("System Environment Specifications", "Non-operating Temp/Humidity", "-40°C to 70°C（-40°F to 158°F），海拔最高 12192m（40000 ft）；相对湿度 10% to 95%，非凝结，原包装"),
    ("System Environment Specifications", "Acoustic Noise", "声功率 LwAd 8.5；旁观者声压 LpAm 67.2 dB"),
    ("Compliance", "Certifications EMC/EMI", "AMCA、FCC、ICES、KC、Morocco、VCCI"),
    ("Compliance", "Certifications safety", "BIS、CB、CSA、G_K_U-SoR、IRAM、NOM、NRCS、SONCAP、TBS"),
    ("Compliance", "Certifications Safety/EMC/EMI", "EAC、UKRSEPRO"),
    ("Compliance", "Certifications Safety/EMC/EMI/RoHS", "BSMI、CE DoC、UKCA DoC"),
    ("Compliance", "Standards EMC/EMI", "BS-EN-55024、BS-EN55035、CISPR 32、EN55022、EN55024、EN55032、EN55035、EN61000-3-2、EN61000-3-3、FCC Part 15 Class A、ICES-003、KS C 9832、KS C 9835"),
    ("Compliance", "Standards Safety", "ANSI/UL60950-1、ANSI/UL62368-1、BS-EN62368-1、CAN/CSA C22.2 No. 60950-1、CAN/CSA C22.2 No. 62368-1、CNS 14336、EN60825-1、EN62368-1、IEC 62368-1、IEC60950-1、IS 13252(part 1)"),
    ("High Availability", "高可用", "以太网 BMC 与 ONTAP 管理接口；冗余热插拔控制器；冗余热插拔电源；通过 SAS 连接做带内管理。"),
    ("核实", "页面范围", "本页是单个 HA 对的节选规格，平台配置为 Ethernet Bundle。完整列表指向 Hardware Universe。页面日期 08/21/2026。"),
    ("核实", "机架高度", "4U。已写入机架高度。"),
    ("核实", "内存", "256GB。已写入缓存上限。这是单台 HA 对的内存，横向扩展的 3072GB / 1536GB 未写入。"),
    ("核实", "控制器", "单机箱 2 个 HA 控制器。已写入最大控制器数 2。模板本身已是双控，未再覆盖标配控制器数。"),
    ("核实", "盘位", "形态只写 4U chassis with 2 HA controllers，未写机内盘位。盘位上限仍为空。原始容量 2.9472PB 不是盘位数。"),
    ("核实", "介质", "协议含 NVMe/FC、NVMe/TCP。本页未写盘介质，未把协议改成 NVMe 盘。"),
]


def run(apply=False):
    assert len(METHOD) <= 32 and len(STATUS) <= 64 and len(NOTE) <= 255
    audit = {"status": "preview", "source": URL}
    with SessionLocal() as db:
        d = db.query(StorageDevice).filter_by(standard_id=SID).with_for_update().one()
        assert d.model == "AFF C400" and d.spec_product_id is None
        assert d.rack_units is None and d.cache_gb is None and d.max_drives is None
        assert d.controller_count is None and d.max_controllers is None and d.media_type is None
        others = {x.id: dump(x) for x in db.query(StorageDevice).filter(StorageDevice.id != d.id)}
        before = load_storage_context(db).compute_device(d)
        assert before["standard_price"] == 349800 and before["full_price"] == 446600
        sp = DeviceSpecProduct(
            batch="NetApp原厂概述_20261202", source="NetApp",
            product_code=d.standard_id, manufacturer=d.manufacturer, series=d.series, model=d.model,
            device_category="存储", collection_result="已提取", site="docs.netapp.com",
            page_url=URL, collect_date="2026-12-02", channel_type="原厂概述", channel_note=NOTE,
            remark="证据 data/device_specs/web/netapp/AFF_C400_overview_20261202.html。页面日期 08/21/2026。",
        )
        for i, (section, name, value) in enumerate(FIELDS):
            sp.fields.append(DeviceSpecField(section=section, field_name=name, field_value=value, sort_order=i))
        sp.field_count = len(sp.fields)
        db.add(sp)
        db.flush()
        d.spec_product_id = sp.id
        d.spec_match_method = METHOD
        d.verify_status = STATUS
        d.rack_units = 4
        d.cache_gb = 256
        d.max_controllers = 2
        d.controller_basis = BASIS
        db.flush()
        after = load_storage_context(db).compute_device(d)
        cache = next(x for x in after["bom_lines"] if x["pn"] == "STO-CACHE-32G")
        assert after["standard_price"] == 340400 and after["full_price"] == 427800
        assert cache["qty"] == 4 and cache["full_qty"] == 8
        assert d.max_drives is None and d.media_type is None and d.controller_count is None and d.port_count is None
        assert d.template_id == "T-AFA-M"
        assert all(dump(db.get(StorageDevice, k)) == v for k, v in others.items())
        audit.update({
            "standard_id": SID, "spec_id": sp.id, "field_count": sp.field_count,
            "before": {"standard_price": 349800, "full_price": 446600},
            "after": {"standard_price": 340400, "full_price": 427800, "cache_qty": 4, "cache_full_qty": 8},
        })
        path = ROOT / "docs/数据纠偏记录" / ("NetApp_AFF_C400_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
        path.write_text(json.dumps(audit, ensure_ascii=False, indent=2))
        if apply:
            db.commit()
            audit["status"] = "applied"
            path.write_text(json.dumps(audit, ensure_ascii=False, indent=2))
        else:
            db.rollback()
    print(json.dumps({"status": audit["status"], "audit": str(path), "spec_id": audit.get("spec_id")}, ensure_ascii=False))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--apply", action="store_true")
    run(p.parse_args().apply)
