"""按用户指定经销商页补入 ThinkServer TS80X 规格。默认预览回滚，--apply 提交。

商品数量不升格为槽位、盘位或 TDP 上限；不改模板和原价。
"""
import sys, json, argparse, hashlib
from pathlib import Path
from datetime import datetime
sys.path.insert(0, str(Path(__file__).parent))
from rebuild_oracle_configs_20261129 import dump, context
from app.database import SessionLocal
from app.models import server_pricing as m
from app.models.device_spec import DeviceSpecProduct, DeviceSpecField

ROOT = Path(__file__).resolve().parents[2]
URL = "https://www.lenovo-chengdu.com/portal/index/details/id/140.html"
WIKI = "https://www.lenovo.com.cn/wiki/product-1044269.html"
YESKY = "https://product.yesky.com/product/1136/1136304/param.shtml"
EVIDENCE = ROOT / "data/device_specs/web/lenovo/TS80X_chengdu_140_20261201.html"
WIKI_FILE = ROOT / "data/device_specs/web/lenovo/TS80X_lenovo_wiki_1044269_20261201.html"
SECTION = "经销商商品参考（2026-12-01）"
FIELDS = [
    ("来源性质", "成都联想经销商商品页，不是联想产品指南。同站相关商品大量为 ThinkSystem ST58，且 CPU 句子与本页相同；TruDDR4、ThinkSystem 硬盘、G3HS、XClarity 等用词可能从 ThinkSystem 模板粘来。"),
    ("商品处理器", "英特尔至强 E-2224G 3.5GHz，8M 缓存，4C/4T，turbo (71W)。这是本页所售 CPU。71W 不写成整机 TDP 上限，库内 95W 维持原推算。"),
    ("商品内存", "16GB TruDDR4 2666MHz（2Rx8、1.2V）UDIMM。16GB 是商品容量，页面未写插槽数和最大容量。"),
    ("商品硬盘", "2 块 ThinkSystem 1TB 7.2K 6Gbps SATA 3.5 G3HS HDD。2 块是商品数量，页面未写最大盘位；部件名称用了 ThinkSystem。"),
    ("RAID原文", "页面写 Intel VROX 6.x 软 RAID，并称支持硬件 RAID 卡（RAID 0、1、10、5、50）。VROX 疑为 VROC 笔误，未改写成已确认的 VROC。"),
    ("电源", "1 个固定 80+ 高效能电源，250W。不能按冗余双电源计价。"),
    ("网络", "1 个 1GbE RJ45 以太网端口。"),
    ("扩展槽原文", "x16 通道 PCI-E Gen3，安装在 x16 插槽；x4 通道 PCI-E Gen3，安装在 x16 插槽；x1 通道 PCI-E Gen3，安装在 x1 插槽。"),
    ("接口原文", "电源按钮（LED）、4 个 USB 3.1、1 个 Type-C、音频输入输出、1 个串行 COM、2 个 DP（可选 DP 转 VGA 或 HDMI），句末又写 4 个 USB。前后位置和能否相加均不明确，不另计总数。"),
    ("外形与尺寸", "页面称 4U 塔式，尺寸 173mm×558mm×470mm。三维顺序未标明。4U 写入机架高度栏，只表示页面外形，不表示已核实导轨或机柜安装。"),
    ("管理性冲突", "本页写 Lenovo XClarity Controller / Administrator / Integrator / Energy Manager。天极另一配置页写 Intel AMT 12.0 和嵌入式 TPM。两说并存，管理能力不升格为已确认。"),
    ("操作系统与保修", "页面列 Microsoft、SUSE、Red Hat、VMware vSphere、CentOS，无版本号，不能当作认证清单。保修原文为三年客户可更换装置和现场有限保修，9×5 下一工作日。"),
    ("商品价格", "页面标价 7700 元，仅作经销商报价参考，不写入原整机价。"),
    ("未升格的库内上限", "本页未给出内存槽数、最大内存、最大盘位和平台 TDP。库内保持 1 路、4 个内存槽、4 个盘位、95W，这些仍是原先同平台推算，不因本页改为已核实。"),
    ("知识库对照", "联想知识库文章（2026-04-08，挂在商城知识库而非产品指南）写 4 个 UDIMM、最大 128GB、最多 4 盘（3 个 3.5 英寸加 1 个 2.5 英寸）、M.2 与 SD、250W 80Plus 铂金、TPM。标题另写桌面级硬盘和 2G 独显，与本页商品不一致。不据此改盘位构成或计价。"),
    ("天极对照", "天极参数页是另一商品（E2224G/8GB/2TB×2）：最大 CPU 1 颗、4U、最大内存 128GB、最多 4 盘（3×3.5+1×2.5）、1 个 1GbE、1 个 250W、尺寸相同，管理写 AMT 12.0 与 TPM。该页未列内存插槽数。2026-12-01 本地归档返回 405，只保留链接。"),
]
KEEP = ("cpu_sockets", "memory_slots", "max_drives", "cpu_tdp", "template_id", "original_price", "generation")


def run(apply=False):
    text = EVIDENCE.read_text(encoding="utf-8-sig")
    wiki = WIKI_FILE.read_text(encoding="utf-8")
    assert "E-2224G" in text and "7700" in text and "XClarity" in text
    assert "4个UDIMM插槽" in wiki and "128GB" in wiki
    audit = {
        "status": "preview", "source": URL, "wiki": WIKI, "yesky": YESKY,
        "evidence": str(EVIDENCE), "wiki_file": str(WIKI_FILE),
        "sha256": hashlib.sha256(EVIDENCE.read_bytes()).hexdigest(), "fields": FIELDS,
    }
    with SessionLocal() as db:
        d = db.query(m.ServerDevice).filter_by(standard_id="LNV-H0336").with_for_update().one()
        assert d.model == "ThinkServer TS80X" and d.spec_product_id is None
        assert not db.query(DeviceSpecProduct).filter(
            DeviceSpecProduct.manufacturer == "联想/Lenovo",
            DeviceSpecProduct.model.in_(["ThinkServer TS80X", "TS80X"]),
        ).count()
        before = context(db).compute_device(d, with_lines=True)
        audit["before"] = {"device": dump(d), "price": before}
        kept = {k: getattr(d, k) for k in KEEP}
        others = {x.id: dump(x) for x in db.query(m.ServerDevice).filter(m.ServerDevice.id != d.id)}
        sp = DeviceSpecProduct(
            batch="联想经销商补采_20261201", source="用户指定经销商商品页", product_code=d.standard_id,
            manufacturer=d.manufacturer, series=d.series, model=d.model, device_category="主机",
            collection_result="已补采/第三方参数待核", site="lenovo-chengdu.com（经销商）",
            page_url=URL, collect_date="2026-12-01", channel_type="第三方经销商",
            channel_note="商品配置与页面声称的平台特征分开记录。XClarity 与 AMT 冲突；槽位和盘位上限未按本页升格。",
            remark="主证据为成都商品页归档；联想知识库文章仅作对照。天极页本地归档失败。7700 元不入库。",
        )
        for i, (name, value) in enumerate(FIELDS):
            sp.fields.append(DeviceSpecField(section=SECTION, field_name=name, field_value=value, sort_order=i))
        sp.field_count = len(sp.fields)
        db.add(sp)
        db.flush()
        d.spec_product_id = sp.id
        d.spec_match_method = "经销商商品页/型号匹配"
        d.source_url = URL
        d.rack_units = 4
        d.verify_status = "经销商规格已补/上限待原厂核"
        d.official_definition = "4U单路塔式；本页商品为至强E-2224G、16GB、2块1TB。内存槽、盘位上限和TDP仍是原推算。"
        d.generation_basis = "本页E-2224G印证"
        d.chassis_note = "页面写4U塔式、单固定250W、1个1GbE。未写最大盘位。知识库文章与天极写最多4盘且为3×3.5+1×2.5，数量与库内4盘相同，但不能按4个同规格3.5寸理解；混装未改计价。"
        d.correction_note = (d.correction_note or "") + "；2026-12-01按成都经销商页 id/140 归档商品配置 E-2224G/16GB/2×1TB/250W/7700元。不把商品数量写成槽位或盘位上限，不把71W写成平台TDP，不把7700写入原价。XClarity与天极AMT 12.0冲突，管理能力待核。"
        db.flush()
        after = context(db).compute_device(d, with_lines=True)
        assert all(getattr(d, k) == v for k, v in kept.items())
        assert d.template_id == audit["before"]["device"]["template_id"]
        assert after["corrected_price"] == before["corrected_price"]
        assert after["anchor_price"] == before["anchor_price"]
        assert len(sp.fields) == len(FIELDS)
        assert all(dump(db.get(m.ServerDevice, k)) == v for k, v in others.items())
        audit["after"] = {"device": dump(d), "spec": dump(sp), "price": after}
        path = ROOT / "docs/数据纠偏记录" / ("Lenovo_TS80X_specs_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json")
        path.write_text(json.dumps(audit, ensure_ascii=False, indent=2, default=str))
        if apply:
            db.commit()
            audit["status"] = "applied"
            path.write_text(json.dumps(audit, ensure_ascii=False, indent=2, default=str))
        else:
            db.rollback()
    print(json.dumps({
        "status": audit["status"], "model": audit["after"]["device"]["model"],
        "spec_id": audit["after"]["spec"]["id"], "fields": len(FIELDS),
        "rack_units": audit["after"]["device"]["rack_units"],
        "price": audit["after"]["price"]["corrected_price"], "audit": str(path),
    }, ensure_ascii=False))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--apply", action="store_true")
    run(p.parse_args().apply)
