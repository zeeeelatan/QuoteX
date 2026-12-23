"""安全库第二十四批 50 条补采。窗口 SEC-01202 到 SEC-01251。"""
from __future__ import annotations

import os
import subprocess
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import SessionLocal, engine
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct
from app.models.security_pricing import SecurityDevice

ROOT = Path(__file__).resolve().parents[2]
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_安全_20261222.xlsx"
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
NET_GUARD = {44720: 11, 44721: 11}
WANTED = [f"SEC-{n:05d}" for n in range(1202, 1252)]
WRITE_IDS = ["SEC-01210", "SEC-01211", "SEC-01234", "SEC-01235"]
NEW_SPEC_IDS = [47981, 47982, 47983, 47984]
KEEP_PDFS = [
    "Zyxel_qsg_security_2020.pdf",
    "Huawei_FireHunter6000_sandbox_20251013.pdf",
    "Huawei_NIP_quick_hw_260550.pdf",
    "Huawei_UMA1000_brochure.pdf",
    "Huawei_VSCAN_brochure.pdf",
    "Array_AG_cn_brochure.pdf",
    "Huawei_SVN5600_5800_hw_spec_cn.pdf",
    "Huawei_SVN5600_5800_hw_spec_en.pdf",
    "Colasoft_UPM_Userguide.pdf",
]
GF6000 = {
    "SEC-00954": 47970,
    "SEC-00959": 47971,
    "SEC-00960": 47972,
    "SEC-00968": 47973,
    "SEC-00969": 47974,
    "SEC-00973": 47975,
    "SEC-00981": 47976,
}
INSPUR = "浪潮/Inspur"
INSPUR_TQ = "https://www.inspur.com/lcjtww/2619827/2619835/2619841/2025021409563815760/index.html"
INSPUR_DOCS = "https://www.inspur.com/lcjtww/2619827/fwyzc/cppzwd/aqcp76/zcpdfwjscxz93/index.html"
INSPUR_EN = "https://en.inspur.com/"
IEI_B = "https://www.ieisystem.com/product/networking/20243.html"
FANGJI_A180 = "http://www.gzfangji.com/n-364/736.html"
WANJIA = "http://www.wanjia-sd.net/index.php?a=show&c=index&catid=16&id=84&m=content"
A180_PORTS = "6个1G以太网端口\n2个10G SFP+端口"
B200_CARDS = "\n".join([
    "8个1G以太网接口扩展板",
    "4个1G SFP接口扩展板",
    "8个1G SFP接口扩展板",
    "4个1G以太网加4个1G SFP接口扩展板",
    "2个10G SFP+接口扩展板",
    "4个10G SFP+接口扩展板",
    "2个40G QSFP+接口扩展板",
])
A180_FIELDS = [
    ("硬件规格", "固定端口", A180_PORTS),
    ("硬件规格", "扩展插槽", "0"),
    ("硬件规格", "扩展板卡类型", "-"),
    ("硬件规格", "尺寸（高x宽x深）", "4.5 x 43.5 x 45 cm"),
    ("硬件规格", "重量", "10 kg"),
]
B200_FIELDS = [
    ("硬件规格", "固定端口", A180_PORTS),
    ("硬件规格", "扩展插槽", "2"),
    ("选件", "扩展板卡类型", B200_CARDS),
    ("硬件规格", "尺寸（高x宽x深）", "4.5 x 43.5 x 45 cm"),
    ("硬件规格", "重量", "10 kg"),
]
A180_BASIS = (
    "打开浪潮官网系列页 https://www.inspur.com/lcjtww/2619827/2619835/2619841/2025021409563815760/index.html 。"
    "技术规格表设备型号单元格写出 TQ-2000-A180/A180-R。这一行写出：固定端口 6个1G以太网端口 2个10G SFP+端口；"
    "扩展插槽 0；扩展板卡类型 -；尺寸（高x宽x深） 4.5 x 43.5 x 45 cm；重量 10 kg。"
    "页面没有单独写出库内整串 2000-A180。少了 TQ- 前缀，属于写法偏差。系列表出现该型号即命中。"
    "合并列是官网自己把 A180 和 A180-R 写成同一栏硬件规格，不是两份官网对不上。"
    "按官网这一栏补规格。型号改成 TQ-2000-A180，原型号 2000-A180 追加到别名。处理方式记写法偏差改名。"
    "只抄上面这些官网字段。没有抄 A150 列，也没有抄 B200 列。"
    "官网这一栏没有写 1U、电源、存储介质，没有把经销商页的 1U、单电源、存储补进这条官网规格。"
    "没有并进 2000-A180-R。安装手册打开后是快速安装指南，没有写出 A180 硬件列，没有用它改这条的官网字段。"
    "没有复用库里未挂到设备行的旧规格 23820，也没有改它。"
)
A180R_BASIS = (
    "同一官网系列页同一单元格写出 TQ-2000-A180/A180-R，硬件栏与 A180 相同。"
    "页面没有单独写出库内整串 2000-A180-R，也没有写出 TQ-2000-A180-R 整串。"
    "A180-R 是这一格斜杠后的型号，对应库内 2000-A180-R。少了 TQ- 前缀，属于写法偏差。"
    "没有因为官网没有单独拆成两列就记待核，也没有把两条并成一条。"
    "按同一栏补规格。型号改成 TQ-2000-A180-R，原型号 2000-A180-R 追加到别名。"
    "依据里写明官网单元格写法是 TQ-2000-A180/A180-R。处理方式记写法偏差改名。"
    "字段与 A180 相同，但是两条各自新建规格，没有共用一个规格号。"
    "没有把经销商页的 1U、单电源补进来。没有抄 A150、B200 或其他兄弟行。"
    "没有复用库里未挂到设备行的旧规格 23821，也没有改它。"
)
B200_BASIS = (
    "打开浪潮官网系列页 https://www.inspur.com/lcjtww/2619827/2619835/2619841/2025021409563815760/index.html 。"
    "技术规格表设备型号单元格写出 TQ-2000-B200/B200-R。这一行写出：固定端口 6个1G以太网端口 2个10G SFP+端口；"
    "扩展插槽 2；扩展板卡类型 8个1G以太网接口扩展板、4个1G SFP接口扩展板、8个1G SFP接口扩展板、"
    "4个1G以太网加4个1G SFP接口扩展板、2个10G SFP+接口扩展板、4个10G SFP+接口扩展板、2个40G QSFP+接口扩展板；"
    "尺寸（高x宽x深） 4.5 x 43.5 x 45 cm；重量 10 kg。"
    "页面没有单独写出库内整串 2000-B200。少了 TQ- 前缀，属于写法偏差。系列表出现该型号即命中。"
    "合并列是官网自己把 B200 和 B200-R 写成同一栏硬件规格，不是两份官网对不上。"
    "按官网这一栏补规格。型号改成 TQ-2000-B200，原型号 2000-B200 追加到别名。处理方式记写法偏差改名。"
    "只抄上面这些官网字段，扩展板卡按选件抄，没有写成这台的固定接口。"
    "没有抄 A150 列，也没有把 A180 列抄到 B200。"
    "官网这一栏没有写 1U、电源，没有用三方页补进这条官网规格。"
    "浪潮信息现站 TQ-2000-B 系列页写出 B260-R、B270-R、B290-R，没有写出 B200，没有用那一页改这条官网字段。"
    "没有并进 2000-B200-R。没有复用库里未挂到设备行的旧规格 23844，也没有改它。"
)
B200R_BASIS = (
    "同一官网系列页同一单元格写出 TQ-2000-B200/B200-R，硬件栏与 B200 相同。"
    "页面没有单独写出库内整串 2000-B200-R，也没有写出 TQ-2000-B200-R 整串。"
    "B200-R 是这一格斜杠后的型号，对应库内 2000-B200-R。少了 TQ- 前缀，属于写法偏差。"
    "没有因为官网没有单独拆成两列就记待核，也没有把两条并成一条。"
    "按同一栏补规格。型号改成 TQ-2000-B200-R，原型号 2000-B200-R 追加到别名。"
    "依据里写明官网单元格写法是 TQ-2000-B200/B200-R。处理方式记写法偏差改名。"
    "字段与 B200 相同，但是两条各自新建规格，没有共用一个规格号。"
    "没有把经销商页的 1U、电源补进来。没有抄 A180、B260 或其他兄弟行。"
    "没有复用库里未挂到设备行的旧规格 23845，也没有改它。"
)


def pending(standard_id, model, basis):
    return {
        "standard_id": standard_id, "brand": INSPUR, "model": model,
        "disposition": "待核", "new_model": model, "alias": None,
        "url": INSPUR_TQ, "pdf": None, "fields": [], "basis": basis,
        "confidence": None, "source_type": None, "source_name": None,
    }


def renamed(standard_id, model, new_model, fields, basis):
    return {
        "standard_id": standard_id, "brand": INSPUR, "model": model,
        "disposition": "写法偏差改名", "new_model": new_model, "alias": model,
        "url": INSPUR_TQ, "pdf": None, "fields": fields, "basis": basis,
        "confidence": "高", "source_type": "官网", "source_name": "浪潮官网",
    }


def suffix_basis(model: str, nearby: str, not_merge: str) -> str:
    return (
        f"打开后的浪潮官网系列页、资料页、安装手册、配置手册、版本说明书和升级手册没有写出 {model}。"
        f"相近页只写出 {nearby}，没有该后缀整串。经销商页写出基型号，没有写出 {model}。"
        f"英文官网首页没有写出该后缀整串。没有把 {nearby} 这一栏抄到该型号。"
        f"没有因为基型号已经能对上就改名或抄规格。没有并进 {not_merge}。"
    )


ROWS = [
    pending("SEC-01202", "2000-A150-S5BJ", suffix_basis("2000-A150-S5BJ", "TQ-2000-A150/A150-R", "2000-A150 或 2000-A180")),
    pending("SEC-01203", "2000-A150-S5BZ", suffix_basis("2000-A150-S5BZ", "TQ-2000-A150/A150-R", "2000-A150")),
    pending("SEC-01204", "2000-A150-S5JP", suffix_basis("2000-A150-S5JP", "TQ-2000-A150/A150-R", "2000-A150")),
    pending("SEC-01205", "2000-A150-S5ZS", suffix_basis("2000-A150-S5ZS", "TQ-2000-A150/A150-R", "2000-A150")),
    pending("SEC-01206", "2000-A150-X1BJ", suffix_basis("2000-A150-X1BJ", "TQ-2000-A150/A150-R", "2000-A150")),
    pending("SEC-01207", "2000-A150-X1BZ", suffix_basis("2000-A150-X1BZ", "TQ-2000-A150/A150-R", "2000-A150")),
    pending("SEC-01208", "2000-A150-X1JP", suffix_basis("2000-A150-X1JP", "TQ-2000-A150/A150-R", "2000-A150")),
    pending("SEC-01209", "2000-A150-X1ZS", suffix_basis("2000-A150-X1ZS", "TQ-2000-A150/A150-R", "2000-A150")),
    renamed("SEC-01210", "2000-A180", "TQ-2000-A180", A180_FIELDS, A180_BASIS),
    renamed("SEC-01211", "2000-A180-R", "TQ-2000-A180-R", A180_FIELDS, A180R_BASIS),
    pending("SEC-01212", "2000-A180-R-S3BJ", suffix_basis("2000-A180-R-S3BJ", "TQ-2000-A180/A180-R", "2000-A180-S3BJ 或 2000-A180-R")),
    pending("SEC-01213", "2000-A180-R-S3JP", suffix_basis("2000-A180-R-S3JP", "TQ-2000-A180/A180-R", "2000-A180-S3JP")),
    pending("SEC-01214", "2000-A180-R-S3ZS", suffix_basis("2000-A180-R-S3ZS", "TQ-2000-A180/A180-R", "2000-A180-S3ZS")),
    pending("SEC-01215", "2000-A180-R-S5BJ", suffix_basis("2000-A180-R-S5BJ", "TQ-2000-A180/A180-R", "2000-A180-R")),
    pending("SEC-01216", "2000-A180-R-S5BZ", suffix_basis("2000-A180-R-S5BZ", "TQ-2000-A180/A180-R", "2000-A180-R")),
    pending("SEC-01217", "2000-A180-R-S5JP", suffix_basis("2000-A180-R-S5JP", "TQ-2000-A180/A180-R", "2000-A180-R")),
    pending("SEC-01218", "2000-A180-R-S5ZS", suffix_basis("2000-A180-R-S5ZS", "TQ-2000-A180/A180-R", "2000-A180-R")),
    pending("SEC-01219", "2000-A180-R-X1BJ", suffix_basis("2000-A180-R-X1BJ", "TQ-2000-A180/A180-R", "2000-A180-R")),
    pending("SEC-01220", "2000-A180-R-X1BZ", suffix_basis("2000-A180-R-X1BZ", "TQ-2000-A180/A180-R", "2000-A180-R")),
    pending("SEC-01221", "2000-A180-R-X1JP", suffix_basis("2000-A180-R-X1JP", "TQ-2000-A180/A180-R", "2000-A180-R")),
    pending("SEC-01222", "2000-A180-R-X1ZS", suffix_basis("2000-A180-R-X1ZS", "TQ-2000-A180/A180-R", "2000-A180-R")),
    pending("SEC-01223", "2000-A180-S3BJ", suffix_basis("2000-A180-S3BJ", "TQ-2000-A180/A180-R", "2000-A180-R-S3BJ 或 2000-A180")),
    pending("SEC-01224", "2000-A180-S3JP", suffix_basis("2000-A180-S3JP", "TQ-2000-A180/A180-R", "2000-A180-R-S3JP")),
    pending("SEC-01225", "2000-A180-S3ZS", suffix_basis("2000-A180-S3ZS", "TQ-2000-A180/A180-R", "2000-A180-R-S3ZS")),
    pending("SEC-01226", "2000-A180-S5BJ", suffix_basis("2000-A180-S5BJ", "TQ-2000-A180/A180-R", "2000-A180")),
    pending("SEC-01227", "2000-A180-S5BZ", suffix_basis("2000-A180-S5BZ", "TQ-2000-A180/A180-R", "2000-A180")),
    pending("SEC-01228", "2000-A180-S5JP", suffix_basis("2000-A180-S5JP", "TQ-2000-A180/A180-R", "2000-A180")),
    pending("SEC-01229", "2000-A180-S5ZS", suffix_basis("2000-A180-S5ZS", "TQ-2000-A180/A180-R", "2000-A180")),
    pending("SEC-01230", "2000-A180-X1BJ", suffix_basis("2000-A180-X1BJ", "TQ-2000-A180/A180-R", "2000-A180")),
    pending("SEC-01231", "2000-A180-X1BZ", suffix_basis("2000-A180-X1BZ", "TQ-2000-A180/A180-R", "2000-A180")),
    pending("SEC-01232", "2000-A180-X1JP", suffix_basis("2000-A180-X1JP", "TQ-2000-A180/A180-R", "2000-A180")),
    pending("SEC-01233", "2000-A180-X1ZS", suffix_basis("2000-A180-X1ZS", "TQ-2000-A180/A180-R", "2000-A180 或 2000-B200")),
    renamed("SEC-01234", "2000-B200", "TQ-2000-B200", B200_FIELDS, B200_BASIS),
    renamed("SEC-01235", "2000-B200-R", "TQ-2000-B200-R", B200_FIELDS, B200R_BASIS),
    pending("SEC-01236", "2000-B200-R-S3BJ", suffix_basis("2000-B200-R-S3BJ", "TQ-2000-B200/B200-R", "2000-B200-S3BJ 或 2000-B200-R")),
    pending("SEC-01237", "2000-B200-R-S3JP", suffix_basis("2000-B200-R-S3JP", "TQ-2000-B200/B200-R", "2000-B200-S3JP")),
    pending("SEC-01238", "2000-B200-R-S3ZS", suffix_basis("2000-B200-R-S3ZS", "TQ-2000-B200/B200-R", "2000-B200-S3ZS")),
    pending("SEC-01239", "2000-B200-R-S5BJ", suffix_basis("2000-B200-R-S5BJ", "TQ-2000-B200/B200-R", "2000-B200-R")),
    pending("SEC-01240", "2000-B200-R-S5BZ", suffix_basis("2000-B200-R-S5BZ", "TQ-2000-B200/B200-R", "2000-B200-R")),
    pending("SEC-01241", "2000-B200-R-S5JP", suffix_basis("2000-B200-R-S5JP", "TQ-2000-B200/B200-R", "2000-B200-R")),
    pending("SEC-01242", "2000-B200-R-S5ZS", suffix_basis("2000-B200-R-S5ZS", "TQ-2000-B200/B200-R", "2000-B200-R")),
    pending("SEC-01243", "2000-B200-R-X1BJ", suffix_basis("2000-B200-R-X1BJ", "TQ-2000-B200/B200-R", "2000-B200-R")),
    pending("SEC-01244", "2000-B200-R-X1BZ", suffix_basis("2000-B200-R-X1BZ", "TQ-2000-B200/B200-R", "2000-B200-R")),
    pending("SEC-01245", "2000-B200-R-X1JP", suffix_basis("2000-B200-R-X1JP", "TQ-2000-B200/B200-R", "2000-B200-R")),
    pending("SEC-01246", "2000-B200-R-X1ZS", suffix_basis("2000-B200-R-X1ZS", "TQ-2000-B200/B200-R", "2000-B200-R")),
    pending("SEC-01247", "2000-B200-S3BJ", suffix_basis("2000-B200-S3BJ", "TQ-2000-B200/B200-R", "2000-B200-R-S3BJ 或 2000-B200")),
    pending("SEC-01248", "2000-B200-S3JP", suffix_basis("2000-B200-S3JP", "TQ-2000-B200/B200-R", "2000-B200-R-S3JP")),
    pending("SEC-01249", "2000-B200-S3ZS", suffix_basis("2000-B200-S3ZS", "TQ-2000-B200/B200-R", "2000-B200-R-S3ZS")),
    pending("SEC-01250", "2000-B200-S5BJ", suffix_basis("2000-B200-S5BJ", "TQ-2000-B200/B200-R", "2000-B200")),
    pending("SEC-01251", "2000-B200-S5BZ", suffix_basis("2000-B200-S5BZ", "TQ-2000-B200/B200-R", "2000-B200")),
]


def check_lists() -> None:
    if len(ROWS) != 50:
        raise RuntimeError(len(ROWS))
    ids = [row["standard_id"] for row in ROWS]
    if ids != WANTED:
        raise RuntimeError(ids)
    counts = {}
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    if counts != {"待核": 46, "写法偏差改名": 4}:
        raise RuntimeError(counts)
    writes = [row["standard_id"] for row in ROWS if row["fields"]]
    if writes != WRITE_IDS:
        raise RuntimeError(writes)
    if ROWS[0]["model"] != "2000-A150-S5BJ" or ROWS[-1]["model"] != "2000-B200-S5BZ":
        raise RuntimeError("models")
    a180 = next(row for row in ROWS if row["standard_id"] == "SEC-01210")
    a180r = next(row for row in ROWS if row["standard_id"] == "SEC-01211")
    b200 = next(row for row in ROWS if row["standard_id"] == "SEC-01234")
    b200r = next(row for row in ROWS if row["standard_id"] == "SEC-01235")
    if a180["new_model"] != "TQ-2000-A180" or a180r["new_model"] != "TQ-2000-A180-R":
        raise RuntimeError("A180 rename")
    if b200["new_model"] != "TQ-2000-B200" or b200r["new_model"] != "TQ-2000-B200-R":
        raise RuntimeError("B200 rename")
    if a180["fields"] != a180r["fields"] or b200["fields"] != b200r["fields"]:
        raise RuntimeError("shared fields object is fine, ids must differ")
    if a180["fields"] == b200["fields"]:
        raise RuntimeError("copied A180 onto B200")
    if "A150" in "".join(value for _, _, value in a180["fields"]):
        raise RuntimeError("copied A150")
    s3 = next(row for row in ROWS if row["standard_id"] == "SEC-01223")
    rs3 = next(row for row in ROWS if row["standard_id"] == "SEC-01212")
    if s3["model"] == rs3["model"] or s3["fields"] or rs3["fields"]:
        raise RuntimeError("suffix merged or wrote")
    for row in ROWS:
        if row["disposition"] == "待核" and (row["new_model"] != row["model"] or row["alias"] or row["fields"]):
            raise RuntimeError(("pending changed", row["standard_id"]))


def check_pdfs() -> None:
    main_dir = Path("/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/pdfs")
    for name in KEEP_PDFS:
        path = main_dir / name
        if not path.is_file() or path.read_bytes()[:5] != b"%PDF-":
            raise RuntimeError(("keep pdf", name))


def dump_database() -> Path:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_security_spec_b24_{datetime.now():%Y%m%d_%H%M%S}.dump"
    dest.parent.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    if engine.url.password:
        env["PGPASSWORD"] = engine.url.password
    subprocess.run(
        ["pg_dump", "-Fc", "-h", engine.url.host or "localhost", "-p", str(engine.url.port or 5432),
         "-U", engine.url.username or "device_inventory_user",
         "-d", engine.url.database or "device_inventory_ai_quote_test", "-f", str(dest)],
        check=True, env=env,
    )
    print("backup", dest)
    return dest


def one(db: Session, standard_id: str) -> SecurityDevice:
    return db.query(SecurityDevice).filter(SecurityDevice.standard_id == standard_id).one()


def apply(db: Session) -> list[int]:
    check_lists()
    check_pdfs()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47980:
        raise RuntimeError("spec id")
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47980, True):
        raise RuntimeError("sequence")
    for missing in (47895, 47918, 47919):
        if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == missing).first() is not None:
            raise RuntimeError(missing)
    if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47977).one().model != "BDFW-M1360":
        raise RuntimeError("47977")
    if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47978).one().model != "UPM3010":
        raise RuntimeError("47978")
    if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47979).one().model != "TQ-2000-A150":
        raise RuntimeError("47979")
    if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47980).one().model != "TQ-2000-A150-R":
        raise RuntimeError("47980")
    for spec_id, model in ((23796, "2000-A150"), (23797, "2000-A150-R"), (23820, "2000-A180"),
                           (23821, "2000-A180-R"), (23844, "2000-B200"), (23845, "2000-B200-R")):
        old = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if old.model != model:
            raise RuntimeError(("old spec", spec_id, old.model))
        if db.query(SecurityDevice).filter(SecurityDevice.spec_product_id == spec_id).first() is not None:
            raise RuntimeError(("old spec attached", spec_id))
    for spec_id, field_count in NET_GUARD.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if product.field_count != field_count:
            raise RuntimeError((spec_id, product.field_count))
    for standard_id, spec_id in GF6000.items():
        if one(db, standard_id).spec_product_id != spec_id:
            raise RuntimeError((standard_id, spec_id))
    if one(db, "SEC-01186").model != "TQ-2000-A150" or one(db, "SEC-01186").spec_product_id != 47979:
        raise RuntimeError("A150 correction")
    if one(db, "SEC-01187").model != "TQ-2000-A150-R" or one(db, "SEC-01187").spec_product_id != 47980:
        raise RuntimeError("A150-R correction")
    if one(db, "SEC-01115").spec_product_id != 47978 or one(db, "SEC-01115").model != "UPM3010":
        raise RuntimeError("UPM3010")
    if one(db, "SEC-01144").spec_product_id != 47977:
        raise RuntimeError("M1360")
    if one(db, "SEC-01126").spec_product_id or one(db, "SEC-01126").model != "CNGate-USG-1000":
        raise RuntimeError("USG-1000")
    if db.query(SecurityDevice).filter(SecurityDevice.model.in_(
        ["TQ-2000-A180", "TQ-2000-A180-R", "TQ-2000-B200", "TQ-2000-B200-R"]
    )).first() is not None:
        raise RuntimeError("target model occupied")
    before_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    before_price = {
        row.standard_id: (row.original_price, row.template_id)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.in_(WANTED)).all()
    }
    before_existing_specs = {
        row.id: (row.field_count, row.model, row.page_url)
        for row in db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id <= 47980).all()
    }
    before_prior = {
        row.standard_id: (row.model, row.spec_product_id, row.spec_match_method, row.alias)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.between("SEC-00686", "SEC-01201")).all()
    }
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer, item.spec_product_id))
        if item.rack_units is None or float(item.rack_units) != 1:
            raise RuntimeError((row["standard_id"], item.rack_units))
    dump_database()
    new_ids = []
    next_id = 47981
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        product = DeviceSpecProduct(
            id=next_id,
            batch="安全-20261222-24",
            source="官网",
            manufacturer=item.manufacturer,
            series=item.series,
            model=row["new_model"],
            device_category="安全",
            collection_result="已提取",
            site=row["source_name"],
            page_url=row["url"],
            collect_date="2026-12-23",
            channel_type="官网",
            channel_note=None,
            pdf_filename=row["pdf"],
            field_count=len(row["fields"]),
            remark=row["disposition"],
        )
        db.add(product)
        db.flush()
        for index, (section, name, value) in enumerate(row["fields"], 1):
            db.add(DeviceSpecField(
                product_id=product.id, section=section, field_name=name, field_value=value, sort_order=index,
            ))
        item.spec_product_id = product.id
        item.spec_match_method = row["disposition"]
        item.source_url = row["url"]
        item.evidence_file = row["pdf"]
        item.model = row["new_model"]
        item.alias = row["alias"] if not item.alias else f"{item.alias};{row['alias']}"
        new_ids.append(product.id)
        next_id += 1
    db.flush()
    if new_ids != NEW_SPEC_IDS:
        raise RuntimeError(new_ids)
    db.execute(text("SELECT setval('device_spec_product_id_seq', 47984, true)"))
    after_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    if after_rack != before_rack:
        raise RuntimeError("rack changed")
    for standard_id, old in before_price.items():
        item = one(db, standard_id)
        if (item.original_price, item.template_id) != old:
            raise RuntimeError(("price", standard_id))
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["new_model"]:
            raise RuntimeError(("model", row["standard_id"], item.model, row["new_model"]))
        if item.manufacturer != row["brand"]:
            raise RuntimeError(("brand", row["standard_id"]))
        if row["fields"]:
            if item.spec_product_id is None or item.alias != row["alias"] or item.spec_match_method != "写法偏差改名":
                raise RuntimeError(("missing spec", row["standard_id"]))
        elif item.spec_product_id or item.alias:
            raise RuntimeError(("unexpected spec", row["standard_id"], item.spec_product_id, item.alias))
    if one(db, "SEC-01210").spec_product_id == one(db, "SEC-01211").spec_product_id:
        raise RuntimeError("shared A180 spec")
    if one(db, "SEC-01234").spec_product_id == one(db, "SEC-01235").spec_product_id:
        raise RuntimeError("shared B200 spec")
    for spec_id, old in before_existing_specs.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if (product.field_count, product.model, product.page_url) != old:
            raise RuntimeError(("existing spec", spec_id))
    after_prior = {
        row.standard_id: (row.model, row.spec_product_id, row.spec_match_method, row.alias)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.between("SEC-00686", "SEC-01201")).all()
    }
    if after_prior != before_prior:
        raise RuntimeError("prior batches changed")
    for missing in (47895, 47918, 47919):
        if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == missing).first() is not None:
            raise RuntimeError(("filled", missing))
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47984:
        raise RuntimeError("spec id after")
    if db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar() != 47984:
        raise RuntimeError("sequence after")
    db.commit()
    return new_ids


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def write_excel() -> None:
    check_lists()
    wb = load_workbook(EXCEL)
    detail, params, pending_ws, third_ws, summary = (
        wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"], wb["汇总"],
    )
    if detail.cell(1151, 2).value != "SEC-01201" or detail.cell(1152, 2).value:
        raise RuntimeError("detail start")
    if summary.cell(261, 2).value != 1151:
        raise RuntimeError("summary start")
    counts = {key: 0 for key in ("完全匹配", "系列级参数", "三方", "仍未找到", "待核", "并入别名", "写法偏差改名")}

    def next_row(ws):
        row = ws.max_row
        while row > 1 and not ws.cell(row, 2).value:
            row -= 1
        return row + 1

    pending_row = next_row(pending_ws)
    param_row = next_row(params)
    third_row = next_row(third_ws)
    new_spec_ids = []
    next_id = 47981
    for offset, row in enumerate(ROWS):
        counts[row["disposition"]] += 1
        written = len(row["fields"])
        summary_text = None
        if written:
            summary_text = "；".join(f"{name} {value.replace(chr(10), ' ')}" for _, name, value in row["fields"][:4])
            new_spec_ids.append(next_id)
            next_id += 1
        values = [
            "安全", row["standard_id"], row["brand"], row["model"], row["disposition"], row["new_model"], row["alias"],
            row["url"], row["pdf"], written, summary_text, row["basis"],
            row["confidence"], row["source_type"], row["source_name"],
            None if written else row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, 1152 + offset, col, value)
        if row["disposition"] == "待核":
            for col, value in enumerate(["安全", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending_ws, pending_row, col, value)
            pending_row += 1
        for section, name, value in row["fields"]:
            for col, item in enumerate(["安全", row["standard_id"], row["brand"], row["model"], row["disposition"], section, name, value], 1):
                _put(params, param_row, col, item)
            param_row += 1
    _put(summary, 262, 1, "第二十四批 50 条")
    _put(summary, 263, 1, "窗口 SEC-01202 到 SEC-01251。")
    _put(summary, 264, 1, "完全匹配")
    _put(summary, 264, 2, counts["完全匹配"])
    _put(summary, 265, 1, "系列级参数")
    _put(summary, 265, 2, counts["系列级参数"])
    _put(summary, 266, 1, "三方")
    _put(summary, 266, 2, counts["三方"])
    _put(summary, 267, 1, "仍未找到")
    _put(summary, 267, 2, counts["仍未找到"])
    _put(summary, 268, 1, "待核")
    _put(summary, 268, 2, counts["待核"])
    _put(summary, 269, 1, "并入别名")
    _put(summary, 269, 2, counts["并入别名"])
    _put(summary, 270, 1, "改名")
    _put(summary, 270, 2, counts["写法偏差改名"])
    _put(summary, 271, 1, "新规格号")
    _put(summary, 271, 2, "47981、47982、47983、47984")
    _put(summary, 272, 1, "明细结束行")
    _put(summary, 272, 2, 1201)
    if detail.cell(1201, 2).value != "SEC-01251" or detail.cell(1202, 2).value:
        raise RuntimeError("detail tail")
    if pending_ws.cell(pending_row - 1, 2).value != "SEC-01251":
        raise RuntimeError(("pending tail", pending_ws.cell(pending_row - 1, 2).value))
    if third_ws.cell(third_row - 1, 2).value != "SEC-01144":
        raise RuntimeError(("third tail", third_ws.cell(third_row - 1, 2).value))
    if new_spec_ids != NEW_SPEC_IDS:
        raise RuntimeError(new_spec_ids)
    if counts != {"完全匹配": 0, "系列级参数": 0, "三方": 0, "仍未找到": 0, "待核": 46, "并入别名": 0, "写法偏差改名": 4}:
        raise RuntimeError(counts)
    wb.save(EXCEL)
    print("excel", EXCEL, "detail_end", 1201, counts, "pending_end", pending_row - 1, "third_end", third_row - 1, "param_end", param_row - 1)


def main() -> None:
    check_lists()
    db = SessionLocal()
    try:
        new_ids = apply(db)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    write_excel()
    print("specs", new_ids)


if __name__ == "__main__":
    main()
