"""补写 0f1b5bc 里只查了官网就记成仍未找到的 23 条艾泰型号。

只接受三方页面上的确切型号，不改 Arista 行。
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
BATCH = "网络规格补采20261216-utt23"
UTT = "艾泰/UTT"
NOTE = "经销商参数页，低置信。"
ZUTT = "https://detail.zol.com.cn/wireless_router/utt/"
TARGETS = [
    "NET-00838", "NET-00840", "NET-00842", "NET-00843", "NET-00844", "NET-00845",
    "NET-00846", "NET-00847", "NET-00848", "NET-00849", "NET-00851", "NET-00852",
    "NET-00853", "NET-00854", "NET-00855", "NET-00856", "NET-00857", "NET-00858",
    "NET-00859", "NET-00861", "NET-00863", "NET-00864", "NET-00865",
]


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def hit(standard_id, model, url, source, summary, basis, fields):
    return {"standard_id": standard_id, "model": model, "url": url, "source_name": source,
            "summary": summary, "basis": basis, "fields": fields}


HITS = [
    hit("NET-00838", "520W", "https://detail.zol.com.cn/wireless_router/index346325.shtml", "中关村在线",
        "最高 300Mbps；WAN 口按 1 到 4 个记下",
        "ZOL 产品页型号是 520W，接口写 1-4 个百兆 WAN。太平洋详情页写 4 个 WAN。按范围记录，不写成固定口数。",
        rows(("性能", "最高传输速率", "300Mbps"),
             ("接口", "网络接口", "1-4个10/100Mbps WAN口"),
             ("无线", "天线", "2根外置天线，7dBi"),
             ("电源", "电源", "AC 100-240V，约6W"),
             ("硬件", "产品尺寸", "233×142×45mm"))),
    hit("NET-00842", "842W", "https://product.pconline.com.cn/wireless_router/utt/549945_detail.html", "太平洋产品报价",
        "2.4GHz；最高 300Mbps；2 根 7dBi",
        "太平洋详情页型号是 842W。详情写 4 个 WAN，同站列表写 1-4 个 WAN 和 1-4 个 LAN，口数按这两处原文留下。",
        rows(("性能", "无线速率", "300Mbps"),
             ("无线", "工作频段", "2.4GHz"),
             ("无线", "天线", "2根可拆卸外置天线，7dBi"),
             ("接口", "广域网接口", "详情页写4个WAN口；同站列表写1-4个WAN、1-4个LAN"),
             ("软件", "VPN", "页面写支持15条TTPT VPN隧道和5条IPSec VPN隧道"))),
    hit("NET-00843", "A307W", "https://net.zol.com.cn/455/4551439.html", "中关村在线",
        "1 个百兆 WAN；4 个百兆 LAN；最高 300Mbps",
        "ZOL 参数表标题是艾泰 A307W。没有抄 A308W 或 A310W。",
        rows(("接口", "网络接口", "1个10/100Mbps WAN口，4个10/100Mbps LAN口"),
             ("性能", "最高传输速率", "300Mbps"),
             ("无线", "天线", "2根不可拆外置全向天线，5dBi"),
             ("电源", "电源", "DC 12V 0.5A，约5W"),
             ("硬件", "产品尺寸", "173×116×24mm"))),
    hit("NET-00844", "A308W", "https://detail.zol.com.cn/wireless_router/index360679.shtml", "中关村在线",
        "1 个百兆 WAN；4 个百兆 LAN；最高 300Mbps",
        "ZOL 产品页型号是 A308W，接口是 1 个百兆 WAN 和 4 个百兆 LAN。",
        rows(("接口", "网络接口", "1个10/100Mbps WAN口，4个10/100Mbps LAN口"),
             ("性能", "最高传输速率", "300Mbps"),
             ("无线", "频率范围", "单频（2.4GHz）"),
             ("无线", "天线", "2根不可拆外置全向天线，5dBi"))),
    hit("NET-00845", "A309W", "https://net.zol.com.cn/579/5796274.html", "中关村在线",
        "1 个百兆 WAN；4 个百兆 LAN；另有 USB 和 TF",
        "ZOL 参数表标题是艾泰 A309W。处理器记为处理器，不是 cache。",
        rows(("接口", "网络接口", "1个10/100Mbps WAN口，4个10/100Mbps LAN口，1个USB接口，1个TF接口"),
             ("性能", "最高传输速率", "300Mbps"),
             ("无线", "天线", "2根外置全向天线，7dBi"),
             ("硬件", "处理器", "MTK 580MHz"),
             ("电源", "电源电压", "DC 12V，0.5A"))),
    hit("NET-00846", "A30W", ZUTT, "中关村在线",
        "最高 300Mbps；1 个百兆口；2 根 3dBi",
        "ZOL 艾泰无线路由器列表中的 A30W 卡片写明最高 300Mbps、1 个百兆口和 2 根 3dBi 天线。卡片没有 LAN 口数量，不补。",
        rows(("性能", "最高传输速率", "300Mbps"),
             ("无线", "频率范围", "单频（2.4GHz）"),
             ("接口", "网络接口", "1×10/100Mbps Base-T RJ-45"),
             ("无线", "天线", "2根外置全向天线，3dBi"))),
    hit("NET-00847", "A310W", "https://product.pconline.com.cn/wireless_router/utt/562112_detail.html", "太平洋产品报价",
        "1 个百兆 WAN；4 个百兆 LAN；最高 300Mbps",
        "太平洋详情页产品型号是 A310W。",
        rows(("接口", "广域网接口", "1×10/100Mbps WAN口"),
             ("接口", "局域网接口", "4×10/100Mbps LAN口"),
             ("性能", "无线速率", "300Mbps"),
             ("无线", "工作频段", "2.4GHz-2.483GHz"),
             ("无线", "天线", "2根外置天线，7dBi"))),
    hit("NET-00848", "A312W", "https://detail.zol.com.cn/1165/1164754/param.shtml", "中关村在线",
        "1 个百兆 WAN；2 个百兆 LAN；4 根 5dBi",
        "ZOL 参数页型号是 A312W，局域网是 2 个口。没有抄成 4 个 LAN。",
        rows(("接口", "网络接口", "1个10/100 Base-T RJ-45 WAN口，2个10/100 Base-T RJ-45 LAN口"),
             ("性能", "最高传输速率", "300Mbps"),
             ("无线", "频率范围", "单频（2.4GHz）"),
             ("无线", "天线", "4根，5dBi"),
             ("电源", "电源", "DC 12V 0.5A"))),
    hit("NET-00849", "A650W", "https://detail.zol.com.cn/wireless_router/index389146.shtml", "中关村在线",
        "最高 750Mbps；1 个百兆 WAN；4 个百兆 LAN",
        "ZOL 产品页型号是 A650W，最高 750Mbps、3 根 5dBi。没有抄 A651W 的 1200Mbps 和 4 根 7dBi。",
        rows(("接口", "网络接口", "1个10/100Mbps WAN口，4个10/100Mbps LAN口"),
             ("性能", "最高传输速率", "750Mbps"),
             ("无线", "频率范围", "双频（2.4GHz，5GHz）"),
             ("无线", "天线", "3根不可拆外置天线，5dBi"),
             ("电源", "电源", "DC 12V 1A，约6W"),
             ("硬件", "产品尺寸", "192×130×26mm"))),
    hit("NET-00851", "A652GW", "https://detail.zol.com.cn/wireless_router/index1204898.shtml", "中关村在线",
        "最高 1200Mbps；1 个百兆口加 4 个百兆口",
        "ZOL 产品页型号是 A652GW。接口格没有标明哪个是 WAN。页面另写 2.4GHz 传输速率 1200Mbps 和 DC 2V，与双频最高 1200Mbps 矛盾，这两项不采用。",
        rows(("性能", "最高传输速率", "1200Mbps"),
             ("无线", "频率范围", "双频（2.4GHz，5GHz）"),
             ("接口", "网络接口", "1个10/100M Base-T RJ-45，4个10/100M Base-T RJ-45"),
             ("无线", "天线", "4根外置全向天线，7dBi；页面写2.4GHz 2根、5GHz 2根"),
             ("硬件", "处理器", "MTK 580MHz"))),
    hit("NET-00852", "A652W", "https://detail.zol.com.cn/wireless_router/index1219212.shtml", "中关村在线",
        "最高 1200Mbps；1 个百兆 WAN；4 个百兆 LAN",
        "ZOL 产品页型号是 A652W。2.4GHz 速率 300Mbps、5GHz 速率 900Mbps 都标成最高速率的拆分，不写成已配置吞吐。",
        rows(("接口", "网络接口", "1个10/100Mbps WAN口，4个10/100Mbps LAN口"),
             ("性能", "最高传输速率", "1200Mbps"),
             ("性能", "频段最高速率", "2.4GHz 300Mbps；5GHz 900Mbps"),
             ("无线", "频率范围", "双频（2.4GHz，5GHz）"),
             ("无线", "天线", "4根外置全向天线，7dBi"))),
    hit("NET-00853", "A655W", "https://network.pconline.com.cn/678/6784699_all.html", "太平洋科技",
        "最高 1200Mbps；1 个百兆 WAN；4 个百兆 LAN；5 根 7dBi",
        "太平洋评测写明 A655W 为 1 个百兆 WAN、4 个百兆 LAN、5 根 7dBi，双频并发最高 1200Mbps。同站产品列表的口数一致。",
        rows(("接口", "网络接口", "1个百兆WAN口，4个百兆LAN口，另有USB和TF口"),
             ("性能", "最高传输速率", "1200Mbps，文中写2.4GHz 300Mbps加5GHz 900Mbps"),
             ("无线", "天线", "5根7dBi不可拆全向天线"))),
    hit("NET-00854", "A755W", "https://product.pconline.com.cn/wireless_router/utt/621694_detail.html", "太平洋产品报价",
        "最高 750Mbps；1 个百兆 WAN；2 个百兆 LAN",
        "太平洋详情页产品型号是 A755W，局域网是 2 个口。没有抄成 4 个 LAN。",
        rows(("接口", "广域网接口", "1×10/100Mbps WAN口"),
             ("接口", "局域网接口", "2×10/100Mbps LAN口"),
             ("接口", "其他接口", "1个USB接口"),
             ("性能", "无线速率", "750Mbps"),
             ("无线", "工作频段", "2.4GHz，5GHz"),
             ("无线", "天线", "3根外置天线，7dBi"),
             ("硬件", "处理器", "MTK 580MHz"),
             ("电源", "电源", "12V，1A"))),
    hit("NET-00856", "D904W", "https://detail.zol.com.cn/1163/1162195/param.shtml", "中关村在线",
        "1 个百兆 WAN；4 个百兆 LAN；最高 300Mbps",
        "ZOL 参数页型号是 D904W。",
        rows(("接口", "网络接口", "1个100M WAN口；4个100M LAN口"),
             ("性能", "最高传输速率", "300Mbps"),
             ("无线", "频率范围", "单频（2.4GHz）"),
             ("无线", "天线", "2根不可拆外置全向天线，7dBi"),
             ("电源", "电源", "DC 12V 0.5A，5W"),
             ("硬件", "产品尺寸", "73×116×24mm"))),
    hit("NET-00857", "D908W", ZUTT, "中关村在线",
        "2 个百兆 WAN；3 个百兆 LAN；最高 300Mbps",
        "ZOL 艾泰无线列表中的 D908W 卡片写明 2 个百兆 WAN 和 3 个百兆 LAN。没有抄 D904W 的 1 个 WAN。",
        rows(("接口", "网络接口", "2个10/100Mbps WAN口，3个10/100Mbps LAN口"),
             ("性能", "最高传输速率", "300Mbps"),
             ("无线", "频率范围", "单频（2.4GHz）"),
             ("无线", "天线", "2根外置全向天线"))),
    hit("NET-00858", "D910", "https://detail.zol.com.cn/router/index1166626.shtml", "中关村在线",
        "1 个百兆 WAN；页面没有 LAN 口数量",
        "ZOL 产品页型号是 D910，只写了 1 个百兆 WAN。没有把别的型号的 LAN 口补上。",
        rows(("接口", "其它端口", "1×10/100M自适应 WAN口"),
             ("电源", "电源电压", "DC 12V 1A，约6W"),
             ("硬件", "产品尺寸", "232×142×45mm"),
             ("硬件", "产品重量", "1.26kg"))),
    hit("NET-00859", "D915W", "https://detail.zol.com.cn/wireless_router/index391423.shtml", "中关村在线",
        "最高 750Mbps；2 个百兆 WAN；3 个百兆 LAN",
        "ZOL 产品页型号是 D915W。没有抄 D908W 的 300Mbps，也没有把太平洋页面的商睿前缀写进型号。",
        rows(("接口", "网络接口", "2个10/100Mbps WAN，3个10/100Mbps LAN口"),
             ("接口", "USB接口", "1个USB接口"),
             ("性能", "最高传输速率", "750Mbps"),
             ("无线", "频率范围", "双频（2.4GHz，5GHz）"),
             ("无线", "天线", "3根外置全向天线，7dBi"))),
    hit("NET-00861", "HiPER 4240G", "http://detail.zol.com.cn/router/index112132.shtml", "中关村在线",
        "4 个 WAN；4 个 LAN；千兆速率",
        "ZOL 产品页型号是 HiPER 4240G。尺寸没有写 U，不改机架高度。",
        rows(("接口", "广域网接口", "4个"),
             ("接口", "局域网接口", "4个"),
             ("性能", "传输速率", "10/100/1000Mbps"),
             ("硬件", "产品尺寸", "440×223×44mm"),
             ("硬件", "产品重量", "3.4kg"),
             ("硬件", "用户数量", "200-300台"))),
    hit("NET-00863", "HiPER 6550G", "https://detail.zol.com.cn/router/index1135752.shtml", "中关村在线",
        "5 个 WAN；1 个 LAN；千兆速率",
        "ZOL 产品页型号是 HiPER 6550G。对比页把思科的 512MB 内存列在两侧，不采用。尺寸写 19 寸加宽，没有写 U。",
        rows(("接口", "广域网接口", "5个"),
             ("接口", "局域网接口", "1个"),
             ("性能", "传输速率", "10/100/1000Mbps"),
             ("电源", "电源功率", "10W"),
             ("硬件", "产品尺寸", "19寸加宽"),
             ("硬件", "产品重量", "4.8kg"))),
    hit("NET-00864", "HiPER 850G", "https://detail.zol.com.cn/router/index1180214.shtml", "中关村在线",
        "4 个千兆 WAN；支持 4 条线路",
        "ZOL 产品页型号是 HiPER 850G。4 条线路是接入能力，不写成已配置端口。高度 43.6mm 但页面没写 U。",
        rows(("接口", "其它端口", "4×千兆WAN口"),
             ("性能", "多线路接入", "4条线路，支持线路备份"),
             ("硬件", "产品尺寸", "442×239×43.6mm"))),
    hit("NET-00865", "S1018GPF-AI", "https://detail.zol.com.cn/1334/1333209/param.shtml", "中关村在线",
        "16 个千兆电口；2 个千兆 SFP；背板 36Gbps",
        "ZOL 参数页型号是 S1018GPF-AI。没有抄 26 口的 S1026GPF-AI。背板带宽留在规格文本，不写入交换容量列。页面没写 U。",
        rows(("接口", "端口描述", "16个10/100/1000M自适应以太网端口，2个1000M SFP光口（独立）"),
             ("接口", "端口数量", "18个"),
             ("性能", "背板带宽", "36Gbps"),
             ("性能", "包转发率", "26.78Mpps"),
             ("硬件", "MAC地址表", "8K"),
             ("硬件", "包缓存", "4Mbit"),
             ("电源", "PoE", "1-16口供电，整机最大250W，单口最大30W"),
             ("硬件", "产品尺寸", "440×232×45mm"))),
]


def blob(fields) -> str:
    return "\n".join(value for _, _, value in fields)


def check_lists() -> None:
    ids = [row["standard_id"] for row in HITS]
    if len(ids) != len(set(ids)) or set(ids) - set(TARGETS):
        raise RuntimeError("补写范围不对")
    if len(TARGETS) - len(ids) != 2 or {"NET-00840", "NET-00855"} & set(ids):
        raise RuntimeError("640E 和 A908 不应写入")
    text = {row["standard_id"]: blob(row["fields"]) for row in HITS}
    if "1200" in text["NET-00849"] or "4根" in text["NET-00849"]:
        raise RuntimeError("A650W 抄了 A651W")
    if "24个" in text["NET-00865"] or "52Gbps" in text["NET-00865"]:
        raise RuntimeError("S1018 抄了 26 口")
    if "2个10/100" not in text["NET-00848"] or "4个10/100 Base-T RJ-45 LAN" in text["NET-00848"]:
        raise RuntimeError("A312W 口数不对")
    if "2×10/100Mbps LAN" not in text["NET-00854"]:
        raise RuntimeError("A755W 口数不对")
    if "512" in text["NET-00863"] or "300Mbps" in text["NET-00859"]:
        raise RuntimeError("6550G 或 D915W 抄错")
    if any(len(NOTE) > 255 for _ in HITS):
        raise RuntimeError("备注过长")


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
    frozen = {}
    for sid in TARGETS:
        device = one(db, sid)
        if device.spec_product_id or device.is_archived or device.manufacturer != UTT:
            raise RuntimeError(f"{sid} 不能补写")
        frozen[sid] = (device.model, device.template_id, device.original_price, device.rack_units)
    arista = one(db, "NET-00807")
    before_arista = (arista.spec_product_id, arista.model, arista.original_price)
    dump_database()
    for row in HITS:
        device = one(db, row["standard_id"])
        if device.model != row["model"]:
            raise RuntimeError(row["standard_id"])
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=device.manufacturer, series=device.series, model=device.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["source_name"], page_url=row["url"], collect_date="2026-12-16",
            channel_type="三方", channel_note=NOTE, remark=row["basis"],
        )
        db.add(spec)
        db.flush()
        for index, (section, name, value) in enumerate(row["fields"]):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        device.spec_product_id = spec.id
        device.spec_match_method = "三方页面/型号精确匹配"
        device.source_level = "C"
        device.source_url = row["url"]
        device.spec_summary = row["summary"]
        device.switching_cap_gbps = None
        device.downlink_ports = None
        device.uplink_ports = None
    db.flush()
    for row in HITS:
        device = one(db, row["standard_id"])
        model, template_id, original_price, rack = frozen[row["standard_id"]]
        if (device.model, device.template_id, device.original_price, device.rack_units) != (model, template_id, original_price, rack):
            raise RuntimeError(f"{row['standard_id']} 价格或高度被改")
        if device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports:
            raise RuntimeError(row["standard_id"])
    for sid in set(TARGETS) - {row["standard_id"] for row in HITS}:
        device = one(db, sid)
        if device.spec_product_id or frozen[sid] != (device.model, device.template_id, device.original_price, device.rack_units):
            raise RuntimeError(f"{sid} 不应改")
    again = one(db, "NET-00807")
    if (again.spec_product_id, again.model, again.original_price) != before_arista:
        raise RuntimeError("Arista 行被改了")
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col, value)
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, third = wb["明细"], wb["参数明细"], wb["三方来源"]
    if detail.max_row != 618 or detail.cell(569, 2).value != "NET-00807" or detail.cell(618, 2).value != "NET-00865":
        raise SystemExit("明细边界不对")
    if third.cell(2, 2).value != "NET-00008" and third.max_row < 2:
        raise SystemExit("三方来源首行不对")
    located = {}
    for excel_row in range(2, detail.max_row + 1):
        sid = detail.cell(excel_row, 2).value
        if sid in TARGETS:
            located[sid] = excel_row
    if set(located) != set(TARGETS):
        raise SystemExit("23 条不都在明细里")
    kept = {}
    for sid, excel_row in located.items():
        kept[sid] = [detail.cell(excel_row, col).value for col in range(1, 17)]
        if kept[sid][4] != "仍未找到":
            raise SystemExit(f"{sid} 不是仍未找到")
    third_before, params_before = third.max_row, params.max_row
    alias_first = wb["并入别名"].cell(2, 2).value
    for row in HITS:
        excel_row = located[row["standard_id"]]
        values = {
            5: "三方", 8: row["url"], 9: None, 10: len(row["fields"]), 11: row["summary"],
            12: row["basis"], 13: "低", 14: "三方", 15: row["source_name"], 16: None,
        }
        for col, value in values.items():
            _put(detail, excel_row, col, value)
        for section, name, value in row["fields"]:
            excel_row = params.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], UTT, row["model"], "三方", section, name, value], 1):
                _put(params, excel_row, col, cell)
        excel_row = third.max_row + 1
        for col, cell in enumerate(["网络", row["standard_id"], UTT, row["model"], row["source_name"], row["url"], "低", row["basis"]], 1):
            _put(third, excel_row, col, cell)
    for sid, excel_row in located.items():
        now = [detail.cell(excel_row, col).value for col in range(1, 17)]
        if sid not in {row["standard_id"] for row in HITS}:
            if now != kept[sid]:
                raise SystemExit(f"{sid} 不该改")
        else:
            if now[0:4] != kept[sid][0:4] or now[5:7] != kept[sid][5:7] or now[4] != "三方":
                raise SystemExit(f"{sid} 改到了型号列")
    if detail.cell(569, 2).value != "NET-00807" or detail.cell(568, 5).value != "待核":
        raise SystemExit("前序行被改")
    if third.max_row != third_before + len(HITS) or params.max_row <= params_before:
        raise SystemExit("附表没有只追加")
    if wb["并入别名"].cell(2, 2).value != alias_first or detail.max_row != 618:
        raise SystemExit("明细行数变了")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third.auto_filter.ref = f"A1:H{third.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "补查 0f1b5bc 里 23 条艾泰仍未找到：三方命中 21，仍未找到 2（640E、A908）。A650W 没有抄 A651W，S1018GPF-AI 没有抄 26 口。Arista 行未改。")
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
