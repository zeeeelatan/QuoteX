"""按经销商转载的 DL170e G6 QuickSpecs 映射节点。默认预览回滚，--apply 提交。

物理内存槽保持 16。机箱盘笼不写入节点计价盘位。chassis_note 不写「全高」，避免被当成双槽。
"""
import sys, json, argparse
from pathlib import Path
from datetime import datetime
sys.path.insert(0, str(Path(__file__).parent))
from rebuild_oracle_configs_20261129 import dump, context
from app.database import SessionLocal
from app.models import server_pricing as m
from app.models.device_spec import DeviceSpecProduct, DeviceSpecField

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / "data/device_specs/web/hp/DL170eG6_harddrivesdirect_20261201.md"
URL = "https://www.harddrivesdirect.com/quickspecs_proliant_DL170eG6.php"
SECTION = "HP DL170e G6 QuickSpecs（经销商转载）"
FIELDS = [
    ("形态", "DL2000 由最多 4 台独立的 DL170e G6 装在 2U e2000 G6 机箱里，节点共用电源和风扇。节点是半宽主板：选半高 riser 时为 1U，选全高 riser 时为 2U。机箱可以是 4 个半高节点，或 2 个全高节点。2 节点配置出厂后不能再加节点。节点拔出后要装 1U 空白板，2U 节点要两块。"),
    ("处理器", "每节点最多 2 颗，不能混用不同型号。本页列至强 5500 或 5600。六核包括 X5675（3.06GHz、95W）到 L5640（60W），四核包括 E5620（80W）到 L5630（40W）。库内代际保持 NHM，不把 5600 改成另一代，也不把某一颗的功耗写成节点 TDP。"),
    ("内存", "概述和前面板写每节点 16 个 DDR3 DIMM，支持 RDIMM 和 UDIMM。单 rank、双 rank RDIMM 可插满 16 条；四 rank RDIMM 和 UDIMM 最多 12 条。概述的 RDIMM 上限按 12×16GB 写成 192GB，人口表里四 rank 16GB 也是 12 条、192GB；后文示意图又写成 16 条 16GB。物理槽位按 16 保留，不改计价槽数。只装 1 颗处理器时只有一半槽可用。"),
    ("扩展槽", "半高 1U 节点标配 1 个低矮 PCIe 2.0 x16。全高 2U 节点有三种 riser：x16 加 x4 加 x4，或三个 x8，或 x16 加 x8。本页列出的 NVIDIA 卡只能装在 2U 节点的两槽全高 riser 上，并需要 DL170e GPU 转接套件。"),
    ("存储", "盘笼属于 2U 机箱，不是节点自己的盘位。四种互斥盘笼：8 个 3.5、12 个 3.5（仅大批量）、16 个 2.5、24 个 2.5。不写入节点计价盘位。板载 B110i 支持 SATA RAID 0/1/10；热插拔高级包最多 6 块 3Gb SATA、2 个逻辑盘。SAS 需要另配 Smart Array。光驱只支持外接 USB，每节点最多 2 个。功耗示例里的每节点 2 块硬盘不是盘位上限。"),
    ("网络与接口", "NC362i 集成双口千兆。一个口与 LO100i 共享管理，可选独立管理口。每节点 1 个串口、2 个后置 USB 和 1 个内部 USB、1 个视频口。集成 Matrox G200e，显存 32MB。"),
    ("电源与风扇", "机箱支持 2 个 Common Slot 热插拔电源，可选 750W 94%、1200W 94% 或 1200W 90%，不能混用。1200W 电源在 100V 输出 800W，在 120V 输出 900W，200V 及以上输出 1200W。风扇是 4 个 80mm，不能热插拔，也不冗余。"),
    ("管理", "标准管理是 LO100i。虚拟 KVM 和虚拟介质需要 LO100 高级许可。功耗表的满配示例是每节点 2 颗 CPU、16 条内存、2 块硬盘和 1 张 PCIe 卡。"),
    ("机箱尺寸", "含前面板 8.74 × 44.81 × 73.43 cm。最大约 34.93kg，最小约 22.22kg。这是整台 e2000 机箱的尺寸和重量，不是单节点。"),
]
KEEP = ("cpu_sockets", "memory_slots", "max_drives", "cpu_tdp", "template_id", "original_price", "generation", "rack_units", "machine_class")


def run(apply=False):
    text = EVIDENCE.read_text("utf-8")
    assert "16 DDR3 DIMM sockets" in text
    assert "Up to 8 or 12 Hot plug" in text and "Up to 16 or 24 Hot plug" in text
    assert "Half-height (1U) or full-height (2U)" in text
    assert "sixteen (16) 16GB" in text and "12 x 16GB" in text
    audit = {"status": "preview", "source": URL, "evidence": str(EVIDENCE)}
    with SessionLocal() as db:
        d = db.query(m.ServerDevice).filter_by(standard_id="HPHP-H0475").with_for_update().one()
        assert d.model == "DL170e G6" and d.spec_product_id is None
        before = context(db).compute_device(d, with_lines=True)
        box = db.query(m.ServerDevice).filter_by(standard_id="HPHP-H0163").one()
        box_price = context(db).compute_device(box, with_lines=False)["corrected_price"]
        kept = {k: getattr(d, k) for k in KEEP}
        others = {x.id: dump(x) for x in db.query(m.ServerDevice).filter(m.ServerDevice.id != d.id)}
        sp = DeviceSpecProduct(
            batch="惠普QuickSpecs_20261201", source="用户提供 harddrivesdirect 转载的 HP QuickSpecs",
            product_code=d.standard_id, manufacturer=d.manufacturer, series=d.series, model=d.model,
            device_category="主机", collection_result="已补采", site="harddrivesdirect",
            collect_date="2026-12-01", channel_type="经销商转载",
            channel_note="harddrivesdirect 转载的 DL170e G6 QuickSpecs。16 槽保留。机箱盘笼不改节点盘位。不是 hp.com 原页。",
            remark="2U 节点占 2 个节点位只写在规格正文，chassis_note 不用「全高」。",
        )
        for i, (name, value) in enumerate(FIELDS):
            sp.fields.append(DeviceSpecField(section=SECTION, field_name=name, field_value=value, sort_order=i))
        sp.field_count = len(sp.fields)
        db.add(sp)
        db.flush()
        d.spec_product_id = sp.id
        d.spec_match_method = "QuickSpecs/型号精确匹配"
        d.verify_status = "经销商转载QuickSpecs已补"
        d.official_definition = "e2000 G6 机箱中的半宽节点，半高为 1U、全高为 2U。每节点最多 2 路、16 个 DDR3 槽。单台参考价不含机箱；整箱价在 DL2000 上。"
        d.source_url = URL
        d.generation_basis = "本页5500与5600并存"
        d.chassis_note = "半宽节点。1U 高节点占 1 个节点位，2U 高节点占 2 个。盘笼在 e2000 机箱上，不记入本节点盘位。"
        d.correction_note = (d.correction_note or "") + "；2026-12-01按转载 QuickSpecs 映射。内存槽保持 16。未把机箱盘笼写入节点盘位，未改模板、代际和价格。"
        db.flush()
        after = context(db).compute_device(d, with_lines=True)
        box_after = context(db).compute_device(db.get(m.ServerDevice, box.id), with_lines=False)["corrected_price"]
        assert all(getattr(d, k) == v for k, v in kept.items())
        assert d.memory_slots == 16 and d.max_drives is None and d.cpu_sockets == 2
        assert "全高" not in (d.chassis_note or "")
        assert after["corrected_price"] == before["corrected_price"] == 28871
        assert box_after == box_price == 175592
        assert len(sp.channel_note) <= 255 and len(d.verify_status) <= 64
        assert all(dump(db.get(m.ServerDevice, k)) == v for k, v in others.items())
        audit["after"] = {"price": after["corrected_price"], "box_price": box_after, "spec_id": sp.id}
        path = ROOT / "docs/数据纠偏记录" / ("HP_DL170eG6_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
        path.write_text(json.dumps(audit, ensure_ascii=False, indent=2, default=str))
        if apply:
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
