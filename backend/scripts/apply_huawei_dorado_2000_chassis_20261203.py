"""按产品页所链白皮书写入 Dorado 2000 控制框形态。

白皮书写明入门级系列含 Dorado 2000，采用 2U、2 控、25 盘位盘控一体。
最大控制器数 8 和最大盘位数 400 仍是多框上限，不写入本机字段。缓存仍是区间。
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
PDF = "存储-华为/OceanStor-Dorado-2000-Whitepaper-V700R001C30.pdf"
REMARK = "产品页所链白皮书：OceanStor Dorado 2000系列入门级全闪存 V700R001C30，文档版本 01，2026-09-30，166 页。彩页仍是 data/device_specs/pdfs/存储-华为/OceanStor-Dorado-2000-DataSheet-26H2.pdf。"
NOTE = "白皮书 V700R001C30：Dorado 2000 为 2U、2 控、25 盘位盘控一体。系统最大 8 控和 400 盘未写入。"
BASIS = "白皮书写控制框为 2 控。4 控免交换机和最大 8 控都是多框扩展，未写入控制器数覆盖。"
FIELDS = [
    ("规格表", "文档", "产品页链接的白皮书，文档版本 01，2026-09-30。第 3.1.1 节。彩页仍是 V700R001C30 Data Sheet 26H2。"),
    ("规格表", "机箱", "入门级系列包含 OceanStor Dorado 2000、2100、2020 和 200。系统采用 2U、2 控、25 盘位盘控一体，对称 Active-Active。已写入机架高度 2、最大盘位数 25、最大控制器数 2。"),
    ("规格表", "控制器", "每台控制框 2 个控制器，控制器间用 RDMA 做缓存镜像。Scale-out 接口模块可做 4 控免交换机直连。彩页最大控制器数仍是 8，且 IOPS 随控制框数量增加。8 和 4 都不写入本机控制器数。"),
    ("规格表", "接口", "每控 2 张可热插拔接口卡，板载 4 个 GE 口和 2 个 10GE 口。前端模块为 4 端口 8/16/32/64Gb FC、4 端口 10/25GE、4 端口 GE 电口。集群互联为 4 端口 25Gb RDMA。后端为 4 端口 12Gb SAS，SAS 形态另有板载 SAS 口。彩页写每个控制框最多 28 个前端主机接口、4 个 I/O 模块；产品页把 4 个模块写成每控制器。未写入端口数。"),
    ("介质", "介质", "控制框和 SAS 硬盘框都使用 SAS 盘。SAS 硬盘框为 2U、25 盘位，4 个 12Gbps SAS 宽端口，每个框 25 块双端口 SAS 盘。已写入 SAS。白皮书另有一句通用描述，说高密 NVMe 在 2U 硬盘框可到 36 盘，不是本型号的盘框表。"),
    ("规格表", "盘位", "25 是单个控制框的盘位数。彩页最大盘位数 400 含扩展，未改写。硬盘框没有单独的产品型号，未另建设备。"),
    ("规格表", "缓存", "彩页最大缓存（双控，随控制器扩展）仍是 64 GB–512 GB。产品页为每控制器 64 GB。白皮书没有给出单一内存容量，未写入缓存。"),
    ("规格表", "尺寸", "彩页尺寸 86.1 mm × 447 mm × 410 mm，没有写 U。U 数以白皮书的 2U 为准。"),
    ("核实", "计价字段", "25 个盘位写入后，SAS SSD 改为标配 13、满配 25。缓存仍是模板的 4/8 条，控制器仍是 2。标准价 219900，满配价 307300。"),
]


def run(apply=False):
    assert len(METHOD) <= 32 and len(STATUS) <= 64 and len(NOTE) <= 255
    audit = {"status": "preview", "source": "Dorado 2000 whitepaper V700R001C30 section 3.1.1", "models": []}
    with SessionLocal() as db:
        device = db.query(StorageDevice).filter_by(standard_id="STO-03457").with_for_update().one()
        assert device.model == "OceanStor Dorado 2000"
        keep = {x.id: dump(x) for x in db.query(StorageDevice) if x.standard_id != "STO-03457"}
        before = load_storage_context(db).compute_device(device)
        device.rack_units = 2
        device.max_drives = 25
        device.max_controllers = 2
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
        cache = next(x for x in after["bom_lines"] if x["pn"] == "STO-CACHE-32G")
        ctl = next(x for x in after["bom_lines"] if x["pn"] == "STO-CTL-MOD-AFA-E")
        assert (after["standard_price"], after["full_price"]) == (219900, 307300), (after["standard_price"], after["full_price"])
        assert (disk["qty"], disk["full_qty"]) == (13, 25)
        assert (cache["qty"], cache["full_qty"]) == (4, 8)
        assert (ctl["qty"], ctl["full_qty"]) == (2, 2)
        assert device.cache_gb is None and device.controller_count is None and device.port_count is None
        audit["models"].append({"standard_id": device.standard_id, "model": device.model, "spec_id": sp.id, "before": [before["standard_price"], before["full_price"]], "after": [219900, 307300]})
        assert all(dump(db.get(StorageDevice, k)) == v for k, v in keep.items())
        path = ROOT / "docs/数据纠偏记录" / ("Huawei_Dorado_2000_chassis_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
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
