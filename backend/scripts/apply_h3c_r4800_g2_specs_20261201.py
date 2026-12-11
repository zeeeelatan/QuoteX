"""按海泰页面映射 UniServer R4800 G2。默认预览回滚，--apply 提交。

页面行末的 r 是乱码，不录入。24 个内存槽和互斥盘位不写入计价字段。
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
EVIDENCE = ROOT / "data/device_specs/web/h3c/R4800G2_haitl_312_20261201.html"
URL = "http://www.haitl.com/index.php/content/index/pid/56/cid/312.html"
SECTION = "海泰经销商页（行末乱码 r 已去掉）"
FIELDS = [
    ("处理器", "最多 2 颗至强 E5-2600 v3 或 E5-2600 v4，核数可为 4、6、8、10、12、14、16、18、20 或 22。PCIe 3.0，最多 6 个可用插槽。库内代际仍是 SKL，未改成 v3/v4。"),
    ("内存", "24 个 DDR4 SmartMemory 槽，最高 2400MHz，最大容量 3TB。另可选最多 16 条 8GB NVDIMM，最大 128GB。24 个槽未写入计价内存槽。"),
    ("存储", "标配动态智能阵列 B140i，可选 Flexible 智能阵列或 Smart SAS HBA。FBWC 为 2GB DDR3-1866，对应 P440ar，72 位宽总线，吞吐 14.9GB/s。可选 96W 智能存储电池。硬盘为最多 24+2 块 SFF，或 12+3 块 LFF，支持 HDD/SSD 和 M.2，另可选 6 块 NVMe PCIe SSD。两套盘位互斥，未写入计价盘位。"),
    ("网络与接口", "板载 4 个 1GbE，再加 FlexibleLOM 或独立网卡。前置 VGA 可选，后置 VGA 和串口为标配。5 个 USB 3.0，另可选 2 个 USB 2.0 和双 MicroSD。系统 ROM 支持 UEFI 和传统 BIOS。"),
    ("GPU", "支持 NVIDIA、英特尔和 AMD 的单宽或双宽、有源或无源卡，卡长最大 10.5 英寸，最多 3 张。未写入标准配置。"),
    ("管理", "H3C HDM、智能部署、Smart Update Manager、RESTful 接口，以及 Windows PowerShell 脚本工具。"),
    ("电源与外形", "Flexible Slot 电源，能效最高 96%（Titanium）。风扇为可热插拔的池备用选件，支持 N+1，另有高性能风扇选件。机架 2U。SFF 机箱深 26.75 英寸，LFF 机箱深 28.75 英寸。页面写符合 ASHRAE A3 和 A45，并有低待机功耗。"),
    ("保修", "3 年 7×24×4 小时上门，含首次上门安装。"),
]
KEEP = ("memory_slots", "max_drives", "cpu_tdp", "template_id", "original_price", "generation", "machine_class", "tier")


def run(apply=False):
    text = EVIDENCE.read_text("utf-8", "replace")
    assert "插槽r" in text and "内存r" in text and "FBWCr" in text
    assert "UniServer R4800 G2" in text or "R4800 G2" in text
    blob = "\n".join(v for _, v in FIELDS)
    assert "插槽r" not in blob and "FBWCr" not in blob and not blob.rstrip().endswith("r")
    audit = {"status": "preview", "source": URL, "evidence": str(EVIDENCE)}
    with SessionLocal() as db:
        d = db.query(m.ServerDevice).filter_by(standard_id="HC-H0096").with_for_update().one()
        assert d.model == "UniServer R4800 G2" and d.spec_product_id is None
        before = context(db).compute_device(d, with_lines=True)
        kept = {k: getattr(d, k) for k in KEEP}
        others = {x.id: dump(x) for x in db.query(m.ServerDevice).filter(m.ServerDevice.id != d.id)}
        sp = DeviceSpecProduct(
            batch="新华三经销商页_20261201", source="用户提供海泰页面",
            product_code=d.standard_id, manufacturer=d.manufacturer, series=d.series, model=d.model,
            device_category="主机", collection_result="已补采", site="haitl.com",
            collect_date="2026-12-01", channel_type="经销商页面",
            channel_note="海泰商品页。行末 r 为乱码，未录入。24 槽和盘位方案不改计价字段。代际保持 SKL。",
            remark="页面写 2U。库内原 4U 改为 2U。",
        )
        for i, (name, value) in enumerate(FIELDS):
            sp.fields.append(DeviceSpecField(section=SECTION, field_name=name, field_value=value, sort_order=i))
        sp.field_count = len(sp.fields)
        db.add(sp)
        db.flush()
        d.spec_product_id = sp.id
        d.spec_match_method = "经销商页面/型号精确匹配"
        d.verify_status = "经销商规格已补"
        d.official_definition = "2U 双路机架。页面写最多 2 颗 E5-2600 v3 或 v4、24 个 DDR4 槽。当前仍按库内模板计价。"
        d.source_url = URL
        d.generation_basis = "本页E5v3与v4未改SKL"
        d.cpu_sockets = 2
        d.rack_units = 2
        d.chassis_note = "页面为 2U。24 个内存槽，以及 24+2 SFF 或 12+3 LFF，未写入计价字段。"
        d.correction_note = (d.correction_note or "") + "；2026-12-01按海泰页面映射。行末乱码 r 未录入。机架高度由补录的 4U 改为页面上的 2U。未改模板、代际、内存槽和盘位。"
        db.flush()
        after = context(db).compute_device(d, with_lines=True)
        assert all(getattr(d, k) == v for k, v in kept.items())
        assert d.memory_slots is None and d.max_drives is None and d.cpu_sockets == 2 and d.rack_units == 2
        assert after["corrected_price"] == before["corrected_price"] == 91964
        assert len(sp.channel_note) <= 255 and len(d.generation_basis) <= 32 and len(d.verify_status) <= 64
        assert all(dump(db.get(m.ServerDevice, k)) == v for k, v in others.items())
        audit["after"] = {"price": after["corrected_price"], "spec_id": sp.id}
        path = ROOT / "docs/数据纠偏记录" / ("H3C_R4800G2_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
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
