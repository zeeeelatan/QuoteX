"""D-069 第 5 节第 3 步：Dell 证据入库（默认预览）与全库新旧价试算（只出表）。

入库：把 outputs/Dell存储价格证据_20261211.xlsx 写入 part_price_evidence，
并为标准配置页上、库内还没有的 Dell 具体件建档。新建部件不写价格，
也不改已有部件的单价或公式。--apply 才写库，写前 pg_dump，可重复运行。

试算：--report 只读库，按证据给出建议价并重算 3497 台，不写价格。

口径（与证据表的 price_kind 一致，写在输出工作簿「口径」页）：
- 取价只用标准订单码 pv_me5012_15246_vp 的新品行，以及证据里 source 为推算、
  price_kind 为新品的控制器和机框。促销订单码和 price_kind=参考 不参与取值。
- 机框用证据已标为新品的 8,982.33 美元（已扣默认维保和挡板，仍含电源）。
  含维保残值在证据里标为参考，不作为建议价。
- 戴尔官网价直接作新品价，不乘 0.55，也不乘戴尔品牌系数。
  引擎仍会给控制器和底座乘品牌系数，所以试算时把部件单价先除以戴尔系数 1.15，
  戴尔设备乘回去后等于官网价；其他品牌等于官网价 × 该品牌系数 / 1.15。
- 规格件代表价 = 本次有戴尔建议价的具体件的中位数。其他品牌不参与中位数。
- 同规格硬盘用该中位数，不乘品牌系数。
- 停产代规格（SAS-2 初代、SAS-2 后继）= 在售 ME5012 价 × 库内公式里的代际比。
- 仍挂在入门通用模板上的 ME4012、ME4024，整机再乘控制器与机框加权后的代际系数。
- 没有覆盖到的规格件和部件保持现价，依据写「无 Dell 证据」。
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import statistics
import subprocess
import sys
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from sqlalchemy.orm import Session

from app.database import SessionLocal, engine
from app.models.pricing_catalog import PartPriceEvidence
from app.models.storage_pricing import (
    StorageDevice,
    StoragePartClassParam,
    StoragePricingPart,
)
from app.storage_pricing.engine import _round100, load_storage_context
from app.storage_pricing.layers import LAYER_CONCRETE, LAYER_SPEC

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE_XLSX = ROOT / "outputs" / "Dell存储价格证据_20261211.xlsx"
REPORT_XLSX = ROOT / "outputs" / "Dell价格基准_全库新旧价差异_20261211.xlsx"
DUMP_DIR = ROOT / "pilot" / "Dell价格基准_20261211"
STANDARD_ORDER = "pv_me5012_15246_vp"
SOURCE_MAP = {
    "Dell 官网": "Dell官网",
    "Dell官网": "Dell官网",
    "渠道公开价": "渠道公开价",
    "海外翻新": "海外翻新",
    "原厂目录价": "原厂目录价",
    "推算": "推算",
}
BRAND_MFR = {
    "Dell": "戴尔&易安信/DELL&EMC",
    "HPE": "惠普&慧与/HP&HPE",
    "NetApp": "NetApp/NetApp",
    "Cisco": "思科/Cisco",
    "Brocade": "博科/Brocade",
    "QNAP": "威联通/QNAP",
    "Synology": "群晖/synology",
}
# 库内公式：SAS-3 入门控制器 = 初代 × 1.5，SAS-2 后继 = 初代 × 1.3，SAS-3 机框 = 初代 × 1.1。
GEN_CTL_S2 = 1.0 / 1.5
GEN_CTL_G2 = 1.3 / 1.5
GEN_FRM_S2 = 1.0 / 1.1
CTL_SPECS = {
    "STO-CTL-MOD-HYB-E": 1.0,
    "STO-CTL-MOD-HYB-E-S3": 1.0,
    "STO-CTL-MOD-HYB-E-S2": GEN_CTL_S2,
    "STO-CTL-MOD-HYB-E-G2": GEN_CTL_G2,
}
FRM_SPECS = {
    "STO-FRM-HYB-E": 1.0,
    "STO-FRM-HYB-E-S3": 1.0,
    "STO-FRM-HYB-E-S2": GEN_FRM_S2,
}
# 这些戴尔件虽然挂在同一规格下，但 SKU 或盘位对不上本次拆出来的那一件。
KEEP_CURRENT_DELL = {"DELL-CTL-ME5-10G-PAIR-CTL", "DELL-FRM-ME5024"}
DISCONTINUED_MODELS = {"ME4012": "ME5012", "ME4024": "ME5024"}

FONT = Font(name="Arial", size=10)
FONT_B = Font(name="Arial", size=10, bold=True, color="FFFFFF")
FONT_H = Font(name="Arial", size=14, bold=True)
FILL = PatternFill("solid", fgColor="1F4E79")
FILL_NOTE = PatternFill("solid", fgColor="FFF2CC")
THIN = Border(
    left=Side(style="thin", color="D9D9D9"),
    right=Side(style="thin", color="D9D9D9"),
    top=Side(style="thin", color="D9D9D9"),
    bottom=Side(style="thin", color="D9D9D9"),
)
WRAP = Alignment(wrap_text=True, vertical="center")


def parse_bool(value: Any) -> Optional[bool]:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return value
    text = str(value).strip()
    if text in ("是", "Y", "yes", "true", "True", "1"):
        return True
    if text in ("否", "N", "no", "false", "False", "0"):
        return False
    if text in ("未知", "不明", "不详"):
        return None
    raise ValueError(f"无法识别是否含税：{value!r}")


def parse_date(value: Any) -> Optional[date]:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return datetime.strptime(str(value)[:10], "%Y-%m-%d").date()


def load_evidence_rows() -> List[Dict[str, Any]]:
    wb = load_workbook(EVIDENCE_XLSX, data_only=True)
    ws = wb["证据"]
    rows = list(ws.iter_rows(values_only=True))
    header = list(rows[0])
    out = []
    for raw in rows[1:]:
        if raw[0] is None:
            continue
        item = {header[i]: raw[i] for i in range(len(header))}
        source = str(item["source_type"] or "").strip()
        if source not in SOURCE_MAP:
            raise ValueError(f"未知证据来源：{source}")
        item["source_type"] = SOURCE_MAP[source]
        item["tax_included"] = parse_bool(item["tax_included"])
        item["collected_at"] = parse_date(item["collected_at"])
        item["domain"] = str(item["domain"]).strip()
        item["pn"] = str(item["pn"]).strip()
        item["price_kind"] = str(item["price_kind"]).strip()
        # part_price_evidence.pn 是 VARCHAR(128)。超长的是促销页线缆描述，把全文留在备注里。
        if len(item["pn"]) > 128:
            digest = hashlib.sha1(item["pn"].encode("utf-8")).hexdigest()[:8]
            original = item["pn"]
            item["pn"] = original[:119] + "~" + digest
            note = item.get("note") or ""
            item["note"] = f"原pn：{original}。{note}"
        out.append(item)
    return out


def _key(item: Dict[str, Any]) -> Tuple:
    raw = item.get("raw_price")
    raw_k = None if raw is None else round(float(raw), 4)
    return (
        item["domain"], item["pn"], item["price_kind"], item["source_type"],
        item.get("order_code") or "", item.get("title") or "", raw_k,
    )


def classify_drive(title: str) -> Dict[str, Any]:
    match = re.search(r"([\d.]+)\s*TB", title, re.I)
    if not match:
        raise ValueError(f"硬盘标题没有容量：{title}")
    gb = int(round(float(match.group(1)) * 1000))
    upper = title.upper()
    if "SSD" in upper:
        media, interface, rpm = "SSD", "SAS", None
        kind = "SSD"
    elif "7.2K" in upper:
        media, interface, rpm = "HDD", "NL-SAS", 7200
        kind = "NLSAS"
    elif "10K" in upper:
        media, interface, rpm = "HDD", "SAS", 10000
        kind = "SAS"
    else:
        raise ValueError(f"无法判断硬盘介质：{title}")
    form = "2.5" if "2.5IN" in upper else "3.5"
    enc = "SED" if ("SED" in upper or "FIPS" in upper) else "ISE"
    tb = f"{gb / 1000:g}".replace(".", "p")
    pn = f"DELL-ME5012-{kind}-{tb}T-{enc}-{form.replace('.', '')}"
    attrs = {"capacity_gb": gb, "media": media, "interface": interface, "form_factor": form}
    if rpm:
        attrs["rpm"] = rpm
    return {"pn": pn, "gb": gb, "media": media, "interface": interface, "attrs": attrs, "title": title}


def spec_pn_for_disk(gb: int, media: str, interface: str) -> str:
    if media == "SSD":
        return f"STO-SSD-SAS{gb // 10}" if gb >= 1000 else f"STO-SSD-SAS{gb}"
    if interface == "NL-SAS":
        return f"STO-HDD-NLSAS{gb // 1000}"
    return f"STO-HDD-SAS{gb // 100}"


def component_catalog(evidence: List[Dict[str, Any]]) -> Dict[str, Any]:
    """从证据行抽出标准页上的绝对单价。差价行和促销行不进这里。"""
    controller = chassis = spare = None
    drives: List[Dict[str, Any]] = []
    cables: List[Dict[str, Any]] = []
    rails: List[Dict[str, Any]] = []
    for item in evidence:
        title = item.get("title") or ""
        pn = item.get("pn") or ""
        cny = item.get("price_cny_ex_tax")
        if item["price_kind"] == "备件" and item.get("pn") == "403-BCPD" and cny:
            spare = float(cny)
            continue
        if item["price_kind"] != "新品" or cny is None or float(cny) <= 0:
            continue
        if item["source_type"] == "推算" and "单控制器" in title:
            controller = float(cny)
            continue
        if item["source_type"] == "推算" and "机框" in title and "含默认维保" not in pn and "含默认维保" not in title:
            chassis = float(cny)
            continue
        if item.get("order_code") != STANDARD_ORDER or item["source_type"] != "Dell官网":
            continue
        if pn.startswith("ME5012 / Hard Drives /") and "Filler" not in title:
            row = classify_drive(title)
            row["cny"] = float(cny)
            drives.append(row)
        elif pn.startswith("ME5012 / SAS Cables /"):
            length = "0.5米" if "0.5M" in title else ("2米" if "2M" in title else "4米")
            code = {"0.5米": "0p5M", "2米": "2M", "4米": "4M"}[length]
            cables.append({
                "pn": f"DELL-ME5012-SAS-{code}",
                "spec_pn": f"STO-CBL-SAS-{code}",
                "title": title,
                "cny": float(cny),
                "spec_name": f"12Gb HD Mini-SAS {length}",
            })
        elif title == "Rack Rails 2U":
            rails.append({
                "pn": "DELL-ME5012-RAIL-2U",
                "spec_pn": "STO-RAIL-2U",
                "title": title,
                "cny": float(cny),
                "spec_name": "2U 机架导轨",
            })
    if controller is None or chassis is None:
        raise RuntimeError("证据里没有推算出来的控制器或机框新品价")
    return {"controller": controller, "chassis": chassis, "spare": spare,
            "drives": drives, "cables": cables, "rails": rails}


def disk_spec_name(gb: int, media: str, interface: str) -> str:
    tb = f"{gb / 1000:g}TB"
    if media == "SSD":
        return f"{tb} SAS SSD"
    if interface == "NL-SAS":
        return f"{tb} 7.2K NL-SAS"
    return f"{tb} 10K SAS"


def _planned_parts(catalog: Dict[str, Any]) -> List[Dict[str, Any]]:
    planned: List[Dict[str, Any]] = []
    seen = set()

    def add(row: Dict[str, Any]) -> None:
        if row["pn"] in seen:
            return
        seen.add(row["pn"])
        planned.append(row)

    add({
        "pn": "403-BCPD", "layer": LAYER_CONCRETE, "part_class": "控制器模块",
        "description": "Dell ME5012 12Gb SAS 4 口单控制器（403-BCPD）",
        "spec_pn": "STO-CTL-MOD-HYB-E-S3", "brand": "Dell",
        "attrs": {"tier": "入门", "backend_gen": "SAS-3", "array_type": "混合", "host_ports": "12Gb SAS 4端口"},
        "apply_brand_coef": True,
        "remark": "D-069 新建。原厂 PN 即 Dell SKU 403-BCPD。本步不定价。标准页标 No longer available，差价仍印在页面上。",
    })
    for drive in catalog["drives"]:
        spec = spec_pn_for_disk(drive["gb"], drive["media"], drive["interface"])
        basis = {"capacity_gb": drive["gb"], "media": drive["media"], "interface": drive["interface"]}
        add({
            "pn": spec, "layer": LAYER_SPEC, "part_class": "硬盘",
            "description": disk_spec_name(drive["gb"], drive["media"], drive["interface"]),
            "spec_pn": None, "brand": None, "attrs": basis, "apply_brand_coef": False,
            "remark": "D-069 为 Dell 硬盘补的规格件。未定价，未进入任何模板。已有同规格件时不会重复新建。",
        })
        add({
            "pn": drive["pn"], "layer": LAYER_CONCRETE, "part_class": "硬盘",
            "description": drive["title"], "spec_pn": spec, "brand": "Dell",
            "attrs": drive["attrs"], "apply_brand_coef": False,
            "remark": "D-069 新建。标准配置页没有给出这块盘的 Dell SKU，PN 是选项标识，不是订购号。本步不定价。",
        })
    for cable in catalog["cables"]:
        attrs = {"cable_spec": cable["spec_name"]}
        add({
            "pn": cable["spec_pn"], "layer": LAYER_SPEC, "part_class": "线缆",
            "description": cable["spec_name"], "spec_pn": None, "brand": None,
            "attrs": attrs, "apply_brand_coef": False,
            "remark": "D-069 新增线缆规格件。未定价，未进入任何模板。",
        })
        add({
            "pn": cable["pn"], "layer": LAYER_CONCRETE, "part_class": "线缆",
            "description": cable["title"], "spec_pn": cable["spec_pn"], "brand": "Dell",
            "attrs": attrs, "apply_brand_coef": False,
            "remark": "D-069 新建。标准配置页没有给出这根线的 Dell SKU，PN 是选项标识，不是订购号。本步不定价。",
        })
    for rail in catalog["rails"]:
        attrs = {"rail_spec": rail["spec_name"]}
        add({
            "pn": rail["spec_pn"], "layer": LAYER_SPEC, "part_class": "导轨",
            "description": rail["spec_name"], "spec_pn": None, "brand": None,
            "attrs": attrs, "apply_brand_coef": False,
            "remark": "D-069 新增导轨规格件。未定价，未进入任何模板。",
        })
        add({
            "pn": rail["pn"], "layer": LAYER_CONCRETE, "part_class": "导轨",
            "description": rail["title"], "spec_pn": rail["spec_pn"], "brand": "Dell",
            "attrs": attrs, "apply_brand_coef": False,
            "remark": "D-069 新建。标准配置页没有给出导轨的 Dell SKU，PN 是选项标识，不是订购号。本步不定价。",
        })
    return planned


def ensure_class_params(db: Session) -> int:
    present = {
        (c, k) for c, k in db.query(
            StoragePartClassParam.part_class, StoragePartClassParam.param_key
        ).all()
    }
    added = 0
    for part_class, key, label in (
        ("线缆", "cable_spec", "线缆规格"),
        ("导轨", "rail_spec", "导轨规格"),
    ):
        if (part_class, key) in present:
            continue
        db.add(StoragePartClassParam(
            part_class=part_class, param_key=key, label=label, unit=None, value_type="文本",
            enum_values=None, is_required=True, is_spec_basis=True, sort_order=1,
            note="D-069：Dell 标准配置页上的线缆或导轨需要规格件，价格由长度或高度决定。",
        ))
        added += 1
    if added:
        db.flush()
    return added


def apply_evidence_and_parts(db: Session, evidence: List[Dict[str, Any]], planned: List[Dict[str, Any]]) -> Dict[str, int]:
    existing = {}
    for row in db.query(PartPriceEvidence).all():
        raw = None if row.raw_price is None else round(float(row.raw_price), 4)
        existing[(row.domain, row.pn, row.price_kind, row.source_type, row.order_code or "", row.title or "", raw)] = row
    inserted = skipped = 0
    for item in evidence:
        if _key(item) in existing:
            skipped += 1
            continue
        db.add(PartPriceEvidence(
            domain=item["domain"], pn=item["pn"], price_kind=item["price_kind"],
            source_type=item["source_type"], site=item.get("site"), order_code=item.get("order_code"),
            url=item.get("url"), title=item.get("title"),
            raw_price=None if item.get("raw_price") is None else float(item["raw_price"]),
            currency=item.get("currency"), tax_included=item.get("tax_included"),
            fx_rate=None if item.get("fx_rate") is None else float(item["fx_rate"]),
            price_cny_ex_tax=None if item.get("price_cny_ex_tax") is None else float(item["price_cny_ex_tax"]),
            derivation=item.get("derivation"), collected_at=item.get("collected_at"),
            confidence=item.get("confidence"), note=item.get("note"),
        ))
        inserted += 1
    known = {p.pn: p for p in db.query(StoragePricingPart).all()}
    before_prices = {
        p.pn: (p.price_value, p.price_formula, p.spare_value, p.spare_formula) for p in known.values()
    }
    classes = ensure_class_params(db)
    max_sort = db.query(StoragePricingPart.sort_order).order_by(StoragePricingPart.sort_order.desc()).first()
    sort = (max_sort[0] or 0) if max_sort else 0
    created = existed = 0
    # 先规格件，再具体件，这样同一批 flush 时归属已经在会话里。
    ordered = sorted(planned, key=lambda r: 0 if r["layer"] == LAYER_SPEC else 1)
    for row in ordered:
        if row["pn"] in known:
            existed += 1
            continue
        if row["layer"] == LAYER_SPEC and db.query(StoragePricingPart).filter(StoragePricingPart.pn == row["pn"]).first():
            existed += 1
            continue
        sort += 10
        part = StoragePricingPart(
            sort_order=sort, pn=row["pn"], part_class=row["part_class"], description=row["description"],
            apply_brand_coef=row["apply_brand_coef"], layer=row["layer"], spec_pn=row["spec_pn"],
            brand=row["brand"], attrs=row["attrs"], remark=row["remark"],
            price_value=None, price_formula=None, spare_value=None, spare_formula=None,
        )
        db.add(part)
        known[row["pn"]] = part
        created += 1
    db.flush()
    for pn, vals in before_prices.items():
        part = known[pn]
        now = (part.price_value, part.price_formula, part.spare_value, part.spare_formula)
        if now != vals:
            raise RuntimeError(f"已有部件 {pn} 的价格被改动：{vals} -> {now}")
    return {
        "evidence_inserted": inserted, "evidence_skipped": skipped,
        "evidence_total": inserted + skipped, "parts_created": created,
        "parts_existed": existed, "class_params": classes,
    }


def pg_dump(path: Path) -> None:
    url = engine.url
    env = dict(os.environ, PGPASSWORD=url.password or "")
    path.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["pg_dump", "-h", url.host or "localhost", "-p", str(url.port or 5432), "-U", url.username,
           "-Fc", "-f", str(path), url.database]
    subprocess.run(cmd, check=True, env=env)


def median(values: List[float]) -> float:
    return float(statistics.median(values))


def build_price_book(catalog: Dict[str, Any], ctx) -> Dict[str, Any]:
    """给出每个部件的戴尔口径建议价，以及试算时塞进引擎的单价（控制器和底座已除以戴尔系数）。"""
    dell_coef = 1.15
    brand = ctx.brands.get("戴尔&易安信/DELL&EMC")
    if brand and brand.coefficient:
        dell_coef = float(brand.coefficient)
    ctl = catalog["controller"]
    frm = catalog["chassis"]
    spec_price: Dict[str, float] = {}
    spec_basis: Dict[str, str] = {}
    for pn, factor in CTL_SPECS.items():
        spec_price[pn] = ctl * factor
        if factor == 1:
            spec_basis[pn] = "ME5012 标准页拆出的 12Gb SAS 单控制器，在售入门混合档，不乘系数"
        elif abs(factor - GEN_CTL_S2) < 1e-9:
            spec_basis[pn] = "停产代：库内公式 SAS-3 入门控制器 = 初代 × 1.5，建议代际系数 1/1.5"
        else:
            spec_basis[pn] = "停产代：库内公式 SAS-2 后继 = 初代 × 1.3，相对在售 SAS-3 为 1.3/1.5"
    for pn, factor in FRM_SPECS.items():
        spec_price[pn] = frm * factor
        if factor == 1:
            spec_basis[pn] = "ME5012 标准页拆出的机框（已扣默认维保和挡板，仍含电源），在售入门混合 2U 档"
        else:
            spec_basis[pn] = "停产代：库内公式 SAS-3 入门机框 = 初代 × 1.1，建议代际系数 1/1.1"
    by_spec: Dict[Tuple, List[float]] = defaultdict(list)
    drive_concrete: Dict[str, float] = {}
    for drive in catalog["drives"]:
        key = (drive["gb"], drive["media"], drive["interface"])
        by_spec[key].append(drive["cny"])
        drive_concrete[drive["pn"]] = drive["cny"]
    disk_spec_price: Dict[str, float] = {}
    disk_basis: Dict[str, str] = {}
    for (gb, media, interface), prices in by_spec.items():
        pn = spec_pn_for_disk(gb, media, interface)
        # 已有规格件优先沿用库内 PN（2.4TB / 8TB / 3.84TB 的编号不是按这个规则生成的）。
        for existing, part in ctx.parts.items():
            attrs = part.attrs or {}
            if (part.layer == LAYER_SPEC and part.part_class == "硬盘"
                    and attrs.get("capacity_gb") == gb and attrs.get("media") == media
                    and attrs.get("interface") == interface):
                pn = existing
                break
        mid = median(prices)
        disk_spec_price[pn] = mid
        disk_basis[pn] = f"Dell 同规格具体件中位数，{len(prices)} 个价格：{'、'.join(str(round(p, 2)) for p in prices)}"
        spec_price[pn] = mid
        spec_basis[pn] = disk_basis[pn]
    for cable in catalog["cables"]:
        spec_price[cable["spec_pn"]] = cable["cny"]
        spec_basis[cable["spec_pn"]] = "ME5012 标准页数量组单价，促销页不采用"
    for rail in catalog["rails"]:
        spec_price[rail["spec_pn"]] = rail["cny"]
        spec_basis[rail["spec_pn"]] = "相对「无导轨」的加价，即导轨单价"

    def brand_coef(name: Optional[str]) -> float:
        if not name:
            return 1.0
        mfr = BRAND_MFR.get(name)
        row = ctx.brands.get(mfr) if mfr else None
        if row and row.coefficient:
            return float(row.coefficient)
        return 1.0

    concrete_price: Dict[str, float] = {}
    concrete_basis: Dict[str, str] = {}
    concrete_price["403-BCPD"] = ctl
    concrete_basis["403-BCPD"] = "标准页单控与双控差价，一个控制器 7,912 美元，不乘系数"
    if catalog["spare"] is not None:
        concrete_basis["403-BCPD"] += f"。备件为 Kahn 翻新价，折人民币 {catalog['spare']:.2f}，未扣英国增值税，可信低"
    concrete_price["DELL-FRM-ME5012"] = frm
    concrete_basis["DELL-FRM-ME5012"] = "该件说明里的 210-BBII 就是这次拆出的 ME5012 机框"
    for pn, price in drive_concrete.items():
        concrete_price[pn] = price
        concrete_basis[pn] = "ME5012 标准页该型号盘的单价"
    for cable in catalog["cables"]:
        concrete_price[cable["pn"]] = cable["cny"]
        concrete_basis[cable["pn"]] = spec_basis[cable["spec_pn"]]
    for rail in catalog["rails"]:
        concrete_price[rail["pn"]] = rail["cny"]
        concrete_basis[rail["pn"]] = spec_basis[rail["spec_pn"]]

    for pn, part in ctx.parts.items():
        if pn in concrete_price or pn in KEEP_CURRENT_DELL:
            continue
        if part.layer != LAYER_CONCRETE or not part.spec_pn or part.spec_pn not in spec_price:
            continue
        if part.part_class not in ("控制器模块", "控制框"):
            continue
        if (part.brand or "") == "Dell":
            continue
        base = spec_price[part.spec_pn]
        coef = brand_coef(part.brand) / dell_coef
        concrete_price[pn] = base * coef
        concrete_basis[pn] = (
            f"同档位 Dell 价 {base:.2f} × {part.brand} 品牌系数 "
            f"{brand_coef(part.brand):.2f}/{dell_coef:.2f}"
        )

    model_coef = (2 * ctl * GEN_CTL_S2 + frm * GEN_FRM_S2) / (2 * ctl + frm)
    return {
        "dell_coef": dell_coef,
        "spec_price": spec_price,
        "spec_basis": spec_basis,
        "concrete_price": concrete_price,
        "concrete_basis": concrete_basis,
        "spare": {"403-BCPD": catalog["spare"]} if catalog["spare"] is not None else {},
        "model_coef": model_coef,
        "controller": ctl,
        "chassis": frm,
    }


def suggestion_for(pn: str, part, book: Dict[str, Any]) -> Tuple[Optional[float], str, bool]:
    """返回（建议价, 依据, 是否改了价）。建议价是戴尔口径或已乘好品牌系数的具体件价，还没除以 1.15。"""
    if pn in book["concrete_price"]:
        return book["concrete_price"][pn], book["concrete_basis"][pn], True
    if part is not None and part.layer == LAYER_SPEC and pn in book["spec_price"]:
        return book["spec_price"][pn], book["spec_basis"][pn], True
    return None, "无 Dell 证据", False


def trial_prices(ctx, book: Dict[str, Any]) -> Dict[str, Optional[float]]:
    """复制一份部件单价。覆盖到的控制器和底座写入 戴尔口径价/戴尔系数，硬盘写入中位数。"""
    prices = dict(ctx.part_prices)
    dell_coef = book["dell_coef"]
    for pn, price in book["spec_price"].items():
        part = ctx.parts.get(pn)
        if part is None:
            continue
        if part.apply_brand_coef and part.part_class in ("控制器模块", "控制框"):
            prices[pn] = price / dell_coef
        else:
            prices[pn] = price
    for pn, price in book["concrete_price"].items():
        part = ctx.parts.get(pn)
        if part is None or pn not in ctx.parts:
            continue
        if part.apply_brand_coef and part.part_class in ("控制器模块", "控制框"):
            base = book["spec_price"].get(part.spec_pn)
            if (part.brand or "") == "Dell":
                prices[pn] = price / dell_coef
            elif base is not None:
                prices[pn] = base / dell_coef
        else:
            prices[pn] = price
    return prices


def compute_all(ctx, devices: List[StorageDevice], prices: Dict[str, Optional[float]]) -> Dict[int, Dict[str, Any]]:
    saved = ctx.part_prices
    ctx.part_prices = prices
    try:
        out = {}
        for device in devices:
            res = ctx.compute_device(device)
            out[device.id] = res
        return out
    finally:
        ctx.part_prices = saved


def apply_model_generation(new: Dict[int, Dict[str, Any]], devices: List[StorageDevice], coef: float) -> Dict[int, str]:
    by_model: Dict[str, List[StorageDevice]] = defaultdict(list)
    for device in devices:
        by_model[device.model].append(device)
    notes = {}
    for old_name, live_name in DISCONTINUED_MODELS.items():
        lives = by_model.get(live_name) or []
        if not lives:
            continue
        live = lives[0]
        live_res = new[live.id]
        for device in by_model.get(old_name) or []:
            res = new[device.id]
            res["standard_price"] = _round100((live_res["standard_price"] or 0) * coef)
            res["full_price"] = _round100((live_res["full_price"] or 0) * coef)
            res["standard_exact"] = None if live_res["standard_exact"] is None else live_res["standard_exact"] * coef
            res["full_exact"] = None if live_res["full_exact"] is None else live_res["full_exact"] * coef
            notes[device.id] = (
                f"停产型号，按同系列在售 {live_name} 的试算价 × {coef:.4f}。"
                f"系数 = (2×控制器×1/1.5 + 机框×1/1.1) / (2×控制器 + 机框)，"
                "分子分母都用 ME5012 拆出的不含税人民币价，硬盘不另打折。"
            )
    return notes


def rate(old: Optional[float], new: Optional[float]) -> Optional[float]:
    if old in (None, 0) or new is None:
        return None
    return (new - old) / old


def style_header(ws, ncol: int) -> None:
    for col in range(1, ncol + 1):
        cell = ws.cell(1, col)
        cell.font = FONT_B
        cell.fill = FILL
        cell.alignment = Alignment(vertical="center", wrap_text=True)
    ws.auto_filter.ref = ws.dimensions
    ws.freeze_panes = "A2"
    ws.row_dimensions[1].height = 30
    for row in ws.iter_rows(min_row=2, max_row=ws.max_row, max_col=ncol):
        for cell in row:
            cell.font = FONT
            cell.alignment = Alignment(vertical="center", wrap_text=True)
            cell.border = THIN


def write_report(path: Path, ctx, devices, old, new, book, notes, evidence_stats) -> Dict[str, Any]:
    wb = Workbook()
    calibri = Font(name="Arial", size=10)

    ws = wb.active
    ws.title = "口径"
    lines = [
        "Dell 价格基准试算口径（2026-12-11，只预览，没有写入部件价格）",
        "",
        "1. 新品价取美国站标准订单码 pv_me5012_15246_vp 的 Dell Price。中国站这次没有阵列在线价。美元按证据里的 6.6706 折人民币，不含美国销售税，也不乘库内 0.55。",
        "2. 控制器新品价是单控与双控的差价：7,912 美元，折人民币见部件页。两行在页面上标了 No longer available，差价仍印着，证据可信等级为中。",
        f"3. 机框新品价用证据表里 price_kind=新品 的推算行：{book['chassis']:.2f} 元。计算式是起步价减去默认数量件、双控、默认 3 年 ProSupport 和挡板，电源差价为 0，仍留在机框里。含维保和挡板的残值在证据里是参考，不作为建议价。",
        f"4. 戴尔品牌系数是 {book['dell_coef']:.2f}。试算型号价时，控制器和底座的引擎单价 = 建议价 / {book['dell_coef']:.2f}，引擎再乘各品牌系数。戴尔设备乘回去等于官网拆出价；其他品牌 = 同档位戴尔价 × 该品牌系数 / {book['dell_coef']:.2f}。硬盘、线缆、导轨不乘品牌系数。",
        "5. 规格件代表价是挂在它下面、这次有戴尔建议价的具体件的中位数。其他品牌的推出价不参与中位数。2.4TB 10K SAS 有三笔，8TB 7.2K 有两笔（ISE 与 SED 取中位数）。",
        "6. 在售锚是 ME5012，对应入门混合。通用档和 SAS-3 档都写成这个价：设备库把 ME5012 放在入门通用模板上，SAS-3 规格是同一档的细拆，库内 1.5 倍是未校准的公式。",
        f"7. 停产代规格：SAS-2 初代控制器 × {GEN_CTL_S2:.4f}（1/1.5），SAS-2 后继控制器 × {GEN_CTL_G2:.4f}（1.3/1.5），SAS-2 机框 × {GEN_FRM_S2:.4f}（1/1.1）。依据是库内已有公式，不是促销页价格。",
        f"8. ME4012、ME4024 仍挂在和 ME5012、ME5024 相同的入门通用模板上。型号建议价改为在售同系列试算价 × {book['model_coef']:.4f}。这个系数是控制器代际比和机框代际比按 ME5012 拆出的金额加权，硬盘不另打折。ME4084 的在售对应型号 ME5084 配置页没拆开，不乘代际系数。",
        "9. 促销订单码、ME5084 未拆开的整机价、Unity 210-BEEK、PowerStore 1200T 都不进入部件建议价。10Gb 控制器 403-BCPF 和 ME5024 机框 210-BBOO 不是这次拆出的 SKU，保持现价。",
        "10. 标准页上的硬盘、SAS 线和 2U 导轨已建具体件。证据没有给出这些选项的 Dell SKU，PN 用选项标识，备注里写明不是订购号。挡板、电源线、HBA、维保和挡片不建件。",
        f"11. 证据入库：新写入 {evidence_stats.get('evidence_inserted', 0)} 行，已存在跳过 {evidence_stats.get('evidence_skipped', 0)} 行。新建部件 {evidence_stats.get('parts_created', 0)} 个。",
        "12. 没有 Dell 证据的规格件和部件，建议价等于现价，依据为「无 Dell 证据」。变化率是建议价相对现价，现价是引擎里的部件单价（乘品牌系数之前）。",
        "13. 2026-12-11 重新打开 ME5012 和 ME5224 配置页。未选中的硬盘只显示一个加价，数量最小为 1；选中后才显示 Qty 和每块价。ME5012 已选 12TB 是每块 2,792.89 美元，2.4TB 的 1,509 美元和 8TB 的 2,060.40 美元与这条单价衔接，都是单盘价，没有把维保算进去。3.84TB SSD 的 30,945.87 美元同样是单盘加价。促销页同一选项的目录价是 35,587.75 美元，等于 30,945.87×1.15；页面上的 13,370.82 到 18,560.54 美元是打折后的单盘价，不是更少的盘。少数促销页目录价正好是单盘目录价的 2 倍，那些行已改成单盘价，促销价仍不进入建议价。",
    ]
    for i, text in enumerate(lines, start=1):
        ws.cell(i, 1, text).font = FONT_H if i == 1 else FONT
        ws.cell(i, 1).alignment = WRAP
    ws.column_dimensions["A"].width = 140
    ws.row_dimensions[1].height = 24

    part_headers = ["PN", "层级", "类别", "品牌", "所属规格件", "现价", "建议价", "变化率", "依据证据", "现备件价", "建议备件价"]
    parts_ws = wb.create_sheet("部件")
    specs_ws = wb.create_sheet("规格件")
    for sheet in (parts_ws, specs_ws):
        for c, h in enumerate(part_headers, start=1):
            sheet.cell(1, c, h)
    part_rows = []
    spec_rows = []
    for pn, part in sorted(ctx.parts.items(), key=lambda kv: (kv[1].part_class or "", kv[0])):
        current = ctx.part_prices.get(pn)
        suggested, basis, covered = suggestion_for(pn, part, book)
        show = suggested if covered else current
        spare_now = ctx.spare_prices.get(pn)
        spare_new = book["spare"].get(pn)
        part_rows.append((pn, part, current, show, basis if covered else "无 Dell 证据", spare_now, spare_new if spare_new is not None else spare_now, covered))
        if part.layer == LAYER_SPEC:
            spec_rows.append(part_rows[-1])

    def fill_parts(sheet, rows):
        for r, (pn, part, current, show, basis, spare_now, spare_new, _covered) in enumerate(rows, start=2):
            sheet.cell(r, 1, pn)
            sheet.cell(r, 2, part.layer)
            sheet.cell(r, 3, part.part_class)
            sheet.cell(r, 4, part.brand)
            sheet.cell(r, 5, part.spec_pn)
            sheet.cell(r, 6, None if current is None else round(current, 2))
            sheet.cell(r, 7, None if show is None else round(show, 2))
            sheet.cell(r, 8, f'=IF(OR(F{r}="",F{r}=0),"",(G{r}-F{r})/F{r})')
            sheet.cell(r, 9, basis)
            sheet.cell(r, 10, None if spare_now is None else round(spare_now, 2))
            sheet.cell(r, 11, None if spare_new is None else round(spare_new, 2))
            if basis == "无 Dell 证据":
                sheet.cell(r, 9).fill = FILL_NOTE
        style_header(sheet, len(part_headers))
        for col, width in enumerate([28, 10, 14, 12, 28, 14, 14, 12, 72, 14, 14], start=1):
            sheet.column_dimensions[get_column_letter(col)].width = width
        for r in range(2, sheet.max_row + 1):
            for col in (6, 7, 10, 11):
                sheet.cell(r, col).number_format = '#,##0.00'
            sheet.cell(r, 8).number_format = '0.00%'

    fill_parts(parts_ws, part_rows)
    fill_parts(specs_ws, spec_rows)

    model_headers = ["id", "标准号", "厂商", "系列", "型号", "家族", "模板",
                     "标配现价", "标配建议价", "标配变化率", "满配现价", "满配建议价", "满配变化率", "标配价差", "说明"]
    model_ws = wb.create_sheet("型号")
    for c, h in enumerate(model_headers, start=1):
        model_ws.cell(1, c, h)
    ordered = sorted(devices, key=lambda d: d.id)
    for r, device in enumerate(ordered, start=2):
        o = old[device.id]
        n = new[device.id]
        model_ws.cell(r, 1, device.id)
        model_ws.cell(r, 2, device.standard_id)
        model_ws.cell(r, 3, device.manufacturer)
        model_ws.cell(r, 4, device.series)
        model_ws.cell(r, 5, device.model)
        model_ws.cell(r, 6, device.storage_family)
        model_ws.cell(r, 7, device.template_id)
        model_ws.cell(r, 8, o.get("standard_price"))
        model_ws.cell(r, 9, n.get("standard_price"))
        model_ws.cell(r, 10, f'=IF(OR(H{r}="",H{r}=0),"",(I{r}-H{r})/H{r})')
        model_ws.cell(r, 11, o.get("full_price"))
        model_ws.cell(r, 12, n.get("full_price"))
        model_ws.cell(r, 13, f'=IF(OR(K{r}="",K{r}=0),"",(L{r}-K{r})/K{r})')
        model_ws.cell(r, 14, f'=IF(OR(H{r}="",I{r}=""),"",I{r}-H{r})')
        model_ws.cell(r, 15, notes.get(device.id) or "")
        for col in (8, 9, 11, 12, 14):
            model_ws.cell(r, col).number_format = '#,##0'
        model_ws.cell(r, 10).number_format = '0.00%'
        model_ws.cell(r, 13).number_format = '0.00%'
    style_header(model_ws, len(model_headers))
    for col, width in enumerate([8, 18, 28, 22, 28, 14, 16, 14, 14, 12, 14, 14, 12, 14, 55], start=1):
        model_ws.column_dimensions[get_column_letter(col)].width = width
    last = 1 + len(ordered)

    def summary_sheet(title: str, key_col: int):
        sheet = wb.create_sheet(title)
        headers = ["分组", "台数", "标配现价合计", "标配建议价合计", "标配变化额", "标配变化率", "满配现价合计", "满配建议价合计", "满配变化额", "满配变化率"]
        for c, h in enumerate(headers, start=1):
            sheet.cell(1, c, h)
        values = []
        for device in ordered:
            res = old[device.id]
            group = res.get("storage_family") if key_col == 6 else res.get("manufacturer")
            values.append(group or "（空）")
        groups = sorted(set(values))
        for i, group in enumerate(groups, start=2):
            sheet.cell(i, 1, group)
            sheet.cell(i, 2, f'=COUNTIF(型号!{get_column_letter(key_col)}:{get_column_letter(key_col)},A{i})')
            sheet.cell(i, 3, f'=SUMIF(型号!{get_column_letter(key_col)}:{get_column_letter(key_col)},A{i},型号!H:H)')
            sheet.cell(i, 4, f'=SUMIF(型号!{get_column_letter(key_col)}:{get_column_letter(key_col)},A{i},型号!I:I)')
            sheet.cell(i, 5, f'=D{i}-C{i}')
            sheet.cell(i, 6, f'=IF(C{i}=0,"",E{i}/C{i})')
            sheet.cell(i, 7, f'=SUMIF(型号!{get_column_letter(key_col)}:{get_column_letter(key_col)},A{i},型号!K:K)')
            sheet.cell(i, 8, f'=SUMIF(型号!{get_column_letter(key_col)}:{get_column_letter(key_col)},A{i},型号!L:L)')
            sheet.cell(i, 9, f'=H{i}-G{i}')
            sheet.cell(i, 10, f'=IF(G{i}=0,"",I{i}/G{i})')
            for col in (3, 4, 5, 7, 8, 9):
                sheet.cell(i, col).number_format = '#,##0'
            sheet.cell(i, 6).number_format = '0.00%'
            sheet.cell(i, 10).number_format = '0.00%'
        total = 2 + len(groups)
        sheet.cell(total, 1, "合计")
        for col in range(2, 11):
            letter = get_column_letter(col)
            if col in (6, 10):
                base = "C" if col == 6 else "G"
                delta = "E" if col == 6 else "I"
                sheet.cell(total, col, f'=IF({base}{total}=0,"",{delta}{total}/{base}{total})')
                sheet.cell(total, col).number_format = '0.00%'
            else:
                sheet.cell(total, col, f'=SUM({letter}2:{letter}{total - 1})')
                if col != 2:
                    sheet.cell(total, col).number_format = '#,##0'
        sheet.cell(total, 1).font = Font(name="Arial", size=10, bold=True)
        style_header(sheet, len(headers))
        sheet.column_dimensions["A"].width = 36
        for col in range(2, 11):
            sheet.column_dimensions[get_column_letter(col)].width = 18
        return groups

    summary_sheet("家族汇总", 6)
    summary_sheet("品牌汇总", 3)

    top = wb.create_sheet("变化最大20")
    for c, h in enumerate(["名次", "id", "厂商", "型号", "家族", "标配现价", "标配建议价", "标配价差", "标配变化率", "说明"], start=1):
        top.cell(1, c, h)
    ranked = []
    for r, device in enumerate(ordered, start=2):
        o = old[device.id].get("standard_price")
        n = new[device.id].get("standard_price")
        if o is None or n is None:
            continue
        ranked.append((abs(n - o), r, device.id))
    ranked.sort(key=lambda x: (-x[0], x[2]))
    for i, (_delta, src, _did) in enumerate(ranked[:20], start=2):
        top.cell(i, 1, i - 1)
        top.cell(i, 2, f"=型号!A{src}")
        top.cell(i, 3, f"=型号!C{src}")
        top.cell(i, 4, f"=型号!E{src}")
        top.cell(i, 5, f"=型号!F{src}")
        top.cell(i, 6, f"=型号!H{src}")
        top.cell(i, 7, f"=型号!I{src}")
        top.cell(i, 8, f"=型号!N{src}")
        top.cell(i, 9, f"=型号!J{src}")
        top.cell(i, 10, f'=IF(型号!O{src}="","",型号!O{src})')
        for col in (6, 7, 8):
            top.cell(i, col).number_format = '#,##0'
        top.cell(i, 9).number_format = '0.00%'
    style_header(top, 10)
    for col, width in enumerate([8, 10, 28, 28, 14, 14, 14, 14, 12, 55], start=1):
        top.column_dimensions[get_column_letter(col)].width = width

    uncovered = wb.create_sheet("未覆盖")
    for c, h in enumerate(["范围", "PN或型号", "现价", "原因"], start=1):
        uncovered.cell(1, c, h)
    urows = []
    for pn, part in sorted(ctx.parts.items()):
        _suggested, basis, covered = suggestion_for(pn, part, book)
        if covered:
            continue
        if part.layer == LAYER_SPEC:
            urows.append(("规格件", pn, ctx.part_prices.get(pn), "无 Dell 证据，建议价保持现价"))
    urows.extend([
        ("部件", "挡板、电源线、HBA、盘位挡片、维保", None, "标准页上有价格，但不是这次要建的控制器、机框、硬盘、线缆、导轨，不建件也不取价。"),
        ("部件", "DELL-CTL-ME5-10G-PAIR-CTL", None, "库内是 10Gb iSCSI 控制器，本次拆出的是 12Gb SAS 403-BCPD，SKU 不同，保持现价。"),
        ("部件", "DELL-FRM-ME5024 / ME412 / ME424", None, "标准配置页没有打开，没有新价。"),
        ("整机", "ME5084", None, "只有整机 Dell Price，选项没渲染，不拆进控制器和机框。"),
        ("整机", "ME5212 / ME5224 / ME5284 / ME512 / ME524 / ME584", None, "只有促销订单码。促销价只作参考证据，不参与取值。"),
        ("整机", "Unity XT 380 210-BEEK", None, "渠道价是另一只 DPE，没有拆成控制器和机框，不覆盖中端规格件。"),
        ("整机", "PowerStore 1200T", None, "渠道页没有配置明细，证据不升为建议价。"),
        ("整机", "PowerScale 及其他中高端", None, "没有可拆的 Dell 或渠道部件价，规格件保持现价。"),
        ("代际", "ME4084", None, "在售对应的 ME5084 没拆开，不用 ME5012 的 2U 机框去推 84 盘型号。"),
    ])
    for r, row in enumerate(urows, start=2):
        for c, value in enumerate(row, start=1):
            uncovered.cell(r, c, None if value is None else (round(value, 2) if isinstance(value, float) else value))
    style_header(uncovered, 4)
    for col, width in enumerate([12, 42, 14, 88], start=1):
        uncovered.column_dimensions[get_column_letter(col)].width = width

    for sheet in wb.worksheets:
        sheet.sheet_view.showGridLines = False
        sheet.page_setup.orientation = "landscape"
        sheet.page_setup.fitToPage = True
        sheet.page_setup.fitToWidth = 1
        sheet.page_setup.fitToHeight = 0
        sheet.page_setup.paperSize = sheet.PAPERSIZE_A4
        sheet.oddHeader.left.text = "Dell 价格基准试算"
        sheet.oddFooter.right.text = "第 &P 页"
        sheet.sheet_properties.pageSetUpPr.fitToPage = True

    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)

    def total(field):
        vals = [res.get(field) for res in old.values() if res.get(field) is not None]
        return sum(vals), len(vals)

    old_std = sum(res["standard_price"] or 0 for res in old.values() if res.get("standard_price") is not None)
    new_std = sum(res["standard_price"] or 0 for res in new.values() if res.get("standard_price") is not None)
    old_full = sum(res["full_price"] or 0 for res in old.values() if res.get("full_price") is not None)
    new_full = sum(res["full_price"] or 0 for res in new.values() if res.get("full_price") is not None)
    changed = 0
    for did, res in old.items():
        if res.get("standard_price") != new[did].get("standard_price") or res.get("full_price") != new[did].get("full_price"):
            changed += 1
    family = defaultdict(lambda: [0, 0.0, 0.0])
    brand = defaultdict(lambda: [0, 0.0, 0.0])
    for device in devices:
        fam = family[device.storage_family or "（空）"]
        br = brand[device.manufacturer]
        o = old[device.id].get("standard_price")
        n = new[device.id].get("standard_price")
        if o is None or n is None:
            continue
        fam[0] += 1
        fam[1] += o
        fam[2] += n
        br[0] += 1
        br[1] += o
        br[2] += n
    top20 = []
    for _delta, _src, did in ranked[:20]:
        device = next(d for d in devices if d.id == did)
        o = old[did]["standard_price"]
        n = new[did]["standard_price"]
        top20.append((device.manufacturer, device.model, device.storage_family, o, n, n - o, rate(o, n)))
    return {
        "devices": len(devices),
        "changed": changed,
        "old_std": old_std, "new_std": new_std,
        "old_full": old_full, "new_full": new_full,
        "family": {k: tuple(v) for k, v in family.items()},
        "brand": {k: tuple(v) for k, v in brand.items()},
        "top20": top20,
        "uncovered_specs": sum(1 for row in urows if row[0] == "规格件"),
        "last_model_row": last,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="备份后把证据和新建部件写入数据库")
    parser.add_argument("--report", action="store_true", help="只读库，写出全库新旧价工作簿")
    args = parser.parse_args()
    evidence = load_evidence_rows()
    catalog = component_catalog(evidence)
    planned = _planned_parts(catalog)
    print(f"证据行 {len(evidence)}，计划部件 {len(planned)}（含可能已存在的规格件）")
    print(f"控制器 {catalog['controller']:.2f} 元，机框 {catalog['chassis']:.2f} 元，硬盘 {len(catalog['drives'])} 条")

    db = SessionLocal()
    stats = {"evidence_inserted": 0, "evidence_skipped": 0, "parts_created": 0}
    try:
        if args.apply:
            stamp = datetime.now().strftime("%H%M%S")
            dump = DUMP_DIR / f"before_apply_{stamp}.dump"
            pg_dump(dump)
            print(f"已备份 {dump}")
            stats = apply_evidence_and_parts(db, evidence, planned)
            db.commit()
            print(
                f"写入证据 {stats['evidence_inserted']} 行，跳过 {stats['evidence_skipped']} 行，"
                f"新建部件 {stats['parts_created']}，已存在 {stats['parts_existed']}，"
                f"新类别参数 {stats['class_params']}"
            )
        else:
            existing_keys = set()
            for row in db.query(PartPriceEvidence.domain, PartPriceEvidence.pn, PartPriceEvidence.price_kind,
                                PartPriceEvidence.source_type, PartPriceEvidence.order_code,
                                PartPriceEvidence.title, PartPriceEvidence.raw_price).all():
                raw = None if row.raw_price is None else round(float(row.raw_price), 4)
                existing_keys.add((row.domain, row.pn, row.price_kind, row.source_type, row.order_code or "", row.title or "", raw))
            new_ev = sum(1 for item in evidence if _key(item) not in existing_keys)
            known = {p.pn for p in db.query(StoragePricingPart.pn).all()}
            new_parts = [p for p in planned if p["pn"] not in known]
            print(f"预览：将写入证据 {new_ev} 行，跳过 {len(evidence) - new_ev} 行，将新建部件 {len(new_parts)} 个")
            for row in new_parts:
                print(f"  新建 {row['layer']} {row['pn']} -> {row['spec_pn'] or row['part_class']}")
            stats = {"evidence_inserted": new_ev, "evidence_skipped": len(evidence) - new_ev, "parts_created": len(new_parts)}
            if not args.report:
                db.rollback()
                return

        if args.report or args.apply:
            ctx = load_storage_context(db)
            devices = (
                db.query(StorageDevice)
                .filter(StorageDevice.is_archived == False)  # noqa: E712
                .order_by(StorageDevice.id)
                .all()
            )
            book = build_price_book(catalog, ctx)
            # 新建但还没刷新进 context 的部件补进试算展示。它们不在任何 BOM 里。
            for row in planned:
                if row["pn"] not in ctx.parts:
                    part = db.query(StoragePricingPart).filter(StoragePricingPart.pn == row["pn"]).one_or_none()
                    if part is not None:
                        ctx.parts[row["pn"]] = part
                        ctx.part_prices.setdefault(row["pn"], None)
                        ctx.spare_prices.setdefault(row["pn"], None)
            old = compute_all(ctx, devices, dict(ctx.part_prices))
            trial = trial_prices(ctx, book)
            new = compute_all(ctx, devices, trial)
            notes = apply_model_generation(new, devices, book["model_coef"])
            summary = write_report(REPORT_XLSX, ctx, devices, old, new, book, notes, stats)
            print(f"试算设备 {summary['devices']} 台，标配或满配有变化 {summary['changed']} 台")
            print(f"标配合计 {summary['old_std']:.0f} -> {summary['new_std']:.0f} （{(summary['new_std']-summary['old_std'])/summary['old_std']:.2%}）")
            print(f"满配合计 {summary['old_full']:.0f} -> {summary['new_full']:.0f} （{(summary['new_full']-summary['old_full'])/summary['old_full']:.2%}）")
            print(f"代际系数 {book['model_coef']:.4f}，未覆盖规格件 {summary['uncovered_specs']} 条")
            print(f"工作簿 {REPORT_XLSX}")
            db.rollback()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
