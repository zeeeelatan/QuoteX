"""按 StorageReview 2023-01-11 的浪潮 G7 新闻补型号。

新闻不是原厂规格表。只写入文章写明的单一机箱数字。
上一代的盘位数、内存槽和路数没有被这篇文章确认的，不写入。
NF5468G7 的 700W 与已入库官网「每颗 TDP 350W」冲突，不改。
NF5688G7 只把高度从 2U 改为文章和官网都写的 6U。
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
URL = "https://www.storagereview.com/news/inspur-g7-server-platform-supports-4th-gen-intel-xeon-processors"
METHOD = "型号精确匹配/第三方新闻"
STATUS = "第三方新闻已补/待官方规格"
BASIS = "G7平台新闻稿第四代至强"
NOTE = "StorageReview 2023-01-11 新闻，不是原厂规格表。未写明的路数、槽数、盘位和 TDP 不写入。"

NEW = [
    dict(sibling="INSP-H0371", model="TS860G7", template="T-R4-8S-D5", rack=6, sockets=8, slots=128,
         grade="高", tier="高配", machine_class="多路(4/8路)", machine_type="多路机架服务器",
         definition="文章写最高 8 路、6U、128 条 DDR5。没有盘位数和 TDP。",
         fields=[
             ("规格", "文章写明最高 8 路，6U，128 条 DDR5。面向大型核心数据库、SAP HANA 和云。"),
             ("未写入", "没有盘位数，也没有单颗 TDP。模板名是 3～4U 八路，设备高度按文章记 6U。"),
         ]),
    dict(sibling="INSP-H0025", model="i24G7", template="T-ND-2S-D5", rack=2, sockets=2, slots=16, nodes=4,
         machine_class="高密", machine_type="高密多节点",
         definition="文章写 2U 内容 4 个双路节点。每个节点 2 路、16 条 DDR5。",
         fields=[
             ("规格", "2U 内四个双路节点。每个节点最多 2 颗第四代至强、16 条 DDR5。路数和内存槽按单节点记，没有把四个节点加总。"),
             ("未写入", "没有单节点盘位数。节点数 4 记在节点槽位，不改变单节点模板的 CPU 数量。"),
         ]),
    dict(sibling="INSP-H0137", model="NF5180G7", template="T-R1-2S-D5", rack=1,
         definition="文章只写 1U 通用密度机架。三种散热是并列方案。",
         fields=[
             ("规格", "1U。风冷、冷板液冷、浸没液冷三种并列，没有写成唯一配置。"),
             ("未写入", "本段没有路数、内存槽、盘位和 TDP。平台段「1U 可放两颗 350W」没有点到这个型号，不写入。"),
         ]),
    dict(sibling="INSP-H0168", model="NF5280G7", template="T-R2-2S-D5", rack=2,
         definition="文章只写 2U 机架。",
         fields=[
             ("规格", "2U 机架。文章没有其他机箱数字。"),
             ("未写入", "没有路数、内存槽、盘位和 TDP。"),
         ]),
    dict(sibling="INSP-H0213", model="NF8260G7", template="T-R2-4S-D5",
         definition="文章写 CPU 最多 60 核、最高 100Gb 网络、4 个 2700W 冗余电源。没有 U 数和路数。",
         fields=[
             ("规格", "CPU 最多 60 核。支持多种存储配置，没有盘位数。网络最高 100Gbps。4 个 2700W 冗余电源。"),
             ("未写入", "60 核不是路数。2700W 是电源，不是 CPU TDP。没有 U 数和内存槽。价格沿用 NF8260M6 的四路模板，路数字段留空。"),
         ]),
    dict(sibling="INSP-H0153", model="NF5266G7", template="T-R2-2S-D5", rack=2,
         definition="文章只写 2U 高密存储服务器。60% 是相对上一代的性能说法。",
         fields=[
             ("规格", "2U，三层存储架构。计算性能比上一代高最多 60%。"),
             ("未写入", "没有盘位数、路数、内存槽和 TDP。"),
         ]),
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


def dump(x):
    return {c.name: getattr(x, c.name) for c in x.__table__.columns}


def attach(db, device, fields):
    sp = DeviceSpecProduct(
        batch="浪潮G7新闻_20261203", source="StorageReview",
        product_code=device.standard_id, manufacturer=device.manufacturer, series=device.series, model=device.model,
        device_category="主机", collection_result="已提取", site="StorageReview", page_url=URL,
        collect_date="2026-12-03", channel_type="第三方新闻", channel_note=NOTE,
        remark="2023-01-11 新闻。NF5468G7、NF5688G7、ORS3000S 已有更细的官网规格，不靠这篇改那些字段。",
    )
    for i, (name, value) in enumerate(fields):
        sp.fields.append(DeviceSpecField(section="新闻", field_name=name, field_value=value, sort_order=i))
    sp.field_count = len(sp.fields)
    db.add(sp)
    db.flush()
    device.spec_product_id = sp.id
    device.spec_match_method = METHOD
    return sp


def money(price):
    return [price.get("corrected_price"), price.get("full_price"), price.get("cpu_qty")]


def run(apply=False):
    assert len(METHOD) <= 32 and len(STATUS) <= 64 and len(BASIS) <= 32 and len(NOTE) <= 255
    audit = {"status": "preview", "source": URL, "models": []}
    with SessionLocal() as db:
        assert db.query(m.ServerDevice).filter(m.ServerDevice.model.in_([x["model"] for x in NEW])).count() == 0
        keep = {x.id: dump(x) for x in db.query(m.ServerDevice).all()}
        ctx = ctx_for(db)
        nums = []
        for (sid,) in db.query(m.ServerDevice.standard_id).filter(m.ServerDevice.standard_id.like("INSP-H%")).all():
            try:
                nums.append(int(sid.split("-H")[1]))
            except ValueError:
                pass
        next_num = max(nums)
        for spec in NEW:
            sibling = db.query(m.ServerDevice).filter_by(standard_id=spec["sibling"]).one()
            next_num += 1
            row = m.ServerDevice(
                standard_id=f"INSP-H{next_num:04d}",
                manufacturer=sibling.manufacturer, series=sibling.series, model=spec["model"],
                category_1=sibling.category_1, category_2=sibling.category_2, category_3=sibling.category_3,
                machine_class=spec.get("machine_class") or sibling.machine_class,
                machine_type=spec.get("machine_type") or sibling.machine_type,
                template_id=spec["template"], tier=spec.get("tier") or sibling.tier, generation="SPR",
                generation_basis=BASIS, rack_units=spec.get("rack"), cpu_sockets=spec.get("sockets"),
                memory_slots=spec.get("slots"), node_slots=spec.get("nodes"),
                device_grade=spec.get("grade") or sibling.device_grade,
                verify_status=STATUS, source_url=URL, official_definition=spec["definition"],
                correction_note=NOTE, third_party="待核",
                third_party_note="StorageReview 2023-01-11 新闻，待原厂规格表复核。",
            )
            db.add(row)
            db.flush()
            sp = attach(db, row, spec["fields"])
            got = ctx_for(db).compute_device(row, with_lines=True)
            assert got.get("corrected_price") is not None, row.model
            audit["models"].append({"standard_id": row.standard_id, "model": row.model, "spec_id": sp.id, "after": money(got)})
        target = db.query(m.ServerDevice).filter_by(standard_id="INSP-H0202").with_for_update().one()
        assert target.model == "NF5688G7" and target.rack_units == 2 and target.cpu_sockets == 2
        before = ctx.compute_device(target)
        target.rack_units = 6
        extra = "2026-12-03：新闻和已入库官网规格都写 6U，原记录 2U 已改。8×700W 是 GPU，不写入 CPU TDP。"
        target.correction_note = "；".join(x for x in [target.correction_note, extra] if x)
        sp = db.get(DeviceSpecProduct, target.spec_product_id)
        sp.fields.append(DeviceSpecField(
            section="新闻核对", field_name="高度",
            field_value="StorageReview 2023-01-11 写 NF5688G7 为 6U，并写 8 颗 700W GPU。6U 与本规格表已有高度一致，设备记录由 2U 改为 6U。700W 属于 GPU，CPU TDP 仍以官网的 350W 为准，计价字段未改。",
            sort_order=950,
        ))
        sp.field_count = len(sp.fields)
        after = ctx_for(db).compute_device(target)
        assert money(before) == money(after)
        assert target.cpu_tdp == 80 and target.memory_slots == 32 and target.max_drives == 24
        audit["models"].append({"standard_id": target.standard_id, "model": target.model, "spec_id": sp.id, "before_u": 2, "after_u": 6, "price": money(after)})
        changed = {target.id}
        assert all(dump(db.get(m.ServerDevice, k)) == v for k, v in keep.items() if k not in changed)
        path = ROOT / "docs/数据纠偏记录" / ("Inspur_G7_news_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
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
