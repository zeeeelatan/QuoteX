"""追加这 50 条神州数码。已写入的规格、空号和待核行不改。"""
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
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import SessionLocal, engine
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct
from app.models.network_pricing import NetworkDevice

ROOT = Path(__file__).resolve().parents[2]
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_网络_20261215.xlsx"
MAIN_PDF = Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs")
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
BATCH = "网络规格补采20261217-b99"
START = 4819
BRAND = "神州数码/DCN"
ZOL = "中关村在线"
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"
PDF_ES1208 = "network/dcn-es1208-poe-brochure.pdf"
PDFS = {PDF_ES1208: "https://dcnetworks.com.cn/Uploads/keditor/file/20261210/20261210093501_94194.pdf"}
FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 47026))
)
GAPS = list(range(46555, 46572)) + [46578, 46822, 46839, 46893, 46968, 46969]
HELD = (
    "NET-04268", "NET-04610", "NET-04614", "NET-04649", "NET-04654", "NET-04655",
    "NET-04829", "NET-04844", "NET-04946", "NET-04963", "NET-05192", "NET-05197",
    "NET-05293", "NET-05317", "NET-05343", "NET-05344", "NET-05354", "NET-05466",
    "NET-05474", "NET-05547", "NET-05659", "NET-05734", "NET-05792", "NET-05824",
    "NET-05859", "NET-05958", "NET-05974", "NET-06002", "NET-06061", "NET-06097",
    "NET-06100", "NET-06101", "NET-06148", "NET-06149", "NET-06230", "NET-06231",
    "NET-06251", "NET-06255", "NET-06274", "NET-06278", "NET-06279", "NET-06280",
    "NET-06281", "NET-06286", "NET-06344", "NET-06349", "NET-06432", "NET-06433",
    "NET-06459", "NET-06511", "NET-06549", "NET-06569", "NET-06675",
)
NE = ("NET-04754", "NET-04755", "NET-04756", "NET-04757")


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def third(standard_id, model, url, summary, basis, fields):
    return {
        "standard_id": standard_id, "model": model, "brand": BRAND, "disposition": "三方",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": None,
        "level": "C", "channel": "三方", "method": "三方参数页/型号精确匹配",
        "note": "标题与型号一致，低置信度。", "confidence": "低",
        "source_kind": "三方", "source_name": ZOL, "site": ZOL,
    }


def miss(standard_id, model, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": BRAND, "disposition": "仍未找到",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def review(standard_id, model, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": BRAND, "disposition": "待核",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def gone(standard_id, model, extra):
    basis = (
        f"神州数码官网检索没有打开 {model} 的规格页。没有互抄，加号、括号、POE、版本号和空格没有去掉，也没有从型号里的数字猜口数。{extra}"
        + MISS
    )
    return miss(standard_id, model, zol(model), basis)


ROWS = [
    miss("NET-06744", "CS16909", "https://dcnetworks.com.cn/goods/20.html",
         "官网打开的型号是 CS16909E，不是 CS16909。E没有去掉。9个业务槽、交换网板和电源模块没有写成固定口，也没有从9猜槽位。14U没有写入。" + MISS),
    third("NET-06745", "DCME-300", "https://detail.zol.com.cn/248/247918/param.shtml",
          "2个广域网接口，3个局域网接口，1个DMZ端口，1个镜像端口",
          "中关村参数页标题是 DCN DCME-300。广域网接口2个，局域网接口3个，其它端口是1个DMZ端口和1个镜像端口。"
          "传输速率没有写成某一口的速率。电源功率20W没有当成整机功耗。442×240×44毫米没有写成1U。没有并进别的型号。机架高度栏仍空。",
          [("接口", "端口", "2个广域网接口，3个局域网接口，1个DMZ端口，1个镜像端口")]),
    gone("NET-06746", "DCW S6002", "空格留着。没有抄 DCWL-1000WAP。"),
    gone("NET-06747", "DCWL-1000WAP", "没有抄 DCWL-3000-APG。无线速率和dBm没有写成网口或整机功耗。"),
    gone("NET-06748", "DCWL-3000-APG", "没有抄 DCWL-1000WAP。无线速率和dBm没有写成网口或整机功耗。"),
    gone("NET-06749", "EAC620", "没有抄 EAC650。"),
    gone("NET-06750", "EAC650", "没有抄 EAC620。"),
    gone("NET-06751", "EAP280-AN", "AN没有去掉，没有抄 EAP280-L、EAP280-N 或 EAP380。"),
    gone("NET-06752", "EAP280-L", "L没有去掉，没有抄 EAP280-N。"),
    gone("NET-06753", "EAP280-N", "N没有去掉，没有抄 EAP280-NW 或 EAP280-NWH。"),
    gone("NET-06754", "EAP280-NW", "NW没有去掉，没有抄 EAP280-N 或 EAP280-NWH。"),
    gone("NET-06755", "EAP280-NWH", "NWH没有去掉，没有并进 EAP280-NW。"),
    gone("NET-06756", "EAP380", "没有抄 EAP280-N。"),
    miss("NET-06757", "ER100-3G", "https://detail.zol.com.cn/router/index327252.shtml",
         "中关村打开的型号是 ER100，不是 ER100-3G。3G没有去掉，也没有写成网口速率。没有抄 ER100 的口数。" + MISS),
    miss("NET-06758", "ES1008D", "https://dcnetworks.com.cn/anliji.html?title=ES1008D",
         "手册列表点了 ES1008D，彩页要登录，正文没有打开。没有改用三方，也没有把列表标题里的8口百兆写进来。没有抄 ES1024，也没有抄 ES1208。"),
    gone("NET-06759", "ES1024", "没有抄 ES1008D，也没有抄 ES1208 的16Gbps和8个口。"),
    review("NET-06761", "ES1208-POE", "https://dcnetworks.com.cn/goods/316.html",
           "官网产品页和彩页规格表都写了8个千兆POE/POE+电口、交换容量16Gbps、整机功耗满载96W。"
           "产品页订购行写最大PoE供电功率93W，彩页订货行写整机最大96W。同一页和两份文档的功耗数字对不上，整条待核，没有写入。"
           "没有抄 ES1208，也没有抄 ES1226P 的1U和52Gbps。POE留着。27毫米没有写成1U。"),
    third("NET-06763", "ES2208", "https://detail.zol.com.cn/395/394160/param.shtml",
          "8个10/100/1000/1000M自适应RJ45端口（Auto MDI/MDIX）；背板带宽16G",
          "中关村参数页标题是 DCN ES2208。端口数量是8个，端口描述按页面原文写入。背板带宽这一格是16G，没有抄 ES1208 的16Gbps。"
          "电源功率2.75W和DC 5V没有当成整机功耗。140×78×28毫米没有写成1U。机架高度栏仍空。",
          [("接口", "端口", "8个10/100/1000/1000M自适应RJ45端口（Auto MDI/MDIX）"), ("性能", "背板带宽", "16G")]),
    gone("NET-06764", "ES320-26C", "没有从26猜口数。"),
    review("NET-06765", "ES350-16C", "https://detail.zol.com.cn/330/329688/param.shtml",
           "中关村参数页标题是 DCN ES350-16C。端口数量是20个，端口描述是16个百电口、2个千兆电口和2个千兆SFP光口（COMBO口）。"
           "复用口被算进了端口数量，数字对不齐，整条待核，没有写入。没有抄 ES350-8C。C没有去掉。"),
    gone("NET-06766", "ES350-26C", "没有抄 ES350-28C。C没有去掉。"),
    third("NET-06767", "ES350-28C", "https://detail.zol.com.cn/328/327228/param.shtml",
          "24个10/100M端口，集成4个千兆SFP光/电/堆叠复用口；背板带宽48Gbps；包转发率9.6Mpps",
          "中关村参数页标题是 DCN ES350-28C。端口数量是28个，和24个10/100M加4个复用口一致。复用口没有再另算。"
          "10/100没有加成10/100/1000。背板带宽48Gbps，包转发率9.6Mpps。电源功率最大30W没有当成整机功耗。"
          "440×171.2×43毫米没有写成1U。没有抄 ES350-52C。机架高度栏仍空。",
          [("接口", "端口", "24个10/100M端口，集成4个千兆SFP光/电/堆叠复用口"), ("性能", "背板带宽", "48Gbps"), ("性能", "包转发率", "9.6Mpps")]),
    third("NET-06768", "ES350-52C", "https://detail.zol.com.cn/328/327229/param.shtml",
          "48个10/100M端口，集成4个千兆SFP光/电/堆叠复用口；背板带宽48Gbps；包转发率13.2Mpps",
          "中关村参数页标题是 DCN ES350-52C。端口数量是52个，和48个10/100M加4个复用口一致。复用口没有再另算。"
          "10/100没有加成10/100/1000。背板带宽48Gbps，包转发率13.2Mpps。没有抄 ES350-28C 的9.6Mpps，也没有抄 ES450-52P。"
          "电源功率最大30W没有当成整机功耗。440×229×44毫米没有写成1U。机架高度栏仍空。",
          [("接口", "端口", "48个10/100M端口，集成4个千兆SFP光/电/堆叠复用口"), ("性能", "背板带宽", "48Gbps"), ("性能", "包转发率", "13.2Mpps")]),
    review("NET-06769", "ES350-8C", "https://detail.zol.com.cn/330/329687/param.shtml",
           "中关村参数页标题是 DCN ES350-8C。端口数量是10个，端口描述是8个百电口、1个千兆电口和1个千兆SFP光口（COMBO口）。"
           "复用口被算进了端口数量，数字对不齐，整条待核，没有写入。没有抄 ES350-8C-POE。C没有去掉。"),
    miss("NET-06770", "ES350-8C-POE", "https://detail.zol.com.cn/switches/index329710.shtml",
         "中关村标题是 ES350-8C-PoE，不是 ES350-8C-POE。POE的大小写没有改，没有抄 ES350-8C。" + MISS),
    gone("NET-06771", "ES420-26P", "没有抄 ES420-26P-POE，也没有从26猜口数。P没有去掉。"),
    gone("NET-06772", "ES420-26P-POE", "POE留着，没有抄 ES420-26P。"),
    review("NET-06773", "ES450-26T", "https://detail.zol.com.cn/328/327219/param.shtml",
           "中关村参数页标题是 DCN ES450-26T。端口数量是30个，端口描述是26个10/100/1000M端口和4个千兆SFP（Combo）端口。"
           "Combo被另算进端口数量，整条待核，没有写入。没有抄 ES450-52P 的1U和432Gbps，也没有抄 ES1226P 的52Gbps。T没有去掉。"),
    miss("NET-06774", "ES450-26T-POE", "https://detail.zol.com.cn/switches/index327221.shtml",
         "中关村标题是 ES450-26T-PoE，不是 ES450-26T-POE。POE的大小写没有改，没有抄 ES450-26T。" + MISS),
    gone("NET-06775", "ES450-28CP", "CP留着，没有抄 ES450-28P，也没有抄 ES450-52P 的1U和432Gbps。"),
    third("NET-06776", "ES450-28P", "https://detail.zol.com.cn/1184/1183587/param.shtml",
          "24个10/100/1000M电口+4个SFP端口；背板带宽264Gbps；包转发率96Mpps",
          "中关村参数页标题是 DCN ES450-28P。端口数量是28个，和24个电口加4个SFP一致。页面没有把这4个SFP写成复用，按固定口写入。"
          "背板带宽264Gbps，包转发率96Mpps。没有抄 ES450-52P 的1U和432Gbps/4.32Tbps，也没有抄 ES550 已经写在一起的容量。"
          "电源功率小于18.3W没有当成整机功耗。442×220×43.6毫米没有写成1U。P没有去掉。机架高度栏仍空。",
          [("接口", "端口", "24个10/100/1000M电口+4个SFP端口"), ("性能", "背板带宽", "264Gbps"), ("性能", "包转发率", "96Mpps")]),
    review("NET-06777", "ES450-50T", "https://detail.zol.com.cn/328/327224/param.shtml",
           "中关村参数页标题是 DCN ES450-50T。端口数量是54个，端口描述是50个10/100/1000M端口和4个千兆SFP（Combo）端口。"
           "Combo被另算进端口数量，整条待核，没有写入。没有抄 ES450-52P，也没有抄 ES550-52T。T没有去掉。"),
    gone("NET-06778", "ES450-52CP", "没有抄 ES450-52P 的1U和432Gbps/4.32Tbps。CP没有去掉，也没有改成P。"),
    gone("NET-06785", "DCRS-1026", "没有从26猜口数。没有抄 DCS-1024。"),
    gone("NET-06786", "DCRS-1064(V5.0)", "括号和V5.0留着。没有抄 DCRS-1064(V7.0)，也没有抄 DCS-1064。没有抄 ES704 或 ES710。"),
    gone("NET-06787", "DCRS-1064(V7.0)", "括号和V7.0留着。没有抄 DCRS-1064(V5.0)。没有抄 ES704 或 ES710。"),
    third("NET-06788", "DCS-1008D+", "https://detail.zol.com.cn/248/247632/param.shtml",
          "8个10/100BASE-TX端口；背板带宽1.6Gbps",
          "中关村参数页标题是 DCN DCS-1008D+。端口数量是8个，端口描述是8个10/100BASE-TX端口。10/100没有加成10/100/1000。"
          "背板带宽1.6Gbps。加号留着，没有抄 DCS-1008G 或 DCS-1008GS。电源功率5.4W没有当成整机功耗。151×116.2×42毫米没有写成1U。机架高度栏仍空。",
          [("接口", "端口", "8个10/100BASE-TX端口"), ("性能", "背板带宽", "1.6Gbps")]),
    gone("NET-06789", "DCS-1008G", "G留着，没有抄 DCS-1008D+ 的8个10/100和1.6Gbps。"),
    gone("NET-06790", "DCS-1008GS", "GS留着，没有抄 DCS-1008G。"),
    gone("NET-06791", "DCS-1016+", "加号留着，没有抄 DCS-1016D。"),
    third("NET-06792", "DCS-1016D", "https://detail.zol.com.cn/54/53721/param.shtml",
          "端口数量16；背板带宽3.2Gbps",
          "中关村参数页标题是 DCN DCS-1016D。端口描述没有单独一栏，端口数量这一栏是16，按这一栏写入。背板带宽3.2Gbps。"
          "没有从型号里的16猜口数，也没有抄 DCS-1016D+。D没有去掉。电源电压没有当成整机功耗。273.5×166.3×44.2毫米没有写成1U。机架高度栏仍空。",
          [("接口", "端口", "16"), ("性能", "背板带宽", "3.2Gbps")]),
    third("NET-06793", "DCS-1016D+", "https://detail.zol.com.cn/132/131004/param.shtml",
          "端口数量16；背板带宽3.2Gbps",
          "中关村参数页标题是 DCN DCS-1016D+。端口描述没有单独一栏，端口数量这一栏是16，按这一栏写入。背板带宽3.2Gbps。"
          "这一页自己写了这些数字，没有从 DCS-1016D 抄过来。加号和D留着。100-240VAC没有当成整机功耗。282×178×44毫米没有写成1U。机架高度栏仍空。",
          [("接口", "端口", "16"), ("性能", "背板带宽", "3.2Gbps")]),
    third("NET-06794", "DCS-1016G+", "https://detail.zol.com.cn/248/247642/param.shtml",
          "端口数量16个；背板带宽32Gbps",
          "中关村参数页标题是 DCN DCS-1016G+。端口描述没有单独一栏，端口数量这一栏是16个，按这一栏写入。背板带宽32Gbps。"
          "没有抄 DCS-1016D 的3.2Gbps。加号和G留着。电源功率20W没有当成整机功耗。440×230×44毫米没有写成1U。机架高度栏仍空。",
          [("接口", "端口", "16个"), ("性能", "背板带宽", "32Gbps")]),
    third("NET-06795", "DCS-1024", "https://detail.zol.com.cn/54/53745/param.shtml",
          "端口数量24",
          "中关村参数页标题是 DCN DCS-1024。端口描述没有单独一栏，这一页也没有写背板带宽。端口数量这一栏是24，按这一栏写入。"
          "没有从型号里的24猜口数，也没有抄 DCS-1024+ 或 DCS-1024+(R2) 的24个10/100和4.8Gbps。加号没有补上。"
          "100-240VAC没有当成整机功耗。440×172×44.2毫米没有写成1U。机架高度栏仍空。",
          [("接口", "端口", "24")]),
    gone("NET-06796", "DCS-1024+", "加号留着，没有抄 DCS-1024，也没有抄 DCS-1024+(R2)。"),
    third("NET-06797", "DCS-1024+(R2)", "https://detail.zol.com.cn/248/247633/param.shtml",
          "24个10/100Mbps端口；背板带宽4.8Gbps",
          "中关村参数页标题是 DCN DCS-1024+(R2)。端口数量是24个，端口描述是24个10/100Mbps端口。10/100没有加成10/100/1000。"
          "背板带宽4.8Gbps。加号、括号和R2留着，没有抄不带R2的 DCS-1024+，也没有抄 DCS-1024G+ 的全千兆和48Gbps。"
          "电源功率10W没有当成整机功耗。440×230×44毫米没有写成1U。机架高度栏仍空。",
          [("接口", "端口", "24个10/100Mbps端口"), ("性能", "背板带宽", "4.8Gbps")]),
    gone("NET-06798", "DCS-1024D+", "加号和D留着，没有抄 DCS-1024。"),
    gone("NET-06799", "DCS-1024G", "G留着，没有抄 DCS-1024G+ 的24个全千兆和48Gbps。"),
    third("NET-06800", "DCS-1024G+", "https://detail.zol.com.cn/248/247644/param.shtml",
          "24个全千兆端口；背板带宽48Gbps",
          "中关村参数页标题是 DCN DCS-1024G+。端口数量是24个，端口描述是24个全千兆端口。背板带宽48Gbps。"
          "加号和G留着，没有抄 DCS-1024+(R2) 的10/100和4.8Gbps，也没有抄不带加号的 DCS-1024G。"
          "电源功率10W没有当成整机功耗。440×230×44毫米没有写成1U。机架高度栏仍空。",
          [("接口", "端口", "24个全千兆端口"), ("性能", "背板带宽", "48Gbps")]),
    gone("NET-06801", "DCS-1024GS", "GS留着，没有抄 DCS-1024G+。"),
]


def check_lists() -> None:
    counts: dict[str, int] = {}
    seen, urls = [], {}
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        seen.append(row["standard_id"])
        urls[row["url"]] = urls.get(row["url"], 0) + 1
        blob = row["basis"] + (row.get("summary") or "") + " ".join(value for _, _, value in row["fields"])
        if "电源功率没有写" in blob:
            raise RuntimeError(row["standard_id"])
        if row["disposition"] == "待核" and row["fields"]:
            raise RuntimeError(row["standard_id"])
    if len(ROWS) != 50 or len(seen) != len(set(seen)):
        raise RuntimeError((len(ROWS), len(set(seen))))
    if counts != {"三方": 12, "仍未找到": 33, "待核": 5}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 25:
        raise RuntimeError(sum(len(row["fields"]) for row in ROWS))
    if any(count >= 30 for count in urls.values()):
        raise RuntimeError(max(urls, key=urls.get))


def install_pdfs() -> None:
    for relative, url in PDFS.items():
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
        item.is_archived, item.archive_reason, item.manufacturer,
    )


def unmapped(db: Session) -> int:
    return db.execute(text(
        "SELECT count(*) FROM network_device WHERE spec_product_id IS NULL AND is_archived IS NOT TRUE"
    )).scalar()


def apply(db: Session) -> list[int]:
    check_lists()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47025:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47025).model != "G2124T":
        raise RuntimeError("47025")
    if db.get(DeviceSpecProduct, 47024).model != "SJJ1823":
        raise RuntimeError("47024")
    if db.get(DeviceSpecProduct, 47023).model != "SG-6000-AX500":
        raise RuntimeError("47023")
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    frozen = {}
    for spec_id in FROZEN:
        product = db.get(DeviceSpecProduct, spec_id)
        if product is None:
            raise RuntimeError(spec_id)
        frozen[spec_id] = (product.model, product.remark)
    for standard_id in HELD + NE:
        if one(db, standard_id).spec_product_id:
            raise RuntimeError(standard_id)
    if unmapped(db) != 6437:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47025, True):
        raise RuntimeError(sequence)
    before = {row.standard_id: device_snapshot(row) for row in db.query(NetworkDevice).all()}
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived or item.rack_units is not None:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer))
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
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"], pdf_filename=row["pdf"],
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
        item.evidence_file = row["pdf"]
        item.spec_summary = row["summary"]
        item.switching_cap_gbps = None
        item.downlink_ports = None
        item.uplink_ports = None
    db.flush()
    if new_ids != list(range(47026, 47038)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47026
    for row in ROWS:
        if row["fields"]:
            expected[row["standard_id"]] = cursor
            cursor += 1
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9]:
            raise RuntimeError(row["standard_id"])
        if item.rack_units is not None or item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if item.spec_product_id != expected[row["standard_id"]] or item.spec_summary != row["summary"]:
                raise RuntimeError(row["standard_id"])
        elif item.spec_product_id or item.spec_summary != old[3]:
            raise RuntimeError(row["standard_id"])
    written = set(expected)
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
    if unmapped(db) != 6425:
        raise RuntimeError(unmapped(db))
    db.commit()
    return new_ids


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    check_lists()
    wb = load_workbook(EXCEL)
    detail, params, pending, third_sheet, alias = wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"], wb["并入别名"]
    if detail.cell(4818, 2).value != "NET-06740" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if detail.cell(4776, 2).value != "NET-06690" or detail.cell(4776, 5).value != "完全匹配":
        raise SystemExit("G2124T")
    if detail.cell(4761, 2).value != "NET-06675" or detail.cell(4761, 5).value != "待核":
        raise SystemExit("F1024")
    if detail.cell(4725, 2).value != "NET-06638" or detail.cell(4725, 5).value != "完全匹配":
        raise SystemExit("SJJ")
    if detail.cell(4678, 2).value != "NET-06583" or detail.cell(4678, 5).value != "完全匹配":
        raise SystemExit("AX500")
    if detail.cell(4674, 2).value != "NET-06569" or detail.cell(4674, 5).value != "待核":
        raise SystemExit("A22")
    if pending.cell(278, 2).value != "NET-06675" or pending.max_row != 278 or third_sheet.max_row != 561 or alias.max_row != 40 or params.max_row != 8618:
        raise SystemExit(f"附表边界不对 {pending.max_row} {params.max_row} {third_sheet.max_row}")
    if params.cell(8618, 2).value != "NET-06690":
        raise SystemExit("params tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (4674, 4678, 4725, 4761, 4776, 4818)}
    existing = {detail.cell(row, 2).value for row in range(2, START)}
    for offset, row in enumerate(ROWS):
        if row["standard_id"] in existing:
            raise SystemExit(row["standard_id"])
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
            if row["disposition"] == "三方":
                third_row = third_sheet.max_row + 1
                for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], ZOL, row["url"], "低", row["basis"]], 1):
                    _put(third_sheet, third_row, col, value)
        if row["disposition"] == "待核":
            pending_row = pending.max_row + 1
            for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending, pending_row, col, value)
    for row_index, old in kept.items():
        if [detail.cell(row_index, col).value for col in range(1, 17)] != old:
            raise SystemExit(f"已有行被改 {row_index}")
    if detail.cell(4818, 2).value != "NET-06740" or detail.cell(START, 2).value != "NET-06744" or detail.cell(4868, 2).value != "NET-06801" or detail.cell(4869, 2).value:
        raise SystemExit("追加不对")
    if detail.cell(4820, 2).value != "NET-06745" or detail.cell(4820, 5).value != "三方":
        raise SystemExit("DCME")
    if pending.max_row != 283 or pending.cell(278, 2).value != "NET-06675" or pending.cell(283, 2).value != "NET-06777":
        raise SystemExit(f"pending {pending.max_row} {pending.cell(pending.max_row, 2).value}")
    if params.max_row != 8643 or params.cell(8618, 2).value != "NET-06690" or params.cell(8619, 2).value != "NET-06745" or params.cell(8643, 2).value != "NET-06800":
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    if third_sheet.max_row != 573 or third_sheet.cell(562, 2).value != "NET-06745" or third_sheet.cell(573, 2).value != "NET-06800" or alias.max_row != 40:
        raise SystemExit(f"third {third_sheet.max_row}")
    detail.auto_filter.ref = "A1:P4868"
    params.auto_filter.ref = "A1:H8643"
    pending.auto_filter.ref = "A1:F283"
    third_sheet.auto_filter.ref = "A1:H573"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 0，系列级参数 0，三方 12，仍未找到 33，待核 5，并入别名 0。口数和背板只抄标题正好是这一款的参数页。ES1208-POE 两份功耗对不上，复用口和端口数量对不齐的整条待核。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 0, 0, 12, 33, 5, 0)


def main() -> None:
    check_lists()
    install_pdfs()
    db = SessionLocal()
    try:
        new_ids = apply(db)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    update_excel()
    print("specs", new_ids[0], new_ids[-1])


if __name__ == "__main__":
    main()
