"""按中关村在线参数页完善曙光 I620-G15。默认预览回滚，--apply 提交。

页面是 8 盘位配置。标配 8GB、2 块 1TB 和参考报价不写入计价字段。
16 盘位行使用另一来源，不改。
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
EVIDENCE = ROOT / "data/device_specs/web/sugon/I620G15_zol_366019_20261201.html"
URL = "https://detail.zol.com.cn/367/366019/param.shtml"
SECTION = "中关村在线参数页（8盘位配置）"
METHOD = "参数页/型号精确匹配"
STATUS = "参数库规格已补"
BASIS = "本页E5-2609未改SNB"
NOTE = "中关村在线参数页，型号为曙光 I620-G15 8 盘位配置。标配容量和参考报价不改计价字段。电源数量两处并存。"
COMMON = [
    ("处理器", "本页配置为 Xeon E5-2609，2.4GHz，32nm，四核四线程，三级缓存 10MB，QPI 6.4GT/s。CPU 类型写 Intel 至强 E5-2600。标配 CPU 数量为暂无数据。库内 2 路和代际 SNB 未改。"),
    ("内存", "内存类型 DDR3。标配容量 8GB，页面标题写 1×8GB。未写内存插槽数量。库内内存槽未改。"),
    ("扩展", "主板芯片组 Intel C602。扩展槽为 2 个 PCI-E 3.0 x16 和 4 个 PCI-E 3.0 x8。"),
    ("网络与接口", "集成 Intel I350 双千兆网卡。后置 2 个 RJ-45、1 个 RJ-45 管理口、1 个 VGA 和 1 个串口。USB 2.0 共 4 个，2 个后置、2 个前置。集成显示控制器，16MB 显存。"),
    ("电源与散热", "电源类型写 1+1 冗余，电源数量又写 1 个，两处并存。电压 200-240V/50Hz。散热写 4 个或 7 个系统热插拔风扇。"),
    ("外形与环境", "机架式 2U。尺寸 87×432×732.6mm。页面重量为最大 35kg，原文把单位重复书写，未重复录入。工作温度 10℃-35℃，工作湿度 35%-80%。储存温度 -40℃-55℃，储存湿度 20%-93%。"),
    ("机械环境", "振动：频率 5Hz~150Hz，加速度不大于 20m/s2，振幅不大于 0.15mm。冲击：峰值加速度 150m/s2~300m/s2，持续时间不大于 11ms。碰撞：峰值加速度 100m/s2~150m/s2，1000 次内。"),
    ("系统", "页面列出 Windows Server 2008 Enterprise Edition R2 SP164bit，Red Hat Enterprise Linux 6.2 与 6.3 for Intel EM64T，以及 SuSE Linux Enterprise Server 11 SP2 for Intel EM64T。"),
    ("保修", "全国联保，享受三包服务。质保 3 年，含 3 年现场、3 年人工、3 年有限保修。保修起算为到货日；不能提供到货证明时，以曙光记录的出厂日加 1 个月宽限。修复后距保修结束不足 3 个月的，更换件保修延至修复日起 3 个月。客服 800-810-0466、400-810-0466，9:00-18:00。参考报价 57200 未写入原价。"),
]
ROWS = [
    {
        "sid": "SUGO-H0061", "model": "I620-G15", "spec_id": 1526, "price": 64169,
        "definition": "2U 机架。本页是 8 盘位配置，列出 Xeon E5-2609、8GB 内存和 2 块 1TB SATA。库内盘位仍是 12，当前仍按库内模板计价。",
        "note": "本页是 8 盘位配置。标配 8GB 和 2 块 1TB 不是平台上限。库内内存槽 8、盘位 12 未改。",
        "storage": "硬盘接口 SATA。标配 2 块 1TB SATA。支持 8 盘位热插拔。RAID 0、1、10。本行库内盘位是 12，未改成页面上的 8。",
    },
    {
        "sid": "SUGO-H0063", "model": "I620-G15 8盘位", "spec_id": 1528, "price": 63309,
        "definition": "2U 机架 8 盘位。本页列出 Xeon E5-2609、8GB 内存和 2 块 1TB SATA。当前仍按库内模板计价。",
        "note": "本页支持 8 盘位热插拔，与库内盘位一致。标配 8GB 是容量不是槽数，库内内存槽 8 未改。",
        "storage": "硬盘接口 SATA。标配 2 块 1TB SATA。支持 8 盘位热插拔，与库内盘位 8 一致。RAID 0、1、10。",
    },
]
KEEP = ("memory_slots", "max_drives", "cpu_tdp", "cpu_sockets", "template_id", "original_price",
        "generation", "machine_class", "tier", "rack_units", "node_slots")


def run(apply=False):
    text = EVIDENCE.read_text("gbk")
    for needle in (
        "曙光I620-G15", "Xeon E5-2609", "Intel C602", "2×PCI-E 3.0 x16", "4×PCI-E 3.0 x8",
        "支持8盘位热插拔", "RAID 0，1，10", "Intel I350", "1+1冗余电源", "87×432×732.6mm",
        "35kgkg", "SP164bit", "暂无数据",
    ):
        assert needle in text, needle
    assert len(BASIS) <= 32 and len(NOTE) <= 255 and len(METHOD) <= 32 and len(STATUS) <= 64
    audit = {"status": "preview", "source": URL}
    with SessionLocal() as db:
        devices = []
        for item in ROWS:
            d = db.query(m.ServerDevice).filter_by(standard_id=item["sid"]).with_for_update().one()
            assert d.model == item["model"] and d.spec_product_id == item["spec_id"]
            devices.append(d)
        bay16 = db.query(m.ServerDevice).filter_by(standard_id="SUGO-H0062").one()
        assert bay16.model == "I620-G15 16盘位" and bay16.spec_product_id == 1527
        ctx = context(db)
        before = {d.standard_id: ctx.compute_device(d)["corrected_price"] for d in devices}
        before["SUGO-H0062"] = ctx.compute_device(bay16)["corrected_price"]
        kept = {d.standard_id: {k: getattr(d, k) for k in KEEP} for d in devices}
        touched = {d.id for d in devices}
        others = {x.id: dump(x) for x in db.query(m.ServerDevice).filter(~m.ServerDevice.id.in_(touched))}
        for item, d in zip(ROWS, devices):
            sp = db.get(DeviceSpecProduct, item["spec_id"])
            assert sp.model == item["model"]
            db.query(DeviceSpecField).filter_by(product_id=sp.id).delete(synchronize_session=False)
            db.expire(sp, ["fields"])
            fields = COMMON[:2] + [("存储", item["storage"])] + COMMON[2:]
            for i, (name, value) in enumerate(fields):
                sp.fields.append(DeviceSpecField(section=SECTION, field_name=name, field_value=value, sort_order=i))
            sp.field_count = len(fields)
            sp.page_url = URL
            sp.channel_type = "第三方参数页"
            sp.channel_note = NOTE
            sp.site = "中关村在线ZOL"
            sp.collect_date = "2026-12-01"
            sp.source = "用户提供中关村在线参数页"
            sp.remark = "8 盘位配置页。标配 CPU、8GB 和 2 块硬盘不改平台计价字段。"
            d.spec_match_method = METHOD
            d.verify_status = STATUS
            d.generation_basis = BASIS
            d.source_url = URL
            d.official_definition = item["definition"]
            d.chassis_note = item["note"]
            d.correction_note = (d.correction_note or "") + "；2026-12-01按中关村在线 366019 参数页补全。未改模板、代际、内存槽、盘位和原价。"
        db.flush()
        after = {d.standard_id: ctx.compute_device(d)["corrected_price"] for d in devices}
        after["SUGO-H0062"] = ctx.compute_device(bay16)["corrected_price"]
        assert after == before
        assert after["SUGO-H0061"] == 64169 and after["SUGO-H0063"] == 63309 and after["SUGO-H0062"] == 69749
        for d in devices:
            assert all(getattr(d, k) == v for k, v in kept[d.standard_id].items())
            assert d.memory_slots == 8 and d.generation == "SNB" and d.rack_units == 2
            assert "全高" not in (d.chassis_note or "")
            assert "kgkg" not in "\n".join(f.field_value for f in db.get(DeviceSpecProduct, d.spec_product_id).fields)
        assert devices[0].max_drives == 12 and devices[1].max_drives == 8
        assert all(dump(db.get(m.ServerDevice, k)) == v for k, v in others.items())
        audit["after"] = {"prices": after}
        path = ROOT / "docs/数据纠偏记录" / ("Sugon_I620G15_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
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
