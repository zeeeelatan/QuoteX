"""按用户指定经销商页补入 ThinkServer TS90X 规格。默认预览回滚，--apply 提交。

页面写明的槽位和盘位上限与库内数量一致，故不改这些计价字段。
商品内存是 UDIMM，模板仍是 RDIMM，不改共享模板。12500 元不写入原价。
"""
import sys, json, argparse, hashlib
from pathlib import Path
from datetime import datetime
sys.path.insert(0, str(Path(__file__).parent))
from rebuild_oracle_configs_20261129 import dump, context
from app.database import SessionLocal
from app.models import server_pricing as m
from app.models.device_spec import DeviceSpecProduct, DeviceSpecField

ROOT = Path(__file__).resolve().parents[2]
URL = "https://www.cdlenovo.com/product/item/223.html"
EVIDENCE = ROOT / "data/device_specs/web/lenovo/TS90X_cdlenovo_223_20261201.html"
SECTION = "经销商商品参考（2026-12-01）"
FIELDS = [
    ("来源性质", "强川科技经销商商品页，不是联想产品指南。短介绍写「至强三代」，产品概述写 Rocket Lake，参数表是至强 E-2324G。以参数表为准，不把「三代」理解成第三代至强可扩展。"),
    ("商品处理器", "英特尔至强 E-2324G 3.1GHz，8M 缓存，4C/4T，Turbo (65W)，3200 MT/s。标配 1 颗，处理器插槽数 1 颗。65W 是这颗 CPU，不改库内 95W。计价仍用模板入门 CPU-E-2224，不是本页 E-2324G。"),
    ("芯片组", "参数表写 Intel C256。"),
    ("商品内存与插槽", "本页商品为 2 根 32GB DDR4 3200MHz Non-ECC UDIMM，合计 64GB。插槽原文：最多 4 个 UDIMM，最大 128GB，支持 DDR4 3200 ECC/Non-ECC 的 8GB、16GB、32GB。库内 4 槽与此数量一致。计价模板用的是 RDIMM，与本页 UDIMM 不是同一种内存，不改共享模板。"),
    ("硬盘上限与商品盘", "最大支持 4 块：3 个 3.5 英寸非热插拔 HDD 加 1 个 2.5 英寸非热插拔 HDD；3.5 英寸托架可混用 2.5 英寸 SSD 和 3.5 英寸 SATA；另支持 M.2 PCIe SSD 和一个薄型光驱。本页商品是 3 块 4TB 7.2K SATA 3.5 英寸有线硬盘。库内 4 盘与盘位数量一致，不含 M.2，也不能理解成 4 个同规格 3.5 英寸。"),
    ("阵列卡", "本页配置的阵列卡是 ThinkSystem RAID 5350-8i PCIe 12Gb，RAID 0、1、5、10。同页还有 16GB、奔腾等其他配置，不能证明每台都带这块卡。名称用了 ThinkSystem。"),
    ("网络", "一个 1Gbps RJ-45，控制器 Intel i219-LM。后置接口另写 1 个 1GbE。"),
    ("接口原文", "正面：电源按钮（LED）、2 个 USB 3.2 G2、2 个 USB 3.2 G1、1 个 Type-C 3.2 G2、音频。后面：4 个 USB 3.2 G1、2 个 DP（可选转 VGA 或 HDMI）、1 个 COM、1 个 1GbE、1 个音频输出。"),
    ("扩展槽", "以参数表为准：插槽 1 为 PCI Express 3.0 x16，插槽 2 为 PCI Express 3.0 x1，插槽 3 为 PCI Express 3.0 x4。概述写的 PCIe 4.0 x16 不采用。"),
    ("管理与安全", "概述写英特尔 AMT，以及 SGX。参数表没有管理芯片条目，不作为已确认能力。"),
    ("电源", "1 个 250 瓦、80 PLUS 铜牌电源。不能按冗余双电源计价。"),
    ("外形尺寸重量", "立式服务器。高度 376 毫米，宽度 165 毫米，深度 328 毫米。最大重量 11.2 千克。页面未写 U 数，不填机架高度。"),
    ("操作系统与保修", "页面列 Windows 10、CentOS 8.4、Ubuntu 20.04.3、Redhat 8.5，无认证清单。保修为三年全国上门现场有限保修，下一工作日 9x5。"),
    ("商品价格", "本配置参考价 12,500 元，不写入原价。同页另有 TS90X 的 9,700 元和 7,320 元配置，价格随配置变化。"),
]
KEEP = ("cpu_sockets", "memory_slots", "max_drives", "cpu_tdp", "template_id", "original_price", "generation", "rack_units")


def run(apply=False):
    text = EVIDENCE.read_text(encoding="utf-8")
    assert "E-2324G" in text and "C256" in text and "最多 4 个 UDIMM" in text
    assert "PCI Express 3.0 x16" in text and "PCIe 4.0" in text
    audit = {
        "status": "preview", "source": URL, "evidence": str(EVIDENCE),
        "sha256": hashlib.sha256(EVIDENCE.read_bytes()).hexdigest(), "fields": FIELDS,
    }
    with SessionLocal() as db:
        d = db.query(m.ServerDevice).filter_by(standard_id="LNV-H0335").with_for_update().one()
        assert d.model == "ThinkServer TS90X" and d.spec_product_id is None
        assert not db.query(DeviceSpecProduct).filter(
            DeviceSpecProduct.manufacturer == "联想/Lenovo",
            DeviceSpecProduct.model.in_(["ThinkServer TS90X", "TS90X"]),
        ).count()
        before = context(db).compute_device(d, with_lines=True)
        audit["before"] = {"device": dump(d), "price": before}
        kept = {k: getattr(d, k) for k in KEEP}
        others = {x.id: dump(x) for x in db.query(m.ServerDevice).filter(m.ServerDevice.id != d.id)}
        sp = DeviceSpecProduct(
            batch="联想经销商补采_20261201", source="用户指定经销商商品页", product_code=d.standard_id,
            manufacturer=d.manufacturer, series=d.series, model=d.model, device_category="主机",
            collection_result="已补采/第三方参数待核", site="cdlenovo.com（经销商）",
            page_url=URL, collect_date="2026-12-01", channel_type="第三方经销商",
            channel_note="强川商品页。4 槽 UDIMM 与 3×3.5+1×2.5 为页面上限；扩展槽以参数表 PCIe 3.0 为准。不改模板。",
            remark="主证据为 cdlenovo item/223 归档。12500 元不入库。模板内存仍是 RDIMM，与页面 UDIMM 不一致。",
        )
        for i, (name, value) in enumerate(FIELDS):
            sp.fields.append(DeviceSpecField(section=SECTION, field_name=name, field_value=value, sort_order=i))
        sp.field_count = len(sp.fields)
        db.add(sp)
        db.flush()
        d.spec_product_id = sp.id
        d.spec_match_method = "经销商商品页/型号匹配"
        d.source_url = URL
        d.verify_status = "经销商规格已补/UDIMM待核"
        d.official_definition = "单路立式塔式，芯片组 C256；本页商品为至强 E-2324G、64GB UDIMM、3块4TB。页面写明最多4个UDIMM、4盘（3×3.5+1×2.5）。"
        d.generation_basis = "本页E-2324G印证"
        d.chassis_note = "非热插拔。最多3个3.5英寸加1个2.5英寸，3.5托架可混插2.5 SSD，另有M.2和薄光驱。4盘不含M.2。单250W铜牌，无冗余电源。页面未标U数。"
        d.correction_note = (d.correction_note or "") + "；2026-12-01按强川商品页 item/223 归档。E-2324G/C256 印证既有代际 E，不把 65W 写成平台 TDP，不把 12500 元写入原价。内存槽 4 与盘位 4 与页面上限数量一致，但页面是 UDIMM、盘位为 3×3.5+1×2.5；共享模板仍为 RDIMM，未改。扩展槽以参数表为准：PCIe 3.0 x16 / x1 / x4；概述中的 PCIe 4.0 不采用。"
        db.flush()
        after = context(db).compute_device(d, with_lines=True)
        assert all(getattr(d, k) == v for k, v in kept.items())
        assert after["corrected_price"] == before["corrected_price"]
        assert after["anchor_price"] == before["anchor_price"]
        assert len(sp.fields) == len(FIELDS)
        assert len(sp.channel_note) <= 255
        assert all(dump(db.get(m.ServerDevice, k)) == v for k, v in others.items())
        audit["after"] = {"device": dump(d), "spec": dump(sp), "price": after}
        path = ROOT / "docs/数据纠偏记录" / ("Lenovo_TS90X_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
        path.write_text(json.dumps(audit, ensure_ascii=False, indent=2, default=str))
        if apply:
            db.commit()
            audit["status"] = "applied"
            path.write_text(json.dumps(audit, ensure_ascii=False, indent=2, default=str))
        else:
            db.rollback()
    print(json.dumps({
        "status": audit["status"], "model": audit["after"]["device"]["model"],
        "spec_id": audit["after"]["spec"]["id"], "fields": len(FIELDS),
        "price": audit["after"]["price"]["corrected_price"], "audit": str(path),
    }, ensure_ascii=False))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--apply", action="store_true")
    run(p.parse_args().apply)
