"""补 NET-02551 到 NET-02618 里还没有规格页的 50 条华为型号。

跳过已有规格的 18 条。只抄安装指南里点名该型号的小节，订货号冲突不硬选。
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
BATCH = "网络规格补采20261216-b39"
HW = "华为/HUAWEI"
DOC = "https://support.huawei.com/enterprise/zh/doc/EDOC1100278609/"
SKIPPED = {
    "NET-02555", "NET-02556", "NET-02559", "NET-02561", "NET-02562", "NET-02564",
    "NET-02565", "NET-02567", "NET-02576", "NET-02577", "NET-02578", "NET-02579",
    "NET-02581", "NET-02594", "NET-02595", "NET-02599", "NET-02604", "NET-02605",
}


def rows(*pairs: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return list(pairs)


def item(**kwargs):
    kwargs.setdefault("rack", None)
    kwargs.setdefault("fields", [])
    kwargs.setdefault("pdf", None)
    kwargs.setdefault("brand", HW)
    return kwargs


def exact(standard_id, model, slug, summary, basis, fields):
    return item(
        standard_id=standard_id, model=model, disposition="完全匹配", url=DOC + slug,
        source_name="华为", source_kind="官网", confidence="高", channel="官网",
        level="A", method="官网文档/型号精确匹配", note="官网规格页点名该型号。",
        basis=basis, summary=summary, fields=fields,
    )


def hold(standard_id, model, slug, basis):
    return item(standard_id=standard_id, model=model, disposition="待核", url=DOC + slug, basis=basis)


def miss(standard_id, model, basis, url=None):
    return item(standard_id=standard_id, model=model, disposition="仍未找到", url=url or DOC, basis=basis)


WRITTEN = [
    exact("NET-02557", "AC6003", "411606be",
          "最大物理端口是6个千兆电口加2个千兆Combo；最大功耗25.6瓦；交流内置，90到264伏",
          "小节型号栏是 AC6003。最大物理端口写 6 个 GE 电口加 2 个 GE Combo，最大功耗 25.6 瓦。没有抄 AC6003-8-8AP，也没有拆上下联。",
          rows(("接口", "端口", "最大物理端口：6个千兆电口加2个千兆Combo"),
               ("电源", "功耗", "最大功耗25.6瓦"),
               ("电源", "供电", "交流内置，输入90到264伏"))),
    exact("NET-02575", "AirEngine 5760-22W", "8a576893",
          "最大物理端口是1个2.5GE电口、4个千兆电口和1个10GE光口；最大功耗25.29瓦，不含USB和PoE OUT；PoE对外最大13.6瓦",
          "小节标题是 AirEngine 5760-22W。PoE 对外供电支持，最大 13.6 瓦。没有抄 AirEngine 5760-51。",
          rows(("接口", "端口", "最大物理端口：1个2.5GE电口，4个千兆电口，1个10GE光口"),
               ("电源", "功耗", "最大功耗25.29瓦，不含USB和PoE OUT"),
               ("电源", "对外供电", "PoE对外供电支持，最大13.6瓦"),
               ("无线", "射频", "2.4GHz 2x2，5GHz 4x4"))),
    exact("NET-02580", "AirEngine 5761-12W", "a947bc97",
          "最大物理端口是5个千兆电口；最大功耗13.1瓦，不含USB和PoE OUT；PoE对外最大11瓦",
          "小节标题是 AirEngine 5761-12W。PoE 对外供电支持，最大 11 瓦、距离 20 米。没有抄 5761-11、5761-11W、5761-21 或 AirEngine5761-12。",
          rows(("接口", "端口", "最大物理端口：5个千兆电口，10/100/1000自适应"),
               ("电源", "功耗", "最大功耗13.1瓦，不含USB和PoE OUT"),
               ("电源", "对外供电", "PoE对外供电支持，最大11瓦"),
               ("无线", "标准", "2.4GHz 802.11b/g/n/ax，5GHz 802.11a/n/ac/ax"))),
    exact("NET-02582", "AirEngine 5761R-11", "39ca190f",
          "最大物理端口是1个千兆电口；内置定向天线；最大功耗17.7瓦；200×200×69毫米",
          "小节标题是 AirEngine 5761R-11，射频接口写内置定向天线。没有抄 5761R-11E 的外置天线，也没有抄 5761RS-11。",
          rows(("接口", "端口", "最大物理端口：1个千兆电口"),
               ("天线", "类型", "内置定向天线"),
               ("电源", "功耗", "最大功耗17.7瓦"),
               ("结构", "尺寸", "200×200×69毫米"))),
    exact("NET-02583", "AirEngine 5761R-11E", "a7ae8cac",
          "最大物理端口是1个千兆电口；外置天线；最大功耗19.6瓦；200×200×69毫米",
          "小节标题是 AirEngine 5761R-11E，射频接口写外置天线，最大功耗 19.6 瓦。没有抄 5761R-11。",
          rows(("接口", "端口", "最大物理端口：1个千兆电口"),
               ("天线", "类型", "外置天线"),
               ("电源", "功耗", "最大功耗19.6瓦"),
               ("结构", "尺寸", "200×200×69毫米"))),
    exact("NET-02584", "AirEngine 5761RS-11", "d0a9bc3a",
          "最大物理端口是1个千兆电口；内置定向天线；最大功耗17.7瓦；200×200×69毫米",
          "小节标题是 AirEngine 5761RS-11。指标按这一节抄，没有用 5761R-11 或 5761R-11E 的小节代替。",
          rows(("接口", "端口", "最大物理端口：1个千兆电口"),
               ("天线", "类型", "内置定向天线"),
               ("电源", "功耗", "最大功耗17.7瓦"),
               ("结构", "尺寸", "200×200×69毫米"))),
    exact("NET-02585", "AirEngine 5761S-10W", "61798eb2",
          "最大物理端口是5个千兆电口；PoE对外供电不支持；最大功耗12瓦",
          "小节标题是 AirEngine 5761S-10W。PoE 对外供电写不支持。没有抄 5761-12W 的 13.1 瓦和对外供电。",
          rows(("接口", "端口", "最大物理端口：5个千兆电口"),
               ("电源", "对外供电", "PoE对外供电不支持"),
               ("电源", "功耗", "最大功耗12瓦"))),
    exact("NET-02586", "AirEngine 5761S-11", "8a4180e2",
          "最大物理端口是1个千兆电口；PoE对外供电不支持；最大功耗14.2瓦，不含USB",
          "小节标题是 AirEngine 5761S-11。没有抄 5761S-11W、5761S-12 或 5761S-13。",
          rows(("接口", "端口", "最大物理端口：1个千兆电口"),
               ("电源", "对外供电", "PoE对外供电不支持"),
               ("电源", "功耗", "最大功耗14.2瓦，不含USB"))),
    exact("NET-02587", "AirEngine 5761S-11W", "304eed2d",
          "最大物理端口是5个千兆电口；PoE对外供电不支持；最大功耗12.7瓦，不含USB",
          "小节标题是 AirEngine 5761S-11W。没有抄 5761-11W，也没有抄 5761S-10W 的 12 瓦。",
          rows(("接口", "端口", "最大物理端口：5个千兆电口"),
               ("电源", "对外供电", "PoE对外供电不支持"),
               ("电源", "功耗", "最大功耗12.7瓦，不含USB"))),
    exact("NET-02588", "AirEngine 5761S-12", "99a31aa3",
          "最大物理端口是1个千兆电口；PoE对外供电不支持；最大功耗14.6瓦，不含USB",
          "小节标题是 AirEngine 5761S-12。没有抄没有空格的 AirEngine5761-12，也没有抄 5761S-11 或 5761S-13。",
          rows(("接口", "端口", "最大物理端口：1个千兆电口"),
               ("电源", "对外供电", "PoE对外供电不支持"),
               ("电源", "功耗", "最大功耗14.6瓦，不含USB"))),
    exact("NET-02589", "AirEngine 5761S-13", "eea42a35",
          "最大物理端口是1个千兆电口；PoE对外供电不支持；最大功耗15.3瓦，不含USB",
          "小节标题是 AirEngine 5761S-13。没有抄 5761S-12 或 5761S-21。",
          rows(("接口", "端口", "最大物理端口：1个千兆电口"),
               ("电源", "对外供电", "PoE对外供电不支持"),
               ("电源", "功耗", "最大功耗15.3瓦，不含USB"))),
    exact("NET-02591", "AirEngine 5762-12SW", "14315189",
          "最大物理端口是2个千兆电口；PoE供电；最大功耗12瓦",
          "小节标题是 AirEngine 5762-12SW。没有抄已有规格的 5762S-12、5762S-12SW，也没有抄 5762S-11SW。",
          rows(("接口", "端口", "最大物理端口：2个千兆电口"),
               ("电源", "供电", "PoE，802.3af"),
               ("电源", "功耗", "最大功耗12瓦"))),
    exact("NET-02592", "AirEngine 5762S-11", "645ba506",
          "最大物理端口是1个千兆电口；PoE对外供电不支持；最大功耗10瓦",
          "小节标题是 AirEngine 5762S-11。没有抄 5762-12、5762S-11SW 或已有的 5762S-12。",
          rows(("接口", "端口", "最大物理端口：1个千兆电口"),
               ("电源", "对外供电", "PoE对外供电不支持"),
               ("电源", "功耗", "最大功耗10瓦"))),
    exact("NET-02593", "AirEngine 5762S-11SW", "e3c3b9c9",
          "最大物理端口是1个千兆电口；PoE供电；最大功耗11瓦",
          "小节标题是 AirEngine 5762S-11SW。没有抄 5762-12SW，也没有抄已有的 5762S-12SW。",
          rows(("接口", "端口", "最大物理端口：1个千兆电口"),
               ("电源", "供电", "PoE，802.3af"),
               ("电源", "功耗", "最大功耗11瓦"))),
    exact("NET-02596", "AirEngine 5762S-13W", "fa3f30a5",
          "最大物理端口是2个千兆电口；PoE对外供电不支持；最大功耗12瓦",
          "小节标题是 AirEngine 5762S-13W。没有抄没有空格的 AirEngine5762-13W。",
          rows(("接口", "端口", "最大物理端口：2个千兆电口"),
               ("电源", "对外供电", "PoE对外供电不支持"),
               ("电源", "功耗", "最大功耗12瓦"))),
    exact("NET-02597", "AirEngine 5763-11W", "4d4145e6",
          "最大物理端口是3个千兆电口；PoE对外供电不支持；最大功耗7.8瓦",
          "小节标题是 AirEngine 5763-11W。没有抄 5762 或 5761 的面板型号。",
          rows(("接口", "端口", "最大物理端口：3个千兆电口"),
               ("电源", "对外供电", "PoE对外供电不支持"),
               ("电源", "功耗", "最大功耗7.8瓦"))),
    exact("NET-02600", "AirEngine 6761-21E", "8f2b8069",
          "最大物理端口是1个2.5GE电口和1个10GE光口，电口和光口只能二选一；最大功耗22.6瓦，不含USB",
          "小节标题是 AirEngine 6761-21E。电口和光口按原文写二选一，没有拆成已配置上下联。没有抄 6761-21 或 6761-21T。",
          rows(("接口", "端口", "最大物理端口：1个2.5GE电口和1个10GE SFP+，二者只能二选一"),
               ("电源", "功耗", "最大功耗22.6瓦，不含USB"))),
    exact("NET-02602", "AirEngine 6761S-21", "91c0732",
          "最大物理端口是1个2.5GE电口和1个10GE光口，电口和光口只能二选一；最大功耗22.6瓦，不含USB",
          "小节标题是 AirEngine 6761S-21。没有抄 6761-21E，也没有抄 6761S-21T。",
          rows(("接口", "端口", "最大物理端口：1个2.5GE电口和1个10GE SFP+，二者只能二选一"),
               ("电源", "功耗", "最大功耗22.6瓦，不含USB"))),
    exact("NET-02603", "AirEngine 9700M", "f495b548",
          "官网型号栏是 AirEngine 9700-M；最大物理端口是2个40GE、12个万兆光口和16个千兆电口；最大功耗122.3瓦；主机描述写无电源",
          "小节型号栏是 AirEngine 9700-M，对应库内没有连字符的 AirEngine 9700M。没有抄 9700-M1、9700D-M 或已有的 9700S-S。",
          rows(("接口", "端口", "最大物理端口：2个40GE QSFP+，12个万兆SFP+，16个千兆电口"),
               ("电源", "功耗", "最大功耗122.3瓦"),
               ("电源", "供电", "可插拔电源；主机描述写无电源"))),
    exact("NET-02606", "AirEngine5762-12", "8a55c42a",
          "官网小节标题是 AirEngine 5762-12；最大物理端口是1个千兆电口；PoE对外供电不支持；最大功耗11瓦",
          "安装指南小节标题是 AirEngine 5762-12，对应库内没有空格的 AirEngine5762-12。没有抄 5762S-12 或 5762-12SW。",
          rows(("接口", "端口", "最大物理端口：1个千兆电口"),
               ("电源", "对外供电", "PoE对外供电不支持"),
               ("电源", "功耗", "最大功耗11瓦"))),
    exact("NET-02607", "AirEngine5762-13W", "8d380033",
          "官网小节标题是 AirEngine 5762-13W；最大物理端口是2个千兆电口；PoE对外供电不支持；最大功耗12瓦",
          "小节标题是 AirEngine 5762-13W。没有抄 5762S-13W，也没有把 PoE 对外供电写成支持。",
          rows(("接口", "端口", "最大物理端口：2个千兆电口"),
               ("电源", "对外供电", "PoE对外供电不支持"),
               ("电源", "功耗", "最大功耗12瓦"))),
    exact("NET-02608", "AirEngine5762-15HW", "135c9590",
          "最大物理端口是4个千兆电口加1个SFP；PoE对外供电不支持；最大功耗15.0瓦；供电写PoE光电混合缆",
          "订货号 50084984 和 50086101-001 两节的最大端口都是 4 个千兆电口加 1 个 SFP，最大功耗都是 15.0 瓦。没有抄 5773-23HW。",
          rows(("接口", "端口", "最大物理端口：4个千兆电口，1个SFP"),
               ("电源", "对外供电", "PoE对外供电不支持"),
               ("电源", "功耗", "最大功耗15.0瓦"),
               ("电源", "供电", "PoE光电混合缆"))),
    exact("NET-02609", "AirEngine5762-16W", "afc13b08",
          "官网小节标题是 AirEngine 5762-16W；最大物理端口是1个千兆电口；最大功耗17.1瓦，不含USB；内置蝶翼波智能天线",
          "小节标题是 AirEngine 5762-16W。没有抄 5762-13W 或 5762-15HW。",
          rows(("接口", "端口", "最大物理端口：1个千兆电口"),
               ("天线", "类型", "内置蝶翼波智能天线"),
               ("电源", "功耗", "最大功耗17.1瓦，不含USB"))),
    exact("NET-02612", "AirEngine6760R-51", "9d97d1e0",
          "官网型号是 AirEngine 6760R-51；智能天线；最大物理端口是1个5GE电口、1个千兆电口和1个10GE光口；最大功耗35.3瓦",
          "小节描述写智能天线。另一订货号 02353KCM-001 的最大端口和 35.3 瓦与这一节相同。没有抄 6760R-51E 的外置天线。",
          rows(("天线", "类型", "智能天线"),
               ("接口", "端口", "最大物理端口：1个5GE电口，1个千兆电口，1个10GE光口"),
               ("电源", "功耗", "最大功耗35.3瓦"),
               ("电源", "供电", "PoE"))),
    exact("NET-02613", "AirEngine6760R-51E", "49e805a",
          "官网型号是 AirEngine 6760R-51E；外置天线；最大物理端口是1个5GE电口、1个千兆电口和1个10GE光口；最大功耗35.3瓦",
          "小节描述写外置天线。另一订货号 02353KCN-001 的最大端口和 35.3 瓦与这一节相同。没有抄 6760R-51。",
          rows(("天线", "类型", "外置天线"),
               ("接口", "端口", "最大物理端口：1个5GE电口，1个千兆电口，1个10GE光口"),
               ("电源", "功耗", "最大功耗35.3瓦"),
               ("电源", "供电", "PoE"))),
    exact("NET-02614", "AirEngine6760-X1", "402baf76",
          "官网型号是 AirEngine 6760-X1；智能天线；最大物理端口是1个10GE电口、1个千兆电口和1个10GE光口；最大功耗39.9瓦，不含USB和IoT插卡",
          "小节描述写智能天线。另一订货号 02353GSJ-001 的最大端口和 39.9 瓦与这一节相同。没有抄 6760-X1E。",
          rows(("天线", "类型", "智能天线"),
               ("接口", "端口", "最大物理端口：1个10GE电口，1个千兆电口，1个10GE光口"),
               ("电源", "功耗", "最大功耗39.9瓦，不含USB和IoT插卡"))),
    exact("NET-02615", "AirEngine6760-X1E", "372c9fe0",
          "官网型号是 AirEngine 6760-X1E；外置天线；最大物理端口是1个10GE电口、1个千兆电口和1个10GE光口；最大功耗39.9瓦，不含USB和IoT插卡",
          "小节描述写外置天线。另一订货号 02353GSK-001 的最大端口和 39.9 瓦与这一节相同。没有抄 6760-X1。",
          rows(("天线", "类型", "外置天线"),
               ("接口", "端口", "最大物理端口：1个10GE电口，1个千兆电口，1个10GE光口"),
               ("电源", "功耗", "最大功耗39.9瓦，不含USB和IoT插卡"))),
    exact("NET-02617", "AirEngine8760R-X1", "499de35d",
          "官网型号是 AirEngine 8760R-X1；智能天线；最大物理端口是1个10GE电口、1个千兆电口和1个10GE光口；最大功耗53.2瓦，不含PoE OUT",
          "小节描述写智能天线，接口名有 GE/PoE_OUT。另一订货号 02353GSF-001 的最大端口和 53.2 瓦与这一节相同。没有抄 8760R-X1E。",
          rows(("天线", "类型", "智能天线"),
               ("接口", "端口", "最大物理端口：1个10GE电口，1个千兆电口，1个10GE光口；另有GE/PoE_OUT"),
               ("电源", "功耗", "最大功耗53.2瓦，不含PoE OUT"))),
    exact("NET-02618", "AirEngine8760R-X1E", "ae25ce5a",
          "官网型号是 AirEngine 8760R-X1E；外置天线，描述写独立第三射频；最大物理端口是1个10GE电口、1个千兆电口和1个10GE光口；最大功耗53.2瓦，不含PoE OUT",
          "小节描述写外置天线和独立第三射频。另一订货号 02353GSH-001 的最大端口和 53.2 瓦与这一节相同。没有抄 8760R-X1。",
          rows(("天线", "类型", "外置天线，描述写独立第三射频"),
               ("接口", "端口", "最大物理端口：1个10GE电口，1个千兆电口，1个10GE光口；另有GE/PoE_OUT"),
               ("电源", "功耗", "最大功耗53.2瓦，不含PoE OUT"))),
]

UNWRITTEN = [
    miss("NET-02551", "路由A1", "消费者站现有路由器目录没有标题点名路由A1的参数页。没有抄路由A1 Lite或路由A1畅享版。"),
    miss("NET-02552", "路由A1 Lite", "没有找到标题点名路由A1 Lite的官网参数页。没有抄路由A1。"),
    miss("NET-02553", "路由A1畅享版", "没有找到标题点名路由A1畅享版的官网参数页。没有抄路由A1。"),
    miss("NET-02554", "AC600EC-8", "WLAN硬件安装指南的控制器目录没有 AC600EC-8。没有抄 AC6003。"),
    miss("NET-02558", "AC6003-8-8AP", "控制器目录的型号栏是 AC6003，没有标题点名 AC6003-8-8AP 的小节。没有把 AC6003 抄过来。"),
    miss("NET-02560", "AC6005-8-PWR-8AP", "控制器目录有 AC6005-8 和 AC6005-8-PWR，没有点名 AC6005-8-PWR-8AP。没有抄已有的 AC6005。"),
    miss("NET-02563", "AC6605", "控制器目录没有单独的 AC6605 小节，只有已有规格的 AC6605-26-PWR。没有抄那一节。"),
    miss("NET-02566", "AC6800V", "控制器目录没有 AC6800V。没有抄已有的 AC6805。"),
    miss("NET-02568", "AD9430DN-12", "当前这份安装指南的中心AP目录没有 AD9430DN-12。没有抄带 FAT 或 24 的型号。"),
    miss("NET-02569", "AD9430DN-12-FAT", "当前这份安装指南没有 AD9430DN-12-FAT。没有抄 AD9430DN-12。"),
    miss("NET-02570", "AD9430DN-24", "当前这份安装指南没有 AD9430DN-24。没有抄 AD9430DN-12。"),
    miss("NET-02571", "AD9430DN-24-FAT", "当前这份安装指南没有 AD9430DN-24-FAT。没有抄 AD9430DN-24。"),
    miss("NET-02572", "AD9431DN-24X", "当前这份安装指南没有 AD9431DN-24X。没有抄 AD9430。"),
    miss("NET-02573", "AF23", "WLAN硬件安装指南目录没有 AF23。"),
    miss("NET-02574", "AirEngine 5760-10", "室内放装目录有 AirEngine 5760-51，没有 5760-10。没有抄已有的 5760-51。"),
    hold("NET-02590", "AirEngine 5761S-21", "1b4d993f",
         "订货号 02354VQL 的最大端口是 1 个 2.5GE 电口，订货号 02353XBP 的最大端口是 2 个千兆电口。两节冲突，不写入。"),
    hold("NET-02601", "AirEngine 6761-21T", "1c205d26",
         "订货号 02354VQH 的最大端口是 1 个 2.5GE 加 1 个千兆电口，订货号 02353XBQ 的最大端口是 2 个千兆电口。两节冲突，不写入。没有抄已有的 6761-21。"),
    hold("NET-02610", "AirEngine 5773-23HW", "24fe11b4",
         "两个订货号的最大端口都是 4 个千兆电口加 1 个光口，但最大功耗一节是 14.2 瓦、另一节是 13.1 瓦。不硬选。没有把带 P 的 5773-23WP 的对外供电抄过来。"),
    hold("NET-02611", "AirEngine 5773-23WP", "9b09829b",
         "订货号 50087135 的最大功耗是 15.9 瓦，50087135-001 和 50089769 是 14.7 瓦。端口都写 5 个千兆电口。功耗冲突，不写入。"),
    hold("NET-02616", "AirEngine6761S-21T", "f22e3c0a",
         "订货号 02354VQJ 的最大端口是 1 个 2.5GE 加 1 个千兆电口，订货号 02353XBR 的最大端口是 2 个千兆电口。两节冲突，不写入。没有抄 6761S-21。"),
    miss("NET-02598", "AirEngine 6760-51EI", "室内和室外目录都没有 AirEngine 6760-51EI。没有抄 6760R-51 或 6760R-51E。"),
]


def blob(row: dict) -> str:
    return (row.get("summary") or "") + "".join(value for _, _, value in row["fields"])


def check_lists() -> None:
    rows_all = WRITTEN + UNWRITTEN
    ids = [row["standard_id"] for row in rows_all]
    if len(ids) != len(set(ids)) or len(ids) != 50:
        raise RuntimeError(f"条数 {len(ids)}")
    expected = {f"NET-{number:05d}" for number in range(2551, 2619)} - SKIPPED
    if set(ids) != expected or SKIPPED & set(ids):
        raise RuntimeError("编号范围不对")
    text = {row["standard_id"]: blob(row) for row in WRITTEN}
    if "6个千兆电口" not in text["NET-02557"] or "8AP" in text["NET-02557"]:
        raise RuntimeError("AC6003")
    if "4个千兆电口" not in text["NET-02575"] or "5个千兆" in text["NET-02575"] or "13.6" not in text["NET-02575"]:
        raise RuntimeError("5760-22W")
    if "5个千兆电口" not in text["NET-02580"] or "13.1" not in text["NET-02580"] or "13.6" in text["NET-02580"]:
        raise RuntimeError("5761-12W")
    if "外置" in text["NET-02582"] or "19.6" in text["NET-02582"] or "17.7" not in text["NET-02582"]:
        raise RuntimeError("5761R-11")
    if "外置" not in text["NET-02583"] or "19.6" not in text["NET-02583"]:
        raise RuntimeError("5761R-11E")
    if "外置" in text["NET-02584"] or "19.6" in text["NET-02584"]:
        raise RuntimeError("5761RS-11")
    if "12瓦" not in text["NET-02585"] or "12.7" in text["NET-02585"] or "13.1" in text["NET-02585"] or "对外供电不支持" not in text["NET-02585"]:
        raise RuntimeError("5761S-10W")
    if "14.2" not in text["NET-02586"] or "14.6" in text["NET-02586"] or "15.3" in text["NET-02586"]:
        raise RuntimeError("5761S-11")
    if "12.7" not in text["NET-02587"] or "13.1" in text["NET-02587"] or "5个千兆" not in text["NET-02587"]:
        raise RuntimeError("5761S-11W")
    if "14.6" not in text["NET-02588"] or "14.2" in text["NET-02588"] or "15.3" in text["NET-02588"]:
        raise RuntimeError("5761S-12")
    if "15.3" not in text["NET-02589"] or "14.6" in text["NET-02589"]:
        raise RuntimeError("5761S-13")
    if "2个千兆电口" not in text["NET-02591"] or "11瓦" in text["NET-02591"] or "12瓦" not in text["NET-02591"]:
        raise RuntimeError("5762-12SW")
    if "10瓦" not in text["NET-02592"] or "11瓦" in text["NET-02592"] or "2个千兆" in text["NET-02592"]:
        raise RuntimeError("5762S-11")
    if "11瓦" not in text["NET-02593"] or "12瓦" in text["NET-02593"] or "2个千兆" in text["NET-02593"]:
        raise RuntimeError("5762S-11SW")
    if "2个千兆电口" not in text["NET-02596"] or "对外供电不支持" not in text["NET-02596"]:
        raise RuntimeError("5762S-13W")
    if "3个千兆" not in text["NET-02597"] or "7.8" not in text["NET-02597"]:
        raise RuntimeError("5763-11W")
    if "二选一" not in text["NET-02600"] or "21T" in text["NET-02600"]:
        raise RuntimeError("6761-21E")
    if "二选一" not in text["NET-02602"] or "21T" in text["NET-02602"] or "21E" in text["NET-02602"]:
        raise RuntimeError("6761S-21")
    if "9700-M" not in text["NET-02603"] or "M1" in text["NET-02603"] or "16个千兆" not in text["NET-02603"]:
        raise RuntimeError("9700M")
    if "11瓦" not in text["NET-02606"] or "12瓦" in text["NET-02606"] or "2个千兆" in text["NET-02606"]:
        raise RuntimeError("5762-12")
    if "2个千兆电口" not in text["NET-02607"] or "15.0" in text["NET-02607"]:
        raise RuntimeError("5762-13W")
    if "4个千兆电口" not in text["NET-02608"] or "15.0" not in text["NET-02608"] or "对外供电不支持" not in text["NET-02608"]:
        raise RuntimeError("5762-15HW")
    if "17.1" not in text["NET-02609"] or "蝶翼" not in text["NET-02609"] or "4个千兆" in text["NET-02609"]:
        raise RuntimeError("5762-16W")
    if "智能天线" not in text["NET-02612"] or "外置" in text["NET-02612"] or "35.3" not in text["NET-02612"]:
        raise RuntimeError("6760R-51")
    if "外置天线" not in text["NET-02613"] or "智能天线" in text["NET-02613"]:
        raise RuntimeError("6760R-51E")
    if "智能天线" not in text["NET-02614"] or "外置" in text["NET-02614"] or "39.9" not in text["NET-02614"]:
        raise RuntimeError("6760-X1")
    if "外置天线" not in text["NET-02615"] or "智能天线" in text["NET-02615"]:
        raise RuntimeError("6760-X1E")
    if "智能天线" not in text["NET-02617"] or "外置" in text["NET-02617"] or "第三" in text["NET-02617"] or "53.2" not in text["NET-02617"]:
        raise RuntimeError("8760R-X1")
    if "外置天线" not in text["NET-02618"] or "第三" not in text["NET-02618"] or "智能天线" in text["NET-02618"]:
        raise RuntimeError("8760R-X1E")
    counts = {}
    for row in rows_all:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        if row["fields"] and row["disposition"] != "完全匹配":
            raise RuntimeError(row["standard_id"])
        if row.get("note") and len(row["note"]) > 255:
            raise RuntimeError(row["model"])
    if counts != {"完全匹配": 29, "待核": 5, "仍未找到": 16}:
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
        device.downlink_ports = None
        device.uplink_ports = None
    db.flush()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        template_id, original_price, old_rack, alias = prices[row["standard_id"]]
        expect_rack = row["rack"] if row["rack"] is not None else old_rack
        if device.template_id != template_id or device.original_price != original_price or device.alias != alias:
            raise RuntimeError(row["standard_id"])
        if float(device.rack_units or 0) != float(expect_rack or 0):
            raise RuntimeError(row["standard_id"])
        if device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports:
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
    if detail.max_row != 1968 or detail.cell(1968, 2).value != "NET-02550" or detail.cell(1919, 2).value != "NET-02497":
        raise SystemExit(f"明细边界不对 {detail.max_row} {detail.cell(1968, 2).value}")
    if third_ws.max_row != 381 or pending.max_row != 183 or alias.max_row != 31:
        raise SystemExit("附表边界不对")
    tail = [detail.cell(1968, col).value for col in range(1, 17)]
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
    if detail.max_row != 2018 or detail.cell(1969, 2).value != "NET-02551" or detail.cell(2018, 2).value != "NET-02618":
        raise SystemExit(f"追加不对 {detail.max_row} {detail.cell(1969, 2).value} {detail.cell(2018, 2).value}")
    if [detail.cell(1968, col).value for col in range(1, 17)] != tail or third_added != 0 or pending_added != 5:
        raise SystemExit(f"数量不对 三方{third_added} 待核{pending_added}")
    if third_ws.max_row != 381 or pending.max_row != 188 or alias.max_row != 31:
        raise SystemExit("附表行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third_ws.auto_filter.ref = f"A1:H{third_ws.max_row}"
    pending.auto_filter.ref = f"A1:F{pending.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-02551 至 NET-02618 跳过已有规格的 18 条后这 50 条：完全匹配 29，系列级参数 0，三方 0，仍未找到 16，待核 5，并入别名 0。订货号冲突和相邻后缀没有混抄。")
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
