"""原厂规格重建的型号专属配置：固定标准数量、独立满配数量、缺价不补零。"""
PREFIXES = ('T-SUN-', 'T-APP-SUN-')

def applies(device):
    return (device.template_id or '').startswith(PREFIXES)

def full_quantity(rule, default):
    if (rule or '').startswith('满配:'):
        value = float(rule.split(':', 1)[1])
        if value < default:
            raise ValueError('满配数量不得小于标准配置数量')
        return value
    return default

def finish(ctx, d, out, tpl, result):
    """整机与满配均按实际逐行数量汇总，含缺价行时返回待价，保留配置明细。"""
    lines = result['lines']
    cpu = result['cpu']
    out.update(cpu_pn=cpu['pn'], cpu_qty=cpu['qty'], cpu_unit_price=cpu['unit'],
               cpu_source='型号专属处理器配置（内部因子编码，具体SKU/单价按采集状态）',
               brand_coefficient=1.0, pricing_scope='适用')
    def amount(items, full=False):
        key='full_qty' if full else 'qty'
        if any(x[key] and x['unit_price'] is None for x in items):return None
        return sum(x[key]*(x['unit_price'] or 0) for x in items)
    groups={'cpu_subtotal':[x for x in lines if x['kind']=='CPU'],
            'base_price':[x for x in lines if x['kind']=='底座'],
            'memory_price':[x for x in lines if x['part_class']=='内存'],
            'disk_price':[x for x in lines if x['part_class']=='硬盘'],
            'raid_price':[x for x in lines if x['part_class']=='RAID/HBA'],
            'gpu_price':[x for x in lines if x.get('gpu')],
            'other_price':[x for x in lines if x['kind'] not in ('CPU','底座') and x['part_class'] not in ('内存','硬盘','RAID/HBA') and not x.get('gpu')]}
    for key,items in groups.items():out[key]=amount(items)
    out['full_memory_price']=amount(groups['memory_price'],True)
    out['full_disk_price']=amount(groups['disk_price'],True)
    for x in lines:
        x['subtotal']=None if x['unit_price'] is None and x['qty'] else x['qty']*(x['unit_price'] or 0)
    out['configuration_note']=tpl.standard_config
    out['warnings'].append('项目标准配置，非原厂唯一标配；满配仅限选定CPU/内存/盘笼方案，软件授权与服务另计。')
    missing=[x['pn'] for x in lines if (x['qty'] or x['full_qty']) and x['unit_price'] is None]
    if missing:
        out['warnings'].append('待采单价：'+'、'.join(missing))
        out['confidence']='D';out['confidence_note']='配置已按官方规格重建，部件/底座单价尚未齐备'
        out['adjust_price']=out['adjust_full_price']=None
        return ctx._manual(out,'官方规格配置已建，部件/底座待价')
    if result['errors']:
        out['confidence']='D';out['confidence_note']='配置约束待处理'
        return ctx._manual(out,'配置调整无效或超出规格')
    from app.pricing_formula import excel_round
    out['corrected_price']=excel_round(amount(lines),0)
    out['anchor_price']=out['corrected_price']
    out['full_price']=excel_round(amount(lines,True),0)
    out['reference_price']=excel_round(out['corrected_price'],-2)
    out['price_basis']='型号专属BOM逐项汇总（单价来源见部件库）'
    out['confidence']='C';out['confidence_note']='型号专属BOM；实际兼容性与价格来源需按配置核验'
    return out
