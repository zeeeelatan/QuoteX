"""按 Dell EMC VRTX 技术指南映射机箱。默认预览回滚，--apply 提交。

VRTX 是 5U 机箱，不是软件，不从主机设备库删除。
共享盘位有互斥配置，不写入计价盘位。M820/M830 的全高与半高两说都保留。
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
SRC = ROOT / "pilot/dell-emc-poweredge-vrtx-technical-guide.pdf"
PDF_NAME = "主机-戴尔易安信/dell-emc-poweredge-vrtx-technical-guide-202012-A00.pdf"
SECTION = "Dell VRTX 技术指南 Rev. A00（2020-12）"
FIELDS = [
    ("形态", "5U 可上机架的塔式机箱，监管型号 E22S，监管类型 E22S001。四种机箱：塔式 12×3.5、塔式 25×2.5、5U 机架 12×3.5、5U 机架 25×2.5。这是硬件机箱，不是软件。"),
    ("计算节点", "最多 4 个热插拔 M 系列节点。概述列出 M520、M620、M630、M640 为双路半高，M820、M830 为四路全高。系统特性一节又写 M820/M830 是四路半高。规格表的节点选项只列 M520、M620、M630、M820。处理器和内存指向各节点自己的技术指南，不记到机箱上。"),
    ("共享存储", "机箱内共享存储。概述和规格表写最多 12 个 3.5 英寸，或最多 25 个 2.5 英寸热插拔盘，3.5 英寸机箱最多 48TB。机箱特性表另写最多 24 个 2.5 英寸。两套盘位互斥，不改计价盘位。共享控制器为 PERC8 或 PERC9，6Gb/s 直连存储；四个节点都能看到同一存储池，由 CMC 分配虚拟盘。"),
    ("网络", "只有 Fabric A，单卡、冷维护、管理链路不冗余。标配 1GbE 内部交换模块：16 个内部 1GbE 口、8 个外部口。可选 1GbE 直通模块，外部最多 8 个 RJ45。M520 用四口 1GbE LOM；M620 的 10GbE 子卡可兼容 1GbE；M630 和 M640 有 1GbE 与 10GbE 子卡。"),
    ("PCIe", "8 个独立 PCIe 槽，可经 CMC 改派给节点，改派前要关闭该节点，一个节点最多分到 4 个槽。3 个全高或全长槽，单宽 150W，双宽卡 225W；5 个半高或半长槽，25W。Fabric B 连接槽 3、6、7、8 和共享 PERC 1；Fabric C 连接槽 1、2、4、5 和共享 PERC 2。"),
    ("电源", "最多 4 个交流电源，1100W 或 1600W，必须同型号、同功率、同代、同输入电压。冗余为 3+1，或 2+2 电网冗余：PSU1 与 PSU2 接一路电，PSU3 与 PSU4 接另一路。"),
    ("散热", "标配 6 个热插拔冗余风扇和 4 个风机模块。待机时只有 CMC、前面板 LCD 和给 CMC 散热的风扇带电。"),
    ("管理", "机箱管理控制器 CMC，可冗余，有 Express 与 Enterprise 许可。一个 CMC 控制台最多看 9 台 VRTX、36 个节点。节点各自有 iDRAC 和 Lifecycle Controller。OpenManage 是管理软件，不是本型号的产品形态。"),
    ("尺寸", "塔式含脚：高 48.4cm，脚打开后宽 31.0cm，深 73.0cm；空机 31.7kg，最大 74.8kg。机架：高 21.9cm，含挂耳宽 48.2cm，深 73.0cm；空机 24.7kg，最大 68.7kg。导轨为 ReadyRails II 滑轨，只支持四柱机柜，不支持两柱静态导轨。"),
    ("安全", "支持 TPM 1.2。中国和俄罗斯不提供 TPM。另有顶盖锁、可选前面板锁、开盖入侵告警，以及节点 BIOS 安全模式。"),
]
KEEP = ("cpu_sockets", "memory_slots", "max_drives", "cpu_tdp", "template_id", "original_price", "generation", "rack_units", "machine_class")


def run(apply=False):
    import pdfplumber
    with pdfplumber.open(SRC) as pdf:
        text = "\n".join((p.extract_text() or "") for p in pdf.pages)
    assert "5U rackable tower chassis" in text
    assert "up to four" in text
    assert "25 x 2.5-inch" in text and "Up to 24 front-accessible" in text
    assert "full-height M820/M830" in text and "half-height, four-socket" in text
    raw = SRC.read_bytes()
    audit = {"status": "preview", "pdf": PDF_NAME, "sha256": hashlib.sha256(raw).hexdigest()}
    with SessionLocal() as db:
        d = db.query(m.ServerDevice).filter_by(standard_id="DELL-H0231").with_for_update().one()
        assert d.model == "PowerEdge VRTX" and d.spec_product_id is None
        before = context(db).compute_device(d, with_lines=True)
        kept = {k: getattr(d, k) for k in KEEP}
        others = {x.id: dump(x) for x in db.query(m.ServerDevice).filter(m.ServerDevice.id != d.id)}
        sp = DeviceSpecProduct(
            batch="戴尔原厂规格表_20261201", source="用户提供 Dell EMC VRTX 技术指南",
            product_code=d.standard_id, manufacturer=d.manufacturer, series=d.series, model=d.model,
            device_category="主机", collection_result="已提取", site="Dell 技术指南",
            collect_date="2026-12-01", channel_type="用户提供原厂文档",
            channel_note="VRTX Technical Guide 2020-12 Rev.A00。5U 机箱，不是软件。盘位互斥且 24 与 25 两说并存，不改计价盘位。",
            pdf_filename=PDF_NAME, remark="M820/M830 全高与半高两说都保留。节点仍留在 M1000e 家族。",
        )
        for i, (name, value) in enumerate(FIELDS):
            sp.fields.append(DeviceSpecField(section=SECTION, field_name=name, field_value=value, sort_order=i))
        sp.field_count = len(sp.fields)
        db.add(sp)
        db.flush()
        d.spec_product_id = sp.id
        d.spec_match_method = "原厂规格表/型号精确匹配"
        d.verify_status = "原厂规格表已映射"
        d.official_definition = "5U 可上机架的塔式机箱，最多 4 个 M 系列计算节点；共享存储为 12×3.5 或 25×2.5 两套互斥配置。"
        d.source_url = "Dell EMC PowerEdge VRTX Technical Guide，2020-12 Rev. A00，监管型号 E22S / E22S001，本地 PDF"
        d.node_slots = 4
        d.chassis_note = "最多 4 个计算节点。M520、M620、M630、M640 为半高双路。M820、M830 在概述写全高四路，在系统特性写半高四路，两说都保留。共享盘位是 12×3.5 或 25×2.5，特性表另写 24×2.5，未写入计价盘位。"
        d.correction_note = (d.correction_note or "") + "；2026-12-01按 VRTX 技术指南映射。形态是 5U 机箱，未删除。节点槽位记 4。未改模板、原价和计价盘位。"
        db.flush()
        after = context(db).compute_device(d, with_lines=True)
        assert all(getattr(d, k) == v for k, v in kept.items())
        assert d.max_drives is None and d.node_slots == 4
        assert after["corrected_price"] == before["corrected_price"] == 25800
        assert len(sp.channel_note) <= 255
        assert all(dump(db.get(m.ServerDevice, k)) == v for k, v in others.items())
        audit["after"] = {"price": after["corrected_price"], "node_slots": d.node_slots, "spec_id": sp.id}
        path = ROOT / "docs/数据纠偏记录" / ("Dell_VRTX_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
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
