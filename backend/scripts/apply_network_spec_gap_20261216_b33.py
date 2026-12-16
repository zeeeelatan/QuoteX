"""补 NET-02193 到 NET-02242 这 50 条斐讯。

PoE 后缀、口数和 FS3152 的旧对比页不混抄。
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
BATCH = "网络规格补采20261216-b33"
PH = "斐讯/PHICOMM"


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def item(**kwargs):
    kwargs.setdefault("rack", None)
    kwargs.setdefault("fields", [])
    kwargs.setdefault("brand", PH)
    return kwargs


def third(standard_id, model, url, summary, basis, fields):
    return item(
        standard_id=standard_id, model=model, disposition="三方", url=url,
        source_name="中关村在线", source_kind="三方", confidence="低", channel="三方",
        level="C", method="三方页面/型号精确匹配", note="中关村在线参数页，低置信。",
        basis=basis, summary=summary, fields=fields,
    )


def miss(standard_id, model, basis, url=None):
    return item(standard_id=standard_id, model=model, disposition="仍未找到", url=url, basis=basis)


WRITTEN = [
    third("NET-02200", "FS3124U", "https://detail.zol.com.cn/pk/225965_225967.shtml",
          "三层；20 个 SFP 加 4 组千兆光电复用；交换容量 64Gbps 写在规格文本里",
          "对比页单独一列点名 FS3124U。20 个光口、64Gbps、36Mpps、80W。没有抄旁边 FS3152 的 48 个电口和 280Gbps，也没有抄 FIS3124。",
          rows(("接口", "端口", "20个SFP端口，4组千兆SFP光电复用口"),
               ("性能", "交换", "交换容量64Gbps，包转发率36Mpps"),
               ("电源", "功耗", "80W；AC 100-240V"))),
    third("NET-02201", "FS3152", "https://detail.zol.com.cn/pk/225965_225967.shtml",
          "三层；48 个千兆口加 4 组千兆光电复用；交换容量 280Gbps 写在规格文本里",
          "这一列单独点名 FS3152，48 个千兆口和 280Gbps 背板对得上。没有用和 FS2108 对不上的那一页，也没有抄 FS3124U 的 20 个光口。上下联不拆进端口列。",
          rows(("接口", "端口", "48个千兆口，4组千兆SFP光电复用口"),
               ("性能", "交换", "交换容量280Gbps，包转发率131Mpps"),
               ("电源", "功耗", "40W；AC 100-240V"))),
    third("NET-02206", "FS3600-24E", "https://detail.zol.com.cn/switches/index200081.shtml",
          "二层；24 个百兆电口、2 个千兆电口、2 组千兆 SFP 复用；交换容量 36Gbps 写在规格文本里",
          "产品页点名 FS3600-24E。包转发 9.6Mpps，MAC 8K，端口数 28。没有 PoE 功率。没有抄 48E 的 48 个百兆口和 13.1Mpps。",
          rows(("接口", "端口", "24个10/100M以太网电口，2个千兆电口，2组千兆SFP光电复用口；端口数量28个"),
               ("性能", "交换", "交换容量36Gbps，包转发率9.6Mpps，MAC地址表8K"),
               ("功能", "特性", "二层，可堆叠；页面没有写PoE"))),
    third("NET-02207", "FS3600-48E", "https://detail.zol.com.cn/switches/index200070.shtml",
          "二层；48 个百兆电口、2 个千兆电口、2 组 SFP 复用；交换容量 36Gbps 写在规格文本里",
          "产品页点名 FS3600-48E。包转发 13.1Mpps，MAC 16K，端口数 52。没有抄 24E 的 24 个百兆口，也没有抄带 P 型号的供电功率。",
          rows(("接口", "端口", "48个百兆电口，2个千兆电口，2组SFP千兆光电复用口；端口数量52个"),
               ("性能", "交换", "交换容量36Gbps，包转发率13.1Mpps，MAC地址表16K"),
               ("功能", "特性", "二层，可堆叠；页面没有写PoE"))),
    third("NET-02222", "FS6850-24X", "https://detail.zol.com.cn/pk/200158_241237.shtml",
          "三层；24 个千兆电口、4 组千兆 SFP 复用、1 个万兆 XFP；交换容量 240Gbps 写在规格文本里",
          "对比页单独一列点名 FS6850-24X。有 1 个万兆 XFP，包转发 96Mpps，最大 60W。没有抄旁边光口款的 24 个 SFP，也没有抄 48X。",
          rows(("接口", "端口", "24个千兆电口，4个千兆SFP光电复用口，1个万兆XFP端口"),
               ("性能", "交换", "交换容量240Gbps，包转发率96Mpps"),
               ("电源", "功耗", "最大60W；AC 110-240V"))),
    third("NET-02225", "FS6850-48X", "https://detail.zol.com.cn/switches/index270165.shtml",
          "三层；48 个千兆电口、4 组千兆 SFP 复用、1 个万兆 XFP；交换容量 240Gbps 写在规格文本里",
          "产品页点名 FS6850-48X。端口数 53，包转发 131Mpps，MAC 64K。DRAM 64MB 不记成缓存。没有抄 24X 的 24 个电口，也没有抄 48X4。",
          rows(("接口", "端口", "48个千兆电口，4个千兆SFP光电复用口，1个万兆XFP端口；端口数量53个"),
               ("性能", "交换", "交换容量240Gbps，包转发率131Mpps，MAC地址表64K"),
               ("系统", "内存", "DRAM内存64MB；RISC 300MHz"),
               ("电源", "供电", "页面未写PoE功率"))),
    third("NET-02233", "FS824", "https://detail.zol.com.cn/pk/104417_202383.shtml",
          "二层；24 个百兆电口；交换容量 4.8Gbps 写在规格文本里",
          "对比页单独一列点名 FS824。24 个 10/100Mbps 口，包转发 3.6Mpps，13.4W。旁边中兴那一列是千兆口，没有抄过来。",
          rows(("接口", "端口", "24个10/100Mbps自适应RJ-45以太网端口"),
               ("性能", "交换", "交换容量4.8Gbps，包转发率3.6Mpps"),
               ("电源", "功耗", "13.4W；AC 100-240V 50-60Hz"))),
    third("NET-02239", "FS950", "https://detail.zol.com.cn/201/200084/param.shtml",
          "二层；48 个百兆电口加 2 个千兆上联；交换容量 13.6Gbps 写在规格文本里",
          "参数页点名 FS950。端口数 50，最大 28W。44mm 未写成 U。没有抄 FS824 的 24 个口。上下联不拆进端口列。",
          rows(("接口", "端口", "48个10/100Mbps自适应RJ45端口，2个10/100/1000Mbps以太网上联端口；端口数量50个"),
               ("性能", "交换", "交换容量13.6Gbps，MAC地址表8K"),
               ("电源", "功耗", "最大28W；尺寸440×230×44mm，页面未写U"))),
]

UNWRITTEN = [
    miss("NET-02193", "FS2124", "没有点名 FS2124 的参数页。没有抄 FS2124U。"),
    miss("NET-02194", "FS2124U", "没有点名 FS2124U 的参数页。"),
    miss("NET-02195", "FS2152", "交换机列表只写了千兆和二层，没有口数。不按型号补端口。",
         "https://detail.zol.com.cn/pro_sub_manu/switches_33540.html"),
    miss("NET-02196", "FS3024", "没有点名 FS3024 的参数页。"),
    miss("NET-02197", "FS3048", "没有点名 FS3048 的参数页。"),
    miss("NET-02198", "FS3112U", "没有点名 FS3112U 的参数页。"),
    miss("NET-02199", "FS3124", "参数页点名的是 FIS3124，不是 FS3124。没有抄那一页的 24 个千兆口。",
         "https://detail.zol.com.cn/switches/index241193.shtml"),
    miss("NET-02202", "FS3200-26", "没有点名 FS3200-26 的参数页。列表里的 FS3200-48 不是这一行。"),
    miss("NET-02203", "FS3400-24E", "没有点名 FS3400-24E 的口数。没有抄 FS3600-24E。"),
    miss("NET-02204", "FS3400-26", "没有点名 FS3400-26 的参数页。"),
    miss("NET-02205", "FS3450-24E", "没有点名 FS3450-24E 的参数页。"),
    miss("NET-02208", "FS3600-P24E", "没有点名 FS3600-P24E 的参数页。没有把 24E 的口数抄过来，也没有补 PoE 功率。"),
    miss("NET-02209", "FS3600-P8", "没有点名 FS3600-P8 的参数页。没有抄 24E 或 48E。"),
    miss("NET-02210", "FS3800-16", "没有点名 FS3800-16 的口数。列表只有类型，不补 16 个口。"),
    miss("NET-02211", "FS3800-24", "没有点名 FS3800-24 的口数。没有抄 FS3800-48。"),
    miss("NET-02212", "FS3800-48", "交换机列表只写了千兆和二层，没有口数。不按型号补 48 个口。",
         "https://detail.zol.com.cn/pro_sub_manu/switches_33540.html"),
    miss("NET-02213", "FS3800-8", "没有点名 FS3800-8 的参数页。"),
    miss("NET-02214", "FS3800-U24", "没有点名 FS3800-U24 的参数页。没有抄电口款。"),
    miss("NET-02215", "FS6800-24-DC", "产品页点名的是 FS6800-24，不是带 DC 的这一行。没有抄那一页的 24 个千兆电口。",
         "https://detail.zol.com.cn/switches/index200138.shtml"),
    miss("NET-02216", "FS6800-24E", "没有点名 FS6800-24E。没有抄 FS6800-24，也没有抄带 P 的功率。"),
    miss("NET-02217", "FS6800-48-DC", "没有点名 FS6800-48-DC 的参数页。"),
    miss("NET-02218", "FS6800-P48", "列表只写了千兆和三层，没有口数和 PoE 功率。不补。",
         "https://detail.zol.com.cn/pro_sub_manu/switches_33540.html"),
    miss("NET-02219", "FS6800-U12-DC", "没有点名 FS6800-U12-DC 的参数页。"),
    miss("NET-02220", "FS6800-U24-DC", "没有点名 FS6800-U24-DC 的参数页。"),
    miss("NET-02221", "FS6800-U24E", "没有点名 FS6800-U24E 的参数页。"),
    miss("NET-02223", "FS6850-24X2", "没有点名 FS6850-24X2。没有抄 24X 的 1 个万兆口。"),
    miss("NET-02224", "FS6850-24X4", "列表只写了万兆和三层，没有口数。没有抄 24X。",
         "https://detail.zol.com.cn/pro_sub_manu/switches_33540.html"),
    miss("NET-02226", "FS6850-48X4", "列表只写了万兆和三层，没有口数。没有抄 48X 的 1 个 XFP。",
         "https://detail.zol.com.cn/pro_sub_manu/switches_33540.html"),
    miss("NET-02227", "FS6850-U24X", "对比页点名的是 FS6850-U24，不是 FS6850-U24X。没有抄那一列的 24 个光口。"),
    miss("NET-02228", "FS6850-U24X2", "没有点名 FS6850-U24X2 的参数页。"),
    miss("NET-02229", "FS6850-U24X4", "列表只写了万兆和三层，没有口数。",
         "https://detail.zol.com.cn/pro_sub_manu/switches_33540.html"),
    miss("NET-02230", "FS804U", "列表只写了百兆和二层，没有口数。不按型号补 4 个口。",
         "https://detail.zol.com.cn/pro_sub_manu/switches_33540.html"),
    miss("NET-02231", "FS808", "没有点名 FS808 的参数页。列表里的 FS808V 不是这一行。"),
    miss("NET-02232", "FS816", "没有点名 FS816 的参数页。"),
    miss("NET-02234", "FS826", "没有点名 FS826 的参数页。没有抄 FS824 的 24 个百兆口。"),
    miss("NET-02235", "FS905", "没有点名 FS905 的参数页。"),
    miss("NET-02236", "FS908", "没有点名 FS908 的参数页。"),
    miss("NET-02237", "FS916", "没有点名 FS916 的参数页。"),
    miss("NET-02238", "FS924", "没有点名 FS924 的参数页。没有抄 FS950。"),
    miss("NET-02240", "FTG601C", "没有点名 FTG601C 的参数页。没有抄 FTG601U。"),
    miss("NET-02241", "FTG601U", "没有点名 FTG601U 的参数页。"),
    miss("NET-02242", "FWR600", "没有点名 FWR600 的参数页。没有把交换机口数抄到这一行。"),
]


def blob(row) -> str:
    parts = [row.get("summary") or ""]
    parts.extend(value for _section, _name, value in row["fields"])
    return "\n".join(parts)


def check_lists() -> None:
    rows_all = WRITTEN + UNWRITTEN
    ids = [row["standard_id"] for row in rows_all]
    if len(ids) != 50 or set(ids) != {f"NET-{i:05d}" for i in range(2193, 2243)}:
        raise RuntimeError("范围不对")
    text = {row["standard_id"]: blob(row) for row in rows_all}
    if "20个SFP" not in text["NET-02200"] or "64Gbps" not in text["NET-02200"] or "80W" not in text["NET-02200"] or "280Gbps" in text["NET-02200"] or "48个千兆" in text["NET-02200"]:
        raise RuntimeError("FS3124U 抄了 3152")
    if "48个千兆口" not in text["NET-02201"] or "280Gbps" not in text["NET-02201"] or "40W" not in text["NET-02201"] or "20个SFP" in text["NET-02201"] or "64Gbps" in text["NET-02201"] or "XFP" in text["NET-02201"]:
        raise RuntimeError("FS3152 抄了别的型号")
    if "225967_226550" in (text["NET-02201"] + str(next(row["url"] for row in rows_all if row["standard_id"] == "NET-02201"))):
        raise RuntimeError("FS3152 用了 FS2108 那一页")
    if "24个10/100M" not in text["NET-02206"] or "9.6Mpps" not in text["NET-02206"] or "8K" not in text["NET-02206"] or "48个百兆" in text["NET-02206"] or "13.1Mpps" in text["NET-02206"] or "PoE" in text["NET-02206"].split("没有")[0]:
        raise RuntimeError("24E 抄了 48E 或 PoE")
    if "48个百兆电口" not in text["NET-02207"] or "13.1Mpps" not in text["NET-02207"] or "16K" not in text["NET-02207"] or "24个10/100M" in text["NET-02207"] or "9.6Mpps" in text["NET-02207"]:
        raise RuntimeError("48E 抄了 24E")
    if "24个千兆电口" not in text["NET-02222"] or "96Mpps" not in text["NET-02222"] or "XFP" not in text["NET-02222"] or "60W" not in text["NET-02222"] or "48个千兆电口" in text["NET-02222"]:
        raise RuntimeError("24X 抄了 48X")
    if "48个千兆电口" not in text["NET-02225"] or "240Gbps" not in text["NET-02225"] or "XFP" not in text["NET-02225"] or "64K" not in text["NET-02225"] or "280Gbps" in text["NET-02225"] or "96Mpps" in text["NET-02225"]:
        raise RuntimeError("48X 抄了 24X 或 3152")
    if "24个10/100Mbps" not in text["NET-02233"] or "4.8Gbps" not in text["NET-02233"] or "3.6Mpps" not in text["NET-02233"] or "13.6Gbps" in text["NET-02233"] or "48个" in text["NET-02233"]:
        raise RuntimeError("FS824 抄了 950")
    if "48个10/100Mbps" not in text["NET-02239"] or "13.6Gbps" not in text["NET-02239"] or "28W" not in text["NET-02239"] or "4.8Gbps" in text["NET-02239"] or "24个10/100" in text["NET-02239"]:
        raise RuntimeError("FS950 抄了 824")
    counts = {}
    for row in rows_all:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        if row["rack"] is not None or row["brand"] != PH:
            raise RuntimeError(row["standard_id"])
        if row["fields"] and row["disposition"] != "三方":
            raise RuntimeError(row["standard_id"])
        if row.get("note") and len(row["note"]) > 255:
            raise RuntimeError(row["model"])
    if counts != {"三方": 8, "仍未找到": 42}:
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
    for row in WRITTEN + UNWRITTEN:
        device = one(db, row["standard_id"])
        if device.model != row["model"] or device.manufacturer != row["brand"] or device.spec_product_id or device.is_archived:
            raise RuntimeError(f"{row['standard_id']} 不能写 {device.model!r} {device.manufacturer!r}")
        prices[row["standard_id"]] = (device.template_id, device.original_price, device.rack_units)
    dump_database()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=device.manufacturer, series=device.series, model=device.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["source_name"], page_url=row["url"], collect_date="2026-12-16",
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"],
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
    db.flush()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        template_id, original_price, old_rack = prices[row["standard_id"]]
        if device.template_id != template_id or device.original_price != original_price or float(device.rack_units or 0) != float(old_rack or 0):
            raise RuntimeError(row["standard_id"])
        if device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports:
            raise RuntimeError(row["standard_id"])
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, third_ws, pending, alias = wb["明细"], wb["参数明细"], wb["三方来源"], wb["待核"], wb["并入别名"]
    if detail.max_row != 1668 or detail.cell(1668, 2).value != "NET-02192" or detail.cell(1619, 2).value != "NET-02143":
        raise SystemExit("明细边界不对")
    if third_ws.max_row != 348 or pending.max_row != 168 or alias.max_row != 31:
        raise SystemExit("附表边界不对")
    tail = [detail.cell(1668, col).value for col in range(1, 17)]
    existing = {detail.cell(row, 2).value for row in range(2, detail.max_row + 1)}
    third_added = 0
    for row in sorted(WRITTEN + UNWRITTEN, key=lambda item: int(item["standard_id"].split("-")[1])):
        if row["standard_id"] in existing:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        excel_row = detail.max_row + 1
        values = [
            "网络", row["standard_id"], row["brand"], row["model"], row["disposition"], row["model"], "",
            row.get("url"), None, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
            row.get("confidence"), row.get("source_kind"), row.get("source_name"),
            None if written else row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, excel_row, col, value)
        if written:
            for section, name, value in row["fields"]:
                excel_row = params.max_row + 1
                for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["disposition"], section, name, value], 1):
                    _put(params, excel_row, col, cell)
        if row["disposition"] == "三方":
            third_added += 1
            excel_row = third_ws.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["source_name"], row["url"], "低", row["basis"]], 1):
                _put(third_ws, excel_row, col, cell)
    if detail.max_row != 1718 or detail.cell(1669, 2).value != "NET-02193" or detail.cell(1718, 2).value != "NET-02242":
        raise SystemExit(f"追加不对 {detail.max_row}")
    if [detail.cell(1668, col).value for col in range(1, 17)] != tail or third_added != 8:
        raise SystemExit("数量不对")
    if third_ws.max_row != 356 or pending.max_row != 168 or alias.max_row != 31:
        raise SystemExit("附表行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third_ws.auto_filter.ref = f"A1:H{third_ws.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-02193 至 NET-02242 这 50 条：完全匹配 0，系列级参数 0，三方 8，仍未找到 42，待核 0，并入别名 0。PoE 后缀和 FS3152 的旧对比页没有混抄。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)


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
