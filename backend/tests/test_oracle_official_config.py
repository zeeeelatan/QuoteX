"""型号专属配置回归：缺价不得报0、不同盘组满配隔离、实际数量可调整。"""
from types import SimpleNamespace as NS
import pytest
from app.server_pricing.engine import PricingContext
from app.server_pricing.configuration import quote_price, check_model_adjustments

@pytest.fixture(scope='session',autouse=True)
def setup_database():yield

def setup(priced=False, missing_disk=False):
 def part(pn,cls):return NS(pn=pn,alias=None,part_class=cls,part_subclass=cls,exclusion_flag=None,description=pn,price_value=(100 if priced and not (missing_disk and pn=='DATA') else None),price_formula=None,price_nature='待采集')
 tid='T-SUN-TEST'
 tpl=NS(template_id=tid,socket='TEST',base_value=1000 if priced else None,base_formula=None,evidence='官方规格/价格待采',standard_config='项目标准配置',direct_models=None)
 ctx=PricingContext(params=[],parts=[part('CPU','CPU'),part('MEM','内存'),part('DATA','硬盘'),part('BOOT','硬盘')],cpu_maps=[NS(socket='TEST',generation='TEST',tier='标准',pn='CPU',qty=2)],templates=[tpl],boms=[NS(template_id=tid,pn='MEM',qty=8,qty_rule='满配:16'),NS(template_id=tid,pn='DATA',qty=12,qty_rule='满配:24'),NS(template_id=tid,pn='BOOT',qty=0,qty_rule='满配:2')],brands=[],adjustments=[])
 d=NS(template_id=tid,standard_id='TEST',model='Test',manufacturer='Sun',generation='TEST',tier='标准',machine_class='高密度存储服务器',original_price=123456,release_date=None,eos_date=None,eosl_date=None,date_basis=None,cpu_sockets=2,memory_slots=16,max_drives=26)
 return ctx,d

def adj(qty,pn='DATA'):return dict(action='改数量',pn=pn,new_pn=None,qty=qty,reason='实际配置',id=None)

def test_missing_price_retains_quantities_and_null_price():
 ctx,d=setup();out=ctx.compute_device(d,with_lines=True)
 assert out['corrected_price'] is None and out['full_price'] is None
 assert out['confidence']=='D' and out['cpu_qty']==2
 assert [(x['qty'],x['full_qty']) for x in out['config_lines'] if x['part_class']=='硬盘']==[(12,24),(0,2)]
 assert out['disk_price'] is None

def test_unpriced_actual_quantity_is_not_silently_ignored():
 ctx,d=setup();out=quote_price(ctx,d,adjustments=[adj(14)])
 assert out['quote_price'] is None
 assert next(x for x in out['lines'] if x['pn']=='DATA')['qty']==14
 assert not out['items'][0]['error']
 assert ctx.compute_device(d,with_lines=True)['config_lines'][2]['qty']==12

def test_priced_actual_and_full_totals_use_separate_drive_groups():
 ctx,d=setup(True);out=ctx.compute_device(d,with_lines=True)
 assert out['corrected_price']==3200
 assert out['full_price']==5400
 assert quote_price(ctx,d,adjustments=[adj(14)])['quote_price']==3400

def test_one_missing_bom_price_cannot_be_treated_as_zero():
 ctx,d=setup(True,True);out=ctx.compute_device(d)
 assert out['cpu_subtotal']==200 and out['corrected_price'] is None

def test_boot_limit_checked_separately_from_total_drives():
 ctx,d=setup();a=NS(standard_id='TEST',operator=None,**adj(3,'BOOT'))
 errors=check_model_adjustments(ctx,d,[a],a)
 assert any('选定盘笼' in e for e in errors)
 assert quote_price(ctx,d,adjustments=[adj(3,'BOOT')])['quote_price'] is None
