"""用户授权的Oracle/Sun人工价格赋值。默认预览回滚；--apply事务提交并留审计。"""
import json,argparse,sys
from pathlib import Path
from datetime import datetime
sys.path.insert(0,str(Path(__file__).parent))
from rebuild_oracle_configs_20261129 import context,dump
from app.database import SessionLocal
from app.models import server_pricing as m
from app.models.device_spec import DeviceSpecProduct
from app.server_pricing.configuration import quote_price
DATA=Path(__file__).parent/'data/oracle_manual_prices_20261130.json'
def run(apply=False):
 data=json.loads(DATA.read_text());wanted=[x for x in data['lines'] if x['row'][0]!='原有'];assert len(wanted)==140
 audit={'status':'preview','policy':data['manual_policy'],'parts':[],'models':[]};out=Path(__file__).resolve().parents[2]/'docs/数据纠偏记录'/('Oracle_manual_prices_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json')
 with SessionLocal() as db:
  ctx=context(db)
  ds={d.model.replace('Sun Fire ',''):d for d in db.query(m.ServerDevice).filter(m.ServerDevice.standard_id.in_([x['id'] for x in data['models']])).with_for_update().all()};assert len(ds)==36
  # Confirm every original price/quantity is still the audited snapshot before updating.
  for name,d in ds.items():
   current=ctx.compute_device(d,with_lines=True);by_pn={l['pn']:l for l in current['config_lines']}
   assert not db.query(m.ServerDeviceAdjustment).filter_by(standard_id=d.standard_id).count(),'用户有型号配置调整，停止覆盖'
   for x in [a for a in data['lines'] if a['row'][1]==name]:
    r=x['row'];line=by_pn[r[3]]
    assert (line['qty'],line['full_qty'],line['unit_price'])==(r[5],r[6],r[7]),('数据已变更',name,r[3])
   t=db.query(m.ServerPricingTemplate).filter_by(template_id=d.template_id).one();sp=db.get(DeviceSpecProduct,d.spec_product_id)
   audit['models'].append({'name':name,'before':{'device':dump(d),'template':dump(t),'spec':dump(sp),'fields':[dump(f) for f in sp.fields],'price':current}})
  for x in wanted:
   r=x['row'];p=db.query(m.ServerPricingPart).filter_by(pn=r[3]).with_for_update().one();assert p.pn.startswith('SUN-') and ctx.part_price(p.pn) is None
   before=dump(p);v=x['value'];assert isinstance(v,(int,float)) and v>0
   p.price_value=v;p.price_formula=None;p.price_nature='人工指定';p.price_type='新品等效成本估算';p.price_date='2026-11-30'
   p.description=r[4]+'【人工计价，兼容PN待核】' if r[2]!='平台差额' else r[4]+'【人工估算】'
   p.price_source='2026-11-30用户授权人工赋值；'+r[9]+'；依据：'+r[11]
   p.remark='原缺项'+r[0]+'；'+r[10]+'；审核计算式：'+str(x['formula'] or v)+'；公式中参数快照见 backend/scripts/data/oracle_manual_prices_20261130.json。此为固定人工价，非原厂报价或已核采购PN；实采后替换。'
   audit['parts'].append({'pn':p.pn,'before':before,'after':dump(p)})
  for a in audit['models']:
   name=a['name'];d=ds[name];t=db.query(m.ServerPricingTemplate).filter_by(template_id=d.template_id).one();sp=db.get(DeviceSpecProduct,d.spec_product_id)
   selected=[x['row'] for x in data['lines'] if x['row'][1]==name and x['row'][2]!='平台差额' and x['row'][3]!='底座']
   conf='项目标准配置（非原厂唯一标配）：'+'；'.join(f"{r[5]:g}×{r[4]}" for r in selected)+'。满配数量沿用各项已核上限；候选兼容性须按机器修订版确认。'
   d.verify_status='人工估价/待实采校准';d.correction_note='2026-11-30用户授权人工赋值。原台账不参与；所有缺价补为有依据的人工估价，具体兼容PN仍待核。'
   t.evidence='官方规格/人工估价';t.standard_config=conf;t.note=(t.note or '')+'；2026-11-30平台净差额已人工赋值，所有底座增量为专家预算，非供应商已核报价。'
   for f in sp.fields:
    if f.field_name=='项目标准配置':f.field_value=conf
    elif f.field_name=='专用底座范围':f.field_value=t.note
    elif f.field_name=='配置与计价依据':f.field_value=d.correction_note
   sp.channel_note='规格来源仍为官方；项目价格已人工估算，价格/兼容PN待实采校准。'
  db.flush();ctx=context(db)
  for a in audit['models']:
   d=ds[a['name']];o=ctx.compute_device(d,with_lines=True)
   assert o['corrected_price'] is not None and o['full_price'] is not None
   assert o['full_price']>=o['corrected_price']
   assert d.original_price==a['before']['device']['original_price']
   for l in o['config_lines']:assert l['unit_price'] is not None and l['qty']<=l['full_qty']
   expected=sum(x['value']*x['row'][5] for x in data['lines'] if x['row'][1]==a['name'])
   assert abs(o['anchor_price']-expected)<.01,(a['name'],o['anchor_price'],expected)
   a['after']={'device':dump(d),'price':o}
  d=ds['X4540'];o=ctx.compute_device(d,with_lines=True);q=quote_price(ctx,d,adjustments=[{'action':'改数量','pn':'SUN-X4540-HDD','qty':14,'reason':'用户实际14盘验证'}]);disk=next(l for l in o['config_lines'] if l['pn']=='SUN-X4540-HDD')
  assert next(l for l in q['lines'] if l['pn']==disk['pn'])['qty']==14
  assert disk['qty']==12
  audit['actual_trial']={'model':'X4540','std_qty':12,'actual_qty':14,'disk_unit_price':disk['unit_price'],'standard_anchor':o['anchor_price'],'trial':q}
  out.write_text(json.dumps(audit,ensure_ascii=False,indent=2,default=str))
  if apply:db.commit();audit['status']='applied';out.write_text(json.dumps(audit,ensure_ascii=False,indent=2,default=str))
  else:db.rollback()
 print(json.dumps({'status':audit['status'],'parts':len(audit['parts']),'models':len(ds),'audit':str(out)},ensure_ascii=False))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--apply',action='store_true');run(p.parse_args().apply)
