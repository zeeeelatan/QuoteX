# -*- coding: utf-8 -*-
"""Collect Lenovo host official spec tables into pilot/官网规格原文.xlsx.

Reads the 主机-联想 batch. Does not modify pricing workbooks.
"""
from __future__ import annotations

import html
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import openpyxl
from bs4 import BeautifulSoup
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统")
BATCH = ROOT / "pilot/官网规格采集批次.xlsx"
OUT = ROOT / "pilot/官网规格原文.xlsx"
GUIDES_PATH = Path("/tmp/lp-titles/guides.json")
TIPS_PATH = Path("/tmp/lp-titles/tips.json")
HTML_DIR = Path("/tmp/lp-html")
DATE = "2026-10-28"
PRESS_SITE = "Lenovo Press（全球官网）"
PSREF_SITE = "Lenovo PSREF（全球官网）"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"

COLUMNS = [
    "批次",
    "清单来源",
    "编号",
    "厂商",
    "设备系列",
    "设备型号",
    "采集结果",
    "站点",
    "页面地址",
    "采集日期",
    "规格小节",
    "官网字段名",
    "官网字段值",
]

PRESS_SECTIONS = [
    ("standard-specifications", "Standard specifications", True),
    ("physical-and-electrical-specifications", "Physical and electrical specifications", False),
    ("operating-environment", "Operating environment", False),
]

VER = re.compile(
    r"^(?:V\d+[A-Z0-9-]*|M\d+[A-Z]*|G\d+[A-Z0-9]*|X\d+|GEN(?:ERATION)?\s*\d+|DWC|WCT|XM|HD|BD|PLUS|[A-Z])\b",
    re.I,
)
PREFIX_WORDS = {
    "lenovo",
    "ibm",
    "eserver",
    "thinksystem",
    "thinkserver",
    "thinkstation",
    "thinkedge",
    "system",
    "flex",
    "bladecenter",
    "nextscale",
    "idataplex",
    "server",
    "servers",
    "compute",
    "node",
    "chassis",
    "enclosure",
    "rack",
    "the",
    "for",
    "x",
    "and",
}


def norm(s):
    s = html.unescape(s or "")
    s = s.replace("\xa0", " ").replace("\u200b", "")
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r" *\n *", "\n", s)
    return s.strip()


def subject_of(title):
    t = norm(title)
    t = re.sub(r"\s*>\s*Lenovo Press\s*$", "", t, flags=re.I)
    t = re.sub(r"\s*Product Guide.*$", "", t, flags=re.I)
    t = re.sub(r"\s*\(withdrawn product\)\s*$", "", t, flags=re.I)
    return t.strip()


def matches(text, model):
    text = norm(text)
    model = norm(model)
    if not model:
        return False
    pat = re.compile(re.escape(model), re.I)
    for m in pat.finditer(text):
        if m.start() > 0 and (text[m.start() - 1].isalnum() or text[m.start() - 1] in "-_/"):
            continue
        rest = text[m.end() :]
        if rest and (rest[0].isalnum() or rest[0] in "-_/"):
            continue
        r = rest.lstrip()
        if r.startswith("("):
            return True
        if VER.match(r):
            continue
        return True
    return False


def doc_num(url):
    m = re.search(r"/(?:lp|tips|redp)(\d+)", url)
    return int(m.group(1)) if m else 0


def gen_score(subj):
    s = subj.lower()
    score = 0
    vs = [int(x) for x in re.findall(r"\bv(\d+)\b", s)]
    if vs:
        score = max(score, 100 + max(vs))
    es = [int(x) for x in re.findall(r"\be-(\d{4})\b", s)]
    if es:
        score = max(score, 50 + max(es) // 100)
    gens = [int(x) for x in re.findall(r"gen\s*(\d+)", s)]
    if gens:
        score = max(score, 200 + max(gens))
    return score


def is_accessory(subj, model):
    low = subj.lower()
    idx = low.find(norm(model).lower())
    if idx < 0:
        return False
    return " for " in low[:idx]


def rank_key(url, subj):
    return (gen_score(subj), 1 if "/lp" in url else 0, doc_num(url))


def load_models():
    wb = openpyxl.load_workbook(BATCH, read_only=True, data_only=True)
    ws = wb["主机-联想"]
    rows = list(ws.iter_rows(values_only=True))
    wb.close()
    header = rows[0]
    models = []
    for r in rows[1:]:
        if not r or not r[0]:
            continue
        d = dict(zip(header, r))
        models.append(d)
    return models


def load_guides():
    guides = json.loads(GUIDES_PATH.read_text())
    tips = json.loads(TIPS_PATH.read_text())
    for url, title in tips.items():
        if "product guide" in (title or "").lower():
            guides[url] = title
    prepared = []
    for url, title in guides.items():
        subj = subject_of(title)
        prepared.append((url, subj))
    return prepared


def candidates_for(model, official, prepared):
    hits = []
    names = [model]
    if official and norm(official).lower() != norm(model).lower():
        names.append(official)
    for url, subj in prepared:
        if any(is_accessory(subj, name) for name in names):
            continue
        if any(matches(subj, name) for name in names):
            hits.append((rank_key(url, subj), url, subj))
            continue
        if norm(model).upper().endswith(" DWC"):
            base = norm(model)[:-4].strip()
            if re.search(r"water cool|WCT|DWC", subj, re.I) and matches(subj, base):
                hits.append((rank_key(url, subj), url, subj))
            elif re.search(r"water cool|WCT|DWC", subj, re.I) and re.search(r"\bm5\b", subj, re.I):
                hits.append((rank_key(url, subj), url, subj))
    hits.sort(key=lambda x: x[0], reverse=True)
    # unique urls, keep order
    seen = set()
    out = []
    for _, url, subj in hits:
        if url in seen:
            continue
        seen.add(url)
        out.append((url, subj))
    return out


def cell_text(td):
    for br in td.find_all("br"):
        br.replace_with("\n")
    raw = td.get_text("\n")
    lines = [" ".join(line.split()) for line in raw.splitlines()]
    lines = [ln for ln in lines if ln]
    return norm("\n".join(lines))


def table_rows(table):
    rows = []
    for tr in table.find_all("tr"):
        cells = tr.find_all(["th", "td"])
        if not cells:
            continue
        texts = [cell_text(c) for c in cells]
        if not any(texts):
            continue
        rows.append((texts, all(c.name == "th" for c in cells)))
    if not rows:
        return []
    header, header_is_th = rows[0]
    header_l = [h.lower() for h in header]
    is_header = header_is_th or header_l[:2] in (
        ["attribute", "specification"],
        ["components", "specification"],
        ["components", "specifications"],
        ["dimension", "description"],
        ["属性", "规格"],
        ["组件", "规格"],
    ) or (len(header) >= 2 and header_l[0] in {"attribute", "dimension", "power supply", "components", "属性", "组件"})
    data = rows[1:] if is_header else rows
    headers = header if is_header else None
    out = []
    for texts, _ in data:
        if len(texts) == 1:
            out.append((texts[0], ""))
            continue
        name = texts[0]
        if headers and len(headers) == len(texts) and len(texts) > 2:
            parts = []
            for h, v in zip(headers[1:], texts[1:]):
                if not v:
                    continue
                parts.append(f"{h}: {v}" if h else v)
            value = "\n".join(parts)
        else:
            value = "\n".join(t for t in texts[1:] if t)
        out.append((name, value))
    return out


def section_kind(sid):
    if sid in {"standard-specifications", "system-specifications"}:
        return "primary", True
    if sid.startswith("standard-specifications"):
        return "named", True
    if sid in {"physical-and-electrical-specifications", "physical-specifications"}:
        return "primary", False
    if sid == "operating-environment":
        return "primary", False
    return None, False


def heading_text(div, fallback):
    h = div.find(["h2", "h3"])
    if h:
        return norm(h.get_text(" ", strip=True))
    return fallback


def parse_press(html_bytes):
    soup = BeautifulSoup(html_bytes, "lxml")
    h1 = soup.find("h1")
    h1_text = norm(h1.get_text(" ", strip=True) if h1 else "")
    sections = []
    used = set()
    for div in soup.find_all("div", id=True):
        role, first_only = section_kind(div["id"])
        if role is None:
            continue
        heading = heading_text(div, div["id"].replace("-", " "))
        own_heading = div.find(["h2", "h3"])
        scoped = []
        for el in div.find_all(["h2", "h3", "table"]):
            if el.name in {"h2", "h3"} and el is not own_heading:
                break
            if el.name == "table":
                scoped.append(el)
        if first_only:
            scoped = scoped[:1]
        tables = scoped
        for i, table in enumerate(tables):
            used.add(id(table))
            rows = table_rows(table)
            if not rows:
                continue
            cap = table.find("caption")
            cap_text = norm(cap.get_text(" ", strip=True) if cap else "")
            label = cap_text or (heading if len(tables) == 1 else f"{heading} {i + 1}")
            blob = norm(" ".join([heading, cap_text, div["id"].replace("-", " ")]))
            sections.append({"section": label, "rows": rows, "role": role, "blob": blob})
    for table in soup.find_all("table"):
        if id(table) in used:
            continue
        cap = table.find("caption")
        if cap is None:
            continue
        label = norm(cap.get_text(" ", strip=True))
        low = label.lower()
        if not any(k in low for k in ("standard specification", "system specification", "关键规格", "标准规格")):
            continue
        if any(k in low for k in ("part number", "feature code", "processor specification")):
            continue
        rows = table_rows(table)
        if not rows:
            continue
        sections.append({"section": label, "rows": rows, "role": "caption", "blob": label})
    return h1_text, sections


PARTISH = re.compile(r"^(?:[0-9]{4}-|[0-9][A-Z][A-Z0-9]{5,})")


def pdf_table_rows(table):
    out = []
    for row in table or []:
        cells = [norm(c or "") for c in row if norm(c or "")]
        if len(cells) < 2:
            continue
        if cells[0].lower() in {"组件", "属性", "attribute", "components"} and cells[1].lower() in {
            "规格",
            "specification",
            "specifications",
        }:
            continue
        if PARTISH.match(cells[0]):
            continue
        out.append((cells[0], "\n".join(cells[1:])))
    return out


def extract_press_pdf(path):
    import pdfplumber

    spec_rows = []
    spec_title = "Standard specifications"
    other = []
    in_spec = False
    spec_pages_left = 0
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            text = page.extract_text() or ""
            lines = [norm(x) for x in text.splitlines() if norm(x)]
            head = " ".join(lines[:3])
            starts_spec = False
            for line in lines[:16]:
                low = line.lower()
                if low in {"standard specifications", "system specifications"} or any(
                    k in line for k in ("关键规格", "标准规格", "技术规格")
                ):
                    starts_spec = True
                    break
            if starts_spec and not spec_rows:
                in_spec = True
                spec_pages_left = 4
                for line in lines:
                    if any(k in line for k in ("关键规格", "标准规格", "技术规格", "Standard specifications", "System specifications")):
                        spec_title = line[:80]
                        break
            if in_spec:
                spec_pages_left -= 1
                if spec_pages_left < 0:
                    in_spec = False
            want_phys = any(k in head for k in ("物理规格", "Physical specifications", "Physical and electrical"))
            want_env = any(k in head for k in ("操作环境", "Operating environment"))
            if not (in_spec or want_phys or want_env):
                continue
            for table in page.extract_tables() or []:
                if not table or not table[0]:
                    continue
                joined = " ".join(norm(c or "") for c in table[0]).lower()
                names = [norm(row[0] or "") for row in table if row and norm(row[0] or "")]
                if names and sum(1 for n in names if PARTISH.match(n)) / len(names) > 0.4:
                    in_spec = False
                    continue
                if any(k in joined for k in ("特征代码", "选件号码", "part number", "feature code")):
                    in_spec = False
                    continue
                rows = pdf_table_rows(table)
                if not rows:
                    continue
                if want_phys:
                    other.append((lines[0][:80] if lines else "Physical specifications", rows))
                elif want_env:
                    other.append((lines[0][:80] if lines else "Operating environment", rows))
                elif in_spec:
                    spec_rows.extend(rows)
    sections = []
    if spec_rows:
        sections.append({"section": spec_title, "rows": spec_rows, "role": "primary", "blob": spec_title})
    for title, rows in other:
        sections.append({"section": title, "rows": rows, "role": "primary", "blob": title})
    return sections


def press_pdf_url(url):
    m = re.search(r"/(lp\d+)", url)
    if not m:
        return ""
    return f"https://lenovopress.lenovo.com/{m.group(1)}.pdf"


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def cache_path(url):
    slug = url.rstrip("/").split("/")[-1]
    slug = re.sub(r"[^A-Za-z0-9._-]", "_", slug)[:120]
    return HTML_DIR / f"{slug}.html"


def download_one(url):
    try:
        path = cache_path(url)
        if path.exists() and path.stat().st_size > 1000:
            data = path.read_bytes()
        else:
            data = fetch(url)
            path.write_bytes(data)
        h1, sections = parse_press(data)
        if not sections:
            pdf_url = press_pdf_url(url)
            if pdf_url:
                pdf_path = HTML_DIR / (pdf_url.rstrip("/").split("/")[-1])
                if not pdf_path.exists() or pdf_path.stat().st_size < 1000:
                    pdf_path.write_bytes(fetch(pdf_url))
                sections = extract_press_pdf(pdf_path)
        return url, h1, sections, ""
    except Exception as e:
        return url, "", [], type(e).__name__


def model_names(model, official):
    names = []
    for name in (model, official):
        if name and norm(name).lower() not in {norm(x).lower() for x in names}:
            names.append(name)
    for name in list(names):
        tokens = norm(name).split()
        while tokens and tokens[0].lower() in PREFIX_WORDS:
            tokens = tokens[1:]
        short = " ".join(tokens)
        if short and short.lower() not in {norm(x).lower() for x in names}:
            names.append(short)
    return names


def page_names_model(h1, model, official):
    if norm(model).upper().endswith(" DWC"):
        return bool(re.search(r"water|WCT|DWC", h1, re.I)) and bool(re.search(r"nx360|m5", h1, re.I))
    return any(matches(h1, name) for name in model_names(model, official))


def select_sections(h1, sections, model, official):
    names = model_names(model, official)
    page_ok = page_names_model(h1, model, official)
    chosen = []
    for section in sections:
        role = section.get("role") or "primary"
        blob = section.get("blob") or section.get("section") or ""
        if role == "primary" and page_ok:
            chosen.append(section)
        elif role == "named" and any(matches(blob, name) for name in names):
            chosen.append(section)
        elif role == "caption" and not page_ok and any(matches(blob, name) for name in names):
            chosen.append(section)
    return chosen


class Psref:
    def __init__(self):
        self.token = None

    def _headers(self):
        if not self.token:
            self.refresh()
        return {
            "User-Agent": UA,
            "Accept": "application/json",
            "Origin": "https://psref.lenovo.com",
            "Referer": "https://psref.lenovo.com/",
            "Authorization": "Bearer " + self.token,
        }

    def refresh(self):
        req = urllib.request.Request(
            "https://psref.lenovo.com/api/home/auth/issue",
            data=b"{}",
            headers={
                "User-Agent": UA,
                "Accept": "application/json",
                "Origin": "https://psref.lenovo.com",
                "Referer": "https://psref.lenovo.com/",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        body = json.loads(urllib.request.urlopen(req, timeout=30).read())
        self.token = body["access_token"]

    def get_json(self, url):
        req = urllib.request.Request(url, headers=self._headers())
        try:
            raw = urllib.request.urlopen(req, timeout=40).read()
        except urllib.error.HTTPError as e:
            if e.code == 401:
                self.refresh()
                req = urllib.request.Request(url, headers=self._headers())
                raw = urllib.request.urlopen(req, timeout=40).read()
            else:
                raise
        return json.loads(raw)

    def search(self, text):
        url = (
            "https://psref.lenovo.com/api/search/DefinitionFilterAndSearch/SearchShowAll"
            "?searchtext=" + urllib.parse.quote(text) + "&search_rule=3&keyword_highlighting=0"
        )
        obj = self.get_json(url)
        found = []
        data = obj.get("data") or {}
        for bucket in ("alive", "withdrawn"):
            for p in (data.get(bucket) or {}).get("product_array") or []:
                found.append(
                    {
                        "bucket": bucket,
                        "name": p.get("product_name") or "",
                        "key": p.get("product_key") or "",
                        "classification": p.get("classification") or "",
                    }
                )
        return found

    def specs(self, product_key):
        url = "https://psref.lenovo.com/api/product/Compare/LoadSpecData?ProductKey=" + urllib.parse.quote(product_key)
        return self.get_json(url)


def html_text(s):
    if not s:
        return ""
    soup = BeautifulSoup(str(s), "lxml")
    for br in soup.find_all("br"):
        br.replace_with("\n")
    lines = [" ".join(line.split()) for line in soup.get_text("\n").splitlines()]
    return norm("\n".join(ln for ln in lines if ln))


def leftover_ok(product_name, phrase):
    """True when product_name is phrase plus only brand/series words."""
    name = norm(product_name)
    phrase = norm(phrase)
    if not phrase or not matches(name, phrase):
        return False
    stripped = re.sub(re.escape(phrase), " ", name, count=1, flags=re.I)
    tokens = re.findall(r"[A-Za-z0-9]+", stripped)
    return all(t.lower() in PREFIX_WORDS for t in tokens)


def psref_exact(products, model, series, official):
    phrases = []
    for p in (model, official):
        if p and norm(p).lower() not in {norm(x).lower() for x in phrases}:
            phrases.append(p)
    if series and model:
        phrases.append(f"{series} {model}")
    hits = []
    for prod in products:
        if any(leftover_ok(prod["name"], phrase) for phrase in phrases):
            hits.append(prod)
    hits.sort(key=lambda p: 0 if p["bucket"] == "alive" else 1)
    # unique keys
    seen = set()
    out = []
    for p in hits:
        if p["key"] in seen:
            continue
        seen.add(p["key"])
        out.append(p)
    return out


def flatten_psref(payload):
    data = (payload or {}).get("data") or {}
    general = data.get("GeneralSpecData") or []
    if not general:
        return []
    raw = general[0].get("GeneralSpecJson") or ""
    if not raw:
        return []
    spec = json.loads(raw)
    sections = []
    for l1 in (spec.get("data") or {}).get("SpecData") or []:
        l1_name = html_text(l1.get("L1") or "")
        for l2 in l1.get("L2") or []:
            l2_name = html_text(l2.get("L2") or "")
            section = " / ".join(x for x in (l1_name, l2_name) if x)
            rows = []
            for feat in l2.get("Features") or []:
                fname = html_text(feat.get("FName") or "")
                if not fname:
                    continue
                groups = []
                for fv in feat.get("FVs") or []:
                    for fvg in fv.get("FVGs") or []:
                        items = []
                        for item in fvg.get("FVGItem") or []:
                            att = html_text(item.get("Att") or "")
                            val = html_text(item.get("AttV") or "")
                            if val:
                                items.append((att, val))
                        if items:
                            groups.append(items)
                if not groups:
                    continue
                simple = all(
                    len(g) == 1 and g[0][0].lower() in {"defaultdescription", "description", ""}
                    for g in groups
                )
                if simple:
                    value = "\n".join(g[0][1] for g in groups)
                    rows.append((fname, value))
                else:
                    for g in groups:
                        parts = []
                        for att, val in g:
                            if att.lower() in {"defaultdescription", "description", ""}:
                                parts.append(val)
                            else:
                                parts.append(f"{att}: {val}")
                        rows.append((fname, " | ".join(parts)))
            if rows:
                sections.append({"section": section or "Specifications", "rows": rows})
    return sections


def base_row(model, result, site, url, section, name, value):
    return {
        "批次": "主机-联想",
        "清单来源": model.get("清单来源") or "",
        "编号": model.get("编号") or "",
        "厂商": model.get("厂商") or "",
        "设备系列": model.get("设备系列") or "",
        "设备型号": model.get("设备型号") or "",
        "采集结果": result,
        "站点": site,
        "页面地址": url,
        "采集日期": DATE if result == "已提取" else "",
        "规格小节": section,
        "官网字段名": name,
        "官网字段值": value,
    }


def write_xlsx(rows):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "规格原文"
    header_font = Font(name="Arial", bold=True, size=10)
    cell_font = Font(name="Arial", size=10)
    fill = PatternFill("solid", fgColor="D9E1F2")
    wrap = Alignment(wrap_text=True, vertical="top")
    for col, name in enumerate(COLUMNS, 1):
        cell = ws.cell(1, col, name)
        cell.font = header_font
        cell.fill = fill
        cell.alignment = Alignment(vertical="center")
    for r_i, row in enumerate(rows, 2):
        for c_i, name in enumerate(COLUMNS, 1):
            cell = ws.cell(r_i, c_i, row.get(name, ""))
            cell.font = cell_font
            cell.alignment = wrap
    widths = {
        "批次": 14,
        "清单来源": 12,
        "编号": 14,
        "厂商": 12,
        "设备系列": 18,
        "设备型号": 28,
        "采集结果": 16,
        "站点": 28,
        "页面地址": 62,
        "采集日期": 14,
        "规格小节": 36,
        "官网字段名": 32,
        "官网字段值": 80,
    }
    for i, name in enumerate(COLUMNS, 1):
        ws.column_dimensions[get_column_letter(i)].width = widths[name]
    ws.auto_filter.ref = f"A1:{get_column_letter(len(COLUMNS))}{len(rows) + 1}"
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    wb.save(OUT)


def main():
    HTML_DIR.mkdir(parents=True, exist_ok=True)
    models = load_models()
    prepared = load_guides()
    print(f"models {len(models)} guides {len(prepared)}", flush=True)
    for m in models:
        m["_cands"] = candidates_for(m.get("设备型号") or "", m.get("官方全称") or "", prepared)

    # download unique first-choice, then fallbacks for rejects
    parsed = {}

    def ensure(urls):
        todo = [u for u in urls if u not in parsed]
        if not todo:
            return
        print(f"download {len(todo)}", flush=True)
        with ThreadPoolExecutor(max_workers=8) as ex:
            futs = [ex.submit(download_one, u) for u in todo]
            done = 0
            for fut in as_completed(futs):
                url, h1, sections, err = fut.result()
                parsed[url] = (h1, sections, err)
                if err:
                    print("  fetch fail", url.split("/")[-1][:60], err, flush=True)
                done += 1
                if done % 20 == 0 or done == len(todo):
                    print(f"  parsed {done}/{len(todo)}", flush=True)

    ensure([m["_cands"][0][0] for m in models if m["_cands"]])
    assigned = {}

    def take_press(m, urls):
        for url in urls:
            if url not in parsed:
                continue
            h1, sections, _err = parsed[url]
            picked = select_sections(h1, sections, m.get("设备型号") or "", m.get("官方全称") or "")
            if picked:
                assigned[m["编号"]] = ("press", url, picked, h1)
                return True
        return False

    for m in models:
        if take_press(m, [u for u, _ in m["_cands"]]):
            continue
        missing = [u for u, _ in m["_cands"] if u not in parsed]
        if missing:
            ensure(missing[:3])
            take_press(m, [u for u, _ in m["_cands"]])
    cand_urls = {m["编号"]: {u for u, _ in m["_cands"]} for m in models}
    for m in models:
        if m["编号"] in assigned:
            continue
        before = set(assigned)
        take_press(m, list(parsed))
        if m["编号"] in assigned and m["编号"] not in before:
            url = assigned[m["编号"]][1]
            if url not in cand_urls[m["编号"]]:
                print("section on shared page", m["设备型号"], "<-", url.split("/")[-1][:70], flush=True)

    print(f"press assigned {len(assigned)}", flush=True)

    psref = Psref()
    psref_queries_done = 0
    for m in models:
        if m["编号"] in assigned:
            continue
        series = m.get("设备系列") or ""
        model = m.get("设备型号") or ""
        official = m.get("官方全称") or ""
        queries = []
        for q in (official, f"{series} {model}".strip() if series else "", model):
            q = norm(q)
            if q and q not in queries:
                queries.append(q)
        found = []
        seen = set()
        for q in queries:
            try:
                hits = psref.search(q)
            except Exception as e:
                print("psref search fail", model, type(e).__name__, flush=True)
                hits = []
            psref_queries_done += 1
            for h in hits:
                if h["key"] and h["key"] not in seen:
                    seen.add(h["key"])
                    found.append(h)
        exact = psref_exact(found, model, series, official)
        if len(exact) != 1:
            if exact:
                print("psref ambiguous", model, [e["name"] for e in exact], flush=True)
            continue
        prod = exact[0]
        try:
            payload = psref.specs(prod["key"])
            sections = flatten_psref(payload)
        except Exception as e:
            print("psref spec fail", model, type(e).__name__, flush=True)
            continue
        if not sections:
            print("psref empty", model, prod["key"], flush=True)
            continue
        page = f"https://psref.lenovo.com/l/Product/{prod['key']}?tab=spec"
        assigned[m["编号"]] = ("psref", page, sections, prod["name"])
        print("psref", model, "->", prod["name"], sum(len(s["rows"]) for s in sections), flush=True)

    print("psref queries", psref_queries_done, "total assigned", len(assigned), flush=True)

    out_rows = []
    for m in models:
        hit = assigned.get(m["编号"])
        if not hit:
            out_rows.append(base_row(m, "无官方规格页", "", "", "", "", ""))
            continue
        kind, url, sections, _h1 = hit
        site = PRESS_SITE if kind == "press" else PSREF_SITE
        for section in sections:
            for name, value in section["rows"]:
                out_rows.append(base_row(m, "已提取", site, url, section["section"], name, value))

    write_xlsx(out_rows)
    got = {r["编号"] for r in out_rows if r["采集结果"] == "已提取"}
    missing = [m for m in models if m["编号"] not in got]
    print("rows", len(out_rows), "extracted models", len(got), "missing", len(missing), flush=True)
    print("missing list", flush=True)
    for m in missing:
        print(f"{m['编号']}\t{m.get('设备系列') or ''}\t{m['设备型号']}\t{m.get('核实状态')}", flush=True)


if __name__ == "__main__":
    main()
