"""按用户提供PDF补入WR3118 G2规格，限定单型号，默认预览回滚。"""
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
DATA=Path(__file__).parent/'data/lenovo_wr3118_g2_specs_20261130.json'
def run(apply=False):
 data=json.loads(DATA.read_text());pdf=ROOT/'pilot/问天 WR3118 G2.pdf';assert hashlib.sha256(pdf.read_bytes()).hexdigest()==data['sha256']
 name='lenovo/WR3118_G2_guide_202311.pdf';dest=ROOT/'data/device_specs/pdfs'/name
 audit={'status':'preview','source':str(pdf),'sha256':data['sha256'],'conflicts':['混合5盘需具体托架/BOM，现有4盘仅计价口径'],'fields':data['fields']}
 with SessionLocal() as db:
  d=db.query(m.ServerDevice).filter_by(standard_id='LNV-H0326').with_for_update().one();assert d.model=='问天 WR3118 G2' and d.spec_product_id is None
  assert not db.query(DeviceSpecProduct).filter(DeviceSpecProduct.model.in_(['问天 WR3118 G2','WR3118 G2']),DeviceSpecProduct.manufacturer=='联想/Lenovo').count()
  before=context(db).compute_device(d,with_lines=True);audit['before']={'device':dump(d),'price':before}
  others={x.id:dump(x) for x in db.query(m.ServerDevice).filter(m.ServerDevice.model.in_(['问天 WR3220 G3','问天 WR3220 G5'])).all()}
  sp=DeviceSpecProduct(batch='联想本地PDF补采_20261130',source='用户提供产品指南',product_code=d.standard_id,manufacturer=d.manufacturer,series='问天',model=d.model,device_category='主机',collection_result='已提取',site='联想产品指南（用户提供PDF）',collect_date='2026-11-30',channel_type='用户提供原厂文档',channel_note='C21699，2.00版，2023年11月；混合盘位与计价口径分别记录。',pdf_filename=name,remark='仅WR3118 G2；本地PDF来源，机器类型和生命周期待核；CPU/UDIMM/单电源底座及混合盘BOM待核。')
  for i,f in enumerate(data['fields']):sp.fields.append(DeviceSpecField(section=f"产品指南 · PDF第{f['page']}页（2026-11-30补采）",field_name=f['name'],field_value=f['value'],sort_order=i))
  sp.field_count=len(sp.fields);db.add(sp);db.flush()
  d.spec_product_id=sp.id;d.spec_match_method='型号精确匹配/本地PDF人工核实';d.memory_slots=4;d.max_drives=4;d.cpu_sockets=1;d.rack_units=1;d.cpu_tdp=95;d.generation='E';d.generation_basis='产品指南核实';d.official_definition='1U单路入门机架服务器，Intel Xeon E-2300/Pentium，LGA1200，ECC UDIMM';d.verify_status='规格已补采/混合盘BOM待核'
  d.chassis_family='1U内置盘短机箱';d.chassis_note='380mm深；无光驱时2×3.5或1×3.5+4×2.5混合方案；M.2另计。max_drives=4为历史计价占位，非混合方案整机上限；无前置热插拔盘位。'
  d.correction_note=(d.correction_note or '')+'；2026-11-30按WR3118 G2用户手册核实：LGA1200 Xeon E-2300/Pentium，纠正ICX→E分类；1U/1路/4槽/95W保持，DDR4 ECC UDIMM最高128GB。盘位含无光驱1×3.5+4×2.5混合方案；暂保留4盘计价，混合BOM待核。单一250/350W电源不可当双冗余。来源以关联PDF为准，生命周期推算不变。'
  db.flush();after=context(db).compute_device(d,with_lines=True)
  assert d.template_id==audit['before']['device']['template_id'] and d.original_price==audit['before']['device']['original_price']
  assert sum(l['full_qty'] for l in after['config_lines'] if l['part_class']=='内存')==4
  assert all(dump(db.get(m.ServerDevice,k))==v for k,v in others.items())
  audit['after']={'device':dump(d),'spec':dump(sp),'price':after}
  path=ROOT/'docs/数据纠偏记录'/('Lenovo_WR3118_G2_specs_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json');path.write_text(json.dumps(audit,ensure_ascii=False,indent=2,default=str))
  if apply:
   dest.parent.mkdir(parents=True,exist_ok=True)
   if dest.exists():assert hashlib.sha256(dest.read_bytes()).hexdigest()==data['sha256']
   else:shutil.copy2(pdf,dest)
   assert resolve_pdf(name)==dest.resolve()
   db.commit();audit['status']='applied';path.write_text(json.dumps(audit,ensure_ascii=False,indent=2,default=str))
  else:db.rollback()
 print(json.dumps({'status':audit['status'],'spec_id':audit['after']['spec']['id'],'fields':audit['after']['spec']['field_count'],'model':audit['after']['device']['model'],'audit':str(path),'memory_slots':4,'max_drives_pricing':4,'generation':'E'},ensure_ascii=False))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--apply',action='store_true');run(p.parse_args().apply)
