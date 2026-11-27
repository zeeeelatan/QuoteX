#!/usr/bin/env python3
"""Build preliminary network-device pricing model workbook from DC基础数据."""
from __future__ import annotations

import os
import re
import zipfile
from collections import Counter
from datetime import datetime
from xml.etree.ElementTree import iterparse

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
DC_PATH = "pilot/DC基础数据.xlsx"
OUT = "pilot/网络设备-定价模型.xlsx"


def col_row(ref: str):
    m = re.match(r"([A-Z]+)(\d+)", ref)
    return m.group(1), int(m.group(2))


def col_idx(col: str) -> int:
    n = 0
    for c in col:
        n = n * 26 + (ord(c) - 64)
    return n - 1


def load_dc_rows(path: str):
    with zipfile.ZipFile(path) as z:
        ss = []
        for _, el in iterparse(z.open("xl/sharedStrings.xml")):
            if el.tag == NS + "si":
                ss.append("".join(t.text or "" for t in el.iter(NS + "t")))
                el.clear()
        cur_row = None
        row_cells = {}
        all_rows = []
        with z.open("xl/worksheets/sheet1.xml") as f:
            for _event, el in iterparse(f, events=("end",)):
                # Only handle/clear <c>; clearing <v> early would wipe cell values.
                if el.tag != NS + "c":
                    continue
                ref = el.attrib.get("r")
                if ref:
                    c, r = col_row(ref)
                    t = el.attrib.get("t")
                    v = el.find(NS + "v")
                    val = v.text if v is not None else None
                    if t == "s" and val is not None:
                        val = ss[int(val)]
                    if cur_row is None:
                        cur_row = r
                    if r != cur_row:
                        maxc = max(row_cells) if row_cells else -1
                        all_rows.append([row_cells.get(i) for i in range(maxc + 1)])
                        row_cells = {}
                        cur_row = r
                    row_cells[col_idx(c)] = val
                el.clear()
        if row_cells:
            all_rows.append([row_cells.get(i) for i in range(max(row_cells) + 1)])
    return all_rows


def infer_role(note, tertiary) -> str:
    n = str(note or "")
    t = str(tertiary or "")
    rules = [
        ("核心", "核心"),
        ("汇聚", "汇聚"),
        ("接入", "接入"),
        ("TOR", "TOR"),
        ("数据中心", "数据中心"),
        ("园区", "园区"),
        ("工业", "工业"),
        ("无线AP", "无线AP"),
        ("无线控制器", "无线AC"),
        ("AC无线", "无线AC"),
        ("无线路由", "无线路由"),
        ("企业级路由", "企业路由"),
        ("接入路由", "接入路由"),
        ("城域路由", "城域路由"),
        ("核心路由", "核心路由"),
        ("汇聚路由", "汇聚路由"),
        ("负载均衡", "负载均衡"),
        ("应用交付", "应用交付"),
        ("广域网加速", "WAN加速"),
        ("光端机", "光端机"),
        ("波分", "波分"),
        ("光传送", "光传送"),
        ("光接入", "光接入"),
        ("程控", "程控交换"),
        ("语音网关", "语音网关"),
        ("物联网", "物联网"),
        ("安防交换", "安防交换"),
        ("IB交换", "IB交换"),
        ("光纤交换", "光纤交换"),
    ]
    for k, v in rules:
        if k in n:
            return v
    if "交换" in n or t == "以太网交换机":
        return "交换机(未细分)"
    if "路由" in n or t == "路由器":
        return "路由器(未细分)"
    if t:
        return t
    return "未分类"


def infer_form(note, tertiary) -> str:
    n = str(note or "")
    t = str(tertiary or "")
    if any(x in n for x in ["核心交换", "模块", "框式", "机箱", "导向器"]) or "导向" in n:
        return "模块化机箱"
    if t == "无线网络设备" or any(x in n for x in ["无线AP", "AC无线", "无线路由"]):
        if "AC" in n or "控制器" in n:
            return "无线控制器"
        if "AP" in n:
            return "无线AP"
        return "无线终端/路由"
    if t in ("光传送", "光接入", "光端机") or any(
        x in n for x in ["光端", "波分", "光传送", "光接入"]
    ):
        return "光传输设备"
    if t == "负载均衡" or any(x in n for x in ["负载均衡", "应用交付", "LTM", "广域网加速"]):
        return "应用交付/负载均衡"
    if t == "程控交换机" or "程控" in n:
        return "程控/语音"
    if t == "路由器" or "路由" in n:
        return "固定盒式路由器"
    return "固定盒式交换机"


def infer_pricing_mode(form: str) -> str:
    if form == "模块化机箱":
        return "机箱+选项(初步)"
    return "固定配置D-028"


def tier_hint(form: str, role: str, tertiary) -> str:
    t = str(tertiary or "")
    if form == "无线AP":
        return "AP-TBD"
    if form == "无线控制器":
        return "AC-TBD"
    if "无线" in form:
        return "WLAN-TBD"
    if form == "模块化机箱":
        return "CHASSIS-TBD"
    if "负载" in form or "应用交付" in form:
        return "ADC-TBD"
    if "光" in form:
        return "OPT-TBD"
    if "程控" in form:
        return "PBX-TBD"
    if form.startswith("固定盒式交换机") or (
        t == "以太网交换机" and form != "模块化机箱"
    ):
        if role in ("接入", "园区", "安防交换", "交换机(未细分)"):
            return "SW-ACC-TBD"
        if role == "汇聚":
            return "SW-AGG-TBD"
        if role in ("核心", "数据中心", "TOR"):
            return "SW-CORE-TBD"
        if role == "工业":
            return "SW-IND-TBD"
        if role == "光纤交换":
            return "SW-FC-TBD"
        if role == "IB交换":
            return "SW-IB-TBD"
        return "SW-GEN-TBD"
    if "路由" in form or t == "路由器":
        return "RT-TBD"
    return "NET-OTHER-TBD"


def xml_esc(s: str) -> str:
    return (
        s.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def col_letter(n: int) -> str:
    s = ""
    n += 1
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def build_workbook():
    all_rows = load_dc_rows(DC_PATH)
    header = all_rows[0]
    idx = {h: i for i, h in enumerate(header)}

    def g(r, h):
        i = idx[h]
        return r[i] if len(r) > i else None

    net = [r for r in all_rows[1:] if g(r, "设备二级分类") == "网络设备"]
    print("network rows", len(net))

    说明 = [
        ["网络设备定价模型（初步模板）"],
        ["生成日期", datetime.now().strftime("%Y-%m-%d")],
        ["数据来源", "pilot/DC基础数据.xlsx · 设备二级分类=网络设备"],
        ["导出行数", str(len(net))],
        [],
        ["这张表做什么"],
        [
            "为三方维保报价准备网络设备的定价模型底表。参考主机「模板锚定×品牌系数」与存储「底座+满配件」，"
            "网络侧按 D-028 固定配置为主：型号标准价 = 品类基准价（系列×规格档）× 品牌系数；"
            "模块化交换机/框式设备走「机箱+线卡/选项」：标准配置模板锚价 = Σ(BOM 数量×部件单价)，再×品牌系数。"
        ],
        [],
        ["与主机的差别"],
        [
            "主机偏 CPU/内存/硬盘 BOM 满配；网络偏端口密度、端口速率、PoE、上下行结构，"
            "框式设备才是机箱+线卡。光模块与软件许可默认不进基准价（与存储满配口径一致），"
            "规格收集后再定是否单列。"
        ],
        [],
        ["模块化如何按配置核算（本版已建骨架）"],
        [
            "①在「部件库」维护机箱/主控(引擎)/业务线卡/交换网板/风扇/电源等通用件及单价；"
            "②在「标准配置模板」定义一档标准落地配置（如双主控+N块线卡+冗余电源）；"
            "③在「标准配置BOM」把模板拆成部件×数量；锚价=计入锚价的行小计之和；"
            "④「定价模型数据」里模块化行的模板ID 指向该模板，型号标准价=锚价×品牌系数。"
        ],
        ["灰底示例行可删可改；黄底单价列待填。本期未把 126 台模块化机挂到具体模板，价格口径仍为原价保留。"],
        [],
        ["本版边界（刻意不过细）"],
        [
            "①规格档仅按三级分类+备注角色给出占位 ID（如 SW-ACC-TBD），"
            "端口数/速率等字段留空，等官网规格采集后回填并重划档。"
        ],
        [
            "②品牌系数表先放 1.0 占位，不据此改价；现库「整机价格」全部保留，"
            "价格口径=原价保留（待规格锚定）。"
        ],
        ["③不把安全设备（防火墙等）并入本表；二级分类=安全设备另表。"],
        [
            "④维保测算：维保年费 ≈ 维保基准价值 × 年费率 × 服务等级系数；"
            "本表先落「维保基准价值」字段（暂=原价），费率见推算规则占位。"
        ],
        [],
        ["工作表"],
        ["说明", "本页"],
        ["字段字典", "定价模型字段定义与填写说明"],
        ["推算规则", "D-028 / 机箱+选项 / 维保公式与占位参数"],
        ["规格档字典", "初步规格档 ID（待规格参数修订）"],
        ["品牌系数", "品牌系数占位（默认1）"],
        ["部件库", "模块化计价部件骨架（机箱/主控/线卡/电源等）"],
        ["标准配置模板", "框式设备标准落地配置与锚价"],
        ["标准配置BOM", "模板×部件×数量；支撑按配置核算"],
        ["定价模型数据", "仅网络设备行；黄底列待规格补全"],
    ]

    字段字典 = [
        ["字段名", "分组", "是否必填(本期)", "来源", "说明"],
        ["厂商", "身份", "是", "DC", "品牌全称写法与 DC 一致"],
        ["设备系列", "身份", "是", "DC", "系列；后续可作「系列×规格档」中的系列维"],
        ["设备型号", "身份", "是", "DC", "官方市场型号；一行一型号"],
        ["业务场景", "身份", "否", "DC", "云端等业务场景原值"],
        ["设备一级分类", "分类", "是", "DC", "硬件/软件"],
        ["设备二级分类", "分类", "是", "DC", "固定为网络设备"],
        ["设备三级分类", "分类", "是", "DC", "以太网交换机/路由器/无线网络设备等"],
        ["细分类型", "分类", "是", "DC.备注→规范化", "DC「备注」原文；用于角色与形态推断"],
        ["应用角色", "分类", "建议", "推断", "接入/汇聚/核心/TOR/无线AP 等，规格后校正"],
        ["设备形态", "结构", "建议", "推断", "固定盒式交换机/模块化机箱/无线AP/…"],
        ["定价模式", "定价", "是", "推断", "固定配置D-028 或 机箱+选项(初步)"],
        ["原整机价格", "价格", "是", "DC", "现库价，维保测算过渡基准"],
        ["设备档次", "价格", "否", "DC", "高/中/低等原值"],
        ["机架高度U", "结构", "否", "DC", "机架单位；AP/桌面设备可空"],
        ["规格档ID", "定价", "占位", "本表", "系列×端口/速率分档的键；本期多为 *-TBD；盒式主用"],
        ["模板ID", "定价", "占位", "本表", "模块化必填：对齐「标准配置模板」；盒式可空"],
        ["配置形态", "结构", "占位", "待规格", "固定配置 / 可堆叠 / 模块化（主控+线卡）"],
        ["下行端口数", "规格", "占位", "待规格", "电口或默认业务口数量"],
        ["下行端口速率", "规格", "占位", "待规格", "如 1G/2.5G/10G"],
        ["上行端口数", "规格", "占位", "待规格", ""],
        ["上行端口速率", "规格", "占位", "待规格", "如 10G/25G/40G/100G"],
        ["端口封装", "规格", "占位", "待规格", "RJ45/SFP+/SFP28/QSFP28/QSFP-DD 等"],
        ["PoE能力", "规格", "占位", "待规格", "无/PoE/PoE+/PoE++及预算W"],
        ["交换容量Gbps", "规格", "占位", "待规格", "背板/交换容量"],
        ["包转发率Mpps", "规格", "占位", "待规格", ""],
        ["电源冗余", "结构", "占位", "待规格", "是/否/1+1"],
        ["风扇冗余", "结构", "占位", "待规格", "是/否"],
        ["业务槽位数", "结构", "占位", "待规格", "模块化机箱线卡槽；盒式填0"],
        ["主控冗余", "结构", "占位", "待规格", "模块化相关"],
        ["光模块计入基准价", "定价", "默认否", "规则", "默认否；与存储满配不含光模块对齐"],
        ["软件许可计入基准价", "定价", "默认否", "规则", "默认否；许可另计价"],
        ["品类基准价", "定价", "占位", "规则", "规格档锚价（未定时空）"],
        ["品牌系数", "定价", "占位", "品牌系数表", "默认1.0"],
        ["型号标准价", "定价", "占位", "公式", "基准价×品牌系数；或 机箱+Σ选项/R"],
        ["维保基准价值", "维保", "过渡", "规则", "本期=原整机价格；锚定后改=型号标准价"],
        ["建议年维保费率", "维保", "占位", "推算规则", "网络常见 3%~8%/年，本期空"],
        ["价格口径", "定价", "是", "本表", "原价保留（待规格锚定）"],
        ["备注_定价", "其它", "否", "本表", "人工说明"],
    ]

    推算规则 = [
        ["主题", "内容"],
        [
            "主路径 D-028",
            "固定配置网络设备：型号标准价 = 品类基准价（系列 × 规格档）× 品牌系数。"
            "招标/电商/List 只作校准，偏差>30% 复核。",
        ],
        [
            "规格档怎么切（初步）",
            "交换机优先：应用角色 × 下行端口数 × 下行速率（及 PoE 有无）。"
            "路由器：角色 × WAN/LAN 速率档。无线：AP 按射频/并发；AC 按管理 AP 数档。"
            "负载均衡：吞吐档。本期未采集规格，一律 *-TBD。",
        ],
        [
            "机箱+选项（模块化主路径）",
            "模板锚价 = Σ(BOM.数量 × 部件库.单价)，仅「计入锚价=是」的行参与求和；"
            "型号标准价 = 模板锚价 × 品牌系数。可先统一再除以品类零整比 R，或给部件类单独 k；样本够再拆。"
            "光模块/软件许可默认「计入锚价=否」。",
        ],
        [
            "三张表怎么用",
            "部件库一行一个通用件（P_* 或厂商 PN）；标准配置模板一行一档落地配置；"
            "标准配置BOM 多行描述该模板装了哪些件。"
            "定价模型数据.模板ID 引用模板后，才具备按配置核算能力。",
        ],
        [
            "与主机公式对照",
            "主机：底座+CPU+内存+硬盘+RAID(+GPU)×品牌系数。"
            "网络盒式：整机进一个规格档锚价，不拆 BOM。"
            "网络框式：机箱≈主机底座，主控/线卡/电源≈主机扩展部件，结构对齐主机 BOM。",
        ],
        [
            "维保年费（三方）",
            "维保年费 ≈ 维保基准价值 × 年费率 × 服务等级系数 × 1.06"
            "（若沿用现系统税/加成口径）。费率按分类回表，网络常见 3%~8%/年。",
        ],
        [
            "维保基准价值",
            "有型号标准价用标准价；否则用原整机价格并标「原价保留」。"
            "停产机：同规格档在售代际价 × 代际系数（D-026，本期不做）。",
        ],
        [
            "占位参数",
            "品牌系数=1.0；品类基准价空；部件单价空；模板锚价空；R 空；年费率空。"
            "规格与选件价入库后再填黄字并重算。",
        ],
        ["不含", "安全设备、纯光模块散件、线缆、软件订阅（除非后续单列许可价表）。"],
    ]

    # --- modular config skeleton (aligned with 主机/存储 BOM pattern) ---
    部件库 = [
        [
            "部件PN",
            "部件类",
            "部件子类",
            "部件描述",
            "关键参数",
            "单价(元)",
            "价格类型",
            "价格来源",
            "价格基准日期",
            "维保剔除标记",
            "备注",
        ],
        # gray example skeleton rows — prices left blank on purpose
        [
            "P_CHASSIS_E",
            "机箱",
            "入门框",
            "入门模块化机箱（含背板/风扇框，不含主控与线卡）",
            "槽位待定",
            "",
            "占位",
            "",
            "",
            "",
            "示例骨架，可改 PN",
        ],
        [
            "P_CHASSIS_M",
            "机箱",
            "标准框",
            "标准模块化机箱（含背板/风扇框，不含主控与线卡）",
            "槽位待定",
            "",
            "占位",
            "",
            "",
            "",
            "示例骨架",
        ],
        [
            "P_CHASSIS_H",
            "机箱",
            "高端框",
            "高端模块化机箱（含背板/风扇框，不含主控与线卡）",
            "槽位待定",
            "",
            "占位",
            "",
            "",
            "",
            "示例骨架",
        ],
        [
            "P_SUP_E",
            "主控",
            "引擎",
            "入门主控/引擎（单颗能力档）",
            "转发/表项待定",
            "",
            "占位",
            "",
            "",
            "",
            "示例；冗余时 BOM 数量=2",
        ],
        [
            "P_SUP_M",
            "主控",
            "引擎",
            "标准主控/引擎",
            "转发/表项待定",
            "",
            "占位",
            "",
            "",
            "",
            "示例",
        ],
        [
            "P_SUP_H",
            "主控",
            "引擎",
            "高端主控/引擎",
            "转发/表项待定",
            "",
            "占位",
            "",
            "",
            "",
            "示例",
        ],
        [
            "P_LC_48x1G",
            "业务线卡",
            "电口",
            "48×1G 业务线卡",
            "48×1G",
            "",
            "占位",
            "",
            "",
            "",
            "示例",
        ],
        [
            "P_LC_48x10G",
            "业务线卡",
            "光口",
            "48×10G 业务线卡",
            "48×10G SFP+",
            "",
            "占位",
            "",
            "",
            "",
            "示例",
        ],
        [
            "P_LC_36x100G",
            "业务线卡",
            "光口",
            "36×100G 业务线卡",
            "36×100G QSFP28",
            "",
            "占位",
            "",
            "",
            "",
            "示例",
        ],
        [
            "P_FAB_M",
            "交换网板",
            "Fabric",
            "标准交换网板/交换矩阵",
            "容量待定",
            "",
            "占位",
            "",
            "",
            "",
            "部分框式需要；无则模板可不挂",
        ],
        [
            "P_PSU_AC",
            "电源",
            "AC",
            "交流电源模块（单块）",
            "功率待定",
            "",
            "占位",
            "",
            "",
            "",
            "冗余在 BOM 用数量表达",
        ],
        [
            "P_FAN",
            "风扇",
            "风扇盒",
            "风扇模块/风扇盒",
            "",
            "",
            "占位",
            "",
            "",
            "",
            "若已含在机箱价中可不单独挂",
        ],
        [
            "P_OPT_SFP28",
            "光模块",
            "SFP28",
            "25G 光模块（示意）",
            "SFP28",
            "",
            "占位",
            "",
            "",
            "光模块",
            "默认不计入锚价；需要时在 BOM 设计入锚价=否",
        ],
        [
            "P_LIC_BASE",
            "软件许可",
            "基础",
            "基础软件许可（示意）",
            "",
            "",
            "占位",
            "",
            "",
            "许可",
            "默认不计入锚价",
        ],
    ]

    标准配置模板 = [
        [
            "模板ID",
            "报价族",
            "模板名称",
            "适用形态",
            "标准配置说明",
            "锚价(元)",
            "公式说明",
            "是否含光模块",
            "是否含许可",
            "证据口径",
            "备注",
        ],
        [
            "T-CH-CORE-E",
            "框式核心",
            "入门框式核心标准配",
            "模块化机箱",
            "1×入门机箱 + 2×入门主控 + 2×48×10G 线卡 + 2×电源",
            "",
            "Σ BOM(计入锚价=是)",
            "否",
            "否",
            "骨架示例",
            "灰底示例；填部件单价后回填锚价",
        ],
        [
            "T-CH-CORE-M",
            "框式核心",
            "标准框式核心标准配",
            "模块化机箱",
            "1×标准机箱 + 2×标准主控 + 4×48×10G 线卡 + 1×交换网板 + 2×电源",
            "",
            "Σ BOM(计入锚价=是)",
            "否",
            "否",
            "骨架示例",
            "灰底示例",
        ],
        [
            "T-CH-CORE-H",
            "框式核心",
            "高端框式核心标准配",
            "模块化机箱",
            "1×高端机箱 + 2×高端主控 + 4×36×100G 线卡 + 2×交换网板 + 4×电源",
            "",
            "Σ BOM(计入锚价=是)",
            "否",
            "否",
            "骨架示例",
            "灰底示例",
        ],
        [
            "T-CH-AGG-M",
            "框式汇聚",
            "标准框式汇聚标准配",
            "模块化机箱",
            "1×标准机箱 + 2×标准主控 + 2×48×10G 线卡 + 2×电源",
            "",
            "Σ BOM(计入锚价=是)",
            "否",
            "否",
            "骨架示例",
            "灰底示例",
        ],
    ]

    标准配置BOM = [
        [
            "模板ID",
            "部件PN",
            "数量",
            "部件类",
            "部件描述",
            "单价(元)",
            "小计(元)",
            "计入锚价",
            "备注",
        ],
        # T-CH-CORE-E
        ["T-CH-CORE-E", "P_CHASSIS_E", 1, "机箱", "入门模块化机箱", "", "", "是", "示例"],
        ["T-CH-CORE-E", "P_SUP_E", 2, "主控", "入门主控/引擎", "", "", "是", "1+1 冗余"],
        ["T-CH-CORE-E", "P_LC_48x10G", 2, "业务线卡", "48×10G 业务线卡", "", "", "是", "标准落地口数示意"],
        ["T-CH-CORE-E", "P_PSU_AC", 2, "电源", "交流电源模块", "", "", "是", "冗余"],
        ["T-CH-CORE-E", "P_OPT_SFP28", 0, "光模块", "25G 光模块（示意）", "", "", "否", "数量0=不配；需要时改数量仍可不计入锚价"],
        # T-CH-CORE-M
        ["T-CH-CORE-M", "P_CHASSIS_M", 1, "机箱", "标准模块化机箱", "", "", "是", "示例"],
        ["T-CH-CORE-M", "P_SUP_M", 2, "主控", "标准主控/引擎", "", "", "是", "1+1"],
        ["T-CH-CORE-M", "P_LC_48x10G", 4, "业务线卡", "48×10G 业务线卡", "", "", "是", ""],
        ["T-CH-CORE-M", "P_FAB_M", 1, "交换网板", "标准交换网板", "", "", "是", ""],
        ["T-CH-CORE-M", "P_PSU_AC", 2, "电源", "交流电源模块", "", "", "是", ""],
        # T-CH-CORE-H
        ["T-CH-CORE-H", "P_CHASSIS_H", 1, "机箱", "高端模块化机箱", "", "", "是", "示例"],
        ["T-CH-CORE-H", "P_SUP_H", 2, "主控", "高端主控/引擎", "", "", "是", "1+1"],
        ["T-CH-CORE-H", "P_LC_36x100G", 4, "业务线卡", "36×100G 业务线卡", "", "", "是", ""],
        ["T-CH-CORE-H", "P_FAB_M", 2, "交换网板", "标准交换网板", "", "", "是", "冗余示意"],
        ["T-CH-CORE-H", "P_PSU_AC", 4, "电源", "交流电源模块", "", "", "是", ""],
        ["T-CH-CORE-H", "P_LIC_BASE", 1, "软件许可", "基础软件许可", "", "", "否", "默认不进锚价"],
        # T-CH-AGG-M
        ["T-CH-AGG-M", "P_CHASSIS_M", 1, "机箱", "标准模块化机箱", "", "", "是", "示例"],
        ["T-CH-AGG-M", "P_SUP_M", 2, "主控", "标准主控/引擎", "", "", "是", ""],
        ["T-CH-AGG-M", "P_LC_48x10G", 2, "业务线卡", "48×10G 业务线卡", "", "", "是", ""],
        ["T-CH-AGG-M", "P_PSU_AC", 2, "电源", "交流电源模块", "", "", "是", ""],
    ]

    规格档字典 = [
        ["规格档ID", "三级分类", "适用形态", "分档维度(待补)", "品类基准价", "说明"],
        ["SW-ACC-TBD", "以太网交换机", "固定盒式交换机", "角色=接入/园区 + 端口×速率 + PoE", "", "接入/园区盒式占位"],
        ["SW-AGG-TBD", "以太网交换机", "固定盒式交换机", "角色=汇聚 + 端口×速率", "", "汇聚占位"],
        ["SW-CORE-TBD", "以太网交换机", "固定盒式/模块化", "角色=核心/TOR/数据中心", "", "核心/DC 占位"],
        ["SW-IND-TBD", "以太网交换机", "固定盒式交换机", "工业", "", "工业交换"],
        ["SW-FC-TBD", "以太网交换机", "固定盒式交换机", "光纤交换", "", "SAN/光纤交换暂挂网络表"],
        ["SW-IB-TBD", "以太网交换机", "固定盒式交换机", "IB", "", "IB 交换"],
        ["SW-GEN-TBD", "以太网交换机", "固定盒式交换机", "未识别角色", "", "备注仅写「交换机」的多数行"],
        ["CHASSIS-TBD", "以太网交换机", "模块化机箱", "槽位/主控代际", "", "框式；后续拆机箱价"],
        ["RT-TBD", "路由器", "固定盒式路由器", "角色×速率档", "", "路由器统一占位"],
        ["AP-TBD", "无线网络设备", "无线AP", "射频/协议代际", "", ""],
        ["AC-TBD", "无线网络设备", "无线控制器", "管理AP数档", "", ""],
        ["WLAN-TBD", "无线网络设备", "无线终端/路由", "", "", "家用/无线路由等"],
        ["ADC-TBD", "负载均衡", "应用交付/负载均衡", "吞吐档", "", ""],
        ["OPT-TBD", "光传送/光接入/光端机", "光传输设备", "速率/波道", "", ""],
        ["PBX-TBD", "程控交换机", "程控/语音", "", "", ""],
        ["NET-OTHER-TBD", "其它", "其它", "", "", "物联网控制器等"],
    ]

    bc = Counter(str(g(r, "厂商") or "") for r in net)
    品牌系数 = [["厂商", "品牌系数", "样本数", "口径", "说明"]]
    for b in sorted(bc.keys(), key=lambda x: -bc[x]):
        品牌系数.append(
            [
                b,
                1.0,
                bc[b],
                "占位",
                "规格锚定后按同档中位价相对锚品牌回算，限制约 0.75~1.25",
            ]
        )

    data_header = [
        "厂商",
        "设备系列",
        "设备型号",
        "业务场景",
        "设备一级分类",
        "设备二级分类",
        "设备三级分类",
        "细分类型",
        "应用角色",
        "设备形态",
        "定价模式",
        "原整机价格",
        "设备档次",
        "机架高度U",
        "规格档ID",
        "模板ID",
        "配置形态",
        "下行端口数",
        "下行端口速率",
        "上行端口数",
        "上行端口速率",
        "端口封装",
        "PoE能力",
        "交换容量Gbps",
        "包转发率Mpps",
        "电源冗余",
        "风扇冗余",
        "业务槽位数",
        "主控冗余",
        "光模块计入基准价",
        "软件许可计入基准价",
        "品类基准价",
        "品牌系数",
        "型号标准价",
        "维保基准价值",
        "建议年维保费率",
        "价格口径",
        "备注_定价",
    ]
    yellow_cols = {
        "规格档ID",
        "模板ID",
        "配置形态",
        "下行端口数",
        "下行端口速率",
        "上行端口数",
        "上行端口速率",
        "端口封装",
        "PoE能力",
        "交换容量Gbps",
        "包转发率Mpps",
        "电源冗余",
        "风扇冗余",
        "业务槽位数",
        "主控冗余",
        "品类基准价",
        "型号标准价",
        "建议年维保费率",
        "备注_定价",
    }

    定价模型数据 = [data_header]
    for r in net:
        note = g(r, "备注")
        tertiary = g(r, "设备三级分类")
        form = infer_form(note, tertiary)
        role = infer_role(note, tertiary)
        mode = infer_pricing_mode(form)
        tier = tier_hint(form, role, tertiary)
        price = g(r, "整机价格")
        try:
            price_num = float(price) if price not in (None, "") else None
        except Exception:
            price_num = price
        u = g(r, "机架高度(U)")
        定价模型数据.append(
            [
                g(r, "厂商"),
                g(r, "设备系列"),
                g(r, "设备型号"),
                g(r, "业务场景"),
                g(r, "设备一级分类"),
                g(r, "设备二级分类"),
                tertiary,
                note,
                role,
                form,
                mode,
                price_num,
                g(r, "设备档次"),
                u,
                tier,
                "",
                "",
                "",
                "",
                "",
                "",
                "",
                "",
                "",
                "",
                "",
                "",
                "",
                "",
                "否",
                "否",
                "",
                1.0,
                "",
                price_num,
                "",
                "原价保留（待规格锚定）",
                "",
            ]
        )

    print("data rows", len(定价模型数据) - 1)
    print("form dist", Counter(row[9] for row in 定价模型数据[1:]).most_common())
    print("tier dist", Counter(row[14] for row in 定价模型数据[1:]).most_common())

    sheets_data = [
        ("说明", 说明),
        ("字段字典", 字段字典),
        ("推算规则", 推算规则),
        ("规格档字典", 规格档字典),
        ("品牌系数", 品牌系数),
        ("部件库", 部件库),
        ("标准配置模板", 标准配置模板),
        ("标准配置BOM", 标准配置BOM),
        ("定价模型数据", 定价模型数据),
    ]

    skeleton_yellow = {
        "部件库": {"单价(元)"},
        "标准配置模板": {"锚价(元)"},
        "标准配置BOM": {"单价(元)", "小计(元)"},
    }
    skeleton_sheets = set(skeleton_yellow)

    sst: list[str] = []
    sst_index: dict[str, int] = {}

    def si(val: str) -> int:
        if val not in sst_index:
            sst_index[val] = len(sst)
            sst.append(val)
        return sst_index[val]

    def as_cell_value(cell):
        if cell is None:
            return ("empty", None)
        if isinstance(cell, bool):
            return ("s", str(cell))
        if isinstance(cell, (int, float)):
            return ("n", cell)
        return ("s", str(cell))

    for _name, rows in sheets_data:
        for row in rows:
            for cell in row:
                kind, val = as_cell_value(cell)
                if kind == "s":
                    si(val)

    def sheet_xml(rows, sheet_name: str) -> str:
        header_row = rows[0] if rows else []
        yidx = set()
        if sheet_name == "定价模型数据":
            for i, h in enumerate(header_row):
                if h in yellow_cols:
                    yidx.add(i)
        elif sheet_name in skeleton_yellow:
            for i, h in enumerate(header_row):
                if h in skeleton_yellow[sheet_name]:
                    yidx.add(i)
        parts = [
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
            ' xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">',
            "<sheetData>",
        ]
        for ri, row in enumerate(rows, start=1):
            parts.append(f'<row r="{ri}">')
            for ci, cell in enumerate(row):
                ref = f"{col_letter(ci)}{ri}"
                style = ""
                if ri == 1:
                    style = ' s="1"'
                elif ci in yidx:
                    style = ' s="2"'  # yellow fillable
                elif sheet_name in skeleton_sheets and ri > 1:
                    style = ' s="3"'  # gray example skeleton
                kind, val = as_cell_value(cell)
                if kind == "empty" or val == "":
                    if style:
                        parts.append(f'<c r="{ref}"{style}/>')
                    continue
                if kind == "n":
                    parts.append(f'<c r="{ref}"{style}><v>{val}</v></c>')
                else:
                    parts.append(f'<c r="{ref}"{style} t="s"><v>{si(val)}</v></c>')
            parts.append("</row>")
        parts.append("</sheetData></worksheet>")
        return "".join(parts)

    styles_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <fonts count="2">
    <font><sz val="11"/><name val="Calibri"/></font>
    <font><b/><sz val="11"/><name val="Calibri"/></font>
  </fonts>
  <fills count="4">
    <fill><patternFill patternType="none"/></fill>
    <fill><patternFill patternType="gray125"/></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFFFFF99"/><bgColor indexed="64"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFD9D9D9"/><bgColor indexed="64"/></patternFill></fill>
  </fills>
  <borders count="1"><border/></borders>
  <cellStyleXfs count="1"><xf/></cellStyleXfs>
  <cellXfs count="4">
    <xf xfId="0"/>
    <xf xfId="0" fontId="1" applyFont="1"/>
    <xf xfId="0" fillId="2" applyFill="1"/>
    <xf xfId="0" fillId="3" applyFill="1"/>
  </cellXfs>
</styleSheet>"""

    sst_parts = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        f'<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
        f' count="{len(sst)}" uniqueCount="{len(sst)}">',
    ]
    for s in sst:
        sst_parts.append(f"<si><t>{xml_esc(s)}</t></si>")
    sst_parts.append("</sst>")

    workbook_sheets = []
    rels = []
    for i, (name, _) in enumerate(sheets_data, start=1):
        workbook_sheets.append(
            f'<sheet name="{xml_esc(name)}" sheetId="{i}" r:id="rId{i}"/>'
        )
        rels.append(
            f'<Relationship Id="rId{i}" '
            f'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
            f'Target="worksheets/sheet{i}.xml"/>'
        )
    rels.append(
        f'<Relationship Id="rId{len(sheets_data)+1}" '
        f'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/sharedStrings" '
        f'Target="sharedStrings.xml"/>'
    )
    rels.append(
        f'<Relationship Id="rId{len(sheets_data)+2}" '
        f'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" '
        f'Target="styles.xml"/>'
    )

    wb_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
        ' xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f"<sheets>{''.join(workbook_sheets)}</sheets></workbook>"
    )
    wb_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f"{''.join(rels)}</Relationships>"
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/>'
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        + "".join(
            f'<Override PartName="/xl/worksheets/sheet{i}.xml" '
            f'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            for i in range(1, len(sheets_data) + 1)
        )
        + "</Types>"
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="xl/workbook.xml"/></Relationships>'
    )

    with zipfile.ZipFile(OUT, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", content_types)
        z.writestr("_rels/.rels", root_rels)
        z.writestr("xl/workbook.xml", wb_xml)
        z.writestr("xl/_rels/workbook.xml.rels", wb_rels)
        z.writestr("xl/sharedStrings.xml", "".join(sst_parts))
        z.writestr("xl/styles.xml", styles_xml)
        for i, (name, rows) in enumerate(sheets_data, start=1):
            z.writestr(f"xl/worksheets/sheet{i}.xml", sheet_xml(rows, name))

    print("wrote", OUT, "size", os.path.getsize(OUT))


if __name__ == "__main__":
    build_workbook()
