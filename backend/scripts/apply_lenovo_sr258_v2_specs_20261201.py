"""SR258 V2同平台参考规格补充；默认预览回滚，不调整价格参数。"""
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
FIELDS=[
(1,'来源适用范围','文件名为ThinkSystem SR258 V2.pdf，正文为SR250 V2产品指南。基于设备库既有same_platform=SR250 V2关系，仅作为同平台参考；以下参数及选件尚未逐项确认为SR258 V2专属支持，不可直接作为实际配置兼容性承诺。'),
(11,'机器类型边界','正文7D7R/7D7Q属于SR250 V2，不写入SR258 V2机器编码；SR258 V2机器编码待专属来源核实。'),
(1,'生命周期边界','正文withdrawn product针对SR250 V2，不据此修改SR258 V2停售/停服时间；库内既有推算日期未重新核实。'),
(11,'机架与处理器','参考平台：1U单路；Intel Xeon E-2300（Rocket Lake-E）最高8核，或Pentium G6405/G6505/G6605双核；Intel C256芯片组。'),
(11,'内存类型及容量','参考平台：4个DIMM插槽，DDR4 ECC UDIMM，最高128GB（4×32GB）；不支持以RDIMM替代。'),
(15,'内存安装规则','仅支持1、2、4条，不支持3条；所有DIMM需同一PN；2条装在槽1和3，分别占用两个通道；不支持内存镜像和rank sparing。'),
(15,'Xeon内存频率','1/2条或4条单rank DIMM最高3200MHz；4条双rank DIMM最高2933MHz。'),
(15,'Pentium内存频率','1/2条或4条单rank DIMM最高2666MHz；4条双rank DIMM最高2400MHz。'),
(15,'3.5英寸盘位方案','参考平台：4盘热插拔SATA专用背板，或4盘热插拔SAS/SATA背板；4盘简易插拔全SATA，或3SATA+1NVMe。不同背板方案不可混为同一能力。'),
(15,'2.5英寸盘位方案','参考平台：8盘热插拔SATA专用，或8盘SAS/SATA，或10盘SAS/SATA；SR258 V2是否提供全部方案待核，不据此将其max_drives直接改为10。'),
(11,'存储控制器','参考平台：板载6Gb SATA最多8盘；可选12Gb SAS/SATA RAID或HBA。SAS支持需匹配控制器与背板。'),
(20,'M.2协议及数量','参考平台：1或2块SATA M.2，不支持NVMe M.2；适配器名称含SATA/NVMe不表示本机支持NVMe M.2。'),
(20,'M.2尺寸及RAID','支持2242/2260/2280/22110；原生JBOD，适配器无内置RAID，可通过Intel VROC实现RAID。'),
(20,'M.2互斥条件','8×2.5英寸且使用板载SATA控制器的配置不支持M.2（共用SATA端口）；M.2适配器占PCIe槽2或3。'),
(11,'网络','参考平台：Broadcom BCM5720双口1GbE RJ45，另有独立1GbE XCC管理口；业务网口与管理口分别计数。'),
(12,'PCIe双x8转接卡','槽1 Gen4 x8低矮25W；槽2 Gen4 x8（物理x16）全高半长25W；内部槽3 Gen3 x4（物理x8）低矮25W。'),
(12,'PCIe单x16转接卡','槽1不连接；槽2 Gen4 x16全高半长75W；内部槽3 Gen3 x4（物理x8）低矮25W。'),
(12,'PCIe代际条件','槽1/2使用Xeon为Gen4，使用Pentium为Gen3；转接卡方案互斥，不能简单相加槽数。'),
(12,'散热','参考平台：4个非热插拔系统风扇。'),
(33,'电源方案','参考平台：单个固定300W金牌，或最多2个450W热插拔电源；450W白金支持110/220VAC，450W钛金仅220VAC。冗余取决于具体配置。'),
(33,'300W电源配置约束','CPU最高80W（6核）；最多4×3.5或8×2.5；不支持10×2.5或GPU；1/2张最高PCIe x8适配器。不能将95W CPU与300W电源直接组合。'),
(12,'管理与安全','XClarity Controller/XClarity Administrator；TPM 2.0；远程控制功能涉及可选XCC Advanced许可。'),
(12,'尺寸及重量','参考平台：宽435×高43×深545mm，满配最大12.3kg。'),
(11,'计价适用边界','现有max_drives=4保留为历史计价口径，不代表已核实SR258 V2所有背板方案的最大值；实际报价需核实机箱/背板/控制器/电源具体BOM及区域选件。'),
]
def run(apply=False):
 pdf=ROOT/'pilot/ThinkSystem SR258 V2.pdf';sha=hashlib.sha256(pdf.read_bytes()).hexdigest()
 name='lenovo/SR258_V2_reference_SR250_V2_20261201.pdf';dest=ROOT/'data/device_specs/pdfs'/name
 audit={'status':'preview','source':str(pdf),'sha256':sha,'scope':'同平台参考，非SR258 V2专属选件认证','fields':FIELDS}
 with SessionLocal() as db:
  d=db.query(m.ServerDevice).filter_by(standard_id='LNV-H0329').with_for_update().one()
  assert d.model=='ThinkSystem SR258 V2' and d.same_platform=='SR250 V2' and d.spec_product_id is None
  assert not db.query(DeviceSpecProduct).filter(DeviceSpecProduct.model.in_(['ThinkSystem SR258 V2','SR258 V2'])).count()
  others={x.id:dump(x) for x in db.query(m.ServerDevice).filter(m.ServerDevice.id!=d.id).all()}
  before=context(db).compute_device(d,with_lines=True);audit['before']={'device':dump(d),'price':before}
  sp=DeviceSpecProduct(batch='联想同平台PDF补采_20261201',source='用户提供同平台产品指南',product_code=d.standard_id,manufacturer=d.manufacturer,series=d.series,model=d.model,device_category='主机',collection_result='同平台参考/专属选件待核',site='联想SR250 V2产品指南（用户提供PDF）',collect_date='2026-12-01',channel_type='用户提供原厂文档/同平台参考',channel_note='文件名SR258 V2，正文SR250 V2；依据库内既有同平台关系补充参考，区域选件待核。',pdf_filename=name,remark='未将SR250 V2机器编码和停售状态套用SR258 V2；现有计价参数保留，盘位方案与M.2/电源限制见字段。')
  for i,(page,key,value) in enumerate(FIELDS):sp.fields.append(DeviceSpecField(section=f'同平台参考 · PDF第{page}页（2026-12-01补采）',field_name=key,field_value=value,sort_order=i))
  sp.field_count=len(sp.fields);db.add(sp);db.flush()
  d.spec_product_id=sp.id;d.spec_match_method='既有同平台关系/SR250 V2参考，专属待核';d.verify_status='同平台规格已补/专属选件待核'
  d.correction_note=(d.correction_note or '')+'；2026-12-01补入用户PDF同平台参考规格：文件名SR258 V2，正文SR250 V2；CPU/内存/盘位/PCIe/M.2/电源规则均注明参考范围。保留现有计价参数；4盘仅历史计价口径，区域背板与完整BOM待核。未沿用正文机器编码及停售状态。'
  db.flush();after=context(db).compute_device(d,with_lines=True)
  for key,value in audit['before']['device'].items():
   if key not in ['spec_product_id','spec_match_method','verify_status','correction_note','updated_at']:assert dump(d)[key]==value,key
  assert after['config_lines']==before['config_lines']
  assert all(dump(x)==others[x.id] for x in db.query(m.ServerDevice).filter(m.ServerDevice.id!=d.id).all())
  audit['after']={'device':dump(d),'spec':dump(sp),'price':after}
  path=ROOT/'docs/数据纠偏记录'/('Lenovo_SR258_V2_specs_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json');path.write_text(json.dumps(audit,ensure_ascii=False,indent=2,default=str))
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
