"""按用户要求，清理最近30型号官方补采后的历史规格；默认预览。"""
import argparse,json,sys
from pathlib import Path
from datetime import datetime
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.database import SessionLocal
from app.models.server_pricing import ServerDevice
from app.models.device_spec import DeviceSpecProduct
SECTION='Oracle官方批量补采（2026-11-29）'
NOTE='以2026-11-29官方补采为准；历史规格字段已按用户要求移除，变更快照保留；规格上限不等于实际配置。'
def dump(obj):return {c.name:getattr(obj,c.name) for c in obj.__table__.columns}
def run(apply):
 rows=json.loads((Path(__file__).parent/'data/oracle_specs_20261129.json').read_text())
 report={'status':'preview','changes':[]}
 path=Path(__file__).resolve().parents[2]/'docs/数据纠偏记录'/('Oracle_30models_remove_legacy_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json')
 with SessionLocal() as db:
  for r in rows:
   d=db.query(ServerDevice).filter_by(standard_id=r['standard_id']).with_for_update().one()
   s=db.query(DeviceSpecProduct).filter_by(id=r['spec_id']).with_for_update().one()
   assert d.model==s.model==r['model'] and d.spec_product_id==s.id
   official=[f for f in s.fields if f.section==SECTION]
   legacy=[f for f in s.fields if f.field_name.startswith('历史采集（版本待核）·') and (f.section or '').startswith('历史采集')]
   assert len(official)>=9 and len(official)+len(legacy)==len(s.fields)
   before={'spec':dump(s),'fields':[dump(f) for f in s.fields]}
   for f in legacy:s.fields.remove(f)
   s.field_count=len(s.fields);s.channel_note=NOTE
   db.flush()
   assert {f.id:f.field_value for f in s.fields}=={f.id:f.field_value for f in official}
   report['changes'].append({'standard_id':d.standard_id,'model':d.model,'deleted_count':len(legacy),'before':before,'after':{'spec':dump(s),'fields':[dump(f) for f in s.fields]}})
  path.write_text(json.dumps(report,ensure_ascii=False,indent=2,default=str))
  if apply:
   db.commit();report['status']='applied';path.write_text(json.dumps(report,ensure_ascii=False,indent=2,default=str))
  else:db.rollback()
 print(json.dumps({'status':report['status'],'models':len(rows),'deleted_fields':sum(c['deleted_count'] for c in report['changes']),'retained_fields':sum(len(c['after']['fields']) for c in report['changes']),'audit':str(path)},ensure_ascii=False))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--apply',action='store_true');run(p.parse_args().apply)
