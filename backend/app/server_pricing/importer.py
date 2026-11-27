"""从《主机设备-满配-设备库》工作簿导入服务器定价模型与主机设备库。"""
from __future__ import annotations

import io
import re
from datetime import date, datetime
from typing import Any, Dict, Optional, Union

from openpyxl import load_workbook
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.models.device_spec import DeviceSpecProduct
from app.models.server_pricing import (
    ServerDevice, ServerPricingBom, ServerPricingBrand, ServerPricingCpuMap,
    ServerPricingFieldNote, ServerPricingFrame, ServerPricingParam, ServerPricingPart,
    ServerPricingTemplate,
)

REQUIRED_SHEETS = ["推算规则", "部件库", "CPU对照", "标准配置模板", "标准配置BOM",
                   "整框加总", "字段说明", "品牌系数", "设备库"]

# 设备库输入列（计算列 R–AE、AQ、AR 由引擎生成）
DEVICE_COLUMNS = {
    "A": "seq_no", "B": "standard_id", "C": "manufacturer", "D": "series", "E": "model",
    "F": "alias", "G": "scenario", "H": "category_1", "I": "category_2", "J": "category_3",
    "K": "machine_class", "L": "template_id", "M": "tier", "N": "generation",
    "O": "rack_units", "P": "device_grade", "Q": "original_price",
    "AF": "verify_status", "AG": "correction_note", "AH": "source_row", "AI": "original_remark",
    "AJ": "sales_scope", "AK": "same_platform", "AL": "machine_type", "AM": "release_date",
    "AN": "date_basis", "AO": "eos_date", "AP": "eosl_date", "AS": "third_party",
    "AT": "third_party_note", "AU": "cpu_sockets", "AV": "memory_slots", "AW": "max_drives",
    "AX": "cpu_tdp", "AY": "source_url", "AZ": "official_definition",
}
# 系统导出的工作簿追加的人工维护列；表头一致时以文件为准，否则沿用库内值
MANUAL_DEVICE_COLUMNS = {
    "BG": ("图片地址", "image_url"),
    "BH": ("指定CPU PN", "cpu_pn_override"),
    "BI": ("指定CPU数量", "cpu_qty_override"),
}
# 型号层调整（阶段 5）；旧工作簿没有此表时沿用库内调整
ADJUST_SHEET = "型号配置调整"
ADJUST_ACTIONS = ("改数量", "替换", "新增", "移除")
# 代际依据（阶段 4 核实结果）；旧工作簿没有此列时沿用库内值
GEN_BASIS_COLUMN = ("BN", "代际依据", "generation_basis")
DEFAULT_PARAMS = [
    ("价格偏差提醒", "DEV_HIGH", "价格偏差上限（修正价/原价）", 2.0, "超过即标「偏高」，提示复核；原整机价只作参考"),
    ("价格偏差提醒", "DEV_LOW", "价格偏差下限（修正价/原价）", 0.5, "低于即标「偏低」，提示复核"),
    ("价格口径换算（统一为含税成交价，D-041）", "CONV_PUBLIC", "公布价 → 成交价", 1.0,
     "官网、商城公布价折算为含 13% 增值税的成交价；待校准样本标定，标定前为 1"),
    ("价格口径换算（统一为含税成交价，D-041）", "CONV_CHANNEL", "渠道价 → 成交价", 1.0, "待校准样本标定，标定前为 1"),
    ("价格口径换算（统一为含税成交价，D-041）", "CONV_LIST", "目录价 → 成交价", 1.0, "厂商目录价；待校准样本标定，标定前为 1"),
    ("可信等级（D-043、D-046）", "CALIBRATED", "校准是否达标（1 是 / 0 否）", 0.0,
     "校准样本上达到精度目标后改为 1；为 0 时整机参考价的可信等级最高标 C"),
]
PRICE_NATURES = ["成交价", "公布价", "官网价", "渠道价", "目录价", "推算", "人工指定", "待定"]
TIERS = ["入门", "标准", "高配"]
# 部件库 L 列（系统导出的工作簿才有）
PART_NATURE_COL = 12
PART_SPARE_COL = 14
FLOAT_FIELDS = {"rack_units", "original_price", "cpu_sockets", "memory_slots", "max_drives", "cpu_tdp"}
INT_FIELDS = {"seq_no"}
DATE_FIELDS = {"eos_date", "eosl_date"}


def _col_index(letters: str) -> int:
    n = 0
    for ch in letters:
        n = n * 26 + (ord(ch) - 64)
    return n


def _text(v) -> Optional[str]:
    if v is None:
        return None
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    s = str(v).strip()
    return s or None


def _float(v) -> Optional[float]:
    if v is None or (isinstance(v, str) and not v.strip()):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    try:
        return float(str(v).replace(",", "").strip())
    except ValueError:
        return None


def _date(v) -> Optional[date]:
    if v is None:
        return None
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    s = str(v).strip()
    for fmt in ("%Y-%m-%d", "%Y-%m", "%Y/%m/%d", "%Y/%m"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def infer_price_nature(price_type: Optional[str], has_formula: bool) -> str:
    """旧数据没有报价性质时，按价格类型推断。公式价由其他价格推出，不再换算。"""
    t = price_type or ""
    if has_formula:
        return "推算"
    if t.startswith("官网"):
        return "公布价"
    if "推算" in t:
        return "推算"
    if t == "用户指定":
        return "人工指定"
    return "待定"


def normalize_tier(tier: Optional[str], grade: Optional[str]) -> Optional[str]:
    """「档次」与「设备档次」合并为入门 / 标准 / 高配（D-042）：以档次为准，标准档中设备档次为「高」的升为高配。"""
    t = (tier or "").strip()
    if t in ("高配", "高端"):
        return "高配"
    if t == "标准" and (grade or "").strip() == "高":
        return "高配"
    return t or None


def _split_cell(v):
    """返回 (公式文本, 数值)。"""
    if isinstance(v, str) and v.startswith("="):
        return v, None
    return None, _float(v)


def _defined_name_cells(wb) -> Dict[tuple, str]:
    cells = {}
    for name, dn in wb.defined_names.items():
        try:
            for sheet, ref in dn.destinations:
                m = re.fullmatch(r"\$?([A-Z]+)\$?(\d+)", ref)
                if m:
                    cells[(sheet, m.group(1), int(m.group(2)))] = name
        except Exception:
            continue
    return cells


def import_workbook(db: Session, source: Union[str, bytes]) -> Dict[str, Any]:
    stream = io.BytesIO(source) if isinstance(source, (bytes, bytearray)) else source
    wb = load_workbook(stream, data_only=False)
    missing = [s for s in REQUIRED_SHEETS if s not in wb.sheetnames]
    if missing:
        raise ValueError("工作簿缺少工作表：" + "、".join(missing))
    names = _defined_name_cells(wb)

    # 重新导入时保留人工维护的图片；型号层调整按标准ID关联，不随设备行删除
    preserved = {(d.manufacturer, d.model): d.image_url for d in db.query(ServerDevice).all()}
    # 人工补的规格映射（同平台型号规格等）自动规则复现不了，按标准ID保留
    # 设备 ID 按标准ID沿用（脚本与链接按 ID 引用设备）
    preserved_ids = {d.standard_id: d.id for d in db.query(ServerDevice).all() if d.standard_id}
    preserved_spec = {d.standard_id: (d.spec_product_id, d.spec_match_method)
                      for d in db.query(ServerDevice).all() if d.standard_id and d.spec_product_id}
    # 工作簿没有槽位 / 节点数列，按标准ID保留
    preserved_slots = {d.standard_id: d.node_slots for d in db.query(ServerDevice).all()
                       if d.standard_id and d.node_slots is not None}
    # 工作簿也没有机箱家族列（D-063），按标准ID保留
    preserved_chassis = {d.standard_id: (d.chassis_family, d.chassis_note) for d in db.query(ServerDevice).all()
                         if d.standard_id and d.chassis_family}
    cpu_rows: Dict[str, tuple] = {}
    preserved_basis = {(d.manufacturer, d.model): d.generation_basis for d in db.query(ServerDevice).all()}

    for model in (ServerPricingParam, ServerPricingPart, ServerPricingCpuMap, ServerPricingTemplate,
                  ServerPricingBom, ServerPricingFrame, ServerPricingFieldNote, ServerPricingBrand,
                  ServerDevice):
        db.query(model).delete(synchronize_session=False)

    stats: Dict[str, int] = {}

    # 推算规则
    ws = wb["推算规则"]
    section = None
    count = 0
    for r in range(1, ws.max_row + 1):
        a, b, c = ws.cell(r, 1).value, ws.cell(r, 2).value, ws.cell(r, 3).value
        name = names.get(("推算规则", "B", r))
        if name is None and b is None:
            if _text(a):
                section = _text(a)
                db.add(ServerPricingParam(sort_order=r, is_section=True, label=section))
            continue
        formula, value = _split_cell(b)
        db.add(ServerPricingParam(
            sort_order=r, is_section=False, section=section, name=name or f"R{r}",
            label=_text(a), value=value, formula=formula, note=_text(c),
        ))
        count += 1
    stats["params"] = count
    db.flush()
    ensure_default_params(db)

    # 部件库
    ws = wb["部件库"]
    count = 0
    seen = set()
    has_nature = _text(ws.cell(1, PART_NATURE_COL).value) == "报价性质"
    has_spare = _text(ws.cell(1, PART_SPARE_COL).value) == "备件单价(元)"
    for r in range(2, ws.max_row + 1):
        pn = _text(ws.cell(r, 1).value)
        if not pn or pn in seen:
            continue
        seen.add(pn)
        formula, value = _split_cell(ws.cell(r, 7).value)
        flag = _text(ws.cell(r, 4).value)
        nature = _text(ws.cell(r, PART_NATURE_COL).value) if has_nature else None
        if nature not in PRICE_NATURES:
            nature = infer_price_nature(_text(ws.cell(r, 8).value), formula is not None)
        spare = {}
        if has_spare:
            s_formula, s_value = _split_cell(ws.cell(r, PART_SPARE_COL).value)
            s_date = ws.cell(r, PART_SPARE_COL + 3).value
            spare = dict(spare_formula=s_formula, spare_value=s_value,
                         spare_nature=_text(ws.cell(r, PART_SPARE_COL + 1).value),
                         spare_source=_text(ws.cell(r, PART_SPARE_COL + 2).value),
                         spare_date=_text(s_date.date() if isinstance(s_date, datetime) else s_date))
        db.add(ServerPricingPart(
            sort_order=r, pn=pn, alias=names.get(("部件库", "G", r)) or names.get(("部件库", "M", r)),
            part_class=_text(ws.cell(r, 2).value), part_subclass=_text(ws.cell(r, 3).value),
            exclusion_flag=None if flag in (None, "0") else flag,
            description=_text(ws.cell(r, 5).value), key_param=_text(ws.cell(r, 6).value),
            price_value=value, price_formula=formula,
            price_type=_text(ws.cell(r, 8).value), price_source=_text(ws.cell(r, 9).value),
            price_date=_text(ws.cell(r, 10).value.date() if isinstance(ws.cell(r, 10).value, datetime)
                             else ws.cell(r, 10).value),
            remark=_text(ws.cell(r, 11).value), price_nature=nature, **spare,
        ))
        count += 1
    stats["parts"] = count

    # CPU对照
    ws = wb["CPU对照"]
    count = 0
    for r in range(2, ws.max_row + 1):
        socket, gen, tier = (_text(ws.cell(r, i).value) for i in (2, 3, 4))
        if not (socket and gen and tier):
            continue
        db.add(ServerPricingCpuMap(sort_order=r, socket=socket, generation=gen, tier=tier,
                                   pn=_text(ws.cell(r, 5).value), qty=_float(ws.cell(r, 6).value)))
        count += 1
    stats["cpu_maps"] = count

    # 标准配置模板
    ws = wb["标准配置模板"]
    count = 0
    for r in range(2, ws.max_row + 1):
        tid = _text(ws.cell(r, 1).value)
        if not tid:
            continue
        formula, value = _split_cell(ws.cell(r, 9).value)
        db.add(ServerPricingTemplate(
            sort_order=r, template_id=tid, form=_text(ws.cell(r, 2).value),
            socket=_text(ws.cell(r, 3).value), base_generation=_text(ws.cell(r, 4).value),
            evidence=_text(ws.cell(r, 5).value), direct_models=_text(ws.cell(r, 6).value),
            unit=_text(ws.cell(r, 7).value), standard_config=_text(ws.cell(r, 8).value),
            base_value=value, base_formula=formula, note=_text(ws.cell(r, 15).value),
        ))
        count += 1
    stats["templates"] = count

    # 标准配置BOM
    ws = wb["标准配置BOM"]
    count = 0
    for r in range(2, ws.max_row + 1):
        tid, pn = _text(ws.cell(r, 1).value), _text(ws.cell(r, 2).value)
        if not (tid and pn):
            continue
        db.add(ServerPricingBom(sort_order=r, template_id=tid, pn=pn, qty=_float(ws.cell(r, 3).value),
                                qty_rule=_text(ws.cell(r, 15).value) if ws.max_column >= 15 else None))
        count += 1
    stats["boms"] = count

    # 整框加总（表头在第 4 行）
    ws = wb["整框加总"]
    count = 0
    for r in range(5, ws.max_row + 1):
        fid = _text(ws.cell(r, 1).value)
        if not fid:
            continue
        formula, value = _split_cell(ws.cell(r, 6).value)
        db.add(ServerPricingFrame(
            sort_order=r, frame_id=fid, node_template=_text(ws.cell(r, 2).value),
            tier=_text(ws.cell(r, 3).value), generation=_text(ws.cell(r, 4).value),
            node_count=_float(ws.cell(r, 5).value), frame_price_value=value,
            frame_price_formula=formula, note=_text(ws.cell(r, 15).value),
        ))
        count += 1
    stats["frames"] = count

    # 字段说明（表头在第 4 行）
    ws = wb["字段说明"]
    count = 0
    for r in range(5, ws.max_row + 1):
        fld = _text(ws.cell(r, 1).value)
        if not fld:
            continue
        db.add(ServerPricingFieldNote(sort_order=r, field=fld, location=_text(ws.cell(r, 2).value),
                                      value_range=_text(ws.cell(r, 3).value),
                                      reason=_text(ws.cell(r, 4).value)))
        count += 1
    stats["field_notes"] = count

    # 品牌系数
    ws = wb["品牌系数"]
    count = 0
    seen = set()
    for r in range(2, ws.max_row + 1):
        mfr = _text(ws.cell(r, 1).value)
        if not mfr or mfr in seen:
            continue
        seen.add(mfr)
        groups = _float(ws.cell(r, 3).value)
        db.add(ServerPricingBrand(sort_order=r, manufacturer=mfr, coefficient=_float(ws.cell(r, 2).value),
                                  comparable_groups=None if groups is None else int(groups),
                                  note=_text(ws.cell(r, 4).value)))
        count += 1
    stats["brands"] = count

    # 设备库
    ws = wb["设备库"]
    cols = {letter: _col_index(letter) for letter in DEVICE_COLUMNS}
    manual_cols = {
        fld: _col_index(letter) for letter, (header, fld) in MANUAL_DEVICE_COLUMNS.items()
        if _text(ws.cell(1, _col_index(letter)).value) == header
    }
    basis_letter, basis_header, _ = GEN_BASIS_COLUMN
    basis_col = _col_index(basis_letter) if _text(ws.cell(1, _col_index(basis_letter)).value) == basis_header else None
    count = 0
    seen_ids = set()
    for r in range(2, ws.max_row + 1):
        model = _text(ws.cell(r, cols["E"]).value)
        if not model:
            continue
        data: Dict[str, Any] = {}
        for letter, fld in DEVICE_COLUMNS.items():
            raw = ws.cell(r, cols[letter]).value
            if isinstance(raw, str) and raw.startswith("="):
                raw = None
            if fld in FLOAT_FIELDS:
                data[fld] = _float(raw)
            elif fld in INT_FIELDS:
                f = _float(raw)
                data[fld] = None if f is None else int(f)
            elif fld in DATE_FIELDS:
                data[fld] = _date(raw)
            else:
                data[fld] = _text(raw)
        if not data.get("manufacturer"):
            continue
        data["tier"] = normalize_tier(data["tier"], data["device_grade"])
        if data["standard_id"] in seen_ids:
            data["standard_id"] = None
        if data["standard_id"]:
            seen_ids.add(data["standard_id"])
        if len(manual_cols) == len(MANUAL_DEVICE_COLUMNS):
            data["image_url"] = _text(ws.cell(r, manual_cols["image_url"]).value)
            if data["standard_id"]:
                cpu_rows[data["standard_id"]] = (_text(ws.cell(r, manual_cols["cpu_pn_override"]).value),
                                                 _float(ws.cell(r, manual_cols["cpu_qty_override"]).value))
        else:
            data["image_url"] = preserved.get((data["manufacturer"], data["model"]))
        data["spec_product_id"], data["spec_match_method"] = preserved_spec.get(data["standard_id"], (None, None))
        data["node_slots"] = preserved_slots.get(data["standard_id"])
        data["chassis_family"], data["chassis_note"] = preserved_chassis.get(data["standard_id"], (None, None))
        if data["standard_id"] in preserved_ids:
            data["id"] = preserved_ids[data["standard_id"]]
        data["generation_basis"] = (_text(ws.cell(r, basis_col).value) if basis_col
                                    else preserved_basis.get((data["manufacturer"], data["model"])))
        db.add(ServerDevice(**data))
        count += 1
    stats["devices"] = count

    db.flush()
    db.execute(text("SELECT setval(pg_get_serial_sequence('server_device', 'id'), "
                    "(SELECT COALESCE(MAX(id), 1) FROM server_device))"))
    stats.update(_import_adjustments(db, wb, cpu_rows, len(manual_cols) == len(MANUAL_DEVICE_COLUMNS)))
    stats["chassis_moved"] = move_chassis_parts(db)
    stats.update(map_specs(db))
    db.commit()
    return stats


def _import_adjustments(db: Session, wb, cpu_rows: Dict[str, tuple], has_cpu_cols: bool) -> Dict[str, int]:
    """型号层调整：「型号配置调整」表替换非 CPU 调整；设备库 BH / BI 列重建 CPU 调整（保留未变项的原因）。"""
    from app.models.server_pricing import ServerDeviceAdjustment
    from app.server_pricing.configuration import IMPORTED_REASON, _is_cpu_adjustment, sync_cpu_adjustments
    from app.server_pricing.engine import PricingContext

    def context():
        q = lambda m: db.query(m).order_by(m.sort_order).all()
        return PricingContext(params=q(ServerPricingParam), parts=q(ServerPricingPart),
                              cpu_maps=q(ServerPricingCpuMap), templates=q(ServerPricingTemplate),
                              boms=q(ServerPricingBom), brands=q(ServerPricingBrand))

    stats = {"adjustments": 0, "adjustments_skipped": 0, "cpu_adjustments": 0}
    devices = {d.standard_id: d for d in db.query(ServerDevice).all() if d.standard_id}
    ctx = context()
    if ADJUST_SHEET in wb.sheetnames:
        for a in db.query(ServerDeviceAdjustment).all():
            if not _is_cpu_adjustment(ctx, a):
                db.delete(a)
        ws = wb[ADJUST_SHEET]
        for r in range(2, ws.max_row + 1):
            sid, action = _text(ws.cell(r, 1).value), _text(ws.cell(r, 2).value)
            if not sid and not action:
                continue
            if sid not in devices or action not in ADJUST_ACTIONS:
                stats["adjustments_skipped"] += 1
                continue
            db.add(ServerDeviceAdjustment(
                standard_id=sid, action=action, pn=_text(ws.cell(r, 3).value),
                new_pn=_text(ws.cell(r, 4).value) if action == "替换" else None,
                qty=_float(ws.cell(r, 5).value) if action in ("改数量", "新增") else None,
                reason=_text(ws.cell(r, 6).value) or IMPORTED_REASON, operator=_text(ws.cell(r, 7).value),
            ))
            stats["adjustments"] += 1
    if has_cpu_cols:
        for sid, d in devices.items():
            pn, qty = cpu_rows.get(sid, (None, None))
            stats["cpu_adjustments"] += sync_cpu_adjustments(db, ctx, d, pn, qty, IMPORTED_REASON)
    db.flush()
    return stats


def ensure_default_params(db: Session) -> int:
    """补齐系统依赖的推算规则参数（旧版工作簿没有）。"""
    present = {n for (n,) in db.query(ServerPricingParam.name).all() if n}
    missing = [p for p in DEFAULT_PARAMS if p[1] not in present]
    if not missing:
        return 0
    last = db.query(ServerPricingParam).order_by(ServerPricingParam.sort_order.desc()).first()
    order = (last.sort_order if last else 0) + 1
    for section, name, label, value, note in missing:
        if not db.query(ServerPricingParam).filter(ServerPricingParam.is_section.is_(True),
                                                   ServerPricingParam.label == section).first():
            db.add(ServerPricingParam(sort_order=order, is_section=True, label=section))
            db.flush()
            order += 1
        db.add(ServerPricingParam(sort_order=order, is_section=False, section=section, name=name,
                                  label=label, value=value, note=note))
        order += 1
    db.flush()
    return len(missing)


def normalize_existing(db: Session) -> Dict[str, int]:
    """存量数据补齐：参数、部件报价性质、档次合并。可重复执行。"""
    stats = {"params_added": ensure_default_params(db), "natures_filled": 0, "tiers_merged": 0}
    for p in db.query(ServerPricingPart).filter(ServerPricingPart.price_nature.is_(None)).all():
        p.price_nature = infer_price_nature(p.price_type, bool(p.price_formula))
        stats["natures_filled"] += 1
    for d in db.query(ServerDevice).all():
        t = normalize_tier(d.tier, d.device_grade)
        if t != d.tier:
            d.tier = t
            stats["tiers_merged"] += 1
    db.flush()
    return stats


def move_chassis_parts(db: Session) -> int:
    """部件库中的刀箱/机箱/JBOD 是整机型号，不是部件：移回设备库，保留原表整数价。"""
    rows = db.query(ServerPricingPart).filter(ServerPricingPart.part_class == "机箱").all()
    if not rows:
        return 0
    existing = {sid for (sid,) in db.query(ServerDevice.standard_id).all() if sid}
    seq = max((s or 0 for (s,) in db.query(ServerDevice.seq_no).all()), default=0)
    for p in rows:
        desc = re.sub(r"\s+", " ", p.description or "").strip()
        manufacturer, _, model = desc.partition(" ")
        price = re.search(r"原表整数价\s*(\d+(?:\.\d+)?)", p.remark or "")
        if p.pn not in existing and model:
            seq += 1
            db.add(ServerDevice(
                seq_no=seq, standard_id=p.pn, manufacturer=manufacturer, model=model,
                machine_class="机框/刀箱", category_3=p.part_subclass, rack_units=_float(
                    (p.key_param or "").upper().replace("U", "")),
                original_price=float(price.group(1)) if price else None, verify_status="待核",
                correction_note="从部件库移回设备库：刀箱/机箱/JBOD 是整机型号，不作部件；原整机价未核",
            ))
        db.delete(p)
    db.flush()
    return len(rows)


def _norm_model(s: Optional[str]) -> str:
    return re.sub(r"[\s\-_/（）()]+", "", (s or "").upper())


AUTO_SPEC_METHODS = {"标准ID", "厂商+型号", "型号"}


def map_specs(db: Session) -> Dict[str, int]:
    """主机设备 → 设备规格库映射：标准ID = product_code，其次 厂商 + 型号。"""
    specs = (db.query(DeviceSpecProduct.id, DeviceSpecProduct.product_code, DeviceSpecProduct.manufacturer,
                      DeviceSpecProduct.model, DeviceSpecProduct.field_count)
             .filter(DeviceSpecProduct.device_category == "主机").all())
    by_code: Dict[str, tuple] = {}
    by_model: Dict[tuple, tuple] = {}
    by_model_only: Dict[str, list] = {}
    for s in specs:
        rank = (s.field_count or 0, s.id)
        if s.product_code:
            cur = by_code.get(s.product_code)
            if cur is None or rank > cur[1]:
                by_code[s.product_code] = (s.id, rank)
        key = (s.manufacturer, _norm_model(s.model))
        cur = by_model.get(key)
        if cur is None or rank > cur[1]:
            by_model[key] = (s.id, rank)
        by_model_only.setdefault(_norm_model(s.model), []).append(s.id)

    stats = {"spec_by_code": 0, "spec_by_model": 0, "spec_unmatched": 0, "spec_kept": 0}
    for d in db.query(ServerDevice).all():
        if d.spec_product_id and d.spec_match_method and d.spec_match_method not in AUTO_SPEC_METHODS:
            stats["spec_kept"] += 1
            continue
        hit = by_code.get(d.standard_id) if d.standard_id else None
        method = "标准ID"
        if hit is None:
            hit = by_model.get((d.manufacturer, _norm_model(d.model)))
            method = "厂商+型号"
        if hit is None:
            only = by_model_only.get(_norm_model(d.model)) or []
            if len(only) == 1:
                hit, method = (only[0], None), "型号"
        if hit is None:
            d.spec_product_id, d.spec_match_method = None, None
            stats["spec_unmatched"] += 1
        else:
            d.spec_product_id, d.spec_match_method = hit[0], method
            stats["spec_by_code" if method == "标准ID" else "spec_by_model"] += 1
    db.flush()
    return stats
