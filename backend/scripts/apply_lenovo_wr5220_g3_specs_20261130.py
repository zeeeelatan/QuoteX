"""WR5220 G3用户PDF补采；原文件名误标已获用户确认，默认预览回滚。"""
import sys,json,argparse,hashlib,shutil
from pathlib import Path
from datetime import datetime
sys.path.insert(0,str(Path(__file__).parent))
from rebuild_oracle_configs_20261129 import context,dump
from app.database import SessionLocal
from app.models import server_pricing as m
from app.models.device_spec import DeviceSpecProduct,DeviceSpecField
from app.device_spec_files import resolve_pdf
ROOT=Path(__file__).resolve().parents[2]
DATA=Path(__file__).parent/'data/lenovo_wr5220_g3_specs_20261130.json'
def run(apply=False):
 data=json.loads(DATA.read_text());pdf=ROOT/'pilot/问天 WR3220 G3.pdf'
 assert hashlib.sha256(pdf.read_bytes()).hexdigest()==data['sha256']
 name='lenovo/WR5220_G3_guide_20261127.pdf';dest=ROOT/'data/device_specs/pdfs'/name
 audit={'status':'preview','source':str(pdf),'source_filename_mismatch':'正文WR5220 G3，用户确认按正文补入','sha256':data['sha256'],'fields':data['fields']}
 with SessionLocal() as db:
  d=db.query(m.ServerDevice).filter_by(standard_id='LNV-H0290').with_for_update().one()
  assert d.model=='问天 WR5220 G3' and d.spec_product_id==272 and d.memory_slots==24
  sp=db.query(DeviceSpecProduct).filter_by(id=272).with_for_update().one()
  assert sp.model=='WR5220 G3' and sp.field_count==27
  others={x.id:dump(x) for x in db.query(m.ServerDevice).filter(m.ServerDevice.id!=d.id).all()}
  audit['before']={'device':dump(d),'spec':dump(sp),'fields':[dump(f) for f in sp.fields],'price':context(db).compute_device(d,with_lines=True)}
  # Retain product identity and original URL; audit preserves every replaced field.
  sp.fields.clear();db.flush()
  for i,f in enumerate(data['fields']):
   sp.fields.append(DeviceSpecField(section=f"产品指南 · PDF第{f['page']}页（2026-11-30补采）",field_name=f['name'],field_value=f['value'],sort_order=i))
  sp.field_count=len(sp.fields);sp.batch='联想本地PDF补采_20261130';sp.source='用户提供产品指南';sp.collection_result='已提取'
  sp.collect_date='2026-11-30';sp.channel_type='用户提供原厂文档';sp.site='联想产品指南（用户提供PDF）'
  sp.channel_note='原文件名WR3220 G3误标；用户确认正文WR5220 G3，机器类型7D8Y。更新历史至2026-11-27。'
  sp.pdf_filename=name
  sp.remark='本轮依据归档PDF；page_url保留历史官网线索，未重新核验。常规与特殊扩展分别记录；P22内存频率旧文与P12/23差异保留。生命周期/实际BOM待核。旧27字段已逐项与本PDF核对并保留，新增配置限制与选件原文。'
  d.spec_match_method='型号及机器类型核实/本地PDF补采';d.memory_slots=32;d.max_drives=40;d.cpu_sockets=2;d.rack_units=2;d.cpu_tdp=385
  d.generation_basis='产品指南核实（支持SPR/EMR，定价基准SPR）'
  d.official_definition='2U双路x86机架服务器；第四代/第五代Intel Xeon Scalable；机器类型7D8Y'
  d.verify_status='规格已补采/配置组合待核'
  d.chassis_family='SFF/LFF及特殊扩展方案'
  d.chassis_note='常规SFF40盘=前24+中8+后8；LFF20盘=前12+中4+后4；M.2另计。45盘/48 E3.S等特殊方案单列，不默认参与满配。385W需液冷；中置盘限制CPU功耗且不支持GPU。'
  d.correction_note=(d.correction_note or '')+'；2026-11-30按用户确认的WR5220 G3产品指南补采：原文件名WR3220 G3误标，正文机器类型7D8Y；内存槽24→32，CPU TDP225→条件上限385W（风冷350W）。常规盘位40保持，特殊扩展单列。平台支持SPR及EMR，保留SPR定价基准。现有模板/实际BOM兼容性及扩展成本待核，非厂商认证满配。生命周期推算不变；本轮证据以关联PDF为准。'
  db.flush();after=context(db).compute_device(d,with_lines=True)
  assert sum(l['full_qty'] for l in after['config_lines'] if l['part_class']=='内存')==32
  assert d.template_id==audit['before']['device']['template_id'] and d.original_price==audit['before']['device']['original_price']
  assert all(dump(db.get(m.ServerDevice,k))==v for k,v in others.items())
  audit['after']={'device':dump(d),'spec':dump(sp),'price':after};audit['other_devices_unchanged']=len(others)
  path=ROOT/'docs/数据纠偏记录'/('Lenovo_WR5220_G3_specs_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json')
  path.write_text(json.dumps(audit,ensure_ascii=False,indent=2,default=str))
  if apply:
   dest.parent.mkdir(parents=True,exist_ok=True)
   if dest.exists():assert hashlib.sha256(dest.read_bytes()).hexdigest()==data['sha256']
   else:shutil.copy2(pdf,dest)
   assert resolve_pdf(name)==dest.resolve()
   db.commit();audit['status']='applied';path.write_text(json.dumps(audit,ensure_ascii=False,indent=2,default=str))
  else:db.rollback()
 print(json.dumps({'status':audit['status'],'spec_id':272,'fields':audit['after']['spec']['field_count'],'audit':str(path),'other_devices_unchanged':audit['other_devices_unchanged'],'memory_slots':32,'max_drives':40,'cpu_tdp_conditional_max':385},ensure_ascii=False))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--apply',action='store_true');run(p.parse_args().apply)
