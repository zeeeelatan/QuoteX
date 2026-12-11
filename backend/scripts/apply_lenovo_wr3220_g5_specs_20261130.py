"""WR3220 G5用户PDF补采；按正文精确匹配用户目标，默认预览回滚。"""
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
DATA=Path(__file__).parent/'data/lenovo_wr3220_g5_specs_20261130.json'
def run(apply=False):
 data=json.loads(DATA.read_text());pdf=ROOT/'pilot/问天 WR5220 G5.pdf'
 assert hashlib.sha256(pdf.read_bytes()).hexdigest()==data['sha256']
 name='lenovo/WR3220_G5_guide_20260628.pdf';dest=ROOT/'data/device_specs/pdfs'/name
 audit={'status':'preview','source':str(pdf),'source_filename_mismatch':'实际文件名WR5220 G5，正文WR3220 G5与用户目标一致','sha256':data['sha256'],'fields':data['fields']}
 with SessionLocal() as db:
  d=db.query(m.ServerDevice).filter_by(standard_id='LNV-H0324').with_for_update().one()
  assert d.model=='问天 WR3220 G5' and d.spec_product_id is None and d.memory_slots==32
  sp=db.query(DeviceSpecProduct).filter_by(id=34704).with_for_update().one()
  assert sp.model=='WR3220 G5' and sp.field_count==15
  others={x.id:dump(x) for x in db.query(m.ServerDevice).filter(m.ServerDevice.id!=d.id).all()}
  audit['before']={'device':dump(d),'spec':dump(sp),'fields':[dump(f) for f in sp.fields],'price':context(db).compute_device(d,with_lines=True)}
  # Retain product identity and original URL; audit preserves every replaced field.
  sp.fields.clear();db.flush()
  for i,f in enumerate(data['fields']):
   sp.fields.append(DeviceSpecField(section=f"产品指南 · PDF第{f['page']}页（2026-11-30补采）",field_name=f['name'],field_value=f['value'],sort_order=i))
  sp.field_count=len(sp.fields);sp.batch='联想本地PDF补采_20261130';sp.source='用户提供产品指南';sp.collection_result='已提取'
  sp.collect_date='2026-11-30';sp.channel_type='用户提供原厂文档';sp.site='联想产品指南（用户提供PDF）'
  sp.channel_note='文件实际名WR5220 G5，正文WR3220 G5与用户目标一致；机器类型7DQ6；2026-06-28 v1.01。'
  sp.pdf_filename=name
  sp.remark='本轮以关联PDF为准，历史URL未重新核验。M.2、后置/24盘NVMe、MRDIMM及6520P基频存在文内冲突，已分别标注，未启用冲突配置。旧15字段已与PDF核对保留。'
  d.spec_match_method='型号及机器类型核实/本地PDF补采';d.spec_product_id=sp.id;d.memory_slots=16;d.max_drives=28;d.cpu_sockets=2;d.rack_units=2;d.cpu_tdp=225
  d.generation_basis='产品指南核实（Xeon 6 6500P/6700P）'
  d.official_definition='2U双路x86机架服务器；第六代Intel Xeon；机器类型7DQ6'
  d.verify_status='规格补采/文档冲突待核'
  d.chassis_family='SFF/LFF机箱方案'
  d.chassis_note='28盘仅前24+后4个2.5英寸SAS/SATA；LFF最多12个3.5英寸，可搭后4个2.5英寸。前NVMe最多16，后置NVMe/M.2有文档冲突暂不启用；单CPU不支持前24盘。'
  d.correction_note=(d.correction_note or '')+'；2026-11-30依据WR3220 G5指南v1.01关联已有规格34704：内存槽32→16，最大盘位12→28（SFF条件上限），CPU TDP250→225W；文件实际名WR5220 G5，正文为WR3220 G5。M.2、后置/24盘NVMe、MRDIMM及6520P基频冲突已标注；型号模板PN与扩展成本仍待核；生命周期仍为推算。'
  db.flush();after=context(db).compute_device(d,with_lines=True)
  assert sum(l['full_qty'] for l in after['config_lines'] if l['part_class']=='内存')==16
  assert d.template_id==audit['before']['device']['template_id'] and d.original_price==audit['before']['device']['original_price']
  assert all(dump(db.get(m.ServerDevice,k))==v for k,v in others.items())
  audit['after']={'device':dump(d),'spec':dump(sp),'price':after};audit['other_devices_unchanged']=len(others)
  path=ROOT/'docs/数据纠偏记录'/('Lenovo_WR3220_G5_specs_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json')
  path.write_text(json.dumps(audit,ensure_ascii=False,indent=2,default=str))
  if apply:
   dest.parent.mkdir(parents=True,exist_ok=True)
   if dest.exists():assert hashlib.sha256(dest.read_bytes()).hexdigest()==data['sha256']
   else:shutil.copy2(pdf,dest)
   assert resolve_pdf(name)==dest.resolve()
   db.commit();audit['status']='applied';path.write_text(json.dumps(audit,ensure_ascii=False,indent=2,default=str))
  else:db.rollback()
 print(json.dumps({'status':audit['status'],'spec_id':34704,'fields':audit['after']['spec']['field_count'],'audit':str(path),'other_devices_unchanged':audit['other_devices_unchanged'],'memory_slots':16,'max_drives':28,'cpu_tdp_max':225},ensure_ascii=False))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--apply',action='store_true');run(p.parse_args().apply)
