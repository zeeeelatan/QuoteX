"""追加这 50 条。家用路由按各自标题写，刀片模块不因名字接近就并。"""
from __future__ import annotations

import os
import subprocess
import urllib.parse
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
HW = "华为/HUAWEI"
HP = "惠普&慧与/HP&HPE"
ARRAY = "华耀/Array"
HY = "华异/HY"
HC = "寰创/HuanChuang"
BATCH = "网络规格补采20261216-b58"
START = 2919


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + urllib.parse.quote(keyword)


def home(kind, rate, ports, watts=None):
    fields = [("类型", "产品类型", kind), ("性能", "无线速率", rate), ("接口", "网口", ports)]
    if watts:
        fields.append(("电源", "功耗", watts))
    return fields


def exact(standard_id, model, manufacturer, url, summary, basis, fields, source_name, site):
    return {
        "standard_id": standard_id, "model": model, "manufacturer": manufacturer,
        "disposition": "完全匹配", "url": url, "summary": summary, "basis": basis,
        "fields": fields, "level": "A", "channel": "官网", "method": "官网文档/型号精确匹配",
        "note": "规格页标题是该型号。", "confidence": "高", "source_kind": "官网",
        "source_name": source_name, "site": site,
    }


def third(standard_id, model, url, summary, basis, fields, source_name="中关村在线"):
    return {
        "standard_id": standard_id, "model": model, "manufacturer": HW,
        "disposition": "三方", "url": url, "summary": summary, "basis": basis,
        "fields": fields, "level": "C", "channel": "三方", "method": "三方渠道/型号精确匹配",
        "note": "参数页标题是该型号。", "confidence": "低", "source_kind": "三方",
        "source_name": source_name, "site": "华为",
    }


def miss(standard_id, model, manufacturer, url, basis):
    return {
        "standard_id": standard_id, "model": model, "manufacturer": manufacturer,
        "disposition": "仍未找到", "url": url, "basis": basis, "fields": [],
    }


ROWS = [
    third("NET-04078", "WS311", "https://detail.zol.com.cn/wireless_router/index321501.shtml",
          "便携式无线路由器；无线速率135Mbps；1个百兆LAN口；功耗小于5瓦",
          "中关村产品页标题是华为WS311。便携式无线路由器，无线速率135Mbps，1个百兆LAN口，功耗小于5瓦。这是家用路由，不是交换机。",
          home("便携式无线路由器", "135Mbps", "1个10/100Mbps LAN口", "小于5瓦")),
    third("NET-04079", "WS318", "https://detail.zol.com.cn/wireless_router/index380566.shtml",
          "SOHO无线路由器；无线速率300Mbps；1个百兆WAN口，4个百兆LAN口",
          "中关村产品页标题是华为WS318。单频300Mbps，1个百兆WAN口、4个百兆LAN口。没有用官网 WS318n 的口数。",
          home("SOHO无线路由器", "300Mbps", "1个10/100Mbps WAN口，4个10/100Mbps LAN口")),
    third("NET-04080", "WS322", "https://detail.zol.com.cn/wireless_router/index345927.shtml",
          "便携式无线路由器；无线速率300Mbps；1个百兆LAN/WAN复用口；功耗3.8瓦",
          "中关村产品页标题是华为WS322。便携式无线路由器，300Mbps，1个百兆LAN/WAN复用口，功耗3.8瓦。",
          home("便携式无线路由器", "300Mbps", "1个10/100Mbps LAN/WAN复用接口", "3.8瓦")),
    third("NET-04081", "WS325", "https://detail.zol.com.cn/wireless_router/index341495.shtml",
          "SOHO无线路由器；无线速率300Mbps；1个百兆WAN口",
          "中关村产品页标题是华为WS325。单频300Mbps，页面只写了1个百兆WAN口。12伏0.5安是适配器。没有从型号里的数字猜口数。",
          home("SOHO无线路由器", "300Mbps", "1个10/100Mbps WAN口")),
    miss("NET-04082", "WS326", HW, zol("WS326"),
         "中关村没有打开到标题正好是 WS326 的参数页。没有从旁边型号抄口数。"),
    third("NET-04083", "WS328", "https://detail.zol.com.cn/wireless_router/index362491.shtml",
          "SOHO无线路由器；无线速率300Mbps；1个百兆WAN口",
          "中关村产品页标题是华为WS328。单频300Mbps，页面只写了1个百兆WAN口。没有抄 WS318 的4个LAN口。",
          home("SOHO无线路由器", "300Mbps", "1个10/100Mbps WAN口")),
    third("NET-04084", "WS330", "https://detail.zol.com.cn/wireless_router/index362495.shtml",
          "SOHO无线路由器；无线速率300Mbps；1个百兆WAN口",
          "中关村产品页标题是华为WS330。单频300Mbps，页面只写了1个百兆WAN口。12伏0.5安是适配器。",
          home("SOHO无线路由器", "300Mbps", "1个10/100Mbps WAN口")),
    third("NET-04085", "WS331a", "https://detail.zol.com.cn/370/369474/param.shtml",
          "便携式无线路由器；无线速率300Mbps；1个百兆LAN/WAN复用口",
          "中关村参数页标题是华为WS331a。便携式无线路由器，300Mbps，1个百兆LAN/WAN复用口。5伏1安是适配器。没有抄 WS331b。",
          home("便携式无线路由器", "300Mbps", "1个10/100Mbps LAN/WAN复用接口")),
    third("NET-04086", "WS331b", "https://product.pconline.com.cn/wireless_router/huawei/579334_detail.html",
          "便携无线路由器；无线速率300Mbps；1个百兆WAN口；功耗小于3.5瓦",
          "太平洋参数页标题是华为WS331b。便携无线路由器，300Mbps，1个百兆WAN口，功耗小于3.5瓦。没有抄 WS331a 的复用口。",
          home("便携无线路由器", "300Mbps", "1个10/100Mbps WAN口", "小于3.5瓦"), "太平洋"),
    third("NET-04087", "WS550", "https://detail.zol.com.cn/393/393412/param.shtml",
          "智能无线路由器；无线速率450Mbps；1个百兆WAN口，4个百兆LAN口",
          "中关村参数页标题是华为WS550。单频450Mbps，1个百兆WAN口、4个百兆LAN口。12伏0.5安是适配器。没有用对比页。",
          home("智能无线路由器", "450Mbps", "1个10/100Mbps WAN口，4个10/100Mbps LAN口")),
    third("NET-04088", "WS5100", "https://detail.zol.com.cn/1185/1184529/param.shtml",
          "家用无线路由器；无线速率1167Mbps；1个百兆WAN口，4个百兆LAN口；功耗小于6瓦",
          "中关村参数页标题是华为WS5100。双频1167Mbps，1个百兆WAN口、4个百兆LAN口，功耗小于6瓦。没有抄 WS5102。",
          home("家用无线路由器", "1167Mbps", "1个10/100Mbps WAN口，4个10/100Mbps LAN口", "小于6瓦")),
    third("NET-04089", "WS5102", "https://detail.zol.com.cn/1235/1234546/param.shtml",
          "家用无线路由器；无线速率1167Mbps；1个百兆WAN口，4个百兆LAN口；功耗小于6瓦",
          "中关村参数页标题是华为WS5102。双频1167Mbps，1个百兆WAN口、4个百兆LAN口，功耗小于6瓦。尺寸和 WS5106 不同，数字来自这一页。",
          home("家用无线路由器", "1167Mbps", "1个10/100Mbps WAN口，4个10/100Mbps LAN口", "小于6瓦")),
    third("NET-04090", "WS5106", "https://detail.zol.com.cn/1295/1294136/param.shtml",
          "家用无线路由器；无线速率1167Mbps；1个百兆WAN口，4个百兆LAN口；功耗小于6瓦",
          "中关村参数页标题是华为WS5106。双频1167Mbps，1个百兆WAN口、4个百兆LAN口，功耗小于6瓦。没有抄 WS5100。",
          home("家用无线路由器", "1167Mbps", "1个10/100Mbps WAN口，4个10/100Mbps LAN口", "小于6瓦")),
    exact("NET-04091", "WS5200", HW, "https://consumer.huawei.com/ae-en/routers/ws5200/specs/",
          "家用无线路由器；无线速率1167Mbps；1个千兆WAN口，4个千兆LAN口；功耗小于12瓦",
          "官网规格页标题是 HUAWEI WiFi WS5200。1个千兆WAN口、4个千兆LAN口，无线速率1167Mbps，功耗小于12瓦。12伏1安是适配器。没有并进四核版或增强版。",
          home("家用无线路由器", "1167Mbps", "1个10/100/1000Mbps WAN口，4个10/100/1000Mbps LAN口", "小于12瓦"),
          "华为", "华为"),
    exact("NET-04092", "WS5200四核版", HW, "https://consumer.huawei.com/cn/support/content/zh-cn00792189/",
          "家用无线路由器；网口为WAN/LAN自适应",
          "官网小节标题是华为路由 WS5200 四核版的接口和按钮。网口为WAN/LAN自适应，入户网线可插任意网口。这一页没有写口数和速率。没有抄增强版的4个千兆口。",
          [("接口", "网口", "WAN/LAN自适应，入户网线可插任意网口")], "华为", "华为"),
    third("NET-04093", "WS5200增强版", "https://detail.zol.com.cn/1248/1247830/param.shtml",
          "家用无线路由器；无线速率1167Mbps；4个千兆LAN/WAN复用口；功耗小于12瓦",
          "中关村参数页标题是华为WS5200增强版。双频1167Mbps，4个千兆LAN/WAN复用口，功耗小于12瓦。没有并进 WS5200 或四核版。",
          home("家用无线路由器", "1167Mbps", "4个10/100/1000Mbps LAN/WAN复用接口", "小于12瓦")),
    third("NET-04094", "WS832", "https://detail.zol.com.cn/1103/1102580/param.shtml",
          "智能无线路由器；无线速率1200Mbps；1个百兆WAN口，4个百兆LAN口；功耗小于10.7瓦",
          "中关村参数页标题是华为WS832。双频1200Mbps，1个百兆WAN口、4个百兆LAN口，1个USB 2.0，功耗小于10.7瓦。",
          home("智能无线路由器", "1200Mbps", "1个10/100Mbps WAN口，4个10/100Mbps LAN口，1个USB 2.0", "小于10.7瓦")),
    third("NET-04095", "WS880", "https://detail.zol.com.cn/363/362485/param.shtml",
          "SOHO无线路由器；无线速率1300Mbps；1个千兆WAN口，4个千兆LAN口",
          "中关村参数页标题是华为WS880。双频1300Mbps，1个千兆WAN口、4个千兆LAN口，1个USB 3.0。12伏3安是适配器。",
          home("SOHO无线路由器", "1300Mbps", "1个10/100/1000Mbps WAN口，4个10/100/1000Mbps LAN口，1个USB 3.0")),
    third("NET-04096", "WSR20", "https://detail.zol.com.cn/wireless_router/index377740.shtml",
          "SOHO无线路由器；无线速率300Mbps；1个百兆WAN口，4个百兆LAN口",
          "中关村产品页标题是华为WSR20。单频300Mbps，1个百兆WAN口、4个百兆LAN口。12伏0.5安是适配器。",
          home("SOHO无线路由器", "300Mbps", "1个10/100Mbps WAN口，4个10/100Mbps LAN口")),
    miss("NET-04105", "APV1200", ARRAY, zol("APV1200"),
         "华耀现有 APV 数据页没有 APV1200 这一列。没有抄旁边型号的吞吐。"),
    miss("NET-04107", "APV2200", ARRAY, zol("APV2200"),
         "华耀现有 APV 数据页没有 APV2200 这一列。没有抄 APV1200。"),
    miss("NET-04111", "APV3200", ARRAY, zol("APV3200"),
         "华耀现有 APV 数据页没有 APV3200 这一列。没有抄旁边型号的吞吐。"),
    miss("NET-04112", "APV3500", ARRAY, zol("APV3500"),
         "华耀现有 APV 数据页没有 APV3500 这一列。没有抄 APV3520。"),
    miss("NET-04113", "APV3520", ARRAY, zol("APV3520"),
         "华耀现有 APV 数据页没有 APV3520 这一列。没有并进 APV3520-D。"),
    miss("NET-04114", "APV3520-D", ARRAY, zol("APV3520-D"),
         "华耀现有 APV 数据页没有 APV3520-D 这一列。没有并进 APV3520。"),
    miss("NET-04117", "APV5200", ARRAY, zol("APV5200"),
         "华耀现有 APV 数据页没有 APV5200 这一列。没有抄旁边型号的吞吐。"),
    miss("NET-04119", "APV5650", ARRAY, zol("APV5650"),
         "华耀现有 APV 数据页没有 APV5650 这一列。没有抄旁边型号的吞吐。"),
    miss("NET-04122", "APV6200", ARRAY, zol("APV6200"),
         "华耀现有 APV 数据页没有 APV6200 这一列。没有抄 APV6250。"),
    miss("NET-04123", "APV6250", ARRAY, zol("APV6250"),
         "华耀现有 APV 数据页没有 APV6250 这一列。没有抄 APV6200。"),
    miss("NET-04124", "APV6580", ARRAY, zol("APV6580"),
         "华耀现有 APV 数据页没有 APV6580 这一列。没有抄旁边型号的吞吐。"),
    miss("NET-04127", "APV900", ARRAY, zol("APV900"),
         "华耀现有 APV 数据页没有 APV900 这一列。没有从型号里的数字猜吞吐。"),
    miss("NET-04128", "APV9600", ARRAY, zol("APV9600"),
         "华耀现有 APV 数据页没有 APV9600 这一列。没有抄 APV9800 的吞吐。"),
    miss("NET-04130", "AVX10650", ARRAY, zol("AVX10650"),
         "官网现有 AVX 数据页的列是 AVX5800、AVX7800、AVX9800，没有 AVX10650。没有抄那几列的吞吐。"),
    miss("NET-04131", "AVX3600", ARRAY, zol("AVX3600"),
         "官网现有 AVX 数据页没有 AVX3600 这一列。没有抄 AVX5800 的吞吐。"),
    miss("NET-04132", "AVX7600", ARRAY, zol("AVX7600"),
         "官网现有 AVX 数据页没有 AVX7600 这一列。没有抄 AVX7800 的吞吐。"),
    miss("NET-04133", "SPX2800", ARRAY, zol("SPX2800"),
         "没有打开到标题正好是 SPX2800 的官网数据页。经销页没有这一款的吞吐数字。没有抄 SPX3000。"),
    miss("NET-04134", "SPX3000", ARRAY, zol("SPX3000"),
         "没有打开到标题正好是 SPX3000 的官网数据页。没有抄 SPX2800。"),
    miss("NET-04135", "SPX4800", ARRAY, zol("SPX4800"),
         "没有打开到标题正好是 SPX4800 的官网数据页。没有抄 SPX5000。"),
    miss("NET-04136", "SPX5000", ARRAY, zol("SPX5000"),
         "没有打开到标题正好是 SPX5000 的官网数据页。没有抄 SPX4800。"),
    miss("NET-04137", "TMX1100", ARRAY, zol("TMX1100"),
         "没有打开到标题正好是 TMX1100 的官网数据页。新闻把多个 TMX 写在一起，没有用。"),
    miss("NET-04138", "TMX2000", ARRAY, zol("TMX2000"),
         "没有打开到标题正好是 TMX2000 的官网数据页。没有抄 TMX1100。"),
    miss("NET-04139", "TMX3000", ARRAY, zol("TMX3000"),
         "没有打开到标题正好是 TMX3000 的官网数据页。没有抄 TMX2000。"),
    miss("NET-04140", "TMX5000", ARRAY, zol("TMX5000"),
         "没有打开到标题正好是 TMX5000 的官网数据页。没有抄 TMX3000。"),
    miss("NET-04141", "HY-AP2200", HY, zol("HY-AP2200"),
         "打开的品牌列表没有标题正好是 HY-AP2200 的硬件小节。没有抄 HY-HW1900 或 HY-HW750。"),
    miss("NET-04144", "ENAX-CGW3000T", HC, zol("ENAX-CGW3000T"),
         "打开的经销页标题是 ENAX-CGW3000，不是 ENAX-CGW3000T。没有抄那一页的口数。"),
    miss("NET-04145", "6125G/XG", HP,
         "https://support.hpe.com/hpesc/public/docDisplay?docId=a00067121en_us&docLocale=en_US&page=GUID-BBE43AA6-BCFA-4FF7-B95F-473AED66F805.html",
         "打开的产品参考页标题是 HPE 6125G/XG，正文是线缆类别，没有口数小节。斜杠保留。没有抄 6125G。"),
    miss("NET-04146", "BLC VC 8GB FC 24-Port", HP, zol("BLC VC 8GB FC 24-Port"),
         "官网规格页标题是 Virtual Connect 8Gb 24-Port Fibre Channel Module，不是 BLC VC 8GB FC 24-Port。没有并。"),
    miss("NET-04147", "BLc VC Flex-10/10D", HP, zol("BLc VC Flex-10/10D"),
         "官网规格页标题是 Virtual Connect Flex-10/10D Module，不是 BLc VC Flex-10/10D。没有拆开 Flex-10/10D，也没有并。"),
    exact("NET-04148", "VC 8Gb 24-Port FC Module", HP,
          "https://support.hpe.com/hpesc/public/docDisplay?docId=c01733202&docLocale=en_US",
          "8个外部2/4/8Gb光纤口，16个内部1/2/4/8Gb光纤口；聚合带宽最高384Gbps；功耗36瓦",
          "规格页标题是 HP Virtual Connect 8Gb 24-Port Fibre Channel Module。8个外部口、16个内部口。聚合带宽最高384Gbps写在正文。功耗36瓦。高度1.1英寸不是U。没有并进 BLC VC 8GB FC 24-Port。",
          [("接口", "端口", "8个外部2/4/8Gb光纤口，16个内部1/2/4/8Gb光纤口"),
           ("性能", "聚合带宽", "最高384Gbps"),
           ("电源", "功耗", "36瓦")], "惠普", "惠普"),
    exact("NET-04149", "VC Flex-10/10D Module", HP,
          "https://support.hpe.com/hpesc/public/docDisplay?docId=c03446904&docLocale=en_US&page=GUID-F2CA3BEE-D33C-4CF0-AE68-28C18CECE0BB.html",
          "16个10Gb下行，4个10Gb交叉连接，10个10Gb上行；交换容量240Gb/s",
          "规格页标题是 HPE Virtual Connect Flex-10/10D Module。16个10Gb下行、4个10Gb交叉连接、10个10Gb上行。交换容量240Gb/s写在正文。高度27.94毫米不是U。没有并进 BLc VC Flex-10/10D。",
          [("接口", "端口", "16个10Gb下行，4个10Gb交叉连接，10个10Gb SFP+上行"),
           ("性能", "交换容量", "240Gb/s")], "惠普", "惠普"),
]


def check_lists() -> None:
    counts = {}
    urls = []
    fields = 0
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        urls.append(row["url"])
        fields += len(row["fields"])
        text = row["basis"] + (row.get("summary") or "")
        if "电源功率没有写" in text:
            raise RuntimeError(row["standard_id"])
    if len(ROWS) != 50 or len(set(urls)) != 50 or len({row["standard_id"] for row in ROWS}) != 50:
        raise RuntimeError("rows")
    if counts != {"完全匹配": 4, "三方": 16, "仍未找到": 30} or fields != 66:
        raise RuntimeError((counts, fields))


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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46500:
        raise RuntimeError("spec id")
    if one(db, "NET-03419").spec_product_id != 46429 or one(db, "NET-03420").spec_product_id != 46437:
        raise RuntimeError("frozen")
    frozen = {}
    for spec_id in range(46438, 46501):
        product = db.get(DeviceSpecProduct, spec_id)
        if product is None:
            raise RuntimeError(spec_id)
        frozen[spec_id] = (product.model, product.remark)
    kept = {sid: one(db, sid).spec_summary for sid in ("NET-03419", "NET-03420")}
    prices = {}
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["manufacturer"] or item.spec_product_id or item.is_archived:
            raise RuntimeError(row["standard_id"])
        prices[row["standard_id"]] = (item.template_id, item.original_price, item.rack_units, item.alias)
    dump_database()
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=item.manufacturer, series=item.series, model=item.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["site"], page_url=row["url"], collect_date="2026-12-16",
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"], pdf_filename=None,
        )
        db.add(spec)
        db.flush()
        for index, (section, name, value) in enumerate(row["fields"]):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        item.spec_product_id = spec.id
        item.spec_match_method = row["method"]
        item.source_level = row["level"]
        item.source_url = row["url"]
        item.evidence_file = None
        item.spec_summary = row["summary"]
        item.switching_cap_gbps = None
        item.downlink_ports = None
        item.uplink_ports = None
    db.flush()
    for row in ROWS:
        item = one(db, row["standard_id"])
        template_id, original_price, old_rack, alias = prices[row["standard_id"]]
        if item.template_id != template_id or item.original_price != original_price or item.alias != alias:
            raise RuntimeError(row["standard_id"])
        if float(item.rack_units or 0) != float(old_rack or 0):
            raise RuntimeError(row["standard_id"])
        if item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if not item.spec_product_id or item.spec_product_id <= 46500:
                raise RuntimeError(row["standard_id"])
        elif item.spec_product_id:
            raise RuntimeError(row["standard_id"])
    for spec_id, snapshot in frozen.items():
        product = db.get(DeviceSpecProduct, spec_id)
        if (product.model, product.remark) != snapshot:
            raise RuntimeError(spec_id)
    for standard_id, summary in kept.items():
        if one(db, standard_id).spec_summary != summary:
            raise RuntimeError(standard_id)
    db.commit()


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    check_lists()
    wb = load_workbook(EXCEL)
    detail, params, pending_sheet, third_sheet = wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"]
    if detail.cell(2918, 2).value != "NET-04077" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if pending_sheet.max_row != 225 or third_sheet.max_row != 435 or wb["并入别名"].max_row != 37 or params.max_row != 7579:
        raise SystemExit("附表边界不对")
    existing = {detail.cell(row, 2).value for row in range(2, START)}
    third_added = 0
    for offset, row in enumerate(ROWS):
        if row["standard_id"] in existing:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        excel_row = START + offset
        values = [
            "网络", row["standard_id"], row["manufacturer"], row["model"], row["disposition"], row["model"], "",
            row["url"], None, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
            row.get("confidence"), row.get("source_kind"), row.get("source_name"),
            None if written else row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, excel_row, col, value)
        if written:
            for section, name, value in row["fields"]:
                param_row = params.max_row + 1
                for col, cell in enumerate(["网络", row["standard_id"], row["manufacturer"], row["model"], row["disposition"], section, name, value], 1):
                    _put(params, param_row, col, cell)
        if row["disposition"] == "三方":
            third_added += 1
            third_row = third_sheet.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], row["manufacturer"], row["model"], row["source_name"], row["url"], "低", row["basis"]], 1):
                _put(third_sheet, third_row, col, cell)
    if detail.cell(2918, 2).value != "NET-04077" or detail.cell(START, 2).value != "NET-04078" or detail.cell(2968, 2).value != "NET-04149":
        raise SystemExit("追加不对")
    if third_added != 16 or pending_sheet.max_row != 225 or third_sheet.max_row != 451 or wb["并入别名"].max_row != 37:
        raise SystemExit("附表被改")
    if params.max_row != 7645:
        raise SystemExit(params.max_row)
    detail.auto_filter.ref = "A1:P2968"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third_sheet.auto_filter.ref = f"A1:H{third_sheet.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 4，系列级参数 0，三方 16，仍未找到 30，待核 0，并入别名 0。没有打开到正文的没有改名。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 4, 0, 16, 30, 0, 0)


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
