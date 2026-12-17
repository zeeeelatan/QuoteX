"""追加这 50 条。已写入的规格、空号和待核行不改。"""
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
BATCH = "网络规格补采20261217-b91"
START = 4419
RUIJIE = "锐捷/RuiJie"
FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 46975))
)
GAPS = list(range(46555, 46572)) + [46578, 46822, 46839, 46893, 46968, 46969]
HELD = (
    "NET-04268", "NET-04610", "NET-04614", "NET-04649", "NET-04654", "NET-04655",
    "NET-04829", "NET-04844", "NET-04946", "NET-04963", "NET-05192", "NET-05197",
    "NET-05293", "NET-05317", "NET-05343", "NET-05344", "NET-05354", "NET-05466",
    "NET-05474", "NET-05547", "NET-05659", "NET-05734", "NET-05792", "NET-05824",
    "NET-05859", "NET-05958", "NET-05974", "NET-06002", "NET-06061", "NET-06097",
    "NET-06100", "NET-06101", "NET-06148", "NET-06149", "NET-06230", "NET-06231",
)
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"
P_RAC200 = "https://image.ruijie.com.cn/Upload/Article/fa74dcbc-0188-4d98-a59b-b5916a23980b/RAC&RAP%E7%B3%BB%E5%88%97%20%E5%AE%9E%E6%96%BD%E4%B8%80%E6%9C%AC%E9%80%9A4.0/RAC&RAP%E7%B3%BB%E5%88%97%20%E5%AE%9E%E6%96%BD%E4%B8%80%E6%9C%AC%E9%80%9A4.0/1/0/RAC200B%E4%BA%A7%E5%93%81%E4%BB%8B%E7%BB%8D.html"
P_RAC256 = "https://image.ruijie.com.cn/Upload/Article/fa74dcbc-0188-4d98-a59b-b5916a23980b/RAC&RAP%E7%B3%BB%E5%88%97%20%E5%AE%9E%E6%96%BD%E4%B8%80%E6%9C%AC%E9%80%9A4.0/RAC&RAP%E7%B3%BB%E5%88%97%20%E5%AE%9E%E6%96%BD%E4%B8%80%E6%9C%AC%E9%80%9A4.0/1/0/RAC256%E4%BA%A7%E5%93%81%E4%BB%8B%E7%BB%8D.html"
P_RAP220 = "https://image.ruijie.com.cn/Upload/Article/fa74dcbc-0188-4d98-a59b-b5916a23980b/RAC&RAP%E7%B3%BB%E5%88%97%20%E5%AE%9E%E6%96%BD%E4%B8%80%E6%9C%AC%E9%80%9A4.0/RAC&RAP%E7%B3%BB%E5%88%97%20%E5%AE%9E%E6%96%BD%E4%B8%80%E6%9C%AC%E9%80%9A4.0/1/1/RAP220(V2)%E4%BA%A7%E5%93%81%E4%BB%8B%E7%BB%8D.html"
P_RAPF = "https://image.ruijie.com.cn/Upload/Article/afc067e6-d0f2-443d-bb04-53871b0a01d4/%E7%9D%BF%E6%98%93%E4%BA%A7%E5%93%81%E4%B8%80%E6%9C%AC%E9%80%9A/%E7%9D%BF%E6%98%93%E4%BA%A7%E5%93%81%E4%B8%80%E6%9C%AC%E9%80%9A/2020032116153473837.html"
P_RAPG = "https://image.ruijie.com.cn/Upload/Article/38199cb1-099a-45ac-8cb6-aeb1b6c3bfe5/%E7%9D%BF%E6%98%93%E4%BA%A7%E5%93%81%E4%B8%80%E6%9C%AC%E9%80%9A/2020032116152750162.html"
P_RSR10 = "https://www.ruijie.com.cn/cp/ly-ydly/rsr1001gt/"
P_RSR20 = "https://www.ruijie.com.cn/cp/ly-jrly/2014e/"
P_28L = "https://www.ruijie.com.cn/cp/ly-zxwllyq/rsr20xl/"
P_3044 = "https://www.ruijie.com.cn/cp/ly-hjly/rsr3044/"
P_SPU = "https://www.ruijie.com.cn/cp/ly-hjly/rsr3spu10v15/"
P_50E = "https://www.ruijie.com.cn/cp/ly-hjly/50e40/"
P_77 = "https://www.ruijie.com.cn/cp/ly-hxly/7708/"
P_77X = "https://www.ruijie.com.cn/cp/ly-hxly/RSR7716X/"
P_820 = "https://www.ruijie.com.cn/cp/ly-ydly/rsr820/"
P_08M = "https://www.ruijie.com.cn/cp/ly-hxly/rsr08m/"
P_S120 = "https://www.ruijie.com.cn/cp/jh-shjzhx-sjzxhx/12006/"
P_S1824 = "https://www.ruijie.com.cn/fw/wd/5364/"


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


def port_power(port, power):
    return [("接口", "端口", port), ("电源", "设备功耗", power)]


def cap_box(cap, height):
    return [("性能", "交换容量", cap), ("外观", "机箱高度", height)]


ROWS = [
    exact("NET-06246", "RG-RAC200B", P_RAC200,
          "5个100BASE-T接口，1个Console口；设备功耗小于5W",
          "锐捷实施一本通这一节的型号是 RG-RAC200B。业务端口是5个100BASE-T接口，管理端口是1个Console。整机功耗小于5W。100BASE-T没有加成10/100/1000。802.11性能6Gbps是无线性能，没有写成网口或交换容量。尺寸228.8mm×144mm×43.5mm，没有写成U。没有从200猜口数，也没有抄 RG-RAC256。机架高度仍空。",
          port_power("5个100BASE-T接口，1个Console口", "小于5W")),
    exact("NET-06247", "RG-RAC256", P_RAC256,
          "6个1000BASE-T接口，2个1000BASE-T/1000BASE-X Combo接口，1个Console口；设备功耗小于40W",
          "锐捷实施一本通这一节的型号是 RG-RAC256。业务端口是6个1000BASE-T接口和2个1000BASE-T/1000BASE-X Combo接口，管理端口是1个Console。整机功耗小于40W。Combo按页面原样写入。802.11性能8Gbps是无线性能，没有写成网口。尺寸440×43.6×200毫米，43.6毫米没有写成1U。没有从256猜口数，也没有抄 RG-RAC200B。机架高度仍空。",
          port_power("6个1000BASE-T接口，2个1000BASE-T/1000BASE-X Combo接口，1个Console口", "小于40W")),
    miss("NET-06248", "RG-RAP220（V2）", P_RAP220,
         "打开的产品介绍标题是 RG-RAP220(V2)，括号是半角，不是全角括号的 RG-RAP220（V2）。没有把那一节的2个千兆口抄过来，也没有并进 RG-RAP2200，没有抄 RG-RAP210(V2)。" + MISS),
    exact("NET-06250", "RG-RAP2200(F)", P_RAPF,
          "2个10/100Base-T以太网口；设备功耗最大12.95W",
          "锐捷实施一本通这一节的型号是 RAP2200(F)，概述写 RG-RAP2200(F)。业务端口是2个10/100Base-T以太网口。整机功率最大12.95W。概述1267Mbps和速率栏1.267Gbp是同一个无线速率，没有写成网口。20dBm是发射功率，DC 12V是适配器电压，都没有当成整机功耗。页面写10/100，没有加成10/100/1000。退市公告也写2个百兆网口。没有抄 RG-RAP2200(G) 或 RG-RAP2200(E)。机架高度仍空。",
          port_power("2个10/100Base-T以太网口", "最大12.95W")),
    review("NET-06251", "RG-RAP2200(G)", P_RAPG,
           "实施一本通这一节的型号是 RG-RAP2200(G)。概述写整机高达833Mbps，速率栏写整机提供833Gbp，两个数对不上。整条待核，没有留下2个10/100/1000Base-T口和最大12.95W。没有抄 RG-RAP2200(F)。"),
    gone("NET-06252", "RSR-04E", "没有标题正好是 RSR-04E 的端口列。没有RG-前缀，没有并进 RG-RSR10-02E，E没有去掉，也没有从4猜口数。" + MISS),
    gone("NET-06253", "RSR-08E", "没有标题正好是 RSR-08E 的端口列。没有并进 RSR-04E，也没有从8猜口数。" + MISS),
    gone("NET-06254", "RG-RSR10-02E", "没有标题正好是 RG-RSR10-02E 的端口列。没有并进不带RG-的 RSR-04E，E没有去掉。" + MISS),
    review("NET-06255", "RG-RSR10-01G-T", P_RSR10,
           "产品页规格表把 RG-RSR10-01G-T 和 RG-RSR10-01G-T(驾考专供）叠在同一个标题格里。这一格写5个10/100M以太网口，不能确定只属于 RG-RSR10-01G-T。整条待核，没有留下这5个口和小于6W。T没有去掉，没有并进 RG-RSR10-01G-T(A)。"),
    review("NET-06256", "RG-RSR10-01G-T(A)", P_RSR10,
           "产品页类型切换写 RG-RSR10-01G-T(A) 是5个千兆电口，规格表这一列写5个10/100M以太网口。千兆和10/100M对不上。整条待核，没有留下口数和小于6W。(A)没有去掉，没有并进 RG-RSR10-01G-T。"),
    gone("NET-06257", "RG-RSR10-X-07L", "没有标题正好是 RG-RSR10-X-07L 的端口列。L没有去掉，没有并进 RG-RSR10-X-07。" + MISS),
    gone("NET-06258", "RG-RSR10-X-07", "没有标题正好是 RG-RSR10-X-07 的端口列。没有抄 RG-RSR10-X-07L。" + MISS),
    exact("NET-06259", "RG-RSR20-04E", P_RSR20,
          "WAN口3个10/100/1000M以太口，交换口8个",
          "锐捷产品页规格表列标题是 RG-RSR20-04E。WAN口是3GE，订货行写3个10/100M/1000M以太口。交换口这一栏是8，没有写速率，没有加成千兆。SIC插槽不是固定口。尺寸437mm×44mm×268mm，44毫米没有写成1U。输入电压不是整机功耗。没有抄 RG-RSR20-14E。机架高度仍空。",
          [("接口", "端口", "WAN口3个10/100/1000M以太口，交换口8个")]),
    exact("NET-06260", "RG-RSR20-14E", P_RSR20,
          "WAN口2个GE光/电Combo口，交换口24个",
          "锐捷产品页规格表列标题是 RG-RSR20-14E。WAN口是2个GE光/电Combo口，交换口是24个。交换口没有写速率，没有加成10/100/1000。SIC插槽不是固定口。尺寸440mm×44mm×300mm，没有写U。没有从14猜口数，也没有抄 RG-RSR20-04E 或 RG-RSR20-14F。机架高度仍空。",
          [("接口", "端口", "WAN口2个GE光/电Combo口，交换口24个")]),
    exact("NET-06261", "RG-RSR20-14F", P_RSR20,
          "WAN口2GE/9GE，交换口48个",
          "锐捷产品页规格表列标题是 RG-RSR20-14F。WAN口按页面原样是2GE/9GE，交换口是48个。没有把2GE/9GE拆开猜。SIC和NMX是插槽，不是固定口。尺寸440mm×44mm×420mm，没有写U。F没有去掉，没有抄 RG-RSR20-14E。机架高度仍空。",
          [("接口", "端口", "WAN口2GE/9GE，交换口48个")]),
    gone("NET-06262", "RSR20-04", "没有标题正好是 RSR20-04 的端口列。没有RG-前缀，没有并进 RG-RSR20-04E。" + MISS),
    exact("NET-06263", "RG-RSR20-X-28L", P_28L,
          "固化WAN口4GE（2GE电+2GE光/电Combo），固化交换口24GE电；机箱高度1U",
          "锐捷产品页规格表的产品型号是 RG-RSR20-X-28L。固化WAN口4GE（2GE电+2GE光/电Combo），固化交换口24GE电。尺寸写440×44×340(1U)，1U只写进规格正文。订货行是同样的4GE和24GE。USB、SD和配置口不是固定电口。输入电压不是整机功耗。L没有去掉，没有抄不带L的 RG-RSR20-X-28。没有改机架高度栏。",
          [("接口", "端口", "固化WAN口4GE（2GE电+2GE光/电Combo），固化交换口24GE电"), ("外观", "机箱高度", "1U")]),
    gone("NET-06266", "RG-RSR20-XA-24", "没有标题正好是 RG-RSR20-XA-24 的端口列。没有从24猜口数，也没有抄 RG-RSR20-XA-36。" + MISS),
    gone("NET-06267", "RG-RSR20-XA-36", "没有标题正好是 RG-RSR20-XA-36 的端口列。没有从36猜口数。" + MISS),
    gone("NET-06268", "RG-RSR20-XA-54", "没有标题正好是 RG-RSR20-XA-54 的端口列。没有从54猜口数。" + MISS),
    exact("NET-06269", "RG-RSR30-44", P_3044,
          "2个GE光电复用口",
          "锐捷产品页规格表的产品型号是 RG-RSR30-44。固化三层路由业务接口是2个GE光电复用口。SIC插槽和NMX插槽不是固定口。Console、AUX、USB没有写成业务电口。尺寸440×412×161.4毫米，没有写U，也没有把毫米写成1U。输入电压不是整机功耗。没有并进不带RG-的 RSR30-44，也没有抄 RG-RSR30-XA-24。机架高度仍空。",
          [("接口", "端口", "2个GE光电复用口")]),
    gone("NET-06270", "RSR30-44", "没有标题正好是 RSR30-44 的端口列。没有RG-前缀，没有并进 RG-RSR30-44，也没有抄它的2个GE光电复用口。" + MISS),
    review("NET-06271", "RG-RSR30-X-SPU10 V1.5", P_SPU,
           "产品页规格表写固化9个GE口，其中8个Combo光电复用再加1个千兆电口。同页又写主机箱面板固化9个千兆电口和8个千兆光口。口数对不上。整条待核，没有留下109Gbps和1U。业务插槽不是固定口。同页的109个GE是带模块的上限，没有当成固定口。空格和V1.5留着，没有并进 V2。"),
    miss("NET-06272", "RG-RSR30-X-SPU10 V2", P_SPU,
         "打开的规格表列标题是 RG-RSR30-X-SPU10 V1.5，不是 V2。同页把 V1.5 和 V2 写在一起，没有单独的 V2 列。空格和V2留着，没有把 V1.5 的口数抄过来。" + MISS),
    review("NET-06274", "RG-RSR50E-40", P_50E,
           "产品页类型标写4个线卡插槽、8个业务板插槽、5U。规格表写模块插槽4个（2个用于路由引擎）、业务载板插槽2个、业务子卡插槽4个，尺寸440×480×221毫米，没有写U。槽位数对不上。整条待核，没有留下5U。业务插槽不是固定口。没有抄 RG-RSR50-X-84 的3U。"),
    gone("NET-06275", "RG-RSR50E-80 V5.0", "没有标题正好是 RG-RSR50E-80 V5.0 的端口列。E和V5.0没有去掉，没有抄 RG-RSR50E-40，也没有抄 RG-RSR50-X-84 的3U。" + MISS),
    gone("NET-06277", "RSR50-40", "没有标题正好是 RSR50-40 的端口列。没有RG-前缀，没有并进 RG-RSR50E-40。" + MISS),
    review("NET-06278", "RG-RSR7704", P_77,
           "产品页规格表列标题有 RG-RSR7704。RG-RSR7708 的标题格 colspan 是2。尺寸和重量那一行的跨列是1、1、2，和型号行的1、2、1对不齐，毫米数不能确定归哪一款。交换容量那一行虽然对得齐，整条待核，没有留下160Gbps/960Gbps。业务插槽不是固定口。没有抄 RG-RSR77-XA-03。"),
    review("NET-06279", "RG-RSR7708", P_77,
           "产品页规格表里 RG-RSR7708 的标题格 colspan 是2。尺寸和重量的跨列对不齐，313毫米不能确定只属于这一款。整条待核，没有留下320Gbps/960Gbps。没有抄 RG-RSR7704 或 RG-RSR7716，也没有抄 RG-RSR77-XA-08。X没有加上。"),
    review("NET-06280", "RG-RSR7708-X", P_77X,
           "规格表列标题是 RG-RSR7708-X，业务板插槽写16个。订货行写8个业务子卡插槽。16和8对不上。整条待核，没有留下155Tbps和8U。线卡和业务板不是固定口。X没有去掉，没有并进不带X的 RG-RSR7708。"),
    review("NET-06281", "RG-RSR7716", P_77,
           "产品页规格表列标题有 RG-RSR7716。尺寸那一行最后一个格子 colspan 是2，盖住 RG-RSR7708 标题格的右半，496毫米不能确定只属于这一款。整条待核，没有留下960Gbps/1.6Tbps。没有抄 RG-RSR7716-X。"),
    exact("NET-06282", "RG-RSR7716-X", P_77X,
          "交换容量155Tbps；机箱高度14U",
          "锐捷产品页规格表列标题是 RG-RSR7716-X。交换容量155Tbps，尺寸写14U，只写进规格正文。线卡插槽8个、业务板插槽32个不是固定口。主控上的MGMT、Console、AUX不是固定业务口。输入电压不是整机功耗。页面上方写的8个线卡插槽、32个业务板插槽和这一列一致。没有抄 RG-RSR7708-X，也没有抄不带X的 RG-RSR7716。没有改机架高度栏。",
          cap_box("155Tbps", "14U")),
    gone("NET-06283", "RSR-7708", "没有标题正好是 RSR-7708 的端口列。中间的连字符留着，没有并进 RG-RSR7708，也没有抄它的交换容量。" + MISS),
    review("NET-06286", "RG-RSR820", P_820,
           "产品页正文写 RG-RSR820 高达300Kpps，规格表转发性能450Kpps跨到 RG-RSR820 和 RG-RSR820-T(A) 两列。300和450对不上。整条待核，没有留下5个10/100/1000M口和4W。没有抄 RG-RSR860-NR。"),
    exact("NET-06287", "RG-RSR820-T(A)", P_820,
          "5个10/100/1000M以太口，1个Console/AUX口；设备功耗6W",
          "锐捷产品页规格表列标题是 RG-RSR820-T(A)。固定端口是5个10/100/1000M以太口和1个Console/AUX口。整机功耗6W。SIM卡、外置天线、蓝牙和USB不是网口。转发性能450Kpps跨到旁边的 RG-RSR820，那一款正文另有300Kpps，这一款没有写转发性能。尺寸200×150×30毫米，没有写成U。输入电压不是整机功耗。T和(A)没有去掉，没有并进 RSR820-T，也没有抄 RG-RSR860-NR。机架高度仍空。",
          port_power("5个10/100/1000M以太口，1个Console/AUX口", "6W")),
    gone("NET-06288", "RSR820-T", "没有标题正好是 RSR820-T 的端口列。没有RG-前缀，没有并进 RG-RSR820-T(A)，T没有去掉。" + MISS),
    exact("NET-06290", "RG-RSR-08M", P_08M,
          "交换容量32Tbps；机箱高度8U",
          "锐捷产品页规格表列标题是 RG-RSR-08M。交换容量32Tbps，尺寸写440×365×460(8U)，8U只写进规格正文。主控板、线卡和业务板插槽不是固定口。可用模块列表不是固定口。输入电压不是整机功耗。没有从8猜口数，也没有抄 RG-RSR-16M。没有改机架高度栏。",
          cap_box("32Tbps", "8U")),
    exact("NET-06291", "RG-RSR-16M", P_08M,
          "交换容量32Tbps；机箱高度14U",
          "锐捷产品页规格表列标题是 RG-RSR-16M。交换容量32Tbps，尺寸写440×625×460(14U)，14U只写进规格正文。线卡插槽和业务板插槽不是固定口。没有从16猜口数，也没有抄 RG-RSR-08M。没有改机架高度栏。",
          cap_box("32Tbps", "14U")),
    exact("NET-06292", "RG-S12006", P_S120,
          "背板带宽128T；交换容量27.6Tbps/102.4Tbps",
          "锐捷产品页规格表列标题是 RG-S12006。背板带宽128T，交换容量27.6Tbps/102.4Tbps。模块插槽6个，其中2个用于管理引擎，不是固定口。没有写U。没有从6猜口数，也没有抄 RG-S12010 或华三 S1200。交换容量和背板只写在规格正文。机架高度仍空。",
          [("性能", "背板带宽", "128T"), ("性能", "交换容量", "27.6Tbps/102.4Tbps")]),
    exact("NET-06293", "RG-S12010", P_S120,
          "背板带宽256T；交换容量51.8Tbps/204.8Tbps",
          "锐捷产品页规格表列标题是 RG-S12010。背板带宽256T，交换容量51.8Tbps/204.8Tbps。模块插槽10个，其中2个用于管理引擎，不是固定口。没有写U。没有从10猜口数，也没有抄 RG-S12006 或华三 S1200。机架高度仍空。",
          [("性能", "背板带宽", "256T"), ("性能", "交换容量", "51.8Tbps/204.8Tbps")]),
    gone("NET-06294", "RG1808S", "没有标题正好是 RG1808S 的端口列。没有连字符，没有并进 RG-S1808S，也没有抄 RG-S1808GT。" + MISS),
    gone("NET-06295", "RG-S1808GT", "没有标题正好是 RG-S1808GT 的端口列。GT没有去掉，没有从8猜口数，也没有抄 RG-S1808S。" + MISS),
    gone("NET-06296", "RG-S1808S", "没有标题正好是 RG-S1808S 的端口列。S没有去掉，没有并进 RG1808S。" + MISS),
    gone("NET-06297", "RG-S1816S", "没有标题正好是 RG-S1816S 的端口列。没有抄 S1816+，也没有从16猜口数。" + MISS),
    miss("NET-06299", "RG-S1824GT", P_S1824,
         "打开的文档页没有这一款的端口正文。没有从24猜口数，也没有抄 RG-S1824+。" + MISS),
    gone("NET-06300", "RG-S1824GT-E", "没有标题正好是 RG-S1824GT-E 的端口列。系列稿把 E、EA、ES 写在同一篇，不是这一款单独的规格列。E没有去掉，没有抄 RG-S1824GT-EA。" + MISS),
    gone("NET-06301", "RG-S1824GT-EA", "没有标题正好是 RG-S1824GT-EA 的端口列。EA没有去掉，没有抄 RG-S1824GTEAV2。" + MISS),
    gone("NET-06303", "RG-S1824GTES", "没有标题正好是 RG-S1824GTES 的端口列。没有连字符，没有并进 RG-S1824GT-ES 或 RG-S1824GTESV2。" + MISS),
    gone("NET-06305", "RG-S1824S", "没有标题正好是 RG-S1824S 的端口列。S没有去掉，没有抄 RG-S1824GT。" + MISS),
    gone("NET-06306", "RG-S1826G", "没有标题正好是 RG-S1826G 的端口列。没有抄 RG-S1826T，也没有从26猜口数。" + MISS),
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
        if row["model"] != row["model"].replace("（", "(").replace("）", ")") and row["standard_id"] != "NET-06248":
            raise RuntimeError(row["standard_id"])
    if len(ROWS) != 50 or len(seen) != len(set(seen)):
        raise RuntimeError(len(ROWS))
    if counts != {"完全匹配": 14, "仍未找到": 26, "待核": 10}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 24:
        raise RuntimeError(sum(len(row["fields"]) for row in ROWS))
    if any(count >= 30 for count in urls.values()):
        raise RuntimeError(max(urls.values()))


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


def apply(db: Session) -> None:
    check_lists()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 46974:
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
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived or item.rack_units is not None:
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
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"], pdf_filename=None,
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
    written = {row["standard_id"] for row in ROWS if row["fields"]}
    if len(new_ids) != 14 or new_ids[0] <= 46974 or new_ids != list(range(new_ids[0], new_ids[0] + 14)):
        raise RuntimeError(new_ids)
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9]:
            raise RuntimeError(row["standard_id"])
        if item.rack_units != old[10] or item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if not item.spec_product_id or item.spec_product_id <= 46974:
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
    detail, params, pending, third_sheet, alias = wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"], wb["并入别名"]
    held_rows = {
        3075: "NET-04268", 4081: "NET-05734", 4169: "NET-05824", 4183: "NET-05859",
        4249: "NET-05958", 4254: "NET-05974", 4280: "NET-06002", 4334: "NET-06061",
        4359: "NET-06097", 4361: "NET-06100", 4362: "NET-06101", 4380: "NET-06148",
        4381: "NET-06149", 4410: "NET-06230", 4411: "NET-06231",
    }
    for row_index, standard_id in held_rows.items():
        if detail.cell(row_index, 2).value != standard_id or detail.cell(row_index, 5).value != "待核":
            raise SystemExit(standard_id)
    if detail.cell(4418, 2).value != "NET-06245" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if pending.cell(261, 2).value != "NET-06149" or pending.max_row != 261 or third_sheet.max_row != 561 or alias.max_row != 40 or params.max_row != 8519:
        raise SystemExit(f"附表边界不对 {pending.max_row} {third_sheet.max_row} {alias.max_row} {params.max_row}")
    held_values = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in held_rows}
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
        if row["disposition"] == "待核":
            pending_row = pending.max_row + 1
            for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending, pending_row, col, value)
    for row_index, old in held_values.items():
        if [detail.cell(row_index, col).value for col in range(1, 17)] != old:
            raise SystemExit(f"待核行被改 {row_index}")
    if detail.cell(4418, 2).value != "NET-06245" or detail.cell(START, 2).value != "NET-06246" or detail.cell(4468, 2).value != "NET-06306" or detail.cell(4469, 2).value:
        raise SystemExit("追加不对")
    if pending.max_row != 271 or pending.cell(261, 2).value != "NET-06149" or pending.cell(262, 2).value != "NET-06251" or pending.cell(271, 2).value != "NET-06286":
        raise SystemExit(f"pending {pending.max_row} {pending.cell(pending.max_row, 2).value}")
    if params.max_row != 8543 or params.cell(8520, 2).value != "NET-06246" or params.cell(8543, 2).value != "NET-06293" or third_sheet.max_row != 561 or alias.max_row != 40:
        raise SystemExit(f"params {params.max_row} {params.cell(params.max_row, 2).value}")
    detail.auto_filter.ref = "A1:P4468"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    pending.auto_filter.ref = f"A1:F{pending.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 14，系列级参数 0，三方 0，仍未找到 26，待核 10，并入别名 0。口数按各自标题或各自列写入。同一页数字对不齐的整条待核，没有只删掉对不上的那一栏。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 14, 0, 0, 26, 10, 0)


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
