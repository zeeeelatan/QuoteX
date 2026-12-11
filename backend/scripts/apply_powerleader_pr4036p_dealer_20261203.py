"""按成都经销商页核对宝德 PR4036P。机箱数字与已入库记录一致，不改计价字段。

该页标题配置是金牌 5115×2 / 120G 以上 / 10TB，属于这一条商品，不是另一台机器。
"""
import sys, json, argparse
from pathlib import Path
from datetime import datetime
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.database import SessionLocal
from app.models import server_pricing as m
from app.models.device_spec import DeviceSpecProduct, DeviceSpecField
from app.server_pricing.engine import PricingContext

ROOT = Path(__file__).resolve().parents[2]
URL = "http://www.server2008.cn/pinfo2281.html"
FIELDS = [
    ("来源", "成都服务器总代理商品页。型号系列 PR4036P。机箱 4U，尺寸高 178mm、宽 437mm、深 700mm。芯片组 Intel C621。"),
    ("商品配置", "这一条商品写成金牌 5115×2、内存 120G 以上、2666MT/s RDIMM、硬盘 10TB SATA。内存插槽 16，盘位栏写 36 个 3.5 寸。这些容量是商品配置，没有改内存槽和盘位。"),
    ("与已有记录", "强川页的标配是 2 颗铜牌 3106、2 根 32GB、24 块 8TB。两页商品配置不同，机箱仍是 4U、2 路、16 槽、最多 36 个 3.5 寸。档次维持入门。"),
    ("扩展与电源", "参数表写 1280W 白金电源，扩展槽 7 个。概述另写前置 24 个加后置 12 个 3.5 寸，后置最多 6 个 NVMe，可选后置 2 个 2.5 寸。1+1 冗余，可选 -48V 1010W。阵列卡写 LR382A。"),
    ("处理器", "概述写最多 2 颗至强可扩展，UPI 10.4GT/s，单颗最高 28 核，6 通道内存，16 槽最大 2TB 2666 DDR4。没有单一 TDP。"),
]


def ctx_for(db):
    return PricingContext(**{
        k: db.query(getattr(m, "Server" + v)).all()
        for k, v in [
            ("params", "PricingParam"), ("parts", "PricingPart"), ("cpu_maps", "PricingCpuMap"),
            ("templates", "PricingTemplate"), ("boms", "PricingBom"), ("brands", "PricingBrand"),
            ("adjustments", "DeviceAdjustment"),
        ]
    })


def money(price):
    return [price.get("corrected_price"), price.get("full_price"), price.get("reference_price")]


def run(apply=False):
    audit = {"status": "preview", "source": URL, "models": []}
    with SessionLocal() as db:
        device = db.query(m.ServerDevice).filter_by(standard_id="POWE-H0151").with_for_update().one()
        assert device.model == "PR4036P"
        assert device.rack_units == 4 and device.cpu_sockets == 2
        assert device.memory_slots == 16 and device.max_drives == 36 and device.generation == "SKL"
        sp = db.get(DeviceSpecProduct, device.spec_product_id)
        assert sp.page_url.startswith("https://www.qiangchuan.com/")
        before = ctx_for(db).compute_device(device)
        for i, (name, value) in enumerate(FIELDS):
            sp.fields.append(DeviceSpecField(section="经销商页核对", field_name=name, field_value=value, sort_order=960 + i))
        sp.field_count = len(sp.fields)
        extra = "2026-12-03 按 server2008.cn/pinfo2281.html 核对：机箱仍为 4U/2路/16槽/36盘。该页商品是金牌 5115×2、120G以上、10TB，未改档次和原价。"
        if extra not in (device.correction_note or ""):
            device.correction_note = "；".join(x for x in [device.correction_note, extra] if x)
        after = ctx_for(db).compute_device(device)
        assert money(before) == money(after)
        assert device.cpu_tdp is None and device.tier == "入门" and device.template_id == "T-R4-2S-D4"
        audit["models"].append({"standard_id": device.standard_id, "model": device.model, "spec_id": sp.id, "price": money(after)})
        path = ROOT / "docs/数据纠偏记录" / ("Powerleader_PR4036P_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
        path.write_text(json.dumps(audit, ensure_ascii=False, indent=2))
        if apply:
            db.commit()
            audit["status"] = "applied"
            path.write_text(json.dumps(audit, ensure_ascii=False, indent=2))
        else:
            db.rollback()
    print(json.dumps({"status": audit["status"], "audit": str(path), "models": audit["models"]}, ensure_ascii=False))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--apply", action="store_true")
    run(p.parse_args().apply)
