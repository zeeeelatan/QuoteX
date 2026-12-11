"""按浪潮 HF6000G7 三页录入同一型号。

23841 的控制柜是 HF6000G7-F-AN25，缓存印成 256GB–16TB。
23842 是 HF6000G7-AS12，23843 是 HF6000G7-AN25，这两页缓存是四档。
都不写控制柜盘位。32 控和 4096 盘是扩展上限。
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
URL = "https://www.ieisystem.com/product/storage/23841.html"
METHOD = "原厂手册/型号精确匹配"
STATUS = "原厂手册已映射"
REMARK = "同一型号三个页面：23841.html（F-AN25）、23842.html（AS12）、23843.html（AN25）。"
NOTE = "HF6000G7 三页。控制柜 F-AN25、AS12、AN25。缓存有区间也有四档，未写入。双控 Active-Active。"
BASIS = "页面写双控间采用 Active-Active。最大 32 控是横向扩展，未写入控制器数。"
FIELDS = [
    ("规格表", "文档", "浪潮 HF6000G7。23841 为当前页，同页切换还有 23842 和 23843。三页型号都印 HF6000G7。"),
    ("规格表", "控制柜", "23841 控制柜 HF6000G7-F-AN25，扩展柜只写 JBOD 2U25 SAS 和 JBOF 2U25 NVMe。23842 控制柜 HF6000G7-AS12。23843 控制柜 HF6000G7-AN25。后两页的 JBOD 写成 2U12 或 2U25。三页都写 2 颗多核处理器。都没有写控制柜 U 数和盘位数，型号后缀未当成盘位数。"),
    ("规格表", "控制器", "双控间采用 Active-Active。已写入最大控制器数 2。Scale-Out 最大 32 控，未写入。"),
    ("规格表", "缓存", "23841 的系统缓存印为 256GB–16TB。23842 和 23843 的整机缓存是 256GB、512GB、1TB、1.5TB。两种写法并存，未写入缓存。支持连续 2 次 BBU 掉电保护，闪断 2 秒内业务不中断。"),
    ("规格表", "容量", "最大硬盘数 4096。未写入本机盘位数。"),
    ("规格表", "接口", "主机通道 16/32/64Gb FC，1/10/25/100/200Gb 以太网。最大主机接口 32，未写入端口数。接入方式另写 FC、iSCSI、NVMe over FC、NVMe over RoCE。"),
    ("介质", "介质", "同一型号下有 NVMe 和 SAS 控制柜。扩展侧 JBOD 为 SAS，JBOF 为 NVMe。未写入单一介质。"),
    ("规格表", "扩展柜", "2U25 SAS JBOD 和 2U25 NVMe JBOF 已在 HF5000G7 页建过。23842、23843 还写了 2U12 SAS JBOD，对应已有的 HF5000G7 JBOD 2U12。这里不重复建柜。"),
    ("软件", "系统", "RAID 三校验，可容忍三块硬盘故障。SAN 和 NAS 统一。RPO=0，RTO 约等于 0。"),
    ("核实", "计价字段", "没有单一盘位数、缓存或介质。高端全闪模板仍是标配 24、满配 48 块 NVMe。标准价 696600，满配价 914200。"),
]


def run(apply=False):
    assert len(METHOD) <= 32 and len(STATUS) <= 64 and len(NOTE) <= 255
    audit = {"status": "preview", "source": "Inspur HF6000G7 pages 23841 23842 23843", "models": []}
    with SessionLocal() as db:
        device = db.query(StorageDevice).filter_by(standard_id="STO-03461").with_for_update().one()
        assert device.model == "HF6000G7" and device.spec_product_id is None
        keep = {x.id: dump(x) for x in db.query(StorageDevice) if x.standard_id != "STO-03461"}
        before = load_storage_context(db).compute_device(device)
        device.max_controllers = 2
        device.controller_basis = BASIS
        sp = DeviceSpecProduct(
            batch="浪潮原厂规格表_20261203", source="浪潮",
            product_code=device.standard_id, manufacturer=device.manufacturer, series=device.series, model=device.model,
            device_category="存储", collection_result="已提取", site="浪潮", page_url=URL,
            collect_date="2026-12-03", channel_type="原厂规格表", channel_note=NOTE, remark=REMARK,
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
        disk = next(x for x in after["bom_lines"] if x["pn"] == "STO-SSD-NVME384")
        assert (after["standard_price"], after["full_price"]) == (696600, 914200)
        assert (disk["qty"], disk["full_qty"]) == (24, 48)
        assert device.cache_gb is None and device.max_drives is None and device.rack_units is None
        assert device.media_type is None and device.controller_count is None and device.port_count is None
        audit["models"].append({"standard_id": device.standard_id, "model": device.model, "spec_id": sp.id, "before": [before["standard_price"], before["full_price"]], "after": [696600, 914200]})
        assert all(dump(db.get(StorageDevice, k)) == v for k, v in keep.items())
        path = ROOT / "docs/数据纠偏记录" / ("Inspur_HF6000G7_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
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
