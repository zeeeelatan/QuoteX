"""生成存储第二批 5 大高价值专题的精准采集标准与待采清单（2026-11-28）。

5 大专题（严格基于在库未闭环型号实时拉取）：
1. 专题1_群晖NAS空机（Track F · A/B级官方/京东零售空机，不乘0.55）
2. 专题2_Dell_Unity与PowerVault（Track A · C级GPL ×8.023×0.55）
3. 专题3_IBM_FlashSystem与Storwize（Track A · C级GPL ×8.023×0.55）
4. 专题4_Brocade与Cisco交换机（Track C · C级GPL ×8.023×0.55）
5. 专题5_国产B级整机标杆（Track B · 华为/浪潮/新华三/宏杉/联想 完整配置中标标杆反校）
"""
from __future__ import annotations

import os
import sys
from collections import Counter
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from sqlalchemy import or_

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.database import SessionLocal
from app.models.storage_pricing import StorageDevice, StorageDeviceBom

PILOT_DIR = Path(__file__).resolve().parents[2] / "pilot"
OUT_MD = PILOT_DIR / "存储第二批5大专题采集标准与操作指引_20261128.md"
OUT_XLSX = PILOT_DIR / "存储部件库_第二批5大专题精准待采清单_20261128.xlsx"


def _synology_hint(model: str) -> tuple[str, str]:
    m = (model or "").upper()
    if m.startswith(("RX", "DX", "FX")):
        return (f"Synology {model} 空框/扩展柜", "【纯空框】扩展柜，查官网/京东无盘空框含税价（不乘0.55）")
    if m.startswith(("RS", "SA", "FS", "UC", "HD")):
        return (f"Synology {model} 空机 机架", "【空机整机】机架NAS，必须确认不含硬盘（Diskless）且不含延保")
    return (f"Synology {model} 空机", "【空机整机】桌面NAS，查官网/京东自营无盘空机含税价（不乘0.55）")


def _dell_hint(model: str, series: str) -> tuple[str, str]:
    txt = f"{series} {model}".upper()
    if "UNITY" in txt:
        return (f"Dell {model} DPE Base / DAE Empty", "区分【HA双控含机箱(DPE无盘)】与【纯空框(DAE)】；避开含25盘整包与ProSupport")
    if "ME5" in txt or "ME4" in txt:
        return (f"Dell PowerVault {model} Base / JBOD", "找 Base Enclosure 无盘双控或 ME412/ME424/ME484 空框；跳过 879-xxxx 维保延期")
    return (f"Dell {model} Base Enclosure / Empty", "优先找无盘 Base Enclosure / 扩展空框；剔除含盘/含3-5年ProSupport包")


def _ibm_hint(model: str, series: str) -> tuple[str, str]:
    txt = f"{series} {model}".upper()
    if "FLASHSYSTEM" in txt or any(k in txt for k in ("5015", "5035", "5045", "5200", "5300", "7200", "7300", "9200", "9500")):
        return (f"IBM {model} Control Enclosure (MTM 4662/4657/2072)", "IBM 控制框 MTM 通常含双控无盘，务必确认不含 FCM/NVMe 盘；扩展柜标【纯空框】")
    return (f"IBM {model} Control / Expansion Enclosure (2072/2076)", "区分 Control Enclosure【HA双控含机箱】与 Expansion【纯空框】；接口卡单列")


def _switch_hint(mfr: str, model: str) -> tuple[str, str]:
    low = f"{mfr} {model}".lower()
    if any(k in low for k in ("dcx", "x6", "x7", "9706", "9710", "9718", "director")):
        return (f"{model} Chassis Empty / 48-port Blade", "导向器：拆【空机箱(含双主控电源)】+【48/64口业务板卡】，勿采满插板卡整包")
    if "cisco" in low or "mds" in low:
        return (f"Cisco {model} Base / DS-C9xxx / POD", "固定口 Cisco MDS：注明默认激活口数与是否含光模块，POD 许可单列")
    return (f"Brocade {model} 24-port / POD / SFP", "固定口 Brocade：注明激活口数(如24口)及是否含SWL SFP；POD须注明是否带光模块")


def main():
    db = SessionLocal()
    try:
        bom_sids = {r[0] for r in db.query(StorageDeviceBom.standard_id).distinct().all()}
        base_q = db.query(StorageDevice).filter(StorageDevice.is_archived == False)

        # 1. 群晖 NAS（全量未闭环）
        syn_devs = [
            d for d in base_q.filter(StorageDevice.manufacturer.ilike("%synology%")).order_by(StorageDevice.original_price.desc()).all()
            if d.standard_id not in bom_sids
        ]

        # 2. Dell Unity & PowerVault（全量未闭环）
        dell_devs = [
            d for d in base_q.filter(
                StorageDevice.manufacturer.ilike("%DELL%"),
                or_(
                    StorageDevice.series.ilike("%Unity%"),
                    StorageDevice.model.ilike("%Unity%"),
                    StorageDevice.series.ilike("%PowerVault%"),
                    StorageDevice.model.ilike("%PowerVault%"),
                    StorageDevice.model.ilike("%ME4%"),
                    StorageDevice.model.ilike("%ME5%"),
                    StorageDevice.model.ilike("%MD3%"),
                ),
            ).order_by(StorageDevice.original_price.desc()).all()
            if d.standard_id not in bom_sids
        ]

        # 3. IBM FlashSystem & Storwize（全量未闭环）
        ibm_devs = [
            d for d in base_q.filter(
                StorageDevice.manufacturer.ilike("%IBM%"),
                or_(
                    StorageDevice.series.ilike("%FlashSystem%"),
                    StorageDevice.model.ilike("%FlashSystem%"),
                    StorageDevice.series.ilike("%Storwize%"),
                    StorageDevice.model.ilike("%Storwize%"),
                    StorageDevice.model.ilike("%V5000%"),
                    StorageDevice.model.ilike("%V7000%"),
                    StorageDevice.model.ilike("%V3700%"),
                ),
            ).order_by(StorageDevice.original_price.desc()).all()
            if d.standard_id not in bom_sids
        ]

        # 4. Brocade & Cisco SAN 交换机（全量未闭环）
        sw_devs = [
            d for d in base_q.filter(
                StorageDevice.storage_family == "SAN交换机",
                or_(
                    StorageDevice.manufacturer.ilike("%Brocade%"),
                    StorageDevice.manufacturer.ilike("%Cisco%"),
                    StorageDevice.manufacturer.ilike("%思科%"),
                ),
            ).order_by(StorageDevice.original_price.desc()).all()
            if d.standard_id not in bom_sids
        ]

        # 5. 国产主流阵列代表标杆目标（华为/浪潮/新华三/宏杉/联想，按厂商×系列汇总）
        dom_mfrs = ["华为/HUAWEI", "浪潮/Inspur", "新华三/H3C", "宏杉/MacroSAN", "联想/Lenovo"]
        dom_devs = [
            d for d in base_q.filter(
                StorageDevice.manufacturer.in_(dom_mfrs),
                StorageDevice.storage_family.in_(["全闪阵列", "混合阵列", "分布式存储"]),
            ).all()
            if d.standard_id not in bom_sids
        ]
        dom_groups: dict[tuple[str, str, str], list[StorageDevice]] = {}
        for d in dom_devs:
            ser = (d.series or d.model.split()[0]).strip()
            dom_groups.setdefault((d.manufacturer, d.storage_family or "", ser), []).append(d)

        # Build Excel
        PILOT_DIR.mkdir(parents=True, exist_ok=True)
        wb = openpyxl.Workbook()
        hdr_fill = PatternFill("solid", fgColor="1E3A5F")
        hdr_font = Font(bold=True, color="FFFFFF", size=10)
        fill_input = PatternFill("solid", fgColor="FFF8E7")

        # Sheet 0: 总览
        ws0 = wb.active
        ws0.title = "0_第二批5大专题总览"
        ws0.append(["专题", "目标范围", "在库待采台数", "建议采集方式与分级", "换算与入库口径", "结果文件建议命名"])
        for c in range(1, 7):
            ws0.cell(1, c).fill = hdr_fill; ws0.cell(1, c).font = hdr_font
        overview_rows = [
            ("专题1", "群晖 Synology NAS 空机与扩展柜", len(syn_devs), "A/B级：群晖官网商城/京东自营/美国官网直采无盘空机", "CNY直接填原值；USD×8.023；均【不乘0.55】", "存储部件库_Batch2_群晖NAS空机_结果_YYYYMMDD.xlsx"),
            ("专题2", "Dell EMC Unity & PowerVault (ME4/ME5/MD)", len(dell_devs), "C级：itprice / Dell NASPO / CDW 查无盘Base与DAE空框", "USD×8.023，入库统一乘 P_STO_CONV_LIST(0.55)", "存储部件库_Batch2_Dell_Unity_PowerVault_结果_YYYYMMDD.xlsx"),
            ("专题3", "IBM FlashSystem & Storwize (V3700/V5000/V7000)", len(ibm_devs), "C级：itprice / IBM Announcement GPL / NASPO 查控制框与扩展框", "USD×8.023，入库统一乘 P_STO_CONV_LIST(0.55)", "存储部件库_Batch2_IBM_FlashSystem_Storwize_结果_YYYYMMDD.xlsx"),
            ("专题4", "Brocade & Cisco SAN 交换机（含导向器与POD）", len(sw_devs), "C级：itprice / CDW 拆基础机身(标口数与是否含光)+POD+板卡", "USD×8.023，入库统一乘 P_STO_CONV_LIST(0.55)", "存储部件库_Batch2_Brocade_Cisco交换机_结果_YYYYMMDD.xlsx"),
            ("专题5", "国产主流阵列 B 级整机标杆（华为/浪潮/H3C/宏杉/联想）", len(dom_devs), "B级：政采/金融/运营商中标公告（必须写清双控+缓存+盘数×容量+维保）", "CNY含税原值，用于反校国产底座与品牌系数（不混入裸件表）", "存储部件库_Batch2_国产B级整机标杆_结果_YYYYMMDD.xlsx"),
        ]
        for row in overview_rows:
            ws0.append(list(row))
        for idx, w in enumerate([8, 42, 13, 46, 42, 48], start=1):
            ws0.column_dimensions[openpyxl.utils.get_column_letter(idx)].width = w
        ws0.freeze_panes = "A2"

        def _write_device_sheet(title: str, banner: str, devs: list[StorageDevice], hint_fn):
            ws = wb.create_sheet(title)
            cols = [
                "序号", "标准ID", "厂商", "品类族", "系列", "在库型号", "原整机价(元)",
                "建议检索线索", "口径与避坑要点",
                "待采:官方SKU/PN", "待采:硬件口径标注", "待采:币种(CNY/USD)",
                "待采:原币价", "待采:含税价(元)", "分级(A/B/C)", "出处URL", "证据摘录文件",
            ]
            ws.append([banner])
            ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(cols))
            ws.cell(1, 1).font = Font(bold=True, color="1E3A5F", size=10)
            ws.append(cols)
            for c in range(1, len(cols) + 1):
                cell = ws.cell(2, c); cell.fill = hdr_fill; cell.font = hdr_font
                cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            for idx, d in enumerate(devs, start=1):
                h_clue, h_rule = hint_fn(d)
                ws.append([
                    idx, d.standard_id, d.manufacturer, d.storage_family or "", d.series or "",
                    d.model, d.original_price or "", h_clue, h_rule,
                    "", "", "", "", "", "", "", "",
                ])
                for c in range(10, 18):
                    ws.cell(ws.max_row, c).fill = fill_input
            widths = [6, 12, 20, 12, 18, 24, 13, 32, 46, 20, 22, 14, 13, 14, 11, 30, 24]
            for c_idx, width in enumerate(widths, start=1):
                ws.column_dimensions[openpyxl.utils.get_column_letter(c_idx)].width = width
            ws.freeze_panes = "A3"

        _write_device_sheet(
            "1_群晖NAS空机",
            "【专题1 · 群晖 NAS 空机】数据源：群晖官网商城 / 京东自营 / 美国官网（A/B级零售空机价）；CNY直接填原值，USD×8.023；入库【不乘 0.55】；严禁含硬盘套装与延保。",
            syn_devs,
            lambda d: _synology_hint(d.model),
        )
        _write_device_sheet(
            "2_Dell_Unity与PowerVault",
            "【专题2 · Dell Unity & PowerVault】数据源：itprice.com/dell/ + Dell NASPO；USD×8.023，入库乘 0.55；必须标注【HA双控含机箱】或【纯空框】，跳过含盘包与 879-xxxx 延保。",
            dell_devs,
            lambda d: _dell_hint(d.model, d.series or ""),
        )
        _write_device_sheet(
            "3_IBM_FlashSystem与Storwize",
            "【专题3 · IBM FlashSystem & Storwize】数据源：itprice.com/ibm/ + IBM Announcement GPL；USD×8.023，入库乘 0.55；MTM控制框注明含双控且无内置FCM盘，扩展框标【纯空框】。",
            ibm_devs,
            lambda d: _ibm_hint(d.model, d.series or ""),
        )
        _write_device_sheet(
            "4_Brocade与Cisco交换机",
            "【专题4 · Brocade & Cisco SAN 交换机】数据源：itprice.com / CDW；USD×8.023，入库乘 0.55；固定口必标【默认激活口数 + 是否含光模块】，POD 必标【纯许可 vs 含光模块】，导向器拆空箱+板卡。",
            sw_devs,
            lambda d: _switch_hint(d.manufacturer, d.model),
        )

        # Sheet 5: 国产 B 级整机标杆（按系列汇总目标 + 标杆填报表）
        ws5 = wb.create_sheet("5_国产B级整机标杆采集表")
        cols5 = [
            "序号", "厂商", "品类族", "产品系列", "在库台数", "代表型号(Top 5)", "建议采集标杆数",
            "待采:具体中标型号", "待采:中标含税总价(元)", "待采:双控与缓存(GB)",
            "待采:硬盘数×容量×介质(必填)", "待采:外置盘框数", "待采:含维保年限",
            "分级(B)", "招标/公告URL", "证据摘录文件",
        ]
        ws5.append(["【专题5 · 国产 B 级整机标杆】每厂商每主力系列采 2–3 条写清完整配置（双控+缓存+精确盘数×容量×介质+维保年限）的政采/金融/运营商中标公告，用于反校国产底座与品牌系数；未写清盘数/配置的整机包一律不填！"])
        ws5.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(cols5))
        ws5.cell(1, 1).font = Font(bold=True, color="9C0006", size=10)
        ws5.append(cols5)
        for c in range(1, len(cols5) + 1):
            cell = ws5.cell(2, c); cell.fill = hdr_fill; cell.font = hdr_font
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        sorted_dom = sorted(dom_groups.items(), key=lambda x: (-len(x[1]), x[0][0], x[0][2]))
        for idx, ((mfr, fam, ser), lst) in enumerate(sorted_dom, start=1):
            reps = " / ".join(dict.fromkeys(d.model for d in sorted(lst, key=lambda x: -(x.original_price or 0))[:5]))
            target_n = "3-5条(覆盖高中低)" if len(lst) >= 20 else ("2条" if len(lst) >= 5 else "1条(可选)")
            ws5.append([
                idx, mfr, fam, ser, len(lst), reps, target_n,
                "", "", "", "", "", "", "", "", "",
            ])
            for c in range(8, 17):
                ws5.cell(ws5.max_row, c).fill = fill_input
        widths5 = [6, 18, 12, 22, 9, 38, 16, 20, 16, 18, 26, 12, 13, 10, 30, 24]
        for c_idx, width in enumerate(widths5, start=1):
            ws5.column_dimensions[openpyxl.utils.get_column_letter(c_idx)].width = width
        ws5.freeze_panes = "A3"

        wb.save(OUT_XLSX)

        # Write Markdown Guide
        md = f"""# 存储第二批 5 大高价值专题采集标准与操作指引（2026-11-28）

> 对应精准待采任务包：`pilot/{OUT_XLSX.name}`  
> 目标：在已闭环 **58 台**（NetApp 51 + HPE 1 + Dell 1 + QNAP 5）基础上，集中攻克 **5 个高命中、高撬动比专题**，共覆盖在库 **{len(syn_devs) + len(dell_devs) + len(ibm_devs) + len(sw_devs) + len(dom_devs)} 台**核心设备。

---

## 专题 1：群晖 Synology NAS 空机与扩展柜（在库 {len(syn_devs)} 台）

- **推荐渠道与分级**：
  - `A 级`：群晖官方商城（中国/美国官网 `synology.com`）直营无盘空机价；
  - `B 级`：京东自营 / 天猫官方旗舰店 / CDW / B&H 无盘空机（Diskless）含税价。
- **换算与入库口径**：
  - 国内人民币含税空机价：**直接填 CNY 原值，不乘 8.023，入库不乘 0.55**；
  - 美国官网/海外美元不含税零售价：`含税价 = USD × 8.023`，**入库不乘 0.55**（同 QNAP A 级官网口径）。
- **硬件口径标签**：
  - `RS / DS / SA / FS / UC / HD` 主机标 **`【空机整机】`**；
  - `RX / DX / FX` 扩展柜标 **`【纯空框】`**。
- **必避雷区**：严禁采京东/渠道“含 4×4TB / 含 12×8TB 硬盘套装”或“含 5 年延保套装”；若产品页有“空机版”选项，必须切换至空机版并截图/摘录确认 `Diskless / without HDD`。

---

## 专题 2：Dell EMC Unity & PowerVault（在库 {len(dell_devs)} 台）

- **推荐渠道与分级**：`itprice.com/dell/` + 美国 Dell NASPO ValuePoint 公开价目表 + CDW（标 `C` 或 `B` 级）。
- **换算与入库口径**：美元不含税目录价 `× 8.023`，入库统一乘 `P_STO_CONV_LIST (0.55)`，`apply_brand_coef=False`。
- **拆件口径与必避雷区**：
  1. **Unity / Unity XT**：区分 `DPE`（Disk Processor Enclosure，**`【HA双控含机箱】`** 无盘）与 `DAE`（Disk Array Enclosure，**`【纯空框】`**）；避开页面带 `25 x 2.5` 已装盘整机包。
  2. **PowerVault ME4 / ME5 / MD3**：找 `ME5012 / ME5024 / ME5084 Base`（**`【HA双控含机箱】`** 无盘）与 `ME412 / ME424 / ME484`（**`【纯空框】`**）；**严禁误采 `879-xxxx` 48 个月 ProSupport 维保延期 SKU**。
  3. 若页面仅写 `Customer Rack` 且未标明控制器数量，必须在口径列如实注明（同 `PowerStore 500T` 做法）。

---

## 专题 3：IBM FlashSystem & Storwize（在库 {len(ibm_devs)} 台）

- **推荐渠道与分级**：`itprice.com/ibm/` + IBM Announcement Letter 官方 GPL + NASPO（标 `A` 或 `C` 级）。
- **换算与入库口径**：美元不含税目录价 `× 8.023`，入库统一乘 `P_STO_CONV_LIST (0.55)`。
- **拆件口径与必避雷区**：
  1. IBM 控制框常以 **MTM 机器型号**（如 `4662-UH8` / `4657-924` / `2072-24C` / `2076-724`）出现，通常已含双控、机箱与双电源，核实无盘后标 **`【HA双控含机箱】`**；
  2. 扩展框（如 `2072-24E` / `4662-24G` / `92G`）标 **`【纯空框】`**；
  3. 32Gb FC / 25GbE 主机接口卡（Feature Code）标 **`【单卡/单模块】`**；
  4. **严禁**把内置 FlashCore Module（FCM）的打包套装当无盘控制框。

---

## 专题 4：Brocade & Cisco SAN 交换机（在库 {len(sw_devs)} 台）

- **推荐渠道与分级**：`itprice.com`（Brocade / Cisco / Dell / NetApp / HPE 渠道页）+ CDW（标 `C` 或 `B` 级）。
- **换算与入库口径**：美元不含税目录价 `× 8.023`，入库统一乘 `P_STO_CONV_LIST (0.55)`。
- **拆件口径与必避雷区（严格延续 Dell G620 经验！）**：
  1. **固定端口交换机**（Brocade `G610 / G620 / G630 / G720 / 6505 / 6510 / 6520`、Cisco `MDS 9148S / 9148T / 9396S / 9396T`）：
     - 必须在口径列同时写清 **`默认激活口数`**（如 24 口）和 **`是否含光模块`**（无光标 `no SFP`；含光标 `含24×32G SWL SFP`，入库绝不重复加光模块！）；
     - **POD 端口激活许可**（8口/12口/16口/24口）必须注明 **`纯软件许可`** 还是 **`含N颗光模块`**。
  2. **核心导向器**（Brocade `DCX / X6-4 / X6-8 / X7-4 / X7-8`、Cisco `MDS 9706 / 9710`）：
     - 拆分 **`【空机箱(含双主控/双电源)】`** + **`【单卡/单模块(48口/64口业务板卡)】`**。
  3. **严禁跨品牌套用**：NetApp/Dell/HPE 渠道料号须注明渠道来源，不直接填进博科原厂 `BR-` 型号。

---

## 专题 5：国产主流阵列 B 级整机标杆（华为 / 浪潮 / 新华三 / 宏杉 / 联想，覆盖 {len(dom_devs)} 台）

- **采集定位**：不强求海外 GPL，专门通过 **国内政采/央采/金融/运营商中标公告** 采集 **B 级整机标杆样本**（每厂商每主力系列采 2–5 条高中低档），入库后系统按统一盘价与维保费率反扣，精准校准国产底座单价与品牌系数！
- **4 个必填硬门槛（缺一不可，否则直接剔除）**：
  1. **精确型号**（如 `OceanStor Dorado 3000 V6`、`AS5500G5`、`CF22000G2`）；
  2. **中标含税单台总价（CNY）**（注明是否含安装/维保）；
  3. **精确硬件配置**：控制器数量与缓存（如双控 128GB / 256GB）、**精确盘数 × 单盘容量 × 介质**（如 `25×7.68TB NVMe SSD` 或 `24×8TB NL-SAS`）；
  4. **维保年限与出处 URL**（如 `3年原厂7×24维保` + 政采网/中国政府采购网/企业招标网公告链接）。
- **明确排除项**：仅写“一类/二类/三类”或仅写“可用容量 300TB”但未写盘数和单盘容量的中标公告，一律剔除不填。

---

## 统一交付验收清单（每专题可独立回传）

1. 结果表命名：`pilot/存储部件库_Batch2_<专题名>_结果_YYYYMMDD.xlsx`（保留 `口径` 页 + `1_已核实部件` 或 `5_国产B级整机标杆` 页）；
2. 证据摘录：`pilot/采集任务_YYYYMMDD/Batch2_<专题名>_evidence/<专题名>_证据摘录_YYYYMMDD.md`（每条含采纳 SKU、原始描述、原币价、折扣类、硬件口径、出处 URL 与排除项说明）；
3. 任意一个专题完成后即可单独发我校验入库，无需等 5 个专题全部完成。
"""
        OUT_MD.write_text(md, encoding="utf-8")
        print(f"Exported MD: {OUT_MD}")
        print(f"Exported XLSX: {OUT_XLSX}")
        print(f"Counts: Synology={len(syn_devs)}, Dell={len(dell_devs)}, IBM={len(ibm_devs)}, Switch={len(sw_devs)}, Domestic={len(dom_devs)} ({len(dom_groups)} groups)")
    finally:
        db.close()


if __name__ == "__main__":
    main()
