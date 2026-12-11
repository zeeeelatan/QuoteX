"""按 HPE Integrity Superdome X QuickSpecs 映射。默认预览回滚，--apply 提交。

平台上限是 16 路、每刀片 48 个内存槽。当前按 8 路模板计价，不改路数和槽数。
文档首页已标明退役。
"""
import sys, json, argparse, hashlib, shutil
from pathlib import Path
from datetime import datetime
sys.path.insert(0, str(Path(__file__).parent))
from rebuild_oracle_configs_20261129 import dump, context
from app.database import SessionLocal
from app.models import server_pricing as m
from app.models.device_spec import DeviceSpecProduct, DeviceSpecField

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "pilot/HPE_c04383189_HPE Integrity Superdome X QuickSpecs.pdf"
PDF_NAME = "主机-惠普慧与/HPE-c04383189-integrity-superdome-x-quickspecs.pdf"
SECTION = "HPE Integrity Superdome X QuickSpecs c04383189"
FIELDS = [
    ("形态", "18U 的 BladeSystem Superdome 机箱，可装入 600mm 宽、42U 的 Intelligent Series 机柜。尺寸高 798mm、宽 485mm、深 828mm。空机箱至少 108kg，半配约 254kg，满配 314kg。整机由机箱和 BL920s 刀片组成。现场上架时因重量限制只能先装 1 个刀片。"),
    ("规模", "每机箱 1 到 8 个 BL920s，每个刀片 2 颗处理器，整机 2 到 16 路，按 2 路递增。Gen9 刀片用至强 E7 v4 或 v3，Gen8 刀片用 E7 v2。库内代际仍是 CL，不把 E7 写成新的计价代际。"),
    ("内存", "每个刀片 48 个 DIMM，按 16 条递增，可配 16、32 或 48 条。概述写整机 384 个槽，Gen9 为 DDR4、最大 48TB；Gen8 为 DDR3。不写入计价内存槽。"),
    ("扩展与存储", "每个刀片 1 个 PCIe Gen3 x8 Type A 夹层、2 个 PCIe Gen3 x16 Type B 夹层，以及 2 个双口 FlexLOM。机箱最多 8 个互连模块槽，可选千兆、万兆、20GbE、16Gb 光纤通道和 InfiniBand。本地接口通过 SUV 线引出 2 个 USB、串口和 VGA。管理网口是 iLO 4 的 10/100。机箱内置 DVD-ROM，各分区都能用。存储连接写的是光纤通道外置存储，本页没有内置硬盘位数。"),
    ("分区", "nPar 硬分区。基础许可是单一分区，最多 4 个刀片、8 路。高级许可可有多个分区，每个最多 8 个刀片、16 路。3 刀片分区只支持 BL920s Gen9，6 刀片分区只支持 BL920s Gen9 v4。"),
    ("电源与风扇", "12 个 2400W、80 PLUS Platinum 电源，按 2N 冗余。中线左侧 6 个和右侧 6 个要分别接到两路电。风扇 15 个，至少 N+1。"),
    ("文档状态", "首页写明这份 QuickSpecs 已退役，所列基础产品已停售，内容可能不再是现行规格。文件创建于 2019-06-13。"),
]
KEEP = ("cpu_sockets", "memory_slots", "max_drives", "cpu_tdp", "template_id", "original_price", "generation", "rack_units", "machine_class")


def run(apply=False):
    import pdfplumber
    with pdfplumber.open(SRC) as pdf:
        text = "\n".join((p.extract_text() or "") for p in pdf.pages)
    assert "RETIRED" in text
    assert "up to 16 Intel" in text and "384 DIMM slots" in text
    assert "Form factor 18U Enclosure" in text
    assert "2 to 16" in text and "2400W" in text
    raw = SRC.read_bytes()
    audit = {"status": "preview", "pdf": PDF_NAME, "sha256": hashlib.sha256(raw).hexdigest()}
    with SessionLocal() as db:
        d = db.query(m.ServerDevice).filter_by(standard_id="HPHP-H0478").with_for_update().one()
        assert d.model == "Superdome X" and d.spec_product_id is None
        before = context(db).compute_device(d, with_lines=True)
        kept = {k: getattr(d, k) for k in KEEP}
        others = {x.id: dump(x) for x in db.query(m.ServerDevice).filter(m.ServerDevice.id != d.id)}
        sp = DeviceSpecProduct(
            batch="惠普原厂规格表_20261201", source="用户提供 HPE Integrity Superdome X QuickSpecs",
            product_code=d.standard_id, manufacturer=d.manufacturer, series=d.series, model=d.model,
            device_category="主机", collection_result="已提取", site="HPE QuickSpecs",
            collect_date="2026-12-01", channel_type="用户提供原厂文档",
            channel_note="QuickSpecs c04383189，首页已退役。16 路和 384 槽只记规格，不改 8 路模板。",
            pdf_filename=PDF_NAME, remark="E7 v2/v3/v4 与库内 CL 代际并存，未改计价代际。",
        )
        for i, (name, value) in enumerate(FIELDS):
            sp.fields.append(DeviceSpecField(section=SECTION, field_name=name, field_value=value, sort_order=i))
        sp.field_count = len(sp.fields)
        db.add(sp)
        db.flush()
        d.spec_product_id = sp.id
        d.spec_match_method = "原厂规格表/型号精确匹配"
        d.verify_status = "原厂规格表已映射/文档已退役"
        d.official_definition = "18U 机箱，1 到 8 个 BL920s 刀片，整机 2 到 16 路。当前仍按 8 路模板计价。文档已退役。"
        d.source_url = "HPE Integrity Superdome X QuickSpecs c04383189，2019-06-13，文档已退役，本地 PDF"
        d.generation_basis = "本页为E7v2至v4未改CL"
        d.node_slots = 8
        d.chassis_note = "每机箱最多 8 个刀片、16 路。本行按 8 路模板计价，路数和内存槽未改。文档已退役。"
        d.correction_note = (d.correction_note or "") + "；2026-12-01按 Superdome X QuickSpecs 映射。刀片槽位记 8。未把 16 路和 384 个内存槽写入计价字段。代际保持 CL。文档已退役。"
        db.flush()
        after = context(db).compute_device(d, with_lines=True)
        assert all(getattr(d, k) == v for k, v in kept.items())
        assert d.cpu_sockets is None and d.memory_slots is None and d.max_drives is None
        assert d.node_slots == 8 and d.rack_units == 18
        assert after["corrected_price"] == before["corrected_price"] == 485514
        assert len(sp.channel_note) <= 255 and len(d.verify_status) <= 64 and len(d.generation_basis) <= 32
        assert all(dump(db.get(m.ServerDevice, k)) == v for k, v in others.items())
        audit["after"] = {"price": after["corrected_price"], "node_slots": d.node_slots, "spec_id": sp.id}
        path = ROOT / "docs/数据纠偏记录" / ("HPE_SuperdomeX_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
        path.write_text(json.dumps(audit, ensure_ascii=False, indent=2, default=str))
        if apply:
            dest = ROOT / "data/device_specs/pdfs" / PDF_NAME
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not dest.exists():
                shutil.copy2(SRC, dest)
            else:
                assert hashlib.sha256(dest.read_bytes()).hexdigest() == audit["sha256"]
            db.commit()
            audit["status"] = "applied"
            path.write_text(json.dumps(audit, ensure_ascii=False, indent=2, default=str))
        else:
            db.rollback()
    print(json.dumps({"status": audit["status"], **audit["after"], "audit": str(path)}, ensure_ascii=False))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--apply", action="store_true")
    run(p.parse_args().apply)
