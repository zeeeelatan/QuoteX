"""SE550 V2产品资料规格补充；默认预览回滚，不调整价格参数。"""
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
FIELDS=[(1, '正式名称', 'ThinkServer SE550 V2边缘服务器；与ThinkSystem SN550 V2刀片不同。'), (2, '产品定位', '双路边缘服务器，2U短机箱；可用于边缘AI、网络、加速与云，以及虚拟化、数据库等场景。'), (3, '外形尺寸', '2U机架；高87mm，宽483.6mm（含机箱耳）/448mm（不含机箱耳），深450mm。'), (3, '重量', '最大25kg，取决于具体配置。'), (3, '处理器', '支持两颗第三代Intel Xeon可扩展处理器；单颗最高32核，TDP最高205W。'), (3, '内存插槽', '16个DDR4 DIMM插槽。'), (3, '内存容量与频率', '最小32GB、最大1TB；最高3200MHz。具体DIMM类型、PN及CPU搭配需另核。'), (3, '存储盘位', '最多8个2.5英寸热插拔SAS/SATA/NVMe盘；背板及控制器的协议搭配未提供，不能视为任意混插。'), (3, 'M.2', '最多2个内置M.2 SSD；协议、尺寸及RAID支持未提供。'), (3, 'PCIe—6盘配置', '6盘配置最多6个PCIe4.0 x16插槽。'), (3, 'PCIe—8盘配置', '8盘配置最多5个PCIe4.0 x16插槽；不能同时取8盘和6槽的独立上限。'), (3, 'GPU', '单宽GPU最多6个；双宽GPU最多2个。为不同配置上限，不能相加；具体GPU型号、功率、盘位/插槽组合待核。'), (3, '电源', '双冗余、热插拔、铂金级；交流电源最高1200W，-48V直流电源最高1200W。分别为选件能力，不推断交直流可混插。'), (2, '工作环境', '连续工作温度5℃~45℃；具体满配与环境适用限制需核实。'), (2, '抗震', '文档称通过地震烈度测试，未注明测试等级或标准编号。'), (3, '保修', '3年5×9基础有限保修；实际以合同及序列号服务权益为准。'), (4, '文档版本及生命周期', '版权2022 Lenovo，不将版权年份当作上市日期；本PDF未提供EOS/EOSL，原生命周期推算未重新核实。'), (3, '缺失项', '本PDF未提供机器类型编码、具体CPU/内存/RAID/网卡/GPU PN、管理接口及操作系统兼容清单，不由同代型号补猜。'), (3, '计价与配置边界', '现有ICX/2U/2路/16DIMM/8盘/205W与PDF一致，继续采用现有模板作参考。8盘时最多5PCIe；6盘6槽或GPU方案须具体配置。450mm短机箱、交流/直流电源成本及部件兼容性需另核，不把通用底座价格当作专属底座已核实单价。')]
def run(apply=False):
 pdf=ROOT/'pilot/ThinkServer SE550 V2.pdf';sha=hashlib.sha256(pdf.read_bytes()).hexdigest()
 name='lenovo/SE550_V2_guide_20261201.pdf';dest=ROOT/'data/device_specs/pdfs'/name
 audit={'status':'preview','source':str(pdf),'sha256':sha,'scope':'ThinkServer SE550 V2产品资料，专属选件BOM待核','fields':FIELDS}
 with SessionLocal() as db:
  d=db.query(m.ServerDevice).filter_by(standard_id='LNV-H0341').with_for_update().one()
  assert d.model=='ThinkServer SE550 V2' and d.spec_product_id is None
  assert not db.query(DeviceSpecProduct).filter(DeviceSpecProduct.model.in_(['ThinkServer SE550 V2','SE550 V2'])).count()
  others={x.id:dump(x) for x in db.query(m.ServerDevice).filter(m.ServerDevice.id!=d.id).all()}
  before=context(db).compute_device(d,with_lines=True);audit['before']={'device':dump(d),'price':before}
  sp=DeviceSpecProduct(batch='联想本地PDF补采_20261201',source='用户提供原厂产品资料',product_code=d.standard_id,manufacturer=d.manufacturer,series=d.series,model=d.model,device_category='主机',collection_result='已提取',site='联想ThinkServer产品资料（用户提供PDF）',collect_date='2026-12-01',channel_type='用户提供原厂文档',channel_note='2022版权产品资料；6盘6槽与8盘5槽分别记录，GPU配置需另核。',pdf_filename=name,remark='SE550 V2独立边缘服务器；2U短机箱450mm；具体部件PN/背板/电源组合待核。')
  for i,(page,key,value) in enumerate(FIELDS):sp.fields.append(DeviceSpecField(section=f'产品资料 · PDF第{page}页（2026-12-01补采）',field_name=key,field_value=value,sort_order=i))
  sp.field_count=len(sp.fields);db.add(sp);db.flush()
  d.spec_product_id=sp.id;d.spec_match_method='型号精确匹配/本地PDF';d.verify_status='PDF规格已补/具体BOM待核'
  d.official_definition='2U双路短机箱边缘服务器，第三代Intel Xeon可扩展处理器，深450mm'
  d.chassis_note='机箱深450mm；6盘最多6个PCIe4.0 x16，8盘最多5个；单宽GPU最多6个或双宽最多2个，具体组合须核实。'
  d.correction_note=(d.correction_note or '')+'；2026-12-01用户PDF核实SE550 V2：2U/双路/16DIMM/8盘/205W与现值一致；内存最高1TB/3200MHz，M.2最多2；6盘6槽与8盘5槽不可混用。450mm短机箱，交流/-48V直流电源最高1200W，具体BOM待核。'

  db.flush();after=context(db).compute_device(d,with_lines=True)
  for key,value in audit['before']['device'].items():
   if key not in ['spec_product_id','spec_match_method','verify_status','correction_note','updated_at','official_definition','chassis_note']:assert dump(d)[key]==value,key
  assert after['config_lines']==before['config_lines']
  assert all(dump(x)==others[x.id] for x in db.query(m.ServerDevice).filter(m.ServerDevice.id!=d.id).all())
  audit['after']={'device':dump(d),'spec':dump(sp),'price':after}
  path=ROOT/'docs/数据纠偏记录'/('Lenovo_SE550_V2_specs_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json');path.write_text(json.dumps(audit,ensure_ascii=False,indent=2,default=str))
  if apply:
   dest.parent.mkdir(parents=True,exist_ok=True)
   if dest.exists():assert hashlib.sha256(dest.read_bytes()).hexdigest()==sha
   else:shutil.copy2(pdf,dest)
   assert resolve_pdf(name)==dest.resolve()
   db.commit();audit['status']='applied';path.write_text(json.dumps(audit,ensure_ascii=False,indent=2,default=str))
  else:db.rollback()
 print(json.dumps({'status':audit['status'],'spec_id':audit['after']['spec']['id'],'fields':len(FIELDS),'audit':str(path)},ensure_ascii=False))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--apply',action='store_true');run(p.parse_args().apply)
