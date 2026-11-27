"""回填代际核实采集结果（2026-11-17）。

读取 build_gen_collection_list.py 生成、采集方填好的「采集清单」，按 ID 匹配设备：
- 设备类型为服务器、采集状态「已找到」、有处理器原文、来源链接、合法代际编码，来源等级 A / B（C 级须在备注写第二来源）
  → 写代际，verify_status 记「代际采集核实」（verify_generations.py 计为「补采核实」），修正说明写处理器原文与链接；
- 机箱/刀箱 → 机型类别改「机框/刀箱」；非服务器 → 改「工控机」（不属于服务器定价范围）；
- 代际为「其他」、型号不存在、最大路数与库内不同：只列出，不写库，人工处理；
- 不合格的行列出原因。
写库后运行 verify_generations.py --apply，按新代际对齐模板内存代并重出未核实清单。

用法（在 backend 目录）：
    venv/bin/python scripts/apply_gen_collection.py 文件.xlsx          # 预览，不写库
    venv/bin/python scripts/apply_gen_collection.py 文件.xlsx --apply  # 写库
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from openpyxl import load_workbook  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from build_gen_collection_list import GEN_CODES, OTHER  # noqa: E402

TODAY = "2026-11-17"
STATUS = "代际采集核实"
CLASS_BY_TYPE = {"机箱/刀箱": "机框/刀箱", "非服务器（网络/安全/存储/软件等）": "工控机"}


def text(v) -> str:
    return str(v).strip() if v is not None else ""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("file", type=Path)
    ap.add_argument("--apply", action="store_true", help="写入数据库（默认只预览）")
    args = ap.parse_args()

    ws = load_workbook(args.file, data_only=True)["采集清单"]
    head = [text(c.value) for c in ws[1]]
    rows = [dict(zip(head, r)) for r in ws.iter_rows(min_row=2, values_only=True) if r[0]]

    db = SessionLocal()
    stats, manual, rejected = Counter(), [], []
    try:
        for r in rows:
            state = text(r.get("采集状态"))
            if state != "已找到":
                stats[state or "未填"] += 1
                continue
            dev = db.get(ServerDevice, int(r["ID"]))
            label = f"#{r['ID']} {text(r.get('厂商')).split('/')[0]} {text(r.get('型号'))}"
            if dev is None:
                rejected.append(f"{label}：设备库无此 ID")
                continue
            kind = text(r.get("设备类型")) or "服务器"
            link, cpu, gen, level = (text(r.get(k)) for k in ("来源链接", "处理器型号（原文）", "核实代际", "来源等级"))
            note = text(r.get("备注"))
            if not link:
                rejected.append(f"{label}：缺来源链接")
                continue
            if level == "C" and "http" not in note:
                rejected.append(f"{label}：只有 C 级来源，备注里没有第二来源链接")
                continue
            if kind == "型号不存在":
                manual.append(f"{label}：型号不存在（{note}）")
                continue
            if kind in CLASS_BY_TYPE:
                new_cls = CLASS_BY_TYPE[kind]
                if dev.machine_class == new_cls and dev.verify_status == STATUS:
                    stats["已回填"] += 1
                    continue
                if dev.machine_class != new_cls:
                    dev.correction_note = "；".join(x for x in [dev.correction_note, f"{TODAY} 代际采集：机型类别 "
                                                              f"{dev.machine_class}→{new_cls}（{kind}；{link}）"] if x)
                    print(f"{label}：机型类别 {dev.machine_class} → {new_cls}（{kind}）")
                    dev.machine_class = new_cls
                dev.verify_status = STATUS
                stats["改机型类别"] += 1
                continue
            if not cpu or not gen:
                rejected.append(f"{label}：服务器须填处理器原文和核实代际")
                continue
            if gen == OTHER:
                manual.append(f"{label}：代际「其他」，处理器 {cpu}")
                continue
            if gen not in GEN_CODES:
                rejected.append(f"{label}：代际编码 {gen} 不在编码表")
                continue
            if gen == dev.generation and dev.verify_status == STATUS:
                stats["已回填"] += 1
                continue
            sockets = text(r.get("最大路数"))
            if sockets and dev.cpu_sockets and float(sockets) != float(dev.cpu_sockets):
                manual.append(f"{label}：采集路数 {sockets}，库内 {dev.cpu_sockets:g}（需换模板，人工确认）")
            change = f"代际 {dev.generation}→{gen}" if gen != dev.generation else f"确认代际 {gen}"
            dev.correction_note = "；".join(x for x in [dev.correction_note,
                                                      f"{TODAY} 代际采集：{change}（{cpu}；{level} 级 {link}）"] if x)
            if gen != dev.generation:
                print(f"{label}：{change}（{cpu}）")
                stats["改代际"] += 1
            else:
                stats["确认代际"] += 1
            dev.generation = gen
            dev.verify_status = STATUS

        print("\n" + "，".join(f"{k} {v}" for k, v in stats.items()))
        for title, items in (("需人工处理", manual), ("不合格（未写库）", rejected)):
            if items:
                print(f"\n{title} {len(items)} 条：")
                for x in items:
                    print("  " + x)
        if args.apply:
            db.commit()
            print("\n已写库。下一步：venv/bin/python scripts/verify_generations.py --apply")
        else:
            db.rollback()
            print("\n预览完成（未写库），加 --apply 写库")
    finally:
        db.close()


if __name__ == "__main__":
    main()
