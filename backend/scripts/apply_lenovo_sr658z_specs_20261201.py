"""SR658Z用户提供参数补入；冲突保留待核，默认预览回滚。"""
import sys,json,argparse
from pathlib import Path
from datetime import datetime
sys.path.insert(0,str(Path(__file__).parent))
from rebuild_oracle_configs_20261129 import context,dump
from app.database import SessionLocal
from app.models import server_pricing as m
from app.models.device_spec import DeviceSpecProduct,DeviceSpecField
ROOT=Path(__file__).resolve().parents[2]
FIELDS=[
('产品形态','2U 机架式服务器'),
('处理器 (CPU)','支持1~2颗兆芯开胜® KH-37800D处理器（x86架构，单颗16核，主频2.7GHz）'),
('内存（用户提供，存在冲突待核）','16个DDR4内存插槽，最高可扩展至1TB（或视具体单条容量配置而定）。此为用户提供值，尚未替换历史计价槽数8。'),
('前置盘位','12个2.5/3.5英寸热插拔驱动器位'),
('后置盘位（可选）','可选配2个2.5英寸热插拔驱动器位；需要相应后置盘笼/背板等，不能按标配处理。'),
('阵列卡支持','用户提供：支持硬件RAID；常见搭配RAID 5350-8i、R730-8i等，支持RAID 0/1/5/10等模式。具体卡型、固件、RAID级别与整机兼容性待逐项核实，不作为全选件认证。'),
('PCIe扩展','用户提供：5个PCIe扩展插槽，用于扩展网卡、GPU或加速卡；未提供各槽代际/通道/尺寸/功率，具体GPU兼容性待核。'),
('网络接口','标配集成4口千兆以太网卡（4×1GbE）及专用带外管理网口；支持通过PCIe扩展万兆/光纤网卡。'),
('电源配置','铂金级高效电源模块，支持1+1热插拔冗余；双550W、750W等为用户提供的常见配置示例，具体可选功率/PN待核，不等同最高功率。'),
('操作系统兼容','用户提供：银河麒麟(Kylin)、统信UOS、openEuler、CentOS及Windows Server；具体版本、驱动和认证列表未提供，待核。'),
('内存冲突与采用口径','历史设备记录2026-11-17将内存插槽16修正为8；本次用户提供16槽/最高1TB，两者冲突，缺少可核实的型号专属手册页。完整保留本次值，但暂保持memory_slots=8，不能将1TB作为已核实规格上限。'),
('来源及核验等级','2026-12-01用户在对话中提供参数表，无附带原厂手册、URL或机器类型编码；按用户提供资料记录，不标记为官网核实。'),
('配置及计价边界','现有ZX代际、2U/2路、12盘计价口径及模板保留。后置2盘为可选配置，不直接改成14盘计价。内存8槽为既有口径待解决冲突。原有150W TDP未由本次资料确认；原生命周期推算未重新核实。'),
]
def run(apply=False):
 audit={'status':'preview','source':'用户对话参数表/2026-12-01','fields':FIELDS}
 with SessionLocal() as db:
  d=db.query(m.ServerDevice).filter_by(standard_id='LNV-H0343').with_for_update().one()
  assert d.model=='ThinkSystem SR658Z' and d.spec_product_id is None and d.memory_slots==8
  assert not db.query(DeviceSpecProduct).filter(DeviceSpecProduct.model.in_(['SR658Z','ThinkSystem SR658Z'])).count()
  others={x.id:dump(x) for x in db.query(m.ServerDevice).filter(m.ServerDevice.id!=d.id).all()}
  before=context(db).compute_device(d,with_lines=True);audit['before']={'device':dump(d),'price':before}
  sp=DeviceSpecProduct(batch='联想用户参数补采_20261201',source='用户提供参数表',product_code=d.standard_id,manufacturer=d.manufacturer,series=d.series,model=d.model,device_category='主机',collection_result='已补充/内存冲突待核',site='用户对话提供',collect_date='2026-12-01',channel_type='用户提供/未附原厂来源',channel_note='用户16槽/最高1TB与历史8槽冲突；保留原文待核，不改计价槽数。',remark='前置12盘、后置可选2盘分别记录。RAID/电源为配置示例，OS版本及认证待核；无PDF或官方链接。')
  for i,(key,value) in enumerate(FIELDS):sp.fields.append(DeviceSpecField(section='用户参数补充（2026-12-01）' if i<10 else '核验说明与待办',field_name=key,field_value=value,sort_order=i))
  sp.field_count=len(sp.fields);db.add(sp);db.flush()
  d.spec_product_id=sp.id;d.spec_match_method='型号精确匹配/用户参数表';d.verify_status='用户规格已补/内存冲突待核'
  d.correction_note=(d.correction_note or '')+'；2026-12-01用户参数补充：内存16槽/最高1TB与历史8槽冲突，原文入规格库待核，暂不改计价槽数；前12盘+可选后2盘分别记录，计价仍12盘；RAID/电源示例及OS认证待核。'
  db.flush();after=context(db).compute_device(d,with_lines=True)
  for key,value in audit['before']['device'].items():
   if key not in ['spec_product_id','spec_match_method','verify_status','correction_note','updated_at']:assert dump(d)[key]==value,key
  assert after['config_lines']==before['config_lines']
  assert all(dump(x)==others[x.id] for x in db.query(m.ServerDevice).filter(m.ServerDevice.id!=d.id).all())
  audit['after']={'device':dump(d),'spec':dump(sp),'price':after}
  path=ROOT/'docs/数据纠偏记录'/('Lenovo_SR658Z_specs_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json');path.write_text(json.dumps(audit,ensure_ascii=False,indent=2,default=str))
  if apply:
   db.commit();audit['status']='applied';path.write_text(json.dumps(audit,ensure_ascii=False,indent=2,default=str))
  else:db.rollback()
 print(json.dumps({'status':audit['status'],'spec_id':audit['after']['spec']['id'],'fields':len(FIELDS),'audit':str(path)},ensure_ascii=False))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--apply',action='store_true');run(p.parse_args().apply)
