#!/usr/bin/env python3
"""生成《联想零整比试点》工作簿。

目的：用 30–50 台联想 ThinkSystem 服务器验证“品类 × 品牌一个零整比 R”是否成立。
只产出 Excel，不改系统代码、不写数据库。

用法：
    python scripts/build_lenovo_pilot_workbook.py [输出路径]
默认输出：pilot/联想零整比试点.xlsx

机型清单来自本地库 device_inventory（manufacturer='联想/Lenovo', tertiary_category='X86服务器'，
device_series in ThinkSystem/ThinkSystem SN/ThinkAgile VX），已剔除联想不存在的 G 后缀型号。

v2（2026-10-17）格式变更：
- 标准配置以“配置ID”为键（而非型号名），为同一型号多时期配置预留；
- 机型清单新增 机型类别 / 现库价基准日期 / 配置基准日期 / 配置依据；
- 部件库新增 部件子类(SSD/HDD/GPU…) / 维保剔除标记(GPU/SSD) / 价格类型 / 价格基准日期；
- BOM 的部件类、子类、描述、标记、单价全部按 PN 从部件库带出，行级可用“标记覆盖”列调整；
- 机型清单同时算 全配 / 不含GPU / 不含GPU不含SSD 三个口径的部件合计与 R；
- R分析 三口径统计，并按机型类别分组。
"""
from __future__ import annotations

import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

FONT = "Arial"
F_NORMAL = Font(name=FONT, size=10)
F_BOLD = Font(name=FONT, size=10, bold=True)
F_TITLE = Font(name=FONT, size=14, bold=True)
F_INPUT = Font(name=FONT, size=10, color="0000FF")
F_LINK = Font(name=FONT, size=10, color="008000")
F_NOTE = Font(name=FONT, size=9, italic=True, color="666666")
FILL_HEAD = PatternFill("solid", fgColor="D9E1F2")
FILL_INPUT = PatternFill("solid", fgColor="FFFF00")
FILL_EXAMPLE = PatternFill("solid", fgColor="F2F2F2")
WRAP = Alignment(wrap_text=True, vertical="top")

# (现库ID, 现库型号, 标准名, 机型类别, 平台/代际, 外形, 现库整机价, 资料来源(全球=PSREF), 备注)
MODELS = [
    (3641881, "SR630", "ThinkSystem SR630", "主流机架(1-2路)", "Xeon Scalable 1/2代", "1U", 28500, "全球", ""),
    (3641885, "SR630 V3", "ThinkSystem SR630 V3", "主流机架(1-2路)", "Xeon Scalable 4/5代", "1U", 28500, "全球", ""),
    (3641886, "SR630 V4", "ThinkSystem SR630 V4", "主流机架(1-2路)", "Xeon 6", "1U", 28500, "全球", "新机型，核实 PSREF 是否已收录"),
    (3641890, "SR635", "ThinkSystem SR635", "主流机架(1-2路)", "AMD EPYC 7002/7003 单路", "1U", 30000, "全球", ""),
    (3641891, "SR645", "ThinkSystem SR645", "主流机架(1-2路)", "AMD EPYC 7002/7003 双路", "1U", 31000, "全球", ""),
    (3641878, "SR570", "ThinkSystem SR570", "主流机架(1-2路)", "Xeon Scalable 1/2代", "1U", 24000, "全球", ""),
    (3641865, "SR530", "ThinkSystem SR530", "主流机架(1-2路)", "Xeon Scalable 1/2代", "1U", 22500, "全球", ""),
    (3641860, "SR250", "ThinkSystem SR250", "入门单路", "Xeon E-2200/2300 单路", "1U", 18000, "全球", ""),
    (3641861, "SR258", "ThinkSystem SR258", "入门单路", "Xeon E 单路", "1U", 19500, "LenovoPress+中国支持站", "中国区机型，MT 7Y53"),
    (3641858, "SR150", "ThinkSystem SR150", "入门单路", "Xeon E 单路", "1U", 15000, "全球", ""),
    (3641880, "SR590", "ThinkSystem SR590", "主流机架(1-2路)", "Xeon Scalable 1/2代", "2U", 27000, "全球", "库内无外形备注，实为 2U"),
    (3641871, "SR550", "ThinkSystem SR550", "主流机架(1-2路)", "Xeon Scalable 1/2代", "2U", 23250, "全球", ""),
    (3641892, "SR650", "ThinkSystem SR650", "主流机架(1-2路)", "Xeon Scalable 1/2代", "2U", 33000, "全球", ""),
    (3641893, "SR650 V2", "ThinkSystem SR650 V2", "主流机架(1-2路)", "Xeon Scalable 3代", "2U", 33000, "全球", ""),
    (3641894, "SR650 V3", "ThinkSystem SR650 V3", "主流机架(1-2路)", "Xeon Scalable 4/5代", "2U", 33000, "全球", ""),
    (3641895, "SR650 V4", "ThinkSystem SR650 V4", "主流机架(1-2路)", "Xeon 6", "2U", 33000, "全球", "新机型，核实 PSREF 是否已收录"),
    (3641898, "SR655", "ThinkSystem SR655", "主流机架(1-2路)", "AMD EPYC 7002/7003 单路", "2U", 33000, "全球", ""),
    (3641903, "SR665", "ThinkSystem SR665", "主流机架(1-2路)", "AMD EPYC 7002/7003 双路", "2U", 35000, "全球", ""),
    (3641906, "SR670", "ThinkSystem SR670", "GPU", "Xeon Scalable 2代 GPU", "2U", 40000, "全球", "库备注 3U，实为 2U"),
    (3641907, "SR670 V2", "ThinkSystem SR670 V2", "GPU", "Xeon Scalable 3代 GPU", "3U", 40000, "全球", ""),
    (3641908, "SR675", "ThinkSystem SR675 V3", "GPU", "AMD EPYC 9004 GPU", "3U", 45000, "全球", "库内缺 V3 后缀"),
    (3641899, "SR658", "ThinkSystem SR658", "主流机架(1-2路)", "Xeon Scalable 2代", "2U", 36000, "LenovoPress+中国支持站", "中国区机型"),
    (3641900, "SR658H V2", "ThinkSystem SR658H V2", "主流机架(1-2路)", "海光 C86", "2U", 36000, "LenovoPress+中国支持站", "国产 CPU，中国区机型"),
    (3641902, "SR660 V2", "ThinkServer SR660 V2", "主流机架(1-2路)", "Xeon Scalable 3代", "2U", 35000, "LenovoPress+中国支持站", "品牌为 ThinkServer（非 ThinkSystem），MT 7D6L，仅中国大陆及香港"),
    (3641904, "SR668", "ThinkServer SR668 V2", "主流机架(1-2路)", "Xeon Scalable 3代", "2U", 36000, "LenovoPress+中国支持站", "库内为 SR668；联想支持站仅见 SR668 V2（ThinkServer，MT 7D6L），核实是否同一机型"),
    (3641909, "SR850", "ThinkSystem SR850", "多路(4/8路)", "Xeon Scalable 1/2代 四路", "2U", 90000, "全球", "四路机型，实为 2U"),
    (3641910, "SR850P", "ThinkSystem SR850P", "多路(4/8路)", "Xeon Scalable 2代 四路", "2U", 90000, "全球", "四路机型，实为 2U"),
    (3641911, "SR860", "ThinkSystem SR860", "多路(4/8路)", "Xeon Scalable 1/2代 四路", "4U", 95000, "全球", ""),
    (3641913, "SR950", "ThinkSystem SR950", "多路(4/8路)", "Xeon Scalable 1/2代 八路", "4U", 200000, "全球", ""),
    (3641912, "SR868", "ThinkSystem SR868", "多路(4/8路)", "Xeon Scalable 四路", "4U", 100000, "LenovoPress+中国支持站", "中国区机型；联想知识库有定制配置价样本（如 4×5218 配置 72,000）"),
    (3641914, "ST250", "ThinkSystem ST250", "塔式", "Xeon E-2100/2200 单路", "塔式", 8000, "全球", ""),
    (3641916, "ST50", "ThinkSystem ST50", "塔式", "Xeon E-2100 单路", "塔式", 12000, "全球", ""),
    (3641917, "ST550", "ThinkSystem ST550", "塔式", "Xeon Scalable 1/2代", "塔式", 19500, "全球", ""),
    (3641918, "ST558", "ThinkSystem ST558", "塔式", "Xeon Scalable", "塔式", 25000, "LenovoPress+中国支持站", "中国区机型，MT 7Y15/7Y16，pubs.lenovo.com 有完整文档"),
    (3641919, "ST650 V2", "ThinkSystem ST650 V2", "塔式", "Xeon Scalable 3代", "塔式", 62000, "全球", ""),
    (3641854, "SD530", "ThinkSystem SD530", "高密", "Xeon Scalable 1/2代 高密", "2U4节点", 35000, "全球", "价格为单节点还是整机箱需核"),
    (3641856, "SD650", "ThinkSystem SD650", "高密", "Xeon Scalable 液冷", "高密", 70000, "全球", ""),
    (3641989, "SN550", "ThinkSystem SN550", "刀片", "Xeon Scalable 刀片", "刀片", 26000, "全球", ""),
    (3641990, "SN850", "ThinkSystem SN850", "刀片", "Xeon Scalable 四路刀片", "刀片", 50000, "全球", ""),
    (3641857, "SE350", "ThinkSystem SE350", "边缘", "Xeon D 边缘", "边缘", 12000, "全球", ""),
]

PART_KINDS = ["机箱", "CPU", "内存", "硬盘", "RAID/HBA", "网卡", "电源", "GPU", "其他"]
PART_SUBKINDS = {
    "机箱": ["底座", "底座余额"], "CPU": ["Intel", "AMD", "海光", "鲲鹏", "飞腾", "兆芯"],
    "内存": ["DDR4", "DDR5"], "硬盘": ["SSD", "HDD", "NVMe", "M.2"],
    "RAID/HBA": ["RAID", "HBA"], "网卡": ["1G", "10G", "25G", "100G"], "电源": ["AC", "DC"],
    "GPU": ["数据中心", "专业卡", "消费级"], "其他": ["TPM", "加密", "线缆", "导轨", "其他"],
}
EXCLUSION_TAGS = ["GPU", "SSD"]            # 维保报价“不含 GPU / 不含 SSD”对应的行级标记
PRICE_TYPES = ["官网单品", "官网差分推算", "官网内插", "余额法", "配置器选件价", "经销商报价"]
CONFIG_BASES = ["行业典型", "商城中位价", "项目实配", "官网满配", "其他平台", "参数推算"]
ANCHOR_KINDS = ["官网实测", "其他平台", "参数推算"]
MODEL_CATEGORIES = ["主流机架(1-2路)", "入门单路", "多路(4/8路)", "GPU", "塔式", "高密", "刀片", "边缘"]

# 示例 BOM（SR650 V2 一台典型 2U 双路配置）。PN 为示例格式，须以 PSREF 为准。
# (配置ID, 机型, PN, 数量)
EXAMPLE_BOM = [
    ("SR650 V2#示例", "ThinkSystem SR650 V2", "7Z73CTO1WW(示例)", 1),
    ("SR650 V2#示例", "ThinkSystem SR650 V2", "4XG7A63411(示例)", 2),
    ("SR650 V2#示例", "ThinkSystem SR650 V2", "4X77A08633(示例)", 8),
    ("SR650 V2#示例", "ThinkSystem SR650 V2", "7XB7A00027(示例)", 8),
    ("SR650 V2#示例", "ThinkSystem SR650 V2", "4XB7A72439(示例)", 2),
    ("SR650 V2#示例", "ThinkSystem SR650 V2", "4Y37A09728(示例)", 1),
    ("SR650 V2#示例", "ThinkSystem SR650 V2", "7ZT7A00537(示例)", 1),
    ("SR650 V2#示例", "ThinkSystem SR650 V2", "4P57A26294(示例)", 2),
    ("SR650 V2#示例", "ThinkSystem SR650 V2", "4X67A76774(示例)", 1),
]

# (PN, 部件类, 部件子类, 维保剔除标记, 描述, 关键参数, 单价, 价格类型, 价格来源, 价格基准日期, 通用部件)
EXAMPLE_PARTS = [
    ("7Z73CTO1WW(示例)", "机箱", "底座", "", "SR650 V2 2.5\" 底座（CTO）", "2U / 24×2.5\" / 双路", 18000, "配置器选件价", "联想官网配置器", "2026-10-15", "ThinkSystem SR650 V2"),
    ("4XG7A63411(示例)", "CPU", "Intel", "", "Intel Xeon Silver 4314 16C 135W 2.4GHz", "LGA4189 / Ice Lake / 135W", 9800, "配置器选件价", "联想官网配置器", "2026-10-15", "Intel Xeon Silver 4314"),
    ("4X77A08633(示例)", "内存", "DDR4", "", "32GB TruDDR4 3200MHz 2Rx4 RDIMM", "DDR4-3200 / 32GB / RDIMM", 1650, "配置器选件价", "联想官网配置器", "2026-10-15", "JEDEC 32GB DDR4-3200 2Rx4 RDIMM"),
    ("7XB7A00027(示例)", "硬盘", "HDD", "", "2.5\" 1.2TB 10K SAS 12Gb HS HDD", "2.5\" / SAS 12Gb / 1.2TB / 10K", 1900, "配置器选件价", "联想官网配置器", "2026-10-15", "Seagate/Toshiba 1.2TB 10K SAS"),
    ("4XB7A72439(示例)", "硬盘", "SSD", "SSD", "2.5\" 960GB SATA 企业级 SSD", "2.5\" / SATA / 960GB", 2199, "配置器选件价", "联想官网配置器", "2026-10-15", "Samsung PM893 960GB"),
    ("4Y37A09728(示例)", "RAID/HBA", "RAID", "", "RAID 940-8i 4GB Flash", "PCIe 4.0 x8 / 8 口 / 4GB", 5200, "配置器选件价", "联想官网配置器", "2026-10-15", "Broadcom 9560-8i"),
    ("7ZT7A00537(示例)", "网卡", "10G", "", "Intel X710-DA2 10Gb 2-Port SFP+", "PCIe 3.0 x8 / 2×SFP+", 2600, "配置器选件价", "联想官网配置器", "2026-10-15", "Intel X710-DA2"),
    ("4P57A26294(示例)", "电源", "AC", "", "750W 230V Titanium HS PSU", "750W / 钛金", 1800, "配置器选件价", "联想官网配置器", "2026-10-15", "Lenovo 750W Titanium PSU"),
    ("4X67A76774(示例)", "GPU", "数据中心", "GPU", "NVIDIA A10 24GB PCIe", "PCIe 4.0 / 24GB / 150W", 32000, "配置器选件价", "联想官网配置器", "2026-10-15", "NVIDIA A10"),
]

DATA_ISSUES = [
    ("型号不存在", "SR530 G2–G6、SR550 G2–G6、SR630 G2–G7 共 16 条", "联想代际命名为 V2/V3/V4，无 G 后缀；疑为模板批量生成", "未纳入试点；清洗阶段应删除或并入对应 V 代际", "高"),
    ("价格不分代际", "SR630 全系 28,500；SR650 V1–V6 全部 33,000；SR530/SR550 各代同价", "现有 device_price 是“型号族价”而非代际价", "R 必须按代际分组观察；族价会带来系统性偏差", "高"),
    ("型号存疑", "SR650 V5、SR650 V6", "截至 2026-10 联想产品线未见 V5/V6", "核实 PSREF；若不存在则删除", "中"),
    ("系列标错", "R350 G7、R510/R520/R525（万全）；RS270/RS350/RS530/RS650、TS140/TS150/TS250/TS560/TS70X/TS80X（ThinkServer）；HG680X/HG690", "被标为 ThinkSystem，实为万全 / ThinkServer / 其他产品线", "重标 device_series", "中"),
    ("外形标错", "SR590（库无备注，实 2U）；SR850/SR850P（四路 2U）；SR670 V1（备注 3U，实 2U）", "remarks 字段不可靠", "外形应进 L1 机型规格字段，不依赖 remarks", "中"),
    ("型号缺失", "SR630 V2 不在库中（有 V1/V3/V4）", "常见在售代际缺位", "补录", "低"),
    ("型号不完整", "SR675 缺 V3 后缀", "SR675 仅有 V3 一代", "补全为 SR675 V3", "低"),
    ("计价单位不明", "SD530 / SD650 / SN550 / SN850", "高密与刀片：价格是单节点还是整机箱不明确", "试点中逐台核实计价单位", "中"),
    ("品牌标错", "SR660 V2、SR668（V2）", "联想官方归为 ThinkServer（中国区自研线，MT 7D6L），非 ThinkSystem", "device_series 改为 ThinkServer；标准型号应带品牌前缀以免混淆", "中"),
    ("资料不在 PSREF", "SR258、SR658、SR658H V2、SR660 V2、SR668、SR868、ST558", "中国区机型不在全球 PSREF；无 psref.lenovo.com.cn 站点", "改用 Lenovo Press 产品指南 / 中国数据中心支持站 / pubs.lenovo.com", "低"),
]


def set_widths(ws, widths):
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w


def write_header(ws, row, headers):
    for c, h in enumerate(headers, start=1):
        cell = ws.cell(row=row, column=c, value=h)
        cell.font = F_BOLD
        cell.fill = FILL_HEAD
        cell.alignment = WRAP


def style_range(ws, min_row, max_row, min_col, max_col, font=F_NORMAL):
    for r in range(min_row, max_row + 1):
        for c in range(min_col, max_col + 1):
            cell = ws.cell(row=r, column=c)
            cell.font = font
            cell.alignment = WRAP


def build_readme(wb):
    ws = wb.active
    ws.title = "说明"
    ws["A1"] = "联想零整比试点工作簿"
    ws["A1"].font = F_TITLE
    lines = [
        ("目的", "验证“品类 × 品牌一个零整比 R”是否成立。R = 标准配置部件 OEM 单价合计 ÷ 现库整机价。若 R 在联想 ThinkSystem 服务器内分布稳定，整体方案成立；若离散，回头检查公式或现有整机价。"),
        ("范围", f"{len(MODELS)} 台联想 ThinkSystem 服务器，来自本地库 device_inventory，已剔除联想不存在的 G 后缀型号（见“数据问题记录”）。"),
        ("标准配置", "标准配置 = 该机型在行业中的典型落地配置（GPU 机型 = 4 卡满配；多路机型 = CPU 槽位装满；主流双路 = 2 颗 CPU），不是商城最低配。每套配置一个“配置ID”（如 SR630#2019-CascadeLake），同一型号不同时期可有多套，机型清单通过配置ID 取数，并记录“配置基准日期”和“配置依据”。"),
        ("步骤 1", "全球机型：PSREF https://psref.lenovo.com/Product/Servers_/ （站内右上角可切换国家/地区；也可用 https://psref.lenovo.com/search/ 按型号或 MT 搜）。按“机型清单”逐台确定标准配置，把部件逐行填进“标准配置BOM”（配置ID、机型、联想 PN、数量）；部件类/子类/描述/标记/单价由 PN 从“部件库”自动带出。"),
        ("步骤 1b", "中国区机型（资料来源列标“LenovoPress+中国支持站”）不在全球 PSREF。用：① Lenovo Press 产品指南 https://lenovopress.lenovo.com/ （搜型号，含部件 PN 表）；② 联想中国数据中心支持站 https://datacentersupport.lenovo.com/cn/zc/ （按 MT 查，含产品手册）；③ https://pubs.lenovo.com/ （用户指南/维护手册，含 FRU 表）。"),
        ("步骤 2", "把出现过的每个联想 PN 填进“部件库”：部件类、部件子类（硬盘必须分 SSD/HDD）、维保剔除标记（GPU 卡填 GPU，SSD 填 SSD，其余留空）、OEM 单价、价格类型、价格来源、价格基准日期。同一 PN 只填一次。"),
        ("剔除标记", "维保报价会出现“不含 GPU”“不含 SSD”两种口径。部件库的“维保剔除标记”是部件级默认值；BOM 的“标记覆盖”列可对单行改写（填 GPU / SSD，或填“无”取消标记）。机型清单据此同时给出 全配 / 不含GPU / 不含GPU不含SSD 三个口径的部件合计与 R。"),
        ("补充锚价", "联想中国知识库 https://www.lenovo.com.cn/wiki/server/ 列有大量“定制配置 + 售价”条目（如 SR868 4×5218/8×32G/4×2.4T/R730-8i/2×1100W = 72,000 元）。这是“配置 + 整机价”成对的现成样本，可作为第二校准源与现库价对照（见“官网配置采集”表）。注意它是零售定制价，口径需单独标注。"),
        ("步骤 3", "回到“机型清单”，看每台的 部件合计 / 覆盖率 / 三个 R 自动算出；“R分析”汇总三口径的中位数、离散度与结论，并按机型类别分组。"),
        ("通过标准", "① 有效样本 ≥ 30；② R(全配) 的变异系数 CV ≤ 20%（阈值可在“R分析”调整）；③ 标准配置部件价覆盖率 ≥ 90%。GPU 机型以 R(不含GPU) 参与跨类别比较。"),
        ("颜色约定", "黄色底 + 蓝字 = 需要你填写；黑字 = 公式，勿改；灰底行 = 示例，填真实数据前删除；红字行 = 余额法虚拟行或推算价，需审核。"),
        ("价格口径", "优先填联想 OEM 选件价（官网配置器选件价）；无法取得时用官网单品价、官网配置差分推算或余额法，并在“价格类型”列如实标注。不要填京东散件价或备件 FRU 价。"),
        ("日期口径", "现库价基准日期：device_price 的生效/采集日期（现库无此字段，先留空并记入数据问题）。配置基准日期：标准配置对应的销售时期。价格基准日期：部件单价的查询日期。三者将对应数据库的 as_of 字段。"),
        ("单位", "价格单位：人民币元，含税与否请在“部件库”价格来源列注明并保持一致。"),
        ("数据来源", "机型与现库价：本地 PostgreSQL device_inventory_ai_quote_test.device_inventory，查询日期 2026-10-15。PN 与标准配置：联想 PSREF。价格：联想官网配置器。"),
        ("不做的事", "本工作簿不改系统代码、不写数据库。结论用于决定是否进入表结构设计阶段。"),
    ]
    r = 3
    for k, v in lines:
        ws.cell(row=r, column=1, value=k).font = F_BOLD
        ws.cell(row=r, column=2, value=v).font = F_NORMAL
        ws.cell(row=r, column=2).alignment = WRAP
        r += 1
    set_widths(ws, [12, 110])
    for rr in range(3, r):
        ws.row_dimensions[rr].height = 32


def build_models(wb):
    ws = wb.create_sheet("机型清单")
    headers = [
        "序号", "现库ID", "现库型号", "PSREF标准名", "机型类别", "平台/代际", "外形",
        "现库整机价(元)", "现库价基准日期", "配置ID", "配置基准日期", "配置依据",
        "部件合计-全配(元)", "其中GPU(元)", "其中SSD(元)", "合计-不含GPU(元)", "合计-不含GPU不含SSD(元)",
        "已定价行数", "BOM总行数", "价格覆盖率",
        "R-全配", "R-不含GPU", "R-不含GPU不含SSD",
        "资料来源", "填报状态", "备注",
        "锚价口径", "整机锚价(元)",
        "R全配|官网实测", "R全配|其他平台", "R全配|参数推算",
        "R不含GPU|官网实测", "R不含GPU|其他平台", "R不含GPU|参数推算",
        "R裸机|官网实测", "R裸机|其他平台", "R裸机|参数推算",
    ]
    write_header(ws, 1, headers)
    n = len(MODELS)
    B = "标准配置BOM"
    for i, (dbid, dbm, std, cat, plat, form, price, site, note) in enumerate(MODELS, start=2):
        ws.cell(row=i, column=1, value=i - 1)
        ws.cell(row=i, column=2, value=dbid)
        ws.cell(row=i, column=3, value=dbm)
        ws.cell(row=i, column=4, value=std)
        ws.cell(row=i, column=5, value=cat)
        ws.cell(row=i, column=6, value=plat)
        ws.cell(row=i, column=7, value=form)
        c = ws.cell(row=i, column=8, value=price)
        c.number_format = "#,##0"
        ws.cell(row=i, column=9, value=None)                      # 现库价基准日期（现库无字段）
        ws.cell(row=i, column=10, value=f"{dbm}#1")               # 配置ID 默认值，填报时改成有意义的 ID
        ws.cell(row=i, column=11, value=None)                     # 配置基准日期
        ws.cell(row=i, column=12, value=None)                     # 配置依据
        ws.cell(row=i, column=13, value=f"=SUMIFS({B}!$L:$L,{B}!$A:$A,$J{i})").number_format = "#,##0"
        ws.cell(row=i, column=14, value=f"=SUMIFS({B}!$M:$M,{B}!$A:$A,$J{i})").number_format = "#,##0"
        ws.cell(row=i, column=15, value=f"=SUMIFS({B}!$N:$N,{B}!$A:$A,$J{i})").number_format = "#,##0"
        ws.cell(row=i, column=16, value=f"=M{i}-N{i}").number_format = "#,##0"
        ws.cell(row=i, column=17, value=f"=M{i}-N{i}-O{i}").number_format = "#,##0"
        ws.cell(row=i, column=18, value=f'=COUNTIFS({B}!$A:$A,$J{i},{B}!$K:$K,">0")')
        ws.cell(row=i, column=19, value=f"=COUNTIFS({B}!$A:$A,$J{i})")
        ws.cell(row=i, column=20, value=f'=IF(S{i}=0,"",R{i}/S{i})').number_format = "0.0%"
        ws.cell(row=i, column=21, value=f'=IF(OR(H{i}=0,M{i}=0,T{i}<R分析!$B$4),"",M{i}/H{i})').number_format = "0.00"
        ws.cell(row=i, column=22, value=f'=IF(OR(H{i}=0,P{i}=0,T{i}<R分析!$B$4),"",P{i}/H{i})').number_format = "0.00"
        ws.cell(row=i, column=23, value=f'=IF(OR(H{i}=0,Q{i}=0,T{i}<R分析!$B$4),"",Q{i}/H{i})').number_format = "0.00"
        ws.cell(row=i, column=24, value=site)
        ws.cell(row=i, column=25, value="未开始")
        ws.cell(row=i, column=26, value=note)
        ws.cell(row=i, column=27, value=None)
        ws.cell(row=i, column=28, value=None).number_format = "#,##0"
        # 统计辅助列：只把对应口径的 R 抄出来，供 R分析 做 MEDIAN/STDEV（空值不参与）
        for col, src, kind in (
            (29, "U", "官网实测"), (30, "U", "其他平台"), (31, "U", "参数推算"),
            (32, "V", "官网实测"), (33, "V", "其他平台"), (34, "V", "参数推算"),
            (35, "W", "官网实测"), (36, "W", "其他平台"), (37, "W", "参数推算"),
        ):
            ws.cell(row=i, column=col, value=f'=IF($AA{i}="{kind}",{src}{i},"")').number_format = "0.00"
    style_range(ws, 2, n + 1, 1, 37)
    for i in range(2, n + 2):
        for col in (8, 9, 10, 11, 12, 25, 27, 28):
            ws.cell(row=i, column=col).font = F_INPUT
            ws.cell(row=i, column=col).fill = FILL_INPUT
    ws.cell(row=1, column=5).comment = Comment("取值：" + " / ".join(MODEL_CATEGORIES) + "。R 的分组维度，优先于外形。", "pilot")
    ws.cell(row=1, column=8).comment = Comment("来源：device_inventory.device_price，2026-10-15 查询。", "pilot")
    ws.cell(row=1, column=9).comment = Comment("device_price 的生效/采集日期。现库无此字段，先留空；对应数据库 as_of。", "pilot")
    ws.cell(row=1, column=10).comment = Comment("与“标准配置BOM”A 列完全一致。同一型号多时期配置用不同 ID（如 SR630#2017-Skylake / SR630#2019-CascadeLake），本行取哪套就填哪套。", "pilot")
    ws.cell(row=1, column=12).comment = Comment("取值：" + " / ".join(CONFIG_BASES), "pilot")
    ws.cell(row=1, column=21).comment = Comment("R-全配 = 部件合计(全配) ÷ 现库整机价。覆盖率低于“R分析”B4 阈值时不计算。", "pilot")
    ws.cell(row=1, column=22).comment = Comment("剔除带 GPU 标记的行后的 R。GPU 机型跨类别比较用这个。", "pilot")
    ws.cell(row=1, column=23).comment = Comment("同时剔除 GPU 与 SSD 标记行后的 R，对应维保“不含GPU不含SSD”口径。", "pilot")
    ws.cell(row=1, column=25).comment = Comment("未开始 / 已填（余额法） / 已填（其他平台） / 已填（参数推算） / 无法查到", "pilot")
    ws.cell(row=1, column=27).comment = Comment("取值：" + " / ".join(ANCHOR_KINDS) + "。通过/不通过只看官网实测。", "pilot")
    ws.cell(row=1, column=28).comment = Comment("整机锚价。官网实测=官网配置售价；其他平台=带配置的经销商/渠道价；参数推算=推算规则表中的公式。余额行单价 = 本列 − 已定价部件。", "pilot")
    ws.cell(row=1, column=29).comment = Comment("AC–AK 为统计辅助列，按锚价口径把 R 拆开，公式勿改。", "pilot")
    set_widths(ws, [5, 9, 11, 22, 14, 22, 8, 12, 11, 22, 11, 11, 13, 11, 11, 13, 15, 8, 8, 8, 8, 9, 11, 10, 16, 60, 12, 14, 14, 14, 14, 16, 16, 16, 14, 14, 14])
    ws.freeze_panes = "E2"
    ws.auto_filter.ref = f"A1:AK{n + 1}"


def build_bom(wb):
    ws = wb.create_sheet("标准配置BOM")
    headers = ["配置ID", "机型(PSREF标准名)", "联想PN", "数量",
               "部件类", "部件子类", "部件描述", "剔除标记(部件库)", "标记覆盖", "生效标记",
               "OEM单价(元)", "小计-全配(元)", "小计-GPU(元)", "小计-SSD(元)", "备注"]
    write_header(ws, 1, headers)
    for i, (cid, std, pn, qty) in enumerate(EXAMPLE_BOM, start=2):
        ws.cell(row=i, column=1, value=cid)
        ws.cell(row=i, column=2, value=std)
        ws.cell(row=i, column=3, value=pn)
        ws.cell(row=i, column=4, value=qty)
        ws.cell(row=i, column=15, value="示例行：填真实数据前删除")
        for c in range(1, 16):
            ws.cell(row=i, column=c).fill = FILL_EXAMPLE
    total_rows = 400
    P = "部件库"
    for i in range(2, total_rows + 2):
        # 文本列用 ""& 拼接，避免空单元格被 INDEX 取成 0
        lk_txt = lambda col: f'=IF($C{i}="","",IFERROR(""&INDEX({P}!${col}:${col},MATCH($C{i},{P}!$A:$A,0)),""))'
        lk_num = lambda col: f'=IF($C{i}="","",IFERROR(INDEX({P}!${col}:${col},MATCH($C{i},{P}!$A:$A,0)),""))'
        ws.cell(row=i, column=5, value=lk_txt("B"))
        ws.cell(row=i, column=6, value=lk_txt("C"))
        ws.cell(row=i, column=7, value=lk_txt("E"))
        ws.cell(row=i, column=8, value=lk_txt("D"))
        ws.cell(row=i, column=10, value=f'=IF($I{i}="",$H{i},IF($I{i}="无","",$I{i}))')
        ws.cell(row=i, column=11, value=lk_num("G")).number_format = "#,##0"
        ws.cell(row=i, column=12, value=f'=IF(OR($D{i}="",$K{i}=""),0,$D{i}*$K{i})').number_format = "#,##0"
        ws.cell(row=i, column=13, value=f'=IF($J{i}="GPU",$L{i},0)').number_format = "#,##0"
        ws.cell(row=i, column=14, value=f'=IF($J{i}="SSD",$L{i},0)').number_format = "#,##0"
        for c in (1, 2, 3, 4, 9, 15):
            cell = ws.cell(row=i, column=c)
            cell.font = F_INPUT
            if i > len(EXAMPLE_BOM) + 1 and c != 15:
                cell.fill = FILL_INPUT
    style_range(ws, 2, total_rows + 1, 5, 14)
    for i in range(2, total_rows + 2):
        for c in (1, 2, 3, 4, 9, 15):
            ws.cell(row=i, column=c).font = F_INPUT
    ws.cell(row=1, column=1).comment = Comment("必须与“机型清单”J 列完全一致，否则 SUMIFS 汇总不到。", "pilot")
    ws.cell(row=1, column=3).comment = Comment("按 PN 从“部件库”带出部件类/子类/描述/标记/单价，此处只填 PN 和数量。", "pilot")
    ws.cell(row=1, column=9).comment = Comment("行级覆盖：填 GPU 或 SSD 强制标记；填“无”取消部件库默认标记；留空用部件库默认值。", "pilot")
    ws.cell(row=1, column=11).comment = Comment("公式：按 PN 从“部件库”取价。此处不要手填，统一到“部件库”填。", "pilot")
    set_widths(ws, [24, 22, 18, 6, 9, 9, 44, 10, 8, 8, 11, 12, 11, 11, 40])
    ws.freeze_panes = "C2"
    ws.auto_filter.ref = f"A1:O{total_rows + 1}"


def build_parts(wb):
    ws = wb.create_sheet("部件库")
    headers = ["联想PN", "部件类", "部件子类", "维保剔除标记", "部件描述", "关键参数",
               "OEM单价(元)", "价格类型", "价格来源", "价格基准日期", "通用部件(厂商型号)", "备注"]
    write_header(ws, 1, headers)
    for i, row in enumerate(EXAMPLE_PARTS, start=2):
        vals = list(row) + ["示例行：填真实数据前删除"]
        for c, v in enumerate(vals, start=1):
            cell = ws.cell(row=i, column=c, value=v)
            cell.fill = FILL_EXAMPLE
        ws.cell(row=i, column=7).number_format = "#,##0"
    total_rows = 300
    for i in range(2, total_rows + 2):
        for c in range(1, 13):
            cell = ws.cell(row=i, column=c)
            cell.font = F_INPUT
            cell.alignment = WRAP
            if c == 7:
                cell.number_format = "#,##0"
            if i > len(EXAMPLE_PARTS) + 1 and c <= 11:
                cell.fill = FILL_INPUT
    ws.cell(row=1, column=1).comment = Comment("一个 PN 一行，不重复。BOM 表按此列 MATCH 取价。余额法虚拟行用 RES- 前缀，红字。", "pilot")
    ws.cell(row=1, column=2).comment = Comment("取值：" + " / ".join(PART_KINDS), "pilot")
    ws.cell(row=1, column=3).comment = Comment("硬盘必须分 SSD / HDD / NVMe / M.2；其余子类见脚本 PART_SUBKINDS。", "pilot")
    ws.cell(row=1, column=4).comment = Comment("取值：" + " / ".join(EXCLUSION_TAGS) + " / 空。GPU 卡填 GPU；SSD（含 NVMe）填 SSD。维保“不含 GPU / 不含 SSD”按此剔除。", "pilot")
    ws.cell(row=1, column=7).comment = Comment("人民币元，统一含税与否并在价格来源注明。", "pilot")
    ws.cell(row=1, column=8).comment = Comment("取值：" + " / ".join(PRICE_TYPES), "pilot")
    ws.cell(row=1, column=10).comment = Comment("单价的查询/生效日期，对应数据库 price_as_of。", "pilot")
    ws.cell(row=1, column=11).comment = Comment("跨厂商通用标识：CPU 用 Intel/AMD 型号，内存用 JEDEC 规格，硬盘用原厂型号。为后续 PN 等价表做准备。", "pilot")
    set_widths(ws, [20, 9, 9, 10, 40, 28, 11, 12, 40, 11, 28, 40])
    ws.freeze_panes = "B2"
    ws.auto_filter.ref = f"A1:L{total_rows + 1}"


def build_analysis(wb):
    ws = wb.create_sheet("R分析")
    ws["A1"] = "零整比 R 分布分析"
    ws["A1"].font = F_TITLE
    ws["A3"] = "CV 阈值（变异系数上限）"
    ws["B3"] = 0.2
    ws["B3"].number_format = "0%"
    ws["A4"] = "覆盖率阈值（低于此值的机型不计 R）"
    ws["B4"] = 0.9
    ws["B4"].number_format = "0%"
    ws["A5"] = "最少有效样本数"
    ws["B5"] = 30
    for r in (3, 4, 5):
        ws.cell(row=r, column=1).font = F_BOLD
        ws.cell(row=r, column=2).font = F_INPUT
        ws.cell(row=r, column=2).fill = FILL_INPUT

    CAT = "机型清单!$E$2:$E$200"
    # 辅助列：AC/AD/AE = R全配 三口径，AF/AG/AH = R不含GPU，AI/AJ/AK = R裸机
    cohorts = [
        ("官网实测", "机型清单!$AC$2:$AC$200", "机型清单!$AF$2:$AF$200", "机型清单!$AI$2:$AI$200"),
        ("其他平台", "机型清单!$AD$2:$AD$200", "机型清单!$AG$2:$AG$200", "机型清单!$AJ$2:$AJ$200"),
        ("参数推算", "机型清单!$AE$2:$AE$200", "机型清单!$AH$2:$AH$200", "机型清单!$AK$2:$AK$200"),
    ]
    write_header(ws, 7, ["口径（通过/不通过只看官网实测）", "有效样本", "R全配中位数", "R全配平均", "R全配标准差", "CV", "R全配最小", "R全配最大", "样本达标", "CV达标", "R不含GPU平均", "R裸机平均"])
    for i, (name, full, nogpu, bare) in enumerate(cohorts, start=8):
        ws.cell(row=i, column=1, value=name).font = F_BOLD
        vals = [
            (f'=COUNT({full})', "0"),
            (f'=IFERROR(MEDIAN({full}),"")', "0.00"),
            (f'=IFERROR(AVERAGE({full}),"")', "0.00"),
            (f'=IFERROR(STDEV({full}),"")', "0.00"),
            (f'=IFERROR(E{i}/D{i},"")', "0.0%"),
            (f'=IFERROR(MIN({full}),"")', "0.00"),
            (f'=IFERROR(MAX({full}),"")', "0.00"),
            (f'=IF(B{i}>=$B$5,"是","否")', "@"),
            (f'=IF(F{i}="","待填",IF(F{i}<=$B$3,"是","否"))', "@"),
            (f'=IFERROR(AVERAGE({nogpu}),"")', "0.00"),
            (f'=IFERROR(AVERAGE({bare}),"")', "0.00"),
        ]
        for c, (formula, fmt) in enumerate(vals, start=2):
            cell = ws.cell(row=i, column=c, value=formula)
            cell.font = F_NORMAL
            cell.number_format = fmt
    ws["A12"] = "结论（仅官网实测，R-全配）"
    ws["A12"].font = F_BOLD
    ws["B12"] = '=IF(AND(I8="是",J8="是"),"通过：品类×品牌一个 R 成立",IF(J8="否","不通过：官网实测 R 离散，需按机型类别/代际分组或检查现库价","待填"))'
    ws.merge_cells("B12:L12")
    ws["A13"] = "其他平台与参数推算不参与上面的通过/不通过，只用来看现库价偏差落在哪一类机器上。"
    ws["A13"].font = F_NOTE
    ws.merge_cells("A13:L13")

    ws["A15"] = "按机型类别分组（仅官网实测；GPU 机型看 R-不含GPU）"
    ws["A15"].font = F_BOLD
    write_header(ws, 16, ["机型类别", "样本数", "R-全配 平均", "R-全配 极差/平均", "R-不含GPU 平均", "R-裸机 平均"])
    RA, RB, RC = cohorts[0][1], cohorts[0][2], cohorts[0][3]
    for i, cat in enumerate(MODEL_CATEGORIES, start=17):
        ws.cell(row=i, column=1, value=cat)
        ws.cell(row=i, column=2, value=f'=COUNTIFS({CAT},A{i},{RA},">0")')
        ws.cell(row=i, column=3, value=f'=IFERROR(AVERAGEIFS({RA},{CAT},A{i}),"")').number_format = "0.00"
        ws.cell(row=i, column=4, value=f'=IF(OR(B{i}=0,C{i}=""),"",(_xlfn.MAXIFS({RA},{CAT},A{i})-_xlfn.MINIFS({RA},{CAT},A{i}))/C{i})').number_format = "0.0%"
        ws.cell(row=i, column=5, value=f'=IFERROR(AVERAGEIFS({RB},{CAT},A{i}),"")').number_format = "0.00"
        ws.cell(row=i, column=6, value=f'=IFERROR(AVERAGEIFS({RC},{CAT},A{i}),"")').number_format = "0.00"
    style_range(ws, 17, 16 + len(MODEL_CATEGORIES), 1, 6)

    start = 16 + len(MODEL_CATEGORIES) + 2
    ws.cell(row=start, column=1, value="读法").font = F_BOLD
    notes = [
        "CV ≤ 20%：同一品牌服务器里 R 稳定，方案成立，可直接用“品类×品牌一个 R”起步。",
        "CV 在 20%–40%：按机型类别或代际分组后若组内 CV 达标，说明 R 要挂到更细一层（品牌×类别 或 品牌×代际）。",
        "CV > 40% 且分组无效：优先怀疑现库 device_price 是族价/估价而非真实整机价，需换校准源（厂商目录价）。",
        "GPU 机型：R-全配 必然偏高（GPU 占整机价 50%–90%），跨类别比较一律用 R-不含GPU；GPU 本身走独立部件定价。",
        "部件合计远大于整机价（R > 2）且非 GPU 机型：检查是否误填了 FRU 价或散件价；OEM 口径下 R 通常 1.0–1.5。",
        "官网实测、其他平台、参数推算分开统计。只有官网实测进入通过/不通过；后两类用来补全价格因子，不拿来证明 R 稳定。",
    ]
    for k, t in enumerate(notes, start=start + 1):
        ws.cell(row=k, column=1, value=t).font = F_NOTE
        ws.merge_cells(start_row=k, start_column=1, end_row=k, end_column=6)
        ws.cell(row=k, column=1).alignment = WRAP
        ws.row_dimensions[k].height = 28
    set_widths(ws, [42, 12, 14, 12, 14, 10, 12, 12, 12, 10, 14, 12])


def build_issues(wb):
    ws = wb.create_sheet("数据问题记录")
    headers = ["问题类型", "涉及型号", "现象/判断", "建议处理", "严重度"]
    write_header(ws, 1, headers)
    for i, row in enumerate(DATA_ISSUES, start=2):
        for c, v in enumerate(row, start=1):
            ws.cell(row=i, column=c, value=v)
    style_range(ws, 2, len(DATA_ISSUES) + 1, 1, 5)
    ws.cell(row=len(DATA_ISSUES) + 3, column=1, value="以上为 2026-10-15 从 device_inventory 拉取 102 条联想 ThinkSystem 记录时发现，试点过程中新增问题请续填。").font = F_NOTE
    set_widths(ws, [12, 50, 44, 40, 8])
    ws.freeze_panes = "A2"


def main(out: Path):
    wb = Workbook()
    build_readme(wb)
    build_models(wb)
    build_bom(wb)
    build_parts(wb)
    build_analysis(wb)
    build_issues(wb)
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    print(f"written: {out}")


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else root / "pilot" / "联想零整比试点.xlsx"
    main(target)
