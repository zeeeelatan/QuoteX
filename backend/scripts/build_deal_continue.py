"""在采集方交回的阶段结果上生成「继续采集」工作簿和任务说明（保留各行检索记录）。

- 采集标准换成 build_deal_collection_list.STANDARD（当前版本）并追加本轮说明；
- 结构组汇总按已收样本更新「已有样本」「目标新增」；
- 整机样本按 import_deal_results.DECISIONS 与设备库匹配同步；
- 新增「设备库型号」表，供采集方先查库再判断库外。

用法（在 backend 目录）：
    venv/bin/python scripts/build_deal_continue.py --stage 阶段结果.xlsx [--out 路径]
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from openpyxl import load_workbook  # noqa: E402
from openpyxl.styles import Font  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from build_deal_collection_list import DEAL_DIR, STANDARD  # noqa: E402
from build_gen_collection_list import FONT, body, style_head  # noqa: E402
from import_deal_results import DECISIONS, match_device  # noqa: E402

TODAY = "2026-11-18"
DEFAULT_OUT = DEAL_DIR / "成交价采集_继续_20261118.xlsx"
PROMPT_OUT = DEAL_DIR / "成交价采集_继续_任务说明_20261118.md"

ROUND_NOTE = (
    "十五、本轮继续采集说明（2026-11-18）",
    "上一轮已收 4 条（见「整机样本」第 2~5 行，不要删改，新样本从第 6 行接着填）：G13 已达标；G01 收 1 条（浪潮 CS5280H2，"
    "设备库 ID 1650，已改为进统计）；其余 P1 组仍为 0。本轮继续先完成 P1，再做 P2。\n"
    "本轮标准有三处放宽：① RAID 卡型号可以缺（见第五条）；② 合同通用条款的免费安装调试 / 培训不影响进统计（见第七条 2）；"
    "③ 先查「设备库型号」表再判断库外（见第十二条）。\n"
    "上一轮因「RAID 只写级别、无卡型号」拒收的线索（如 G01-01 宁畅 R620 G50 河南 29 台 / 106,400 元），按新规则复核："
    "单价与配置能在同一份原始公告或其附件里对应上的就收。GPU 服务器的 GPU 仍照录，拆不出价进统计填「否」。",
)

PROMPT = """# 成交价采集（继续）：智能体任务说明

把下面整段连同附件《成交价采集_继续_20261118.xlsx》交给智能体。

---

你是数据采集员。附件《成交价采集_继续_20261118.xlsx》是上一轮的阶段结果，请在它上面继续采集服务器真实成交价。

1. 先完整阅读「采集标准」页，尤其是第五条（必备要素，RAID 已放宽）、第七条（剔除与标注）、第十二条（库外型号）和第十五条（本轮说明）。
2. 「整机样本」第 2~5 行是上一轮已收样本，不要删改；新样本从第 6 行接着填，序号接着编。
3. 按「采集清单」先完成 P1：G01 还差 7 条、G02 4 条、G03 3 条、G06 4 条、G07 4 条、G10 3 条；P1 完成后再做 P2。
4. 每条样本填「设备库ID」前先在「设备库型号」表里按型号查（品牌写法可能不同）；查不到才算库外。
5. 「采集清单」只改黄色三列：采集状态、找到条数、备注；上一轮的备注保留，在后面追加本轮记录。
6. 证据按第十条命名，单价和配置都必须能在证据中定位；只收原始公告或其附件，转载站只用来找线索。
7. 宁可少收，不要凑数：预算价、控制价、总包价、没有配置的价格都不收；找不到就在备注写清检索过程。
8. 交回：工作簿 + 证据文件夹（压缩包），附一段说明：本轮新增条数、各结构组完成情况、未解决的线索。
"""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()

    db = SessionLocal()
    devices = db.query(ServerDevice).order_by(ServerDevice.id).all()
    wb = load_workbook(args.stage)

    ws = wb["采集标准"]
    ws.delete_rows(2, ws.max_row)
    for k, v in STANDARD + [ROUND_NOTE]:
        ws.append([k, v])
        r = ws.max_row
        body(ws.cell(r, 1))
        ws.cell(r, 1).font = Font(name=FONT, bold=True)
        body(ws.cell(r, 2), wrap=True)
        ws.row_dimensions[r].height = max(30, 16 * (v.count("\n") + 1 + len(v) // 60))

    ss = wb["整机样本"]
    head = [c.value for c in ss[1]]
    col = {h: i + 1 for i, h in enumerate(head)}
    counted = Counter()
    for r in range(2, ss.max_row + 1):
        link = str(ss.cell(r, col["链接"]).value or "").strip()
        if not link:
            continue
        if not ss.cell(r, col["设备库ID"]).value:
            dev = match_device(devices, ss.cell(r, col["品牌"]).value, ss.cell(r, col["设备库型号"]).value)
            if dev:
                ss.cell(r, col["设备库ID"], dev.id)
                ss.cell(r, col["设备库型号"], dev.model)
        for k, v in DECISIONS.get(link, {}).items():
            cur = ss.cell(r, col[k]).value or ""
            if k == "备注" and str(cur).startswith(v):
                continue
            ss.cell(r, col[k], v + str(cur) if k == "备注" else v)
        counted[ss.cell(r, col["结构组"]).value] += 1

    gs = wb["结构组汇总"]
    gh = {c.value: i + 1 for i, c in enumerate(gs[1])}
    for r in range(2, gs.max_row + 1):
        g = gs.cell(r, gh["结构组"]).value
        if g in counted:
            have, need = gs.cell(r, gh["已有样本"]), gs.cell(r, gh["目标新增"])
            have.value = int(have.value or 0) + counted[g]
            need.value = max(0, int(need.value or 0) - counted[g])

    if "设备库型号" in wb.sheetnames:
        del wb["设备库型号"]
    ds = wb.create_sheet("设备库型号")
    dh = ["设备库ID", "厂商", "系列", "型号", "别名", "机型类别", "模板ID"]
    ds.append(dh)
    style_head(ds, set())
    for d in devices:
        ds.append([d.id, d.manufacturer, d.series, (d.model or "").replace("\n", " "), d.alias, d.machine_class, d.template_id])
    for c, w in zip("ABCDEFG", (9, 20, 16, 30, 18, 14, 16)):
        ds.column_dimensions[c].width = w
    ds.freeze_panes = "A2"
    ds.auto_filter.ref = ds.dimensions

    wb.save(args.out)
    PROMPT_OUT.write_text(PROMPT, encoding="utf-8")
    print(f"整机样本 {sum(counted.values())} 条，按结构组 {dict(counted)}；设备库型号 {len(devices)} 行")
    print(f"→ {args.out}\n→ {PROMPT_OUT}")
    db.close()


if __name__ == "__main__":
    main()
