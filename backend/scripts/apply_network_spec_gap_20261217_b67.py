"""追加朗博和浪潮这 50 条。已写入的规格、46578 和 4202vl-72 不改。"""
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
BATCH = "网络规格补采20261217-b67"
START = 3219
IN = "浪潮/Inspur"
LB = "朗博网络/LangBoNet"
ZOL = "中关村在线"
PAGE128 = "https://www.inspur.com/lcjtww/2619827/yzxwl/2625167/hxjhj/2025021409563895620/index.html"
PAGE9300 = "https://www.inspur.com/lcjtww/2619827/yzxwl/2625167/jrjhj/2025021409564832886/index.html"
PAGE5560 = "https://www.inspur.com/lcjtww/2619827/bywl/jhj30/jrjhj11/2025021409565654141/index.html"
PAGEIR = "https://www.ieisystem.com/product/networking/20209.html"
PDF12706 = "https://www.inspur.com/lcjtww/fileDir/resource/cms/article/2601480/2624843/2022072616070896390.pdf"
PDF12710 = "https://www.inspur.com/lcjtww/fileDir/resource/cms/article/2601480/2624847/2022072616073451332.pdf"
PDF5960 = "https://www.inspur.com/lcjtww/fileDir/resource/cms/article/2749328/2749975/S5960%20RN%2012.2.7.I.pdf"
ZOL3750 = "https://detail.zol.com.cn/386/386531/param.shtml"
FROZEN = list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46629))
GAPS = list(range(46555, 46572)) + [46578]
TARGET_IDS = [f"NET-{n:05d}" for n in (
    [4457, 4459, 4460, 4461, 4462, 4463, 4464, 4465, 4466, 4467, 4468, 4469, 4470, 4471,
     4475, 4477, 4478, 4479, 4480, 4481, 4482, 4484]
    + list(range(4501, 4504)) + list(range(4506, 4517)) + [4519, 4520, 4523, 4527, 4528]
    + list(range(4538, 4543)) + [4548, 4549, 4558, 4559]
)]
PDFS = {
    "12706": ("网络-浪潮/inspur-cn12706-install.pdf", PDF12706),
    "12710": ("网络-浪潮/inspur-cn12710-install.pdf", PDF12710),
    "5960": ("网络-浪潮/inspur-s5960-release-notes.pdf", PDF5960),
}


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def exact(standard_id, model, url, summary, basis, fields, pdf=None):
    return {
        "standard_id": standard_id, "model": model, "brand": IN, "disposition": "完全匹配",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": pdf,
        "level": "A", "channel": "官网", "method": "官网文档/型号精确匹配",
        "note": "只抄这一款自己的那一列。", "confidence": "高", "source_kind": "官网",
        "source_name": "浪潮", "site": "浪潮",
    }


def third(standard_id, model, brand, url, summary, basis, fields):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "三方",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": None,
        "level": "C", "channel": "三方", "method": "三方参数页/型号精确匹配",
        "note": "参数页标题就是这一款。", "confidence": "低", "source_kind": "三方",
        "source_name": ZOL, "site": ZOL,
    }


def miss(standard_id, model, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": IN, "disposition": "仍未找到",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def gone(standard_id, model, note):
    return miss(standard_id, model, zol(f"浪潮 {model}"), note)


ROWS = [
    third("NET-04457", "CS3750-20XT", LB, ZOL3750,
          "12个万兆SFP+口，8个电口；交换容量256Gbps",
          "中关村参数页标题是朗博网络CS3750-20XT。端口描述是12个万兆SFP+端口、8个电口，背板带宽256Gbps。电源功率是暂无数据，交流164到240伏没有写成功耗。没有抄 CS3750-26TXA，也没有抄 CS2620。",
          [("接口", "端口", "12个万兆SFP+端口，8个电口"), ("性能", "交换容量", "256Gbps")]),
    exact("NET-04459", "CN12706", PDF12706,
          "6个插槽，引擎1或2个，I/O模块最多4个；交换矩阵最多6个；风扇托盘3个",
          "安装指南标题是 Inspur CN12706 系列硬件安装指南。概述写明机箱6个插槽，供1或2个引擎模块和最多4个I/O模块，交换矩阵最多6个，风扇托盘3个。图里的48口和24口模块是线卡示例，没有写成固定口。3千瓦是电源模块。没有抄 CN12710。",
          [("机箱", "槽位", "6个插槽，引擎模块1或2个，I/O模块最多4个；交换矩阵模块最多6个；风扇托盘3个")],
          pdf="12706"),
    exact("NET-04460", "CN12710", PDF12710,
          "10个插槽，引擎1或2个，I/O模块最多8个；交换矩阵最多6个；风扇托盘3个",
          "安装指南标题是 Inspur CN12710 系列硬件安装指南。概述写明机箱10个插槽，供1或2个引擎模块和最多8个I/O模块，交换矩阵最多6个，风扇托盘3个。图里的线卡没有写成固定口。3千瓦是电源模块。没有抄 CN12706。",
          [("机箱", "槽位", "10个插槽，引擎模块1或2个，I/O模块最多8个；交换矩阵模块最多6个；风扇托盘3个")],
          pdf="12710"),
    exact("NET-04461", "CN12804", PAGE128,
          "2个主控槽，6个交换板槽，4个业务板槽；高度9U",
          "官网规格表列名是 CN12804。2个主控板插槽，6个交换板插槽，4个业务板插槽。尺寸400×443×920毫米，并写了9RU。最大144个口是线卡能力，没有写成固定口。电压范围不是整机功耗。没有抄 CN12808 和 CN12816。",
          [("机箱", "槽位", "2个主控板插槽，6个交换板插槽，4个业务板插槽"), ("机箱", "高度", "9U")]),
    exact("NET-04462", "CN12808", PAGE128,
          "2个主控槽，6个交换板槽，8个业务板槽；高度14U",
          "同一张官网规格表的 CN12808 列。2个主控板插槽，6个交换板插槽，8个业务板插槽。尺寸640×443×920毫米，并写了14RU。最大288个口是线卡能力，没有写成固定口。没有抄 CN12804 的4个业务槽。",
          [("机箱", "槽位", "2个主控板插槽，6个交换板插槽，8个业务板插槽"), ("机箱", "高度", "14U")]),
    exact("NET-04463", "CN12816", PAGE128,
          "2个主控槽，6个交换板槽，16个业务板槽；高度23U",
          "同一张官网规格表的 CN12816 列。2个主控板插槽，6个交换板插槽，16个业务板插槽。尺寸1022×443×920毫米，并写了23RU。最大576个口是线卡能力，没有写成固定口。没有抄 CN12808。",
          [("机箱", "槽位", "2个主控板插槽，6个交换板插槽，16个业务板插槽"), ("机箱", "高度", "23U")]),
    gone("NET-04464", "CN12904", "官网 CN12900 介绍没有把 CN12904 单列槽位。没有从04猜槽数，也没有抄 CN12908 和已经有规格的 CN9408。"),
    gone("NET-04465", "CN12904-B2-R", "官网没有标题正好是 CN12904-B2-R 的槽位小节。没有并进 CN12904。"),
    gone("NET-04466", "CN12908", "官网 CN12900 介绍没有把 CN12908 单列槽位。没有从08猜槽数，也没有抄 CN12904。"),
    gone("NET-04467", "CN12908-B2-R", "官网没有标题正好是 CN12908-B2-R 的槽位小节。没有并进 CN12908。"),
    gone("NET-04468", "CN3248TP", "官网没有标题正好是 CN3248TP 的端口小节。没有从24或48猜口数，也没有抄 CN3348TQ。"),
    gone("NET-04469", "CN3348TQ", "官网没有标题正好是 CN3348TQ 的端口小节。没有抄 CN3348UPQ，也没有从48猜口数。"),
    gone("NET-04470", "CN3348UPQ", "官网没有标题正好是 CN3348UPQ 的端口小节。没有抄 CN3348TQ。"),
    gone("NET-04471", "CN6048TP-1GE", "官网没有标题正好是 CN6048TP-1GE 的端口小节。没有从48猜口数，也没有抄 CN6132Q-V。"),
    gone("NET-04475", "CN6132Q-V", "官网没有标题正好是 CN6132Q-V 的端口小节。没有从32猜口数，也没有抄已经有规格的 CN61108。"),
    gone("NET-04477", "CN8648Q", "官网没有标题正好是 CN8648Q 的端口小节。没有从48猜口数。"),
    gone("NET-04478", "CN8672UP-16G", "官网没有标题正好是 CN8672UP-16G 的端口小节。没有从72猜口数。"),
    gone("NET-04479", "CN8696-M20UP", "官网没有标题正好是 CN8696-M20UP 的端口小节。没有从96猜口数，也没有抄 CN8696Q。"),
    gone("NET-04480", "CN8696Q", "官网没有标题正好是 CN8696Q 的端口小节。没有抄 CN8696-M20UP。"),
    miss("NET-04481", "CN9008-48YC-S",
         "https://www.inspur.com/lcjtww/2619827/yzxwl/2625167/jrjhj/2025021409564829631/index.html",
         "官网这一地址打开是404，正文没有出来。没有改用三方，也没有从48猜口数，没有抄 CN9100 和 CN9300。"),
    gone("NET-04482", "CN9100-48X8C", "官网没有标题正好是 CN9100-48X8C 的端口小节。没有抄 CN9008 和 CN9300-48Y8C，也没有从48猜口数。"),
    exact("NET-04484", "CN9300-48Y8C", PAGE9300,
          "48个10/25G SFP28口，8个40/100G QSFP28口；整机功耗最小120瓦、最大380瓦",
          "官网规格表列名是 CN9300-48Y8C。48个10/25G SFP28端口，8个40/100G QSFP28端口。整机功耗最小120瓦、最大380瓦。550瓦在电源模块一栏。尺寸是4.4厘米高，没有写U。没有抄 CN9300-32C 的32个口。",
          [("接口", "端口", "48个10/25G SFP28端口，8个40/100G QSFP28端口"),
           ("电源", "功耗", "最小120瓦，最大380瓦")]),
    gone("NET-04501", "IAP-2418-D", "无线版本说明只列了软件版本，没有 IAP-2418-D 自己的口数小节。没有从型号猜口数。"),
    gone("NET-04502", "IAP-2558M2-O", "无线版本说明没有 IAP-2558M2-O 自己的口数小节。没有抄 IAP-2418-D。"),
    gone("NET-04503", "IAP-5817-D", "无线版本说明没有 IAP-5817-D 自己的口数小节。没有抄 IAP5821i。"),
    gone("NET-04506", "IAP5821e", "无线版本说明只列了 IAP5821e 的软件版本，没有口数。没有抄已经有规格的 IAP5820i、IAP5820w，也没有抄 IAP5821i。"),
    gone("NET-04507", "IAP5821i", "无线版本说明只写了 IAP5821i 的软件版本和射频最大功率，没有网口。射频功率没有写成整机功耗，也没有抄 IAP5821e。"),
    gone("NET-04508", "IAP-5821i-PMK1", "没有打开到写明这是安装件的硬件小节。没有把 IAP5821i 的无线参数抄过来。"),
    gone("NET-04509", "IAP5830i", "无线版本说明只列了 IAP5830i 的软件版本，没有口数。没有抄 IAP5821i。"),
    gone("NET-04510", "IAP-BLQ-24-FM", "没有打开到标题正好是 IAP-BLQ-24-FM 的硬件小节。没有从24猜口数，也没有抄 IAP-BLQ-58-FM。"),
    gone("NET-04511", "IAP-BLQ-58-FM", "没有打开到标题正好是 IAP-BLQ-58-FM 的硬件小节。没有抄 IAP-BLQ-24-FM。"),
    gone("NET-04512", "IAP-D-S-AP", "没有打开到这一软件或授权自己的硬件小节。没有编端口。"),
    gone("NET-04513", "IAP-D-S-Cloud", "没有打开到这一软件或授权自己的硬件小节。没有编端口，也没有抄 IAP-D-S-AP。"),
    gone("NET-04514", "IAP-D-S-Gateway", "没有打开到这一软件或授权自己的硬件小节。没有编端口。"),
    gone("NET-04515", "IAP-D-S-Portal", "没有打开到这一软件或授权自己的硬件小节。没有编端口。"),
    gone("NET-04516", "IAP-POE30", "没有打开到标题正好是 IAP-POE30 的硬件小节。型号里的30没有写成整机功耗。"),
    exact("NET-04519", "IR12000-E60-AC", PAGEIR,
          "SPIU槽2个，PIU槽2个；固定接口随主控两款；高度2U",
          "官网规格表列名是 IR12000-E60。SPIU插槽2个，PIU插槽2个，USB 1个。固定接口一栏同时写了 MPFU-D 和 MPFU-E 两款主控。尺寸写了2U。电源额定功率250瓦在电源特性里，没有写成整机功耗。接口卡清单不是固定口。没有抄 E80，也没有抄已经有规格的 E20、E30、H40、H80。",
          [("机箱", "槽位", "SPIU插槽2个，PIU插槽2个，USB 1个"),
           ("接口", "端口", "MPFU-D：4个10GE、4个GE SFP、2个GE Combo、6个GE RJ45；MPFU-E：8个10GE、2个GE Combo、6个GE RJ45"),
           ("机箱", "高度", "2U")]),
    exact("NET-04520", "IR12000-E80-AC", PAGEIR,
          "SPIU槽4个，PIU槽4个；固定接口随主控两款；高度3U",
          "同一张官网规格表的 IR12000-E80 列。SPIU插槽4个，PIU插槽4个。固定接口一栏同样列出 MPFU-D 和 MPFU-E。尺寸写了3U。没有抄 E60 的2个槽，250瓦没有写成整机功耗。",
          [("机箱", "槽位", "SPIU插槽4个，PIU插槽4个，USB 1个"),
           ("接口", "端口", "MPFU-D：4个10GE、4个GE SFP、2个GE Combo、6个GE RJ45；MPFU-E：8个10GE、2个GE Combo、6个GE RJ45"),
           ("机箱", "高度", "3U")]),
    gone("NET-04523", "S5100-8TS-AC", "官网没有标题正好是 S5100-8TS-AC 的端口小节。没有从8猜口数。"),
    exact("NET-04527", "S5560-24TS-AC", PAGE5560,
          "24个千兆电口，4个1GE Combo口；最大功耗25瓦",
          "官网规格表列名是 S5560-24TS-AC。24个10/100/1000Base-T电口，4个1GE Combo口（4光4电）。最大功耗25瓦。POE功率这一列是横线。尺寸是厘米，没有写U。没有抄 S5560-24TS-AC-PWR 的440瓦和370瓦 PoE，也没有抄已经有规格的 24TQ、48TS。",
          [("接口", "端口", "24个10/100/1000Base-T电口，4个1GE Combo口（4光4电）"),
           ("电源", "功耗", "最大25瓦")]),
    exact("NET-04528", "S5560-24TS-AC-PWR", PAGE5560,
          "24个千兆电口，4个1GE Combo口；最大功耗440瓦；PoE功率370瓦",
          "官网规格表列名是 S5560-24TS-AC-PWR。24个10/100/1000Base-T电口，4个1GE Combo口。最大功耗440瓦，POE功率370瓦，两栏分开。没有抄不带 PWR 的25瓦，也没有抄 8TS-AC-PWR 的124瓦。",
          [("接口", "端口", "24个10/100/1000Base-T电口，4个1GE Combo口"),
           ("电源", "功耗", "最大440瓦"), ("电源", "PoE功率", "370瓦")]),
    exact("NET-04538", "S5960-24TS-L", PDF5960,
          "24个千兆电口，4个SFP模块槽",
          "发布说明表格这一行是 Inspur S5960-24TS-L。24个10/100/1000电口，4个SFP模块槽。模块槽不是固定光口。没有抄 48口，也没有抄 S5960L。",
          [("接口", "端口", "24个10/100/1000电口，4个SFP模块槽")],
          pdf="5960"),
    exact("NET-04539", "S5960-48TD-L", PDF5960,
          "48个千兆电口，2个SFP+模块槽",
          "发布说明表格这一行是 Inspur S5960-48TD-L。48个10/100/1000电口，2个SFP+模块槽。没有抄 TS 的4个SFP槽。",
          [("接口", "端口", "48个10/100/1000电口，2个SFP+模块槽")],
          pdf="5960"),
    exact("NET-04540", "S5960-48TS-L", PDF5960,
          "48个千兆电口，4个SFP模块槽",
          "发布说明表格这一行是 Inspur S5960-48TS-L。48个10/100/1000电口，4个SFP模块槽。没有抄 TD 的2个SFP+槽，也没有抄 S5960L-48TS-L。",
          [("接口", "端口", "48个10/100/1000电口，4个SFP模块槽")],
          pdf="5960"),
    gone("NET-04541", "S5960L-24TS-L", "S5960 发布说明的型号表没有 S5960L-24TS-L。没有抄 S5960-24TS-L 的24个电口。"),
    gone("NET-04542", "S5960L-48TS-L", "S5960 发布说明的型号表没有 S5960L-48TS-L。没有抄 S5960-48TS-L。"),
    gone("NET-04548", "S6350-48XD-AC", "官网没有标题正好是 S6350-48XD-AC 的端口小节。没有抄已经有规格的 S5350-48XD，也没有从48猜口数。"),
    gone("NET-04549", "S6550-24TQ-AC/D", "官网没有标题正好是 S6550-24TQ-AC/D 的端口小节。没有抄已经有规格的 S6550-24TQ-AC-PWR、24XQ、48TQ、48XQ。交流和直流功耗没有混写。"),
    gone("NET-04558", "S6550E-L3-lic", "官网 S6550E 页是整机型号，没有这一授权自己的小节。没有抄 S6550E-48S4X、48T4X、48TS4X 的口数。"),
    gone("NET-04559", "S6550E-Vxlan-lic", "官网 S6550E 页没有这一授权自己的小节。没有抄整机口数，也没有并进 L3 授权。"),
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
        raise RuntimeError(seen)
    if counts != {"完全匹配": 13, "三方": 1, "仍未找到": 36}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 26:
        raise RuntimeError(sum(len(row["fields"]) for row in ROWS))
    if any(count >= 30 for count in urls.values()):
        raise RuntimeError(urls)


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
        item.rack_units, item.switching_cap_gbps, item.downlink_ports, item.uplink_ports, item.is_archived,
    )


def apply(db: Session, pdfs: dict[str, str]) -> None:
    check_lists()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46628:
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
    held = one(db, "NET-04268")
    if held.spec_product_id or held.spec_summary:
        raise RuntimeError("NET-04268")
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
    db.flush()
    written = [row["standard_id"] for row in ROWS if row["fields"]]
    if len(new_ids) != 14 or new_ids[0] <= 46628 or new_ids != list(range(new_ids[0], new_ids[0] + 14)):
        raise RuntimeError(new_ids)
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != row["model"] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9]:
            raise RuntimeError(row["standard_id"])
        if item.rack_units != old[10] or item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if not item.spec_product_id or item.spec_product_id <= 46628:
                raise RuntimeError(row["standard_id"])
        elif item.spec_product_id or item.spec_summary != old[3]:
            raise RuntimeError(row["standard_id"])
    for standard_id, snapshot in before.items():
        if standard_id in written:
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
    detail, params, pending, third = wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"]
    if detail.cell(3218, 2).value != "NET-04450" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if detail.cell(3075, 2).value != "NET-04268" or detail.cell(3075, 5).value != "待核":
        raise SystemExit("待核行")
    if pending.max_row != 226 or third.max_row != 493 or wb["并入别名"].max_row != 37 or params.max_row != 7825:
        raise SystemExit("附表边界不对")
    existing = {detail.cell(row, 2).value for row in range(2, START)}
    third_ids = {third.cell(row, 2).value for row in range(2, third.max_row + 1)}
    held = [detail.cell(3075, col).value for col in range(1, 17)]
    for row in ROWS:
        if row["standard_id"] in existing or row["standard_id"] in third_ids:
            raise SystemExit(row["standard_id"])
    for offset, row in enumerate(ROWS):
        written = bool(row["fields"])
        relative = pdfs.get(row["pdf"]) if row.get("pdf") else None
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
                third_row = third.max_row + 1
                for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], ZOL, row["url"], "低", row["basis"]], 1):
                    _put(third, third_row, col, value)
    if [detail.cell(3075, col).value for col in range(1, 17)] != held:
        raise SystemExit("待核行被改")
    if detail.cell(3218, 2).value != "NET-04450" or detail.cell(START, 2).value != "NET-04457" or detail.cell(3268, 2).value != "NET-04559":
        raise SystemExit("追加不对")
    if detail.cell(3269, 2).value:
        raise SystemExit("多了一行")
    if pending.max_row != 226 or third.max_row != 494 or wb["并入别名"].max_row != 37 or params.max_row != 7851:
        raise SystemExit(f"params {params.max_row} third {third.max_row}")
    detail.auto_filter.ref = "A1:P3268"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 13，系列级参数 0，三方 1，仍未找到 36，待核 0，并入别名 0。机框只写了各自的槽，线卡口和电源模块瓦数没有写成固定口或整机功耗。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 13, 0, 1, 36, 0, 0)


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
