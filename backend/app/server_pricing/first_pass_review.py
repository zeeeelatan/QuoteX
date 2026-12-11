"""第一轮人工证据核验。只对名单内型号写入，规则筛查结果不自动改库。"""
import json

FIELD = '型号身份与盘位核验'
BATCH = '20261128-R1'
IDENTITY_URL = 'https://pubs.lenovo.com/lxce-ux/ux_r_supportedhwcomponents'
SR590_URL = 'https://lenovopress.lenovo.com/lp1048-thinksystem-sr590-server-xeon-sp-gen2'
SR588_URL = 'https://www.bencom.cn/public/uploads/files/20220222/5f2d39a7d126f42e242c260bd7f1e24d.pdf'


def profile(number):
    is588 = number == '588'
    return {
        'batch': BATCH,
        'identity': {'series': 'ThinkServer' if is588 else 'ThinkSystem',
                     'model': 'SR' + number, 'machine_types': ['7D4M'] if is588 else ['7X98', '7X99'],
                     'scope': '型号家族支持编码，具体设备须按铭牌或MTM确认',
                     'generation': 'CL', 'source': IDENTITY_URL},
        'drive_options': [
            {'size': '2.5', 'position': '待核实' if is588 else '前置', 'max_count': 16,
             'backplane': 'SAS/SATA；选配最多4个AnyBay', 'status': '资料列明，具体背板PN待补'},
            {'size': '3.5', 'position': '待核实' if is588 else '前置', 'max_count': 12,
             'backplane': '热插拔；具体背板PN待补', 'status': '资料列明'},
            {'size': '3.5', 'position': '后置', 'max_count': None if is588 else 2,
             'backplane': '待核实' if is588 else 'SAS/SATA；具体背板PN待补',
             'status': '未确认兼容性，不按0处理' if is588 else '12前置+2后置方案，非所有机箱标配'},
            {'size': '3.5', 'position': '待核实' if is588 else '前置', 'max_count': 8,
             'backplane': '易插拔', 'status': '与热插拔方案互斥，不累加'},
        ],
        'source': SR588_URL if is588 else SR590_URL,
        'source_grade': '原厂署名彩页的第三方留存副本' if is588 else '原厂产品指南',
        'document_version': '2020' if is588 else '2023-08-01',
        'pricing_note': '最大盘位16仅为旧模板兼容字段；不同尺寸及背板方案互斥，不能相加或直接作为实际配置。',
        'service_status': '未统一服务包，不据文档服务差异直接调硬件价',
        'pending': ['主板与机箱FRU', '背板与线缆PN', '实际MTM及服务编码', '同配置部件单价证据'],
    }


TARGETS = {
    'LNV-H0010': {'number': '588', 'models': {'ThinkSystem SR588', 'ThinkServer SR588'}, 'spec_id': 187},
    'LNV-H0011': {'number': '590', 'models': {'ThinkSystem SR590'}, 'spec_id': 188},
}


def plan(device):
    target = TARGETS.get(device.standard_id)
    if not target:
        return None
    if device.model not in target['models'] or device.spec_product_id != target['spec_id']:
        raise ValueError(f'{device.standard_id} 身份或规格映射已变化，停止写入')
    p = profile(target['number'])
    patch = {'series': p['identity']['series'],
             'model': p['identity']['series'] + ' SR' + target['number'],
             'generation': 'CL', 'generation_basis': '补采核实', 'max_drives': 16.0}
    # 原同平台结论仅为建库推定，不能覆盖机器类型差异。
    patch['same_platform'] = '核心规格接近，主板/机箱FRU同平台关系待核实'
    note = f'{BATCH} 按原厂资料核验身份及第二代CPU、16个SFF盘位；分盘型/位置证据见规格库“{FIELD}”；不按原价校准。'
    old = device.correction_note or ''
    patch['correction_note'] = old if note in old else (old + '；' + note).strip('；')
    return {'standard_id': device.standard_id, 'patch': patch, 'profile': p,
            'before': {k: getattr(device, k) for k in patch}}


def read_profile(fields):
    for f in fields:
        if f.field_name == FIELD:
            try:
                p = json.loads(f.field_value)
                return p if isinstance(p, dict) else None
            except (TypeError, ValueError):
                return None
    return None


def comparison(left, right):
    """逐项保留实际计价PN和数量。未含服务/底座拆分时不宣称完全同配置。"""
    keys = ('kind', 'pn', 'qty', 'unit_price', 'subtotal')
    def lines(out):
        return sorted([{k: x.get(k) for k in keys} for x in out.get('config_lines', [])],
                      key=lambda x: str((x['kind'], x['pn'], x['qty'])))
    a, b = lines(left), lines(right)
    return {'left_lines': a, 'right_lines': b, 'same_priced_lines': bool(a) and a == b,
            'left_price': left.get('corrected_price'), 'right_price': right.get('corrected_price'),
            'delta': None if left.get('corrected_price') is None or right.get('corrected_price') is None
            else round(left['corrected_price'] - right['corrected_price'], 2),
            'conclusion': '仅比较当前模型已展开的部件；底座内网卡/电源及服务未独立核实，不能视为完整同配置成交比较'}
