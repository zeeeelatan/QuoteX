"""追加这 50 条惠普型号。带 J 号的只写自己那一页，系列不写某一款的口数。"""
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
HP = "惠普&慧与/HP&HPE"
BATCH = "网络规格补采20261216-b59"
START = 2969
PIR = "https://support.hpe.com/hpesc/public/docDisplay?docId=c03624853&docLocale=en_US&page="


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + urllib.parse.quote(keyword)


def pir(guid: str) -> str:
    return PIR + guid + ".html"


def ports(text, capacity, power, poe=None):
    fields = [("接口", "端口", text), ("性能", "交换容量", capacity), ("电源", "功耗", power)]
    if poe:
        fields.append(("电源", "PoE供电", poe))
    return fields


def exact(standard_id, model, url, summary, basis, fields, rename=None):
    row = {
        "standard_id": standard_id, "model": model, "disposition": "完全匹配", "url": url,
        "summary": summary, "basis": basis, "fields": fields, "level": "A", "channel": "官网",
        "method": "官网文档/型号精确匹配", "note": "规格页标题含该 J 号。",
        "confidence": "高", "source_kind": "官网", "source_name": "惠普", "site": "惠普",
    }
    if rename:
        row["rename"] = rename
    return row


def series(standard_id, model, url, summary, basis):
    return {
        "standard_id": standard_id, "model": model, "disposition": "系列级参数", "url": url,
        "summary": summary, "basis": basis, "fields": [("系列", "系列说明", summary)],
        "level": "A", "channel": "官网", "method": "官网文档/系列级参数",
        "note": "系列页没有某一款的口数。", "confidence": "高", "source_kind": "官网",
        "source_name": "惠普", "site": "惠普",
    }


def miss(standard_id, model, url, basis):
    return {"standard_id": standard_id, "model": model, "disposition": "仍未找到", "url": url, "basis": basis, "fields": []}


ROWS = [
    miss("NET-04151", "S7506X PoE", zol("S7506X PoE"),
         "打开的惠普页标题是 7506X，不是 S7506X PoE。没有抄那一页的槽位。"),
    exact("NET-04159", "2530-24 Switch(J9782A)", pir("GUID-D42811F4-57C4-4362-995C-002CE7756C25"),
          "24个百兆电口，2个千兆电口，2个千兆SFP；交换容量12.8Gbps；最大功耗14.7瓦；高度1U",
          "规格页标题是 Aruba 2530-24 Switch (J9782A)。24个百兆电口、2个千兆电口、2个千兆SFP。交换容量12.8Gbps写在正文。最大功耗14.7瓦。页面写了1U。没有抄 2530-24G。",
          ports("24个10/100电口，2个10/100/1000电口，2个千兆SFP", "12.8Gbps", "最大功耗14.7瓦")),
    exact("NET-04160", "2530-24G Switch(J9776A)", pir("GUID-D39191CB-9A0C-43AE-88C1-D066629A5AC0"),
          "24个千兆电口，4个千兆SFP；交换容量56Gbps；最大功耗48瓦；高度1U",
          "规格页标题是 Aruba 2530-24G Switch (J9776A)。24个千兆电口、4个千兆SFP。交换容量56Gbps写在正文。最大功耗48瓦。页面写了1U。没有抄不带 G 的百兆款。",
          ports("24个10/100/1000电口，4个千兆SFP", "56Gbps", "最大功耗48瓦")),
    exact("NET-04161", "2530-24-PoE+ Switch(J9779A)", pir("GUID-91004F6F-E04E-4D2F-A99F-A824CA361380"),
          "24个百兆PoE+电口，2个千兆电口，2个千兆SFP；交换容量12.8Gbps；最大功耗237瓦，PoE供电195瓦；高度1U",
          "规格页标题是 Aruba 2530 24 PoE+ Switch (J9779A)。24个百兆PoE+电口、2个千兆电口、2个千兆SFP。交换容量12.8Gbps写在正文。最大功耗237瓦，PoE供电195瓦。页面写了1U。没有抄 24G。",
          ports("24个10/100 PoE+电口，2个10/100/1000电口，2个千兆SFP", "12.8Gbps", "最大功耗237瓦", "195瓦")),
    exact("NET-04162", "2530-48 Switch(J9781A)", pir("GUID-AC49E3D4-AA59-4E63-9018-CB3BAFE01F3F"),
          "48个百兆电口，2个千兆电口，2个千兆SFP；交换容量17.6Gbps；最大功耗29.9瓦；高度1U",
          "规格页标题是 Aruba 2530-48 Switch (J9781A)。48个百兆电口、2个千兆电口、2个千兆SFP。交换容量17.6Gbps写在正文。最大功耗29.9瓦。页面写了1U。没有抄 24 口。",
          ports("48个10/100电口，2个10/100/1000电口，2个千兆SFP", "17.6Gbps", "最大功耗29.9瓦")),
    exact("NET-04163", "2530-48-PoE+ Switch(J9778A)", pir("GUID-1562DB74-27B7-438C-AC47-203718B6FED6"),
          "48个百兆PoE+电口，2个千兆电口，2个千兆SFP；交换容量17.6Gbps；最大功耗441瓦，PoE供电382瓦；高度1U",
          "规格页标题是 Aruba 2530 48 PoE+ Switch (J9778A)。48个百兆PoE+电口、2个千兆电口、2个千兆SFP。交换容量17.6Gbps写在正文。最大功耗441瓦，PoE供电382瓦。页面写了1U。没有抄不带 PoE 的 48 口。",
          ports("48个10/100 PoE+电口，2个10/100/1000电口，2个千兆SFP", "17.6Gbps", "最大功耗441瓦", "382瓦")),
    exact("NET-04164", "2530-8 Switch(J9783A)", pir("GUID-9410F6AB-916C-4E34-8B8C-A19A05F389E2"),
          "8个百兆电口，2个千兆或SFP双人格口；交换容量5.6Gbps；最大功耗7.2瓦；高度1U",
          "规格页标题是 Aruba 2530-8 Switch (J9783A)。8个百兆电口，2个口可作千兆电口或SFP。交换容量5.6Gbps写在正文。最大功耗7.2瓦。页面写了1U。没有抄 8G。",
          ports("8个10/100电口，2个千兆电口或SFP双人格口", "5.6Gbps", "最大功耗7.2瓦")),
    exact("NET-04165", "2530-8G Switch(J9777A)", pir("GUID-1B88C0BF-B9A4-4335-A303-4554C305EA70"),
          "8个千兆电口，2个千兆或SFP双人格口；交换容量20Gbps；最大功耗18.6瓦；高度1U",
          "规格页标题是 Aruba 2530-8G Switch (J9777A)。8个千兆电口，2个口可作千兆电口或SFP。交换容量20Gbps写在正文。最大功耗18.6瓦。页面写了1U。没有抄不带 G 的 8 口。",
          ports("8个10/100/1000电口，2个千兆电口或SFP双人格口", "20Gbps", "最大功耗18.6瓦")),
    exact("NET-04166", "2530-8G-PoE+ Switch(J9774A)", pir("GUID-27670479-C38B-4D44-8672-6EB0EA5A0E89"),
          "8个千兆PoE+电口，2个千兆或SFP双人格口；交换容量20Gbps；最大功耗86瓦，PoE供电67瓦；高度1U",
          "规格页标题是 Aruba 2530-8G-PoE+ Switch (J9774A)。8个千兆PoE+电口，2个口可作千兆电口或SFP。交换容量20Gbps写在正文。最大功耗86瓦，PoE供电67瓦。页面写了1U。没有抄不带 PoE 的 8G。",
          ports("8个10/100/1000 PoE+电口，2个千兆电口或SFP双人格口", "20Gbps", "最大功耗86瓦", "67瓦")),
    exact("NET-04167", "2530-8-PoE+ Switch(J9780A)", pir("GUID-F5F5A933-33F4-4BAC-A133-3BAD7961EE94"),
          "8个百兆PoE+电口，2个千兆或SFP双人格口；交换容量5.6Gbps；最大功耗76.7瓦，PoE供电67瓦；高度1U",
          "规格页标题是 Aruba 2530 8 PoE+ Switch (J9780A)。8个百兆PoE+电口，2个口可作千兆电口或SFP。交换容量5.6Gbps写在正文。最大功耗76.7瓦，PoE供电67瓦。页面写了1U。没有抄 8G-PoE+。",
          ports("8个10/100 PoE+电口，2个千兆电口或SFP双人格口", "5.6Gbps", "最大功耗76.7瓦", "67瓦")),
    miss("NET-04172", "2920-24G Switch(J9726A)", zol("2920-24G Switch J9726A"),
         "打开的电气表把 2920-24G 和 2920-48G 放在一起，没有只写 J9726A 的小节。没有抄 48 口，也没有并进 ProCurve 2920-24G。"),
    miss("NET-04173", "2920-48G Switch(J9728A)", zol("2920-48G Switch J9728A"),
         "打开的电气表把 2920-24G 和 2920-48G 放在一起，没有只写 J9728A 的小节。没有抄 24 口，也没有并进 ProCurve 2920-48G。"),
    miss("NET-04174", "3500-24G-PoE+yl(J9310A)", zol("3500-24G-PoE+ yl J9310A"),
         "没有打开到标题含 J9310A 的硬件小节。没有抄 3500-24-PoE。"),
    miss("NET-04175", "3500-24-PoE(J9471A)", zol("3500-24-PoE J9471A"),
         "没有打开到标题含 J9471A 的硬件小节。没有抄 3500-24G-PoE+yl。"),
    miss("NET-04176", "3500-48(J9472A)", zol("3500-48 J9472A"),
         "没有打开到标题含 J9472A 的硬件小节。没有抄 24 口。"),
    miss("NET-04177", "3500-48G-PoE+yl(J9311A)", zol("3500-48G-PoE+ yl J9311A"),
         "没有打开到标题含 J9311A 的硬件小节。没有抄 3500-24G-PoE+yl。"),
    miss("NET-04178", "ProCurve 1400-24G(J9078A)", zol("ProCurve 1400-24G J9078A"),
         "没有打开到标题含 J9078A 的硬件小节。没有抄 1400-8G。"),
    miss("NET-04179", "ProCurve 1400-8G(J9077A)", zol("ProCurve 1400-8G J9077A"),
         "没有打开到标题含 J9077A 的硬件小节。没有抄 1400-24G。"),
    series("NET-04180", "ProCurve 1700", "https://support.hpe.com/hpesc/public/docDisplay?docId=c01955899&docLocale=en_US",
           "1700 系列是无风扇百兆网管交换机，有 8 口和 24 口两款，口数不同",
           "系列页标题是 ProCurve 1700 Switch Series。页内同时有 1700-8 和 1700-24，口数不同。没有写入某一款的口数。"),
    miss("NET-04181", "ProCurve 1700-24(J9080A)", zol("ProCurve 1700-24 J9080A"),
         "系列页把 1700-8 和 1700-24 放在一起，这一条没有单独链接。没有把 24 口写进来，也没有并进 ProCurve 1700。"),
    miss("NET-04182", "ProCurve 1700-8(J9079A)", zol("ProCurve 1700-8 J9079A"),
         "系列页把 1700-8 和 1700-24 放在一起，这一条没有单独链接。没有把 8 口写进来。"),
    miss("NET-04183", "ProCurve 1800", zol("ProCurve 1800"),
         "没有打开到标题正好是 ProCurve 1800 的系列硬件小节。没有从数字猜口数。"),
    miss("NET-04184", "ProCurve 1810-24G", zol("ProCurve 1810-24G"),
         "没有打开到标题正好是 ProCurve 1810-24G 的硬件小节。没有抄 1810-48G，也没有从数字猜口数。"),
    miss("NET-04185", "ProCurve 1810-48G", zol("ProCurve 1810-48G"),
         "没有打开到标题正好是 ProCurve 1810-48G 的硬件小节。没有抄 1810-24G。"),
    miss("NET-04186", "ProCurve 1810G-8(J9449A)", zol("ProCurve 1810G-8 J9449A"),
         "没有打开到标题含 J9449A 的硬件小节。没有抄 1810-24G。"),
    miss("NET-04187", "ProCurve 2124", zol("ProCurve 2124"),
         "没有打开到标题正好是 ProCurve 2124 的硬件小节。没有从数字猜口数。"),
    miss("NET-04188", "ProCurve 2500", zol("ProCurve 2500"),
         "打开的页面是 2500 系列的 MIB 索引，不是硬件小节。没有写 2512 或 2524 的口数。"),
    miss("NET-04189", "ProCurve 2510", zol("ProCurve 2510"),
         "没有打开到标题正好是 ProCurve 2510 的系列硬件小节。没有写某一款的口数。"),
    miss("NET-04190", "ProCurve 2520", zol("ProCurve 2520"),
         "没有打开到标题正好是 ProCurve 2520 的系列硬件小节。没有写某一款的口数。"),
    miss("NET-04191", "ProCurve 2524", "https://support.hpe.com/hpesc/public/docDisplay?docId=c01958589&docLocale=en_US",
         "打开的是 2512/2524 配置说明。命令行提示出现 Switch 2524，没有硬件口数小节。没有从数字猜口数。"),
    miss("NET-04192", "ProCurve 2530-24G", zol("ProCurve 2530-24G"),
         "没有打开到标题正好是 ProCurve 2530-24G、且不含 J 号的硬件小节。没有抄 J9776A 的口数，也没有并。"),
    miss("NET-04193", "ProCurve 2540", zol("ProCurve 2540"),
         "没有打开到标题正好是 ProCurve 2540 的系列硬件小节。没有写某一款的口数。"),
    miss("NET-04194", "ProCurve 2600-8PWR", zol("ProCurve 2600-8PWR"),
         "没有打开到标题正好是 ProCurve 2600-8PWR 的硬件小节。没有从数字猜口数，也没有抄不带 PWR 的型号。"),
    series("NET-04195", "ProCurve 2610",
           "https://support.hpe.com/hpesc/public/docDisplay?docId=c02507162&docLocale=en_US&page=GUID-5E12E095-1A16-49B7-A625-47B2CCB8DA4D.html",
           "2610 是接入层交换机，支持二层和静态路由，PoE 与上行依具体型号",
           "特性页标题是 2610 Switch Series。系列共有文字是接入层、二层和静态路由。没有写入某一款的口数。"),
    miss("NET-04196", "ProCurve 2626", zol("ProCurve 2626"),
         "没有打开到标题正好是 ProCurve 2626 的硬件小节。没有从数字猜口数，也没有抄 2620。"),
    miss("NET-04197", "ProCurve 2650", zol("ProCurve 2650"),
         "没有打开到标题正好是 ProCurve 2650 的硬件小节。没有从数字猜口数。"),
    miss("NET-04198", "ProCurve 2800", zol("ProCurve 2800"),
         "没有打开到标题正好是 ProCurve 2800 的系列硬件小节。没有写 2824 或 2848 的口数。"),
    miss("NET-04199", "ProCurve 2810", zol("ProCurve 2810"),
         "没有打开到标题正好是 ProCurve 2810 的系列硬件小节。没有写某一款的口数。"),
    miss("NET-04200", "ProCurve 2824", zol("ProCurve 2824"),
         "没有打开到标题正好是 ProCurve 2824 的硬件小节。没有从数字猜口数。"),
    miss("NET-04201", "ProCurve 2848", zol("ProCurve 2848"),
         "没有打开到标题正好是 ProCurve 2848 的硬件小节。没有从数字猜口数，也没有抄 2824。"),
    miss("NET-04202", "ProCurve 2900", zol("ProCurve 2900"),
         "没有打开到标题正好是 ProCurve 2900 的系列硬件小节。没有写某一款的口数。"),
    series("NET-04203", "ProCurve 2910AL", "https://support.hpe.com/hpesc/public/docDisplay?docId=c02593853&docLocale=en_US",
           "2910al 系列包含 24G、24G-PoE+、48G、48G-PoE+，口数和是否 PoE 不同",
           "说明页列出这四款，口数和 PoE 不同。没有写入某一款的口数，也没有并进带 J 号的行。"),
    miss("NET-04204", "ProCurve 2910al-24G(J9145A)", zol("ProCurve 2910al-24G J9145A"),
         "型号列表把四款 2910al 放在一起，没有只写 J9145A 的规格小节。没有抄 48 口，也没有并进不带 J 号的行。"),
    miss("NET-04205", "ProCurve 2910al-24G-PoE+(J9146A)", zol("ProCurve 2910al-24G-PoE+ J9146A"),
         "型号列表把四款 2910al 放在一起，没有只写 J9146A 的规格小节。没有抄不带 PoE 的 24G。"),
    miss("NET-04206", "ProCurve 2910AL-48G", zol("ProCurve 2910AL-48G"),
         "没有打开到标题正好是 ProCurve 2910AL-48G、且不含 J 号的硬件小节。没有并进 J9147A。"),
    miss("NET-04207", "ProCurve 2910al-48G(J9147A)", zol("ProCurve 2910al-48G J9147A"),
         "型号列表把四款 2910al 放在一起，没有只写 J9147A 的规格小节。没有抄 PoE+ 款，也没有并进不带 J 号的 48G。"),
    exact("NET-04208", "ProCurve 2910al-48G-PoE+((J9148A)",
          "https://support.hpe.com/hpesc/public/docDisplay?docId=c01844319&docLocale=en_US&page=GUID-C9E14FC6-ADDE-4519-ACE7-4FA3EC60C092.html",
          "44个千兆电口，4个双人格口，10GbE在可选模块上；交换容量176Gbps；功耗556瓦；高度1U",
          "规格页标题是 HPE ProCurve 2910al-48G-PoE+ Switch (J9148A)。44个千兆电口、4个双人格口，最多4个10GbE在可选模块上，不是固定口。交换容量176Gbps写在正文。功耗556瓦。页面写了1U。原型号多了一个括号，已按官网改名，原名录为别名。没有并进不带 PoE 的那一条。",
          ports("44个10/100/1000电口，4个双人格口，10GbE在可选模块上", "176Gbps", "556瓦"),
          rename="ProCurve 2910al-48G-PoE+ (J9148A)"),
    miss("NET-04209", "ProCurve 2920-24G", zol("ProCurve 2920-24G"),
         "没有打开到标题正好是 ProCurve 2920-24G、且不含 J 号的硬件小节。没有并进 J9726A。"),
    miss("NET-04210", "ProCurve 2920-48G", zol("ProCurve 2920-48G"),
         "没有打开到标题正好是 ProCurve 2920-48G、且不含 J 号的硬件小节。没有并进 J9728A。"),
    miss("NET-04211", "ProCurve 3400CL", zol("ProCurve 3400CL"),
         "打开的页面标题把 3400cl-24G 和 3400cl-48G 写在一起，正文没有打开。没有写某一款的口数。"),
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
    if counts != {"完全匹配": 10, "系列级参数": 3, "仍未找到": 37} or fields != 37:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46520:
        raise RuntimeError("spec id")
    if one(db, "NET-03419").spec_product_id != 46429 or one(db, "NET-03420").spec_product_id != 46437:
        raise RuntimeError("frozen")
    frozen = {}
    for spec_id in range(46438, 46521):
        product = db.get(DeviceSpecProduct, spec_id)
        if product is None:
            raise RuntimeError(spec_id)
        frozen[spec_id] = (product.model, product.remark)
    kept = {sid: one(db, sid).spec_summary for sid in ("NET-03419", "NET-03420")}
    prices = {}
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != HP or item.spec_product_id or item.is_archived:
            raise RuntimeError(row["standard_id"])
        prices[row["standard_id"]] = (item.template_id, item.original_price, item.rack_units, item.alias)
    dump_database()
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=item.manufacturer, series=item.series, model=row.get("rename", item.model),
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
        if row.get("rename"):
            item.alias = item.model
            item.model = row["rename"]
    db.flush()
    for row in ROWS:
        item = one(db, row["standard_id"])
        template_id, original_price, old_rack, alias = prices[row["standard_id"]]
        expected_alias = row["model"] if row.get("rename") else alias
        expected_model = row.get("rename", row["model"])
        if item.model != expected_model or item.template_id != template_id or item.original_price != original_price or item.alias != expected_alias:
            raise RuntimeError(row["standard_id"])
        if float(item.rack_units or 0) != float(old_rack or 0):
            raise RuntimeError(row["standard_id"])
        if item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if not item.spec_product_id or item.spec_product_id <= 46520:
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
    if detail.cell(2968, 2).value != "NET-04149" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if pending_sheet.max_row != 225 or third_sheet.max_row != 451 or wb["并入别名"].max_row != 37 or params.max_row != 7645:
        raise SystemExit("附表边界不对")
    existing = {detail.cell(row, 2).value for row in range(2, START)}
    for offset, row in enumerate(ROWS):
        if row["standard_id"] in existing:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        shown = row.get("rename", row["model"])
        excel_row = START + offset
        values = [
            "网络", row["standard_id"], HP, shown, row["disposition"], shown, "",
            row["url"], None, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
            row.get("confidence"), row.get("source_kind"), row.get("source_name"),
            None if written else row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, excel_row, col, value)
        if written:
            for section, name, value in row["fields"]:
                param_row = params.max_row + 1
                for col, cell in enumerate(["网络", row["standard_id"], HP, shown, row["disposition"], section, name, value], 1):
                    _put(params, param_row, col, cell)
    if detail.cell(2968, 2).value != "NET-04149" or detail.cell(START, 2).value != "NET-04151" or detail.cell(3018, 2).value != "NET-04211":
        raise SystemExit("追加不对")
    if pending_sheet.max_row != 225 or third_sheet.max_row != 451 or wb["并入别名"].max_row != 37 or params.max_row != 7682:
        raise SystemExit(params.max_row)
    detail.auto_filter.ref = "A1:P3018"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 10，系列级参数 3，三方 0，仍未找到 37，待核 0，并入别名 0。J9148A 按官网改名，原名记在别名。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 10, 3, 0, 37, 0, 0)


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
