"""规格补采试点：按品牌抽样、复核后写库、出核对表。

规则见 docs/规格采集标准.md。Arista 7800R3 系列不在本脚本范围内。

  python backend/scripts/spec_backfill_pilot_20261213.py sample
  python backend/scripts/spec_backfill_pilot_20261213.py apply --results <results.json>
  python backend/scripts/spec_backfill_pilot_20261213.py excel --results <results.json>

apply 不加 --apply 时只做判定预览并回滚。加上 --apply 会先 pg_dump，再下载 PDF、补规格、改名。
删除候选只有 confirm_delete 认可的三种证明才软删除。没找到、停产下架、官网 404 改为仍未找到，不改库。
"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import subprocess
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from openpyxl import Workbook  # noqa: E402
from openpyxl.styles import Alignment, Font, PatternFill  # noqa: E402
from openpyxl.utils import get_column_letter  # noqa: E402
from sqlalchemy import or_  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.database import SessionLocal, engine  # noqa: E402
from app.device_spec_files import pdf_root  # noqa: E402
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct  # noqa: E402
from app.models.facility_pricing import FacilityDevice  # noqa: E402
from app.models.network_pricing import NetworkDevice  # noqa: E402
from app.models.security_pricing import SecurityDevice  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.models.software_pricing import SoftwareDevice  # noqa: E402
from app.models.storage_pricing import StorageDevice  # noqa: E402
from app.spec_lookup import (  # noqa: E402
    BROWSER_UA,
    DELETE,
    DISPOSITIONS,
    EXACT,
    HIT_DISPOSITIONS,
    NOT_FOUND,
    PENDING,
    RENAME,
    SERIES,
    confirm_delete,
    download_pdf,
    generate_variants,
    model_in_text,
    needs_browser,
    official_domains,
    pdf_relative_path,
    pdf_to_text,
    safe_filename,
    same_exact,
    search_queries,
    spelling_close,
)

DATE = "2026-12-13"
SEED = 20261213
BATCH = "规格补采试点_20261213"
METHOD = "规格补采试点20261213"
OUT_DIR = ROOT / "outputs" / "spec_backfill_20261213"
SAMPLE_PATH = OUT_DIR / "sample.json"
EXCEL_PATH = ROOT / "outputs" / f"规格补采_修改映射表_试点_{DATE.replace('-', '')}.xlsx"
PLACEHOLDERS = ("无规格页", "无官方规格页")

QUOTA = {"网络": 100, "安全": 50, "动环": 30, "主机": 10, "存储": 7, "软件": 3}
CAP = {"网络": 8, "安全": 5, "动环": 4, "主机": 3, "存储": 2, "软件": 1}
LIBRARIES = (
    ("网络", NetworkDevice, "网络", True),
    ("安全", SecurityDevice, "安全", True),
    ("动环", FacilityDevice, "动环", True),
    ("主机", ServerDevice, "主机", False),
    ("存储", StorageDevice, "存储", True),
    ("软件", SoftwareDevice, "软件", True),
)
LABELS = {
    "exact": EXACT, "完全匹配": EXACT,
    "rename": RENAME, "写法偏差改名": RENAME, "改名": RENAME,
    "series": SERIES, "系列级参数": SERIES, "系列级": SERIES,
    "delete": DELETE, "删除候选": DELETE,
    "not_found": NOT_FOUND, "仍未找到": NOT_FOUND, "未找到": NOT_FOUND,
    "pending": PENDING, "待核": PENDING,
}

# 这些域名不是官网。官网判定仍然拒绝它们；第二轮起，核对到具体型号时可以按三方来源写入。
BLOCKED_HOST_MARKERS = (
    "guidessimo.com", "manuallib.com", "npcdn.net", "router-switch.com",
    "networktelecom.ru", "netsystemvn.com", "yurisk.info", "andovercg.com",
    "netwell.ru", "asit.it", "gwdg.de", "ocr.ca", "mtender.gov.md",
    "c-link.vn", "vault.centos.org", "ws824.org",
)

# 论坛、百科、问答没有规格表，三方来源也不收。
FORUM_HOST_MARKERS = (
    "wikipedia.org", "zhihu.com", "reddit.com", "youtube.com",
    "baike.baidu.com", "tieba.baidu.com", "zhidao.baidu.com", "csdn.net",
    "stackoverflow.com", "v2ex.com",
)

ROUND2_BATCH = "规格补采试点第二轮_20261213"
ROUND2_EXCEL = ROOT / "outputs" / "规格补采_修改映射表_试点第二轮_20261213.xlsx"
ROUND1_HITS = 40
ROUND1_TOTAL = 200

FONT = Font(name="Arial", size=10)
HEADER_FONT = Font(name="Arial", size=10, bold=True, color="FFFFFF")
HEADER_FILL = PatternFill("solid", fgColor="1F4E79")
TITLE_FONT = Font(name="Arial", size=14, bold=True)
NOTE_FONT = Font(name="Arial", size=9, italic=True, color="595959")
WRAP = Alignment(wrap_text=True, vertical="top")


def skip_model(manufacturer: str, model: str, series: str) -> bool:
    """7800R3 有人在另做，本试点不抽。"""
    blob = f"{manufacturer} {series} {model}"
    if "arista" not in blob.casefold() and "阿里斯塔" not in blob:
        return False
    upper = f"{series} {model}".upper()
    return "7800R3" in upper or bool(re.search(r"78(?:04|08|12|16)L?R3", upper))


def allocate(counts: dict[str, int], slots: int, cap: int) -> dict[str, int]:
    """按型号数比例分名额，单品牌不超过 cap，余数按尾数补给还有库存的品牌。"""
    brands = [brand for brand, count in counts.items() if count > 0]
    if not brands or slots <= 0:
        return {}
    total = sum(counts[brand] for brand in brands)
    raw = {brand: counts[brand] / total * slots for brand in brands}
    alloc = {brand: min(cap, counts[brand], int(raw[brand])) for brand in brands}
    remain = slots - sum(alloc.values())
    order = sorted(brands, key=lambda brand: (-(raw[brand] - int(raw[brand])), -counts[brand], brand))
    while remain > 0:
        moved = False
        for brand in order:
            if alloc[brand] < min(cap, counts[brand]):
                alloc[brand] += 1
                remain -= 1
                moved = True
                if remain == 0:
                    break
        if not moved:
            break
    return {brand: count for brand, count in alloc.items() if count}


def unmapped_query(db: Session, model, category: str, archived: bool):
    query = db.query(
        model.id, model.standard_id, model.manufacturer, model.series, model.model,
    ).outerjoin(DeviceSpecProduct, DeviceSpecProduct.id == model.spec_product_id)
    if archived:
        query = query.filter(model.is_archived.is_(False))
    return query.filter(or_(
        model.spec_product_id.is_(None),
        DeviceSpecProduct.collection_result.in_(PLACEHOLDERS),
    ))


def sample(db: Session) -> list[dict]:
    rng = random.Random(SEED)
    chosen: list[dict] = []
    for library, model, category, archived in LIBRARIES:
        rows = []
        for device_id, standard_id, manufacturer, series, name in unmapped_query(db, model, category, archived):
            if not manufacturer or not name or not standard_id:
                continue
            if skip_model(manufacturer, name, series or ""):
                continue
            rows.append({
                "id": device_id,
                "standard_id": standard_id,
                "manufacturer": manufacturer,
                "series": series or "",
                "model": name,
            })
        by_brand: dict[str, list[dict]] = defaultdict(list)
        for row in rows:
            by_brand[row["manufacturer"]].append(row)
        counts = {brand: len(items) for brand, items in by_brand.items()}
        for brand, slots in allocate(counts, QUOTA[library], CAP[library]).items():
            picks = by_brand[brand][:]
            rng.shuffle(picks)
            for row in picks[:slots]:
                item = {
                    "library": library,
                    "device_category": category,
                    **row,
                    "variants": generate_variants(row["manufacturer"], row["model"], row["series"]),
                    "queries": search_queries(row["manufacturer"], row["model"], row["series"]),
                    "domains": official_domains(row["manufacturer"]),
                }
                chosen.append(item)
    return chosen


def write_sample() -> list[dict]:
    db = SessionLocal()
    try:
        rows = sample(db)
    finally:
        db.close()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    SAMPLE_PATH.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    summary: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for row in rows:
        summary[row["library"]][row["manufacturer"]] += 1
    print(f"sample {len(rows)} -> {SAMPLE_PATH}")
    for library in QUOTA:
        brands = summary.get(library, {})
        print(f"  {library} {sum(brands.values())} 品牌 {len(brands)}")
    return rows


def normalize_label(value: str | None) -> str:
    key = (value or "").strip()
    return LABELS.get(key, LABELS.get(key.casefold(), PENDING if key else NOT_FOUND))


def confidence_is_low(value: str | None) -> bool:
    return (value or "").strip().casefold() in {"low", "低"}


def source_kind(item: dict) -> str:
    raw = (item.get("source_kind") or item.get("source_type") or "").strip()
    if raw in {"三方", "第三方", "third_party", "third-party"}:
        return "三方"
    return "官网"


def decide(item: dict) -> str:
    """采集结果再过一遍写法距离。官网低置信度改为待核；三方来源允许低置信度写入。"""
    label = normalize_label(item.get("disposition"))
    if label == DELETE:
        kept = confirm_delete(item.get("delete_proof"))
        if kept != DELETE:
            item["basis"] = ((item.get("basis") or "") + " 没有证明型号不存在的材料，改为仍未找到，不软删除。").strip()
        return kept
    if label in (NOT_FOUND, PENDING):
        return label
    third_party = source_kind(item) == "三方"
    if confidence_is_low(item.get("confidence")) and not third_party:
        item["basis"] = (item.get("basis") or "") + " 采集置信度为低，不写入。"
        return PENDING
    official = (item.get("official_model") or "").strip()
    library_model = item.get("model") or ""
    if label == EXACT:
        if official and not same_exact(library_model, official):
            return RENAME if spelling_close(library_model, official) else PENDING
        return EXACT
    if label == RENAME:
        if not official:
            return PENDING
        if same_exact(library_model, official):
            return EXACT
        return RENAME if spelling_close(library_model, official) else PENDING
    if label == SERIES:
        return SERIES
    return PENDING


def clean_fields(item: dict) -> list[dict]:
    fields = []
    for field in item.get("fields") or []:
        name = str(field.get("name") or field.get("field_name") or "").strip()
        value = str(field.get("value") or field.get("field_value") or "").strip()
        section = str(field.get("section") or "").strip()
        if not name or not value:
            continue
        fields.append({"section": section[:255], "name": name[:512], "value": value[:4000]})
        if len(fields) >= 30:
            break
    return fields


def url_host(url: str | None) -> str:
    return (urlparse(url or "").hostname or "").casefold()


def host_is_official(host: str, manufacturer: str | None) -> bool:
    """已登记品牌必须用官网域名；未登记品牌则要求域名里能看到厂商标记。"""
    if not host or host.startswith("community."):
        return False
    if any(marker in host for marker in BLOCKED_HOST_MARKERS):
        return False
    domains = official_domains(manufacturer)
    for domain in domains:
        root = domain.removeprefix("www.")
        if host == root or host.endswith("." + root):
            return True
    if domains:
        return False
    labels = host.split(".")
    for part in re.split(r"[/&]", manufacturer or ""):
        token = re.sub(r"[^a-z0-9]", "", part.casefold())
        if len(token) >= 4 and any(token in label for label in labels):
            return True
        if len(token) >= 3 and token in labels:
            return True
    return False


def host_is_forum(host: str) -> bool:
    if not host or host.startswith("community."):
        return True
    return any(marker in host for marker in FORUM_HOST_MARKERS)


def resolve_source(item: dict) -> tuple[str, str, str]:
    """返回页面、PDF 和来源类型。官网链接优先，三方不覆盖官网字段。"""
    page = (item.get("page_url") or "").strip()
    pdf = (item.get("pdf_url") or "").strip()
    manufacturer = item.get("manufacturer")
    official_page = page if host_is_official(url_host(page), manufacturer) else ""
    official_pdf = pdf if host_is_official(url_host(pdf), manufacturer) else ""
    if official_page or official_pdf:
        item["source_kind"] = "官网"
        item["page_url"] = official_page
        item["pdf_url"] = official_pdf
        if confidence_is_low(item.get("confidence")):
            item["confidence"] = "中"
        return official_page, official_pdf, "官网"
    if source_kind(item) != "三方":
        return "", "", "官网"
    if not (item.get("source_name") or "").strip():
        return "", "", "三方"
    if host_is_forum(url_host(page)) and host_is_forum(url_host(pdf)):
        return "", "", "三方"
    if page and host_is_forum(url_host(page)):
        page = ""
    if pdf and host_is_forum(url_host(pdf)):
        pdf = ""
    if not page and not pdf:
        return "", "", "三方"
    item["source_kind"] = "三方"
    item["page_url"] = page
    item["pdf_url"] = pdf
    item["confidence"] = "低"
    return page, pdf, "三方"


def fetch_url_text(url: str) -> str:
    completed = subprocess.run(
        ["curl", "-fsSL", "-A", BROWSER_UA, "-L", "--max-time", "45", url],
        capture_output=True,
    )
    if completed.returncode != 0 or not completed.stdout:
        return ""
    if completed.stdout[:5] == b"%PDF-":
        temp = OUT_DIR / "_verify.pdf"
        temp.write_bytes(completed.stdout)
        try:
            return pdf_to_text(temp)
        finally:
            temp.unlink(missing_ok=True)
    return completed.stdout.decode("utf-8", "ignore")


def verify_source(item: dict, pdf_cache: dict[str, str]) -> tuple[bool, str, str | None]:
    """正文里必须出现库内型号或官网型号，才允许写库。"""
    fields = clean_fields(item)
    if len(fields) < 1:
        return False, "没有可写入的规格字段", None
    official = (item.get("official_model") or "").strip()
    names = [item.get("model") or "", official]
    page_url, pdf_url, kind = resolve_source(item)
    if not page_url and not pdf_url:
        if kind == "三方":
            return False, "三方来源缺少来源名称、完整地址，或地址是论坛百科", None
        return False, "没有可用的官网或三方规格地址，未写入", None
    pdf_rel = None
    text = ""
    if pdf_url:
        try:
            if pdf_url not in pdf_cache:
                filename = safe_filename(pdf_url.split("?")[0].rstrip("/").split("/")[-1] or "datasheet.pdf")
                rel = pdf_relative_path(item["library"], item["manufacturer"], filename)
                dest = pdf_root() / rel
                if not dest.is_file():
                    download_pdf(pdf_url, dest)
                pdf_cache[pdf_url] = rel
            pdf_rel = pdf_cache[pdf_url]
            text = pdf_to_text(pdf_root() / pdf_rel)
        except (subprocess.CalledProcessError, ValueError, OSError) as exc:
            text = ""
            item["pdf_error"] = str(exc)[:300]
    browser_text = item.get("browser_text") or ""
    if browser_text and model_in_text(browser_text, *names):
        return True, "", pdf_rel
    if not model_in_text(text, *names) and page_url:
        text = fetch_url_text(page_url)
    if model_in_text(text, *names):
        return True, "", pdf_rel
    if needs_browser(page_url) and not pdf_rel:
        return False, "官网页面需要浏览器渲染，curl 未在正文中看到型号", None
    return False, "复核时页面或 PDF 正文里没有该型号", pdf_rel


def merge_alias(current: str | None, original: str, extra: str | None) -> str:
    parts: list[str] = []
    for piece in re.split(r"[;；]", f"{current or ''};{extra or ''};{original}"):
        text = piece.strip()
        if text and text not in parts:
            parts.append(text)
    return "; ".join(parts)


def archive_reason_text(item: dict) -> str:
    urls = "；".join(str(url) for url in (item.get("searched_urls") or []) if url)
    basis = (item.get("basis") or "").strip()
    text = f"型号不存在。{basis}"
    if urls:
        text += f" 查过：{urls}"
    return text[:4000]


def archive_one(db: Session, item: dict) -> str:
    """软删除错误型号。没有 is_archived 的表不改行，返回「否」。"""
    model = library_model(item["library"])
    if not hasattr(model, "is_archived"):
        return "否"
    device = db.query(model).filter(model.standard_id == item["standard_id"]).one()
    original = item.get("model") or ""
    alias = getattr(device, "alias", None) or ""
    if device.model != original and original not in alias:
        raise RuntimeError(f"{item['standard_id']} 型号已变化: {device.model}")
    device.is_archived = True
    device.archive_reason = archive_reason_text(item)
    return "是"


def library_model(library: str):
    for name, model, _category, _archived in LIBRARIES:
        if name == library:
            return model
    raise KeyError(library)


def ensure_alias_columns() -> None:
    from sqlalchemy import text

    tables = ("security_device", "facility_device", "storage_device", "software_device", "other_device")
    with engine.begin() as conn:
        for table in tables:
            conn.execute(text(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS alias TEXT"))


def apply_one(db: Session, item: dict, pdf_rel: str | None) -> None:
    model = library_model(item["library"])
    device = db.query(model).filter(model.standard_id == item["standard_id"]).one()
    if device.manufacturer != item["manufacturer"] or device.model != item["model"]:
        # 允许重复执行：型号已经改成官网写法时，原型号应在别名里
        alias_text = getattr(device, "alias", "") or ""
        if item["model"] not in alias_text and device.model != (item.get("official_model") or ""):
            raise RuntimeError(f"型号已变化: 库内 {device.model} / 样本 {item['model']}")
    label = item["disposition"]
    official = (item.get("official_model") or device.model).strip()
    if label == RENAME:
        taken = db.query(model).filter(
            model.manufacturer == device.manufacturer,
            model.model == official,
            model.id != device.id,
        ).first()
        if taken:
            raise RuntimeError(f"目标型号已被 {taken.standard_id} 占用")
        device.alias = merge_alias(getattr(device, "alias", None), item["model"], item.get("alias"))
        device.model = official
        item["new_model"] = official
        item["alias_written"] = device.alias
    else:
        item["new_model"] = device.model
        item["alias_written"] = getattr(device, "alias", "") or ""

    spec = db.get(DeviceSpecProduct, device.spec_product_id) if device.spec_product_id else None
    if spec and spec.collection_result not in PLACEHOLDERS and (spec.page_url or "") and (spec.field_count or 0) > 0:
        existing_third = (spec.channel_type or "") == "三方"
        incoming_official = (item.get("source_kind") or "") != "三方"
        if existing_third and incoming_official:
            item["upgraded_from_third"] = True
        elif (item.get("source_kind") or "") == "三方" and not existing_third:
            raise RuntimeError(f"已有官网规格页 {spec.id}，三方不覆盖")
        else:
            raise RuntimeError(f"已有规格页 {spec.id}，不覆盖")
    if spec is None:
        spec = DeviceSpecProduct(
            batch=BATCH,
            manufacturer=device.manufacturer,
            series=device.series,
            model=device.model,
            device_category=item.get("device_category") or item["library"],
            collection_result="已提取",
            field_count=0,
        )
        db.add(spec)
        db.flush()
    fields = clean_fields(item)
    db.query(DeviceSpecField).filter(DeviceSpecField.product_id == spec.id).delete(synchronize_session=False)
    for index, field in enumerate(fields):
        db.add(DeviceSpecField(
            product_id=spec.id,
            section=field["section"] or label,
            field_name=field["name"],
            field_value=field["value"],
            sort_order=index,
        ))
    spec.batch = item.get("batch") or BATCH
    spec.manufacturer = device.manufacturer
    spec.series = device.series
    spec.model = device.model
    spec.device_category = item.get("device_category") or item["library"]
    spec.collection_result = "已提取"
    spec.site = (item.get("site") or "")[:128]
    spec.page_url = item.get("page_url") or item.get("pdf_url")
    spec.collect_date = DATE
    if item.get("source_kind") == "三方":
        spec.channel_type = "三方"
        spec.site = (item.get("source_name") or item.get("site") or "")[:128]
        spec.channel_note = f"三方 {spec.site}"[:64]
        spec.remark = f"来源名称：{spec.site}。地址：{spec.page_url}。{(item.get('basis') or '')}"[:4000]
    else:
        spec.channel_type = "官网"
        spec.channel_note = label[:64]
        spec.remark = (item.get("basis") or "")[:4000]
    spec.pdf_filename = pdf_rel
    spec.field_count = len(fields)
    device.spec_product_id = spec.id
    device.spec_match_method = METHOD
    if hasattr(device, "source_url"):
        device.source_url = spec.page_url
    if pdf_rel and hasattr(device, "evidence_file"):
        device.evidence_file = pdf_rel[:250]
    item["pdf_filename"] = pdf_rel or ""
    item["field_count"] = len(fields)
    item["spec_product_id"] = spec.id


def dump_database() -> Path:
    dest_dir = ROOT / "backups"
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / f"device_inventory_ai_quote_test_before_spec_backfill_{datetime.now():%Y%m%d_%H%M%S}.dump"
    env = os.environ.copy()
    if engine.url.password:
        env["PGPASSWORD"] = engine.url.password
    subprocess.run(
        [
            "pg_dump", "-Fc",
            "-h", engine.url.host or "localhost",
            "-p", str(engine.url.port or 5432),
            "-U", engine.url.username or "device_inventory_user",
            "-d", engine.url.database or "device_inventory_ai_quote_test",
            "-f", str(dest),
        ],
        check=True,
        env=env,
    )
    print("backup", dest)
    return dest


def load_results(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = data.get("results") or data.get("items") or []
    return data


def miss_reason(item: dict) -> str:
    label = item.get("disposition")
    if label in HIT_DISPOSITIONS or label == DELETE:
        return ""
    basis = item.get("basis") or ""
    if label == NOT_FOUND:
        return "官网和三方库都没有该型号的规格"
    if any(token in basis for token in ("两款", "无法确定", "不能确定", "DL380p", "DL380e")):
        return "系列里有多款，不能确定是哪一款"
    if any(token in basis for token in ("渲染", "浏览器")):
        return "页面需要浏览器渲染，正文里没有看到型号"
    if any(token in basis for token in ("论坛", "百科", "三方来源缺少")):
        return "只有论坛百科或地址不完整"
    if any(token in basis for token in ("正文", "没有该型号", "对不上")):
        return "打开了页面但正文对不上这个型号"
    return "有相近页面，但不能确认是同一个产品"


def apply_results(path: Path, write: bool, *, merge_sample: bool = True, batch: str | None = None) -> list[dict]:
    rows = load_results(path)
    by_id = {row["standard_id"]: row for row in rows}
    if merge_sample and SAMPLE_PATH.is_file():
        for sample_row in json.loads(SAMPLE_PATH.read_text(encoding="utf-8")):
            item = by_id.get(sample_row["standard_id"])
            if item is None:
                item = {
                    **sample_row,
                    "disposition": NOT_FOUND,
                    "basis": "试点结果里没有这个型号。",
                    "searched_urls": sample_row.get("queries") or [],
                    "confidence": "low",
                }
                rows.append(item)
                by_id[item["standard_id"]] = item
            else:
                for key in ("library", "device_category", "manufacturer", "series", "model", "standard_id"):
                    item.setdefault(key, sample_row.get(key))
                    if key in sample_row and key != "model":
                        item[key] = sample_row[key]
                # 原型号以抽样时为准，避免结果文件把改名后的型号写回原型号
                item["model"] = sample_row["model"]
    if write:
        dump_database()
        ensure_alias_columns()
    pdf_cache: dict[str, str] = {}
    db = SessionLocal()
    try:
        for item in rows:
            item["disposition"] = decide(item)
            item["fields"] = clean_fields(item)
            item["written"] = False
            item.setdefault("new_model", "")
            item.setdefault("alias_written", "")
            item.setdefault("pdf_filename", "")
            item.setdefault("field_count", len(item["fields"]))
            if batch:
                item["batch"] = batch
            if item["disposition"] == DELETE and write:
                try:
                    with db.begin_nested():
                        item["archived"] = archive_one(db, item)
                except Exception as exc:
                    item["archived"] = "否"
                    item["basis"] = ((item.get("basis") or "") + f" 归档未执行：{exc}").strip()
            if item["disposition"] not in HIT_DISPOSITIONS:
                item["miss_reason"] = miss_reason(item)
                continue
            if not write:
                item["preview"] = True
                continue
            ok, reason, pdf_rel = verify_source(item, pdf_cache)
            if not ok:
                item["disposition"] = PENDING
                item["basis"] = ((item.get("basis") or "") + " " + reason).strip()
                continue
            try:
                with db.begin_nested():
                    apply_one(db, item, pdf_rel)
                item["written"] = True
            except Exception as exc:  # 单行失败留在待核，不中断其余型号
                item["disposition"] = PENDING
                item["basis"] = ((item.get("basis") or "") + f" 写库未执行：{exc}").strip()
                item["written"] = False
        for item in rows:
            item["miss_reason"] = miss_reason(item)
        if write:
            db.commit()
        else:
            db.rollback()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    applied_path = path.with_name(path.stem + ".applied.json")
    applied_path.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    counts: dict[str, int] = defaultdict(int)
    written = 0
    for item in rows:
        counts[item["disposition"]] += 1
        written += int(bool(item.get("written")))
    print("rows", len(rows), "written", written)
    for label in DISPOSITIONS:
        print(f"  {label} {counts[label]}")
    print("saved", applied_path)
    return rows


def _write_cell(cell, value, header=False):
    cell.value = value
    cell.font = HEADER_FONT if header else FONT
    cell.alignment = WRAP
    if header:
        cell.fill = HEADER_FILL


def _autosize(ws, widths: dict[int, int]) -> None:
    for index, width in widths.items():
        ws.column_dimensions[get_column_letter(index)].width = width
    ws.auto_filter.ref = ws.dimensions
    ws.freeze_panes = "A2"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.oddHeader.left.text = "规格补采试点"
    ws.oddFooter.right.text = "第 &P 页"


def write_excel(rows: list[dict], dest: Path = EXCEL_PATH) -> None:
    detail_headers = [
        "设备库", "standard_id", "品牌", "原型号", "处理方式", "新型号", "写入的别名",
        "规格来源链接", "PDF文件名", "补了多少个参数字段", "关键参数摘要", "判定依据", "置信度",
    ]
    wb = Workbook()
    summary = wb.active
    summary.title = "汇总"
    detail = wb.create_sheet("明细")
    params = wb.create_sheet("参数明细")
    deleted = wb.create_sheet("删除候选")

    for col, header in enumerate(detail_headers, 1):
        _write_cell(detail.cell(1, col), header, header=True)
    for row_index, item in enumerate(rows, 2):
        values = [
            item.get("library") or "",
            item.get("standard_id") or "",
            item.get("manufacturer") or "",
            item.get("model") or "",
            item.get("disposition") or "",
            item.get("new_model") or "",
            item.get("alias_written") or "",
            item.get("page_url") or item.get("pdf_url") or "",
            item.get("pdf_filename") or "",
            int(item.get("field_count") or len(item.get("fields") or [])),
            item.get("summary") or "",
            item.get("basis") or "",
            item.get("confidence") or "",
        ]
        for col, value in enumerate(values, 1):
            _write_cell(detail.cell(row_index, col), value)
    _autosize(detail, {1: 10, 2: 16, 3: 28, 4: 28, 5: 16, 6: 28, 7: 36, 8: 42, 9: 36, 10: 18, 11: 42, 12: 48, 13: 12})
    detail.auto_filter.ref = f"A1:M{max(2, len(rows) + 1)}"

    param_headers = ["设备库", "standard_id", "品牌", "原型号", "处理方式", "规格小节", "字段名", "字段值"]
    for col, header in enumerate(param_headers, 1):
        _write_cell(params.cell(1, col), header, header=True)
    param_row = 2
    for item in rows:
        for field in item.get("fields") or []:
            values = [
                item.get("library") or "", item.get("standard_id") or "", item.get("manufacturer") or "",
                item.get("model") or "", item.get("disposition") or "", field.get("section") or "",
                field.get("name") or "", field.get("value") or "",
            ]
            for col, value in enumerate(values, 1):
                _write_cell(params.cell(param_row, col), value)
            param_row += 1
    _autosize(params, {1: 10, 2: 16, 3: 28, 4: 28, 5: 16, 6: 24, 7: 28, 8: 64})
    params.auto_filter.ref = f"A1:H{max(2, param_row - 1)}"

    delete_headers = ["设备库", "standard_id", "品牌", "原型号", "查过的地址", "判断理由", "置信度", "已归档"]
    for col, header in enumerate(delete_headers, 1):
        _write_cell(deleted.cell(1, col), header, header=True)
    delete_row = 2
    for item in rows:
        if item.get("disposition") != DELETE:
            continue
        urls = item.get("searched_urls") or []
        values = [
            item.get("library") or "", item.get("standard_id") or "", item.get("manufacturer") or "",
            item.get("model") or "", "\n".join(str(url) for url in urls),
            item.get("basis") or "", item.get("confidence") or "",
            item.get("archived") or "",
        ]
        for col, value in enumerate(values, 1):
            _write_cell(deleted.cell(delete_row, col), value)
        delete_row += 1
    _autosize(deleted, {1: 10, 2: 16, 3: 28, 4: 28, 5: 64, 6: 64, 7: 12, 8: 12})
    deleted.auto_filter.ref = f"A1:H{max(2, delete_row - 1)}"

    summary["A1"] = "规格补采试点 · 修改映射核对"
    summary["A1"].font = TITLE_FONT
    summary["A2"] = (
        f"库 device_inventory_ai_quote_test。抽样 {DATE}，种子 {SEED}。"
        "命中 = 完全匹配 + 写法偏差改名 + 系列级参数。删除候选只有命名不符、官方清单明确没有或拼接错误才软删除。数量均由明细表计数。"
    )
    summary["A2"].font = NOTE_FONT
    summary.merge_cells("A2:J2")
    headers = ["设备库", EXACT, RENAME, SERIES, DELETE, NOT_FOUND, PENDING, "合计", "命中数", "命中率"]
    for col, header in enumerate(headers, 1):
        _write_cell(summary.cell(4, col), header, header=True)
    libraries = list(QUOTA)
    for offset, library in enumerate(libraries):
        row = 5 + offset
        _write_cell(summary.cell(row, 1), library)
        for col in range(2, 8):
            cell = summary.cell(row, col)
            cell.value = f"=COUNTIFS(明细!$A:$A,$A{row},明细!$E:$E,{get_column_letter(col)}$4)"
            cell.font = FONT
            cell.alignment = WRAP
        summary.cell(row, 8).value = f"=SUM(B{row}:G{row})"
        summary.cell(row, 9).value = f"=SUM(B{row}:D{row})"
        summary.cell(row, 10).value = f'=IF(H{row}=0,"",I{row}/H{row})'
        summary.cell(row, 10).number_format = "0.0%"
        for col in range(8, 11):
            summary.cell(row, col).font = FONT
    total_row = 5 + len(libraries)
    _write_cell(summary.cell(total_row, 1), "合计")
    for col in range(2, 10):
        letter = get_column_letter(col)
        summary.cell(total_row, col).value = f"={letter}5:{letter}{total_row - 1}"
        summary.cell(total_row, col).value = f"=SUM({letter}5:{letter}{total_row - 1})"
        summary.cell(total_row, col).font = Font(name="Arial", size=10, bold=True)
    summary.cell(total_row, 10).value = f'=IF(H{total_row}=0,"",I{total_row}/H{total_row})'
    summary.cell(total_row, 10).number_format = "0.0%"
    summary.cell(total_row, 10).font = Font(name="Arial", size=10, bold=True)

    brand_start = total_row + 2
    summary.cell(brand_start, 1).value = "按设备库和品牌"
    summary.cell(brand_start, 1).font = Font(name="Arial", size=12, bold=True)
    brand_header = brand_start + 1
    brand_headers = ["设备库", "品牌", EXACT, RENAME, SERIES, DELETE, NOT_FOUND, PENDING, "合计", "命中数", "命中率"]
    for col, header in enumerate(brand_headers, 1):
        _write_cell(summary.cell(brand_header, col), header, header=True)
    pairs = sorted({((item.get("library") or ""), (item.get("manufacturer") or "")) for item in rows})
    for offset, (library, brand) in enumerate(pairs):
        row = brand_header + 1 + offset
        _write_cell(summary.cell(row, 1), library)
        _write_cell(summary.cell(row, 2), brand)
        for col, label in enumerate((EXACT, RENAME, SERIES, DELETE, NOT_FOUND, PENDING), 3):
            cell = summary.cell(row, col)
            cell.value = (
                f'=COUNTIFS(明细!$A:$A,$A{row},明细!$C:$C,$B{row},明细!$E:$E,{get_column_letter(col)}${brand_header})'
            )
            cell.font = FONT
        summary.cell(row, 9).value = f"=SUM(C{row}:H{row})"
        summary.cell(row, 10).value = f"=SUM(C{row}:E{row})"
        summary.cell(row, 11).value = f'=IF(I{row}=0,"",J{row}/I{row})'
        summary.cell(row, 11).number_format = "0.0%"
        for col in range(9, 12):
            summary.cell(row, col).font = FONT
    summary.column_dimensions["A"].width = 14
    summary.column_dimensions["B"].width = 32
    for letter in "CDEFGHIJK":
        summary.column_dimensions[letter].width = 16
    summary.row_dimensions[2].height = 32
    summary.freeze_panes = "A5"
    summary.page_setup.orientation = "landscape"
    summary.page_setup.fitToPage = True
    summary.page_setup.fitToWidth = 1
    summary.page_setup.fitToHeight = 0
    summary.page_setup.paperSize = summary.PAPERSIZE_A4
    summary.oddFooter.right.text = "第 &P 页"
    summary.sheet_properties.pageSetUpPr.fitToPage = True

    dest.parent.mkdir(parents=True, exist_ok=True)
    wb.save(dest)
    print("excel", dest)


MISS_REASONS = (
    "官网和三方库都没有该型号的规格",
    "系列里有多款，不能确定是哪一款",
    "页面需要浏览器渲染，正文里没有看到型号",
    "只有论坛百科或地址不完整",
    "打开了页面但正文对不上这个型号",
    "有相近页面，但不能确认是同一个产品",
)


def write_excel_round2(rows: list[dict], dest: Path = ROUND2_EXCEL) -> None:
    """第二轮核对表。汇总用公式计第二轮命中率、两轮合计命中率和未命中原因。"""
    detail_headers = [
        "设备库", "standard_id", "品牌", "原型号", "处理方式", "新型号", "写入的别名",
        "规格来源链接", "PDF文件名", "补了多少个参数字段", "关键参数摘要", "判定依据", "置信度",
        "来源类型", "来源名称", "未命中原因",
    ]
    wb = Workbook()
    summary = wb.active
    summary.title = "汇总"
    detail = wb.create_sheet("明细")
    params = wb.create_sheet("参数明细")
    deleted = wb.create_sheet("删除候选")
    third = wb.create_sheet("三方来源")

    for col, header in enumerate(detail_headers, 1):
        _write_cell(detail.cell(1, col), header, header=True)
    for row_index, item in enumerate(rows, 2):
        values = [
            item.get("library") or "",
            item.get("standard_id") or "",
            item.get("manufacturer") or "",
            item.get("model") or "",
            item.get("disposition") or "",
            item.get("new_model") or "",
            item.get("alias_written") or "",
            item.get("page_url") or item.get("pdf_url") or "",
            item.get("pdf_filename") or "",
            int(item.get("field_count") or len(item.get("fields") or [])),
            item.get("summary") or "",
            item.get("basis") or "",
            item.get("confidence") or "",
            item.get("source_kind") or "",
            item.get("source_name") or "",
            item.get("miss_reason") or "",
        ]
        for col, value in enumerate(values, 1):
            _write_cell(detail.cell(row_index, col), value)
    last_detail = max(2, len(rows) + 1)
    _autosize(detail, {
        1: 10, 2: 16, 3: 28, 4: 28, 5: 16, 6: 28, 7: 36, 8: 42, 9: 36,
        10: 18, 11: 42, 12: 48, 13: 12, 14: 12, 15: 24, 16: 42,
    })
    detail.auto_filter.ref = f"A1:P{last_detail}"

    param_headers = ["设备库", "standard_id", "品牌", "原型号", "处理方式", "规格小节", "字段名", "字段值"]
    for col, header in enumerate(param_headers, 1):
        _write_cell(params.cell(1, col), header, header=True)
    param_row = 2
    for item in rows:
        for field in item.get("fields") or []:
            values = [
                item.get("library") or "", item.get("standard_id") or "", item.get("manufacturer") or "",
                item.get("model") or "", item.get("disposition") or "", field.get("section") or "",
                field.get("name") or "", field.get("value") or "",
            ]
            for col, value in enumerate(values, 1):
                _write_cell(params.cell(param_row, col), value)
            param_row += 1
    _autosize(params, {1: 10, 2: 16, 3: 28, 4: 28, 5: 16, 6: 24, 7: 28, 8: 64})
    params.auto_filter.ref = f"A1:H{max(2, param_row - 1)}"

    delete_headers = ["设备库", "standard_id", "品牌", "原型号", "查过的地址", "判断理由", "置信度", "已归档"]
    for col, header in enumerate(delete_headers, 1):
        _write_cell(deleted.cell(1, col), header, header=True)
    delete_row = 2
    for item in rows:
        if item.get("disposition") != DELETE:
            continue
        urls = item.get("searched_urls") or []
        values = [
            item.get("library") or "", item.get("standard_id") or "", item.get("manufacturer") or "",
            item.get("model") or "", "\n".join(str(url) for url in urls),
            item.get("basis") or "", item.get("confidence") or "",
            item.get("archived") or "",
        ]
        for col, value in enumerate(values, 1):
            _write_cell(deleted.cell(delete_row, col), value)
        delete_row += 1
    _autosize(deleted, {1: 10, 2: 16, 3: 28, 4: 28, 5: 64, 6: 64, 7: 12, 8: 12})
    deleted.auto_filter.ref = f"A1:H{max(2, delete_row - 1)}"

    third_headers = [
        "设备库", "standard_id", "品牌", "原型号", "新型号", "来源名称", "完整地址",
        "PDF文件名", "补了多少个参数字段", "关键参数摘要", "判定依据", "置信度",
    ]
    for col, header in enumerate(third_headers, 1):
        _write_cell(third.cell(1, col), header, header=True)
    third_row = 2
    for item in rows:
        if item.get("source_kind") != "三方" or not item.get("written"):
            continue
        values = [
            item.get("library") or "", item.get("standard_id") or "", item.get("manufacturer") or "",
            item.get("model") or "", item.get("new_model") or item.get("model") or "",
            item.get("source_name") or "", item.get("page_url") or item.get("pdf_url") or "",
            item.get("pdf_filename") or "", int(item.get("field_count") or 0),
            item.get("summary") or "", item.get("basis") or "", item.get("confidence") or "",
        ]
        for col, value in enumerate(values, 1):
            _write_cell(third.cell(third_row, col), value)
        third_row += 1
    _autosize(third, {1: 10, 2: 16, 3: 28, 4: 28, 5: 28, 6: 24, 7: 64, 8: 36, 9: 18, 10: 42, 11: 48, 12: 12})
    third.auto_filter.ref = f"A1:L{max(2, third_row - 1)}"

    summary["A1"] = "规格补采试点第二轮 · 修改映射核对"
    summary["A1"].font = TITLE_FONT
    summary["A2"] = (
        "第二轮只重跑第一轮未命中的型号。命中 = 完全匹配 + 写法偏差改名 + 系列级参数。"
        "三方来源置信度为低，不覆盖官网字段。删除候选只有三种证明才软删除，没找到不归档。数量由明细表和三方来源表计数。"
    )
    summary["A2"].font = NOTE_FONT
    summary.merge_cells("A2:J2")
    headers = ["设备库", EXACT, RENAME, SERIES, DELETE, NOT_FOUND, PENDING, "合计", "命中数", "命中率"]
    for col, header in enumerate(headers, 1):
        _write_cell(summary.cell(4, col), header, header=True)
    libraries = list(QUOTA)
    for offset, library in enumerate(libraries):
        row = 5 + offset
        _write_cell(summary.cell(row, 1), library)
        for col in range(2, 8):
            cell = summary.cell(row, col)
            cell.value = f"=COUNTIFS(明细!$A:$A,$A{row},明细!$E:$E,{get_column_letter(col)}$4)"
            cell.font = FONT
            cell.alignment = WRAP
        summary.cell(row, 8).value = f"=SUM(B{row}:G{row})"
        summary.cell(row, 9).value = f"=SUM(B{row}:D{row})"
        summary.cell(row, 10).value = f'=IF(H{row}=0,"",I{row}/H{row})'
        summary.cell(row, 10).number_format = "0.0%"
        for col in range(8, 11):
            summary.cell(row, col).font = FONT
    total_row = 5 + len(libraries)
    _write_cell(summary.cell(total_row, 1), "第二轮合计")
    for col in range(2, 10):
        letter = get_column_letter(col)
        summary.cell(total_row, col).value = f"=SUM({letter}5:{letter}{total_row - 1})"
        summary.cell(total_row, col).font = Font(name="Arial", size=10, bold=True)
    summary.cell(total_row, 10).value = f'=IF(H{total_row}=0,"",I{total_row}/H{total_row})'
    summary.cell(total_row, 10).number_format = "0.0%"
    summary.cell(total_row, 10).font = Font(name="Arial", size=10, bold=True)

    combined = total_row + 2
    summary.cell(combined, 1).value = "两轮合计"
    summary.cell(combined, 1).font = Font(name="Arial", size=12, bold=True)
    labels = (
        (combined + 1, "第一轮已写入命中", ROUND1_HITS),
        (combined + 2, "试点型号总数", ROUND1_TOTAL),
    )
    for row, label, value in labels:
        _write_cell(summary.cell(row, 1), label)
        cell = summary.cell(row, 2)
        cell.value = value
        cell.font = FONT
    _write_cell(summary.cell(combined + 3, 1), "第二轮命中")
    summary.cell(combined + 3, 2).value = f"=I{total_row}"
    summary.cell(combined + 3, 2).font = FONT
    _write_cell(summary.cell(combined + 4, 1), "两轮合计命中")
    summary.cell(combined + 4, 2).value = f"=B{combined + 1}+B{combined + 3}"
    summary.cell(combined + 4, 2).font = Font(name="Arial", size=10, bold=True)
    _write_cell(summary.cell(combined + 5, 1), "第二轮命中率")
    summary.cell(combined + 5, 2).value = f"=J{total_row}"
    summary.cell(combined + 5, 2).number_format = "0.0%"
    summary.cell(combined + 5, 2).font = FONT
    _write_cell(summary.cell(combined + 6, 1), "两轮合计命中率")
    summary.cell(combined + 6, 2).value = f'=IF(B{combined + 2}=0,"",B{combined + 4}/B{combined + 2})'
    summary.cell(combined + 6, 2).number_format = "0.0%"
    summary.cell(combined + 6, 2).font = Font(name="Arial", size=10, bold=True)
    _write_cell(summary.cell(combined + 7, 1), "三方来源写入")
    summary.cell(combined + 7, 2).value = '=COUNTA(三方来源!B:B)-1'
    summary.cell(combined + 7, 2).font = FONT
    _write_cell(summary.cell(combined + 8, 1), "三方占第二轮命中")
    summary.cell(combined + 8, 2).value = f'=IF(B{combined + 3}=0,"",B{combined + 7}/B{combined + 3})'
    summary.cell(combined + 8, 2).number_format = "0.0%"
    summary.cell(combined + 8, 2).font = FONT
    _write_cell(summary.cell(combined + 9, 1), "三方占两轮命中")
    summary.cell(combined + 9, 2).value = f'=IF(B{combined + 4}=0,"",B{combined + 7}/B{combined + 4})'
    summary.cell(combined + 9, 2).number_format = "0.0%"
    summary.cell(combined + 9, 2).font = FONT

    reason_title = combined + 11
    summary.cell(reason_title, 1).value = "仍未命中按原因"
    summary.cell(reason_title, 1).font = Font(name="Arial", size=12, bold=True)
    _write_cell(summary.cell(reason_title + 1, 1), "原因", header=True)
    _write_cell(summary.cell(reason_title + 1, 2), "数量", header=True)
    first_reason = reason_title + 2
    for offset, reason in enumerate(MISS_REASONS):
        row = first_reason + offset
        _write_cell(summary.cell(row, 1), reason)
        cell = summary.cell(row, 2)
        cell.value = f'=COUNTIF(明细!P:P,A{row})'
        cell.font = FONT
    other_row = first_reason + len(MISS_REASONS)
    _write_cell(summary.cell(other_row, 1), "其它未命中")
    summary.cell(other_row, 2).value = (
        f"=COUNTIF(明细!E:E,\"{NOT_FOUND}\")+COUNTIF(明细!E:E,\"{PENDING}\")"
        f"-SUM(B{first_reason}:B{other_row - 1})"
    )
    summary.cell(other_row, 2).font = FONT
    _write_cell(summary.cell(other_row + 1, 1), "未命中合计")
    summary.cell(other_row + 1, 2).value = (
        f"=COUNTIF(明细!E:E,\"{NOT_FOUND}\")+COUNTIF(明细!E:E,\"{PENDING}\")"
    )
    summary.cell(other_row + 1, 2).font = Font(name="Arial", size=10, bold=True)

    summary.column_dimensions["A"].width = 42
    summary.column_dimensions["B"].width = 18
    for letter in "CDEFGHIJ":
        summary.column_dimensions[letter].width = 16
    summary.row_dimensions[2].height = 32
    summary.freeze_panes = "A5"
    summary.page_setup.orientation = "landscape"
    summary.page_setup.fitToPage = True
    summary.page_setup.fitToWidth = 1
    summary.page_setup.fitToHeight = 0
    summary.page_setup.paperSize = summary.PAPERSIZE_A4
    summary.oddFooter.right.text = "第 &P 页"
    summary.sheet_properties.pageSetUpPr.fitToPage = True

    dest.parent.mkdir(parents=True, exist_ok=True)
    wb.save(dest)
    print("excel", dest)


def write_library_excel(rows: list[dict], dest: Path, library: str) -> None:
    """单个设备库的修改映射表。汇总数量用公式。"""
    detail_headers = [
        "设备库", "standard_id", "品牌", "原型号", "处理方式", "新型号", "写入的别名",
        "规格来源链接", "PDF文件名", "补了多少个参数字段", "关键参数摘要", "判定依据", "置信度",
        "来源类型", "来源名称", "未命中原因",
    ]
    wb = Workbook()
    summary = wb.active
    summary.title = "汇总"
    detail = wb.create_sheet("明细")
    params = wb.create_sheet("参数明细")
    deleted = wb.create_sheet("删除候选")
    third = wb.create_sheet("三方来源")
    for col, header in enumerate(detail_headers, 1):
        _write_cell(detail.cell(1, col), header, header=True)
    for row_index, item in enumerate(rows, 2):
        values = [
            item.get("library") or "", item.get("standard_id") or "", item.get("manufacturer") or "",
            item.get("model") or "", item.get("disposition") or "", item.get("new_model") or "",
            item.get("alias_written") or "", item.get("page_url") or item.get("pdf_url") or "",
            item.get("pdf_filename") or "", int(item.get("field_count") or len(item.get("fields") or [])),
            item.get("summary") or "", item.get("basis") or "", item.get("confidence") or "",
            item.get("source_kind") or "", item.get("source_name") or "", item.get("miss_reason") or "",
        ]
        for col, value in enumerate(values, 1):
            _write_cell(detail.cell(row_index, col), value)
    last_detail = max(2, len(rows) + 1)
    _autosize(detail, {1: 10, 2: 16, 3: 28, 4: 28, 5: 16, 6: 28, 7: 36, 8: 42, 9: 36, 10: 18, 11: 42, 12: 48, 13: 12, 14: 12, 15: 24, 16: 42})
    detail.auto_filter.ref = f"A1:P{last_detail}"

    param_headers = ["设备库", "standard_id", "品牌", "原型号", "处理方式", "规格小节", "字段名", "字段值"]
    for col, header in enumerate(param_headers, 1):
        _write_cell(params.cell(1, col), header, header=True)
    param_row = 2
    for item in rows:
        for field in item.get("fields") or []:
            values = [
                item.get("library") or "", item.get("standard_id") or "", item.get("manufacturer") or "",
                item.get("model") or "", item.get("disposition") or "", field.get("section") or "",
                field.get("name") or "", field.get("value") or "",
            ]
            for col, value in enumerate(values, 1):
                _write_cell(params.cell(param_row, col), value)
            param_row += 1
    _autosize(params, {1: 10, 2: 16, 3: 28, 4: 28, 5: 16, 6: 24, 7: 28, 8: 64})
    params.auto_filter.ref = f"A1:H{max(2, param_row - 1)}"

    delete_headers = ["设备库", "standard_id", "品牌", "原型号", "查过的地址", "判断理由", "证明类型", "置信度", "已归档"]
    for col, header in enumerate(delete_headers, 1):
        _write_cell(deleted.cell(1, col), header, header=True)
    delete_row = 2
    for item in rows:
        if item.get("disposition") != DELETE:
            continue
        urls = item.get("searched_urls") or []
        values = [
            item.get("library") or "", item.get("standard_id") or "", item.get("manufacturer") or "",
            item.get("model") or "", "\n".join(str(url) for url in urls), item.get("basis") or "",
            item.get("delete_proof") or "", item.get("confidence") or "", item.get("archived") or "",
        ]
        for col, value in enumerate(values, 1):
            _write_cell(deleted.cell(delete_row, col), value)
        delete_row += 1
    _autosize(deleted, {1: 10, 2: 16, 3: 28, 4: 28, 5: 64, 6: 64, 7: 18, 8: 12, 9: 12})
    deleted.auto_filter.ref = f"A1:I{max(2, delete_row - 1)}"

    third_headers = ["设备库", "standard_id", "品牌", "原型号", "新型号", "来源名称", "完整地址", "PDF文件名", "补了多少个参数字段", "关键参数摘要", "判定依据", "置信度"]
    for col, header in enumerate(third_headers, 1):
        _write_cell(third.cell(1, col), header, header=True)
    third_row = 2
    for item in rows:
        if item.get("source_kind") != "三方" or not item.get("written"):
            continue
        values = [
            item.get("library") or "", item.get("standard_id") or "", item.get("manufacturer") or "",
            item.get("model") or "", item.get("new_model") or item.get("model") or "",
            item.get("source_name") or "", item.get("page_url") or item.get("pdf_url") or "",
            item.get("pdf_filename") or "", int(item.get("field_count") or 0),
            item.get("summary") or "", item.get("basis") or "", item.get("confidence") or "",
        ]
        for col, value in enumerate(values, 1):
            _write_cell(third.cell(third_row, col), value)
        third_row += 1
    _autosize(third, {1: 10, 2: 16, 3: 28, 4: 28, 5: 28, 6: 24, 7: 64, 8: 36, 9: 18, 10: 42, 11: 48, 12: 12})
    third.auto_filter.ref = f"A1:L{max(2, third_row - 1)}"

    summary["A1"] = f"规格补采 · {library}"
    summary["A1"].font = TITLE_FONT
    summary["A2"] = "命中 = 完全匹配 + 写法偏差改名 + 系列级参数。查不到、停产、404 记仍未找到。删除候选只保留三种证明。数量由明细表计数。"
    summary["A2"].font = NOTE_FONT
    summary.merge_cells("A2:J2")
    headers = ["设备库", EXACT, RENAME, SERIES, DELETE, NOT_FOUND, PENDING, "合计", "命中数", "命中率"]
    for col, header in enumerate(headers, 1):
        _write_cell(summary.cell(4, col), header, header=True)
    _write_cell(summary.cell(5, 1), library)
    for col in range(2, 8):
        cell = summary.cell(5, col)
        cell.value = f"=COUNTIFS(明细!$A:$A,$A5,明细!$E:$E,{get_column_letter(col)}$4)"
        cell.font = FONT
    summary.cell(5, 8).value = "=SUM(B5:G5)"
    summary.cell(5, 9).value = "=SUM(B5:D5)"
    summary.cell(5, 10).value = '=IF(H5=0,"",I5/H5)'
    summary.cell(5, 10).number_format = "0.0%"
    for col in range(8, 11):
        summary.cell(5, col).font = FONT
    summary["A7"] = "三方来源写入"
    summary["A7"].font = FONT
    summary["B7"] = '=COUNTA(三方来源!B:B)-1'
    summary["B7"].font = FONT
    summary["A8"] = "三方占命中"
    summary["A8"].font = FONT
    summary["B8"] = '=IF(I5=0,"",B7/I5)'
    summary["B8"].number_format = "0.0%"
    summary["B8"].font = FONT
    summary["A10"] = "仍未命中按原因"
    summary["A10"].font = Font(name="Arial", size=12, bold=True)
    _write_cell(summary.cell(11, 1), "原因", header=True)
    _write_cell(summary.cell(11, 2), "数量", header=True)
    for offset, reason in enumerate(MISS_REASONS):
        row = 12 + offset
        _write_cell(summary.cell(row, 1), reason)
        cell = summary.cell(row, 2)
        cell.value = f"=COUNTIF(明细!P:P,A{row})"
        cell.font = FONT
    other_row = 12 + len(MISS_REASONS)
    _write_cell(summary.cell(other_row, 1), "其它未命中")
    summary.cell(other_row, 2).value = f'=COUNTIF(明细!E:E,"{NOT_FOUND}")+COUNTIF(明细!E:E,"{PENDING}")-SUM(B12:B{other_row - 1})'
    summary.cell(other_row, 2).font = FONT
    summary.column_dimensions["A"].width = 42
    summary.column_dimensions["B"].width = 18
    for letter in "CDEFGHIJ":
        summary.column_dimensions[letter].width = 16
    summary.freeze_panes = "A5"
    summary.page_setup.orientation = "landscape"
    summary.page_setup.fitToPage = True
    summary.page_setup.fitToWidth = 1
    summary.page_setup.fitToHeight = 0
    summary.page_setup.paperSize = summary.PAPERSIZE_A4
    summary.oddFooter.right.text = "第 &P 页"
    summary.sheet_properties.pageSetUpPr.fitToPage = True
    dest.parent.mkdir(parents=True, exist_ok=True)
    wb.save(dest)
    print("excel", dest)


def archive_deletes(path: Path) -> list[dict]:
    """把结果里的删除候选软删除，并重写核对表。"""
    rows = load_results(path)
    dump_database()
    db = SessionLocal()
    try:
        for item in rows:
            if item.get("disposition") != DELETE:
                continue
            with db.begin_nested():
                item["archived"] = archive_one(db, item)
            print(item.get("standard_id"), item.get("model"), item["archived"])
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    write_excel(rows)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("sample", "apply", "excel", "archive"))
    parser.add_argument("--results")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--round2", action="store_true")
    parser.add_argument("--batch-name")
    parser.add_argument("--excel-out")
    parser.add_argument("--library-name")
    args = parser.parse_args()
    if args.command == "sample":
        write_sample()
        return
    if not args.results:
        raise SystemExit("需要 --results")
    path = Path(args.results)
    if args.command == "archive":
        archive_deletes(path)
        return
    if args.command == "apply":
        batch_name = args.batch_name or (ROUND2_BATCH if args.round2 else None)
        rows = apply_results(
            path,
            args.apply,
            merge_sample=not args.round2 and not args.batch_name,
            batch=batch_name,
        )
        if args.excel_out and (args.apply or args.command == "apply"):
            if args.apply:
                write_library_excel(rows, Path(args.excel_out), args.library_name or "设备库")
        elif args.round2 and args.apply:
            write_excel_round2(rows)
        elif args.apply:
            write_excel(rows)
        return
    if args.round2:
        write_excel_round2(load_results(path))
        return
    write_excel(load_results(path))


if __name__ == "__main__":
    main()
