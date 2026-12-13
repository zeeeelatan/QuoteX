"""将主机库误归工控机的串口/KVM/NTP 迁入其他设备库，并归档主机原行。

只读不动 device_spec_product。运行前应已 pg_dump 备份。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from alembic import command
from alembic.config import Config
from sqlalchemy import text

from app.database import SessionLocal
from app.models.other_pricing import OtherDevice, OtherPricingBrand
from app.models.server_pricing import ServerDevice
from app.other_pricing.engine import load_other_context


# 主机库 id → 迁移规格（负责人已定）
MIGRATE = [
    {
        "server_id": 228,
        "standard_id": "OTH-00129",
        "manufacturer": "Cyclades/Cyclades",
        "series": "AlterPath",
        "model": "AlterPath ACS16-DAC",
        "alias": "AlterPath ACS16 DAC",
        "other_family": "串口管理器",
        "template_id": "T-SER-16",
        "category_3": "串口管理器",
        "verified_subclass": "串口控制台服务器",
        "port_count": 16.0,
        "port_spec": "16x RS232 RJ-45",
        "remote_users": None,
        "rack_units": 1.0,
        "form_factor": "1U",
        "official_definition": "串口控制台服务器",
        "classify_basis": "规格 16x RS232；经销商 Advanced Console Server；迁自主机库 CYCL-H0001",
        "source_grade": "经销商",
        "expected_std": 18500,
    },
    {
        "server_id": 353,
        "standard_id": "OTH-00130",
        "manufacturer": "力登/Raritan",
        "series": "DKX",
        "model": "DKX2-464",
        "alias": None,
        "other_family": "KVM切换器",
        "template_id": "T-KVM-IP-ENT",
        "category_3": "KVM切换器",
        "verified_subclass": "数字IP-KVM旗舰多用户",
        "port_count": 64.0,
        "port_spec": "64 KVM ports",
        "remote_users": 4.0,
        "rack_units": 2.0,
        "form_factor": "2U",
        "official_definition": "Dominion KX II 64口 / 4远程用户 IP-KVM",
        "classify_basis": "Raritan KX II 数据手册；迁自主机库 RARI-H0001",
        "source_grade": "厂商手册",
        "expected_std": 159600,
    },
    {
        "server_id": 354,
        "standard_id": "OTH-00131",
        "manufacturer": "力登/Raritan",
        "series": "DKX",
        "model": "DKX3-116",
        "alias": None,
        "other_family": "KVM切换器",
        "template_id": "T-KVM-IP-STD",
        "category_3": "KVM切换器",
        "verified_subclass": "数字IP-KVM标准",
        "port_count": 16.0,
        "port_spec": "16 KVM ports",
        "remote_users": 1.0,
        "rack_units": 1.0,
        "form_factor": "1U",
        "official_definition": "Dominion KX III 16口 / 1远程用户 IP-KVM",
        "classify_basis": "Raritan KX III 数据手册；迁自主机库 RARI-H0002",
        "source_grade": "厂商手册",
        "expected_std": 35700,
    },
    {
        "server_id": 355,
        "standard_id": "OTH-00132",
        "manufacturer": "北斗邦泰/BDSTAR TIME",
        "series": "T600",
        "model": "T600-LBDRBP",
        "alias": None,
        "other_family": "NTP时钟设备",
        "template_id": "T-NTP-ENT",
        "category_3": "NTP时钟设备",
        "verified_subclass": "铷原子钟 NTP 授时服务器",
        "port_count": None,
        "port_spec": "6xRJ45 + 4xSFP+",
        "remote_users": None,
        "rack_units": 2.0,
        "form_factor": "2U",
        "oscillator_grade": "铷原子钟",
        "protocol_spec": "NTP v2/v3/v4；SNTP",
        "power_redundancy": "双路冗余",
        "official_definition": "NTP 网络时间服务器（铷钟）",
        "classify_basis": "北斗邦泰官网 T600-LBDRBP；迁自主机库 BDST-H0001",
        "source_grade": "官网",
        "expected_std": 112000,
    },
    {
        "server_id": 859,
        "standard_id": "OTH-00133",
        "manufacturer": "中舰博海/ZJBH",  # 负责人定：对齐其他库写法，与 NC632-220V 分两条
        "series": "NC",
        "model": "NC632-32M",
        "alias": "康海/CanHigher NC632-32M",
        "other_family": "串口管理器",
        "template_id": "T-SER-48",
        "category_3": "串口管理器",
        "verified_subclass": "32口机架串口服务器",
        "port_count": 32.0,
        "port_spec": "32× RS-232/422/485 RJ45",
        "remote_users": None,
        "rack_units": 1.0,
        "form_factor": "1U",
        "official_definition": "NC632 系列 32 口串口通讯服务器",
        "classify_basis": "bbsea NC632 规格；原主机库厂商康海，迁入对齐中舰博海/ZJBH；与 OTH-00109 NC632-220V 分两条",
        "source_grade": "经销商",
        "expected_std": 34500,
    },
]


def ensure_migrations() -> None:
    ini = ROOT / "alembic.ini"
    cfg = Config(str(ini))
    command.upgrade(cfg, "head")


def ensure_cyclades_brand(db) -> None:
    """Cyclades 并入维谛/Avocent 梯队：新增独立品牌行（精确匹配 manufacturer），系数 1.15。

    不做别名映射：other 引擎 get_brand_coef 只按 manufacturer 精确查表，无别名机制；
    保留设备厂商名为 Cyclades/Cyclades（历史型号），单独加品牌行与 Avocent 同档。
    """
    name = "Cyclades/Cyclades"
    existing = db.query(OtherPricingBrand).filter(OtherPricingBrand.manufacturer == name).first()
    if existing:
        existing.coefficient = 1.15
        existing.tier_label = "国际一线"
        existing.note = "Avocent 收购 Cyclades；与维谛/Avocent 同档 1.15（2026-12-13 迁库）"
        return
    max_sort = db.execute(text("SELECT COALESCE(MAX(sort_order), 0) FROM other_pricing_brand")).scalar() or 0
    db.add(OtherPricingBrand(
        sort_order=int(max_sort) + 1,
        manufacturer=name,
        tier_label="国际一线",
        coefficient=1.15,
        note="Avocent 收购 Cyclades；与维谛/Avocent 同档 1.15（2026-12-13 迁库）",
    ))


def inv_id_for(db, model: str, alias: str | None) -> int | None:
    for cand in filter(None, [model, alias]):
        row = db.execute(
            text("SELECT id FROM device_inventory WHERE model_number = :m LIMIT 1"),
            {"m": cand},
        ).first()
        if row:
            return int(row[0])
    return None


def main() -> None:
    ensure_migrations()
    db = SessionLocal()
    try:
        ensure_cyclades_brand(db)

        max_sid = db.execute(
            text("SELECT MAX(CAST(SUBSTRING(standard_id FROM 5) AS INT)) "
                 "FROM other_device WHERE standard_id ~ '^OTH-[0-9]+$'")
        ).scalar() or 0
        if max_sid >= 129:
            # 幂等：若目标号已存在则跳过新建
            pass
        max_seq = db.execute(text("SELECT COALESCE(MAX(seq_no), 0) FROM other_device")).scalar() or 0

        results = []
        for i, spec in enumerate(MIGRATE):
            srv = db.get(ServerDevice, spec["server_id"])
            if srv is None:
                raise RuntimeError(f"server_device id={spec['server_id']} 不存在")

            existing = db.query(OtherDevice).filter(OtherDevice.standard_id == spec["standard_id"]).first()
            if existing is None:
                # 防撞：型号已在其他库
                dup = db.query(OtherDevice).filter(
                    OtherDevice.model == spec["model"],
                    OtherDevice.manufacturer == spec["manufacturer"],
                ).first()
                if dup:
                    raise RuntimeError(f"其他库已有 {spec['manufacturer']} {spec['model']} -> {dup.standard_id}")

                od = OtherDevice(
                    seq_no=int(max_seq) + 1 + i,
                    standard_id=spec["standard_id"],
                    inv_id=inv_id_for(db, spec["model"], spec.get("alias")),
                    manufacturer=spec["manufacturer"],
                    series=spec["series"],
                    model=spec["model"],
                    alias=spec.get("alias") or srv.alias,
                    category_3=spec["category_3"],
                    verified_subclass=spec["verified_subclass"],
                    other_family=spec["other_family"],
                    template_id=spec["template_id"],
                    original_price=srv.original_price,
                    official_definition=spec["official_definition"],
                    classify_basis=spec["classify_basis"],
                    verify_status="迁移待核",
                    rack_units=spec.get("rack_units"),
                    form_factor=spec.get("form_factor"),
                    port_count=spec.get("port_count"),
                    port_spec=spec.get("port_spec"),
                    remote_users=spec.get("remote_users"),
                    oscillator_grade=spec.get("oscillator_grade"),
                    protocol_spec=spec.get("protocol_spec"),
                    power_redundancy=spec.get("power_redundancy"),
                    source_grade=spec.get("source_grade"),
                    source_url=srv.source_url if srv.source_url and srv.source_url != "经验补全" else None,
                    spec_product_id=srv.spec_product_id,
                    spec_match_method=srv.spec_match_method,
                    is_archived=False,
                )
                # 优先用规格页 URL
                page = db.execute(
                    text("SELECT page_url FROM device_spec_product WHERE id = :id"),
                    {"id": srv.spec_product_id},
                ).scalar()
                if page:
                    od.source_url = page
                db.add(od)
                target_sid = spec["standard_id"]
            else:
                target_sid = existing.standard_id

            srv.is_archived = True
            srv.archive_reason = f"已迁至其他设备库 {target_sid}"
            if "迁出其他库" not in (srv.correction_note or ""):
                note = (srv.correction_note or "").rstrip("；")
                srv.correction_note = (
                    f"{note}；2026-12-13 迁出其他库 {target_sid}" if note else f"2026-12-13 迁出其他库 {target_sid}"
                )
            results.append((spec, target_sid, srv.id))

        db.commit()

        ctx = load_other_context(db)
        print("=== brand Cyclades ===")
        b = ctx.brands.get("Cyclades/Cyclades")
        print(b.manufacturer if b else None, b.coefficient if b else None)

        print("=== recompute ===")
        ok = True
        for spec, sid, _ in results:
            d = db.query(OtherDevice).filter(OtherDevice.standard_id == sid).first()
            r = ctx.compute_device(d)
            exp = spec["expected_std"]
            got = r["standard_price"]
            match = got == exp
            ok = ok and match
            print(
                f"{sid} {d.model} tpl={d.template_id} coef={r['brand_coef']} "
                f"std={got} full={r['full_price']} expected={exp} ok={match} "
                f"orig={d.original_price} ports={d.port_count} mfr={d.manufacturer}"
            )

        print("=== archived servers ===")
        for spec, sid, sid_srv in results:
            s = db.get(ServerDevice, sid_srv)
            print(s.id, s.model, s.is_archived, s.archive_reason)

        if not ok:
            raise SystemExit("价格复算与预览不一致")
        print("DONE")
    finally:
        db.close()


if __name__ == "__main__":
    main()
