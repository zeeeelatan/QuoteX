"""按 HPE Alletra Storage MP B10000 QuickSpecs 录入子型号。

无交换 2 节点机箱写入 2U、24 个 NVMe 盘位，以及双节点缓存合计。
B10140 4 节点是两台 2U，交换式节点数是 2 到 6，这两处不写入单一高度、盘位或缓存。
高端全闪模板在 24 盘时不削减 24/48 块盘。扩展柜按 2U24 NVMe 用 T-JBOD-ENT。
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
DOC = "HPE Alletra Storage MP B10000 QuickSpecs"
URL = "https://www.hpe.com/us/en/collaterals/collateral.a50006985enw.html"
METHOD = "原厂手册/型号精确匹配"
STATUS = "原厂手册已映射"
PDF = "web/HPE-Alletra-Storage-MP-B10000-QuickSpecs-a50006985enw-v33.txt"
REMARK = "页面 Version 33，2026-11-02。原厂 PDF 下载被拦，证据是该页渲染文本 data/device_specs/web/HPE-Alletra-Storage-MP-B10000-QuickSpecs-a50006985enw-v33.txt。"
DRIVES = "NVMe SFF，TLC 1.92/3.84/7.68/15.36/30.72TB，QLC 15.36/30.72TB。每柜最少 8 块，按 2 块递增到 24 块。同一系统不能混用不同容量，也不能混用 TLC 和 QLC。只支持 RAID 6。QLC 每日整盘写入 0.26 次，TLC 为 1.0 次。"
PHYS = "基础柜宽 19.00 英寸 / 483mm，深 33.11 英寸 / 841mm，高 3.44 英寸 / 87.5mm / 2U。不含硬盘和 HBA 时重 74.0 lb / 33.6kg。这是基础柜尺寸，不是机柜尺寸。"
POWER = "交流高压 200–240VAC，低压 100–120VAC，另有 -48VDC，频率 50–60Hz。每柜 2 个电源。可选 C14 1600W、C14 2200W、C20 1500W/1800W 和 1600W 直流。手册没有给出整机瓦数，功耗另查 Power Advisor。"
ENV = "标准工作温度 5°C 至 35°C。使用 30TB QLC 或 R8M61A 光模块时为 5°C 至 30°C。海拔 1000 英尺降 1°F。工作海拔最高 10000 英尺 / 3048m。湿度 10% 至 90%，非凝露。运输温度 -30°C 至 60°C。"
HOST = "Microsoft Windows Server、Hyper-V、VMware ESX 和 ESXi、Red Hat Enterprise Linux、SUSE Linux Enterprise Server。具体协议以 SPOCK 为准。"
PRICE_HEAD = "T-AFA-H 在 48 盘及以下不削减硬盘数量，24 个本机盘位不改变 24/48 块 NVMe。介质已是 NVMe，写入 NVMe 不换件。"


def attach(db, device, fields, note):
    sp = DeviceSpecProduct(
        batch="慧与原厂规格表_20261202", source="慧与",
        product_code=device.standard_id, manufacturer=device.manufacturer, series=device.series, model=device.model,
        device_category="存储", collection_result="已提取", site="HPE", page_url=URL,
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


FAMILY = {
    "note": "B10000 QuickSpecs v33。家族包含无交换与交换式多个控制器型号，本行只记共同的 2U 基础柜和 NVMe。",
    "basis": "家族行覆盖 2 节点到 6 节点。节点数不是单一配置，未写入控制器数。",
    "fields": [
        ("规格表", "文档", f"{DOC}，Version 33（2026-11-02）。本行是家族型号。具体控制器见 B10120、B10130、B10140、B10140 4N、B10230、B10240，扩展柜见 10001。"),
        ("规格表", "机箱", "基础柜是 2U。无交换时机箱可放 2 个控制器和最多 24 个 NVMe；交换式机箱只放控制器，盘在扩展柜。两种盘位不同，未在家族行写入单一盘位上限。已写入机架高度 2。"),
        ("规格表", "内存", "无交换 8 核和 16 核每节点 256GB，32 核每节点 512GB。交换式节点数从 2 到 6。缓存不是单一数字，未写入缓存上限。"),
        ("介质", "介质", DRIVES),
        ("接口", "主机端口", "主机口按节点选配，32/64Gb FC 或 NVMe/FC、10/25GbE、100GbE 都是范围。未写入交换机端口数。"),
        ("功耗", "电源", POWER),
        ("物理", "尺寸", PHYS),
        ("环境", "环境", ENV),
        ("软件", "系统", "系统软件为 ArcusOS。只支持 RAID 6。有效容量按 4:1 压缩和 RAID 6（10+2）估算。B10100 与 B10200 具备 NEBS Level 3。保修 1 年，仅部件。"),
        ("核实", "计价字段", f"家族行写入 2U 和 NVMe 后，硬盘仍为 24/48，缓存仍为 16/32 条。标准价 780600，满配价 998200。{PRICE_HEAD}"),
    ],
}

ARRAYS = [
    {
        "model": "Alletra Storage MP B10120", "template": "T-AFA-H",
        "rack_units": 2, "max_drives": 24, "cache_gb": 512, "max_controllers": 2,
        "after": (761800, 960600), "cache": (8, 16),
        "note": "B10000 QuickSpecs。无交换 B10120，2 节点 8 核，2U24 NVMe。每节点 256GB，机箱合计 512GB。",
        "basis": "无交换每机箱 2 个控制器节点。最大控制器数记为 2，未覆盖模板标配。",
        "classify": "B10000 无交换 2 节点 8 核。2U、24 个 NVMe，QuickSpecs a50006985enw。",
        "fields": [
            ("规格表", "文档", f"{DOC}。无交换 B10100 系列中的 B10120。控制器部件 S0S38A，TAA 为 S0S40A。"),
            ("规格表", "机箱", "2U。每机箱 2 个控制器节点，最多 24 个小尺寸 NVMe。已写入机架高度 2 和盘位上限 24。"),
            ("规格表", "处理器", "每节点 1 颗 CPU，8 核。手册没有写 CPU 型号。"),
            ("规格表", "内存", "每节点缓存 256GB。双节点机箱合计 512GB，已写入缓存上限。"),
            ("规格表", "扩展", "8 核系统不支持扩展柜。规格表该列写最大盘柜数为 1，系统裸容量与单柜相同，为 737.2TB / 670.6TiB。"),
            ("规格表", "容量", "单柜最大裸容量 737.2TB / 670.6TiB，有效容量 1993.5TB / 1813.1TiB。有效容量按 4:1 和 RAID 6（10+2）估算。"),
            ("介质", "介质", DRIVES),
            ("接口", "主机端口", "每节点最多 12 个主机口、4 个插槽。32/64Gb FC 或 NVMe/FC 为 0–8 口，10/25GbE 为 0–10 口，100GbE 为 0–2 口。Slot 1 只限 10/25GbE HBA。这些是选配范围，未写入交换机端口数。"),
            ("功耗", "电源", POWER),
            ("物理", "尺寸", PHYS),
            ("软件", "系统", "ArcusOS。只支持 RAID 6。B10100 具备 NEBS Level 3。主机：" + HOST),
            ("环境", "环境", ENV),
            ("核实", "计价字段", f"512GB 缓存按满配 16 条、标配 8 条。24 个盘位没有削减硬盘，仍为 24/48 块 NVMe。标准价 761800，满配价 960600。{PRICE_HEAD}"),
        ],
    },
    {
        "model": "Alletra Storage MP B10130", "template": "T-AFA-H",
        "rack_units": 2, "max_drives": 24, "cache_gb": 512, "max_controllers": 2,
        "after": (761800, 960600), "cache": (8, 16),
        "note": "B10000 QuickSpecs。无交换 B10130，2 节点 16 核，2U24 NVMe。每节点 256GB，机箱合计 512GB。",
        "basis": "无交换每机箱 2 个控制器节点。最大控制器数记为 2，未覆盖模板标配。",
        "classify": "B10000 无交换 2 节点 16 核。2U、24 个 NVMe，QuickSpecs a50006985enw。",
        "fields": [
            ("规格表", "文档", f"{DOC}。无交换 B10130。控制器部件 S0R21A，TAA 为 S0S41A。"),
            ("规格表", "机箱", "2U。每机箱 2 个控制器节点，最多 24 个小尺寸 NVMe。已写入机架高度 2 和盘位上限 24。"),
            ("规格表", "处理器", "每节点 1 颗 CPU，16 核。手册没有写 CPU 型号。"),
            ("规格表", "内存", "每节点缓存 256GB。双节点机箱合计 512GB，已写入缓存上限。"),
            ("规格表", "扩展", "规格表写最大盘柜数 3，即 1 台基础柜加 2 个 JBOF。系统裸容量 2211.8TB / 2011.6TiB。扩展后的盘数未写入本机盘位。"),
            ("规格表", "容量", "单柜最大裸容量 737.2TB / 670.6TiB。系统有效容量 6165.6TB / 5607.6TiB，按 4:1 和 RAID 6（10+2）估算。"),
            ("介质", "介质", DRIVES),
            ("接口", "主机端口", "每节点最多 12 个主机口、4 个插槽。32/64Gb FC 或 NVMe/FC 为 0–12 口，10/25GbE 为 0–2 口，100GbE 为 0–2 口。接扩展柜时 Slot 2 需要 1 块 100GbE 双口 HBA。未写入交换机端口数。"),
            ("功耗", "电源", POWER),
            ("物理", "尺寸", PHYS),
            ("软件", "系统", "ArcusOS。只支持 RAID 6。B10100 具备 NEBS Level 3。主机：" + HOST),
            ("环境", "环境", ENV),
            ("核实", "计价字段", "与 B10120 相同：缓存标配 8 条、满配 16 条，硬盘仍为 24/48。标准价 761800，满配价 960600。"),
        ],
    },
    {
        "model": "Alletra Storage MP B10140", "template": "T-AFA-H",
        "rack_units": 2, "max_drives": 24, "cache_gb": 1024, "max_controllers": 2,
        "after": (780600, 998200), "cache": (16, 32),
        "note": "B10000 QuickSpecs。无交换 B10140，2 节点 32 核，2U24 NVMe。每节点 512GB，机箱合计 1024GB。",
        "basis": "无交换每机箱 2 个控制器节点。最大控制器数记为 2，未覆盖模板标配。",
        "classify": "B10000 无交换 2 节点 32 核。2U、24 个 NVMe，QuickSpecs a50006985enw。",
        "fields": [
            ("规格表", "文档", f"{DOC}。无交换 2 节点 B10140，不是 B10140 4N。控制器部件 S4V66A，TAA 为 S4V67A。"),
            ("规格表", "机箱", "2U。每机箱 2 个控制器节点，最多 24 个小尺寸 NVMe。已写入机架高度 2 和盘位上限 24。"),
            ("规格表", "处理器", "每节点 1 颗 CPU，32 核。手册没有写 CPU 型号。"),
            ("规格表", "内存", "每节点缓存 512GB。双节点机箱合计 1024GB，已写入缓存上限。"),
            ("规格表", "扩展", "规格表写最大盘柜数 3，即 1 台基础柜加 2 个 JBOF。系统裸容量 2211.8TB / 2011.6TiB。扩展后的盘数未写入本机盘位。"),
            ("规格表", "容量", "单柜最大裸容量 737.2TB / 670.6TiB。系统有效容量 6165.6TB / 5607.6TiB。"),
            ("介质", "介质", DRIVES),
            ("接口", "主机端口", "每节点最多 12 个主机口。32/64Gb FC 或 NVMe/FC 为 0–12 口，10/25GbE 为 0–2 口，100GbE 为 0–2 口。另有 100GbE 控制器节点版本，主机 HBA 最多 2 块。未写入交换机端口数。"),
            ("认证", "认证", "认证标识写明 ENERGY STAR 对应 B10140。B10100 具备 NEBS Level 3。"),
            ("功耗", "电源", POWER),
            ("物理", "尺寸", PHYS),
            ("软件", "系统", "ArcusOS。只支持 RAID 6。主机：" + HOST),
            ("环境", "环境", ENV),
            ("核实", "计价字段", f"1024GB 与模板缓存 16/32 条一致，24 盘不削减硬盘。标准价 780600，满配价 998200。{PRICE_HEAD}"),
        ],
    },
    {
        "model": "Alletra Storage MP B10140 4N", "template": "T-AFA-H",
        "rack_units": None, "max_drives": None, "cache_gb": None, "max_controllers": 4,
        "after": (780600, 998200), "cache": (16, 32),
        "note": "B10000 QuickSpecs。无交换 B10140 4 节点，由两台 2U 组成。未把两柜高度、盘位或缓存合成一个数。",
        "basis": "4 节点配置要求两台机箱，每台 2 个 B10140 32 核节点。最大控制器数记为 4，未覆盖模板标配数量。",
        "classify": "B10000 无交换 4 节点。两台 2U，每台 2 个 32 核节点，QuickSpecs a50006985enw。",
        "fields": [
            ("规格表", "文档", f"{DOC}。规格表列名为 B10140 (4N)。两台机箱都安装 B10140 32 核控制器。"),
            ("规格表", "机箱", "规格表写 4U（2x 2U），节点数为 4。这是两台 2U，不是一台 4U，未写入机架高度。每柜最多 24 个 NVMe，两柜没有相加写入盘位上限。"),
            ("规格表", "处理器", "每节点 1 颗 CPU，32 核。"),
            ("规格表", "内存", "每节点缓存 512GB。4 个节点分在两台机箱，未把 2048GB 写入单一缓存上限。"),
            ("规格表", "扩展", "规格表写 2 台基础柜加 1 个 JBOF。配置说明写 4 节点 32 核最多 1 个扩展柜。What's New 另写 ArcusOS 10.6.0 起可加第二个 JBOF，最多 96 块盘。两处都保留，都未写入盘位上限。"),
            ("规格表", "容量", "单柜最大裸容量 737.2TB / 670.6TiB。系统裸容量 2211.8TB / 2011.6TiB，有效容量 6165.6TB / 5607.6TiB。"),
            ("介质", "介质", DRIVES),
            ("接口", "主机端口", "4 节点列的每节点主机口最多 8 个。32/64Gb FC 或 NVMe/FC 为 0–8 口，10/25GbE 和 100GbE 都是 0–2 口。未写入交换机端口数。"),
            ("认证", "认证", "使用 B10140 控制器。认证标识中的 ENERGY STAR 写在 B10140 上。"),
            ("环境", "环境", ENV),
            ("核实", "计价字段", "未写入单一高度、盘位和缓存，模板保持硬盘 24/48、缓存 16/32。标准价 780600，满配价 998200。最大控制器数 4 不改变控制器数量。"),
        ],
    },
    {
        "model": "Alletra Storage MP B10230", "template": "T-AFA-H",
        "rack_units": 2, "max_drives": None, "cache_gb": None, "max_controllers": None,
        "after": (780600, 998200), "cache": (16, 32),
        "note": "B10000 QuickSpecs。交换式 B10230，16 核，节点数 2 至 6。控制器机箱没有本机盘位。",
        "basis": "交换式支持 2、3、4、5 或 6 个控制器节点。节点数是范围，未写入控制器数。",
        "classify": "B10000 交换式 16 核。2 至 6 节点，盘在扩展柜，QuickSpecs a50006985enw。",
        "fields": [
            ("规格表", "文档", f"{DOC}。交换式 B10200 系列中的 B10230。控制器部件 R7D02A，TAA 为 S0S42A。"),
            ("规格表", "机箱", "基础柜 2U，已写入机架高度 2。交换式机箱安装 2 个控制器，规格表该列的每柜 NVMe 数量为 N/A，未写入盘位上限。"),
            ("规格表", "处理器", "每节点 1 颗 CPU，16 核。节点数可以是 2、3、4、5 或 6。5 节点和 6 节点需要 ArcusOS 10.6.0。"),
            ("规格表", "内存", "每节点缓存 256GB。节点数不固定，未把某一档合计写入缓存上限。"),
            ("规格表", "扩展", "最多 16 个扩展柜。1 至 8 个为性能优化，9 至 16 个为容量优化。容量优化需要 ArcusOS 10.4.0 或更高，且不支持 30.72TB QLC。16 个扩展柜的盘数未写入本机盘位。"),
            ("规格表", "容量", "系统最大裸容量 5.9PB / 5.24PiB，有效容量 16.6PB / 16.21PiB。单柜裸容量仍为 737.2TB / 670.6TiB。"),
            ("介质", "介质", DRIVES),
            ("接口", "主机端口", "每节点最多 12 个主机口、4 个插槽。32/64Gb FC 或 NVMe/FC 为 0–12 口，10/25GbE 为 0–10 口，100GbE 为 0–2 口。每个节点 Slot 2 需要 1 块 100GbE 双口 HBA。交换式另配 2 台 32 口 100GbE 交换机，只用于节点和扩展柜互连。未写入交换机端口数。"),
            ("认证", "认证", "B10200 具备 NEBS Level 3。"),
            ("功耗", "电源", POWER),
            ("物理", "尺寸", PHYS),
            ("软件", "系统", "ArcusOS。只支持 RAID 6。主机：" + HOST),
            ("环境", "环境", ENV),
            ("核实", "计价字段", "控制器机箱没有本机盘位，节点数和缓存都是范围，计价仍用模板的 24/48 块 NVMe 和 16/32 条缓存。标准价 780600，满配价 998200。"),
        ],
    },
    {
        "model": "Alletra Storage MP B10240", "template": "T-AFA-H",
        "rack_units": 2, "max_drives": None, "cache_gb": None, "max_controllers": None,
        "after": (780600, 998200), "cache": (16, 32),
        "note": "B10000 QuickSpecs。交换式 B10240，32 核，节点数 2 至 6。每节点 512GB，未写入单一缓存。",
        "basis": "交换式支持 2、3、4、5 或 6 个控制器节点。节点数是范围，未写入控制器数。",
        "classify": "B10000 交换式 32 核。2 至 6 节点，盘在扩展柜，QuickSpecs a50006985enw。",
        "fields": [
            ("规格表", "文档", f"{DOC}。交换式 B10240。控制器部件 R7D03A，TAA 为 S0R20A。"),
            ("规格表", "机箱", "基础柜 2U，已写入机架高度 2。每柜 NVMe 数量为 N/A，未写入盘位上限。"),
            ("规格表", "处理器", "每节点 1 颗 CPU，32 核。节点数可以是 2、3、4、5 或 6。5 节点和 6 节点需要 ArcusOS 10.6.0。"),
            ("规格表", "内存", "每节点缓存 512GB。节点数不固定，未写入单一缓存上限。"),
            ("规格表", "扩展", "最多 16 个扩展柜。性能优化为 1 至 8 个，容量优化为 9 至 16 个。扩展柜数量未写入本机盘位。"),
            ("规格表", "容量", "系统最大裸容量 5.9PB / 5.24PiB，有效容量 16.6PB / 16.21PiB。"),
            ("介质", "介质", DRIVES),
            ("接口", "主机端口", "每节点最多 12 个主机口。32/64Gb FC 或 NVMe/FC 为 0–12 口，10/25GbE 为 0–10 口，100GbE 为 0–2 口。未写入交换机端口数。"),
            ("认证", "认证", "B10200 具备 NEBS Level 3。"),
            ("功耗", "电源", POWER),
            ("物理", "尺寸", PHYS),
            ("环境", "环境", ENV),
            ("核实", "计价字段", "与 B10230 相同，模板保持硬盘 24/48、缓存 16/32。标准价 780600，满配价 998200。"),
        ],
    },
]

SHELF = {
    "model": "Alletra Storage MP 10001", "template": "T-JBOD-ENT",
    "rack_units": 2, "max_drives": 24,
    "after": (153200, 243200), "disk": (12, 24),
    "note": "B10000 QuickSpecs。10001 为 2U NVMe 扩展柜，8 到 24 块盘。节点上的 64GB 不作为缓存。",
    "basis": "扩展柜。每柜 2 个扩展节点，节点内存 64GB，手册写明不作为缓存。",
    "classify": "B10000 2U24 NVMe 扩展柜。无交换最多 2 个，交换式最多 16 个，QuickSpecs a50006985enw。",
    "fields": [
        ("规格表", "文档", f"{DOC}。订购名称为 HPE Alletra Storage MP 10001 NVMe 扩展柜，部件 S1J10A。扩展节点为 10010，部件 S1R28A。"),
        ("规格表", "机箱", "2U。每柜 8 至 24 个 NVMe，按 2 块递增。已写入机架高度 2 和盘位上限 24。规格表另写每节点 8 核、2 个插槽。"),
        ("规格表", "内存", "每节点 64GB，手册标明 not used as cache。未写入缓存上限。"),
        ("规格表", "连接", "每柜 2 个扩展节点，每个节点 1 块 100GbE 双口 HBA。无交换系统最多 2 个扩展柜，交换式最多 16 个。8 核控制器不支持扩展柜。"),
        ("介质", "介质", DRIVES),
        ("规格表", "容量", "单柜最大裸容量 737.2TB / 670.6TiB，有效容量 1993.5TB / 1813.1TiB。"),
        ("环境", "环境", ENV),
        ("核实", "计价字段", "按企业级 2U 扩展柜模板，24 槽为标配 12、满配 24。介质为 NVMe，SAS 盘改为 NVMe 盘。标准价 153200，满配价 243200。"),
    ],
}


def priced(db, device):
    return load_storage_context(db).compute_device(device)


def run(apply=False):
    assert len(METHOD) <= 32 and len(STATUS) <= 64
    specs = [FAMILY] + ARRAYS + [SHELF]
    for spec in specs:
        assert len(spec["note"]) <= 255, (spec.get("model", "family"), len(spec["note"]))
        assert len(spec["basis"]) <= 500
    audit = {"status": "preview", "source": DOC, "models": []}
    with SessionLocal() as db:
        family = db.query(StorageDevice).filter_by(standard_id="STO-03448").with_for_update().one()
        assert family.model == "Alletra Storage MP B10000" and family.spec_product_id is None
        assert family.template_id == "T-AFA-H"
        for spec in ARRAYS + [SHELF]:
            assert db.query(StorageDevice).filter_by(model=spec["model"]).count() == 0
        others = {x.id: dump(x) for x in db.query(StorageDevice).filter(StorageDevice.id != family.id)}
        before = priced(db, family)
        assert (before["standard_price"], before["full_price"]) == (780600, 998200)
        family.rack_units = 2
        family.media_type = "NVMe"
        family.controller_basis = FAMILY["basis"]
        sp = attach(db, family, FAMILY["fields"], FAMILY["note"])
        after = priced(db, family)
        disk = next(x for x in after["bom_lines"] if x["pn"] == "STO-SSD-NVME384")
        cache = next(x for x in after["bom_lines"] if x["pn"] == "STO-CACHE-32G")
        assert (after["standard_price"], after["full_price"]) == (780600, 998200)
        assert (disk["qty"], disk["full_qty"]) == (24, 48)
        assert (cache["qty"], cache["full_qty"]) == (16, 32)
        assert family.max_drives is None and family.cache_gb is None and family.controller_count is None
        audit["models"].append({"standard_id": family.standard_id, "model": family.model, "spec_id": sp.id, "after": [780600, 998200]})
        max_num = 0
        for (sid,) in db.query(StorageDevice.standard_id).all():
            m = re.match(r"^STO-(\d+)$", sid or "")
            if m:
                max_num = max(max_num, int(m.group(1)))
        max_seq = db.query(StorageDevice.seq_no).order_by(StorageDevice.seq_no.desc()).first()
        next_seq = (max_seq[0] if max_seq and max_seq[0] is not None else 0) + 1
        for spec in ARRAYS:
            max_num += 1
            d = StorageDevice(
                seq_no=next_seq, standard_id=f"STO-{max_num:05d}",
                manufacturer=family.manufacturer, series=family.series, model=spec["model"],
                category_3="全闪阵列", storage_family="全闪阵列", template_id=spec["template"],
                original_price=None, classify_basis=spec["classify"], verify_status=STATUS,
                is_archived=False, rack_units=spec["rack_units"], max_drives=spec["max_drives"],
                cache_gb=spec["cache_gb"], media_type="NVMe", max_controllers=spec["max_controllers"],
                spec_match_method=METHOD, controller_basis=spec["basis"],
            )
            next_seq += 1
            db.add(d)
            db.flush()
            sp = attach(db, d, spec["fields"], spec["note"])
            after = priced(db, d)
            disk = next(x for x in after["bom_lines"] if x["pn"] == "STO-SSD-NVME384")
            cache = next(x for x in after["bom_lines"] if x["pn"] == "STO-CACHE-32G")
            assert (after["standard_price"], after["full_price"]) == spec["after"], (spec["model"], after["standard_price"], after["full_price"])
            assert (disk["qty"], disk["full_qty"]) == (24, 48)
            assert (cache["qty"], cache["full_qty"]) == spec["cache"]
            assert d.controller_count is None
            audit["models"].append({"standard_id": d.standard_id, "model": spec["model"], "spec_id": sp.id, "after": list(spec["after"])})
        spec = SHELF
        max_num += 1
        d = StorageDevice(
            seq_no=next_seq, standard_id=f"STO-{max_num:05d}",
            manufacturer=family.manufacturer, series=family.series, model=spec["model"],
            category_3="存储扩展柜", storage_family="存储扩展柜", template_id=spec["template"],
            original_price=None, classify_basis=spec["classify"], verify_status=STATUS,
            is_archived=False, rack_units=spec["rack_units"], max_drives=spec["max_drives"],
            media_type="NVMe", spec_match_method=METHOD, controller_basis=spec["basis"],
        )
        db.add(d)
        db.flush()
        sp = attach(db, d, spec["fields"], spec["note"])
        after = priced(db, d)
        disk = next(x for x in after["bom_lines"] if x["pn"] == "STO-SSD-NVME384")
        assert (after["standard_price"], after["full_price"]) == spec["after"]
        assert (disk["qty"], disk["full_qty"]) == spec["disk"]
        assert d.cache_gb is None and d.controller_count is None
        audit["models"].append({"standard_id": d.standard_id, "model": spec["model"], "spec_id": sp.id, "after": list(spec["after"])})
        assert all(dump(db.get(StorageDevice, k)) == v for k, v in others.items())
        path = ROOT / "docs/数据纠偏记录" / ("HPE_Alletra_B10000_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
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
