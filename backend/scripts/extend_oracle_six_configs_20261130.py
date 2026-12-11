"""将前六个已补采型号从错误通用模板迁移到官方规格专属配置。"""
import json,sys,argparse
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
import rebuild_oracle_configs_20261129 as rebuild
from app.database import SessionLocal
from app.models.server_pricing import ServerDevice
from app.models.device_spec import DeviceSpecProduct

def run(apply):
 rows=[]
 specs=[('ORAC-H0147','AMD Opteron（V20z，修订版待核）','2GB DDR1 Registered ECC',4,8,'Ultra320 SCSI HDD',2,2),('ORAC-H0148','AMD Opteron（V40z，修订版待核）','4GB DDR1 Registered ECC',8,16,'Ultra320 SCSI HDD；第6盘需替换光驱',2,6),('ORAC-H0149','Intel Xeon Socket604（2.8/3.06GHz）','1GB DDR266 Registered ECC，成对安装',4,6,'3.5英寸SCA2 Ultra320 SCSI HDD；第3盘互斥光驱',2,3),('ORAC-H0150','Intel Xeon Socket604（2.8/3.06GHz）','2GB DDR266 Registered ECC，成对安装',4,6,'3.5英寸SCA2 Ultra320 SCSI HDD',2,6),('ORAC-H0151','AMD Opteron（X2100，单/双核）','2GB DDR1-400 Unbuffered ECC',2,4,'SATA HDD，容量/PN待补',2,2),('ORAC-H0152','AMD Opteron 1000双核','2GB DDR2 Unbuffered，ECC属性待核',2,4,'3.5英寸SATA HDD，容量/PN待补',2,2)]
 with SessionLocal() as db:
  for sid,cpu,mem,mq,mf,disk,dq,df in specs:
   d=db.query(ServerDevice).filter_by(standard_id=sid).one();s=db.get(DeviceSpecProduct,d.spec_product_id);key=d.model.replace('Sun Fire ','').replace(' ','-')
   rows.append(dict(standard_id=sid,spec_id=s.id,model=d.model,template_id='T-SUN-'+key,socket='SUN-'+key,generation='Opteron DDR1' if 'Opteron' in cpu and 'DDR1' in mem else 'Opteron 1000 DDR2' if 'Opteron' in cpu else 'Xeon Socket604 DDR1',machine_class='多路(4/8路)' if d.cpu_sockets==4 else '主流机架(1-2路)',rack_units=d.rack_units,cpu=d.cpu_sockets,memory_slots=d.memory_slots,max_drives=d.max_drives,node_slots=None,processor=cpu,lines=[dict(code='MEM',cls='内存',sub=mem,description=mem,qty=mq,full=mf),dict(code='HDD',cls='硬盘',sub='SCSI' if 'SCSI' in disk else 'SATA',description=disk,qty=dq,full=df)],base_description='专用底座含机箱、主板、供电散热、板载网络和所选盘笼/控制器；不含CPU/DIMM/硬盘',definition=f'{d.rack_units:g}U x86机架服务器，{d.cpu_sockets:g}路上限；{cpu}',standard_config=f'项目比较基线，非原厂唯一标配：{d.cpu_sockets:g}颗{cpu}；{mq}×{mem}；{dq}×{disk}；满配{mf}条内存/{df}盘，仍受盘笼与光驱互斥约束。',note='2026-11-30纠正CPU架构、内存类型和磁盘接口错配；单价分项核实，原价不参与。',sources=[d.source_url]))
 p=Path(__file__).parent/'data/oracle_six_configs_20261130.json';p.write_text(json.dumps(rows,ensure_ascii=False,indent=2));rebuild.DATA=p;rebuild.run(apply)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--apply',action='store_true');run(p.parse_args().apply)
