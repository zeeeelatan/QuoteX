"""WA7785A G3网页补采及Intel平台纠偏；默认预览回滚。"""
import sys,json,argparse
from pathlib import Path
from datetime import datetime
sys.path.insert(0,str(Path(__file__).parent))
from rebuild_oracle_configs_20261129 import context,dump
from app.database import SessionLocal
from app.models import server_pricing as m
from app.models.device_spec import DeviceSpecProduct,DeviceSpecField
ROOT=Path(__file__).resolve().parents[2]
URL='https://www.lenovozdl.com/item/741.html'
FIELDS=[
('本次补采来源','用户指定成都强川科技第三方产品页：https://www.lenovozdl.com/item/741.html；Chrome读取可见配置表与正文。WA7785a/WA7785A为大小写差异，未新建重复型号。'),
('平台及机架高度核实','7U；2颗AMD第四代或第五代EPYC处理器（页面称Genoa/Turin），24个DDR5 DIMM，CPU最大400W；具体支持SKU及固件待原厂指南核实。'),
('示例CPU（非唯一标配）','销售配置为2颗AMD EPYC 9555，每颗64核128线程；与平台支持范围分开记录，不直接覆盖标准报价CPU。'),
('示例内存和硬盘（非上限）','1TB DDR5 DIMM、5×3.84TB SSD；未列单条容量、内存数量、硬盘协议及位置，不能反推槽位或最大盘数。'),
('GPU架构纠偏','8颗符合OAM v2.0标准的AMD Instinct OAM GPU，页面列最高650W；属于AMD OAM平台，不能按NVIDIA HGX/SXM模板认证兼容。页面未给具体GPU型号。'),
('互联','页面列节点内8 OAM全互联、聚合896GB/s；节点间总带宽3.2Tb/s。未给具体网卡PN，带宽不能直接作为部件单价。'),
('网络与电源','表格列集成2×10GbE RJ45及4+2冗余3000W 80 PLUS Titanium电源；6电源额定功率之和不是正常整机耗电。'),
('尺寸与散热','885×447×306.65mm，与7U描述一并记录；三重独立风道及智能散热调控。'),
('服务','页面列联想3年全国上门有限保修；非EOS/EOSL依据，现有生命周期推算不变。'),
('历史规格与未核项','原17项来自历史AMD合作案例采集，保留原来源。其CPU字段将9005与Genoa/Turin并列，系列/代际口径有混用待核；本轮页面未验证6400MHz、单卡192GB、11个PCIe及8+2盘的详细拓扑，不能把第三方页面视为这些字段的新证据。'),
('模板与定价边界','解除T-HGX8-D5错配，AMD OAM专属底座、互联基板、4+2电源及GPU模组需独立BOM后定价。原max_drives=8仅历史部分盘位；历史规格还列另2个CPU侧盘，当前未核实组合矩阵，主机最大盘位清空待核，不以示例5盘代替。')]

def run(apply=False):
 audit={'status':'preview','source':URL,'method':'Chrome可见产品配置表与正文人工提炼','new_fields':FIELDS}
 with SessionLocal() as db:
  d=db.query(m.ServerDevice).filter_by(standard_id='LNV-H0328').with_for_update().one();assert d.model=='问天 WA7785A G3' and d.spec_product_id is None and d.generation=='AMD9'
  sp=db.query(DeviceSpecProduct).filter_by(id=271).with_for_update().one();assert sp.model=='WA7785a G3' and sp.field_count==17
  audit['before']={'device':dump(d),'spec':dump(sp),'fields':[dump(f) for f in sp.fields],'price':context(db).compute_device(d,with_lines=True)}
  others={x.id:dump(x) for x in db.query(m.ServerDevice).filter(m.ServerDevice.id!=d.id)}
  for i,(n,v) in enumerate(FIELDS):sp.fields.append(DeviceSpecField(section='第三方销售配置及正文补采（2026-11-30）',field_name=n,field_value=v,sort_order=17+i))
  sp.field_count=len(sp.fields);sp.collect_date='2026-11-30';sp.channel_type='历史合作案例记录+第三方配置补充'
  sp.channel_note='历史17项保留原来源；本轮11项来自强川科技页面，区分配置示例和平台上限。'
  sp.remark=(sp.remark or '')+'；本次补采：'+URL+'；历史CPU系列口径待核。AMD OAM不适用HGX/SXM模板。'
  d.spec_product_id=sp.id;d.spec_match_method='型号精确匹配/原厂记录与第三方补充';d.generation='AMD9';d.generation_basis='AMD EPYC平台，第三方列Genoa/Turin，SKU待核'
  d.cpu_sockets=2;d.memory_slots=24;d.max_drives=None;d.cpu_tdp=400;d.rack_units=7;d.template_id=None
  d.verify_status='规格已补采/OAM专属配置待价'
  d.official_definition='7U双路AMD EPYC、8颗AMD Instinct OAM v2.0 GPU人工智能服务器'
  d.chassis_family='AMD八OAM专用7U机箱';d.chassis_note='4+2×3000W钛金冗余电源；非NVIDIA HGX/SXM。5×3.84TB仅销售示例；全部盘位拓扑待核。'
  d.correction_note=(d.correction_note or '')+'；2026-11-30按用户指定强川科技页面补采并关联规格271：6U→7U；确认AMD双CPU/24DIMM/400W及八OAM v2.0 GPU。废止历史HGX/SXM判断，解除T-HGX8-D5错配，待AMD OAM独立BOM定价。原8盘无法代表历史8+2盘全部组合，最大盘位清空待核；5盘/1TB只作销售配置，生命周期仍为推算。'
  db.flush();after=context(db).compute_device(d,with_lines=True)
  assert d.template_id is None and d.generation=='AMD9' and d.rack_units==7
  assert all(dump(db.get(m.ServerDevice,k))==v for k,v in others.items())
  audit['after']={'device':dump(d),'spec':dump(sp),'price':after};audit['other_devices_unchanged']=len(others)
  path=ROOT/'docs/数据纠偏记录'/('Lenovo_WA7785A_G3_specs_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json');path.write_text(json.dumps(audit,ensure_ascii=False,indent=2,default=str))
  if apply:db.commit();audit['status']='applied';path.write_text(json.dumps(audit,ensure_ascii=False,indent=2,default=str))
  else:db.rollback()
 print(json.dumps({'status':audit['status'],'spec_id':271,'fields':audit['after']['spec']['field_count'],'audit':str(path)},ensure_ascii=False))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--apply',action='store_true');run(p.parse_args().apply)
