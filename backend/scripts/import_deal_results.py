"""把采集方交回的成交价结果并入成交价样本表（默认预览，--apply 写入）。

输入：采集结果工作簿（「整机样本」「部件样本」两张表，表头同成交价采集清单）。
处理：
- 按「链接 + 成交单价」去重，已在样本表里的跳过；
- 设备库 ID 为空时按型号在设备库里匹配（品牌写法不同也能匹配，取最长型号），匹配不到的保持库外；
- DECISIONS 里是人工复核后的改动（进统计、备注）；
- 补齐成交样本里出现、部件库还没有的加速卡（单价留空，进部件价格采集包）。

用法（在 backend 目录）：
    venv/bin/python scripts/import_deal_results.py --results 路径 [--apply]
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from openpyxl import load_workbook  # noqa: E402
from sqlalchemy import func  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice, ServerPricingPart  # noqa: E402

DEAL_DIR = Path(__file__).resolve().parents[2] / "pilot" / "成交价采集"
SAMPLES = DEAL_DIR / "成交价样本_20261117.xlsx"
TODAY = "2026-11-18"

# 链接 → 人工复核结论
DECISIONS = {
    "https://mzj.fuzhou.gov.cn/zwgk/zfcg/202610/t20261019_5383377.htm": {
        "进统计": "是",
        "备注": f"{TODAY} 复核：设备库已有 CS5280H2（ID 1650），非库外；合同通用条款的免费安装调试 / 培训未单列金额，"
                "属常规交付，按用户确认进统计。",
    },
    "https://cwyzcglb.haust.edu.cn/info/1451/29001.htm": {
        "进统计": "是",
        "备注": f"{TODAY} 复核：同项目调度软件为单独分项（价格「/」），不含在服务器单价内，按用户确认进统计。"
                "原文另含单端口 100G HDR HCA 卡（InfiniBand），配置简写未列、模型未计；29 台批量采购。",
    },
}

PENDING_GPU_PARTS = [
    ("GPU-L20", "NVIDIA L20 48GB PCIe", "48GB", "G5500 V7 南科大竞价成交样本含 4 张，GPU 未拆价"),
    ("GPU-RTXPRO5000", "NVIDIA RTX PRO 5000 Blackwell 72GB", "72GB", "AMAX G448-H4 / G242-H4 南科大竞价成交样本各含 2 张，GPU 未拆价"),
]

EXTRA_HEADERS = ["清单序号", "结构组", "证据文件", "采集人", "采集日期"]


def norm(s) -> str:
    return re.sub(r"[^0-9A-Z\u4e00-\u9fff]", "", str(s or "").upper())


def brand_tokens(manufacturer: str):
    return [norm(t) for t in re.split(r"[/&]", manufacturer or "") if len(norm(t)) >= 2]


def match_device(devices, brand: str, model: str):
    text = norm(f"{brand} {model}")
    best = None
    for d in devices:
        key = norm(d.model)
        if len(key) < 5 or key not in text:
            continue
        if not any(t in text for t in brand_tokens(d.manufacturer)):
            continue
        if best is None or len(key) > len(norm(best.model)):
            best = d
    return best


def read_rows(ws):
    it = ws.iter_rows(values_only=True)
    head = [h for h in next(it)]
    return head, [dict(zip(head, r)) for r in it if any(v is not None for v in r)]


def dedupe_key(r):
    return (str(r.get("链接") or "").strip(), float(r.get("成交单价") or 0))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", type=Path, required=True)
    ap.add_argument("--samples", type=Path, default=SAMPLES)
    ap.add_argument("--apply", action="store_true", help="写入样本表和部件库（默认只预览）")
    args = ap.parse_args()

    db = SessionLocal()
    devices = db.query(ServerDevice).all()
    src = load_workbook(args.results, read_only=True, data_only=True)
    dst = load_workbook(args.samples)

    for sheet in ("整机样本", "部件样本"):
        if sheet not in src.sheetnames:
            continue
        _, incoming = read_rows(src[sheet])
        ws = dst[sheet]
        head = [c.value for c in ws[1]]
        for h in EXTRA_HEADERS:
            if h not in head and any(h in r for r in incoming):
                head.append(h)
                ws.cell(1, len(head), h)
        _, existing = read_rows(ws)
        seen = {dedupe_key(r) for r in existing}
        seq = max([int(r["序号"]) for r in existing if str(r.get("序号") or "").isdigit()] or [0])
        added = 0
        for r in incoming:
            if dedupe_key(r) in seen:
                print(f"[{sheet}] 已有，跳过：{r.get('设备库型号') or r.get('部件')} {r.get('成交单价')}")
                continue
            r = dict(r)
            if sheet == "整机样本" and not r.get("设备库ID"):
                dev = match_device(devices, r.get("品牌"), r.get("设备库型号"))
                if dev:
                    r["设备库ID"], r["设备库型号"] = dev.id, dev.model
                    r["备注"] = f"{TODAY} 按型号匹配设备库 ID {dev.id}；" + str(r.get("备注") or "")
            fix = DECISIONS.get(str(r.get("链接") or "").strip(), {})
            for k, v in fix.items():
                r[k] = v + str(r.get(k) or "") if k == "备注" else v
            seq += 1
            r["序号"] = seq
            seen.add(dedupe_key(r))
            ws.append([r.get(h) for h in head])
            added += 1
            print(f"[{sheet}] 新增 #{seq}：{r.get('价格口径')} {r.get('设备库型号') or r.get('部件')} "
                  f"{r.get('成交单价')}  ID {r.get('设备库ID') or '库外'}  进统计 {r.get('进统计') or '是'}")
        print(f"[{sheet}] 新增 {added} 条")

    order = (db.query(func.max(ServerPricingPart.sort_order)).scalar() or 0)
    for pn, desc, key, why in PENDING_GPU_PARTS:
        if db.query(ServerPricingPart).filter_by(pn=pn).first():
            print(f"部件 {pn} 已有，跳过")
            continue
        order += 1
        db.add(ServerPricingPart(
            sort_order=order, pn=pn, part_class="GPU", part_subclass="数据中心", exclusion_flag="GPU",
            description=desc, key_param=key, price_value=None, price_type="待采集", price_nature="推算",
            price_source=f"无单价，待部件价格采集包回填；{why}", price_date=TODAY, remark="虚拟 PN"))
        print(f"新增部件 {pn}（单价待采集）")

    if args.apply:
        dst.save(args.samples)
        db.commit()
        print(f"已写入 {args.samples} 与部件库")
    else:
        db.rollback()
        print("预览完成（未写入），加 --apply 写入")
    db.close()


if __name__ == "__main__":
    main()
