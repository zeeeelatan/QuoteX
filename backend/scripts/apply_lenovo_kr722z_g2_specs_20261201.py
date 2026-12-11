"""KR722z G2兆芯官网规格补充；后置盘位冲突待核，默认预览回滚。"""
import sys,json,argparse
from pathlib import Path
from datetime import datetime
sys.path.insert(0,str(Path(__file__).parent))
from rebuild_oracle_configs_20261129 import context,dump
from app.database import SessionLocal
from app.models import server_pricing as m
from app.models.device_spec import DeviceSpecProduct,DeviceSpecField
ROOT=Path(__file__).resolve().parents[2]
FIELDS=[('产品身份', '联想开天KR722z G2；兆芯官网案例，信息由联想开天提供。不是SR658Z，也非KR722h/f。'), ('形态', '2U通用机架式服务器'), ('处理器', '开胜KH-40000/32；单路32核32线程、2.0GHz，标配双路。'), ('内存插槽及频率', '32个DDR4 DIMM；最高3200MHz。'), ('内存容量', '简介列最高2TB；单条容量、类型及配置限制需具体BOM核实。'), ('前置存储', '最多12×3.5英寸或24×2.5英寸SAS/SATA热插拔盘；两种方案不相加。'), ('后置存储—规格图', '4×2.5英寸SAS/SATA＋4×3.5英寸SAS/SATA。'), ('后置存储—简介冲突', '简介称4个后置热插拔盘，与规格图不同。组合可行性待核，不直接推导整机32盘。'), ('内置存储', '最多2个M.2；协议与RAID能力未说明。'), ('扩展槽', '最多10个PCIe 3.0（含2个OCP 3.0槽）；不能另加2槽。槽位通道/功率待核。'), ('前面板接口', 'VGA×1、USB2.0×1、USB3.0×1。'), ('后面板接口', 'OCP3.0×2、USB3.0×2、USB2.0×1、千兆RJ45管理口×1、VGA×1。未列业务网口速率与数量。'), ('电源', '1300W或1600W铂金；1+1冗余，热插拔。'), ('操作系统', '银河麒麟V10 SP3；统信UOS V20 1050e。'), ('尺寸', '481.4×795.1×87.1mm（带箱耳）；来源未标注三维顺序。'), ('工作环境', '10~35℃；相对湿度20%~80%，非冷凝。'), ('存储环境', '含包装-40~70℃，不含包装-10~60℃；湿度8%~90%，非冷凝。'), ('认证', 'CCC、CECP、CELP及节能认证（页面列示，未附证书编号）。'), ('散热', '简介称冗余散热；风扇数量、型号及热插拔能力未提供。'), ('来源边界', '兆芯官网/联想开天供稿，页面提示参数仅供参考、实际可能变动；未提供机器类型编码、TDP和生命周期。'), ('计价与待核', 'CPU映射为双KH-40000 32核，与页面一致；32内存槽/前24盘保持。原150W TDP未获本页确认。通用模板部件兼容性待核，硬盘满配拆分9.6 SSD+14.4 HDD是现有比例计算，非可采购整数BOM，本次仅登记问题未改共享引擎。')]
def run(apply=False):
 audit={'status':'preview','source':'https://www.zhaoxin.com/case_view.aspx?id=1617&nid=4&typeid=230','evidence':[{'path': '/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/web/lenovo/KR722z_G2_zhaoxin_20261201.html', 'sha256': '6921de4ce45d6eeafe0ebd2d9ed34c3233a3ad6f740ff9a8b8dd27e7f77f5a44'}, {'path': '/Users/yangkun/Downloads/独立开发项目/AI报价系统/data/device_specs/web/lenovo/KR722z_G2_zhaoxin_specs_20261201.png', 'sha256': '8b2f97bd970a12114ba7f640418aae7380528b569bc8e272dabaff9c31dd2df2'}],'fields':FIELDS}
 with SessionLocal() as db:
  d=db.query(m.ServerDevice).filter_by(standard_id='LNV-H0342').with_for_update().one()
  assert d.model=='开天 KR722z G2' and d.spec_product_id is None and d.memory_slots==32
  assert not db.query(DeviceSpecProduct).filter(DeviceSpecProduct.model.in_(['KR722z G2','开天 KR722z G2'])).count()
  others={x.id:dump(x) for x in db.query(m.ServerDevice).filter(m.ServerDevice.id!=d.id).all()}
  before=context(db).compute_device(d,with_lines=True);audit['before']={'device':dump(d),'price':before}
  sp=DeviceSpecProduct(batch='联想兆芯官网补采_20261201',source='兆芯官网/联想开天供稿',product_code=d.standard_id,manufacturer=d.manufacturer,series=d.series,model=d.model,device_category='主机',collection_result='已补采/后置盘位组合待核',site='兆芯官网',page_url=audit['source'],collect_date='2026-12-01',channel_type='芯片厂商官网/整机厂商供稿',channel_note='正文及规格图共同采集；后置4盘与4+4盘表述冲突，待核组合。',remark='HTML和规格图归档于data/device_specs/web/lenovo；规格证据及SHA256见纠偏审计。')
  for i,(key,value) in enumerate(FIELDS):sp.fields.append(DeviceSpecField(section='兆芯官网规格（2026-12-01）' if i<19 else '核验说明与待办',field_name=key,field_value=value,sort_order=i))
  sp.field_count=len(sp.fields);db.add(sp);db.flush()
  d.spec_product_id=sp.id;d.spec_match_method='型号精确匹配/兆芯官网';d.verify_status='官网规格已补/后置盘位待核'
  d.source_url=audit['source'];d.official_definition='2U通用机架式服务器，兆芯开胜KH-40000/32，标配双路'
  d.correction_note=(d.correction_note or '')+'；2026-12-01兆芯官网补采：32 DDR4 DIMM/最高2TB；前12LFF或24SFF，后置简介4盘与规格图4SFF+4LFF冲突；2M.2、10PCIe含2OCP；1300/1600W冗余电源。保留前24盘计价，TDP与后置组合待核；通用BOM的盘数小数问题已记入规格待办。'

  db.flush();after=context(db).compute_device(d,with_lines=True)
  for key,value in audit['before']['device'].items():
   if key not in ['spec_product_id','spec_match_method','verify_status','correction_note','updated_at','source_url','official_definition']:assert dump(d)[key]==value,key
  assert after['config_lines']==before['config_lines']
  assert all(dump(x)==others[x.id] for x in db.query(m.ServerDevice).filter(m.ServerDevice.id!=d.id).all())
  audit['after']={'device':dump(d),'spec':dump(sp),'price':after}
  path=ROOT/'docs/数据纠偏记录'/('Lenovo_KR722z_G2_specs_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json');path.write_text(json.dumps(audit,ensure_ascii=False,indent=2,default=str))
  if apply:
   db.commit();audit['status']='applied';path.write_text(json.dumps(audit,ensure_ascii=False,indent=2,default=str))
  else:db.rollback()
 print(json.dumps({'status':audit['status'],'spec_id':audit['after']['spec']['id'],'fields':len(FIELDS),'audit':str(path)},ensure_ascii=False))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--apply',action='store_true');run(p.parse_args().apply)
