"""生成面向剩余 3,361 台存储设备的《精细化采集标准 v2.0（6 大赛道）》与可执行任务包。

输出：
1. pilot/存储设备剩余全量采集标准_v2_20261128.md
2. pilot/存储部件库_剩余全量6大赛道采集任务包_20261128.xlsx
"""
from __future__ import annotations

import os
import sys
from collections import Counter, defaultdict
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.database import SessionLocal
from app.models.storage_pricing import StorageDevice, StorageDeviceBom

PILOT_DIR = Path(__file__).resolve().parents[2] / "pilot"
OUT_MD = PILOT_DIR / "存储设备剩余全量采集标准_v2_20261128.md"
OUT_XLSX = PILOT_DIR / "存储部件库_剩余全量6大赛道采集任务包_20261128.xlsx"

INTL_MFRS = {
    "NetApp/NetApp", "戴尔&易安信/DELL&EMC", "惠普&慧与/HP&HPE",
    "国际商业机器/IBM", "日立/HDS", "甲骨文&SUN/ORACLE&SUN", "富士通/Fujitsu",
}
DOM_MFRS = {
    "华为/HUAWEI", "浪潮/Inspur", "联想/Lenovo", "新华三/H3C",
    "宏杉/MacroSAN", "曙光/Sugon", "神州云科/Yunke China", "紫光/UNIS", "同有/TOYOU",
}

TRACK_DEFS = [
    ("Track_A", "A_国际主流阵列与扩展柜", "海外 GPL（itprice / NASPO / CDW / Insight）", "C级目录价折算(×8.023×0.55)为主", "拆【HA双控含机箱/控制框无盘】+【扩展空框】+【主机接口卡】；严禁采含盘/含维保包"),
    ("Track_B", "B_国产主流阵列与扩展柜", "国内政采分项单 / 厂商渠道配置单 / 完整配置整机中标标杆", "B级人民币含税分项价为主 + 整机标杆反校", "优先采无盘分项；若仅整机中标价，必须写明【双控+缓存+盘数×容量+维保】进标杆表，未写清配置一律剔除"),
    ("Track_C", "C_SAN与IB交换机", "itprice(Brocade/Cisco/Mellanox) / CDW / 政采公开价", "C级目录价折算 或 B级含口数中标价", "固定口交换机拆【基础机身(含N激活口)】+【POD许可】+【光模块】；导向器拆【空机箱】+【业务板卡】"),
    ("Track_D", "D_磁带库与光盘库", "itprice(IBM/HPE/Quantum/Dell/Lenovo) / CDW", "C级目录价折算(×8.023×0.55)", "严格拆分【0驱动器空带库框(标槽位)】+【LTO-7/8/9单驱动器】+【CoD槽位许可】；含驱套装必须标明含几驱"),
    ("Track_E", "E_备份一体机与分布式", "国际走 itprice/NASPO；国产走政采分项/服务器底座锚定", "C级目录价折算 + 通用服务器节点复用", "备份机拆【基础机头】+【扩展空框】+【容量许可】；分布式拆【无盘节点硬件】+【节点/TB软件许可】"),
    ("Track_F", "F_NAS视频与长尾存储", "群晖/威联通/海康/大华走官网商城/京东自营(A/B级)；长尾采锚点", "A/B级人民币含税空机价(不乘0.55)", "NAS与视频存储直接采官方无盘空机含税价；长尾阵列每厂商仅采2-3个代表空框锚点，其余走模板+品牌系数"),
]


def assign_track(d: StorageDevice) -> str:
    f = d.storage_family or ""
    if f in ("SAN交换机", "IB交换机"):
        return "Track_C"
    if f in ("磁带存储", "光盘存储"):
        return "Track_D"
    if f in ("备份一体机", "分布式存储", "存储网关"):
        return "Track_E"
    if f in ("机架NAS", "桌面NAS", "视频存储"):
        return "Track_F"
    if d.manufacturer in INTL_MFRS:
        return "Track_A"
    if d.manufacturer in DOM_MFRS:
        return "Track_B"
    return "Track_F"


def priority_and_strategy(track_id: str, mfr: str, fam: str, count: int) -> tuple[str, str]:
    if track_id == "Track_F" and fam not in ("机架NAS", "桌面NAS", "视频存储"):
        return ("P2-锚点采样", "长尾阵列：该厂商仅需采 2-3 个代表空框/整机锚点校准品牌系数，无需逐型号全采")
    if track_id == "Track_F":
        return ("P1-直采空机", "官网/京东自营直接查无盘空机含税价（A/B级 CNY），10 分钟可批量完成")
    if count >= 20:
        return ("P0-核心必采", "高密度主力系列，优先采齐控制框/HA整机 + 扩展空框 + 核心接口/驱动器")
    if count >= 6:
        return ("P1-重点采集", "中频系列，优先采代表型号无盘基础件，同代共享盘框/接口卡直接复用")
    return ("P2-按需补齐", "低频/停产老系列，若无公开无盘价可留空沿用同厂商模板+品牌系数")


def main():
    db = SessionLocal()
    try:
        all_devs = db.query(StorageDevice).filter(StorageDevice.is_archived == False).all()
        bom_sids = {r[0] for r in db.query(StorageDeviceBom.standard_id).distinct().all()}
        rem_devs = [d for d in all_devs if d.standard_id not in bom_sids]

        track_counts = Counter()
        groups = defaultdict(list)
        for d in rem_devs:
            t = assign_track(d)
            track_counts[t] += 1
            ser = (d.series or (d.model.split()[0] if d.model else "其它")).strip()
            groups[(t, d.manufacturer, d.storage_family or "其它", ser)].append(d)

        PILOT_DIR.mkdir(parents=True, exist_ok=True)
        wb = openpyxl.Workbook()
        hdr_fill = PatternFill("solid", fgColor="1E3A5F")
        hdr_font = Font(bold=True, color="FFFFFF", size=10)
        fill_input = PatternFill("solid", fgColor="FFF8E7")
        fill_p0 = PatternFill("solid", fgColor="FCE4D6")

        # Sheet 0: 总览
        ws0 = wb.active
        ws0.title = "0_剩余全量6大赛道总览"
        ws0.append(["赛道", "赛道名称", "待采台数", "系列组数", "核心数据源", "入库定价口径", "专属拆件与避坑核心"])
        for c in range(1, 8):
            ws0.cell(1, c).fill = hdr_fill; ws0.cell(1, c).font = hdr_font
        for tid, tname, src, cal, rule in TRACK_DEFS:
            gcnt = sum(1 for k in groups if k[0] == tid)
            ws0.append([tid, tname, track_counts[tid], gcnt, src, cal, rule])
        ws0.append(["已闭环", "NetApp E/EF(30) + AFF(13) + FAS(8)", len(bom_sids), 3, "itprice GPL (C级)", "×8.023×P_STO_CONV_LIST(0.55)", "已 100% 落地 storage_device_bom，作为全库标杆"])
        ws0.append(["合计", "全量在库有效存储设备", len(all_devs), len(groups) + 3, "-", "-", f"剩余待采 {len(rem_devs)} 台 / 已闭环 {len(bom_sids)} 台"])
        for idx, w in enumerate([10, 26, 10, 10, 38, 30, 62], start=1):
            ws0.column_dimensions[openpyxl.utils.get_column_letter(idx)].width = w
        ws0.freeze_panes = "A2"

        cols = [
            "序号", "优先级", "采集策略", "厂商", "品类族", "产品系列", "待采台数", "代表型号(Top 5)",
            "待采:官方PN/SKU", "待采:硬件口径标注", "待采:币种(USD/CNY)", "待采:原币价",
            "待采:含税价(元)", "来源分级(A/B/C)", "出处URL", "证据摘录文件", "备注/排除项",
        ]
        for tid, sname, src, cal, rule in TRACK_DEFS:
            ws = wb.create_sheet(sname)
            ws.append([f"【{sname}】 推荐数据源：{src} ｜ 入库口径：{cal} ｜ 核心规则：{rule}"])
            ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(cols))
            ws.cell(1, 1).font = Font(bold=True, color="1E3A5F", size=10)
            ws.append(cols)
            for c in range(1, len(cols) + 1):
                cell = ws.cell(2, c); cell.fill = hdr_fill; cell.font = hdr_font
                cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

            t_groups = [(k, v) for k, v in groups.items() if k[0] == tid]
            t_groups.sort(key=lambda x: (-len(x[1]), x[0][1], x[0][3]))
            for idx, ((_, mfr, fam, ser), dlist) in enumerate(t_groups, start=1):
                prio, strat = priority_and_strategy(tid, mfr, fam, len(dlist))
                reps = " / ".join(dict.fromkeys(d.model for d in sorted(dlist, key=lambda x: -(x.original_price or 0))[:5]))
                ws.append([
                    idx, prio, strat, mfr, fam, ser, len(dlist), reps,
                    "", "", "", "", "", "", "", "", "",
                ])
                if prio.startswith("P0"):
                    ws.cell(ws.max_row, 2).fill = fill_p0
                for c in range(9, 18):
                    ws.cell(ws.max_row, c).fill = fill_input

            widths = [6, 14, 38, 22, 13, 22, 9, 40, 20, 24, 14, 14, 15, 13, 30, 24, 28]
            for c_idx, width in enumerate(widths, start=1):
                ws.column_dimensions[openpyxl.utils.get_column_letter(c_idx)].width = width
            ws.freeze_panes = "A3"

        # Sheet 7: 国产/政采【B级整机标杆反校表】模板
        ws_b = wb.create_sheet("G_B级整机标杆反校表(国产专用)")
        b_cols = [
            "序号", "厂商", "设备型号", "中标/公开含税总价(元)", "控制器数量与内存",
            "硬盘数量×单盘容量×介质(必填)", "外置盘框数量", "主机接口卡配置",
            "含维保年限与级别", "来源分级(B)", "招标/公告URL", "证据摘录文件", "说明",
        ]
        ws_b.append(["说明：仅当国产阵列/交换机/备份机找不到无盘分项价，但政采公告写清了【完整硬件配置(盘数+容量+控数+维保)】时，才填入本表用于反校底座与品牌系数；未写清盘数/配置的整机包一律不填！"])
        ws_b.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(b_cols))
        ws_b.cell(1, 1).font = Font(bold=True, color="9C0006", size=10)
        ws_b.append(b_cols)
        for c in range(1, len(b_cols) + 1):
            ws_b.cell(2, c).fill = hdr_fill; ws_b.cell(2, c).font = hdr_font
        for idx, w in enumerate([6, 18, 22, 18, 22, 28, 14, 22, 18, 12, 34, 24, 26], start=1):
            ws_b.column_dimensions[openpyxl.utils.get_column_letter(idx)].width = w
        ws_b.freeze_panes = "A3"

        wb.save(OUT_XLSX)

        # Build comprehensive Markdown standard v2.0
        md = f"""# 存储设备剩余全量数据精细化采集标准与执行方案（v2.0 · 6 大赛道）

> **当前进度**：全量在库有效存储设备 `{len(all_devs)}` 台，已完成真实原厂部件 + 自有 BOM 闭环 **`{len(bom_sids)}` 台**（NetApp E/EF 30 台 + AFF 13 台 + FAS 8 台），剩余 **`{len(rem_devs)}` 台**按数据源特征与硬件形态拆分为 **6 大差异化赛道（Track A–F）**，彻底解决“用单一海外 GPL 口径去采国产阵列/交换机/带库/NAS 命中率低”的问题。

---

## 1. 六大赛道全景与派单优先级

| 赛道 | 覆盖范围 | 待采台数 | 推荐核心数据源 | 价格换算与入库口径 |
| :--- | :--- | ---: | :--- | :--- |
| **Track A** | 国际主流阵列与扩展柜（Dell EMC / IBM / HPE / NetApp余量 / HDS / Oracle / Fujitsu） | {track_counts['Track_A']} | `itprice.com` + 美国 NASPO/GSA 公开价目表 + CDW/Insight | 美元不含税 `× 7.10 × 1.13 (= 8.023)`；入库统一乘 `P_STO_CONV_LIST (0.55)`，`apply_brand_coef=False` |
| **Track B** | 国产主流阵列与扩展柜（浪潮 / 华为 / 联想 / 宏杉 / 新华三 / 曙光） | {track_counts['Track_B']} | ① 政采/运营商**分项报价单**；② 写清完整配置的 **B 级整机中标标杆**（填 Sheet G） | 人民币含税原值（**不再乘 8.023**）；分项无盘价直接入部件库，整机标杆用于反校底座与品牌系数 |
| **Track C** | SAN 与 IB 交换机（Brocade / HPE / IBM / Mellanox / Dell / H3C / 华为） | {track_counts['Track_C']} | `itprice.com` / CDW / 政采公开价 | 美元 `× 8.023` 入库乘 `0.55`；人民币中标价须写明激活口数，不叠加 POD |
| **Track D** | 磁带库与光盘库（HPE / IBM / Quantum / Dell / Oracle / 联想） | {track_counts['Track_D']} | `itprice.com` / CDW / Insight | 美元 `× 8.023` 入库乘 `0.55`；严格拆清 0 驱空框 vs 含驱套装 |
| **Track E** | 备份一体机、分布式存储与存储网关（Data Domain / StoreOnce / Pacific / XSKY / 爱数） | {track_counts['Track_E']} | 国际走 `itprice`/NASPO；国产走政采分项 + 服务器底座复用 | 备份机拆机头+空框+许可；分布式拆无盘节点+软件许可 |
| **Track F** | NAS、视频存储与长尾阵列（群晖 / 威联通 / 海康 / 大华 + 豪威 / 普安等） | {track_counts['Track_F']} | NAS/视频走**官网商城/京东自营**（A/B级）；长尾阵列每厂仅采 2–3 个锚点 | NAS/视频为人民币含税零售空机价（**不乘 8.023、不乘 0.55**）；长尾阵列不逐台全采 |

---

## 2. 全赛道通用铁律（8 条底线，零妥协）

1. **来源分级与零编造**：`A` = 原厂官方 PDF/官网商城直出；`B` = 政采公开分项/CDW/Insight/京东自营；`C` = `itprice`/NASPO GPL 转载。未打开有效页或返回 404/500 一律留空，严禁用预研约价、论坛估价或二手翻新价充数。
2. **汇率与含税边界**：仅**美元不含税目录价**乘 `7.10 × 1.13 = 8.023`；**人民币含税价（政采/京东/官网商城）直接填原值**，币种明确标 `CNY`。目录价折算系数 `P_STO_CONV_LIST (0.55)` 留到系统入库脚本统一乘，采集表不提前打折。
3. **强制硬件口径标签**：每条记录必须在「硬件口径标注」列显式标注以下标准标签之一：
   - `【纯空框】`（0 控 0 盘扩展盘框/带库空框）
   - `【单控】`（单台控制器模块，双控设备 BOM 乘 2）
   - `【HA双控含机箱】`（已含机箱+双控+电源，无盘；入库 BOM **只计 1 次**，严禁再乘 2 或叠加空框）
   - `【单卡/单模块】`（单张接口卡 / 单台 LTO 驱动器 / 单份 POD 许可）
   - `【空机整机(CNY)】`（群晖/威联通/海康等无盘空机含税零售价）
   - `【含N盘/含N驱整包】`（仅当明确写清盘数/驱动器数且用于 B 级标杆反校时填入 Sheet G）
4. **严禁含盘套装混入裸件表**：凡描述带盘数（如 `24x3.8TB`）、`FlashBundle`、`Express Pack`、或打包 3–5 年 `ProSupport` 的整机包，一律不得填入部件分项表。
5. **升级件不叠加**：`Controller Upgrade`（如 `-201-U-C`）与整机不是同一物料，不填进控制器行，也不叠加到 HA 整机价上。
6. **跨品牌同源不代填**：如联想 ThinkSystem DE/DM 与 NetApp、HPE StoreFabric 与 Brocade、联想 TS4300 与 IBM TS4300，可在备注标注同源关系，但**不得直接拿 A 品牌目录价填进 B 品牌**。
7. **通用介质复用，聚焦专属件**：通用 SAS/NVMe/NL-SAS 硬盘与 LTO 磁带介质沿用系统统一盘价库，采集精力 100% 聚焦各厂商专属机头、控制框、扩展空框、接口卡、POD 许可与驱动器。
8. **双件套交付验收**：每完成任意一批（哪怕只是一个厂商或一个系列），须同步交付：
   - 结果表：`pilot/存储部件库_<赛道或厂商>_结果_YYYYMMDD.xlsx`（含 `口径` 页 + `已核实部件` 页）
   - 证据摘录：`pilot/采集任务_YYYYMMDD/<赛道或厂商>_evidence/<名称>_证据摘录_YYYYMMDD.md`（每条含：采纳 PN、原始描述、原币价、折扣类、口径标签、出处 URL、以及被排除的对照项）。

---

## 3. 各赛道专属拆件规范与实操避坑

### Track A：国际主流阵列（1,106 台，P0 主攻）
- **优先攻克 Top 5 厂商**：Dell EMC（PowerVault ME4/ME5、Unity XT、PowerStore、EqualLogic）、IBM（FlashSystem 5000/5200/7200/7300/9200/9500、Storwize V5000/V7000）、HPE（Alletra、Primera、3PAR StoreServ、Nimble、MSA）、NetApp（剩余 FAS9000/FAS2500/8000）、HDS（VSP G/F/E/5000）。
- **避坑要点**：
  - Dell：`Customer Rack` 需核对同页是否有单独控制器行（如未写明控数须注明）；跳过 `ProSupport` 维保 SKU（如 `879-xxxx`）。
  - HPE：3PAR/Primera/Alletra 常见 `Base Chassis` 与 `Controller Node` 分开定价，务必标明【单控】或【双控 Pair】；跳过带 `+SW` 与维保的打包 SKU。
  - IBM：FlashSystem 控制框多为 MTM 型号（含双控无盘），务必确认是否含内置 FCM 盘。

### Track B：国产主流阵列（559 台，双轨推进）
- **为什么必须双轨**：华为、浪潮、新华三、宏杉、曙光在海外 `itprice` 基本无 GPL，强刷海外站会 0 命中。
- **双轨操作**：
  1. **分项优先**：优先检索央采/省采/高校/金融公开的**分项配置报价单**（能拆出控制框、DAE 盘框、接口卡单价的标 B 级入部件库）；
  2. **B 级整机标杆反校（填入任务包 Sheet G）**：对写明了**完整硬件配置**（型号 + 双控 + 缓存 + 精确盘数×单盘容量×介质 + 维保年限）的中标公告，每厂收集 5–10 条不同档位标杆，入库时我们按系统盘价与维保费率反扣，精准校准该国产厂商的底座单价与品牌系数！

### Track C：SAN 与 IB 交换机（500 台）
- **固定端口交换机**（如 Brocade G610/G620/G630/G720、Cisco MDS 9148/9396、Mellanox QM8700/SB7800）：
  - 必采 3 项：`基础机身（注明默认激活口数，如 24口）` + `POD 8/16/24口端口激活许可` + `单颗 16G/32G/64G FC 或 100G/200G 光模块`。
- **核心导向器**（如 Brocade DCX/X6/X7、Cisco MDS 9706/9710）：
  - 必采 2 项：`空机箱（含双主控/双电源）` + `48口/64口业务板卡`。
- **政采整机中标价**（如华为 SNS3696E）：若公告未写激活口数与光模块，须标明 `【整机中标-口数未知】`，不可当裸机箱再加 POD。

### Track D：磁带库与光盘库（352 台）
- **必拆 3 项**：`1) 0 驱动器空带库基础框/扩展框（标明槽位数，如 40槽/80槽）` + `2) 单台 LTO-7/8/9 FC/SAS 驱动器` + `3) 槽位容量激活许可(CoD)`。
- **避坑**：跳过空带盒托盘（如 `Empty TeraPack Tray`）、机械手备件、清洁带等小附件；若 `BASE` 料号未写明是否含驱动器，必须在口径列如实注明。

### Track E：备份一体机与分布式存储（442 台）
- **备份一体机**（Dell Data Domain、HPE StoreOnce、Veritas NetBackup）：采 `基础机头（无盘/最小盘）` + `扩展盘框空框（如 ES40/DS60）` + `容量/重删许可`。
- **分布式存储**（Dell Isilon/PowerScale、华为 OceanStor Pacific、H3C UniStor、XSKY）：采 `单节点硬件底座（无盘）` + `按节点/按TB软件许可`；国产通用 x86 节点可直接复用已验证的服务器定价底座，重点采集**分布式软件许可单价**。

### Track F：NAS、视频存储与长尾阵列（402 台）
- **群晖 / 威联通 / 海康 / 大华（134 台，最快出成果！）**：直接采集官方商城或京东自营的**无盘空机含税价（A/B级，CNY）**，可快速完成整批 100% 闭环。
- **长尾阵列（268 台：豪威 / 普安 / 火蓝 / 宝德等）**：采用**锚点采样策略**——每个厂商仅采 2–3 个主力型号的无盘空框/整机锚点用于校准品牌系数，其余型号沿用平台标准配置模板自动计价，避免长尾投入产出比过低。

---

## 4. 建议推进节奏（高产出排序）

1. **最快见效（1–2 批）**：先跑 **Track F 中的 NAS/视频（群晖/威联通/海康 134 台，官网/京东直采空机）** + **Track A 中的 Dell PowerVault/Unity/PowerStore & IBM FlashSystem & HPE 3PAR/Alletra/MSA**；
2. **中段攻坚**：跑 **Track C（Brocade/Cisco/Mellanox 交换机基础框 + POD + 光模块）** 与 **Track D（HPE/IBM/Quantum 带库空框 + LTO-7/8/9 驱动器）**；
3. **国产校准**：通过 **Sheet G（B 级整机标杆表）** 收集华为/浪潮/新华三/宏杉/联想各 5–10 条带完整硬件配置的中标标杆，统一反校国产底座与品牌系数。

> 对应可执行派单任务包：`pilot/{OUT_XLSX.name}`
"""
        OUT_MD.write_text(md, encoding="utf-8")
        print(f"Generated MD: {OUT_MD}")
        print(f"Generated XLSX: {OUT_XLSX}")
        print(f"Track counts: {dict(track_counts)} (remaining={len(rem_devs)}, closed={len(bom_sids)})")
    finally:
        db.close()


if __name__ == "__main__":
    main()
