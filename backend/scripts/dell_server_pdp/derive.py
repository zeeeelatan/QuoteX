"""从采到的配置页拆出 Dell PowerEdge 底座（机箱 + 主板）价。

底座 = 起价 − 默认数量件（内存、硬盘、电源线等，按页面单价 × 标配数量）
       − 默认 ProSupport（「NO WARRANTY UPGRADE」选项的差价）
       − 默认 CPU（颗数 × Dell CPU 推算价）

Dell 配置页只给 CPU 相对默认项的差价，不给默认 CPU 本身的价。Dell CPU 推算价：
页面上能对上库内官网价（英特尔 / AMD 建议价，美元）的 CPU，差价 ≈ b ×（官网价 − 默认 CPU 官网价），
过原点拟合斜率 b，默认 CPU 价 = b × 默认 CPU 官网价。对上的点少于 3 个或 b 不在 0.2~1.5 时，
退回直接扣库内官网价。两种扣法的结果都保留。
"""
from __future__ import annotations

import json
import re
import statistics
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

from dell_pdp import parse_html

ROOT = Path(__file__).resolve().parents[3] / "pilot" / "Dell服务器采价_20261211"   # 原始页面 html/json/截图，pilot/ 不入库
FX_USD = 6.6706          # Frankfurter 2026-12-11，与存储证据同一来源、同一天
VAT_CN = 1.13
DB = "device_inventory_ai_quote_test"

CPU_TOKEN = re.compile(r"\b(E-\d{4}[A-Z]*|\d{4}[A-Z]{0,3}\+?)(?=[\s,，]|$)")


def library_cpu_usd() -> Dict[str, float]:
    out = subprocess.run(
        ["psql", "-d", DB, "-At", "-F", "|", "-c",
         "select pn, price_formula from server_pricing_part where part_class='CPU' and price_formula like '%FX_USD%'"],
        check=True, capture_output=True, text=True).stdout
    m: Dict[str, float] = {}
    for line in out.splitlines():
        pn, f = line.split("|", 1)
        mm = re.search(r"ROUND\(([0-9.]+)\*FX_USD", f)
        if mm:
            m[pn.replace("CPU-", "").upper()] = float(mm.group(1))
    return m


def cpu_token(label: str) -> Optional[str]:
    lab = label.replace("®", " ").replace("™", " ")
    lab = re.sub(r"\b\d+(\.\d+)?G(Hz)?\b", " ", lab)
    m = CPU_TOKEN.search(lab)
    return m.group(1).upper() if m else None


def model_of(title: str) -> Optional[str]:
    m = re.search(r"PowerEdge\s+([A-Z]{1,2}\d{3,4}[A-Za-z]*\d?)", title or "")
    return m.group(1).upper() if m else None


def is_cpu_module(mod: str) -> bool:
    return mod in ("Processor", "处理器")


def is_addl_cpu_module(mod: str) -> bool:
    return mod in ("Additional Processor", "附加处理器", "额外处理器")


def is_service_module(mod: str) -> bool:
    return mod.startswith("Extended Services") or "延保服务" in mod


# 只扣模板单独计价的通用件：内存、硬盘。网卡、电源线等其他数量件留在底座里（模板底座本来就含这些）
GENERIC_QTY_MODULES = {"Memory", "内存", "Storage", "存储", "Hard Drives", "硬盘"}
NO_UPGRADE = re.compile(r"NO WARRANTY UPGRADE|未选保修升级", re.I)


def derive(page: Dict[str, Any], rcp: Dict[str, float]) -> Dict[str, Any]:
    opts = page["options"]
    start = page.get("starting_at") or page.get("data_price")
    res: Dict[str, Any] = {"model": model_of(page.get("title") or ""), "site": page.get("site"),
                           "order_code": page.get("order_code"), "url": page.get("url"), "start": start,
                           "problems": []}
    sel = [o for o in opts if o["selected"]]
    qty_all = [o for o in sel if o.get("unit_price") and (o.get("default_qty") or 0) > 0]
    qty_items = [o for o in qty_all if o["module"] in GENERIC_QTY_MODULES]
    res["qty_items"] = [(o["module"], o["label"], o["unit_price"], o["default_qty"]) for o in qty_items]
    res["qty_kept"] = [(o["module"], o["label"], o["unit_price"], o["default_qty"]) for o in qty_all if o not in qty_items]
    res["qty_sum"] = sum(o["unit_price"] * o["default_qty"] for o in qty_items)
    hw_qty_missing = [o for o in sel if o.get("has_qty") and not o.get("unit_price")
                      and o["module"] in ("Memory", "内存", "Storage", "存储")]
    if hw_qty_missing:
        res["problems"].append("默认内存/硬盘没有单价（中国站固定配置页），不能扣数量件")
    svc = [o for o in opts if is_service_module(o["module"]) and NO_UPGRADE.search(o["label"] or "") and o.get("delta") is not None]
    res["service_label"] = next((o["label"] for o in opts if is_service_module(o["module"]) and o["selected"]), None)
    if res["service_label"] and NO_UPGRADE.search(res["service_label"]):
        res["service"] = 0.0
    else:
        res["service"] = -svc[0]["delta"] if svc else None
    if res["service"] is None:
        res["problems"].append("没找到 NO WARRANTY UPGRADE 差价，默认维保未扣")
    cpus = [o for o in opts if is_cpu_module(o["module"])]
    dflt = next((o for o in cpus if o["selected"]), None)
    res["cpu_default"] = dflt["label"] if dflt else None
    tok = cpu_token(dflt["label"]) if dflt else None
    res["cpu_token"] = tok
    addl = next((o for o in opts if is_addl_cpu_module(o["module"]) and o["selected"]), None)
    n_cpu = 1
    if addl is not None and cpu_token(addl["label"] or ""):
        n_cpu = 2
    elif addl is None and any("2 CPU" in (o["label"] or "") or "2CPU" in (o["label"] or "") for o in sel if "散热" in o["module"] or "Thermal" in o["module"]):
        n_cpu = 2
    res["n_cpu"] = n_cpu
    pts = []
    r0 = rcp.get(tok) if tok else None
    if r0:
        for o in cpus:
            if o is dflt or o.get("delta") is None:
                continue
            t = cpu_token(o["label"])
            if t and t in rcp:
                pts.append((rcp[t] - r0, o["delta"], t))
    res["cpu_points"] = pts
    b = None
    xs = [p[0] for p in pts if abs(p[0]) > 1e-6]
    if len(xs) >= 3:
        b = sum(p[0] * p[1] for p in pts) / sum(p[0] ** 2 for p in pts)
    res["cpu_slope"] = b
    res["cpu_rcp_usd"] = r0
    if r0 and b is not None and 0.2 <= b <= 1.5:
        res["cpu_dell_usd"] = b * r0
        res["cpu_method"] = f"斜率法 b={b:.3f}（{len(pts)} 个对点）× 官网价 {r0:g}"
    elif r0:
        res["cpu_dell_usd"] = r0
        res["cpu_method"] = f"对点不足或斜率异常（b={b if b is None else round(b, 3)}），直接扣官网价 {r0:g}"
    else:
        res["cpu_dell_usd"] = None
        res["cpu_method"] = "默认 CPU 不在库内官网价表，未扣"
        res["problems"].append(f"默认 CPU {tok} 无官网价，底座未扣 CPU")
    ok = start is not None and res["service"] is not None and res["cpu_dell_usd"] is not None and not hw_qty_missing
    if ok:
        res["base"] = start - res["qty_sum"] - res["service"] - n_cpu * res["cpu_dell_usd"]
        res["base_rcp"] = start - res["qty_sum"] - res["service"] - n_cpu * (r0 or 0)
    else:
        res["base"] = res["base_rcp"] = None
    cur = "CNY" if (page.get("site") or "").startswith("zh") else "USD"
    res["currency"] = cur
    if res["base"] is not None:
        res["base_cny_ex_tax"] = res["base"] * FX_USD if cur == "USD" else res["base"] / VAT_CN
        res["base_rcp_cny_ex_tax"] = res["base_rcp"] * FX_USD if cur == "USD" else res["base_rcp"] / VAT_CN
    included = [o["label"] for o in sel if o["module"] in (
        "Chassis Configuration", "机箱配置", "RAID/Internal Storage Controllers", "RAID/内置存储控制器",
        "Power Supply", "电源", "OCP 3.0 Network Adapters", "OCP 3.0 网络适配器", "Rack Rails", "机架导轨",
        "Embedded Systems Management", "嵌入式系统管理", "Bezel", "挡板", "Fans", "风扇", "Motherboard", "主板",
        "Boot Optimized Storage Cards", "Boot 优化存储卡", "Additional Network Cards", "附加网络卡")]
    res["base_includes"] = included
    return res


def load_pages() -> List[Dict[str, Any]]:
    pages = []
    for f in sorted((ROOT / "html").glob("*.html")):
        site = f.stem.split("_")[0]
        j = ROOT / "json" / f"{f.stem}.json"
        meta = json.loads(j.read_text()) if j.exists() else {}
        page = parse_html(f.read_text(), meta.get("url", ""), site)
        page["http_status"] = meta.get("http_status")
        page["request"] = meta.get("request")
        page["file"] = f.name
        pages.append(page)
    return pages


if __name__ == "__main__":
    rcp = library_cpu_usd()
    for p in load_pages():
        d = derive(p, rcp)
        print(d["site"], d["model"], d["order_code"], d["start"], "| qty", round(d["qty_sum"], 2), "| svc", d["service"],
              "| cpu", d["cpu_token"], d["n_cpu"], d.get("cpu_dell_usd"), d["cpu_method"], "| base", d["base"] and round(d["base"], 2),
              "| base_rcp", d["base_rcp"] and round(d["base_rcp"], 2), "|", "；".join(d["problems"]))
