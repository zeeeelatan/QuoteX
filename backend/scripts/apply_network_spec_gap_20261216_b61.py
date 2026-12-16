"""追加 NET-04212 到 NET-04261。系列不写某一款的口数，机框对不上就仍未找到。"""
from __future__ import annotations

import os
import subprocess
import urllib.parse
from collections import Counter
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
BATCH = "网络规格补采20261216-b61"
START = 3019
EOS3500 = "https://support.hpe.com/docs/display/public/hpe-networking-eos/docs/products/eos/3500%20and%206200%20Switch%20Series%20-%20EoS%20Announcement.pdf"
EOS3COM = "https://support.hpe.com/docs/display/public/hpe-networking-eos/docs/products/eos/ES-Announcement-E4210-E4210G-E4500-E4510G-E4510.pdf"
EOS5120 = "https://support.hpe.com/docs/display/public/hpe-networking-eos/docs/products/eos/HP%205120%20and%205500%20Switch%20Series%20EOS%20Announcement.pdf"
EOSPOE = "https://support.hpe.com/docs/display/public/hpe-networking-eos/docs/products/eos/5120-5500_POE_SERIES_ES_Announcement.pdf"
LED5300 = "https://support.hpe.com/hpesc/public/docDisplay?docId=c01816907&docLocale=en_US"
FAQ8200 = "https://support.hpe.com/hpesc/public/docDisplay?docId=c02593919&docLocale=en_US"
TECH6600 = "https://support.hpe.com/hpesc/public/docDisplay?docId=a00016338en_us&docLocale=en_US&page=GUID-C8993BE7-26B1-4408-92FE-E57554B53BAD.html"
ELEC6600 = "https://support.hpe.com/hpesc/public/docDisplay?docId=a00016338en_us&docLocale=en_US&page=GUID-7528D1F4-FBAB-4087-A816-AE19B4A8BC31.html"
PHYS6600 = "https://support.hpe.com/hpesc/public/docDisplay?docId=a00016338en_us&docLocale=en_US&page=GUID-ED87FDCA-D874-4411-978A-150F9CC32442.html"
PERF = "https://support.hpe.com/hpesc/public/docDisplay?docId=sf000056765en_us&docLocale=en_US"
MSM710 = "https://support.hpe.com/hpesc/public/docDisplay?docId=c02684471&docLocale=en_US&page=GUID-F823D128-AC97-4345-98A6-622580AE2B45.html"
MSMTECH = "https://support.hpe.com/hpesc/public/docDisplay?docId=c02684471&docLocale=en_US&page=GUID-4C38EF11-55D2-4BD5-8317-0E72F4CA748D.html"
BULLETIN = "https://support.hpe.com/hpesc/public/docDisplay?docId=c03819065&docLocale=en_US"
QS5400R = "https://support.hpe.com/hpesc/public/api/document/c04293383"
GUIDE5400R = "https://support.hpe.com/hpesc/public/api/document/emr_na-c04655001?docLocale=en_US"
FAN4000 = "https://support.hpe.com/hpesc/public/docDisplay?docId=c02635893&docLocale=en_US"
ROUTER7102 = "https://support.hpe.com/hpesc/public/docDisplay?docId=c02567024&docLocale=en_US"


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + urllib.parse.quote(keyword)


def exact(standard_id, model, url, summary, basis, fields, rename=None):
    row = {
        "standard_id": standard_id, "model": model, "disposition": "完全匹配", "url": url,
        "summary": summary, "basis": basis, "fields": fields, "level": "A", "channel": "官网",
        "method": "官网文档/型号精确匹配", "note": "官网小节标题是这一款。",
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
        "note": "系列页没有某一款的口数或槽位。", "confidence": "高", "source_kind": "官网",
        "source_name": "惠普", "site": "惠普",
    }


def miss(standard_id, model, url, basis):
    return {"standard_id": standard_id, "model": model, "disposition": "仍未找到", "url": url, "basis": basis, "fields": []}


ROWS = [
    series("NET-04212", "ProCurve 3500", EOS3500,
           "3500 系列有 24 口和 48 口，接口有千兆和百兆，也有 PoE 和不带 PoE，不写某一款的口数",
           "停售公告标题是 HP 3500 Switch Series。系列有 24 口和 48 口，接口类型不同。没有写某一款的口数，也没有抄 6200yl 的 24 个 mini-GBIC。"),
    miss("NET-04213", "ProCurve 3610", zol("ProCurve 3610"),
         "没有打开到标题是 ProCurve 3610 或 HP 3610 的硬件小节。"),
    miss("NET-04214", "ProCurve 4000", zol("ProCurve 4000"),
         "没有打开到标题正好是 ProCurve 4000、且不含 4000M 的硬件小节。没有并进 4000M。"),
    miss("NET-04215", "ProCurve 4000M", FAN4000,
         "打开的页面标题是 4000M/8000M 风扇更换说明，没有槽位小节。没有并进 ProCurve 4000。"),
    miss("NET-04216", "ProCurve 4100", zol("ProCurve 4100"),
         "没有打开到标题正好是 ProCurve 4100、且不含 GL 的硬件小节。没有抄 4100GL。"),
    miss("NET-04217", "ProCurve 4100GL", zol("ProCurve 4100GL"),
         "没有打开到标题是 4100GL、且写出槽位数的硬件小节。没有从 4104 或 4108 猜槽位。"),
    miss("NET-04218", "ProCurve 4200G", zol("ProCurve 4200G"),
         "没有打开到标题是 ProCurve 4200G 的硬件小节。没有抄 4200VL。"),
    miss("NET-04219", "ProCurve 4200VL", zol("ProCurve 4200VL"),
         "没有打开到标题是 4200VL、且写出槽位数的硬件小节。没有抄 4200G。"),
    series("NET-04220", "ProCurve 4210", EOS3COM,
           "4210 系列包含 8、16、24、48 口等型号，口数不同",
           "停售公告列出 HP E4210-8、16、24、48。口数不同，没有写某一款的口数，也没有抄带 G 的型号。页面标题不是华三。"),
    series("NET-04221", "ProCurve 4210G", EOS3COM,
           "4210G 系列包含 24G 和 48G，部分带 PoE，口数不同",
           "停售公告列出 HP E4210-24G、24G-PoE、48G。没有写某一款的口数，也没有抄不带 G 的 4210。"),
    series("NET-04222", "ProCurve 4500", EOS3COM,
           "4500 系列包含 24 口和 48 口，口数不同",
           "停售公告列出 HP E4500-24 和 E4500-48。没有写某一款的口数，也没有抄带 G 的 PoE 型号。"),
    series("NET-04223", "ProCurve 4500G", EOS3COM,
           "4500G 系列包含 24G-PoE 和 48G-PoE，口数不同",
           "停售公告列出 HP E4500-24G-PoE 和 E4500-48G-PoE。没有写某一款的口数，也没有抄不带 G 的 4500。"),
    series("NET-04224", "ProCurve 4510G", EOS3COM,
           "4510G 系列包含 24G 和 48G，口数不同",
           "停售公告列出 HP E4510-24G 和 E4510-48G。没有写某一款的口数，也没有抄 4500G。"),
    miss("NET-04225", "ProCurve 4800G", zol("ProCurve 4800G"),
         "没有打开到标题是 ProCurve 4800G 的硬件小节。"),
    series("NET-04226", "ProCurve 5120EI", EOS5120,
           "5120 EI 系列是千兆交换机，有 24G 和 48G，部分带接口槽或 PoE，不写某一款的口数",
           "停售公告标题是 HP 5120 EI，列出 24G 和 48G。没有写某一款的口数，也没有抄 5500 SI。页面标题不是华三。"),
    series("NET-04227", "ProCurve 5300XL", LED5300,
           "5300xl 是模块化交换机，模块可热插拔，槽位数随型号不同",
           "指示灯页标题是 5300xl Switch Series。模块可热插拔。没有写 5304 或 5308 的槽位数。"),
    miss("NET-04228", "ProCurve 5304XL", BULLETIN,
         "安全公告只列出 J4850A，没有槽位小节。没有从型号猜 4 个槽，也没有抄 5308。"),
    miss("NET-04229", "ProCurve 5304XL-32G", BULLETIN,
         "安全公告只列出 J8166A，没有口数。没有从 32G 猜口数，也没有抄 5304XL。"),
    miss("NET-04230", "ProCurve 5308XL", BULLETIN,
         "安全公告只列出 J4819A，没有槽位小节。没有抄 5304 的槽位。"),
    miss("NET-04231", "ProCurve 5406XL", GUIDE5400R,
         "打开的安装指南标题是 5400R zl2，不是 5406XL。没有抄 6 个槽，也没有抄 5406ZL。"),
    miss("NET-04232", "ProCurve 5406ZL", QS5400R,
         "打开的规格页标题是 5406R zl2，不是 5406ZL。没有抄 6 个槽，也没有抄 5412ZL。"),
    miss("NET-04233", "ProCurve 5412ZL", QS5400R,
         "打开的规格页标题是 5412R zl2，不是 5412ZL。没有抄 12 个槽，也没有抄 5406ZL。"),
    miss("NET-04234", "ProCurve 5500", zol("ProCurve 5500"),
         "没有打开到标题正好是 ProCurve 5500、且不含 EI、HI、SI、48G 的硬件小节。没有抄 5500-48G。"),
    miss("NET-04235", "ProCurve 5500-48G", zol("ProCurve 5500-48G"),
         "没有打开到标题正好是 5500-48G 的硬件小节。没有从 48G 猜口数，也没有抄给不带 48G 的系列行。"),
    miss("NET-04236", "ProCurve 5500EI", EOSPOE,
         "打开的公告只点名 5500-48G-PoE EI，没有不带口数的系列硬件小节。没有把 48 口写进来，也没有抄 SI 或 HI。"),
    miss("NET-04237", "ProCurve 5500HI", zol("ProCurve 5500HI"),
         "没有打开到标题是 ProCurve 5500HI 的硬件小节。没有抄 EI 或 SI。"),
    series("NET-04238", "ProCurve 5500SI", EOS5120,
           "5500 SI 系列是千兆交换机，有 24G 和 48G，部分带 PoE，不写某一款的口数",
           "停售公告标题是 HP 5500 SI，列出 24G 和 48G。没有写某一款的口数，也没有抄 5120 EI 或 5500-48G。"),
    miss("NET-04239", "ProCurve 5810-48G", zol("ProCurve 5810-48G"),
         "没有打开到标题正好是 5810-48G 的硬件小节。没有从 48G 猜口数，也没有抄 E2810-24G。"),
    miss("NET-04240", "ProCurve 6108", zol("ProCurve 6108"),
         "没有打开到标题正好是 ProCurve 6108 的硬件小节。没有从数字猜口数。"),
    miss("NET-04241", "ProCurve 6200", zol("ProCurve 6200"),
         "没有打开到标题正好是 ProCurve 6200、且不含 yl 的硬件小节。没有抄 6200yl-24G-mGBIC。"),
    exact("NET-04242", "ProCurve 6200yl-24G-mGBIC(J8992A)", EOS3500,
          "24个mini-GBIC槽，1个扩展槽；可选4口万兆模块不是固定口；交换容量64字节包101.8Gbps，大于64字节105.6Gbps；高度1U",
          "停售公告小节是 HP 6200-24G-mGBIC yl Switch，产品号 J8992A。24个 mini-GBIC 槽，扩展槽上的 4 口万兆模块不是固定口。高度写了 1U。"
          f"性能页 {PERF} 的 E6200-24G-mGBIC yl 列写交换容量 101.8Gbps 和 105.6Gbps，两个数分别对应 64 字节包和更大的包。没有并进 ProCurve 6200。",
          [("接口", "端口", "24个mini-GBIC槽，另有1个扩展槽，可选4口万兆模块不是固定口"),
           ("性能", "交换容量", "64字节包101.8Gbps，大于64字节105.6Gbps")]),
    series("NET-04243", "ProCurve 6600", TECH6600,
           "6600 系列包含 24G-4XG、24XG、48G-4XG，口数和交换容量不同",
           "技术规格表同时列出 J9264A、J9265A、J9452A，口数不同。没有写某一款的口数，也没有抄表里没有的 J9263A。"),
    miss("NET-04244", "ProCurve 6600(J9263A)", TECH6600,
         "技术规格表的列是 J9264A、J9265A、J9452A，没有 J9263A。没有抄另外两列，也没有并进不带后缀的 6600。"),
    exact("NET-04245", "ProCurve 6600-24G-4XG(J9264A)", TECH6600,
          "20个千兆电口，4个双人格口，4个万兆SFP+；交换容量101.8Gbps，交换矩阵105.6Gbps；最大功耗204.3瓦，空闲167.6瓦；高度1U",
          "技术规格表列名是 6600-24G-4XG(J9264A)。20个千兆电口、4个双人格口、4个万兆 SFP+。交换容量 101.8Gbps，交换矩阵 105.6Gbps。"
          f"电气表 {ELEC6600} 同一列最大功耗 204.3 瓦、空闲 167.6 瓦。外形页 {PHYS6600} 这一列写了 1U。没有抄 24XG 的 24 个万兆口和 405.4 瓦。",
          [("接口", "端口", "20个10/100/1000电口，4个双人格口，4个万兆SFP+"),
           ("性能", "交换容量", "交换容量101.8Gbps，交换矩阵105.6Gbps"),
           ("电源", "功耗", "最大功耗204.3瓦，空闲167.6瓦")]),
    exact("NET-04246", "ProCurve 6600-24XG(J9265A)", TECH6600,
          "24个万兆SFP+；交换容量322.8Gbps，交换矩阵345.6Gbps；最大功耗405.4瓦，空闲344.6瓦",
          "技术规格表列名是 6600-24XG(J9265A)。24个万兆 SFP+。交换容量 322.8Gbps，交换矩阵 345.6Gbps。"
          f"电气表 {ELEC6600} 同一列最大功耗 405.4 瓦、空闲 344.6 瓦。外形是厘米和英寸，没有写 U。没有抄 24G-4XG 的 20 个电口和 204.3 瓦。",
          [("接口", "端口", "24个万兆SFP+，另有串口和带外管理口"),
           ("性能", "交换容量", "交换容量322.8Gbps，交换矩阵345.6Gbps"),
           ("电源", "功耗", "最大功耗405.4瓦，空闲344.6瓦")]),
    miss("NET-04247", "ProCurve 8100FL", zol("ProCurve 8100FL"),
         "没有打开到标题是 8100FL、且不含某一款槽位数的系列小节。没有抄 8106、8108 或 8116。"),
    miss("NET-04248", "ProCurve 8106FL", zol("ProCurve 8106FL"),
         "没有打开到标题正好是 8106FL 的槽位小节。没有抄 8108 或 8116 的槽位数。"),
    miss("NET-04249", "ProCurve 8108fl(J8727A)", zol("ProCurve 8108fl J8727A"),
         "没有打开到标题含 J8727A 的槽位小节。没有抄 8106 或 8116，也没有并进不带 J 号的 8106FL。"),
    miss("NET-04250", "ProCurve 8116FL", zol("ProCurve 8116FL"),
         "没有打开到标题正好是 8116FL 的槽位小节。没有抄 8106 或 8108。"),
    miss("NET-04251", "ProCurve 8116fl(J8728A)", zol("ProCurve 8116fl J8728A"),
         "没有打开到标题含 J8728A 的槽位小节。没有并进不带 J 号的 8116FL，也没有抄 8108fl。"),
    series("NET-04252", "ProCurve 8200ZL", FAQ8200,
           "8200zl 系列包含 8206zl 和 8212zl，电源配置不同，不写槽位数",
           "问答页标题是 8200zl Series。8206zl 和 8212zl 的电源配置不同。电源模块输出不是整机功耗。没有写槽位数，也没有抄 5406zl。"),
    miss("NET-04253", "ProCurve 9500", zol("ProCurve 9500"),
         "没有打开到标题是 ProCurve 9500 的硬件小节。"),
    miss("NET-04254", "ProCurve E2600", zol("ProCurve E2600"),
         "没有打开到标题是 ProCurve E2600 的硬件小节。"),
    miss("NET-04255", "ProCurve E2810-24G", zol("ProCurve E2810-24G"),
         "没有打开到标题正好是 E2810-24G 的硬件小节。没有从 24G 猜口数，也没有抄 5810-48G。"),
    miss("NET-04256", "ProCurve E5500G", zol("ProCurve E5500G"),
         "没有打开到标题是 ProCurve E5500G 的硬件小节。没有抄 5500。"),
    miss("NET-04257", "ProCurve E6400", zol("ProCurve E6400"),
         "没有打开到标题是 ProCurve E6400 的硬件小节。"),
    exact("NET-04258", "ProCurve MSM 710", MSM710,
          "2个千兆电口，1个RS-232控制口",
          "页面标题是 HP ProCurve MSM710 Mobility Controller，中间没有空格。备件说明写两个千兆电口和一个 RS-232 控制口。没有写功耗，也没有写 U。没有抄 MSM760。",
          [("接口", "端口", "2个10/100/1000电口，1个RS-232控制口")],
          rename="ProCurve MSM710"),
    exact("NET-04259", "ProCurve MSM 760", MSMTECH,
          "2个千兆电口，1个串口",
          "技术规格表有 HP MSM760 Premium Mobility Controller 和 HP MSM760 Access Controller 两行，都是 2 个千兆电口和 1 个串口。标题没有空格。19 英寸不是 U。没有写功耗。没有抄 MSM710 的控制口类型。",
          [("接口", "端口", "2个10/100/1000电口，1个串口")],
          rename="ProCurve MSM760"),
    miss("NET-04260", "ProCurve Secure Router 7102dl(J8752A)", ROUTER7102,
         "快速入门标题是 ProCurve Secure Router 7102dl J8752A，正文没有打开。这是路由器。没有改用三方，也没有抄 7203dl。"),
    miss("NET-04261", "ProCurve Secure Router 7203dl(J8753A)", zol("ProCurve Secure Router 7203dl J8753A"),
         "没有打开到标题含 J8753A 的硬件小节。这是路由器。没有抄 7102dl。"),
]


def check_lists() -> None:
    expected = [f"NET-{n:05d}" for n in range(4212, 4262)]
    if [row["standard_id"] for row in ROWS] != expected:
        raise RuntimeError("order")
    counts = {}
    fields = 0
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        fields += len(row["fields"])
        text = row["basis"] + (row.get("summary") or "")
        if "电源功率没有写" in text or "华三" in (row.get("summary") or ""):
            raise RuntimeError(row["standard_id"])
    if counts != {"完全匹配": 5, "系列级参数": 11, "仍未找到": 34} or fields != 21:
        raise RuntimeError((counts, fields))
    if max(Counter(row["url"] for row in ROWS).values()) >= 30:
        raise RuntimeError("shared url")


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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46537:
        raise RuntimeError("spec id")
    if one(db, "NET-03419").spec_product_id != 46429 or one(db, "NET-03420").spec_product_id != 46437:
        raise RuntimeError("frozen")
    renamed = one(db, "NET-04208")
    if renamed.model != "ProCurve 2910al-48G-PoE+ (J9148A)" or renamed.alias != "ProCurve 2910al-48G-PoE+((J9148A)":
        raise RuntimeError("rename")
    frozen = {}
    for spec_id in range(46521, 46538):
        product = db.get(DeviceSpecProduct, spec_id)
        if product is None:
            raise RuntimeError(spec_id)
        frozen[spec_id] = (product.model, product.remark)
    kept_ids = (
        "NET-03419", "NET-03420", "NET-04172", "NET-04173", "NET-04180",
        "NET-04181", "NET-04182", "NET-04208",
    )
    kept = {sid: (one(db, sid).model, one(db, sid).alias, one(db, sid).spec_summary, one(db, sid).spec_product_id) for sid in kept_ids}
    siblings = []
    for item in db.query(NetworkDevice).filter(NetworkDevice.model.ilike("%1920S%") | NetworkDevice.model.ilike("%2620%")).all():
        siblings.append((item.standard_id, item.model, item.alias, item.spec_summary, item.spec_product_id))
    if not siblings:
        raise RuntimeError("siblings")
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
            if not item.spec_product_id or item.spec_product_id <= 46537:
                raise RuntimeError(row["standard_id"])
        elif item.spec_product_id:
            raise RuntimeError(row["standard_id"])
    for spec_id, snapshot in frozen.items():
        product = db.get(DeviceSpecProduct, spec_id)
        if (product.model, product.remark) != snapshot:
            raise RuntimeError(spec_id)
    for standard_id, snapshot in kept.items():
        item = one(db, standard_id)
        if (item.model, item.alias, item.spec_summary, item.spec_product_id) != snapshot:
            raise RuntimeError(standard_id)
    for standard_id, model, alias, summary, spec_id in siblings:
        item = one(db, standard_id)
        if (item.model, item.alias, item.spec_summary, item.spec_product_id) != (model, alias, summary, spec_id):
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
    detail, params = wb["明细"], wb["参数明细"]
    if detail.cell(3018, 2).value != "NET-04211" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if wb["待核"].max_row != 225 or wb["三方来源"].max_row != 451 or wb["并入别名"].max_row != 37 or params.max_row != 7692:
        raise SystemExit("附表边界不对")
    existing = {detail.cell(row, 2).value for row in range(2, START)}
    for offset, row in enumerate(ROWS):
        if row["standard_id"] in existing:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        shown = row.get("rename", row["model"])
        alias = row["model"] if row.get("rename") else None
        values = [
            "网络", row["standard_id"], HP, row["model"], row["disposition"], shown, alias,
            row["url"], None, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
            row.get("confidence"), row.get("source_kind"), row.get("source_name"),
            None if written else row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, START + offset, col, value)
        if written:
            for section, name, value in row["fields"]:
                param_row = params.max_row + 1
                for col, cell in enumerate(["网络", row["standard_id"], HP, shown, row["disposition"], section, name, value], 1):
                    _put(params, param_row, col, cell)
    if detail.cell(3018, 2).value != "NET-04211" or detail.cell(START, 2).value != "NET-04212" or detail.cell(3068, 2).value != "NET-04261":
        raise SystemExit("追加不对")
    if wb["待核"].max_row != 225 or wb["三方来源"].max_row != 451 or wb["并入别名"].max_row != 37 or params.max_row != 7713:
        raise SystemExit(params.max_row)
    detail.auto_filter.ref = "A1:P3068"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 5，系列级参数 11，三方 0，仍未找到 34，待核 0，并入别名 0。MSM710 和 MSM760 按官网去掉空格，原名记在别名。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 5, 11, 0, 34, 0, 0)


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
