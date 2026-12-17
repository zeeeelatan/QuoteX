"""追加浪潮、乐词、雷蛇和磊科这 50 条。已写入的规格、46578 和 4202vl-72 不改。"""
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
BATCH = "网络规格补采20261217-b68"
START = 3269
IN = "浪潮/Inspur"
LC = "乐词/LC"
RZ = "雷蛇/Razer"
NC = "磊科/netcore"
ZOL = "中关村在线"
PAGE6550 = "https://www.inspur.com/lcjtww/2619827/bywl/jhj30/hjjhj/2025021409564868008/index.html"
PDF9600 = "https://www.inspur.com/lcjtww/fileDir/resource/cms/article/2601429/2749077/Inspur%20SC9600%E7%B3%BB%E5%88%97%E9%AB%98%E7%AB%AF%E8%B7%AF%E7%94%B1%E4%BA%A4%E6%8D%A2%E6%9C%BA%E7%A1%AC%E4%BB%B6%E6%8F%8F%E8%BF%B0%E6%89%8B%E5%86%8C_V12.pdf"
SOFT6650 = "https://www.inspur.com/lcjtww/fileDir/resource/cms/article/2601435/2624310/2022072112193144778.pdf"
CMD6650L = "https://www.inspur.com/lcjtww/fileDir/resource/cms/article/2601435/2624288/2022072112123713046.pdf"
N6 = "https://www.netcoretec.com/product-center/family/wifi-router/1052.html"
ML = "https://www.netcoretec.com/product-center/family/wifi-router/834.html"
N1 = "https://www.netcoretec.com/product-center/family/wifi-router/1050.html"
NAP874 = "https://www.netcoretec.com/product-center/commercial/access-point/1118.html"
NAP876 = "https://www.netcoretec.com/product-center/commercial/access-point/1117.html"
NB1200 = "https://www.netcoretec.com/product-center/commercial/enterprise-routing/1072.html"
LC313 = "https://www.leciwifi.com/?lm1/9.html"
ZOL_RAZER = "https://detail.zol.com.cn/1330/1329946/param.shtml"
ZOL_B21 = "https://detail.zol.com.cn/1370/1369929/param.shtml"
ZOL_NI360 = "https://detail.zol.com.cn/357/356201/param.shtml"
ZOL_NR235 = "https://detail.zol.com.cn/311/310575/param.shtml"
ZOL_NR236 = "https://detail.zol.com.cn/333/332038/param.shtml"
ZOL_LC200 = "https://detail.zol.com.cn/1159/1158400/param.shtml"
FROZEN = list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46643))
GAPS = list(range(46555, 46572)) + [46578]
TARGET_IDS = [f"NET-{n:05d}" for n in (
    list(range(4560, 4590)) + list(range(4590, 4594)) + [4596, 4597, 4606]
    + list(range(4607, 4615)) + list(range(4616, 4621))
)]
PDFS = {
    "9600": ("网络-浪潮/inspur-sc9600-hardware.pdf", PDF9600),
}
SLOT = "提供1个扩展插槽，可扩展业务插卡。扩展板卡没有写成固定口"


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def exact(standard_id, model, brand, url, summary, basis, fields, pdf=None):
    site = "浪潮" if brand == IN else "磊科"
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "完全匹配",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": pdf,
        "level": "A", "channel": "官网", "method": "官网文档/型号精确匹配",
        "note": "只抄这一款自己的那一列。", "confidence": "高", "source_kind": "官网",
        "source_name": site, "site": site,
    }


def third(standard_id, model, brand, url, summary, basis, fields):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "三方",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": None,
        "level": "C", "channel": "三方", "method": "三方参数页/型号精确匹配",
        "note": "参数页标题就是这一款。", "confidence": "低", "source_kind": "三方",
        "source_name": ZOL, "site": ZOL,
    }


def miss(standard_id, model, brand, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "仍未找到",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def review(standard_id, model, brand, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "待核",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def gone(standard_id, model, brand, note):
    return miss(standard_id, model, brand, zol(f"{brand.split('/')[0]} {model}"), note)


def v2(standard_id, model, ports, power):
    return exact(
        standard_id, model, IN, PAGE6550,
        f"{ports}；{power}",
        f"官网规格表列名是 {model}。业务端口是这一列自己的文字。电源一行按型号写了单电源和双电源瓦数，交流和直流电压范围没有分成两种功耗。最大功耗一行是扩展板卡，没有写成整机功耗。扩展插槽不是固定口。没有抄 S6550 和 S6550E。",
        [("接口", "端口", ports), ("电源", "功耗", power), ("机箱", "槽位", SLOT)],
    )


S6650_NOTE = "软件配置指南只列出 S6650-24TD、S6650-48TD、S6650-48TQ，没有 E、L、S 后缀，也没有端口表。没有从型号里的数字猜口数，TD 和 TQ、24 口和 48 口都没有互抄。"
S6850_NOTE = "同一份软件配置指南没有 S6850 各后缀的端口表。没有把标题是 S6850-48XS-F 的参数抄到带 F-E 或 F-S 的型号，E 和 S 也没有互抄。"
S6650L_NOTE = "命令手册没有这些 S6650L 完整型号的端口表，只出现了别的 WS-CS 料号。没有拿那些料号的口数来抄，PQ 和 TQ、24 口和 48 口都没有互抄。"


ROWS = [
    v2("NET-04560", "S6550V2-24TQ-AC/D", "24个10/100/1000 Base-T，4个SFP+", "单电源39瓦，双电源43瓦"),
    v2("NET-04561", "S6550V2-24XQ-AC/D", "24个100/1000SFP端口，4个SFP+", "单电源59瓦，双电源63瓦"),
    v2("NET-04562", "S6550V2-48TQ-AC/D", "48个10/100/1000 Base-T，4个SFP+", "单电源51瓦，双电源56瓦"),
    v2("NET-04563", "S6550V2-48XQ-AC/D", "48个100/1000 SFP端口，4个SFP+", "单电源86瓦，双电源90瓦"),
    miss("NET-04564", "S6650-24TD-E", IN, SOFT6650, S6650_NOTE),
    miss("NET-04565", "S6650-24TD-L", IN, SOFT6650, S6650_NOTE),
    miss("NET-04566", "S6650-24TD-S", IN, SOFT6650, S6650_NOTE),
    miss("NET-04567", "S6650-48TD-E", IN, SOFT6650, S6650_NOTE),
    miss("NET-04568", "S6650-48TD-L", IN, SOFT6650, S6650_NOTE),
    miss("NET-04569", "S6650-48TD-S", IN, SOFT6650, S6650_NOTE),
    miss("NET-04570", "S6650-48TQ-E", IN, SOFT6650, S6650_NOTE),
    miss("NET-04571", "S6650-48TQ-L", IN, SOFT6650, S6650_NOTE),
    miss("NET-04572", "S6650-48TQ-S", IN, SOFT6650, S6650_NOTE),
    miss("NET-04573", "S6650L-24PQ-L", IN, CMD6650L, S6650L_NOTE),
    miss("NET-04574", "S6650L-24TQ-L", IN, CMD6650L, S6650L_NOTE),
    miss("NET-04575", "S6650L-48PQ-L", IN, CMD6650L, S6650L_NOTE),
    miss("NET-04576", "S6650L-48TQ-L", IN, CMD6650L, S6650L_NOTE),
    miss("NET-04577", "S6850-24XS-E", IN, SOFT6650, S6850_NOTE),
    miss("NET-04578", "S6850-24XS-S", IN, SOFT6650, S6850_NOTE),
    miss("NET-04579", "S6850-48XS-E", IN, SOFT6650, S6850_NOTE),
    miss("NET-04580", "S6850-48XS-F-E", IN, SOFT6650, S6850_NOTE),
    miss("NET-04581", "S6850-48XS-F-S", IN, SOFT6650, S6850_NOTE),
    miss("NET-04582", "S6850-48XS-S", IN, SOFT6650, S6850_NOTE),
    exact("NET-04583", "SC9603", IN, PDF9600,
          "业务卡槽3个，主控交换卡槽2个，电源槽2个；高度5U；功耗小于500瓦",
          "硬件描述手册 2.3.1 标题是 SC9603 机框配置。槽位1到3是业务卡，槽位4和5是主控交换卡，电源模块槽2个并且1+1。表1-1这一列写了5U和小于500瓦。最大口数是线卡能力，没有写成固定口。没有从3猜槽，也没有抄 CN128 或 SC9608。",
          [("机箱", "槽位", "业务卡槽3个（槽位1到3），主控交换卡槽2个（槽位4和5），电源模块槽2个（1+1）"),
           ("机箱", "高度", "5U"), ("电源", "功耗", "小于500瓦")],
          pdf="9600"),
    exact("NET-04584", "SC9608", IN, PDF9600,
          "业务卡槽8个，主控交换卡槽2个，机架管理槽2个，电源槽6个；高度13U；功耗小于1200瓦",
          "硬件描述手册 2.3.2 标题是 SC9608 机框配置。槽位1到8是业务卡，槽位9和10是主控交换卡，机架管理单元槽2个，电源槽3+3。表1-1这一列写了13U和小于1200瓦。线卡口没有写成固定口。没有抄 SC9603 的3个业务槽。",
          [("机箱", "槽位", "业务卡槽8个（槽位1到8），主控交换卡槽2个（槽位9和10），机架管理单元槽2个，电源模块槽6个（3+3）"),
           ("机箱", "高度", "13U"), ("电源", "功耗", "小于1200瓦")],
          pdf="9600"),
    exact("NET-04585", "SC9612", IN, PDF9600,
          "业务卡槽12个，主控交换卡槽2个，机架管理槽2个，电源槽6个；高度16U；功耗小于1600瓦",
          "硬件描述手册 2.3.3 标题是 SC9612 机框配置。槽位1到12是业务卡，槽位13和14是主控交换卡，机架管理单元槽2个，电源槽3+3。表1-1这一列写了16U和小于1600瓦。线卡口没有写成固定口。没有从12猜槽，也没有抄 SC9608。",
          [("机箱", "槽位", "业务卡槽12个（槽位1到12），主控交换卡槽2个（槽位13和14），机架管理单元槽2个，电源模块槽6个（3+3）"),
           ("机箱", "高度", "16U"), ("电源", "功耗", "小于1600瓦")],
          pdf="9600"),
    gone("NET-04586", "SSA 2000", IN, "官网安全产品页是 InCloud SSA 和 TQ-2000，没有标题正好是 SSA 2000 的规格小节。没有抄 SSA 4000，也没有编端口。"),
    gone("NET-04587", "SSA 4000", IN, "官网没有标题正好是 SSA 4000 的规格小节。没有抄 SSA 2000 或 SSA 5000。"),
    gone("NET-04588", "SSA 5000", IN, "官网没有标题正好是 SSA 5000 的规格小节。没有抄 SSA 4000。"),
    gone("NET-04589", "TS8650G3", IN, "官网负载均衡文档是 ADC-3000，没有标题正好是 TS8650G3 的接口小节。没有把它编成交换机口数。"),
    gone("NET-04590", "LC102ap", LC, "乐词官网产品系列没有 LC102ap 这一页。没有抄 LC103ap，也没有抄已经有规格的 LC300ap。"),
    gone("NET-04591", "LC103ap", LC, "乐词官网产品系列没有 LC103ap 这一页。没有抄 LC102ap。"),
    gone("NET-04592", "LC2000ac-100", LC, "乐词官网控制器页标题是 LC2000AC，没有 LC2000ac-100 自己的小节。没有抄 LC2000ac-200 的带机人数，也没有编端口。"),
    third("NET-04593", "LC2000ac-200", LC, ZOL_LC200,
          "尺寸430×250×50毫米；可以支持200人同时在线",
          "中关村参数页标题是乐词LC2000ac-200。产品尺寸430×250×50毫米，其他参数写可以支持200人同时在线。50毫米不是U。页面没有端口，没有编口。没有抄 LC2000ac-100。",
          [("机箱", "尺寸", "430×250×50毫米"), ("性能", "带机量", "可以支持200人同时在线")]),
    miss("NET-04596", "LC313ap", LC, LC313, "乐词官网这一页标题是乐词LC313AP，正文是图片，规格文字没有出来。没有改用三方，也没有抄 LC324ap 或已经有规格的 LC300ap。"),
    gone("NET-04597", "LC324ap", LC, "乐词官网产品系列没有 LC324ap 这一页。没有抄 LC313ap，也没有抄已经有规格的 LC500ap。"),
    third("NET-04606", "精灵魔盒", RZ, ZOL_RAZER,
          "1个千兆WAN，3个千兆LAN；1个USB 2.0，1个USB 3.0",
          "中关村参数页标题是雷蛇精灵魔盒。网络接口是1个千兆WAN和3个千兆LAN，USB是1个USB 2.0和1个USB 3.0。尺寸栏和官网支持页的毫米数对不上，没有写尺寸。",
          [("接口", "端口", "1个10/100/1000Mbps WAN口，3个10/100/1000Mbps LAN口"),
           ("接口", "USB", "1个USB 2.0，1个USB 3.0")]),
    third("NET-04607", "B21", NC, ZOL_B21,
          "1个千兆WAN，4个千兆LAN",
          "中关村参数页标题是磊科netcore B21。网络接口是1个10/100/1000Mbps WAN口、4个10/100M/1000Mbps LAN口。DC 9V 1.5A是适配器电压，没有写成功耗。没有抄 B5。",
          [("接口", "端口", "1个10/100/1000Mbps WAN口，4个10/100M/1000Mbps LAN口")]),
    gone("NET-04608", "B5", NC, "官网和中关村都没有标题正好是 B5 的参数页。没有抄 B21 的口数。"),
    exact("NET-04609", "ML7280+", NC, ML,
          "4根5dBi天线",
          "官网产品页标题是 ML7280+。正文写了5dBi高增益四天线。没有端口数量，没有从型号编口。",
          [("无线", "天线", "4根5dBi天线")]),
    review("NET-04610", "N1", NC, N1, "官网产品页标题是 N1。头图写6dBi，硬件规格表写4根5dBi。同一页天线增益对不上，没有写入。"),
    exact("NET-04611", "N6 Pro", NC, N6,
          "无线1800Mbps；闪存256MB，内存128MB",
          "官网产品页标题是 N6 PRO。写了1800Mbps无线双频，256M闪存和128M内存。全千兆没有给出端口个数，没有从型号猜口数。没有抄 N1。",
          [("无线", "速率", "1800Mbps双频"), ("硬件", "存储", "闪存256MB，内存128MB")]),
    exact("NET-04612", "NAP874G", NC, NAP874,
          "正面1个千兆口，背面1个千兆口；2.4G 300Mbps，5G 867Mbps",
          "官网硬件规格表型号是 NAP874G。正面和背面各1个10/100/1000M RJ45，背面支持802.3af/at供电。无线是2.4G 300Mbps、5G 867Mbps。48伏是供电协议，没有写成整机功耗。没有抄 NAP876 的百兆口。",
          [("接口", "端口", "正面1个10/100/1000M RJ45，背面1个10/100/1000M RJ45（802.3af/at供电）"),
           ("无线", "速率", "2.4G 300Mbps，5G 867Mbps")]),
    exact("NET-04613", "NAP876", NC, NAP876,
          "正面1个百兆口，背面1个百兆口；2.4G 300Mbps",
          "官网硬件规格表型号是 NAP876。正面和背面各1个10/100M RJ45，背面支持802.3af/at供电。无线是2.4G 300Mbps。没有抄 NAP874G 的千兆口和5G速率。",
          [("接口", "端口", "正面1个10/100M RJ45，背面1个10/100M RJ45（802.3af/at供电）"),
           ("无线", "速率", "2.4G 300Mbps")]),
    review("NET-04614", "NB1200C", NC, NB1200, "官网规格表写1个WAN和4个LAN，转发速率写成10/100Mbps。页头写1到4个可变WAN，并称为千兆。同一页口数和速率对不上，没有写入。"),
    gone("NET-04616", "NC935", NC, "官网和中关村都没有标题正好是 NC935 的参数页。没有编端口。"),
    third("NET-04617", "NI360", NC, ZOL_NI360,
          "1个百兆WAN，4个百兆LAN",
          "中关村参数页标题是磊科netcore NI360。网络接口是1个10/100Mbps WAN口、4个10/100Mbps LAN口。没有并进 NI360 S3。",
          [("接口", "端口", "1个10/100Mbps WAN口，4个10/100Mbps LAN口")]),
    gone("NET-04618", "NI360 S3", NC, "中关村没有标题正好是 NI360 S3 的参数页。没有抄 NI360 的1个WAN和4个LAN。"),
    third("NET-04619", "NR235W", NC, ZOL_NR235,
          "1个百兆WAN，4个百兆LAN；功耗3瓦",
          "中关村参数页标题是磊科netcore NR235W。网络接口是1个10/100Mbps WAN口、4个10/100Mbps LAN口。电源功率一栏是3W。DC 9V 700mA是适配器电压，没有写成这3瓦。没有抄 NR236W。",
          [("接口", "端口", "1个10/100Mbps WAN口，4个10/100Mbps LAN口"), ("电源", "功耗", "3瓦")]),
    third("NET-04620", "NR236W", NC, ZOL_NR236,
          "2个百兆WAN，3个百兆LAN",
          "中关村参数页标题是磊科netcore NR236W。网络接口是2个10/100Mbps WAN、3个10/100Mbps LAN口。DC 9V 500mA是适配器电压，没有写成功耗。没有抄 NR235W 的3瓦和1个WAN。",
          [("接口", "端口", "2个10/100Mbps WAN，3个10/100Mbps LAN口")]),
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
    if counts != {"完全匹配": 11, "三方": 6, "仍未找到": 31, "待核": 2}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 37:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46642:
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
    if len(new_ids) != 17 or new_ids[0] <= 46642 or new_ids != list(range(new_ids[0], new_ids[0] + 17)):
        raise RuntimeError(new_ids)
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != row["model"] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9]:
            raise RuntimeError(row["standard_id"])
        if item.rack_units != old[10] or item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if not item.spec_product_id or item.spec_product_id <= 46642:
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
    if detail.cell(3268, 2).value != "NET-04559" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if detail.cell(3075, 2).value != "NET-04268" or detail.cell(3075, 5).value != "待核":
        raise SystemExit("待核行")
    if pending.max_row != 226 or third.max_row != 494 or wb["并入别名"].max_row != 37 or params.max_row != 7851:
        raise SystemExit(f"附表边界不对 {pending.max_row} {third.max_row} {params.max_row}")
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
        if row["disposition"] == "待核":
            pending_row = pending.max_row + 1
            for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending, pending_row, col, value)
    if [detail.cell(3075, col).value for col in range(1, 17)] != held:
        raise SystemExit("待核行被改")
    if detail.cell(3268, 2).value != "NET-04559" or detail.cell(START, 2).value != "NET-04560" or detail.cell(3318, 2).value != "NET-04620":
        raise SystemExit("追加不对")
    if detail.cell(3319, 2).value:
        raise SystemExit("多了一行")
    if pending.max_row != 228 or third.max_row != 500 or wb["并入别名"].max_row != 37 or params.max_row != 7888:
        raise SystemExit(f"params {params.max_row} third {third.max_row} pending {pending.max_row}")
    detail.auto_filter.ref = "A1:P3318"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    pending.auto_filter.ref = f"A1:F{pending.max_row}"
    third.auto_filter.ref = f"A1:H{third.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 11，系列级参数 0，三方 6，仍未找到 31，待核 2，并入别名 0。机框只写了各自的槽，线卡口和电源模块瓦数没有写成固定口或整机功耗。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 11, 0, 6, 31, 2, 0)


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
