"""主机设备图片导入（按《主机设备图片采集标准》第 8 节）。

1. 校验：清单与文件一一对应、命名、格式、短边 ≥ 600 px、单张 ≤ 10 MB、每个型号恰好一张序号 01 的主图、
   在售型号只用 A / B 级来源、图库水印；
2. 匹配：按标准ID对应设备库，并核对任务清单型号与系统现行型号名一致；对不上或人工复核不合格的型号整组忽略，
   该型号图片留空；
3. 原图按批次归档到 data/device_images/original/<批次>/，另生成详情图（长边 1200）和缩略图（长边 320），不改比例；
4. 写 server_device_image（同一标准ID新批次覆盖旧记录），设备 image_url 指向主图详情图。

默认只预览，加 --apply 写文件和数据库。可重复运行。用法（在 backend 目录）：
    venv/bin/python scripts/import_device_images.py --batch-dir <交付目录> [--apply]
"""
from __future__ import annotations

import argparse
import re
import shutil
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402
from openpyxl import Workbook  # noqa: E402
from PIL import Image, ImageOps  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice, ServerDeviceImage  # noqa: E402
from app.server_pricing import images  # noqa: E402

TODAY = "2026-11-18"
NAME_RE = re.compile(r"[A-Za-z0-9_-]+\.(jpg|jpeg|png|webp)")
FORMATS = {"JPEG", "PNG", "WEBP"}
MIN_SHORT_EDGE = 600
MAX_BYTES = 10 * 1024 * 1024
# 人工复核不合格：标准ID → 原因（整组忽略，型号图片留空）
REJECTED = {
    "ASUS-H0005": "主图为机箱内部装配特写（手持部件），不是整机外观",
}


def norm(s) -> str:
    return re.sub(r"\s+", " ", str(s or "")).strip().casefold()


def load(batch_dir: Path):
    img = pd.read_excel(batch_dir / "图片清单.xlsx", dtype={"标准ID": str})
    task = pd.read_excel(batch_dir / "采集任务.xlsx", sheet_name="采集任务", dtype={"标准ID": str})
    files = {p.name: p for p in (batch_dir / "images").rglob("*") if p.is_file() and not p.name.startswith(".")}
    return img, task, files


def validate(img, task, files):
    """返回 {标准ID: 原因}（整组不导入）与逐图问题列表。"""
    lifecycle = dict(zip(task["标准ID"], task["生命周期"]))
    bad, issues = {}, []
    listed = set(img["文件名"])
    for name in sorted(set(files) - listed):
        issues.append(("", name, "目录中有清单之外的文件，未导入"))
    for sid, grp in img.groupby("标准ID"):
        mains = grp[grp["是否主图"] == "是"]
        if len(mains) != 1 or int(mains.iloc[0]["图片序号"]) != 1:
            bad[sid] = "主图不是恰好一张序号 01"
        for _, r in grp.iterrows():
            name, why = r["文件名"], None
            p = files.get(name)
            if p is None:
                why = "清单文件在目录中不存在"
            elif not NAME_RE.fullmatch(name) or not name.startswith(f"{sid}_") or p.parent.name != sid:
                why = "命名或目录不符合规范"
            elif p.stat().st_size > MAX_BYTES:
                why = "文件超过 10 MB"
            else:
                with Image.open(p) as im:
                    w, h, fmt = im.size[0], im.size[1], im.format
                if fmt not in FORMATS:
                    why = f"实际格式 {fmt} 不支持"
                elif min(w, h) < MIN_SHORT_EDGE:
                    why = f"短边 {min(w, h)} px < {MIN_SHORT_EDGE}"
            if why is None and str(lifecycle.get(sid, "")).startswith("在售") and r["来源等级"] not in ("A", "B"):
                why = "在售型号使用了 C / D 级来源"
            if why is None and r["水印/文字"] == "有" and "图库" in str(r.get("备注") or ""):
                why = "图库水印"
            if why:
                issues.append((sid, name, why))
                if r["是否主图"] == "是":
                    bad[sid] = f"主图不合格：{why}"
    return bad, issues


def derive(src: Path, dst: Path, long_edge: int) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src) as im:
        fmt = im.format
        im = ImageOps.exif_transpose(im)
        if max(im.size) <= long_edge:
            shutil.copy2(src, dst)
            return
        scale = long_edge / max(im.size)
        im = im.resize((max(1, round(im.size[0] * scale)), max(1, round(im.size[1] * scale))), Image.LANCZOS)
        if fmt == "JPEG":
            im.convert("RGB").save(dst, "JPEG", quality=88, optimize=True)
        elif fmt == "WEBP":
            im.save(dst, "WEBP", quality=88)
        else:
            im.save(dst, "PNG", optimize=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch-dir", type=Path, required=True)
    ap.add_argument("--batch", help="批次号（默认取目录名中的日期，如 host-20261116）")
    ap.add_argument("--apply", action="store_true", help="写文件与数据库（默认只预览）")
    args = ap.parse_args()
    batch_dir = args.batch_dir.resolve()
    m = re.search(r"(\d{8})", batch_dir.name)
    batch = args.batch or f"host-{m.group(1) if m else TODAY.replace('-', '')}"

    img, task, files = load(batch_dir)
    bad, issues = validate(img, task, files)
    task_model = dict(zip(task["标准ID"], task["设备型号"]))
    task_status = dict(zip(task["标准ID"], task["采集状态"]))

    db = SessionLocal()
    try:
        devs = {d.standard_id: d for d in db.query(ServerDevice).all() if d.standard_id}
        skipped = []
        accepted = {}
        for sid, grp in img.groupby("标准ID"):
            dev = devs.get(sid)
            if dev is None:
                why = "标准ID在系统设备库中不存在"
            elif norm(task_model.get(sid)) != norm(dev.model):
                why = f"型号名与系统不一致：清单「{task_model.get(sid)}」 / 系统「{dev.model}」"
            elif sid in REJECTED:
                why = f"人工复核不合格：{REJECTED[sid]}"
            elif sid in bad:
                why = bad[sid]
            elif task_status.get(sid) not in ("已采集", "仅代表图"):
                why = f"采集状态为「{task_status.get(sid)}」"
            else:
                why = None
            if why:
                skipped.append((sid, task_model.get(sid), why))
                continue
            bad_files = {n for s, n, _ in issues if s == sid}
            accepted[sid] = grp[~grp["文件名"].isin(bad_files)].sort_values("图片序号")

        n_img = sum(len(g) for g in accepted.values())
        print(f"批次 {batch}：清单 {len(img)} 张 / {img['标准ID'].nunique()} 个型号")
        print(f"导入 {len(accepted)} 个型号、{n_img} 张图（主图 {len(accepted)}，补充图 {n_img - len(accepted)}）")
        print(f"忽略 {len(skipped)} 个型号：" + "；".join(f"{s} {w}" for s, _, w in skipped))
        if issues:
            print(f"逐图问题 {len(issues)} 条：" + "；".join(f"{n} {w}" for _, n, w in issues[:10]))
        levels = Counter(r["匹配程度"] for g in accepted.values() for _, r in g.iterrows() if r["是否主图"] == "是")
        print(f"主图匹配程度：{dict(levels)}")

        if args.apply:
            root = images.image_root()
            for sid, grp in accepted.items():
                for _, r in grp.iterrows():
                    src = files[r["文件名"]]
                    rel = f"{sid}/{r['文件名']}"
                    arch = root / "original" / batch / rel
                    arch.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, arch)
                    for size, edge in images.SIZES.items():
                        derive(src, root / size / rel, edge)
                db.query(ServerDeviceImage).filter_by(standard_id=sid).delete()
                main_rel = None
                for _, r in grp.iterrows():
                    rel = f"{sid}/{r['文件名']}"
                    is_main = r["是否主图"] == "是"
                    main_rel = rel if is_main else main_rel
                    db.add(ServerDeviceImage(
                        standard_id=sid, seq=int(r["图片序号"]), is_main=is_main, view=r["视角"], file_name=rel,
                        batch=batch, width=int(r["宽(px)"]), height=int(r["高(px)"]),
                        file_kb=float(r["文件大小(KB)"]), source_level=r["来源等级"], source_type=r["来源类型"],
                        source_site=r["来源站点"], source_image_url=r["图片原始URL"],
                        source_page_url=r["来源页面URL"], collected_date=str(r["采集日期"])[:10],
                        match_level=r["匹配程度"], match_note=None if pd.isna(r["匹配说明"]) else r["匹配说明"],
                        watermark=r["水印/文字"], note=None if pd.isna(r["备注"]) else r["备注"]))
                devs[sid].image_url = images.image_url("detail", main_rel)
            for sid, _, _ in skipped:
                dev = devs.get(sid)
                if dev is None:
                    continue
                db.query(ServerDeviceImage).filter_by(standard_id=sid).delete()
                if (dev.image_url or "").startswith(images.URL_PREFIX):
                    dev.image_url = None
            db.commit()

            wb = Workbook()
            ws = wb.active
            ws.title = "已导入"
            ws.append(["标准ID", "型号", "图片数", "主图", "匹配程度", "来源等级"])
            for sid, grp in accepted.items():
                mr = grp[grp["是否主图"] == "是"].iloc[0]
                ws.append([sid, devs[sid].model, len(grp), mr["文件名"], mr["匹配程度"], mr["来源等级"]])
            ws2 = wb.create_sheet("忽略型号")
            ws2.append(["标准ID", "型号", "原因"])
            for row in skipped:
                ws2.append(list(row))
            ws3 = wb.create_sheet("逐图问题")
            ws3.append(["标准ID", "文件名", "问题"])
            for row in issues:
                ws3.append(list(row))
            out = batch_dir.parent / f"图片导入报告_{TODAY.replace('-', '')}.xlsx"
            wb.save(out)
            print(f"\n已写入 {root}，报告 {out}")
        else:
            print("\n预览完成（未写入），加 --apply 写入")
    finally:
        db.close()


if __name__ == "__main__":
    main()
