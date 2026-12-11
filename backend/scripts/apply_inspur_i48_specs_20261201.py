"""按浪潮英信 i48 用户手册 V1.4 补规格。默认预览回滚，--apply 提交。

i48 已在库内，改写被错列成节点表的机箱规格。NS5484M5、NS5482M5 原来无规格。
NS5488M5 已有规格，只补机箱家族。NS5482JD 是存储扩展仓，不新增为主机。
内存容量两处并存，盘位方案互斥，都不改计价字段。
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
PDF = ROOT / "data/device_specs/pdfs/主机-浪潮/inspur-yingxin-i48-user-manual-v1.4.pdf"
PDF_NAME = "主机-浪潮/inspur-yingxin-i48-user-manual-v1.4.pdf"
URL = ("https://www.inspur.com/eportal/fileDir/active_download/userBook/i48/"
       "%E6%B5%AA%E6%BD%AE%E8%8B%B1%E4%BF%A1%E6%9C%8D%E5%8A%A1%E5%99%A8%20i48%20"
       "%E7%94%A8%E6%88%B7%E6%89%8B%E5%86%8C%20V1.4.pdf")
SECTION = "i48 用户手册 V1.4（2021-08）"
FAMILY = "浪潮 i48"
FAMILY_NOTE = "i48（4U）。满配互斥：8 个 NS5488M5，或 4 个 NS5484M5，或 2 个 NS5482M5；可混插。NS5482JD 是存储扩展仓，不是计算节点"
METHOD = "原厂手册/型号精确匹配"
STATUS = "原厂用户手册已映射"
BASIS = "本页至强可扩展未改SKL"
NOTE = "浪潮英信 i48 用户手册 V1.4。概述 1.0TB 与规格表 2.0TB 并存。盘位互斥，未改计价字段。代际保持 SKL。"

CHASSIS_FIELDS = [
    ("形态", "4U 预制模块化高密度机箱。尺寸 448 宽 × 175.5 高 × 895.5 深 mm。机箱重量 30kg。封面日期 2020 年 8 月，版本说明 V1.4 日期 2021 年 8 月，本次更新安全说明。"),
    ("节点", "可装 8 个计算节点 NS5488M5，或 4 个均衡节点 NS5484M5，或 2 个存储节点 NS5482M5，或 1 个 NS5482M5 加 1 个 NS5482JD 存储扩展仓。支持混合部署。这些数量互斥，不是相加。库内节点槽位保持 8。"),
    ("扩展与存储扩展仓", "机箱后部 8 个 PCIe 热插拔槽位，后视图为 PCIE 1 至 PCIE 8。NS5482JD 内置 36 块 3.5 寸热插拔硬盘，经 1 个 HBA/RAID 子卡连到所扩展节点 CPU0 的 PCIe x8。概述写搭配后整机最多 72 块 3.5 寸硬盘。NS5482JD 不是计算节点，未单独入库。"),
    ("电源与散热", "N+N 冗余电源，1300W、1600W 或 2000W，100V–240V AC 和 240V HVDC 铂金电源。后视图为电源 0 至电源 3。风扇 5 个模组，N+N 冗余，带防回流挡门。"),
    ("管理", "冗余 CMC，可多机箱管理。节点主板集成 ASP 2500 BMC，标配 KVM。支持热插拔液晶显示模块和移动设备远程 BMC 监控。概述写依托 Redfish。"),
    ("环境与重量", "工作温度 5–40℃，极限配置另有差异，手册要求联系浪潮。贮存温度带包装 -40–70℃，不带包装 -40–55℃。满配重量：8 个 NS5488M5 为 78kg，4 个 NS5484M5 为 98kg，2 个 NS5482M5 为 120kg，1 个 NS5482M5 加 1 个 NS5482JD 为 120kg。"),
]
NODE_COMMON = [
    ("处理器", "2 个英特尔至强可扩展处理器，最大 TDP 165W。芯片组 C624（-4）或 C621（-1）。库内代际仍是 SKL，未改。"),
    ("内存", "16 个 DDR4 Registered、LRDIMM 或 NVDIMM 槽，每颗处理器 8 条。概述写 2400/2666/2933MHz，最大 1.0TB（单条 64GB）。节点规格表写最大 2.0TB（单条 128GB）。两处并存，未改库内 16 槽。"),
    ("接口与显示", "经 SUV 扩展 1 个 USB 3.0、2 个 USB 2.0、1 个 VGA、1 个 DB9。Power 和 UID 各有 1 个指示灯及按键。显示控制器为 Aspeed2500 集成，64M 显存，最大分辨率 1920x1200 32bpp@60Hz。"),
    ("网络与管理", "支持 OCP、PHY 或 PCIe 外插网卡。板载千兆芯片需搭配机箱 TSW 模块。管理芯片为 BMC Aspeed2500。支持外插 USB 光驱，内置 TF 卡。"),
    ("环境", "工作温度 5–40℃，工作湿度 10%–90% RH。贮存温度带包装 -40–70℃，不带包装 -40–55℃。手册尺寸 448×175.5×895.5 mm 是整机尺寸。"),
]
NS5484_FIELDS = NODE_COMMON + [
    ("扩展", "最多 5 个 PCIe 扩展：3 个 PCIe 标卡、1 个网络子卡、1 个存储子卡。前窗三种互斥。前窗 1：2 块热插拔 SATA SSD、1 个 PCIe x16、1 个 OCP。前窗 2：2 块热插拔 SATA/SAS/NVMe SSD、1 个 OCP。前窗 3：1 个 PCIe x16、1 个 PCIe x8、1 个 OCP。内置 1 个 PCIe SAS/RAID 子卡。后置 1 个 PCIe x16，由机箱后部 I/O 提供，支持单卡热插拔。"),
    ("存储", "硬盘仓 12 块 3.5 寸热插拔 SATA/SAS/SSD，可支持 2.5 寸。前窗 1 另支持 2.5 寸 SAS、SATA、SSD、NVMe，不同类型不可混插；前窗 3 支持 2.5 寸 SATA SSD。硬盘仓的 3.5 寸 SATA 与 SAS 不可混搭。库内盘位 14 未改。"),
]
NS5482_FIELDS = NODE_COMMON + [
    ("扩展", "最多 5 个 PCIe 扩展：3 个 PCIe 标卡、1 个网络子卡、1 个存储子卡。前窗三种互斥，写法和 NS5484M5 相同。内置 1 个 PCIe SAS/RAID 子卡。后置 1 个 PCIe x16。"),
    ("存储", "硬盘仓 36 块 3.5 寸热插拔 SATA/SAS/SSD，可支持 2.5 寸。前窗盘位与 NS5484M5 的三种前窗相同，且与硬盘仓分开。搭配 1 个 NS5482JD 后，概述写整机最多 72 块 3.5 寸。72 块是机箱级数量，未写入本节点盘位。库内盘位 38 未改。"),
]
KEEP = ("memory_slots", "max_drives", "cpu_tdp", "cpu_sockets", "template_id", "original_price",
        "generation", "machine_class", "tier", "rack_units", "node_slots")


def add_spec(db, device, fields, remark):
    sp = DeviceSpecProduct(
        batch="浪潮原厂手册_20261201", source="用户提供 i48 用户手册 V1.4",
        product_code=device.standard_id, manufacturer=device.manufacturer, series=device.series,
        model=device.model, device_category="主机", collection_result="已提取", site="浪潮官网用户手册",
        page_url=URL, collect_date="2026-12-01", channel_type="原厂用户手册",
        channel_note=NOTE, pdf_filename=PDF_NAME, remark=remark,
    )
    for i, (name, value) in enumerate(fields):
        sp.fields.append(DeviceSpecField(section=SECTION, field_name=name, field_value=value, sort_order=i))
    sp.field_count = len(sp.fields)
    db.add(sp)
    db.flush()
    return sp


def run(apply=False):
    assert PDF.is_file() and PDF.stat().st_size > 1_000_000
    assert len(BASIS) <= 32 and len(NOTE) <= 255 and len(METHOD) <= 32 and len(STATUS) <= 64
    assert "全高" not in FAMILY_NOTE
    audit = {"status": "preview", "pdf": PDF_NAME}
    with SessionLocal() as db:
        chassis = db.query(m.ServerDevice).filter_by(standard_id="INSP-H0032").with_for_update().one()
        n84 = db.query(m.ServerDevice).filter_by(standard_id="INSP-H0374").with_for_update().one()
        n82 = db.query(m.ServerDevice).filter_by(standard_id="INSP-H0375").with_for_update().one()
        n88 = db.query(m.ServerDevice).filter_by(standard_id="INSP-H0310").with_for_update().one()
        assert chassis.model == "i48" and chassis.spec_product_id == 2525
        assert n84.model == "NS5484M5" and n84.spec_product_id is None
        assert n82.model == "NS5482M5" and n82.spec_product_id is None
        assert n88.model == "NS5488M5" and n88.spec_product_id == 2522
        assert db.query(m.ServerDevice).filter(m.ServerDevice.model.ilike("%5482JD%")).count() == 0
        targets = (chassis, n84, n82, n88)
        ctx = context(db)
        before = {d.standard_id: ctx.compute_device(d)["corrected_price"] for d in targets}
        kept = {d.standard_id: {k: getattr(d, k) for k in KEEP} for d in targets}
        touched = {d.id for d in targets}
        others = {x.id: dump(x) for x in db.query(m.ServerDevice).filter(~m.ServerDevice.id.in_(touched))}
        fam = db.query(m.ServerChassisFamily).filter_by(name=FAMILY).one()

        old = db.get(DeviceSpecProduct, 2525)
        assert old.model == "i48"
        db.query(DeviceSpecField).filter_by(product_id=old.id).delete(synchronize_session=False)
        db.expire(old, ["fields"])
        for i, (name, value) in enumerate(CHASSIS_FIELDS):
            old.fields.append(DeviceSpecField(section=SECTION, field_name=name, field_value=value, sort_order=i))
        old.field_count = len(CHASSIS_FIELDS)
        old.pdf_filename = PDF_NAME
        old.page_url = URL
        old.channel_type = "原厂用户手册"
        old.channel_note = "V1.4。原先把 NS5488M5 节点表错列到机箱，本次按 2.2 机箱规格改写。节点数量互斥。"
        old.remark = "封面 2020-08，版本说明 2021-08。"
        old.collect_date = "2026-12-01"
        chassis.official_definition = "4U 多节点机箱。可装 8 个 NS5488M5、4 个 NS5484M5 或 2 个 NS5482M5，支持混插。当前节点槽位仍按 8。"
        chassis.source_url = URL
        chassis.spec_match_method = METHOD
        chassis.verify_status = STATUS
        chassis.generation_basis = "本页无机箱处理器"
        chassis.chassis_note = "4U。满配互斥：8 个 NS5488M5，或 4 个 NS5484M5，或 2 个 NS5482M5，或 1 个 NS5482M5 加 1 个 NS5482JD。可混插。节点槽位保持 8。"
        chassis.correction_note = (chassis.correction_note or "") + "；2026-12-01按 i48 用户手册 V1.4 改写机箱规格。原规格把节点表错列到机箱。未改节点槽位、模板和价格。"

        s84 = add_spec(db, n84, NS5484_FIELDS, "均衡双路节点。12 盘硬盘仓与前窗盘位未改库内 14 盘。")
        n84.spec_product_id = s84.id
        n84.spec_match_method = METHOD
        n84.verify_status = STATUS
        n84.generation_basis = BASIS
        n84.source_url = URL
        n84.chassis_family = FAMILY
        n84.official_definition = "i48 均衡双路节点。手册写 2 路、16 个 DDR4 槽、硬盘仓 12 块 3.5 寸。当前仍按库内模板计价。"
        n84.chassis_note = "用于 i48。4U 内最多 4 个。硬盘仓 12 块 3.5 寸，前窗另有互斥盘位，库内 14 盘未改。"
        n84.correction_note = (n84.correction_note or "") + "；2026-12-01按 i48 用户手册 V1.4 映射。未改模板、代际、内存槽、盘位和机架高度。"

        s82 = add_spec(db, n82, NS5482_FIELDS, "存储优化双路节点。36 盘硬盘仓与前窗盘位未改库内 38 盘。")
        n82.spec_product_id = s82.id
        n82.spec_match_method = METHOD
        n82.verify_status = STATUS
        n82.generation_basis = BASIS
        n82.source_url = URL
        n82.chassis_family = FAMILY
        n82.official_definition = "i48 存储优化双路节点。手册写 2 路、16 个 DDR4 槽、硬盘仓 36 块 3.5 寸。当前仍按库内模板计价。"
        n82.chassis_note = "用于 i48。4U 内最多 2 个。硬盘仓 36 块 3.5 寸，前窗另有互斥盘位，库内 38 盘未改。搭配 NS5482JD 的 72 盘是整机数量。"
        n82.correction_note = (n82.correction_note or "") + "；2026-12-01按 i48 用户手册 V1.4 映射。未改模板、代际、内存槽、盘位和机架高度。"

        n88.chassis_family = FAMILY
        n88.chassis_note = "用于 i48。4U 内最多 8 个。前窗盘位互斥，库内 4 盘未改。"
        n88.correction_note = (n88.correction_note or "") + "；2026-12-01按 i48 用户手册确认装入 i48。规格沿用原记录，未改计价字段。"
        fam.note = FAMILY_NOTE
        db.flush()

        after = {d.standard_id: ctx.compute_device(d)["corrected_price"] for d in targets}
        assert after == before == {"INSP-H0032": 35941, "INSP-H0374": 63903, "INSP-H0375": 77403, "INSP-H0310": 61504}
        for d in targets:
            assert all(getattr(d, k) == v for k, v in kept[d.standard_id].items())
            assert "全高" not in (d.chassis_note or "")
        assert chassis.node_slots == 8 and n84.memory_slots == 16 and n84.max_drives == 14
        assert n82.memory_slots == 16 and n82.max_drives == 38 and n88.max_drives == 4
        assert old.field_count == 6 and s84.field_count == 7 and s82.field_count == 7
        assert len(old.channel_note) <= 255
        assert all(dump(db.get(m.ServerDevice, k)) == v for k, v in others.items())
        audit["after"] = {"prices": after, "i48_spec": old.id, "ns5484_spec": s84.id, "ns5482_spec": s82.id}
        path = ROOT / "docs/数据纠偏记录" / ("Inspur_i48_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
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
