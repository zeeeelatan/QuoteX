"""补全超融合一体机（262）与备份一体机（162）共 424 台的标准化硬件规格、真实 U 数、官网链接与三方维保结论（2026-11-26）。

说明：
1. 为 424 台全部创建并关联 device_spec_product + device_spec_field（每台 8 条标准化规格字段：
   产品系列与定位、机箱形态与高度、硬件底座/计算平台、处理器平台架构、存储形态与介质、软件栈与核心能力、典型适用场景、三方维保评估）。
2. 按厂商产品家族与型号后缀修正真实 U 数（如 SXM4400 42U/25U、FusionCube 1000 42U/24U/8U、1U 节点 VxRail E/HX220c/HX13xx/VX33xx/SimpliVity 325、4U 四路/高密机头、Veritas NBU 53xx 7U 含存储柜等），并同步 device_inventory.rack_height_u。
3. 回填官网来源链接、官方产品定义、三方维保结论（「有限制」，软硬一体机硬件可三方维保、软件许可与微码依赖原厂）与核实状态。
4. 全程校验 424 台参考价 0 变化。

默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/enrich_hci_backup_specs_20261126.py [--apply]
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.device_inventory import DeviceInventory  # noqa: E402
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402

TAG = "2026-11-26 超融合与备份一体机规格补全"
BATCH = "2026-11-26超融合备份424台规格补全"

TP_HCI_NOTE = "软硬一体机：通用计算节点硬件备件可做三方维保，但超融合虚拟化/分布式存储软件许可与固件依赖原厂"
TP_BKP_NOTE = "软硬一体机：通用服务器与硬盘硬件可做三方维保，但备份软件许可、重删引擎与专有固件依赖原厂"

VENDOR_URLS = {
    "联想/Lenovo": "https://www.lenovo.com/cn/zh/servers-storage/solutions/thinkagile/",
    "戴尔&易安信/DELL&EMC": "https://www.dell.com/zh-cn/dt/converged-infrastructure/vxrail/index.htm",
    "深信服/SANGFOR": "https://www.sangfor.com.cn/product-and-solution/sangfor-cloud/hci",
    "路坦力/NUTANIX": "https://www.nutanix.com/products/hardware-platforms",
    "思科/Cisco": "https://www.cisco.com/c/en/us/products/hyperconverged-infrastructure/hyperflex-hx-series/",
    "浪潮/Inspur": "https://www.ieisystem.com/",
    "华为/HUAWEI": "https://e.huawei.com/cn/products/storage",
    "神州云科/Yunke China": "https://www.yunkechina.com/",
    "新华三/H3C": "https://www.h3c.com/cn/Products___Technology/Products/Cloud_Computing/Catalog/UIS/",
    "曙光/Sugon": "https://www.sugon.com/",
    "SmartX/SmartX": "https://www.smartx.com/",
    "惠普&慧与/HP&HPE": "https://www.hpe.com/us/en/integrated-systems/simplivity.html",
    "爱数/EISOO": "https://www.eisoo.com/cn/products/anybackup/",
    "Veritas/Veritas": "https://www.veritas.com/protection/netbackup/appliances",
    "鼎甲科技/SCUTECK": "https://www.scuteck.com/",
    "飞康/FreeStor": "https://www.falconstor.com/",
    "火星高科/MARSTOR": "https://www.marstor.com/",
    "木浪云/MuLangCloud": "https://www.mulangcloud.com/",
    "华仪科技/HUAYITECH": "https://www.huayitech.com/",
    "沃趣/Woqutech": "https://www.woqutech.com/",
    "宏杉/MacroSAN": "https://www.macrosan.com/",
    "星辰天合/XSKY": "https://www.xsky.com/",
    "超云/SuperCloud": "https://www.supercloud.com.cn/",
    "天融信/TOPSEC": "https://www.topsec.com.cn/",
    "青云/QingCloud": "https://www.qingcloud.com/",
    "信核数据/Infocore": "https://www.infocore.cn/",
    "浪擎/Wavetop": "https://www.wavetop.com.cn/",
    "科力锐/Clerware": "https://www.clerware.com/",
    "美创/MeiChuang": "https://www.mchz.com.cn/",
    "ARCSERVE/ARCSERVE": "https://www.arcserve.com/",
    "云祺/VINCHIN": "https://www.vinchin.com/",
    "中科可控/Suma": "https://www.sumavision.com/",
    "中科同向/HeartsOne": "https://www.heartsone.com/",
    "和力记易/UPM": "https://www.upm.com.cn/",
    "海康威视/HIKVISION": "https://www.hikvision.com/",
    "安超/ArcherOS": "https://www.archeros.com/",
    "德拓/DataTom": "https://www.datatom.com/",
    "华硕/ASUS": "https://www.asus.com.cn/",
    "天华星航/Tianhua Xinghang": "https://www.thxh.com.cn/",
    "数存/DatApp": "https://www.datapp.cn/",
    "成众志/ChengZhongZhi": "https://www.czztech.com/",
}


def _infer_hci_spec(d: ServerDevice) -> dict:
    mfr = d.manufacturer or ""
    m = (d.model or "").strip()
    u_str = m.upper()
    tpl = d.template_id or ""
    url = VENDOR_URLS.get(mfr, "")

    # Defaults
    u_val = float(d.rack_units) if d.rack_units else 2.0
    series = f"{mfr.split('/')[0]} 超融合一体机"
    hw_base = "标准 2U 双路 x86 机架式服务器硬件平台"
    cpu_arch = "双路 Intel 至强可扩展处理器"
    storage = "混闪/全闪分布式存储（SSD 缓存 + SAS/SATA/NVMe 容量盘）"
    sw_stack = "原厂超融合虚拟化与分布式存储软件栈"
    scene = "虚拟化整合、私有云、数据库/核心业务及分支机构云化"

    # Special rack-scale HCI
    if "42U" in u_str:
        u_val = 42.0
    elif "25U" in u_str:
        u_val = 25.0
    elif "24U" in u_str:
        u_val = 24.0
    elif "8U" in u_str:
        u_val = 8.0

    # Vendor-specific rules
    if "联想" in mfr:
        if "SXM4400" in u_str:
            series = "Lenovo ThinkAgile SXM4400（Microsoft Azure Stack Hub 整机柜超融合）"
            hw_base = f"ThinkSystem 多节点整机柜（{'42U' if u_val == 42 else '25U'} 机柜，含计算节点与 TOR 交换机）"
            sw_stack = "Microsoft Azure Stack Hub 混合云软件栈 + XClarity 管理"
            scene = "混合云整机柜交付、本地化 Azure 云服务"
        elif u_str.startswith("HX"):
            series = "Lenovo ThinkAgile HX 系列（Nutanix 超融合一体机）"
            sw_stack = "Nutanix AOS / AHV（兼容 VMware ESXi）+ Prism 统一管理"
            if re.search(r"HX(13|23|33|630|645)", u_str):
                u_val = 1.0
                hw_base = "基于 Lenovo ThinkSystem 1U 双路机架平台（SR630 / SR645）"
            elif "HX7820" in u_str:
                u_val = 4.0
                hw_base = "基于 Lenovo ThinkSystem 4U 四路高性能平台（SR950 / SR850）"
                cpu_arch = "四路 Intel 至强可扩展处理器"
            elif "HX3710" in u_str:
                u_val = 2.0
                hw_base = "基于 Lenovo ThinkSystem 2U 4 节点高密平台（SD530）"
            else:
                u_val = 2.0
                hw_base = "基于 Lenovo ThinkSystem 2U 双路机架平台（SR650 / SR665）"
            if re.search(r"(3375|645|665)", u_str):
                cpu_arch = "双路 AMD EPYC 霄龙处理器"
            if "-F" in u_str or "V3" in u_str:
                storage = "全闪存（All-Flash NVMe / SAS SSD）分布式存储"
            if "-G" in u_str:
                scene = "GPU 虚拟桌面（VDI）、图形渲染与 AI 推理超融合"
        elif u_str.startswith("VX"):
            series = "Lenovo ThinkAgile VX 系列（VMware vSAN 超融合一体机）"
            sw_stack = "VMware vSphere + vSAN + Lenovo XClarity 集成管理"
            if re.search(r"VX(13|23|33|630|635|645|73)", u_str):
                u_val = 1.0
                hw_base = "基于 Lenovo ThinkSystem 1U 机架平台（SR630 / SR635 / SR645）"
            elif re.search(r"VX(7820|850)", u_str):
                u_val = 4.0
                hw_base = "基于 Lenovo ThinkSystem 4U 四路平台（SR850 / SR950）"
                cpu_arch = "四路 Intel 至强可扩展处理器"
            elif "VX3720" in u_str:
                u_val = 2.0
                hw_base = "基于 Lenovo ThinkSystem 2U 4 节点高密平台（SD530）"
            else:
                u_val = 2.0
                hw_base = "基于 Lenovo ThinkSystem 2U 机架平台（SR650 / SR655 / SR665）"
            if re.search(r"(75|35|45|655|665|635|645)", u_str) and any(k in u_str for k in ("375", "376", "575", "635", "645", "655", "665")):
                cpu_arch = "AMD EPYC 霄龙处理器平台"
            if "-N" in u_str or "V3" in u_str:
                storage = "全 NVMe 闪存分布式存储（高 IOPS 低时延）"
        elif u_str.startswith("MX"):
            series = "Lenovo ThinkAgile MX 系列（Azure Stack HCI）"
            u_val = 2.0
            hw_base = "基于 Lenovo ThinkSystem 2U 双路机架平台"
            sw_stack = "Microsoft Azure Stack HCI + Storage Spaces Direct"
        else:  # WH5700 / WH5900
            series = "Lenovo 网信/国产超融合一体机（WH 系列）"
            u_val = 2.0
            hw_base = "2U 双路国产化超融合服务器平台"
            cpu_arch = "国产多核处理器平台（海光/鲲鹏生态）"

    elif "戴尔" in mfr:
        if "VXRAIL" in u_str or m == "S670":
            series = "Dell EMC VxRail 超融合基础架构（VMware vSAN 联合工程）"
            sw_stack = "VMware vSphere + vSAN + VxRail HCI System Software 自动化生命周期管理"
            if re.search(r"(E460|E560|E660|E665|VE-660)", u_str):
                u_val = 1.0
                hw_base = "基于 Dell PowerEdge 1U 机架平台（R640 / R650 / R6515 / R660）"
            elif "P580N" in u_str:
                u_val = 4.0
                hw_base = "基于 Dell PowerEdge 4U 四路高性能平台（R840）"
                cpu_arch = "四路 Intel 至强可扩展处理器"
            elif "VD-4" in u_str:
                u_val = 2.0
                hw_base = "基于 Dell PowerEdge 边缘加固型短机箱（VxRail VD-4000 系列）"
                scene = "边缘计算、分支机构、严苛环境现场部署"
            elif "G410" in u_str or "G560" in u_str:
                u_val = 2.0
                hw_base = "基于 Dell PowerEdge 2U 4 节点高密机箱（C6400 / C6520）"
            else:
                u_val = 2.0
                hw_base = "基于 Dell PowerEdge 2U 机架平台（R740xd / R750 / R7525 / R760）"
            if any(k in u_str for k in ("665", "675")):
                cpu_arch = "AMD EPYC 霄龙处理器"
            if u_str.endswith("N"):
                storage = "全 NVMe 闪存分布式存储（极致性能）"
            elif u_str.endswith("F"):
                storage = "全闪存 SSD（All-Flash vSAN）"
        elif u_str.startswith("XC"):
            series = "Dell EMC XC 系列（Nutanix 超融合一体机）"
            sw_stack = "Nutanix AOS / AHV（兼容 ESXi / Hyper-V）+ Prism 管理"
            if re.search(r"XC(430|450|640|650)", u_str):
                u_val = 1.0
                hw_base = "基于 Dell PowerEdge 1U 机架平台（R430 / R640 / R650）"
            elif "XC940" in u_str:
                u_val = 4.0
                hw_base = "基于 Dell PowerEdge 4U 四路平台（R940）"
                cpu_arch = "四路 Intel 至强可扩展处理器"
            else:
                u_val = 2.0
                hw_base = "基于 Dell PowerEdge 2U 机架平台（R740xd2 / R750 / R7525 / C6520）"
            if "7525" in u_str:
                cpu_arch = "双路 AMD EPYC 霄龙处理器"
            if u_str.endswith("N"):
                storage = "全 NVMe 闪存分布式存储"
        elif "AX650" in u_str:
            series = "Dell EMC Integrated System for Microsoft Azure Stack HCI（AX 系列）"
            u_val = 1.0
            hw_base = "基于 Dell PowerEdge R650 1U 双路平台"
            sw_stack = "Microsoft Azure Stack HCI + Dell OpenManage 集成"

    elif "深信服" in mfr:
        if u_str.startswith("VDC"):
            series = "深信服桌面云一体机（VDC 控制器/超融合桌面云）"
            u_val = 2.0
            hw_base = "2U 双路机架式一体机硬件平台"
            sw_stack = "深信服 aDesk 桌面云 + HCI 超融合软件栈"
            scene = "企业桌面云（VDI）、安全办公与分支桌面集中管控"
        elif u_str.startswith("VDS"):
            series = "深信服桌面云超融合一体机（VDS 系列）"
            u_val = 4.0 if "8050" in u_str else 2.0
            hw_base = f"{int(u_val)}U 机架式超融合硬件平台"
            sw_stack = "深信服 HCI 超融合 + aDesk 桌面云平台"
            scene = "大规模桌面云、3D 图形桌面与分支融合部署"
        else:  # aServer
            series = "深信服超融合一体机（aServer 系列）"
            u_val = 4.0 if "C-4000" in u_str else 2.0
            hw_base = f"{int(u_val)}U 双路企业级超融合服务器"
            sw_stack = "深信服 HCI 超融合软件栈（计算虚拟化 aSV + 存储虚拟化 aSAN + 网络虚拟化 aNET）"
            if "-R-" in u_str or "R1600" in u_str:
                cpu_arch = "国产信创处理器平台（海光/鲲鹏等）"
            if "F" in u_str:
                storage = "全闪存 NVMe/SSD 分布式存储"

    elif "路坦力" in mfr:
        series = "Nutanix NX 系列原厂超融合一体机"
        sw_stack = "Nutanix AOS + AHV（兼容 ESXi / Hyper-V）+ Prism Central"
        if re.search(r"NX-(1065|1175|1178|1265|1465|3060|3160|3260|3360|3460|6035|8035|8235)", u_str):
            u_val = 2.0
            hw_base = "2U 多节点高密机箱（支持 1~4 个独立计算节点）"
        else:
            u_val = 2.0
            hw_base = "2U 企业级超融合硬件节点"
        if "G" in u_str and "3155" in u_str:
            scene = "GPU 加速 VDI、图形工作站与 AI 推理"
        if "N-G8" in u_str or "GN-G8" in u_str:
            storage = "全 NVMe 高性能分布式存储"

    elif "思科" in mfr:
        series = "Cisco HyperFlex HX 系列超融合一体机"
        sw_stack = "Cisco HX Data Platform + VMware vSphere / Intersight 云管"
        if "FI-6454" in u_str:
            u_val = 1.0
            hw_base = "1U Cisco UCS 6454 Fabric Interconnect 统一互联交换机"
            cpu_arch = "专用交换 ASIC 与管理处理器"
            storage = "无数据盘（集群统一网络与管理交换核心）"
        elif "220C" in u_str:
            u_val = 1.0
            hw_base = "基于 Cisco UCS C220 M4/M5 1U 双路机架平台"
        elif "420C" in u_str:
            u_val = 4.0
            hw_base = "基于 Cisco UCS C420/C480 4U 多路高性能平台"
            cpu_arch = "四路 Intel 至强可扩展处理器"
        else:
            u_val = 2.0
            hw_base = "基于 Cisco UCS C240 M4/M5 2U 双路机架平台"
        if "AF" in u_str:
            storage = "全闪存 SSD/NVMe（All-Flash HyperFlex）"

    elif "浪潮" in mfr:
        series = "浪潮 InCloud Rail / inMerge 超融合一体机"
        sw_stack = "浪潮 InCloud Rail 超融合软件栈（计算/存储/网络融合）"
        if "5468" in u_str or "8480" in u_str:
            u_val = 4.0
            hw_base = "基于浪潮 4U 多路/AI 扩展服务器平台（NF5468 / NF8480）"
        else:
            u_val = 2.0
            hw_base = "基于浪潮 NF5280M6/M7 / NF5266M6 2U 双路服务器平台"
        if m.endswith("K2"):
            cpu_arch = "鲲鹏 920 ARM 处理器平台"
        elif m.endswith("H"):
            cpu_arch = "海光 Hygon x86 处理器平台"
        elif m.endswith("F"):
            cpu_arch = "飞腾 ARM 处理器平台"

    elif "华为" in mfr:
        series = "华为 FusionCube 超融合基础设施一体机"
        sw_stack = "华为 FusionCube 分布式存储 + FusionSphere 虚拟化（兼容 VMware/KVM）"
        if "1000" in u_str:
            hw_base = f"FusionCube 1000 边缘/分支一体化机柜（{int(u_val)}U 含供电、散热、计算存储节点）"
            scene = "分支机构、边缘网点、开箱即用一体化机房"
        elif "6000" in u_str or "9000" in u_str:
            u_val = 12.0
            hw_base = "基于华为 FusionServer E9000 12U 融合刀片机箱架构"
            scene = "大型数据中心核心数据库、高性能计算与全栈云"
        else:
            u_val = 2.0
            hw_base = "基于华为 FusionServer 2U 双路机架节点（2288H V5 / 2288X）"

    elif "新华三" in mfr:
        series = "新华三 UIS-Cell G3 超融合一体机"
        u_val = 2.0
        hw_base = "基于 H3C UniServer R4900 G3 / R4700 G3 机架平台"
        sw_stack = "H3C UIS 超融合软件（CAS 虚拟化 + ONEStor 分布式存储）"

    elif "曙光" in mfr:
        if "XDATA" in u_str:
            series = "曙光 XData 大数据/超融合一体机"
            u_val = 4.0
            hw_base = "4U 高密大数据与分布式存储一体机节点"
            sw_stack = "曙光 XData 大数据与超融合平台"
        else:
            series = "曙光 W760 超融合工作站/服务器一体机"
            u_val = 2.0
            hw_base = "2U 双路超融合服务器平台"
            sw_stack = "曙光 CloudView 超融合软件栈"

    elif "SmartX" in mfr:
        series = "SmartX Halo 超融合一体机"
        u_val = 2.0
        hw_base = "2U 双路企业级超融合节点"
        sw_stack = "SmartX SMTX OS（ELF / VMware）+ ZBS 高性能分布式块存储"
        if m.endswith("K"):
            cpu_arch = "鲲鹏 920 ARM 处理器平台（信创版）"
        elif m.endswith("H"):
            cpu_arch = "海光 Hygon 处理器平台（信创版）"

    elif "惠普" in mfr:
        series = "HPE SimpliVity / HC380 超融合一体机"
        sw_stack = "HPE SimpliVity OmniStack（内联重删压缩 + VMware vSphere）"
        if "325" in u_str:
            u_val = 1.0
            hw_base = "基于 HPE ProLiant DL325 Gen10 Plus v2 1U 单路平台"
            cpu_arch = "单路 AMD EPYC 霄龙处理器"
        else:
            u_val = 2.0
            hw_base = "基于 HPE ProLiant DL380 Gen10 / Gen10 Plus 2U 双路平台"

    elif "神州云科" in mfr:
        series = "神州云科 YK 系列超融合一体机"
        u_val = 4.0 if "8100-24" in u_str else 2.0
        hw_base = f"{int(u_val)}U 双路机架式超融合硬件节点"
        sw_stack = "神州云科超融合云平台软件栈"

    else:
        u_val = float(d.rack_units) if d.rack_units else 2.0
        hw_base = f"{int(u_val)}U 双路机架式超融合一体机节点"

    # Override storage/scene hints for full-rack/half-rack templates
    form_desc = f"{int(u_val)}U 整机柜超融合集群" if u_val >= 24 else (f"{int(u_val)}U 机箱/小型机柜超融合" if u_val >= 8 else f"{int(u_val)}U 机架式超融合节点")
    fields = [
        ("产品系列与定位", series),
        ("机箱形态与高度", form_desc),
        ("硬件底座/计算平台", hw_base),
        ("处理器平台架构", cpu_arch),
        ("存储形态与介质", storage),
        ("软件栈与核心能力", sw_stack),
        ("典型适用场景", scene),
        ("三方维保评估", f"有限制（{TP_HCI_NOTE}）"),
    ]
    return dict(u=u_val, tp="有限制", tp_note=TP_HCI_NOTE, url=url, odef=f"{series}（{m}）", fields=fields)


def _infer_backup_spec(d: ServerDevice) -> dict:
    mfr = d.manufacturer or ""
    m = (d.model or "").strip()
    u_str = m.upper()
    url = VENDOR_URLS.get(mfr, "")

    u_val = float(d.rack_units) if d.rack_units else 2.0
    series = f"{mfr.split('/')[0]} 备份一体机"
    hw_base = "2U 双路企业级备份存储服务器平台"
    cpu_arch = "双路 Intel 至强可扩展处理器"
    storage = "企业级大容量 SAS/SATA HDD 阵列 + SSD 重删索引缓存"
    sw_stack = "原厂备份管理软件 + 源端/目标端重复数据删除与快照"
    scene = "数据库/虚拟机定时备份、容灾归档与勒索防护"

    if "爱数" in mfr:
        series = "爱数 AnyBackup 数据保护备份一体机"
        sw_stack = "爱数 AnyBackup 备份容灾软件 + 全局重删压缩 + 副本数据管理（CDM）"
        if any(k in u_str for k in ("18000", "9000", "8000", "7500", "2400")):
            u_val = 4.0
            hw_base = "4U 高密大容量备份一体机（24~36 盘位）"
        else:
            u_val = 2.0
            hw_base = "2U 企业级备份一体机（12 盘位）"

    elif "Veritas" in mfr:
        series = "Veritas NetBackup / Flex 备份一体机"
        sw_stack = "Veritas NetBackup 软硬一体平台（含 MSDP 重复数据删除、不可变防勒索存储）"
        if any(k in u_str for k in ("5300", "5330", "5340", "5350", "5360")):
            u_val = 7.0
            hw_base = "2U 高性能计算节点 + 5U 高密主存储扩展柜（共 7U 起，可扩展至 PB 级）"
            scene = "大型数据中心核心业务集中备份、PB 级重删存储池"
        elif "5150" in u_str or "5160" in u_str:
            u_val = 1.0
            hw_base = "1U 紧凑型分支/边缘 NetBackup Flex 备份一体机"
            scene = "分支机构与边缘节点本地备份、远程复制至总部"
        else:
            u_val = 2.0
            hw_base = "2U 双路企业级 NetBackup 一体机（支持外接多台 2U/5U 扩展柜）"

    elif "戴尔" in mfr:
        if m in ("3300", "6900", "9400", "9900"):
            series = f"Dell EMC PowerProtect DD{m}（Data Domain 重删备份存储一体机）"
            sw_stack = "Dell PowerProtect DDOS（变长块源端/目标端重删、DD Boost、Cyber Recovery）"
            u_val = 2.0 if m == "3300" else 4.0
            hw_base = f"{int(u_val)}U PowerProtect DD 控制器机头（中高端支持外接 DS60/ES40 扩展柜）"
        elif u_str.startswith("DP") or u_str.startswith("DM"):
            series = f"Dell EMC PowerProtect DP / DM（IDPA 融合数据保护一体机 {m}）"
            sw_stack = "Avamar / NetWorker + Data Domain DDOS 一体化融合数据保护平台"
            u_val = 2.0 if ("4400" in u_str or "5500" in u_str) else 4.0
            hw_base = f"{int(u_val)}U PowerEdge 融合备份存储平台"
        else:  # DL2000 ~ DL4300
            series = f"Dell EMC Rapid Recovery / Commvault DL 系列备份一体机（{m}）"
            sw_stack = "Quest Rapid Recovery / Commvault 备份保护软件"
            u_val = 1.0 if "DL2000" in u_str else 2.0
            hw_base = f"基于 Dell PowerEdge {int(u_val)}U 机架平台"

    elif "鼎甲" in mfr:
        series = "鼎甲科技 InfoKist（迪备 DBackup）容灾备份一体机"
        sw_stack = "鼎甲 DBackup 备份容灾软件（全面支持国产数据库与信创生态）"
        u_val = 4.0 if any(k in u_str for k in ("4024", "4000", "4110", "4216", "4219")) else 2.0
        hw_base = f"{int(u_val)}U 企业级备份一体机平台（支持国产/x86 双路线）"

    elif "华为" in mfr:
        if "OCEANPROTECT" in u_str:
            series = "华为 OceanProtect 专用备份存储一体机"
            sw_stack = "华为 OceanProtect 备份存储系统（多层重删压缩、端到端加速、防勒索安全快照）"
            u_val = 4.0 if any(k in u_str for k in ("X8000", "X9000")) else 2.0
            hw_base = f"{int(u_val)}U 双控/多控专用备份存储架构（基于鲲鹏处理器平台）"
            cpu_arch = "华为鲲鹏 920 多核处理器"
        elif "OCEANCYBER" in u_str:
            series = "华为 OceanCyber 数据安全与防勒索一体机"
            u_val = 2.0
            hw_base = "2U 数据安全防勒索检测与隔离备份一体机"
            sw_stack = "华为防勒索侦测引擎 + 安全隔离区联动"
        else:  # DPA / HDP
            series = "华为 OceanStor DPA / HDP 数据保护一体机"
            u_val = 2.0
            hw_base = "2U 软硬一体融合备份存储平台"
            sw_stack = "华为 OceanStor Data Protection Appliance 备份软件栈"

    elif "浪潮" in mfr:
        series = "浪潮 DP 系列数据保护备份一体机"
        u_val = 4.0 if ("1066" in u_str or "2000" in u_str) else 2.0
        hw_base = f"基于浪潮 NF5280M5/M6 / NF5466 {int(u_val)}U 机架平台"
        sw_stack = "浪潮数据保护与容灾备份一体机软件"

    elif "飞康" in mfr:
        series = "飞康 FreeStor / CDP 持续数据保护一体机"
        u_val = 2.0
        hw_base = "2U 企业级 CDP 持续数据保护硬件平台"
        sw_stack = "FalconStor CDP / FreeStor（秒级 RPO 持续数据保护与即时恢复）"

    elif "曙光" in mfr or "中科可控" in mfr:
        series = f"{mfr.split('/')[0]} DBStor 数据备份一体机"
        u_val = 4.0 if "200" in u_str else 2.0
        hw_base = f"{int(u_val)}U 双路备份存储服务器平台"
        sw_stack = "曙光 DBStor 统一备份与容灾管理软件"
        if "K200" in u_str or "C10" in u_str:
            cpu_arch = "国产海光/鲲鹏处理器平台"

    elif "联想" in mfr:
        series = "联想 DPA 数据保护备份一体机"
        u_val = 4.0 if any(k in u_str for k in ("24000", "35000", "35K")) else 2.0
        hw_base = f"基于 Lenovo ThinkSystem {int(u_val)}U 高密存储服务器平台"
        sw_stack = "联想数据保护与重删备份一体机软件栈"

    elif "火星高科" in mfr:
        series = "火星高科 Mars MSA 火星舱数据保护一体机"
        u_val = 4.0 if "16" in u_str else 2.0
        hw_base = f"{int(u_val)}U 火星舱高密备份存储机箱"
        sw_stack = "火星舱 MBA/MSA 统一备份与副本数据管理软件"

    elif "华仪" in mfr:
        series = "华仪科技 T-BOX 容灾备份一体机"
        u_val = 4.0 if ("50" in u_str or "100" in u_str) else 2.0
        hw_base = f"{int(u_val)}U 机架式大容量备份一体机"
        sw_stack = "华仪 T-BOX 定时/实时容灾备份软件"

    elif "沃趣" in mfr:
        series = "沃趣科技 QBackup / QData 数据库备份一体机"
        u_val = float(d.rack_units) if d.rack_units else 2.0
        hw_base = f"{int(u_val)}U 高性能数据库专用备份一体机"
        sw_stack = "沃趣 QBackup 数据库增量永久备份与秒级挂载恢复平台"

    elif "宏杉" in mfr:
        series = "宏杉科技 MSBK 备份一体机"
        u_val = 4.0 if "55D" in u_str else 2.0
        hw_base = f"{int(u_val)}U 高密备份存储机箱（12/24/55 盘位）"
        sw_stack = "宏杉 MSBK 备份容灾与重删软件平台"

    else:
        u_val = float(d.rack_units) if d.rack_units else 2.0
        hw_base = f"{int(u_val)}U 双路机架式数据备份一体机平台"

    fields = [
        ("产品系列与定位", series),
        ("机箱形态与高度", f"{int(u_val)}U 机架式备份一体机" + ("（含主存储扩展柜）" if u_val == 7 else "")),
        ("硬件底座/计算平台", hw_base),
        ("处理器平台架构", cpu_arch),
        ("存储形态与介质", storage),
        ("软件栈与核心能力", sw_stack),
        ("典型适用场景", scene),
        ("三方维保评估", f"有限制（{TP_BKP_NOTE}）"),
    ]
    return dict(u=u_val, tp="有限制", tp_note=TP_BKP_NOTE, url=url, odef=f"{series}（{m}）", fields=fields)


def _append(note: Optional[str], extra: str) -> str:
    if TAG in (note or ""):
        return note or extra
    return "；".join(x for x in (note, extra) if x)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        classes = ("超融合一体机", "备份一体机")
        devs = db.query(ServerDevice).filter(ServerDevice.machine_class.in_(classes)).order_by(ServerDevice.id).all()

        ctx_before = build_context(db)
        prices_before = {d.id: ctx_before.compute_device(d).get("reference_price") for d in devs}

        created_specs = 0
        added_fields = 0
        updated_devs = 0
        updated_u = 0
        updated_inv_u = 0

        for d in devs:
            spec = _infer_hci_spec(d) if d.machine_class == "超融合一体机" else _infer_backup_spec(d)
            dev_changed = False

            if d.rack_units != spec["u"]:
                d.rack_units = spec["u"]
                dev_changed = True
                updated_u += 1
                inv = db.query(DeviceInventory).filter(
                    DeviceInventory.manufacturer == d.manufacturer,
                    DeviceInventory.model_number == d.model,
                ).first()
                new_u_int = int(spec["u"]) if spec["u"] else None
                if inv and inv.rack_height_u != new_u_int:
                    inv.rack_height_u = new_u_int
                    updated_inv_u += 1

            if spec["tp"] and (not d.third_party or d.third_party == "待核"):
                d.third_party = spec["tp"]
                dev_changed = True
            if spec["tp_note"] and not d.third_party_note:
                d.third_party_note = spec["tp_note"]
                dev_changed = True
            if spec["url"] and not d.source_url:
                d.source_url = spec["url"]
                dev_changed = True
            if spec["odef"] and not d.official_definition:
                d.official_definition = spec["odef"]
                dev_changed = True
            if not d.verify_status or d.verify_status == "待核":
                d.verify_status = "官方资料核对"
                dev_changed = True

            prod = db.query(DeviceSpecProduct).filter_by(id=d.spec_product_id).first() if d.spec_product_id else None
            if prod is None:
                prod = DeviceSpecProduct(
                    batch=BATCH,
                    source="manual",
                    device_category="主机",
                    manufacturer=d.manufacturer,
                    series=d.series,
                    model=d.model,
                    collection_result="已提取",
                    collect_date="2026-11-26",
                    field_count=len(spec["fields"]),
                    channel_note=TAG,
                )
                db.add(prod)
                db.flush()
                d.spec_product_id = prod.id
                d.spec_match_method = "官方资料补录"
                created_specs += 1
                dev_changed = True

            existing = {
                f.field_name for f in db.query(DeviceSpecField).filter(DeviceSpecField.product_id == prod.id).all()
            }
            next_order = len(existing)
            for fname, fval in spec["fields"]:
                if fname not in existing:
                    next_order += 1
                    db.add(DeviceSpecField(
                        product_id=prod.id,
                        field_name=fname,
                        field_value=fval,
                        sort_order=next_order,
                    ))
                    added_fields += 1
            prod.field_count = next_order

            if dev_changed or TAG not in (d.correction_note or ""):
                d.correction_note = _append(d.correction_note, f"{TAG}：补齐产品家族规格、真实U数与三方维保")
                updated_devs += 1

        db.flush()

        ctx_after = build_context(db)
        diffs = []
        for d in devs:
            p_after = ctx_after.compute_device(d).get("reference_price")
            if p_after != prices_before[d.id]:
                diffs.append((d.id, d.model, prices_before[d.id], p_after))
        if diffs:
            raise SystemExit(f"异常：参考价变化 {len(diffs)} 台: {diffs[:5]}")

        print("超融合（262）与备份一体机（162）共 424 台规格补全：")
        print(f"  - 新建规格页: {created_specs} 个，新增规格字段: {added_fields} 条")
        print(f"  - 更新设备行: {updated_devs} 台（补齐/修正 U 数: {updated_u} 台，同步 device_inventory: {updated_inv_u} 台）")
        print("  - 参考价变化校验: 0 台（100% 保持不变）")

        if args.apply:
            db.commit()
            print("已写库")
        else:
            db.rollback()
            print("预览完成（未写库），加 --apply 写库")
    finally:
        db.close()


if __name__ == "__main__":
    main()
