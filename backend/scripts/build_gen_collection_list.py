"""生成代际核实采集清单与采集标准（2026-11-17）。

对象：代际依据仍为「未核实」且适用本定价模型的设备（verify_generations.py / review_unverified_generations.py 之后剩下的）。
采集方（人或智能体）按「采集标准」为每台查处理器型号与来源，录入「采集清单」黄色列，交回后用
apply_gen_collection.py 预览、写库。

用法（在 backend 目录）：
    venv/bin/python scripts/build_gen_collection_list.py [--out 路径]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from openpyxl import Workbook  # noqa: E402
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side  # noqa: E402
from openpyxl.worksheet.datavalidation import DataValidation  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402
from app.server_pricing.cpu_generation import classify_text  # noqa: E402
from app.server_pricing.engine import GEN_UNVERIFIED, NO_CPU_CLASSES, NOT_APPLICABLE_CLASSES  # noqa: E402
from app.server_pricing.spec_extract import extract  # noqa: E402
from audit_server_specs import load_fields  # noqa: E402

TODAY = "2026-11-17"
DEFAULT_OUT = Path(__file__).resolve().parents[2] / "pilot" / "代际核实" / "代际核实采集清单与标准_20261117.xlsx"

FONT = "Arial"
HEAD_FILL = PatternFill("solid", fgColor="1F4E78")
INPUT_FILL = PatternFill("solid", fgColor="FFF2CC")
P_FILL = {"P1": PatternFill("solid", fgColor="F8CBAD"), "P2": PatternFill("solid", fgColor="FFE699"),
          "P3": PatternFill("solid", fgColor="E2EFDA")}
THIN = Border(*(Side(style="thin", color="BFBFBF"),) * 4)

OTHER = "其他"
DEVICE_TYPES = ["服务器", "机箱/刀箱", "非服务器（网络/安全/存储/软件等）", "型号不存在"]
STATUSES = ["未开始", "已找到", "无结果"]
LEVELS = ["A", "B", "C"]

# (代际编码, 平台说明, 处理器型号关键词：看到这些就填这个编码)
GEN_TABLE = [
    ("OLD", "2008 年前平台，内存 DDR / DDR2 / FB-DIMM",
     "奔腾 II / III / 4；至强 MP；至强 3000 / 3200 / 3300、5000 / 5100 / 5200 / 5300 / 5400、7000 / 7100 / 7300 / 7400 系列；"
     "皓龙 200 / 800 / 2000 / 8000 系列；Dempsey、Woodcrest、Clovertown、Harpertown、Tulsa、Tigerton、Dunnington"),
    ("NHM", "Nehalem / Westmere，DDR3", "至强 3400、5500、5600、6500、7500、E7-2800 / 4800 / 8800（无 v）；皓龙 4100 / 6100 / 6200 / 6300"),
    ("SNB", "Sandy / Ivy Bridge，DDR3", "至强 E5-2400 / 2600 / 4600（含 v2）、E7 v2、E3-1200（无 v / v2）"),
    ("HSW", "Haswell / Broadwell，DDR4", "至强 E5-2600 / 4600 v3·v4、E7 v3·v4、E3-1200 v3·v4"),
    ("SKL", "第一代至强可扩展，DDR4", "铜 / 银 / 金 / 铂金 x1xx（3104、4110、4114、5118、6130、8160 等）；至强 W-2100；酷睿 X 7000 系列"),
    ("CL", "第二代至强可扩展，DDR4", "x2xx（3204、4210、4214R、5218、6230、6248R、8260 等）；至强 W-2200"),
    ("ICX", "第三代至强可扩展，DDR4", "x3xx（4310、4314、5318、6326、6330、8380 等）；至强 W-3300"),
    ("SPR", "第四 / 五代至强可扩展，DDR5", "x4xx / x5xx（3408U、4410Y、5418Y、6430、8480+、6530、8580 等）；至强 W-2400 / W-3400"),
    ("XEON6", "至强 6，DDR5", "6xxxP / 6xxxE（6505P、6530P、6740E 等）"),
    ("E", "单路至强 E 及同平台酷睿", "至强 E3-1200 v5 / v6、E-2100 / 2200 / 2300 / 2400；第 6–14 代酷睿 i3 / i5 / i7 / i9、奔腾 G"),
    ("EDGE", "至强 D（CPU 焊在主板上）", "至强 D-1500 / D-1600 / D-2100 / D-2700"),
    ("ATOM", "凌动 / 低功耗 SoC", "凌动 C2000 / C3000 / S1200；赛扬 J1900 等"),
    ("AMD", "EPYC 7001 / 7002 / 7003，DDR4", "EPYC 7xx1 / 7xx2 / 7xx3（7251、7302、7543 等）；锐龙线程撕裂者"),
    ("AMD9", "EPYC 9004 / 9005 / 8004 / 4004 / 4005，DDR5", "EPYC 9xx4 / 9xx5、8xx4、4xx4 / 4xx5"),
    ("HYGON", "海光", "海光 3000 / 5000 / 7000 系列（3250、5280、7280、7380 等）"),
    ("KP", "鲲鹏 920", "鲲鹏 920（3226、4826、5220、5250、7260 等）"),
    ("KP916", "鲲鹏 916", "鲲鹏 916 / Hi1616（TaiShan 100）"),
    ("FT64", "飞腾 64 核", "FT-2000+/64、S5000C"),
    ("S2500", "飞腾 S2500", "S2500、FT-2500"),
    ("FT1500", "飞腾 FT-1500A", "FT-1500A"),
    ("D2000", "飞腾桌面 / 边缘", "D2000、FT-2000/4、E2000"),
    ("ZX", "兆芯", "兆芯开胜 KH-xxxxx、开先 KX-xxxx"),
    ("LS3B", "龙芯 4000 及以前", "龙芯 3A / 3B 4000 及以前"),
    ("LS3C", "龙芯 5000 / 6000", "龙芯 3C5000、3C6000、3D5000"),
    ("SW", "申威", "申威 421 / 831 / 1621 / 3231 / 26010 等"),
    ("ALTRA", "Arm 服务器 CPU", "Ampere Altra / AmpereOne、Cavium / Marvell ThunderX2"),
    ("GRACE", "NVIDIA Grace 超级芯片", "Grace CPU 超级芯片、GH200 / GB200（CPU 与 GPU、LPDDR5X 内存封装在一起）"),
    ("HI3559A", "海思边缘 SoC", "海思 Hi3559A（Atlas 500）"),
    (OTHER, "以上都不是", "如 IBM Power、SPARC、安腾；在「处理器型号（原文）」写清楚"),
]
GEN_CODES = [g[0] for g in GEN_TABLE]

STANDARD = [
    ("1 目的",
     "清单里的设备在库里只有建库时推定的处理器代际，没有依据，可信等级为 D。每台要找到「这款型号用的是哪一代处理器」的公开依据，"
     "用来确定计价用的 CPU 价格和内存代。不需要价格。"),
    ("2 每台要找什么",
     "必填：① 处理器型号或系列原文（如「2 × 至强金牌 6230」「海光 7285」「鲲鹏 920 5250」「支持第二代英特尔至强可扩展处理器」）；"
     "② 按「代际编码」表判定的代际编码；③ 来源链接。\n"
     "选填但很有用：最大处理器路数（1 / 2 / 4 / 8）、内存代（DDR3 / DDR4 / DDR5）、上市年份、底层 OEM 型号。"),
    ("3 来源等级",
     "A 级：厂商官网产品页、规格书 / 彩页 PDF、用户手册、官方新闻稿。\n"
     "B 级：政府采购网 / 公共资源交易平台的中标公告或招标技术参数（写明该型号与处理器）；京东企业购、天猫、中关村在线等电商或参数库页面"
     "（型号完全一致）。\n"
     "C 级：媒体评测、经销商报价单、论坛帖子、二手平台。C 级只有一条时不入库，需要再找一条独立的 A / B / C 来源，两条一致才算。\n"
     "不可用：AI 生成的答案、只写「同系列」「类似机型」的内容、型号不完全一致的页面。"),
    ("4 检索方法",
     "① 先查厂商官网：搜索「厂商 + 型号」「型号 + 规格 / 参数 / datasheet / 彩页」；\n"
     "② 再查政府采购：ccgp.gov.cn、各省公共资源交易平台，搜索型号，看中标公告附件里的配置清单；\n"
     "③ 再查电商 / 参数库：京东、中关村在线（detail.zol.com.cn）、天猫；\n"
     "④ 行业设备（海康、大华、当虹、深信服、天地伟业、商汤等）多为通用服务器贴牌或一体机，官网常只写业务能力：查招标参数，"
     "或查产品彩页 / 用户手册里的「硬件规格」；查到底层服务器型号（如「基于浪潮 NF5280M5」）填到「底层 OEM 型号」；\n"
     "⑤ 型号带后缀或版本号（G1、V2、M5、-H 等）时，必须按完整型号查，不能用不带后缀的同系列代替。"),
    ("5 代际判定规则",
     "按「代际编码」表，把查到的处理器型号对应到一个编码：\n"
     "• 写了具体 CPU 型号：按型号判定（如 4114 → SKL，6230 → CL，6326 → ICX，6430 → SPR）；\n"
     "• 只写了系列：按系列判定（「第二代至强可扩展」→ CL，「E5-2600 v4」→ HSW，「EPYC 7003」→ AMD）；\n"
     "• 规格书列了多代（如「支持第一代和第二代至强可扩展」）：取最新一代，并在备注写「支持 SKL / CL」；\n"
     "• 同一型号有 Intel 和 AMD（或国产）两个版本：按你找到的页面填，备注写明另一个版本也存在；\n"
     "• 只知道内存代或年份、不知道处理器：不要推断代际，「核实代际」留空，把线索写在备注，采集状态填「无结果」；\n"
     "• 处理器不在表里（ThunderX2、Power、SPARC 等）：填「其他」，处理器原文写清楚。"),
    ("6 设备类型",
     "查的过程中发现不是服务器的，在「设备类型」里选：\n"
     "• 机箱/刀箱：只是机箱、刀片机框、节点机框，本身不含主板 / CPU；\n"
     "• 非服务器：存储阵列、网络 / 安全设备（防火墙、准入、负载均衡）、视频编解码设备、软件授权等；\n"
     "• 型号不存在：厂商没有这个型号（多为录入错误），备注写你认为的正确型号。\n"
     "这三类不需要填代际，但要填来源链接证明。"),
    ("7 证据",
     "每条已找到的记录必须有可访问的来源链接；PDF 写页码（如「彩页 P2」）。\n"
     "建议另存截图或 PDF，文件名「ID_厂商_型号.png / .pdf」，填到「证据文件」。链接失效风险高的（电商、招标附件）必须留截图。"),
    ("8 查不到怎么填",
     "采集状态填「无结果」，备注写已检索过的渠道和关键词（如「官网无此型号；ccgp 搜索 0 条；ZOL 无」），便于后续换方法。"
     "不要为了填满而猜。"),
    ("9 优先级",
     "P1（红）：参考价最高的 40 台，代际错了对价格影响最大，先做；P2（黄）：接下来 50 台；P3（绿）：其余。"),
    ("10 字段格式",
     "只填黄色列，不要改灰色 / 蓝色列，不要删行、插行、改表头。\n"
     "代际编码、设备类型、采集状态、来源等级用下拉选项；路数填数字；日期填 YYYY-MM-DD。"),
    ("11 自查清单（交付前）",
     "□ 「已找到」的行都有处理器原文、代际编码（或设备类型）和来源链接；\n"
     "□ 处理器原文与代际编码一致（对照「代际编码」表）；\n"
     "□ 页面型号与清单型号完全一致（含后缀）；\n"
     "□ 只有 C 级来源的行有两条一致的来源（第二条写在备注）；\n"
     "□ 「无结果」的行写了检索记录。"),
]

LIST_HEADERS = [
    ("ID", 7, False), ("优先级", 6, False), ("厂商", 16, False), ("系列", 12, False), ("型号", 26, False),
    ("别名", 16, False), ("机型类别", 13, False), ("库内推定代际", 9, False), ("库内路数", 6, False),
    ("整机参考价", 11, False), ("已有线索", 34, False), ("建库来源", 14, False),
    ("采集状态", 9, True), ("设备类型", 16, True), ("处理器型号（原文）", 34, True), ("核实代际", 9, True),
    ("最大路数", 6, True), ("内存代", 7, True), ("上市年份", 7, True), ("底层 OEM 型号", 16, True),
    ("来源等级", 6, True), ("来源链接", 34, True), ("证据文件", 20, True), ("备注", 30, True),
    ("采集人", 8, True), ("采集日期", 10, True),
]

HINTS = {
    327: "规格：NVIDIA GH200 Grace Hopper（CPU + GPU 一体）；请确认是否 GH200，代际填「其他」",
    1084: "HPE DL384 Gen12 公开资料为 NVIDIA GH200；请确认",
    1163: "HPE Cray EX154n 加速刀片，规格写 Superchip；请确认是 GH200 还是 GB200",
    910: "规格：Cavium / Marvell ThunderX2（Arm）；代际填「其他」或 ALTRA 均可，请写清处理器",
}

EXAMPLES = [
    [None, "示例", "新华三/H3C", "UniServer", "R4800 G3", None, "主流机架(1-2路)", "CL", 2, None, None, None,
     "已找到", "服务器", "支持 2 颗第一代 / 第二代英特尔至强可扩展处理器", "CL", 2, "DDR4", 2017, None, "A",
     "https://www.h3c.com/cn/Products___Technology/.../R4800_G3/", "示例_新华三_R4800G3.pdf",
     "官网彩页 P2；支持 SKL / CL，取最新", "智能体", TODAY],
    [None, "示例", "海康威视/HIKVISION", "DS", "DS-VE2212X-K08/HD", None, "主流机架(1-2路)", "CL", 2, None, None, None,
     "已找到", "服务器", "2 × Intel Xeon Silver 4210R", "CL", 2, "DDR4", 2020, None, "B",
     "http://www.ccgp.gov.cn/cggg/.../t2021xxxx_xxxx.htm", "示例_海康_DS-VE2212X.png",
     "某市公安视频云项目中标公告附件配置清单第 3 行", "智能体", TODAY],
    [None, "示例", "超云/SuperCloud", "R", "R5210 G1", None, "主流机架(1-2路)", "CL", 2, None, None, None,
     "无结果", None, None, None, None, None, None, None, None, None, None,
     "官网仅有 R5210 G12；ccgp 搜索「R5210 G1」0 条；ZOL 无此型号", "智能体", TODAY],
    [None, "示例", "力登", "DKX", "DKX3-116", None, "主流机架(1-2路)", "CL", 2, None, None, None,
     "已找到", "非服务器（网络/安全/存储/软件等）", None, None, None, None, None, None, "A",
     "https://www.raritan.com/products/kvm-access/dominion-kx-iii", None, "Raritan Dominion KX III，KVM over IP 切换器",
     "智能体", TODAY],
]

FIELD_NOTES = [
    ("ID", "设备库 ID，回填时按 ID 匹配，不能改"),
    ("优先级", "P1 / P2 / P3，按参考价从高到低"),
    ("库内推定代际", "建库时的默认推定，没有依据，仅供参考，不要照抄"),
    ("已有线索", "规格页里的内存代、原始备注提示的代际、已知的特殊情况；可能不准"),
    ("建库来源", "建库时这条记录的来源（多为「经验补全」），仅供参考"),
    ("采集状态", "已找到 / 无结果；未做的保持「未开始」"),
    ("设备类型", "服务器 / 机箱/刀箱 / 非服务器 / 型号不存在；默认是服务器时可以只填「服务器」"),
    ("处理器型号（原文）", "照抄来源原文，不要改写；多种配置写最常见或最高的一种并注明"),
    ("核实代际", "按「代际编码」表下拉选择；设备类型不是服务器时留空"),
    ("最大路数", "整机最多支持几颗 CPU；节点机 / 刀片按单个节点"),
    ("内存代", "DDR2 / DDR3 / DDR4 / DDR5"),
    ("上市年份", "四位年份，查不到留空"),
    ("底层 OEM 型号", "行业一体机或贴牌机实际用的服务器型号，如「浪潮 NF5280M5」"),
    ("来源等级", "A / B / C，见采集标准第 3 条"),
    ("来源链接", "主来源链接；第二来源写在备注"),
    ("证据文件", "截图或 PDF 文件名，建议「ID_厂商_型号」"),
]


def style_head(ws, inputs: set[int], height: int = 32) -> None:
    for c in range(1, ws.max_column + 1):
        cell = ws.cell(1, c)
        cell.font = Font(name=FONT, bold=True, color="000000" if c in inputs else "FFFFFF")
        cell.fill = INPUT_FILL if c in inputs else HEAD_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN
    ws.row_dimensions[1].height = height
    ws.freeze_panes = "A2"


def body(cell, wrap: bool = False, fill=None) -> None:
    cell.font = Font(name=FONT)
    cell.alignment = Alignment(vertical="top", wrap_text=wrap)
    cell.border = THIN
    if fill is not None:
        cell.fill = fill


def pending_devices(db):
    ctx = build_context(db)
    fields = load_fields(db)
    rows = []
    for d in db.query(ServerDevice).filter(ServerDevice.generation_basis == GEN_UNVERIFIED):
        if (d.machine_class or "").strip() in NOT_APPLICABLE_CLASSES | NO_CPU_CLASSES:
            continue
        fs = fields.get(d.spec_product_id)
        hints = []
        ddr = extract(fs).ddr if fs else None
        if ddr:
            hints.append(f"规格页内存 DDR{ddr}")
        gen, ev, _ = classify_text(" | ".join(x for x in (d.original_remark, d.official_definition) if x))
        if gen and gen != d.generation:
            hints.append(f"原始备注提示 {gen}（{ev}）")
        if d.id in HINTS:
            hints.append(HINTS[d.id])
        if not fs:
            hints.append("库内无规格页")
        rows.append((d, ctx.compute_device(d).get("reference_price"), "；".join(hints)))
    rows.sort(key=lambda r: -(r[1] or 0))
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()

    db = SessionLocal()
    try:
        rows = pending_devices(db)
    finally:
        db.close()

    wb = Workbook()
    ws = wb.active
    ws.title = "采集标准"
    ws.append(["条目", "内容"])
    style_head(ws, set())
    for k, v in STANDARD:
        ws.append([k, v])
        body(ws.cell(ws.max_row, 1))
        ws.cell(ws.max_row, 1).font = Font(name=FONT, bold=True)
        body(ws.cell(ws.max_row, 2), wrap=True)
    ws.append([])
    ws.append(["清单概况", f"共 {len(rows)} 台；P1 {min(40, len(rows))} 台、P2 {max(0, min(50, len(rows) - 40))} 台、"
                         f"P3 {max(0, len(rows) - 90)} 台。生成日期 {TODAY}"])
    ws.cell(ws.max_row, 1).font = Font(name=FONT, bold=True)
    ws.column_dimensions["A"].width = 18
    ws.column_dimensions["B"].width = 110

    ls = wb.create_sheet("采集清单")
    ls.append([h for h, _, _ in LIST_HEADERS])
    inputs = {i for i, (_, _, inp) in enumerate(LIST_HEADERS, start=1) if inp}
    style_head(ls, inputs)
    for i, (d, price, hint) in enumerate(rows):
        pri = "P1" if i < 40 else "P2" if i < 90 else "P3"
        ls.append([d.id, pri, d.manufacturer, d.series, d.model, d.alias, d.machine_class, d.generation,
                   d.cpu_sockets, price, hint or None, d.source_url, "未开始"] + [None] * (len(LIST_HEADERS) - 13))
        r = ls.max_row
        for c in range(1, len(LIST_HEADERS) + 1):
            body(ls.cell(r, c), wrap=c in (5, 11, 15, 24), fill=INPUT_FILL if c in inputs else None)
        ls.cell(r, 2).fill = P_FILL[pri]
        ls.cell(r, 10).number_format = "#,##0"
    for c, (_, w, _) in enumerate(LIST_HEADERS, start=1):
        ls.column_dimensions[ls.cell(1, c).column_letter].width = w
    last = ls.max_row
    col = {h: ls.cell(1, c).column_letter for c, (h, _, _) in enumerate(LIST_HEADERS, start=1)}
    for header, values in (("采集状态", STATUSES), ("设备类型", DEVICE_TYPES), ("核实代际", GEN_CODES),
                           ("来源等级", LEVELS), ("内存代", ["DDR2", "DDR3", "DDR4", "DDR5"]),
                           ("最大路数", ["1", "2", "4", "8", "16"])):
        dv = DataValidation(type="list", formula1='"%s"' % ",".join(values), allow_blank=True)
        ls.add_data_validation(dv)
        dv.add(f"{col[header]}2:{col[header]}{last}")
    ls.auto_filter.ref = f"A1:{ls.cell(1, len(LIST_HEADERS)).column_letter}{last}"

    gs = wb.create_sheet("代际编码")
    gs.append(["代际编码", "平台", "看到这些处理器就填这个编码"])
    style_head(gs, set())
    for g in GEN_TABLE:
        gs.append(list(g))
        for c in (1, 2, 3):
            body(gs.cell(gs.max_row, c), wrap=c == 3)
        gs.cell(gs.max_row, 1).font = Font(name=FONT, bold=True)
    for c, w in zip("ABC", (11, 30, 100)):
        gs.column_dimensions[c].width = w

    ex = wb.create_sheet("填写示例")
    ex.append([h for h, _, _ in LIST_HEADERS])
    style_head(ex, inputs)
    for row in EXAMPLES:
        ex.append(row)
        for c in range(1, len(LIST_HEADERS) + 1):
            body(ex.cell(ex.max_row, c), wrap=c in (15, 22, 24))
    ex.append(["以上为格式示例，链接与内容为示意，不代表真实结论"])
    ex.cell(ex.max_row, 1).font = Font(name=FONT, italic=True, color="808080")
    for c, (_, w, _) in enumerate(LIST_HEADERS, start=1):
        ex.column_dimensions[ex.cell(1, c).column_letter].width = w

    fs = wb.create_sheet("字段说明")
    fs.append(["字段", "说明"])
    style_head(fs, set())
    for k, v in FIELD_NOTES:
        fs.append([k, v])
        body(fs.cell(fs.max_row, 1))
        body(fs.cell(fs.max_row, 2), wrap=True)
    fs.column_dimensions["A"].width = 18
    fs.column_dimensions["B"].width = 90

    args.out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(args.out)
    print(f"采集清单 {len(rows)} 台 → {args.out}")


if __name__ == "__main__":
    main()
