#!/usr/bin/env python3
"""FlashSystem 5000 系列容量行归并平台型号预览（只读，不写库）。

输出: outputs/FlashSystem5000归并预览_20261213.xlsx

范围: 990–1008（5000/EXP/5010/5015容量/5030/5045平台+容量）。
库中无「FlashSystem 5015」平台行 → 预览新建（不改名容量行，可逆：删新建行+解档）。
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy import text

from app.database import SessionLocal
from app.models.storage_pricing import StorageDevice
from app.storage_pricing.engine import load_storage_context

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "outputs" / "FlashSystem5000归并预览_20261213.xlsx"
RAW_CANDIDATES = [
    ROOT / "outputs" / "ibm_pricing_raw_20261213" / "products_cn-zh.json",
    Path("/Users/yangkun/orca/workspaces/AI报价系统/shipworm/outputs/ibm_pricing_raw_20261213/products_cn-zh.json"),
]
PAGE_BASE = "https://www.ibm.com/products/flashsystem/pricing/cn-zh/products/"
HW_GUIDE = (
    "https://public.dhe.ibm.com/storage/EOS/flash_storwize/version87x/"
    "flashsystem5k-v873/hardware-guide/fs5000_pdfguide.pdf"
)
PRODUCT_PAGE = "https://www.ibm.com/products/flashsystem-5000"

# 容量行 → 平台
CAPACITY_MAP: Dict[int, str] = {
    993: "FlashSystem 5015",
    994: "FlashSystem 5015",
    995: "FlashSystem 5015",
    996: "FlashSystem 5015",
    997: "FlashSystem 5015",
    998: "FlashSystem 5015",
    999: "FlashSystem 5015",
    1002: "FlashSystem 5045",
    1003: "FlashSystem 5045",
    1004: "FlashSystem 5045",
    1005: "FlashSystem 5045",
    1006: "FlashSystem 5045",
    1007: "FlashSystem 5045",
    1008: "FlashSystem 5045",
}

# 官网配置名（与 products_cn-zh.json offname 对齐；仅参考）
IBM_NAME_BY_ID: Dict[int, str] = {
    993: "IBM FlashSystem 5015 NL-SAS HDD 140TB",
    994: "IBM FlashSystem 5015 NL-SAS HDD 70TB",
    995: "IBM FlashSystem 5015 SAS HDD 20TB",
    996: "IBM FlashSystem 5015 SAS HDD 45TB",
    997: "IBM FlashSystem 5015 全闪存 13TB",
    998: "IBM FlashSystem 5015 全闪存 30TB",
    999: "IBM FlashSystem 5015 全闪存 40TB",
    1002: "IBM FlashSystem 5045 NL-SAS HDD 175TB",
    1003: "IBM FlashSystem 5045 NL-SAS HDD 70TB",
    1004: "IBM FlashSystem 5045 Hybrid 40TB",
    1005: "IBM FlashSystem 5045 全闪存 15TB",
    1006: "IBM FlashSystem 5045 全闪存 30TB",
    1007: "IBM FlashSystem 5045 全闪存 65TB",
    # 1008 官网 cn-zh 定价页未见同名 SKU，仍按型号名归并
}

PLATFORM_AFTER: Dict[str, Dict[str, Any]] = {
    "FlashSystem 5000": {
        "action": "保留并纠正字段/模板",
        "template_id": "T-HYB-E",
        "storage_family": "混合阵列",
        "media_type": "Hybrid",
        "rack_units": 2.0,
        "max_drives": 24.0,
        "cache_gb": 64.0,
        "max_controllers": 2.0,
        "controller_basis": "双节点罐（官方 Two Node Canisters forming a redundant I/O Group）",
        "classify_basis": (
            "官方 FlashSystem 5000 为 5015/5045 家族总称；平台支持 SSD+HDD+NL-SAS（混合/全闪可选）。"
            "按入门级混合定位挂 T-HYB-E（不用 T-AFA-M）；全闪示例留给配置器。"
            "max_drives=24 为 2U24 控制框盘位上限，非扩展开系统上限。"
            f"依据: {PRODUCT_PAGE}；硬件指南 {HW_GUIDE}"
        ),
        "verify_status": "官网部分核实",
        "original_price_note": "保持原 original_price=200000；模板价由引擎重算",
        "template_reason": "家族总称+混合介质能力 → 入门混合 T-HYB-E；当前误挂 T-AFA-M",
    },
    "FlashSystem 5000 EXP": {
        "action": "保留扩展柜（不归并）",
        "template_id": "T-JBOD-24",
        "storage_family": "存储扩展柜",
        "media_type": "Hybrid",
        "rack_units": 2.0,
        "max_drives": 24.0,
        "cache_gb": None,
        "max_controllers": None,
        "controller_basis": None,
        "classify_basis": (
            "FlashSystem 5000 2U24 SAS 扩展柜（机型 4680-24H / 2027-24G 一类）；"
            "max_drives=24 为扩展框盘位上限。不并入控制框平台。"
        ),
        "verify_status": "官网部分核实",
        "original_price_note": "保持 150000",
        "template_reason": "扩展柜继续 T-JBOD-24；仅补 max_drives=24",
    },
    "FlashSystem 5010": {
        "action": "保留并核对字段",
        "template_id": "T-HYB-E",
        "storage_family": "混合阵列",
        "media_type": "Hybrid",
        "rack_units": 2.0,
        "max_drives": 24.0,
        "cache_gb": 64.0,
        "max_controllers": 2.0,
        "controller_basis": "双节点罐（官方 two node canisters，构成一个 I/O group）",
        "classify_basis": (
            "FlashSystem 5010（2072-2H2/2H4）入门闪存/混合控制框；已挂 T-HYB-E。"
            "核对：2U24、双控、缓存按推荐每控 32GiB 共 64GB；平台支持 HDD+SSD → 混合入门。"
        ),
        "verify_status": "官网已核实",
        "original_price_note": "保持 200000",
        "template_reason": "入门混合，维持 T-HYB-E",
    },
    "FlashSystem 5015": {
        "action": "新建平台行（库中不存在；不改名容量行，可逆）",
        "template_id": "T-HYB-E",
        "storage_family": "混合阵列",
        "media_type": "Hybrid",
        "rack_units": 2.0,
        "max_drives": 24.0,
        "cache_gb": 64.0,
        "max_controllers": 2.0,
        "controller_basis": "双节点罐（官方 Two Node Canisters forming a redundant I/O Group）",
        "classify_basis": (
            "IBM Storage FlashSystem 5015（4680-2P4 2U24 / 4680-2P2 2U12）；"
            "入门级，支持 SAS SSD / SAS HDD / NL-SAS。平台同时支持 HDD 与 SSD，"
            "按官方入门混合定位挂 T-HYB-E（不用全闪 T-AFA-M）；全闪/容量示例留给配置器。"
            "max_drives=24 取 2U24 控制框上限；cache_gb=64 为推荐每控 32GiB×2。"
            f"依据: {PRODUCT_PAGE}；硬件指南 {HW_GUIDE}"
        ),
        "verify_status": "官网部分核实",
        "original_price": 200000.0,
        "original_price_note": "新建行暂按同系列 5010/5000 口径 200000；官网容量包价只作配置器参考",
        "template_reason": "官方入门+混合介质 → T-HYB-E；与 5045/5010/5030 同档",
        "create_method": (
            "新建 storage_device 行（model=FlashSystem 5015），容量行 is_archived=true 且别名写入本行。"
            "不采用「把某条容量行改名为平台」：避免把示例配置价/介质误当成平台标价，回滚更清晰。"
        ),
    },
    "FlashSystem 5030": {
        "action": "保留并核对字段",
        "template_id": "T-HYB-E",
        "storage_family": "混合阵列",
        "media_type": "Hybrid",
        "rack_units": 2.0,
        "max_drives": 24.0,
        "cache_gb": 64.0,
        "max_controllers": 2.0,
        "controller_basis": "双节点罐（官方 two node canisters，构成一个 I/O group）",
        "classify_basis": (
            "FlashSystem 5030（2072-3H2/3H4）入门/中端闪存或混合控制框；已挂 T-HYB-E。"
            "核对：2U24、双控、cache 64GB；混合介质能力 → 维持入门混合档。"
        ),
        "verify_status": "官网已核实",
        "original_price_note": "保持 220000",
        "template_reason": "维持 T-HYB-E",
    },
    "FlashSystem 5045": {
        "action": "保留并纠正/核对字段",
        "template_id": "T-HYB-E",
        "storage_family": "混合阵列",
        "media_type": "Hybrid",
        "rack_units": 2.0,
        "max_drives": 24.0,
        "cache_gb": 64.0,
        "max_controllers": 2.0,
        "controller_basis": "双节点罐（官方 Two Node Canisters forming a redundant I/O Group）",
        "classify_basis": (
            "IBM Storage FlashSystem 5045（4680-3P4 2U24 / 4680-3P2 2U12）；"
            "相对 5015 更高性能（官网约 400k vs 140k IOPS），仍属 FlashSystem 5000 入门家族，"
            "支持 SSD+HDD+NL-SAS。平台按混合入门挂 T-HYB-E（不用 T-AFA-M / T-HYB-M）；"
            "全闪示例留给配置器。max_drives=24 为控制框上限。"
            f"依据: {PRODUCT_PAGE}；硬件指南 {HW_GUIDE}"
        ),
        "verify_status": "官网部分核实",
        "original_price_note": "保持 250000",
        "template_reason": (
            "虽性能高于 5015，官方仍归 5000 入门家族且混合定位；"
            "不升中端 T-HYB-M（无 E5700 级缓存/后端代数证据）。维持 T-HYB-E。"
        ),
    },
}

ARCHIVE_REASON_TMPL = "IBM 官网示例配置，已并入 {platform} 别名"

HEADER_FILL = PatternFill("solid", fgColor="1F4E79")
HEADER_FONT = Font(name="Arial", bold=True, color="FFFFFF", size=10)
CELL_FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")


def _load_ibm() -> Dict[str, dict]:
    path = next((p for p in RAW_CANDIDATES if p.exists()), None)
    if not path:
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    out: Dict[str, dict] = {}
    for x in raw:
        name = (x.get("offname") or "").strip()
        if not name:
            continue
        # 去重：同名取第一条
        out.setdefault(name, x)
        out.setdefault(re.sub(r"\s+", " ", name), x)
    return out


def _find_ibm(idx: Dict[str, dict], name: Optional[str]) -> Optional[dict]:
    if not name:
        return None
    if name in idx:
        return idx[name]
    for k, v in idx.items():
        if name in k or k in name:
            return v
    return None


def _parse_cfg(cfg_list: List[str]) -> Dict[str, str]:
    blob = " ".join(cfg_list or [])
    blob = re.sub(r"<br\s*/?>", " ", blob, flags=re.I)
    drives = []
    for m in re.finditer(
        r"(\d+)\s*[x×]\s*([\d.]+)\s*TB\s*([^\s,，;；]*)",
        blob,
        re.I,
    ):
        drives.append(f"{m.group(1)}×{m.group(2)}TB {m.group(3).strip()}")
    cache = None
    m = re.search(r"(\d+)\s*GB\s*高速缓存", blob)
    if m:
        cache = f"{m.group(1)}GB"
    iface = []
    if re.search(r"16\s*Gb?\s*光纤|16Gb", blob, re.I):
        iface.append("16Gb FC")
    if re.search(r"10\s*Gb?\s*iSCSI|10GB iSCSI", blob, re.I):
        iface.append("10Gb iSCSI")
    if re.search(r"1\s*GB?\s*iSCSI|1GB iSCSI", blob, re.I):
        iface.append("1Gb iSCSI")
    if re.search(r"25\s*GB?\s*iSCSI", blob, re.I):
        iface.append("25Gb iSCSI")
    return {
        "drives": "; ".join(drives) if drives else "",
        "cache": cache or "",
        "interface": "; ".join(iface),
        "raw": blob[:500],
    }


def _style_header(ws, ncols: int) -> None:
    for c in range(1, ncols + 1):
        cell = ws.cell(1, c)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = WRAP


def _autosize(ws, max_width: int = 48) -> None:
    for col in ws.columns:
        letter = get_column_letter(col[0].column)
        width = 12
        for cell in col[:80]:
            val = str(cell.value or "")
            width = min(max_width, max(width, min(len(val) + 2, max_width)))
        ws.column_dimensions[letter].width = width


def _write_sheet(ws, headers: List[str], rows: List[List[Any]]) -> None:
    for i, h in enumerate(headers, 1):
        ws.cell(1, i, h)
    for r_i, row in enumerate(rows, 2):
        for c_i, val in enumerate(row, 1):
            cell = ws.cell(r_i, c_i, val)
            cell.font = CELL_FONT
            cell.alignment = WRAP
    _style_header(ws, len(headers))
    _autosize(ws)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{max(1, len(rows)+1)}"


def _price(ctx, device: StorageDevice) -> Dict[str, Any]:
    res = ctx.compute_device(device)
    return {
        "std": res.get("standard_price"),
        "full": res.get("full_price"),
        "family": res.get("storage_family"),
    }


def _apply_platform_fields(device: StorageDevice, spec: Dict[str, Any]) -> None:
    for k in (
        "template_id", "storage_family", "media_type", "rack_units",
        "max_drives", "cache_gb", "max_controllers", "controller_basis",
        "classify_basis", "verify_status",
    ):
        if k in spec and spec[k] is not None:
            setattr(device, k, spec[k])
        elif k in ("cache_gb", "max_controllers", "controller_basis") and k in spec:
            setattr(device, k, spec[k])


def main() -> None:
    ibm_idx = _load_ibm()
    db = SessionLocal()
    ctx = load_storage_context(db)

    scope_ids = list(range(990, 1009))
    devices = {
        d.id: d
        for d in db.query(StorageDevice).filter(StorageDevice.id.in_(scope_ids)).all()
    }

    # --- 平台改前改后 ---
    platform_rows: List[List[Any]] = []
    platform_aliases: Dict[str, List[str]] = {"FlashSystem 5015": [], "FlashSystem 5045": []}

    for did, platform in CAPACITY_MAP.items():
        d = devices.get(did)
        if d:
            platform_aliases.setdefault(platform, []).append(d.model)

    for platform, aliases in platform_aliases.items():
        # unique preserve order
        seen = set()
        uniq = []
        for a in aliases:
            if a not in seen:
                seen.add(a)
                uniq.append(a)
        platform_aliases[platform] = uniq

    # existing platforms + new 5015
    platform_order = [
        ("FlashSystem 5000", 990),
        ("FlashSystem 5000 EXP", 991),
        ("FlashSystem 5010", 992),
        ("FlashSystem 5015", None),
        ("FlashSystem 5030", 1000),
        ("FlashSystem 5045", 1001),
    ]

    for name, did in platform_order:
        spec = PLATFORM_AFTER[name]
        before = {
            "id": None, "standard_id": None, "exists": False,
            "template_id": None, "storage_family": None, "media_type": None,
            "rack_units": None, "max_drives": None, "cache_gb": None,
            "max_controllers": None, "controller_basis": None,
            "classify_basis": None, "verify_status": None,
            "original_price": None, "alias": None,
            "std": None, "full": None,
        }
        after_std = after_full = None
        if did and did in devices:
            d = devices[did]
            before.update({
                "id": d.id, "standard_id": d.standard_id, "exists": True,
                "template_id": d.template_id, "storage_family": d.storage_family,
                "media_type": d.media_type, "rack_units": d.rack_units,
                "max_drives": d.max_drives, "cache_gb": d.cache_gb,
                "max_controllers": d.max_controllers,
                "controller_basis": d.controller_basis,
                "classify_basis": d.classify_basis, "verify_status": d.verify_status,
                "original_price": d.original_price, "alias": d.alias,
            })
            bp = _price(ctx, d)
            before["std"], before["full"] = bp["std"], bp["full"]
            snap = {k: getattr(d, k) for k in (
                "template_id", "storage_family", "media_type", "rack_units",
                "max_drives", "cache_gb", "max_controllers", "controller_basis",
                "classify_basis", "verify_status",
            )}
            _apply_platform_fields(d, spec)
            # 别名预览
            aliases = platform_aliases.get(name, [])
            if aliases:
                d.alias = ";".join(aliases)
            ap = _price(ctx, d)
            after_std, after_full = ap["std"], ap["full"]
            for k, v in snap.items():
                setattr(d, k, v)
            d.alias = before["alias"]
        else:
            # 新建 5015 预览价
            tmp = StorageDevice(
                manufacturer="国际商业机器/IBM",
                series="Storage FlashSystem",
                model="FlashSystem 5015",
                category_3="SAN存储",
                storage_family=spec["storage_family"],
                template_id=spec["template_id"],
                original_price=spec.get("original_price", 200000.0),
                rack_units=spec["rack_units"],
                max_drives=spec["max_drives"],
                cache_gb=spec["cache_gb"],
                media_type=spec["media_type"],
                max_controllers=spec["max_controllers"],
                is_archived=False,
                bom_complete=True,
            )
            ap = _price(ctx, tmp)
            after_std, after_full = ap["std"], ap["full"]

        alias_after = ";".join(platform_aliases.get(name, [])) or (before["alias"] or "")
        platform_rows.append([
            name,
            spec["action"],
            before["exists"],
            before["id"],
            before["standard_id"],
            before["template_id"],
            spec["template_id"],
            before["storage_family"],
            spec["storage_family"],
            before["media_type"],
            spec["media_type"],
            before["rack_units"],
            spec["rack_units"],
            before["max_drives"],
            spec["max_drives"],
            before["cache_gb"],
            spec["cache_gb"],
            before["max_controllers"],
            spec["max_controllers"],
            before["original_price"],
            spec.get("original_price", before["original_price"]),
            before["std"],
            before["full"],
            after_std,
            after_full,
            before["alias"],
            alias_after,
            before["classify_basis"],
            spec["classify_basis"],
            spec["template_reason"],
            spec.get("create_method", ""),
            spec["original_price_note"],
            PRODUCT_PAGE,
            HW_GUIDE,
        ])

    # --- 容量行归并 ---
    merge_rows: List[List[Any]] = []
    for did, platform in CAPACITY_MAP.items():
        d = devices[did]
        ibm_name = IBM_NAME_BY_ID.get(did)
        ibm = _find_ibm(ibm_idx, ibm_name)
        parsed = _parse_cfg(ibm.get("product_serviceconfig") or []) if ibm else {}
        bp = _price(ctx, d)
        merge_rows.append([
            d.id, d.seq_no, d.standard_id, d.model, platform,
            f"写入 {platform}.alias（分号分隔）；本行 is_archived=true",
            ARCHIVE_REASON_TMPL.format(platform=platform),
            "可恢复（is_archived=false + 从平台 alias 移除）",
            d.template_id, d.storage_family, d.media_type,
            d.cache_gb, d.max_drives, d.original_price,
            bp["std"], bp["full"],
            ibm_name or "（官网 cn-zh 未见同名，仍按型号归并）",
            ibm.get("rawOffprice") if ibm else None,
            PAGE_BASE + ibm["cid"] if ibm and ibm.get("cid") else None,
            parsed.get("drives", ""),
            parsed.get("cache", ""),
            parsed.get("interface", ""),
            "否（本轮只出表）",
        ])

    # --- 配置器候选 ---
    cfg_rows: List[List[Any]] = []
    for did, platform in CAPACITY_MAP.items():
        d = devices[did]
        ibm_name = IBM_NAME_BY_ID.get(did)
        ibm = _find_ibm(ibm_idx, ibm_name)
        parsed = _parse_cfg(ibm.get("product_serviceconfig") or []) if ibm else {}
        # 介质类型推断
        media_guess = d.media_type or ""
        if "全闪" in d.model:
            media_guess = "全闪存(SAS SSD)"
        elif "混合" in d.model or "Hybrid" in (ibm_name or ""):
            media_guess = "混合(HDD+SSD)"
        elif "NL-SAS" in d.model:
            media_guess = "NL-SAS HDD"
        elif "SAS硬盘" in d.model:
            media_guess = "SAS HDD"
        cfg_rows.append([
            platform,
            d.model,
            ibm_name or "",
            media_guess,
            parsed.get("drives", "") or f"（库内无/盘位未解析；max_drives={d.max_drives}）",
            parsed.get("cache", "") or (f"{int(d.cache_gb)}GB" if d.cache_gb else "64GB（官网配置普遍）"),
            parsed.get("interface", "") or "16Gb FC / iSCSI（见官网）",
            "双（主/主）控制器",
            d.original_price,
            ibm.get("rawOffprice") if ibm else None,
            "IBM官网价仅作参考，不接入配置器、不写库",
            PAGE_BASE + ibm["cid"] if ibm and ibm.get("cid") else PRODUCT_PAGE,
            "candidate_only",
        ])

    # --- 引用检查 ---
    cap_models = [devices[i].model for i in CAPACITY_MAP]
    platform_models = [n for n, _ in platform_order]
    ref_rows: List[List[Any]] = []

    # matching / alias behavior notes (static analysis)
    ref_rows.append([
        "匹配逻辑 matching.py",
        "—",
        "统一查 device_inventory（不读 storage_device.alias）",
        "归档 storage_device 容量行本身不改变 device_inventory 命中；"
        "但若仅归档存储库、不同步设备库存，报价匹配仍会命中容量型号名。"
        "storage 库关键字搜索不含 alias 字段（仅 model/series/manufacturer/standard_id），"
        "归档后用容量名搜存储库会搜不到平台，除非后续把 alias 纳入搜索。",
        "风险：中（存储库搜索）；低（报价匹配仍靠 device_inventory）",
        "写库时建议：① 存储搜索支持 alias；② device_inventory 同步别名或归档/改指向平台",
    ])

    for m in cap_models + platform_models:
        inv = db.execute(text(
            "SELECT id, model_number, device_price FROM device_inventory "
            "WHERE model_number = :m"
        ), {"m": m}).mappings().all()
        for r in inv:
            kind = "容量型号" if m in cap_models else "平台型号"
            ref_rows.append([
                "device_inventory",
                m,
                f"id={r['id']} price={r['device_price']}",
                f"{kind}在旧设备库存表有精确行；matching.py 会按此名命中",
                "归档 storage_device 后此处仍可匹配，除非同步处理",
                "写库合并时决定是否同步改库存/别名",
            ])

        oh = db.execute(text(
            "SELECT count(*) FROM office_device_inventory WHERE model_number = :m"
        ), {"m": m}).scalar()
        if oh:
            ref_rows.append([
                "office_device_inventory", m, f"count={oh}", "办公库命中", "需关注", "写库时同步评估",
            ])

        qh = db.execute(text(
            "SELECT count(*) FROM quote_history WHERE "
            "coalesce(match_data::text,'') ILIKE :p OR coalesce(quote_data::text,'') ILIKE :p "
            "OR coalesce(import_data::text,'') ILIKE :p OR coalesce(price_adjust_data::text,'') ILIKE :p"
        ), {"p": f"%{m}%"}).scalar()
        if qh:
            ref_rows.append([
                "quote_history", m, f"count={qh}", "历史报价 JSON 含该型号名", "历史只读，不受归档影响", "无需改",
            ])

        mo = db.execute(text(
            "SELECT count(*) FROM manual_matching_override "
            "WHERE original_model ILIKE :p OR matched_model_number ILIKE :p"
        ), {"p": f"%{m}%"}).scalar()
        if mo:
            ref_rows.append([
                "manual_matching_override", m, f"count={mo}", "手动匹配覆盖含该名", "需关注", "写库时检查",
            ])

        # storage alias participation
        if m in cap_models:
            plat = next(CAPACITY_MAP[i] for i in CAPACITY_MAP if devices[i].model == m)
            ref_rows.append([
                "storage_device.alias（拟）",
                m,
                f"拟写入 {plat}.alias",
                "当前存储库列表/搜索不读 alias；引擎计价对归档行直接返回已归档",
                "仅靠 alias 不能保证匹配命中",
                "写库前补搜索/匹配对 alias 的支持，或同步 device_inventory",
            ])

    # --- 其他品牌同类 ---
    other = db.execute(text("""
      SELECT id, seq_no, manufacturer, model, is_archived, template_id, original_price
      FROM storage_device
      WHERE model ~* '([[:digit:]]+(\\.[[:digit:]]+)?[[:space:]]*TB|全闪存[[:digit:]]|混合[[:digit:]]|硬盘[[:digit:]])'
        AND model !~* 'FlashSystem 5015|FlashSystem 5045'
      ORDER BY manufacturer, model
    """)).mappings().all()
    other_rows = [[
        r["id"], r["seq_no"], r["manufacturer"], r["model"],
        r["is_archived"], r["template_id"], r["original_price"],
        "只读清单，本轮不改",
    ] for r in other]
    other_summary: Dict[str, int] = {}
    for r in other:
        other_summary[r["manufacturer"]] = other_summary.get(r["manufacturer"], 0) + 1

    # --- 说明 ---
    notes = [
        ["项目", "内容"],
        ["范围", "storage_device 990–1008：FlashSystem 5000/EXP/5010、5015 容量行、5030、5045 平台+容量行"],
        ["本轮动作", "只出预览 Excel，不写库、不接入配置器、不改 device_spec_product"],
        ["5015 平台", "库中无「FlashSystem 5015」平台行 → 预览新建；不改名容量行（可逆：删除新建行 + 解档容量行）"],
        ["模板选择", "5015/5045/5000/5010/5030 挂 T-HYB-E（入门混合）。理由：官方定位入门家族且支持 HDD+SSD；平台不选 T-AFA-M"],
        ["5045 为何不升中端", "虽 IOPS 高于 5015，仍属 FlashSystem 5000 入门家族，无中端缓存/后端代数证据 → 不挂 T-HYB-M"],
        ["最大盘位", "平台 max_drives=24 = 2U24 控制框上限；不用官网示例配置的 12/14/20 盘"],
        ["缓存", "cache_gb=64（推荐每控 32GiB，双控共 64GB）；硬件指南基础可为每控 16GiB"],
        ["容量行", "alias 写入对应平台（分号分隔）；is_archived=true；archive_reason 固定文案；可恢复"],
        ["配置器", "官网示例配置整理为候选表；IBM 价仅参考；不接入、不写库"],
        ["引用", "quote_history/手动覆盖无命中；device_inventory 有精确容量行；matching 不读 storage alias"],
        ["其他品牌同类", f"只读扫描共 {len(other)} 条（按厂商：{other_summary}）"],
        ["写库前提", "负责人确认后写库；合并时在主仓库目录 git merge --ff-only，不推送"],
        ["分支对齐", "本工作区已 ff-only 对齐本机 main（含 TS4300/FlashSystem 近期提交）"],
    ]

    wb = Workbook()
    ws0 = wb.active
    ws0.title = "说明"
    for r_i, row in enumerate(notes, 1):
        for c_i, val in enumerate(row, 1):
            cell = ws0.cell(r_i, c_i, val)
            cell.font = Font(name="Arial", bold=(r_i == 1 or c_i == 1), size=10)
            cell.alignment = WRAP
    ws0.column_dimensions["A"].width = 18
    ws0.column_dimensions["B"].width = 90

    ws1 = wb.create_sheet("平台型号改前改后")
    _write_sheet(ws1, [
        "平台型号", "动作", "库中已存在", "现id", "现standard_id",
        "模板前", "模板后", "家族前", "家族后", "介质前", "介质后",
        "U前", "U后", "max_drives前", "max_drives后", "cache前", "cache后",
        "max_controllers前", "max_controllers后",
        "original_price前", "original_price后",
        "标准价前", "满配价前", "标准价后", "满配价后",
        "alias前", "alias后(预览)",
        "classify_basis前", "classify_basis后",
        "模板理由", "新建方式说明", "原价说明", "产品页", "硬件指南",
    ], platform_rows)

    ws2 = wb.create_sheet("容量行归并去向")
    _write_sheet(ws2, [
        "id", "seq_no", "standard_id", "容量型号", "并入平台",
        "归并动作", "archive_reason", "可恢复",
        "现模板", "现家族", "现介质", "现cache", "现max_drives", "original_price",
        "现标准价", "现满配价",
        "IBM官网配置名", "IBM官网价(参考)", "IBM URL",
        "解析盘型盘数", "解析缓存", "解析接口",
        "本轮写库",
    ], merge_rows)

    ws3 = wb.create_sheet("配置器候选")
    _write_sheet(ws3, [
        "平台型号", "容量型号(库)", "IBM配置名", "介质类型",
        "盘型盘数", "缓存", "接口", "控制器",
        "库内original_price", "IBM官网价(参考)", "备注", "来源URL", "状态",
    ], cfg_rows)

    ws4 = wb.create_sheet("引用检查")
    _write_sheet(ws4, [
        "来源", "型号", "命中详情", "说明", "归档影响", "建议",
    ], ref_rows)

    ws5 = wb.create_sheet("其他品牌同类清单")
    _write_sheet(ws5, [
        "id", "seq_no", "manufacturer", "model", "is_archived", "template_id", "original_price", "备注",
    ], other_rows)

    ws6 = wb.create_sheet("其他品牌汇总")
    _write_sheet(ws6, ["manufacturer", "数量"], [[k, v] for k, v in sorted(other_summary.items(), key=lambda x: -x[1])])
    ws6.append(["合计", len(other)])

    OUT.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT)
    db.close()
    print(f"wrote {OUT} ({OUT.stat().st_size} bytes)")
    print(f"platforms={len(platform_rows)} capacity={len(merge_rows)} cfg={len(cfg_rows)} refs={len(ref_rows)} other={len(other)}")


if __name__ == "__main__":
    main()
