"""用户指定第三方页面补采；保留条件上限，默认事务回滚预览。"""
import sys,json,argparse
from pathlib import Path
from datetime import datetime
sys.path.insert(0,str(Path(__file__).parent))
from rebuild_oracle_configs_20261129 import context,dump
from app.database import SessionLocal
from app.models import server_pricing as m
from app.models.device_spec import DeviceSpecProduct,DeviceSpecField
ROOT=Path(__file__).resolve().parents[2]
def run(apply=False):
 data=json.loads((Path(__file__).parent/'data/lenovo_wr5228_g3_specs_20261130.json').read_text())
 audit={'status':'preview','source':data,'collected_at':'2026-11-30'}
 with SessionLocal() as db:
  d=db.query(m.ServerDevice).filter_by(standard_id='LNV-H0325').with_for_update().one()
  assert d.model=='问天 WR5228 G3' and d.spec_product_id is None
  assert not db.query(DeviceSpecProduct).filter(DeviceSpecProduct.model.in_(['WR5228 G3','问天 WR5228 G3'])).count()
  audit['before']={'device':dump(d),'price':context(db).compute_device(d,with_lines=True)}
  others={x.id:dump(x) for x in db.query(m.ServerDevice).filter(m.ServerDevice.id!=d.id)}
  sp=DeviceSpecProduct(batch='联想网页补采_20261130',source='用户指定第三方产品页',product_code=d.standard_id,manufacturer=d.manufacturer,series='问天',model=d.model,device_category='主机',collection_result='已提取',site='北京乾行捷通科技有限公司',page_url=data['url'],collect_date='2026-11-30',channel_type='第三方产品介绍',channel_note='有条件扩展参数；正文一处混入WR5220 G3，机器类型及组合矩阵待原厂核验。',remark='Chrome读取可见产品表，未取得原厂PDF；45盘/36 NVMe/48 E3.S不作为默认满配。原始24前置盘口径暂保留为历史占位。')
  for i,f in enumerate(data['fields']):sp.fields.append(DeviceSpecField(section='第三方产品介绍/规格表（2026-11-30）',field_name=f['name'],field_value=f['value'],sort_order=i))
  sp.field_count=len(sp.fields);db.add(sp);db.flush()
  d.spec_product_id=sp.id;d.spec_match_method='型号精确匹配/第三方网页补采'
  d.cpu_tdp=385;d.memory_slots=32;d.cpu_sockets=2;d.rack_units=2
  d.verify_status='第三方规格补采/待原厂核验'
  d.generation_basis='第三方页面支持SPR/EMR，定价保留SPR'
  d.official_definition='2U双路x86机架服务器（第三方页面，待原厂核验）'
  d.chassis_family='多种盘型及条件扩展方案待核'
  d.chassis_note='页面45个2.5/20个3.5/36 NVMe/48 E3.S属不同条件上限，缺分区/背板矩阵；max_drives=24仅历史前置盘定价占位，非已核整机上限。'
  d.correction_note=(d.correction_note or '')+'；2026-11-30用户指定乾行捷通WR5228 G3页面补采：CPU TDP风冷350W/液冷385W，标量记录条件最高385W。32槽/双CPU/2U复核；45盘/48 E3.S等条件规格单列，暂不改历史24盘定价数量。正文一处混用WR5220 G3，机器类型、背板、PN及生命周期仍待核；未沿用WR5220规格作为型号认证。'
  db.flush();after=context(db).compute_device(d,with_lines=True)
  assert d.max_drives==audit['before']['device']['max_drives'] and d.template_id==audit['before']['device']['template_id'] and d.original_price==audit['before']['device']['original_price']
  assert all(dump(db.get(m.ServerDevice,k))==v for k,v in others.items())
  audit['after']={'device':dump(d),'spec':dump(sp),'price':after};audit['other_devices_unchanged']=len(others)
  path=ROOT/'docs/数据纠偏记录'/('Lenovo_WR5228_G3_specs_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json')
  path.write_text(json.dumps(audit,ensure_ascii=False,indent=2,default=str))
  if apply:db.commit();audit['status']='applied';path.write_text(json.dumps(audit,ensure_ascii=False,indent=2,default=str))
  else:db.rollback()
 print(json.dumps({'status':audit['status'],'spec_id':audit['after']['spec']['id'],'fields':len(data['fields']),'audit':str(path)},ensure_ascii=False))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--apply',action='store_true');run(p.parse_args().apply)
