"""追加迈普这 50 条。已写入的规格、46578 和待核行不改。"""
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
BATCH = "网络规格补采20261217-b74"
START = 3569
MP = "迈普/MAIPU"
FROZEN = list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46756))
GAPS = list(range(46555, 46572)) + [46578]
TARGET_IDS = [
    "NET-04918", "NET-04920", "NET-04921",
    *[f"NET-{n:05d}" for n in range(4922, 4941)],
    *[f"NET-{n:05d}" for n in range(4942, 4954)],
    *[f"NET-{n:05d}" for n in range(4956, 4965)],
    *[f"NET-{n:05d}" for n in range(4967, 4971)],
    *[f"NET-{n:05d}" for n in range(4973, 4976)],
]
P2900 = "https://www.maipu.com/Goods/Details/345"
P3900 = "https://www.maipu.com/upfiles/tinymce/files/20250917/a8268cd716874a8e849baf10ffaa7557.pdf"
P7500 = "https://www.maipu.com/Goods/Details/90"
P115 = "https://www.maipu.com/Goods/Details/104"
P5810 = "https://www.maipu.com/Goods/Details/1037"
P5830 = "https://www.maipu.com/upfiles/tinymce/files/20251230/c0833906a74f43dda3f783eea75249bf.pdf"
P6600 = "https://www.maipu.com/Goods/Details/1064"
PDFS = {
    "mp3900": ("网络-迈普/maipu-mp3900x-series.pdf", P3900),
    "nss5830": ("网络-迈普/maipu-nss5830-series.pdf", P5830),
}


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def exact(standard_id, model, url, summary, basis, fields, pdf=None):
    return {
        "standard_id": standard_id, "model": model, "brand": MP, "disposition": "完全匹配",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": pdf,
        "level": "A", "channel": "官网", "method": "官网文档/型号精确匹配",
        "note": "只抄这一款自己的那一列。", "confidence": "高",
        "source_kind": "官网", "source_name": "迈普", "site": "迈普",
    }


def miss(standard_id, model, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": MP, "disposition": "仍未找到",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def review(standard_id, model, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": MP, "disposition": "待核",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def ports(text):
    return [("接口", "端口", text)]


ROWS = [
    miss("NET-04918", "MP2900X-14-AC", P2900,
         "产品页的列是 MP2900X-14D-AC，不是不带 D 的 MP2900X-14-AC。没有并进去，也没有抄已经有规格的 14D 的4个Combo加24个千兆LAN。"),
    miss("NET-04920", "MP2900X-24-AC", P2900,
         "产品页的列是 MP2900X-24D-AC，不是不带 D 的 MP2900X-24-AC。没有并进去，也没有抄 24D 的48个千兆LAN。"),
    exact("NET-04921", "MP2900X-24D-AC", P2900, "2个千兆Combo WAN，2个千兆电WAN，48个千兆LAN；不大于65瓦；高度1U",
          "订货行的标题是 MP2900X-24D-AC，规格表列是 MP2900X-24D-AC(D1)。WAN 是2个千兆Combo加2个千兆电口，LAN 是48个千兆电口。4个RM2B是扩展槽，没有写成固定口。功耗不大于65瓦。尺寸写了1U。没有抄不带 D 的 MP2900X-24-AC，也没有抄 MP2900X-14D-AC。",
          ports("2个千兆Combo WAN口，2个千兆电WAN口，48个千兆LAN口，1个RJ45 Console，1个USB") + [("电源", "设备功耗", "不大于65瓦"), ("结构", "高度", "1U")]),
    miss("NET-04922", "MP3000X", zol("迈普 MP3000X"),
         "迈普官网和中关村都没有标题正好是 MP3000X 的端口列。没有抄 MP3900X。"),
    miss("NET-04923", "MP3640B", zol("迈普 MP3640B"),
         "迈普官网和中关村都没有标题正好是 MP3640B 的端口页。没有从型号数字猜口数，也没有抄 MP3680。"),
    miss("NET-04924", "MP3680", zol("迈普 MP3680"),
         "迈普官网和中关村都没有标题正好是 MP3680 的端口页。没有抄 MP3640B 或 MP3700。"),
    miss("NET-04925", "MP3700", zol("迈普 MP3700"),
         "迈普官网和中关村都没有标题正好是 MP3700 的端口页。没有抄 MP3740。"),
    miss("NET-04926", "MP3740", "https://detail.zol.com.cn/166/165023/param.shtml",
         "中关村参数页标题是 MAIPU MP3740。广域网接口和局域网接口都是暂无数据，没有从型号猜口数。传输速率栏没有当成口数。"),
    miss("NET-04927", "MP3780", "https://detail.zol.com.cn/166/165027/param.shtml",
         "中关村参数页标题是 MAIPU MP3780。广域网接口和局域网接口都是暂无数据。没有抄 MP3740。"),
    miss("NET-04928", "MP3800", zol("迈普 MP3800"),
         "迈普官网和中关村都没有标题正好是 MP3800 的端口页。没有抄 MP3840。"),
    miss("NET-04929", "MP3840", zol("迈普 MP3840"),
         "迈普官网和中关村都没有标题正好是 MP3840 的端口页。没有抄 MP3800。"),
    miss("NET-04930", "MP3900", P3900,
         "这份数据表是 MP3900X，列出的是 MP3900X-06 和 MP3900X-08。没有把它们的槽位写到不带 X 的 MP3900 上。"),
    miss("NET-04931", "MP3900X", P3900,
         "系列页列出 MP3900X-06 和 MP3900X-08，口和槽不一样。没有把某一款写成不带后缀的 MP3900X，也没有抄同页点到的 MP7300X、MP7500X。"),
    exact("NET-04932", "MP3900X-08", P3900, "1个业务引擎槽，6个RM2B槽，2个RM3E槽，2个电源槽，1个风扇槽；高度2U",
          "概述这一句的标题是 MP3900X-08，写1个SPU槽、6个RM2B、2个RM3E、2个电源槽、1个风扇槽，尺寸写了2U。不同SPU的广域网口和功耗对不上，没有写成固定口或整机功耗。没有抄 MP3900X-06。",
          [("结构", "槽位", "1个业务引擎槽，6个RM2B槽，2个RM3E槽，2个电源槽，1个风扇槽"), ("结构", "高度", "2U")], pdf="mp3900"),
    miss("NET-04933", "MP5008B", zol("迈普 MP5008B"),
         "迈普官网和中关村都没有标题正好是 MP5008B 的端口页。没有从8猜口数。"),
    miss("NET-04934", "MP5108ARG", zol("迈普 MP5108ARG"),
         "迈普官网和中关村都没有标题正好是 MP5108ARG 的端口页。没有抄 MP5008B。"),
    miss("NET-04935", "MP5116B", zol("迈普 MP5116B"),
         "迈普官网和中关村都没有标题正好是 MP5116B 的端口页。没有从16猜口数。"),
    miss("NET-04936", "MP5124B", zol("迈普 MP5124B"),
         "迈普官网和中关村都没有标题正好是 MP5124B 的端口页。没有从24猜口数。"),
    miss("NET-04937", "MP7204", "https://detail.zol.com.cn/166/165028/param.shtml",
         "中关村参数页标题是 MAIPU MP7204。广域网接口和局域网接口都是暂无数据，没有从4猜槽位。"),
    miss("NET-04938", "MP7208", "https://detail.zol.com.cn/166/165029/param.shtml",
         "中关村参数页标题是 MAIPU MP7208。接口栏是暂无数据，没有从8猜槽位，也没有抄 MP7204。"),
    miss("NET-04939", "MP7300", zol("迈普 MP7300"),
         "中关村打开到的是飞利浦7300门锁。迈普官网没有不带 X 的 MP7300 端口列。没有抄已经有规格的 MP7300X-08。"),
    miss("NET-04940", "MP7300X", P7500,
         "打开到的核心路由器页写的是 MP7500X，同段点了 MP7300X 的名字，但没有 MP7300X 自己的槽位列。没有抄已经有规格的 MP7300X-08，也没有抄 MP7500X-04。"),
    miss("NET-04942", "MP7500E-03", zol("迈普 MP7500E-03"),
         "迈普官网没有标题正好是 MP7500E-03 的槽位列。没有从03猜槽位，也没有抄 MP7500X。"),
    miss("NET-04943", "MP7500E-04", zol("迈普 MP7500E-04"),
         "迈普官网和中关村都没有标题正好是 MP7500E-04 的槽位列。没有抄 MP7500X-04 的4个业务槽。"),
    miss("NET-04944", "MP7500E-08", zol("迈普 MP7500E-08"),
         "迈普官网没有标题正好是 MP7500E-08 的槽位列。没有从08猜槽位。"),
    exact("NET-04945", "MP7500X-04", P7500, "2个主控槽，2个交换网板槽，4个业务槽，4个电源槽，1个风扇槽；高度10U",
          "概述、规格表和订货行的标题都是 MP7500X-04，业务槽都是4个。规格表写4个业务槽含16个子槽，子槽没有写成固定口。尺寸写了10U。800瓦是电源模块。没有抄 MP7500X-10。",
          [("结构", "槽位", "2个主控槽，2个交换网板槽，4个业务槽，4个电源槽，1个风扇槽"), ("结构", "高度", "10U")]),
    review("NET-04946", "MP7500X-10", P7500,
           "同一页概述写 MP7500X-10 是8个业务槽、2个风扇槽，规格表写10个业务槽。槽位对不上，没有写入。没有把 MP7500X-04 的4个业务槽抄过来。"),
    miss("NET-04947", "MP801E(AC)", "https://detail.zol.com.cn/165/164605/param.shtml",
         "中关村标题是 MP801E AC，不是 MP801E(AC)。没有把 AC 并进来，也没有写成整机功耗。广域网接口是暂无数据。"),
    miss("NET-04948", "MP801E(DC)", zol("迈普 MP801E DC"),
         "没有标题正好是 MP801E(DC) 的端口页。没有把 AC 的页并过来，DC 没有写成整机功耗。"),
    miss("NET-04949", "MP8800X-10", zol("迈普 MP8800X-10"),
         "迈普官网和中关村都没有标题正好是 MP8800X-10 的槽位列。没有从10猜槽位。"),
    miss("NET-04950", "MyPower NG2000", zol("迈普 NG2000"),
         "中关村打开到的是迅博 NG2000，不是迈普 MyPower NG2000。迈普官网没有这一款自己的端口页。"),
    exact("NET-04951", "MyPower NSS11500-04", P115, "2个主控槽，6个交换引擎槽，4个线卡槽，4个电源槽，2个风扇槽；交换容量9.6Tbps；高度6U",
          "规格表这一列的标题是 NSS11500-04。主控2个，交换引擎规格表写4+2、概述写6个，线卡槽4个，电源槽4个。订货行写2个风扇槽。交换容量9.6Tbps。尺寸写了6U。线卡最大口数没有写成固定口。没有抄 NSS11500-08，也没有抄 NSS18500-04。",
          [("结构", "槽位", "2个主控槽，6个交换引擎槽，4个线卡槽，4个电源槽，2个风扇槽"), ("性能", "交换容量", "9.6Tbps"), ("结构", "高度", "6U")]),
    exact("NET-04952", "MyPower NSS11500-08", P115, "2个主控槽，6个交换引擎槽，8个线卡槽，8个电源槽；交换容量19.2Tbps；高度15U",
          "规格表这一列的标题是 NSS11500-08。主控2个，交换引擎4+2，线卡槽8个，电源槽8个。交换容量19.2Tbps。尺寸写了15U。风扇槽这一格是空的，没有从04抄。没有抄 NSS18500-08。",
          [("结构", "槽位", "2个主控槽，6个交换引擎槽，8个线卡槽，8个电源槽"), ("性能", "交换容量", "19.2Tbps"), ("结构", "高度", "15U")]),
    miss("NET-04953", "MyPower NSS11500-12", "https://www.maipu.com/upfiles/tinymce/files/20250917/0e18b69efd754fee9ce8e73545c7df8c.pdf",
         "现产品页只列出 NSS11500-04 和 NSS11500-08。点到12的数据表打不开，没有写入。没有从12猜槽位，也没有抄04或08。"),
    miss("NET-04956", "MyPower NSS3300", zol("迈普 NSS3300"),
         "中关村打开到的是尼康 S3300。迈普官网没有不带后缀的 NSS3300 系列口数页。"),
    miss("NET-04957", "MyPower NSS3320", zol("迈普 NSS3320"),
         "迈普官网和中关村都没有标题正好是 NSS3320 的系列口数页。没有抄 NSS3300 或 NSS3330。"),
    miss("NET-04958", "MyPower NSS3330", "https://www.maipu.com/Goods/Details/1008",
         "系列页列出 30TXF、54TXF、30TXP、54TXP、38GTXF，口数和交换容量各不相同。没有把某一款写成不带后缀的 NSS3330，也没有抄 NSS4330。"),
    miss("NET-04959", "MyPower NSS3530", "https://www.maipu.com/upfiles/tinymce/files/20260729/9e81c35fda1b4da7b457541d021d43e5.pdf",
         "系列页列出六款，口数从24电加6个万兆到48个光口加6个万兆，各不相同。没有把某一款写成不带后缀的 NSS3530。"),
    miss("NET-04960", "MyPower NSS4230", zol("迈普 NSS4230"),
         "迈普官网和中关村都没有不带后缀的 NSS4230 系列口数页。没有抄 NSS4320。"),
    miss("NET-04961", "MyPower NSS4320", zol("迈普 NSS4320"),
         "迈普官网和中关村都没有不带后缀的 NSS4320 系列口数页。没有抄 NSS4330。"),
    miss("NET-04962", "MyPower NSS4330", zol("迈普 NSS4330"),
         "中关村打开到的是任天堂 Switch。迈普页面把 NSS4330 和 NSS3330 写在一起，没有 NSS4330 自己的口数列。没有抄 NSS3330。"),
    review("NET-04963", "MyPower NSS5810-26XF", P5810,
           "同一页 NSS5810-26XF 分成 V1 和 V2。V1 是24个10G加2个40G、640Gbps，V2 是24个10G加2个100G/40G、880Gbps。型号没有版本号，没有写入。没有抄已经有规格的 48XF 和 50TXFP。"),
    miss("NET-04964", "MyPower NSS5810-30XQFP", P5810,
         "NSS5810 系列页只列出 50TXFP、26XF 和 48XF，没有 30XQFP。没有从30猜口数，也没有抄 26XF。"),
    miss("NET-04967", "MyPower NSS5810-54XQFP", P5810,
         "NSS5810 系列页没有 54XQFP 这一列。没有从54猜口数，也没有抄已经有规格的 48XF。"),
    miss("NET-04968", "MyPower NSS5820-54XQFP", zol("迈普 NSS5820-54XQFP"),
         "中关村打开到的是三星 S5820。新闻稿写的是 S5820-54XQFP，不是 NSS5820-54XQFP。没有抄 NSS5830。"),
    miss("NET-04969", "MyPower NSS5830-54XTQFP", P5830,
         "这份能打开的 NSS5830 规格表只列出 32XQFP 和 56XQFP，没有 54XTQFP 的列。点到 54XTQFP 的另一份数据表打不开。没有抄 56XQFP。"),
    exact("NET-04970", "MyPower NSS5830-56XQFP", P5830, "48个1/10G SFP+，8个40/100G QSFP28；交换容量2.56Tbps；289瓦",
          "规格表这一列的标题是 NSS5830-56XQFP。固定口是48个1/10G SFP+和8个40/100G QSFP28。交换容量2.56Tbps，功耗289瓦。44.2毫米不是U。5个风扇槽没有写成固定口。没有抄 32XQFP，也没有抄 NSS5930 的4Tbps 或 NSS5950 的6.4Tbps。",
          ports("48个1/10G SFP+口，8个40/100G QSFP28口") + [("性能", "交换容量", "2.56Tbps"), ("电源", "设备功耗", "289瓦")], pdf="nss5830"),
    miss("NET-04973", "MyPower NSS6600-03", P6600,
         "系列页只列出 NSS6600-04、06、10，没有 03。没有从03猜槽位，也没有抄已经写入的 IS660-04。"),
    exact("NET-04974", "MyPower NSS6600-04", P6600, "2个主控槽，4个业务槽，2个电源槽，1个风扇槽；交换容量2.4Tbps",
          "规格表这一列的标题是 NSS6600-04。主控2个，交换引擎是空，业务槽4个，电源槽2个，风扇槽1个。交换容量2.4Tbps。线卡最大口数没有写成固定口。222毫米不是U。没有抄 NSS6600-06，也没有抄 IS660-04。",
          [("结构", "槽位", "2个主控槽，4个业务槽，2个电源槽，1个风扇槽"), ("性能", "交换容量", "2.4Tbps")]),
    exact("NET-04975", "MyPower NSS6600-06", P6600, "2个主控槽，2个交换引擎槽，4个业务槽，4个电源槽，2个风扇槽；交换容量4.8Tbps",
          "规格表这一列的标题是 NSS6600-06。主控2个，交换引擎2个，业务槽4个，电源槽4个，风扇槽2个。交换容量4.8Tbps。PoE标准没有写出瓦数。没有从06猜槽位，也没有抄 NSS6600-04。",
          [("结构", "槽位", "2个主控槽，2个交换引擎槽，4个业务槽，4个电源槽，2个风扇槽"), ("性能", "交换容量", "4.8Tbps")]),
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
    if seen != TARGET_IDS or len(ROWS) != 50:
        raise RuntimeError((len(ROWS), len(TARGET_IDS), [a for a, b in zip(seen, TARGET_IDS) if a != b][:5]))
    if counts != {"完全匹配": 8, "仍未找到": 40, "待核": 2}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 20:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46755:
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
    for standard_id in ("NET-04268", "NET-04610", "NET-04614", "NET-04649", "NET-04654", "NET-04655", "NET-04829", "NET-04844"):
        if one(db, standard_id).spec_product_id:
            raise RuntimeError(standard_id)
    before = {row.standard_id: device_snapshot(row) for row in db.query(NetworkDevice).all()}
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != MP or item.spec_product_id or item.is_archived:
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
    if len(new_ids) != 8 or new_ids[0] <= 46755 or new_ids != list(range(new_ids[0], new_ids[0] + 8)):
        raise RuntimeError(new_ids)
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9]:
            raise RuntimeError(row["standard_id"])
        if item.rack_units != old[10] or item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if not item.spec_product_id or item.spec_product_id <= 46755:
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
    detail, params, pending, third_sheet = wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"]
    if detail.cell(3568, 2).value != "NET-04916" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if detail.cell(3075, 2).value != "NET-04268" or detail.cell(3075, 5).value != "待核":
        raise SystemExit("待核行")
    if pending.cell(233, 2).value != "NET-04844" or pending.max_row != 233 or third_sheet.max_row != 541 or wb["并入别名"].max_row != 38 or params.max_row != 8068:
        raise SystemExit(f"附表边界不对 {pending.max_row} {third_sheet.max_row} {params.max_row}")
    existing = {detail.cell(row, 2).value for row in range(2, START)}
    held = [detail.cell(3075, col).value for col in range(1, 17)]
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
        if row["disposition"] == "待核":
            pending_row = pending.max_row + 1
            for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending, pending_row, col, value)
    if [detail.cell(3075, col).value for col in range(1, 17)] != held:
        raise SystemExit("待核行被改")
    if detail.cell(3568, 2).value != "NET-04916" or detail.cell(START, 2).value != "NET-04918" or detail.cell(3618, 2).value != "NET-04975":
        raise SystemExit("追加不对")
    if detail.cell(3619, 2).value or pending.max_row != 235 or pending.cell(235, 2).value != "NET-04963" or third_sheet.max_row != 541 or params.max_row != 8088:
        raise SystemExit(f"params {params.max_row} third {third_sheet.max_row} pending {pending.max_row}")
    detail.auto_filter.ref = "A1:P3618"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    pending.auto_filter.ref = f"A1:F{pending.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 8，系列级参数 0，三方 0，仍未找到 40，待核 2，并入别名 0。MP7500X-10 和 NSS5810-26XF 同一页数字对不上，没有写入。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 8, 0, 0, 40, 2, 0)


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
