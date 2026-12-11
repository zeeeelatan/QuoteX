"""按 Covenco 的 FlashSystem 5300 页面及其附带的 IBM 端口手册录入。

控制柜是 1U、12 个 NVMe 槽、2 个控制器罐。内存条数量是 4 槽，没有容量，不写入缓存上限。
主机口随适配器变化，不写入端口数。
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
URL = "https://covenco.com/infrastructure/ibm/ibm-flash-storage/ibm-flashsystem-5300-lp/"
METHOD = "原厂手册/型号精确匹配"
STATUS = "原厂手册已映射"
PDF = "存储-国际商业机器/FlashSystem-5300-Storage-Guide.pdf"
REMARK = "Covenco 页面附带的 PDF 是 IBM 红皮书草稿 The Definitive Guide to IBM Storage FlashSystem 5300 Port Configuration，评审日期 2024-07-23。文件 data/device_specs/pdfs/存储-国际商业机器/FlashSystem-5300-Storage-Guide.pdf。"
NOTE = "FlashSystem 5300。1U、12 个 NVMe 槽、2 个控制器罐。每个罐 4 个内存槽，容量未给出。"


def attach(db, device, fields):
    sp = DeviceSpecProduct(
        batch="IBM原厂规格表_20261203", source="IBM",
        product_code=device.standard_id, manufacturer=device.manufacturer, series=device.series, model=device.model,
        device_category="存储", collection_result="已提取", site="IBM", page_url=URL,
        collect_date="2026-12-03", channel_type="原厂规格表", channel_note=NOTE,
        pdf_filename=PDF, remark=REMARK,
    )
    for i, (section, name, value) in enumerate(fields):
        sp.fields.append(DeviceSpecField(section=section, field_name=name, field_value=value, sort_order=i))
    sp.field_count = len(sp.fields)
    db.add(sp)
    db.flush()
    device.spec_product_id = sp.id
    device.spec_match_method = METHOD
    device.verify_status = STATUS
    return sp


FIELDS = [
    ("规格表", "文档", "Covenco 的 FlashSystem 5300 页面，以及页面上的 FS5300 资料链接。该 PDF 是 IBM 红皮书草稿，评审日期 2024-07-23。唯一型号是 4662-7H2。"),
    ("规格表", "机箱", "1U 机架式 NVMe 控制柜。正面 12 个 NVMe 槽，排成两行，每行 6 个。手册插图有一种只装上排 6 块、下排 6 个假面板的配置。已写入机架高度 1 和盘位上限 12。"),
    ("规格表", "控制器", "两个控制器罐并排。每个罐 1 个 CPU、4 个内存槽、1 块电池、3 个风扇和 1 个电源。机箱另有 6 个风扇。内存容量没有给出，未写入缓存上限。已写入最大控制器数 2。"),
    ("规格表", "处理器", "Covenco 对比表写 Intel Ice Lake、PCIe Gen 4。红皮书只写每个罐 1 个 CPU，没有型号。"),
    ("介质", "介质", "12 个槽可装行业标准 NVMe、IBM FlashCore Module，或最多 12 块 SCM。SCM 用的是这 12 个槽，不是另加的槽。已写入 NVMe。"),
    ("规格表", "容量", "Covenco 对比表写单柜最大有效容量 1.8 PBe。最大读带宽 28.6 GB/s，读响应时间小于 50 微秒。"),
    ("接口", "主机端口", "每个罐有 2 个板载 SFP，可用于主机或外部存储虚拟化，另有 0 至 2 块 PCIe 适配器。整机最多 4 块适配器。Covenco 对比表写最大前端主机口 16 个。适配器组合有多种，未写入端口数。支持 FC、FC-NVMe、iSCSI、NVMe over RDMA 和 NVMe over TCP。"),
    ("规格表", "扩展", "扩展柜使用 12Gb SAS 双口卡，每个节点最多 1 块，不能做 SAS 主机口。红皮书没有给出扩展柜数量上限。"),
    ("软件", "系统", "可用性写明 99.9999%，使用 HyperSwap 时可另选 100% 保证。支持精简配置、快照、克隆、复制、透明云分层和勒索检测。"),
    ("核实", "计价字段", "12 个 NVMe 槽按中端全闪模板写成标配 6、满配 12。缓存条仍是模板的 8/16，因为没有内存容量。标准价 327800，满配价 391600。"),
]


def run(apply=False):
    assert len(METHOD) <= 32 and len(STATUS) <= 64 and len(NOTE) <= 255
    audit = {"status": "preview", "source": "IBM FlashSystem 5300", "models": []}
    with SessionLocal() as db:
        device = db.query(StorageDevice).filter_by(standard_id="STO-03453").with_for_update().one()
        assert device.model == "FlashSystem 5300" and device.spec_product_id is None
        assert device.template_id == "T-AFA-M"
        others = {x.id: dump(x) for x in db.query(StorageDevice) if x.id != device.id}
        before = load_storage_context(db).compute_device(device)
        assert (before["standard_price"], before["full_price"]) == (360800, 457600)
        device.rack_units = 1
        device.max_drives = 12
        device.media_type = "NVMe"
        device.max_controllers = 2
        device.controller_basis = "两个并排控制器罐。每个罐 1 个 CPU 和 4 个内存槽，容量未给出。"
        sp = attach(db, device, FIELDS)
        after = load_storage_context(db).compute_device(device)
        disk = next(x for x in after["bom_lines"] if x["pn"] == "STO-SSD-NVME384")
        cache = next(x for x in after["bom_lines"] if x["pn"] == "STO-CACHE-32G")
        assert (after["standard_price"], after["full_price"]) == (327800, 391600)
        assert (disk["qty"], disk["full_qty"]) == (6, 12)
        assert (cache["qty"], cache["full_qty"]) == (8, 16)
        assert device.cache_gb is None and device.controller_count is None
        assert all(dump(db.get(StorageDevice, k)) == v for k, v in others.items())
        audit["models"].append({"standard_id": device.standard_id, "model": device.model, "spec_id": sp.id, "before": [360800, 457600], "after": [327800, 391600]})
        path = ROOT / "docs/数据纠偏记录" / ("IBM_FlashSystem_5300_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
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
