"""补 NET-02619 到 NET-02671 里还没有规格页的 50 条华为 AP。

跳过已有规格的 3 条。FAT、DC、-E、-S、-HD 只在页面点名时写入，订货号和相邻后缀不混抄。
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
BATCH = "网络规格补采20261216-b40"
HW = "华为/HUAWEI"
GUIDE = "https://support.huawei.com/enterprise/zh/doc/EDOC1100278609/"
EKIT = "https://support.huawei.com/enterprise/zh/doc/EDOC1100259379/"
INTRO = "https://support.huawei.com/enterprise/zh/doc/EDOC1100064370/4b64c2cb"
SKIPPED = {"NET-02621", "NET-02653", "NET-02666"}


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def item(**kwargs):
    kwargs.setdefault("rack", None)
    kwargs.setdefault("fields", [])
    kwargs.setdefault("pdf", None)
    kwargs.setdefault("brand", HW)
    kwargs.setdefault("downlink", None)
    kwargs.setdefault("uplink", None)
    return kwargs


def exact(standard_id, model, url, summary, basis, fields, downlink=None, uplink=None):
    return item(
        standard_id=standard_id, model=model, disposition="完全匹配", url=url,
        source_name="华为", source_kind="官网", confidence="高", channel="官网",
        level="A", method="官网文档/型号精确匹配", note="官网规格页点名该型号。",
        basis=basis, summary=summary, fields=fields, downlink=downlink, uplink=uplink,
    )


def radio(standard_id, model, summary, basis):
    return exact(
        standard_id, model, INTRO, summary, basis,
        rows(("无线", "规格", summary)),
    )


def hold(standard_id, model, url, basis):
    return item(standard_id=standard_id, model=model, disposition="待核", url=url, basis=basis)


def miss(standard_id, model, basis, url):
    return item(standard_id=standard_id, model=model, disposition="仍未找到", url=url, basis=basis)


WRITTEN = [
    exact("NET-02619", "AirEngine8760-X1-PRO", GUIDE + "3e9ad3cb",
          "最大物理端口是2个10GE电口加1个10GE光口；最大功耗55.0瓦，不含USB和IoT插卡；PoE对外供电不支持",
          "型号栏是 AirEngine 8760-X1-PRO。订货号 02353GSG 和 02353GSG-001 的最大端口、55.0 瓦这两行一致。没有抄室外的 8760R-X1 或 X1E。",
          rows(("接口", "端口", "最大物理端口：2个10GE电口，10M到10GE自适应；1个10GE光口，GE/10GE自适应"),
               ("电源", "功耗", "最大功耗55.0瓦，不含USB和IoT插卡"),
               ("电源", "对外供电", "PoE对外供电不支持"),
               ("结构", "尺寸", "220×220×61毫米"),
               ("天线", "类型", "智能天线"))),
    exact("NET-02620", "AirEngine9700D-M", GUIDE + "9a09462a",
          "24个千兆电口加4个万兆光口；交流110伏最大880瓦，交流220伏最大970瓦；基本高度43.6毫米，页面没有写U",
          "型号栏是 AirEngine 9700D-M，部件编码 02352YXA。电口说明写用于下行，光口没有写成上行，所以上下联口数留空。没有抄 9700-M1 或 9700-M。",
          rows(("接口", "端口", "24个千兆电口，支持802.3af/at；4个万兆SFP+光口"),
               ("电源", "功耗", "交流110伏最大880瓦，其中设备130瓦、PoE输出750瓦；交流220伏最大970瓦，其中设备130瓦、PoE输出840瓦"),
               ("结构", "尺寸", "基本尺寸442×420×43.6毫米，页面没有写U"))),
    radio("NET-02623", "AP1010SN",
          "802.11b/g/n，只写2.4G，组合发射功率27dBm；内置全向天线；PoE受电802.3af/at",
          "室内放装表单独一行是 AP1010SN。这一行没有端口数和整机功耗。没有抄 AP1010SN-FAT。"),
    radio("NET-02625", "AP1050DN-S",
          "802.11a/b/g/n/ac/ac Wave2，2.4G和5G都是20dBm；内置双频全向天线；PoE受电802.3af/at",
          "室内放装表单独一行是 AP1050DN-S。这一行没有端口数和整机功耗。"),
    exact("NET-02626", "AP163", GUIDE + "7acae873",
          "最大物理端口是1个千兆电口；最大功耗11瓦；PoE对外供电不支持；86×46×86毫米",
          "小节型号栏是 AP163，部件编码 50084976。最大端口是 1 个千兆电口。没有抄 AP165 的 2 个电口和 12 瓦。",
          rows(("接口", "端口", "最大物理端口：1个千兆电口"),
               ("电源", "功耗", "最大功耗11瓦"),
               ("电源", "对外供电", "PoE对外供电不支持"),
               ("结构", "尺寸", "86×46×86毫米"),
               ("存储", "闪存", "NAND FLASH 256MB"))),
    exact("NET-02627", "AP165", GUIDE + "ea75f5e2",
          "最大物理端口是2个千兆电口；最大功耗12瓦；PoE对外供电不支持；86×46×86毫米",
          "小节型号栏是 AP165，部件编码 50084979。最大端口是 2 个千兆电口，最大功耗 12 瓦。没有抄 AP163 的 1 个电口和 11 瓦。",
          rows(("接口", "端口", "最大物理端口：2个千兆电口"),
               ("电源", "功耗", "最大功耗12瓦"),
               ("电源", "供电", "PoE 802.3af"),
               ("电源", "对外供电", "PoE对外供电不支持"),
               ("结构", "尺寸", "86×46×86毫米"),
               ("存储", "闪存", "NAND FLASH 256MB"))),
    radio("NET-02629", "AP2010DN",
          "802.11a/b/g/n，同一时间仅工作在一个频段；2.4G 19dBm，5G 17dBm；内置全向天线；PoE受电802.3af/at",
          "室内面板表单独一行是 AP2010DN，并写明同一时间只工作在一个频段。没有端口数和整机功耗。"),
    radio("NET-02630", "AP2030DN",
          "802.11a/b/g/n/ac；2.4G 21dBm，5G 20dBm；内置全向天线；PoE受电802.3af/at",
          "室内面板表单独一行是 AP2030DN，受电写 802.3af/at。没有抄 AP2030DN-S 的仅 802.3af。"),
    radio("NET-02631", "AP2030DN-S",
          "802.11a/b/g/n/ac；2.4G 21dBm，5G 20dBm；内置全向天线；PoE受电仅802.3af",
          "室内面板表单独一行是 AP2030DN-S，受电只写 802.3af。没有抄 AP2030DN 的 af/at。"),
    radio("NET-02632", "AP2050DN",
          "802.11a/b/g/n/ac/ac Wave2；2.4G 21dBm，5G 20dBm；内置全向天线；PoE受电802.3af/at",
          "室内面板表单独一行是 AP2050DN。没有抄 AP2050DN-E 或 AP2050DN-S，也没有抄 AP2051DN。"),
    radio("NET-02633", "AP2050DN-E",
          "802.11a/b/g/n/ac/ac Wave2；2.4G 21dBm，5G 20dBm；内置全向天线；PoE受电802.3af/at",
          "室内面板表单独一行是 AP2050DN-E。指标按这一行抄，没有用 AP2050DN 或 AP2050DN-S 代替。"),
    radio("NET-02634", "AP2050DN-S",
          "802.11a/b/g/n/ac/ac Wave2；2.4G 21dBm，5G 20dBm；内置全向天线；PoE受电802.3af/at",
          "室内面板表单独一行是 AP2050DN-S。指标按这一行抄，没有用 AP2050DN 或 AP2050DN-E 代替。"),
    radio("NET-02635", "AP2051DN",
          "802.11a/b/g/n/ac/ac Wave2；2.4G 23dBm，5G 23dBm；内置智能天线；PoE受电802.3af/at",
          "室内面板表单独一行是 AP2051DN，天线写内置智能天线。没有抄 AP2051DN-L-S 的全向天线和 17dBm。"),
    radio("NET-02636", "AP2051DN-E",
          "802.11a/b/g/n/ac/ac Wave2；2.4G 23dBm，5G 23dBm；内置智能天线；PoE受电802.3af/at",
          "室内面板表单独一行是 AP2051DN-E。没有用 AP2051DN 或 AP2051DN-S 代替。"),
    radio("NET-02637", "AP2051DN-L-S",
          "802.11a/b/g/n/ac/ac Wave2；2.4G 21dBm，5G 17dBm；内置全向天线；PoE受电802.3af/at",
          "室内面板表单独一行是 AP2051DN-L-S，5G 是 17dBm，天线是内置全向。没有抄 AP2051DN 的智能天线。"),
    radio("NET-02638", "AP2051DN-S",
          "802.11a/b/g/n/ac/ac Wave2；2.4G 23dBm，5G 23dBm；内置智能天线；PoE受电802.3af/at",
          "室内面板表单独一行是 AP2051DN-S。没有用 AP2051DN 或 AP2051DN-L-S 代替。"),
    exact("NET-02639", "AP210", EKIT + "7b820758",
          "最大物理端口是1个千兆电口加1个百兆下行电口；最大功耗6.63瓦；PoE对外供电不支持",
          "坤灵硬件描述型号栏是 AP210。百兆口写明是下行口，千兆口没有写成上行，所以上下联口数留空。没有抄 AP230。",
          rows(("接口", "端口", "最大物理端口：1个千兆电口，支持PoE输入；1个百兆下行电口"),
               ("电源", "功耗", "最大功耗6.63瓦"),
               ("电源", "对外供电", "PoE对外供电不支持"),
               ("无线", "射频", "2.4G 2x2，5G 1x1"),
               ("结构", "尺寸", "86×26.5×120毫米"))),
    exact("NET-02640", "AP230", EKIT + "e5e692fb",
          "最大物理端口写明1个千兆上行电口和4个千兆下行电口，另有一对直通口；最大功耗11.5瓦，不含USB；PoE对外供电不支持",
          "坤灵硬件描述型号栏是 AP230。最大端口一行把千兆口分成上行和下行。直通口不计入上下联。没有抄 AP210。",
          rows(("接口", "端口", "最大物理端口：1个千兆上行电口，4个千兆下行电口，另有一对直通口"),
               ("电源", "功耗", "最大功耗11.5瓦，不含USB"),
               ("电源", "对外供电", "PoE对外供电不支持"),
               ("结构", "尺寸", "86×32.5×150毫米")),
          downlink="4个千兆电口", uplink="1个千兆电口"),
    exact("NET-02641", "AP263", GUIDE + "6336611f",
          "最大物理端口是2个千兆电口；最大功耗12瓦；PoE对外供电不支持；86×38×160毫米",
          "小节型号栏是 AP263，部件编码 50084981。没有抄 AP363 或 AP365。",
          rows(("接口", "端口", "最大物理端口：2个千兆电口"),
               ("电源", "功耗", "最大功耗12瓦"),
               ("电源", "对外供电", "PoE对外供电不支持"),
               ("结构", "尺寸", "86×38×160毫米"))),
    radio("NET-02643", "AP3010DN-AGN",
          "802.11a/b/g/n；2.4G 20dBm，5G 20dBm；内置全向天线；PoE受电802.3af/at",
          "室内放装表单独一行是 AP3010DN-AGN。没有抄 V2、FAT 或 DC。"),
    radio("NET-02645", "AP3010DN-V2",
          "802.11a/b/g/n/ac；2.4G 23dBm，5G 23dBm；内置全向天线；PoE受电802.3af/at",
          "室内放装表单独一行是 AP3010DN-V2。没有抄 AP3010DN-AGN、V2-DC 或 V2-FAT。"),
    radio("NET-02648", "AP3030DN",
          "802.11a/b/g/n/ac；2.4G 23dBm，5G 23dBm；内置全向天线；PoE受电802.3af/at",
          "室内放装表单独一行是 AP3030DN。没有抄 AP3030DN-FAT。"),
    radio("NET-02650", "AP3050DE",
          "802.11a/b/g/n/ac/ac Wave2；2.4G 20dBm，5G 20dBm；内置双频全向智能天线；PoE受电802.3af/at",
          "室内放装表单独一行是 AP3050DE。没有抄 AP4050DE。"),
    exact("NET-02651", "AP310", EKIT + "9e8f68e3",
          "最大物理端口是1个千兆电口；最大功耗11.48瓦，标注不含USB；PoE对外供电不支持；2.4G和5G都是1x1",
          "坤灵硬件描述型号栏是 AP310，描述写 1x1 双频。没有抄 AP330 的 2x2。闪存不记成内存。",
          rows(("接口", "端口", "最大物理端口：1个千兆电口"),
               ("电源", "功耗", "最大功耗11.48瓦，标注不含USB"),
               ("电源", "对外供电", "PoE对外供电不支持"),
               ("无线", "射频", "2.4G 1x1，5G 1x1"),
               ("存储", "闪存", "4MB NOR FLASH 加 128MB NAND FLASH"),
               ("结构", "尺寸", "200×200×45毫米"))),
    exact("NET-02652", "AP330", EKIT + "708109cf",
          "最大物理端口是1个千兆电口；最大功耗11.48瓦，标注不含USB；PoE对外供电不支持；2.4G和5G都是2x2",
          "坤灵硬件描述型号栏是 AP330，描述写 2x2 双频。没有抄 AP310 的 1x1。闪存不记成内存。",
          rows(("接口", "端口", "最大物理端口：1个千兆电口"),
               ("电源", "功耗", "最大功耗11.48瓦，标注不含USB"),
               ("电源", "对外供电", "PoE对外供电不支持"),
               ("无线", "射频", "2.4G 2x2，5G 2x2"),
               ("存储", "闪存", "4MB NOR FLASH 加 128MB NAND FLASH"),
               ("结构", "尺寸", "200×200×45毫米"))),
    exact("NET-02654", "AP363", GUIDE + "fd52f4bc",
          "最大物理端口是1个千兆电口；最大功耗10瓦；PoE对外供电不支持；直径180毫米、高35毫米",
          "小节型号栏是 AP363，部件编码 50084986。没有抄 AP365 的 11 瓦，也没有抄 AP263。",
          rows(("接口", "端口", "最大物理端口：1个千兆电口"),
               ("电源", "功耗", "最大功耗10瓦"),
               ("电源", "对外供电", "PoE对外供电不支持"),
               ("结构", "尺寸", "直径180毫米，高35毫米"))),
    exact("NET-02655", "AP365", GUIDE + "6dede92d",
          "最大物理端口是1个千兆电口；最大功耗11瓦；PoE对外供电不支持；直径180毫米、高35毫米",
          "小节型号栏是 AP365，部件编码 50084989。没有抄 AP363 的 10 瓦。",
          rows(("接口", "端口", "最大物理端口：1个千兆电口"),
               ("电源", "功耗", "最大功耗11瓦"),
               ("电源", "对外供电", "PoE对外供电不支持"),
               ("结构", "尺寸", "直径180毫米，高35毫米"))),
    radio("NET-02656", "AP4030DN",
          "802.11a/b/g/n/ac；2.4G 23dBm，5G 23dBm；内置全向天线；PoE受电802.3af/at",
          "室内放装表单独一行是 AP4030DN，5G 是 23dBm。没有抄 AP4030DN-E 的 25dBm，也没有抄 FAT 或 TN。"),
    radio("NET-02657", "AP4030DN-E",
          "802.11a/b/g/n/ac；2.4G 23dBm，5G 25dBm；内置全向天线；PoE受电802.3af/at",
          "室内放装表单独一行是 AP4030DN-E，5G 是 25dBm。没有抄 AP4030DN，也没有抄 AP4030DN-E-FAT。"),
    radio("NET-02660", "AP4030TN",
          "802.11a/b/g/n/ac；2.4G 23dBm，5G 23dBm；内置全向天线；PoE受电仅802.3at",
          "室内放装表单独一行是 AP4030TN，受电只写 802.3at。没有抄 AP4030DN。"),
    radio("NET-02661", "AP4050DE-B-S",
          "802.11a/b/g/n/ac/ac Wave2；2.4G 23dBm，5G 23dBm；内置双频全向智能天线；PoE受电802.3af/at",
          "室内放装表单独一行是 AP4050DE-B-S，组合功率是 23dBm。没有抄 AP4050DE-M 的 27dBm。"),
    radio("NET-02662", "AP4050DE-M",
          "802.11a/b/g/n/ac/ac Wave2；2.4G 27dBm，5G 27dBm；内置双频全向智能天线；PoE受电802.3af/at",
          "室内放装表单独一行是 AP4050DE-M，组合功率是 27dBm。没有用 AP4050DE-M-S 或 AP4050DE-B-S 代替。"),
    radio("NET-02663", "AP4050DE-M-S",
          "802.11a/b/g/n/ac/ac Wave2；2.4G 27dBm，5G 27dBm；内置双频全向智能天线；PoE受电802.3af/at",
          "室内放装表单独一行是 AP4050DE-M-S。指标按这一行抄，没有用 AP4050DE-M 代替。"),
    radio("NET-02664", "AP4050DN",
          "802.11a/b/g/n/ac/ac Wave2；2.4G 23dBm，5G 23dBm；内置双频全向天线；PoE受电802.3af/at",
          "室内放装表单独一行是 AP4050DN。没有抄 AP4050DN-E、AP4050DN-S，也没有抄已有规格的 AP4050DN-HD。"),
    radio("NET-02665", "AP4050DN-E",
          "802.11a/b/g/n/ac/ac Wave2；2.4G 23dBm，5G 23dBm；内置双频全向天线；PoE受电仅802.3at",
          "室内放装表单独一行是 AP4050DN-E，受电只写 802.3at。没有抄 AP4050DN 的 af/at，也没有抄 HD。"),
    radio("NET-02667", "AP4050DN-S",
          "802.11a/b/g/n/ac/ac Wave2；2.4G 23dBm，5G 23dBm；内置双频全向天线；PoE受电802.3af/at",
          "室内放装表单独一行是 AP4050DN-S。没有抄 AP4050DN-E 或已有规格的 AP4050DN-HD。"),
    radio("NET-02668", "AP4051DN",
          "802.11a/b/g/n/ac/ac Wave2；2.4G 23dBm，5G 23dBm；内置双频全向天线；PoE受电802.3af/at",
          "室内放装表单独一行是 AP4051DN。没有抄 AP4051DN-S 或 AP4051TN。"),
    radio("NET-02669", "AP4051DN-S",
          "802.11a/b/g/n/ac/ac Wave2；2.4G 23dBm，5G 23dBm；内置双频全向天线；PoE受电802.3af/at",
          "室内放装表单独一行是 AP4051DN-S。没有用 AP4051DN 或 AP4051TN 代替。"),
    radio("NET-02670", "AP4051TN",
          "802.11a/b/g/n/ac/ac Wave2，三射频；2.4G 23dBm，5G射频1是22dBm，5G射频2是23dBm；内置全向天线；PoE受电802.3af/at",
          "室内放装表单独一行是 AP4051TN，并写明三射频。没有抄 AP4051DN。"),
    radio("NET-02671", "AP4130DN",
          "802.11a/b/g/n/ac；2.4G 23dBm，5G 23dBm；外置双频合路天线；PoE受电802.3af/at",
          "室内放装表单独一行是 AP4130DN，天线写外置双频合路天线。没有抄内置天线的 AP4050DN。"),
]

UNWRITTEN = [
    miss("NET-02622", "AP100EC",
         "命令参考的类型清单里有 AP100EC，没有点名它的硬件小节。没有抄别的 EC 或 AP。",
         "https://support.huawei.com/enterprise/zh/doc/EDOC1100064377/22cc64dd"),
    miss("NET-02624", "AP1010SN-FAT",
         "产品页有这个后缀，型号表和硬件描述都没有点名 AP1010SN-FAT。没有抄 AP1010SN。",
         "https://support.huawei.com/enterprise/zh/wlan/ap1010sn-fat-pid-22070603"),
    miss("NET-02628", "AP200EC",
         "命令参考的类型清单里有 AP200EC，没有点名它的硬件小节。没有抄 AP2010DN。",
         "https://support.huawei.com/enterprise/zh/doc/EDOC1100064377/22cc64dd"),
    miss("NET-02642", "AP300EC",
         "命令参考的类型清单里有 AP300EC，没有点名它的硬件小节。没有抄 AP3010DN。",
         "https://support.huawei.com/enterprise/zh/doc/EDOC1100064377/22cc64dd"),
    miss("NET-02644", "AP3010DN-AGN-FAT",
         "产品页有这个后缀，型号表没有点名 AP3010DN-AGN-FAT。没有抄 AP3010DN-AGN。",
         "https://support.huawei.com/enterprise/zh/wlan/ap3010dn-agn-fat-pid-20977991"),
    hold("NET-02646", "AP3010DN-V2-DC",
         "https://detail.zol.com.cn/wireless_adapter/index1164320.shtml",
         "中关村在线把电源功率写成 10.2 瓦、重量 0.4 千克，工作温度写成 0±45℃。太平洋产品历史页把同一型号重量写成 0.4 克。两边对不上，不写入。没有抄 AP3010DN-V2。"),
    miss("NET-02647", "AP3010DN-V2-FAT",
         "产品页有这个后缀，型号表没有点名 AP3010DN-V2-FAT。没有抄 AP3010DN-V2 或 V2-DC。",
         "https://support.huawei.com/enterprise/zh/wlan/ap3010dn-v2-fat-pid-21587250"),
    miss("NET-02649", "AP3030DN-FAT",
         "产品页有这个后缀，型号表没有点名 AP3030DN-FAT。没有抄 AP3030DN。",
         "https://support.huawei.com/enterprise/zh/wlan/ap3030dn-fat-pid-21484384"),
    miss("NET-02658", "AP4030DN-E-FAT",
         "产品页有这个后缀，型号表没有点名 AP4030DN-E-FAT。没有抄 AP4030DN-E。",
         "https://support.huawei.com/enterprise/zh/wlan/ap4030dn-e-fat-pid-21949059"),
    miss("NET-02659", "AP4030DN-FAT",
         "产品页有这个后缀，型号表没有点名 AP4030DN-FAT。没有抄 AP4030DN。",
         "https://support.huawei.com/enterprise/zh/wlan/ap4030dn-fat-pid-21484382"),
]


def blob(row: dict) -> str:
    return (row.get("summary") or "") + "".join(value for _, _, value in row["fields"])


def check_lists() -> None:
    rows_all = WRITTEN + UNWRITTEN
    ids = [row["standard_id"] for row in rows_all]
    if len(ids) != len(set(ids)) or len(ids) != 50:
        raise RuntimeError(f"条数 {len(ids)}")
    expected = {f"NET-{number:05d}" for number in range(2619, 2672)} - SKIPPED
    if set(ids) != expected or SKIPPED & set(ids):
        raise RuntimeError("编号范围不对")
    text = {row["standard_id"]: blob(row) for row in WRITTEN}
    if "55.0" not in text["NET-02619"] or "8760R" in text["NET-02619"] or "X1E" in text["NET-02619"] or "53.2" in text["NET-02619"]:
        raise RuntimeError("8760-X1-PRO")
    if "24个千兆电口" not in text["NET-02620"] or "4个万兆" not in text["NET-02620"] or "M1" in text["NET-02620"] or "880瓦" not in text["NET-02620"]:
        raise RuntimeError("9700D-M")
    if "27dBm" not in text["NET-02623"] or "5G" in text["NET-02623"] or "FAT" in text["NET-02623"]:
        raise RuntimeError("AP1010SN")
    if "1个千兆电口" not in text["NET-02626"] or "11瓦" not in text["NET-02626"] or "12瓦" in text["NET-02626"] or "2个千兆" in text["NET-02626"]:
        raise RuntimeError("AP163")
    if "2个千兆电口" not in text["NET-02627"] or "12瓦" not in text["NET-02627"] or "11瓦" in text["NET-02627"]:
        raise RuntimeError("AP165")
    if "仅工作在一个频段" not in text["NET-02629"] or "19dBm" not in text["NET-02629"]:
        raise RuntimeError("AP2010DN")
    if "802.3af/at" not in text["NET-02630"] or "仅802.3af" in text["NET-02630"]:
        raise RuntimeError("AP2030DN")
    if "仅802.3af" not in text["NET-02631"] or "af/at" in text["NET-02631"]:
        raise RuntimeError("AP2030DN-S")
    if "21dBm" not in text["NET-02632"] or "23dBm" in text["NET-02632"] or "智能" in text["NET-02632"]:
        raise RuntimeError("AP2050DN")
    if "智能天线" not in text["NET-02635"] or "17dBm" in text["NET-02635"] or "全向天线" in text["NET-02635"]:
        raise RuntimeError("AP2051DN")
    if "17dBm" not in text["NET-02637"] or "智能" in text["NET-02637"] or "全向天线" not in text["NET-02637"]:
        raise RuntimeError("AP2051DN-L-S")
    if "百兆下行" not in text["NET-02639"] or "6.63" not in text["NET-02639"] or "4个千兆" in text["NET-02639"]:
        raise RuntimeError("AP210")
    if "4个千兆下行" not in text["NET-02640"] or "1个千兆上行" not in text["NET-02640"] or "11.5" not in text["NET-02640"]:
        raise RuntimeError("AP230")
    if "2个千兆电口" not in text["NET-02641"] or "12瓦" not in text["NET-02641"] or "10瓦" in text["NET-02641"]:
        raise RuntimeError("AP263")
    if "20dBm" not in text["NET-02643"] or "ac" in text["NET-02643"] or "V2" in text["NET-02643"]:
        raise RuntimeError("AP3010DN-AGN")
    if "/ac" not in text["NET-02645"] or "23dBm" not in text["NET-02645"] or "AGN" in text["NET-02645"] or "FAT" in text["NET-02645"]:
        raise RuntimeError("AP3010DN-V2")
    if "1x1" not in text["NET-02651"] or "2x2" in text["NET-02651"]:
        raise RuntimeError("AP310")
    if "2x2" not in text["NET-02652"] or "1x1" in text["NET-02652"]:
        raise RuntimeError("AP330")
    if "10瓦" not in text["NET-02654"] or "11瓦" in text["NET-02654"]:
        raise RuntimeError("AP363")
    if "11瓦" not in text["NET-02655"] or "10瓦" in text["NET-02655"]:
        raise RuntimeError("AP365")
    if "25dBm" not in text["NET-02657"] or "23dBm" not in text["NET-02657"]:
        raise RuntimeError("AP4030DN-E")
    if "25dBm" in text["NET-02656"] or "af/at" not in text["NET-02656"]:
        raise RuntimeError("AP4030DN")
    if "仅802.3at" not in text["NET-02660"] or "af/" in text["NET-02660"]:
        raise RuntimeError("AP4030TN")
    if "23dBm" not in text["NET-02661"] or "27dBm" in text["NET-02661"]:
        raise RuntimeError("AP4050DE-B-S")
    if "27dBm" not in text["NET-02662"] or "23dBm" in text["NET-02662"]:
        raise RuntimeError("AP4050DE-M")
    if "af/at" not in text["NET-02664"] or "HD" in text["NET-02664"] or "定向" in text["NET-02664"] or "仅802.3at" in text["NET-02664"]:
        raise RuntimeError("AP4050DN")
    if "仅802.3at" not in text["NET-02665"] or "af/" in text["NET-02665"] or "HD" in text["NET-02665"]:
        raise RuntimeError("AP4050DN-E")
    if "三射频" not in text["NET-02670"] or "22dBm" not in text["NET-02670"]:
        raise RuntimeError("AP4051TN")
    if "外置" not in text["NET-02671"] or "内置" in text["NET-02671"]:
        raise RuntimeError("AP4130DN")
    ap230 = next(row for row in WRITTEN if row["standard_id"] == "NET-02640")
    if ap230["downlink"] != "4个千兆电口" or ap230["uplink"] != "1个千兆电口":
        raise RuntimeError("AP230 ports")
    if any(row.get("downlink") or row.get("uplink") for row in WRITTEN if row["standard_id"] != "NET-02640"):
        raise RuntimeError("ports")
    counts = {}
    for row in rows_all:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        if row["fields"] and row["disposition"] != "完全匹配":
            raise RuntimeError(row["standard_id"])
        if row.get("note") and len(row["note"]) > 255:
            raise RuntimeError(row["model"])
        if "内存" in blob(row):
            raise RuntimeError(row["standard_id"])
    if counts != {"完全匹配": 40, "待核": 1, "仍未找到": 9}:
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
        prices[row["standard_id"]] = (device.template_id, device.original_price, device.rack_units, device.alias)
    kept = {}
    for skipped in SKIPPED:
        device = one(db, skipped)
        if not device.spec_product_id:
            raise RuntimeError(skipped)
        kept[skipped] = (device.spec_product_id, device.alias, device.template_id, device.original_price, device.rack_units)
    dump_database()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=device.manufacturer, series=device.series, model=device.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["source_name"], page_url=row["url"], collect_date="2026-12-16",
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"],
            pdf_filename=None,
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
        if row["rack"] is not None:
            device.rack_units = row["rack"]
        device.switching_cap_gbps = None
        device.downlink_ports = row["downlink"]
        device.uplink_ports = row["uplink"]
    db.flush()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        template_id, original_price, old_rack, alias = prices[row["standard_id"]]
        expect_rack = row["rack"] if row["rack"] is not None else old_rack
        if device.template_id != template_id or device.original_price != original_price or device.alias != alias:
            raise RuntimeError(row["standard_id"])
        if float(device.rack_units or 0) != float(expect_rack or 0):
            raise RuntimeError(row["standard_id"])
        if device.switching_cap_gbps is not None:
            raise RuntimeError(row["standard_id"])
        if device.downlink_ports != row["downlink"] or device.uplink_ports != row["uplink"]:
            raise RuntimeError(row["standard_id"])
    for skipped, snap in kept.items():
        device = one(db, skipped)
        if (device.spec_product_id, device.alias, device.template_id, device.original_price, device.rack_units) != snap:
            raise RuntimeError(skipped)
    for row in UNWRITTEN:
        device = one(db, row["standard_id"])
        if device.spec_product_id or device.alias != prices[row["standard_id"]][3]:
            raise RuntimeError(row["standard_id"])
    db.commit()


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    wb = load_workbook(EXCEL)
    detail, params, third_ws, pending, alias = wb["明细"], wb["参数明细"], wb["三方来源"], wb["待核"], wb["并入别名"]
    if detail.max_row != 2018 or detail.cell(2018, 2).value != "NET-02618" or detail.cell(1969, 2).value != "NET-02551":
        raise SystemExit(f"明细边界不对 {detail.max_row} {detail.cell(2018, 2).value}")
    if detail.cell(1968, 2).value != "NET-02550":
        raise SystemExit("上上批边界不对")
    if third_ws.max_row != 381 or pending.max_row != 188 or alias.max_row != 31:
        raise SystemExit("附表边界不对")
    tail = [detail.cell(2018, col).value for col in range(1, 17)]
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
        elif row["disposition"] == "待核":
            pending_added += 1
            excel_row = pending.max_row + 1
            for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row.get("url"), row["basis"]], 1):
                _put(pending, excel_row, col, cell)
    if detail.max_row != 2068 or detail.cell(2019, 2).value != "NET-02619" or detail.cell(2068, 2).value != "NET-02671":
        raise SystemExit(f"追加不对 {detail.max_row} {detail.cell(2019, 2).value} {detail.cell(2068, 2).value}")
    if [detail.cell(2018, col).value for col in range(1, 17)] != tail or third_added != 0 or pending_added != 1:
        raise SystemExit(f"数量不对 三方{third_added} 待核{pending_added}")
    if third_ws.max_row != 381 or pending.max_row != 189 or alias.max_row != 31:
        raise SystemExit("附表行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third_ws.auto_filter.ref = f"A1:H{third_ws.max_row}"
    pending.auto_filter.ref = f"A1:F{pending.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-02619 至 NET-02671 跳过已有规格的 3 条后这 50 条：完全匹配 40，系列级参数 0，三方 0，仍未找到 9，待核 1，并入别名 0。FAT、EC 和相邻后缀没有混抄。")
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
