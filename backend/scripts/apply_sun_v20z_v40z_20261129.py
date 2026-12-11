"""用户指定 Oracle 官方资料补采。默认预览，--apply 写入；保留旧规格字段与变更快照。"""
import argparse,json,sys
from pathlib import Path
from datetime import datetime
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.database import SessionLocal
from app.models import server_pricing as m
from app.models.device_spec import DeviceSpecProduct,DeviceSpecField
from app.server_pricing.engine import PricingContext
URL='https://docs.oracle.com/cd/E19121-01/sf.v40z/817-5248-21/chapter1.html'
SECTION='Oracle官方补采 817-5248-21 第1章（2026-11-29）'
NOTE='2026-11-29 Oracle 817-5248-21 第1章补采；CPU/内存槽/盘位/高度已核实。DDR1与旧D2模板存在代用差异，价格尚非逐型号真实BOM核价；生命周期、具体机器修订版和部件单价待补。'
TARGETS=[('ORAC-H0147',2387,'Sun Fire V20z',2,8,2,1,16),('ORAC-H0148',2395,'Sun Fire V40z',4,16,6,3,64)]
def dump(x):return {c.name:getattr(x,c.name) for c in x.__table__.columns}
def run(apply):
 report={'source':URL,'document':'817-5248-21 第1章','status':'preview','changes':[]}
 folder=Path(__file__).resolve().parents[2]/'docs/数据纠偏记录'
 path=folder/('Sun_V20z_V40z_'+datetime.now().strftime('%Y%m%d_%H%M%S')+'.json')
 with SessionLocal() as db:
  ctx=PricingContext(**{k:db.query(getattr(m,'Server'+v)).all() for k,v in [('params','PricingParam'),('parts','PricingPart'),('cpu_maps','PricingCpuMap'),('templates','PricingTemplate'),('boms','PricingBom'),('brands','PricingBrand'),('adjustments','DeviceAdjustment')]})
  for sid,spid,model,cpu,slots,bays,height,mem in TARGETS:
   d=db.query(m.ServerDevice).filter_by(standard_id=sid).with_for_update().one();s=db.get(DeviceSpecProduct,spid)
   assert d.model==model and s.model in [model,model.replace('Sun Fire ','')]
   assert d.spec_product_id in [None,spid]
   assert not db.query(m.ServerDevice).filter(m.ServerDevice.spec_product_id==spid,m.ServerDevice.standard_id!=sid).count()
   before={'device':dump(d),'spec':dump(s),'fields':[dump(f) for f in s.fields],'price':ctx.compute_device(d)}
   v40=cpu==4
   condition='5个常规盘位；第6盘需拆除DVD/软驱组件并安装硬件适配器，与该光驱组件互斥' if v40 else '支持1或2块硬盘；最大2个盘位'
   pending='本章未确认硬盘尺寸、具体背板PN、CPU功耗、机器类型编码与生命周期；不得由文档编号推定机器类型。'
   fields=[('产品型号',model),('处理器',f'AMD Opteron，x86-64，{cpu}路；具体CPU选项兼容性须按机器修订版核实'),('机架高度',f'{height}U'),('内存',f'512MB至{mem}GB ECC Registered DDR；{slots}个DIMM槽；并非DDR2'),('硬盘接口及上限',f'Ultra320 SCSI；最多{bays}块'),('盘位配置约束',condition),('磁盘控制器与RAID','板载U320 SCSI控制器；集成镜像'),('网络接口','双千兆以太网'),('PCI扩展', '7个PCI-X：4个全长133MHz、1个全长100MHz、1个半长100MHz、1个半长66MHz，均64位' if v40 else '2个PCI-X：全长66/133MHz及半长66MHz，均64位'),('管理','独立PowerPC服务处理器，嵌入式Linux，双10/100Mbps管理端口'),('核验范围及待补',pending),('来源版本',URL+'；817-5248-21；表1-1/1-2；CPU选项表1-7；不是所有机器修订版通用配置'),('计价适用范围','当前D2模板为历史代用，DDR1及Opteron部件单价未核实；不得以模板价格视作真实BOM核价')]
   profile={'identity':{'series':'Sun Fire','model':model,'machine_types':[],'scope':'官方型号核实；具体机器修订版与机器类型编码待补','generation':'AMD Opteron（旧平台）'},'drive_options':[{'size':'待核实','position':'本章文字未明确','max_count':bays,'backplane':'Ultra320 SCSI，具体背板PN待核','status':condition}],'source':URL,'source_grade':'A：原厂技术手册','document_version':'817-5248-21 第1章','pricing_note':condition+'；规格上限不等于实际已装数量。','pending':['机器修订版','硬盘尺寸/背板及适配器PN','DDR1/Opteron实际部件与单价','生命周期']}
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
   s.remark='已关联当前X86主机记录；历史“移出设备库：小型机”说明已失效。按817-5248-21核实，旧来源保留在变更快照。'+pending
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
