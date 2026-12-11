"""按华为 OceanStor Dorado 2000 产品页及其彩页录入规格。

彩页只给出一个型号。最大控制器数 8 是随控制框横向扩展的上限，最大盘位数 400 没有区分本机盘位。
缓存是 64–512 GB 的区间。高度只给了毫米，没有写 U。硬盘是 SAS SSD，不是 NVMe。
"""
import sys, json, argparse
from pathlib import Path
from datetime import datetime
sys.path.insert(0, str(Path(__file__).parent))
from rebuild_oracle_configs_20261129 import dump
from app.database import SessionLocal
from app.models.storage_pricing import StorageDevice
from app.models.device_spec import DeviceSpecProduct, DeviceSpecField
from app.storage_pricing.engine import load_storage_context

ROOT = Path(__file__).resolve().parents[2]
URL = "https://e.huawei.com/cn/products/storage/all-flash-storage/dorado-2000"
METHOD = "原厂手册/型号精确匹配"
STATUS = "原厂手册已映射"
PDF = "存储-华为/OceanStor-Dorado-2000-DataSheet-26H2.pdf"
REMARK = "产品页链接的彩页，页面标题为 V700R001C30 Data Sheet 26H2。PDF 属性标题仍写 V700R001C20 Data Sheet 26H1，生成时间 2026-11-27。证据 data/device_specs/pdfs/存储-华为/OceanStor-Dorado-2000-DataSheet-26H2.pdf。"
NOTE = "华为 Dorado 2000 产品页及彩页 26H2。SAS SSD。最大控制器数 8 和最大盘位数 400 未写入本机字段。缓存为区间。"
BASIS = "彩页写最大控制器数 8，并写支持 8 控横向扩展、随控制框数量增加。缓存行注明双控。未写入最大控制器数。"
FIELDS = [
    ("规格表", "文档", "产品页 https://e.huawei.com/cn/products/storage/all-flash-storage/dorado-2000 。彩页为 OceanStor Dorado 2000 V700R001C30 Data Sheet 26H2，共 5 页。PDF 属性标题仍印着 V700R001C20、26H1。"),
    ("规格表", "型号", "产品页和彩页都只列出 OceanStor Dorado 2000。没有可单独建档的子型号。"),
    ("规格表", "控制器", "彩页最大控制器数为 8。正文写支持 8 控横向扩展，IOPS 随控制框数量线性增长。缓存一行的括号写明“双控，随控制器扩展”。8 是多控制框上限，未写入最大控制器数。"),
    ("规格表", "缓存", "彩页：最大缓存（双控，随控制器扩展）64 GB–512 GB。产品页：系统缓存每控制器 64 GB。是区间，未写入缓存。"),
    ("介质", "介质", "后端接口 SAS 3.0。硬盘为 960 GB、1.92 TB、3.84 TB、7.68 TB、15.36 TB SAS SSD，另有 3.84 TB 和 7.68 TB 容量型 SAS SSD。15.36 TB 带星号。已写入 SAS。FC-NVMe 是前端协议，不是盘介质。"),
    ("规格表", "盘位", "彩页最大盘位数 400。同时单列 SAS SSD 硬盘框，但没有给出控制框或硬盘框各自的盘位数，未写入最大盘位数。"),
    ("规格表", "接口", "协议为 FC、iSCSI、FC-NVMe。产品页未列 FC-NVMe。前端 8/16/32/64 Gbps FC 和 1/10/25 GbE。每个控制框最多 28 个前端主机接口、4 个可热插拔 I/O 模块。产品页把 4 个 I/O 模块写成每控制器。未写入端口数。"),
    ("规格表", "尺寸", "86.1 mm × 447 mm × 410 mm。彩页没有写几 U，未写入机架高度。正文写长度缩短至 410 mm，体积和重量减小 33%。SAS 控制框重量不超过 22.65 kg，SAS SSD 硬盘框不超过 20 kg，行标题为含硬盘单元重量。"),
    ("规格表", "电源", "控制框 200–240 V AC±10% 和 192–288 V DC。硬盘框 100–240 V AC±10% 和 192–288 V DC。彩页另写功耗从 690 W 降到 530.5 W。没有单一额定功耗可写入。"),
    ("规格表", "环境", "海拔 -60 m 至 +1800 m 时，5°C 至 35°C（柜）或者 40°C（框）。1800 m 至 3000 m，每升高 220 m 降低 1°C。湿度 10%–90% R.H.。"),
    ("软件", "系统", "RAID 0、1、10、3、5、50、6 和 RAID-TP，可容忍 3 盘同时失效。带星号的 RAID 和 15.36 TB 盘需联络华为销售。最大 LUN 数 2048。可靠性印为 99.9999%。产品页只列 RAID 5、6、TP。"),
    ("核实", "计价字段", "只写入 SAS。入门全闪模板仍是标配 8、满配 12 块 SAS SSD，缓存仍是模板的 4/8 条。标准价 187400，满配价 222800。"),
]


def run(apply=False):
    assert len(METHOD) <= 32 and len(STATUS) <= 64 and len(NOTE) <= 255
    audit = {"status": "preview", "source": "Huawei OceanStor Dorado 2000 product page and 26H2 datasheet", "models": []}
    with SessionLocal() as db:
        device = db.query(StorageDevice).filter_by(standard_id="STO-03457").with_for_update().one()
        assert device.model == "OceanStor Dorado 2000" and device.spec_product_id is None
        keep = {x.id: dump(x) for x in db.query(StorageDevice) if x.standard_id != "STO-03457"}
        before = load_storage_context(db).compute_device(device)
        device.media_type = "SAS"
        device.controller_basis = BASIS
        sp = DeviceSpecProduct(
            batch="华为原厂规格表_20261203", source="华为",
            product_code=device.standard_id, manufacturer=device.manufacturer, series=device.series, model=device.model,
            device_category="存储", collection_result="已提取", site="华为", page_url=URL,
            collect_date="2026-12-03", channel_type="原厂规格表", channel_note=NOTE,
            pdf_filename=PDF, remark=REMARK,
        )
        for i, (section, name, value) in enumerate(FIELDS):
            sp.fields.append(DeviceSpecField(section=section, field_name=name, field_value=value, sort_order=i))
        sp.field_count = len(sp.fields)
        db.add(sp)
        db.flush()
        device.spec_product_id = sp.id
        device.spec_match_method = METHOD
        device.verify_status = STATUS
        after = load_storage_context(db).compute_device(device)
        disk = next(x for x in after["bom_lines"] if x["pn"] == "STO-SSD-SAS384")
        assert (after["standard_price"], after["full_price"]) == (187400, 222800)
        assert (disk["qty"], disk["full_qty"]) == (8, 12)
        assert device.rack_units is None and device.max_drives is None and device.cache_gb is None
        assert device.controller_count is None and device.max_controllers is None and device.port_count is None
        audit["models"].append({"standard_id": device.standard_id, "model": device.model, "spec_id": sp.id, "before": [before["standard_price"], before["full_price"]], "after": [187400, 222800]})
        assert all(dump(db.get(StorageDevice, k)) == v for k, v in keep.items())
        path = ROOT / "docs/数据纠偏记录" / ("Huawei_Dorado_2000_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
        path.write_text(json.dumps(audit, ensure_ascii=False, indent=2))
        if apply:
            db.commit()
            audit["status"] = "applied"
            path.write_text(json.dumps(audit, ensure_ascii=False, indent=2))
        else:
            db.rollback()
    print(json.dumps({"status": audit["status"], "audit": str(path), "models": audit["models"]}, ensure_ascii=False))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--apply", action="store_true")
    run(p.parse_args().apply)
