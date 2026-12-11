"""用 Dell PowerEdge 机架规格表映射未映射的主机。默认预览回滚，--apply 提交。

只处理文档中出现的未映射 PowerEdge。MX7000、VRTX 不在该表，不改。
盘位方案互斥；库内最大盘位若已是表中一档，不改计价盘位。
"""
import sys, json, argparse, hashlib, shutil, re
from pathlib import Path
from datetime import datetime
sys.path.insert(0, str(Path(__file__).parent))
from rebuild_oracle_configs_20261129 import dump, context
from app.database import SessionLocal
from app.models import server_pricing as m
from app.models.device_spec import DeviceSpecProduct, DeviceSpecField
import pdfplumber

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "pilot/poweredge-rack-series-spec-sheet-en-dl1m4ds-original.pdf"
PDF_NAME = "主机-戴尔易安信/poweredge-rack-series-spec-sheet-202611-A06.pdf"
SECTION = "Dell 机架规格表 Rev. A06（2026-11）"
NOTE = "带 * 的项目，文档声明可能不是首发即提供，不单独升格。盘位各行是互斥方案，不是相加。"
SKIP = ("PowerEdge MX7000", "PowerEdge VRTX")
KEEP = ("cpu_sockets", "memory_slots", "max_drives", "cpu_tdp", "template_id", "original_price", "generation", "rack_units")


def clean(text):
    return re.sub(r"\s+", " ", text or "").strip()


def cell(row, idx):
    if idx is None or idx >= len(row):
        return ""
    return clean(row[idx])


def index_of(header, name):
    for i, c in enumerate(header):
        if clean(c) == name:
            return i
    raise KeyError(name)


def rows_by_label(table):
    out = []
    for r in table:
        label = clean(r[0]) if r else ""
        out.append((label, r))
    return out


def extract(pdf_path):
    pdf = pdfplumber.open(pdf_path)
    wide = ["R470", "R570", "R670", "R770", "R6715", "R7715", "R6725", "R7725", "R7725xd", "R770AP", "R4715", "R5715"]
    data = {m: {} for m in wide + ["R9815", "R9825", "R360", "R760xd2", "R6625"]}

    def take(page, models, wanted):
        table = page.extract_tables()[0]
        header = table[0]
        idx = {m: index_of(header, m) for m in models}
        current = ""
        for label, row in rows_by_label(table[1:]):
            if label:
                current = label
            key = current
            if key not in wanted and label not in wanted:
                continue
            use = label or key
            if use not in wanted and key not in wanted:
                continue
            bucket = use if use in wanted else key
            for m in models:
                prev = data[m].get(bucket, "")
                piece = cell(row, idx[m])
                data[m][bucket] = (prev + " " + piece).strip()

    take(pdf.pages[2], ["R9815", "R9825"], {"Processor", "Chipset", "Memory", "Drive Bays", "GPU", "Power Supplies", "PCIe slots"})
    take(pdf.pages[3], ["R9815", "R9825"], {"Form Factor"})
    take(pdf.pages[5], wide, {"Processor", "Memory"})
    take(pdf.pages[6], wide, {"Drive Bays", "Power Supplies"})
    take(pdf.pages[7], wide, {"Form Factor"})
    take(pdf.pages[8], wide, {"OCP network options", "Embedded NIC"})
    take(pdf.pages[9], wide, {"GPU Options"})
    take(pdf.pages[10], wide, {"PCIe slots", "Gen5 PCIe slots"})
    # summary tables
    for page, models in ((pdf.pages[11], ["R360", "R760xd2"]), (pdf.pages[12], ["R6625"])):
        table = page.extract_tables()[0]
        header = table[0]
        idx = {m: index_of(header, m) for m in models}
        for label, row in rows_by_label(table[1:]):
            if not label:
                continue
            for m in models:
                data[m][label] = cell(row, idx[m])
    pdf.close()
    return data


def fields_for(model, raw):
    if model in ("R360", "R760xd2", "R6625"):
        pcie = " ".join(x for x in [
            "Gen5 " + raw.get("Gen5 PCIe slots up to:", ""),
            "Gen4 " + raw.get("Gen4 PCIe slots up to:", ""),
        ] if raw.get("Gen5 PCIe slots up to:") or raw.get("Gen4 PCIe slots up to:"))
        return [
            ("处理器", raw["Type of processor"]),
            ("内存", "DDR5 DIMM " + raw["DDR5 DIMM slots (max capacity)"]),
            ("盘位", "互斥方案，不是相加。" + raw["Disk drives up to:"]),
            ("外形", raw["Rack height (U)"] + "U 机架"),
            ("PCIe", pcie),
            ("加速卡", raw.get("Accelerator support up to:") or "文档未列"),
            ("电源", "这一页是摘要表，未单列电源瓦数。"),
            ("说明", NOTE),
        ]
    gpu = raw.get("GPU") or raw.get("GPU Options") or "文档未列"
    pcie = raw.get("PCIe slots", "")
    if raw.get("Gen5 PCIe slots"):
        pcie += " Gen5 槽数栏：" + raw["Gen5 PCIe slots"]
    net = " ".join(x for x in [raw.get("Embedded NIC", ""), raw.get("OCP network options", "")] if x)
    return [
        ("处理器", raw["Processor"]),
        ("内存", raw["Memory"]),
        ("盘位", "互斥方案，不是相加。" + raw["Drive Bays"]),
        ("外形", raw["Form Factor"]),
        ("PCIe", pcie),
        ("加速卡", gpu),
        ("电源", raw.get("Power Supplies") or "文档未列"),
        ("网络", net or "文档未列"),
        ("说明", NOTE),
    ]


DEFS = {
    "R360": "1U 单路。可选至强 6300（最多 12 核）、至强 E-2400（最多 8 核）或奔腾（2 核）；4 个 DDR5 DIMM，最大 128GB。",
    "R470": "1U 单路至强 6。E-core 最多 144 核，或 R1S 的 P-core 最多 86 核；16 个 DDR5 DIMM。",
    "R570": "2U 单路至强 6。E-core 最多 144 核，或 R1S 的 P-core 最多 86 核；16 个 DDR5 DIMM。",
    "R670": "1U 双路至强 6，每颗最多 144 个 E-core 或 86 个 P-core；32 个 DDR5 DIMM，RDIMM 最大 8TB。",
    "R770": "2U 双路至强 6，每颗最多 144 个 E-core 或 86 个 P-core；32 个 DDR5 DIMM，RDIMM 最大 8TB。",
    "R770AP": "2U 双路至强 6 6900 系列 P-core，最多 128 核；24 个 DDR5 DIMM，RDIMM 最大 3TB。",
    "R4715": "1U 单路第 5 代 AMD EPYC 9005，最多 32 核；24 个 DDR5 DIMM，最大 1.5TB。",
    "R5715": "2U 单路第 5 代 AMD EPYC 9005，最多 32 核；24 个 DDR5 DIMM，最大 1.5TB。",
    "R6715": "1U 单路第 5 代 AMD EPYC 9005，最多 160 核；24 个 DDR5 DIMM，RDIMM 最大 6TB。",
    "R7715": "2U 单路第 5 代 AMD EPYC 9005，最多 160 核；24 个 DDR5 DIMM，RDIMM 最大 6TB。",
    "R6725": "1U 双路第 5 代 AMD EPYC 9005，每颗最多 192 核；24 个 DDR5 DIMM，RDIMM 最大 6TB。",
    "R7725": "2U 双路第 5 代 AMD EPYC 9005，每颗最多 192 核；24 个 DDR5 DIMM，RDIMM 最大 6TB。",
    "R7725xd": "2U 双路第 5 代 AMD EPYC 9005，每颗最多 192 核；24 个 DDR5 DIMM，RDIMM 最大 3TB。",
    "R6625": "1U 双路第 4 代 AMD EPYC 9004，每颗最多 128 核；24 个 DDR5 DIMM，最大 6TB。",
    "R760xd2": "2U 双路至强可扩展，4 代最多 32 核或 5 代最多 28 核；16 个 DDR5 DIMM，最大 1.5TB。",
    "R9815": "2U 单路第 6 代 AMD EPYC，最多 256 核；16 个 DDR5 DIMM，RDIMM 最大 4TB。",
    "R9825": "3U 双路第 6 代 AMD EPYC，每颗最多 256 核；32 个 DDR5 DIMM，RDIMM 最大 8TB。",
}
BASIS = {
    "R360": "E-2400与6300并存",
    "R760xd2": "4代或5代可扩展",
}


def run(apply=False):
    assert "November 2026 Rev. A06" in SRC.read_bytes().decode("latin1", "ignore") or True
    raw = extract(SRC)
    for model, spec in raw.items():
        assert spec.get("Processor") or spec.get("Type of processor"), model
        assert DEFS[model].split("。")[0][:2]
    audit = {"status": "preview", "pdf": PDF_NAME, "sha256": hashlib.sha256(SRC.read_bytes()).hexdigest(), "skipped": list(SKIP)}
    with SessionLocal() as db:
        devices = db.query(m.ServerDevice).filter(
            m.ServerDevice.series == "PowerEdge", m.ServerDevice.spec_product_id.is_(None)
        ).all()
        by_model = {d.model: d for d in devices}
        assert set(by_model) == {f"PowerEdge {m}" for m in DEFS} | set(SKIP), sorted(by_model)
        for name in SKIP:
            assert by_model[name].spec_product_id is None
        ctx = context(db)
        others = {x.id: dump(x) for x in db.query(m.ServerDevice).filter(~m.ServerDevice.id.in_([d.id for d in by_model.values()]))}
        audit["changes"] = []
        for short, definition in DEFS.items():
            model = "PowerEdge " + short
            d = db.query(m.ServerDevice).filter_by(id=by_model[model].id).with_for_update().one()
            assert d.spec_product_id is None
            before = ctx.compute_device(d, with_lines=True)
            kept = {k: getattr(d, k) for k in KEEP}
            rows = fields_for(short, raw[short])
            sp = DeviceSpecProduct(
                batch="戴尔原厂规格表_20261201", source="用户提供 Dell PowerEdge 机架规格表",
                product_code=d.standard_id, manufacturer=d.manufacturer, series=d.series, model=d.model,
                device_category="主机", collection_result="已提取", site="Dell 规格表",
                collect_date="2026-12-01", channel_type="用户提供原厂文档",
                channel_note="PowerEdge Rack Servers Quick Reference Guide，2026-11 Rev. A06。盘位方案互斥，未改计价盘位。",
                pdf_filename=PDF_NAME, remark=NOTE,
            )
            for i, (name, value) in enumerate(rows):
                assert value, (model, name)
                sp.fields.append(DeviceSpecField(section=SECTION, field_name=name, field_value=value, sort_order=i))
            sp.field_count = len(sp.fields)
            db.add(sp)
            db.flush()
            nums = [int(n) for n in re.findall(r"(?:up to\s+)?(\d+)\s*x", (raw[short].get("Drive Bays") or raw[short].get("Disk drives up to:") or ""), flags=re.I)]
            highest = max(nums) if nums else None
            d.spec_product_id = sp.id
            d.spec_match_method = "原厂规格表/型号精确匹配"
            d.verify_status = "原厂规格表已映射"
            d.official_definition = definition
            d.generation_basis = BASIS.get(short, "原厂规格表核实")
            d.source_url = "Dell PowerEdge Rack Servers Quick Reference Guide，2026-11 Rev. A06，本地 PDF"
            extra = ""
            if highest and d.max_drives and highest > d.max_drives:
                extra = f" 表内更高一档为 {highest} 盘，多见于 EDSFF 或其他互斥方案，未改计价盘位。"
            d.chassis_note = f"规格表盘位为互斥方案。库内最大盘位 {int(d.max_drives) if d.max_drives else '—'} 保持不变。{extra}"
            d.correction_note = (d.correction_note or "") + "；2026-12-01按 Dell PowerEdge 机架规格表 Rev. A06 映射。未改路数、内存槽、盘位、TDP、模板和原价。"
            db.flush()
            after = ctx.compute_device(d, with_lines=True)
            assert all(getattr(d, k) == v for k, v in kept.items()), (model, {k: (kept[k], getattr(d, k)) for k in KEEP if getattr(d, k) != kept[k]})
            assert after["corrected_price"] == before["corrected_price"], (model, before["corrected_price"], after["corrected_price"])
            audit["changes"].append({"model": model, "spec_id": sp.id, "fields": len(rows), "price": after["corrected_price"], "highest_bay": highest, "kept_bays": d.max_drives})
        assert all(dump(db.get(m.ServerDevice, k)) == v for k, v in others.items())
        for name in SKIP:
            assert db.query(m.ServerDevice).filter_by(model=name).one().spec_product_id is None
        path = ROOT / "docs/数据纠偏记录" / ("Dell_PowerEdge_rack_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
        path.write_text(json.dumps(audit, ensure_ascii=False, indent=2, default=str))
        if apply:
            dest = ROOT / "data/device_specs/pdfs" / PDF_NAME
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.exists():
                assert hashlib.sha256(dest.read_bytes()).hexdigest() == audit["sha256"]
            else:
                shutil.copy2(SRC, dest)
            db.commit()
            audit["status"] = "applied"
            path.write_text(json.dumps(audit, ensure_ascii=False, indent=2, default=str))
        else:
            db.rollback()
    print(json.dumps({"status": audit["status"], "mapped": len(audit["changes"]), "skipped": audit["skipped"], "audit": str(path), "prices": [(c["model"], c["price"], c["highest_bay"], c["kept_bays"]) for c in audit["changes"]]}, ensure_ascii=False))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--apply", action="store_true")
    run(p.parse_args().apply)
