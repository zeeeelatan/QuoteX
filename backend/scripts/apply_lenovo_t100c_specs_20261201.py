"""整理经销商T100C资料，独立于T100C V2及T100 V2；默认预览。"""
import sys,json,argparse,hashlib,shutil
from pathlib import Path
from datetime import datetime
from sqlalchemy import func
sys.path.insert(0,str(Path(__file__).parent))
from rebuild_oracle_configs_20261129 import dump,context
from app.database import SessionLocal
from app.models import server_pricing as m
from app.models.device_spec import DeviceSpecProduct,DeviceSpecField
ROOT=Path(__file__).resolve().parents[2]
URL='https://www.lenovo-chengdu.com/portal/index/details/id/1767.html'
FIELDS=[
('型号与来源','ThinkServer T100C；页面未标V2，为经销商商品页，非联想官方规格文档。与第12代酷睿T100C V2及T100 V2分开记录。'),
('商品处理器','Intel Core i3-10100，页面列3.6GHz、6MB缓存、4核8线程及2666MT/s；这是商品所配CPU，不代表整机支持的全部CPU。'),
('CPU功耗疑点','页面原文含“Turbo (58W)”，字段意义及数值待原厂核验；不写入CPU TDP上限。'),
('商品内存','16GB DDR4 non-ECC；页面列4个内存插槽、最大128GB，按第三方参考规格保存。'),
('商品硬盘','2×2TB、7200RPM SATA硬盘；不是最大盘位或容量，整机盘位上限未明确。'),
('RAID','页面称板载RAID 0/1，可选硬件RAID板卡；具体控制器和兼容PN待核。'),
('电源','页面列1个固定300W、80+高效电源，不能按冗余双电源计价。'),
('网络','页面列1个1GbE RJ45以太网端口。'),
('前置接口原文','1×USB3.1 Gen1 Type-C；2×USB3.1 Gen2 / 2×USB3.1 Gen1；麦克风组合及麦克风。斜杠两侧含义不清，不能将数量直接相加。'),
('后置接口原文','2×USB2.0 / 2×USB3.1 Gen1；2×HDMI1.4；1×RJ45；1×串口；可选并口、第二串口、2×PS/2及音频。具体配置待核。'),
('扩展槽','页面列1个PCIe插槽，未明确代际、通道和尺寸；不借用V2扩展规格。'),
('外形','页面称4U塔式；塔式定位明确，但4U不能等同已经支持机架安装，导轨/安装方式待核。'),
('尺寸与重量','页面列370×170×276.2mm、7.5kg；三维顺序及重量配置条件未标明。'),
('管理与安全（待核）','页面称Intel AMT15及嵌入式TPM；该组合是否适用于页面所列i3-10100配置待核，不作为已确认能力。'),
('操作系统（待核）','页面列Microsoft、SUSE、Red Hat、VMware vSphere、CentOS；未提供具体系统版本与认证，不能作为兼容承诺。'),
('保修','页面称3年CRU及现场有限保修，9×5下一工作日；以实际原厂服务权益/合同为准。'),
('定价与缺失项','商品售价仅作来源参考，不写入新模型整机价。未获得最大盘位、TDP、机器类型编码和生命周期。独立i3平台CPU/内存/底座兼容性及单价待核，暂不绑定通用至强模板，保持待价。')]
def run(apply=False):
 src=Path('/tmp/t100v2.html');assert src.exists() and 'I3-10100' in src.read_text()
 dest=ROOT/'data/device_specs/web/lenovo/T100C_chengdu_1767_20261201.html'
 audit={'status':'preview','source':URL,'evidence':str(dest),'sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'fields':FIELDS}
 with SessionLocal() as db:
  assert not db.query(m.ServerDevice).filter(m.ServerDevice.model.in_(['ThinkServer T100C','T100C'])).count()
  assert not db.query(m.ServerDevice).filter_by(standard_id='LNV-H0345').count()
  assert not db.query(DeviceSpecProduct).filter(DeviceSpecProduct.manufacturer=='联想/Lenovo',DeviceSpecProduct.model.in_(['ThinkServer T100C','T100C'])).count()
  v=db.query(m.ServerDevice).filter_by(standard_id='LNV-H0113').with_for_update().one();assert v.model=='ThinkServer T100C V2'
  others={x.id:dump(x) for x in db.query(m.ServerDevice).filter(m.ServerDevice.id!=v.id)}
  audit['before_v2']=dump(v)
  v.alias='T100C V2';v.correction_note=(v.correction_note or '')+'；2026-12-01单独建立第10代酷睿T100C商品参考记录，移除本V2的无代际T100C别名，避免与第12代V2串型。'
  s=DeviceSpecProduct(batch='联想经销商补采_20261201',source='用户指定经销商商品页',product_code='LNV-H0345',manufacturer='联想/Lenovo',series='ThinkServer',model='ThinkServer T100C',device_category='主机',collection_result='已补采/第三方参数待核',site='lenovo-chengdu.com（经销商）',page_url=URL,collect_date='2026-12-01',channel_type='第三方经销商',channel_note='页面为i3-10100 T100C，无V2；功耗、管理及接口组合待核。',remark='网页归档见数据纠偏记录；商品配置与型号上限分别记录，暂未建立定价模板。')
  for i,(k,val) in enumerate(FIELDS):s.fields.append(DeviceSpecField(section='经销商商品参考（2026-12-01）',field_name=k,field_value=val,sort_order=i))
  s.field_count=len(s.fields);db.add(s);db.flush()
  d=m.ServerDevice(standard_id='LNV-H0345',seq_no=(db.query(func.max(m.ServerDevice.seq_no)).scalar() or 0)+1,manufacturer='联想/Lenovo',series='ThinkServer',model='ThinkServer T100C',alias='T100C',category_1='硬件',category_2='主机设备',category_3='X86服务器',machine_class='塔式',machine_type='塔式服务器',memory_slots=4,cpu_sockets=1,template_id=None,generation=None,original_price=None,verify_status='经销商规格已补/待核待价',official_definition='塔式服务器，经销商商品配置为第10代Core i3-10100',source_url=URL,spec_product_id=s.id,spec_match_method='型号精确匹配/经销商商品页',generation_basis='商品i3-10100/独立计价映射待补',third_party='待核',correction_note='2026-12-01按用户指定链接单独整理T100C，不合并T100C V2/T100 V2。4DIMM为第三方参考；最大盘位/TDP/生命周期未确认；暂不绑定至强模板，CPU/内存/底座单价与兼容性待核。')
  db.add(d);db.flush();price=context(db).compute_device(d,with_lines=True)
  assert d.template_id is None and d.original_price is None and len(s.fields)==17
  assert all(dump(db.get(m.ServerDevice,k))==val for k,val in others.items())
  audit['after']={'device':dump(d),'spec':dump(s),'v2':dump(v),'price':price}
  p=ROOT/'docs/数据纠偏记录'/('Lenovo_T100C_specs_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json');p.write_text(json.dumps(audit,ensure_ascii=False,indent=2,default=str))
  if apply:
   dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dest);db.commit();audit['status']='applied';p.write_text(json.dumps(audit,ensure_ascii=False,indent=2,default=str))
  else:db.rollback()
 print(json.dumps({'status':audit['status'],'model':audit['after']['device']['model'],'spec_id':audit['after']['spec']['id'],'fields':len(FIELDS),'audit':str(p)},ensure_ascii=False))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--apply',action='store_true');run(p.parse_args().apply)
