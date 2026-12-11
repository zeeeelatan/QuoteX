"""SR658H V2补采：保留历史来源但撤销错误CPU；默认预览。"""
import sys,json,argparse,shutil,hashlib
from pathlib import Path
from datetime import datetime
sys.path.insert(0,str(Path(__file__).parent))
from rebuild_oracle_configs_20261129 import context,dump
from app.database import SessionLocal
from app.models import server_pricing as m
from app.models.device_spec import DeviceSpecProduct,DeviceSpecField
ROOT=Path(__file__).resolve().parents[2]
URL='https://detail.zol.com.cn/2001/2000658/param.shtml'
FIELDS=[('产品名称','ThinkServer SR658H V2；联想官方OneCLI支持表列于ThinkServer系列，机器类型70WD。官方来源：https://pubs.lenovo.com/lxce-onecli/onecli_bk.pdf'),('产品形态','ZOL列企业级2U机架服务器。'),('处理器平台','海光平台；本商品配置海光7380一颗，最大CPU数量2颗。历史飞腾S2500描述已撤销，不适用本型号。'),('CPU可疑原文','ZOL原文：频率“2”（无单位）、十四核、二十线程。未作为可信CPU规格采用，需处理器官方资料核实。'),('内存槽数与类型','ZOL列32个DDR4槽、3200MHz；商品配置32GB不是上限。'),('内存容量冲突','ZOL列最大4TB，历史来源列2TB；两项均缺型号专属原厂手册佐证，最高容量待核，不据此调整计价。'),('商品存储配置','960GB＋3×4TB企业级硬盘；属于此商品配置，不作为全型号标准配置。'),('盘位与M.2','ZOL在“最大硬盘容量”栏列12×3.5英寸、可扩展2×M.2 SSD；这是盘位描述，不是容量。历史24SFF及后置盘方案待原厂核实；计价仍12盘。'),('RAID','ZOL列RAID 0/1/10/5，未给控制器PN、缓存、保护电池，不视为任意控制器均支持。'),('扩展槽','ZOL列最多10个PCIe4.0；与OCP及专用RAID槽计数关系未明确，不能另行叠加。'),('网络','ZOL商品列4×1GbE；是否板载、卡型PN及其他网口选件待核。'),('接口及差异','ZOL：前2×USB3.0及VGA；后2×USB3.0、OCP3.0、VGA、串口。历史来源前USB2.0，与本页冲突；准确接口版本待核。'),('散热','ZOL列冗余风扇，未给数量或热插拔能力。'),('电源及矛盾','ZOL列800W、数量1个，同时称冗余电源。按商品列示记录，不能将单个电源认定已实现冗余；原厂支持功率及冗余组合待核。'),('操作系统','ZOL列Windows、Linux，具体版本及认证待核。'),('尺寸及重量','ZOL列长782×宽434×高87mm，22kg；重量配置条件未说明。'),('环境','ZOL：工作10~35℃、湿度10%~80%；存储-40~55℃、湿度10%~90%。历史来源不同，适用条件待核。'),('服务信息边界','ZOL列3年7×24有限保修，但售后正文出现IBM旧模板措辞，不能当作原厂服务承诺。'),('采集及定价边界','第三方ZOL商品页，非完整原厂配置手册；价格不作为新模型依据。保留2U/2路/32槽/12盘及现有模板，TDP180W未由本页确认，具体PN与生命周期待核。')]
def run(apply=False):
 source=Path('/tmp/sr658h-zol.html');assert source.exists()
 dest=ROOT/'data/device_specs/web/lenovo/SR658H_V2_zol_20261201.html'
 audit={'status':'preview','source':URL,'evidence':str(dest),'sha256':hashlib.sha256(source.read_bytes()).hexdigest()}
 with SessionLocal() as db:
  d=db.query(m.ServerDevice).filter_by(standard_id='LNV-H0023').with_for_update().one();s=db.get(DeviceSpecProduct,d.spec_product_id)
  assert s.id==200 and s.field_count==11 and d.model=='ThinkSystem SR658H V2'
  others={x.id:dump(x) for x in db.query(m.ServerDevice).filter(m.ServerDevice.id!=d.id)}
  before=context(db).compute_device(d,with_lines=True);audit['before']={'device':dump(d),'spec':dump(s),'fields':[dump(f) for f in s.fields],'price':before}
  for f in s.fields:
   f.section='历史采集（2026-11-02，无原厂来源；待复核）'
   if f.field_name=='处理器':f.field_name='历史处理器误采（已撤销）';f.field_value='旧值“支持2颗飞腾S2500 32核处理器”已撤销：与本型号海光平台不符，不得用于配置或定价。'
   elif f.field_name in ['内存扩展','存储扩展','前置接口','电源','服务']:f.field_name+='（历史未核实）'
  for i,(k,v) in enumerate(FIELDS,11):s.fields.append(DeviceSpecField(section='2026-12-01补采/ZOL商品页及核验说明',field_name=k,field_value=v,sort_order=i))
  s.field_count=len(s.fields);s.series='ThinkServer';s.source='历史采集＋ZOL补采';s.site='中关村在线ZOL';s.page_url=URL;s.collect_date='2026-12-01';s.channel_type='第三方商品参数页';s.channel_note='保留历史原文并隔离未核实字段；CPU误采撤销；ZOL核心线程、容量、电源、保修信息待核。';s.collection_result='已补采/部分冲突待核';s.remark='联想官方支持表确认ThinkServer SR658H V2（70WD）；ZOL网页已归档；具体CPU核心/线程不采用可疑值。'
  d.model='ThinkServer SR658H V2';d.series='ThinkServer';d.alias='SR658H V2；ThinkSystem SR658H V2';d.verify_status='平台已纠偏/部分规格待核';d.source_url=URL;d.generation_basis='海光平台/来源核对'
  d.correction_note=(d.correction_note or '')+'；2026-12-01依据联想官方支持表修正系列ThinkSystem→ThinkServer，保留旧名作检索别名；规格库飞腾S2500为误采，已撤销。ZOL商品页补采海光配置，核数/线程数、内存容量、电源与服务字段待核；计价参数不变。'
  db.flush();after=context(db).compute_device(d,with_lines=True);assert before['config_lines']==after['config_lines']
  assert all(dump(db.get(m.ServerDevice,k))==v for k,v in others.items())
  audit['after']={'device':dump(d),'spec':dump(s),'fields':[dump(f) for f in s.fields],'price':after}
  p=ROOT/'docs/数据纠偏记录'/('Lenovo_SR658H_V2_specs_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json');p.write_text(json.dumps(audit,ensure_ascii=False,indent=2,default=str))
  if apply:
   dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,dest);db.commit();audit['status']='applied';p.write_text(json.dumps(audit,ensure_ascii=False,indent=2,default=str))
  else:db.rollback()
 print(json.dumps({'status':audit['status'],'fields':audit['after']['spec']['field_count'],'model':audit['after']['device']['model'],'audit':str(p)},ensure_ascii=False))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--apply',action='store_true');run(p.parse_args().apply)
