"""按 docs.netapp.com AFF C800 概述页录入规格。默认预览回滚，--apply 提交。

内存 1280GB 写入缓存上限，48 个机内盘位写入盘位上限。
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
URL = "https://docs.netapp.com/us-en/ontap-systems/c800/overview.html"
SID = "STO-03466"
METHOD = "原厂概述/型号精确匹配"
STATUS = "原厂概述已映射"
NOTE = "AFF C800 概述页。内存 1280GB 已写入缓存，48 个机内盘位已写入盘位上限。"
BASIS = "双控制器 HA 对（官方 4U chassis with 2 HA controllers and 48 drive slots / Single Chassis HA Pair）"
PROTOCOLS = (
    "CIFS、FC、iSCSI、NFS v3、NFS v4.0、NFS v4.1、NFS v4.2、"
    "NFSv3/RDMA、NFSv4/RDMA、NVMe/FC、NVMe/TCP、S3、S3 with NAS、"
    "SMB 2.0、SMB 2.1、SMB 2.x、SMB 3.0、SMB 3.1、SMB 3.1.1"
)
FIELDS = [
    ("Key specifications", "Platform Configuration", "AFF C800 Single Chassis HA Pair"),
    ("Key specifications", "Max Raw Capacity", "7.3680 PB"),
    ("Key specifications", "Memory", "1280.0000 GB"),
    ("Key specifications", "Form Factor", "4U chassis with 2 HA controllers and 48 drive slots"),
    ("Key specifications", "PCIe Expansion Slots", "10"),
    ("Key specifications", "Minimum ONTAP Version", "ONTAP 9.10.1P15"),
    ("Scaleout Maximums", "NAS", "HA Pairs: 12；Raw Capacity: 88.4 PB / 78.5 PiB；Max Memory: 15360 GB"),
    ("Scaleout Maximums", "SAN", "HA Pairs: 6；Raw Capacity: 44.2 PB / 39.3 PiB；Max Memory: 7680 GB"),
    ("Scaleout Maximums", "HA Pair", "Raw Capacity: 7.4 PB / 6.5 PiB；Max Memory: 1280.0000（本行未写单位）"),
    ("Onboard IO", "Ethernet 100 Gbps", "4"),
    ("Total IO", "Ethernet 100 Gbps", "20"),
    ("Total IO", "Ethernet 25 Gbps", "16"),
    ("Total IO", "Ethernet 10 Gbps", "32"),
    ("Total IO", "FC 32 Gbps", "32"),
    ("Total IO", "NVMe/FC 32 Gbps", "32"),
    ("Total IO", "空协议行", "两行端口均为 0，协议单元格为空，不作为端口规格。"),
    ("Management Ports", "Ethernet 1 Gbps", "4"),
    ("Management Ports", "RS-232 115 Kbps", "4"),
    ("Management Ports", "USB 12 Mbps", "4"),
    ("Storage Networking Supported", "协议", PROTOCOLS),
    ("System Environment Specifications", "Typical Power", "6626 BTU/hr"),
    ("System Environment Specifications", "Worst-case Power", "8417 BTU/hr"),
    ("System Environment Specifications", "Weight", "132.5 lb，60.1 kg"),
    ("System Environment Specifications", "Height", "4U"),
    ("System Environment Specifications", "Width", "19” IEC rack-compliant（17.6” / 44.7 cm）"),
    ("System Environment Specifications", "Depth", "34.5”（带理线架 36.6”）"),
    ("System Environment Specifications", "Operating Temp/Altitude/Humidity", "5°C to 40°C（41°F to 104°F），海拔最高 3048m（10000 ft）；相对湿度 8% to 90%，非凝结"),
    ("System Environment Specifications", "Non-operating Temp/Humidity", "-40°C to 70°C（-40°F to 158°F），海拔最高 12192m（40000 ft）；相对湿度 10% to 95%，非凝结，原包装"),
    ("System Environment Specifications", "Acoustic Noise", "声功率 LwAd 8.0；旁观者声压 LpAm 62.8 dB"),
    ("Compliance", "Certifications EMC/EMI", "AMCA、FCC、ICES、KC、Morocco、VCCI"),
    ("Compliance", "Certifications safety", "BIS、CB、CSA、G_K_U-SoR、IRAM、NOM、NRCS、SONCAP、TBS"),
    ("Compliance", "Certifications Safety/EMC/EMI", "EAC、UKRSEPRO"),
    ("Compliance", "Certifications Safety/EMC/EMI/RoHS", "BSMI、CE DoC、UKCA DoC"),
    ("Compliance", "Standards EMC/EMI", "BS-EN-55024、BS-EN55035、CISPR 32、EN55022、EN55024、EN55032、EN55035、EN61000-3-2、EN61000-3-3、FCC Part 15 Class A、ICES-003、KS C 9832、KS C 9835"),
    ("Compliance", "Standards Safety", "ANSI/UL60950-1、ANSI/UL62368-1、BS-EN62368-1、CAN/CSA C22.2 No. 60950-1、CAN/CSA C22.2 No. 62368-1、CNS 14336、EN60825-1、EN62368-1、IEC 62368-1、IEC60950-1、IS 13252(part 1)"),
    ("Compliance", "ENERGY STAR", "本产品通过 ENERGY STAR 认证。"),
    ("High Availability", "高可用", "以太网 BMC 与 ONTAP 管理接口；冗余热插拔控制器；冗余热插拔电源。"),
    ("核实", "页面范围", "本页是单个 HA 对的节选规格。完整列表指向 Hardware Universe。页面日期 10/07/2026。"),
    ("核实", "机架高度", "4U。已写入机架高度。"),
    ("核实", "内存", "1280GB。已写入缓存上限。这是单台 HA 对的内存，横向扩展的 15360GB / 7680GB 未写入。"),
    ("核实", "控制器", "单机箱 2 个 HA 控制器。已写入最大控制器数 2。模板本身已是双控，未再覆盖标配控制器数。"),
    ("核实", "盘位", "形态写明 48 个机内盘位。已写入盘位上限 48。原始容量 7.3680PB 不是盘位数。"),
    ("核实", "介质", "协议含 NVMe/FC、NVMe/TCP。本页未另写盘介质。"),
]


def run(apply=False):
    assert len(METHOD) <= 32 and len(STATUS) <= 64 and len(NOTE) <= 255
    audit = {"status": "preview", "source": URL}
    with SessionLocal() as db:
        d = db.query(StorageDevice).filter_by(standard_id=SID).with_for_update().one()
        assert d.model == "AFF C800" and d.spec_product_id is None
        assert d.rack_units is None and d.cache_gb is None and d.max_drives is None
        assert d.controller_count is None and d.max_controllers is None and d.media_type is None
        others = {x.id: dump(x) for x in db.query(StorageDevice).filter(StorageDevice.id != d.id)}
        before = load_storage_context(db).compute_device(d)
        assert before["standard_price"] == 780600 and before["full_price"] == 998200
        sp = DeviceSpecProduct(
            batch="NetApp原厂概述_20261202", source="NetApp",
            product_code=d.standard_id, manufacturer=d.manufacturer, series=d.series, model=d.model,
            device_category="存储", collection_result="已提取", site="docs.netapp.com",
            page_url=URL, collect_date="2026-12-02", channel_type="原厂概述", channel_note=NOTE,
            remark="证据 data/device_specs/web/netapp/AFF_C800_overview_20261202.html。页面日期 10/07/2026。",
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
        d.cache_gb = 1280
        d.max_drives = 48
        d.max_controllers = 2
        d.controller_basis = BASIS
        db.flush()
        after = load_storage_context(db).compute_device(d)
        cache = next(x for x in after["bom_lines"] if x["pn"] == "STO-CACHE-32G")
        assert after["standard_price"] == 790000 and after["full_price"] == 1017000
        assert cache["qty"] == 20 and cache["full_qty"] == 40
        assert d.max_drives == 48 and d.media_type is None and d.controller_count is None and d.port_count is None
        assert d.template_id == "T-AFA-H" and d.rack_units == 4 and d.cache_gb == 1280
        assert all(dump(db.get(StorageDevice, k)) == v for k, v in others.items())
        audit.update({
            "standard_id": SID, "spec_id": sp.id, "field_count": sp.field_count,
            "before": {"standard_price": 780600, "full_price": 998200},
            "after": {"standard_price": 790000, "full_price": 1017000, "cache_qty": 20, "cache_full_qty": 40, "max_drives": 48},
        })
        path = ROOT / "docs/数据纠偏记录" / ("NetApp_AFF_C800_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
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
