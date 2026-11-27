"""回填 2026-11-25 二次核对 H 组（HPE 31 台三方维保结论）。

依据 pilot/采集任务_20261125/二次核对结果/8_余项核对采集_结果_2026-11-25.xlsx
及 二次采集分析_2026-11-25.md：
1. H01~H03（XD225v / XD295v / XD220v）：维持「有限制」，限制原因修正为管理软件许可绑定（HPCM）。
2. H32~H33（Synergy 660 Gen10 / Synergy SY660 Gen10）：维持「有限制」，限制原因修正为管理软件许可绑定（iLO Advanced）。
3. H04~H21、H24~H31（26 台 ProLiant / Apollo Gen10 及以后）：改为「是」，依据 HPE 公告 a00094704en_us，
   Gen10 及以后下载 SPP（2019.12.0 起）和 System ROM 不再要求有效保修或支持合同。
4. H22（DL388 G10）、H23（DL388 G9）二次核对无结果，本脚本不改。

默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/apply_hpe_third_party_20261125.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402

MFR = "惠普&慧与/HP&HPE"

HPCM_ROWS = (
    (1205, "HPHP-H0451", "XD225v"),
    (1206, "HPHP-H0452", "XD295v"),
    (1204, "HPHP-H0450", "XD220v"),
)
HPCM_NOTE = (
    "2026-11-25 复核（A 级）：有限制，管理软件许可绑定（HPCM，"
    "HPE Performance Cluster Manager 1.13 Release Notes 第 2.3 节）"
)

ILO_ROWS = (
    (1199, "HPHP-H0444", "Synergy 660 Gen10"),
    (1201, "HPHP-H0446", "Synergy SY660 Gen10"),
)
ILO_NOTE_H32 = (
    "2026-11-25 复核（A 级）：有限制，管理软件许可绑定（iLO Advanced，"
    "QuickSpecs a00008522enw 第 14 页）"
)
ILO_NOTE_H33 = (
    "2026-11-25 复核（A 级）：有限制，管理软件许可绑定（iLO Advanced，"
    "QuickSpecs a00008522enw 第 14 页；同步按 H32 更新）"
)

SPP_YES_ROWS = (
    (1039, "HPHP-H0202", "DL360 Gen12"),
    (1073, "HPHP-H0237", "DL380 Gen12"),
    (1057, "HPHP-H0221", "DL380a Gen11"),
    (1058, "HPHP-H0222", "DL380a Gen12"),
    (1186, "HPHP-H0372", "ProLiant ML ML350 Gen11"),
    (905, "HPHP-H0026", "Apollo Apollo4200 GEN10"),
    (909, "HPHP-H0030", "Apollo Apollo6500 Gen10"),
    (975, "HPHP-H0126", "DL145 Gen11"),
    (1023, "HPHP-H0184", "DL340 Gen12"),
    (1015, "HPHP-H0175", "DL320 Gen11"),
    (1022, "HPHP-H0182", "DL325 Gen11"),
    (1038, "HPHP-H0201", "DL360 Gen10 Plus"),
    (1062, "HPHP-H0226", "DL380 G10"),
    (1071, "HPHP-H0235", "DL380 Gen10"),
    (1072, "HPHP-H0236", "DL380 Gen10 Plus"),
    (1091, "HPHP-H0257", "DL385 Gen10"),
    (1092, "HPHP-H0258", "DL385 Gen10 Plus"),
    (1093, "HPHP-H0259", "DL385 Gen10 Plus v2"),
    (1106, "HPHP-H0272", "DL388 Gen10"),
    (1115, "HPHP-H0289", "DL560 G10"),
    (1118, "HPHP-H0298", "DL560 Gen10"),
    (1128, "HPHP-H0308", "DL580 G10"),
    (1136, "HPHP-H0317", "DL580 Gen10"),
    (1161, "HPHP-H0344", "DX380 Gen10"),
    (1182, "HPHP-H0368", "ProLiant ML ML350 G10"),
    (1185, "HPHP-H0371", "ProLiant ML ML350 Gen10"),
)
SPP_YES_NOTE = (
    "2026-11-25 复核（A 级）：是，依据 HPE 公告 a00094704en_us，"
    "ProLiant / Apollo Gen10 及以后下载 SPP（2019.12.0 起）和 System ROM "
    "不再要求有效保修或支持合同（撤销原 SPP 限制）"
)

UNTOUCHED = (
    (1102, "HPHP-H0268", "DL388 G10"),
    (1105, "HPHP-H0271", "DL388 G9"),
)


def _check_row(db, did: int, std_id: str, model: str) -> ServerDevice:
    d = db.get(ServerDevice, did)
    if d is None or d.manufacturer != MFR or d.standard_id != std_id or d.model != model:
        raise SystemExit(f"id {did} 校验失败：期望 {MFR} / {std_id} / {model}，实际 {d and (d.manufacturer, d.standard_id, d.model)}")
    return d


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        untouched_before = {}
        for did, std_id, model in UNTOUCHED:
            d = _check_row(db, did, std_id, model)
            untouched_before[did] = (d.third_party, d.third_party_note)

        ctx_before = build_context(db)
        targets: list[tuple[ServerDevice, str, str]] = []
        for did, std_id, model in HPCM_ROWS:
            targets.append((_check_row(db, did, std_id, model), "有限制", HPCM_NOTE))
        for did, std_id, model in ILO_ROWS:
            note = ILO_NOTE_H32 if did == 1199 else ILO_NOTE_H33
            targets.append((_check_row(db, did, std_id, model), "有限制", note))
        for did, std_id, model in SPP_YES_ROWS:
            targets.append((_check_row(db, did, std_id, model), "是", SPP_YES_NOTE))

        prices_before = {d.id: ctx_before.compute_device(d).get("reference_price") for d, _, _ in targets}

        changed = 0
        for d, new_tp, new_note in targets:
            if d.third_party != new_tp or d.third_party_note != new_note:
                d.third_party = new_tp
                d.third_party_note = new_note
                changed += 1

        db.flush()

        ctx_after = build_context(db)
        for d, _, _ in targets:
            after_price = ctx_after.compute_device(d).get("reference_price")
            if after_price != prices_before[d.id]:
                raise SystemExit(f"id {d.id} 参考价变化：{prices_before[d.id]} -> {after_price}，未改")

        for did, std_id, model in UNTOUCHED:
            d = _check_row(db, did, std_id, model)
            if (d.third_party, d.third_party_note) != untouched_before[did]:
                raise SystemExit(f"应保留不动的 id {did} 被误改，未改")

        print(
            f"HPE H 组三方维保复核：检查 {len(targets)} 台（HPCM 3 + iLO Advanced 2 + Gen10+ SPP 26），"
            f"本次改动 {changed} 台；DL388 G10 / G9 未动；全部参考价不变"
        )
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
