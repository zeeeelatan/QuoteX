"""首批纠偏及全主机库只读筛查。默认预览，--apply 事务写入两个核实型号。
在 backend 下运行：venv/bin/python scripts/review_server_first_pass_20261128.py --out /path/review.json [--apply]
运行前请保留完整数据库备份。报告含首批变更前值及价格明细。原始规格文本不覆盖。
"""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.server_pricing.first_pass_review import FIELD, TARGETS, plan, read_profile, comparison
from app.server_pricing.cpu_generation import classify
from app.server_pricing.spec_extract import extract


def run(db, out, apply=False):
    from app.models import server_pricing as m
    from app.models.device_spec import DeviceSpecField, DeviceSpecProduct
    from app.server_pricing.engine import PricingContext
    ctx = PricingContext(**{key: db.query(cls).order_by(cls.id).all() for key, cls in [
        ('params', m.ServerPricingParam), ('parts', m.ServerPricingPart), ('cpu_maps', m.ServerPricingCpuMap),
        ('templates', m.ServerPricingTemplate), ('boms', m.ServerPricingBom), ('brands', m.ServerPricingBrand),
        ('adjustments', m.ServerDeviceAdjustment)]})
    devices = db.query(m.ServerDevice).order_by(m.ServerDevice.id).all()
    specs = {s.id: s for s in db.query(DeviceSpecProduct).all()}
    report = {'status': 'preview', 'scanned': len(devices), 'issues': [], 'changes': []}
    proposed = {}
    targets = {}
    for d in devices:
        s = specs.get(d.spec_product_id)
        fs = [(f.field_name, f.field_value) for f in s.fields if f.field_name != FIELD] if s else []
        issues = []
        if not s:
            issues.append('缺少规格映射')
        else:
            if d.series and s.series and d.series != s.series:
                issues.append('设备库与规格库系列冲突，需核实身份')
            gen, evidence, strong = classify(fs)
            if strong and gen != d.generation:
                issues.append({'代际待核实': [d.generation, gen], 'evidence': evidence})
            facts = extract(fs)
            if facts.max_drives is not None and facts.max_drives != d.max_drives:
                issues.append({'盘位待核实': [d.max_drives, facts.max_drives], 'evidence': facts.evidence.get('最大盘位')})
            if read_profile(s.fields) is None:
                issues.append('未完成结构化机器类型及分盘型核验')
        if issues:
            report['issues'].append({'standard_id': d.standard_id, 'model': d.model, 'issues': issues})
        p = plan(d)
        if not p:
            continue
        if s is None:
            raise ValueError('首批型号规格缺失，停止')
        before = ctx.compute_device(d, with_lines=True)
        # SQLAlchemy实体不能浅拷贝后setattr，使用独立普通对象测算。
        from types import SimpleNamespace
        simulated = SimpleNamespace(**{c.name: getattr(d, c.name) for c in d.__table__.columns})
        for k, v in p['patch'].items():
            setattr(simulated, k, v)
        after = ctx.compute_device(simulated, with_lines=True)
        if after['corrected_price'] is None or after.get('warnings'):
            raise ValueError(f'{d.standard_id} 修正后计价有警告或缺项，停止并人工核对')
        p.update(price_before=before, price_after=after,
                 profile_before=[{'id': f.id, 'value': f.field_value} for f in s.fields if f.field_name == FIELD])
        report['changes'].append(p)
        proposed[d.standard_id] = after
        targets[d.standard_id] = (d, s, p)
    if set(targets) != set(TARGETS):
        raise ValueError('首批型号不完整，停止写入')
    report['comparison'] = comparison(proposed['LNV-H0010'], proposed['LNV-H0011'])
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        raise ValueError('报告已存在，请使用新路径以保留变更前快照')
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str))
    if apply:
        for d, s, p in targets.values():
            for k, v in p['patch'].items():
                setattr(d, k, v)
            matches = [f for f in s.fields if f.field_name == FIELD]
            if len(matches) > 1:
                raise ValueError('存在重复核验字段，停止')
            f = matches[0] if matches else DeviceSpecField(section='第一轮纠偏', field_name=FIELD,
                       sort_order=max([x.sort_order or 0 for x in s.fields] + [0]) + 1)
            f.field_value = json.dumps(p['profile'], ensure_ascii=False)
            if not matches:
                s.fields.append(f)
            s.field_count = len(s.fields)
        db.flush()
        for d, _, p in targets.values():
            if ctx.compute_device(d)['corrected_price'] != p['price_after']['corrected_price']:
                raise ValueError('事务内复算与预览不一致，停止')
        db.commit()
        report['status'] = 'applied'
        out.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str))
    return report


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--out', type=Path, required=True)
    args = ap.parse_args()
    from app.database import SessionLocal
    with SessionLocal() as db:
        try:
            result = run(db, args.out, args.apply)
            print(json.dumps({k: result[k] for k in ('status', 'scanned', 'comparison')}, ensure_ascii=False))
        except Exception:
            db.rollback()
            raise
