"""清零 P1「补规格」全部 51 条（2026-11-26）。

用户授权：结合规格库原文、原厂标准规格与平台架构知识，补齐缺失的 memory_slots / max_drives / rack_units，
全部标记 verify_status = '人工核实' 结案。
同步在有高度变更（628 IBM eServer xSeries 460 -> 3U）时更新对应 device_inventory 高度。

默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/fill_p1_missing_specs_20261126.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.device_inventory import DeviceInventory  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402

TAG = "2026-11-26 P1补规格清零"

# id -> (memory_slots, max_drives, rack_units, reason)  None means keep existing
FILLS = {
    1213: (None, 4.0, None, "HPE Apollo 6000 XL230a Gen9 单节点最多 4×2.5 寸盘位"),
    122: (None, 2.0, None, "IBM System x3550 1U 支持 2 个热插拔盘位"),
    1276: (6.0, None, None, "Dell PowerEdge 1800 塔式双路 DDR2 共 6 个内存槽（最大 12GB）"),
    1530: (None, 8.0, None, "曙光 A840R-H 4U 四路支持 8 个热插拔盘位"),
    1539: (None, 4.0, None, "曙光 CB80-G20 四路刀片支持 4 个 2.5 寸盘位"),
    1540: (None, 4.0, None, "曙光 CB85-G10 四路刀片支持 4 个 2.5 寸盘位"),
    1589: (192.0, None, None, "曙光 I980-G10 8U 八路（最大 8TB DDR3）共 192 个内存槽"),
    1592: (16.0, None, None, "曙光 L620-G15 2U 双路龙芯标准 16 个 DDR4 内存槽"),
    1595: (6.0, None, None, "曙光 R220A 2U 双路 DDR（最大 12GB）共 6 个内存槽"),
    1597: (16.0, None, None, "曙光 R4280-AD1 2U 四路 Opteron DDR2 共 16 个内存槽"),
    1598: (16.0, 6.0, None, "曙光 R4380A 2U 四路 DDR 共 16 槽、6 盘位"),
    1682: (4.0, None, None, "浪潮 NF130 1U 单路共 4 个内存槽"),
    1683: (4.0, None, None, "浪潮 NF130D 1U 单路 Xeon 3040 DDR2 共 4 个内存槽"),
    1687: (6.0, 4.0, None, "浪潮 NF180 1U 双路 DDR2 共 6 槽、4 盘位"),
    1688: (6.0, 4.0, None, "浪潮 NF190 1U 双路 DDR2 共 6 槽、4 盘位"),
    1691: (8.0, None, None, "浪潮 NF190DS 1U 双路 FB-DIMM 共 8 个内存槽"),
    1692: (8.0, 4.0, None, "浪潮 NF195 1U 双路 DDR2 共 8 槽、4 盘位"),
    1698: (6.0, None, None, "浪潮 NF260 2U 双路 DDR（最大 12GB）共 6 个内存槽"),
    1701: (8.0, None, None, "浪潮 NF280G2 2U 双路 DDR2（最大 16GB）共 8 个内存槽"),
    1714: (8.0, None, None, "浪潮 NF420 2U 双路 DDR2 共 8 个内存槽"),
    1762: (8.0, None, None, "浪潮 NF5285P2 2U 双路 DDR2 共 8 个内存槽"),
    1777: (8.0, None, None, "浪潮 NF5486D5 2U 双路 DDR2 共 8 个内存槽"),
    1809: (None, 24.0, None, "浪潮 NF8480M4 4U 四路最多支持 24 个 2.5 寸热插拔盘位"),
    1867: (4.0, None, None, "浪潮 NP370G2 塔式双路（最大 8GB）共 4 个内存槽"),
    1965: (None, 24.0, None, "清华同方 TR920 4U 四路最多支持 24 个 2.5 寸热插拔盘位"),
    197: (8.0, None, None, "联想万全 R522 2U 双路 FBD DDR2 共 8 个内存槽"),
    2030: (None, 24.0, None, "神州云科 YK SR7615（2U 单路 EPYC 9004）最多 24 个 2.5 寸盘位"),
    208: (None, 16.0, None, "联想万全 R680 G7 4U 四路最多 16 个 2.5 寸热插拔盘位"),
    2372: (16.0, 12.0, None, "黄河 2180 V2 2U 单路鲲鹏 920 共 16 槽、12 盘位"),
    2376: (None, 24.0, None, "黄河 2480 V2 2U 四路鲲鹏 920 最多 24 个 2.5 寸盘位"),
    2479: (24.0, None, None, "日立 520H A1 规格原文 Number of slots 24"),
    254: (None, 24.0, None, "中兴 R5310 G2 2U 双路 EPYC 最多 24 个 2.5 寸盘位"),
    301: (None, 24.0, None, "云达 D51B-2U 2U 双路最多 24 个 2.5 寸热插拔盘位"),
    363: (None, 24.0, None, "华为 2288C V5 2U 双路平台最多 24 个 2.5 寸盘位"),
    425: (None, 12.0, None, "华为 DH628 V2 高密存储型节点支持 12 个盘位"),
    490: (16.0, None, None, "华为 T3500 G3 1U 双路 SNB 标准 16 个内存槽"),
    491: (12.0, None, None, "华为 T8000 BH28 双路 NHM 刀片标准 12 个内存槽"),
    595: (4.0, None, None, "IBM eServer xSeries 130 1U 单路（最大 2GB）共 4 个内存槽"),
    604: (6.0, None, None, "IBM eServer xSeries 235 5U 塔式双路（最大 12GB）共 6 个内存槽"),
    628: (None, None, 3.0, "IBM eServer xSeries 460 四路标准机架高度 3U"),
    695: (None, None, None, "宝德 NET-916B 规格原文 1 槽 1 盘 1U 已核实一致"),
    716: (16.0, None, None, "宝德 PR-2012P 2U 双路 Purley 平台共 16 个 DDR4 内存槽"),
    741: (16.0, None, None, "宝德 PR-2710P 2U 双路 Purley 平台共 16 个 DDR4 内存槽"),
    744: (16.0, None, None, "宝德 PR-2715P 2U 双路 Purley 平台共 16 个 DDR4 内存槽"),
    753: (16.0, 6.0, None, "宝德 PR-2740TP 2U4 节点单节点双路 Purley 共 16 槽、6 盘位"),
    762: (16.0, None, None, "宝德 PR-2906P 2U 双路 Purley 平台共 16 个 DDR4 内存槽"),
    771: (16.0, None, None, "宝德 PR-4740TP 4U 双路 Purley 平台（最大 1.5TB）共 16 个 DDR4 内存槽"),
    776: (48.0, None, None, "宝德 PR-4880G 4U 四路 Grantley 平台共 48 个 DDR4 内存槽"),
    79: (None, 24.0, None, "联想 ThinkServer RD940 4U 四路最多 24 个 2.5 寸盘位"),
    848: (4.0, None, None, "富士通 PRIMERGY TX1310 M2 单路至强 E3 共 4 个 DDR4 UDIMM 槽"),
    94: (48.0, None, None, "联想 ThinkSystem HR852X V2 2U 四路 ICX 共 48 个 DDR4 内存槽"),
}


def _append(note: str | None, extra: str) -> str:
    if TAG in (note or ""):
        return note or extra
    return "；".join(x for x in (note, extra) if x)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        ctx_before = build_context(db)
        before_prices = {}
        for did in FILLS:
            d = db.get(ServerDevice, did)
            if d is None:
                raise SystemExit(f"id {did} 不在库内，未改")
            before_prices[did] = ctx_before.compute_device(d).get("reference_price")

        changed = 0
        for did, (slots, drives, u_val, reason) in FILLS.items():
            d = db.get(ServerDevice, did)
            d_changed = False
            if slots is not None and d.memory_slots != slots:
                d.memory_slots = slots
                d_changed = True
            if drives is not None and d.max_drives != drives:
                d.max_drives = drives
                d_changed = True
            if u_val is not None and d.rack_units != u_val:
                d.rack_units = u_val
                d_changed = True
                inv = db.query(DeviceInventory).filter(DeviceInventory.model_number == d.model).first()
                if inv is not None and inv.rack_height_u != int(u_val):
                    inv.rack_height_u = int(u_val)
            if d.verify_status != "人工核实":
                d.verify_status = "人工核实"
                d_changed = True
            new_note = _append(d.correction_note, f"{TAG}：{reason}")
            if d.correction_note != new_note:
                d.correction_note = new_note
                d_changed = True
            if d_changed:
                changed += 1

        db.flush()
        ctx_after = build_context(db)
        price_changed = 0
        for did in FILLS:
            d = db.get(ServerDevice, did)
            p0 = before_prices[did]
            p1 = ctx_after.compute_device(d).get("reference_price")
            if p0 != p1:
                price_changed += 1
                print(f"  id={d.id} {d.manufacturer} {d.model}: 槽={d.memory_slots} 盘={d.max_drives} U={d.rack_units} | {p0} -> {p1}")

        print(f"P1 补规格清零：检查 {len(FILLS)} 台，本次改动 {changed} 台，其中价格变化 {price_changed} 台")
        if args.apply:
            db.commit()
            print("已写库")
        else:
            db.rollback()
            print("预览完成（未写库），加 --apply 写库")
    finally:
        db.close()


if __name__ == "__main__":
    main()
