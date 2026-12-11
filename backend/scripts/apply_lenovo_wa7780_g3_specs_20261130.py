"""WA7780 G3网页补采及Intel平台纠偏；默认预览回滚。"""
import sys,json,argparse
from pathlib import Path
from datetime import datetime
sys.path.insert(0,str(Path(__file__).parent))
from rebuild_oracle_configs_20261129 import context,dump
from app.database import SessionLocal
from app.models import server_pricing as m
from app.models.device_spec import DeviceSpecProduct,DeviceSpecField
ROOT=Path(__file__).resolve().parents[2]
URL='https://www.lenovozdl.com/item/418.html'
FIELDS=[
('补采来源','成都强川科技第三方产品页；用户指定URL：'+URL+'；浏览器读取可见配置表及正文。非联想官网，机器类型编码未提供。'),
('CPU平台与示例配置','页面正文称第四代/第五代Intel Xeon Scalable；销售示例为2×Xeon Platinum 8468，105MB缓存、2.10GHz。纠正原主机AMD9平台；第五代支持仅本第三方页面声明，需原厂配置矩阵确认。'),
('芯片组','销售配置表列Intel C741。'),
('示例内存（非上限）','1.5TB DDR5 DIMM；没有DIMM数量、单条容量或插槽上限，不能据容量反推32槽或24槽。'),
('示例硬盘（非上限）','12×960GB SATA SSD；未给尺寸、前后位置、背板或最大盘位。不能将12视为平台最大盘数。'),
('GPU配置','NVIDIA HGX 8-GPU NVLink；第三方页面未注明具体GPU型号。既有官网来源记录的H800/640GB/400GB每秒属于H800发布配置，不能推广至任意HGX GPU。'),
('示例电源（非全平台上限）','销售表列3+3冗余、3000W、80 PLUS Titanium。不可将6×3000W认定为正常整机功耗，也不可改用普通双电源底座。'),
('网络与RDMA','正文列IB、RoCE；最多8张RDMA高速网卡、3.2Tb/s聚合带宽，属于扩展能力，非默认安装数量。'),
('存储互连','正文说明GPU Direct Storage（GDS）支持GPU与NVMe低延迟互联；不代表所列12个SATA SSD本身具有NVMe能力。'),
('散热','三重独立风道。页面约10%节能为宣传比较，缺测试条件，不作为定价性能系数。'),
('操作系统及服务','销售表列Microsoft、SUSE等及联想3年全国上门有限保修；无具体OS版本、EOS/EOSL承诺。'),
('硬件上限待核','原主机6U、24内存槽、8盘、400W来自历史同平台推算；本页面不支持这些上限且AMD平台身份已证实错配，本轮清空为待核。仅确认双CPU和八GPU平台。12盘销售示例单列，不当最大值。'),
('定价与生命周期边界','保留HGX八卡不含GPU模组模板，仅纠正CPU平台SPR。模板CPU、内存、磁盘及底座仍为估算，未按销售示例建立实际BOM；尤其3+3电源/机箱与GPU模组成本需独立确认。现有生命周期仍是推算；原台账价不作为定价依据。')]
def run(apply=False):
 audit={'status':'preview','source':URL,'method':'Chrome可见产品配置表与正文人工提炼','new_fields':FIELDS}
 with SessionLocal() as db:
  d=db.query(m.ServerDevice).filter_by(standard_id='LNV-H0327').with_for_update().one();assert d.model=='问天 WA7780 G3' and d.spec_product_id is None and d.generation=='AMD9'
  sp=db.query(DeviceSpecProduct).filter_by(id=270).with_for_update().one();assert sp.model=='WA7780 G3' and sp.field_count==10
  audit['before']={'device':dump(d),'spec':dump(sp),'fields':[dump(f) for f in sp.fields],'price':context(db).compute_device(d,with_lines=True)}
  others={x.id:dump(x) for x in db.query(m.ServerDevice).filter(m.ServerDevice.id!=d.id)}
  for i,(n,v) in enumerate(FIELDS):sp.fields.append(DeviceSpecField(section='第三方销售配置及正文补采（2026-11-30）',field_name=n,field_value=v,sort_order=10+i))
  sp.field_count=len(sp.fields);sp.collect_date='2026-11-30';sp.channel_type='原厂发布记录+第三方配置补充'
  sp.channel_note='原10字段保留官网来源；新增13字段来自用户指定强川科技产品页，区分销售配置与硬件上限。'
  sp.remark=(sp.remark or '')+'；2026-11-30补采链接：'+URL+'；page_url保留原官网发布文章；第三方销售配置不视为平台最大规格。'
  d.spec_product_id=sp.id;d.spec_match_method='型号精确匹配/原厂记录与第三方补充';d.generation='SPR';d.generation_basis='官网记录第四代Intel，第三方示例8468；第五代支持待核'
  d.cpu_sockets=2;d.memory_slots=None;d.max_drives=None;d.cpu_tdp=None;d.rack_units=None
  d.verify_status='Intel平台纠偏/上限与BOM待核'
  d.official_definition='Intel Xeon平台HGX八GPU AI大模型训练服务器'
  d.chassis_family='HGX八GPU专用机箱';d.chassis_note='第三方示例3+3×3000W钛金电源；机架U数、DIMM槽数、盘位上限和CPU TDP待原厂指南核实。12×960GB是示例配置。'
  d.correction_note=(d.correction_note or '')+'；2026-11-30纠偏：用户指定强川页面与已有官网规格记录均指向Intel Xeon，废止此前AMD EPYC/AMD9判断，改SPR分类并关联规格270。清空源自同平台推算的6U/24槽/8盘/400W，避免当作已核规格。1.5TB、12×960GB、3+3×3000W仅为销售配置。模板未重建，GPU模组及实际BOM待核。'
  db.flush();after=context(db).compute_device(d,with_lines=True)
  assert not any('AMD' in x.get('description','') for x in after.get('config_lines',[]) if x['part_class']=='CPU')
  assert all(dump(db.get(m.ServerDevice,k))==v for k,v in others.items())
  audit['after']={'device':dump(d),'spec':dump(sp),'price':after};audit['other_devices_unchanged']=len(others)
  path=ROOT/'docs/数据纠偏记录'/('Lenovo_WA7780_G3_specs_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json');path.write_text(json.dumps(audit,ensure_ascii=False,indent=2,default=str))
  if apply:db.commit();audit['status']='applied';path.write_text(json.dumps(audit,ensure_ascii=False,indent=2,default=str))
  else:db.rollback()
 print(json.dumps({'status':audit['status'],'spec_id':270,'fields':audit['after']['spec']['field_count'],'audit':str(path)},ensure_ascii=False))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--apply',action='store_true');run(p.parse_args().apply)
