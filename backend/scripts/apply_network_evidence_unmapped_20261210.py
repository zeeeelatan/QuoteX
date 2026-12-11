"""把「网络设备数据采集_证据与附件」里写明到具体型号的规格，补到尚未映射规格的网络设备上。

只采纳该型号自己的表格单元格或与型号写在同一句里的数字。
扩展卡槽、电源模块槽、风扇槽、主控槽、网板槽不写入 expansion_slots。
电源描述避开「双 / 冗余 / 1+1」，避免定价引擎误加冗余电源。
毫米高度不换算成 U；只有原文写出 RU 或 U 才写 rack_units。
两组容量、两组功耗不取单一数值。
"""
from __future__ import annotations

import json
import re
import shutil
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.database import SessionLocal  # noqa: E402
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct  # noqa: E402
from app.models.network_pricing import NetworkDevice  # noqa: E402
from app.network_pricing.engine import load_network_context  # noqa: E402

EVIDENCE = ROOT / "pilot/网络设备数据采集_证据与附件/evidence"
BATCH = "网络证据补录_20261210"
SECTION = "再次采集证据"
TRIGGERS = ("双", "冗余", "redundant", "dual", "1+1")
SKIP_TABLE = re.compile(r"单板|风扇框|风扇模块|电源模块重量|可插拔部件|指示灯|光模块|电缆|线缆|接口模块|安装附件|安装方式|订购")
CHASSIS_SLOT = re.compile(r"业务板槽|业务槽位|业务槽|线卡插槽|线卡槽")
NOT_CHASSIS_SLOT = re.compile(r"扩展卡|扩展槽|主控|网板|交换网|风扇|电源|管理")
VENDOR_PREFIX = (
    ("H3C", "新华三/H3C"),
    ("RUIJIE", "锐捷/RuiJie"),
    ("RG-", "锐捷/RuiJie"),
    ("JUNIPER", "瞻博网络/Juniper"),
    ("CISCO", "思科/Cisco"),
    ("ARISTA", "阿里斯塔/Arista"),
    ("ARUBA", "安移通/ARUBA"),
    ("HPE", "惠普&慧与/HP&HPE"),
    ("DELL", "戴尔&易安信/DELL&EMC"),
    ("FORCE10", "戴尔&易安信/DELL&EMC"),
    ("F5", "F5/F5"),
    ("EXTREME", "极进网络/Extreme"),
    ("INSPUR", "浪潮/Inspur"),
    ("MAIPU", "迈普/MAIPU"),
    ("ZTE", "中兴/ZTE"),
    ("ZXR10", "中兴/ZTE"),
    ("A10", "A10/A10"),
    ("THUNDER", "A10/A10"),
    ("ARRAY", "华耀/Array"),
    ("APV", "华耀/Array"),
    ("SANGFOR", "深信服/SANGFOR"),
    ("NVIDIA", "英伟达/NVIDIA"),
    ("UNIS", "紫光/UNIS"),
    ("AVAYA", "亚美亚/Avaya"),
    ("HILLSTONE", "山石网科/Hillstone"),
    ("BDCOM", "博达/BDCOM"),
    ("ZYXEL", "合勤/ZyXEL"),
    ("DLINK", "友讯/D-Link"),
    ("D-LINK", "友讯/D-Link"),
    ("NETGEAR", "网件/NETGEAR"),
    ("MOXA", "摩莎/Moxa"),
    ("LENOVO", "联想/Lenovo"),
    ("IBM", "国际商业机器/IBM"),
    ("EDGECORE", "Edgecore/Edgecore"),
    ("ALLIED", "安奈特/Allied Telesis"),
    ("MERAKI", "思科/Cisco"),
)


def norm(text: str) -> str:
    # 保留中文，避免「CR19000-16单机」和「CR19000-16集群」被收成同一个键
    return re.sub(r"[^A-Z0-9\u4e00-\u9fff]", "", (text or "").upper())


def clean(text: str) -> str:
    return " ".join((text or "").replace("\xa0", " ").split())


def looks_like_model(token: str) -> bool:
    token = token.strip("()（）[]")
    return bool(token) and 3 < len(token) <= 48 and re.search(r"[A-Za-z]", token) and re.search(r"\d", token)


def split_tokens(cell: str) -> list[str]:
    cell = clean(cell)
    parts = [p.strip("()（）") for p in re.split(r"[\s/、,，;；|]+", cell) if p.strip()]
    if len(parts) > 1 and all(looks_like_model(p) for p in parts):
        return parts
    return [cell] if cell else []


def single_int(text: str, pattern: str) -> int | None:
    found = re.findall(pattern, text or "", flags=re.I)
    uniq = []
    for item in found:
        if item not in uniq:
            uniq.append(item)
    if len(uniq) != 1:
        return None
    return int(float(uniq[0]))


def first_count(text: str) -> int | None:
    return single_int(text, r"(\d+)\s*个")


def page_url(soup: BeautifulSoup) -> str:
    for attrs in (
        {"rel": "canonical"},
        {"name": "Document"},
        {"property": "og:url"},
    ):
        tag = soup.find("link", attrs) or soup.find("meta", attrs)
        if not tag:
            continue
        url = tag.get("href") or tag.get("content") or ""
        if url.startswith("http"):
            return url.split()[0]
    return ""


def table_grid(table) -> list[list[str]]:
    grid: dict[tuple[int, int], str] = {}
    occupied: set[tuple[int, int]] = set()
    for r_i, tr in enumerate(table.find_all("tr")):
        c_i = 0
        cells = tr.find_all(["td", "th"], recursive=False) or tr.find_all(["td", "th"])
        for cell in cells:
            while (r_i, c_i) in occupied:
                c_i += 1
            text = clean(cell.get_text(" ", strip=True))
            colspan = int(cell.get("colspan") or 1) if str(cell.get("colspan") or "1").isdigit() else 1
            rowspan = int(cell.get("rowspan") or 1) if str(cell.get("rowspan") or "1").isdigit() else 1
            for dr in range(max(rowspan, 1)):
                for dc in range(max(colspan, 1)):
                    occupied.add((r_i + dr, c_i + dc))
                    grid[(r_i + dr, c_i + dc)] = text
            c_i += max(colspan, 1)
    if not grid:
        return []
    n_rows = max(r for r, _ in grid) + 1
    n_cols = max(c for _, c in grid) + 1
    return [[grid.get((r, c), "") for c in range(n_cols)] for r in range(n_rows)]


def table_desc(table) -> str:
    prev = table.find_previous(["p", "h1", "h2", "h3", "h4"])
    return clean(prev.get_text(" ", strip=True))[:180] if prev else ""


class Catalog:
    def __init__(self, devices: list[NetworkDevice]):
        self.by_id = {d.standard_id: d for d in devices}
        self.index: dict[tuple[str, str], list[NetworkDevice]] = defaultdict(list)
        known = {(d.manufacturer, norm(d.model)) for d in devices}
        for device in devices:
            if device.spec_product_id is not None:
                continue
            if device.verify_status not in (None, "", "模型初算"):
                continue
            keys = {norm(device.model)}
            raw = norm(device.model)
            if raw.startswith("RG") and len(raw) > 6:
                keys.add(raw[2:])
            for key in keys:
                if key.startswith("RG") is False and (device.manufacturer, "RG" + key) in known:
                    continue
                self.index[(device.manufacturer, key)].append(device)
        self.ambiguous = {key for key, rows in self.index.items() if len({r.id for r in rows}) > 1}

    def lookup(self, token: str, manufacturer: str | None) -> list[NetworkDevice]:
        if not manufacturer or not looks_like_model(token):
            return []
        key = (manufacturer, norm(token))
        if key in self.ambiguous:
            return []
        rows = self.index.get(key) or []
        # 同一型号只留一台在库的未映射记录
        uniq = []
        seen = set()
        for row in rows:
            if row.id in seen:
                continue
            seen.add(row.id)
            uniq.append(row)
        return uniq if len(uniq) == 1 else []


def file_manufacturer(path: Path, catalog: Catalog) -> str | None:
    ids = re.findall(r"NET-\d{5}", path.name)
    for sid in ids:
        device = catalog.by_id.get(sid)
        if device:
            return device.manufacturer
    upper = path.name.upper()
    for prefix, manufacturer in VENDOR_PREFIX:
        if prefix in upper:
            if any(mfr == manufacturer for mfr, _ in catalog.index):
                return manufacturer
    return None


def header_height(grid: list[list[str]], catalog: Catalog, manufacturer: str) -> int:
    height = 0
    for row in grid[:3]:
        head = clean(row[0])
        if catalog.lookup(head, manufacturer):
            break
        if head in {"项目", "机型", "型号", "规格", "产品名称", "产品名称及型号", "参数", "技术参数"}:
            height += 1
            continue
        # 第二行表头常因 rowspan 仍显示「机型」，同时写出高/宽/深
        if height and (head in {"项目", "机型", "型号"} or any(re.search(r"高|宽|深", cell) for cell in row[1:])):
            height += 1
            continue
        break
    return height or 1


def combined_header(grid: list[list[str]], height: int) -> list[str]:
    labels = []
    width = max(len(row) for row in grid[:height])
    for col in range(width):
        parts = []
        for row in grid[:height]:
            text = row[col] if col < len(row) else ""
            if text and text not in parts:
                parts.append(text)
        labels.append(" / ".join(parts))
    return labels


def harvest_html(path: Path, catalog: Catalog, bag: dict[int, dict]):
    manufacturer = file_manufacturer(path, catalog)
    if not manufacturer:
        return
    raw = path.read_text(encoding="utf-8", errors="ignore")
    soup = BeautifulSoup(raw, "html.parser")
    url = page_url(soup)
    rel = str(path.relative_to(EVIDENCE))
    for table in soup.find_all("table"):
        desc = table_desc(table)
        if SKIP_TABLE.search(desc) and "机箱" not in desc:
            continue
        grid = table_grid(table)
        if len(grid) < 2 or len(grid[0]) < 2:
            continue
        height = header_height(grid, catalog, manufacturer)
        labels = combined_header(grid, height)
        header_models = []
        for col, label in enumerate(labels):
            if col == 0:
                continue
            found = []
            for token in split_tokens(label):
                found.extend(catalog.lookup(token, manufacturer))
            header_models.append(found)
        body = grid[height:]
        body_models = sum(1 for row in body if catalog.lookup(row[0], manufacturer))
        header_hits = sum(1 for found in header_models if found)
        if header_hits and header_hits >= body_models:
            for row in body:
                label = row[0]
                if not label or label in labels:
                    continue
                for col, found in enumerate(header_models, start=1):
                    if col >= len(row) or not found:
                        continue
                    value = row[col]
                    if not value or value == label:
                        continue
                    for device in found:
                        store(bag, device, label, value, rel, url, desc)
        elif body_models:
            for row in body:
                found = []
                for token in split_tokens(row[0]):
                    found.extend(catalog.lookup(token, manufacturer))
                if not found:
                    continue
                for col, label in enumerate(labels[1:], start=1):
                    if col >= len(row):
                        continue
                    value = row[col]
                    if not value or value == row[0]:
                        continue
                    for device in found:
                        store(bag, device, label, value, rel, url, desc)


def store(bag, device, label, value, rel, url, desc):
    slot = bag.setdefault(device.id, {
        "device": device,
        "fields": [],
        "files": [],
        "urls": [],
        "descs": [],
    })
    slot["fields"].append((clean(label)[:120], clean(value)[:500]))
    if rel not in slot["files"]:
        slot["files"].append(rel)
    if url and url not in slot["urls"]:
        slot["urls"].append(url)
    if desc and desc not in slot["descs"]:
        slot["descs"].append(desc)


def parse_panel(text: str) -> list[tuple[str, str]]:
    """从「前面板提供N个…」句子取固定口。Combo 口不另算。扩展卡上的后面板口不取。"""
    if "前面板" not in text:
        return []
    head = text.split("后面板")[0]
    combo = "COMBO" in head.upper()
    found = []
    for match in re.finditer(r"(\d+)\s*个\s*([^，。；、]{1,40})", head):
        count = int(match.group(1))
        phrase = re.split(r"[（(、]", match.group(2))[0]
        if count <= 0 or count > 512:
            continue
        if re.search(r"BASE-T|电口|以太网端", phrase, re.I) and "QSFP" not in phrase.upper() and not re.search(r"(?<![Q])SFP", phrase.upper()):
            if combo:
                continue
            if re.search(r"10G/5G|5G/2\.5G|2\.5G", phrase):
                kind = "多速率电"
            elif re.search(r"10/100(?!/1000)", phrase):
                kind = "100M电"
            else:
                kind = "1G电"
        elif "QSFP28" in phrase.upper() or "100G" in phrase.upper():
            kind = "100G"
        elif "QSFP+" in phrase.upper() or "40G" in phrase.upper():
            kind = "40G"
        elif "SFP28" in phrase.upper() or "25G" in phrase.upper():
            kind = "25G"
        elif "SFP+" in phrase.upper() or "万兆" in phrase:
            kind = "10G"
        elif "SFP" in phrase.upper():
            kind = "1G光"
        else:
            continue
        piece = f"{count}×{kind}"
        if (kind, piece) not in found:
            found.append((kind, piece))
    return found


def port_kind(label: str) -> str | None:
    text = label.upper()
    if re.search(r"CONSOLE|USB|管理|MGMT|风扇|电源|扩展卡|扩展槽|重量|温度|湿度|电压|功耗", label, re.I):
        return None
    if re.search(r"10/100/1000|1000BASE-T|千兆电|GE电", text):
        return "1G电"
    if re.search(r"10/100BASE|百兆电", text):
        return "100M电"
    if re.search(r"2\.5G", text):
        return "2.5G电"
    if "QSFP28" in text or "100G" in text:
        return "100G"
    if "QSFP+" in text or "40G" in text:
        return "40G"
    if "SFP28" in text or "25G" in text:
        return "25G"
    if "SFP+" in text or "万兆" in label or "10G" in text:
        return "10G"
    if re.search(r"\bSFP\b", text) or "千兆光" in label:
        return "1G光"
    return None


def interpret(slot: dict) -> dict | None:
    device: NetworkDevice = slot["device"]
    slots = None
    rack = None
    form = None
    power = None
    switching = None
    forwarding = None
    max_ap = None
    poe = None
    poe_w = None
    notes = []
    raw_ports = []
    chassis_table = any("机箱" in desc for desc in slot["descs"])
    for label, value in slot["fields"]:
        kind = port_kind(label)
        count = first_count(value)
        if kind and count and count <= 512:
            force = "up" if "上行" in label else "down" if "下行" in label else ""
            piece = f"{count}×{kind}"
            if (kind, piece, force) not in raw_ports:
                raw_ports.append((kind, piece, force))
        if CHASSIS_SLOT.search(label) and not NOT_CHASSIS_SLOT.search(label):
            found = single_int(value, r"(\d+)")
            if found and 1 <= found <= 36 and slots is None:
                slots = found
        ru = single_int(value, r"(\d+(?:\.\d+)?)\s*(?:RU|U)(?![A-Za-z])")
        if ru and 1 <= ru <= 60 and rack is None and re.search(r"尺寸|高度|高（|外形|机箱", label):
            rack = float(ru)
        if re.search(r"电源模块插槽|电源插槽", label) and "风扇" not in label:
            n = first_count(value)
            if n and 1 <= n <= 24 and power is None:
                power = f"{n}个电源插槽，电源模块选配"
        if re.search(r"交换容量", label):
            cap = capacity_gbps(value)
            if cap and switching is None:
                switching = cap
        if re.search(r"转发性能|包转发", label):
            mpps = single_int(value, r"(\d+(?:\.\d+)?)\s*Mpps")
            if mpps and forwarding is None:
                forwarding = float(mpps)
        if re.search(r"最大(?:可)?管理\s*AP|管理AP数|AP容量", label):
            ap = single_int(value, r"(\d+)")
            if ap and 1 <= ap <= 20000 and max_ap is None:
                max_ap = ap
        if re.search(r"供电功率|PoE功率|PoE最大|最大PoE|整机PoE", label, re.I) and not re.search(r"不支持|每端口|每个端口", value):
            poe = True
            watts = single_int(value, r"(\d+(?:\.\d+)?)\s*W")
            if watts and poe_w is None and watts >= 30:
                poe_w = float(watts)
        if re.search(r"外形尺寸|尺寸", label) and re.search(r"\d", value) and len(notes) < 4:
            notes.append((label[:80], value[:300]))
    panel = []
    for _, value in slot["fields"]:
        for kind, piece in parse_panel(value):
            if (kind, piece) not in panel:
                panel.append((kind, piece))
    copper = {"1G电", "100M电", "2.5G电", "多速率电"}
    source_ports = [(kind, piece, "") for kind, piece in panel] if panel else raw_ports
    has_copper = any(kind in copper for kind, _, _ in source_ports)
    downs, ups = [], []
    for kind, piece, force in source_ports:
        if force == "up":
            target = ups
        elif force == "down" or kind in copper:
            target = downs
        elif has_copper:
            target = ups
        else:
            target = downs
        if piece not in target:
            target.append(piece)
    def box_height(label: str, value: str) -> bool:
        if not re.search(r"外形尺寸|尺寸", label):
            return False
        nums = [float(item) for item in re.findall(r"\d+(?:\.\d+)?", value)[:3]]
        return len(nums) >= 3 and min(nums) <= 90

    if slots or chassis_table:
        form = "框式"
    elif rack in (1, 2) or any(box_height(label, value) for label, value in slot["fields"]):
        form = "盒式"
    if power and any(word in power.lower() for word in TRIGGERS):
        power = None
    def real_dimension(pairs) -> bool:
        for name, value in pairs:
            if not re.search(r"外形尺寸|尺寸", name):
                continue
            nums = [float(item) for item in re.findall(r"\d+(?:\.\d+)?", value)]
            if len(nums) >= 3 and max(nums) >= 200 and min(nums) >= 30:
                return True
        return False

    structured = any((downs, ups, slots, rack, form, power, switching, forwarding, max_ap, poe_w))
    if not structured and not real_dimension(notes):
        return None
    # 只有很小的光口数量、没有高度/槽位/电源时，多半是串列后的半截单元格，不写进口数
    only_small_optic = (
        downs and not ups and not form and rack is None and slots is None and not power
        and switching is None and forwarding is None and max_ap is None
        and all("电" not in piece and piece.split("×")[0].isdigit() and int(piece.split("×")[0]) <= 8 for piece in downs)
    )
    if only_small_optic:
        return None
    bits = []
    if form:
        bits.append(form)
    if rack:
        bits.append(f"{rack:g}U")
    if slots:
        bits.append(f"业务槽{slots}")
    if downs:
        bits.append("下行" + "+".join(downs))
    if ups:
        bits.append("上行" + "+".join(ups))
    if switching:
        bits.append(f"交换容量{switching:.0f}Gbps" if switching >= 1000 else f"交换容量{switching:g}Gbps")
    if forwarding:
        bits.append(f"转发{forwarding:g}Mpps")
    if max_ap:
        bits.append(f"最大管理{max_ap}台AP")
    if poe_w:
        bits.append(f"PoE {poe_w:g}W")
    elif poe:
        bits.append("支持PoE")
    if power:
        bits.append(power)
    summary = "；".join(bits) if bits else "；".join(f"{name}：{value}" for name, value in notes[:2])
    key_spec = bool(downs or ups or slots or switching or forwarding or max_ap or (form and rack))
    return {
        "standard_id": device.standard_id,
        "manufacturer": device.manufacturer,
        "model": device.model,
        "form_factor": form,
        "rack_units": rack,
        "expansion_slots": slots,
        "downlink_ports": "+".join(downs) or None,
        "uplink_ports": "+".join(ups) or None,
        "power_spec": power,
        "switching_cap_gbps": switching,
        "forwarding_mpps": forwarding,
        "max_ap_count": max_ap,
        "is_poe": True if poe else None,
        "poe_power_w": poe_w,
        "summary": summary[:500],
        "notes": notes[:6],
        "files": slot["files"],
        "url": slot["urls"][0] if slot["urls"] else "",
        "status": "官网已核实" if key_spec and slot["urls"] else "官网部分核实",
    }


def capacity_gbps(value: str) -> float | None:
    hits = re.findall(r"(\d+(?:\.\d+)?)\s*(Tbps|Gbps|Tbit/s|Gbit/s)", value or "", flags=re.I)
    if len(hits) != 1:
        return None
    number, unit = hits[0]
    number = float(number)
    if unit.lower().startswith("t"):
        number *= 1000.0
    if number <= 0 or number > 2_000_000:
        return None
    return number


def placeholder_rack(device: NetworkDevice) -> bool:
    return (
        device.rack_units == 1
        and device.form_factor is None
        and device.expansion_slots is None
        and not device.downlink_ports
        and not device.uplink_ports
        and device.switching_cap_gbps is None
        and device.forwarding_mpps is None
        and device.max_ap_count is None
    )


def apply_one(db, device: NetworkDevice, spec: dict, ctx) -> dict:
    before = price_of(ctx, device)
    old_slots = device.expansion_slots
    old_ap = device.max_ap_count
    changes = {}

    def put(attr, value):
        if value is None:
            return
        current = getattr(device, attr)
        if attr == "rack_units" and current == 1 and placeholder_rack(device) and value != 1:
            setattr(device, attr, value)
            changes[attr] = [1, value]
            return
        if current not in (None, "", False):
            return
        setattr(device, attr, value)
        changes[attr] = value

    put("form_factor", spec["form_factor"])
    put("rack_units", spec["rack_units"])
    put("expansion_slots", spec["expansion_slots"])
    put("downlink_ports", spec["downlink_ports"])
    put("uplink_ports", spec["uplink_ports"])
    put("power_spec", spec["power_spec"])
    put("switching_cap_gbps", spec["switching_cap_gbps"])
    put("forwarding_mpps", spec["forwarding_mpps"])
    put("max_ap_count", spec["max_ap_count"])
    put("poe_power_w", spec["poe_power_w"])
    if spec["is_poe"] and not device.is_poe:
        device.is_poe = True
        changes["is_poe"] = True
    if device.power_spec and any(word in device.power_spec.lower() for word in TRIGGERS):
        raise SystemExit(f"power trigger {device.standard_id} {device.power_spec}")
    evidence = spec["files"][0]
    if not device.evidence_file:
        device.evidence_file = evidence
        changes["evidence_file"] = evidence
    if spec["url"] and not device.source_url:
        device.source_url = spec["url"]
        changes["source_url"] = spec["url"]
    if not device.source_level:
        device.source_level = "A"
    if not device.spec_match_method:
        device.spec_match_method = "官网规格/型号精确匹配"
    note = spec["summary"]
    if spec["notes"]:
        note = note + " | " + " | ".join(f"{name}：{value}" for name, value in spec["notes"])
    if not device.spec_summary:
        device.spec_summary = note[:1000]
    elif BATCH not in (device.spec_summary or ""):
        device.spec_summary = (device.spec_summary.rstrip() + " | " + spec["summary"])[:1000]
    product = DeviceSpecProduct(
        batch=BATCH,
        source="再次采集证据",
        manufacturer=device.manufacturer,
        series=device.series,
        model=device.model,
        device_category="网络",
        collection_result="已提取",
        site="原厂文档",
        page_url=spec["url"] or None,
        collect_date="2026-11-27",
        channel_type="原厂规格表",
        channel_note="只写入该型号单元格中的单一数值。",
        pdf_filename=evidence,
        field_count=0,
        remark=spec["summary"][:255],
    )
    db.add(product)
    db.flush()
    device.spec_product_id = product.id
    device.spec_match_method = device.spec_match_method or "官网规格/型号精确匹配"
    rows = [("型号规格", spec["summary"]), ("证据文件", evidence)]
    if spec["url"]:
        rows.append(("页面地址", spec["url"]))
    for label, value in spec["notes"]:
        rows.append((label[:80], value))
    for order, (name, value) in enumerate(rows):
        db.add(DeviceSpecField(
            product_id=product.id, section=SECTION, field_name=name,
            field_value=value, sort_order=order,
        ))
    product.field_count = len(rows)
    device.verify_status = spec["status"]
    after_ctx_price = None
    return {
        "standard_id": device.standard_id,
        "model": device.model,
        "manufacturer": device.manufacturer,
        "status": device.verify_status,
        "changes": changes,
        "before_price": before,
        "old_slots": old_slots,
        "old_ap": old_ap,
        "summary": spec["summary"],
        "evidence": evidence,
        "url": spec["url"],
    }


def price_of(ctx, device):
    res = ctx.compute_device(device)
    return res.get("standard_price"), res.get("full_price")


def copy_evidence(rel: str):
    src = EVIDENCE / rel
    if not src.is_file():
        return
    dest_root = ROOT / "data/device_specs" / ("html" if src.suffix.lower() in {".html", ".shtml", ".txt"} else "pdfs")
    dest = dest_root / "网络设备采集_20261210" / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        shutil.copyfile(src, dest)


def main():
    apply = "--apply" in sys.argv
    db = SessionLocal()
    try:
        devices = db.query(NetworkDevice).filter(NetworkDevice.is_archived == False).all()
        catalog = Catalog(devices)
        bag: dict[int, dict] = {}
        html_files = [p for p in EVIDENCE.rglob("*") if p.suffix.lower() in {".html", ".shtml"} and p.name != ".DS_Store"]
        print("html", len(html_files), "ambiguous keys", len(catalog.ambiguous))
        for path in html_files:
            harvest_html(path, catalog, bag)
        specs = []
        for slot in bag.values():
            spec = interpret(slot)
            if spec:
                specs.append(spec)
        specs.sort(key=lambda item: item["standard_id"])
        print("proposals", len(specs))
        ctx = load_network_context(db)
        reports = []
        for spec in specs:
            device = catalog.by_id[spec["standard_id"]]
            if device.spec_product_id is not None:
                continue
            reports.append(apply_one(db, device, spec, ctx))
        ctx2 = load_network_context(db)
        bad = []
        for report in reports:
            device = catalog.by_id[report["standard_id"]]
            after = price_of(ctx2, device)
            report["after_price"] = after
            slots_changed = device.expansion_slots != report["old_slots"]
            ap_changed = device.max_ap_count != report["old_ap"]
            if after != report["before_price"] and not slots_changed and not ap_changed:
                bad.append((device.standard_id, report["before_price"], after))
            if device.power_spec and any(word in device.power_spec.lower() for word in TRIGGERS):
                bad.append((device.standard_id, "trigger", device.power_spec))
            print(
                report["status"], device.standard_id, device.model,
                report["before_price"], "->", after,
                report["summary"][:160],
            )
        if bad:
            print("PRICE OR TRIGGER", bad)
            raise SystemExit("refuse apply")
        out = ROOT / "docs/数据纠偏记录" / f"network_evidence_unmapped_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "html_files": len(html_files),
            "proposals": len(reports),
            "items": [
                {
                    "standard_id": r["standard_id"],
                    "model": r["model"],
                    "manufacturer": r["manufacturer"],
                    "status": r["status"],
                    "summary": r["summary"],
                    "before_price": r["before_price"],
                    "after_price": r["after_price"],
                    "evidence": r["evidence"],
                    "url": r["url"],
                    "changes": r["changes"],
                }
                for r in reports
            ],
        }
        if apply:
            for rel in {r["evidence"] for r in reports}:
                copy_evidence(rel)
            out.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
            db.commit()
            print("applied", len(reports), out)
        else:
            db.rollback()
            preview = out.with_name(out.stem + "_preview.json")
            preview.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
            print("preview", len(reports), preview)
    finally:
        db.close()


if __name__ == "__main__":
    main()
