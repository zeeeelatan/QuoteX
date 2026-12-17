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
BATCH = "网络规格补采20261217-b90"
START = 4369
RUIJIE = "锐捷/RuiJie"
ZOL = "中关村在线"
FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46964))
)
GAPS = list(range(46555, 46572)) + [46578, 46822, 46839, 46893]
P_ES124 = "https://www-file.ruijie.com.cn/Fu/Article/d3046411-abda-4456-903c-b8d7c00970cd/v0/%E9%94%90%E6%8D%B7SMB%20%E6%98%93%E7%BD%91%E7%BB%9C%E7%B3%BB%E5%88%97%E5%AE%9E%E6%96%BD%E4%B8%80%E6%9C%AC%E9%80%9A/%E9%94%90%E6%8D%B7SMB%20%E6%98%93%E7%BD%91%E7%BB%9C%E7%B3%BB%E5%88%97%E5%AE%9E%E6%96%BD%E4%B8%80%E6%9C%AC%E9%80%9A/2019121623382055466.html"
P_ES124B = "https://image.ruijie.com.cn/Upload/Article/22426ed2-98b6-45cb-a428-2c84f48dffea/%E6%98%93%E7%BD%91%E7%BB%9C%E4%BA%A7%E5%93%81%E5%AE%9E%E6%96%BD%E4%B8%80%E6%9C%AC%E9%80%9A0326/0/1/3/ES116_ES124_ES116G_ES118-P.html"
P_124GD = "https://www.ruijie.com.cn/fw/xw/93625/"
P_126 = "https://www.ruijie.com.cn/fw/xw/88294/"
P_IS = "https://www.ruijie.com.cn/cp/jh-gyjh/is27g/"
P_N180 = "https://www.ruijie.com.cn/cp/jh-shjzhx-sjzxhx/n1801/"
P_5526 = "https://image.ruijie.com.cn/Upload/Article/fcc06c8a-5a04-4090-a359-98bf72d73087/%E9%94%90%E6%8D%B7%E7%9D%BF%E6%98%93%E4%BA%A4%E6%8D%A2%E6%9C%BA%E4%BA%A7%E5%93%81%E5%AE%9E%E6%96%BD%E4%B8%80%E6%9C%AC%E9%80%9Av2.0/%E9%94%90%E6%8D%B7%E7%9D%BF%E6%98%93%E4%BA%A4%E6%8D%A2%E6%9C%BA%E4%BA%A7%E5%93%81%E5%AE%9E%E6%96%BD%E4%B8%80%E6%9C%AC%E9%80%9Av2.0/0/2/NBS5526XG.html"
P_NBS5 = "https://image.ruijie.com.cn/Upload/Article/fcc06c8a-5a04-4090-a359-98bf72d73087/%E9%94%90%E6%8D%B7%E7%9D%BF%E6%98%93%E4%BA%A4%E6%8D%A2%E6%9C%BA%E4%BA%A7%E5%93%81%E5%AE%9E%E6%96%BD%E4%B8%80%E6%9C%AC%E9%80%9Av2.0/%E9%94%90%E6%8D%B7%E7%9D%BF%E6%98%93%E4%BA%A4%E6%8D%A2%E6%9C%BA%E4%BA%A7%E5%93%81%E5%AE%9E%E6%96%BD%E4%B8%80%E6%9C%AC%E9%80%9Av2.0/0/2/NBS5x.html"
P_5750 = "https://www.ruijie.com.cn/fw/xw/929420/"
P_2026 = "https://image.ruijie.com.cn/Upload/Article/dafaf217-c9d7-47bd-8bbb-abb48f85b7a0/RAL-0040%20%E9%94%90%E6%8D%B7%E4%BA%A7%E5%93%81%E5%B8%B8%E8%A7%81%E9%97%AE%E9%A2%98%E4%B8%80%E6%9C%AC%E9%80%9A%EF%BC%88V5.1%EF%BC%89/RAL-0040%20%E9%94%90%E6%8D%B7%E4%BA%A7%E5%93%81%E5%B8%B8%E8%A7%81%E9%97%AE%E9%A2%98%E4%B8%80%E6%9C%AC%E9%80%9A%EF%BC%88V5.1%EF%BC%89/cpmv.31c5/5/%E4%BA%A7%E5%93%81%E5%9F%BA%E7%A1%80.html"
PDFS = {}
HELD = (
    "NET-04268", "NET-04610", "NET-04614", "NET-04649", "NET-04654", "NET-04655",
    "NET-04829", "NET-04844", "NET-04946", "NET-04963", "NET-05192", "NET-05197",
    "NET-05293", "NET-05317", "NET-05343", "NET-05344", "NET-05354", "NET-05466",
    "NET-05474", "NET-05547", "NET-05659", "NET-05734", "NET-05792", "NET-05824",
    "NET-05859", "NET-05958", "NET-05974", "NET-06002", "NET-06061", "NET-06097",
    "NET-06100", "NET-06101",
)
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def exact(standard_id, model, url, summary, basis, fields):
    return {
        "standard_id": standard_id, "model": model, "brand": RUIJIE, "disposition": "完全匹配",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": None,
        "level": "A", "channel": "官网", "method": "官网文档/型号精确匹配",
        "note": "只抄这一款自己的那一列。", "confidence": "高",
        "source_kind": "官网", "source_name": "锐捷", "site": "锐捷",
    }


def miss(standard_id, model, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": RUIJIE, "disposition": "仍未找到",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def review(standard_id, model, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": RUIJIE, "disposition": "待核",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def gone(standard_id, model, basis):
    return miss(standard_id, model, zol(model), basis)


def sw(port, cap):
    return [("接口", "端口", port), ("性能", "交换容量", cap)]


def swp(port, cap, power):
    return [("接口", "端口", port), ("性能", "交换容量", cap), ("电源", "设备功耗", power)]


def box(cap, height):
    return [("性能", "交换容量", cap), ("外观", "机箱高度", height)]


ROWS = [
    exact("NET-06120", "RG-ES124", P_ES124,
          "24个10/100M电口；交换容量4.8Gbps",
          "两份锐捷实施一本通的列标题都是 RG-ES124，都写24个10/100M电口、交换容量4.8Gbps。表头写固定千兆端口，格子里是10/100M，按格子写成10/100M。交流100-240V是输入电压，没有当成整机功耗。没有从124猜口数，也没有抄 RG-ES05、RG-ES124GD 或 RG-ES124V2。另一份手册：" + P_ES124B + "。交换容量只写在规格正文。机架高度仍空。",
          sw("24个10/100M电口", "4.8Gbps")),
    exact("NET-06121", "RG-ES124GD", P_124GD,
          "24个10/100/1000M电口；交换容量48Gbps",
          "锐捷退市公告停售产品型号是 RG-ES124GD，写24个10/100/1000Mbps自适应电口、交换容量48Gbps、包转发率35.7Mpps。同一行没有第二个对不上的口数。没有抄 RG-ES124 的24个10/100M口和4.8Gbps，也没有抄 RG-ES124GD-E。机架高度仍空。",
          sw("24个10/100/1000M电口", "48Gbps")),
    gone("NET-06122", "RG-ES124GV2", "没有标题正好是 RG-ES124GV2 的端口列。GV2没有改成V2，没有并进 RG-ES124V2，也没有抄 RG-ES124。" + MISS),
    gone("NET-06125", "RG-ES126GS", "没有标题正好是 RG-ES126GS 的端口列。退市公告里的是 RG-ES126GS-E，不是这一款。没有抄 RG-ES126GS-P 或 RG-ES126S。" + MISS),
    gone("NET-06126", "RG-ES126GSLP", "没有标题正好是 RG-ES126GSLP 的端口列。LP没有去掉，没有并进 RG-ES126GS-LP 或 RG-ES126S-LP。" + MISS),
    exact("NET-06127", "RG-ES126GS-P", P_126,
          "24个10/100/1000M电口（支持PoE），2个10/100/1000M上联光口；交换容量52Gbps；PoE功率370W",
          "锐捷退市公告替代产品型号是 RG-ES126GS-P，写24个10/100/1000Mbps电口加2个10/100/1000Mbps上联光口，24个口支持PoE，最大PoE功率370W，交换容量52Gbps。370W是PoE功率，不是整机功耗。没有抄停售的 RG-ES126G-P，也没有抄 RG-ES126GS。交换容量只写在规格正文。机架高度仍空。",
          [("接口", "端口", "24个10/100/1000M电口（支持PoE），2个10/100/1000M上联光口"), ("性能", "交换容量", "52Gbps"), ("电源", "PoE功率", "370W")]),
    gone("NET-06142", "RG-ES224GT", "没有标题正好是 RG-ES224GT 的端口列。没有抄 RG-ES224GC，也没有从224猜口数。" + MISS),
    gone("NET-06144", "RG-ES324GT", "没有标题正好是 RG-ES324GT 的端口列。没有从324猜口数。" + MISS),
    exact("NET-06145", "RG-IS2706G", P_IS,
          "4个10/100/1000M电口，2个1000BASE-X SFP光口，1个console口；交换容量128G；设备功耗小于等于8W",
          "锐捷产品页规格表列标题是 RG-IS2706G。固化端口是4个10/100/1000M电口和2个1000BASE-X SFP光口，管理口是1个console。交换容量128G三列相同。包转发率这一列是13.4Mpps。整机功耗这一列是小于等于8W。交流电压是输入，没有当成整机功耗。没有从6猜口数，也没有抄 RG-IS2712G。交换容量只写在规格正文。机架高度仍空。",
          swp("4个10/100/1000M电口，2个1000BASE-X SFP光口，1个console口", "128G", "小于等于8W")),
    gone("NET-06146", "RG-IS2708M-4P", "没有标题正好是 RG-IS2708M-4P 的端口列。4P没有去掉，没有从4或8猜口数，也没有抄 RG-IS2712G。" + MISS),
    gone("NET-06147", "RG-IS2708M-4P(L3)", "没有标题正好是 RG-IS2708M-4P(L3) 的端口列。L3没有去掉，没有并进不带L3的 RG-IS2708M-4P。" + MISS),
    exact("NET-06148", "RG-IS2712G", P_IS,
          "8个10/100/1000M电口，4个1000BASE-X SFP光口，1个console口；交换容量128G；设备功耗小于等于11.5W",
          "锐捷产品页规格表把 RG-IS2712G 和 RG-IS2712G-DC 的固化端口写在同一格，是8个10/100/1000M电口和4个1000BASE-X SFP光口，另有1个console。交换容量128G。包转发率26.7Mpps写在这两列。整机功耗从左到右，RG-IS2712G 这一列是小于等于11.5W。订货行也是这8个电口和4个光口。没有抄 RG-IS2706G 的4个电口。机架高度仍空。",
          swp("8个10/100/1000M电口，4个1000BASE-X SFP光口，1个console口", "128G", "小于等于11.5W")),
    exact("NET-06149", "RG-IS2712G-DC", P_IS,
          "8个10/100/1000M电口，4个1000BASE-X SFP光口，1个console口；交换容量128G；设备功耗小于等于8W",
          "锐捷产品页规格表列里有 RG-IS2712G-DC。固化端口和 RG-IS2712G 同一格，订货行写双冗余直流输入，口数仍是8个10/100/1000M电口和4个1000BASE-X SFP光口。整机功耗从左到右这一列是小于等于8W。直流输入电压没有当成整机功耗。DC没有去掉，没有并进不带DC的 RG-IS2712G。机架高度仍空。",
          swp("8个10/100/1000M电口，4个1000BASE-X SFP光口，1个console口", "128G", "小于等于8W")),
    gone("NET-06150", "RG-M12000-WS", "没有标题正好是 RG-M12000-WS 的端口列。没有抄 RG-M6000-WS 或 RG-M8600E-WS-ED。" + MISS),
    gone("NET-06151", "RG-M6000-WS", "没有标题正好是 RG-M6000-WS 的端口列。没有抄 RG-M12000-WS。" + MISS),
    gone("NET-06152", "M6506-12SFPGT", "没有标题正好是 M6506-12SFPGT 的端口列。没有从12猜口数，也没有抄 M6506-24GT8SFP。" + MISS),
    gone("NET-06153", "M6506-24GT8SFP", "没有标题正好是 M6506-24GT8SFP 的端口列。没有从24或8猜口数。" + MISS),
    gone("NET-06154", "M6506CM(Ⅱ)", "没有标题正好是 M6506CM(Ⅱ) 的端口列。罗马数字Ⅱ没有去掉，没有抄 M6506-12SFPGT。" + MISS),
    gone("NET-06155", "M7800C-24SFP/12GT4XS-EA", "没有标题正好是 M7800C-24SFP/12GT4XS-EA 的端口列。没有从24、12或4猜口数。" + MISS),
    gone("NET-06157", "RG-M8600-WS", "没有标题正好是 RG-M8600-WS 的端口列。没有抄 RG-M8600E-WS-ED。" + MISS),
    gone("NET-06158", "RG-MR620", "没有标题正好是 RG-MR620 的端口列。没有从620猜口数。" + MISS),
    gone("NET-06159", "RG-N18000X", "规格表列标题是 RG-N18006-X、RG-N18010-X、RG-N18018-X，没有 RG-N18000X 这一列。没有把这三款的交换容量抄过来，也没有抄不带X的 RG-N18010。" + MISS),
    exact("NET-06160", "RG-N18006-X", P_N180,
          "交换容量903T/2709T；机箱高度7U",
          "锐捷产品页规格表列标题是 RG-N18006-X。交换容量写903T/2709T，机架尺寸写7U，只写进规格正文，没有改机架高度栏。业务插槽和线卡口不是固定口，没有写成固定口。电源模块输出不是整机功耗。没有抄 RG-N18010-X 的12U，也没有抄不带X的 RG-N18007。另一页 https://www.ruijie.com.cn/cp/jh-shjzhx-sjzxhx/n18018x/ 同一列数字相同。",
          box("903T/2709T", "7U")),
    exact("NET-06163", "RG-N18010-X", P_N180,
          "交换容量1807T/5422T；机箱高度12U",
          "锐捷产品页规格表列标题是 RG-N18010-X。交换容量写1807T/5422T，机架尺寸写12U，只写进规格正文。业务插槽和最大线卡口数不是固定口。没有抄不带X的 RG-N18010，也没有把已有的8U、18U、16U、20U、25U抄过来。X没有去掉。",
          box("1807T/5422T", "12U")),
    gone("NET-06164", "RG-N18010-XH", "没有标题正好是 RG-N18010-XH 的端口列。XH没有去掉，没有并进 RG-N18010-X，也没有抄它的12U和1807T/5422T。" + MISS),
    exact("NET-06167", "RG-N18018-X", P_N180,
          "交换容量3615T/10844T；机箱高度21U",
          "锐捷产品页规格表列标题是 RG-N18018-X。交换容量写3615T/10844T，机架尺寸写21U，只写进规格正文。业务插槽不是固定口。没有抄 RG-N18010-X，也没有抄不带X的 RG-N18014。",
          box("3615T/10844T", "21U")),
    gone("NET-06170", "NBR3000D-E", "没有标题正好是 NBR3000D-E 的端口列。没有RG-前缀，没有并进带RG-的型号，D和E没有去掉。" + MISS),
    gone("NET-06171", "RG-NBR6120", "没有标题正好是 RG-NBR6120 的端口列。没有抄 RG-NBR700。" + MISS),
    gone("NET-06172", "RG-NBR6135-E", "没有标题正好是 RG-NBR6135-E 的端口列。E没有去掉，没有抄 RG-NBR6120。" + MISS),
    gone("NET-06173", "RG-NBR700", "没有标题正好是 RG-NBR700 的端口列。没有并进 RG-NBR700GW，也没有从700猜口数。" + MISS),
    gone("NET-06174", "RG-NBR700GW", "没有标题正好是 RG-NBR700GW 的端口列。GW没有去掉，没有并进 RG-NBR700。" + MISS),
    gone("NET-06175", "RG-NBR800G", "没有标题正好是 RG-NBR800G 的端口列。G没有去掉，没有从800猜口数。" + MISS),
    gone("NET-06176", "RG-NBR950G", "没有标题正好是 RG-NBR950G 的端口列。没有从950猜口数，也没有抄 RG-NBR800G。" + MISS),
    gone("NET-06180", "RG-NBS1808GC", "没有标题正好是 RG-NBS1808GC 的端口列。没有抄 RG-NBS1805C 或 RG-NBS1808C。" + MISS),
    gone("NET-06191", "RG-NBS1826GC-LP", "没有标题正好是 RG-NBS1826GC-LP 的端口列。没有抄 RG-NBS1826GC 或 RG-NBS1826GC-P。" + MISS),
    gone("NET-06197", "RG-NBS226F", "没有标题正好是 RG-NBS226F 的端口列。没有抄 RG-NBS228F 或 RG-NBS228FE。" + MISS),
    gone("NET-06198", "RG-NBS228F", "实施一本通的型号是 RG-NBS228F-E 和 RG-NBS228F-S，不是 RG-NBS228F。库里的32G碎片对不上那些列，没有写入，也没有抄给 RG-NBS252F。" + MISS),
    gone("NET-06203", "RG-NBS252F", "没有标题正好是 RG-NBS252F 的端口列。库里的32G碎片没有对上这一款自己的页面，没有写入，也没有抄 RG-NBS228F。" + MISS),
    miss("NET-06208", "RG-NBS2026G", P_2026, "打开的参数页标题是 RG-NBS2026G-P，不是 RG-NBS2026G。库里的256G碎片不是这一页的数字，没有写入。没有并进 RG-NBS2026GP。" + MISS),
    miss("NET-06209", "RG-NBS2026GP", P_2026, "打开的参数页标题是 RG-NBS2026G-P，中间有连字符，不是 RG-NBS2026GP。P没有去掉，没有并进 RG-NBS2026G，也没有把24个千兆口抄过来。" + MISS),
    exact("NET-06229", "RG-NBS5526XG", P_5526,
          "24个千兆电口，2个SFP+口；交换容量88Gbps；满负载40W",
          "锐捷实施一本通这一节的标题是 RG-NBS5526XG。固定端口写24端口千兆电口、2端口SFP+接口，页面写千兆，没有加成10/100/1000。交换容量88Gbps。满负载40W。没有从26猜口数，也没有抄 RG-NBS5528XG。交换容量只写在规格正文。机架高度仍空。",
          swp("24个千兆电口，2个SFP+口", "88Gbps", "满负载40W")),
    review("NET-06230", "RG-NBS5528XG", P_NBS5,
           "实施一本通把 RG-NBS5528XG 和 RG-NBS5552XG 分列。固定端口这一行分别是24个10/100/1000M加4个10G SFP+、48个10/100/1000M加4个10G SFP+。背板带宽这一行的单元格跨列和型号列对不齐，128G和176G不能确定归哪一款。整条待核。库里没有这一款的交换容量碎片。没有抄 RG-NBS5526XG 的88Gbps。"),
    review("NET-06231", "RG-NBS5552XG", P_NBS5,
           "实施一本通列标题有 RG-NBS5552XG。固定端口写48个10/100/1000M和4个10G SFP+。背板带宽单元格跨列对不齐，176G不能确定只属于这一列。库里的240G碎片也不是这一行写明的数字。整条待核。没有抄 RG-NBS5528XG，也没有抄 RG-NBS5652XG。"),
    gone("NET-06232", "RG-NBS5552XS", "没有标题正好是 RG-NBS5552XS 的端口列。没有抄 RG-NBS5552XG。" + MISS),
    exact("NET-06238", "RG-NBS5750-28GT4XS-E", P_5750,
          "28个10/100/1000M电口，4个复用SFP光口，4个SFP+光口；交换容量598Gbps",
          "锐捷退市公告停售产品型号是 RG-NBS5750-28GT4XS-E，写交换容量598Gbps、包转发率162Mpps、28个10/100/1000M电口、4个复用SFP光口、4个SFP+光口。公告只写了这一个交换容量，库里的598G/5.98T和162M/222M不是这一行的原文，没有把后一个数补上。复用光口按页面原样写入，没有再加成固定口。电源非标配不是整机功耗。没有抄 RG-NBS5710。机架高度仍空。",
          sw("28个10/100/1000M电口，4个复用SFP光口，4个SFP+光口", "598Gbps")),
    gone("NET-06239", "RG-NBS5816XS", "没有标题正好是 RG-NBS5816XS 的端口列。没有从16猜口数，也没有抄 RG-NBS6002。" + MISS),
    gone("NET-06242", "NPE20", "没有标题正好是 NPE20 的端口列。没有从20猜口数。" + MISS),
    gone("NET-06243", "RG-PowerCache G12", "没有标题正好是 RG-PowerCache G12 的端口列。中间的空格留着，没有并进 RG-PowerCacheX5。" + MISS),
    gone("NET-06244", "RG-PowerCacheX5", "没有标题正好是 RG-PowerCacheX5 的端口列。没有并进 RG-PowerCache G12。" + MISS),
    gone("NET-06245", "RAC64", "没有标题正好是 RAC64 的端口列。没有从64猜口数。" + MISS),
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
    if counts != {"完全匹配": 11, "仍未找到": 37, "待核": 2}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 27:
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46963:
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
    if len(new_ids) != 11 or new_ids[0] <= 46963 or new_ids != list(range(new_ids[0], new_ids[0] + 11)):
        raise RuntimeError(new_ids)
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9]:
            raise RuntimeError(row["standard_id"])
        if item.rack_units != old[10] or item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if not item.spec_product_id or item.spec_product_id <= 46963:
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
    if detail.cell(4368, 2).value != "NET-06117" or detail.cell(START, 2).value:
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
    if detail.cell(4280, 2).value != "NET-06002" or detail.cell(4280, 5).value != "待核":
        raise SystemExit("待核行")
    if detail.cell(4334, 2).value != "NET-06061" or detail.cell(4334, 5).value != "待核":
        raise SystemExit("待核行")
    if detail.cell(4359, 2).value != "NET-06097" or detail.cell(4359, 5).value != "待核":
        raise SystemExit("待核行")
    if detail.cell(4361, 2).value != "NET-06100" or detail.cell(4361, 5).value != "待核":
        raise SystemExit("待核行")
    if detail.cell(4362, 2).value != "NET-06101" or detail.cell(4362, 5).value != "待核":
        raise SystemExit("待核行")
    if pending.cell(257, 2).value != "NET-06101" or pending.max_row != 257 or third_sheet.max_row != 561 or alias.max_row != 40 or params.max_row != 8498:
        raise SystemExit(f"附表边界不对 {pending.max_row} {third_sheet.max_row} {alias.max_row} {params.max_row}")
    existing = {detail.cell(row, 2).value for row in range(2, START)}
    held = [detail.cell(3075, col).value for col in range(1, 17)]
    held_wdr = [detail.cell(4081, col).value for col in range(1, 17)]
    held_9210 = [detail.cell(4169, col).value for col in range(1, 17)]
    held_3010 = [detail.cell(4183, col).value for col in range(1, 17)]
    held_800 = [detail.cell(4249, col).value for col in range(1, 17)]
    held_2620 = [detail.cell(4254, col).value for col in range(1, 17)]
    held_r4 = [detail.cell(4280, col).value for col in range(1, 17)]
    held_720 = [detail.cell(4334, col).value for col in range(1, 17)]
    held_eg = [detail.cell(4359, col).value for col in range(1, 17)]
    held_05g = [detail.cell(4361, col).value for col in range(1, 17)]
    held_08 = [detail.cell(4362, col).value for col in range(1, 17)]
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
    if [detail.cell(4280, col).value for col in range(1, 17)] != held_r4:
        raise SystemExit("待核行被改")
    if [detail.cell(4334, col).value for col in range(1, 17)] != held_720:
        raise SystemExit("待核行被改")
    if [detail.cell(4359, col).value for col in range(1, 17)] != held_eg:
        raise SystemExit("待核行被改")
    if [detail.cell(4361, col).value for col in range(1, 17)] != held_05g:
        raise SystemExit("待核行被改")
    if [detail.cell(4362, col).value for col in range(1, 17)] != held_08:
        raise SystemExit("待核行被改")
    if detail.cell(4368, 2).value != "NET-06117" or detail.cell(START, 2).value != "NET-06120" or detail.cell(4418, 2).value != "NET-06245":
        raise SystemExit("追加不对")
    if detail.cell(4419, 2).value or pending.max_row != 259 or pending.cell(257, 2).value != "NET-06101" or pending.cell(258, 2).value != "NET-06230" or pending.cell(259, 2).value != "NET-06231" or third_sheet.max_row != 561 or alias.max_row != 40 or params.max_row != 8525:
        raise SystemExit(f"params {params.max_row} pending {pending.max_row} {pending.cell(pending.max_row, 2).value} third {third_sheet.max_row}")
    detail.auto_filter.ref = "A1:P4418"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    pending.auto_filter.ref = f"A1:F{pending.max_row}"
    third_sheet.auto_filter.ref = f"A1:H{third_sheet.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 11，系列级参数 0，三方 0，仍未找到 37，待核 2，并入别名 0。口数按各自标题或各自列写入。RG-NBS5528XG 和 RG-NBS5552XG 的背板单元格跨列对不齐，没有写入。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 11, 0, 0, 37, 2, 0)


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
