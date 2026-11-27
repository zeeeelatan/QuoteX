"""部件全新价格表的规格清单（1.3a-3 ④，D-022/D-025）。

只覆盖在售代际 P6~P8：X86 服务器标准配置模板用到的规格（模板=是），
加上询价单常见的替代规格（模板=否），按采集批次拆成多个文件。

用法：python scripts/parts_spec_list.py
"""

import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "data", "数据治理", "部件价格")

# (规格ID, 部件类型, 规格, 适用代际, 模板用到)
SPECS = {
    "CPU_Intel": [
        ("CPU-I-P6-4310", "CPU", "Intel Xeon Silver 4310 12核", "P6", False),
        ("CPU-I-P6-4314", "CPU", "Intel Xeon Silver 4314 16核", "P6", False),
        ("CPU-I-P6-5318Y", "CPU", "Intel Xeon Gold 5318Y 24核", "P6", True),
        ("CPU-I-P6-6330", "CPU", "Intel Xeon Gold 6330 28核", "P6", False),
        ("CPU-I-P6-6338", "CPU", "Intel Xeon Gold 6338 32核", "P6", False),
        ("CPU-I-P6-8358", "CPU", "Intel Xeon Platinum 8358 32核", "P6", False),
        ("CPU-I-P7-4410Y", "CPU", "Intel Xeon Silver 4410Y 12核", "P7", False),
        ("CPU-I-P7-4416+", "CPU", "Intel Xeon Silver 4416+ 20核", "P7", False),
        ("CPU-I-P7-5418Y", "CPU", "Intel Xeon Gold 5418Y 24核", "P7", False),
        ("CPU-I-P7-6430", "CPU", "Intel Xeon Gold 6430 32核", "P7", True),
        ("CPU-I-P7-6448Y", "CPU", "Intel Xeon Gold 6448Y 32核", "P7", False),
        ("CPU-I-P7-8468", "CPU", "Intel Xeon Platinum 8468 48核", "P7", False),
        ("CPU-I-P7-5520+", "CPU", "Intel Xeon Gold 5520+ 28核（第五代）", "P7", False),
        ("CPU-I-P7-6530", "CPU", "Intel Xeon Gold 6530 32核（第五代）", "P7", False),
        ("CPU-I-P8-6517P", "CPU", "Intel Xeon 6 6517P 16核", "P8", False),
        ("CPU-I-P8-6737P", "CPU", "Intel Xeon 6 6737P 32核", "P8", True),
        ("CPU-I-P8-6747P", "CPU", "Intel Xeon 6 6747P 48核", "P8", False),
        ("CPU-I-P8-6767P", "CPU", "Intel Xeon 6 6767P 64核", "P8", False),
    ],
    "CPU_AMD_单路_四路": [
        ("CPU-A-P6-7313", "CPU", "AMD EPYC 7313 16核", "P6", False),
        ("CPU-A-P6-7443", "CPU", "AMD EPYC 7443 24核", "P6", False),
        ("CPU-A-P6-7543", "CPU", "AMD EPYC 7543 32核", "P6", False),
        ("CPU-A-P7-9124", "CPU", "AMD EPYC 9124 16核", "P7", False),
        ("CPU-A-P7-9254", "CPU", "AMD EPYC 9254 24核", "P7", False),
        ("CPU-A-P7-9354", "CPU", "AMD EPYC 9354 32核", "P7", False),
        ("CPU-A-P7-9454", "CPU", "AMD EPYC 9454 48核", "P7", False),
        ("CPU-A-P8-9135", "CPU", "AMD EPYC 9135 16核", "P8", False),
        ("CPU-A-P8-9255", "CPU", "AMD EPYC 9255 24核", "P8", False),
        ("CPU-A-P8-9355", "CPU", "AMD EPYC 9355 32核", "P8", False),
        ("CPU-A-P8-9455", "CPU", "AMD EPYC 9455 48核", "P8", False),
        ("CPU-H-P7-7380", "CPU", "海光 Hygon 7380 32核", "P7", False),
        ("CPU-1S-P6-E2314", "CPU", "Intel Xeon E-2314 4核（单路）", "P6", True),
        ("CPU-1S-P7-E2434", "CPU", "Intel Xeon E-2434 4核（单路）", "P7", True),
        ("CPU-1S-P8-6300", "CPU", "Intel Xeon 6315P 4核（单路，Xeon 6300 系列入门型号）", "P8", True),
        ("CPU-4S-P6-6330H", "CPU", "Intel Xeon Gold 6330H 24核（四路，Cooper Lake）", "P6", True),
        ("CPU-4S-P7-8444H", "CPU", "Intel Xeon Platinum 8444H 16核（四路）", "P7", True),
        ("CPU-4S-P7-8460H", "CPU", "Intel Xeon Platinum 8460H 40核（四路）", "P7", False),
        ("CPU-4S-P8-6700P4S", "CPU", "Intel Xeon 6 6748P 48核（四路/八路）", "P8", True),
    ],
    "内存": [
        ("MEM-D4-3200-16", "内存", "DDR4-3200 RDIMM 16GB", "P6", False),
        ("MEM-D4-3200-32", "内存", "DDR4-3200 RDIMM 32GB", "P6", True),
        ("MEM-D4-3200-64", "内存", "DDR4-3200 RDIMM 64GB", "P6", False),
        ("MEM-D5-4800-16", "内存", "DDR5-4800 RDIMM 16GB", "P7", False),
        ("MEM-D5-4800-32", "内存", "DDR5-4800 RDIMM 32GB", "P7", True),
        ("MEM-D5-4800-64", "内存", "DDR5-4800 RDIMM 64GB", "P7", False),
        ("MEM-D5-5600-32", "内存", "DDR5-5600 RDIMM 32GB", "P7", False),
        ("MEM-D5-5600-64", "内存", "DDR5-5600 RDIMM 64GB", "P7", False),
        ("MEM-D5-6400-32", "内存", "DDR5-6400 RDIMM 32GB", "P8", False),
        ("MEM-D5-6400-64", "内存", "DDR5-6400 RDIMM 64GB", "P8", True),
        ("MEM-D5-6400-96", "内存", "DDR5-6400 RDIMM 96GB", "P8", False),
        ("MEM-D5-UDIMM-16", "内存", "DDR5-4800 ECC UDIMM 16GB（单路服务器）", "P7", False),
        ("MEM-D4-UDIMM-16", "内存", "DDR4-3200 ECC UDIMM 16GB（单路服务器）", "P6", False),
    ],
    "硬盘": [
        ("HDD-SAS10K-1.2T", "硬盘", "2.5寸 SAS 1.2TB 10K", "P6-P8", False),
        ("HDD-SAS10K-2.4T", "硬盘", "2.5寸 SAS 2.4TB 10K", "P6-P7", True),
        ("HDD-NLSAS-4T", "硬盘", "3.5寸 NL-SAS 4TB 7.2K", "P6-P8", False),
        ("HDD-NLSAS-8T", "硬盘", "3.5寸 NL-SAS 8TB 7.2K", "P6-P8", True),
        ("HDD-NLSAS-12T", "硬盘", "3.5寸 NL-SAS 12TB 7.2K", "P6-P8", False),
        ("HDD-NLSAS-16T", "硬盘", "3.5寸 NL-SAS 16TB 7.2K", "P6-P8", False),
        ("HDD-NLSAS-20T", "硬盘", "3.5寸 NL-SAS 20TB 7.2K", "P7-P8", False),
        ("HDD-SATA-2T", "硬盘", "3.5寸 SATA 企业级 2TB 7.2K", "P6-P8", True),
        ("SSD-SATA-480", "硬盘", "2.5寸 SATA 企业级 SSD 480GB", "P6-P8", True),
        ("SSD-SATA-960", "硬盘", "2.5寸 SATA 企业级 SSD 960GB", "P6-P8", False),
        ("SSD-SATA-1.92T", "硬盘", "2.5寸 SATA 企业级 SSD 1.92TB", "P6-P8", False),
        ("SSD-SATA-3.84T", "硬盘", "2.5寸 SATA 企业级 SSD 3.84TB", "P6-P8", False),
        ("SSD-SAS-1.92T", "硬盘", "2.5寸 SAS 企业级 SSD 1.92TB", "P6-P8", False),
        ("SSD-SAS-3.84T", "硬盘", "2.5寸 SAS 企业级 SSD 3.84TB", "P6-P8", False),
        ("SSD-NVMe-1.92T", "硬盘", "U.2 NVMe 企业级 SSD 1.92TB", "P6-P8", False),
        ("SSD-NVMe-3.84T", "硬盘", "U.2 NVMe 企业级 SSD 3.84TB", "P6-P8", True),
        ("SSD-NVMe-7.68T", "硬盘", "U.2 NVMe 企业级 SSD 7.68TB", "P6-P8", False),
        ("SSD-M2SATA-480", "硬盘", "M.2 SATA 企业级 SSD 480GB（系统盘）", "P6", True),
        ("SSD-M2NVMe-480", "硬盘", "M.2 NVMe 企业级 SSD 480GB（系统盘）", "P7", True),
        ("SSD-M2NVMe-960", "硬盘", "M.2 NVMe 企业级 SSD 960GB（系统盘）", "P8", True),
    ],
    "板卡_电源": [
        ("RAID-2G", "RAID卡", "RAID卡 8口 2GB缓存（如 Broadcom 9460-8i）", "P6", False),
        ("RAID-4G", "RAID卡", "RAID卡 8口 4GB缓存（如 Broadcom 9560-8i）", "P6-P7", True),
        ("RAID-8G", "RAID卡", "RAID卡 16口 8GB缓存（如 Broadcom 9560-16i / 9670W-16i）", "P8", True),
        ("HBA-8i", "HBA卡", "SAS HBA卡 8口（如 Broadcom 9500-8i）", "P6-P8", False),
        ("NIC-1G-4P", "网卡", "千兆电口 4口网卡（如 Intel I350-T4）", "P6-P8", False),
        ("NIC-10G-2P", "网卡", "万兆光口 双口网卡（如 Intel X710-DA2）", "P6-P8", False),
        ("NIC-25G-2P", "网卡", "25G光口 双口网卡（如 Intel E810-XXVDA2 / Mellanox CX-6 Lx）", "P6-P8", True),
        ("NIC-100G-2P", "网卡", "100G光口 双口网卡（如 Mellanox CX-6 Dx / Intel E810-CQDA2）", "P7-P8", False),
        ("FC-32G-2P", "FC HBA卡", "32Gb FC 双口HBA卡（如 Emulex LPe32002 / QLogic QLE2772）", "P6-P8", False),
        ("PSU-800", "电源", "服务器热插拔电源 800W 白金", "P6-P8", False),
        ("PSU-1200", "电源", "服务器热插拔电源 1200W 白金", "P6", True),
        ("PSU-1400", "电源", "服务器热插拔电源 1300~1400W 白金/钛金", "P7", True),
        ("PSU-1600", "电源", "服务器热插拔电源 1500~1600W 白金/钛金", "P8", True),
        ("PSU-2000", "电源", "服务器热插拔电源 2000W 钛金", "P7-P8", False),
        ("PSU-2700", "电源", "服务器热插拔电源 2700W 钛金（GPU服务器）", "P7-P8", False),
    ],
    "准系统": [
        (f"BB-{form}-{gen}", "准系统", f"{form}准系统（机箱+主板+风扇+背板，不含CPU/内存/硬盘/板卡，{label}）", gen, True)
        for gen, label in (("P6", "第三代至强可扩展/EPYC 7003 平台"),
                           ("P7", "第四/五代至强可扩展/EPYC 9004 平台"),
                           ("P8", "至强6/EPYC 9005 平台"))
        for form in ("单路", "1U双路", "2U双路", "塔式双路", "四路", "GPU服务器4U(8卡位)", "存储型4U(24~36盘位)",
                     "高密2U4节点(整机框+4节点)", "刀片节点")
    ],
}


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    total = 0
    for batch, rows in SPECS.items():
        data = [{"规格ID": i, "部件类型": t, "规格": s, "适用代际": g, "模板用到": "是" if u else "否"} for i, t, s, g, u in rows]
        with open(os.path.join(OUT_DIR, f"spec_{batch}.json"), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        total += len(data)
        print(batch, len(data))
    print("合计", total)


if __name__ == "__main__":
    main()
