"""存储配置器补原厂硬盘件（第一批：75 个未配齐型号）。

负责人 2026-12-11 定：只用公开资料（官网、QuickSpecs、规格书、兼容列表），不申请厂商账号。
- 硬盘件为具体件，pn = 品牌前缀 + 原厂 PN，spec_pn 挂硬盘规格件（容量 + 介质 + 接口）。
- 新品价、备件价沿用所挂规格件现价，不用厂商官网价；规格件没有价的，具体件也不写价。
- 每个型号在配置器「硬盘」组列出公开资料支持的原厂盘；默认项与标配/满配数量沿用两层改造前
  原 BOM 的硬盘行（规格 + 数量），型号支持同规格原厂盘时取它，否则取同介质同接口最接近的容量。
- 默认盘所挂规格件有现价才置 bom_complete = true；否则保持未配齐，列出原因。
- 不动其他型号、模板与已有部件价。ME5012 复用 D-069 已建的 Dell 配置器硬盘具体件，不重复建件。

资料由子智能体实看官网采集，原样存于 storage_disk_sources_20261211/*.json。

  cd backend && python -m scripts.storage_configurator_disks_20261211            # 试算预览：事务内写入后计算，回滚
  cd backend && python -m scripts.storage_configurator_disks_20261211 --write    # 负责人确认后：pg_dump 备份再提交
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

BACKEND = Path(__file__).resolve().parents[1]
ROOT = BACKEND.parent
SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(SCRIPTS))

from app.database import SessionLocal  # noqa: E402
from app.models.storage_pricing import StorageDevice, StorageDeviceOption, StoragePricingPart  # noqa: E402
from app.storage_pricing.engine import load_storage_context  # noqa: E402

from storage_price_snapshot_20261211 import _spare_totals  # noqa: E402

TZ = ZoneInfo("Asia/Shanghai")
STAMP = "2026-12-11"
SRC_DIR = SCRIPTS / "storage_disk_sources_20261211"
XLSX = ROOT / "outputs" / f"存储配置器补硬盘件_{STAMP.replace('-', '')}.xlsx"
BEFORE_SNAPSHOT = Path(os.getenv(
    "AIQ_TWO_LAYER_SNAPSHOT",
    "/Users/yangkun/Downloads/独立开发项目/AI报价系统/pilot/备份_20261211_存储两层第一步/snapshot_before.json",
))
GROUP = "硬盘"
REMARK_TAG = "存储配置器补硬盘（2026-12-11）"

BRAND_PREFIX = {"NetApp": "NTAP", "Dell": "DELL", "HPE": "HPE", "Synology": "SYN",
                "Seagate": "SEAGATE", "WD": "WD", "Exascend": "EXASCEND", "Toshiba": "TOSHIBA"}
# 厂商标称容量 → 库内规格件容量口径
CAP_NORMALIZE = {1900: 1920, 3800: 3840, 7600: 7680, 15300: 15360, 30500: 30720, 30600: 30720, 30700: 30720}


# ---------------------------------------------------------------------------
# 型号 → 资料条目、可装盘的筛选条件、默认盘偏好
# ---------------------------------------------------------------------------
def _desc_has(*tags):
    return lambda d: any(t in (d.get("description") or "") for t in tags)


def _iface(*names):
    return lambda d: d.get("interface") in names


def _form(ff):
    return lambda d: d.get("form_factor") == ff


def _ssd(d):
    return d.get("media") == "SSD"


def _all(*preds):
    return lambda d: all(p(d) for p in preds)


AFF_SAS = ("netapp_aff", _iface("SAS"), "DS224C SAS 盘位")
AFF_NVME = ("netapp_aff", _iface("NVMe"), "NVMe 盘位（内置或 NS224）")


def _e(platform, encl, ssd_only=False):
    pred = _desc_has(encl) if not ssd_only else _all(_desc_has(encl), _ssd)
    return ("netapp_e", pred, f"{encl} 盘位", platform)


MODEL_PLAN: Dict[str, Dict[str, Any]] = {
    # NetApp AFF
    "STO-00014": dict(key="AFF A150", src=AFF_SAS), "STO-00015": dict(key="AFF A200", src=AFF_SAS),
    "STO-00016": dict(key="AFF A220", src=AFF_SAS), "STO-00017": dict(key="AFF A250", src=AFF_NVME),
    "STO-00018": dict(key="AFF A300", src=AFF_SAS), "STO-00019": dict(key="AFF A320", src=AFF_NVME),
    "STO-00020": dict(key="AFF A400", src=AFF_NVME), "STO-00021": dict(key="AFF A700", src=AFF_NVME),
    "STO-00022": dict(key="AFF A700s", src=AFF_SAS), "STO-00023": dict(key="AFF A800", src=AFF_NVME),
    "STO-00024": dict(key="AFF A900", src=AFF_NVME), "STO-00025": dict(key="AFF C190", src=AFF_SAS),
    "STO-00026": dict(key="AFF C250", src=AFF_NVME, allow_encrypted=True),
    # NetApp E / EF：按控制框或盘框型号取对应 FRU
    "STO-00041": dict(src=_e("E2600", "DE1600")), "STO-00042": dict(src=_e("E2600", "DE5600")),
    "STO-00043": dict(src=_e("E2600", "DE6600")), "STO-00044": dict(src=_e("E2700", "DE5600")),
    "STO-00045": dict(src=_e("E2700", "DE1600")), "STO-00046": dict(src=_e("E2700", "DE5600")),
    "STO-00047": dict(src=_e("E2700", "DE6600")), "STO-00049": dict(src=_e("E2800", "DE224C")),
    "STO-00051": dict(src=_e("E2800", "DE212C")), "STO-00052": dict(src=_e("E2800", "DE224C")),
    "STO-00053": dict(src=_e("E2800", "DE460C")), "STO-00056": dict(src=_e("E5400", "DE5600")),
    "STO-00057": dict(src=_e("E5400", "DE1600")), "STO-00058": dict(src=_e("E5400", "DE5600")),
    "STO-00059": dict(src=_e("E5400", "DE6600")), "STO-00060": dict(src=_e("E5500", "DE5600")),
    "STO-00061": dict(src=_e("E5500", "DE1600")), "STO-00062": dict(src=_e("E5500", "DE5600")),
    "STO-00063": dict(src=_e("E5500", "DE6600")), "STO-00064": dict(src=_e("E5600", "DE5600")),
    "STO-00065": dict(src=_e("E5600", "DE1600")), "STO-00066": dict(src=_e("E5600", "DE5600")),
    "STO-00067": dict(src=_e("E5600", "DE6600")), "STO-00068": dict(src=_e("E5700", "DE224C")),
    "STO-00069": dict(src=_e("E5700", "DE224C")), "STO-00070": dict(src=_e("E5700", "DE460C")),
    "STO-00074": dict(src=_e("EF550", "DE5600", True)), "STO-00075": dict(src=_e("EF560", "DE5600", True)),
    "STO-00076": dict(src=_e("EF570", "DE224C", True)),
    # NetApp FAS：内置盘位与所配盘框
    "STO-00095": dict(key="FAS2620", src=("netapp_fas", _desc_has("DS212C"), "内置 3.5\" 盘位（DS212C 同款盘）")),
    "STO-00096": dict(key="FAS2650", src=("netapp_fas", _desc_has("DS224C"), "内置 2.5\" 盘位（DS224C 同款盘）")),
    "STO-00099": dict(key="FAS2720", src=("netapp_fas", _desc_has("DS212C"), "内置 3.5\" 盘位（DS212C 同款盘）")),
    "STO-00100": dict(key="FAS2750", src=("netapp_fas", _desc_has("DS224C"), "内置 2.5\" 盘位（DS224C 同款盘）")),
    "STO-00142": dict(key="FAS8040", src=("netapp_fas", _desc_has("DS224C"), "DS224C 盘框")),
    "STO-00145": dict(key="FAS8200", src=("netapp_fas", _desc_has("DS224C"), "DS224C 盘框")),
    "STO-00146": dict(key="FAS8300", src=("netapp_fas", _desc_has("DS460C"), "DS460C 盘框")),
    "STO-00148": dict(key="FAS8700", src=("netapp_fas", _desc_has("DS460C"), "DS460C 盘框")),
    # Dell
    "STO-00732": dict(key="ME412", src=("dell_hpe", lambda d: True, "ME4 支持列表")),
    "STO-00733": dict(key="ME412", src=("dell_hpe", lambda d: True, "ME4 支持列表")),
    "STO-03125": dict(key="ME424", src=("dell_hpe", lambda d: True, "ME4 支持列表")),
    "STO-00736": dict(key="ME5012", reuse_like="DELL-ME5012-%"),
    "STO-00737": dict(key="ME5024", src=("dell_hpe", lambda d: True, "ME5 支持列表")),
    "STO-00846": dict(key="Unity XT 380", src=("dell_hpe", _form("2.5"), "25 盘位 2.5\" DPE/DAE")),
    "STO-03233": dict(key="Unity XT 380", src=("dell_hpe", _form("2.5"), "25 盘位 2.5\" DPE/DAE")),
    "STO-00862": dict(key="Unity XT 380", src=("dell_hpe", _form("2.5"), "25 盘位 2.5\" DPE/DAE")),
    "STO-00850": dict(key="Unity XT 480", src=("dell_hpe", _form("2.5"), "25 盘位 2.5\" DPE/DAE")),
    "STO-00864": dict(key="Unity XT 480", src=("dell_hpe", _form("2.5"), "25 盘位 2.5\" DPE/DAE")),
    "STO-00860": dict(key="Unity XT 680", src=("dell_hpe", _form("2.5"), "25 盘位 2.5\" DPE/DAE")),
    "STO-00866": dict(key="Unity XT 680", src=("dell_hpe", _form("2.5"), "25 盘位 2.5\" DPE/DAE")),
    "STO-00868": dict(key="Unity XT 880", src=("dell_hpe", _form("2.5"), "25 盘位 2.5\" DPE/DAE")),
    "STO-00869": dict(key="Unity XT 880F", src=("dell_hpe", _form("2.5"), "25 盘位 2.5\" DPE/DAE")),
    # HPE
    "STO-01708": dict(key="MSA 2060", src=("dell_hpe", _form("2.5"), "SFF 2U24 盘位")),
    # 群晖、威联通（兼容列表）
    "STO-02616": dict(key="DS223", src=("nas", lambda d: True, "兼容列表"), default_pn="HAT3300-4T"),
    "STO-02617": dict(key="DS223j", src=("nas", lambda d: True, "兼容列表"), default_pn="HAT3300-4T"),
    "STO-02607": dict(key="DS2422+", src=("nas", lambda d: True, "兼容列表"), default_pn="HAT5300-4T"),
    "STO-02633": dict(key="RS1221RP+", src=("nas", lambda d: True, "兼容列表"), default_pn="HAT5300-4T"),
    "STO-02645": dict(key="RS422+", src=("nas", lambda d: True, "兼容列表"), default_pn="HAT5300-4T"),
    "STO-03305": dict(key="TL-D1600S", src=("nas", lambda d: True, "兼容列表"), default_pn="ST4000VN008"),
    "STO-03307": dict(key="TL-D800C", src=("nas", lambda d: True, "兼容列表"), default_pn="ST4000VN008"),
    "STO-02930": dict(key="TS-1673AU-RP", src=("nas", lambda d: True, "兼容列表"), default_pn="ST4000VN008"),
    "STO-03410": dict(key="TS-873AeU-RP", src=("nas", lambda d: True, "兼容列表"), default_pn="ST4000VN006-3CW104"),
    "STO-03157": dict(key="TS-h1886XU-RP", src=("nas", lambda d: True, "兼容列表"), default_pn="ST4000NE001"),
}

DEFAULT_BASIS_EXTRA = {
    "STO-00099": "官方套装 FAS2720A-PACK-130 为 12×8TB，可作满配参照。",
    "STO-00100": "官方套装 FAS2750A-EXP-236 为 4×960GB + 20×1.8TB。",
    "STO-00736": "Dell ME5212 默认配置器默认 2×8TB；此处沿用原 BOM 半配 6 盘，与模板可比。",
    "STO-00737": "ME5 规格书最少 2 盘；沿用原 BOM 半配 12 盘。",
    "STO-01708": "HPE Smart Choice SFF 套装出厂 12×2.4TB，与原 BOM 标配 12 盘一致。",
    "STO-00025": "C190 只随 960GB SSD 出货（8/12/18/24 盘档）。",
    "STO-00026": "C250 为 NVMe QLC，公开资料只找到加密（SED）QLC 盘号。",
}


# ---------------------------------------------------------------------------
# 资料读取与规整
# ---------------------------------------------------------------------------
def load_sources() -> Dict[str, Dict[str, Any]]:
    out = {}
    for f in ("netapp_aff", "netapp_e", "netapp_fas", "dell_hpe", "nas"):
        data = json.loads((SRC_DIR / f"{f}.json").read_text(encoding="utf-8"))
        items = data.get("models") or data.get("platforms")
        out[f] = {(m.get("model") or m.get("platform")): m for m in items}
    return out


def _encrypted(d) -> bool:
    return bool(d.get("nse") or d.get("sed") or d.get("fde"))


def _is_pack(d) -> bool:
    return (d.get("description") or "").lower().startswith(("6-pack", "6 pack"))


def _brand(src: str, d: Dict[str, Any]) -> str:
    if src.startswith("netapp"):
        return "NetApp"
    if src == "dell_hpe":
        return "HPE" if (d.get("description") or "").startswith("HPE") else "Dell"
    return d.get("brand") or ""


def norm_cap(cap) -> int:
    cap = int(round(float(cap)))
    return CAP_NORMALIZE.get(cap, cap)


def cap_label(cap: int) -> str:
    return f"{cap / 1000:g}TB" if cap >= 1000 else f"{cap}GB"


def spec_pn_for(media: str, iface: str, cap: int) -> str:
    if media == "HDD":
        if iface == "SAS":
            return f"STO-HDD-SAS{int(round(cap / 100)):02d}"
        return f"STO-HDD-{iface.replace('-', '')}{cap // 1000 if cap % 1000 == 0 else cap / 1000:g}"
    tag = {"NVMe": "NVME"}.get(iface, iface)
    return f"STO-SSD-{tag}{int(round(cap / 10)):03d}"


def spec_desc(media: str, iface: str, cap: int) -> str:
    if media == "HDD":
        speed = {"SAS": "10K ", "NL-SAS": "7.2K "}.get(iface, "")
        return f"{cap_label(cap)} {speed}{iface}"
    return f"{cap_label(cap)} {iface} SSD"


def clean_desc(pn: str, desc: Optional[str]) -> str:
    """去掉采集备注：只留第一句，去掉固件号与重复的 PN 前缀。"""
    text = (desc or "").split(". ")[0].rstrip(".")
    text = re.sub(r",\s*firmware\b.*$", "", text)
    return re.sub(rf"^(Dell\s+)?{re.escape(pn)}:\s*", "", text).strip()


class Planner:
    def __init__(self, db):
        self.db = db
        self.sources = load_sources()
        self.parts = {p.pn: p for p in db.query(StoragePricingPart).all()}
        self.spec_by_key = {}
        for p in self.parts.values():
            if p.layer == "规格件" and p.part_class == "硬盘":
                a = p.attrs or {}
                self.spec_by_key[(a.get("media"), a.get("interface"), int(a.get("capacity_gb")))] = p.pn
        self.new_specs: Dict[str, Dict[str, Any]] = {}
        self.new_parts: Dict[str, Dict[str, Any]] = {}
        self.models: List[Dict[str, Any]] = []
        self.next_sort = max(p.sort_order or 0 for p in self.parts.values()) + 10
        before = json.loads(BEFORE_SNAPSHOT.read_text(encoding="utf-8"))
        self.orig_disk = {}
        self.orig_sw: Dict[str, List[Tuple[str, float, float]]] = defaultdict(list)
        self.orig_price = {sid: (s.get("standard_price"), s.get("full_price")) for sid, s in before.items()}
        self.new_sw_parts: Dict[str, Dict[str, Any]] = {}
        for sid, snap in before.items():
            for pn, q, f in snap.get("bom") or []:
                if pn.startswith(("STO-HDD-", "STO-SSD-")):
                    self.orig_disk[sid] = (pn, q, f)
                elif pn.startswith("STO-SW-"):
                    self.orig_sw[sid].append((pn, float(q), float(f)))

    def _sort(self) -> int:
        v = self.next_sort
        self.next_sort += 10
        return v

    def spec_for(self, media, iface, cap) -> str:
        key = (media, iface, cap)
        if key in self.spec_by_key:
            return self.spec_by_key[key]
        pn = spec_pn_for(media, iface, cap)
        if pn in self.parts:
            raise SystemExit(f"规格件 PN {pn} 已存在但参数不同，请人工处理")
        self.new_specs[pn] = dict(
            pn=pn, part_class="硬盘", layer="规格件", description=spec_desc(media, iface, cap),
            attrs={"capacity_gb": cap, "media": media, "interface": iface},
            remark=f"{REMARK_TAG}新建规格件。暂无价，待第二步采价（D-068）。", sort_order=self._sort(),
        )
        self.spec_by_key[key] = pn
        return pn

    def spec_price(self, spec_pn: str) -> Dict[str, Any]:
        sp = self.parts.get(spec_pn)
        if sp is None:
            return {}
        return dict(price_value=sp.price_value, price_formula=sp.price_formula, price_nature=sp.price_nature,
                    spare_value=sp.spare_value, spare_formula=sp.spare_formula, spare_nature=sp.spare_nature)

    @staticmethod
    def priced(price: Dict[str, Any]) -> bool:
        return bool(price.get("price_formula")) or price.get("price_value") is not None

    def concrete_for(self, brand: str, d: Dict[str, Any], spec_pn: str, alternates: List[str]) -> str:
        pn = f"{BRAND_PREFIX.get(brand, brand.upper())}-{d['pn'].upper()}"
        if pn in self.parts and pn not in self.new_parts:
            return pn
        if pn in self.new_parts:
            row = self.new_parts[pn]
            for alt in alternates:
                if alt not in row["alternates"]:
                    row["alternates"].append(alt)
            return pn
        cap = norm_cap(d["capacity_gb"])
        attrs = {"capacity_gb": cap, "media": d["media"], "interface": d["interface"]}
        if d.get("form_factor"):
            attrs["form_factor"] = d["form_factor"]
        if d.get("rpm") and d["media"] == "HDD":
            attrs["rpm"] = int(d["rpm"])
        price = self.spec_price(spec_pn)
        has_price = self.priced(price)
        row = dict(
            pn=pn, part_class="硬盘", layer="具体件", spec_pn=spec_pn, brand=brand,
            vendor_pn=d["pn"], description=f"{brand} {d['pn']}：{clean_desc(d['pn'], d.get('description'))}",
            attrs=attrs, apply_brand_coef=False, sort_order=self._sort(),
            price_value=price.get("price_value") if has_price else None,
            price_formula=price.get("price_formula") if has_price else None,
            price_nature=price.get("price_nature") if has_price else None,
            price_source=f"沿用规格件 {spec_pn}" if has_price else None,
            price_date=STAMP if has_price else None,
            spare_value=price.get("spare_value"), spare_formula=price.get("spare_formula"),
            spare_nature=price.get("spare_nature"),
            spare_source=f"沿用规格件 {spec_pn}" if (price.get("spare_formula") or price.get("spare_value") is not None) else None,
            source_url=d.get("source_url"), source_kind=d.get("source_kind"), alternates=list(alternates),
            spec_priced=has_price,
        )
        self.new_parts[pn] = row
        return pn

    def brand_of(self, manufacturer: str) -> str:
        m = (manufacturer or "").lower()
        if "netapp" in m:
            return "NetApp"
        if "dell" in m or "易安信" in manufacturer:
            return "Dell"
        if "hpe" in m or "惠普" in manufacturer:
            return "HPE"
        if "synology" in m or "群晖" in manufacturer:
            return "Synology"
        if "qnap" in m or "威联通" in manufacturer:
            return "QNAP"
        return manufacturer.split("/")[0]

    def sw_concrete_for(self, brand: str, spec_pn: str) -> str:
        """原型号 BOM 的 STO-SW-* 规格件改挂品牌具体件，价格沿用规格件。"""
        suffix = spec_pn.replace("STO-", "")
        pn = f"{BRAND_PREFIX[brand]}-{suffix}"
        if pn in self.parts and pn not in self.new_sw_parts:
            return pn
        if pn in self.new_sw_parts:
            return pn
        sp = self.parts[spec_pn]
        price = self.spec_price(spec_pn)
        row = dict(
            pn=pn, part_class="软件许可", layer="具体件", spec_pn=spec_pn, brand=brand,
            vendor_pn=pn, description=f"{brand} {sp.description}",
            attrs=dict(sp.attrs or {}), apply_brand_coef=False, sort_order=self._sort(),
            price_value=price.get("price_value"), price_formula=price.get("price_formula"),
            price_nature=price.get("price_nature") or sp.price_nature,
            price_source=f"沿用规格件 {spec_pn}（补回原型号 BOM 软件许可行）",
            price_date=STAMP, spare_value=price.get("spare_value"), spare_formula=price.get("spare_formula"),
            spare_nature=price.get("spare_nature"), spare_source=None, source_url=None,
            source_kind="原型号BOM", alternates=[], spec_priced=True,
        )
        self.new_sw_parts[pn] = row
        return pn

    def candidates(self, sid: str, plan: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], Dict[str, Any], str]:
        src, pred, scope = plan["src"][:3]
        key = plan.get("key") or plan["src"][3]
        entry = self.sources[src][key]
        drives = [d for d in entry["drives"] if pred(d) and not _is_pack(d)]
        plain = [d for d in drives if not _encrypted(d)]
        if plain or not plan.get("allow_encrypted"):
            drives = plain
        groups: Dict[tuple, List[Dict[str, Any]]] = {}
        for d in drives:
            k = (d["interface"], d["media"], norm_cap(d["capacity_gb"]), d.get("form_factor"), d.get("rpm"))
            groups.setdefault(k, []).append(d)
        cands = []
        for k, ds in groups.items():
            want = plan.get("default_pn")
            rep = next((x for x in ds if want and x["pn"] == want), ds[0])
            cands.append(dict(rep=rep, alternates=[x["pn"] for x in ds if x is not rep],
                              brand=_brand(src, rep), cap=k[2], media=k[1], iface=k[0]))
        cands.sort(key=lambda c: (c["media"], c["iface"], c["cap"]))
        return cands, entry, scope

    def reuse_candidates(self, like: str) -> List[Dict[str, Any]]:
        prefix = like.rstrip("%")
        out = []
        for p in self.parts.values():
            if p.pn.startswith(prefix) and p.part_class == "硬盘" and p.layer == "具体件" and "SED" not in p.pn:
                a = p.attrs or {}
                out.append(dict(pn=p.pn, cap=int(a["capacity_gb"]), media=a["media"], iface=a["interface"],
                                spec_pn=p.spec_pn, desc=p.description))
        out.sort(key=lambda c: (c["media"], c["iface"], c["cap"]))
        return out

    def plan_model(self, dev: StorageDevice) -> None:
        sid = dev.standard_id
        plan = MODEL_PLAN[sid]
        orig_pn, orig_std, orig_full = self.orig_disk[sid]
        osp = self.parts[orig_pn].attrs
        o_media, o_iface, o_cap = osp["media"], osp["interface"], int(osp["capacity_gb"])
        rows: List[Dict[str, Any]] = []
        entry: Dict[str, Any] = {}
        if plan.get("reuse_like"):
            entry = self.sources["dell_hpe"][plan["key"]]
            scope = "Dell 官网 ME5 配置页已建具体件（D-069）"
            for c in self.reuse_candidates(plan["reuse_like"]):
                rows.append(dict(pn=c["pn"], spec_pn=c["spec_pn"], cap=c["cap"], media=c["media"], iface=c["iface"],
                                 vendor_pn="（Dell 配置页选项，无订购号）", source_kind="官网",
                                 source_url="Dell 美国站 ME5212 默认配置器 promo_me5212_1", new=False,
                                 desc=c["desc"]))
        else:
            cands, entry, scope = self.candidates(sid, plan)
            for c in cands:
                d = c["rep"]
                spec_pn = self.spec_for(c["media"], c["iface"], c["cap"])
                pn = self.concrete_for(c["brand"], d, spec_pn, c["alternates"])
                rows.append(dict(pn=pn, spec_pn=spec_pn, cap=c["cap"], media=c["media"], iface=c["iface"],
                                 vendor_pn=d["pn"], source_kind=d.get("source_kind"), source_url=d.get("source_url"),
                                 new=pn in self.new_parts, desc=d.get("description")))

        exact = [r for r in rows if (r["media"], r["iface"], r["cap"]) == (o_media, o_iface, o_cap)]
        want = plan.get("default_pn")
        if want:
            exact = sorted(exact, key=lambda r: r["vendor_pn"] != want)
        if exact:
            default = exact[0]
            how = f"与原 BOM 同规格（{orig_pn}）"
        else:
            same = [r for r in rows if r["media"] == o_media and r["iface"] == o_iface] or \
                   [r for r in rows if r["media"] == o_media] or rows
            default = min(same, key=lambda r: (abs(math.log(r["cap"] / o_cap)), -r["cap"])) if same else None
            how = (f"原 BOM 规格 {orig_pn} 不在公开支持列表，取同介质同接口最接近的 {cap_label(default['cap'])}"
                   if default else "公开资料没有可用硬盘")
        spec_ok = default is not None and self.priced(self.spec_price(default["spec_pn"]))
        platform_max = entry.get("max_drives")
        basis = (f"标配/满配沿用两层改造前原 BOM 硬盘行 {orig_pn} {orig_std:g}/{orig_full:g}；{how}。"
                 f"满配 {orig_full:g} 为本型号配置器满配盘位（控制框 + 已配扩展柜上限），"
                 f"平台官方上限 {platform_max if platform_max else '—'} 盘。{DEFAULT_BASIS_EXTRA.get(sid, '')}").strip()
        reason = None
        if not rows:
            reason = "公开资料没有查到该型号的原厂硬盘清单"
        elif not spec_ok:
            reason = (f"公开资料齐（{len(rows)} 个原厂盘选项），但默认盘 {default['vendor_pn']} 所挂规格件 "
                      f"{default['spec_pn']}（{cap_label(default['cap'])} {default['iface']} {default['media']}）没有现价："
                      f"{'原 BOM 的 ' + orig_pn + ' 规格该型号不支持' if not exact else ''}")
        options = []
        for i, r in enumerate(sorted(rows, key=lambda r: (r is not default, r["media"], r["iface"], r["cap"]))):
            is_def = r is default
            note = (basis if is_def else
                    f"可选；上限按本型号满配盘位 {orig_full:g}，平台官方上限 {platform_max if platform_max else '—'} 盘")
            options.append(dict(standard_id=sid, option_group=GROUP, select_type="数量", pn=r["pn"],
                                is_default=is_def, default_qty=float(orig_std) if is_def else 0.0,
                                max_qty=float(orig_full), sort_order=100 + i * 10, note=note,
                                row={**r, "kind": "硬盘"}))
        # 补回原型号 BOM 的软件许可行（具体件挂规格件，默认选中，数量照原 BOM）
        sw_opts = []
        if (bool(rows) and spec_ok) and self.orig_sw.get(sid):
            brand = self.brand_of(dev.manufacturer)
            for j, (spec_pn, qty, full) in enumerate(self.orig_sw[sid]):
                cpn = self.sw_concrete_for(brand, spec_pn)
                sw_opts.append(dict(
                    standard_id=sid, option_group="软件许可", select_type="数量", pn=cpn,
                    is_default=True, default_qty=qty, max_qty=full, sort_order=200 + j * 10,
                    note=f"补回两层改造前原型号 BOM 软件许可行 {spec_pn}×{qty:g}/{full:g}",
                    row=dict(pn=cpn, spec_pn=spec_pn, vendor_pn=cpn, source_kind="原型号BOM",
                             source_url=None, new=cpn in self.new_sw_parts, kind="软件许可",
                             desc=self.parts[spec_pn].description),
                ))
            options.extend(sw_opts)
        self.models.append(dict(
            standard_id=sid, manufacturer=dev.manufacturer, series=dev.series, model=dev.model,
            scope=scope, orig=(orig_pn, orig_std, orig_full), default=default, exact=bool(exact),
            complete=bool(rows) and spec_ok, reason=reason, basis=basis, options=options,
            sw_opts=sw_opts, platform_max=platform_max, platform_max_src=entry.get("max_drives_source"),
            typical=entry.get("typical_config"),
        ))

    def build(self) -> "Planner":
        devs = (self.db.query(StorageDevice)
                .filter(StorageDevice.standard_id.in_(list(MODEL_PLAN))).order_by(StorageDevice.standard_id).all())
        assert len(devs) == len(MODEL_PLAN) == 75, len(devs)
        for d in devs:
            if d.bom_complete:
                raise SystemExit(f"{d.standard_id} 已是配齐状态，与任务前提不符")
            self.plan_model(d)
        return self


# ---------------------------------------------------------------------------
# 写入（事务内）与试算
# ---------------------------------------------------------------------------
PART_COLS = ("pn", "part_class", "layer", "spec_pn", "brand", "description", "attrs", "apply_brand_coef",
             "sort_order", "price_value", "price_formula", "price_nature", "price_source", "price_date",
             "spare_value", "spare_formula", "spare_nature", "spare_source")


def apply_plan(db, pl: Planner, *, phase1: bool = False) -> None:
    """写入规格件、具体件、选项与 bom_complete。

    phase1=True：只给能补齐的型号写选项并标 bom_complete；硬盘具体件/规格件仍全写（含给第二段用的无价件）。
    phase1=False：预览模式，75 个型号的选项都进事务，方便试算后回滚。
    """
    for s in pl.new_specs.values():
        if s["pn"] in pl.parts:
            continue
        db.add(StoragePricingPart(apply_brand_coef=False, **{k: s[k] for k in
                                  ("pn", "part_class", "layer", "description", "attrs", "remark", "sort_order")}))
    db.flush()
    all_new = list(pl.new_parts.values()) + list(pl.new_sw_parts.values())
    for p in all_new:
        if p["pn"] in pl.parts:
            continue
        if p.get("part_class") == "软件许可":
            remark = (f"{REMARK_TAG}。补回原型号 BOM 软件许可行，挂规格件 {p['spec_pn']}，"
                      f"新品价沿用规格件现价。")
        else:
            alt = f"同规格可替换原厂 PN：{'、'.join(p['alternates'])}。" if p["alternates"] else ""
            remark = (f"{REMARK_TAG}。原厂 PN {p['vendor_pn']}。新品价、备件价沿用规格件 {p['spec_pn']} 现价，"
                      f"不用厂商官网价{'' if p['spec_priced'] else '（规格件暂无价）'}。{alt}"
                      f"来源（{p['source_kind']}）：{p['source_url']}")
        db.add(StoragePricingPart(remark=remark, **{k: p.get(k) for k in PART_COLS}))
    db.flush()
    existing = {(o.standard_id, o.option_group, o.pn) for o in db.query(StorageDeviceOption).filter(
        StorageDeviceOption.standard_id.in_(list(MODEL_PLAN))).all()}
    for m in pl.models:
        if phase1 and not m["complete"]:
            continue
        for o in m["options"]:
            if (o["standard_id"], o["option_group"], o["pn"]) in existing:
                continue
            db.add(StorageDeviceOption(**{k: v for k, v in o.items() if k != "row"}))
    db.flush()
    done = [m["standard_id"] for m in pl.models if m["complete"]]
    for d in db.query(StorageDevice).filter(StorageDevice.standard_id.in_(done)).all():
        d.bom_complete = True
    db.flush()


def price_rows(db, sids: List[str]) -> Dict[str, Dict[str, Any]]:
    ctx = load_storage_context(db)
    out = {}
    for d in db.query(StorageDevice).filter(StorageDevice.standard_id.in_(sids)).all():
        res = ctx.compute_device(d)
        sp_std, sp_full = _spare_totals(ctx, res.get("bom_lines") or [])
        out[d.standard_id] = dict(
            source=res.get("price_source"), std=res.get("standard_price"), full=res.get("full_price"),
            spare_std=sp_std, spare_full=sp_full, error=res.get("formula_error"),
            bom="，".join(f"{ln['pn']}×{ln['qty']:g}/{ln['full_qty']:g}" for ln in res.get("bom_lines") or []),
        )
    return out


def pg_dump(path: Path) -> None:
    from app.database import engine
    url = engine.url
    env = dict(os.environ)
    if url.password:
        env["PGPASSWORD"] = url.password
    cmd = ["pg_dump", "-h", url.host or "localhost", "-p", str(url.port or 5432), "-Fc", "-f", str(path)]
    if url.username:
        cmd += ["-U", url.username]
    subprocess.run(cmd + [url.database], check=True, env=env)


# ---------------------------------------------------------------------------
# Excel
# ---------------------------------------------------------------------------
def _delta(a, b):
    return (b - a) if (a is not None and b is not None) else None


def write_xlsx(pl: Planner, old: Dict[str, Any], new: Dict[str, Any], path: Path) -> Dict[str, Any]:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font

    wb = Workbook()
    bold = Font(bold=True)

    def sheet(title, header, rows, widths=None):
        ws = wb.create_sheet(title)
        ws.append(header)
        for c in ws[1]:
            c.font = bold
        for r in rows:
            ws.append(r)
        ws.freeze_panes = "A2"
        for i, w in enumerate(widths or [], start=1):
            ws.column_dimensions[ws.cell(1, i).column_letter].width = w
        return ws

    done = [m for m in pl.models if m["complete"]]
    todo = [m for m in pl.models if not m["complete"]]
    trial = []
    for m in pl.models:
        sid = m["standard_id"]
        o, n = old[sid], new[sid]
        trial.append(dict(m=m, o=o, n=n, d_std=_delta(o["std"], n["std"]), d_full=_delta(o["full"], n["full"])))
    changed = [t for t in trial if t["m"]["complete"]]

    def tot(key, side):
        vals = [t[side][key] for t in changed]
        return sum(v for v in vals if v is not None)

    summary = [
        ["项目", "数值", "说明"],
        ["范围：bom_complete = false 且有配置器的存储型号", len(pl.models), "均缺硬盘组"],
        ["能补齐（置 bom_complete = true，改走配置器价）", len(done), "默认盘所挂规格件有现价"],
        ["补不了（保持未配齐，继续走模板价）", len(todo), "原因见「补不了型号」"],
        ["其中：公开资料齐但默认盘规格件无现价", sum(1 for m in todo if m["reason"] and "没有现价" in m["reason"]), ""],
        ["其中：查不到公开资料", sum(1 for m in todo if m["reason"] and "没有查到" in m["reason"]), ""],
        ["新建硬盘具体件", len(pl.new_parts), f"其中挂有价规格件 {sum(1 for p in pl.new_parts.values() if p['spec_priced'])} 个"],
        ["新建软件许可具体件", len(pl.new_sw_parts), "补回原型号 BOM 的 STO-SW-* 行"],
        ["复用已有具体件（ME5012 Dell 配置页件）",
         len({o["pn"] for m in pl.models for o in m["options"]
              if o["row"].get("kind") == "硬盘" and not o["row"]["new"]}), ""],
        ["新建硬盘规格件（无价）", len(pl.new_specs), "spec_pn 需要但库内没有的容量/接口组合"],
        ["新增配置器选项行（硬盘+软件许可）", sum(len(m["options"]) for m in pl.models if m["complete"]),
         f"含软件许可 {sum(len(m.get('sw_opts') or []) for m in done)} 行"],
        ["补齐型号 标配新品价 旧（模板）合计", tot("std", "o"), ""],
        ["补齐型号 标配新品价 新（配置器）合计", tot("std", "n"), ""],
        ["补齐型号 标配差额合计", tot("std", "n") - tot("std", "o"), ""],
        ["补齐型号 满配新品价 旧（模板）合计", tot("full", "o"), ""],
        ["补齐型号 满配新品价 新（配置器）合计", tot("full", "n"), ""],
        ["补齐型号 满配差额合计", tot("full", "n") - tot("full", "o"), ""],
        ["补齐型号中补回了软件许可行", sum(1 for m in done if pl.orig_sw.get(m["standard_id"])), ""],
        ["补齐型号中新配置器价与两层改造前型号 BOM 价一致", sum(
            1 for t in changed if (t["n"]["std"], t["n"]["full"]) == pl.orig_price.get(t["m"]["standard_id"])),
         "应对齐 38；对不上的见「试算_型号」与两层改造前差额列"],
        ["补齐型号中算得出备件价的（旧 / 新）",
         f"{sum(1 for t in changed if t['o']['spare_std'] is not None)} / "
         f"{sum(1 for t in changed if t['n']['spare_std'] is not None)}",
         "任一部件缺备件价则整单备件价为空；硬盘规格件目前都没有备件价"],
        ["未补齐型号价格变化（应为 0）", sum(1 for t in trial if not t["m"]["complete"]
                                          and (t["o"]["std"], t["o"]["full"]) != (t["n"]["std"], t["n"]["full"])), ""],
    ]
    ws = wb.active
    ws.title = "汇总"
    for r in summary:
        ws.append(r)
    for c in ws[1]:
        c.font = bold
    ws.column_dimensions["A"].width = 48
    ws.column_dimensions["B"].width = 16
    ws.column_dimensions["C"].width = 50

    sheet("型号汇总", ["设备ID", "厂商", "系列", "型号", "能否补齐", "补不了原因", "资料范围", "原 BOM 硬盘行(PN 标配/满配)",
                     "默认盘具体件", "默认盘原厂 PN", "默认盘规格件", "标配", "满配", "平台官方上限", "上限来源", "选项数",
                     "默认项依据", "官方典型配置"],
          [[m["standard_id"], m["manufacturer"], m["series"], m["model"], "能" if m["complete"] else "不能",
            m["reason"], m["scope"], f"{m['orig'][0]} {m['orig'][1]:g}/{m['orig'][2]:g}",
            m["default"]["pn"] if m["default"] else None, m["default"]["vendor_pn"] if m["default"] else None,
            m["default"]["spec_pn"] if m["default"] else None, m["orig"][1], m["orig"][2],
            m["platform_max"], m["platform_max_src"], len(m["options"]), m["basis"], m["typical"]]
           for m in pl.models],
          [11, 20, 12, 16, 8, 60, 24, 26, 26, 18, 18, 6, 6, 10, 40, 6, 80, 60])

    part_desc = {pn: p.description for pn, p in pl.parts.items()}
    part_desc.update({pn: p["description"] for pn, p in pl.new_parts.items()})
    sheet("型号硬盘选项", ["设备ID", "型号", "选项组", "具体件 PN", "原厂 PN", "描述", "所挂规格件", "规格件有价", "默认",
                         "标配数量", "上限", "新建/复用", "来源类别", "资料链接", "备注"],
          [[o["standard_id"], m["model"], o["option_group"], o["pn"], o["row"]["vendor_pn"], part_desc.get(o["pn"]),
            o["row"]["spec_pn"], "是" if (o["row"]["spec_pn"] in pl.parts and pl.priced(pl.spec_price(o["row"]["spec_pn"]))) else "否",
            "是" if o["is_default"] else "", o["default_qty"], o["max_qty"], "新建" if o["row"]["new"] else "复用",
            o["row"]["source_kind"], o["row"]["source_url"], o["note"]]
           for m in pl.models for o in m["options"]],
          [11, 16, 6, 26, 18, 60, 18, 8, 5, 8, 6, 6, 8, 60, 80])

    users = defaultdict(list)
    for m in pl.models:
        for o in m["options"]:
            users[o["pn"]].append(m["model"])
    sheet("新建具体件", ["具体件 PN", "品牌", "原厂 PN", "描述", "所挂规格件", "attrs", "新品价公式", "价格来源",
                       "同规格可替换 PN", "来源类别", "资料链接", "使用型号数", "使用型号"],
          [[p["pn"], p["brand"], p["vendor_pn"], p["description"], p["spec_pn"],
            json.dumps(p["attrs"], ensure_ascii=False), p["price_formula"] or p["price_value"], p["price_source"],
            "、".join(p["alternates"]), p["source_kind"], p["source_url"], len(users[p["pn"]]),
            "、".join(sorted(set(users[p["pn"]])))] for p in pl.new_parts.values()],
          [26, 10, 18, 60, 18, 50, 18, 26, 30, 8, 60, 8, 60])

    spec_users = defaultdict(set)
    for p in pl.new_parts.values():
        spec_users[p["spec_pn"]].add(p["pn"])
    unlock = defaultdict(list)
    for m in todo:
        if m["default"]:
            unlock[m["default"]["spec_pn"]].append(m["model"])
    sheet("新建规格件", ["规格件 PN", "描述", "attrs", "挂在其下的新具体件数", "定价后可补齐的型号"],
          [[s["pn"], s["description"], json.dumps(s["attrs"], ensure_ascii=False), len(spec_users[s["pn"]]),
            "、".join(unlock.get(s["pn"], []))] for s in pl.new_specs.values()],
          [20, 24, 50, 10, 80])

    sheet("补不了型号", ["设备ID", "厂商", "型号", "原因", "拟定默认盘", "拟定默认盘规格件", "仍走模板价 标配", "满配"],
          [[m["standard_id"], m["manufacturer"], m["model"], m["reason"],
            f"{m['default']['pn']}（{m['default']['vendor_pn']}）" if m["default"] else None,
            m["default"]["spec_pn"] if m["default"] else None, old[m["standard_id"]]["std"], old[m["standard_id"]]["full"]]
           for m in todo], [11, 20, 16, 90, 36, 18, 12, 12])

    trial_rows = []
    for t in sorted(changed, key=lambda t: -abs(t["d_std"] or 0)):
        m, o, n = t["m"], t["o"], t["n"]
        pre_std, pre_full = pl.orig_price.get(m["standard_id"], (None, None))
        sw_txt = "，".join(f"{pn}×{q:g}/{f:g}" for pn, q, f in pl.orig_sw.get(m["standard_id"], []))
        trial_rows.append([m["standard_id"], m["manufacturer"], m["model"], o["source"], n["source"],
                           o["std"], n["std"], t["d_std"], o["full"], n["full"], t["d_full"],
                           pre_std, pre_full, _delta(pre_std, n["std"]), _delta(pre_full, n["full"]), sw_txt,
                           o["spare_std"], n["spare_std"], o["spare_full"], n["spare_full"], n["error"], o["bom"], n["bom"]])
    sheet("试算_型号", ["设备ID", "厂商", "型号", "旧取价来源", "新取价来源", "旧标配", "新标配", "标配差额",
                      "旧满配", "新满配", "满配差额", "两层改造前标配（原型号BOM）", "两层改造前满配",
                      "新标配−改造前", "新满配−改造前", "补回的软件许可行",
                      "旧标配备件", "新标配备件", "旧满配备件", "新满配备件", "新价错误",
                      "旧 BOM（PN×标配/满配）", "新 BOM（PN×标配/满配）"], trial_rows,
          [11, 20, 16, 16, 10, 12, 12, 12, 12, 12, 12, 14, 14, 12, 12, 30, 10, 10, 10, 10, 20, 80, 80])

    by_brand = defaultdict(lambda: [0, 0, 0, 0, 0])
    for t in changed:
        b = by_brand[t["m"]["manufacturer"]]
        b[0] += 1
        b[1] += t["o"]["std"] or 0
        b[2] += t["n"]["std"] or 0
        b[3] += t["o"]["full"] or 0
        b[4] += t["n"]["full"] or 0
    sheet("试算_品牌", ["厂商", "补齐型号数", "旧标配合计", "新标配合计", "标配差额", "标配变化率",
                      "旧满配合计", "新满配合计", "满配差额", "满配变化率"],
          [[k, v[0], v[1], v[2], v[2] - v[1], round((v[2] - v[1]) / v[1], 4) if v[1] else None,
            v[3], v[4], v[4] - v[3], round((v[4] - v[3]) / v[3], 4) if v[3] else None]
           for k, v in sorted(by_brand.items(), key=lambda kv: -kv[1][0])],
          [22, 10, 14, 14, 14, 10, 14, 14, 14, 10])

    def top(key):
        return sorted([t for t in changed if t[key] is not None], key=lambda t: -abs(t[key]))[:20]

    rows = []
    for label, key in (("标配", "d_std"), ("满配", "d_full")):
        for i, t in enumerate(top(key), start=1):
            side = "std" if key == "d_std" else "full"
            o, n = t["o"][side], t["n"][side]
            rows.append([label, i, t["m"]["standard_id"], t["m"]["manufacturer"], t["m"]["model"], o, n, t[key],
                         round(t[key] / o, 4) if o else None])
    sheet("试算_变化额前20", ["口径", "名次", "设备ID", "厂商", "型号", "旧价（模板）", "新价（配置器）", "差额", "变化率"],
          rows, [6, 6, 11, 20, 16, 14, 14, 14, 10])

    for ws in wb.worksheets:
        for row in ws.iter_rows(min_row=2):
            for c in row:
                c.alignment = Alignment(vertical="top", wrap_text=isinstance(c.value, str) and len(c.value) > 40)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return {r[0]: r[1] for r in summary[1:]}


def verify_phase1(db, pl: Planner, expected: Dict[str, Dict[str, Any]]) -> List[str]:
    """写库后全库重算：38 个补齐型号须与试算一致；其他型号价格不变。"""
    ctx = load_storage_context(db)
    errs = []
    done = {m["standard_id"] for m in pl.models if m["complete"]}
    devices = db.query(StorageDevice).filter(StorageDevice.is_archived == False).all()  # noqa: E712
    for d in devices:
        res = ctx.compute_device(d)
        std, full = res.get("standard_price"), res.get("full_price")
        if d.standard_id in done:
            exp = expected[d.standard_id]
            if (std, full) != (exp["std"], exp["full"]):
                errs.append(f"{d.standard_id} 写库后价 {std}/{full} ≠ 试算 {exp['std']}/{exp['full']}")
            if res.get("price_source") != "配置器":
                errs.append(f"{d.standard_id} 取价来源应为配置器，实际 {res.get('price_source')}")
            if not d.bom_complete:
                errs.append(f"{d.standard_id} bom_complete 应为 true")
        else:
            exp = expected.get(d.standard_id)
            if exp and (std, full) != (exp["std"], exp["full"]):
                errs.append(f"{d.standard_id} 不应变价：{exp['std']}/{exp['full']} → {std}/{full}")
    return errs


def snapshot_all(db) -> Dict[str, Dict[str, Any]]:
    ctx = load_storage_context(db)
    out = {}
    for d in db.query(StorageDevice).filter(StorageDevice.is_archived == False).all():  # noqa: E712
        res = ctx.compute_device(d)
        out[d.standard_id] = dict(std=res.get("standard_price"), full=res.get("full_price"),
                                  source=res.get("price_source"))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true",
                    help="第一段写库：135 硬盘具体件 + 软件许可具体件 + 38 个型号选项/bom_complete（先 pg_dump）")
    ap.add_argument("--xlsx", default=str(XLSX))
    args = ap.parse_args()

    db = SessionLocal()
    try:
        pl = Planner(db).build()
        sids = list(MODEL_PLAN)
        old = price_rows(db, sids)
        before_all = snapshot_all(db) if args.write else None
        if args.write:
            dump = ROOT / "backups" / f"pre_storage_disk_write_{datetime.now(TZ):%Y%m%d_%H%M%S}.dump"
            dump.parent.mkdir(parents=True, exist_ok=True)
            pg_dump(dump)
            print(f"已备份 → {dump}")
        # 预览：事务内给 75 个都挂选项以便试算；写库：只写 38 个的选项
        apply_plan(db, pl, phase1=False)
        new = price_rows(db, sids)
        bad = [s for s in sids if any(m["standard_id"] == s and m["complete"] for m in pl.models)
               and new[s]["std"] is None]
        if bad:
            raise SystemExit(f"补齐后仍无配置器价：{bad}")
        mismatch = [m["standard_id"] for m in pl.models if m["complete"]
                    and (new[m["standard_id"]]["std"], new[m["standard_id"]]["full"])
                    != pl.orig_price.get(m["standard_id"])]
        print(f"与两层改造前型号 BOM 价对不上：{len(mismatch)} → {mismatch}")
        for sid in mismatch:
            pre = pl.orig_price[sid]
            n = new[sid]
            print(f"  {sid} 改造前 {pre} 配置器 {n['std']}/{n['full']} Δ标配 {_delta(pre[0], n['std'])} "
                  f"BOM={n['bom']}")
        if args.write:
            db.rollback()
            # 重新写：只写 38 个选项
            apply_plan(db, pl, phase1=True)
            expected = dict(before_all)
            for sid in sids:
                if any(m["standard_id"] == sid and m["complete"] for m in pl.models):
                    expected[sid] = dict(std=new[sid]["std"], full=new[sid]["full"], source="配置器")
            errs = verify_phase1(db, pl, expected)
            if errs:
                db.rollback()
                raise SystemExit("写库校验失败：\n" + "\n".join(errs[:30]))
            db.commit()
            print(f"已写库：硬盘具体件 {len(pl.new_parts)} + 软件许可 {len(pl.new_sw_parts)}，"
                  f"规格件 {len(pl.new_specs)}，补齐 {sum(1 for m in pl.models if m['complete'])} 个型号")
        else:
            db.rollback()
        summary = write_xlsx(pl, old, new, Path(args.xlsx))
        for k, v in summary.items():
            print(f"{k}：{v}")
        print(f"Excel → {args.xlsx}")
    finally:
        db.rollback()
        db.close()


if __name__ == "__main__":
    main()
