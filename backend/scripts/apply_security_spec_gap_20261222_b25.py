"""安全库第二十五批 50 条补采。窗口 SEC-01252 到 SEC-01301。"""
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
WANTED = [f"SEC-{n:05d}" for n in range(1252, 1302)]
WRITE_IDS = ["SEC-01282", "SEC-01294"]
NEW_SPEC_IDS = [47985, 47986]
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
IEI_C = "https://www.ieisystem.com/product/networking/20250.html"
FANGJI_B260 = "http://gzfangji.com/n-365/737.html"
WANJIA = "http://www.wanjia-sd.net/index.php?a=show&c=index&catid=16&id=84&m=content"
B280_PORTS = "6个1G以太网端口\n4个1G SFP端口\n4个10G SFP+端口"
C300_PORTS = "6个1G以太网端口\n4个1G SFP端口"
B280_FIELDS = [
    ("硬件规格", "固定端口", B280_PORTS),
    ("硬件规格", "扩展插槽", "1"),
    ("硬件规格", "尺寸（高x宽x深）", "8.8 x 43.5 x 50 cm"),
    ("硬件规格", "重量", "14 kg"),
]
C300_FIELDS = [
    ("硬件规格", "固定端口", C300_PORTS),
    ("硬件规格", "扩展插槽", "2"),
    ("硬件规格", "尺寸（高x宽x深）", "8.8 x 43.5 x 50 cm"),
    ("硬件规格", "重量", "13 kg"),
]
B280_BASIS = (
    "打开浪潮官网系列页 https://www.inspur.com/lcjtww/2619827/2619835/2619841/2025021409563815760/index.html 。"
    "技术规格表型号格把 TQ-2000- 和 B280 分成两行，合起来是 TQ-2000-B280。图题写出 TQ-2000-B280正俯。"
    "这一栏写出：固定端口 6个1G以太网端口 4个1G SFP端口 4个10G SFP+端口；扩展插槽 1；"
    "尺寸（高x宽x深） 8.8 x 43.5 x 50 cm；重量 14 kg。"
    "页面没有单独写出库内整串 2000-B280。少了 TQ- 前缀，型号格中间还有换行，属于写法偏差。系列表出现该型号即命中。"
    "按官网这一栏补规格。型号改成 TQ-2000-B280，原型号 2000-B280 追加到别名。处理方式记写法偏差改名。"
    "扩展板卡类型单元格 rowspan 跨了 B280、C300、D600、E800、E850，没有写明只适用于 B280，没有抄进这条。"
    "没有抄 B260-R、C300 或其他兄弟行。官网这一栏没有写 1U、电源，没有用三方页补进这条官网规格。"
    "经销商万佳页把 B280 固定端口写成 16个1G以太网端口，与官网 6个1G以太网端口对不上；三方不一致不能改已经命中的官方列。"
    "浪潮信息 B 系列页没有写出 B280。没有并进 2000-C300。没有复用库里未挂到设备行的旧规格 23892，也没有改它。"
)
C300_BASIS = (
    "打开浪潮官网系列页 https://www.inspur.com/lcjtww/2619827/2619835/2619841/2025021409563815760/index.html 。"
    "技术规格表型号格写出 TQ-2000-C300。这一栏写出：固定端口 6个1G以太网端口 4个1G SFP端口；扩展插槽 2；"
    "尺寸（高x宽x深） 8.8 x 43.5 x 50 cm；重量 13 kg。"
    "页面没有单独写出库内整串 2000-C300。少了 TQ- 前缀，属于写法偏差。系列表出现该型号即命中。"
    "按官网这一栏补规格。型号改成 TQ-2000-C300，原型号 2000-C300 追加到别名。处理方式记写法偏差改名。"
    "扩展板卡类型单元格从 B280 行 rowspan 跨到 E850，C300 自己这一行没有单独写出扩展板卡，没有抄进这条。"
    "没有抄 B280、D600 或其他兄弟行。官网这一栏没有写 1U、电源，没有用三方页补进这条官网规格。"
    "浪潮信息 C 系列页 https://www.ieisystem.com/product/networking/20250.html 也写出 TQ-2000-C300："
    "端口形态 6千兆电 4千兆光；扩展插槽 2；机箱尺寸mm 88 x 435 x 500；重量 13 kg。"
    "口数、插槽、尺寸和重量与浪潮官网这一栏对得上，尺寸只是厘米和毫米写法不同。该页多写的电源、环境温度没有补进这条浪潮官网规格。"
    "经销商万佳页把 C300 固定端口写成 16个1G以太网端口，与官网 6个1G以太网端口对不上；三方不一致不能改已经命中的官方列。"
    "没有并进 2000-B280。没有复用库里未挂到设备行的旧规格 23904，也没有改它。"
)
B260_BASIS = (
    "打开浪潮官网系列页 https://www.inspur.com/lcjtww/2619827/2619835/2619841/2025021409563815760/index.html 。"
    "技术规格表型号格没有单独写出 TQ-2000-B260，只写出 TQ-2000-B260-R。图题写出 TQ-2000-B260正俯，"
    "打开后的产品图机箱上没有印出 B260 或 B260-R 整串。不能确认 2000-B260 和 B260-R 是同一个产品。"
    "没有把 2000-B260 改成或并进 2000-B260-R，也没有把 B260-R 列抄到不带 -R 的 2000-B260。"
    "经销商方集页写出 TQ-2000-B260，万佳页写出 TQ-2000- B260；参数页不是官网，没有按三方页改名，也没有按三方写入。"
    "有相近页但不能确认是同一个产品，记待核。"
)
B260R_BASIS = (
    "打开浪潮官网系列页 https://www.inspur.com/lcjtww/2619827/2619835/2619841/2025021409563815760/index.html 。"
    "技术规格表型号格写出 TQ-2000-B260-R：固定端口 16个1G以太网端口 2个1G SFP端口 4个10G SFP+端口；"
    "扩展插槽 0；扩展板卡类型 -；尺寸 4.5 x 43.5 x 33 cm；重量 13 kg。"
    "又打开浪潮信息 B 系列页 https://www.ieisystem.com/product/networking/20243.html 。"
    "该页也写出 TQ-2000-B260-R：端口形态 16千兆电 2千兆光 4万兆光；扩展插槽 -；"
    "机箱尺寸mm 44.5 × 435 × 330；重量 10 kg。两份官网同一栏重量对不上，一份写 13 kg，一份写 10 kg。"
    "整条待核，没有只挑其中一份写入，也没有改名。没有把经销商页的 1U、单电源或双电源补进来。"
    "没有并进 2000-B260。没有复用库里未挂到设备行的旧规格 23869，也没有改它。"
)


def pending(standard_id, model, basis, url=INSPUR_TQ):
    return {
        "standard_id": standard_id, "brand": INSPUR, "model": model,
        "disposition": "待核", "new_model": model, "alias": None,
        "url": url, "pdf": None, "fields": [], "basis": basis,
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
        f"相近页只写出 {nearby}，没有该后缀整串。经销商页写出基型号或相近型号，没有写出 {model}。"
        f"英文官网首页没有写出该后缀整串。没有把 {nearby} 这一栏抄到该型号。"
        f"没有因为基型号已经能对上就改名或抄规格。没有并进 {not_merge}。"
    )


ROWS = [
    pending("SEC-01252", "2000-B200-S5JP", suffix_basis("2000-B200-S5JP", "TQ-2000-B200/B200-R", "2000-B200 或 2000-B260")),
    pending("SEC-01253", "2000-B200-S5ZS", suffix_basis("2000-B200-S5ZS", "TQ-2000-B200/B200-R", "2000-B200")),
    pending("SEC-01254", "2000-B200-X1BJ", suffix_basis("2000-B200-X1BJ", "TQ-2000-B200/B200-R", "2000-B200")),
    pending("SEC-01255", "2000-B200-X1BZ", suffix_basis("2000-B200-X1BZ", "TQ-2000-B200/B200-R", "2000-B200")),
    pending("SEC-01256", "2000-B200-X1JP", suffix_basis("2000-B200-X1JP", "TQ-2000-B200/B200-R", "2000-B200")),
    pending("SEC-01257", "2000-B200-X1ZS", suffix_basis("2000-B200-X1ZS", "TQ-2000-B200/B200-R", "2000-B200 或 2000-B260")),
    pending("SEC-01258", "2000-B260", B260_BASIS),
    pending("SEC-01259", "2000-B260-R", B260R_BASIS),
    pending("SEC-01260", "2000-B260-R-S3BJ", suffix_basis("2000-B260-R-S3BJ", "TQ-2000-B260-R", "2000-B260-S3BJ 或 2000-B260-R")),
    pending("SEC-01261", "2000-B260-R-S3JP", suffix_basis("2000-B260-R-S3JP", "TQ-2000-B260-R", "2000-B260-S3JP")),
    pending("SEC-01262", "2000-B260-R-S3ZS", suffix_basis("2000-B260-R-S3ZS", "TQ-2000-B260-R", "2000-B260-S3ZS")),
    pending("SEC-01263", "2000-B260-R-S5BJ", suffix_basis("2000-B260-R-S5BJ", "TQ-2000-B260-R", "2000-B260-R")),
    pending("SEC-01264", "2000-B260-R-S5BZ", suffix_basis("2000-B260-R-S5BZ", "TQ-2000-B260-R", "2000-B260-R")),
    pending("SEC-01265", "2000-B260-R-S5JP", suffix_basis("2000-B260-R-S5JP", "TQ-2000-B260-R", "2000-B260-R")),
    pending("SEC-01266", "2000-B260-R-S5ZS", suffix_basis("2000-B260-R-S5ZS", "TQ-2000-B260-R", "2000-B260-R")),
    pending("SEC-01267", "2000-B260-R-X1BJ", suffix_basis("2000-B260-R-X1BJ", "TQ-2000-B260-R", "2000-B260-R")),
    pending("SEC-01268", "2000-B260-R-X1BZ", suffix_basis("2000-B260-R-X1BZ", "TQ-2000-B260-R", "2000-B260-R")),
    pending("SEC-01269", "2000-B260-R-X1JP", suffix_basis("2000-B260-R-X1JP", "TQ-2000-B260-R", "2000-B260-R")),
    pending("SEC-01270", "2000-B260-R-X1ZS", suffix_basis("2000-B260-R-X1ZS", "TQ-2000-B260-R", "2000-B260-R")),
    pending("SEC-01271", "2000-B260-S3BJ", suffix_basis("2000-B260-S3BJ", "TQ-2000-B260-R", "2000-B260-R-S3BJ 或 2000-B260")),
    pending("SEC-01272", "2000-B260-S3JP", suffix_basis("2000-B260-S3JP", "TQ-2000-B260-R", "2000-B260-R-S3JP")),
    pending("SEC-01273", "2000-B260-S3ZS", suffix_basis("2000-B260-S3ZS", "TQ-2000-B260-R", "2000-B260-R-S3ZS")),
    pending("SEC-01274", "2000-B260-S5BJ", suffix_basis("2000-B260-S5BJ", "TQ-2000-B260-R", "2000-B260")),
    pending("SEC-01275", "2000-B260-S5BZ", suffix_basis("2000-B260-S5BZ", "TQ-2000-B260-R", "2000-B260")),
    pending("SEC-01276", "2000-B260-S5JP", suffix_basis("2000-B260-S5JP", "TQ-2000-B260-R", "2000-B260")),
    pending("SEC-01277", "2000-B260-S5ZS", suffix_basis("2000-B260-S5ZS", "TQ-2000-B260-R", "2000-B260")),
    pending("SEC-01278", "2000-B260-X1BJ", suffix_basis("2000-B260-X1BJ", "TQ-2000-B260-R", "2000-B260")),
    pending("SEC-01279", "2000-B260-X1BZ", suffix_basis("2000-B260-X1BZ", "TQ-2000-B260-R", "2000-B260")),
    pending("SEC-01280", "2000-B260-X1JP", suffix_basis("2000-B260-X1JP", "TQ-2000-B260-R", "2000-B260")),
    pending("SEC-01281", "2000-B260-X1ZS", suffix_basis("2000-B260-X1ZS", "TQ-2000-B260-R", "2000-B260 或 2000-B280")),
    renamed("SEC-01282", "2000-B280", "TQ-2000-B280", B280_FIELDS, B280_BASIS),
    pending("SEC-01283", "2000-B280-S3BJ", suffix_basis("2000-B280-S3BJ", "TQ-2000-B280", "2000-B280")),
    pending("SEC-01284", "2000-B280-S3JP", suffix_basis("2000-B280-S3JP", "TQ-2000-B280", "2000-B280")),
    pending("SEC-01285", "2000-B280-S3ZS", suffix_basis("2000-B280-S3ZS", "TQ-2000-B280", "2000-B280")),
    pending("SEC-01286", "2000-B280-S5BJ", suffix_basis("2000-B280-S5BJ", "TQ-2000-B280", "2000-B280")),
    pending("SEC-01287", "2000-B280-S5BZ", suffix_basis("2000-B280-S5BZ", "TQ-2000-B280", "2000-B280")),
    pending("SEC-01288", "2000-B280-S5JP", suffix_basis("2000-B280-S5JP", "TQ-2000-B280", "2000-B280")),
    pending("SEC-01289", "2000-B280-S5ZS", suffix_basis("2000-B280-S5ZS", "TQ-2000-B280", "2000-B280")),
    pending("SEC-01290", "2000-B280-X1BJ", suffix_basis("2000-B280-X1BJ", "TQ-2000-B280", "2000-B280")),
    pending("SEC-01291", "2000-B280-X1BZ", suffix_basis("2000-B280-X1BZ", "TQ-2000-B280", "2000-B280")),
    pending("SEC-01292", "2000-B280-X1JP", suffix_basis("2000-B280-X1JP", "TQ-2000-B280", "2000-B280")),
    pending("SEC-01293", "2000-B280-X1ZS", suffix_basis("2000-B280-X1ZS", "TQ-2000-B280", "2000-B280 或 2000-C300")),
    renamed("SEC-01294", "2000-C300", "TQ-2000-C300", C300_FIELDS, C300_BASIS),
    pending("SEC-01295", "2000-C300-S3BJ", suffix_basis("2000-C300-S3BJ", "TQ-2000-C300", "2000-C300")),
    pending("SEC-01296", "2000-C300-S3JP", suffix_basis("2000-C300-S3JP", "TQ-2000-C300", "2000-C300")),
    pending("SEC-01297", "2000-C300-S3ZS", suffix_basis("2000-C300-S3ZS", "TQ-2000-C300", "2000-C300")),
    pending("SEC-01298", "2000-C300-S5BJ", suffix_basis("2000-C300-S5BJ", "TQ-2000-C300", "2000-C300")),
    pending("SEC-01299", "2000-C300-S5BZ", suffix_basis("2000-C300-S5BZ", "TQ-2000-C300", "2000-C300")),
    pending("SEC-01300", "2000-C300-S5JP", suffix_basis("2000-C300-S5JP", "TQ-2000-C300", "2000-C300")),
    pending("SEC-01301", "2000-C300-S5ZS", suffix_basis("2000-C300-S5ZS", "TQ-2000-C300", "2000-C300")),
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
    if counts != {"待核": 48, "写法偏差改名": 2}:
        raise RuntimeError(counts)
    writes = [row["standard_id"] for row in ROWS if row["fields"]]
    if writes != WRITE_IDS:
        raise RuntimeError(writes)
    if ROWS[0]["model"] != "2000-B200-S5JP" or ROWS[-1]["model"] != "2000-C300-S5ZS":
        raise RuntimeError("models")
    b280 = next(row for row in ROWS if row["standard_id"] == "SEC-01282")
    c300 = next(row for row in ROWS if row["standard_id"] == "SEC-01294")
    if b280["new_model"] != "TQ-2000-B280" or c300["new_model"] != "TQ-2000-C300":
        raise RuntimeError("rename")
    if b280["fields"] == c300["fields"]:
        raise RuntimeError("copied B280 onto C300")
    if "16个1G" in "".join(value for _, _, value in b280["fields"] + c300["fields"]):
        raise RuntimeError("copied dealer ports")
    if any(name == "扩展板卡类型" for _, name, _ in b280["fields"] + c300["fields"]):
        raise RuntimeError("copied rowspan cards")
    b260 = next(row for row in ROWS if row["standard_id"] == "SEC-01258")
    b260r = next(row for row in ROWS if row["standard_id"] == "SEC-01259")
    if b260["fields"] or b260r["fields"] or b260["new_model"] != "2000-B260" or b260r["new_model"] != "2000-B260-R":
        raise RuntimeError("B260 wrote or renamed")
    s3 = next(row for row in ROWS if row["standard_id"] == "SEC-01271")
    rs3 = next(row for row in ROWS if row["standard_id"] == "SEC-01260")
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
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_security_spec_b25_{datetime.now():%Y%m%d_%H%M%S}.dump"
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
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47984:
        raise RuntimeError("spec id")
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47984, True):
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
    if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47981).one().model != "TQ-2000-A180":
        raise RuntimeError("47981")
    if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47982).one().model != "TQ-2000-A180-R":
        raise RuntimeError("47982")
    if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47983).one().model != "TQ-2000-B200":
        raise RuntimeError("47983")
    if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == 47984).one().model != "TQ-2000-B200-R":
        raise RuntimeError("47984")
    for spec_id, model in (
        (23796, "2000-A150"), (23797, "2000-A150-R"), (23820, "2000-A180"),
        (23821, "2000-A180-R"), (23844, "2000-B200"), (23845, "2000-B200-R"),
        (23868, "2000-B260"), (23869, "2000-B260-R"), (23892, "2000-B280"), (23904, "2000-C300"),
    ):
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
    if one(db, "SEC-01210").model != "TQ-2000-A180" or one(db, "SEC-01210").spec_product_id != 47981:
        raise RuntimeError("A180")
    if one(db, "SEC-01211").model != "TQ-2000-A180-R" or one(db, "SEC-01211").spec_product_id != 47982:
        raise RuntimeError("A180-R")
    if one(db, "SEC-01234").model != "TQ-2000-B200" or one(db, "SEC-01234").spec_product_id != 47983:
        raise RuntimeError("B200")
    if one(db, "SEC-01235").model != "TQ-2000-B200-R" or one(db, "SEC-01235").spec_product_id != 47984:
        raise RuntimeError("B200-R")
    if one(db, "SEC-01115").spec_product_id != 47978 or one(db, "SEC-01115").model != "UPM3010":
        raise RuntimeError("UPM3010")
    if one(db, "SEC-01144").spec_product_id != 47977:
        raise RuntimeError("M1360")
    if one(db, "SEC-01126").spec_product_id or one(db, "SEC-01126").model != "CNGate-USG-1000":
        raise RuntimeError("USG-1000")
    if db.query(SecurityDevice).filter(SecurityDevice.model.in_(
        ["TQ-2000-B260", "TQ-2000-B260-R", "TQ-2000-B280", "TQ-2000-C300"]
    )).first() is not None:
        raise RuntimeError("target model occupied")
    before_rack = {row.standard_id: row.rack_units for row in db.query(SecurityDevice).all()}
    before_price = {
        row.standard_id: (row.original_price, row.template_id)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.in_(WANTED)).all()
    }
    before_existing_specs = {
        row.id: (row.field_count, row.model, row.page_url)
        for row in db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id <= 47984).all()
    }
    before_prior = {
        row.standard_id: (row.model, row.spec_product_id, row.spec_match_method, row.alias)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.between("SEC-00686", "SEC-01251")).all()
    }
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer, item.spec_product_id))
        if item.rack_units is None or float(item.rack_units) != 1:
            raise RuntimeError((row["standard_id"], item.rack_units))
    dump_database()
    new_ids = []
    next_id = 47985
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        product = DeviceSpecProduct(
            id=next_id,
            batch="安全-20261222-25",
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
    db.execute(text("SELECT setval('device_spec_product_id_seq', 47986, true)"))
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
    if one(db, "SEC-01282").spec_product_id == one(db, "SEC-01294").spec_product_id:
        raise RuntimeError("shared B280 C300 spec")
    if one(db, "SEC-01258").model != "2000-B260" or one(db, "SEC-01259").model != "2000-B260-R":
        raise RuntimeError("B260 renamed")
    for spec_id, old in before_existing_specs.items():
        product = db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == spec_id).one()
        if (product.field_count, product.model, product.page_url) != old:
            raise RuntimeError(("existing spec", spec_id))
    after_prior = {
        row.standard_id: (row.model, row.spec_product_id, row.spec_match_method, row.alias)
        for row in db.query(SecurityDevice).filter(SecurityDevice.standard_id.between("SEC-00686", "SEC-01251")).all()
    }
    if after_prior != before_prior:
        raise RuntimeError("prior batches changed")
    for missing in (47895, 47918, 47919):
        if db.query(DeviceSpecProduct).filter(DeviceSpecProduct.id == missing).first() is not None:
            raise RuntimeError(("filled", missing))
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47986:
        raise RuntimeError("spec id after")
    if db.execute(text("SELECT last_value FROM device_spec_product_id_seq")).scalar() != 47986:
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
    if detail.cell(1201, 2).value != "SEC-01251" or detail.cell(1202, 2).value:
        raise RuntimeError("detail start")
    if summary.cell(272, 2).value != 1201:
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
    next_id = 47985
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
            _put(detail, 1202 + offset, col, value)
        if row["disposition"] == "待核":
            for col, value in enumerate(["安全", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending_ws, pending_row, col, value)
            pending_row += 1
        for section, name, value in row["fields"]:
            for col, item in enumerate(["安全", row["standard_id"], row["brand"], row["model"], row["disposition"], section, name, value], 1):
                _put(params, param_row, col, item)
            param_row += 1
    _put(summary, 273, 1, "第二十五批 50 条")
    _put(summary, 274, 1, "窗口 SEC-01252 到 SEC-01301。")
    _put(summary, 275, 1, "完全匹配")
    _put(summary, 275, 2, counts["完全匹配"])
    _put(summary, 276, 1, "系列级参数")
    _put(summary, 276, 2, counts["系列级参数"])
    _put(summary, 277, 1, "三方")
    _put(summary, 277, 2, counts["三方"])
    _put(summary, 278, 1, "仍未找到")
    _put(summary, 278, 2, counts["仍未找到"])
    _put(summary, 279, 1, "待核")
    _put(summary, 279, 2, counts["待核"])
    _put(summary, 280, 1, "并入别名")
    _put(summary, 280, 2, counts["并入别名"])
    _put(summary, 281, 1, "改名")
    _put(summary, 281, 2, counts["写法偏差改名"])
    _put(summary, 282, 1, "新规格号")
    _put(summary, 282, 2, "47985、47986")
    _put(summary, 283, 1, "明细结束行")
    _put(summary, 283, 2, 1251)
    if detail.cell(1251, 2).value != "SEC-01301" or detail.cell(1252, 2).value:
        raise RuntimeError("detail tail")
    if pending_ws.cell(pending_row - 1, 2).value != "SEC-01301":
        raise RuntimeError(("pending tail", pending_ws.cell(pending_row - 1, 2).value))
    if third_ws.cell(third_row - 1, 2).value != "SEC-01144":
        raise RuntimeError(("third tail", third_ws.cell(third_row - 1, 2).value))
    if new_spec_ids != NEW_SPEC_IDS:
        raise RuntimeError(new_spec_ids)
    if counts != {"完全匹配": 0, "系列级参数": 0, "三方": 0, "仍未找到": 0, "待核": 48, "并入别名": 0, "写法偏差改名": 2}:
        raise RuntimeError(counts)
    wb.save(EXCEL)
    print("excel", EXCEL, "detail_end", 1251, counts, "pending_end", pending_row - 1, "third_end", third_row - 1, "param_end", param_row - 1)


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
