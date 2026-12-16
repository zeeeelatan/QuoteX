"""补 NET-01323 到 NET-01389 里还没有规格页的 50 条。

跳过已有规格的 17 条。后缀和口数只抄该型号自己的列。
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
BATCH = "网络规格补采20261216-b20"
BL = "必联/B-Link"
BD = "博达通信/BDCOM"
BIN = "冰川/Bintran"
ICE = "冰河/bing he"
LOW = "经销商参数页，低置信。"
OFF = "官网产品页。"
UWDS = "https://product.pconline.com.cn/history/wireless_router/b-link/c13855/s5.shtml"
ULIST = "https://product.pconline.com.cn/history/wireless_router/b-link/c13851/list.shtml"
UWR = "https://product.pconline.com.cn/wireless_router/b-link/538221_detail.html"
U4122 = "https://detail.zol.com.cn/1282/1281424/param.shtml"
UX = "https://detail.zol.com.cn/pro_sub_manu/wireless_router_33361.html"
UALIEF = "https://www.alief-dz.com/produit/bsr2800-20/"
UONU = "https://bdcom.cn/data_onu/68.html"
UGP = "https://www.landatel.com/web/image/4141956?unique=13da491a50fcb3dad613b0cc3ef3064f39c68ae8"
UP3310 = "https://www.comx.co.za/download/bdcom/197568_PDF1.pdf"
U4F = "https://www.landatel.com/en_US/shop/product/bdcom-gp1702-4f-bdcom-gp1702-4f-onu-1gpon-sc-upc-1-gigabit-3-fast-ethernet-ports-10552"
SKIPPED = {
    "NET-01339", "NET-01340", "NET-01344", "NET-01345", "NET-01346", "NET-01347", "NET-01348",
    "NET-01356", "NET-01357", "NET-01359", "NET-01360", "NET-01361", "NET-01362",
    "NET-01377", "NET-01378", "NET-01386", "NET-01387",
}


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def item(**kwargs):
    kwargs.setdefault("rack", None)
    kwargs.setdefault("fields", [])
    return kwargs


def third(standard_id, model, brand, url, source, summary, basis, fields):
    return item(
        standard_id=standard_id, model=model, brand=brand, disposition="三方", url=url,
        source_name=source, source_kind="三方", confidence="低", channel="三方", level="C",
        method="三方页面/型号精确匹配", note=LOW, basis=basis, summary=summary, fields=fields,
    )


def official(standard_id, model, url, source, summary, basis, fields, rack=None, note=OFF):
    return item(
        standard_id=standard_id, model=model, brand=BD, disposition="完全匹配", url=url,
        source_name=source, source_kind="官网", confidence="高", channel="官网", level="A",
        method="官网文档/型号段落", note=note, basis=basis, summary=summary, fields=fields, rack=rack,
    )


def miss(standard_id, model, brand, disposition, url, basis):
    return item(standard_id=standard_id, model=model, brand=brand, disposition=disposition, url=url, basis=basis)


WRITTEN = [
    third("NET-01324", "BL-WP02-N1", BL, UWDS, "太平洋电脑网",
          "最高 300Mbps；1 个百兆 WAN 加 4 个百兆 LAN；2 根外置天线",
          "太平洋历史页点名 BL-WP02-N1。标准栏有 802.11a，工作频段只写 2.4GHz，不把 11a 写成 5GHz。",
          rows(("无线", "射频", "标准栏写了802.11a/g/b，工作频段只写2.4GHz，最高300Mbps"),
               ("无线", "天线", "2根外置天线，3dBi"),
               ("接口", "端口", "WAN 1个10/100，LAN 4个10/100"))),
    third("NET-01325", "BL-WP03", BL, UWDS, "太平洋电脑网",
          "2.4GHz 11n；1 个 WAN 加 4 个 LAN，没写口速；1 根外置天线",
          "太平洋历史页点名 BL-WP03。没有速率和口速，不从 WP03-G1 的 150Mbps 抄。",
          rows(("无线", "射频", "802.11n/g/b，2.4GHz，页面没写速率"),
               ("无线", "天线", "1根外置天线，3dBi"),
               ("接口", "端口", "1个WAN，4个LAN，页面没写口速"))),
    third("NET-01326", "BL-WP03-G1", BL, UWDS, "太平洋电脑网",
          "2.4GHz 最高 150Mbps；1 个百兆 WAN 加 4 个百兆 LAN；1 根外置天线",
          "太平洋历史页有 BL-WP03-G1 自己的一行。没有抄 WP02-G1 的 300Mbps 和 2 根天线。",
          rows(("无线", "射频", "802.11n/g/b，2.4GHz，最高150Mbps"),
               ("无线", "天线", "1根外置全向天线，3dBi"),
               ("接口", "端口", "WAN 1个10/100，LAN 4个10/100"))),
    third("NET-01327", "BL-WP03-N1", BL, UWDS, "太平洋电脑网",
          "2.4GHz 最高 150Mbps；1 个百兆 WAN 加 4 个百兆 LAN；1 根外置天线",
          "太平洋历史页有 BL-WP03-N1 自己的一行。天线类型没有写全向，不从 G1 补。",
          rows(("无线", "射频", "802.11n/g/b，2.4GHz，最高150Mbps"),
               ("无线", "天线", "1根外置天线，3dBi"),
               ("接口", "端口", "WAN 1个10/100，LAN 4个10/100"))),
    third("NET-01328", "BL-WP04", BL, ULIST, "太平洋电脑网",
          "1 个百兆 WAN 加 4 个百兆 LAN；2 根外置天线",
          "太平洋外置天线列表点名 BL-WP04。没有写无线速率。",
          rows(("无线", "标准", "802.11n/g/b，802.3，802.3u"),
               ("无线", "天线", "2根外置天线"),
               ("接口", "端口", "WAN 1个10/100BaseT，LAN 4个10/100"))),
    third("NET-01331", "BL-WR100N", BL, ULIST, "太平洋电脑网",
          "2.4GHz 最高 150Mbps；页面没写端口",
          "太平洋列表点名 BL-WR100N。没有端口，不从别的 150Mbps 型号抄口数。",
          rows(("无线", "射频", "802.11b/g/n，2.4GHz，最高150Mbps"))),
    third("NET-01333", "BL-WR2000", BL, UWR, "太平洋电脑网",
          "2.4GHz 最高 300Mbps；1 个百兆 WAN 加 4 个百兆 LAN",
          "太平洋参数页点名 BL-WR2000。天线只写了增益，没有根数。",
          rows(("无线", "射频", "802.11b/g/n，2.4GHz，最高300Mbps"),
               ("无线", "天线", "增益5dBi，页面没写根数"),
               ("接口", "端口", "WAN 1个10/100，LAN 4个10/100"),
               ("结构", "尺寸", "173×118×175mm，440g"),
               ("电源", "供电", "12V 1A"))),
    third("NET-01336", "BL-WR4122H", BL, U4122, "中关村在线",
          "双频最高 1200Mbps；1 个千兆 WAN 加 4 个千兆 LAN；6 根天线",
          "中关村在线参数页点名 BL-WR4122H。2.4GHz 最高 300Mbps、5GHz 最高 867Mbps 是无线速率上限。标准栏写成 IEEE 802.11.ac。",
          rows(("无线", "射频", "双频，最高1200Mbps；2.4GHz最高300Mbps，5GHz最高867Mbps"),
               ("无线", "天线", "6根外置天线，5dBi，不可拆"),
               ("接口", "端口", "WAN 1个10/100/1000，LAN 4个10/100/1000，1个USB 3.0"),
               ("结构", "尺寸", "279×165×186mm，1500g"),
               ("电源", "供电", "DC 12V，1A"))),
    third("NET-01337", "BL-X20", BL, UX, "中关村在线",
          "双频最高 1200Mbps；1 个百兆 WAN 加 4 个百兆 LAN",
          "中关村在线型号表有 BL-X20 自己的一行。没有抄 BL-WR4122H 的千兆口。",
          rows(("无线", "射频", "双频2.4GHz和5GHz，最高1200Mbps"),
               ("接口", "端口", "WAN 1个10/100，LAN 4个10/100"))),
    third("NET-01338", "BL-X22", BL, UX, "中关村在线",
          "双频最高 1200Mbps；1 个百兆 WAN 加 4 个百兆 LAN",
          "中关村在线型号表有 BL-X22 自己的一行，口速和 X20 相同，仍按这一行写，不改成千兆。",
          rows(("无线", "射频", "双频2.4GHz和5GHz，最高1200Mbps"),
               ("接口", "端口", "WAN 1个10/100，LAN 4个10/100"))),
    third("NET-01352", "BSR2800-20", BD, UALIEF, "经销商规格表",
          "1U；2 个千兆 Combo 加 4 个千兆电口；2 个 HIC 槽",
          "经销商页的型号列和订购行都点名 BSR2800-20。同页另一段写的是 BSR2800-20+ 和 4 个百兆 LAN，不采用。转发 1Mpps 是上限。",
          rows(("接口", "固定口", "1个Console，1个USB2.0，2个GE Combo，4个GE-TX"),
               ("接口", "扩展", "2个HIC槽，内置加密引擎"),
               ("性能", "转发", "页面写PPS 1Mpps，是处理能力上限"),
               ("硬件", "存储", "Flash 32MB，SDRAM 512MB"),
               ("结构", "高度", "紧凑机箱，1U"))),
    official("NET-01370", "GP1702-4G", UONU, "博达通信",
             "1 个 PON 口加 4 个千兆电口；塑料壳",
             "官网订购行点名 GP1702-4G。订购行写 DC12V/0.5A，同页参数区写成 12V/1A，两处都保留。",
             rows(("接口", "端口", "1个GPON/EPON SC/UPC，4个千兆RJ45"),
                  ("结构", "外壳", "塑料壳"),
                  ("电源", "供电", "订购行写DC12V/0.5A，同页参数区写成12V/1A"))),
    third("NET-01371", "GP1702-4G-IE", BD, UGP, "厂商规格书转载",
          "1 个 PON 口加 4 个千兆电口；工作温度写到 70℃",
          "规格书型号列表有 GP1702-4G-IE 自己的一项，写 1 个 SC/UPC 和 4 个 GE。没有抄 4F 的百兆口。",
          rows(("接口", "端口", "1个SC/UPC，4个GE电口"),
               ("环境", "温度", "页面写工作温度可达70℃"))),
    official("NET-01372", "GP1702-4GM", UONU, "博达通信",
             "1 个 PON 口加 4 个千兆电口；金属壳",
             "官网订购行点名 GP1702-4GM，金属壳，DC12V/0.5A。没有把 4G 的塑料壳尺寸抄过来。",
             rows(("接口", "端口", "1个GPON/EPON SC/UPC，4个千兆RJ45"),
                  ("结构", "外壳", "金属壳"),
                  ("电源", "供电", "DC12V/0.5A"))),
    third("NET-01373", "GP1702-4G-POE", BD, UGP, "厂商规格书转载",
          "1 个 PON 口加 4 个千兆 PoE 电口",
          "规格书型号列表有 GP1702-4G-POE 自己的一项。供电电压在表格里和相邻列贴在一起，不抄电压。",
          rows(("接口", "端口", "1个SC/UPC，4个GE PoE电口"))),
    official("NET-01389", "P3310D", UP3310, "博达通信",
             "1U；4 个 EPON 口；上联为千兆电口、SFP 和 Combo",
             "规格书只有 P3310D 这一列。PDF 下载返回 403，没有保存文件。背板 20Gbps 留在文本里。",
             rows(("接口", "PON", "4个EPON口，分光比最高1:64"),
                  ("接口", "上联", "2个GE电口，2个GE SFP，2个GE SFP/TX Combo"),
                  ("接口", "管理", "1个RJ45 Console，1个Mini-USB Console，1个带外口"),
                  ("硬件", "容量", "DRAM 128MB，Flash 32MB，背板20Gbps，MAC 8K"),
                  ("结构", "高度", "1U，支持双电源")),
             rack=1.0,
             note="规格书链接，文件未能下载。"),
]
WRITTEN[10]["rack"] = 1.0
UNWRITTEN = [
    miss("NET-01323", "BL-WP02-G1", BL, "待核", "https://product.pconline.com.cn/wireless_router/b-link/450554_detail.html",
         "参数页端口写 1 个百兆 WAN 和 4 个百兆 LAN，有线标准同时列了 802.3ab。不把口改成千兆。"),
    miss("NET-01329", "BL-WP05", BL, "待核", UWDS,
         "规格行写最高 450Mbps、3 根天线；介绍正文写最高 300Mbps、2 根天线。不选。"),
    miss("NET-01368", "GP1702-4F", BD, "待核", U4F,
         "规格表写 1 个千兆加 3 个百兆，同页另一句写成 4 个百兆口。不选。"),
]
UNWRITTEN += [
    miss(sid, model, brand, "仍未找到", "", basis)
    for sid, model, brand, basis in [
        ("NET-01330", "BL-WR1000", BL, "没有找到 BL-WR1000 自己的端口页。"),
        ("NET-01332", "BL-WR1230G", BL, "没有找到 BL-WR1230G 自己的规格页。"),
        ("NET-01334", "BL-WR200N", BL, "没有找到 BL-WR200N 自己的规格页。不从 BL-WR2000 抄。"),
        ("NET-01335", "BL-WR4000 V2.0", BL, "只看到 BL-WR4000，没有 V2.0 的独立参数。不抄。"),
        ("NET-01341", "PW300", BIN, "没有找到 PW300 自己的规格页。"),
        ("NET-01342", "K848", ICE, "没有找到 K848 自己的规格页。"),
        ("NET-01343", "BIG2000-05", BD, "已有规格的是 BIG2000-20 和 40，没有 05 这一列。"),
        ("NET-01349", "I-202", BD, "没有找到 I-202 自己的规格页。"),
        ("NET-01350", "BSR2800-02LTE", BD, "规格表没有 02LTE 这一列。不从 BSR2800-20 抄。"),
        ("NET-01351", "BSR2800-04LTE", BD, "规格表没有 04LTE 这一列。"),
        ("NET-01353", "BSR2800-24E", BD, "规格表有 BSR2800-24L，不是 24E。不抄。"),
        ("NET-01354", "BSR2800-62", BD, "没有找到 BSR2800-62 自己的列。"),
        ("NET-01355", "BSR2900-04-5G", BD, "没有找到这一型号的独立列。不从已有的 BSR2900 规格抄。"),
        ("NET-01358", "BSR2900-20B", BD, "已有规格的是 BSR2900-20C，不是 20B。不抄。"),
        ("NET-01363", "BSR2900-LC403", BD, "没有找到 LC403 自己的规格页。"),
        ("NET-01364", "BSR2900-LC518", BD, "没有找到 LC518 自己的规格页。"),
        ("NET-01365", "BSR3800-61", BD, "没有找到 BSR3800-61 自己的规格页。"),
        ("NET-01366", "4860", BD, "没有找到订货号 4860 对应的独立规格。"),
        ("NET-01367", "GP1501DT", BD, "没有找到 GP1501DT 自己的规格页。"),
        ("NET-01369", "GP1702-4FC", BD, "规格书列的是 GP1702-4FC-S，不是 4FC。不抄。"),
        ("NET-01374", "GP1704-4F", BD, "没有找到 GP1704-4F 自己的列。不从 GP1702-4F 抄。"),
        ("NET-01375", "GP3600-08B", BD, "规格书列的是 GP3600-08，不是 08B。不抄。"),
        ("NET-01376", "GP3600-16B", BD, "规格书列的是 GP3600-16，不是 16B。不抄。"),
        ("NET-01379", "P1501DT", BD, "没有找到 P1501DT 自己的规格页。不从 GP1501DT 抄。"),
        ("NET-01380", "P1702-4F", BD, "没有找到不带 G 的 P1702-4F。不从 GP1702-4F 抄。"),
        ("NET-01381", "P1702-4FC", BD, "没有找到 P1702-4FC 自己的列。"),
        ("NET-01382", "P1702-4G", BD, "没有找到不带 G 前缀的 P1702-4G。不从 GP1702-4G 抄。"),
        ("NET-01383", "P1702-4G-M", BD, "订购行是 GP1702-4GM，不是 P1702-4G-M。不抄。"),
        ("NET-01384", "P1702-4G-POE", BD, "规格书列的是 GP1702-4G-POE，不是 P1702-4G-POE。不抄。"),
        ("NET-01385", "P2000-08B", BD, "已有规格的是 P2000-16B 和 24B，没有 08B 这一列。"),
        ("NET-01388", "P3310", BD, "规格书只有 P3310D 这一列。不把 D 后缀的口数抄到 P3310。"),
    ]
]


def blob(fields) -> str:
    return "\n".join(value for _, _, value in fields)


def check_lists() -> None:
    ids = [row["standard_id"] for row in WRITTEN + UNWRITTEN]
    expect = [f"NET-{num:05d}" for num in range(1323, 1390) if f"NET-{num:05d}" not in SKIPPED]
    if sorted(ids, key=lambda sid: int(sid.split("-")[1])) != expect or len(ids) != 50:
        raise RuntimeError(f"不是这 50 条: {len(ids)} {set(expect) - set(ids)}")
    text = {row["standard_id"]: blob(row["fields"]) for row in WRITTEN}
    if "5GHz" in text["NET-01324"] or "802.11a" not in text["NET-01324"]:
        raise RuntimeError("WP02-N1 频段被改写")
    if "10/100" in text["NET-01325"] or "150" in text["NET-01325"]:
        raise RuntimeError("WP03 被补了口速")
    if "全向" not in text["NET-01326"] or "300" in text["NET-01326"]:
        raise RuntimeError("WP03-G1 不对")
    if "全向" in text["NET-01327"] or "150" not in text["NET-01327"]:
        raise RuntimeError("WP03-N1 抄了 G1")
    if "4个" in text["NET-01331"]:
        raise RuntimeError("WR100N 被补了端口")
    if "1200" in text["NET-01333"] or "1000" in text["NET-01337"] or "1000" in text["NET-01338"]:
        raise RuntimeError("百兆路由被写成千兆")
    if "6根" not in text["NET-01336"] or "1000" not in text["NET-01336"]:
        raise RuntimeError("4122H 不对")
    if "24" in text["NET-01352"] or "2个HIC" not in text["NET-01352"] or "1U" not in text["NET-01352"]:
        raise RuntimeError("2800-20 抄了别的列")
    if "塑料" not in text["NET-01370"] or "金属" in text["NET-01370"] or "PoE" in text["NET-01370"]:
        raise RuntimeError("4G 外壳不对")
    if "金属" not in text["NET-01372"] or "塑料" in text["NET-01372"]:
        raise RuntimeError("4GM 外壳不对")
    if "PoE" not in text["NET-01373"] or "3个" in text["NET-01373"]:
        raise RuntimeError("4G-POE 不对")
    if "70" not in text["NET-01371"] or "PoE" in text["NET-01371"]:
        raise RuntimeError("4G-IE 不对")
    if "4个EPON" not in text["NET-01389"] or "1U" not in text["NET-01389"]:
        raise RuntimeError("P3310D 不对")
    counts = {}
    for row in WRITTEN + UNWRITTEN:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        if row.get("note") and len(row["note"]) > 255:
            raise RuntimeError(row["model"])
    if counts != {"完全匹配": 3, "三方": 13, "待核": 3, "仍未找到": 31}:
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
    for sid in SKIPPED:
        if not one(db, sid).spec_product_id:
            raise RuntimeError(f"{sid} 应已有规格")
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
        device.spec_summary = row["summary"]
        if row["rack"] is not None:
            device.rack_units = row["rack"]
        device.switching_cap_gbps = None
        device.downlink_ports = None
        device.uplink_ports = None
    db.flush()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        template_id, original_price, rack = prices[row["standard_id"]]
        expected_rack = row["rack"] if row["rack"] is not None else rack
        if (device.template_id, device.original_price, device.rack_units) != (template_id, original_price, expected_rack):
            raise RuntimeError(f"{row['standard_id']} 价格或高度被改 {device.rack_units}")
        if device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports:
            raise RuntimeError(row["standard_id"])
    for row in UNWRITTEN:
        if one(db, row["standard_id"]).spec_product_id:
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
    if detail.max_row != 1018 or detail.cell(1018, 2).value != "NET-01322" or detail.cell(969, 2).value != "NET-01273":
        raise SystemExit("明细边界不对")
    if detail.cell(440, 5).value != "写法偏差改名" or alias.cell(2, 2).value != "NET-00008" or pending.cell(2, 2).value != "NET-00122":
        raise SystemExit("前序行被改")
    if third_ws.max_row != 230 or pending.max_row != 92 or alias.max_row != 31:
        raise SystemExit("附表边界不对")
    existing = {detail.cell(row, 2).value for row in range(2, detail.max_row + 1)}
    third_added = pending_added = 0
    for row in sorted(WRITTEN + UNWRITTEN, key=lambda item: int(item["standard_id"].split("-")[1])):
        if row["standard_id"] in existing or row["standard_id"] in SKIPPED:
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
        elif row["disposition"] == "待核":
            pending_added += 1
            excel_row = pending.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row.get("url"), row["basis"]], 1):
                _put(pending, excel_row, col, cell)
    new_ids = {detail.cell(row, 2).value for row in range(1019, 1069)}
    if detail.max_row != 1068 or detail.cell(1019, 2).value != "NET-01323" or detail.cell(1068, 2).value != "NET-01389":
        raise SystemExit(f"追加不对 {detail.max_row}")
    if detail.cell(1018, 2).value != "NET-01322" or SKIPPED & new_ids or third_added != 13 or pending_added != 3:
        raise SystemExit(f"数量不对 三方{third_added} 待核{pending_added}")
    if third_ws.max_row != 243 or pending.max_row != 95 or alias.max_row != 31:
        raise SystemExit("附表行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third_ws.auto_filter.ref = f"A1:H{third_ws.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-01323 至 NET-01389 跳过已有规格的 17 条后这 50 条：完全匹配 3，系列级参数 0，三方 13，仍未找到 31，待核 3，并入别名 0。P3310 没有套用 P3310D，GP1702 的后缀没有混用。")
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
