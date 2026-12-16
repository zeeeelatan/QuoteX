"""追加这 50 条。已写入的捷希、金浪和 46578、4202vl-72、骇客 H3 不改。"""
from __future__ import annotations

import os
import subprocess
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
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
BATCH = "网络规格补采20261217-b66"
START = 3169
KN = "金浪/KingNet"
CAP = "凯普仕/Capshi"
KAXA = "凯莎/KAXA"
AC = "科地/Acorid"
KX = "科旭威尔/KXWELL"
KZ = "科中龙/KeZhongLong"
NT = "莱克斯/Netoray"
LB = "朗博网络/LangBoNet"
ZOL = "中关村在线"
FROZEN = list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46609))
GAPS = list(range(46555, 46572)) + [46578]
TARGET_IDS = [f"NET-{n:05d}" for n in (
    list(range(4389, 4406)) + list(range(4409, 4414)) + [4416] + list(range(4417, 4439))
    + [4439, 4440, 4448, 4449, 4450]
)]


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def page(product_id: str) -> str:
    return f"https://detail.zol.com.cn/{int(product_id) // 1000}/{product_id}/param.shtml"


def third(standard_id, model, brand, url, summary, basis, fields):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "三方",
        "url": url, "summary": summary, "basis": basis, "fields": fields,
        "level": "C", "channel": "三方", "method": "三方参数页/型号精确匹配",
        "note": "参数页标题就是这一款。", "confidence": "低", "source_kind": "三方",
        "source_name": ZOL, "site": ZOL,
    }


def miss(standard_id, model, brand, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "仍未找到",
        "url": url, "basis": basis, "fields": [],
    }


def kn(standard_id, model, product_id, summary, basis, fields):
    return third(standard_id, model, KN, page(product_id), summary, basis, fields)


def ac_miss(standard_id, model, basis):
    return miss(standard_id, model, AC, zol(f"科地 {model}"), basis)


ROWS = [
    kn("NET-04389", "KN-S10810", "195563",
       "1个广域网口，4个局域网口；传输速率10/100Mbps；最大功耗15瓦",
       "鑫金浪官网产品中心没有这一款。中关村参数页标题是金浪KN-S10810。广域网接口1个，局域网接口4个，传输速率10/100Mbps，电源功率最大15瓦。交流220伏没有写成功耗。没有抄 KN-S10810A。",
       [("接口", "端口", "1个广域网口，4个局域网口，传输速率10/100Mbps"), ("电源", "功耗", "最大15瓦")]),
    kn("NET-04390", "KN-S10810A", "292505",
       "1个广域网口，4个局域网口；传输速率10/100Mbps；最大功耗4瓦",
       "鑫金浪官网产品中心没有这一款。中关村参数页标题是金浪KN-S10810A。广域网接口1个，局域网接口4个，传输速率10/100Mbps，电源功率最大4瓦。没有抄 KN-S10810 的15瓦。",
       [("接口", "端口", "1个广域网口，4个局域网口，传输速率10/100Mbps"), ("电源", "功耗", "最大4瓦")]),
    kn("NET-04391", "KN-S1082", "68253",
       "2个百兆广域网口，4个百兆局域网口",
       "鑫金浪官网产品中心没有这一款。中关村参数页标题是金浪KN-S1082。广域网接口2个10/100M，局域网接口4个10/100M。内置电源没有瓦数。没有抄 KN-S1083R。",
       [("接口", "端口", "2个10/100M广域网口，4个10/100M局域网口")]),
    kn("NET-04392", "KN-S1083R", "91708",
       "3个广域网口，4个局域网口",
       "鑫金浪官网产品中心没有这一款。中关村参数页标题是金浪KN-S1083R。广域网接口3个，局域网接口4个，这两栏没有写速率。没有并进 KN-S1083R+，也没有把加号款的百兆抄过来。",
       [("接口", "端口", "3个广域网口，4个局域网口")]),
    kn("NET-04393", "KN-S1083R+", "90710",
       "3个百兆广域网口，4个百兆局域网口",
       "鑫金浪官网产品中心没有这一款。中关村参数页标题是金浪KN-S1083R+。广域网接口3个10/100M，局域网接口4个10/100M。没有并进不带加号的 KN-S1083R。",
       [("接口", "端口", "3个10/100M广域网口，4个10/100M局域网口")]),
    miss("NET-04394", "KN-WA710M", KN, page("195556"),
         "打开了标题是金浪KN-WA710M的参数页，端口、背板和功耗都没有数字。没有从型号猜口数。"),
    kn("NET-04395", "KN-WR710", "81339",
       "1个WAN口，4个LAN口",
       "鑫金浪官网产品中心没有这一款。中关村参数页标题是金浪KN-WR710。网络接口是1个WAN口，4个LAN口，没有写速率。没有抄 KN-WR710H 和 KN-WR710H+。",
       [("接口", "端口", "1个WAN口，4个LAN口")]),
    kn("NET-04396", "KN-WR710H", "196181",
       "1个WAN口，4个LAN口",
       "鑫金浪官网产品中心没有这一款。中关村参数页标题是金浪KN-WR710H。网络接口是1个WAN口、4个LAN口，没有写速率。没有并进 KN-WR710 和 KN-WR710H+。",
       [("接口", "端口", "1个WAN口、4个LAN口")]),
    kn("NET-04397", "KN-WR710H+", "195558",
       "1个WAN口，4个LAN口",
       "鑫金浪官网产品中心没有这一款。中关村参数页标题是金浪KN-WR710H+。网络接口是1个WAN口、4个LAN口，没有写速率。没有并进不带加号的 KN-WR710H。",
       [("接口", "端口", "1个WAN口、4个LAN口")]),
    kn("NET-04398", "KN-WR712", "202313",
       "1个WAN口，2个LAN口；最大功耗4瓦",
       "鑫金浪官网产品中心没有这一款。中关村参数页标题是金浪KN-WR712。网络接口是1个WAN口、2个LAN口，电源功率最大4瓦。没有抄 KN-WR720 的4个LAN口。",
       [("接口", "端口", "1个WAN口、2个LAN口"), ("电源", "功耗", "最大4瓦")]),
    kn("NET-04399", "KN-WR720", "83567",
       "1个WAN接口，4个LAN接口",
       "鑫金浪官网产品中心没有这一款。中关村参数页标题是金浪KN-WR720。网络接口是1个WAN接口、4个LAN接口。没有抄 KN-WR712 和 KN-WR810。",
       [("接口", "端口", "1个WAN接口、4个LAN接口")]),
    kn("NET-04400", "KN-WR810", "95914",
       "1个百兆WAN口，4个百兆LAN口",
       "鑫金浪官网产品中心没有这一款。中关村参数页标题是金浪KN-WR810。WAN口1个10/100M自适应RJ45，LAN口4个10/100M自适应RJ45。没有抄 KN-WR910+。",
       [("接口", "端口", "1个10/100M WAN口，4个10/100M LAN口")]),
    kn("NET-04401", "KN-WR910+", "195559",
       "1个WAN口，4个LAN口",
       "鑫金浪官网产品中心没有这一款。中关村参数页标题是金浪KN-WR910+。网络接口是1个WAN口、4个LAN口，没有写速率。没有抄 KN-WR810 的百兆，也没有抄 KN-WR912。",
       [("接口", "端口", "1个WAN口、4个LAN口")]),
    kn("NET-04402", "KN-WR912", "202318",
       "1个百兆WAN口，2个百兆LAN口；最大功耗3瓦",
       "鑫金浪官网产品中心没有这一款。中关村参数页标题是金浪KN-WR912。1个10/100Mbps WAN口，2个10/100Mbps LAN口，电源功率最大3瓦。DC 12伏500毫安是适配器。没有抄 KN-WR932。",
       [("接口", "端口", "1个10/100Mbps WAN口，2个10/100Mbps LAN口"), ("电源", "功耗", "最大3瓦")]),
    kn("NET-04403", "KN-WR931", "195560",
       "1个WAN口，4个LAN口",
       "鑫金浪官网产品中心没有这一款。中关村参数页标题是金浪KN-WR931。网络接口是1个WAN口、4个LAN口，没有写速率。没有抄 KN-WR932 的百兆。",
       [("接口", "端口", "1个WAN口、4个LAN口")]),
    kn("NET-04404", "KN-WR932", "195561",
       "1个百兆WAN口，4个百兆LAN口",
       "鑫金浪官网产品中心没有这一款。中关村参数页标题是金浪KN-WR932。1个10/100Mbps WAN口，4个10/100Mbps LAN口。DC 12伏500毫安是适配器。没有抄 KN-WR931。",
       [("接口", "端口", "1个10/100Mbps WAN口，4个10/100Mbps LAN口")]),
    kn("NET-04405", "X3(KN-S10-3024GS)", "196127",
       "交换容量48Gbps；最大功耗40瓦",
       "鑫金浪官网产品中心没有这一款。中关村参数页标题是金浪X3 KN-S10-3024GS。背板带宽48Gbps。电源功率一栏是暂无数据，电源电压一栏另写功耗最大40瓦。端口描述是暂无数据，没有从24猜口数，没有抄已经写入的 KN-S10-3024G、KN-S10-3024GM、KN-S10-3024GV。",
       [("性能", "交换容量", "48Gbps"), ("电源", "功耗", "最大40瓦")]),
    miss("NET-04409", "A1+", CAP, zol("凯普仕 A1+"),
         "中关村检索到的 A1+ 标题是安尼泰科行车记录仪，不是凯普仕。没有打开到凯普仕这一款的参数页。没有抄 XM150520405。"),
    miss("NET-04410", "XM150520405", CAP, zol("凯普仕 XM150520405"),
         "没有打开到标题正好是凯普仕 XM150520405 的参数页。没有从型号里的数字猜口数，也没有抄 A1+。"),
    miss("NET-04411", "XMSWR-M30", CAP, zol("凯普仕 XMSWR-M30"),
         "没有打开到标题正好是凯普仕 XMSWR-M30 的参数页。没有抄 NR100 和 W315。"),
    miss("NET-04412", "NR100", CAP, zol("凯普仕 NR100"),
         "没有打开到标题正好是凯普仕 NR100 的参数页。没有抄 W315。"),
    miss("NET-04413", "W315", CAP, zol("凯普仕 W315"),
         "没有打开到标题正好是凯普仕 W315 的参数页。没有抄 NR100。"),
    third("NET-04416", "KXS 205F", KAXA, page("1313138"),
          "背板带宽4.2GHz；功耗不超过5瓦",
          "中关村参数页标题是凯莎KXS 205F。背板带宽写的是4.2GHz，电源功率不超过5瓦。12到57伏是电压，没有写成功耗。端口描述是暂无数据，没有从型号猜口数。",
          [("性能", "交换容量", "4.2GHz"), ("电源", "功耗", "不超过5瓦")]),
    ac_miss("NET-04417", "LS5118P-450W", "科地官网文档和商店没有 LS5118P-450W。中关村没有标题正好是这一款的参数页。型号里的450W没有写成整机功耗，也没有抄带 WS 的和 GLS。"),
    ac_miss("NET-04418", "LS5118P-450W-WS", "科地官网文档和商店没有 LS5118P-450W-WS。中关村没有标题正好是这一款的参数页。没有并进不带 WS 的 LS5118P-450W。"),
    ac_miss("NET-04419", "LS5118P-250W-WS", "科地官网文档和商店没有 LS5118P-250W-WS。中关村没有标题正好是这一款的参数页。没有并进 450W-WS，也没有把250W写成整机功耗。"),
    ac_miss("NET-04420", "LS5126P-450W", "科地官网文档和商店没有 LS5126P-450W。中关村没有标题正好是这一款的参数页。没有抄 GLS5126P-450W，也没有把450W写成整机功耗。"),
    ac_miss("NET-04421", "LS5208P-V2", "科地官网文档和商店没有 LS5208P-V2。中关村没有标题正好是这一款的参数页。没有从不带 V2 的型号抄口数。"),
    ac_miss("NET-04422", "S3008G-2Fx", "科地官网文档和商店没有 S3008G-2Fx。中关村没有标题正好是这一款的参数页。没有抄 S3024G-2FX，也没有从8猜口数。"),
    ac_miss("NET-04423", "S3024G-2FX", "科地官网文档和商店没有 S3024G-2FX。中关村没有标题正好是这一款的参数页。没有抄 S3008G-2Fx，也没有从24猜口数。"),
    ac_miss("NET-04424", "S3026", "科地官网文档和商店没有 S3026。中关村没有标题正好是这一款的参数页。没有从26猜口数。"),
    ac_miss("NET-04425", "LS5118P-250W", "科地官网文档和商店没有 LS5118P-250W。中关村没有标题正好是这一款的参数页。没有并进带 WS 的，也没有抄 450W，250W没有写成整机功耗。"),
    ac_miss("NET-04426", "GLS5010PF-4P", "科地官网文档和商店没有 GLS5010PF-4P。中关村没有标题正好是这一款的参数页。没有抄 LS 系列。"),
    ac_miss("NET-04427", "GLS5108P-at", "科地官网文档和商店没有 GLS5108P-at。中关村没有标题正好是这一款的参数页。没有抄 LS5108P。"),
    ac_miss("NET-04428", "GLS5118P-250W", "科地官网文档和商店没有 GLS5118P-250W。中关村没有标题正好是这一款的参数页。没有抄 LS5118P-250W，250W没有写成整机功耗。"),
    ac_miss("NET-04429", "GLS5118P-450W", "科地官网文档和商店没有 GLS5118P-450W。中关村没有标题正好是这一款的参数页。没有抄 250W 那一款，450W没有写成整机功耗。"),
    ac_miss("NET-04430", "GLS5126P-250W", "科地官网文档和商店没有 GLS5126P-250W。中关村没有标题正好是这一款的参数页。没有抄 GLS5126P-450W。"),
    ac_miss("NET-04431", "GLS5126P-450W", "科地官网文档和商店没有 GLS5126P-450W。中关村没有标题正好是这一款的参数页。没有抄 LS5126P-450W，450W没有写成整机功耗。"),
    ac_miss("NET-04432", "LS5008PF-V2", "科地官网文档和商店没有 LS5008PF-V2。中关村没有标题正好是这一款的参数页。没有抄 LS5008P-V2、LS5008P-WS 和 LS5108P。"),
    ac_miss("NET-04433", "LS5008P-V2", "科地官网文档和商店没有 LS5008P-V2。中关村没有标题正好是这一款的参数页。没有抄 LS5008PF-V2 和 LS5008P-WS。"),
    ac_miss("NET-04434", "LS5008P-WS", "科地官网文档和商店没有 LS5008P-WS。中关村没有标题正好是这一款的参数页。没有并进不带 WS 的 LS5008P-V2。"),
    ac_miss("NET-04435", "LS5108P", "科地官网文档和商店没有 LS5108P。中关村没有标题正好是这一款的参数页。没有抄 LS5008P-V2 和 GLS5108P-at。"),
    ac_miss("NET-04436", "GLS3518F-16PSE-48V", "科地官网文档和商店没有 GLS3518F-16PSE-48V。中关村没有标题正好是这一款的参数页。48V没有写成整机功耗，也没有抄 GLS3526F。"),
    ac_miss("NET-04437", "GLS3526F-24PSE-48V", "科地官网文档和商店没有 GLS3526F-24PSE-48V。中关村没有标题正好是这一款的参数页。没有抄 GLS3518F，48V没有写成整机功耗。"),
    ac_miss("NET-04438", "GLS5004P", "科地官网文档和商店没有 GLS5004P。中关村没有标题正好是这一款的参数页。没有从4猜口数。"),
    miss("NET-04439", "KTX-DV6", KX, "https://kxwell.com/aboutdev/1251.html",
         "官网标题是三脚架（含脚轮）KTX-DV6，这边打开正文失败。没有改用别的站点的高度，也没有写成交换机口数。"),
    miss("NET-04440", "WA401", KZ, zol("科中龙 WA401"),
         "没有打开到标题正好是科中龙 WA401 的参数页。没有从型号猜口数。"),
    third("NET-04448", "Netoray SMB-200", NT, page("300424"),
          "广域网接口1到5个，局域网接口5到1个；传输速率千兆；功耗75瓦",
          "中关村参数页标题是莱克斯Netoray SMB-200。广域网接口1到5个，局域网接口5到1个，传输速率10/100/1000Mbps，电源功率75瓦。没有把这个范围收成单一口数。",
          [("接口", "端口", "广域网接口1到5个，局域网接口5到1个"),
           ("性能", "传输速率", "10/100/1000Mbps"), ("电源", "功耗", "75瓦")]),
    third("NET-04449", "CS2620-24TA", LB, page("377088"),
          "24个千兆电口",
          "中关村参数页标题是朗博网络CS2620-24TA。端口描述是24个10/100/1000M电口。背板和电源功率是暂无数据，交流100到240伏没有写成功耗。没有抄 CS2620-26SA 的复用光口。",
          [("接口", "端口", "24个10/100/1000M电口")]),
    third("NET-04450", "CS2620-26SA", LB, page("377087"),
          "24个千兆电口，2个千兆复用SFP光口",
          "中关村参数页标题是朗博网络CS2620-26SA。端口描述是24个10/100/1000M电口，2个千兆复用SFP光口，复用口没有另算成固定口。没有抄 CS2620-24TA，也没有从26猜成26个固定口。",
          [("接口", "端口", "24个10/100/1000M电口，2个千兆复用SFP光口")]),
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
    if counts != {"三方": 20, "仍未找到": 30}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 28:
        raise RuntimeError(sum(len(row["fields"]) for row in ROWS))
    if any(count >= 30 for count in urls.values()):
        raise RuntimeError(urls)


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


def apply(db: Session) -> None:
    check_lists()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46608:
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
    if held.model != "ProCurve Switch 4202vl-72(J8772B)" or held.spec_product_id or held.spec_summary:
        raise RuntimeError("NET-04268")
    skipped = one(db, "NET-04342")
    if skipped.model != "骇客H3" or skipped.spec_product_id != 42020:
        raise RuntimeError("NET-04342")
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
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=item.manufacturer, series=item.series, model=item.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["site"], page_url=row["url"], collect_date="2026-12-17",
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"],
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
        item.evidence_file = None
        item.spec_summary = row["summary"]
        item.switching_cap_gbps = None
        item.downlink_ports = None
        item.uplink_ports = None
    db.flush()
    written = [row["standard_id"] for row in ROWS if row["fields"]]
    if len(new_ids) != 20 or new_ids[0] <= 46608 or new_ids != list(range(new_ids[0], new_ids[0] + 20)):
        raise RuntimeError(new_ids)
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != row["model"] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9]:
            raise RuntimeError(row["standard_id"])
        if item.rack_units != old[10] or item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if not item.spec_product_id or item.spec_product_id <= 46608:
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


def update_excel() -> None:
    check_lists()
    wb = load_workbook(EXCEL)
    detail, params, pending, third = wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"]
    if detail.cell(3168, 2).value != "NET-04388" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if detail.cell(3075, 2).value != "NET-04268" or detail.cell(3075, 5).value != "待核":
        raise SystemExit("待核行")
    if pending.max_row != 226 or third.max_row != 473 or wb["并入别名"].max_row != 37 or params.max_row != 7797:
        raise SystemExit("附表边界不对")
    existing = {detail.cell(row, 2).value for row in range(2, START)}
    third_ids = {third.cell(row, 2).value for row in range(2, third.max_row + 1)}
    held = [detail.cell(3075, col).value for col in range(1, 17)]
    for row in ROWS:
        if row["standard_id"] in existing or row["standard_id"] in third_ids:
            raise SystemExit(row["standard_id"])
    for offset, row in enumerate(ROWS):
        written = bool(row["fields"])
        values = [
            "网络", row["standard_id"], row["brand"], row["model"], row["disposition"], row["model"], None,
            row["url"], None, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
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
            third_row = third.max_row + 1
            for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], ZOL, row["url"], "低", row["basis"]], 1):
                _put(third, third_row, col, value)
    if [detail.cell(3075, col).value for col in range(1, 17)] != held:
        raise SystemExit("待核行被改")
    if detail.cell(3168, 2).value != "NET-04388" or detail.cell(START, 2).value != "NET-04389" or detail.cell(3218, 2).value != "NET-04450":
        raise SystemExit("追加不对")
    if detail.cell(3219, 2).value:
        raise SystemExit("多了一行")
    if pending.max_row != 226 or third.max_row != 493 or wb["并入别名"].max_row != 37 or params.max_row != 7825:
        raise SystemExit(f"params {params.max_row} third {third.max_row}")
    detail.auto_filter.ref = "A1:P3218"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 0，系列级参数 0，三方 20，仍未找到 30，待核 0，并入别名 0。口数只取各页自己的接口栏，型号里的瓦数没有写成功耗。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 0, 0, 20, 30, 0, 0)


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
