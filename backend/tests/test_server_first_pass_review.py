from types import SimpleNamespace as NS
import json
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from app.models import server_pricing as m
from app.models.device_spec import DeviceSpecProduct, DeviceSpecField
from app.server_pricing.first_pass_review import FIELD, plan, read_profile, comparison
from scripts.review_server_first_pass_20261128 import run


@pytest.fixture(scope='session', autouse=True)
def setup_database():
    yield


@pytest.fixture
def review_db():
    engine = create_engine('sqlite:///:memory:')
    classes = [m.ServerDevice, m.ServerPricingParam, m.ServerPricingPart, m.ServerPricingCpuMap,
               m.ServerPricingTemplate, m.ServerPricingBom, m.ServerPricingBrand, m.ServerDeviceAdjustment,
               DeviceSpecProduct, DeviceSpecField]
    for cls in classes:
        cls.__table__.create(engine)
    with Session(engine) as db:
        db.add(m.ServerPricingTemplate(template_id='T-R2-2S-D4', socket='2S', base_value=18500))
        db.add_all([m.ServerPricingPart(pn='CPU-old', part_class='CPU', price_value=2455),
                    m.ServerPricingPart(pn='CPU-new', part_class='CPU', price_value=2808),
                    m.ServerPricingPart(pn='DISK', part_class='硬盘', price_value=2250)])
        db.add_all([m.ServerPricingCpuMap(socket='2S', generation=g, tier='入门', pn=p, qty=2)
                    for g, p in [('SKL', 'CPU-old'), ('CL', 'CPU-new')]])
        db.add(m.ServerPricingBom(template_id='T-R2-2S-D4', pn='DISK', qty=2, qty_rule='数据盘'))
        for id, num, spec, gen, bays in [(10, '588', 187, 'CL', 16), (11, '590', 188, 'SKL', 12)]:
            db.add(m.ServerDevice(id=id, standard_id=f'LNV-H00{id}', manufacturer='联想/Lenovo',
                                 series='ThinkSystem', model='ThinkSystem SR' + num, generation=gen,
                                 spec_product_id=spec, max_drives=bays, memory_slots=16, cpu_sockets=2,
                                 template_id='T-R2-2S-D4', tier='入门', machine_class='主流机架(1-2路)',
                                 correction_note='历史说明', original_price=27000))
            db.add(DeviceSpecProduct(id=spec, batch='test', manufacturer='联想', model='SR' + num,
                                    device_category='主机', collection_result='已采集', field_count=1,
                                    fields=[DeviceSpecField(field_name='Processor', field_value='Intel Xeon Scalable Gen 2 processors')]))
        db.commit()
        yield db
    engine.dispose()


def test_preview_apply_and_repeat_preserve_original_specs(review_db, tmp_path):
    report = run(review_db, tmp_path / 'preview.json')
    assert report['scanned'] == 2
    assert review_db.get(m.ServerDevice, 11).generation == 'SKL'
    assert report['comparison']['delta'] == 0
    applied = run(review_db, tmp_path / 'apply.json', True)
    assert applied['status'] == 'applied'
    assert review_db.get(m.ServerDevice, 10).model == 'ThinkServer SR588'
    assert review_db.get(m.ServerDevice, 11).generation == 'CL'
    assert review_db.get(m.ServerDevice, 11).original_price == 27000
    s = review_db.get(DeviceSpecProduct, 187)
    assert s.fields[0].field_value == 'Intel Xeon Scalable Gen 2 processors'
    p = read_profile(s.fields)
    assert p['drive_options'][2]['max_count'] is None
    assert s.field_count == 2
    note = review_db.get(m.ServerDevice, 10).correction_note
    run(review_db, tmp_path / 'repeat.json', True)
    assert review_db.get(m.ServerDevice, 10).correction_note == note
    assert len([x for x in s.fields if x.field_name == FIELD]) == 1


def test_wrong_mapping_blocks_batch(review_db, tmp_path):
    review_db.get(m.ServerDevice, 11).spec_product_id = 187
    with pytest.raises(ValueError, match='映射已变化'):
        run(review_db, tmp_path / 'blocked.json', True)
    assert review_db.get(m.ServerDevice, 10).model == 'ThinkSystem SR588'


def test_existing_report_is_not_overwritten(review_db, tmp_path):
    out = tmp_path / 'keep.json'
    out.write_text('backup')
    with pytest.raises(ValueError, match='报告已存在'):
        run(review_db, out, True)
    assert out.read_text() == 'backup'


def test_missing_lines_do_not_prove_equal_configuration():
    assert not comparison({}, {})['same_priced_lines']
    assert comparison({}, {})['delta'] is None
