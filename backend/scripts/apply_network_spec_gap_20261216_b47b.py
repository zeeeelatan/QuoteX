"""改 NET-03023 到 NET-03040 里这 15 条的原行。

不新增编号，不改已经写入的 18 条、两行待核和跳过的 18 条。
"""
from __future__ import annotations

import os
import subprocess
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font
from sqlalchemy.orm import Session

from app.database import SessionLocal, engine
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct
from app.models.network_pricing import NetworkDevice

ROOT = Path(__file__).resolve().parents[2]
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_网络_20261215.xlsx"
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
BATCH = "网络规格补采20261216-b47b"
HW = "华为/HUAWEI"
X8A = "https://support.huawei.com/enterprise/en/doc/EDOC1100546045/aee68ee5/me60-x8a"
X16A = "https://support.huawei.com/enterprise/en/doc/EDOC1100546045/6cb8ba4c/me60-x16a"
CHASSIS = "https://support.huawei.com/enterprise/en/doc/EDOC1100546045/bd2da5e2/chassis"
SI = "https://support.huawei.com/enterprise/zh/x/6865-48s8cq-si-pid-252968085?offeringId=252837189"
IDS = [
    "NET-03023", "NET-03024", "NET-03025", "NET-03026", "NET-03027", "NET-03028",
    "NET-03029", "NET-03030", "NET-03031", "NET-03032", "NET-03034", "NET-03036",
    "NET-03037", "NET-03038", "NET-03040",
]


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def exact(standard_id, model, url, summary, basis, fields, rack):
    return {
        "standard_id": standard_id, "model": model, "disposition": "完全匹配", "url": url,
        "summary": summary, "basis": basis, "fields": fields, "rack": rack,
        "confidence": "高", "source_kind": "官网", "source_name": "华为", "channel": "官网",
        "level": "A", "method": "官网文档/型号精确匹配", "note": "官网硬件描述标题是该型号。",
    }


def third(standard_id, model, url, summary, basis, fields, source_name):
    return {
        "standard_id": standard_id, "model": model, "disposition": "三方", "url": url,
        "summary": summary, "basis": basis, "fields": fields, "rack": None,
        "confidence": "低", "source_kind": "三方", "source_name": source_name, "channel": "三方",
        "level": "C", "method": "三方页面/型号精确匹配",
        "note": f"官网没有该型号的规格表，{source_name}参数页标题对上。",
    }


def miss(standard_id, model, url, basis):
    return {"standard_id": standard_id, "model": model, "disposition": "仍未找到", "url": url, "basis": basis, "fields": [], "rack": None}


TARGETS = [
    miss("NET-03023", "FutureMatrix 6865-48S8CQ-SI-B", SI,
         "已打开标题是 6865-48S8CQ-SI 的产品文档页。硬件描述是系列文档且需客户账号，标题和订货号都没有 -B。中关村和太平洋没有标题含 6865-48S8CQ-SI-B 的参数页。没有抄 SI 的口数，也没有按型号名猜口数。"),
    third("NET-03024", "路由H6（1母3子套装）", "https://detail.zol.com.cn/1367/1366282/param.shtml",
          "母路由6个千兆LAN口、1个千兆WAN口、1个千兆IPTV口；子路由1个千兆WAN口和1个千兆LAN口；母路由内存256MB，子路由内存128MB；母路由功耗小于12瓦，子路由小于13瓦",
          "官网没有规格页。中关村参数页标题是华为路由H6（1母3子套装）。套装名没有改。子路由口数没有抄到子路由那两行。最高传输速率没有写成已配置值。",
          rows(("接口", "端口", "母路由6个千兆LAN口、1个千兆WAN口、1个千兆IPTV口；子路由1个千兆WAN口和1个千兆LAN口"),
               ("系统", "内存", "母路由内存256MB，子路由内存128MB"),
               ("存储", "闪存", "母路由闪存256MB，子路由闪存128MB"),
               ("电源", "功耗", "母路由功耗小于12瓦，子路由小于13瓦")),
          "中关村在线"),
    third("NET-03025", "路由H6（子路由Pro版）", "https://detail.zol.com.cn/1367/1366285/param.shtml",
          "1个千兆WAN口和1个千兆LAN口；内存128MB，闪存128MB；功耗小于13瓦",
          "官网没有这一款单独的规格页。中关村参数页标题是华为路由H6（子路由Pro版）。没有抄母路由的6个LAN口，也没有抄标准版。尺寸是毫米，没有写成U。",
          rows(("接口", "端口", "1个千兆WAN口和1个千兆LAN口"),
               ("系统", "内存", "内存128MB"),
               ("存储", "闪存", "闪存128MB"),
               ("电源", "功耗", "功耗小于13瓦")),
          "中关村在线"),
    third("NET-03026", "路由H6（子路由标准版）", "https://detail.zol.com.cn/1367/1366278/param.shtml",
          "1个千兆WAN口和1个千兆LAN口；内存128MB，闪存128MB；功耗小于13瓦",
          "官网没有这一款单独的规格页。中关村参数页标题是华为路由H6（子路由标准版）。没有抄母路由的6个LAN口，也没有抄 Pro 版。套装名没有改。",
          rows(("接口", "端口", "1个千兆WAN口和1个千兆LAN口"),
               ("系统", "内存", "内存128MB"),
               ("存储", "闪存", "闪存128MB"),
               ("电源", "功耗", "功耗小于13瓦")),
          "中关村在线"),
    miss("NET-03027", "HG231f", "https://product.pconline.com.cn/history/wireless_router/huawei/c13854/list_s11.shtml",
         "官网没有标题是 HG231f 的规格页。太平洋打开的是历史产品列表，同一页还有其他型号，标题不是 HG231f。没有从列表抄口数。"),
    third("NET-03028", "HG232f", "https://detail.zol.com.cn/wireless_router/index328400.shtml",
          "1个百兆WAN口",
          "官网没有标题是 HG232f 的规格页。中关村产品页标题是华为HG232f。详细参数只写了1个百兆WAN口，没有写LAN口数。没有从对比页或列表补口数。",
          rows(("接口", "端口", "1个百兆WAN口")),
          "中关村在线"),
    third("NET-03029", "HG520s", "https://product.pconline.com.cn/wireless_router/huawei/240570_detail.html",
          "1个ADSL口和4个百兆LAN口",
          "官网没有标题是 HG520s 的规格页。太平洋参数页标题是华为HG520s，产品型号是 EchoLife HG520s。没有抄 HG532d。尺寸是毫米，没有写成U。",
          rows(("接口", "端口", "1个ADSL口和4个百兆LAN口")),
          "太平洋电脑网"),
    third("NET-03030", "HG532d", "https://detail.zol.com.cn/363/362523/param.shtml",
          "1个百兆WAN口和4个百兆LAN口",
          "官网没有标题是 HG532d 的规格页。中关村参数页标题是华为HG532d。没有抄 HG532e。最高传输速率没有写成已配置值。",
          rows(("接口", "端口", "1个百兆WAN口和4个百兆LAN口")),
          "中关村在线"),
    third("NET-03031", "HG532e", "https://detail.zol.com.cn/wireless_router/index362514.shtml",
          "1个百兆WAN口；功耗小于6瓦",
          "官网没有标题是 HG532e 的规格页。中关村产品页标题是华为HG532e。详细参数只写了1个百兆WAN口，没有写LAN口数。没有抄 HG532d 的4个LAN口。",
          rows(("接口", "端口", "1个百兆WAN口"),
               ("电源", "功耗", "功耗小于6瓦")),
          "中关村在线"),
    miss("NET-03032", "IA5000", "https://support.huawei.com/enterprisesearch/#/index?keyword=IA5000&lang=zh&searchType=searchAll",
         "官网检索、consumer.huawei.com、中关村和太平洋都没有标题是 IA5000 的硬件描述。"),
    miss("NET-03034", "ME60-X16", "https://support.huawei.com/enterprise/zh/data-communication/multiserviceegde-me60-x16-pid-22727531",
         "机箱目录只点了 ME60-X8A 和 ME60-X16A。已打开 ME60-X16 的产品文档页，只有升级 checklist，没有标题是 ME60-X16 的硬件描述。没有抄 ME60-X16A 的40U和业务槽16个。"),
    miss("NET-03036", "ME60-X3", CHASSIS,
         "已打开机箱目录，下面只有 ME60-X8A 和 ME60-X16A，没有标题是 ME60-X3 的硬件描述。没有按型号名猜槽位数，也没有抄 ME60-X16A。"),
    miss("NET-03037", "ME60-X8", "https://support.huawei.com/enterprise/zh/data-communication/multiserviceegde-me60-x8-pid-22727584",
         "机箱目录没有标题是 ME60-X8 的一节。已打开 ME60-X8 的产品文档页，只有升级 checklist，没有硬件描述。没有抄 ME60-X8A 的21U和业务槽8个。"),
    exact("NET-03038", "ME60-X8A", X8A,
          "业务槽8个；机箱高度21U；典型功耗随板卡为4110瓦、4770瓦或6520瓦",
          "小节标题是 ME60-X8A。五个订货号的高度、业务槽数和典型功耗一致。端口取决于板卡，没有写固定口数，也没有把电源输出写成整机功耗。没有抄 ME60-X16A 的40U和业务槽16个。",
          rows(("结构", "槽位", "业务槽8个，另有主控槽和交换网板槽"),
               ("结构", "高度", "机箱高度21U"),
               ("电源", "功耗", "典型功耗随板卡为4110瓦、4770瓦或6520瓦")),
          21.0),
    miss("NET-03040", "MT660a", "https://detail.zol.com.cn/1155/1154228/review.shtml",
         "官网没有标题是 MT660a 的规格页。中关村打开的是点评页，太平洋打开的是报价页，都没有参数表。没有从其他型号补口数。"),
]


def blob(row: dict) -> str:
    return (row.get("summary") or "") + "".join(value for _, _, value in row["fields"])


def check_lists() -> None:
    ids = [row["standard_id"] for row in TARGETS]
    if ids != IDS or len(set(ids)) != 15:
        raise RuntimeError(ids)
    by = {row["standard_id"]: blob(row) for row in TARGETS}
    if "21U" not in by["NET-03038"] or "业务槽8个" not in by["NET-03038"] or "40U" in by["NET-03038"] or "业务槽16个" in by["NET-03038"] or "7720" in by["NET-03038"]:
        raise RuntimeError("X8A")
    if "6个千兆LAN" not in by["NET-03024"] or "子路由1个千兆WAN" not in by["NET-03024"]:
        raise RuntimeError("H6 kit")
    if "6个千兆" in by["NET-03025"] or "6个千兆" in by["NET-03026"] or "母路由" in by["NET-03025"]:
        raise RuntimeError("H6 child")
    if "4个百兆LAN" in by["NET-03031"] or "4个百兆LAN" not in by["NET-03030"] or "4个百兆LAN" in by["NET-03028"]:
        raise RuntimeError("HG")
    if any(row.get("downlink") or row.get("uplink") for row in TARGETS):
        raise RuntimeError("ports")
    if X16A in "".join(row["url"] for row in TARGETS):
        raise RuntimeError("x16a url")
    counts = {}
    for row in TARGETS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"完全匹配": 1, "三方": 7, "仍未找到": 7}:
        raise RuntimeError(counts)


def dump_database() -> None:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_spec_backfill_{datetime.now():%Y%m%d_%H%M%S}.dump"
    dest.parent.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    if engine.url.password:
        env["PGPASSWORD"] = engine.url.password
    subprocess.run(
        ["pg_dump", "-Fc", "-h", engine.url.host or "localhost", "-p", str(engine.url.port or 5432),
         "-U", engine.url.username or "device_inventory_user",
         "-d", engine.url.database or "device_inventory_ai_quote_test", "-f", str(dest)],
        check=True, env=env,
    )
    print("backup", dest)


def one(db: Session, standard_id: str) -> NetworkDevice:
    return db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one()


def apply(db: Session) -> None:
    check_lists()
    prices = {}
    for row in TARGETS:
        device = one(db, row["standard_id"])
        if device.model != row["model"] or device.manufacturer != HW or device.spec_product_id or device.is_archived or device.alias:
            raise RuntimeError(row["standard_id"])
        prices[row["standard_id"]] = (device.template_id, device.original_price, device.rack_units)
    frozen = one(db, "NET-03035")
    frozen_snap = (frozen.spec_product_id, frozen.model, frozen.original_price, frozen.template_id, frozen.rack_units, frozen.alias)
    if frozen_snap != (46330, "ME60-X16A", 60000, "T-RTR-AGG-H", 40.0, None):
        raise RuntimeError("X16A")
    if one(db, "NET-03052").spec_product_id is not None or one(db, "NET-03056").spec_product_id is not None:
        raise RuntimeError("pending")
    if one(db, "NET-02992").spec_product_id != 40521:
        raise RuntimeError("skipped")
    dump_database()
    written = [row for row in TARGETS if row["fields"]]
    for row in written:
        device = one(db, row["standard_id"])
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=device.manufacturer, series=device.series, model=device.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site="华为", page_url=row["url"], collect_date="2026-12-16",
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"], pdf_filename=None,
        )
        db.add(spec)
        db.flush()
        for index, (section, name, value) in enumerate(row["fields"]):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        device.spec_product_id = spec.id
        device.spec_match_method = row["method"]
        device.source_level = row["level"]
        device.source_url = row["url"]
        device.evidence_file = None
        device.spec_summary = row["summary"]
        device.switching_cap_gbps = None
        device.downlink_ports = None
        device.uplink_ports = None
        if row["rack"] is not None:
            device.rack_units = row["rack"]
    db.flush()
    for row in written:
        device = one(db, row["standard_id"])
        template_id, original_price, old_rack = prices[row["standard_id"]]
        if device.template_id != template_id or device.original_price != original_price or device.model != row["model"] or device.alias:
            raise RuntimeError(row["standard_id"])
        if device.downlink_ports or device.uplink_ports or device.switching_cap_gbps or not device.spec_product_id:
            raise RuntimeError(row["standard_id"])
        if row["rack"] is None and float(device.rack_units or 0) != float(old_rack or 0):
            raise RuntimeError(row["standard_id"])
        if row["rack"] is not None and float(device.rack_units or 0) != float(row["rack"]):
            raise RuntimeError(row["standard_id"])
    for row in TARGETS:
        if row["fields"]:
            continue
        device = one(db, row["standard_id"])
        if device.spec_product_id or device.model != row["model"]:
            raise RuntimeError(row["standard_id"])
    if (one(db, "NET-03035").spec_product_id, one(db, "NET-03035").rack_units) != (46330, 40.0):
        raise RuntimeError("X16A after")
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    check_lists()
    wb = load_workbook(EXCEL)
    detail, params, third, pending = wb["明细"], wb["参数明细"], wb["三方来源"], wb["待核"]
    if detail.max_row != 2418 or detail.cell(2418, 2).value != "NET-03058" or detail.cell(2368, 2).value != "NET-02990":
        raise SystemExit(f"明细边界不对 {detail.max_row}")
    if third.max_row != 389 or pending.max_row != 194 or wb["并入别名"].max_row != 31:
        raise SystemExit("附表边界不对")
    before = {row: [detail.cell(row, col).value for col in range(1, 17)] for row in range(1, detail.max_row + 1)}
    params_before = params.max_row
    located: dict[str, list[int]] = {}
    for excel_row in range(2, detail.max_row + 1):
        located.setdefault(detail.cell(excel_row, 2).value, []).append(excel_row)
    edited = set()
    third_added = 0
    for row in TARGETS:
        hits = located.get(row["standard_id"], [])
        if len(hits) != 1:
            raise SystemExit(row["standard_id"])
        excel_row = hits[0]
        current = before[excel_row]
        if current[3] != row["model"] or current[4] != "仍未找到" or current[5] != row["model"]:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        _put(detail, excel_row, 5, row["disposition"])
        _put(detail, excel_row, 8, row["url"])
        _put(detail, excel_row, 10, len(row["fields"]) if written else 0)
        _put(detail, excel_row, 11, row.get("summary"))
        _put(detail, excel_row, 12, row["basis"])
        _put(detail, excel_row, 13, row.get("confidence"))
        _put(detail, excel_row, 14, row.get("source_kind"))
        _put(detail, excel_row, 15, row.get("source_name"))
        _put(detail, excel_row, 16, None if written else row["basis"])
        edited.add(excel_row)
        if written:
            for section, name, value in row["fields"]:
                excel_row_param = params.max_row + 1
                for col, cell in enumerate(["网络", row["standard_id"], HW, row["model"], row["disposition"], section, name, value], 1):
                    _put(params, excel_row_param, col, cell)
            if row["disposition"] == "三方":
                third_added += 1
                excel_row_third = third.max_row + 1
                for col, cell in enumerate(["网络", row["standard_id"], HW, row["model"], row["source_name"], row["url"], "低", row["basis"]], 1):
                    _put(third, excel_row_third, col, cell)
    for excel_row, values in before.items():
        now = [detail.cell(excel_row, col).value for col in range(1, 17)]
        if excel_row not in edited and now != values:
            raise SystemExit(f"第 {excel_row} 行被改动")
        if excel_row in edited:
            for col in (1, 2, 3, 4, 6, 7, 9):
                if now[col - 1] != values[col - 1]:
                    raise SystemExit(f"{now[1]} 第 {col} 列被改动")
    if detail.cell(located["NET-03035"][0], 5).value != "完全匹配" or detail.cell(located["NET-03035"][0], 8).value != X16A:
        raise SystemExit("X16A 行被改")
    if detail.max_row != 2418 or pending.max_row != 194 or wb["并入别名"].max_row != 31:
        raise SystemExit("行数变了")
    if third_added != 7 or third.max_row != 396:
        raise SystemExit(f"三方行数 {third.max_row}")
    if params.max_row != params_before + sum(len(row["fields"]) for row in TARGETS):
        raise SystemExit("参数行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third.auto_filter.ref = f"A1:H{third.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 15 条只改原行：新写入 8，其中完全匹配 1、三方 7，仍未找到 7，待核 0。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 8, 1, 7, 7, 0)


def main() -> None:
    db = SessionLocal()
    try:
        apply(db)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    update_excel()


if __name__ == "__main__":
    main()
