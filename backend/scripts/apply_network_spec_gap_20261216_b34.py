"""补 NET-02243 到 NET-02294 这 50 条。

跳过已有规格的 K2、K2T。斐讯后缀和烽火系列列不混抄。
"""
from __future__ import annotations

import os
import subprocess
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
BATCH = "网络规格补采20261216-b34"
PH = "斐讯/PHICOMM"
FH = "烽火/FiberHome"
ZOL = "中关村在线"
PC = "太平洋电脑网"
SKIPPED = {"NET-02257", "NET-02260"}


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def item(**kwargs):
    kwargs.setdefault("rack", None)
    kwargs.setdefault("fields", [])
    kwargs.setdefault("brand", PH)
    return kwargs


def third(standard_id, model, url, summary, basis, fields, source=ZOL):
    note = "中关村在线参数页，低置信。" if source == ZOL else "太平洋电脑网参数页，低置信。"
    return item(
        standard_id=standard_id, model=model, disposition="三方", url=url,
        source_name=source, source_kind="三方", confidence="低", channel="三方",
        level="C", method="三方页面/型号精确匹配", note=note,
        basis=basis, summary=summary, fields=fields,
    )


def hold(standard_id, model, url, basis):
    return item(standard_id=standard_id, model=model, disposition="待核", url=url, basis=basis)


def miss(standard_id, model, basis, url=None, brand=PH):
    return item(standard_id=standard_id, model=model, disposition="仍未找到", url=url, basis=basis, brand=brand)


WRITTEN = [
    third("NET-02243", "FWR601", "https://product.pconline.com.cn/history/wireless_router/freecomm/c13854_c14632/",
          "单频 2.4GHz；最高 150Mbps；1 个百兆 WAN 加 4 个百兆 LAN；1 根外置天线",
          "太平洋列表里单独一张卡片点名斐讯通讯 FWR601。天线 1 根、增益 3dBi。没有抄 FWR601H 的 5dBi，也没有抄 FWR604H 的 2 根天线。",
          rows(("无线", "速率", "150Mbps；IEEE 802.11b/g/n；2.4GHz"),
               ("接口", "端口", "1个10/100Mbps WAN口，4个10/100Mbps LAN口"),
               ("天线", "配置", "天线1根，外置，3dBi")),
          PC),
    third("NET-02244", "FWR601H", "https://product.pconline.com.cn/wireless_router/freecomm/538570_detail.html",
          "单频 2.4GHz；最高 150Mbps；1 个百兆 WAN 加 4 个百兆 LAN；1 根外置天线",
          "太平洋参数页标题点名 FWR601H。天线 1 根、5dBi，尺寸 165×110×25mm。没有抄 FWR601 的 3dBi，也没有抄 FWR604H 的 2 根天线。未写成 U。",
          rows(("无线", "速率", "150Mbps；IEEE 802.11b/g/n；2.4GHz"),
               ("接口", "端口", "1个10/100Mbps WAN口，4个10/100Mbps LAN口"),
               ("天线", "配置", "天线1根，外置，5dBi"),
               ("结构", "尺寸", "165×110×25mm；DC 12V，0.5A")),
          PC),
    third("NET-02245", "FWR604H", "https://product.pconline.com.cn/history/wireless_router/freecomm/c13854_c14632/",
          "单频 2.4GHz；最高 150Mbps；1 个百兆 WAN 加 4 个百兆 LAN；2 根外置天线",
          "同一列表里另一张卡片点名斐讯 FWR604H。天线 2 根、5dBi。没有抄 FWR601 的 1 根和 3dBi，也没有抄 FWR601H 的尺寸。",
          rows(("无线", "速率", "150Mbps；IEEE 802.11b/g/n；2.4GHz"),
               ("接口", "端口", "1个10/100Mbps WAN口，4个10/100Mbps LAN口"),
               ("天线", "配置", "天线2根，外置全向，5dBi")),
          PC),
    third("NET-02246", "FWR701", "https://detail.zol.com.cn/wireless_router/phicomm/",
          "单频 2.4GHz；最高 300Mbps；1 个百兆 WAN 加 4 个百兆 LAN；2 根外置天线",
          "中关村在线列表卡片点名斐讯 FWR701。支持 WDS。没有抄 FWR601 的 150Mbps 和 1 根天线，也没有抄 FWR-706 的 QoS。",
          rows(("无线", "速率", "300Mbps；IEEE 802.11n/g/b；单频2.4GHz"),
               ("接口", "端口", "1个10/100Mbps WAN口，4个10/100Mbps LAN口"),
               ("天线", "配置", "天线2根，外置"),
               ("功能", "特性", "支持WDS无线桥接；支持WPS"))),
    third("NET-02247", "FWR-706", "https://detail.zol.com.cn/wireless_router/phicomm/",
          "单频 2.4–2.4835GHz；最高 300Mbps；1 个百兆 WAN 加 4 个百兆 LAN；2 根外置天线",
          "中关村在线列表卡片点名斐讯 FWR-706。页面写了 QoS。没有抄 FWR701 的 WDS，也没有抄 FWR601 的 150Mbps。",
          rows(("无线", "速率", "300Mbps；IEEE 802.11n/g/b；单频2.4-2.4835GHz"),
               ("接口", "端口", "1个10/100Mbps WAN口，4个10/100Mbps LAN口"),
               ("天线", "配置", "天线2根，外置"),
               ("功能", "特性", "支持QoS；支持WPS一键加密"))),
    third("NET-02251", "HGE604C", "https://product.pconline.com.cn/history/wireless_router/c13851_c14634/",
          "双频；最高 600Mbps；1 个百兆 WAN 加 4 个百兆 LAN；4 根外置天线",
          "太平洋列表卡片点名斐讯 HGE604C，产品类型是商用网关，标准含 802.11a。没有抄 HGE618 的 5dBi 和尺寸。",
          rows(("无线", "速率", "600Mbps；IEEE 802.11a/b/g/n；2.4GHz与5GHz；产品类型商用网关"),
               ("接口", "端口", "1个10/100Mbps WAN口，4个10/100Mbps LAN口"),
               ("天线", "配置", "天线4根，外置；页面未写增益")),
          PC),
    third("NET-02252", "HGE618", "https://product.pconline.com.cn/wireless_router/freecomm/645068_detail.html",
          "双频；最高 600Mbps；1 个百兆 WAN 加 4 个百兆 LAN；4 根外置天线",
          "太平洋参数页标题点名 HGE618。增益 5dBi，尺寸 200×141×28mm。标准是 802.11b/g/n，没有抄 HGE604C 的 802.11a。未写成 U。",
          rows(("无线", "速率", "600Mbps；IEEE 802.11b/g/n；2.4GHz，5GHz"),
               ("接口", "端口", "1个10/100Mbps WAN口，4个10/100Mbps LAN口"),
               ("天线", "配置", "天线4根，外置，5dBi"),
               ("结构", "尺寸", "200×141×28mm")),
          PC),
    third("NET-02254", "HGE718", "https://product.pconline.com.cn/wireless_router/freecomm/645570_detail.html",
          "双频；最高 300Mbps；1 个百兆 WAN 加 4 个百兆 LAN；4 根天线",
          "太平洋参数页标题点名 HGE718。速率按页面写 300Mbps，没有改成 733Mbps。尺寸 200×141×28mm。没有抄 HGE618 的 600Mbps 和 5dBi。",
          rows(("无线", "速率", "300Mbps；2.4GHz，5GHz；IEEE 802.11n/g/b/ac"),
               ("接口", "端口", "1个10/100Mbps WAN口，4个10/100Mbps LAN口"),
               ("天线", "配置", "天线4根"),
               ("结构", "尺寸", "200×141×28mm")),
          PC),
    third("NET-02255", "K1（PSG1208）", "https://detail.zol.com.cn/wireless_router/index1102410.shtml",
          "双频；最高 1200Mbps；1 个百兆 WAN 加 4 个百兆 LAN；4 根外置天线",
          "产品页标题点名斐讯 K1（PSG1208）。2.4G 300Mbps，5G 867Mbps，增益 5dBi。没有抄 K1S 的 VPN，也没有用 K1S 那一页。",
          rows(("无线", "速率", "1200Mbps；2.4GHz 300Mbps；5G 867Mbps"),
               ("接口", "端口", "1个10/100Mbps WAN口，4个10/100Mbps LAN口"),
               ("天线", "配置", "天线4根，外置，5dBi；不可拆卸"))),
    third("NET-02256", "K1S（PSG1208）", "https://detail.zol.com.cn/wireless_router/index1144146.shtml",
          "双频；最高 1200Mbps；1 个百兆 WAN 加 4 个百兆 LAN；4 根外置天线",
          "产品页标题点名斐讯 K1S（PSG1208）。页面写了 VPN 和内置防火墙。没有抄 K1 的 5dBi。页眉别名写成斐讯 K1，库内仍按两个型号分开，不并入。",
          rows(("无线", "速率", "1200Mbps；2.4GHz 300Mbps；5G 867Mbps"),
               ("接口", "端口", "1个10/100Mbps WAN口，4个10/100Mbps LAN口"),
               ("天线", "配置", "天线4根，外置；页面未写增益"),
               ("功能", "特性", "VPN支持；内置防火墙"))),
    third("NET-02258", "K2C（PSG1218）", "https://detail.zol.com.cn/1162/1161613/param.shtml",
          "双频；最高 1200Mbps；1 个百兆 WAN 加 3 个百兆 LAN；4 根外置天线",
          "参数页标题点名斐讯 K2C（PSG1218）。局域网是 3 个百兆口，尺寸 168×168×32mm。没有抄已有规格的 K2 那一页，也没有把 LAN 写成 4 个。",
          rows(("无线", "速率", "1200Mbps；2.4GHz 300Mbps；5G 867Mbps"),
               ("接口", "端口", "1个10/100Mbps WAN口，3个10/100Mbps LAN口"),
               ("天线", "配置", "天线4根，外置"),
               ("结构", "尺寸", "168×168×32mm"))),
    third("NET-02259", "K2P", "https://detail.zol.com.cn/wireless_router/index1176025.shtml",
          "最高 1267Mbps；2.4GHz 400Mbps；1 个千兆 WAN 加 4 个千兆 LAN；4 根外置天线",
          "产品页标题点名斐讯 K2P。有线是千兆口，尺寸 180×180×28mm。这一页没有写出 5G 的分速率，不补 867Mbps。没有抄 K2 或 K2C 的百兆口。",
          rows(("无线", "速率", "1267Mbps；2.4GHz 400Mbps"),
               ("接口", "端口", "1个10/100/1000Mbps WAN口，4个10/100/1000Mbps LAN口"),
               ("天线", "配置", "天线4根，外置高增益全向，不可拆卸"),
               ("结构", "尺寸", "180×180×28mm"))),
    third("NET-02261", "K3（AC3150）", "https://detail.zol.com.cn/1168/1167767/param.shtml",
          "最高 3167Mbps；1 个千兆 WAN 加 3 个千兆 LAN；8 根内置天线；1 个 USB 3.0",
          "参数页标题点名斐讯 K3（AC3150）。2.4G 1000Mbps，5G 2167Mbps，电源 12VDC / 4A。没有抄 K3C 的 1900Mbps 和 6 根天线。尺寸未写成 U。",
          rows(("无线", "速率", "3167Mbps；2.4G 1000Mbps；5G 2167Mbps"),
               ("接口", "端口", "1个10/100/1000Mbps WAN口，3个10/100/1000Mbps LAN口；1个USB 3.0接口"),
               ("天线", "配置", "天线8根，内置全向PCB阵列，不可拆卸"),
               ("电源", "供电", "12VDC / 4A；尺寸212×74×230.5mm"))),
    third("NET-02262", "K3C", "https://detail.zol.com.cn/wireless_router/index1179235.shtml",
          "最高 1900Mbps；2.4GHz 600Mbps；1 个千兆 WAN 加 3 个千兆 LAN；6 根内置天线",
          "产品页标题点名斐讯 K3C。页面只写了 2.4GHz 600Mbps，没有写出 5G 分速率。没有 USB。没有抄 K3 的 3167Mbps、8 根天线和 12V / 4A。",
          rows(("无线", "速率", "1900Mbps；2.4GHz 600Mbps"),
               ("接口", "端口", "1个10/100/1000Mbps WAN口，3个10/100/1000Mbps LAN口"),
               ("天线", "配置", "天线6根，内置全向PCB阵列，不可拆卸"),
               ("结构", "尺寸", "212×74×230.5mm；页面未写USB"))),
    third("NET-02263", "MT380A", "https://detail.zol.com.cn/wireless_router/index1099848.shtml",
          "4G 无线路由器；Wi-Fi 最高 150Mbps；4G 下行最高 150Mbps、上行最高 50Mbps",
          "产品页标题点名斐讯 MT380A。4G 速率按最高值留在文本里。页面没有写以太网口数量，不补 WAN/LAN。尺寸 110.9×62.9×18.7mm，未写成 U。",
          rows(("无线", "速率", "Wi-Fi最高150Mbps；4G上行最高50Mbps，下行最高150Mbps"),
               ("接口", "接口", "Micro USB口；页面未写以太网口数量"),
               ("无线", "制式", "TDD-LTE Band 38/39/40；TD-SCDMA Band 34/39；GSM Band 2/3/8"),
               ("结构", "尺寸", "110.9×62.9×18.7mm；内置全向天线"))),
    third("NET-02264", "PSG312", "https://product.pconline.com.cn/wireless_router/freecomm/643463_detail.html",
          "单频 2.4GHz；页面特性标 300Mbps；1 个百兆 WAN 加 4 个百兆 LAN；2 根天线",
          "太平洋参数页标题点名 PSG312。天线 2 根，尺寸 200×140×30mm。没有抄 PSG318 的 4 根天线和 5dBi。",
          rows(("无线", "速率", "页面特性标300Mbps；单频2.4GHz"),
               ("接口", "端口", "1个10/100Mbps WAN口，4个10/100Mbps LAN口"),
               ("天线", "配置", "天线2根"),
               ("结构", "尺寸", "200×140×30mm")),
          PC),
    third("NET-02265", "PSG318", "https://detail.zol.com.cn/1100/1099781/param.shtml",
          "单频；最高 300Mbps；1 个百兆 WAN 加 4 个百兆 LAN；4 根外置天线",
          "中关村在线参数页点名 PSG318。增益 5dBi，尺寸 200×140×30mm。没有抄 PSG312 的 2 根天线。",
          rows(("无线", "速率", "300Mbps；单频"),
               ("接口", "端口", "1个10/100Mbps WAN口，4个10/100Mbps LAN口"),
               ("天线", "配置", "天线4根，外置，5dBi，不可拆卸"),
               ("结构", "尺寸", "200×140×30mm"))),
    third("NET-02266", "PSG618", "https://product.pconline.com.cn/history/wireless_router/freecomm/list.shtml",
          "双频；合计 600Mbps，2.4G 300Mbps 加 5G 300Mbps；1 个百兆 WAN 加 4 个百兆 LAN；4 根内置天线",
          "太平洋列表卡片点名斐讯 PSG618，并写出 2.4G 与 5G 各 300Mbps。天线是内置。没有抄 HGE618 的外置 5dBi。",
          rows(("无线", "速率", "600Mbps；2.4G 300Mbps；5G 300Mbps；IEEE 802.11b/g/n"),
               ("接口", "端口", "1个10/100M自适应WAN口，4个10/100M自适应LAN口"),
               ("天线", "配置", "天线4根，内置")),
          PC),
    third("NET-02268", "PSG718", "https://product.pconline.com.cn/wireless_router/freecomm/645554_detail.html",
          "双频；最高 300Mbps；1 个百兆 WAN 加 4 个百兆 LAN；4 根天线",
          "太平洋参数页标题点名 PSG718。速率是 300Mbps，尺寸 200×140×30mm。没有抄 PSG712，也没有抄 HGE718 的 200×141×28mm。",
          rows(("无线", "速率", "300Mbps；2.4GHz，5GHz"),
               ("接口", "端口", "1个10/100Mbps WAN口，4个10/100Mbps LAN口"),
               ("天线", "配置", "天线4根"),
               ("结构", "尺寸", "200×140×30mm")),
          PC),
    third("NET-02269", "T1", "https://detail.zol.com.cn/wireless_router/index339873.shtml",
          "便携式；单频 2.4–2.4835GHz；最高 150Mbps；1 个百兆 WAN；1 根内置天线",
          "产品页标题点名斐讯 T1。页面只写了 1 个 WAN，没有 LAN 数量，不补 4 个 LAN。增益 2.5dBi，不充电时小于 4W。有 1 个 USB。",
          rows(("无线", "速率", "150Mbps；单频2.4-2.4835GHz"),
               ("接口", "端口", "1个10/100Mbps WAN口；1个USB接口；页面未写LAN口数量"),
               ("天线", "配置", "天线1根，内置，2.5dBi，不可拆卸"),
               ("电源", "功耗", "不充电时小于4W；AC 100-240V，0.3A，50-60Hz"))),
]

UNWRITTEN = [
    miss("NET-02248", "FWR734N", "中关村在线、太平洋和京东没有点名 FWR734N 的参数页。说明书站点不是这三家，不采用。没有抄 FWR-706。"),
    miss("NET-02249", "G27D125", "没有点名 G27D125 的官网或三方参数页。"),
    miss("NET-02250", "HEM302P", "太平洋列表只写了 2.4GHz、USB 2.0 和 2 根天线，没有速率和以太网口。不补端口。",
         "https://product.pconline.com.cn/history/wireless_router/freecomm/c14633/list_s5.shtml"),
    miss("NET-02253", "HGE712", "太平洋列表只写了 300Mbps、双频和 2 根天线，没有口数。不按 HGE718 补 4 个 LAN。",
         "https://product.pconline.com.cn/history/wireless_router/freecomm/c14633/list_s5.shtml"),
    hold("NET-02267", "PSG712", "https://product.pconline.com.cn/wireless_router/freecomm/613260_detail.html",
         "太平洋参数页写 750Mbps，中关村在线列表写 733Mbps，都点名 PSG712，口数都是 1 个百兆 WAN 加 4 个百兆 LAN、2 根天线。速率冲突，不落库。中关村在线：https://detail.zol.com.cn/wireless_router/phicomm/"),
    miss("NET-02270", "Fengine FR2600", "官网停产清单点名 FR2600，没有口数和容量。不把替代型号 FR2610-420 的规格抄过来。",
         "https://www.fiberhome.com/cptz/20251030/47485.html", FH),
    miss("NET-02271", "Fengine FR7600", "没有点名 FR7600 的规格页。", brand=FH),
    miss("NET-02272", "Fengine FR8600", "没有点名 FR8600 的规格页。", brand=FH),
    miss("NET-02273", "FengineFR3600", "没有点名中间不带空格的 FengineFR3600。带空格的其它 FR 型号对不上，不落库。", brand=FH),
    miss("NET-02274", "Fengine FWL-2300", "没有点名 Fengine FWL-2300 的规格页。没有抄 FWL-2300AP。", brand=FH),
    miss("NET-02275", "FengineFWL-2300AP", "没有点名 FengineFWL-2300AP 的规格页。没有抄 FWL-2300。", brand=FH),
    miss("NET-02276", "FONST 1000", "官网列的是 FONST 1000 A5、U1、U2 等子型号，没有单独的 FONST 1000 规格列。",
         "https://www.fiberhome.com/FONST1000Axlcp6.html", FH),
    miss("NET-02277", "AN5516-06", "停产公告列的是 AN5516-04，新闻稿写的是 AN5516-01。没有点名 AN5516-06 的槽位和高度。",
         "https://fiberhome.com/cptz/20260727/48224.html", FH),
    miss("NET-02278", "CiTRANS 610A", "官网产品页只写了远端接入定位，没有口数、容量或高度。停售公告是单盘，不记成整机端口。",
         "https://fiberhome.com/zhjrcp22/20230103/42912.html", FH),
    miss("NET-02279", "CiTRANS 615A", "停产公告把 615A、615U 和 620 放在一起，单盘是选配，没有 615A 自己的容量列。",
         "https://fiberhome.com/u/cms/www/202501/20083026pqkn.pdf", FH),
    miss("NET-02280", "CiTRANS 620A", "停售公告点名 620A 的板卡，没有 620A 整机的独立规格列。不抄 620E。",
         "https://fiberhome.com/cptz/20250630/47377.html", FH),
    miss("NET-02281", "CiTRANS 640", "停维公告只写替代关系是 CiTRANS 650，没有 640 自己的槽位或容量。",
         "https://fiberhome.com/cptz/20261020/48597.html", FH),
    miss("NET-02282", "CiTRANS 650", "规格书写的是 650U2、650U3、650U5。640G 是系列最大能力，没有单独的 CiTRANS 650 列。",
         "https://en.fiberhome.com/u/cms/fhgj/202401/03121902ioko.pdf", FH),
    miss("NET-02283", "CiTRANS 660", "官网产品页只说明是定制承载以太网交换机，没有口数或容量。",
         "https://fiberhome.com/CENcp/20230927/45005.html", FH),
    miss("NET-02284", "CiTRANS 680", "停售公告点名 CiTRANS 680，替代写成 690E，没有 680 的规格列。",
         "https://fiberhome.com/cptz/20211213/41690.html", FH),
    miss("NET-02285", "CiTRANS 690", "页面容量 12.8Tbit/s 写在 CiTRANS 690 U30 上。U10、U20、U30 没有独立列对上不带后缀的 690。",
         "https://en.fiberhome.com/TransportNetworkSPN/20240118/46004.html", FH),
    miss("NET-02286", "Fengine FIS5000", "停产清单点名 FIS5000 系列。停服表是 FIS5000-4G1F 和 2G1F，不是这一行的整机列。",
         "https://www.fiberhome.com/cptz/20240930/47372.html", FH),
    miss("NET-02287", "Fengine S1800百兆", "停产清单写的是 S1800-M，不是 S1800百兆。没有百兆口数页。",
         "https://www.fiberhome.com/cptz/20251030/47485.html", FH),
    miss("NET-02288", "Fengine S1800千兆", "没有点名 S1800千兆的规格页。没有把百兆行的口径抄过来。", brand=FH),
    miss("NET-02289", "Fengine S2800", "停产清单点名 S2800，没有口数。不抄 S2800-26T-C-PE-AC 的端口和 PoE。",
         "https://www.fiberhome.com/cptz/20251030/47485.html", FH),
    miss("NET-02290", "Fengine S2800-26T-C-PE-AC", "没有官网或允许的三方页单独列出带 -AC 的这一列。经销商通栏把 PoE 和供电写在多列上，不采用。也不抄不带 PoE 的 S2800。", brand=FH),
    miss("NET-02291", "Fengine S3800", "停产清单点名 S3800，没有口数。停服公告没有这一整机的规格列。",
         "https://www.fiberhome.com/cptz/20251030/47485.html", FH),
    miss("NET-02292", "Fengine S4800", "停产清单点名 S4800。系列规格书列的是 S4800-28T-GF 等子型号，没有不带后缀的 S4800 列。",
         "https://www.fiberhome.com/cptz/20251030/47485.html", FH),
    miss("NET-02293", "Fengine S5800", "官网系列页列的是 S5800-28T-X、28F-X、52T-X、52F-X，没有不带后缀的 S5800 列。4K VLAN 不抄到这一行。",
         "https://www.fiberhome.com/jhj/20221230/42801.html", FH),
    miss("NET-02294", "Fengine S7800", "官网系列页列的是 S7800-03、S7800-08、S7800-12。停产清单是 S7800-03E。没有不带后缀的 S7800 列。",
         "https://www.fiberhome.com/jhj2222222/20221230/44163.html", FH),
]


def blob(row) -> str:
    parts = [row.get("summary") or ""]
    parts.extend(value for _section, _name, value in row["fields"])
    return "\n".join(parts)


def check_lists() -> None:
    rows_all = WRITTEN + UNWRITTEN
    ids = [row["standard_id"] for row in rows_all]
    expected = {f"NET-{i:05d}" for i in range(2243, 2295)} - SKIPPED
    if len(ids) != 50 or set(ids) != expected or SKIPPED & set(ids):
        raise RuntimeError("范围不对")
    text = {row["standard_id"]: blob(row) for row in rows_all}
    url = {row["standard_id"]: row.get("url") or "" for row in rows_all}
    if "3dBi" not in text["NET-02243"] or "天线1根" not in text["NET-02243"] or "5dBi" in text["NET-02243"] or "天线2根" in text["NET-02243"]:
        raise RuntimeError("FWR601 抄了 601H 或 604H")
    if "5dBi" not in text["NET-02244"] or "165×110×25" not in text["NET-02244"] or "3dBi" in text["NET-02244"] or "天线2根" in text["NET-02244"]:
        raise RuntimeError("FWR601H 抄了 601 或 604H")
    if "天线2根" not in text["NET-02245"] or "5dBi" not in text["NET-02245"] or "3dBi" in text["NET-02245"] or "天线1根" in text["NET-02245"] or "165×110" in text["NET-02245"]:
        raise RuntimeError("FWR604H 抄了 601")
    if "300Mbps" not in text["NET-02246"] or "WDS" not in text["NET-02246"] or "QoS" in text["NET-02246"] or "150Mbps" in text["NET-02246"]:
        raise RuntimeError("FWR701 抄了 706 或 601")
    if "QoS" not in text["NET-02247"] or "WDS" in text["NET-02247"] or "150Mbps" in text["NET-02247"]:
        raise RuntimeError("FWR-706 抄了 701")
    if "802.11a" not in text["NET-02251"] or "商用网关" not in text["NET-02251"] or "5dBi" in text["NET-02251"] or "200×141" in text["NET-02251"]:
        raise RuntimeError("HGE604C 抄了 618")
    if "5dBi" not in text["NET-02252"] or "200×141×28" not in text["NET-02252"] or "802.11a" in text["NET-02252"] or "内置" in text["NET-02252"]:
        raise RuntimeError("HGE618 抄了 604C 或 618 的内置天线")
    if "300Mbps" not in text["NET-02254"] or "200×141×28" not in text["NET-02254"] or "600Mbps" in text["NET-02254"] or "5dBi" in text["NET-02254"] or "733" in text["NET-02254"]:
        raise RuntimeError("HGE718 抄了 618 或 712 的速率")
    if "5dBi" not in text["NET-02255"] or "1200Mbps" not in text["NET-02255"] or "VPN" in text["NET-02255"] or "1144146" in url["NET-02255"]:
        raise RuntimeError("K1 抄了 K1S")
    if "VPN" not in text["NET-02256"] or "5dBi" in text["NET-02256"] or "1102410" in url["NET-02256"]:
        raise RuntimeError("K1S 抄了 K1")
    if "3个10/100Mbps LAN口" not in text["NET-02258"] or "168×168×32" not in text["NET-02258"] or "4个10/100Mbps LAN口" in text["NET-02258"] or "1140233" in url["NET-02258"] or "1267" in text["NET-02258"]:
        raise RuntimeError("K2C 抄了 K2 或 K2P")
    if "1267Mbps" not in text["NET-02259"] or "400Mbps" not in text["NET-02259"] or "1000Mbps" not in text["NET-02259"] or "867Mbps" in text["NET-02259"] or "3个10/100Mbps" in text["NET-02259"]:
        raise RuntimeError("K2P 抄了 K2C 或补了 5G")
    if "3167Mbps" not in text["NET-02261"] or "USB 3.0" not in text["NET-02261"] or "天线8根" not in text["NET-02261"] or "12VDC" not in text["NET-02261"] or "1900Mbps" in text["NET-02261"] or "天线6根" in text["NET-02261"]:
        raise RuntimeError("K3 抄了 K3C")
    if "1900Mbps" not in text["NET-02262"] or "600Mbps" not in text["NET-02262"] or "天线6根" not in text["NET-02262"] or "USB 3.0" in text["NET-02262"] or "1个USB" in text["NET-02262"] or "3167" in text["NET-02262"] or "天线8根" in text["NET-02262"] or "12V" in text["NET-02262"]:
        raise RuntimeError("K3C 抄了 K3")
    if "4G" not in text["NET-02263"] or "50Mbps" not in text["NET-02263"] or "110.9" not in text["NET-02263"] or "4个10/100Mbps LAN" in text["NET-02263"] or "2.5dBi" in text["NET-02263"]:
        raise RuntimeError("MT380A 补了以太网或抄了 T1")
    if "天线2根" not in text["NET-02264"] or "5dBi" in text["NET-02264"] or "天线4根" in text["NET-02264"]:
        raise RuntimeError("PSG312 抄了 318")
    if "5dBi" not in text["NET-02265"] or "天线4根" not in text["NET-02265"] or "天线2根" in text["NET-02265"]:
        raise RuntimeError("PSG318 抄了 312")
    if "内置" not in text["NET-02266"] or "5G 300Mbps" not in text["NET-02266"] or "5dBi" in text["NET-02266"] or "外置" in text["NET-02266"]:
        raise RuntimeError("PSG618 抄了 HGE618")
    if text["NET-02267"] or "750Mbps" not in next(row["basis"] for row in rows_all if row["standard_id"] == "NET-02267") or "733Mbps" not in next(row["basis"] for row in rows_all if row["standard_id"] == "NET-02267"):
        raise RuntimeError("PSG712 不该落库")
    if "300Mbps" not in text["NET-02268"] or "200×140×30" not in text["NET-02268"] or "750" in text["NET-02268"] or "733" in text["NET-02268"] or "141×28" in text["NET-02268"]:
        raise RuntimeError("PSG718 抄了 712 或 718 的尺寸")
    if "2.5dBi" not in text["NET-02269"] or "小于4W" not in text["NET-02269"] or "4个10/100Mbps LAN" in text["NET-02269"] or "页面未写LAN" not in text["NET-02269"]:
        raise RuntimeError("T1 补了 LAN")
    counts = {}
    for row in rows_all:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        if row["rack"] is not None:
            raise RuntimeError(row["standard_id"])
        if row["brand"] not in {PH, FH}:
            raise RuntimeError(row["standard_id"])
        if row["standard_id"] >= "NET-02270" and row["brand"] != FH:
            raise RuntimeError(row["standard_id"])
        if row["standard_id"] < "NET-02270" and row["brand"] != PH:
            raise RuntimeError(row["standard_id"])
        if row["fields"] and row["disposition"] != "三方":
            raise RuntimeError(row["standard_id"])
        if row.get("note") and len(row["note"]) > 255:
            raise RuntimeError(row["model"])
    if counts != {"三方": 20, "仍未找到": 29, "待核": 1}:
        raise RuntimeError(counts)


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
    prices = {}
    for row in WRITTEN + UNWRITTEN:
        device = one(db, row["standard_id"])
        if device.model != row["model"] or device.manufacturer != row["brand"] or device.spec_product_id or device.is_archived:
            raise RuntimeError(f"{row['standard_id']} 不能写 {device.model!r} {device.manufacturer!r}")
        prices[row["standard_id"]] = (device.template_id, device.original_price, device.rack_units)
    kept = {}
    for skipped in SKIPPED:
        device = one(db, skipped)
        if not device.spec_product_id:
            raise RuntimeError(skipped)
        kept[skipped] = (device.spec_product_id, device.alias, device.template_id, device.original_price, device.spec_summary)
    dump_database()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=device.manufacturer, series=device.series, model=device.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["source_name"], page_url=row["url"], collect_date="2026-12-16",
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"],
        )
        db.add(spec)
        db.flush()
        for index, (section, name, value) in enumerate(row["fields"]):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        device.spec_product_id = spec.id
        device.spec_match_method = row["method"]
        device.source_level = row["level"]
        device.source_url = row["url"]
        device.evidence_file = None
        device.spec_summary = row["summary"]
        device.switching_cap_gbps = None
        device.downlink_ports = None
        device.uplink_ports = None
    db.flush()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        template_id, original_price, old_rack = prices[row["standard_id"]]
        if device.template_id != template_id or device.original_price != original_price or float(device.rack_units or 0) != float(old_rack or 0):
            raise RuntimeError(row["standard_id"])
        if device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports:
            raise RuntimeError(row["standard_id"])
    for skipped, snap in kept.items():
        device = one(db, skipped)
        if (device.spec_product_id, device.alias, device.template_id, device.original_price, device.spec_summary) != snap:
            raise RuntimeError(skipped)
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, third_ws, pending, alias = wb["明细"], wb["参数明细"], wb["三方来源"], wb["待核"], wb["并入别名"]
    if detail.max_row != 1718 or detail.cell(1718, 2).value != "NET-02242" or detail.cell(1669, 2).value != "NET-02193":
        raise SystemExit("明细边界不对")
    if third_ws.max_row != 356 or pending.max_row != 168 or alias.max_row != 31:
        raise SystemExit("附表边界不对")
    tail = [detail.cell(1718, col).value for col in range(1, 17)]
    existing = {detail.cell(row, 2).value for row in range(2, detail.max_row + 1)}
    third_added = pending_added = 0
    for row in sorted(WRITTEN + UNWRITTEN, key=lambda item: int(item["standard_id"].split("-")[1])):
        if row["standard_id"] in existing or row["standard_id"] in SKIPPED:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        excel_row = detail.max_row + 1
        values = [
            "网络", row["standard_id"], row["brand"], row["model"], row["disposition"], row["model"], "",
            row.get("url"), None, len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
            row.get("confidence"), row.get("source_kind"), row.get("source_name"),
            None if written else row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, excel_row, col, value)
        if written:
            for section, name, value in row["fields"]:
                excel_row = params.max_row + 1
                for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["disposition"], section, name, value], 1):
                    _put(params, excel_row, col, cell)
        if row["disposition"] == "三方":
            third_added += 1
            excel_row = third_ws.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["source_name"], row["url"], "低", row["basis"]], 1):
                _put(third_ws, excel_row, col, cell)
        elif row["disposition"] == "待核":
            pending_added += 1
            excel_row = pending.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row.get("url"), row["basis"]], 1):
                _put(pending, excel_row, col, cell)
    if detail.max_row != 1768 or detail.cell(1719, 2).value != "NET-02243" or detail.cell(1768, 2).value != "NET-02294":
        raise SystemExit(f"追加不对 {detail.max_row} {detail.cell(1719, 2).value} {detail.cell(1768, 2).value}")
    if [detail.cell(1718, col).value for col in range(1, 17)] != tail or third_added != 20 or pending_added != 1:
        raise SystemExit(f"数量不对 三方{third_added} 待核{pending_added}")
    if third_ws.max_row != 376 or pending.max_row != 169 or alias.max_row != 31:
        raise SystemExit("附表行数不对")
    if any(detail.cell(row, 2).value in SKIPPED for row in range(1719, 1769)):
        raise SystemExit("跳过的型号被写进明细")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third_ws.auto_filter.ref = f"A1:H{third_ws.max_row}"
    pending.auto_filter.ref = f"A1:F{pending.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-02243 至 NET-02294 这 50 条：完全匹配 0，系列级参数 0，三方 20，仍未找到 29，待核 1，并入别名 0。K2 与 K2T 已跳过。斐讯后缀和烽火系列列没有混抄。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)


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
