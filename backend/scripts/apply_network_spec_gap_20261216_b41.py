"""补 NET-02672 到 NET-02721 里还没有规格页的 50 条华为 AP。

FAT 和没被点名的后缀不抄基型号。AP4130DN 已在上一批写入，这里不改。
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
BATCH = "网络规格补采20261216-b41"
HW = "华为/HUAWEI"
INTRO = "https://support.huawei.com/enterprise/zh/doc/EDOC1100064370/4b64c2cb"
GUIDE = "https://support.huawei.com/enterprise/zh/doc/EDOC1100511818/ca86a751"
ANT = "https://support.huawei.com/enterprise/zh/doc/EDOC1000062973/beabf825"
ZOL_C = "https://detail.zol.com.cn/1204/1203524/param.shtml"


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


def exact(standard_id, model, url, summary, basis, fields):
    return item(
        standard_id=standard_id, model=model, disposition="完全匹配", url=url,
        source_name="华为", source_kind="官网", confidence="高", channel="官网",
        level="A", method="官网文档/型号精确匹配", note="官网规格页点名该型号。",
        basis=basis, summary=summary, fields=fields,
    )


def radio(standard_id, model, summary, basis):
    return exact(standard_id, model, INTRO, summary, basis, rows(("无线", "规格", summary)))


def third(standard_id, model, url, summary, basis, fields):
    return item(
        standard_id=standard_id, model=model, disposition="三方", url=url,
        source_name="中关村在线", source_kind="三方", confidence="低", channel="三方",
        level="C", method="三方页面/型号精确匹配", note="三方页面点名该型号，置信度低。",
        basis=basis, summary=summary, fields=fields,
    )


def miss(standard_id, model, basis):
    return item(standard_id=standard_id, model=model, disposition="仍未找到", url=INTRO, basis=basis)


WRITTEN = [
    radio("NET-02673", "AP4151DN",
          "802.11a/b/g/n/ac/ac Wave2；2.4G 23dBm，5G 23dBm；外置双频合路天线；PoE受电802.3af/at",
          "室内放装表单独一行是 AP4151DN。没有抄上一批已写入的 AP4130DN，也没有抄 FAT。"),
    radio("NET-02674", "AP430-E",
          "802.11a/b/g/n/ac；2.4G 23dBm，5G 23dBm；内置全向天线；PoE受电802.3af/at",
          "室内放装表单独一行是 AP430-E。这一行没有端口数和整机功耗。"),
    radio("NET-02675", "AP5010DN-AGN",
          "802.11a/b/g/n；2.4G 20dBm，5G 20dBm；内置全向天线；PoE受电802.3af/at",
          "室内放装表单独一行是 AP5010DN-AGN。没有抄 AP5010DN-AGN-FAT，也没有抄只写 2.4G 的 AP5010SN-GN。"),
    radio("NET-02677", "AP5010SN-GN",
          "802.11b/g/n，只写2.4G，组合发射功率20dBm；内置全向天线；PoE受电802.3af/at",
          "室内放装表单独一行是 AP5010SN-GN，频段只写 2.4G。没有抄 AP5010DN-AGN，也没有抄 FAT。"),
    radio("NET-02679", "AP5030DN",
          "802.11a/b/g/n/ac；2.4G 25dBm，5G 25dBm；内置全向天线；PoE受电802.3af/at",
          "室内放装表单独一行是 AP5030DN。没有抄 AP5030DN-S、AP5030DN-C 或 FAT。"),
    third("NET-02680", "AP5030DN-C", ZOL_C,
          "页面写最高速率1.75Gbps；双GE网口没有拆上下联；内置全向天线；电源功率12.95瓦；220×220×53毫米；2.4G和5G都是25dBm；3×3",
          "中关村在线参数页标题是 AP5030DN-C。官网型号表没有这一行。双GE没有写成上下联口数。没有用 AP5030DN 的表格行代替。",
          rows(("接口", "端口", "页面写双GE网口，没有拆成上行和下行"),
               ("电源", "功耗", "电源功率12.95瓦"),
               ("电源", "供电", "直流12伏正负10%，PoE受电802.3af/at"),
               ("无线", "射频", "802.11a/b/g/n/ac，2.4G 25dBm，5G 25dBm，3×3"),
               ("结构", "尺寸", "220×220×53毫米"))),
    radio("NET-02682", "AP5030DN-S",
          "802.11a/b/g/n/ac；2.4G 25dBm，5G 25dBm；内置全向天线；PoE受电802.3af/at",
          "室内放装表单独一行是 AP5030DN-S。指标按这一行抄，没有用 AP5030DN 或 AP5030DN-S-FAT 代替。"),
    radio("NET-02684", "AP5050DN-S",
          "802.11a/b/g/n/ac/ac Wave2；2.4G 25dBm，5G 26dBm；内置双频全向天线；PoE受电仅802.3at",
          "室内放装表单独一行是 AP5050DN-S，5G 是 26dBm，受电只写 802.3at。没有抄 AP5030DN-S。"),
    radio("NET-02685", "AP5130DN",
          "802.11a/b/g/n/ac；2.4G 25dBm，5G 25dBm；外置双频合路天线；PoE受电802.3af/at",
          "室内放装表单独一行是 AP5130DN，天线写外置双频合路。没有抄 AP5130DN-FAT，也没有抄内置天线的 AP5030DN。"),
    radio("NET-02687", "AP5510-W-GP",
          "802.11a/b/g/n/ac/ac Wave2；2.4G 23dBm，5G 23dBm；内置智能天线；PoE受电这一格是横线",
          "室内面板表单独一行是 AP5510-W-GP。PoE 受电格是横线，不填供电标准。"),
    radio("NET-02688", "AP6010DN-AGN",
          "802.11a/b/g/n；2.4G 23dBm，5G 23dBm；内置全向天线；PoE受电802.3af/at",
          "室内放装表单独一行是 AP6010DN-AGN。没有抄 AP6010SN-GN，也没有抄 FAT。"),
    radio("NET-02690", "AP6010SN-GN",
          "802.11b/g/n，只写2.4G，组合发射功率23dBm；内置全向天线；PoE受电802.3af/at",
          "室内放装表单独一行是 AP6010SN-GN，频段只写 2.4G。没有抄 AP6010DN-AGN 或 FAT。"),
    radio("NET-02692", "AP6050DN",
          "802.11a/b/g/n/ac/ac Wave2；2.4G 26dBm，5G 26dBm；内置双频合路全向天线；PoE受电仅802.3at",
          "室内放装表单独一行是 AP6050DN，受电只写 802.3at。没有抄 AP6052DN 的切换功率和 bt。"),
    radio("NET-02693", "AP6052DN",
          "802.11a/b/g/n/ac/ac Wave2，支持2.4G与5G切换以及双5G；切换时26dBm和21dBm，非切换5G是24dBm；内置双频合路全向天线；PoE受电802.3at/bt",
          "室内放装表单独一行是 AP6052DN，并写明 DBDC 和双 5G。没有抄 AP6050DN。"),
    radio("NET-02694", "AP6150DN",
          "802.11a/b/g/n/ac/ac Wave2；2.4G 26dBm，5G 26dBm；外置双频合路天线；PoE受电仅802.3at",
          "室内放装表单独一行是 AP6150DN，天线写外置双频合路。没有抄内置天线的 AP6050DN。"),
    radio("NET-02695", "AP6310SN-GN",
          "802.11b/g/n，只写2.4G，组合发射功率27dBm；外置天线取决于室内天馈；PoE受电802.3af/at",
          "室内分布表单独一行是 AP6310SN-GN，频段只写 2.4G。没有抄 AP6010SN-GN。"),
    radio("NET-02696", "AP6510DN-AGN",
          "802.11a/b/g/n；2.4G 26dBm，5G 20dBm；外置双极化天线或室外普通天线；PoE受电仅802.3at",
          "室外放装表单独一行是 AP6510DN-AGN。没有抄 AP6610DN-AGN，也没有抄 FAT。"),
    radio("NET-02698", "AP6610DN-AGN",
          "802.11a/b/g/n；2.4G 27dBm，5G 24dBm；外置双极化天线或室外普通天线；PoE受电这一格是横线",
          "室外放装表单独一行是 AP6610DN-AGN。PoE 受电格是横线，不填供电标准。没有抄 AP6510DN-AGN 或 FAT。"),
    exact("NET-02700", "AP6750-10T", GUIDE,
          "配置指南点名该型号支持三射频，最新标准是802.11ac wave2；双5G时射频1在高频段、射频2在低频段",
          "配置指南的款型表点名 AP6750-10T 支持三射频，并把射频 1 标成高频段、射频 2 标成低频段。中关村在线写成双频和两个千兆口，和这一节不一致，端口和功耗不采用。",
          rows(("无线", "射频", "三射频；最新标准802.11ac wave2；双5G时射频1高频段、射频2低频段"))),
    radio("NET-02701", "AP7030DE",
          "802.11a/b/g/n/ac；2.4G 25dBm，5G 21dBm；内置双频智能天线；PoE受电仅802.3at",
          "室内放装表单独一行是 AP7030DE，5G 是 21dBm。没有抄 AP7050DE。"),
    radio("NET-02702", "AP7050DE",
          "802.11a/b/g/n/ac/ac Wave2；2.4G 26dBm，5G 27dBm；内置双频智能天线；PoE受电仅802.3at",
          "室内放装表单独一行是 AP7050DE。没有抄 AP7050DN-E 的 UPoE，也没有抄 AP7052DE。"),
    radio("NET-02703", "AP7050DN-E",
          "802.11a/b/g/n/ac/ac Wave2；2.4G 23dBm，5G 27dBm；内置全向天线；PoE受电是UPoE",
          "室内放装表单独一行是 AP7050DN-E，受电写 UPoE。没有抄 AP7050DE 的 802.3at。"),
    radio("NET-02704", "AP7052DE",
          "802.11a/b/g/n/ac/ac Wave2；2.4G 29dBm，5G 28dBm；内置双频智能天线；PoE受电802.3at/bt",
          "室内放装表单独一行是 AP7052DE。没有抄 AP7052DN 的切换功率，也没有抄 AP8082DN。"),
    radio("NET-02705", "AP7052DN",
          "802.11a/b/g/n/ac/ac Wave2，支持2.4G与5G切换以及双5G；切换时26dBm和21dBm，非切换5G是24dBm；内置双频合路全向天线；PoE受电802.3at/bt",
          "室内放装表单独一行是 AP7052DN。没有抄 AP7052DE，也没有抄 AP6052DN。"),
    radio("NET-02706", "AP7060DN",
          "802.11a/b/g/n/ac/ac Wave2/ax；2.4G 24dBm，5G 27dBm；内置双频合路天线；PoE受电802.3at/bt",
          "室内放装表单独一行是 AP7060DN，标准写到 ax。没有抄 AP7052DN。"),
    radio("NET-02707", "AP7110DN-AGN",
          "802.11a/b/g/n；2.4G 25dBm，5G 25dBm；可拆卸式RP-SMA天线；PoE受电仅802.3at",
          "室内放装表单独一行是 AP7110DN-AGN，受电只写 802.3at。没有抄 AP7110SN-GN 或 FAT。"),
    radio("NET-02709", "AP7110SN-GN",
          "802.11b/g/n，只写2.4G，组合发射功率25dBm；可拆卸式RP-SMA天线；PoE受电802.3af/at",
          "室内放装表单独一行是 AP7110SN-GN，频段只写 2.4G。没有抄 AP7110DN-AGN。"),
    radio("NET-02710", "AP7152DN",
          "802.11a/b/g/n/ac/ac Wave2，支持2.4G与5G切换以及双5G；切换时26dBm和21dBm，非切换5G是24dBm；外置双频合路天线；PoE受电802.3at/bt",
          "室内放装表单独一行是 AP7152DN，天线写外置。没有抄内置天线的 AP7052DN。"),
    radio("NET-02711", "AP8030DN",
          "802.11a/b/g/n/ac；2.4G 28dBm，5G 26dBm；内置定向天线，水平60度、垂直30度；PoE受电仅802.3at",
          "室外放装表单独一行是 AP8030DN。没有抄 AP8030DN-FAT，也没有抄 AP8050DN。"),
    radio("NET-02713", "AP8050DN",
          "802.11a/b/g/n/ac/ac Wave2；2.4G 27dBm，5G 26dBm；内置定向天线，水平60度、垂直30度；PoE受电仅802.3at",
          "室外放装表单独一行是 AP8050DN。没有抄 AP8050DN-S 以外的行，也没有抄 AP8050TN-HD。"),
    radio("NET-02714", "AP8050DN-S",
          "802.11a/b/g/n/ac/ac Wave2；2.4G 27dBm，5G 26dBm；内置定向天线，水平60度、垂直30度；PoE受电仅802.3at",
          "室外放装表单独一行是 AP8050DN-S。指标按这一行抄，没有用 AP8050DN 或 AP8050TN-HD 代替。"),
    radio("NET-02715", "AP8050TN-HD",
          "802.11a/b/g/n/ac/ac Wave2，三射频同时工作；2.4G 21dBm，5G低频20dBm，5G高频21dBm；内置定向天线，2.4G波瓣40度，5G波瓣27度；PoE受电802.3at/af",
          "室外放装表单独一行是 AP8050TN-HD，并写明三射频。没有抄 AP8050DN 的 27dBm 和 60 度波瓣。"),
    radio("NET-02716", "AP8082DN",
          "802.11a/b/g/n/ac/ac Wave2；2.4G 29dBm，5G 28dBm；内置定向天线，水平60度、垂直30度；PoE受电802.3at/bt",
          "室外放装表单独一行是 AP8082DN。没有抄 AP7052DE，也没有抄 AP8182DN。"),
    radio("NET-02717", "AP8130DN",
          "802.11a/b/g/n/ac，2.4G射频可切换为5G；2.4G 28dBm，5G 26dBm；室外型外置天线；PoE受电仅802.3at",
          "室外放装表单独一行是 AP8130DN。没有抄 AP8130DN-W 的天线配套，也没有抄 FAT。"),
    exact("NET-02719", "AP8130DN-W", ANT,
          "天线配套表点名该型号适用27010889和27010904两款室外定向天线",
          "天线快速入门把 AP8130DN-W 单独列成一行，适用天线只有 27010889 和 27010904。没有抄 AP8130DN 那一行更长的天线清单，也没有抄它的发射功率。",
          rows(("天线", "配套", "27010889室外5G双极化定向天线；27010904室外2.4G双极化定向天线"))),
    radio("NET-02720", "AP8150DN",
          "802.11a/b/g/n/ac/ac Wave2，2.4G射频可切换为5G；2.4G 26dBm，5G 24dBm；室外型外置天线；PoE受电仅802.3at",
          "室外放装表单独一行是 AP8150DN。没有抄 AP8130DN 或 AP8182DN。"),
    radio("NET-02721", "AP8182DN",
          "802.11a/b/g/n/ac/ac Wave2，2.4G射频可切换为5G；2.4G 28dBm，5G 27dBm；室外型外置天线；PoE受电802.3at/bt",
          "室外放装表单独一行是 AP8182DN。没有抄 AP8150DN 或 AP8130DN。"),
]

UNWRITTEN = [
    miss("NET-02672", "AP4130DN-FAT", "型号表只有 AP4130DN，没有点名 AP4130DN-FAT。没有抄上一批已写入的 AP4130DN。"),
    miss("NET-02676", "AP5010DN-AGN-FAT", "型号表没有点名 AP5010DN-AGN-FAT。没有抄 AP5010DN-AGN。"),
    miss("NET-02678", "AP5010SN-GN-FAT", "型号表没有点名 AP5010SN-GN-FAT。没有抄 AP5010SN-GN。"),
    miss("NET-02681", "AP5030DN-FAT", "型号表没有点名 AP5030DN-FAT。没有抄 AP5030DN。"),
    miss("NET-02683", "AP5030DN-S-FAT", "型号表没有点名 AP5030DN-S-FAT。没有抄 AP5030DN-S。"),
    miss("NET-02686", "AP5130DN-FAT", "型号表没有点名 AP5130DN-FAT。没有抄 AP5130DN。"),
    miss("NET-02689", "AP6010DN-AGN-FAT", "型号表没有点名 AP6010DN-AGN-FAT。没有抄 AP6010DN-AGN。"),
    miss("NET-02691", "AP6010SN-GN-FAT", "型号表没有点名 AP6010SN-GN-FAT。没有抄 AP6010SN-GN。"),
    miss("NET-02697", "AP6510DN-AGN-FAT", "型号表没有点名 AP6510DN-AGN-FAT。没有抄 AP6510DN-AGN。"),
    miss("NET-02699", "AP6610DN-AGN-FAT", "型号表没有点名 AP6610DN-AGN-FAT。没有抄 AP6610DN-AGN。"),
    miss("NET-02708", "AP7110DN-AGN-FAT", "型号表没有点名 AP7110DN-AGN-FAT。没有抄 AP7110DN-AGN。"),
    miss("NET-02712", "AP8030DN-FAT", "型号表没有点名 AP8030DN-FAT。没有抄 AP8030DN。"),
    miss("NET-02718", "AP8130DN-FAT", "型号表没有点名 AP8130DN-FAT。没有抄 AP8130DN 或 AP8130DN-W。"),
]


def blob(row: dict) -> str:
    return (row.get("summary") or "") + "".join(value for _, _, value in row["fields"])


def check_lists() -> None:
    rows_all = WRITTEN + UNWRITTEN
    ids = [row["standard_id"] for row in rows_all]
    if len(ids) != len(set(ids)) or len(ids) != 50:
        raise RuntimeError(f"条数 {len(ids)}")
    expected = {f"NET-{number:05d}" for number in range(2672, 2722)}
    if set(ids) != expected:
        raise RuntimeError(set(ids) ^ expected)
    text = {row["standard_id"]: blob(row) for row in WRITTEN}
    if "Wave2" not in text["NET-02673"] or "4130" in text["NET-02673"] or "外置" not in text["NET-02673"]:
        raise RuntimeError("AP4151DN")
    if "20dBm" not in text["NET-02675"] or "FAT" in text["NET-02675"]:
        raise RuntimeError("AP5010DN-AGN")
    if "只写2.4G" not in text["NET-02677"] or "5G" in text["NET-02677"]:
        raise RuntimeError("AP5010SN-GN")
    if "af/at" not in text["NET-02679"] or "26dBm" in text["NET-02679"] or "12.95" in text["NET-02679"] or "双GE" in text["NET-02679"]:
        raise RuntimeError("AP5030DN")
    if "12.95" not in text["NET-02680"] or "双GE" not in text["NET-02680"] or "3×3" not in text["NET-02680"]:
        raise RuntimeError("AP5030DN-C")
    if "26dBm" not in text["NET-02684"] or "仅802.3at" not in text["NET-02684"] or "af/" in text["NET-02684"] or "bt" in text["NET-02684"]:
        raise RuntimeError("AP5050DN-S")
    if "外置" not in text["NET-02685"] or "内置" in text["NET-02685"]:
        raise RuntimeError("AP5130DN")
    if "横线" not in text["NET-02687"] or "802.3" in text["NET-02687"] or "智能天线" not in text["NET-02687"]:
        raise RuntimeError("AP5510-W-GP")
    if "只写2.4G" not in text["NET-02690"] or "5G" in text["NET-02690"]:
        raise RuntimeError("AP6010SN-GN")
    if "仅802.3at" not in text["NET-02692"] or "切换" in text["NET-02692"] or "bt" in text["NET-02692"]:
        raise RuntimeError("AP6050DN")
    if "切换" not in text["NET-02693"] or "at/bt" not in text["NET-02693"] or "24dBm" not in text["NET-02693"]:
        raise RuntimeError("AP6052DN")
    if "外置" not in text["NET-02694"] or "仅802.3at" not in text["NET-02694"]:
        raise RuntimeError("AP6150DN")
    if "27dBm" not in text["NET-02695"] or "5G" in text["NET-02695"]:
        raise RuntimeError("AP6310SN-GN")
    if "20dBm" not in text["NET-02696"] or "26dBm" not in text["NET-02696"] or "27dBm" in text["NET-02696"]:
        raise RuntimeError("AP6510DN-AGN")
    if "27dBm" not in text["NET-02698"] or "24dBm" not in text["NET-02698"] or "802.3" in text["NET-02698"]:
        raise RuntimeError("AP6610DN-AGN")
    if "三射频" not in text["NET-02700"] or "高频段" not in text["NET-02700"] or "双频" in text["NET-02700"] or "19.3" in text["NET-02700"]:
        raise RuntimeError("AP6750-10T")
    if "21dBm" not in text["NET-02701"] or "仅802.3at" not in text["NET-02701"] or "27dBm" in text["NET-02701"]:
        raise RuntimeError("AP7030DE")
    if "UPoE" not in text["NET-02703"] or "802.3" in text["NET-02703"] or "23dBm" not in text["NET-02703"]:
        raise RuntimeError("AP7050DN-E")
    if "29dBm" not in text["NET-02704"] or "28dBm" not in text["NET-02704"] or "60度" in text["NET-02704"]:
        raise RuntimeError("AP7052DE")
    if "切换" not in text["NET-02705"] or "29dBm" in text["NET-02705"] or "外置" in text["NET-02705"]:
        raise RuntimeError("AP7052DN")
    if "ax" not in text["NET-02706"] or "24dBm" not in text["NET-02706"]:
        raise RuntimeError("AP7060DN")
    if "只写2.4G" not in text["NET-02709"] or "5G" in text["NET-02709"] or "af/at" not in text["NET-02709"]:
        raise RuntimeError("AP7110SN-GN")
    if "仅802.3at" not in text["NET-02707"] or "af/" in text["NET-02707"] or "5G 25dBm" not in text["NET-02707"]:
        raise RuntimeError("AP7110DN-AGN")
    if "外置" not in text["NET-02710"] or "切换" not in text["NET-02710"]:
        raise RuntimeError("AP7152DN")
    if "60度" not in text["NET-02711"] or "28dBm" not in text["NET-02711"] or "可切换" in text["NET-02711"] or "外置" in text["NET-02711"]:
        raise RuntimeError("AP8030DN")
    if "27dBm" not in text["NET-02713"] or "三射频" in text["NET-02713"] or "60度" not in text["NET-02713"]:
        raise RuntimeError("AP8050DN")
    if "三射频" not in text["NET-02715"] or "27dBm" in text["NET-02715"] or "60度" in text["NET-02715"] or "at/af" not in text["NET-02715"]:
        raise RuntimeError("AP8050TN-HD")
    if "29dBm" not in text["NET-02716"] or "60度" not in text["NET-02716"] or "at/bt" not in text["NET-02716"]:
        raise RuntimeError("AP8082DN")
    if "可切换" not in text["NET-02717"] or "26dBm" not in text["NET-02717"] or "60度" in text["NET-02717"] or "at/bt" in text["NET-02717"]:
        raise RuntimeError("AP8130DN")
    if "27010889" not in text["NET-02719"] or "27010904" not in text["NET-02719"] or "28dBm" in text["NET-02719"] or "27010215" in text["NET-02719"]:
        raise RuntimeError("AP8130DN-W")
    if "24dBm" not in text["NET-02720"] or "28dBm" in text["NET-02720"] or "at/bt" in text["NET-02720"]:
        raise RuntimeError("AP8150DN")
    if "27dBm" not in text["NET-02721"] or "28dBm" not in text["NET-02721"] or "at/bt" not in text["NET-02721"]:
        raise RuntimeError("AP8182DN")
    if any(row.get("downlink") or row.get("uplink") for row in rows_all):
        raise RuntimeError("ports")
    counts = {}
    for row in rows_all:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        if row["fields"] and row["disposition"] not in ("完全匹配", "三方"):
            raise RuntimeError(row["standard_id"])
        if row.get("note") and len(row["note"]) > 255:
            raise RuntimeError(row["model"])
        if "内存" in blob(row):
            raise RuntimeError(row["standard_id"])
    if counts != {"完全匹配": 36, "三方": 1, "仍未找到": 13}:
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
    kept = one(db, "NET-02671")
    if kept.model != "AP4130DN" or not kept.spec_product_id:
        raise RuntimeError("AP4130DN")
    kept_snap = (kept.spec_product_id, kept.alias, kept.template_id, kept.original_price, kept.spec_summary)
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
        device.switching_cap_gbps = None
        device.downlink_ports = None
        device.uplink_ports = None
    db.flush()
    for row in WRITTEN:
        device = one(db, row["standard_id"])
        template_id, original_price, old_rack, alias = prices[row["standard_id"]]
        if device.template_id != template_id or device.original_price != original_price or device.alias != alias:
            raise RuntimeError(row["standard_id"])
        if float(device.rack_units or 0) != float(old_rack or 0):
            raise RuntimeError(row["standard_id"])
        if device.switching_cap_gbps is not None or device.downlink_ports or device.uplink_ports:
            raise RuntimeError(row["standard_id"])
    fresh = one(db, "NET-02671")
    if (fresh.spec_product_id, fresh.alias, fresh.template_id, fresh.original_price, fresh.spec_summary) != kept_snap:
        raise RuntimeError("AP4130DN changed")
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
    if detail.max_row != 2068 or detail.cell(2068, 2).value != "NET-02671" or detail.cell(2019, 2).value != "NET-02619":
        raise SystemExit(f"明细边界不对 {detail.max_row} {detail.cell(2068, 2).value}")
    if third_ws.max_row != 381 or pending.max_row != 189 or alias.max_row != 31:
        raise SystemExit("附表边界不对")
    tail = [detail.cell(2068, col).value for col in range(1, 17)]
    existing = {detail.cell(row, 2).value for row in range(2, detail.max_row + 1)}
    third_added = pending_added = 0
    for row in sorted(WRITTEN + UNWRITTEN, key=lambda item: int(item["standard_id"].split("-")[1])):
        if row["standard_id"] in existing:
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
    if detail.max_row != 2118 or detail.cell(2069, 2).value != "NET-02672" or detail.cell(2118, 2).value != "NET-02721":
        raise SystemExit(f"追加不对 {detail.max_row} {detail.cell(2069, 2).value} {detail.cell(2118, 2).value}")
    if [detail.cell(2068, col).value for col in range(1, 17)] != tail or third_added != 1 or pending_added != 0:
        raise SystemExit(f"数量不对 三方{third_added} 待核{pending_added}")
    if third_ws.max_row != 382 or pending.max_row != 189 or alias.max_row != 31:
        raise SystemExit("附表行数不对")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    params.auto_filter.ref = f"A1:H{params.max_row}"
    third_ws.auto_filter.ref = f"A1:H{third_ws.max_row}"
    pending.auto_filter.ref = f"A1:F{pending.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "NET-02672 至 NET-02721 这 50 条：完全匹配 36，系列级参数 0，三方 1，仍未找到 13，待核 0，并入别名 0。FAT 和没被点名的后缀没有抄基型号。")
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
