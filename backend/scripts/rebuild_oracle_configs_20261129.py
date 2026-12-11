"""30型号官方规格驱动的独立标准配置；预览默认回滚，--apply提交。"""
import argparse,json,sys
from pathlib import Path
from datetime import datetime
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.database import SessionLocal
from app.models import server_pricing as m
from app.models.device_spec import DeviceSpecProduct,DeviceSpecField
from app.server_pricing.engine import PricingContext
DATA=Path(__file__).parent/'data/oracle_configs_20261129.json'
def dump(x):return {c.name:getattr(x,c.name) for c in x.__table__.columns}
def context(db):
 return PricingContext(**{k:db.query(getattr(m,'Server'+v)).all() for k,v in [('params','PricingParam'),('parts','PricingPart'),('cpu_maps','PricingCpuMap'),('templates','PricingTemplate'),('boms','PricingBom'),('brands','PricingBrand'),('adjustments','DeviceAdjustment')]})
def run(apply):
 rows=json.loads(DATA.read_text());report={'status':'preview','changes':[],'created':[]}
 path=Path(__file__).resolve().parents[2]/'docs/数据纠偏记录'/('Oracle_configuration_rebuild_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json')
 with SessionLocal() as db:
  oldctx=context(db)
  for r in rows:
   d=db.query(m.ServerDevice).filter_by(standard_id=r['standard_id']).with_for_update().one();s=db.get(DeviceSpecProduct,r['spec_id'])
   assert d.model==r['model'] and d.spec_product_id==s.id
   assert not db.query(m.ServerDeviceAdjustment).filter_by(standard_id=d.standard_id).count(),'存在用户型号配置，需单独迁移'
   before={'device':dump(d),'price':oldctx.compute_device(d,with_lines=True),'spec':dump(s),'fields':[dump(f) for f in s.fields]}
   # 不覆盖其他设备共享模板、CPU对照或部件，所有因子按型号独立命名。
   tid=r['template_id'];assert not db.query(m.ServerPricingTemplate).filter_by(template_id=tid).count(),'目标模板已存在，禁止覆盖'
   cpu_pn='SUN-'+r['model'].replace('Sun Fire ','').replace(' ','-')+'-CPU'
   def part(pn,cls,sub,desc):
    assert not db.query(m.ServerPricingPart).filter_by(pn=pn).count()
    x=m.ServerPricingPart(pn=pn,part_class=cls,part_subclass=sub,description=desc,price_nature='待采集',price_source='；'.join(r['sources']),price_date='2026-11-29',remark='内部配置因子编码，非原厂PN；价格留空，禁止原台账倒推。')
    db.add(x);db.flush();report['created'].append({'table':x.__tablename__,'row':dump(x)})
   part(cpu_pn,'CPU','型号兼容处理器',r['processor']+'；具体SKU/兼容PN待选，非已安装CPU')
   tpl=m.ServerPricingTemplate(template_id=tid,form=r['definition'],socket=r['socket'],base_generation=r['generation'],evidence='官方规格/价格待采',direct_models=r['model'],unit='整机（双SC）' if r['node_slots'] else '台',standard_config=r['standard_config'],base_value=None,base_formula=None,note=r['base_description']+' '+r['note'])
   db.add(tpl)
   cpumap=m.ServerPricingCpuMap(socket=r['socket'],generation=r['generation'],tier='标准',pn=cpu_pn,qty=r['cpu']);db.add(cpumap)
   for line in r['lines']:
    pn=cpu_pn.rsplit('-',1)[0]+'-'+line['code'];part(pn,line['cls'],line['sub'],line['description'])
    b=m.ServerPricingBom(template_id=tid,pn=pn,qty=line['qty'],qty_rule='满配:'+str(line['full']));db.add(b);db.flush();report['created'].append({'table':b.__tablename__,'row':dump(b)})
   db.flush()
   for x in [tpl,cpumap]:report['created'].append({'table':x.__tablename__,'row':dump(x)})
   for k in ['template_id','generation','machine_class','rack_units','memory_slots','max_drives','node_slots']:setattr(d,k,r[k])
   d.cpu_sockets=r['cpu'];d.tier='标准';d.generation_basis='补采核实';d.official_definition=r['definition'];d.verify_status='配置已重建/待价'
   d.correction_note='2026-11-29按官方规格重建项目标准配置；替代旧通用模板，原台账价仅参考。'+r['note']
   s.channel_note='以官方补采为规格依据；项目标准配置与原厂规格上限分开；部件/底座单价待采。'
   s.remark=r['definition']+'。'+r['note']
   section='官方规格驱动的项目配置（2026-11-29）'
   for i,(name,value) in enumerate([('项目标准配置',r['standard_config']),('专用底座范围',r['base_description']),('配置与计价依据',r['note'])],200):s.fields.append(DeviceSpecField(section=section,field_name=name,field_value=value,sort_order=i))
   if r['node_slots']:
    for f in s.fields:
     if f.field_name=='型号身份与盘位核验':
      v=json.loads(f.field_value);v['identity']['scope']='本项目按初代ODA双SC整机硬件计价；不含数据库授权；单SC不能直接套整机价'
      v['pending']=['兼容部件PN及单价','客户实际配置','软件授权与支持服务另计'];f.field_value=json.dumps(v,ensure_ascii=False)
     elif f.field_name=='核验范围及待补':f.field_value='本项目配置单位已定为双SC整机硬件；部件PN、单价及客户实际配置仍待核。'
     elif f.field_name=='计价适用范围':f.field_value=r['note']
    s.fields.append(DeviceSpecField(section=section,field_name='整机高度依据',field_value='175.1mm，按4U归类（单位换算）；https://docs.oracle.com/cd/E39153_01/doc.21/b66175/z400092a1045188.html',sort_order=210))
   s.field_count=len(s.fields);db.flush()
   assert d.original_price==before['device']['original_price']
   report['changes'].append({'standard_id':d.standard_id,'before':before,'after':{'device':dump(d),'spec':dump(s),'fields':[dump(f) for f in s.fields]}})
  ctx=context(db)
  for c in report['changes']:
   d=db.query(m.ServerDevice).filter_by(standard_id=c['standard_id']).one();o=ctx.compute_device(d,with_lines=True)
   assert o['corrected_price'] is None and o['confidence']=='D'
   assert all(x['qty']<=x['full_qty'] for x in o['config_lines'])
   assert sum(x['full_qty'] for x in o['config_lines'] if x['part_class']=='内存')<=d.memory_slots
   assert sum(x['full_qty'] for x in o['config_lines'] if x['part_class']=='硬盘')<=d.max_drives
   c['after']['price']=o
  path.write_text(json.dumps(report,ensure_ascii=False,indent=2,default=str))
  if apply:
   db.commit();report['status']='applied';path.write_text(json.dumps(report,ensure_ascii=False,indent=2,default=str))
  else:db.rollback()
 print(json.dumps({'status':report['status'],'models':len(rows),'created_records':len(report['created']),'audit':str(path)},ensure_ascii=False))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--apply',action='store_true');run(p.parse_args().apply)
