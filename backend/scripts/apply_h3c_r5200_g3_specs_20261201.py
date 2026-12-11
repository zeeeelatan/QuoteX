"""按中关村商城商品页映射 UniServer R5200 G3。默认预览回滚，--apply 提交。

24 个内存槽、14 块 SFF，以及 10 个双宽或 20 个单宽 GPU 不写入计价字段。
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
EVIDENCE = ROOT / "data/device_specs/web/h3c/R5200G3_zol_shop_2169749_20261201.html"
URL = "https://s.zol.com.cn/shop_2169749/38649110.html"
SECTION = "中关村商城商品页"
FIELDS = [
    ("处理器", "页面写 CPU 类型为 Intel 至强，标配 1 颗，最多 2 颗。主板芯片组 Intel C621，扩展槽最多 20 个。标配 1 颗不改库内 GPU 模板的 CPU 数量。代际仍是 CL。"),
    ("内存", "内存类型 DDR4，描述为 DDR4 2666MHz。插槽 24 个，最大容量 3TB。24 个槽未写入计价内存槽。"),
    ("存储", "硬盘接口 SATA/SAS。内部硬盘架最大支持 14 块 SFF，支持热插拔。RAID 0、1、10、5、6、50、60。14 块未写入计价盘位。"),
    ("GPU", "最多支持 10 个双宽或 20 个单宽 GPU。两种宽度互斥，未写入标准配置。"),
    ("网络与接口", "网络控制器为标配 1 个独立 1Gbps 管理网口。标准接口为 VGA x1、USB 3.0 x6、串口 x1。"),
    ("管理", "系统管理为板载 BMC 芯片。散热系统为 6 个热插拔冗余风扇。"),
    ("电源与外形", "电源类型写标配 4 个 1600W 白金电源，支持 3+1 冗余；电源数量 4 个，功率 1600W。产品类别为机架式，产品结构 4U。尺寸 176×438×770mm。工作温度 10-35℃。电源数量未写入标准配置。"),
    ("保修", "全国联保，享受三包服务，质保 3 年。页面价格为面议，未写入原价。"),
]
KEEP = ("memory_slots", "max_drives", "cpu_tdp", "template_id", "original_price", "generation", "machine_class", "tier", "rack_units")


def run(apply=False):
    text = EVIDENCE.read_text("gbk")
    for needle in (
        "H3C UniServer R5200 G3", "Intel C621", "最多20个", "DDR4 2666MHz",
        ">24<", "3TB", "最大支持14块SFF硬盘", "RAID 0，1，10，5，6，50，60",
        "标配1个独立1Gbps的管理网口", "最多支持10个双宽或20个单宽GPU",
        "VGA&nbsp;x1", "USB3.0&nbsp;x6", "6个热插拔冗余风扇", "板载BMC芯片",
        "标配4个1600W白金电源，支持3+1冗余", "176×438×770mm", "10-35℃",
        "全国联保，享受三包服务", ">3年<", ">1颗<", ">2颗<", ">4U<",
    ):
        assert needle in text, needle
    basis = "本页仅写至强与C621未改CL"
    note = "中关村商城北京神州万通商品页。24 槽、14 盘和 GPU 数量不改计价字段。代际保持 CL。价格面议未写入。"
    method = "经销商页面/型号精确匹配"
    status = "经销商规格已补"
    assert len(basis) <= 32 and len(note) <= 255 and len(method) <= 32 and len(status) <= 64
    audit = {"status": "preview", "source": URL, "evidence": str(EVIDENCE)}
    with SessionLocal() as db:
        d = db.query(m.ServerDevice).filter_by(standard_id="HC-H0099").with_for_update().one()
        assert d.model == "UniServer R5200 G3" and d.spec_product_id is None
        zte = db.query(m.ServerDevice).filter_by(standard_id="ZTE-H0018").one()
        zte_before = dump(zte)
        before = context(db).compute_device(d, with_lines=True)
        kept = {k: getattr(d, k) for k in KEEP}
        others = {x.id: dump(x) for x in db.query(m.ServerDevice).filter(m.ServerDevice.id != d.id)}
        sp = DeviceSpecProduct(
            batch="新华三经销商页_20261201", source="用户提供中关村商城页面",
            product_code=d.standard_id, manufacturer=d.manufacturer, series=d.series, model=d.model,
            device_category="主机", collection_result="已补采", site="中关村在线ZOL",
            page_url=URL, collect_date="2026-12-01", channel_type="经销商商品页",
            channel_note=note,
            remark="商家北京神州万通。页面价格面议。4U 与库内高度一致。",
        )
        for i, (name, value) in enumerate(FIELDS):
            sp.fields.append(DeviceSpecField(section=SECTION, field_name=name, field_value=value, sort_order=i))
        sp.field_count = len(sp.fields)
        db.add(sp)
        db.flush()
        d.spec_product_id = sp.id
        d.spec_match_method = method
        d.verify_status = status
        d.official_definition = "4U 机架。页面写标配 1 颗、最多 2 颗至强，芯片组 C621，24 个 DDR4 槽。当前仍按库内 GPU 模板计价。"
        d.source_url = URL
        d.generation_basis = basis
        d.cpu_sockets = 2
        d.chassis_note = "页面为 4U。24 个内存槽、最多 14 块 SFF，以及 10 个双宽或 20 个单宽 GPU，未写入计价字段。"
        d.correction_note = (d.correction_note or "") + "；2026-12-01按中关村商城页面映射。未改模板、代际、机架高度、内存槽和盘位。价格面议未写入。"
        db.flush()
        after = context(db).compute_device(d, with_lines=True)
        assert all(getattr(d, k) == v for k, v in kept.items())
        assert d.memory_slots is None and d.max_drives is None and d.cpu_sockets == 2 and d.rack_units == 4
        assert after["corrected_price"] == before["corrected_price"] == 103789
        assert "全高" not in (d.chassis_note or "")
        assert dump(db.get(m.ServerDevice, zte.id)) == zte_before
        assert all(dump(db.get(m.ServerDevice, k)) == v for k, v in others.items())
        audit["after"] = {"price": after["corrected_price"], "spec_id": sp.id, "standard_id": d.standard_id}
        path = ROOT / "docs/数据纠偏记录" / ("H3C_R5200G3_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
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
