"""Oracle缺失关联规格批量补采；默认事务回滚预览，--apply提交。数据来自同目录data清单。"""
import argparse,json,sys
from pathlib import Path
from datetime import datetime
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.database import SessionLocal
from app.models import server_pricing as m
from app.models.device_spec import DeviceSpecProduct,DeviceSpecField
from app.server_pricing.engine import PricingContext
SECTION='Oracle官方批量补采（2026-11-29）'
DATA=Path(__file__).parent/'data/oracle_specs_20261129.json'
def dump(x):return {c.name:getattr(x,c.name) for c in x.__table__.columns}
def run(apply=False):
 rows=json.loads(DATA.read_text());report={'status':'preview','changes':[]}
 folder=Path(__file__).resolve().parents[2]/'docs/数据纠偏记录';folder.mkdir(exist_ok=True)
 path=folder/('Oracle_30models_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json')
 with SessionLocal() as db:
  ctx=PricingContext(**{k:db.query(getattr(m,'Server'+v)).all() for k,v in [('params','PricingParam'),('parts','PricingPart'),('cpu_maps','PricingCpuMap'),('templates','PricingTemplate'),('boms','PricingBom'),('brands','PricingBrand'),('adjustments','DeviceAdjustment')]})
  report['database']=db.get_bind().url.database
  report['before_unlinked']=db.query(m.ServerDevice).filter(m.ServerDevice.spec_product_id.is_(None)).count()
  for r in rows:
   d=db.query(m.ServerDevice).filter_by(standard_id=r['standard_id']).with_for_update().one()
   s=db.query(DeviceSpecProduct).filter_by(id=r['spec_id']).with_for_update().one()
   assert d.model==r['model'] and s.model in [r['model'],r['model'].replace('Sun Fire ','')]
   assert d.spec_product_id in [None,s.id]
   assert not db.query(m.ServerDevice).filter(m.ServerDevice.spec_product_id==s.id,m.ServerDevice.id!=d.id).count()
   before={'device':dump(d),'spec':dump(s),'fields':[dump(f) for f in s.fields],'price':ctx.compute_device(d)}
   note='2026-11-29 Oracle官方批量补采：'+r['pending']+' 原台账整机价仅供参考；本次未校准配置模板及部件单价，当前试算价不是已核实实际BOM价格。'
   fields=[('产品型号',r['model']),('处理器',r['processor']),('内存',r['memory']),('硬盘与配置约束',r['drives']),('扩展与供电',r['io']),('核验范围及待补',r['pending']),('官方来源','\n'.join(r['sources'])),('计价适用范围',note)]
   if 'rack_units' in r['patch']:fields.append(('机架高度',str(r['patch']['rack_units'])+'U'))
   # 复杂布局写明条件；不将互斥配置拼成一套最大配置。
   profile={'identity':{'series':'Sun Fire','model':r['model'],'machine_types':[],'generation':r['processor'],'scope':'仅该型号及指定手册版本；机器类型编码待核'},'drive_options':r['drive_options'], 'source':r['sources'][0],'sources':r['sources'],'source_grade':'A：原厂技术手册','document_version':'以各官方URL版本为准；2026-11-29补采','pricing_note':r['drives'],'pending':[r['pending']]}
   fields.append(('型号身份与盘位核验',json.dumps(profile,ensure_ascii=False)))
   for f in s.fields:
    if f.section!=SECTION and not f.field_name.startswith('历史采集（版本待核）·'):
     f.section='历史采集（旧来源及版本，见变更快照）';f.field_name='历史采集（版本待核）·'+f.field_name
   for i,(name,value) in enumerate(fields,100):
    matches=[f for f in s.fields if f.section==SECTION and f.field_name==name];assert len(matches)<=1
    if matches:matches[0].field_value=value
    else:s.fields.append(DeviceSpecField(section=SECTION,field_name=name,field_value=value,sort_order=i))
   s.series='Sun Fire';s.model=r['model'];s.product_code=r['standard_id'];s.collection_result='已提取';s.site='Oracle官方文档';s.page_url=r['sources'][0];s.collect_date='2026-11-29';s.channel_type='厂商手册';s.channel_note='按型号核实，历史字段保留；规格上限不等于实际配置';s.field_count=len(s.fields)
   s.remark='已关联当前X86主机；历史移出设备库说明失效。'+r['pending']
   d.spec_product_id=s.id;d.spec_match_method='人工核实';d.source_url=r['sources'][0]
   for key,value in r['patch'].items():
    assert key in d.__table__.columns
    setattr(d,key,value)
   d.verify_status='部分核实' if r['standard_id']=='ORAC-H0171' else '补采核实'
   if note not in (d.correction_note or ''):d.correction_note='；'.join(filter(None,[d.correction_note,note]))
   db.flush();after=ctx.compute_device(d)
   assert after.get('corrected_price') is not None
   assert d.original_price==before['device']['original_price'] and d.template_id==before['device']['template_id']
   report['changes'].append({'standard_id':d.standard_id,'sources':r['sources'],'pending':r['pending'],'before':before,'after':{'device':dump(d),'spec':dump(s),'fields':[dump(f) for f in s.fields],'price':after}})
  report['after_unlinked']=db.query(m.ServerDevice).filter(m.ServerDevice.spec_product_id.is_(None)).count()
  path.write_text(json.dumps(report,ensure_ascii=False,indent=2,default=str))
  if apply:
   db.commit();report['status']='applied';path.write_text(json.dumps(report,ensure_ascii=False,indent=2,default=str))
  else:db.rollback()
 print(json.dumps({'status':report['status'],'database':report['database'],'audit':str(path),'unlinked':[report['before_unlinked'],report['after_unlinked']],'changes':[{'id':c['standard_id'],'model':c['after']['device']['model'],'old':[c['before']['device'].get(k) for k in ['cpu_sockets','memory_slots','max_drives','rack_units']],'new':[c['after']['device'].get(k) for k in ['cpu_sockets','memory_slots','max_drives','rack_units']],'price_before':c['before']['price'].get('corrected_price'),'price_after':c['after']['price'].get('corrected_price')} for c in report['changes']]},ensure_ascii=False))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--apply',action='store_true');run(p.parse_args().apply)
