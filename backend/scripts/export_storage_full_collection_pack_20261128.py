"""将 NetApp E/EF/AFF 试点验证通过的「存储真实部件价格采集标准」推广至全量 3,412 台存储设备。

输出：
1. pilot/存储全量部件采集标准与执行方案_20261128.md
2. pilot/存储部件库_全量推广分波次采集总表_20261128.xlsx
   - 0_波次总览与进度看板
   - 1_第一波_国际主流阵列(NetApp_FAS_Dell_HPE_IBM_HDS)
   - 2_第二波_国产主流阵列(华为_浪潮_联想_H3C_宏杉)
   - 3_第三波_SAN交换机_磁带库_备份与NAS
   - 4_统一采集标准与避坑铁律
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
OUT_XLSX = PILOT_DIR / "存储部件库_全量推广分波次采集总表_20261128.xlsx"
OUT_MD = PILOT_DIR / "存储全量部件采集标准与执行方案_20261128.md"

WAVE1_MFRS = {
    "NetApp/NetApp",
    "戴尔&易安信/DELL&EMC",
    "惠普&慧与/HP&HPE",
    "国际商业机器/IBM",
    "日立/HDS",
    "甲骨文&SUN/ORACLE&SUN",
}
WAVE2_MFRS = {
    "华为/HUAWEI",
    "浪潮/Inspur",
    "联想/Lenovo",
    "新华三/H3C",
    "宏杉/MacroSAN",
    "曙光/Sugon",
    "神州云科/Yunke China",
}
WAVE3_FAMILIES = {"SAN交换机", "IB交换机", "磁带存储", "备份一体机", "机架NAS", "桌面NAS", "光盘存储", "视频存储"}


def _assign_wave(d: StorageDevice) -> int:
    if d.storage_family in WAVE3_FAMILIES:
        return 3
    if d.manufacturer in WAVE1_MFRS:
        return 1
    if d.manufacturer in WAVE2_MFRS:
        return 2
    return 3


def _suggest_parts_for_group(mfr: str, fam: str, series: str) -> tuple[str, str, str]:
    """给出该厂商×系列的推荐拆件维度、建议数据源与避坑要点。"""
    if fam in ("SAN交换机", "IB交换机"):
        return (
            "1) 基础机箱/固定端口机身(标明已激活端口数)；2) POD 8/16/24口端口激活许可；3) 16G/32G/64G FC 或 100G/200G 光模块；4) 冗余电源",
            "itprice.com(Brocade/Cisco/Mellanox) / NASPO 公开价目表 / CDW",
            "务必区分【基础激活口数】与【满配口数】，POD 许可单列，勿把满配光模块整机包当裸机",
        )
    if fam == "磁带存储":
        return (
            "1) 磁带库基础框/扩展框(标明槽位数)；2) LTO-7/8/9 FC/SAS 驱动器单价；3) 槽位容量激活许可(CoD)",
            "itprice.com(IBM TS / HPE MSL / Quantum Scalar / Dell ML) / CDW",
            "必须把【空带库框】与【LTO 驱动器】拆开计价，标明含几个驱动器",
        )
    if fam == "备份一体机":
        return (
            "1) 备份一体机空框/基础机头(含双控或单机)；2) 扩展盘框(如 ES40/DS60)；3) DDOS/备份容量许可(按TB)",
            "itprice.com(Data Domain / StoreOnce / NetBackup) / NASPO",
            "剔除含满配硬盘与 3 年维保的整包，优先采 Base Head / Empty Shelf",
        )
    if "NetApp" in mfr:
        return (
            "1) HA双控含机箱/机头(如 FASxxxx-001/201-C)；2) 外置盘框空框(DS224C/DS460C/NS224)；3) PCIe IO卡(X91135A/X91148A)",
            "itprice.com/netapp/ + dynamicsystemsinc.com / sc.gov NASPO",
            "HA 双控整框只计 1 次；严禁采 FlashBundle/Express Pack 含盘包；Controller Upgrade 不叠加",
        )
    if "DELL" in mfr or "EMC" in mfr:
        return (
            "1) Base Enclosure 空框/含双控机头(PowerStore/Unity/ME5/SC)；2) DAE 扩展盘框空框(2U25/2U12/5U84)；3) I/O Mezz/SLIC 主机卡",
            "itprice.com(Dell/EMC) / Dell US Public Sector NASPO / CDW",
            "区分【Base System 含双控无盘】与【DAE 纯扩展空框】；剔除含 ProSupport 3-5 年的整机包",
        )
    if "HPE" in mfr or "HP" in mfr:
        return (
            "1) 基础控制框/Node Pair(Alletra/Primera/3PAR/MSA/Nimble)；2) Drive Enclosure 扩展空框；3) HBA/Adapter 主机卡",
            "itprice.com/hp/ / HPE NASPO / CDW / Insight",
            "HPE 常见 Base Chassis(无控) + Controller Node(单控) 分拆，务必标注【单控】或【双控Pair】",
        )
    if "IBM" in mfr:
        return (
            "1) Control Enclosure 控制框(含双控无盘，如 FlashSystem 5200/7300/9500)；2) Expansion Enclosure 扩展空框(2U24/5U92)；3) 32G FC/25GbE 接口卡",
            "itprice.com/ibm/ / IBM Announcement Letter GPL / NASPO",
            "IBM FlashSystem/Storwize 控制框通常含双控(MTM 型号)，务必标注是否含双控与内置 FCM 盘",
        )
    if "华为" in mfr or "HUAWEI" in mfr or "新华三" in mfr or "浪潮" in mfr or "宏杉" in mfr:
        return (
            "1) 控制框(2U/4U含双控无盘)；2) 硬盘框 DAE(2U25/4U24/4U75空框)；3) 16G/32G FC 或 25GbE 接口模块；4) 软件基础包",
            "央采/政采公开目录 / 厂商官方配置器公开价 / 招投标分项报价(B/C级)",
            "国内厂商目录价若为人民币含税价，请直接填人民币并注明【国内含税目录价】，勿再乘 8.023",
        )
    return (
        "1) 控制框/HA双控机头(无盘)；2) 扩展盘框空框；3) 主机接口卡(FC/Ethernet)",
        "itprice.com / 政府采购公开目录 / CDW / 官方配置表",
        "必须标注【单控】/【HA双控含机箱】/【纯空框】/【单卡】，严禁采含盘整机套装",
    )


def main():
    db = SessionLocal()
    try:
        devs = db.query(StorageDevice).filter(StorageDevice.is_archived == False).all()
        bom_sids = {r[0] for r in db.query(StorageDeviceBom.standard_id).distinct().all()}

        # Group by (wave, manufacturer, storage_family, series)
        groups = defaultdict(list)
        wave_counts = Counter()
        wave_done = Counter()
        for d in devs:
            w = _assign_wave(d)
            wave_counts[w] += 1
            if d.standard_id in bom_sids:
                wave_done[w] += 1
                continue
            ser = (d.series or (d.model.split()[0] if d.model else "其它")).strip()
            groups[(w, d.manufacturer, d.storage_family or "其它", ser)].append(d)

        # Build Excel
        PILOT_DIR.mkdir(parents=True, exist_ok=True)
        wb = openpyxl.Workbook()
        hdr_fill = PatternFill("solid", fgColor="1E3A5F")
        hdr_font = Font(bold=True, color="FFFFFF", size=10)
        fill_input = PatternFill("solid", fgColor="FFF8E7")

        ws0 = wb.active
        ws0.title = "0_波次总览与进度看板"
        ws0.append(["波次", "覆盖范围", "总台数", "已完成(自有BOM)", "待采台数", "待采系列组数", "优先级与建议节奏"])
        for c in range(1, 8):
            ws0.cell(1, c).fill = hdr_fill; ws0.cell(1, c).font = hdr_font

        wave_meta = [
            (1, "第一波：国际主流阵列（NetApp FAS / Dell EMC / HPE / IBM / HDS / Oracle）", "P0：GPL 公开度最高（itprice + NASPO），建议率先同步采集"),
            (2, "第二波：国产主流阵列（华为 OceanStor / 浪潮 AS / 联想 / 新华三 / 宏杉 / 曙光）", "P1：优先央采/政采与渠道分项价，同步完善部件库"),
            (3, "第三波：SAN/IB 交换机、磁带库、备份一体机、NAS 及长尾厂商", "P2：按端口许可(POD)/LTO驱动器/空带库框专项拆分采集"),
        ]
        for w, desc, note in wave_meta:
            grp_cnt = sum(1 for k in groups if k[0] == w)
            ws0.append([f"第{w}波", desc, wave_counts[w], wave_done[w], wave_counts[w] - wave_done[w], grp_cnt, note])
        ws0.append(["合计", "全量在库存储设备", len(devs), len(bom_sids), len(devs) - len(bom_sids), len(groups), "NetApp E/EF(30台)与AFF(13台)已率先完成试点闭环"])
        for idx, w_col in enumerate([10, 52, 10, 16, 10, 14, 54], start=1):
            ws0.column_dimensions[openpyxl.utils.get_column_letter(idx)].width = w_col
        ws0.freeze_panes = "A2"

        sheet_names = {
            1: "1_第一波_国际主流阵列",
            2: "2_第二波_国产主流阵列",
            3: "3_第三波_交换机带库与长尾",
        }
        cols = [
            "序号", "厂商", "存储品类族", "产品系列", "在库台数", "代表型号(Top 5)",
            "建议拆件清单(部件维度)", "推荐数据源", "口径与避坑要点",
            "待采:官方PN", "待采:口径标注(单控/HA双控/纯空框/单卡)", "待采:币种(USD/CNY)",
            "待采:原币目录价", "待采:含税目录价(元)", "来源分级(A/B/C)", "出处URL", "证据摘录文件",
        ]
        for w in (1, 2, 3):
            ws = wb.create_sheet(sheet_names[w])
            ws.append(cols)
            for c in range(1, len(cols) + 1):
                cell = ws.cell(1, c); cell.fill = hdr_fill; cell.font = hdr_font
                cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

            w_groups = [(k, v) for k, v in groups.items() if k[0] == w]
            w_groups.sort(key=lambda x: (-len(x[1]), x[0][1], x[0][3]))
            for idx, ((_, mfr, fam, ser), dlist) in enumerate(w_groups, start=1):
                rep_models = " / ".join(dict.fromkeys(d.model for d in sorted(dlist, key=lambda x: -(x.original_price or 0))[:5]))
                parts_hint, src_hint, pitfall = _suggest_parts_for_group(mfr, fam, ser)
                ws.append([
                    idx, mfr, fam, ser, len(dlist), rep_models,
                    parts_hint, src_hint, pitfall,
                    "", "", "", "", "", "", "", "",
                ])
                for c in range(10, 18):
                    ws.cell(ws.max_row, c).fill = fill_input

            widths = [7, 22, 14, 22, 10, 38, 46, 30, 44, 20, 24, 14, 15, 16, 12, 30, 26]
            for c_idx, width in enumerate(widths, start=1):
                ws.column_dimensions[openpyxl.utils.get_column_letter(c_idx)].width = width
            ws.freeze_panes = "A2"

        # Sheet 4: 统一采集标准与避坑铁律
        ws4 = wb.create_sheet("4_统一采集标准与避坑铁律")
        ws4.append(["编号", "铁律/标准项", "执行规范"])
        for c in (1, 2, 3):
            ws4.cell(1, c).fill = hdr_fill; ws4.cell(1, c).font = hdr_font
        laws = [
            ("R1", "数据源与分级", "A级=原厂官方PDF/官网直出目录价；B级=CDW/Insight/SHI或政采公开分项价；C级=itprice.com/NASPO渠道GPL转载。严禁将预研约价、论坛估价或二手翻新价当作目录价。"),
            ("R2", "统一换算口径", "美元不含税目录价：含税目录价(元) = USD × 7.10 × 1.13（即 ×8.023）；人民币含税目录价直接填原值并注明币种CNY。入库时再统一乘 P_STO_CONV_LIST（当前0.55），采集表不提前打折。"),
            ("R3", "必须标注硬件口径", "每条价格必须明确标注 4 类口径之一：【纯空框】、【单控】、【HA双控含机箱】、【单卡/单模块】。严禁混用，防止入库时重复 ×2 或重复叠加空框。"),
            ("R4", "严禁采用含盘/含维保套装", "凡描述带盘数（如 12x3.8TB）、FlashBundle、Express Pack 或打包 3-5 年 ProSupport 的整机包一律不采用，必须寻找 Zero Drive / Empty / Base System / Base Bundle 无盘件。"),
            ("R5", "升级件不叠加", "Controller Upgrade（如 -201-U-C）与 HA 整机不是同一件，描述未写明单控或双控时不得填进控制器行，也不得叠加到 HA 整机价上。"),
            ("R6", "共用框不混填", "多型号共用控制框/机箱若无独立空框价，共用框留空，将各型号专属 HA 整机价填到对应型号行，入库时 BOM 自动去重只计 1 次。"),
            ("R7", "通用硬盘复用", "通用 SAS/NVMe/NL-SAS 硬盘与 LTO 磁带介质沿用平台统一盘价库，本次仅重点采集厂商专属控制框/机头、控制器、扩展盘框空框、主机接口卡、POD许可与专用驱动器。"),
            ("R8", "证据存档双件套", "每批交付须包含：1) *_结果_YYYYMMDD.xlsx（含口径说明页 + 试算对照页）；2) pilot/采集任务_YYYYMMDD/<厂商系列>_evidence/<厂商系列>_证据摘录_YYYYMMDD.md（含采纳PN、原始描述、List Price、折扣类、URL、不采纳对照项）。"),
        ]
        for row in laws:
            ws4.append(list(row))
        ws4.column_dimensions["A"].width = 8
        ws4.column_dimensions["B"].width = 26
        ws4.column_dimensions["C"].width = 110
        ws4.freeze_panes = "A2"

        wb.save(OUT_XLSX)

        # Build Markdown standard guide
        md_lines = [
            "# 全量存储设备真实部件价格采集标准与执行方案（v1.0）",
            "",
            "> 基于 **NetApp E/EF 系列（30 款）** 与 **NetApp AFF 全闪系列（13 款）** 试点实战沉淀，适用于全量 3,412 台存储设备推广采集。",
            "",
            "## 1. 全量盘点与三波次推进路线",
            "",
            f"- **在库有效存储设备总数**：`{len(devs)}` 台",
            f"- **已完成真实原厂部件 + 自有 BOM 试点**：`{len(bom_sids)}` 台（NetApp E/EF 30 台 + NetApp AFF 13 台）",
            f"- **待推广采集总量**：`{len(devs) - len(bom_sids)}` 台（共划分为 `{len(groups)}` 个「厂商 × 品类 × 系列」采集组）",
            "",
            "| 波次 | 覆盖范围 | 总台数 | 已完成 | 待采台数 | 待采系列组数 |",
            "| :--- | :--- | ---: | ---: | ---: | ---: |",
        ]
        for w, desc, _ in wave_meta:
            grp_cnt = sum(1 for k in groups if k[0] == w)
            md_lines.append(f"| 第{w}波 | {desc} | {wave_counts[w]} | {wave_done[w]} | {wave_counts[w] - wave_done[w]} | {grp_cnt} |")
        md_lines += [
            "",
            "## 2. 八条采集铁律（与试点 100% 对齐）",
            "",
        ]
        for code, title, rule in laws:
            md_lines.append(f"- **{code} · {title}**：{rule}")
        md_lines += [
            "",
            "## 3. 证据摘录 Markdown 标准模板",
            "",
            "```markdown",
            "# <厂商> <系列> 部件价证据摘录",
            "",
            "- 抓取日期：YYYY-MM-DD",
            "- 对应结果表：pilot/存储部件库_<厂商>_<系列>_结果_YYYYMMDD.xlsx",
            "- 换算：美元原币 × 7.10 × 1.13（×8.023）；入库系数 P_STO_CONV_LIST(0.55) 留到入库时再乘",
            "",
            "### <部件PN>",
            "- 采纳：`<官方PN>`",
            "- 页面：<URL>",
            "- 描述：`<原始英文/中文描述>`",
            "- List Price：`<金额> USD/CNY`，折扣类 `<D/L/M/...>`",
            "- 口径：【纯空框 / 单控 / HA双控含机箱 / 单卡】",
            "- 对照 / 不采用：`<排除的含盘包、升级件或不同折扣类说明>`",
            "```",
            "",
            "## 4. 交付物清单",
            "",
            f"- 分波次全量采集总表：`pilot/{OUT_XLSX.name}`",
            "- 建议先按 **第一波 Top 系列**（NetApp FAS 105台 / Dell PowerVault·Unity·PowerStore·Data Domain / HPE 3PAR·Primera·Alletra·Nimble / IBM FlashSystem·Storwize / HDS VSP）并行启动，每完成一个厂商/系列即可按同口径独立校验入库，无需等全量完成。",
        ]
        OUT_MD.write_text("\n".join(md_lines), encoding="utf-8")
        print(f"Exported: {OUT_XLSX}")
        print(f"Exported: {OUT_MD}")
        print(f"Waves: {dict(wave_counts)}, done={dict(wave_done)}, total_groups={len(groups)}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
