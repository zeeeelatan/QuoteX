"""补录《H3C 无线接入点产品介绍》6W101-20230415 中与库内型号精确对应的规格。

只写规格原文和展示字段。不改模板、槽位、AC 管理数、电源配置，避免触发计价。
"""
from __future__ import annotations

import json
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

from bs4 import BeautifulSoup
from sqlalchemy.orm import Session

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.database import SessionLocal  # noqa: E402
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct  # noqa: E402
from app.models.network_pricing import NetworkDevice  # noqa: E402
from app.network_pricing.engine import load_network_context  # noqa: E402

PDF_SRC = ROOT / "pilot/02-产品介绍-H3C无线AP产品介绍.pdf"
HTML_SRC = ROOT / "pilot/新华三规格补采_20261203/网页证据/e30741398fcf0617.html"
PDF_REL = "网络-新华三/H3C-无线AP产品介绍-6W101-20230415.pdf"
PDF_DEST = ROOT / "data/device_specs/pdfs" / PDF_REL
PAGE_URL = "https://www.h3c.com/cn/d_202304/1831575_30005_0.htm"
BATCH = "H3C无线AP产品介绍_6W101_20261203"
BROCHURE_BATCHES = {BATCH, "新华三网络官网补采_20261203"}
MFR = "新华三/H3C"
FIELDS = (
    "操作系统兼容性",
    "安装方式",
    "天线类型",
    "本地供电规格",
    "PoE/PSE规格",
    "MIMO",
    "无线最大速率",
    "产品特性",
)
LABELS = set(FIELDS) | {"项目"}


def norm_model(value: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", (value or "").upper())


def clean_cell(text: str) -> str:
    text = re.sub(r"[ \t]+", " ", text.replace("\n", " ")).strip()
    text = text.replace(" ：", "：").replace(" :", ":")
    text = re.sub(r"\s+([，。；、])", r"\1", text)
    return text


MODEL_RE = re.compile(r"^(?:WA|WAP|UAP|LA)[A-Za-z0-9-]+$")


def cell_text(td) -> str:
    parts = [clean_cell(p.get_text(" ", strip=True)) for p in td.find_all("p")]
    parts = [p for p in parts if p]
    if not parts:
        parts = [clean_cell(td.get_text(" ", strip=True))]
    return clean_cell(" ".join(parts))


def parse_brochure(path: Path) -> dict[str, dict[str, str]]:
    """同一份 6W101-20230415 的 Word 表格。PDF 没有栏线，单元格按这份表格读取。"""
    soup = BeautifulSoup(path.read_text(encoding="utf-8", errors="ignore"), "html.parser")
    models: dict[str, dict[str, str]] = {}
    for table in soup.find_all("table"):
        rows = []
        for tr in table.find_all("tr"):
            cells = [cell_text(td) for td in tr.find_all("td")]
            if any(cells):
                rows.append(cells)
        if not rows or not rows[0] or rows[0][0] != "项目":
            continue
        names = rows[0][1:]
        for row in rows[1:]:
            label = row[0]
            if label not in FIELDS:
                continue
            for idx, name in enumerate(names):
                if not MODEL_RE.match(name):
                    continue
                value = row[idx + 1] if idx + 1 < len(row) else ""
                if not value:
                    continue
                slot = models.setdefault(name, {})
                prev = slot.get(label)
                slot[label] = value if not prev else prev
    return models


def form_factor(install: str) -> str | None:
    if not install:
        return None
    return install[:64]


def poe_supported(text: str) -> bool | None:
    raw = (text or "").replace(" ", "")
    if not raw:
        return None
    if raw in {"不支持", "否"}:
        return False
    upper = raw.upper()
    if "PSE" in upper or any(k in upper for k in ("POE", "802.3AF", "802.3AT", "802.3BT")):
        return True
    return None


def summary_of(spec: dict[str, str]) -> str:
    parts = []
    for key in ("产品特性", "安装方式", "天线类型", "MIMO", "无线最大速率", "本地供电规格", "PoE/PSE规格", "操作系统兼容性"):
        val = spec.get(key)
        if val:
            parts.append(f"{key}：{val}")
    return "；".join(parts)[:2000]


def price_of(ctx, device: NetworkDevice):
    res = ctx.compute_device(device)
    return res["standard_price"], res["full_price"]


def main():
    apply = "--apply" in sys.argv
    parsed = parse_brochure(HTML_SRC)
    print(f"parsed_models {len(parsed)}")
    for sample in ("WA6638", "WA6636", "WA6638i", "WA6528", "WA5320X", "WAP712C", "WA6620XE-LI"):
        print("---", sample)
        print(json.dumps(parsed.get(sample), ensure_ascii=False, indent=2))

    db: Session = SessionLocal()
    try:
        devices = db.query(NetworkDevice).filter(
            NetworkDevice.manufacturer == MFR,
            NetworkDevice.is_archived == False,
        ).all()
        by_norm: dict[str, list[NetworkDevice]] = {}
        for d in devices:
            by_norm.setdefault(norm_model(d.model), []).append(d)

        matched = []
        ambiguous = []
        missing = []
        for model, spec in sorted(parsed.items()):
            hits = by_norm.get(norm_model(model), [])
            if len(hits) == 1:
                matched.append((model, hits[0], spec))
            elif len(hits) > 1:
                ambiguous.append((model, [h.standard_id for h in hits]))
            else:
                missing.append(model)
        print(f"matched {len(matched)} ambiguous {len(ambiguous)} pdf_only {len(missing)}")
        if ambiguous:
            print("ambiguous", ambiguous[:20])

        ctx = load_network_context(db)
        before = {d.id: price_of(ctx, d) for _, d, _ in matched}
        changed_devices = 0
        new_specs = 0
        updated_specs = 0
        filled_display = 0
        for pdf_model, device, spec in matched:
            product = db.get(DeviceSpecProduct, device.spec_product_id) if device.spec_product_id else None
            own_brochure = product is not None and product.batch in BROCHURE_BATCHES
            rich = product is not None and not own_brochure
            if not rich:
                if product is None:
                    product = DeviceSpecProduct(
                        batch=BATCH,
                        source="原厂产品介绍",
                        manufacturer=MFR,
                        series=device.series,
                        model=device.model,
                        device_category="网络",
                        collection_result="已提取",
                        site="H3C官网",
                        page_url=PAGE_URL,
                        collect_date="2023-04-15",
                        channel_type="原厂产品介绍",
                        channel_note="资料版本6W101-20230415，按型号列精确提取",
                        pdf_filename=PDF_REL,
                        field_count=len(spec),
                        remark="H3C无线接入点产品介绍。只记录规格原文，未改计价字段。",
                    )
                    db.add(product)
                    db.flush()
                    for i, name in enumerate(FIELDS):
                        if not spec.get(name):
                            continue
                        db.add(DeviceSpecField(
                            product_id=product.id,
                            section="H3C无线AP产品介绍",
                            field_name=name,
                            field_value=spec[name],
                            sort_order=i,
                        ))
                    device.spec_product_id = product.id
                    device.spec_match_method = "原厂手册/型号精确匹配"
                    if device.verify_status in (None, "", "模型初算"):
                        device.verify_status = "原厂手册已映射"
                    new_specs += 1
                else:
                    product.pdf_filename = PDF_REL
                    product.page_url = product.page_url or PAGE_URL
                    existing = {f.field_name: f for f in db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).all()}
                    dirty = False
                    for i, name in enumerate(FIELDS):
                        value = spec.get(name)
                        if not value:
                            continue
                        row = existing.get(name)
                        if row is None:
                            db.add(DeviceSpecField(product_id=product.id, section="H3C无线AP产品介绍", field_name=name, field_value=value, sort_order=i))
                            dirty = True
                        elif clean_cell(row.field_value) != value:
                            row.field_value = value
                            row.section = "H3C无线AP产品介绍"
                            dirty = True
                    db.flush()
                    product.field_count = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).count()
                    if dirty:
                        updated_specs += 1
            if not device.form_factor and spec.get("安装方式"):
                device.form_factor = form_factor(spec["安装方式"])
                filled_display += 1
            poe = poe_supported(spec.get("PoE/PSE规格", ""))
            if poe is True and not device.is_poe:
                device.is_poe = True
                filled_display += 1
            elif poe is False and not rich and device.is_poe:
                device.is_poe = False
            if not device.spec_summary:
                device.spec_summary = summary_of(spec)
            if not device.source_url:
                device.source_url = PAGE_URL
            if not device.evidence_file:
                device.evidence_file = PDF_REL
            if not device.source_level:
                device.source_level = "A"
            changed_devices += 1

        ctx2 = load_network_context(db)
        price_changed = []
        for _, device, _ in matched:
            db.flush()
            after = price_of(ctx2, device)
            if after != before[device.id]:
                price_changed.append((device.standard_id, device.model, before[device.id], after))
        print(f"devices {changed_devices} new_specs {new_specs} updated_specs {updated_specs} display_fills {filled_display} price_changed {len(price_changed)}")
        if price_changed[:10]:
            print(price_changed[:10])
        if price_changed:
            raise SystemExit("price changed, abort")
        audit = {
            "pdf": str(PDF_SRC),
            "matched": [{"pdf_model": m, "standard_id": d.standard_id, "model": d.model} for m, d, _ in matched],
            "pdf_only": missing,
            "ambiguous": ambiguous,
            "new_specs": new_specs,
            "updated_specs": updated_specs,
        }
        out = ROOT / "docs/数据纠偏记录" / f"H3C_AP_brochure_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
        if apply:
            PDF_DEST.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(PDF_SRC, PDF_DEST)
            out.write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
            db.commit()
            print("applied", out)
        else:
            db.rollback()
            print("preview rollback")
            print("pdf_only", ", ".join(missing))
    finally:
        db.close()


if __name__ == "__main__":
    main()
