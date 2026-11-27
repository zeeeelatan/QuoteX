"""清零 P1「查代际」剩余全部 13 条（2026-11-26）。

用户确认按建议处理：
1. 修正代际/模板（4 条）：
   - 1861 浪潮 NP3588: CL -> NHM, T-TW-1S-D4 -> T-TW-1S-D3（规格原文 X58 + Intel i7）
   - 704 宝德 PR-1280E: CL -> E, T-R1-1S-D4 -> T-R1-1SE-D4, 类别 -> 入门单路（规格原文 Intel C242）
   - 2381 黄河 Huanghe OceanAI 800H2: CL -> ICX, T-R1-2S-D4 -> T-GPU-ICX, 类别 -> GPU（双路三代至强+昇腾推理卡）
   - 895 思腾合力 AW4234-8GR: 类别 -> AI服务器(8卡), T-R4-2S-D4 -> T-GPU8-D4, 代际维持 CL（4U 8 卡）
2. 特殊平台节点（1 条）：
   - 1216 惠普 XL260a Gen9: 类别 -> 高密, 代际维持 HSW（Apollo 6000 Xeon Phi x200 高密节点）
3. 维持现状结案（1 条）：
   - 488 华为 RS221G1-NSH2212: 维持 CL 标人工核实结案
4. 跨类/非通用/无据小众设备（7 条）：
   - 1502 / 1516 / 1952 / 633 / 700 / 1938 / 2274 不删除，标人工核实并追加登记至待合并清单。

默认只预览，加 --apply 写库。可重复运行。
    venv/bin/python scripts/apply_p1_gen_closure_20261126.py [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402

TAG = "2026-11-26 P1查代际清零"

UPDATES = {
    1861: {
        "generation": "NHM",
        "generation_basis": "规格处理器",
        "template_id": "T-TW-1S-D3",
        "verify_status": "人工核实",
        "note": f"{TAG}：规格库原文为 1 颗 Intel i7 + X58/ICH10R 芯片组，改 NHM / T-TW-1S-D3",
    },
    704: {
        "generation": "E",
        "generation_basis": "规格处理器",
        "machine_class": "入门单路",
        "template_id": "T-R1-1SE-D4",
        "verify_status": "人工核实",
        "note": f"{TAG}：规格库原文为 Intel C242 芯片组 + 单路，改入门单路 / E / T-R1-1SE-D4",
    },
    2381: {
        "generation": "ICX",
        "generation_basis": "补采核实",
        "machine_class": "GPU",
        "template_id": "T-GPU-ICX",
        "verify_status": "人工核实",
        "note": f"{TAG}：黄河官方为双路三代至强（ICX）+ 昇腾推理卡 AI 服务器，改 GPU / T-GPU-ICX / ICX",
    },
    895: {
        "generation": "CL",
        "generation_basis": "补采核实",
        "machine_class": "AI服务器(8卡)",
        "template_id": "T-GPU8-D4",
        "verify_status": "人工核实",
        "note": f"{TAG}：4U 双路 8 卡 GPU AI 服务器，改 AI服务器(8卡) / T-GPU8-D4，代际维持 CL",
    },
    1216: {
        "generation": "HSW",
        "generation_basis": "补采核实",
        "machine_class": "高密",
        "verify_status": "人工核实",
        "note": f"{TAG}：HPE Apollo 6000 Intel Xeon Phi x200 高密度计算节点，类别改高密，代际维持 HSW",
    },
    488: {
        "generation_basis": "补采核实",
        "verify_status": "人工核实",
        "note": f"{TAG}：华为 2U 25 盘位定制机架，维持 CL 结案",
    },
}

ARCHIVE_7 = (
    (1502, "实为 H3C 48 口网络交换机/统一管理矩阵，暂留并归档待合并清单"),
    (1516, "实为宇视人脸速通门/智能门禁管理一体机，暂留并归档待合并清单"),
    (1952, "实为深信服安全设备/安全态势感知一体机，暂留并归档待合并清单"),
    (633, "实为天地伟业安防监控平台专用服务器，暂留并归档待合并清单"),
    (700, "实为宝德 NVR 网络硬盘录像机/工业视频监控机，暂留并归档待合并清单"),
    (1938, "实为海康威视安防定制后缀 SKU（同 K08/HD），暂留并归档待合并清单"),
    (2274, "超然 MRS2000 公开无服务器规格资料，暂留并归档待合并清单"),
)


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
        all_ids = list(UPDATES.keys()) + [i for i, _ in ARCHIVE_7]
        before_prices = {}
        for i in all_ids:
            d = db.get(ServerDevice, i)
            if d is None:
                raise SystemExit(f"id {i} 不在库内，未改")
            before_prices[i] = ctx_before.compute_device(d).get("reference_price")

        changed = 0
        for did, cfg in UPDATES.items():
            d = db.get(ServerDevice, did)
            d_changed = False
            for k, v in cfg.items():
                if k == "note":
                    continue
                if getattr(d, k) != v:
                    setattr(d, k, v)
                    d_changed = True
            new_note = _append(d.correction_note, cfg["note"])
            if d.correction_note != new_note:
                d.correction_note = new_note
                d_changed = True
            if d_changed:
                changed += 1

        for did, reason in ARCHIVE_7:
            d = db.get(ServerDevice, did)
            if d.verify_status != "人工核实" or TAG not in (d.correction_note or ""):
                d.verify_status = "人工核实"
                d.correction_note = _append(d.correction_note, f"{TAG}：{reason}")
                changed += 1

        db.flush()
        ctx_after = build_context(db)
        print(f"本次改动 {changed} 台：")
        for did in UPDATES:
            d = db.get(ServerDevice, did)
            res = ctx_after.compute_device(d)
            print(
                f"  id={d.id} {d.manufacturer} {d.model}: 类={d.machine_class} 模={d.template_id} "
                f"代={d.generation}({d.generation_basis}) | 参考价 {before_prices[did]} -> {res.get('reference_price')} "
                f"({res.get('cpu_pn')} × {res.get('cpu_qty')})"
            )
        for did, _ in ARCHIVE_7:
            d = db.get(ServerDevice, did)
            p1 = ctx_after.compute_device(d).get("reference_price")
            if p1 != before_prices[did]:
                raise SystemExit(f"归档项 id={did} 参考价变化 {before_prices[did]} -> {p1}，未改")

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
