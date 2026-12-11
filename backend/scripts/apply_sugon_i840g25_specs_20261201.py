"""按曙光天阔 I840-G25 用户手册 V1.1 第 1.3.1 节完善规格。默认预览回滚，--apply 提交。

只使用 1.3.1 的技术规格表。96 根内存和 24 个盘位已与库内一致，不改计价字段。
"""
import sys, json, argparse
from pathlib import Path
from datetime import datetime
import pdfplumber
sys.path.insert(0, str(Path(__file__).parent))
from rebuild_oracle_configs_20261129 import dump, context
from app.database import SessionLocal
from app.models import server_pricing as m
from app.models.device_spec import DeviceSpecProduct, DeviceSpecField

ROOT = Path(__file__).resolve().parents[2]
PDF = ROOT / "data/device_specs/pdfs/主机-曙光/sugon-i840-g25-user-manual-v1.1.pdf"
PDF_NAME = "主机-曙光/sugon-i840-g25-user-manual-v1.1.pdf"
SECTION = "用户手册 V1.1 第1.3.1节"
METHOD = "原厂手册/型号精确匹配"
STATUS = "原厂用户手册已映射"
BASIS = "本页E7v2至v4未改HSW"
NOTE = "曙光天阔 I840-G25 用户手册 V1.1 第 1.3.1 节。未纳入 1.3.2 环境参数。未改计价字段。"
FIELDS = [
    ("处理器", "最大支持 4 颗 Intel Xeon E7-4800 V2/V3/V4，以及 E7-8800 V2/V3/V4。手册把 8800 的 V4 印成 V3/.V4。库内 4 路和代际 HSW 未改。此前规格中的“不能支持 E7-4800”和“60 核”不在本节，未再保留。"),
    ("内存", "DDR3 或 DDR4 ECC Registered。8 个内存板，最大 96 根。最大 6TB：DDR3-1600/1333/1066/800，DDR4-2133/2400，ECC RDIMM 或 LDIMM。手册写的是 LDIMM。库内 96 槽未改。"),
    ("显示与存储", "集成 AST2400 图形控制器。硬盘控制器可选 SAS 或 SAS RAID 卡。硬盘为 24 个 2.5 寸 SATA/SAS/SSD。库内盘位 24 未改。"),
    ("网络与扩展", "双口万兆 Base-T 网卡。扩展槽共 11 个 PCI-E：4 个 PCI-E 3.0 x16，7 个 PCI-E 3.0 x8。"),
    ("外部接口", "1 个 VGA，2 个 USB 2.0，2 个万兆网口（Base-T），1 个 COM 口，1 个百兆管理网口。"),
    ("机箱与电源", "4U 机架式机箱。尺寸 795.08mm 长 × 437.14mm 宽 × 178.0mm 高。满配整机重量 50kg，不含包装。最多 4 个电源模块，每个 920W。按负载可做 N+N 或 N+1。白金电源，转换效率 94%。"),
    ("散热", "标配 4 颗 90mm 系统风扇。支持 E7-8800 系列 CPU 或 GPU 时，需要另配 3 颗 80mm 散热风扇。两种数量不合并。"),
    ("系统", "Windows Server 2012 R2 64bit，Windows Server 2008 R2 SP1 64bit，Red Hat Enterprise Linux 6.5 64bit，SuSE Linux Enterprise Server 11 SP3 64bit，以及手册所写 VMvware ESXI 5.5 64bit 等。手册说明兼容性与配置有关，需咨询曙光销售或客户服务。"),
]
KEEP = ("memory_slots", "max_drives", "cpu_tdp", "cpu_sockets", "template_id", "original_price",
        "generation", "machine_class", "tier", "rack_units", "node_slots")


def run(apply=False):
    assert PDF.is_file()
    with pdfplumber.open(PDF) as pdf:
        prev = pdf.pages[23].extract_text() or ""
        body = pdf.pages[24].extract_text() or ""
        nxt = pdf.pages[25].extract_text() or ""
    assert "1.3.1" in prev and "1.3.2" in body
    for needle in (
        "I840-G25服务器", "最大支持4颗", "8800V2/V3/.V4", "8个内存板，最大支持96根内存",
        "LDIMM", "AST2400", "24 2.5 SATA/SAS/SSD", "4个PCI-E3.0 x16", "7个PCI-E3.0 x8",
        "4U机架式机箱", "920W", "标配4颗90mm系统风扇", "VMvware ESXI 5.5",
    ):
        assert needle in body, needle
    assert "工作温度" not in body.split("1.3.2", 1)[0]
    assert len(BASIS) <= 32 and len(NOTE) <= 255 and len(METHOD) <= 32 and len(STATUS) <= 64
    audit = {"status": "preview", "pdf": PDF_NAME}
    with SessionLocal() as db:
        d = db.query(m.ServerDevice).filter_by(standard_id="SUGO-H0075").with_for_update().one()
        assert d.model == "I840-G25" and d.spec_product_id == 1539
        assert db.query(m.ServerDevice).filter(m.ServerDevice.model == "I840r-G25").count() == 0
        assert "I840r-G25" in (d.alias or "")
        before = context(db).compute_device(d)["corrected_price"]
        kept = {k: getattr(d, k) for k in KEEP}
        others = {x.id: dump(x) for x in db.query(m.ServerDevice).filter(m.ServerDevice.id != d.id)}
        sp = db.get(DeviceSpecProduct, 1539)
        assert sp.model == "I840-G25"
        db.query(DeviceSpecField).filter_by(product_id=sp.id).delete(synchronize_session=False)
        db.expire(sp, ["fields"])
        for i, (name, value) in enumerate(FIELDS):
            sp.fields.append(DeviceSpecField(section=SECTION, field_name=name, field_value=value, sort_order=i))
        sp.field_count = len(FIELDS)
        sp.pdf_filename = PDF_NAME
        sp.page_url = None
        sp.site = "曙光用户手册"
        sp.channel_type = "原厂用户手册"
        sp.channel_note = NOTE
        sp.source = "用户提供 I840-G25 用户手册 V1.1"
        sp.collect_date = "2026-12-01"
        sp.collection_result = "已提取"
        sp.remark = "只采用第 1.3.1 节。VMvware 与 LDIMM 按手册原文保留。"
        d.spec_match_method = METHOD
        d.verify_status = STATUS
        d.generation_basis = BASIS
        d.source_url = "曙光天阔I840-G25服务器用户手册 V1.1，第1.3.1节"
        d.official_definition = "4U 四路机架。手册 1.3.1 写最多 4 颗 E7-4800/8800 V2 至 V4、8 块内存板共 96 根、最多 6TB、24 个 2.5 寸盘。当前仍按库内模板计价。"
        d.chassis_note = "1.3.1 为 4U。8 个内存板、最多 96 根内存，与库内内存槽一致。24 个 2.5 寸盘位与库内盘位一致。"
        d.correction_note = (d.correction_note or "") + "；2026-12-01按用户手册 V1.1 第 1.3.1 节改写。去掉不在该节的“不能支持 E7-4800”和“60 核”。未改模板、代际、内存槽、盘位和原价。"
        db.flush()
        after = context(db).compute_device(d)["corrected_price"]
        assert after == before == 368731
        assert all(getattr(d, k) == v for k, v in kept.items())
        assert d.memory_slots == 96 and d.max_drives == 24 and d.cpu_sockets == 4 and d.generation == "HSW"
        assert "全高" not in (d.chassis_note or "")
        assert sp.field_count == 8
        blob = "\n".join(f.field_value for f in sp.fields)
        assert "60 核" in blob and "未再保留" in blob and "LDIMM" in blob and "VMvware" in blob
        assert other.spec_product_id is None
        assert all(dump(db.get(m.ServerDevice, k)) == v for k, v in others.items())
        audit["after"] = {"price": after, "spec_id": sp.id}
        path = ROOT / "docs/数据纠偏记录" / ("Sugon_I840G25_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
        path.write_text(json.dumps(audit, ensure_ascii=False, indent=2, default=str))
        if apply:
            db.commit()
            audit["status"] = "applied"
            path.write_text(json.dumps(audit, ensure_ascii=False, indent=2, default=str))
        else:
            db.rollback()
    print(json.dumps({"status": audit["status"], **audit["after"], "audit": str(path)}, ensure_ascii=False))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--apply", action="store_true")
    run(p.parse_args().apply)
