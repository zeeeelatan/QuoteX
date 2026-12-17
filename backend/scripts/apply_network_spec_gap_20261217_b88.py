"""追加这 50 条。已写入的规格、四个空号和待核行不改。"""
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
BATCH = "网络规格补采20261217-b88"
START = 4269
TREND = "趋势科技/TREND"
NEC = "日本电气/NEC"
HONOR = "荣耀/HONOR"
RUIJIE = "锐捷/RuiJie"
ZOL = "中关村在线"
FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46944))
)
GAPS = list(range(46555, 46572)) + [46578, 46822, 46839, 46893]
P_R3 = "https://www.honor.com/cn/shop/help/category-132.html"
P_R4 = "https://www.honor.com/cn/routers/honor-router-4/"
P_X3P = "https://www.honor.com/cn/shop/help/category-134.html"
P_X3P_PAGE = "https://www.honor.com/cn/routers/honor-router-x3-pro/"
P_110 = "https://www.ruijie.com.cn/cp/wx-cjna/ap110a/"
P_120 = "https://www.ruijie.com.cn/cp/wx-cjna/ap120a/"
P_180 = "https://www.ruijie.com.cn/cp/wx-qmxap/ap180/"
P_320 = "https://www.ruijie.com.cn/cp/wx-fzhxwxjrd/320i/"
PDFS = {}
HELD = (
    "NET-04268", "NET-04610", "NET-04614", "NET-04649", "NET-04654", "NET-04655",
    "NET-04829", "NET-04844", "NET-04946", "NET-04963", "NET-05192", "NET-05197",
    "NET-05293", "NET-05317", "NET-05343", "NET-05344", "NET-05354", "NET-05466",
    "NET-05474", "NET-05547", "NET-05659", "NET-05734", "NET-05792", "NET-05824",
    "NET-05859", "NET-05958", "NET-05974",
)
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def exact(standard_id, model, brand, url, summary, basis, fields, source):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "完全匹配",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": None,
        "level": "A", "channel": "官网", "method": "官网文档/型号精确匹配",
        "note": "只抄这一款自己的那一页。", "confidence": "高",
        "source_kind": "官网", "source_name": source, "site": source,
    }


def miss(standard_id, model, url, basis, brand):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "仍未找到",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def review(standard_id, model, brand, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "待核",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def gone(standard_id, model, basis, brand):
    return miss(standard_id, model, zol(model), basis, brand)


def ap(port, rate, power):
    return [("接口", "端口", port), ("无线", "无线速率", rate), ("电源", "设备功耗", power)]


ROWS = [
    gone("NET-05990", "WP602", "没有标题正好是 WP602 的端口列。TV-IP602WN 不是这一款。没有抄 WP601(黑色)、WP601(蓝色) 或 WP601(绿色)。" + MISS, TREND),
    gone("NET-05991", "NEAX2400 IPX", "没有标题正好是 NEAX2400 IPX 的固定端口列。配置容量不是固定口，没有从2400猜口数，也没有抄 SV8500。" + MISS, NEC),
    gone("NET-05993", "Wi-Fi穿墙宝", "没有标题正好是 Wi-Fi穿墙宝 的端口列。没有抄分布式路由、立方或猎人游戏路由。" + MISS, HONOR),
    gone("NET-05994", "分布式路由", "没有标题正好是 分布式路由 的端口列。没有抄 Wi-Fi穿墙宝。" + MISS, HONOR),
    gone("NET-05995", "立方", "没有标题正好是 立方 的端口列。没有抄猎人游戏路由。" + MISS, HONOR),
    gone("NET-05996", "猎人游戏路由", "没有标题正好是 猎人游戏路由 的端口列。没有抄立方。" + MISS, HONOR),
    gone("NET-05997", "路由(标准版)", "没有标题正好是 路由(标准版) 的端口列。标准版没有去掉，没有并进 路由(尊享版)。" + MISS, HONOR),
    gone("NET-05998", "路由(尊享版)", "没有标题正好是 路由(尊享版) 的端口列。尊享版没有去掉，没有并进 路由(标准版)。" + MISS, HONOR),
    gone("NET-05999", "路由2", "没有标题正好是 路由2 的端口列。论坛帖不是规格页。没有并进 路由2S。" + MISS, HONOR),
    gone("NET-06000", "路由2S", "没有标题正好是 路由2S 的端口列。S没有去掉，没有并进 路由2。" + MISS, HONOR),
    exact("NET-06001", "路由3", HONOR, P_R3,
          "4个10/100/1000M以太网口",
          "荣耀帮助中心标题是荣耀路由3。Internet接口写提供4个10/100/1000M自适应速率的以太网接口。没有抄路由2或路由4。",
          [("接口", "端口", "4个10/100/1000M以太网口")], "荣耀"),
    review("NET-06002", "路由4", HONOR, P_R4,
           "荣耀官网产品页标题是荣耀路由4。页首写3000Mbps，备注写双频并发理论无线速率2976Mbps，其中5GHz 2402Mbps、2.4GHz 574Mbps。两个速率对不上。整条待核。页面只写全千兆网口，没有写出个数，没有留下。没有抄路由3或路由4 Pro。"),
    gone("NET-06003", "路由4 Pro", "没有标题正好是 路由4 Pro 的端口列。Pro没有去掉。论坛帖不是规格页，没有抄路由4。" + MISS, HONOR),
    gone("NET-06004", "路由CD16", "没有标题正好是 路由CD16 的端口列。没有从16猜口数，也没有抄路由CD18。" + MISS, HONOR),
    gone("NET-06005", "路由CD18", "没有标题正好是 路由CD18 的端口列。没有从18猜口数，也没有抄路由CD16或路由CD28。" + MISS, HONOR),
    gone("NET-06006", "路由CD28", "没有标题正好是 路由CD28 的端口列。没有从28猜口数，也没有抄路由CD18。" + MISS, HONOR),
    gone("NET-06007", "路由Pro", "没有标题正好是 路由Pro 的端口列。Pro没有去掉，没有并进路由Pro 2或路由Pro游戏版。" + MISS, HONOR),
    gone("NET-06008", "路由Pro 2", "没有标题正好是 路由Pro 2 的端口列。论坛帖不是规格页。没有并进路由Pro。" + MISS, HONOR),
    gone("NET-06009", "路由Pro游戏版", "没有标题正好是 路由Pro游戏版 的端口列。游戏版没有去掉，没有并进路由Pro。" + MISS, HONOR),
    gone("NET-06010", "路由X1标准版", "没有标题正好是 路由X1标准版 的端口列。标准版没有去掉，没有并进路由X1增强版。" + MISS, HONOR),
    gone("NET-06011", "路由X1增强版", "没有标题正好是 路由X1增强版 的端口列。增强版没有去掉，没有并进路由X1标准版。" + MISS, HONOR),
    gone("NET-06012", "路由X2", "没有标题正好是 路由X2 的端口列。没有并进路由X2增强版。" + MISS, HONOR),
    gone("NET-06013", "路由X2增强版", "没有标题正好是 路由X2增强版 的端口列。增强版没有去掉，没有并进路由X2。" + MISS, HONOR),
    gone("NET-06014", "路由X3", "没有标题正好是 路由X3 的端口列。没有并进路由X3 Pro，也没有抄路由X3 Pro的4个口。" + MISS, HONOR),
    exact("NET-06015", "路由X3 Pro", HONOR, P_X3P,
          "4个10/100/1000M以太网口；2.4GHz 300Mbps，5GHz 867Mbps",
          "荣耀帮助中心标题是荣耀路由X3 Pro，Internet接口和以太网口都写提供4个10/100/1000M自适应以太网接口。产品页 https://www.honor.com/cn/routers/honor-router-x3-pro/ 写2.4GHz 300Mbps、5GHz 867Mbps，相加是1167Mbps，没有写成网口。两页口数没有对不上的数字。没有并进路由X3。",
          [("接口", "端口", "4个10/100/1000M以太网口"), ("无线", "无线速率", "2.4GHz 300Mbps，5GHz 867Mbps")], "荣耀"),
    gone("NET-06019", "RG-S2900-24", "没有标题正好是 RG-S2900-24 的端口列。RG-S2900-L系列彩页里的型号带GT4SFP后缀，不是这一款。没有从24猜口数，也没有抄 RG-S2900-8。" + MISS, RUIJIE),
    gone("NET-06020", "RG-S2900-8", "没有标题正好是 RG-S2900-8 的端口列。没有从8猜口数，也没有抄 RG-S2900-24 或 TEG-S8。" + MISS, RUIJIE),
    exact("NET-06021", "RG-AP110-A", RUIJIE, P_110,
          "1个10/100M上联口，1个10/100M下联口；无线300Mbps；设备功耗5W",
          "锐捷产品页规格栏标题是 RG-AP110-A。固化业务接口是1个10/100Base-T上联和1个10/100Base-T下联，按页面写成10/100M。无线整机300Mbps，和0.3Gbps一致，没有写成网口。整机最大功耗5W。同页其他型号的口数没有抄。没有并进 RG-AP110-L。机架高度仍空。",
          ap("1个10/100M上联口，1个10/100M下联口", "300Mbps", "5W"), "锐捷"),
    gone("NET-06022", "RG-AP110-L", "没有标题正好是 RG-AP110-L 的端口列。没有并进 RG-AP110-A，也没有抄它的2个10/100M口。" + MISS, RUIJIE),
    gone("NET-06023", "RG-AP120(H)", "没有标题正好是 RG-AP120(H) 的端口列。括号没有去掉，没有抄 RG-AP120-A。" + MISS, RUIJIE),
    exact("NET-06024", "RG-AP120-A", RUIJIE, P_120,
          "1个10/100M上联口，1个电话接口卡线槽，4个10/100M下联口；2.4GHz 300Mbps，5GHz 433Mbps；设备功耗7W",
          "锐捷产品页规格栏标题是 RG-AP120-A。上联是1个10/100Base-T和1个电话接口卡线槽，下联是4个10/100Base-T，其中第4个兼容电话口。按页面写成10/100M。无线2.4GHz 300Mbps、5GHz 433Mbps，相加是733Mbps，没有写成网口。整机最大功耗7W。电话卡线槽没有写成固定电口。没有抄 RG-AP120-S、RG-AP120-W 或 RG-AP120(H)。机架高度仍空。",
          ap("1个10/100M上联口，1个电话接口卡线槽，4个10/100M下联口", "2.4GHz 300Mbps，5GHz 433Mbps", "7W"), "锐捷"),
    gone("NET-06025", "RG-AP120-S", "没有标题正好是 RG-AP120-S 的端口列。没有抄 RG-AP120-A。" + MISS, RUIJIE),
    gone("NET-06026", "RG-AP120-W", "没有标题正好是 RG-AP120-W 的端口列。没有抄 RG-AP120-A 或 RG-AP120-S。" + MISS, RUIJIE),
    miss("NET-06027", "RG-AP130(L)", "https://www.ruijie.com.cn/cp/wx-qmxap/ap130w2/", "产品页把 RG-AP130(L) 和 RG-AP130(W2) 放在同一张对比表里，不能当依据。没有抄 RG-AP130(W2)。" + MISS, RUIJIE),
    gone("NET-06028", "RG-AP130(W)", "没有标题正好是 RG-AP130(W) 的端口列。没有抄 RG-AP130(L) 或 RG-AP130(W2)。" + MISS, RUIJIE),
    miss("NET-06029", "RG-AP130(W2)", "https://www.ruijie.com.cn/cp/wx-qmxap/ap130w2/", "产品页把 RG-AP130(W2) 和 RG-AP130(L) 放在同一张对比表里，不能当依据。没有抄到这一条。" + MISS, RUIJIE),
    gone("NET-06030", "RG-AP130(W2) V2", "没有标题正好是 RG-AP130(W2) V2 的端口列。V2没有去掉，没有并进不带 V2 的 RG-AP130(W2)。" + MISS, RUIJIE),
    gone("NET-06031", "RG-AP130(W2O)-G", "没有标题正好是 RG-AP130(W2O)-G 的端口列。W2O和G没有去掉，没有并进 RG-AP130(W2)。" + MISS, RUIJIE),
    gone("NET-06032", "RG-AP130-S", "没有标题正好是 RG-AP130-S 的端口列。没有抄 RG-AP130(W2)。" + MISS, RUIJIE),
    exact("NET-06033", "RG-AP180", RUIJIE, P_180,
          "1个10/100/1000M上联口，4个10/100/1000M下联口，1个Micro USB console口；2.4GHz 575Mbps，5GHz 1.2Gbps；设备功耗10W",
          "锐捷产品页规格栏标题是 RG-AP180。固化业务接口是1个10/100/1000Base-T上联和4个10/100/1000Base-T下联，另有1个Micro USB console口。无线2.4GHz 575Mbps、5GHz 1.2Gbps，相加是1.775Gbps，没有写成网口。整机最大功耗10W。12V/1A是输入，没有当成整机功耗。同页 RG-AP180C、RG-AP180-S 的口数没有抄。没有并进 RG-AP180-A。机架高度仍空。",
          ap("1个10/100/1000M上联口，4个10/100/1000M下联口，1个Micro USB console口", "2.4GHz 575Mbps，5GHz 1.2Gbps", "10W"), "锐捷"),
    gone("NET-06034", "RG-AP180-A", "没有标题正好是 RG-AP180-A 的端口列。没有并进 RG-AP180，也没有抄它的5个千兆口。" + MISS, RUIJIE),
    gone("NET-06035", "RG-AP210-A", "没有标题正好是 RG-AP210-A 的端口列。没有抄 RG-AP110-A。" + MISS, RUIJIE),
    gone("NET-06036", "RG-AP220-E", "没有标题正好是 RG-AP220-E 的端口列。没有抄 RG-AP220-E(M)。" + MISS, RUIJIE),
    miss("NET-06037", "RG-AP220-E(M)", "https://www.ruijie.com.cn/cp/wx-zfap/ap220emv2/", "打开的产品页标题是 AP220-E(M) V2.0X，不是 RG-AP220-E(M)。没有把 V2 的口数抄过来，也没有抄 RG-AP220-E。" + MISS, RUIJIE),
    gone("NET-06038", "RG-AP220-I", "没有标题正好是 RG-AP220-I 的端口列。安装指导不是这一款单独的端口表。没有抄 RG-AP220-E。" + MISS, RUIJIE),
    gone("NET-06039", "RG-AP220-SE", "没有标题正好是 RG-AP220-SE 的端口列。没有抄 RG-AP220-E 或 RG-AP220-I。" + MISS, RUIJIE),
    exact("NET-06040", "RG-AP320-I", RUIJIE, P_320,
          "1个10/100/1000M上联口，1个console口；单射频300Mbps，整机600Mbps；设备功耗小于11W",
          "锐捷产品页规格栏标题是 RG-AP320-I。业务端口是1个10/100/1000Base-T上联口，管理端口是1个console口。单射频最大300Mbps，整机最大600Mbps，没有写成网口。整机功率小于11W。DC 48V是本地供电，20dBm是发射功率，都没有当成整机功耗。毫米不是机箱高度。没有并进 RG-AP320-P。机架高度仍空。",
          ap("1个10/100/1000M上联口，1个console口", "单射频300Mbps，整机600Mbps", "小于11W"), "锐捷"),
    gone("NET-06041", "RG-AP320-P", "没有标题正好是 RG-AP320-P 的端口列。没有并进 RG-AP320-I，也没有抄它的1个千兆上联口。" + MISS, RUIJIE),
    gone("NET-06042", "RG-AP3220", "没有标题正好是 RG-AP3220 的端口列。没有从3220猜口数，也没有抄 RG-AP320-I。" + MISS, RUIJIE),
    miss("NET-06043", "RG-AP520(BT)", "https://yx.ruijie.com.cn/yx/kw/wx/preview/1497", "彩页目录点了 RG-AP520(BT)，正文没有打开。BT没有去掉，没有从520猜口数。" + MISS, RUIJIE),
]
def check_lists() -> None:
    counts: dict[str, int] = {}
    seen, urls = [], {}
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        seen.append(row["standard_id"])
        urls[row["url"]] = urls.get(row["url"], 0) + 1
        blob = row["basis"] + row.get("summary", "") + " ".join(value for _, _, value in row["fields"])
        if "电源功率没有写" in blob:
            raise RuntimeError(row["standard_id"])
    if len(ROWS) != 50 or len(seen) != len(set(seen)):
        raise RuntimeError(len(ROWS))
    if counts != {"完全匹配": 6, "仍未找到": 43, "待核": 1}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 15:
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
            request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(request, timeout=60) as response, target.open("wb") as handle:
                shutil.copyfileobj(response, handle)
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46943:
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
    for standard_id in HELD:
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
    db.flush()
    written = {row["standard_id"] for row in ROWS if row["fields"]}
    if len(new_ids) != 6 or new_ids[0] <= 46943 or new_ids != list(range(new_ids[0], new_ids[0] + 6)):
        raise RuntimeError(new_ids)
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9]:
            raise RuntimeError(row["standard_id"])
        if item.rack_units != old[10] or item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if not item.spec_product_id or item.spec_product_id <= 46943:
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
    if detail.cell(4268, 2).value != "NET-05989" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if detail.cell(3075, 2).value != "NET-04268" or detail.cell(3075, 5).value != "待核":
        raise SystemExit("待核行")
    if detail.cell(4081, 2).value != "NET-05734" or detail.cell(4081, 5).value != "待核":
        raise SystemExit("待核行")
    if detail.cell(4169, 2).value != "NET-05824" or detail.cell(4169, 5).value != "待核":
        raise SystemExit("待核行")
    if detail.cell(4183, 2).value != "NET-05859" or detail.cell(4183, 5).value != "待核":
        raise SystemExit("待核行")
    if detail.cell(4249, 2).value != "NET-05958" or detail.cell(4249, 5).value != "待核":
        raise SystemExit("待核行")
    if detail.cell(4254, 2).value != "NET-05974" or detail.cell(4254, 5).value != "待核":
        raise SystemExit("待核行")
    if pending.cell(252, 2).value != "NET-05974" or pending.max_row != 252 or third_sheet.max_row != 561 or alias.max_row != 40 or params.max_row != 8441:
        raise SystemExit(f"附表边界不对 {pending.max_row} {third_sheet.max_row} {alias.max_row} {params.max_row}")
    existing = {detail.cell(row, 2).value for row in range(2, START)}
    held = [detail.cell(3075, col).value for col in range(1, 17)]
    held_wdr = [detail.cell(4081, col).value for col in range(1, 17)]
    held_9210 = [detail.cell(4169, col).value for col in range(1, 17)]
    held_3010 = [detail.cell(4183, col).value for col in range(1, 17)]
    held_800 = [detail.cell(4249, col).value for col in range(1, 17)]
    held_2620 = [detail.cell(4254, col).value for col in range(1, 17)]
    for offset, row in enumerate(ROWS):
        if row["standard_id"] in existing:
            raise SystemExit(row["standard_id"])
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
                third_row = third_sheet.max_row + 1
                for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], ZOL, row["url"], "低", row["basis"]], 1):
                    _put(third_sheet, third_row, col, value)
        if row["disposition"] == "待核":
            pending_row = pending.max_row + 1
            for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending, pending_row, col, value)
    if [detail.cell(3075, col).value for col in range(1, 17)] != held:
        raise SystemExit("待核行被改")
    if [detail.cell(4081, col).value for col in range(1, 17)] != held_wdr:
        raise SystemExit("待核行被改")
    if [detail.cell(4169, col).value for col in range(1, 17)] != held_9210:
        raise SystemExit("待核行被改")
    if [detail.cell(4183, col).value for col in range(1, 17)] != held_3010:
        raise SystemExit("待核行被改")
    if [detail.cell(4249, col).value for col in range(1, 17)] != held_800:
        raise SystemExit("待核行被改")
    if [detail.cell(4254, col).value for col in range(1, 17)] != held_2620:
        raise SystemExit("待核行被改")
    if detail.cell(4268, 2).value != "NET-05989" or detail.cell(START, 2).value != "NET-05990" or detail.cell(4318, 2).value != "NET-06043":
        raise SystemExit("追加不对")
    if detail.cell(4319, 2).value or pending.max_row != 253 or pending.cell(252, 2).value != "NET-05974" or pending.cell(253, 2).value != "NET-06002" or third_sheet.max_row != 561 or alias.max_row != 40 or params.max_row != 8456:
        raise SystemExit(f"params {params.max_row} pending {pending.max_row} {pending.cell(pending.max_row, 2).value} third {third_sheet.max_row}")
    detail.auto_filter.ref = "A1:P4318"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    pending.auto_filter.ref = f"A1:F{pending.max_row}"
    third_sheet.auto_filter.ref = f"A1:H{third_sheet.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 6，系列级参数 0，三方 0，仍未找到 43，待核 1，并入别名 0。口数按各自标题写入。荣耀路由4同一页 3000Mbps 和 2976Mbps 对不上，没有写入。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 6, 0, 0, 43, 1, 0)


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
