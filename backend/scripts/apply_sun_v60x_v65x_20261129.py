"""用户指定 Oracle 官方资料补采。默认预览，--apply 写入；保留旧规格字段与变更快照。"""
import argparse,json,sys
from pathlib import Path
from datetime import datetime
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.database import SessionLocal
from app.models import server_pricing as m
from app.models.device_spec import DeviceSpecProduct,DeviceSpecField
from app.server_pricing.engine import PricingContext
URL='https://docs.oracle.com/cd/E19088-01/v60x.srvr/817-2023-11/CH1_Introducing.html'
SECTION='Oracle官方补采 817-2023-11 第1章（2026-11-29）'
NOTE='2026-11-29 Oracle 817-2023-11 第1章补采；CPU/内存槽/盘位/高度已核实。DDR1与旧D2模板存在代用差异，价格尚非逐型号真实BOM核价；生命周期、具体机器修订版和部件单价待补。'
TARGETS=[('ORAC-H0149',2401,'Sun Fire V60x',2,6,3,1,6),('ORAC-H0150',2402,'Sun Fire V65x',2,6,6,2,12)]
def dump(x):return {c.name:getattr(x,c.name) for c in x.__table__.columns}
def run(apply):
 report={'source':URL,'document':'817-2023-11 第1章','status':'preview','changes':[]}
 folder=Path(__file__).resolve().parents[2]/'docs/数据纠偏记录'
 path=folder/('Sun_V60x_V65x_'+datetime.now().strftime('%Y%m%d_%H%M%S')+'.json')
 with SessionLocal() as db:
  ctx=PricingContext(**{k:db.query(getattr(m,'Server'+v)).all() for k,v in [('params','PricingParam'),('parts','PricingPart'),('cpu_maps','PricingCpuMap'),('templates','PricingTemplate'),('boms','PricingBom'),('brands','PricingBrand'),('adjustments','DeviceAdjustment')]})
  for sid,spid,model,cpu,slots,bays,height,mem in TARGETS:
   d=db.query(m.ServerDevice).filter_by(standard_id=sid).with_for_update().one();s=db.get(DeviceSpecProduct,spid)
   assert d.model==model and s.model in [model,model.replace('Sun Fire ','')]
   assert d.spec_product_id in [None,spid]
   assert not db.query(m.ServerDevice).filter(m.ServerDevice.spec_product_id==spid,m.ServerDevice.standard_id!=sid).count()
   before={'device':dump(d),'spec':dump(s),'fields':[dump(f) for f in s.fields],'price':ctx.compute_device(d)}
   v65=height==2
   secondary=URL.replace('CH1_Introducing.html','CH7_Specs.html')
   condition='6个专用硬盘位；flex bay可换磁带机，不作为第7个硬盘位' if v65 else '2个专用盘位；第3盘需以硬盘托架替换光驱/软驱组件，配置互斥'
   pending='机器类型编码、具体CPU SKU/TDP、生命周期及部件单价待补；文档编号不是机器类型编码。'
   power='单500W或双500W（1+1冗余）；第1章1.1.2称可热插拔，1.1.4称不可热插拔，存在冲突，热插拔能力待核实' if v65 else '单350W电源，冗余风扇'
   fields=[('产品型号',model),('处理器','1或2颗Intel Xeon；本版列2.8/3.06GHz，604针INT3/FCPGA；非实际装机配置'),('芯片组','Intel E7501，533MHz FSB'),('机架高度',f'{height}U'),('内存',f'6个DIMM槽，最高{mem}GB；DDR266 ECC Registered，184针；每bank成对安装。533MHz FSB仅DDR266，400MHz FSB可DDR200/266'),('硬盘接口及上限',f'最多{bays}块3.5英寸×1英寸SCA2 SCSI硬盘，支持Ultra2/160/320'),('盘位配置约束',condition),('SCSI与RAID','Adaptec AIC-7902W双通道Ultra320；支持选配ZCR，不等于已安装RAID卡'),('网络接口','双Intel 82546EB千兆以太网'),('PCI扩展','6个PCI-X（3全高全长+3低矮）；ZCR有专用槽位约束' if v65 else '2个PCI-X（1全高全长+1低矮）；ZCR有专用槽位约束'),('电源',power),('管理','BMC；IPMI1.5/DMI2.0，串口EMP、SOL与远程管理'),('核验范围及待补',pending),('来源版本',URL+'；补充规格见'+secondary+'；817-2023-11 第1/7章；CPU与内存能力按该版本记录'),('计价适用范围','实际DDR1；D2模板仍为代用，真实部件单价待核实，模型价格不代表逐型号真实BOM价')]
   profile={'identity':{'series':'Sun Fire','model':model,'machine_types':[],'scope':'官方型号已核实；机器类型编码与具体CPU SKU待补','generation':'Intel Xeon（旧平台）'},'drive_options':[{'size':'3.5','position':'前置','max_count':bays,'backplane':'SCA2 Ultra2/160/320；背板PN待补','status':condition}],'source':URL,'source_grade':'A：原厂技术手册','document_version':'817-2023-11 第1/7章','pricing_note':condition+'；规格上限不等于实际数量。','pending':['具体CPU SKU','背板与部件PN','DDR1/Xeon实际部件单价','生命周期']+(['电源热插拔文档冲突'] if v65 else [])}
   fields.append(('型号身份与盘位核验',json.dumps(profile,ensure_ascii=False)))
   # 历史采集保留为单独字段，不与本次官方版本混同。
   for f in s.fields:
    if f.section!=SECTION and not f.field_name.startswith('历史采集（版本待核）·'):
     f.section='历史采集（旧来源及版本，见变更快照）';f.field_name='历史采集（版本待核）·'+f.field_name
   for i,(name,val) in enumerate(fields,100):
    matches=[f for f in s.fields if f.section==SECTION and f.field_name==name]
    assert len(matches)<=1
    if matches:matches[0].field_value=val
    else:s.fields.append(DeviceSpecField(section=SECTION,field_name=name,field_value=val,sort_order=i))
   s.series='Sun Fire';s.model=model;s.product_code=sid;s.collection_result='已提取';s.site='Oracle官方文档';s.page_url=URL;s.collect_date='2026-11-29';s.channel_type='厂商手册';s.channel_note='用户指定官方资料补采；历史字段保留，版本不可混用';s.field_count=len(s.fields)
   s.remark='已关联当前X86主机记录；历史“移出设备库：小型机”说明已失效。按817-2023-11核实，旧来源保留在变更快照。'+pending
   d.spec_product_id=spid;d.spec_match_method='人工核实';d.source_url=URL;d.cpu_sockets=cpu;d.memory_slots=slots;d.max_drives=bays;d.rack_units=height;d.generation_basis='补采核实';d.verify_status='补采核实'
   if NOTE not in (d.correction_note or ''):d.correction_note='；'.join(filter(None,[d.correction_note,NOTE]))
   db.flush()
   after=ctx.compute_device(d)
   assert after.get('corrected_price') is not None
   assert d.original_price==before['device']['original_price'] and d.template_id==before['device']['template_id']
   report['changes'].append({'standard_id':sid,'before':before,'after':{'device':dump(d),'spec':dump(s),'fields':[dump(f) for f in s.fields],'price':after}})
  folder.mkdir(exist_ok=True);path.write_text(json.dumps(report,ensure_ascii=False,indent=2,default=str))
  if apply:
   db.commit();report['status']='applied';path.write_text(json.dumps(report,ensure_ascii=False,indent=2,default=str))
  else:db.rollback()
 print(json.dumps({'status':report['status'],'audit':str(path),'changes':[{'id':x['standard_id'],'spec':x['after']['device']['spec_product_id'],'before_price':x['before']['price'].get('corrected_price'),'after_price':x['after']['price'].get('corrected_price')} for x in report['changes']]},ensure_ascii=False))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--apply',action='store_true');run(p.parse_args().apply)
