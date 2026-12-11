"""用户指定 Oracle 官方资料补采。默认预览，--apply 写入；保留旧规格字段与变更快照。"""
import argparse,json,sys
from pathlib import Path
from datetime import datetime
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.database import SessionLocal
from app.models import server_pricing as m
from app.models.device_spec import DeviceSpecProduct,DeviceSpecField
from app.server_pricing.engine import PricingContext
URL='https://docs.oracle.com/cd/E19121-01/sf.x2100/819-3721-13/Chap1.html'
SECTION='Oracle官方补采 819-3721-13 第1章（2026-11-29）'
NOTE='2026-11-29 Oracle 819-3721-13 第1章补采；CPU/内存槽/盘位已核实；高度沿用现值，不属于本章新增核实项。DDR1与旧D2模板存在代用差异，价格尚非逐型号真实BOM核价；生命周期、具体机器修订版和部件单价待补。'
TARGETS=[('ORAC-H0151',2406,'Sun Fire X2100',1,4,2,1,8)]
def dump(x):return {c.name:getattr(x,c.name) for c in x.__table__.columns}
def run(apply):
 report={'source':URL,'document':'819-3721-13 第1章','status':'preview','changes':[]}
 folder=Path(__file__).resolve().parents[2]/'docs/数据纠偏记录'
 path=folder/('Sun_X2100_'+datetime.now().strftime('%Y%m%d_%H%M%S')+'.json')
 with SessionLocal() as db:
  ctx=PricingContext(**{k:db.query(getattr(m,'Server'+v)).all() for k,v in [('params','PricingParam'),('parts','PricingPart'),('cpu_maps','PricingCpuMap'),('templates','PricingTemplate'),('boms','PricingBom'),('brands','PricingBrand'),('adjustments','DeviceAdjustment')]})
  for sid,spid,model,cpu,slots,bays,height,mem in TARGETS:
   d=db.query(m.ServerDevice).filter_by(standard_id=sid).with_for_update().one();s=db.get(DeviceSpecProduct,spid)
   assert d.model==model and s.model in [model,model.replace('Sun Fire ','')]
   assert d.spec_product_id in [None,spid]
   assert not db.query(m.ServerDevice).filter(m.ServerDevice.spec_product_id==spid,m.ServerDevice.standard_id!=sid).count()
   before={'device':dump(d),'spec':dump(s),'fields':[dump(f) for f in s.fields],'price':ctx.compute_device(d)}
   condition='最多2块SATA硬盘；前面板支持0/1/2块选装，不能视为标配2块'
   pending='本章未明确硬盘尺寸、RAID级别、CPU功耗、机器类型编码及生命周期；高度沿用原记录。仅适用于X2100，不适用于X2100 M2。'
   fields=[('产品型号',model+'（非M2）'),('处理器','1颗AMD Opteron，可单核或双核；本版列频率2.2GHz及以上，二级缓存最高1MB；原文Operton按品牌名规范化'),('内存','4个DIMM槽；DDR1-400 SDRAM，Unbuffered ECC；单槽512MB/1GB/2GB'),('内存容量上限（推导）','8GB＝4槽×2GB/槽；由表1-1推导，非原文直接列出的总容量'),('硬盘接口及上限','最多2块SATA；SATA背板，具体背板PN待补'),('盘位配置约束',condition),('网络接口','双10/100/1000BASE-T以太网'),('PCI扩展','1个PCIe x8转接槽，支持全高短卡x1/x4/x8，最高25W'),('电源','300W；本章未确认热插拔与冗余能力'),('管理','可选M3290 SMDC服务处理器，IPMI1.5；不是标配'),('其他接口','6个USB2.0（后4前2）、DB9 RS232；ATI Rage XL显卡8MB显存；可选DVD-ROM'),('核验范围及待补',pending),('来源版本',URL+'；819-3721-13 第1章 表1-1、表1-3、表1-5及1.2.3；不适用于M2'),('计价适用范围','实际为DDR1非缓冲ECC；旧D2模板为代用，真实Opteron/DDR1部件与单价待补，规格核实不代表价格核实')]
   profile={'identity':{'series':'Sun Fire','model':model,'machine_types':[],'scope':'仅X2100，非X2100 M2；机器类型编码待核实','generation':'AMD Opteron（旧平台）'},'drive_options':[{'size':'待核实','position':'前置','max_count':2,'backplane':'SATA，具体背板PN待补','status':condition}],'source':URL,'source_grade':'A：原厂技术手册','document_version':'819-3721-13 第1章','pricing_note':condition+'；尺寸及热插拔能力未从本章确认。','pending':['硬盘尺寸/背板PN','具体CPU SKU/TDP','DDR1非缓冲ECC和Opteron部件单价','生命周期','机架高度官方补证']}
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
   s.remark='已关联当前X86主机记录；历史“移出设备库：小型机”说明已失效。按819-3721-13核实，旧来源保留在变更快照。'+pending
   d.spec_product_id=spid;d.spec_match_method='人工核实';d.source_url=URL;d.cpu_sockets=cpu;d.memory_slots=slots;d.max_drives=bays;d.generation_basis='补采核实';d.verify_status='补采核实'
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
