"""把仍挂在 AR8140-12G10XG 上的 13 条改到各自打开的文档。

只改这 13 行的链接和依据。没有标题正好是该型号的硬件描述，所以不写库。
"""
from __future__ import annotations

from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models.network_pricing import NetworkDevice

ROOT = Path(__file__).resolve().parents[2]
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_网络_20261215.xlsx"
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
FORBIDDEN = "https://support.huawei.com/enterprise/en/doc/EDOC1100213474/2664a50c/ar8140-12g10xg"
KEEP = ("NET-02938", "NET-02939", "NET-02940", "NET-02958")
PRICES = {
    "NET-02941": (30000, "T-RTR-BR-M"),
    "NET-02942": (50000, "T-RTR-AGG-H"),
    "NET-02962": (3200, "T-WL-AP-PRO"),
    "NET-02963": (20000, "T-OPT-OLT"),
    "NET-02964": (20000, "T-OPT-OLT"),
    "NET-02965": (27000, "T-OPT-OLT"),
    "NET-02966": (27000, "T-OPT-OLT"),
    "NET-02967": (27000, "T-OPT-OLT"),
    "NET-02968": (27000, "T-OPT-OLT"),
    "NET-02969": (35000, "T-OPT-OLT"),
    "NET-02970": (35000, "T-OPT-OLT"),
    "NET-02978": (55000, "T-RTR-AGG-H"),
    "NET-02979": (60000, "T-RTR-AGG-H"),
}
WRITTEN = {
    "NET-02938": (46313, 20000, 3.0),
    "NET-02939": (None, 20000, 1.0),
    "NET-02940": (46314, 20000, 3.0),
    "NET-02958": (46315, 30000, 1.0),
}


def cite(standard_id: str, model: str, url: str, basis: str) -> dict:
    if FORBIDDEN in url or FORBIDDEN in basis or "AR8140" in url or "AR8140" in basis or "ar8140" in url or "ar8140" in basis:
        raise RuntimeError(standard_id)
    return {"standard_id": standard_id, "model": model, "url": url, "basis": basis}


TARGETS = [
    cite(
        "NET-02941", "AR6700",
        "https://support.huawei.com/enterprise/en/doc/EDOC1100213474/3aeeb6f6/ar6700-series",
        "已打开《NetEngine AR5700, AR6700, and AR8000 Hardware Description》里标题是 AR6700 Series 的一节，下面只有 AR6710 子型号，没有标题是 AR6700 的硬件描述。EDOC1100041787 的机箱目录也没有这一节。没有抄 AR6710，也没有抄 AR6300 的槽位。",
    ),
    cite(
        "NET-02942", "AR8000",
        "https://support.huawei.com/enterprise/en/doc/EDOC1100213474/df7ed740/ar8000-series",
        "已打开《NetEngine AR5700, AR6700, and AR8000 Hardware Description》里标题是 AR8000 Series 的一节，没有标题是 AR8000 的硬件描述。EDOC1100041787 的机箱目录也没有这一节。没有抄 AR6300-S 的端口。",
    ),
    cite(
        "NET-02962", "AT815SN",
        "https://support.huawei.com/enterprisesearch/#/index?keyword=AT815SN&lang=en&searchType=searchAll&sortType=Relevance&type=searchAll",
        "已打开检索页《Huawei Enterprise Product & Service Support》，关键词是 AT815SN。产品页签是 AP1010SN 和 NE05E-SN，结果是国家码表和故障案例，没有标题是 AT815SN 的硬件描述。没有抄 AP1010SN。",
    ),
    cite(
        "NET-02963", "ATN905",
        "https://support.huawei.com/enterprise/en/routers/atn-905-pid-8927722",
        "已打开《Huawei ATN 905 Support Guide, Manuals & PDF》，列出的是补丁说明和补丁安装指南，没有标题是 ATN905 的硬件描述。产品目录不算，没有抄相邻后缀。",
    ),
    cite(
        "NET-02964", "ATN905-F",
        "https://support.huawei.com/enterprisesearch/#/index?keyword=ATN905-F&lang=en&searchType=searchAll&sortType=Relevance&type=searchAll",
        "已打开检索页《Huawei Enterprise Product & Service Support》，页签是 ATN905-F。列出的是其他型号的补丁说明和路由器托盘安装指南，没有标题是 ATN905-F 的硬件描述。没有抄 ATN905。",
    ),
    cite(
        "NET-02965", "ATN910",
        "https://support.huawei.com/enterprise/en/routers/atn-910-pid-4116750",
        "已打开《Huawei ATN 910 Support Guide, Manuals & PDF》，列出的是补丁说明和补丁安装指南，没有标题是 ATN910 的硬件描述。没有抄相邻后缀。",
    ),
    cite(
        "NET-02966", "ATN910B",
        "https://support.huawei.com/enterprise/en/routers/atn-910b-pid-9714832",
        "已打开《Huawei ATN 910B Support Guide, Manuals & PDF》，列出的是补丁说明和补丁安装指南，没有标题是 ATN910B 的硬件描述。没有抄相邻后缀。",
    ),
    cite(
        "NET-02967", "ATN910C",
        "https://support.huawei.com/enterprise/en/routers/atn-910c-pid-21675279",
        "已打开《Huawei ATN 910C Support Guide, Manuals & PDF》，列出的是版本说明和补丁说明，没有标题是 ATN910C 的硬件描述。没有抄相邻后缀。",
    ),
    cite(
        "NET-02968", "ATN910I",
        "https://support.huawei.com/enterprise/en/routers/atn-910i-pid-8509779",
        "已打开《Huawei ATN 910I Support Guide, Manuals & PDF》，列出的是补丁说明和补丁安装指南，没有标题是 ATN910I 的硬件描述。没有抄相邻后缀。",
    ),
    cite(
        "NET-02969", "ATN950",
        "https://support.huawei.com/enterprise/en/routers/atn-950-pid-6327785",
        "已打开《Huawei ATN 950 Support Guide, Manuals & PDF》，文档页写着没有找到该产品的文档，没有标题是 ATN950 的硬件描述。没有抄 ATN950B。",
    ),
    cite(
        "NET-02970", "ATN950B",
        "https://support.huawei.com/enterprise/en/routers/atn-950b-pid-7698643",
        "已打开《Huawei ATN 950B Support Guide, Manuals & PDF》，列出的是版本说明和补丁指南，没有标题是 ATN950B 的硬件描述。没有抄 ATN950。",
    ),
    cite(
        "NET-02978", "CX6608",
        "https://support.huawei.com/enterprise/zh/routers/cx6608-pid-22742968",
        "已打开《华为 CX6608 路由器 配置手册、产品文档、PDF》，只有一份受限公开资料声明，没有标题是 CX6608 的硬件描述。停产公告同时点了两个型号，不算硬件描述，没有抄 CX6620。",
    ),
    cite(
        "NET-02979", "CX6620",
        "https://support.huawei.com/enterprise/zh/routers/cx6620-pid-22742753",
        "已打开《华为 CX6620 路由器 配置手册、产品文档、PDF》，只有一份受限公开资料声明，没有标题是 CX6620 的硬件描述。没有抄 CX6608。",
    ),
]


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def check_db(db: Session) -> None:
    wanted = {row["standard_id"]: row["model"] for row in TARGETS}
    for standard_id, model in wanted.items():
        device = db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one()
        price, template = PRICES[standard_id]
        if device.model != model or device.spec_product_id is not None or device.original_price != price or device.template_id != template or device.rack_units != 1.0:
            raise RuntimeError(standard_id)
    for standard_id, (spec_id, price, rack) in WRITTEN.items():
        device = db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one()
        if device.spec_product_id != spec_id or device.original_price != price or device.rack_units != rack:
            raise RuntimeError(standard_id)


def update_excel() -> None:
    if len(TARGETS) != 13 or len({row["standard_id"] for row in TARGETS}) != 13:
        raise SystemExit("目标不是 13 条")
    wb = load_workbook(EXCEL)
    detail, pending = wb["明细"], wb["待核"]
    if detail.max_row != 2368 or detail.cell(2368, 2).value != "NET-02990" or detail.cell(2319, 2).value != "NET-02938" or detail.cell(2318, 2).value != "NET-02937":
        raise SystemExit(f"明细边界不对 {detail.max_row}")
    if wb["三方来源"].max_row != 389 or pending.max_row != 192 or wb["并入别名"].max_row != 31:
        raise SystemExit("附表边界不对")
    before = {
        excel_row: [detail.cell(excel_row, col).value for col in range(1, 17)]
        for excel_row in range(1, detail.max_row + 1)
    }
    located: dict[str, list[int]] = {}
    for excel_row in range(2, detail.max_row + 1):
        located.setdefault(detail.cell(excel_row, 2).value, []).append(excel_row)
    edited = set()
    for row in TARGETS:
        hits = located.get(row["standard_id"], [])
        if len(hits) != 1 or detail.cell(hits[0], 4).value != row["model"] or detail.cell(hits[0], 5).value != "仍未找到":
            raise SystemExit(row["standard_id"])
        excel_row = hits[0]
        if detail.cell(excel_row, 8).value != FORBIDDEN:
            raise SystemExit(f"{row['standard_id']} 当前链接不是待替换的那一页")
        _put(detail, excel_row, 8, row["url"])
        _put(detail, excel_row, 12, row["basis"])
        _put(detail, excel_row, 16, row["basis"])
        edited.add(excel_row)
    for excel_row, values in before.items():
        if excel_row in edited:
            continue
        now = [detail.cell(excel_row, col).value for col in range(1, 17)]
        if now != values:
            raise SystemExit(f"第 {excel_row} 行被改动")
    for excel_row in edited:
        url = detail.cell(excel_row, 8).value or ""
        basis = detail.cell(excel_row, 12).value or ""
        gap = detail.cell(excel_row, 16).value or ""
        if FORBIDDEN in url or FORBIDDEN in basis or "AR8140" in basis or "AR8140" in gap or detail.cell(excel_row, 5).value != "仍未找到":
            raise SystemExit(detail.cell(excel_row, 2).value)
    for standard_id in KEEP:
        hits = located[standard_id]
        if [detail.cell(hits[0], col).value for col in range(1, 17)] != before[hits[0]]:
            raise SystemExit(standard_id)
    if detail.max_row != 2368 or pending.max_row != 192 or wb["三方来源"].max_row != 389 or wb["并入别名"].max_row != 31:
        raise SystemExit("行数变了")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 13 条：新写入 0，仍未找到 13，待核 0，三方 0。链接改到各自打开的文档，没有写库。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 0, 13, 0, 0)


def main() -> None:
    db = SessionLocal()
    try:
        check_db(db)
    finally:
        db.close()
    update_excel()


if __name__ == "__main__":
    main()
