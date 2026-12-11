#!/usr/bin/env python3
"""v0.5.193 任务 11（存储设备 3,412 台）规格参数、出处标明与存储定价模型校准回灌脚本。

严格遵循 Spec-First 与数据库变更 SOP（幂等、可预览、可重跑）：
1. 规格库（device_spec_product / device_spec_field）回灌与出处标明：
   - 对 Sheet A 中全部带有效 A/B 级官方 URL 的型号（1,946 台），补全/升级
     `page_url`、`site`、`channel_type`、`collect_date`、`collection_result='已提取'`、`pdf_filename`；
   - 在 `device_spec_field` 下幂等写入「任务11官方核实规格」分组（保留原有抓取字段），
     重算 `field_count`，并关联 `storage_device.spec_product_id`。
2. 存储设备硬件参数（rack_units / max_drives / port_count）与核实状态（verify_status）校验更新。
3. 存储部件单价校准（Sheet B）：
   - `P_STO_HDD_NLSAS8` 由 2,600 元校准为 3,100 元（对齐 CDW Seagate Exos 7E10 8TB SAS 公开渠道价）；
   - `STO-SSD-NVME384` / `STO-SSD-SAS384` / `STO-CTL-AFA-H` 等保留国内成交行业基准，防止美区目录溢价或含软整机中标价拉爆全闪模板，并补充 A/B 级官方出处与审核备注。
4. 基于官方规格的模板错挂纠偏与跨品类非存储归档（Sheet A + C + D）：
   - 归档 4 台 HPE NonStop 容错主机（NB56000 / NS2300&2400 / NS3 X1 / NS7 X1）；
   - 对官方已核实存在跨品类错挂或明显档位错挂的型号（如磁带误挂阵列/分布式、扩展柜误挂双控阵列、FC/IB 导向器误挂盒式交换机、机架 NAS 误挂桌面 NAS、全闪/混闪互错、Sheet D 核实改模板项）进行精准改挂。

用法：
    backend/venv/bin/python backend/scripts/apply_task11_storage_calibration_20261127.py           # 预览
    backend/venv/bin/python backend/scripts/apply_task11_storage_calibration_20261127.py --apply   # 落库
"""
from __future__ import annotations

import argparse
import re
import statistics
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse

import openpyxl

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.database import SessionLocal
from app.storage_pricing.tier_templates import classify_netapp_e_series, classify_reason_prefix
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct
from app.models.storage_pricing import (
    StorageDevice,
    StoragePricingParam,
    StoragePricingPart,
    StoragePricingTemplate,
)
from app.storage_pricing.controller_spec import parse_controller_spec
from app.storage_pricing.engine import load_storage_context

XLSX_RESULT = (
    ROOT
    / "pilot"
    / "采集任务_20261126"
    / "11_存储设备校准采集_evidence"
    / "11_存储设备规格参数与价格校准采集_结果_2026-11-26.xlsx"
)
COLLECT_DATE = "2026-11-26"
SPEC_SECTION = "任务11官方核实规格"

DOMAIN_SITE_MAP = [
    ("delltechnologies.com", "戴尔官网"),
    ("dell.com", "戴尔官网"),
    ("emc.com", "Dell EMC 官网"),
    ("hpe.com", "HPE 官网"),
    ("hp.com", "HP 官网"),
    ("huawei.com", "华为官网"),
    ("redbooks.ibm.com", "IBM Redbooks（官方技术文档）"),
    ("ibm.com", "IBM 官网"),
    ("netapp.com", "NetApp 官网"),
    ("hitachivantara.com", "日立 Vantara 官网"),
    ("hds.com", "日立官网"),
    ("oracle.com", "Oracle 官网"),
    ("lenovopress.lenovo.com", "Lenovo Press（全球官网）"),
    ("lenovo.com", "联想官网"),
    ("h3c.com", "新华三官网"),
    ("ieisystem.com", "浪潮信息官网"),
    ("inspur.com", "浪潮官网"),
    ("synology.com", "群晖官网"),
    ("qnap.com", "威联通官网"),
    ("broadcom.com", "Broadcom / Brocade 官网"),
    ("cisco.com", "Cisco 官网"),
    ("nvidia.com", "NVIDIA 官网"),
    ("fujitsu.com", "富士通官网"),
    ("quantum.com", "昆腾官网"),
    ("infortrend.com", "普安科技官网"),
    ("sugon.com", "中科曙光官网"),
    ("zte.com.cn", "中兴官网"),
    ("marvell.com", "Marvell / QLogic 官网"),
    ("purestorage.com", "Pure Storage 官网"),
    ("supermicro.com", "Supermicro 官网"),
    ("netgear.com", "NETGEAR 官网"),
    ("asustor.com", "华芸官网"),
    ("thecus.com", "色卡司官网"),
    ("buffalo", "巴法络官网"),
    ("wdc.com", "西部数据官网"),
    ("seagate.com", "希捷官网"),
    ("cdw.com", "CDW（授权渠道）"),
    ("web.archive.org", "官网历史归档（Wayback）"),
]


def infer_site(url: str, mfr: str) -> str:
    try:
        host = (urlparse(url).netloc or "").lower()
    except Exception:
        host = ""
    for dom, label in DOMAIN_SITE_MAP:
        if dom in host:
            return label
    if host:
        return f"厂商/公开站点（{host}）"
    return f"{mfr.split('/')[0]}官网" if mfr else "厂商官网"


def _strip_negation_clauses(txt: str) -> str:
    """剥离「不把/不得/非/不同于/不可当作/切勿」等否定与对比子句，避免误提取其他机型参数。"""
    if not txt:
        return ""
    # 按句号/分号拆句，丢弃以否定/对比/警告开头的整句，或截断句内否定子句
    parts = re.split(r"[。；;]+", txt)
    kept = []
    for seg in parts:
        s = seg.strip()
        if not s:
            continue
        if re.match(r"^(?:不把|不得|不要把|不可|不同于|非把|切勿|不套|家族行不写入|本数据页未单独给出|未单独给出|未写本机盘位)", s):
            continue
        # 句内剥离否定子句
        s = re.sub(r"(?:不把|不得|不要把|不同于|非把|不可当作|不套到|切勿)[^，,。；;）)]*", "", s)
        s = re.sub(r"[（(][^（）()]*(?:不可当作|非单一|不臆测|不把|不得)[^（）()]*[）)]", "", s)
        s = s.strip()
        if s:
            kept.append(s)
    return "。".join(kept)


def parse_rack_u(txt: str) -> float | None:
    if not txt:
        return None
    if any(k in txt for k in ("家族行不写入单一 U 数", "家族行不写入单一U数", "不写入单一 U 数", "非单一控制器机箱 U 数")):
        return None
    # 过滤《40U Cabinet Installation Guide》等书名/机柜文档标题中的 U 数
    cleaned = re.sub(r"《[^》]*》", " ", txt)
    cleaned = re.sub(r"\b\d{2}\s*[Uu]\s+Cabinet\b[^，。；;]*", " ", cleaned, flags=re.IGNORECASE)
    cleaned = _strip_negation_clauses(cleaned)
    m = re.search(r"(?<!\d)(\d{1,2})\s*[Uu](?![A-Za-z])", cleaned)
    if m:
        v = int(m.group(1))
        if 1 <= v <= 48:
            return float(v)
    return None


def _check_drive_rack_consistency(drives: int, rack_u: float | None) -> bool:
    """物理一致性校验：防止把整机扩展盘数或外部磁盘柜数误填为单框盘位。"""
    if drives < 1 or drives > 108:
        return False
    if rack_u is None:
        return True
    u = int(round(rack_u))
    if u == 1 and drives > 16:
        return False
    if u == 2 and drives > 36:
        return False
    if u == 3 and drives > 60:
        return False
    return True


def parse_max_drives(txt: str, rack_u: float | None = None) -> float | None:
    if not txt:
        return None
    # 明确无本机盘位 / 家族汇总行 / 多子型号未定 / 不适用 / 仅系统盘+数据全在外接柜
    if any(k in txt for k in (
        "不适用", "无内置盘", "无本机盘位", "未单独给出控制框本机槽数",
        "官方Form Factor未写本机盘位", "按官方分型号", "SPE 无内置盘",
        "盘位在外接磁盘架", "磁盘在外部货架", "容量层在外接",
        "数据在外接磁盘柜", "数据盘在磁盘柜", "永久填充",
        "清单未给", "可能为2U",
    )):
        return None

    cleaned = _strip_negation_clauses(txt)
    if not cleaned:
        return None

    # 剥离对比句（如 AFF A400 的「同站 C250 会明确写 24 drive slots」）与扩展柜描述（如「扩展柜 2U12/2U25/4U24」）
    cleaned = re.sub(r"[（(][^（）()]*(?:同站|未列出内置盘位|扩展柜)[^（）()]*[）)]", " ", cleaned)
    cleaned = re.sub(r"(?:同站|未列出内置盘位|扩展柜)[^，,。；;]*", " ", cleaned)

    # 剥离启动盘/系统盘/OS盘（含紧随其后的括注如「2个为系统盘（2×3.5” NVMe）」）、外部货架/磁盘柜/磁盘框数、以及整系统级联扩展上限
    cleaned = re.sub(
        r"(?:其中|另含|另有|另配|外加|加上|\+)?\s*\d+\s*(?:块|个|×)?\s*(?:为|个)?[^，,。；;（）()]{0,12}(?:boot\s*drives?|启动盘|系统盘|OS\s*SSD|M\.2|引导盘)(?:\s*[（(][^（）()]*[）)])?[^，,。；;（）()]*",
        " ",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(
        r"(?:最多|最大|high-end最多|mid-range最多)?\s*\d+\s*(?:个|台)?\s*(?:磁盘柜|扩展柜|驱动器柜|磁盘框|硬盘框|盘框|驱动器框|货架|enclosures?|shel(?:f|ves)|机箱|DE\b|DAE\b)",
        " ",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(
        r"(?:可另接|可通过|经[A-Za-z0-9\-]+最多|两SAS口各可级联|系统最多|整机最多|最大支持硬盘数|Maximum\s+disk\s+drives|Up\s+to\s+\d+\s+drives\s+across|NS224|DS224|DS424|外部货架|外接磁盘|高密扩展托盘|扩展托盘|官方扩展最多)[^。；;]*",
        " ",
        cleaned,
        flags=re.IGNORECASE,
    )

    # 若未传入 rack_u，尝试从 drv_txt 自身提取 U 数用于物理一致性校验
    eff_u = rack_u
    if eff_u is None:
        m_u = re.search(r"(?<!\d)([1-5])\s*[Uu](?![A-Za-z])", cleaned)
        if m_u:
            eff_u = float(int(m_u.group(1)))

    # 1. 抽屉乘法：5×12、5 个抽屉×每抽屉 12 个
    for pat_mul in (
        r"(\d{1,2})\s*个?抽屉\s*[×xX*]\s*每抽屉\s*(\d{1,2})",
        r"(\d{1,2})\s*[×xX*]\s*(\d{1,2})\s*(?:[×xX*]\s*(?:2\.5|3\.5)|盘|个)",
    ):
        m = re.search(pat_mul, cleaned)
        if m:
            v = int(m.group(1)) * int(m.group(2))
            if _check_drive_rack_consistency(v, eff_u):
                return float(v)

    # 2. 形态直写：4U60 / 2U24 / 2U/24 drive / 1U12×NVMe / 5U84（不要求必须带「盘」字）
    m_all = list(re.finditer(
        r"(?<!\d)([1-5])\s*[Uu]\s*/?\s*(\d{1,3})(?=\s*(?:盘|×|x|X|\*|drives?|drive\b|slots?|bays?|SFF|LFF|NVMe|SSD|HDD|SAS|SATA|（|\(|$|[,，。；;、\s]))",
        cleaned,
        re.IGNORECASE,
    ))
    if m_all:
        valid_vals = []
        for m in m_all:
            u_local = float(int(m.group(1)))
            v = int(m.group(2))
            if _check_drive_rack_consistency(v, eff_u if eff_u is not None else u_local):
                valid_vals.append(v)
        if valid_vals:
            return float(max(valid_vals))

    # 3. 明确本机/单框 N×2.5/3.5/NVMe/SSD/HDD/SAS/SATA
    for pat in (
        r"(?:本机|单框|单机箱|机箱|控制框|控制柜|每框|每台[^，,。；;]{0,12}|支持)\s*(?:最多)?\s*(\d{1,3})\s*(?:块|个)?\s*[×xX*]\s*(?:2\.5|3\.5|NVMe|SSD|SFF|LFF|HDD|SAS|SATA)",
        r"(?<!\d)(\d{1,3})\s*[×xX*]\s*(?:2\.5|3\.5|NVMe|SSD|SFF|LFF|HDD|SAS|SATA)",
        r"(?:本机|单框|单机箱|每框)\s*(?:最多)?\s*(\d{1,3})\s*(?:块|个|盘|槽)",
    ):
        m = re.search(pat, cleaned, re.IGNORECASE)
        if m:
            v = int(m.group(1))
            if _check_drive_rack_consistency(v, eff_u):
                return float(v)

    # 4. 英文数字词（如 E5412: twelve 3.5-in. SAS drives / E5424: twenty-four 2.5-in. SAS drives）
    if re.search(r"\btwenty[- ]four\s+(?:2\.5|3\.5|8\.89|SAS|SATA|NVMe|SSD|HDD|drives?)", cleaned, re.IGNORECASE):
        if _check_drive_rack_consistency(24, eff_u):
            return 24.0
    if re.search(r"\btwelve\s+(?:2\.5|3\.5|8\.89|SAS|SATA|NVMe|SSD|HDD|drives?)", cleaned, re.IGNORECASE):
        if _check_drive_rack_consistency(12, eff_u):
            return 12.0

    # 5. 英文 60 drives / 60-drive / 24 drive slots / 24 SSD slots
    m = re.search(
        r"(?<!\d)(\d{1,3})\s*(?:-|\s+)(?:drives?|bays?|drive\s+slots?|SSD\s+slots?|NVMe\s+(?:drives?|slots?)|SAS\s+drives?)",
        cleaned,
        re.IGNORECASE,
    )
    if m:
        v = int(m.group(1))
        if _check_drive_rack_consistency(v, eff_u):
            return float(v)

    # 6. 兜底：最大/最多 N 块/个/盘/槽（排除磁盘柜/磁盘框/扩展柜/抽屉/控制器/节点等非盘单位）
    m = re.search(
        r"(?:最大|最多)\s*(\d{1,3})\s*(?:块|个|盘|槽)(?!\s*(?:磁盘柜|扩展柜|驱动器柜|磁盘框|硬盘框|盘框|驱动器框|货架|机箱|抽屉|控制器|节点|引擎|槽位|刀片|端口|口|电源|风扇))",
        cleaned,
    )
    if m:
        v = int(m.group(1))
        if _check_drive_rack_consistency(v, eff_u):
            return float(v)

    return None


def parse_port_count(txt: str, template_id: str | None = None) -> float | None:
    if not txt:
        return None
    if txt.startswith("不适用"):
        return None

    is_dir = (template_id in ("T-FC-DIR-M", "T-FC-DIR-H")) or any(
        k in txt for k in ("导向器", "刀片槽", "业务槽", "插槽", "线卡槽")
    )

    # 剥离 ICL 互联口数、PoD 增量步长、起配/基础配置口数与纯以太网/GbE口数，避免误提取
    cleaned = re.sub(r"另有\s*\d+\s*个[^，,。；;]*ICL[^，,。；;]*", " ", txt, flags=re.IGNORECASE)
    cleaned = re.sub(r"[（(]?\s*等效\s*\d+\s*口[^）)，,。；;]*[）)]?", " ", cleaned)
    cleaned = re.sub(r"\d+\s*(?:口|端口)\s*(?:增量|递增)|(?<!\d)\d+\s*-port\s+increment", " ", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"按\s*\d+\s*(?:口|端口)\s*递增[^，,。；;）)]*", " ", cleaned)

    if is_dir:
        # 对 FC 导向器严禁提取单刀片/单线卡口数或 ICL 口数
        dir_clean = re.sub(r"[（(][^（）()]*(?:刀片|线卡|叶片|ICL)[^（）()]*[）)]", " ", cleaned, flags=re.IGNORECASE)
        dir_clean = re.sub(r"[^，,。；;]*(?:刀片|线卡|叶片|ICL)[^，,。；;]*", " ", dir_clean, flags=re.IGNORECASE)
        # 剥离 "or a 512-port equivalent" 等含 ICL 等效口数表述，只提取真实 FC 端口
        dir_clean = re.sub(r"or\s+a?\s*\d{2,4}\s*-?\s*port\s+equivalent[^，,。；;）)]*", " ", dir_clean, flags=re.IGNORECASE)
        min_dir_ports = 192 if template_id == "T-FC-DIR-H" else 96
        for pat in (
            r"(?:满配最多|单机箱最多|最多|最大|up\s+to)\s*(\d{2,3})\s*(?:个|×\s*\d+\s*G(?:b|bps|b/s)?|\d+\s*-?\s*G(?:b|bps|bit/s)?\s*|口|端口|ports?)(?:口|端口|ports?)?",
            r"(?<!\d)(\d{3})\s*(?:个|×\s*\d+\s*G(?:b|bps|b/s)?|\d+\s*-?\s*G(?:b|bps|bit/s)?\s*|口|端口|ports?)(?:口|端口|ports?)?",
        ):
            vals = [int(m.group(1)) for m in re.finditer(pat, dir_clean, re.IGNORECASE)]
            valid = [v for v in vals if min_dir_ports <= v <= 1024]
            if valid:
                return float(max(valid))
        return None

    # 盒式 FC 交换机：先剥离「起配/基础型号/GbE」干扰，优先提取最大可扩展口数
    box_clean = re.sub(r"(?:基础型号|可从|默认|起步)?\s*\d{1,3}\s*(?:个)?\s*(?:口|端口)\s*起配", " ", cleaned)
    box_clean = re.sub(r"(?:最多|最大|\+)?\s*\d{1,3}\s*(?:个|×)?\s*(?:\d+\s*)?(?:GbE|10GbE|1GbE|GE|FCoE)[^，,。；;）)]*", " ", box_clean, flags=re.IGNORECASE)

    # 1. 范围 18–66 个 FC 端口 / 24–48 口 / 48-128 个端口 -> 取上限
    m_rng = re.search(
        r"(?<!\d)(\d{1,3})\s*[–\-~～至]\s*(\d{1,3})\s*(?:个\s*)?(?:FC\s*)?(?:口|端口|ports?)",
        box_clean,
        re.IGNORECASE,
    )
    if m_rng:
        hi = int(m_rng.group(2))
        if 4 <= hi <= 256:
            return float(hi)

    # 2. 可扩展至 / 扩至 / 最多 / 最大 / up to N 口（排除紧跟 GbE/GE 等非 FC 单位）
    for pat in (
        r"(?:可扩展至|扩展至|扩至|升级至|最多|最大|up\s+to)\s*(\d{1,3})\s*(?:个\s*(?:\d+\s*G\s*(?:FC|SFP\+?)?\s*)?(?:FC\s*)?(?:口|端口|ports?)|(?:口|端口|ports?)|×\s*\d+\s*G(?:b|bps)?\s*FC)",
    ):
        vals = [int(m.group(1)) for m in re.finditer(pat, box_clean, re.IGNORECASE)]
        valid = [v for v in vals if 4 <= v <= 256]
        if valid:
            return float(max(valid))

    # 3. 斜杠列表 48/72/96 个端口 -> 取最大值
    m_lst = re.search(r"((?:\d{1,3}\s*/\s*)+\d{1,3})\s*(?:个\s*)?(?:[\d/]+\s*G[a-z/]*\s*)?(?:FC\s*)?(?:口|端口|ports?)", box_clean, re.IGNORECASE)
    if m_lst:
        vals = [int(x) for x in re.findall(r"\d{1,3}", m_lst.group(1)) if 4 <= int(x) <= 256]
        if vals:
            return float(max(vals))

    # 4. 兜底：匹配 24×32Gb SFP+端口 / 固定 48 × 16 Gbps FC / 48 个 16 Gbit/sec 端口 / 32个4G FC端口 / 24 个 SFP+ 端口 / N口
    fallback_vals = []
    for pat in (
        r"(?<!\d)(\d{1,3})\s*[×xX*]\s*\d+\s*G(?:b|bps|bit/sec|b/s)?\s*(?:SFP\+?\s*)?(?:FC\s*)?(?:端口|口|FC)?",
        r"(?<!\d)(\d{1,3})\s*个\s*(?:通用\s*|独立\s*)?(?:(?:\d+(?:/\d+)*\s*G(?:b|bps|bit/sec|b/s)?\s*)?(?:SFP\+?\s*)?(?:FC|Fibre\s+Channel)?\s*)?(?:端口|口|ports?)",
        r"(?<!\d)(\d{1,3})\s*(?:口|端口|ports?)",
    ):
        for m in re.finditer(pat, box_clean, re.IGNORECASE):
            v = int(m.group(1))
            if 4 <= v <= 256:
                fallback_vals.append(v)
    if fallback_vals:
        return float(max(fallback_vals))
    return None


# 官方规格已核实但采集原文留空/模糊的定向补正（避免盲猜，仅限已核验型号）
VERIFIED_SPEC_OVERRIDES: dict[str, dict] = {
    "AFF A150": {"cache_gb": 64.0, "media_type": "SAS"},
    "AFF A200": {"cache_gb": 64.0, "media_type": "SAS"},
    "AFF A220": {"cache_gb": 64.0, "media_type": "SAS"},
    "AFF A250": {"cache_gb": 128.0, "media_type": "NVMe"},
}


def parse_cache_gb(txt: str, model: str = "") -> float | None:
    """从任务11「标准/最大缓存(GB)」提取系统/双控内存缓存上限（GB）。"""
    mu = (model or "").strip().upper()
    if mu in VERIFIED_SPEC_OVERRIDES and "cache_gb" in VERIFIED_SPEC_OVERRIDES[mu]:
        return VERIFIED_SPEC_OVERRIDES[mu]["cache_gb"]
    if not txt or any(k in txt for k in ("不适用", "无缓存", "未公布", "未列出")):
        return None

    # 剥离 NVRAM / Flash Cache / SSD 缓存 / L2 缓存 等非 DRAM 内存缓存段
    cleaned = re.sub(
        r"(?:\+|另含|另有|外加|含)?\s*\d+(?:\.\d+)?\s*(?:TB|GB|GiB|TiB)\s*(?:NVMe\s*)?(?:NVRAM|NVMEM|Flash\s*Cache|SSD\s*缓存|L2\s*缓存|写缓存)[^，,。；;）)]*",
        " ",
        txt,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"[（(][^（）()]*(?:NVRAM|NVMEM|Flash\s*Cache|集群总计|cluster)[^（）()]*[）)]", " ", cleaned, flags=re.IGNORECASE)

    # 先查「每控/单控 X GB」并乘以 2（仅当原文没有直接给出系统/双控总缓存时兜底）
    per_ctl_vals: list[float] = []
    for m in re.finditer(r"(?:每控|单控|per\s+controller)\s*[:：]?\s*(\d+(?:\.\d+)?)\s*(TB|TiB|GB|GiB)", cleaned, re.IGNORECASE):
        v = float(m.group(1))
        unit = m.group(2).upper()
        gb = v * 1024.0 if unit.startswith("T") else v
        if 4.0 <= gb <= 16384.0:
            per_ctl_vals.append(gb * 2.0)

    # 剥离「每控/单控」字样再提取系统/双控总缓存
    sys_clean = re.sub(r"(?:每控|单控|per\s+controller)[^，,。；;）)]*", " ", cleaned, flags=re.IGNORECASE)
    sys_vals: list[float] = []
    for m in re.finditer(r"(?<!\d)(\d+(?:\.\d+)?)\s*(TB|TiB|GB|GiB)\b", sys_clean, re.IGNORECASE):
        v = float(m.group(1))
        unit = m.group(2).upper()
        gb = v * 1024.0 if unit.startswith("T") else v
        if 4.0 <= gb <= 32768.0:
            sys_vals.append(gb)

    if sys_vals:
        return round(max(sys_vals), 1)
    if per_ctl_vals:
        return round(max(per_ctl_vals), 1)
    return None


def parse_media_type(med_txt: str, sub_txt: str = "", drv_txt: str = "", model: str = "") -> str | None:
    """归类为标准介质协议：NVMe / SAS / Hybrid / NL-SAS / SATA / LTO。"""
    mu = (model or "").strip().upper()
    if mu in VERIFIED_SPEC_OVERRIDES and "media_type" in VERIFIED_SPEC_OVERRIDES[mu]:
        return VERIFIED_SPEC_OVERRIDES[mu]["media_type"]
    m_all = f"{med_txt or ''}".strip()
    if not m_all or m_all.startswith("不适用"):
        return None
    mu_m = m_all.upper()
    if "LTO" in mu_m or "磁带" in (sub_txt or ""):
        return "LTO"
    if any(k in m_all for k in ("混闪", "混合")) or ("SSD" in mu_m and "HDD" in mu_m):
        return "Hybrid"
    if any(k in m_all for k in ("全NVMe", "端到端NVMe", "纯NVMe")) or (
        "NVME" in mu_m and "SAS" not in mu_m and "SATA" not in mu_m and "HDD" not in mu_m
    ):
        return "NVMe"
    if any(k in m_all for k in ("全SAS", "SAS SSD", "全闪")):
        return "SAS"
    if "NL-SAS" in mu_m or "NLSAS" in mu_m:
        return "NL-SAS"
    if "SAS" in mu_m:
        return "SAS"
    if "SATA" in mu_m:
        return "SATA"
    return None


def parse_port_speed_gb(port_txt: str, family: str = "", model: str = "") -> float | None:
    """提取交换机核实最大端口速率（Gbps）：FC 4/8/16/32/64G，IB 40/56/100/200/400G。"""
    txt = f"{port_txt or ''} {model or ''}".strip()
    if not txt or (port_txt or "").startswith("不适用"):
        return None
    u = txt.upper()
    if family == "IB交换机" or any(k in u for k in ("INFINIBAND", "QUANTUM", "SB7", "SB8", "QM8", "QM9", "SX6", "MIS", "NDR", "HDR", "EDR", "FDR")):
        if "NDR" in u or re.search(r"(?<!\d)400\s*G", u):
            return 400.0
        if "HDR" in u or re.search(r"(?<!\d)200\s*G", u):
            return 200.0
        if "EDR" in u or re.search(r"(?<!\d)100\s*G", u):
            return 100.0
        if "FDR" in u or re.search(r"(?<!\d)56\s*G", u):
            return 56.0
        if "QDR" in u or re.search(r"(?<!\d)40\s*G", u):
            return 40.0
    if family == "SAN交换机" or "FC" in u:
        # 排除 1GbE / 10GbE 管理口
        fc_clean = re.sub(r"\d+\s*GbE\b|\d+\s*GE\b", " ", u, flags=re.IGNORECASE)
        speeds = [int(m.group(1)) for m in re.finditer(r"(?<!\d)(4|8|16|32|64)\s*G(?:B|BPS|BIT)?\b", fc_clean)]
        if speeds:
            return float(max(speeds))
    return None


def parse_tape_specs(tape_txt: str, med_txt: str = "") -> tuple[float | None, float | None, str | None]:
    """提取磁带库最大驱动器数、最大槽位数与最高 LTO 代际。"""
    txt = (tape_txt or "").strip()
    comb = f"{txt} {med_txt or ''}"
    lto_nums = [int(m.group(1)) for m in re.finditer(r"LTO[-\s]?([1-9])\b", comb, re.IGNORECASE)]
    lto_gen = f"LTO-{max(lto_nums)}" if lto_nums else None

    if not txt or txt.startswith("不适用"):
        return None, None, lto_gen

    drv_vals: list[int] = []
    for pat in (
        r"(?:最多|最大|支持|up\s+to)?\s*(?:\d+\s*[–\-~～至]\s*)?(\d{1,3})\s*(?:个|台)?\s*(?:半高|全高|HH|FH|LTO[-\d]*\s*)?(?:驱动器|磁带机|drives?)",
    ):
        for m in re.finditer(pat, txt, re.IGNORECASE):
            v = int(m.group(1))
            if 1 <= v <= 192:
                drv_vals.append(v)

    slot_vals: list[int] = []
    for pat in (
        r"(?:最多|最大|支持|up\s+to)?\s*(?:\d+\s*[–\-~～至]\s*)?(\d{1,5})\s*(?:个)?\s*(?:槽位|磁带槽|卡槽|槽|slots?|cartridges?)",
    ):
        for m in re.finditer(pat, txt, re.IGNORECASE):
            v = int(m.group(1))
            if 8 <= v <= 20000:
                slot_vals.append(v)

    max_drv = float(max(drv_vals)) if drv_vals else None
    max_slots = float(max(slot_vals)) if slot_vals else None
    return max_drv, max_slots, lto_gen


def pick_hyb_tier(orig: float, sub: str, u_txt: str, drv_txt: str) -> str:
    if any(k in sub for k in ("旗舰", "企业级", "多控", "3PAR StoreServ 20000", "EVA", "V-Class", "DS888")):
        return "T-HYB-ENT"
    if any(k in sub for k in ("入门", "CF2000", "PowerVault MD")):
        if "84" in drv_txt or "60" in drv_txt or "5U" in u_txt or "4U" in u_txt:
            return "T-HYB-M-CAP"
        return "T-HYB-E"
    if "84" in drv_txt or "60" in drv_txt or "4U48" in drv_txt or "5U" in u_txt:
        return "T-HYB-M-CAP"
    if orig >= 1_000_000:
        return "T-HYB-ENT"
    if orig >= 400_000:
        return "T-HYB-H"
    if orig >= 130_000:
        return "T-HYB-M"
    return "T-HYB-E"


def pick_afa_tier(orig: float, sub: str, ctl_txt: str) -> str:
    if any(k in sub for k in ("超旗舰", "PowerMax8")):
        return "T-AFA-ULTRA"
    if any(k in sub for k in ("旗舰", "企业级", "3PAR StoreServ 20000", "多控")) or orig >= 1_500_000:
        return "T-AFA-ENT"
    if any(k in sub for k in ("高端", "中高端", "FlashSystem 7200", "FlashSystem 7300")) or orig >= 450_000:
        return "T-AFA-H"
    if any(k in sub for k in ("入门",)) and orig < 220_000:
        return "T-AFA-E"
    return "T-AFA-M"


def pick_jbod_tier(u_txt: str, drv_txt: str, sub: str) -> str:
    txt = f"{u_txt} {drv_txt} {sub}"
    if any(k in txt for k in ("NVMe", "全闪", "DME")):
        return "T-JBOD-ENT"
    if any(k in txt for k in ("60", "84", "92", "102", "106", "高密")):
        return "T-JBOD-60"
    if "4U" in txt and "24" in txt:
        return "T-JBOD-4U24"
    if "24" in txt:
        return "T-JBOD-24"
    return "T-JBOD-12"


def pick_sds_tier(orig: float, sub: str) -> str:
    if any(k in sub for k in ("节点", "单节点", "高密")) and "集群" not in sub:
        if orig >= 600_000 and ("双节点" in sub or "4 节点" in sub or "高密归档" in sub):
            return "T-SDS-CLU3"
        return "T-SDS-NODE"
    if orig >= 900_000:
        return "T-SDS-CLU-ENT"
    if orig >= 350_000:
        return "T-SDS-CLU3"
    return "T-SDS-NODE"


def pick_fc_dir_tier(u_txt: str, port_txt: str, mdl: str, orig: float) -> str:
    txt = f"{u_txt} {port_txt} {mdl}"
    if any(k in txt for k in ("8槽", "8插槽", "8-slot", "8510-8", "8518", "DB800D", "9710", "9718", "X7-8", "X6-8", "DCX-8", "14U")):
        return "T-FC-DIR-H"
    if orig >= 650_000:
        return "T-FC-DIR-H"
    return "T-FC-DIR-M"


# Sheet D / C 明确点名、高置信度纠偏表（标准ID -> (目标模板ID, 原因)）
EXPLICIT_TEMPLATE_FIXES: dict[str, tuple[str, str]] = {
    "STO-00738": ("T-HYB-M-CAP", "任务11核实：Dell ME5084 为 5U84 高密双控混闪阵列，非 2U12 入门机"),
    "STO-01914": ("T-SDS-CLU3", "任务11核实：HP X9000 为横向扩展 NAS(IBRIX/StoreAll)，非 LTO 磁带机"),
    "STO-00200": ("T-IB-DIR", "任务11核实：QLogic 12800-180 为多槽 IB 导向器，非叶交换机"),
    "STO-02630": ("T-NAS-RACK", "任务11核实：群晖 RC18015xs+ 为 1U 机架式 NAS 机头，非 4 盘桌面机"),
    "STO-02629": ("T-NAS-RACK", "任务11核实：群晖 HD6500 为 4U60 企业机架 NAS"),
    "STO-02930": ("T-NAS-RACK", "任务11核实：威联通 TS-1673AU-RP 为 3U16 机架 NAS，非 8 盘桌面机"),
    "STO-02927": ("T-NAS-RACK", "任务11核实：威联通 TES-1885U 为 2U18 机架 NAS，非 4 盘桌面机"),
    "STO-02929": ("T-NAS-DT8", "任务11核实：威联通 TS1655 为 16 盘高盘位塔式 NAS，归入高盘位桌面/塔式模板"),
    "STO-02799": ("T-NAS-DT8", "任务11核实：色卡司 N5200 为 5 盘桌面 NAS，非企业机架 NAS"),
    "STO-02990": ("T-HYB-E", "任务11核实：H3C CF2205 为入门统一存储 CF2000 系列，非旗舰多控"),
    "STO-02992": ("T-HYB-E", "任务11核实：H3C CF2205-LFF 为入门统一存储 CF2000 系列"),
    "STO-02993": ("T-HYB-E", "任务11核实：H3C CF2205-SFF 为入门统一存储 CF2000 系列"),
    "STO-02994": ("T-HYB-E", "任务11核实：H3C CF2206 为入门统一存储 CF2000 系列"),
    "STO-03171": ("T-JBOD-24", "任务11核实：IBM V7000 Expansion Enclosure 为扩展柜，非高端混合阵列"),
    "STO-00696": ("T-JBOD-12", "任务11核实：Dell MD1000 为 3U15 直连 SAS 扩展柜 JBOD"),
    "STO-00815": ("T-NAS-RACK", "任务11核实：Dell NX400 为 1U 机架入门 NAS"),
    "STO-00231": ("T-GW-STO", "任务11核实：柏科数据 VRD-7300 为存储虚拟化网关/双活引擎"),
    "STO-00492": ("T-SDS-NODE", "任务11核实：Dell ECS EX300 为对象存储单节点，非 8 节点集群"),
    "STO-00494": ("T-SDS-NODE", "任务11核实：Dell ECS EX500 为对象存储单节点，非 8 节点集群"),
    "STO-02209": ("T-SDS-NODE", "任务11核实：浪潮 AS13000G7-HS60 为高密分布式单节点，非 8 节点集群"),
    "STO-01016": ("T-AFA-H", "任务11核实：IBM FlashSystem 7200 为 2U24 双控 NVMe 中高端全闪框"),
    "STO-01634": ("T-HYB-ENT", "P1碰撞修复：HPE 3PAR-10000 为企业级旗舰阵列，修正连字符 3PAR- 漏匹配"),
    "STO-01636": ("T-HYB-ENT", "P1碰撞修复：HPE 3PAR-20000 为企业级旗舰阵列，修正连字符 3PAR- 漏匹配"),
    "STO-01637": ("T-AFA-ENT", "任务11核实：HPE 3PAR-20450 为旗舰企业级 20000 系列全闪阵列"),
    "STO-01638": ("T-AFA-ENT", "P1碰撞修复：HPE 3PAR-20800 为旗舰企业级 20000 系列全闪阵列，修正连字符 3PAR- 漏匹配"),
    "STO-01664": ("T-AFA-ENT", "任务11核实：HPE 3PAR-S20450 为旗舰企业级 20000 系列全闪阵列"),
    "STO-01665": ("T-AFA-ENT", "P1碰撞修复：HPE 3PAR-S20800 R2 为旗舰企业级 20000 系列全闪阵列，修正连字符 3PAR- 漏匹配"),
    "STO-01639": ("T-AFA-ENT", "任务11核实：HPE 3PAR-20840 为旗舰企业级 20000 系列阵列"),
    "STO-01640": ("T-AFA-ULTRA", "P1碰撞修复：HPE 3PAR-20850 为超旗舰 20000 系列全闪阵列，修正连字符 3PAR- 漏匹配"),
    "STO-01666": ("T-AFA-ENT", "任务11核实：HPE 3PAR-S20840 R2 为旗舰企业级 20000 系列阵列"),
    "STO-01667": ("T-AFA-ULTRA", "P1碰撞修复：HPE 3PAR-S20850 R2 为超旗舰 20000 系列全闪阵列，修正连字符 3PAR- 漏匹配"),
    "STO-01645": ("T-HYB-H", "P1碰撞修复：HPE 3PAR-7400 为高端混闪阵列，修正连字符 3PAR- 漏匹配"),
    "STO-01646": ("T-HYB-H", "P1碰撞修复：HPE 3PAR-7400-2N 为高端混闪阵列，修正连字符 3PAR- 漏匹配"),
    "STO-01647": ("T-HYB-H", "P1碰撞修复：HPE 3PAR-7400-4N 为高端混闪阵列，修正连字符 3PAR- 漏匹配"),
    "STO-01648": ("T-HYB-H", "P1碰撞修复：HPE 3PAR-7440 为高端混闪阵列，修正连字符 3PAR- 漏匹配"),
    "STO-01649": ("T-HYB-H", "P1碰撞修复：HPE 3PAR-7440c 为高端混闪阵列，修正连字符 3PAR- 漏匹配"),
    "STO-01659": ("T-AFA-H", "P1碰撞修复：HPE 3PAR-8450 为高端全闪阵列，修正连字符 3PAR- 漏匹配"),
    "STO-01662": ("T-HYB-ENT", "P1碰撞修复：HPE 3PAR-P20000 为企业级旗舰阵列，修正连字符 3PAR- 漏匹配"),
    "STO-01668": ("T-HYB-H", "P1碰撞修复：HPE 3PAR-S9450 为高端阵列，修正连字符 3PAR- 漏匹配"),
    "STO-01677": ("T-HYB-ENT", "任务11核实：HPE 3PAR-V400 为企业级 P10000 V-Class 旗舰阵列"),
    "STO-01681": ("T-HYB-ENT", "P1碰撞修复：HPE 3PAR-V800 为企业级 P10000 V-Class 旗舰阵列，修正连字符 3PAR- 漏匹配"),
    "STO-01733": ("T-HYB-ENT", "任务11核实：HPE P10000 为 3PAR P10000 V-Class 企业级旗舰阵列，非 SAN 交换机"),
    "STO-01750": ("T-HYB-ENT", "任务11核实：HP 8400 EVA 为企业级旗舰虚拟化阵列"),
    "STO-01781": ("T-HYB-ENT", "任务11核实：HP EVA Cluster 为企业级虚拟化阵列集群"),
    "STO-01166": ("T-HYB-ENT", "任务11核实：IBM DS8886 为机柜级企业旗舰混合阵列"),
    "STO-00935": ("T-AFA-H", "任务11核实：Fujitsu ETERNUS DX900 S5 Flash type 为中高端全闪阵列"),
    "STO-00291": ("T-FC-DIR-H", "任务11核实：Brocade BR-8518(DCX 8510-8) 为 14U 8 槽 FC 导向器"),
    "STO-01966": ("T-FC-DIR-M", "任务11核实：HPE SN8600B 4-slots 为 4 槽 FC 导向器"),
    "STO-01967": ("T-FC-DIR-H", "任务11核实：HPE SN8600B 8-slots 为 8 槽 FC 导向器"),
    "STO-01696": ("T-FC-DIR-H", "任务11核实：HPE SN8700B 8-slots 为 14U 8 槽 FC 导向器"),
    "STO-02474": ("T-FC-DIR-M", "任务11核实：Lenovo DB400D 为 4 槽 32Gb FC 导向器"),
    "STO-02478": ("T-FC-DIR-H", "任务11核实：Lenovo DB800D 为 8 槽 32Gb FC 导向器"),
    "STO-02952": ("T-FC-DIR-M", "任务11核实：H3C CN8870B 4 为 4 槽 64Gb FC 导向器"),
    "STO-02953": ("T-FC-DIR-H", "任务11核实：H3C CN8870B 8 为 14U 8 槽 64Gb FC 导向器"),
    "STO-01596": ("T-SDS-CLU3", "任务11核实：华为 OceanStor Pacific9150 为 5U 双节点高密归档分布式存储"),
    "STO-01599": ("T-SDS-CLU3", "任务11核实：华为 OceanStor Pacific9350 为 5U 双节点高密分布式存储"),
    # P1 碰撞项实库纠偏（含无资料旧型号）
    "STO-00676": ("T-AFA-M", "P1碰撞修复：Dell PowerStore 500T 为中端全闪阵列，非 PowerStore 5000 高端档"),
    "STO-01050": ("T-FC-48", "P1碰撞修复：IBM SAN128B-6 为 2U 48-128 口 Gen6 高密 FC 交换机，修正 8B 子串碰撞"),
    "STO-00286": ("T-FC-48", "P1碰撞修复：Brocade BR-4900 为 32-64 口 FC 交换机，非 16 口入门机"),
    "STO-00360": ("T-FC-48", "P1碰撞修复：Brocade SW-4900 为 32-64 口 FC 交换机，非 16 口入门机"),
    "STO-00453": ("T-FC-48", "P1碰撞修复：Dell DS-4900B 为 32-64 口 FC 交换机，非 16 口入门机"),
    "STO-00626": ("T-BKP-E", "P1碰撞修复：Dell DD600 为早期入门备份一体机，修正 DD6 子串碰撞"),
    "STO-00627": ("T-BKP-E", "P1碰撞修复：Dell DD610 为早期入门备份一体机，修正 DD6 子串碰撞"),
    "STO-00628": ("T-BKP-E", "P1碰撞修复：Dell DD620 为早期入门备份一体机，修正 DD6 子串碰撞"),
    "STO-00629": ("T-BKP-E", "P1碰撞修复：Dell DD630 为早期入门备份一体机，修正 DD6 子串碰撞"),
    "STO-00631": ("T-BKP-E", "P1碰撞修复：Dell DD640 为早期入门备份一体机，修正 DD6 子串碰撞"),
    "STO-00489": ("T-BKP-VTL-ENT", "P1碰撞修复：Dell EMC DL6100 为旗舰虚拟磁带库/VTL"),
    "STO-01589": ("T-BKP-VTL-ENT", "P1碰撞修复：华为 OceanStor VTL6900 为旗舰虚拟磁带库/VTL"),
    "STO-03383": ("T-BKP-VTL-ENT", "P1碰撞修复：浪潮 VTL6900 为旗舰虚拟磁带库/VTL"),
    "STO-00716": ("T-HYB-E", "P1碰撞修复：Dell MD3600 为入门混闪阵列，修正 D3600 扩展柜碰撞"),
    "STO-00717": ("T-HYB-E", "P1碰撞修复：Dell MD3600F 为入门双控 SAN 阵列，非扩展柜"),
    "STO-00718": ("T-HYB-E", "P1碰撞修复：Dell MD3600I 为入门混闪阵列，修正 D3600 扩展柜碰撞"),
    "STO-01697": ("T-JBOD-12", "P1碰撞修复：HPE D3600 为 2U12 扩展柜，修正 60 子串碰撞"),
    "STO-01926": ("T-JBOD-12", "P1碰撞修复：HPE D2600 为 2U12 扩展柜，修正 60 子串碰撞"),
    "STO-03129": ("T-JBOD-12", "P1碰撞修复：HPE D3610 Enclosure 为 2U12 外置 SAS 扩展柜"),
    "STO-00064": ("T-HYB-M", "P1碰撞修复：NetApp E5600 为中端 E-Series 阵列家族，修正 5600 子串碰撞"),
    "STO-00938": ("T-BKP-VTL-ENT", "P1碰撞修复：Fujitsu ETERNUS CS8000 V6 为企业级统一数据保护一体机/VTL"),
    "STO-01469": ("T-NVR-STO", "P1碰撞修复：华为 IVS 3000S 为视频监控存储，修正 8000 子串碰撞"),
    "STO-01937": ("T-NAS-RACK", "任务11核实：HPE StoreEasy 1850 为机架式文件存储/NAS，非混合阵列"),
    # 磁带库按核实槽位/驱动器数纠偏
    "STO-03325": ("T-LIB-L", "任务11核实：斯百特逻辑 Cube 最大 1670 槽 / 30 驱，为大型企业磁带库"),
    "STO-02180": ("T-LIB-M", "任务11核实：昆腾 Scalar i6 支持 50-800 槽 / 1-24 驱，归入中型磁带库"),
    "STO-03350": ("T-LIB-M", "任务11核实：HP MSL5030 为中型机架磁带库"),
    "STO-03364": ("T-LIB-M", "任务11核实：HP MSL6030 为中型机架磁带库"),
    "STO-03365": ("T-LIB-M", "任务11核实：HP MSL6030 为中型机架磁带库"),
    "STO-03366": ("T-LIB-M", "任务11核实：HP MSL6030 为中型机架磁带库"),
    "STO-03367": ("T-LIB-M", "任务11核实：HP MSL6030 为中型机架磁带库"),
    "STO-03368": ("T-LIB-M", "任务11核实：HP MSL6030 为中型机架磁带库"),
    "STO-03369": ("T-LIB-M", "任务11核实：HP MSL6030 为中型机架磁带库"),
    "STO-03370": ("T-LIB-M", "任务11核实：HP MSL6030 为中型机架磁带库"),
    "STO-03371": ("T-LIB-M", "任务11核实：HP MSL6030 为中型机架磁带库"),
    "STO-03372": ("T-LIB-M", "任务11核实：HP MSL6030 为中型机架磁带库"),
    "STO-03374": ("T-LIB-M", "任务11核实：HP MSL6060 为中型机架磁带库"),
    "STO-03375": ("T-LIB-M", "任务11核实：HP MSL6060 为中型机架磁带库"),
    "STO-03376": ("T-LIB-M", "任务11核实：HP MSL6060 为中型机架磁带库"),
    "STO-03377": ("T-LIB-M", "任务11核实：HP MSL6060 为中型机架磁带库"),
    "STO-03378": ("T-LIB-M", "任务11核实：HP MSL6060 为中型机架磁带库"),
}

ARCHIVE_NON_STORAGE = {
    "STO-01729": "非存储设备：HPE NonStop BladeSystem NB56000 容错主机（任务11官方规格书核实，待并入主机/小型机库）",
    "STO-01730": "非存储设备：HP Integrity NonStop NS2300/2400 容错主机（任务11官方规格书核实，待并入主机/小型机库）",
    "STO-01731": "非存储设备：HPE NonStop X NS3 X1 容错主机（任务11官方规格书核实，待并入主机/小型机库）",
    "STO-01732": "非存储设备：HPE NonStop X NS7 X1 容错主机（任务11官方规格书核实，待并入主机/小型机库）",
}


def decide_template_fix(
    d: StorageDevice,
    sub: str,
    med: str,
    u_txt: str,
    drv_txt: str,
    port_txt: str,
    sheet_d_rec: str,
    ctl_txt: str = "",
    tape_txt: str = "",
    rack_u: float | None = None,
    max_drv: float | None = None,
    cache_gb: float | None = None,
) -> tuple[str, str] | None:
    if d.standard_id in EXPLICIT_TEMPLATE_FIXES:
        return EXPLICIT_TEMPLATE_FIXES[d.standard_id]

    fam = (d.storage_family or "").strip()
    tpl = (d.template_id or "").strip()
    orig = float(d.original_price or 0.0)
    mu = (d.model or "").upper()
    mu_norm = mu.replace("3PAR-", "3PAR ").replace("FAS-", "FAS")
    eff_u = rack_u if rack_u is not None else getattr(d, "rack_units", None)
    eff_cache = cache_gb if cache_gb is not None else getattr(d, "cache_gb", None)
    _, parsed_max_ctl = parse_controller_spec(ctl_txt)
    eff_max_ctl = parsed_max_ctl if parsed_max_ctl is not None else getattr(d, "max_controllers", None)
    is_dual_ctl = eff_max_ctl is not None and int(round(eff_max_ctl)) == 2

    # P0 旗舰双控豁免：单机箱 HA 双控但具备旗舰级缓存(≥512GB)/4U+百万级底座的旗舰机型，不因「口径2双控限档」被强降
    is_flagship_dual = (
        (eff_cache is not None and eff_cache >= 512.0)
        or (eff_u is not None and eff_u >= 4.0 and orig >= 1_000_000)
        or any(k in mu_norm for k in (
            "AFF A800", "AFF A900", "FLASHSYSTEM 9500", "DS8880", "DS89",
            "VSP G1500", "VSP F1500", "VSP 5", "G5200", "G5600", "DORADO 8000", "DORADO 18",
        ))
    )

    # P0 明确错档纠正（解决 AFF A250 vs C250 倒挂、FlashSystem 5200 错挂 T-AFA-H、FAS-8xxx 连字符漏匹配、以及曾被旧口径2误降的旗舰双控恢复）
    if "AFF A250" in mu_norm and tpl == "T-AFA-E":
        return "T-AFA-M", "P0错档纠偏：AFF A250 为 2U24 端到端 NVMe + 128GB 缓存 + 4 PCIe 槽，升级至 T-AFA-M（消除与 AFF C250 倒挂）"
    if "FLASHSYSTEM 52" in mu_norm and tpl == "T-AFA-H":
        return "T-AFA-M", "P0错档纠偏：FlashSystem 5200 为 1U12 入门/中端 NVMe 阵列，从 T-AFA-H 归位至 T-AFA-M"
    if any(k in mu_norm for k in ("FAS8700", "FAS8300")) and tpl == "T-HYB-M":
        return "T-HYB-ENT", "P0错档纠偏：修复 FAS- 连字符漏匹配，归位至旗舰混合阵列(T-HYB-ENT)"
    if any(k in mu_norm for k in ("FAS8200", "FAS8080", "FAS8060", "FAS8040", "FAS8020")) and tpl == "T-HYB-M":
        return "T-HYB-H", "P0错档纠偏：修复 FAS- 连字符漏匹配，归位至高端混合阵列(T-HYB-H)"
    if is_flagship_dual and tpl in ("T-AFA-H", "T-HYB-H") and ("口径2" in (d.classify_basis or "")):
        if any(k in mu_norm for k in ("FLASHSYSTEM 9500", "G5600", "VSP 5600", "VSP 5500", "DORADO 18")):
            return "T-AFA-ULTRA", "P0旗舰双控恢复：取消旧口径2机械降档，恢复超旗舰全闪模板(T-AFA-ULTRA)"
        if tpl == "T-AFA-H":
            return "T-AFA-ENT", "P0旗舰双控恢复：取消旧口径2机械降档，恢复旗舰全闪模板(T-AFA-ENT)"
        return "T-HYB-ENT", "P0旗舰双控恢复：取消旧口径2机械降档，恢复旗舰混合模板(T-HYB-ENT)"

    # 档位/代数分档优先于笼统的 4U60→T-HYB-M-CAP：仅当型号可可靠映射时改挂，否则继续原规则。
    _tier_hit = classify_netapp_e_series(d.manufacturer, getattr(d, "series", "") or "", d.model, max_drv if max_drv is not None else getattr(d, "max_drives", None))
    if _tier_hit:
        _tid, _reason = _tier_hit
        if _tid != tpl:
            return _tid, classify_reason_prefix(_reason)

    def _cap_dual_ctl(target: str, reason: str) -> tuple[str, str]:
        if is_dual_ctl and (not is_flagship_dual) and target in ("T-HYB-ENT", "T-AFA-ENT", "T-AFA-ULTRA"):
            downgraded = "T-AFA-H" if target in ("T-AFA-ENT", "T-AFA-ULTRA") else "T-HYB-H"
            return downgraded, f"{reason}；口径2双控限档至{downgraded}"
        return target, reason

    if sub:
        # 剥离「非混合阵列」「不是扩展柜」等否定短语后再做子类关键词判断
        sub_pos = re.sub(r"(?:非|不是)\s*(?:混合(?:磁盘)?阵列|混闪|扩展柜|SAN\s*交换机|JBOD)", "", sub, flags=re.IGNORECASE)

        # 1. 磁带存储误挂阵列 / 分布式 / NAS / 扩展柜，或磁带库按核实槽位/驱动器数纠偏
        if fam == "磁带存储":
            if "全闪" in sub_pos or med in ("全NVMe", "全SSD", "全闪"):
                return _cap_dual_ctl(pick_afa_tier(orig, sub_pos, ctl_txt), f"任务11核实：实际为{sub}，纠偏原磁带模板({tpl})")
            if "分布式" in sub_pos:
                return pick_sds_tier(orig, sub_pos), f"任务11核实：实际为{sub}，纠偏原磁带模板({tpl})"
            if any(k in sub_pos for k in ("混合阵列", "磁盘阵列", "统一存储")):
                return _cap_dual_ctl(pick_hyb_tier(orig, sub_pos, u_txt, drv_txt), f"任务11核实：实际为{sub}，纠偏原磁带模板({tpl})")
            if "扩展柜" in sub_pos or "JBOD" in sub_pos:
                return pick_jbod_tier(u_txt, drv_txt, sub_pos), f"任务11核实：实际为{sub}，纠偏原磁带模板({tpl})"
            if tpl == "T-LIB-S" and tape_txt:
                m_slots = re.search(r"(?:最大槽位|最多)\s*(\d{3,4})\s*槽?", tape_txt)
                if m_slots and int(m_slots.group(1)) >= 1000 and orig >= 400_000:
                    return "T-LIB-L", f"任务11核实：磁带库最大槽位 {m_slots.group(1)}，升级至大型企业带库(T-LIB-L)"

        # 2a. 扩展柜 → 阵列反向纠偏（如 DE6000F/H、MD3600F、S2200/S3200）
        if fam == "存储扩展柜" or tpl.startswith("T-JBOD"):
            is_not_jbod = ("不是扩展柜" in sub or "非扩展柜" in sub) or (
                any(k in sub_pos for k in ("阵列", "控制框", "控制架", "全闪"))
                and not any(k in sub_pos for k in ("扩展柜", "JBOD", "盘柜"))
            )
            if is_not_jbod:
                if "全闪" in sub_pos or med in ("全NVMe", "全SSD", "全闪"):
                    return _cap_dual_ctl(pick_afa_tier(orig, sub_pos, ctl_txt), f"任务11核实：实际为{sub}，纠偏原扩展柜模板({tpl})")
                return _cap_dual_ctl(pick_hyb_tier(orig, sub_pos, u_txt, drv_txt), f"任务11核实：实际为{sub}，纠偏原扩展柜模板({tpl})")

        # 2b. 混合/全闪误挂扩展柜 JBOD 或 机架NAS / 文件网关
        if fam in ("混合阵列", "全闪阵列"):
            if ("扩展柜" in sub_pos or "JBOD" in sub_pos) and "控制框" not in sub_pos and "阵列" not in sub_pos:
                return pick_jbod_tier(u_txt, drv_txt, sub_pos), f"任务11核实：实际为{sub}，纠偏原阵列模板({tpl})"
            if any(k in sub_pos for k in ("文件网关", "虚拟化网关")):
                return "T-GW-STO", f"任务11核实：实际为{sub}，纠偏原阵列模板({tpl})"
            if "机架" in sub_pos and "NAS" in sub_pos and "阵列" not in sub_pos:
                return "T-NAS-RACK", f"任务11核实：实际为{sub}，纠偏原阵列模板({tpl})"

        # 3. 混合阵列 vs 全闪阵列互错（使用剥离否定短语后的 sub_pos，避免「非混合阵列」误拦 Alletra 6000）
        if fam == "混合阵列":
            if ("全闪" in sub_pos or med == "全NVMe") and "混合" not in sub_pos and "混闪" not in sub_pos:
                return _cap_dual_ctl(pick_afa_tier(orig, sub_pos, ctl_txt), f"任务11核实：实际为{sub}({med})，纠偏原混合模板({tpl})")
            # 4U60 / 5U84 等高密大容量混合阵列归位至 T-HYB-M-CAP
            if tpl in ("T-HYB-E", "T-HYB-M", "T-HYB-H"):
                eff_u = rack_u if rack_u is not None else parse_rack_u(u_txt)
                eff_drv = max_drv if max_drv is not None else parse_max_drives(drv_txt, eff_u)
                if eff_drv is not None and 48 <= eff_drv <= 108 and (eff_u in (4.0, 5.0) or any(k in f"{u_txt} {drv_txt}" for k in ("4U60", "5U84", "60-drive", "60 drives"))):
                    return "T-HYB-M-CAP", f"任务11核实：本机 {int(eff_drv)} 盘高密大容量混合阵列，归位至中端大容量模板(T-HYB-M-CAP)"
        elif fam == "全闪阵列":
            if ("混合阵列" in sub_pos or "混闪" in sub_pos) and "全闪" not in sub_pos:
                return _cap_dual_ctl(pick_hyb_tier(orig, sub_pos, u_txt, drv_txt), f"任务11核实：实际为{sub}，纠偏原全闪模板({tpl})")

        # 4. SAN / IB 交换机误挂导向器，以及 4槽/8槽 FC 导向器档位纠偏
        if fam == "SAN交换机":
            if "导向器" in sub_pos or "Director" in sub_pos or tpl in ("T-FC-DIR-M", "T-FC-DIR-H"):
                dir_txt = f"{u_txt} {port_txt} {sub} {d.model}"
                is_8slot = any(k in dir_txt for k in ("8槽", "8插槽", "8-slot", "8-Slot", "8个垂直", "8 个刀片槽", "8510-8", "8518", "DB800D", "9710", "9718", "X7-8", "X6-8", "DCX-8", "14U", "CN8870B 8"))
                is_4slot = any(k in dir_txt for k in ("4槽", "4插槽", "4-slot", "4-Slot", "4个水平", "4 个刀片槽", "8510-4", "8514", "DB400D", "X7-4", "X6-4", "DCX-4", "CN8870B 4"))
                if is_8slot and not is_4slot:
                    if tpl != "T-FC-DIR-H":
                        return "T-FC-DIR-H", f"任务11核实：8槽大型 FC 导向器，纠偏原模板({tpl})"
                elif is_4slot and not is_8slot:
                    if tpl != "T-FC-DIR-M":
                        return "T-FC-DIR-M", f"任务11核实：4槽中型 FC 导向器，纠偏原模板({tpl})"
                elif tpl in ("T-FC-16", "T-FC-24", "T-FC-48"):
                    return pick_fc_dir_tier(u_txt, port_txt, d.model, orig), f"任务11核实：实际为{sub}，纠偏原盒式FC模板({tpl})"
        if fam == "IB交换机" and tpl == "T-IB-LEAF":
            if "导向器" in sub_pos or "Director" in sub_pos:
                return "T-IB-DIR", f"任务11核实：实际为{sub}，纠偏原IB叶交换模板({tpl})"

        # 5. 桌面 NAS 误挂机架 NAS 或高盘位桌面/塔式 NAS 归位
        if fam == "桌面NAS" and tpl in ("T-NAS-DT2", "T-NAS-DT4", "T-NAS-DT8"):
            if "机架" in sub_pos and "桌面" not in sub_pos:
                return "T-NAS-RACK", f"任务11核实：实际为{sub}，纠偏原桌面NAS模板({tpl})"
            if tpl in ("T-NAS-DT2", "T-NAS-DT4"):
                eff_drv = max_drv if max_drv is not None else parse_max_drives(drv_txt)
                if eff_drv is not None and eff_drv >= 8:
                    return "T-NAS-DT8", f"任务11核实：本机 {int(eff_drv)} 盘高盘位桌面/塔式 NAS，归位至 T-NAS-DT8"

    # 6. 口径 2（选项 A）：挂在 ENT/ULTRA 但核实为非旗舰双控(max_controllers=2)的机型降档至高端双控 T-AFA-H / T-HYB-H
    if tpl in ("T-HYB-ENT", "T-AFA-ENT", "T-AFA-ULTRA") and is_dual_ctl and not is_flagship_dual:
        target = "T-AFA-H" if tpl in ("T-AFA-ENT", "T-AFA-ULTRA") else "T-HYB-H"
        return target, f"口径2纠偏：任务11核实最大控制器数为2（非旗舰双控），从多控旗舰({tpl})降档至高端双控({target})"

    return None


def eval_accuracy(db) -> dict:
    ctx = load_storage_context(db)
    devs = db.query(StorageDevice).filter(StorageDevice.is_archived == False).all()
    ratios = []
    in_band = 0
    ex_low = 0
    ex_high = 0
    for d in devs:
        r = ctx.compute_device(d).get("price_ratio")
        if r is not None:
            ratios.append(r)
            if 0.5 <= r <= 2.0:
                in_band += 1
            if r <= 0.2:
                ex_low += 1
            if r >= 5.0:
                ex_high += 1
    return {
        "active": len(devs),
        "with_ratio": len(ratios),
        "median": round(statistics.median(ratios), 3) if ratios else 0.0,
        "in_band": in_band,
        "in_band_pct": round(in_band / len(ratios) * 100, 1) if ratios else 0.0,
        "ex_low": ex_low,
        "ex_high": ex_high,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="提交写入数据库（默认仅预览）")
    args = parser.parse_args()

    wb = openpyxl.load_workbook(XLSX_RESULT, data_only=True)
    wsA = wb["A_全量设备规格参数采集"]
    hdrA = {wsA.cell(1, c).value: c for c in range(1, wsA.max_column + 1)}
    wsB = wb["B_待校准部件与底座单价"]
    hdrB = {wsB.cell(1, c).value: c for c in range(1, wsB.max_column + 1)}
    wsD = wb["D_跨品类与极端异常核查"]
    hdrD = {wsD.cell(1, c).value: c for c in range(1, wsD.max_column + 1)}

    sheet_d_recs: dict[str, str] = {}
    for r in range(2, wsD.max_row + 1):
        sid = str(wsD.cell(r, hdrD["标准ID"]).value or "").strip()
        rec = str(wsD.cell(r, hdrD["建议处理(保留/改模板/移出)"]).value or "").strip()
        if sid:
            sheet_d_recs[sid] = rec

    db = SessionLocal()
    try:
        before_acc = eval_accuracy(db)

        templates = {t.template_id: t for t in db.query(StoragePricingTemplate).all()}
        devs = {d.standard_id: d for d in db.query(StorageDevice).all()}
        specs_by_id = {
            p.id: p for p in db.query(DeviceSpecProduct).filter(DeviceSpecProduct.device_category == "存储").all()
        }
        specs_by_model = {p.model.strip().lower(): p for p in specs_by_id.values() if p.model}

        # Preload existing SPEC_SECTION fields per product_id for idempotency
        existing_t11_fields: dict[int, dict[str, DeviceSpecField]] = {}
        for f in (
            db.query(DeviceSpecField)
            .filter(DeviceSpecField.section == SPEC_SECTION)
            .all()
        ):
            existing_t11_fields.setdefault(f.product_id, {})[f.field_name] = f

        changes = Counter()
        tpl_fix_samples = []

        # === 1. Sheet B: 部件单价与出处校准 ===
        param_nlsas8 = db.query(StoragePricingParam).filter(StoragePricingParam.name == "P_STO_HDD_NLSAS8").first()
        if param_nlsas8 and abs((param_nlsas8.value or 0) - 3100.0) > 0.1:
            param_nlsas8.value = 3100.0
            param_nlsas8.note = "任务11 B级校准：CDW Seagate Exos 7E10 8TB SAS ($384.99×8.023≈3,089元，百元取整3,100元)"
            changes["param_nlsas8_updated"] += 1

        parts_db = {p.pn: p for p in db.query(StoragePricingPart).all()}
        for r in range(2, wsB.max_row + 1):
            pn = str(wsB.cell(r, hdrB["部件PN"]).value or "").strip()
            url = str(wsB.cell(r, hdrB["官方出处URL(必填)"]).value or "").strip()
            gr = str(wsB.cell(r, hdrB["来源分级(A/B/C)"]).value or "").strip()
            ev = str(wsB.cell(r, hdrB["证据存档文件名"]).value or "").strip()
            pt = parts_db.get(pn)
            if not pt or not url.startswith("http"):
                continue
            if pn == "STO-HDD-NLSAS8":
                new_nat = "授权渠道公开价"
                new_src = f"CDW B级校准($384.99×8.023≈3,089元) | {url}"
                if pt.price_nature != new_nat or pt.price_source != new_src or pt.price_date != COLLECT_DATE:
                    pt.price_nature = new_nat
                    pt.price_source = new_src
                    pt.price_date = COLLECT_DATE
                    changes["part_price_calibrated"] += 1
            else:
                tag = f"[任务11 {gr}级规格出处] {url}"
                if ev:
                    tag += f" (证据:{ev})"
                cur_rmk = pt.remark or ""
                if url not in cur_rmk:
                    pt.remark = (cur_rmk + " | " + tag).strip(" |")
                    changes["part_source_enriched"] += 1

        # === 2. 跨品类非存储归档 ===
        for sid, reason in ARCHIVE_NON_STORAGE.items():
            d = devs.get(sid)
            if d and (not d.is_archived or d.archive_reason != reason):
                d.is_archived = True
                d.archive_reason = reason
                d.verify_status = "跨品类归档"
                changes["non_storage_archived"] += 1

        # === 3. Sheet A: 规格库出处回灌 + 硬件字段更新 + 模板错挂纠偏 ===
        FIELD_MAP = [
            ("核实设备子类", "核实设备子类"),
            ("机架高度(U)/形态", "机架高度(U)/形态"),
            ("控制器/引擎数", "控制器/引擎数"),
            ("标准/最大缓存(GB)", "标准/最大缓存(GB)"),
            ("本机盘位数与规格(如4U48盘)", "本机盘位数与规格"),
            ("介质类型(全NVMe/全SAS/混闪/NL-SAS/LTO)", "介质类型"),
            ("端口数与速率(交换机必填)", "端口数与速率"),
            ("驱动器数/槽位数(带库必填)", "驱动器数/槽位数"),
            ("发布年份/EOS/EOSL", "发布年份/EOS/EOSL"),
            ("官方规格原文摘要", "官方规格原文摘要"),
        ]

        for r in range(2, wsA.max_row + 1):
            sid = str(wsA.cell(r, hdrA["标准ID"]).value or "").strip()
            d = devs.get(sid)
            if not d:
                continue

            st = str(wsA.cell(r, hdrA["采集状态"]).value or "").strip()
            gr = str(wsA.cell(r, hdrA["来源分级(A/B/C)"]).value or "").strip()
            url = str(wsA.cell(r, hdrA["官方出处URL(必填)"]).value or "").strip()
            ev = str(wsA.cell(r, hdrA["证据存档文件名"]).value or "").strip()
            u_txt = str(wsA.cell(r, hdrA["机架高度(U)/形态"]).value or "").strip()
            sub = str(wsA.cell(r, hdrA["核实设备子类"]).value or "").strip()
            ctl_txt = str(wsA.cell(r, hdrA["控制器/引擎数"]).value or "").strip()
            cache_txt = str(wsA.cell(r, hdrA["标准/最大缓存(GB)"]).value or "").strip()
            drv_txt = str(wsA.cell(r, hdrA["本机盘位数与规格(如4U48盘)"]).value or "").strip()
            med = str(wsA.cell(r, hdrA["介质类型(全NVMe/全SAS/混闪/NL-SAS/LTO)"]).value or "").strip()
            port_txt = str(wsA.cell(r, hdrA["端口数与速率(交换机必填)"]).value or "").strip()
            tape_txt = str(wsA.cell(r, hdrA["驱动器数/槽位数(带库必填)"]).value or "").strip()

            # 3a. 规格库出处与字段回灌（只要有有效 http URL）
            if url.startswith("http"):
                sp = specs_by_id.get(d.spec_product_id) if d.spec_product_id else None
                if not sp:
                    sp = specs_by_model.get(d.model.strip().lower())
                if not sp:
                    sp = DeviceSpecProduct(
                        batch="存储-任务11核实",
                        source="存储设备校准采集(任务11)",
                        product_code=d.standard_id,
                        manufacturer=d.manufacturer,
                        series=d.series,
                        model=d.model,
                        device_category="存储",
                        collection_result="已提取",
                        field_count=0,
                    )
                    db.add(sp)
                    db.flush()
                    specs_by_id[sp.id] = sp
                    specs_by_model[d.model.strip().lower()] = sp
                    changes["spec_product_created"] += 1

                new_site = infer_site(url, d.manufacturer)
                new_chan = "官网" if gr == "A" else "授权渠道/政采公开"
                sp_changed = False
                if sp.page_url != url:
                    sp.page_url = url
                    sp_changed = True
                if sp.site != new_site:
                    sp.site = new_site
                    sp_changed = True
                if sp.channel_type != new_chan:
                    sp.channel_type = new_chan
                    sp_changed = True
                if sp.collect_date != COLLECT_DATE:
                    sp.collect_date = COLLECT_DATE
                    sp_changed = True
                if sp.collection_result != "已提取":
                    sp.collection_result = "已提取"
                    sp_changed = True
                if ev and sp.pdf_filename != ev:
                    sp.pdf_filename = ev
                    sp_changed = True
                if not sp.product_code:
                    sp.product_code = d.standard_id
                    sp_changed = True
                if sp_changed:
                    changes["spec_product_updated"] += 1

                # Upsert Task 11 structured fields
                cur_map = existing_t11_fields.setdefault(sp.id, {})
                fld_added_or_upd = 0
                sort_base = 900
                items_to_write = []
                for col_name, fld_label in FIELD_MAP:
                    val = str(wsA.cell(r, hdrA[col_name]).value or "").strip()
                    if val:
                        items_to_write.append((fld_label, val))
                if gr:
                    items_to_write.append(("来源分级", f"{gr}级"))
                if ev:
                    items_to_write.append(("证据存档文件", ev))

                for idx_f, (flabel, fval) in enumerate(items_to_write):
                    ex_f = cur_map.get(flabel)
                    if ex_f is None:
                        nf = DeviceSpecField(
                            product_id=sp.id,
                            section=SPEC_SECTION,
                            field_name=flabel,
                            field_value=fval,
                            sort_order=sort_base + idx_f,
                        )
                        db.add(nf)
                        cur_map[flabel] = nf
                        fld_added_or_upd += 1
                    elif ex_f.field_value != fval:
                        ex_f.field_value = fval
                        fld_added_or_upd += 1
                if fld_added_or_upd:
                    changes["spec_fields_upserted"] += fld_added_or_upd
                    # Refresh field_count safely
                    db.flush()
                    new_fc = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == sp.id).count()
                    if sp.field_count != new_fc:
                        sp.field_count = new_fc

                if d.spec_product_id != sp.id:
                    d.spec_product_id = sp.id
                    d.spec_match_method = "task11_verified"
                    changes["device_spec_linked"] += 1

            # 3b. 显式点名模板纠偏（含无资料旧型号的 P1 碰撞修复，不依赖 st 状态）
            if not d.is_archived and sid in EXPLICIT_TEMPLATE_FIXES:
                target_tpl, reason = EXPLICIT_TEMPLATE_FIXES[sid]
                if target_tpl in templates and d.template_id != target_tpl:
                    old_tpl = d.template_id
                    d.template_id = target_tpl
                    d.storage_family = templates[target_tpl].family
                    d.classify_basis = reason
                    changes["template_reclassified"] += 1
                    tpl_fix_samples.append((sid, d.manufacturer.split("/")[0], d.model, old_tpl, target_tpl, reason))

            # 3c. 更新 storage_device 硬件规格字段与 verify_status + 规则化模板纠偏
            if not d.is_archived and st in ("已核实", "部分核实"):
                new_vs = "官网已核实" if st == "已核实" else "官网部分核实"
                if d.verify_status != new_vs:
                    d.verify_status = new_vs
                    changes["verify_status_updated"] += 1

                # 先计算解析结果；先做模板纠偏再以最新 template_id 解析 port_count，确保 FC 导向器/盒式口径一致
                u_num = parse_rack_u(u_txt)
                drv_num = parse_max_drives(drv_txt, u_num)
                cache_num = parse_cache_gb(cache_txt, model=d.model)
                media_val = parse_media_type(med, sub_txt=sub, drv_txt=drv_txt, model=d.model)
                tape_drv, tape_slots, lto_gen = parse_tape_specs(tape_txt, med_txt=med)
                ctl_std, ctl_max = parse_controller_spec(ctl_txt)

                # 模板错挂纠偏
                fix = decide_template_fix(
                    d, sub, med, u_txt, drv_txt, port_txt, sheet_d_recs.get(sid, ""),
                    ctl_txt=ctl_txt, tape_txt=tape_txt, rack_u=u_num, max_drv=drv_num,
                    cache_gb=cache_num,
                )
                if fix:
                    target_tpl, reason = fix
                    if target_tpl in templates and d.template_id != target_tpl:
                        old_tpl = d.template_id
                        d.template_id = target_tpl
                        d.storage_family = templates[target_tpl].family
                        d.classify_basis = reason
                        changes["template_reclassified"] += 1
                        tpl_fix_samples.append((sid, d.manufacturer.split("/")[0], d.model, old_tpl, target_tpl, reason))

                port_num = parse_port_count(port_txt, template_id=d.template_id)
                speed_num = parse_port_speed_gb(port_txt, family=d.storage_family or "", model=d.model)

                # 当新解析结果为 None 时，将库内先前被误写入的脏值清空归 None（幂等清洗）
                if d.rack_units != u_num:
                    d.rack_units = u_num
                    changes["rack_units_updated"] += 1
                if d.max_drives != drv_num:
                    d.max_drives = drv_num
                    changes["max_drives_updated"] += 1
                if d.port_count != port_num:
                    d.port_count = port_num
                    changes["port_count_updated"] += 1
                if d.cache_gb != cache_num:
                    d.cache_gb = cache_num
                    changes["cache_gb_updated"] += 1
                if d.media_type != media_val:
                    d.media_type = media_val
                    changes["media_type_updated"] += 1
                if d.port_speed_gb != speed_num:
                    d.port_speed_gb = speed_num
                    changes["port_speed_updated"] += 1
                if d.tape_max_drives != tape_drv:
                    d.tape_max_drives = tape_drv
                    changes["tape_drives_updated"] += 1
                if d.tape_max_slots != tape_slots:
                    d.tape_max_slots = tape_slots
                    changes["tape_slots_updated"] += 1
                if d.lto_gen != lto_gen:
                    d.lto_gen = lto_gen
                    changes["lto_gen_updated"] += 1
                if ctl_txt:
                    new_ctl_std = float(ctl_std) if ctl_std is not None else None
                    new_ctl_max = float(ctl_max) if ctl_max is not None else None
                    if d.controller_count != new_ctl_std:
                        d.controller_count = new_ctl_std
                        changes["controller_count_updated"] += 1
                    if d.max_controllers != new_ctl_max:
                        d.max_controllers = new_ctl_max
                        changes["max_controllers_updated"] += 1

        db.flush()
        after_acc = eval_accuracy(db)

        mode = "APPLY" if args.apply else "PREVIEW"
        print(f"[{mode}] changes = {dict(changes)}")
        print(f"Accuracy BEFORE: {before_acc}")
        print(f"Accuracy AFTER : {after_acc}")
        if tpl_fix_samples:
            print(f"\nTemplate Reclassified ({len(tpl_fix_samples)} total, showing first 25):")
            for s in tpl_fix_samples[:25]:
                print(f"  {s[0]} | {s[1]:8s} {s[2]:24s} | {str(s[3]):14s} -> {s[4]:14s} | {s[5]}")

        if args.apply:
            db.commit()
            print("\nCommitted to PostgreSQL.")
        else:
            db.rollback()
            print("\nPreview rolled back (use --apply to persist).")
    finally:
        db.close()
        wb.close()


if __name__ == "__main__":
    main()
