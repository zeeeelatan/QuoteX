"""复用已存在的兼容CPU价格/同规格硬盘价格基准，拆分底座基准与待核差额。"""
import json,sys,argparse
from pathlib import Path
from datetime import datetime
sys.path.insert(0,str(Path(__file__).parent))
from rebuild_oracle_configs_20261129 import context,dump
from app.database import SessionLocal
from app.models import server_pricing as m
from app.models.device_spec import DeviceSpecProduct,DeviceSpecField
CPU={
 'X2250':('CPU-E5405','https://docs.oracle.com/cd/E19121-01/sf.x2250/820-4594-17/index.html','E0 stepping须BIOS 3A11/Tools&Drivers 1.1及以上'),
 'X2270 M2':('CPU-X5675','https://docs.oracle.com/cd/E19902-01/html/821-1345/gjpje.html','手册列出的CPU选项'),
 'X4170 M2':('CPU-X5675','https://docs.oracle.com/en/engineered-systems/exadata-database-machine/dbmso/database-server-components-oracle-exadata-database-machine-x2-2.html','以官方数据库服务器版本为CPU兼容依据；通用机具体修订版仍须核验'),
 'X4800 M2':('CPU-E7-8870','https://www.oracle.com/technetwork/articles/systems-hardware-architecture/o11-058-x4800m2-arch-423198.pdf','2011架构白皮书支持的8路方案')}
DISK={'X2270 M2':('7XB7A00049','P_HDD2T','3.5英寸2TB 7.2K SATA HDD'), 'X4170 M2':('DISK-SAS300','P_HDD300','2.5英寸300GB 10K SAS HDD'), 'X4800 M2':('DISK-SAS600','P_HDD600','2.5英寸600GB 10K SAS-2 HDD')}
def run(apply):
 rows=[]
 for f in ['oracle_configs_20261129.json','oracle_six_configs_20261130.json']:rows+=json.loads((Path(__file__).parent/'data'/f).read_text())
 report={'status':'preview','changes':[],'reused':[]};folder=Path(__file__).resolve().parents[2]/'docs/数据纠偏记录';path=folder/('Oracle_price_reuse_'+datetime.now().strftime('%Y%m%d_%H%M%S')+'.json')
 with SessionLocal() as db:
  ctx=context(db)
  for r in rows:
   d=db.query(m.ServerDevice).filter_by(standard_id=r['standard_id']).with_for_update().one();t=db.query(m.ServerPricingTemplate).filter_by(template_id=d.template_id).one();s=db.get(DeviceSpecProduct,d.spec_product_id);n=d.model.replace('Sun Fire ','');key=n.replace(' ','-')
   assert d.template_id==r['template_id']
   boms=db.query(m.ServerPricingBom).filter_by(template_id=t.template_id).all();cm=db.query(m.ServerPricingCpuMap).filter_by(socket=t.socket,generation=d.generation,tier=d.tier).one()
   before={'device':dump(d),'template':dump(t),'cpu_map':dump(cm),'boms':[dump(b) for b in boms],'parts':[dump(db.query(m.ServerPricingPart).filter_by(pn=b.pn).one()) for b in boms],'spec':dump(s),'fields':[dump(f) for f in s.fields]}
   entries=[]
   if n in CPU:
    pn,url,condition=CPU[n];cm.pn=pn
    entries.append('CPU选定'+pn+'，直接引用库内单价；'+condition)
    report['reused'].append({'model':d.model,'item':'CPU','source':pn,'value':ctx.part_price(pn),'basis':url+'；'+condition,'price_source':db.query(m.ServerPricingPart).filter_by(pn=pn).one().price_source})
   if n in DISK:
    pn,alias,desc=DISK[n];b=next(b for b in boms if b.pn.endswith('-HDD'));part=db.query(m.ServerPricingPart).filter_by(pn=b.pn).one();src=db.query(m.ServerPricingPart).filter_by(pn=pn).one()
    part.description=desc+'（同规格价格参考；Oracle兼容PN/盘托待核）';part.price_formula='='+alias;part.price_value=None;part.price_nature='同规格估算';part.price_source='动态引用 '+pn+' / '+alias+'；原价格来源：'+str(src.price_source);part.price_date='2026-11-30';part.remark='仅复用同规格价格，不代表联想PN可安装于Oracle；盘托、固件及容量支持须核实。'
    entries.append(desc+'复用'+pn+'同规格价格参考，不宣称原厂PN兼容')
    report['reused'].append({'model':d.model,'item':desc,'source':pn,'value':ctx.part_price(pn),'basis':CPU[n][1],'price_source':src.price_source})
   # 基准只复用已有参数；平台差额单列，未知差额不能按0处理。
   formula='=ROUND(B_2U*K_1U,0)' if d.rack_units==1 and d.cpu_sockets==2 else '=ROUND(B_2U*K_1U*0.45,0)' if d.rack_units==1 and d.cpu_sockets==1 else '=ROUND(B_2U,0)' if d.cpu_sockets==2 else '=ROUND(B_4S,0)'
   if n=='X4370 M2':formula='=ROUND(B_2U*2,0)'
   t.base_formula=formula;t.base_value=None;t.evidence='复用基准/差额待核'
   delta_pn='SUN-'+key+'-PLATFORM-DELTA';assert not db.query(m.ServerPricingPart).filter_by(pn=delta_pn).count(),'已执行，禁止重复'
   desc=d.model+'平台差额：专用机箱/主板/电源/网络/盘笼及控制器成本与通用底座基准的净差额'
   if n in ['X4500','X4540']:desc+='；重点为4U、48盘互连及控制器，不含CPU/内存/硬盘'
   p=m.ServerPricingPart(pn=delta_pn,part_class='平台差额',part_subclass='底座净差额',description=desc,price_nature='待采集',price_date='2026-11-30',price_source='待用户确认专用底座总价或净差额',remark='可正可负；仅在确认完全相同且无需增减时填0；不得同时填底座全价和净差额。');db.add(p)
   b=m.ServerPricingBom(template_id=t.template_id,pn=delta_pn,qty=1,qty_rule='满配:1');db.add(b);db.flush()
   base=context(db).template_amounts(t.template_id).base
   entries.append(f'底座复用通用估算基准{base:g}元，另计平台净差额；不是已证实的同平台整套底座价')
   t.note='2026-11-30：底座行仅通用估算基准；平台差额行补齐专用底座成本，防止重复计价。'+'；'.join(entries)+'。原底座范围：'+r['base_description']
   t.standard_config=r['standard_config']+' 最新选型/价格复用：'+'；'.join(entries)
   d.verify_status='部分复用/差额待补';d.correction_note='2026-11-30按官方规格纠正模板并复用已有价格；'+ '；'.join(entries)+'；未复用单价见补充清单。'
   for f in s.fields:
    if f.field_name=='项目标准配置':f.field_value=t.standard_config
    elif f.field_name=='专用底座范围':f.field_value=t.note
    elif f.field_name=='配置与计价依据':f.field_value=d.correction_note
   s.channel_note='官方规格为准；项目配置复用部分价格，平台差额单列待补';s.field_count=len(s.fields)
   report['reused'].append({'model':d.model,'item':'通用底座估算基准','source':formula,'value':base,'basis':'既有参数模型，非同平台已核价；专用差额留空','price_source':'B_2U成交样本锚定/B_4S拆分推算；单路系数沿用原模板'})
   report['changes'].append({'model':d.model,'standard_id':d.standard_id,'before':before,'after':{'device':dump(d),'template':dump(t),'cpu_map':dump(cm),'delta_part':dump(p),'delta_bom':dump(b)}})
  db.flush();ctx=context(db)
  for c in report['changes']:
   d=db.query(m.ServerDevice).filter_by(standard_id=c['standard_id']).one();o=ctx.compute_device(d,with_lines=True);assert o['corrected_price'] is None
   c['after']['price']=o
  path.write_text(json.dumps(report,ensure_ascii=False,indent=2,default=str))
  if apply:db.commit();report['status']='applied';path.write_text(json.dumps(report,ensure_ascii=False,indent=2,default=str))
  else:db.rollback()
 print(json.dumps({'status':report['status'],'models':len(rows),'reuse_rows':len(report['reused']),'audit':str(path)},ensure_ascii=False))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--apply',action='store_true');run(p.parse_args().apply)
