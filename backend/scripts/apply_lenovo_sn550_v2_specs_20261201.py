"""新增SN550 V2；SE550 V2经官方确认是独立真实型号，不删除。默认预览回滚。"""
import sys,json,argparse,hashlib,shutil
from pathlib import Path
from datetime import datetime
from sqlalchemy import func
sys.path.insert(0,str(Path(__file__).parent))
from rebuild_oracle_configs_20261129 import context,dump
from app.database import SessionLocal
from app.models import server_pricing as m
from app.models.device_spec import DeviceSpecProduct,DeviceSpecField
from app.device_spec_files import resolve_pdf
ROOT=Path(__file__).resolve().parents[2]
FIELDS=[
(1,'正式产品名称','Lenovo ThinkSystem SN550 V2 Server；不能混称ThinkServer SN550 V2；与ThinkServer SE550 V2边缘服务器是不同产品。'),
(8,'机器类型','7Z69'),
(8,'产品形态及机箱','标准宽度Flex System计算节点（刀片），支持配备CMM2的Flex System Enterprise Chassis；不能作为独立2U机架服务器。'),
(8,'处理器','1或2颗第三代Intel Xeon Scalable（Ice Lake）；最高36核、3.6GHz、205W，具体CPU型号分别受上限约束。'),
(8,'处理器互连及芯片组','按CPU型号提供2或3条UPI；Intel C621A Lewisburg，Whitley平台。'),
(8,'内存插槽','双CPU共16 DIMM，每CPU8槽/8通道，每通道1 DIMM；单CPU仅对应8槽可用。'),
(8,'内存类型及速度','TruDDR4 RDIMM和3DS RDIMM，最高3200MHz；普通内存与持久内存共用DIMM插槽。'),
(8,'内存容量','普通内存最高2TB：16×128GB 3DS RDIMM。'),
(8,'持久内存','最多8个Intel Optane Persistent Memory 200模块，每CPU4个；须与普通DIMM搭配。指南组合上限2TB：8×128GB DRAM＋8×128GB Pmem，不能再叠加16条DRAM。'),
(8,'内存保护','ECC、SDDC（x4 DIMM）、ADDDC（x4 DIMM且Gold/Platinum）、内存镜像。'),
(8,'2.5英寸盘位方案','2个2.5英寸热插拔盘位；按背板选择SAS/SATA或NVMe/SATA，支持HDD/SSD。'),
(8,'EDSFF盘位方案','可替代2.5英寸方案，6个EDSFF E1.S热插拔盘位；不能与2盘方案相加。'),
(8,'M.2','可选最多2块M.2 SSD；独立于前置盘位计数，具体协议与兼容PN需进一步核实。'),
(8,'板载存储控制','SATA采用Intel VROC SATA RAID；NVMe采用Intel VROC NVMe RAID，非Intel NVMe可能需要可选许可。'),
(8,'SAS RAID选件','12Gb SAS/SATA RAID 530i-4i无缓存，或930-4i带2GB闪存保护缓存；在本机支持RAID 0/1，不把控制器通用RAID能力当作整机全部支持。'),
(8,'I/O扩展','2个I/O连接器，PCIe4.0 x16接口，支持以太网或Fibre Channel适配器；机箱I/O模块及适配器须匹配。'),
(8,'前置接口','1个USB3.0、1个控制台分线接口；KVM线提供视频、串口及2个USB2.0。'),
(8,'管理','UEFI、LXPM、XCC（Pilot4 XE401 BMC）、预测故障分析、光通路诊断、远程管理；支持XClarity Administrator/Energy Manager。'),
(9,'安全','开机/管理员密码、TPM2.0，TCM仅中国。'),
(9,'操作系统','Windows Server、RHEL、SLES、VMware ESXi；具体版本以指南对应章节/兼容矩阵为准。'),
(9,'尺寸与重量','宽218×高56×深507mm；满配最大6.6kg。'),
(9,'保修','指南列3年CRU及现场有限保修，9×5下一工作日；实际服务以合同/序列号为准。'),
(1,'生命周期','指南标记withdrawn product（已退出销售）；未给出明确停售/停服日期，本次不推算日期。'),
(8,'配置计价口径','选用Flex双路DDR4刀片模板，代际ICX，16内存槽，常规2×2.5英寸盘位计价。6盘E1.S需要独立背板及NVMe部件BOM，暂不套用SAS/SATA盘价。刀箱、电源/散热与I/O模块须按客户实际机箱另核，不把刀片当作包含完整机箱。'),
]
def run(apply=False):
 pdf=ROOT/'pilot/ThinkSystem SN550 V2.pdf';sha=hashlib.sha256(pdf.read_bytes()).hexdigest();name='lenovo/SN550_V2_guide_20261201.pdf';dest=ROOT/'data/device_specs/pdfs'/name
 audit={'status':'preview','source':str(pdf),'sha256':sha,'fields':FIELDS,'identity_evidence':['https://brand.lenovo.com.cn/brand/PPN01209.html','https://pubs.lenovo.com/lxce-ux/ux_r_supportedhwcomponents'],'decision':'新增ThinkSystem SN550 V2；SE550 V2为独立真实型号，保留；旧款SN550保留。'}
 with SessionLocal() as db:
  assert not db.query(m.ServerDevice).filter(m.ServerDevice.model.ilike('%SN550 V2%')).count()
  assert not db.query(DeviceSpecProduct).filter(DeviceSpecProduct.model.ilike('%SN550 V2%')).count()
  assert not db.query(m.ServerDevice).filter_by(standard_id='LNV-H0344').count()
  others={x.id:dump(x) for x in db.query(m.ServerDevice).all()}
  audit['retained_devices']=[others[x.id] for x in db.query(m.ServerDevice).filter(m.ServerDevice.standard_id.in_(['LNV-H0341','LNV-H0061'])).all()]
  d=m.ServerDevice(standard_id='LNV-H0344',seq_no=(db.query(func.max(m.ServerDevice.seq_no)).scalar() or 0)+1,manufacturer='联想/Lenovo',series='ThinkSystem',model='ThinkSystem SN550 V2',alias='SN550 V2',scenario='云端',category_1='硬件',category_2='主机设备',category_3='X86服务器',machine_class='刀片',machine_type='刀片服务器',template_id='T-BL-2S-D4',tier='标准',generation='ICX',cpu_sockets=2,memory_slots=16,max_drives=2,cpu_tdp=205,verify_status='PDF规格已补/具体BOM待核',spec_match_method='型号精确匹配/本地PDF',generation_basis='产品指南核实',official_definition='Flex System标准宽度双路刀片服务器，机器类型7Z69',chassis_family='IBM / 联想 Flex System',chassis_note='Flex System Enterprise Chassis，须CMM2；非独立2U服务器。前置2×2.5与6×E1.S互斥；计价采用2×2.5方案。',date_basis='指南标记停售/具体日期待核',third_party='待核',source_url='https://pubs.lenovo.com/lxce-ux/ux_r_supportedhwcomponents',correction_note='2026-12-01依据用户PDF新增ThinkSystem SN550 V2（7Z69）。SE550 V2经联想官网确认是独立边缘型号，不作误录删除。无原台账价；生命周期具体日期待核；机箱与6盘E1.S配置须单独核价。')
  sp=DeviceSpecProduct(batch='联想本地PDF补采_20261201',source='用户提供原厂产品指南',product_code=d.standard_id,manufacturer=d.manufacturer,series=d.series,model=d.model,device_category='主机',collection_result='已提取',site='Lenovo产品指南（用户提供PDF）',collect_date='2026-12-01',channel_type='用户提供原厂文档',channel_note='正文ThinkSystem SN550 V2，7Z69；与SE550 V2及旧款SN550区分。',pdf_filename=name,remark='标准宽度Flex刀片；2×2.5/6×E1.S互斥，标价采用2×2.5方案。指南停售标记不等同已知EOS/EOSL日期。')
  for i,(page,key,value) in enumerate(FIELDS):sp.fields.append(DeviceSpecField(section=f'产品指南 · PDF第{page}页',field_name=key,field_value=value,sort_order=i))
  sp.field_count=len(sp.fields);db.add(sp);db.flush();d.spec_product_id=sp.id;db.add(d);db.flush()
  price=context(db).compute_device(d,with_lines=True)
  assert sum(l['full_qty'] for l in price['config_lines'] if l['part_class']=='内存')==16
  assert sum(l['full_qty'] for l in price['config_lines'] if l['part_class']=='硬盘')==2
  assert all(dump(db.get(m.ServerDevice,k))==v for k,v in others.items())
  audit['after']={'device':dump(d),'spec':dump(sp),'price':price}
  path=ROOT/'docs/数据纠偏记录'/('Lenovo_SN550_V2_specs_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json');path.write_text(json.dumps(audit,ensure_ascii=False,indent=2,default=str))
  if apply:
   dest.parent.mkdir(parents=True,exist_ok=True)
   if dest.exists():assert hashlib.sha256(dest.read_bytes()).hexdigest()==sha
   else:shutil.copy2(pdf,dest)
   assert resolve_pdf(name)==dest.resolve();db.commit();audit['status']='applied';path.write_text(json.dumps(audit,ensure_ascii=False,indent=2,default=str))
  else:db.rollback()
 print(json.dumps({'status':audit['status'],'standard_id':'LNV-H0344','spec_id':audit['after']['spec']['id'],'fields':len(FIELDS),'audit':str(path),'config_lines':price['config_lines']},ensure_ascii=False))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--apply',action='store_true');run(p.parse_args().apply)
