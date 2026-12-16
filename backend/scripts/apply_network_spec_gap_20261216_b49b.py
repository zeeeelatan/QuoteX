"""把 NET-03113 到 NET-03175 里这 49 条仍未找到的检索页改成已经打开的产品文档页。

不改 NET-03121，不改 NET-03098，不改跳过的 13 条。没有打开到可写入的硬件描述，不写库。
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
HW = "华为/HUAWEI"
CATALOG = "https://support.huawei.com/enterprise/productsupport?idAbsPath=7919749&pid=7919749"
M05 = "https://support.huawei.com/enterprise/zh/optical-transmission/optix-osn-9800-m05-pid-23880380"
M12 = "https://support.huawei.com/enterprise/zh/optical-transmission/optix-osn-9800-m12-pid-23815286"
P32 = "https://support.huawei.com/enterprise/zh/optical-transmission/optix-osn-9800-p32-pid-23221349"
P32C = "https://support.huawei.com/enterprise/zh/optical-transmission/optix-osn-9800-p32c-pid-251187588"
U16 = "https://support.huawei.com/enterprise/zh/optical-transmission/optix-osn-9800-u16-pid-21110042"
U64 = "https://support.huawei.com/enterprise/en/optical-transmission/optix-osn-9800-u64-pid-8527336"
UPS = "https://support.huawei.com/enterprise/zh/optical-transmission/optix-osn-9800-ups-pid-22936218"
KNOW = "https://support.huawei.com/enterprise/zh/knowledge/osn-9800-pid-19908355"
METRO1000 = "https://support.huawei.com/enterprise/zh/optical-transmission/optix-metro-1000-pid-16097"
METRO100 = "https://support.huawei.com/enterprise/zh/optical-transmission/optix-metro-100-pid-16101"
BWS1600 = "https://support.huawei.com/enterprise/zh/optical-transmission/optix-bws-1600g-pid-16293"
OSN2000 = "https://support.huawei.com/enterprise/zh/optical-transmission/optix-osn-2000-pid-16089"
OSN2500 = "https://support.huawei.com/enterprise/zh/optical-transmission/optix-osn-2500-pid-16085"
OSN3500 = "https://support.huawei.com/enterprise/zh/optical-transmission/optix-osn-3500-pid-16243"
OSN6800 = "https://support.huawei.com/enterprise/zh/optical-transmission/optix-osn-6800-pid-16167"
OSN7500 = "https://support.huawei.com/enterprise/zh/optical-transmission/optix-osn-7500-pid-16245"
OSN7500II = "https://support.huawei.com/enterprise/zh/optical-transmission/optix-osn-7500-ii-pid-6029355"
OSN8800 = "https://support.huawei.com/enterprise/zh/optical-transmission/optix-osn-8800-pid-16323"
PTN790012 = "https://support.huawei.com/enterprise/zh/router/optix-ptn-7900-12-pid-21295275"
PTN7900 = "https://support.huawei.com/enterprise/zh/routers/optix-ptn-7900-pid-250590433"
PTN3900 = "https://support.huawei.com/enterprise/zh/routers/optix-ptn-3900-pid-16533"
PTN900 = "https://support.huawei.com/enterprise/zh/routers/optix-ptn-900-pid-250597066"
PTN910 = "https://support.huawei.com/enterprise/zh/routers/optix-ptn-910-pid-16549"
EOS905 = "https://support.huawei.com/enterprise/zh/bulletins-product/ENEWS2000011937"
SKIPPED = {
    "NET-03122": 43097, "NET-03123": 43098, "NET-03124": 43099, "NET-03125": 43100,
    "NET-03126": 43101, "NET-03127": 43102, "NET-03128": 43103, "NET-03150": 43045,
    "NET-03154": 43039, "NET-03155": 43040, "NET-03165": 41563, "NET-03166": 41564,
    "NET-03167": 41565,
}
LOCKED = "产品文档页列出了硬件描述，正文要客户账号，没有打开，没有抄槽位或高度。"


def miss(standard_id: str, model: str, url: str, basis: str) -> dict:
    return {"standard_id": standard_id, "model": model, "url": url, "basis": basis}


TARGETS = [
    miss("NET-03113", "OptiX 2500+(Metro 3000)", CATALOG, "光传送文档目录列出 OptiX 2500+(Metro 3000)，没有打开到该型号的硬件描述。括号仍保留。"),
    miss("NET-03114", "OptiX BWS 1600G", BWS1600, "产品文档页没有硬件描述，只有波分多媒体介绍。没有把 1600 当成端口数，也没有抄 BWS 320G。"),
    miss("NET-03115", "OptiX BWS 320G", CATALOG, "已打开的光传送文档目录和 OptiX BWS 1600G 产品文档页都没有标题是 OptiX BWS 320G 的硬件描述，没有抄 1600G。"),
    miss("NET-03116", "OptiX Metro 100", METRO100, "产品文档页没有文档，也没有硬件描述。没有抄 Metro 1000。"),
    miss("NET-03117", "OptiX Metro 1000", METRO1000, "产品文档页的文档包是 OptiX 155/622H(Metro 1000)，没有标题是 OptiX Metro 1000 的硬件描述，没有抄 155/622H。"),
    miss("NET-03118", "OptiX OSN 1500A", CATALOG, "文档目录分开列出 OptiX OSN 1500A。没有打开到它自己的硬件描述，没有抄 1500B、1500C 或 7500。"),
    miss("NET-03119", "OptiX OSN 1500B", CATALOG, "文档目录分开列出 OptiX OSN 1500B。没有打开到它自己的硬件描述，没有抄 1500A、1500C 或 7500。"),
    miss("NET-03120", "OptiX OSN 1500C", CATALOG, "文档目录分开列出 OptiX OSN 1500C。没有打开到它自己的硬件描述，没有抄 1500A、1500B 或 7500。"),
    miss("NET-03129", "OptiX OSN 2000", OSN2000, "产品文档页列出《OptiX OSN 2000 硬件描述》，没有打开正文，没有抄槽位或高度。"),
    miss("NET-03130", "OptiX OSN 2500", OSN2500, "产品文档页列出《OSN 2500 V100R010 硬件描述 21》，没有打开正文，没有抄槽位或高度。"),
    miss("NET-03131", "OptiX OSN 3500", OSN3500, "产品文档页列出《OSN 3500 V100R010 硬件描述 22》，正文要客户账号，没有打开，没有抄槽位或高度，也没有抄 3500 II。"),
    miss("NET-03132", "OptiX OSN 3500 II", CATALOG, "文档目录列出 OptiX OSN 3500 II。3500 产品页的硬件描述是 OSN 3500，没有抄过来。"),
    miss("NET-03133", "OptiX OSN 3580", CATALOG, "文档目录列出 OptiX OSN 3580，没有打开到该型号的硬件描述。"),
    miss("NET-03134", "OptiX OSN 3800", OSN8800, "8800 产品页列出的硬件描述把 8800、6800、3800 写在同一标题里，没有打开到只写 3800 的一节，没有抄 8800 或 6800。"),
    miss("NET-03135", "OptiX OSN 500", CATALOG, "文档目录列出 OptiX OSN 500，没有打开到该型号的硬件描述。没有抄 550 或 580。"),
    miss("NET-03136", "OptiX OSN 550", CATALOG, "文档目录列出 OptiX OSN 550，没有打开到该型号的硬件描述。没有抄 500 或 580。"),
    miss("NET-03137", "OptiX OSN 580", CATALOG, "文档目录列出 OptiX OSN 580，没有打开到该型号的硬件描述。没有抄 500 或 550。"),
    miss("NET-03138", "OptiX OSN 6800", OSN6800, "产品文档页没有硬件描述，只有快速安装指南。没有抄 8800。"),
    miss("NET-03139", "OptiX OSN 7500", OSN7500, "产品文档页列出《OSN 7500 V100R010 硬件描述 22》，没有打开正文，没有抄槽位或高度，也没有抄 7500 II。"),
    miss("NET-03140", "OptiX OSN 7500 II", OSN7500II, "产品文档页没有单独的 7500 II 硬件描述，硬件描述栏目是 7500 II、7500、3500、1500 合在一起的速览，没有打开正文，没有抄 7500。"),
    miss("NET-03141", "OptiX OSN 850", CATALOG, "文档目录列出 OptiX OSN 850，没有打开到该型号的硬件描述。没有抄 880。"),
    miss("NET-03142", "OptiX OSN 880", CATALOG, "文档目录列出 OptiX OSN 880，没有打开到该型号的硬件描述。没有抄 8800。"),
    miss("NET-03143", "OptiX OSN 8800", OSN8800, "产品文档页列出的硬件描述是《OSN 8800 6800 3800》合在一份里，没有打开到只写 8800 的一节，没有抄 6800 或 3800。"),
    miss("NET-03144", "OptiX OSN 9500", CATALOG, "文档目录列出 OptiX OSN 9500，没有打开到该型号的硬件描述。没有抄 9560。"),
    miss("NET-03145", "OptiX OSN 9560", CATALOG, "文档目录列出 OptiX OSN 9560，没有打开到该型号的硬件描述。没有抄 9500。"),
    miss("NET-03146", "OptiX OSN 9600 U32", U64, "打开的是 OptiX OSN 9800 U64 产品文档页，硬件描述标题是 OptiX OSN 9800，不是 OptiX OSN 9600 U32，没有抄 9800。"),
    miss("NET-03147", "OptiX OSN 9600 U64", U64, "打开的是 OptiX OSN 9800 U64 产品文档页，硬件描述标题是 OptiX OSN 9800，不是 OptiX OSN 9600 U64，没有抄 9800 的 U64。"),
    miss("NET-03148", "OptiX OSN 9800 M05", M05, "产品文档页列出《OptiX OSN 9800 V100R026C00 硬件描述》，正文要客户账号，没有打开，没有抄槽位或高度，也没有抄 M12 或 M24。"),
    miss("NET-03149", "OptiX OSN 9800 M12", M12, "产品文档页列出《OptiX OSN 9800 V100R025C10 硬件描述》，正文要客户账号。彩页写 7.8U，产品页写 7U，没有选一个写入，没有抄 M05 或 M24。"),
    miss("NET-03151", "OptiX OSN 9800 P32", P32, "产品文档页列出的是 OptiX OSN 9800 系列硬件描述，不是只写 P32 的一节，没有打开正文，没有抄 P32C 或 M24。"),
    miss("NET-03152", "OptiX OSN 9800 P32C", P32C, "产品文档页列出的是 OptiX OSN 9800 系列硬件描述，不是只写 P32C 的一节，没有打开正文，没有抄 P32。"),
    miss("NET-03153", "OptiX OSN 9800 U16", U16, "产品文档页列出《OptiX OSN 9800 V100R019C10 硬件描述》，没有打开到只写 U16 的一节，没有抄 U32。"),
    miss("NET-03156", "OptiX OSN 9800 U64", U64, "产品文档页列出《OptiX OSN 9800 V100R019C10 硬件描述》，没有打开到只写 U64 的一节，没有抄 U64E 或 U32。"),
    miss("NET-03157", "OptiX OSN 9800 U64E", KNOW, "打开的是公告汇总，有 OptiX OSN 9800 U64E 的停止服务公告，没有硬件描述，没有抄 U64。"),
    miss("NET-03158", "OptiX OSN 9800 UPS", UPS, "产品文档页没有硬件描述，只有通用型平台子架快速安装指南，没有抄 U 系列子框。"),
    miss("NET-03159", "OptiX PTN 1900", EOS905, "打开的是停止服务公告，点名 OptiX PTN 1900，不是硬件描述。没有抄 3900。"),
    miss("NET-03160", "OptiX PTN 3900", PTN3900, "硬件描述是单板长图和单板微图，没有订货号的高度或功耗，没有抄 3900-8。"),
    miss("NET-03161", "OptiX PTN 3900-8", PTN3900, "打开的是 OptiX PTN 3900 产品文档页，硬件描述是 3900 的单板图，没有标题是 OptiX PTN 3900-8 的硬件描述，没有抄 3900。"),
    miss("NET-03162", "OptiX PTN 7900-12", PTN790012, "硬件描述栏目只有光模块信息图。页面有 7900-12 快速安装指南，不是硬件描述，没有按 12 猜槽位，没有抄 7900E-12。"),
    miss("NET-03163", "OptiX PTN 7900-24", PTN7900, "硬件描述栏目只有光模块信息图。页面有 7900-24 快速安装指南，不是硬件描述，没有按 24 猜槽位，没有抄 7900E-24。"),
    miss("NET-03164", "OptiX PTN 7900-32", PTN7900, "硬件描述栏目只有光模块信息图。页面有 7900-32 快速安装指南，不是硬件描述，没有按 32 猜槽位，没有抄 7900E-32。"),
    miss("NET-03168", "OptiX PTN 905", EOS905, "打开的是停止服务公告，点名 OptiX PTN 905，不是硬件描述，没有抄 905A、905B 或 905E。"),
    miss("NET-03169", "OptiX PTN 905A", PTN900, "产品文档页列出《OptiX PTN 905A V100R007C00 产品文档》，没有打开到硬件描述正文，没有抄 905、905B 或 905E。"),
    miss("NET-03170", "OptiX PTN 905B", PTN900, "产品文档页列出《OptiX PTN 905B V100R007C00 产品文档》，没有打开到硬件描述正文，没有抄 905A 或 905E。"),
    miss("NET-03171", "OptiX PTN 905E", PTN900, "打开的 OptiX PTN 900 文档页只有 905E 的快速安装指南，不是硬件描述，没有抄 905。"),
    miss("NET-03172", "OptiX PTN 906A", PTN900, "产品文档页列出《OptiX PTN 906A V100R007C00 产品文档》，没有打开到硬件描述正文，没有抄 905。"),
    miss("NET-03173", "OptiX PTN 910", PTN910, "已打开 OptiX PTN 910 产品文档页，没有打开到硬件描述正文，没有抄 910-F 或 910E-F。"),
    miss("NET-03174", "OptiX PTN 910E-F", PTN900, "打开的 OptiX PTN 900 文档页只有 910E-F 的快速安装指南，不是硬件描述，没有抄 910 或 910-F。"),
    miss("NET-03175", "OptiX PTN 910-F", PTN900, "产品文档页列出《OptiX PTN 910-F V100R007C00 产品文档》，没有打开到硬件描述正文，没有抄 910 或 910E-F。"),
]


def check_lists() -> None:
    ids = [row["standard_id"] for row in TARGETS]
    expected = {f"NET-{number:05d}" for number in range(3113, 3176)} - set(SKIPPED) - {"NET-03121"}
    if set(ids) != expected or len(ids) != 49:
        raise RuntimeError(set(ids) ^ expected)
    if any("enterprisesearch" in row["url"] for row in TARGETS):
        raise RuntimeError("search")
    if LOCKED in "".join(row["basis"] for row in TARGETS if row["standard_id"] not in {"NET-03131", "NET-03148", "NET-03149"}):
        raise RuntimeError("lock")


def one(db: Session, standard_id: str) -> NetworkDevice:
    return db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one()


def confirm_database(db: Session) -> None:
    check_lists()
    for row in TARGETS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.spec_product_id or item.is_archived:
            raise RuntimeError(row["standard_id"])
    series = one(db, "NET-03121")
    if series.spec_product_id != 46355 or series.model != "OptiX OSN 1800":
        raise RuntimeError("1800")
    m1d = one(db, "NET-03098")
    if m1d.spec_product_id or m1d.model != "NE8000 M1D":
        raise RuntimeError("M1D")
    for standard_id, spec_id in SKIPPED.items():
        if one(db, standard_id).spec_product_id != spec_id:
            raise RuntimeError(standard_id)


def _put(ws, row: int, col: int, value) -> None:
    cell = ws.cell(row, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def update_excel() -> None:
    check_lists()
    wb = load_workbook(EXCEL)
    detail = wb["明细"]
    pending_sheet = wb["待核"]
    if detail.max_row != 2518 or detail.cell(2518, 2).value != "NET-03175" or detail.cell(2468, 2).value != "NET-03112":
        raise SystemExit(f"明细边界不对 {detail.max_row}")
    if pending_sheet.max_row != 208 or wb["三方来源"].max_row != 396 or wb["并入别名"].max_row != 31:
        raise SystemExit("附表边界不对")
    before = {row: [detail.cell(row, col).value for col in range(1, 17)] for row in range(1, detail.max_row + 1)}
    params_before = wb["参数明细"].max_row
    located: dict[str, list[int]] = {}
    for excel_row in range(2, detail.max_row + 1):
        located.setdefault(detail.cell(excel_row, 2).value, []).append(excel_row)
    edited = set()
    for row in TARGETS:
        hits = located.get(row["standard_id"], [])
        if len(hits) != 1:
            raise SystemExit(row["standard_id"])
        excel_row = hits[0]
        current = before[excel_row]
        if current[3] != row["model"] or current[4] != "仍未找到":
            raise SystemExit(row["standard_id"])
        if row["standard_id"] not in {"NET-03148", "NET-03149"} and "enterprisesearch" not in (current[7] or ""):
            raise SystemExit(row["standard_id"])
        _put(detail, excel_row, 8, row["url"])
        _put(detail, excel_row, 12, row["basis"])
        _put(detail, excel_row, 16, row["basis"])
        edited.add(excel_row)
    for excel_row, values in before.items():
        now = [detail.cell(excel_row, col).value for col in range(1, 17)]
        if excel_row not in edited and now != values:
            raise SystemExit(f"第 {excel_row} 行被改动")
        if excel_row in edited:
            for col in (1, 2, 3, 4, 5, 6, 7, 9, 10, 11, 13, 14, 15):
                if now[col - 1] != values[col - 1]:
                    raise SystemExit(f"{now[1]} 第 {col} 列被改动")
            if "enterprisesearch" in (now[7] or ""):
                raise SystemExit(now[1])
    if detail.cell(located["NET-03121"][0], 5).value != "系列级参数":
        raise SystemExit("1800")
    if detail.cell(located["NET-03098"][0], 5).value != "待核":
        raise SystemExit("M1D")
    for standard_id in SKIPPED:
        if standard_id in located:
            raise SystemExit(standard_id)
    if detail.max_row != 2518 or pending_sheet.max_row != 208 or params_before != wb["参数明细"].max_row:
        raise SystemExit("行数变了")
    detail.auto_filter.ref = f"A1:P{detail.max_row}"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 49 条只改原行：新写入 0，仍未找到 49，待核 0。链接不再是检索页。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 0, 49, 0)


def main() -> None:
    db = SessionLocal()
    try:
        confirm_database(db)
    finally:
        db.close()
    update_excel()


if __name__ == "__main__":
    main()
