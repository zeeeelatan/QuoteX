"""生成任务 10：专属模型（549 台）BOM 组件单价与代表整机参考价校准采集包（2026-11-26）。

输出至 pilot/采集任务_20261126/：
1. 10_专属模型BOM与参考价校准采集.xlsx
   - 采集说明与标准
   - A_BOM组件单价采集（全部 50 个推算待校准部件，含关联模板与影响台数、P1/P2/P3 优先级）
   - B_代表整机校准样本（覆盖 6 大类主流模板的代表型号，用于整机交叉验证与反推底座）
   - C_填写示例与字段字典
2. 10_专属模型BOM与参考价校准采集_采集标准.md
3. 10_专属模型BOM与参考价校准采集_任务说明.md（可直接复制给采集智能体）

只读数据库，不写库。
    venv/bin/python scripts/build_dedicated_calibration_pack_20261126.py
"""
from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from openpyxl import Workbook  # noqa: E402
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side  # noqa: E402
from openpyxl.utils import get_column_letter  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import (  # noqa: E402
    ServerDevice,
    ServerPricingBom,
    ServerPricingPart,
    ServerPricingTemplate,
)
from app.routers.server_pricing import build_context  # noqa: E402

OUT_DIR = Path(__file__).resolve().parents[2] / "pilot" / "采集任务_20261126"

# 精选代表机型（覆盖 6 大类核心模板与主流厂商，用于整机真实报价校准与底座反推）
REP_MODELS = [
    # 1. 整机柜（P1 高单价优先）
    ("P1", "GB200 NVL72", "核实 NVIDIA 官方/大客户整机柜落地价、计算托盘与 NVSwitch 托盘拆分价"),
    ("P1", "GB300 NVL72", "核实 Blackwell Ultra 整机柜公开报价与相对 GB200 溢价比例"),
    ("P1", "DGX SuperPOD", "核实 8 柜/3 柜起步交钥匙集群报价（区分计算/网络/存储/CDU）"),
    ("P1", "CloudMatrix 384", "核实昇腾 384 超节点整集群中标或公开报道单价"),
    ("P1", "Atlas 900 A2 PoD", "核实华为昇腾 910B 单柜 64 卡 AI 集群中标价/目录价"),
    ("P1", "SR-AI 整机柜", "核实浪潮 SR-AI 整机柜（不含 GPU 卡平台 + 头节点 + GPU Box）招投标价"),
    ("P1", "FusionPoD for AI", "核实超聚变全液冷 AI 整机柜（不含卡或含卡注明）招投标价"),
    ("P1", "ORS3000S G2", "核实浪潮 42U 开放计算整机柜中标价与单节点均价（标明节点数与是否液冷）"),
    ("P2", "ORS6000S", "核实浪潮高端液冷整机柜中标价与节点数"),
    ("P2", "S30000", "核实新华三整机柜服务器中标价与节点数"),
    ("P2", "FusionPoD 600", "核实华为/超聚变通用整机柜中标价与节点数"),
    ("P2", "SR4.5", "核实浪潮天蝎 SR4.5 整机柜（标明节点数）历史中标或目录价"),

    # 2. 大型机（P1 IBM Z/LinuxONE 主力代际）
    ("P1", "IBM z16 A01", "核实多框旗舰硬件目录价/中标价（注明激活核数、内存 TB、是否含 z/OS 软件）"),
    ("P1", "IBM z16 A02", "核实单框硬件目录价/中标价（注明激活核数、内存 TB）"),
    ("P1", "IBM z16 AGZ", "核实机架安装型大型机公开起步价/目录价"),
    ("P1", "IBM LinuxONE Emperor 4", "核实多框 LinuxONE 4 硬件报价及与 z16 价差"),
    ("P1", "IBM LinuxONE Rockhopper 4", "核实单框 LinuxONE 4 公开起步价/中标价"),
    ("P2", "IBM z15 T01", "核实 z15 多框上市新机价/历史金融中标价"),
    ("P2", "IBM z15 T02", "核实 z15 单框上市新机价/历史中标价"),
    ("P2", "IBM z14 M01-M05", "核实 z14 上市新机价（注明年份与配置）"),

    # 3. 数据库一体机（P1 Oracle Exadata/ODA/ZDLRA + IBM Netezza）
    ("P1", "EXADATA X11M 1/4配置", "核实 Oracle 官方 Engineered Systems 价目表 X11M 硬件标价（不含 DB 软件许可）"),
    ("P1", "EXADATA X10M 1/4配置", "核实 Oracle 官方价目表 X10M 计算节点/存储节点/机柜单价（不含软件）"),
    ("P1", "EXADATA X10M 满配配置", "核实 X10M 满配整柜硬件标价或国内金融中标价"),
    ("P1", "EXADATA X9M-2 1/4配置", "核实 X9M-2 1/4 机柜硬件目录价或国内中标价"),
    ("P1", "EXADATA X8M-2 1/4配置", "核实 X8M-2 1/4 机柜硬件上市价或历史中标价"),
    ("P1", "Exadata X9M-8 1/4配置", "核实 8 路计算节点版相对双路版官方价目表价差"),
    ("P1", "Database Appliance X9-2-HA", "核实 Oracle ODA X9-2-HA 官方价目表硬件价（美元/国内中标）"),
    ("P1", "Database Appliance X9-2L", "核实 Oracle ODA X9-2L 单机官方目录价"),
    ("P1", "ZDLRA X8", "核实 Oracle ZDLRA X8 备份一体机整柜官方目录价与单存储节点价"),
    ("P2", "IBM Netezza Performance Server (NPS)", "核实 IBM NPS 云原生数仓一体机官方价或中标价"),
    ("P2", "SuperCluster M8", "核实 Oracle SuperCluster M8 历史官方目录价"),
    ("P2", "BDA X7-2", "核实 Oracle Big Data Appliance 历史官方目录价"),

    # 4. 中间件一体机
    ("P2", "Exalogic x4-2-8节点（1/4配置）", "核实 Oracle Exalogic X4-2 历史官方价目表硬件单价"),
    ("P2", "Exalogic X3-2-30节点（满配）", "核实 Oracle Exalogic X3-2 满配历史官方目录价"),

    # 5. 超融合一体机（P1 国内/国际主流单节点 + 整柜代表）
    ("P1", "VxRail E660N", "核实 Dell VxRail 1U 全 NVMe 单节点成交价/官网价（注明是否含 vSAN/vSphere 许可）"),
    ("P1", "VxRail P670F", "核实 Dell VxRail 2U 全闪性能型单节点报价"),
    ("P1", "HX650 V3", "核实联想 ThinkAgile HX650 V3（Nutanix）单节点中标/官网价"),
    ("P1", "VX650 V3", "核实联想 ThinkAgile VX650 V3（vSAN）单节点中标/官网价"),
    ("P1", "aServer-2205", "核实深信服超融合 2U 主力单节点政企中标价（注明是否含 HCI 软件授权）"),
    ("P1", "FusionCube 1000（42U）", "核实华为 FusionCube 1000 42U 整柜超融合中标价（注明节点数）"),
    ("P2", "UIS-Cell-3020-G3", "核实新华三 UIS-Cell G3 单节点政企中标价"),
    ("P2", "IR5280M6", "核实浪潮超融合一体机单节点中标价"),
    ("P2", "Halo7200", "核实 SmartX Halo 2U 超融合单节点中标价"),
    ("P2", "SimpliVity 380 Gen10 Plus", "核实 HPE SimpliVity 380 单节点渠道/中标价"),

    # 6. 备份一体机（P1 主流容量档代表）
    ("P1", "NBU5250", "核实 Veritas NetBackup 5250 2U 一体机（注明可用容量 TB）中标/渠道价"),
    ("P1", "NBU5360", "核实 Veritas NBU 5360/5350（2U 机头 + 5U 扩展柜）中标价与单扩展柜加价"),
    ("P1", "DP4400", "核实 Dell PowerProtect DP4400（IDPA）一体机中标/渠道价"),
    ("P1", "OceanProtect X6000", "核实华为 OceanProtect X6000 专用备份存储中标价（注明裸容/可用容）"),
    ("P1", "OceanProtect X8000", "核实华为 OceanProtect X8000 高端备份一体机中标价"),
    ("P1", "AB4000", "核实爱数 AnyBackup AB4000/FX4000 政企中标价（注明盘容与软件授权）"),
    ("P2", "DK2000", "核实鼎甲 InfoKist DK2000 政企中标价"),
    ("P2", "DP1000G5", "核实浪潮 DP1000 备份一体机政企中标价"),
]

# Styles
FONT_H = Font(name="Microsoft YaHei", size=10, bold=True, color="FFFFFF")
FONT_BODY = Font(name="Microsoft YaHei", size=10, color="1F2937")
FONT_BOLD = Font(name="Microsoft YaHei", size=10, bold=True, color="111827")
FONT_INPUT_H = Font(name="Microsoft YaHei", size=10, bold=True, color="FFFFFF")

FILL_NAVY = PatternFill("solid", fgColor="1E3A5F")
FILL_INPUT = PatternFill("solid", fgColor="2563EB")
FILL_SUB = PatternFill("solid", fgColor="EFF6FF")
FILL_P1 = PatternFill("solid", fgColor="FEE2E2")
FILL_P2 = PatternFill("solid", fgColor="FEF3C7")
FILL_P3 = PatternFill("solid", fgColor="E5E7EB")
FILL_ZEBRA = PatternFill("solid", fgColor="F9FAFB")

THIN = Side(style="thin", color="D1D5DB")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
ALIGN_L = Alignment(horizontal="left", vertical="center", wrap_text=True)
ALIGN_C = Alignment(horizontal="center", vertical="center", wrap_text=True)
ALIGN_R = Alignment(horizontal="right", vertical="center", wrap_text=True)


def _style_header(ws, headers, split_input_from: int):
    ws.row_dimensions[1].height = 30
    for idx, title in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=idx, value=title)
        cell.font = FONT_INPUT_H if idx >= split_input_from else FONT_H
        cell.fill = FILL_INPUT if idx >= split_input_from else FILL_NAVY
        cell.alignment = ALIGN_C
        cell.border = BORDER
    ws.freeze_panes = "A2"


def _set_widths(ws, widths):
    for idx, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(idx)].width = w


def _part_group(part_class: str) -> str:
    if part_class in ("供电散热", "整机柜节点"):
        return "整机柜"
    if part_class == "大型机容量单元":
        return "大型机"
    if part_class in ("一体机节点", "互联交换"):
        return "数据库/中间件一体机与互联"
    if part_class == "超融合组件":
        return "超融合一体机"
    if part_class == "备份组件":
        return "备份一体机"
    return "软件许可（超融合/备份）"


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    db = SessionLocal()
    try:
        ctx = build_context(db)

        # Map part -> templates -> devices
        boms = db.query(ServerPricingBom).all()
        part_tpls = defaultdict(set)
        tpl_bom_map = defaultdict(list)
        for b in boms:
            part_tpls[b.pn].add(b.template_id)
            tpl_bom_map[b.template_id].append((b.pn, b.qty))

        devs = db.query(ServerDevice).all()
        tpl_dev_cnt = defaultdict(int)
        dev_by_model = {}
        for d in devs:
            if d.template_id:
                tpl_dev_cnt[d.template_id] += 1
            dev_by_model[d.model] = d

        parts = (
            db.query(ServerPricingPart)
            .filter(ServerPricingPart.price_type == "推算待校准")
            .order_by(ServerPricingPart.sort_order)
            .all()
        )
        part_by_pn = {p.pn: p for p in parts}

        wb = Workbook()

        # ==========================================================
        # Sheet 1: 采集说明与标准
        # ==========================================================
        ws0 = wb.active
        ws0.title = "采集说明与标准"
        intro_rows = [
            ("任务编号与名称", "任务 10：专属模型（549 台：大型机/整机柜/四大一体机）BOM 组件单价与代表整机参考价校准采集"),
            ("任务目标", "将当前标为「推算待校准（D 级）」的 50 个 BOM 组件与 52 台代表整机，通过真实公开价格证据校准，升级为可追溯、可验证的 B/C 级参考价。"),
            ("核心口径（D-065 三价分离）", "1. 全部采集「市场价（在售新品价 / 停产机型取当年上市或最后在售新机价）」，严禁拿闲鱼/eBay 二手拆机废件价冒充新机市场价。\n2. 必须严格区分「硬件价」与「商业软件许可价」（如 IBM z/OS、Oracle DB EE、VMware vSAN、深信服 HCI 授权、Veritas 备份许可），在备注与「是否含软件」列如实标明。"),
            ("两张采集表的关系", "• Sheet「A_BOM组件单价采集（50项）」：采集单组件/单节点/单扩展柜/单核等拆分单价（可直接取自 Oracle 官方价目表 PDF、政府采购分项明细、渠道报价单）。\n• Sheet「B_代表整机校准样本（52项）」：采集带明确配置（节点数、核数、TB 容量、扩展柜数、是否含软件）的完整整机真实报价，用于交叉验证和反推机柜底座。"),
            ("来源分级（A/B/C/D）", "• A 级（最优）：原厂官方价目表（如 Oracle Engineered Systems Price List PDF、IBM 官网公告）、中国政府采购网/各地公共资源交易中心中标公告原文（含配置与单价）。\n• B 级：授权代理商/大型政采商城（京东企业购/政采云/CDW/Insight 等）带配置公开标价。\n• C 级：行业权威媒体/研报/招投标摘要（需≥2 个独立来源互证）。\n• D 级（拒收）：无链接、纯 AI 估算、论坛口头传言、无配置明细的模糊总价。"),
            ("证据存档规范", "1. 每条「已找到/部分找到」必须填写可访问的「来源链接URL」与「证据文件名」。\n2. 证据文件统一放入 `10_专属模型校准采集_evidence/` 目录，命名格式：`{任务序号}_{简称}_{YYYYMMDD}.{pdf|png|html}`（如 `M21_Oracle_Exadata_PriceList_20261126.pdf`）。\n3. 查无结果请如实填「无公开报价」并说明检索过的渠道，严禁编造价格！"),
            ("交付与验收方式", "采集完成后，将填好的工作簿另存为 `10_专属模型BOM与参考价校准采集_结果_YYYY-MM-DD.xlsx`，连同证据文件夹一并交回。我方将逐条核验链接、配置、含税/软件口径，通过后自动回写数据库并升级可信等级。"),
        ]
        _style_header(ws0, ["项目", "标准与执行要求"], split_input_from=99)
        for r_i, (k, v) in enumerate(intro_rows, start=2):
            c1 = ws0.cell(row=r_i, column=1, value=k)
            c2 = ws0.cell(row=r_i, column=2, value=v)
            c1.font = FONT_BOLD
            c1.fill = FILL_SUB
            c1.alignment = ALIGN_L
            c1.border = BORDER
            c2.font = FONT_BODY
            c2.alignment = ALIGN_L
            c2.border = BORDER
            ws0.row_dimensions[r_i].height = max(28, 18 * (v.count("\n") + 2))
        _set_widths(ws0, [26, 105])

        # ==========================================================
        # Sheet 2: A_BOM组件单价采集（50 项）
        # ==========================================================
        ws1 = wb.create_sheet("A_BOM组件单价采集")
        headers_a = [
            "采集序号", "优先级", "所属大类", "部件类", "部件PN", "组件名称", "关键规格说明",
            "当前推算单价(元)", "当前报价性质", "关联模板数", "影响设备台数",
            # 待采集填写列（蓝色表头）
            "采集状态", "采集单价(原币)", "币种", "折合人民币含税(元)", "报价性质",
            "采集对应的具体规格/型号", "价格日期", "来源级别", "来源名称", "来源链接URL", "证据文件名", "采集备注"
        ]
        _style_header(ws1, headers_a, split_input_from=12)

        for idx, p in enumerate(parts, start=1):
            cur_val = ctx.part_price(p)
            if cur_val is None:
                cur_val = p.price_value or 0.0
            tpls = part_tpls.get(p.pn, set())
            impact = sum(tpl_dev_cnt.get(t, 0) for t in tpls)
            grp = _part_group(p.part_class or "")
            # Priority: P1 if impact >= 20 or high-value >= 400k or NVIDIA/Exadata/MF core; P2 if >= 5; else P3
            if impact >= 20 or cur_val >= 400000 or p.pn.startswith(("RACK-TRAY-", "MF-", "EXA-DB-NEW", "EXA-CELL-NEW", "EXA-DB-MID", "EXA-CELL-MID")):
                prio = "P1"
            elif impact >= 4 or cur_val >= 100000:
                prio = "P2"
            else:
                prio = "P3"

            row_vals = [
                f"C{idx:02d}", prio, grp, p.part_class, p.pn, p.description, p.key_param or "",
                round(float(cur_val), 0), p.price_nature or "估算价", len(tpls), impact,
                "", "", "", "", "", "", "", "", "", "", "", ""
            ]
            r_idx = idx + 1
            ws1.row_dimensions[r_idx].height = 24
            for c_i, val in enumerate(row_vals, start=1):
                cell = ws1.cell(row=r_idx, column=c_i, value=val)
                cell.font = FONT_BODY
                cell.border = BORDER
                if c_i in (1, 2, 9, 10, 11):
                    cell.alignment = ALIGN_C
                elif c_i == 8:
                    cell.alignment = ALIGN_R
                    cell.number_format = "#,##0"
                else:
                    cell.alignment = ALIGN_L
                if c_i == 2:
                    cell.fill = FILL_P1 if prio == "P1" else (FILL_P2 if prio == "P2" else FILL_P3)
                    cell.font = FONT_BOLD
                elif r_idx % 2 == 1 and c_i < 12:
                    cell.fill = FILL_ZEBRA

        _set_widths(ws1, [10, 8, 22, 14, 20, 36, 26, 16, 12, 11, 12, 14, 15, 8, 18, 16, 28, 12, 10, 20, 36, 28, 28])

        # ==========================================================
        # Sheet 3: B_代表整机校准样本（52 项）
        # ==========================================================
        ws2 = wb.create_sheet("B_代表整机校准样本")
        headers_b = [
            "样本序号", "优先级", "机型类别", "厂商", "型号", "标准ID", "当前模板",
            "当前模型参考价(元)", "当前BOM拆分摘要", "采集重点指引",
            # 待采集填写列（蓝色表头）
            "采集状态", "实际配置原文(核数/节点/容量/扩展柜)", "采集总价(原币)", "币种", "折合人民币含税(元)",
            "报价性质", "是否含商业软件许可", "质保年限", "价格日期", "来源级别", "来源名称",
            "来源链接URL", "证据文件名", "官网规格书URL或PDF", "采集备注"
        ]
        _style_header(ws2, headers_b, split_input_from=11)

        matched_rep = 0
        for idx, (prio, model_name, guide) in enumerate(REP_MODELS, start=1):
            d = dev_by_model.get(model_name)
            if not d:
                raise SystemExit(f"代表机型未在库中找到: {model_name}")
            matched_rep += 1
            res = ctx.compute_device(d)
            ref = res.get("reference_price") or 0.0
            bom_desc = " + ".join(
                f"{pn}×{int(qty) if float(qty).is_integer() else qty}"
                for pn, qty in tpl_bom_map.get(d.template_id, [])
            )
            base_p = res.get("base_price") or 0.0
            bom_summary = f"底座 {base_p:,.0f} + {bom_desc}" if bom_desc else f"底座 {base_p:,.0f}"

            row_vals = [
                f"M{idx:02d}", prio, d.machine_class, d.manufacturer, d.model, d.standard_id, d.template_id,
                round(float(ref), 0), bom_summary, guide,
                "", "", "", "", "", "", "", "", "", "", "", "", "", "", ""
            ]
            r_idx = idx + 1
            ws2.row_dimensions[r_idx].height = 30
            for c_i, val in enumerate(row_vals, start=1):
                cell = ws2.cell(row=r_idx, column=c_i, value=val)
                cell.font = FONT_BODY
                cell.border = BORDER
                if c_i in (1, 2, 3, 6, 7):
                    cell.alignment = ALIGN_C
                elif c_i == 8:
                    cell.alignment = ALIGN_R
                    cell.number_format = "#,##0"
                else:
                    cell.alignment = ALIGN_L
                if c_i == 2:
                    cell.fill = FILL_P1 if prio == "P1" else FILL_P2
                    cell.font = FONT_BOLD
                elif r_idx % 2 == 1 and c_i < 11:
                    cell.fill = FILL_ZEBRA

        _set_widths(ws2, [10, 8, 14, 18, 28, 13, 20, 18, 38, 38, 14, 34, 15, 8, 18, 16, 16, 10, 12, 10, 20, 36, 28, 32, 26])

        # ==========================================================
        # Sheet 4: C_填写示例与字段字典
        # ==========================================================
        ws3 = wb.create_sheet("C_填写示例与字段字典")
        _style_header(ws3, ["字段名", "允许取值 / 格式要求", "填写范例"], split_input_from=99)
        dict_rows = [
            ("采集状态", "已找到 / 部分找到 / 无公开报价", "已找到"),
            ("币种", "CNY / USD / EUR / CAD", "USD（外币按 1 USD = 7.10 CNY 乘 1.13 增值税折算填入人民币列，并保留原币）"),
            ("报价性质", "官网目录价 / 政府招标中标价 / 政采框架直购价 / 渠道公开报价 / 行业媒体报道价", "官网目录价（如 Oracle Engineered Systems Price List PDF）"),
            ("是否含商业软件许可", "仅硬件 / 含软件未拆 / 含软件已拆出硬件价 / 不适用", "仅硬件（Oracle 价目表中 Exadata 硬件与 DB 许可分列）"),
            ("来源级别", "A / B / C（禁止提交无据的 D 级猜测）", "A（原厂官方 PDF 或中国政府采购网中标公告）"),
            ("证据文件名", "{序号}_{简称}_{YYYYMMDD}.{pdf|png|html}", "M22_Oracle_Exadata_X10M_PriceList_20261126.pdf"),
            ("范例 1（A 级目录价）", "M22 | EXADATA X10M 1/4配置 | 已找到 | 2×DB(192核/3TB) + 3×HC存储(264TB/台) + 2×RoCE交换机", "原币 560,000 USD | 折合 4,492,880 元 | 官网目录价 | 仅硬件 | A 级 | oracle.com/assets/engineered-systems-pricelist.pdf"),
            ("范例 2（A 级中标价）", "M39 | 深信服 aServer-2205 | 已找到 | 2U双路 6330×2 / 512G / 2×960G+6×8T + HCI软件授权 | 3年质保", "原币 218,000 CNY | 折合 218,000 元 | 政府招标中标价 | 含软件未拆 | A 级 | ccgp.gov.cn/..."),
            ("范例 3（无公开报价）", "M04 | 华为 CloudMatrix 384 | 无公开报价", "备注写明已检索华为官网、中国政府采购网、采招网无单价披露，仅媒体估算不作为 A/B 级录入"),
        ]
        for r_i, (k, v, ex) in enumerate(dict_rows, start=2):
            ws3.row_dimensions[r_i].height = 28
            for c_i, val in enumerate((k, v, ex), start=1):
                c = ws3.cell(row=r_i, column=c_i, value=val)
                c.font = FONT_BOLD if c_i == 1 else FONT_BODY
                c.alignment = ALIGN_L
                c.border = BORDER
                if r_i % 2 == 1:
                    c.fill = FILL_ZEBRA
        _set_widths(ws3, [22, 54, 62])

        xlsx_path = OUT_DIR / "10_专属模型BOM与参考价校准采集.xlsx"
        wb.save(xlsx_path)

        # ==========================================================
        # Markdown 1: 采集标准
        # ==========================================================
        std_md = f"""# 任务 10：专属模型（549 台）BOM 组件单价与代表整机参考价校准采集标准

- 创建日期：2026-11-26
- 对应工作簿：`10_专属模型BOM与参考价校准采集.xlsx`
- 证据归档目录：`10_专属模型校准采集_evidence/`
- 覆盖范围：**50 个推算待校准 BOM 组件**（Sheet A） + **52 台代表整机校准样本**（Sheet B），对应全库 6 大专属类别共 **549 台**设备（大型机 20、整机柜 19、数据库一体机 76、中间件一体机 10、超融合一体机 262、备份一体机 162）。

---

## 一、核心采集口径（必须严格遵守）

1. **三价分离原则（D-065）**：
   - 本任务统一采集 **「市场价（新品等效价）」**：在售机型采当前新品公开价/中标价；停产机型（如 IBM z14/z15、Exadata X8M/X9M、Exalogic X3/X4）采**当年上市或最后在售时的新机目录价/历史中标价**。
   - **严禁**拿二手翻新价、eBay/闲鱼拆机备件价直接冒充新品市场价（如只能查到二手价，请在采集状态填「无公开报价」并在备注注明二手线索，勿填入价格列）。
2. **软硬分离原则**：
   - 大型机（z/OS）、数据库一体机（Oracle DB EE / Exadata Storage Software）、超融合（vSAN / Nutanix AOS / 深信服 HCI）、备份一体机（NetBackup / AnyBackup）常常存在「仅硬件价」与「含商业软件许可价」巨大差异。
   - 采集时必须在**「是否含商业软件许可」**列明确标注：`仅硬件` / `含软件未拆` / `含软件已拆出硬件价`。
   - **Oracle 工程系统（Exadata / ODA / ZDLRA / BDA / Exalogic / SuperCluster）**：优先检索 Oracle 官方公开的 **Oracle Engineered Systems Price List（PDF）**，该价目表直接分列硬件机柜、单计算节点、单存储节点、扩展柜的美元目录价，是最高优先级的 **A 级** 来源！
3. **配置必须完整可核对**：
   - 整机样本必须在「实际配置原文」列写清影响价格的核心维度：
     - **整机柜**：机柜 U 数、计算节点数、是否液冷、是否含 GPU/NPU 加速卡；
     - **大型机**：框数（单框/多框）、激活核心数（CP/IFL）、内存 TB 数、I/O 抽屉数；
     - **数据库/中间件一体机**：1/8·1/4·1/2·满配 或具体「计算节点数 + 存储节点数」、HC 还是 EF 全闪；
     - **超融合一体机**：节点数、CPU/内存/盘容（全闪或混闪）、是否含超融合软件；
     - **备份一体机**：机头型号、裸容量/可用容量（TB）、是否含外接 4U/5U 扩展柜及柜数、是否含备份软件。
4. **税费与汇率换算统一口径**：
   - 外币报价请在「采集单价(原币)」与「币种」保留原值；「折合人民币含税(元)」按系统当前参数 `1 USD = 7.10 CNY × 1.13（13% 增值税）` 折算（即 `原美元 × 8.023`）。
   - 国内政企中标价通常已含税，直接填原值并在备注注明是否含 3 年/5 年维保。

---

## 二、来源分级与拒收红线

| 级别 | 认可来源 | 验收态度 |
|---|---|---|
| **A 级** | ① 厂商官方价目表 PDF（如 Oracle Price List、IBM 官方公告、NVIDIA 官方披露）<br>② 中国政府采购网（ccgp.gov.cn）、各地公共资源交易中心、央企/金融招投标中标公告原文（含分项配置与单价） | **直接采纳**（主校准锚点） |
| **B 级** | 厂商授权总代/政采商城/海外大型企业 IT 分销商（CDW、Insight、SHI、政采云、京东政企等）带配置的公开标价 | **采纳**（按目录/渠道折扣换算） |
| **C 级** | 行业权威研报（SemiAnalysis、Gartner、IDC）或权威财经科技报道（需 ≥2 个独立来源互证） | **参考采纳**（仅用于无 A/B 级公开价的尖端机型如 GB200/CloudMatrix） |
| **D 级** | 无来源链接、AI 自行估算、论坛/知乎无据猜测、打包总价无法拆出单台配置 | **一律拒收退回** |

### 强制验收红线（违反任意一条整批退回）
1. **禁止编造价格与链接**：查不到的型号如实填「无公开报价」并注明已检索渠道。
2. **强制证据归档**：每条「已找到/部分找到」必须同时提供 **有效 URL** + **本地存档文件**（PDF、网页完整截图 PNG 或原始 HTML），存入 `10_专属模型校准采集_evidence/` 目录，文件命名：`{{序号}}_{{简称}}_{{YYYYMMDD}}.{{ext}}`。
3. **优先保 P1**：先完成全部 **P1** 项（高单价与高影响台数），再推进 P2/P3。

---

## 三、交付物清单

1. 填报完成的工作簿：`10_专属模型BOM与参考价校准采集_结果_YYYY-MM-DD.xlsx`（保留原表头、序号与公式列，不要删改前段只读列）。
2. 证据目录打包：`10_专属模型校准采集_evidence/`（或压缩包 `10_专属模型校准采集_evidence_YYYY-MM-DD.zip`）。
3. 简短采集总结（说明 P1 完成率、哪些品类有官方价目表、哪些品类国内无公开单价）。
"""
        std_path = OUT_DIR / "10_专属模型BOM与参考价校准采集_采集标准.md"
        std_path.write_text(std_md, encoding="utf-8")

        # ==========================================================
        # Markdown 2: 可直接粘贴给采集智能体的任务说明
        # ==========================================================
        prompt_md = f"""# 任务 10：给采集智能体的直接指令（可复制粘贴）

请完成「任务 10：专属模型（549 台）BOM 组件单价与代表整机参考价校准采集」，工作目录位于：
`pilot/采集任务_20261126/`

### 输入文件
1. 待填报工作簿：`10_专属模型BOM与参考价校准采集.xlsx`（重点填写蓝色表头列，包含 `A_BOM组件单价采集` 50 项与 `B_代表整机校准样本` 52 项）
2. 详细规范：`10_专属模型BOM与参考价校准采集_采集标准.md`（执行前务必通读）

### 核心要求
1. **严格按优先级推进**：先完成两张表中的全部 **P1** 项，再完成 P2/P3 项。
2. **高命中突破口（优先检索）**：
   - **Oracle 工程系统（Exadata / ODA / ZDLRA / BDA / Exalogic / SuperCluster）**：直接检索 `Oracle Engineered Systems Price List PDF`（oracle.com 官方公开价目表），一次可拿下十余项 A 级硬件单价！
   - **国内政采中标价**：针对浪潮 SR-AI/ORS3000S、华为 Atlas 900 A2 PoD / OceanProtect X6000·X8000 / FusionCube 1000、深信服 aServer、联想 HX650/VX650、爱数 AB4000、鼎甲 DK2000、Veritas NBU5250/5360，优先检索中国政府采购网及各省市公共资源交易中心中标公告（需带配置与单价）。
   - **NVIDIA GB200/GB300 NVL72 & IBM z16/LinuxONE 4**：检索官方公告、授权分销商公开价或权威研报（SemiAnalysis 等，C 级需双源互证）。
3. **口径铁律**：
   - 只采新品市场价/当年上市价，不拿二手拆机价充数；
   - 必须明确标出「是否含商业软件许可」与具体配置（节点数/核数/内存/容量/扩展柜）；
   - 每条已找到的记录必须保存本地证据文件至 `10_专属模型校准采集_evidence/` 并填写来源 URL；
   - 查无结果如实标「无公开报价」，严禁编造。

### 交付物
- `10_专属模型BOM与参考价校准采集_结果_YYYY-MM-DD.xlsx`
- `10_专属模型校准采集_evidence/`（证据截图/PDF/HTML）
"""
        prompt_path = OUT_DIR / "10_专属模型BOM与参考价校准采集_任务说明.md"
        prompt_path.write_text(prompt_md, encoding="utf-8")

        (OUT_DIR / "10_专属模型校准采集_evidence").mkdir(exist_ok=True)

        p1_a = sum(1 for p in parts if (sum(tpl_dev_cnt.get(t, 0) for t in part_tpls.get(p.pn, set())) >= 20 or (ctx.part_price(p) or 0) >= 400000 or p.pn.startswith(("RACK-TRAY-", "MF-", "EXA-DB-NEW", "EXA-CELL-NEW", "EXA-DB-MID", "EXA-CELL-MID"))))
        p1_b = sum(1 for pr, _, _ in REP_MODELS if pr == "P1")
        print(f"生成完成: {OUT_DIR}")
        print(f"  - 工作簿: {xlsx_path.name} ({xlsx_path.stat().st_size:,} bytes)")
        print(f"    * Sheet A_BOM组件单价采集: {len(parts)} 项（其中 P1: {p1_a} 项）")
        print(f"    * Sheet B_代表整机校准样本: {matched_rep} 项（其中 P1: {p1_b} 项）")
        print(f"  - 采集标准: {std_path.name}")
        print(f"  - 智能体任务说明: {prompt_path.name}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
