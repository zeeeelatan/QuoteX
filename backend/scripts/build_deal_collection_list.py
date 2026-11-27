"""生成阶段 3 成交价采集清单与采集标准（2026-11-17）。

112 个模板的底座只由十几个参数决定（B_2U、B_4S、B_E、B_GPU、B_GPU8 与形态系数），按「定价结构组」采集在售机型的
成交价即可覆盖同结构的全部模板（老代际模板与在售代际共用底座，D-032 现价口径）。
每组列出代表型号（设备库 ID、模板、当前模型参考价从库里实时取），附采集标准、样本录入表与填写示例。
录入表「整机样本」「部件样本」列与 pilot/成交价采集/成交价样本_*.xlsx 一致，可直接用 compare_deal_samples.py 对比。

用法（在 backend 目录）：
    venv/bin/python scripts/build_deal_collection_list.py [--out 路径]
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from openpyxl import Workbook, load_workbook  # noqa: E402
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side  # noqa: E402
from openpyxl.worksheet.datavalidation import DataValidation  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models.server_pricing import ServerDevice, ServerPricingParam, ServerPricingTemplate  # noqa: E402
from app.routers.server_pricing import build_context  # noqa: E402

TODAY = "2026-11-17"
DEAL_DIR = Path(__file__).resolve().parents[2] / "pilot" / "成交价采集"
SAMPLES = DEAL_DIR / "成交价样本_20261117.xlsx"
DEFAULT_OUT = DEAL_DIR / "成交价采集清单与标准_20261117.xlsx"

FONT = "Arial"
HEAD_FILL = PatternFill("solid", fgColor="1F4E78")
INPUT_FILL = PatternFill("solid", fgColor="FFF2CC")
P_FILL = {"P1": PatternFill("solid", fgColor="F8CBAD"), "P2": PatternFill("solid", fgColor="FFE699"),
          "P3": PatternFill("solid", fgColor="E2EFDA")}
THIN = Border(*(Side(style="thin", color="BFBFBF"),) * 4)

GEN_NAMES = {
    "SPR": "至强第 4/5 代", "XEON6": "至强 6", "AMD9": "EPYC 9004/9005", "AMD": "EPYC 7002/7003",
    "HYGON": "海光", "KP": "鲲鹏 920", "FT64": "飞腾", "ICX": "至强第 3 代", "CL": "至强第 2 代",
    "SKL": "至强第 1 代", "HSW": "E5/E7 v3·v4", "E": "至强 E", "EDGE": "至强 D",
}

# (组号, 优先级, 名称, 底座公式集合, 校准参数, 目标新增条数, 为什么要采, 采集要点, [设备库 ID])
GROUPS: list[tuple] = [
    ("G01", "P1", "2U 机架双路", ["=ROUND(B_2U,0)"], "B_2U", 8,
     "全库最大结构；B_2U 也是 1U / 3~4U / 5U / 塔式 / 单路 / 节点 / 刀片底座的基准。已有样本集中在 9 个型号",
     "任意常见配置都可以；同一型号能找到 2 条不同配置更好。国产平台（海光 / 鲲鹏 / 飞腾）样本同时用来核对国产 CPU 价",
     [651, 253, 1073, 2419, 20, 1468, 1472, 2399, 1348, 283, 548, 223]),
    ("G02", "P1", "1U 机架双路", ["=ROUND(B_2U*K_1U,0)"], "K_1U", 4,
     "1U 双路设备多（约 300 台），K_1U 是推算值", "确认是 1U 机型；配置写全",
     [1459, 2277, 13, 1326, 1039, 500]),
    ("G03", "P1", "3~4U 机架双路", ["=ROUND(B_2U*K_3U2S,0)"], "K_3U2S", 3,
     "约 300 台；K_3U2S 暂定为 1（没有任何样本）", "多为存储型（大盘位），硬盘块数与容量务必写全",
     [1768, 1479, 508, 259, 655]),
    ("G04", "P2", "5U 及以上机架双路", ["=ROUND(B_2U*K_5U2S,0)"], "K_5U2S", 2,
     "K_5U2S 暂定为 1", "多为可装 GPU 的机型：只收不含 GPU 的配置，或 GPU 金额能单独剔除的",
     [1057, 1480, 267]),
    ("G05", "P2", "塔式双路", ["=ROUND(B_2U*K_TWR,0)"], "K_TWR", 2,
     "K_TWR 是推算值", "确认是塔式（非机架）",
     [2411, 1601, 1384, 2319]),
    ("G06", "P1", "主流单路（EPYC / 鲲鹏 / 飞腾 / 至强单路）",
     ["=ROUND(B_2U*K_1S,0)", "=ROUND(B_2U*K_1S*K_1U,0)", "=ROUND(B_2U*K_1S*K_TWR,0)", "=ROUND(B_2U*K_1S*K_HD,0)",
      "=ROUND(B_2U*K_1S*K_1U,0)-P_BOARD_1S"], "K_1S", 4,
     "K_1S 是推算值；单路 EPYC 机型越来越多", "确认 CPU 数量为 1；鲲鹏 / 飞腾写核数",
     [1285, 2396, 2398, 1347, 1022, 1015, 501, 37, 2407]),
    ("G07", "P1", "入门单路（至强 E）", ["=ROUND(B_E,0)", "=ROUND(B_E*K_TWR,0)"], "B_E（塔式另含 K_TWR）", 4,
     "约 80 台；B_E 由联想商城公布价 × 0.75 推算，没有成交样本",
     "机架、塔式各 2 条；电商企业购 / 政采电子卖场成交记录可用，口径按实际填写",
     [1297, 2415, 2400, 1379, 2410, 2408]),
    ("G08", "P2", "高密节点", ["=ROUND(B_2U*K_HD,0)", "=ROUND(B_4S*K_HD,0)"], "K_HD（机框 P_FRAME）", 2,
     "约 150 台；K_HD 是推算值",
     "写明是单节点价还是整机（含机框）价；整机价写节点数和机框型号。机框单独报价记入「部件样本」",
     [2401, 2403, 514, 1204]),
    ("G09", "P2", "刀片节点",
     ["=ROUND(B_2U*K_1U*K_BLADE,0)", "=ROUND(B_4S*K_BLADE,0)", "=ROUND(B_2U*K_1S*K_BLADE,0)"], "K_BLADE", 2,
     "约 180 台；K_BLADE 是推算值", "要刀片节点单价，不含刀箱；只有整框价的写清刀片数与刀箱配置",
     [1427, 1273, 1162]),
    ("G10", "P1", "四路 4U", ["=ROUND(B_4S,0)", "=ROUND(B_4S*K_5U4S,0)"], "B_4S", 3,
     "约 140 台；B_4S 没有在售代际样本，按 2026-10 旧报价倒推", "4 颗 CPU 型号必须写清；整机价高，配置务必完整",
     [2387, 1496, 2291, 657, 1656, 272]),
    ("G11", "P2", "四路 2U", ["=ROUND(B_4S*K_4S2U,0)"], "K_4S2U", 2,
     "约 80 台；K_4S2U 是推算值", "同四路 4U",
     [2284, 2384, 1356, 506]),
    ("G12", "P3", "八路 / 十六路", ["=ROUND(B_4S*K_8S,0)", "=ROUND(B_4S*K_8S*K_16S,0)"], "K_8S、K_16S", 1,
     "约 35 台；K_8S、K_16S 是推算值；在售机型极少，能找到 1 条即可", "8 颗 CPU 型号写清",
     [2389]),
    ("G13", "P1", "GPU / 加速卡服务器（2~4U）", ["=ROUND(B_GPU,0)", "=ROUND(B_GPU*K_GPUBOX,0)"], "B_GPU", 3,
     "约 70 台；B_GPU 没有在售代际样本", "GPU / NPU 型号与数量写入配置；GPU 金额必须能剔除（分项价或可查单价），否则进统计填「否」",
     [1345, 30, 2295, 1775, 2393, 380]),
    ("G14", "P2", "八卡 GPU / 训练服务器", ["=ROUND(B_GPU8,0)", "=ROUND(B_GPU8*K_GPUBOX,0)"], "B_GPU8", 3,
     "B_GPU8 由公布价 × 0.75 推算；已有 3 条成交", "同上；HGX 模组 / 8 卡金额写入剔除金额",
     [1483, 2297, 224, 2390, 1484]),
    ("G15", "P3", "边缘服务器", ["=ROUND(B_E*K_EDGE,0)"], "K_EDGE", 1,
     "设备少；K_EDGE 是推算值", "可选",
     [36]),
    ("G16", "P3", "旧代际整机（二手 / 翻新，仅参考）", [], "—（验证现价口径）", 4,
     "维保报价的主要对象是在网老设备；二手整机价用来观察老代际模型价是否偏离市场，不参与标定",
     "价格口径填「二手整机」；只收整机（不含拆机散件）；写明成色 / 是否翻新与质保",
     [1071, 1334, 1757, 364, 17, 1332, 1081, 1465]),
]

SAMPLE_HEAD = ["序号", "价格口径", "日期", "采购方/来源", "链接", "品牌", "设备库ID", "设备库型号", "数量", "成交单价",
               "维保/含税说明", "配置原文", "配置简写（解析用）", "备注", "质保年限", "剔除金额", "剔除说明", "进统计",
               "合并组", "清单序号", "结构组", "证据文件", "采集人", "采集日期"]
PART_HEAD = ["序号", "价格口径", "日期", "来源", "链接", "整机", "部件", "规格", "数量", "成交单价", "备注"]
NATURES = ["直购成交", "竞价成交", "成交（询价）", "框架协议合同", "中标（公开招标）", "经销商报价", "二手整机"]

STANDARD: list[tuple[str, str]] = [
    ("一、目的", "收集带完整配置的服务器真实成交价，用于标定整机模型的底座与形态系数（阶段 3），并把可信等级从 C 提到 B / A。"
                "系统按样本配置逐项计价后与成交价对比，所以配置比价格本身更重要：没有配置的价格无法使用。"),
    ("二、范围与优先级", "按「采集清单」逐组采集，先做 P1，再做 P2，P3 可选。每组「目标新增」条数达到即可，不必每个型号都找到；"
                    "清单外的同结构在售机型也可以，「清单序号」留空、「结构组」照填。合计目标 48 条（新机 44 条 + 二手参考 4 条），其中 P1 共 29 条。"),
    ("三、时间范围", "成交 / 公告日期在 2025-01-01 之后，优先 2026 年。日期精确到日：2025-10 内存大幅涨价，系统按日期区分内存价。"),
    ("四、价格口径（按可信度从高到低）",
     "① 直购成交、竞价成交、成交（询价）、框架协议合同：真实成交，进入 D-043 精度统计（目标 80% 样本误差在 ±20% 内）。\n"
     "② 中标（公开招标）：含服务、配套与分摊，只看中位比值。\n"
     "③ 经销商报价：代理商网页 / 报价单，只看中位比值。\n"
     "④ 二手整机：仅作参考，不进任何统计。\n"
     "不收：预算价、最高限价 / 控制价、厂商官网或商城标价（未成交）、海外价格、只有总包金额而无法拆出服务器的公告。"),
    ("五、合格样本的必备要素（1~3、5、6 缺一不收）",
     "1. 具体型号（品牌 + 型号，如「新华三 UniServer R4900 G7」）。\n"
     "2. 成交单价（元，含税；不含税的在「维保/含税说明」写明）。\n"
     "3. 数量（台）。\n"
     "4. 完整配置：CPU 型号 × 颗数；内存单条容量 × 条数（写 DDR4 / DDR5）；硬盘每种「容量 × 块数 × 类型（SATA / SAS / SSD / NVMe）」；"
     "GPU / 加速卡型号 × 数量（有则必填）；RAID 卡型号或缓存尽量写。电源、网卡可选。\n"
     "   RAID 可以缺：原文只写「支持 RAID 0/1/5」等级别、没写卡型号或缓存的，配置简写写「RAID卡」，备注写「RAID 型号未写明」，系统按默认 RAID 卡计价；原文完全没提 RAID 的，配置简写不写 RAID 段，备注写「原文无 RAID」。CPU、内存、硬盘缺任何一项仍不收。\n"
     "5. 日期（成交日或公告日）。\n"
     "6. 来源链接 + 证据文件（公告截图或 PDF）。"),
    ("六、配置简写规则（填「配置简写（解析用）」列）",
     "格式：CPU颗数*CPU型号 / 内存条数*单条容量G DDR代 / 硬盘块数*容量T 类型 + … / RAID卡，各段用「/」分隔，同类多种用「+」连接。\n"
     "例：2*6530/12*32G DDR5/2*1.92T NVMe+6*8T SATA/H755\n"
     "例：2*鲲鹏920 48核/8*32G DDR4/2*480G SSD+2*1.92T NVMe/4G RAID卡\n"
     "例：2*海光7390 32核/16*64G DDR5/1*480G SSD+4*3.84T NVMe/4G RAID卡\n"
     "例：1*EPYC 9354P/8*32G DDR5/2*960G SSD/940-8i\n"
     "GPU 写在最后：…/4*L40S。容量单位统一 G / T；SSD 无接口说明时写 SSD。"),
    ("七、需要剔除或标注的情况",
     "1. GPU / 加速卡：能查到分项价的填「剔除金额」并在「剔除说明」写依据；查不到的照录，进统计填「否」。\n"
     "2. 软件授权（超融合、操作系统、虚拟化等）、安装实施、机柜 / 交换机等打包内容：能拆出就剔除，拆不出进统计填「否」。合同通用条款里的免费送货、上架、安装调试、培训，没有单列金额的，属常规交付，不算打包内容，正常进统计。\n"
     "3. 质保：写「质保年限」（系统以 3 年为基准，每多 / 少 1 年按 5% 折算），原厂 / 第三方写在「维保/含税说明」。\n"
     "4. 同一公告同型号多个分项单价：每个分项一行，「合并组」填同一名称（如「银联 2026 包件四」），系统按台数加权合并，避免不平衡报价。\n"
     "5. 只有总价：公告只含一种服务器时用 总价 ÷ 数量，备注写「总价折算」。\n"
     "6. 明显异常（同配置价差 1 倍以上、单价低于整机成本）：照录，备注写原因，进统计填「否」。"),
    ("八、数量与批量", "记录实际台数。50 台以上的集采在备注写「集采」，系统会单独观察批量折扣。"),
    ("九、来源渠道（建议顺序）",
     "1. 中国政府采购网（ccgp.gov.cn）及各省政府采购网：中标 / 成交公告「主要标的信息」，配置常在附件招标文件或投标报价表。\n"
     "2. 高校 / 医院 / 科研院所的竞价、询价结果公告（配置与单价最完整，优先）。\n"
     "3. 政采云、京东慧采等电子卖场的成交记录。\n"
     "4. 央企、运营商、金融机构采购平台（如中国移动采购与招标网、中国银联）的中标公告。\n"
     "5. 千里马、剑鱼标讯等转载站：用来找线索，能找到原公告时以原公告为准。\n"
     "6. 代理商网页报价：只作「经销商报价」。"),
    ("十、证据留存", "每条样本保存公告截图或 PDF，文件名「清单序号_品牌_型号_日期」，例「G01-03_戴尔_R770_2026-05-12.pdf」，"
                  "放在 pilot/成交价采集/证据/，并填入「证据文件」列。单价、配置都要能在证据中定位到。"),
    ("十一、去重", "同一公告的同一分项只记一次；转载站与原公告重复时只记原公告；同一招标的主节点 / 子节点等不同配置可分别记录。"),
    ("十二、库外型号", "先在「设备库型号」表里查型号（品牌写法可能不同，如「浪潮/Inspur」与「浪潮/INSPUR」，按型号本身查），查到的填「设备库ID」。设备库里确实没有的型号照常采集：「设备库ID」留空，「设备库型号」写厂商全称，备注写「库外型号」，入库后再补 ID。"
                    "目前已知库外的常见型号：HPE DL380 / DL360 Gen11，浪潮 NF5180M7、NF5270M7、NF8480M7、NF8260M7 等。"),
    ("十三、交付与验收", "填写本工作簿「整机样本」（部件分项价另填「部件样本」）后交回。验收：必备要素齐全、链接可打开、证据可定位单价与配置。"
                    "交回后用 backend/scripts/compare_deal_samples.py 与模型逐条对比，输出成交价对比报告。"),
    ("十四、本工作簿怎么填", "「采集清单」只更新黄色底色的三列：采集状态、找到条数、备注；其它列由系统生成，不要改。"
                       "「整机样本」「部件样本」从第 2 行开始逐条录入，带下拉的列从下拉选；格式参考「填写示例」。"),
]

FIELD_DOC = [
    ("序号", "必填", "整数，从 1 开始"), ("价格口径", "必填", "下拉选择：" + " / ".join(NATURES)),
    ("日期", "必填", "YYYY-MM-DD，成交日或公告日"), ("采购方/来源", "必填", "采购单位或网站名"),
    ("链接", "必填", "原公告 URL"), ("品牌", "必填", "如 新华三、浪潮、联想、戴尔"),
    ("设备库ID", "选填", "采集清单里的设备库ID；库外型号留空"), ("设备库型号", "必填", "厂商全称型号"),
    ("数量", "必填", "台数"), ("成交单价", "必填", "元/台，数字，不带逗号和单位"),
    ("维保/含税说明", "选填", "如「含税，3 年原厂质保上门」"), ("配置原文", "必填", "照抄公告配置，不改写"),
    ("配置简写（解析用）", "必填", "见采集标准第六条"), ("备注", "选填", "库外型号、总价折算、集采、异常等"),
    ("质保年限", "选填", "数字；不填按 3 年"), ("剔除金额", "选填", "元，GPU / 软件等需扣除的金额"),
    ("剔除说明", "选填", "剔除依据"), ("进统计", "选填", "是 / 否；不填为是"),
    ("合并组", "选填", "同一公告多分项时填同一名称"), ("清单序号", "选填", "采集清单的序号，如 G01-03"),
    ("结构组", "必填", "G01 ~ G16"), ("证据文件", "必填", "证据文件名"), ("采集人", "选填", ""), ("采集日期", "选填", "YYYY-MM-DD"),
    ("【部件样本】部件", "必填", "下拉选择：机箱底座 / CPU / 内存 / 硬盘 / RAID / GPU / 机框。公告列出分项单价时填写，"
                         "机箱底座（准系统）和机框价对标定底座最有用"),
    ("【部件样本】整机 / 规格", "必填", "整机写所属型号；规格写部件型号或容量，如「32GB DDR5 5600」「至强银牌 4510」"),
]

EXAMPLES = [
    [1, "竞价成交", "2026-04-19", "广东某单位竞价（千里马转载）", "https://gd.qianlima.com/zbcontent-590663785.html", "戴尔",
     1344, "PowerEdge R760", 1, 157700, "含税，3 年质保上门",
     "2×Gold 6530；12×32GB DDR5 4800 RDIMM（384GB）；PERC H755；2×1.92TB NVMe U.2；6×8TB SATA 7.2K；双 800W",
     "2*6530/12*32G DDR5/2*1.92T NVMe+6*8T SATA/H755", None, 3, None, None, "是", None, None, "G01",
     "G01_戴尔_R760_2026-04-19.pdf", None, None],
    [2, "中标（公开招标）", "2026-06-10", "华东某高校", "https://www.ccgp.gov.cn/……", "联想", 2393, "ThinkSystem SR650a V4", 2,
     261714, "含税，5 年原厂质保",
     "2×Gold 6530；12×32GB DDR5；2×480GB SSD + 2×1.6TB NVMe + 5×2.4TB SAS；4G RAID；1×L40S 48GB",
     "2*6530/12*32G DDR5/2*480G SSD+2*1.6T NVMe+5*2.4T SAS/4G RAID卡", "示例：GPU 按同项目无卡节点差价剔除", 5, 25001,
     "剔除 1 块 L40S，按主节点与无卡子节点差价 25,001 反推", "是", None, "G13-05", "G13",
     "G13-05_联想_SR650a V4_2026-06-10.pdf", None, None],
]


def style_head(ws, ncol: int, height: int = 30) -> None:
    for c in range(1, ncol + 1):
        cell = ws.cell(1, c)
        cell.font = Font(name=FONT, bold=True, color="FFFFFF")
        cell.fill = HEAD_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN
    ws.row_dimensions[1].height = height
    ws.freeze_panes = "A2"


def body(cell, wrap: bool = False) -> None:
    cell.font = Font(name=FONT)
    cell.alignment = Alignment(vertical="top", wrap_text=wrap)
    cell.border = THIN


def short_model(dev: ServerDevice) -> str:
    m = dev.model or ""
    for p in ("UniServer ", "ThinkSystem ", "ProLiant DL ", "ProLiant ML ", "PowerEdge ", "NF "):
        m = m.replace(p, "")
    return m.strip()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()

    db = SessionLocal()
    ctx = build_context(db)
    devs = db.query(ServerDevice).all()
    res = {d.id: ctx.compute_device(d) for d in devs}
    formula = {t.template_id: (t.base_formula or "").strip() for t in db.query(ServerPricingTemplate)}
    params = {p.name: p for p in db.query(ServerPricingParam) if p.name}
    priced = [d for d in devs if res[d.id]["price_status"] == "已计价"]
    samples = Counter()
    for r in load_workbook(SAMPLES, read_only=True)["整机样本"].iter_rows(min_row=2, values_only=True):
        if r[6]:
            d = db.get(ServerDevice, r[6])
            if d:
                samples[formula.get(d.template_id)] += 1
    sampled_models = sorted({db.get(ServerDevice, r[6]).model for r in load_workbook(SAMPLES, read_only=True)["整机样本"]
                             .iter_rows(min_row=2, values_only=True) if r[6] and db.get(ServerDevice, r[6])})

    wb = Workbook()
    ws = wb.active
    ws.title = "采集标准"
    ws.append(["条目", "内容"])
    style_head(ws, 2)
    for k, v in STANDARD:
        ws.append([k, v])
        r = ws.max_row
        body(ws.cell(r, 1))
        ws.cell(r, 1).font = Font(name=FONT, bold=True)
        body(ws.cell(r, 2), wrap=True)
        ws.row_dimensions[r].height = max(30, 16 * (v.count("\n") + 1 + len(v) // 60))
    ws.column_dimensions["A"].width = 26
    ws.column_dimensions["B"].width = 110

    gs = wb.create_sheet("结构组汇总")
    head = ["结构组", "优先级", "名称", "校准参数", "参数当前值", "覆盖模板", "覆盖设备数（已计价）", "已有样本", "目标新增",
            "为什么要采"]
    gs.append(head)
    style_head(gs, len(head))
    lst = wb.create_sheet("采集清单")
    lhead = ["清单序号", "优先级", "结构组", "结构名称", "校准参数", "品牌", "设备库ID", "设备库型号", "模板ID", "平台代际",
             f"模型参考价（元，标准配置，{TODAY}）", "搜索关键词", "采集要点", "采集状态", "找到条数", "备注"]
    lst.append(lhead)
    style_head(lst, len(lhead), 36)

    total_target = 0
    for gid, prio, name, formulas, param, target, why, tips, ids in GROUPS:
        tpls = sorted({d.template_id for d in priced if formula.get(d.template_id) in formulas})
        covered = sum(1 for d in priced if formula.get(d.template_id) in formulas)
        have = sum(samples.get(f, 0) for f in formulas)
        keys = [k.strip() for k in param.replace("（", "、").replace("）", "").replace("机框 ", "").split("、")]
        values = "；".join(f"{k} = {params[k].value:g}" for k in keys if k in params and params[k].value is not None)
        total_target += target
        gs.append([gid, prio, name, param, values or "—", "、".join(tpls) or "—", covered or "—", have, target, why])
        r = gs.max_row
        for c in range(1, len(head) + 1):
            body(gs.cell(r, c), wrap=c in (5, 6, 10))
        gs.cell(r, 2).fill = P_FILL[prio]
        for i, did in enumerate(ids, start=1):
            d = db.get(ServerDevice, did)
            out = res[did]
            brand = d.manufacturer.split("/")[0]
            note = None
            if gid == "G01" and i == 1:
                note = "已有样本型号（换配置可再采）：" + "、".join(sampled_models)
            lst.append([f"{gid}-{i:02d}", prio, gid, name, param, brand, d.id, d.model, d.template_id,
                        GEN_NAMES.get(d.generation, d.generation), out["reference_price"],
                        f"{brand} {short_model(d)} 中标 / 成交 / 竞价 单价", tips, "未开始", None, note])
            r = lst.max_row
            for c in range(1, len(lhead) + 1):
                body(lst.cell(r, c), wrap=c in (8, 12, 13, 16))
            lst.cell(r, 2).fill = P_FILL[prio]
            lst.cell(r, 11).number_format = "#,##0"
            for c in (14, 15, 16):
                lst.cell(r, c).fill = INPUT_FILL
    gs.append([None] * 7 + ["合计", "=SUM(I2:I%d)" % gs.max_row, None])
    r = gs.max_row
    gs.cell(r, 8).font = Font(name=FONT, bold=True)
    gs.cell(r, 9).font = Font(name=FONT, bold=True)
    for col, w in zip("ABCDEFGHIJ", (8, 8, 26, 18, 22, 46, 12, 10, 10, 60)):
        gs.column_dimensions[col].width = w
    for col, w in zip("ABCDEFGHIJKLMNOP", (10, 8, 8, 22, 16, 12, 10, 30, 14, 14, 16, 34, 46, 10, 9, 40)):
        lst.column_dimensions[col].width = w
    status = DataValidation(type="list", formula1='"未开始,进行中,已找到,无结果"', allow_blank=True)
    lst.add_data_validation(status)
    status.add(f"N2:N{lst.max_row}")
    lst.auto_filter.ref = f"A1:P{lst.max_row}"

    ms = wb.create_sheet("整机样本")
    ms.append(SAMPLE_HEAD)
    style_head(ms, len(SAMPLE_HEAD), 36)
    for c in range(1, len(SAMPLE_HEAD) + 1):
        ms.cell(1, c).fill = HEAD_FILL
    widths = {"链接": 30, "配置原文": 50, "配置简写（解析用）": 44, "采购方/来源": 22, "设备库型号": 22, "剔除说明": 24,
              "维保/含税说明": 18, "备注": 22, "证据文件": 28}
    for i, h in enumerate(SAMPLE_HEAD, start=1):
        ms.column_dimensions[ms.cell(1, i).column_letter].width = widths.get(h, 11)
    nature = DataValidation(type="list", formula1='"%s"' % ",".join(NATURES), allow_blank=True)
    yes_no = DataValidation(type="list", formula1='"是,否"', allow_blank=True)
    group = DataValidation(type="list", formula1='"%s"' % ",".join(g[0] for g in GROUPS), allow_blank=True)
    for dv, col in ((nature, "B"), (yes_no, "R"), (group, "U")):
        ms.add_data_validation(dv)
        dv.add(f"{col}2:{col}500")

    ps = wb.create_sheet("部件样本")
    ps.append(PART_HEAD)
    style_head(ps, len(PART_HEAD))
    for col, w in zip("ABCDEFGHIJK", (6, 14, 12, 22, 30, 20, 12, 30, 8, 12, 30)):
        ps.column_dimensions[col].width = w
    pnature = DataValidation(type="list", formula1='"%s"' % ",".join(NATURES[:6]), allow_blank=True)
    ps.add_data_validation(pnature)
    pnature.add("B2:B500")
    part_kind = DataValidation(type="list", formula1='"机箱底座,CPU,内存,硬盘,RAID,GPU,机框"', allow_blank=True)
    ps.add_data_validation(part_kind)
    part_kind.add("G2:G500")

    ex = wb.create_sheet("填写示例")
    ex.append(SAMPLE_HEAD)
    style_head(ex, len(SAMPLE_HEAD), 36)
    for row in EXAMPLES:
        ex.append(row)
        r = ex.max_row
        for c in range(1, len(SAMPLE_HEAD) + 1):
            body(ex.cell(r, c), wrap=c in (12, 13, 17))
    ex.append([])
    ex.append(["说明：第 1 行为已入库的真实样本；第 2 行为剔除 GPU 的写法示意（链接为占位）。录入时请在「整机样本」表填写，不要改本表。"])
    ex.cell(ex.max_row, 1).font = Font(name=FONT, italic=True, color="808080")
    for i, h in enumerate(SAMPLE_HEAD, start=1):
        ex.column_dimensions[ex.cell(1, i).column_letter].width = widths.get(h, 11)

    fs = wb.create_sheet("字段说明")
    fs.append(["列名", "必填", "格式 / 取值"])
    style_head(fs, 3)
    for row in FIELD_DOC:
        fs.append(list(row))
        for c in range(1, 4):
            body(fs.cell(fs.max_row, c), wrap=c == 3)
    for col, w in zip("ABC", (20, 8, 80)):
        fs.column_dimensions[col].width = w

    args.out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(args.out)
    print(f"结构组 {len(GROUPS)} 个，清单型号 {sum(len(g[8]) for g in GROUPS)} 个，目标新增 {total_target} 条 → {args.out}")
    db.close()


if __name__ == "__main__":
    main()
