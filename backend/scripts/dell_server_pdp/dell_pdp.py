"""Dell 官网 PowerEdge 配置页采集：打开页面、存 HTML、解析起价与各选项组价格。

用法：
  python3 dell_pdp.py fetch <site> <slug或完整URL> [...]   # site = en-us / zh-cn
  python3 dell_pdp.py parse <html文件> [...]

Dell 对 curl 和无界面浏览器返回 403，这里用本机 Google Chrome（有界面）加载。
每个页面写 html/<site>_<orderCode>.html 与 json/<site>_<orderCode>.json，截图写 screenshots/。
"""
from __future__ import annotations

import asyncio
import html as htmllib
import json
import re
import sys
from datetime import date
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[3] / "pilot" / "Dell服务器采价_20261211"   # 原始页面 html/json/截图，pilot/ 不入库
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
PRICE_RE = re.compile(r"([+-])?\s*([$¥€£])\s*([0-9][0-9,]*(?:\.[0-9]+)?)")


def _num(text: str):
    m = PRICE_RE.search(text or "")
    if not m:
        return None
    v = float(m.group(3).replace(",", ""))
    return -v if m.group(1) == "-" else v


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", htmllib.unescape(s or "")).strip()


def parse_html(text: str, url: str = "", site: str = "") -> dict:
    soup = BeautifulSoup(text, "lxml")
    out: dict = {"url": url, "site": site, "collected_at": date.today().isoformat(),
                 "title": _clean(soup.title.get_text()) if soup.title else None}
    m = re.search(r"orderCode&quot;:&quot;([A-Za-z0-9_\-]+)&quot;", text) or \
        re.search(r'"orderCode"\s*:\s*"([A-Za-z0-9_\-]+)"', text)
    out["order_code"] = m.group(1) if m else None
    m = re.search(r'data-price-with-out-tax="([0-9.]+)"', text)
    out["price_without_tax_attr"] = float(m.group(1)) if m else None
    m = re.search(r'data-price="([0-9.]+)"', text)
    out["data_price"] = float(m.group(1)) if m else None
    flat = _clean(re.sub(r"<[^>]+>", " ", re.sub(r"<script.*?</script>|<style.*?</style>", "", text, flags=re.S)))
    for key, pat in (("starting_at", r"(?:Starting at|最低仅|起价)\s*([$¥]\s*[0-9,]+(?:\.[0-9]+)?)"),
                     ("estimated_value", r"Estimated Value\s*([$¥]\s*[0-9,]+(?:\.[0-9]+)?)"),
                     ("total_savings", r"Total Savings\s*-?\s*([$¥]\s*[0-9,]+(?:\.[0-9]+)?)")):
        mm = re.search(pat, flat)
        out[key] = _num(mm.group(1)) if mm else None
    out["currency"] = "CNY" if site.startswith("zh") or "¥" in (flat[:0] or "") else "USD"
    out["no_longer_available_page"] = "no longer available" in flat.lower()[:20000]
    m = re.search(r'"skus":"([^"]+)"', text)
    out["default_skus"] = m.group(1).split(",") if m else []
    m = re.search(r"shippableItems&quot;:\[\[(.*?)\]", text)
    out["shippable_items"] = re.findall(r"&quot;([0-9A-Z]{3}-[0-9A-Z]{4})&quot;", m.group(1)) if m else []
    stock = re.search(r'"(?:stockStatus|inventoryStatus)"\s*:\s*"([^"]+)"', text)
    out["stock"] = stock.group(1) if stock else None

    options = []
    for mod in soup.select("div.cf-module-wrap"):
        mt = mod.select_one(".cf-module-title")
        module = _clean(mt.get_text(" ")) if mt else ""
        module = re.sub(r"\s*\*$", "", module)
        group = None
        for el in mod.select("h5.cf-option-group-title, div.cf-opt-wrap"):
            if el.name == "h5":
                group = _clean(el.get_text(" "))
                continue
            inp = el.select_one("input.cfConfigInput")
            if inp is None:
                ro = el.select_one(".cf-read-only-wrap")
                if ro is not None:
                    lab = ro.find("div")
                    options.append({
                        "module": module, "group": group, "input": "readonly", "has_qty": False,
                        "cf_id": None, "name": None, "label": _clean(lab.get_text(" ")) if lab else _clean(ro.get_text(" ")),
                        "selected": True, "price_text": _clean(ro.get_text(" "))[-40:], "delta": None,
                        "unit_price": None, "default_qty": None, "max_qty": None,
                        "no_longer_available": False, "included": True,
                    })
                continue
            label = _clean(inp.get("aria-label") or "")
            lab = el.select_one(".cf-opt-title label")
            if lab is not None:
                label = _clean(lab.get_text(" ")) or label
            price_el = el.select_one(".cf-opt-price")
            ptxt = _clean(price_el.get_text(" ")) if price_el else ""
            body = _clean(el.get_text(" "))
            qty_in = el.select_one("input.cf-s-input")
            unit = None
            mm = re.search(r"([$¥]\s*[0-9,]+(?:\.[0-9]+)?)\s*/ea", body)
            if mm:
                unit = _num(mm.group(1))
            checked = inp.has_attr("checked") or "Selected" in ptxt or "已选" in ptxt
            delta = None
            if "/ea" not in ptxt:
                delta = _num(ptxt)
            options.append({
                "module": module, "group": group, "input": inp.get("type"),
                "has_qty": inp.get("cf-has-quantity") == "true", "cf_id": inp.get("cf-id"),
                "name": inp.get("name"), "label": label, "selected": bool(checked),
                "price_text": ptxt.replace("Dell Price", "").replace("价格", "").strip(),
                "delta": delta, "unit_price": unit,
                "default_qty": float(qty_in.get("value")) if (qty_in is not None and checked) else (0.0 if inp.get("cf-has-quantity") == "true" else None),
                "max_qty": float(qty_in.get("data-cf-max")) if qty_in is not None and qty_in.get("data-cf-max") else None,
                "no_longer_available": "No longer available" in body or "不再提供" in body,
                "included": "Included in Price" in ptxt or "包括在价格内" in ptxt,
            })
    out["options"] = options
    return out


async def fetch(site: str, targets: list[str]) -> None:
    from playwright.async_api import async_playwright

    (ROOT / "html").mkdir(exist_ok=True)
    (ROOT / "json").mkdir(exist_ok=True)
    (ROOT / "screenshots").mkdir(exist_ok=True)
    async with async_playwright() as p:
        b = await p.chromium.launch(headless=False, channel="chrome",
                                    args=["--disable-blink-features=AutomationControlled"])
        ctx = await b.new_context(locale="zh-CN" if site.startswith("zh") else "en-US", user_agent=UA,
                                  viewport={"width": 1400, "height": 1000})
        page = await ctx.new_page()
        for t in targets:
            url = t if t.startswith("http") else f"https://www.dell.com/{site}/shop/cty/pdp/spd/{t}"
            try:
                r = await page.goto(url, timeout=90000, wait_until="domcontentloaded")
                await page.wait_for_timeout(7000)
                text = await page.content()
                data = parse_html(text, page.url, site)
                data["http_status"] = r.status if r else None
                data["request"] = url
                code = data.get("order_code") or re.sub(r"[^A-Za-z0-9]+", "_", t)[-40:]
                stem = f"{site}_{code}"
                (ROOT / "html" / f"{stem}.html").write_text(text)
                (ROOT / "json" / f"{stem}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1))
                try:
                    await page.screenshot(path=str(ROOT / "screenshots" / f"{stem}.png"))
                except Exception:
                    pass
                sel = [o for o in data["options"] if o["selected"]]
                print(json.dumps({"request": url, "final_url": page.url, "status": data["http_status"],
                                  "title": data["title"], "order_code": data["order_code"],
                                  "starting_at": data["starting_at"], "data_price": data["data_price"],
                                  "options": len(data["options"]), "selected": len(sel),
                                  "json": str(ROOT / "json" / f"{stem}.json")}, ensure_ascii=False))
            except Exception as exc:  # noqa: BLE001
                print(json.dumps({"request": url, "error": str(exc)[:300]}, ensure_ascii=False))
        await b.close()


def main() -> None:
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)
    cmd = sys.argv[1]
    if cmd == "fetch":
        asyncio.run(fetch(sys.argv[2], sys.argv[3:]))
    elif cmd == "parse":
        for f in sys.argv[2:]:
            site = Path(f).stem.split("_")[0]
            print(json.dumps(parse_html(Path(f).read_text(), "", site), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
