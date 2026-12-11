"""D-069 第 5 节第 3 步：Dell 证据入库（默认预览）与全库新旧价试算（只出表）。

入库：把 outputs/Dell存储价格证据_20261211.xlsx 写入 part_price_evidence，
并为标准配置页上、库内还没有的 Dell 具体件建档。新建部件不写价格，
也不改已有部件的单价或公式。--apply 才写库，写前 pg_dump，可重复运行。

试算：--report 按写库口径改会话、重算全库后回滚，写出新旧价工作簿。
写库：--writeback 用同一口径提交，再逐台和试算工作簿比对，差异应为 0。

口径（负责人 2026-12-11 定，写在输出工作簿「口径」页）：
- 只有控制器和机框用 Dell 价作新品价，不乘 0.55。控制器 = 证据 #416，机框 = 证据 #417。
  乘品牌系数的控制器和底座，部件单价写成 Dell 价 / 戴尔系数 1.15，戴尔设备乘回去等于 Dell 价。
- 停产代规格（SAS-2 初代、SAS-2 后继、SAS-2 机框）= 在售 Dell 价 × 库内公式里的代际比。
- ME4012、ME4024 写 storage_device.generation_coef（控制器与机框加权后的代际系数），
  引擎只乘在控制器和底座上；ME4084 照原口径不写。
- 通用硬盘不用 Dell 价，保留库内现价；Dell 单盘价只留在 part_price_evidence。
  新建的 Dell 硬盘具体件沿用所属规格件价，其余新建件保持未定价。
- HBA、挡板、电源线、维保等其他 Dell 证据不写价；其他品牌具体件不改。
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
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
from app.storage_pricing.engine import load_storage_context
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


EVIDENCE_CTL_TITLE = "12Gb SAS 单控制器"
EVIDENCE_FRM_TITLE = "ME5012 机框 210-BBII"
# 只写这两个家族的 Dell 价：控制器、机框。硬盘、线缆、导轨、HBA、挡板、电源线、维保都不写价。
PRICED_CLASSES = ("控制器模块", "控制框")
GEN_MODEL_BASIS = (
    "停产型号，与在售 {live} 共用入门通用模板。代际系数只乘控制器和底座，硬盘等通用件不打折。"
    "系数 = (2×控制器×1/1.5 + 机框×1/1.1) / (2×控制器 + 机框)，用 ME5012 拆出的不含税人民币价加权"
    "（证据 #{ctl_id}、#{frm_id}），保留 4 位小数。"
)


def base_evidence(db: Session) -> Dict[str, PartPriceEvidence]:
    rows = {}
    for title in (EVIDENCE_CTL_TITLE, EVIDENCE_FRM_TITLE):
        row = (
            db.query(PartPriceEvidence)
            .filter(PartPriceEvidence.pn == title, PartPriceEvidence.price_kind == "新品",
                    PartPriceEvidence.source_type == "推算")
            .one()
        )
        rows[title] = row
    return rows


def build_plan(catalog: Dict[str, Any], ctx, base: Dict[str, PartPriceEvidence]) -> Dict[str, Any]:
    """写库计划：控制器、机框写 Dell 价；Dell 硬盘具体件沿用规格件现价；ME4012/ME4024 写代际系数。"""
    dell_coef = 1.15
    brand = ctx.brands.get(BRAND_MFR["Dell"])
    if brand and brand.coefficient:
        dell_coef = float(brand.coefficient)
    ctl_ev = base[EVIDENCE_CTL_TITLE]
    frm_ev = base[EVIDENCE_FRM_TITLE]
    ctl = float(ctl_ev.price_cny_ex_tax)
    frm = float(frm_ev.price_cny_ex_tax)
    if abs(ctl - catalog["controller"]) > 1e-6 or abs(frm - catalog["chassis"]) > 1e-6:
        raise RuntimeError("库内推算证据与证据表的控制器或机框价不一致，先重新导入证据")

    parts: Dict[str, Dict[str, Any]] = {}

    def add(pn: str, ev: PartPriceEvidence, factor: float, factor_text: str, nature: str, basis: str) -> None:
        part = ctx.parts.get(pn)
        if part is None:
            raise RuntimeError(f"部件库没有 {pn}")
        if part.part_class not in PRICED_CLASSES:
            raise RuntimeError(f"{pn} 不是控制器或机框，不写 Dell 价")
        base_price = float(ev.price_cny_ex_tax)
        dell_price = base_price * factor
        if part.apply_brand_coef:
            # 引擎会给控制器和底座乘品牌系数，先除以戴尔系数，戴尔设备乘回去等于 Dell 价。
            formula = f"={base_price!r}{factor_text}/{dell_coef!r}"
            value = None
        else:
            formula = None
            value = dell_price
        parts[pn] = {
            "dell_price": dell_price,
            "formula": formula,
            "value": value,
            "nature": nature,
            "base_evidence": ev,
            "factor": factor,
            "factor_text": factor_text,
            "basis": basis,
        }

    add("STO-CTL-MOD-HYB-E", ctl_ev, 1.0, "", "A级官网实价",
        "ME5012 标准页拆出的 12Gb SAS 单控制器，在售入门混合档，不乘 0.55，引擎单价 = Dell 价 / 戴尔系数")
    add("STO-CTL-MOD-HYB-E-S3", ctl_ev, 1.0, "", "A级官网实价",
        "同 STO-CTL-MOD-HYB-E：SAS-3 入门档就是 ME5012 这一档的细拆")
    add("STO-CTL-MOD-HYB-E-S2", ctl_ev, GEN_CTL_S2, "/1.5", "同族代差推算",
        "停产 SAS-2 初代：在售 Dell 价 × 1/1.5（库内公式 SAS-3 入门控制器 = 初代 × 1.5）")
    add("STO-CTL-MOD-HYB-E-G2", ctl_ev, GEN_CTL_G2, "*1.3/1.5", "同族代差推算",
        "停产 SAS-2 后继：在售 Dell 价 × 1.3/1.5（库内公式 SAS-2 后继 = 初代 × 1.3）")
    add("STO-FRM-HYB-E", frm_ev, 1.0, "", "A级官网实价",
        "ME5012 标准页拆出的机框（已扣默认维保和挡板，仍含电源），在售入门混合 2U 档")
    add("STO-FRM-HYB-E-S3", frm_ev, 1.0, "", "A级官网实价",
        "同 STO-FRM-HYB-E：SAS-3 入门机框就是 ME5012 这一档")
    add("STO-FRM-HYB-E-S2", frm_ev, GEN_FRM_S2, "/1.1", "同族代差推算",
        "停产 SAS-2 机框：在售 Dell 价 × 1/1.1（库内公式 SAS-3 入门机框 = 初代 × 1.1）")
    add("403-BCPD", ctl_ev, 1.0, "", "A级官网实价",
        "ME5012 标准页单控与双控差价，一个控制器 7,912 美元，不乘系数")
    add("DELL-FRM-ME5012", frm_ev, 1.0, "", "A级官网实价",
        "该件说明里的 210-BBII 就是这次拆出的 ME5012 机框。该件不乘品牌系数，单价直接写 Dell 价")

    # Dell 硬盘具体件：不用 Dell 价，沿用所属规格件的现价（公式照抄，规格件改价时一起变）。
    follow: Dict[str, Dict[str, Any]] = {}
    unpriced: List[str] = []
    for pn, part in ctx.parts.items():
        if not (part.remark or "").startswith("D-069 ") or pn in parts:
            continue
        spec = ctx.parts.get(part.spec_pn) if part.spec_pn else None
        has_spec_price = spec is not None and ctx.part_prices.get(spec.pn) is not None
        if part.part_class == "硬盘" and part.layer == LAYER_CONCRETE and has_spec_price:
            follow[pn] = {
                "spec_pn": spec.pn,
                "formula": spec.price_formula,
                "value": spec.price_value,
                "nature": spec.price_nature,
            }
        else:
            unpriced.append(pn)

    model_coef = round((2 * ctl * GEN_CTL_S2 + frm * GEN_FRM_S2) / (2 * ctl + frm), 4)
    return {
        "dell_coef": dell_coef,
        "controller": ctl,
        "chassis": frm,
        "ctl_evidence_id": ctl_ev.id,
        "frm_evidence_id": frm_ev.id,
        "parts": parts,
        "follow": follow,
        "unpriced": sorted(unpriced),
        "model_coef": model_coef,
    }


def _derived_evidence(db: Session, pn: str, row: Dict[str, Any]) -> Tuple[PartPriceEvidence, bool]:
    ev: PartPriceEvidence = row["base_evidence"]
    title = f"{pn} Dell 口径新品价"
    found = (
        db.query(PartPriceEvidence)
        .filter(PartPriceEvidence.domain == "存储", PartPriceEvidence.pn == pn,
                PartPriceEvidence.price_kind == "新品", PartPriceEvidence.source_type == "推算",
                PartPriceEvidence.title == title)
        .one_or_none()
    )
    factor_note = "" if row["factor"] == 1 else f"，乘代际比 {row['factor']:.4f}（{row['factor_text']}）"
    fields = dict(
        site=ev.site, order_code=ev.order_code, url=ev.url,
        raw_price=None if ev.raw_price is None else float(ev.raw_price) * row["factor"],
        currency=ev.currency, tax_included=ev.tax_included, fx_rate=ev.fx_rate,
        price_cny_ex_tax=row["dell_price"],
        derivation=f"= 证据 #{ev.id}（{ev.pn}）{factor_note}。{row['basis']}",
        collected_at=ev.collected_at, confidence=ev.confidence,
        note="D-069 写库：部件价格证据必须挂在本部件 PN 上，所以从基础推算行派生一行。",
    )
    if found is not None:
        for k, v in fields.items():
            setattr(found, k, v)
        return found, False
    new = PartPriceEvidence(domain="存储", pn=pn, price_kind="新品", source_type="推算", title=title, **fields)
    db.add(new)
    return new, True


def apply_plan(db: Session, plan: Dict[str, Any], devices: List[StorageDevice]) -> Dict[str, int]:
    """把计划写进会话并 flush。调用方决定提交还是回滚。"""
    stamp = "2026-12-11"
    created = 0
    evidence: Dict[str, PartPriceEvidence] = {}
    for pn, row in plan["parts"].items():
        ev, is_new = _derived_evidence(db, pn, row)
        evidence[pn] = ev
        created += int(is_new)
    db.flush()
    for pn, row in plan["parts"].items():
        part = db.query(StoragePricingPart).filter(StoragePricingPart.pn == pn).one()
        part.price_formula = row["formula"]
        part.price_value = row["value"]
        part.price_nature = row["nature"]
        part.price_source = f"Dell 官网 ME5012 标准页 {STANDARD_ORDER} 拆出（证据 #{evidence[pn].id}）"
        part.price_date = stamp
        part.price_evidence_id = evidence[pn].id
        part.remark = (
            f"D-069 写库：控制器和机框用 Dell 价作新品价，不乘 0.55。Dell 口径价 {row['dell_price']:.2f} 元。"
            f"{row['basis']}。"
        )
    for pn, row in plan["follow"].items():
        part = db.query(StoragePricingPart).filter(StoragePricingPart.pn == pn).one()
        part.price_formula = row["formula"]
        part.price_value = row["value"]
        part.price_nature = row["nature"]
        part.price_source = f"沿用规格件 {row['spec_pn']}"
        part.price_date = stamp
        part.price_evidence_id = None
        part.remark = (
            "D-069 新建。通用硬盘不用 Dell 价，新品价沿用所属规格件现价；"
            "Dell 单盘价只留在 part_price_evidence 作参考，不关联到本件。PN 是选项标识，不是订购号。"
        )
    for pn in plan["unpriced"]:
        part = db.query(StoragePricingPart).filter(StoragePricingPart.pn == pn).one()
        part.remark = (
            "D-069 新建。保持未定价：只有控制器和机框用 Dell 价，"
            "硬盘、线缆、导轨的 Dell 价只留在 part_price_evidence 作参考，不关联到本件。"
        )
    by_model = {d.model: d for d in devices}
    gen_devices = 0
    for old_name, live_name in DISCONTINUED_MODELS.items():
        device = by_model.get(old_name)
        if device is None:
            continue
        device.generation_coef = plan["model_coef"]
        device.generation_basis = GEN_MODEL_BASIS.format(
            live=live_name, ctl_id=plan["ctl_evidence_id"], frm_id=plan["frm_evidence_id"])
        gen_devices += 1
    db.flush()
    return {
        "priced": len(plan["parts"]), "followed": len(plan["follow"]), "unpriced": len(plan["unpriced"]),
        "evidence_created": created, "generation_devices": gen_devices,
    }


def compute_all(ctx, devices: List[StorageDevice]) -> Dict[int, Dict[str, Any]]:
    return {device.id: ctx.compute_device(device) for device in devices}


def verify_against_report(path: Path, results: Dict[int, Dict[str, Any]]) -> int:
    """写库后的全库测算与试算工作簿「型号」页的标配、满配建议价逐台比对，返回不一致台数。"""
    ws = load_workbook(path)["型号"]
    diffs = 0
    seen = 0
    for row in ws.iter_rows(min_row=2, values_only=True):
        if row[0] is None:
            continue
        seen += 1
        res = results.get(int(row[0]))
        if res is None or res.get("standard_price") != row[8] or res.get("full_price") != row[11]:
            diffs += 1
            print(f"  不一致 id={row[0]} 试算 {row[8]}/{row[11]} 写库后 "
                  f"{None if res is None else res.get('standard_price')}/{None if res is None else res.get('full_price')}")
    if seen != len(results):
        print(f"  台数不一致：工作簿 {seen}，库内 {len(results)}")
        diffs += abs(seen - len(results))
    return diffs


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


def write_report(path: Path, ctx_old, ctx_new, devices, old, new, plan, notes, evidence_stats) -> Dict[str, Any]:
    wb = Workbook()

    ws = wb.active
    ws.title = "口径"
    dc = plan["dell_coef"]
    lines = [
        "Dell 价格基准试算与写库口径（2026-12-11，负责人已定）",
        "",
        "1. 只有控制器和机框用 Dell 价作新品价。Dell 价取美国站标准订单码 pv_me5012_15246_vp，美元按证据里的 6.6706 折人民币，不含美国销售税，不乘库内 0.55。",
        f"2. 控制器 Dell 价 {plan['controller']:.2f} 元（证据 #{plan['ctl_evidence_id']}，单控与双控差价 7,912 美元）。机框 Dell 价 {plan['chassis']:.2f} 元（证据 #{plan['frm_evidence_id']}，起步价扣默认数量件、双控、默认 ProSupport 和挡板，电源仍含在机框里）。",
        f"3. 戴尔品牌系数是 {dc:.2f}。乘品牌系数的控制器和底座，部件单价写成 Dell 价 / {dc:.2f}，戴尔设备乘回去等于 Dell 价；其他品牌走同一规格件时 = Dell 价 × 该品牌系数 / {dc:.2f}。DELL-FRM-ME5012 本身不乘品牌系数，直接写 Dell 价。",
        "4. 在售入门混合档的通用规格件和 SAS-3 规格件都写 ME5012 这一档的价。停产代规格件：SAS-2 初代控制器 × 1/1.5，SAS-2 后继控制器 × 1.3/1.5，SAS-2 机框 × 1/1.1，比值来自库内已有公式。",
        f"5. ME4012、ME4024 与 ME5012、ME5024 共用入门通用模板。型号写代际系数 generation_coef = {plan['model_coef']:.4f}，只乘在控制器和底座上，硬盘等通用件不打折。系数 = (2×控制器×1/1.5 + 机框×1/1.1) / (2×控制器 + 机框)。ME4084 照原口径，不写代际系数。",
        "6. 通用硬盘（HDD、SAS/NL-SAS、SSD 各容量）不用 Dell 价，新品价保留库内现价。Dell 的单盘价只留在 part_price_evidence 作参考，不关联到部件。",
        f"7. 新建的 Dell 硬盘具体件里，所属规格件有价的 {len(plan['follow'])} 个沿用规格件现价（公式照抄）；其余 {len(plan['unpriced'])} 个新建件（新硬盘规格件、所属规格件没价的硬盘、线缆、导轨）保持未定价。",
        "8. HBA、挡板、电源线、维保、挡片等其他 Dell 证据不写价，只留证据。HPE、NetApp 等其他品牌的具体控制器和机框沿用各自的目录价证据，不改。",
        "9. 部件价格证据必须挂在本部件 PN 上，所以每个写价的部件从基础推算行派生一行 part_price_evidence（来源 推算、类型 新品），部件的 price_evidence_id 指向它。",
        "10. DELL-CTL-ME5-10G-PAIR-CTL（10Gb iSCSI，SKU 不同）和 DELL-FRM-ME5024（配置页没拆开）保持现价。ME5084 整机价、促销订单码、Unity 210-BEEK、PowerStore 1200T 不进入部件价。",
        f"11. 证据入库：新写入 {evidence_stats.get('evidence_inserted', 0)} 行，已存在跳过 {evidence_stats.get('evidence_skipped', 0)} 行。",
        "12. 现价和新价都是引擎里的部件单价（乘品牌系数之前）。Dell 口径价是乘回戴尔系数后的 Dell 价。",
    ]
    for i, text in enumerate(lines, start=1):
        ws.cell(i, 1, text).font = FONT_H if i == 1 else FONT
        ws.cell(i, 1).alignment = WRAP
    ws.column_dimensions["A"].width = 140
    ws.row_dimensions[1].height = 24

    part_headers = ["PN", "层级", "类别", "品牌", "所属规格件", "现价", "新价", "变化率", "Dell 口径价", "证据", "依据"]
    parts_ws = wb.create_sheet("部件")
    specs_ws = wb.create_sheet("规格件")
    for sheet in (parts_ws, specs_ws):
        for c, h in enumerate(part_headers, start=1):
            sheet.cell(1, c, h)
    part_rows = []
    for pn, part in sorted(ctx_new.parts.items(), key=lambda kv: (kv[1].part_class or "", kv[0])):
        row = plan["parts"].get(pn)
        if row is not None:
            basis, dell, ev = row["basis"], row["dell_price"], f"#{part.price_evidence_id}" if part.price_evidence_id else "派生推算行"
        elif pn in plan["follow"]:
            basis, dell, ev = f"通用硬盘不用 Dell 价，沿用规格件 {plan['follow'][pn]['spec_pn']} 现价", None, None
        elif pn in plan["unpriced"]:
            basis, dell, ev = "D-069 新建件，保持未定价", None, None
        else:
            basis, dell, ev = "无改动", None, None
        part_rows.append((pn, part, ctx_old.part_prices.get(pn), ctx_new.part_prices.get(pn), dell, ev, basis))

    def fill_parts(sheet, rows):
        for r, (pn, part, current, newp, dell, ev, basis) in enumerate(rows, start=2):
            sheet.cell(r, 1, pn)
            sheet.cell(r, 2, part.layer)
            sheet.cell(r, 3, part.part_class)
            sheet.cell(r, 4, part.brand)
            sheet.cell(r, 5, part.spec_pn)
            sheet.cell(r, 6, None if current is None else round(current, 2))
            sheet.cell(r, 7, None if newp is None else round(newp, 2))
            sheet.cell(r, 8, f'=IF(OR(F{r}="",F{r}=0,G{r}=""),"",(G{r}-F{r})/F{r})')
            sheet.cell(r, 9, None if dell is None else round(dell, 2))
            sheet.cell(r, 10, ev)
            sheet.cell(r, 11, basis)
            if basis == "无改动":
                sheet.cell(r, 11).fill = FILL_NOTE
        style_header(sheet, len(part_headers))
        for col, width in enumerate([28, 10, 14, 12, 28, 14, 14, 12, 14, 12, 72], start=1):
            sheet.column_dimensions[get_column_letter(col)].width = width
        for r in range(2, sheet.max_row + 1):
            for col in (6, 7, 9):
                sheet.cell(r, col).number_format = '#,##0.00'
            sheet.cell(r, 8).number_format = '0.00%'

    fill_parts(parts_ws, part_rows)
    fill_parts(specs_ws, [r for r in part_rows if r[1].layer == LAYER_SPEC])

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
    urows = [
        ("规格件", pn, ctx_new.part_prices.get(pn), "无 Dell 证据，保持现价")
        for pn, part in sorted(ctx_new.parts.items())
        if part.layer == LAYER_SPEC and pn not in plan["parts"]
    ]
    urows.extend([
        ("部件", "通用硬盘（HDD、SAS/NL-SAS、SSD）", None, "负责人口径：不用 Dell 价，保留库内现价。Dell 单盘价只留在 part_price_evidence。"),
        ("部件", "HBA、挡板、电源线、盘位挡片、维保、线缆、导轨", None, "只留证据，不写价。"),
        ("部件", "DELL-CTL-ME5-10G-PAIR-CTL", None, "库内是 10Gb iSCSI 控制器，本次拆出的是 12Gb SAS 403-BCPD，SKU 不同，保持现价。"),
        ("部件", "DELL-FRM-ME5024 / ME412 / ME424", None, "标准配置页没有打开，没有新价。"),
        ("部件", "HPE、NetApp 等其他品牌具体控制器和机框", None, "沿用各自的目录价证据，不用 Dell 价覆盖。"),
        ("整机", "ME5084", None, "只有整机 Dell Price，选项没渲染，不拆进控制器和机框。"),
        ("整机", "ME5212 / ME5224 / ME5284 / ME512 / ME524 / ME584", None, "只有促销订单码。促销价只作参考证据，不参与取值。"),
        ("整机", "Unity XT 380 210-BEEK", None, "渠道价是另一只 DPE，没有拆成控制器和机框，不覆盖中端规格件。"),
        ("整机", "PowerStore 1200T", None, "渠道页没有配置明细，证据不升为新品价。"),
        ("代际", "ME4084", None, "照原口径：在售对应的 ME5084 没拆开，不写代际系数。"),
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
    parser.add_argument("--report", action="store_true", help="试算写库口径并写出全库新旧价工作簿，最后回滚")
    parser.add_argument("--writeback", action="store_true", help="备份后按同一口径写回部件新品价和代际系数，并与试算工作簿逐台比对")
    parser.add_argument("--skip-dump", action="store_true", help="已手工 pg_dump 时，--writeback 不再重复备份")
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
            if not (args.report or args.writeback):
                db.rollback()
                return

        if args.report or args.apply or args.writeback:
            devices = (
                db.query(StorageDevice)
                .filter(StorageDevice.is_archived == False)  # noqa: E712
                .order_by(StorageDevice.id)
                .all()
            )
            ctx_old = load_storage_context(db)
            old = compute_all(ctx_old, devices)
            plan = build_plan(catalog, ctx_old, base_evidence(db))
            if args.writeback and not args.skip_dump:
                dump = DUMP_DIR / f"before_writeback_{datetime.now().strftime('%H%M%S')}.dump"
                pg_dump(dump)
                print(f"已备份 {dump}")
            wstats = apply_plan(db, plan, devices)
            ctx_new = load_storage_context(db)
            new = compute_all(ctx_new, devices)
            print(
                f"写价部件 {wstats['priced']}（派生证据新建 {wstats['evidence_created']}），"
                f"沿用规格件价 {wstats['followed']}，保持未定价 {wstats['unpriced']}，代际系数型号 {wstats['generation_devices']}"
            )
            if args.writeback:
                db.commit()
                db.close()
                db = SessionLocal()
                fresh = (
                    db.query(StorageDevice)
                    .filter(StorageDevice.is_archived == False)  # noqa: E712
                    .order_by(StorageDevice.id)
                    .all()
                )
                after = compute_all(load_storage_context(db), fresh)
                linked = db.query(StoragePricingPart).filter(StoragePricingPart.price_evidence_id.isnot(None)).count()
                diffs = verify_against_report(REPORT_XLSX, after)
                print(f"已写库。price_evidence_id 非空部件 {linked}。写库后与试算工作簿不一致 {diffs} 台")
                if diffs:
                    raise SystemExit(1)
                return
            notes = {
                d.id: d.generation_basis + f" generation_coef = {d.generation_coef:.4f}"
                for d in devices if d.generation_coef is not None
            }
            summary = write_report(REPORT_XLSX, ctx_old, ctx_new, devices, old, new, plan, notes, stats)
            print(f"试算设备 {summary['devices']} 台，标配或满配有变化 {summary['changed']} 台")
            print(f"标配合计 {summary['old_std']:.0f} -> {summary['new_std']:.0f} （{(summary['new_std']-summary['old_std'])/summary['old_std']:.2%}）")
            print(f"满配合计 {summary['old_full']:.0f} -> {summary['new_full']:.0f} （{(summary['new_full']-summary['old_full'])/summary['old_full']:.2%}）")
            print(f"代际系数 {plan['model_coef']:.4f}，未覆盖规格件 {summary['uncovered_specs']} 条")
            for fam, (n, o, nn) in sorted(summary["family"].items(), key=lambda kv: -abs(kv[1][2] - kv[1][1])):
                if abs(nn - o) > 0:
                    print(f"  家族 {fam}: {n} 台 {o:.0f} -> {nn:.0f} （{nn - o:+.0f}）")
            for br, (n, o, nn) in sorted(summary["brand"].items(), key=lambda kv: -abs(kv[1][2] - kv[1][1])):
                if abs(nn - o) > 0:
                    print(f"  品牌 {br}: {n} 台 {o:.0f} -> {nn:.0f} （{nn - o:+.0f}）")
            for row in summary["top20"]:
                print("  前20", row[0], row[1], row[2], row[3], row[4], f"{row[5]:+}", f"{row[6]:.2%}" if row[6] is not None else "")
            print(f"工作簿 {REPORT_XLSX}")
            db.rollback()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
