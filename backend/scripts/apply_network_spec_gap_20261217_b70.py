"""追加磊科和联想这 50 条。已写入的规格、46578 和待核行不改。"""
from __future__ import annotations

import os
import shutil
import subprocess
import urllib.request
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font
from sqlalchemy.orm import Session

from app.database import SessionLocal, engine
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct
from app.models.network_pricing import NetworkDevice

ROOT = Path(__file__).resolve().parents[2]
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_网络_20261215.xlsx"
MAIN_PDF = Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs")
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
BATCH = "网络规格补采20261217-b70"
START = 3369
NC = "磊科/netcore"
LV = "联想/Lenovo"
ZOL = "中关村在线"
FROZEN = list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46672))
GAPS = list(range(46555, 46572)) + [46578]
TARGET_IDS = [f"NET-{n:05d}" for n in (
    list(range(4680, 4708)) + list(range(4708, 4716)) + [4718, 4722, 4723]
    + list(range(4728, 4734)) + list(range(4735, 4740))
)]
PDF_715 = "https://www.netcoretec.com/upload2022/portal/20201103/202011031105462879.pdf"
PDF_718 = "https://www.netcoretec.com/upload2022/portal/20201103/202011031053168059.pdf"
PDF_4S = "https://www.netcoretec.com/upload2022/portal/20201104/202011041643075142.pdf"
PDF_POWER3 = "https://www.netcoretec.com/upload2022/portal/20201103/202011031038424125.pdf"
PDF_710 = "https://www.netcoretec.com/upload2022/portal/20201103/202011031113158037.pdf"
PDF_712 = "https://www.netcoretec.com/upload2022/portal/20201103/202011031109594345.pdf"
PDF_714 = "https://www.netcoretec.com/upload2022/portal/20201103/202011031103053002.pdf"
PDF_736 = "https://www.netcoretec.com/upload2022/portal/20201103/202011031050358559.pdf"
PDF_368 = "https://www.netcoretec.com/upload2022/portal/20201103/202011031334446014.pdf"
PDF_618 = "https://www.netcoretec.com/upload2022/portal/20201103/202011031338526275.pdf"
PDF_6S = "https://www.netcoretec.com/upload2022/portal/20201103/202011031533394470.pdf"
PDFS = {
    "715": ("网络-磊科/netcore-nw715p-manual.pdf", PDF_715),
    "718": ("网络-磊科/netcore-nw718-manual.pdf", PDF_718),
    "4s": ("网络-磊科/netcore-power4s-manual.pdf", PDF_4S),
}


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def zparam(path: str) -> str:
    return "https://detail.zol.com.cn/" + path


def exact(standard_id, model, brand, url, summary, basis, fields, pdf=None):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "完全匹配",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": pdf,
        "level": "A", "channel": "官网", "method": "官网文档/型号精确匹配",
        "note": "只抄这一款自己的那一节。", "confidence": "高",
        "source_kind": "官网", "source_name": brand.split("/")[0], "site": brand.split("/")[0],
    }


def third(standard_id, model, brand, url, summary, basis, fields):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "三方",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": None,
        "level": "C", "channel": "三方", "method": "三方参数页/型号精确匹配",
        "note": "标题与型号一致，低置信度。", "confidence": "低",
        "source_kind": "三方", "source_name": ZOL, "site": ZOL,
    }


def miss(standard_id, model, brand, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "仍未找到",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def merged(standard_id, model, url, basis, target_id, target_model):
    return {
        "standard_id": standard_id, "model": model, "brand": LV, "disposition": "并入别名",
        "url": url, "basis": basis, "fields": [], "pdf": None,
        "target_id": target_id, "target": target_model,
    }


def ports_of(text):
    return [("接口", "端口", text)]


FAST = "1个10/100Mbps WAN口，4个10/100Mbps LAN口"
GIGA = "1个10/100/1000Mbps WAN口，4个10/100/1000Mbps LAN口"


def router(standard_id, model, path, ports, extra):
    return third(
        standard_id, model, NC, zparam(path), ports,
        f"中关村参数页标题是 netcore {model}。网络接口写的是{ports}。{extra}",
        ports_of(ports),
    )


ROWS = [
    miss("NET-04680", "NW705P", NC, "https://www.netcoretec.com/service-support/download/manual/369.html",
         "说明书页标题是 NW705P使用说明书，页面没有给出 PDF，正文没有端口小节。共用配置手册以 NW705p 为例，但没有把口数写在型号下面。没有抄 NW705+。"),
    miss("NET-04681", "NW705S", NC, PDF_368,
         "配置手册把 NW705S 和 NW705P、NW705+ 列在一起，并写明以 NW705p 为例。没有 NW705S 自己的端口小节，没有抄示例型号。"),
    miss("NET-04682", "NW709", NC, PDF_POWER3,
         "配置手册列出 NW709，正文以 POWER4 为例，没有写出这一款的口数。没有从型号猜口数。"),
    miss("NET-04683", "NW710", NC, PDF_710,
         "配置手册写明以 NW710 为例，正文只有连线步骤，没有把口数写在 NW710 下面。没有抄别的型号。"),
    router("NET-04684", "NW711", "371/370626/param.shtml", FAST, "没有抄 NW710 或 NW712。"),
    miss("NET-04685", "NW712", NC, PDF_712,
         "手册写明便携路由包括 NW712 和 NW702，并以 NW712 说明。1个复用口写在共用的产品规格里，没有单独写在 NW712 名字下面，所以没有写入。没有抄给 NW702。"),
    miss("NET-04686", "NW714", NC, PDF_714,
         "配置手册写明以 NW714 为例，正文没有写出 LAN 或 WAN 的个数。没有把示例步骤抄成口数。"),
    exact("NET-04687", "NW715P", NC, PDF_715, "1个LAN端口，1个WAN端口",
          "用户手册封面是 NW715P。后面板表的数字是序号，第1项是1个LAN端口，第3项是1个WAN端口。没有把序号当成口数，也没有写速率。9V 500mA是适配器。没有抄别的型号。",
          ports_of("1个LAN端口，1个WAN端口"), pdf="715"),
    miss("NET-04688", "NW717", NC, PDF_710,
         "配置手册点了 NW717 的名，正文以 NW710 为例，没有 NW717 自己的端口小节。没有抄 NW710。"),
    exact("NET-04689", "NW718", NC, PDF_718, "4个LAN端口，1个WAN端口，1个USB端口",
          "使用说明书页标题是 NW718。接口说明写 LAN1到LAN4、1个WAN端口和1个USB端口。额定电源 DC 5V 2A 是适配器，没有写成功耗。没有抄别的型号。",
          ports_of("4个LAN端口（LAN1到LAN4），1个WAN端口，1个USB端口"), pdf="718"),
    miss("NET-04690", "NW719", NC, PDF_POWER3,
         "配置手册列出 NW719，正文以 POWER4 为例，没有这一款自己的口数。没有抄 NW718。"),
    miss("NET-04691", "NW725P", NC, PDF_618,
         "NW618 手册的安装步骤里出现了 NW725P，没有 NW725P 自己的端口小节。没有把那一页的口数写过来。"),
    router("NET-04692", "NW734", "371/370620/param.shtml", FAST, "没有抄 NW735 或 NW736。"),
    miss("NET-04693", "NW735", NC, "https://www.netcoretec.com/service-support/download/manual/357.html",
         "说明书页标题是 NW735说明书，页面没有给出 PDF。另一份共用手册以 NW736 为例，没有把口数写在 NW735 下面。"),
    miss("NET-04694", "NW736", NC, PDF_736,
         "配置手册写明以 NW736 为例，正文没有写出 LAN 或 WAN 的个数。没有把连线步骤抄成口数。"),
    miss("NET-04695", "NW737", NC, PDF_710,
         "配置手册点了 NW737 的名，正文以 NW710 为例，没有 NW737 自己的端口小节。"),
    miss("NET-04696", "NW739", NC, PDF_POWER3,
         "配置手册列出 NW739，正文以 POWER4 为例，没有这一款自己的口数。没有抄 NW736。"),
    router("NET-04697", "NW752", "360/359629/param.shtml", FAST, "没有抄 NW753。"),
    router("NET-04698", "NW753", "359/358038/param.shtml", FAST, "没有抄 NW752 或 NW755。"),
    miss("NET-04699", "NW755", NC, PDF_736,
         "共用手册点了 NW755 的名，正文以 NW736 为例，没有 NW755 自己的端口小节。"),
    router("NET-04700", "NW756", "361/360822/param.shtml", FAST, "没有抄 NW755。"),
    router("NET-04701", "NW762", "347/346274/param.shtml", FAST,
           "原来的摘要是手册修订记录，已换成这一页的口数。没有把修订记录当成端口，也没有抄 NW765 的千兆口。"),
    router("NET-04702", "NW765", "340/339298/param.shtml", GIGA,
           "原来的摘要是手册修订记录，已换成这一页的口数。这一页写的是千兆口，没有抄 NW762 的百兆口。"),
    router("NET-04703", "NW770", "368/367710/param.shtml", FAST, "没有抄 NW774。"),
    miss("NET-04704", "NW774", NC, zol("磊科 NW774"),
         "中关村用这个型号检索，打开到的参数页标题是得力774电话机，不是 NW774。没有写入。"),
    router("NET-04705", "NW788", "360/359652/param.shtml", GIGA, "没有抄 NW770 的百兆口。"),
    miss("NET-04706", "NW910", NC, PDF_710,
         "配置手册点了 NW910 的名，正文以 NW710 为例，没有 NW910 自己的端口小节。没有抄 NW938。"),
    miss("NET-04707", "NW938", NC, PDF_710,
         "配置手册点了 NW938 的名，正文以 NW710 为例，没有 NW938 自己的端口小节。没有抄 NW910。"),
    miss("NET-04708", "NX1-T", NC, zparam("1370/1369933/param.shtml"),
         "中关村参数页标题是 netcore NX1-T。网络接口是暂无数据，没有从型号编成交换机口。"),
    miss("NET-04709", "POWER 3", NC, PDF_POWER3,
         "配置手册列出 POWER3，正文以 POWER4 为例，没有 POWER 3 自己的口数。没有抄 POWER 4S 或 Power6A。"),
    exact("NET-04710", "POWER 4S", NC, PDF_4S, "1个WAN口，4个LAN口",
          "说明书页标题是 POWER4S。折页接口图写了1个WAN口和 LAN1到LAN4。折页上同时印了 NW738S。没有抄 POWER 3，也没有写速率。",
          ports_of("1个WAN口，4个LAN口（LAN1到LAN4）"), pdf="4s"),
    exact("NET-04711", "Power6A", NC, "https://www.netcoretec.com/product-center/family/wifi-router/1054.html",
          "1个10/100M自适应WAN口，4个10/100M自适应LAN口",
          "官网页标题是 POWER 6A。端口栏与库里原摘要一致，都是1个10/100M WAN和4个10/100M LAN。12V/1A是外置电源，没有写成功耗。页头的千兆是无线说法，端口栏写的是百兆，按端口栏写入。没有抄 POWER6S。",
          ports_of("1个10/100M自适应WAN口，4个10/100M自适应LAN口")),
    miss("NET-04712", "POWER6S", NC, PDF_6S,
         "POWER 6S 说明书是一页折页，正文文字没有出来。没有改用三方，也没有抄 Power6A 的口数。"),
    third("NET-04713", "POWER8L", NC, zparam("1282/1281317/param.shtml"), GIGA,
          f"中关村参数页标题是 netcore POWER8L。网络接口写的是{GIGA}。没有抄 POWER 4S 或 Power6A。",
          ports_of(GIGA)),
    miss("NET-04714", "Q3", NC, zol("磊科 Q3"),
         "中关村用这个型号检索，打开到的参数页标题是海美迪Q3，不是磊科 Q3。没有抄捷希的 Q8 或 Q9。"),
    third("NET-04715", "S10P10", NC, zparam("1395/1394107/param.shtml"),
          "8个POE供电口，2个上联口；交换容量2Gbps；设备功耗90瓦",
          "中关村参数页标题是 netcore S10P10。端口描述一栏是8个POE供电口加2个上联口，没有写速率。背板带宽是2Gbps。电源功率一栏是90瓦，页面没有另写PoE瓦数。没有抄已经有规格的 SG10P。",
          [("接口", "端口", "8个POE供电口，2个上联口"), ("性能", "交换容量", "2Gbps"), ("电源", "设备功耗", "90瓦")]),
    third("NET-04718", "S6P", NC, zparam("1395/1394104/param.shtml"),
          "4个POE供电口，2个上联口；交换容量1.2Gbps；设备功耗48瓦",
          "中关村参数页标题是 netcore S6P。端口描述一栏是4个POE供电口加2个上联口。背板带宽是1.2Gbps。电源功率一栏是48瓦。没有抄 S5G、S8P 或 S16G。",
          [("接口", "端口", "4个POE供电口，2个上联口"), ("性能", "交换容量", "1.2Gbps"), ("电源", "设备功耗", "48瓦")]),
    miss("NET-04722", "AC1", NC, zol("磊科 AC1"),
         "官网和中关村都没有标题正好是 AC1 的端口小节。没有编成交换机口。"),
    miss("NET-04723", "B1", NC, zol("磊科 B1"),
         "官网和中关村都没有标题正好是 B1 的端口小节。没有抄已经有规格的 B11，也没有抄已经写入的 B21。"),
    merged("NET-04728", "BES 53248 Networking Switch",
           "https://lenovopress.lenovo.com/lp1226-bes-53248-ethernet-storage-switch-lenovo",
           "联想产品指南的型号是 BES-53248。这一条是同一个交换机的另一种写法，并入 BES-53248，没有再写一套口数。",
           "NET-04729", "BES-53248"),
    exact("NET-04729", "BES-53248", LV,
          "https://lenovopress.lenovo.com/lp1226-bes-53248-ethernet-storage-switch-lenovo",
          "48个SFP28/SFP+口，8个QSFP28/QSFP+口；典型229瓦，最大330瓦；高度1U",
          "产品指南型号是 BES-53248。规格表是48个SFP28/SFP+和8个QSFP28/QSFP+。出厂许可只开通16个SFP和2个QSFP，没有把许可口数写成物理口。特性写了1U，尺寸另有43毫米，没有把毫米换成U，机箱高度栏没有改。功耗典型229瓦、最大330瓦。BES 53248 Networking Switch 并入这一条。",
          [("接口", "端口", "48个SFP28/SFP+口，8个QSFP28/QSFP+口"),
           ("电源", "设备功耗", "典型229瓦，最大330瓦"),
           ("结构", "高度", "1U")]),
    exact("NET-04730", "CE0128P", LV,
          "https://lenovopress.lenovo.com/lp0722-lenovo-ce0128p-gigabit-ethernet-switch-with-power-over-ethernet",
          "24个10/100/1000BASE-T PoE口，4个SFP口；PoE单口最大30瓦，整机370瓦；非PoE最大31.2瓦",
          "产品指南标题是 Lenovo CE0128P。规格表是24个10/100/1000BASE-T PoE口和4个SFP口。PoE单口最大30瓦，整机PoE输出最大370瓦。功耗分开写了非PoE最大31.2瓦、PoE供电时最大420瓦。外形是1U，机箱高度栏没有改。没有抄 CE0128T。",
          [("接口", "端口", "24个10/100/1000BASE-T PoE口，4个SFP口"),
           ("电源", "PoE功率", "单口最大30瓦，整机PoE最大370瓦"),
           ("电源", "设备功耗", "非PoE最大31.2瓦，PoE供电时最大420瓦，空闲27瓦"),
           ("结构", "高度", "1U")]),
    exact("NET-04731", "CE0128T", LV,
          "https://lenovopress.lenovo.com/lp0723-lenovo-ce0128t-gigabit-ethernet-switch",
          "24个10/100/1000BASE-T口，4个SFP口；最大20.7瓦",
          "产品指南标题是 Lenovo CE0128T。规格表是24个10/100/1000BASE-T口和4个SFP口，没有PoE。功耗最大20.7瓦、空闲17.1瓦。外形是1U。没有抄 CE0128P 的PoE瓦数。",
          [("接口", "端口", "24个10/100/1000BASE-T口，4个SFP口"),
           ("电源", "设备功耗", "最大20.7瓦，空闲17.1瓦"),
           ("结构", "高度", "1U")]),
    miss("NET-04732", "CE0152P", LV, zol("联想 CE0152P"),
         "联想官网产品指南有 CE0152PB 和 CE0152T，没有标题正好是 CE0152P 的规格表。没有把 PB 或 T 的口数抄过来。"),
    exact("NET-04733", "CE0152T", LV,
          "https://lenovopress.lenovo.com/lp0724-lenovo-ce0152t-gigabit-ethernet-switch",
          "48个10/100/1000BASE-T口，4个SFP口；最大34.5瓦",
          "产品指南标题是 Lenovo CE0152T。规格表是48个10/100/1000BASE-T口和4个SFP口。功耗最大34.5瓦、空闲25.7瓦。外形是1U。没有抄 CE0128T，也没有抄 CE0152PB。",
          [("接口", "端口", "48个10/100/1000BASE-T口，4个SFP口"),
           ("电源", "设备功耗", "最大34.5瓦，空闲25.7瓦"),
           ("结构", "高度", "1U")]),
    exact("NET-04735", "EN4093R", LV,
          "https://lenovopress.lenovo.com/tips1292-lenovo-flex-system-fabric-en4093r-10gb-scalable-switch",
          "内部42个10GbE口，外部14个SFP/SFP+口，2个QSFP+口；交换容量1.28Tbps",
          "产品指南标题是 EN4093R。规格表端口是内部42个10GbE、外部14个SFP/SFP+和2个QSFP+。基础许可只开通其中一部分，没有把许可口数写成物理口。性能写最大1.28Tbps。高度是30毫米，没有写成U。没有抄 EN2092。",
          [("接口", "端口", "内部42个10GbE口，外部14个SFP/SFP+口，2个QSFP+口"),
           ("性能", "交换容量", "1.28Tbps")]),
    miss("NET-04736", "iSpirit1248E", LV, zol("联想 iSpirit1248E"),
         "联想官网和中关村都没有标题正好是 iSpirit1248E 的规格表。没有从1248猜口数，也没有抄 G7028。"),
    miss("NET-04737", "ISPIRIT2948G", LV, zol("联想 ISPIRIT2948G"),
         "联想官网和中关村都没有标题正好是 ISPIRIT2948G 的规格表。没有抄 iSpirit1248E，也没有抄 G7052。"),
    miss("NET-04738", "ISPIRIT3750-48", LV, zol("联想 ISPIRIT3750-48"),
         "联想官网和中关村都没有标题正好是 ISPIRIT3750-48 的规格表。没有从48猜口数，也没有抄 G8052。"),
    miss("NET-04739", "ISPIRIT6808", LV, zol("联想 ISPIRIT6808"),
         "中关村用这个型号检索，打开到的参数页标题是迅扬6808机箱，不是这台交换机。没有抄 G8272 或 G8296，也没有从8猜口数。"),
]


def check_lists() -> None:
    counts: dict[str, int] = {}
    seen = []
    urls: dict[str, int] = {}
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        seen.append(row["standard_id"])
        urls[row["url"]] = urls.get(row["url"], 0) + 1
        blob = row["basis"] + row.get("summary", "") + " ".join(value for _, _, value in row["fields"])
        if "电源功率没有写" in blob:
            raise RuntimeError(row["standard_id"])
    if seen != TARGET_IDS or len(ROWS) != 50:
        raise RuntimeError((len(ROWS), seen[:2], TARGET_IDS[:2]))
    if counts != {"完全匹配": 9, "三方": 12, "仍未找到": 28, "并入别名": 1}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 35:
        raise RuntimeError(sum(len(row["fields"]) for row in ROWS))
    if any(count >= 30 for count in urls.values()):
        raise RuntimeError(max(urls.values()))


def install_pdfs() -> dict[str, str]:
    saved = {}
    for key, (relative, url) in PDFS.items():
        dests = [ROOT / "data" / "device_specs" / "pdfs" / relative, MAIN_PDF / relative]
        for dest in dests:
            dest.parent.mkdir(parents=True, exist_ok=True)
        target = dests[0]
        if not target.exists() or target.stat().st_size < 1000:
            urllib.request.urlretrieve(url, target)
        if target.read_bytes()[:4] != b"%PDF":
            raise RuntimeError(relative)
        if dests[1].resolve() != target.resolve():
            shutil.copy2(target, dests[1])
        saved[key] = relative
    return saved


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


def device_snapshot(item: NetworkDevice) -> tuple:
    return (
        item.model, item.alias, item.spec_product_id, item.spec_summary, item.spec_match_method,
        item.source_level, item.source_url, item.evidence_file, item.original_price, item.template_id,
        item.rack_units, item.switching_cap_gbps, item.downlink_ports, item.uplink_ports,
        item.is_archived, item.archive_reason,
    )


def apply(db: Session, pdfs: dict[str, str]) -> None:
    check_lists()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46671:
        raise RuntimeError("spec id")
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    frozen = {}
    for spec_id in FROZEN:
        product = db.get(DeviceSpecProduct, spec_id)
        if product is None:
            raise RuntimeError(spec_id)
        frozen[spec_id] = (product.model, product.remark)
    for standard_id in ("NET-04268", "NET-04610", "NET-04614", "NET-04649", "NET-04654", "NET-04655"):
        if one(db, standard_id).spec_product_id:
            raise RuntimeError(standard_id)
    before = {row.standard_id: device_snapshot(row) for row in db.query(NetworkDevice).all()}
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError(row["standard_id"])
    dump_database()
    new_ids = []
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        relative = pdfs.get(row["pdf"]) if row.get("pdf") else None
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=item.manufacturer, series=item.series, model=item.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["site"], page_url=row["url"], collect_date="2026-12-17",
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"], pdf_filename=relative,
        )
        db.add(spec)
        db.flush()
        new_ids.append(spec.id)
        for index, (section, name, value) in enumerate(row["fields"]):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        item.spec_product_id = spec.id
        item.spec_match_method = row["method"]
        item.source_level = row["level"]
        item.source_url = row["url"]
        item.evidence_file = relative
        item.spec_summary = row["summary"]
        item.switching_cap_gbps = None
        item.downlink_ports = None
        item.uplink_ports = None
    for row in ROWS:
        if row["disposition"] != "并入别名":
            continue
        extra = one(db, row["standard_id"])
        base = one(db, row["target_id"])
        current = base.alias or ""
        if row["model"] not in [part.strip() for part in current.split(";") if part.strip()]:
            base.alias = f"{current}; {row['model']}" if current else row["model"]
        extra.is_archived = True
        extra.archive_reason = f"并入 {base.model}（{base.standard_id}）。{row['basis']}"
        extra.source_url = row["url"]
    db.flush()
    written = {row["standard_id"] for row in ROWS if row["fields"]}
    if len(new_ids) != 21 or new_ids[0] <= 46671 or new_ids != list(range(new_ids[0], new_ids[0] + 21)):
        raise RuntimeError(new_ids)
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.original_price != old[8] or item.template_id != old[9] or item.rack_units != old[10]:
            raise RuntimeError(row["standard_id"])
        if item.downlink_ports or item.uplink_ports or item.switching_cap_gbps:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if not item.spec_product_id or item.spec_product_id <= 46671 or item.spec_summary != row["summary"]:
                raise RuntimeError(row["standard_id"])
        elif row["disposition"] == "并入别名":
            if not item.is_archived or not item.archive_reason.startswith("并入") or item.spec_product_id:
                raise RuntimeError(row["standard_id"])
            if row["model"] not in (one(db, row["target_id"]).alias or ""):
                raise RuntimeError(row["standard_id"])
        elif item.spec_product_id or item.spec_summary != old[3] or item.is_archived:
            raise RuntimeError(row["standard_id"])
    touched = written | {"NET-04728"}
    for standard_id, snapshot in before.items():
        if standard_id in touched:
            continue
        if device_snapshot(one(db, standard_id)) != snapshot:
            raise RuntimeError(standard_id)
    for spec_id, snapshot in frozen.items():
        product = db.get(DeviceSpecProduct, spec_id)
        if (product.model, product.remark) != snapshot:
            raise RuntimeError(spec_id)
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    db.commit()
    print("specs", new_ids[0], new_ids[-1])


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel(pdfs: dict[str, str]) -> None:
    check_lists()
    wb = load_workbook(EXCEL)
    detail, params, pending, third_sheet, alias = wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"], wb["并入别名"]
    if detail.cell(3368, 2).value != "NET-04679" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if detail.cell(3075, 2).value != "NET-04268" or detail.cell(3075, 5).value != "待核":
        raise SystemExit("待核行")
    if [pending.cell(row, 2).value for row in (229, 230, 231)] != ["NET-04649", "NET-04654", "NET-04655"]:
        raise SystemExit("已有待核")
    if pending.max_row != 231 or third_sheet.max_row != 500 or alias.max_row != 37 or params.max_row != 7914:
        raise SystemExit(f"附表边界不对 {pending.max_row} {third_sheet.max_row} {alias.max_row} {params.max_row}")
    existing = {detail.cell(row, 2).value for row in range(2, START)}
    held = [detail.cell(3075, col).value for col in range(1, 17)]
    for offset, row in enumerate(ROWS):
        if row["standard_id"] in existing:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        relative = pdfs.get(row["pdf"]) if row.get("pdf") else None
        if row["disposition"] == "并入别名":
            values = [
                "网络", row["standard_id"], row["brand"], row["model"], row["disposition"], row["target"], row["model"],
                row["url"], None, 0, None, row["basis"], None, None, None, None,
            ]
        else:
            values = [
                "网络", row["standard_id"], row["brand"], row["model"], row["disposition"], row["model"], None,
                row["url"], relative, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
                row.get("confidence"), row.get("source_kind"), row.get("source_name"),
                None if written else row["basis"],
            ]
        for col, value in enumerate(values, 1):
            _put(detail, START + offset, col, value)
        if written:
            for section, name, value in row["fields"]:
                param_row = params.max_row + 1
                for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["disposition"], section, name, value], 1):
                    _put(params, param_row, col, cell)
            if row["disposition"] == "三方":
                third_row = third_sheet.max_row + 1
                for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], ZOL, row["url"], "低", row["basis"]], 1):
                    _put(third_sheet, third_row, col, value)
        if row["disposition"] == "并入别名":
            alias_row = alias.max_row + 1
            for col, value in enumerate(["网络", row["standard_id"], row["model"], row["target"], row["target_id"], row["model"], row["basis"]], 1):
                _put(alias, alias_row, col, value)
    if [detail.cell(3075, col).value for col in range(1, 17)] != held:
        raise SystemExit("待核行被改")
    if detail.cell(3368, 2).value != "NET-04679" or detail.cell(START, 2).value != "NET-04680" or detail.cell(3418, 2).value != "NET-04739":
        raise SystemExit("追加不对")
    if detail.cell(3419, 2).value:
        raise SystemExit("多了一行")
    if pending.max_row != 231 or third_sheet.max_row != 512 or alias.max_row != 38 or params.max_row != 7949:
        raise SystemExit(f"params {params.max_row} third {third_sheet.max_row} alias {alias.max_row}")
    detail.auto_filter.ref = "A1:P3418"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third_sheet.auto_filter.ref = f"A1:H{third_sheet.max_row}"
    alias.auto_filter.ref = f"A1:G{alias.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 9，系列级参数 0，三方 12，仍未找到 28，待核 0，并入别名 1。BES 53248 Networking Switch 并入 BES-53248，没有写两套口数。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 9, 0, 12, 28, 0, 1)


def main() -> None:
    pdfs = install_pdfs()
    db = SessionLocal()
    try:
        apply(db, pdfs)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    update_excel(pdfs)


if __name__ == "__main__":
    main()
