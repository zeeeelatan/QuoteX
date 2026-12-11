"""按《H3C无线AC产品介绍》6W101（2023-04-15）补整机。

最大 AP 只在手册给出单一数字时写入。单卡/双卡、普通 AP/面板 AP 两套数字都留在规格说明。
插卡扩展到的数字不写入。License 编码、AC 插卡和融合 AC 平台名不新建。
支持 PoE+ 但没有整机供电瓦数时，不写 poe_power_w。
"""
from __future__ import annotations

import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.database import SessionLocal  # noqa: E402
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct  # noqa: E402
from app.models.network_pricing import NetworkDevice  # noqa: E402
from app.network_pricing.engine import load_network_context  # noqa: E402

PDF_SRC = ROOT / "pilot/02-产品介绍-H3C无线AC产品介绍.pdf"
PDF_REL = "网络-新华三/H3C-无线AC产品介绍-6W101.pdf"
PDF_DEST = ROOT / "data/device_specs/pdfs" / PDF_REL
MFR = "新华三/H3C"
SECTION = "产品介绍6W101"
BATCH = "新华三无线AC产品介绍_20261204"
KEEP = {"官网已核实", "官方规格已补充", "原厂手册已映射"}

# 已有型号：只追加说明。ap 已有则不改。ports 任一端已有则不改。
# poe True 只在当前为 False 且本页写明支持 PoE+ 时改正。
NOTES = {
    "WX5540X": "Comware V7。默认 0 AP。最大 AP：单卡 3584，双卡 5120。两套都保留，不写入最大 AP。用户 51200。支持 IRF。接口只有 1 个管理电口、1 个 Console、2 个 USB。",
    "WX3510X": "Comware V9。默认 0 AP。最大 AP 384。用户 7680。不支持 IRF。8 个千兆电口，8 个千兆 SFP，1 个管理口。",
    "WX5580H": "Comware V7。默认 0 AP。最大 AP 10240。用户 49152。支持 IRF。8 个千兆电口，12 个万兆 SFP+，4 个 40G QSFP+，1 个管理口。",
    "WX5560H": "Comware V7。默认 0 AP。最大 AP 6144。用户 40960。支持 IRF。8 个千兆电口，12 个万兆 SFP+，4 个 40G QSFP+，1 个管理口。",
    "WX5540H": "Comware V7。默认 0 AP。最大 AP 3072。用户 30720。支持 IRF。12 个千兆电口与 12 个 SFP 组成 Combo，另有 4 个万兆 SFP+ 和 1 个管理口。Combo 不另加端口。",
    "WX3540H": "Comware V7。默认 0 AP。最大 AP 1024。用户 20480。支持 IRF。8 个千兆电口与 8 个 SFP 组成 Combo，另有 2 个万兆 SFP+。",
    "WX3520H": "Comware V7。默认 0 AP。最大 AP 512。用户 16384。支持 IRF。8 个千兆电口与 8 个 SFP 组成 Combo，另有 2 个万兆 SFP+。",
    "WX3510H": "Comware V7。默认 0 AP。最大 AP 256。用户 8192。支持 IRF。8 个千兆电口与 8 个 SFP 组成 Combo，1 个 Console。",
    "WX3508H": "Comware V7。默认 0 AP。最大 AP 256。用户 4096。支持 IRF。8 个千兆电口，2 个 SFP 与电口 7～8 组成 Combo，1 个 Console，1 个 USB，1 个 SD。",
    "WX3024H": "Comware V7。默认 0 AP。最大 AP 128。用户 4096。不支持 IRF。支持 PoE+，本页没有整机供电瓦数。",
    "WX3024H-L": "Comware V7。默认 0 AP。最大 AP 64。用户 2048。不支持 IRF。支持 PoE+，本页没有整机供电瓦数。",
    "WX3024H-F": "Comware V7。默认 24 AP。最大 AP 128。用户 4096。不支持 IRF。支持 PoE+，本页没有整机供电瓦数。",
    "WX3010H": "Comware V7。默认 0 AP。最大 AP 64。用户 2048。不支持 IRF。支持 PoE+，本页没有整机供电瓦数。",
    "WX3010H-L": "Comware V7。默认 0 AP。最大 AP 64。用户 2048。不支持 IRF。支持 PoE+，本页没有整机供电瓦数。",
    "WX2560H": "Comware V7。默认 0 AP。最大 AP 128。用户 3072。不支持 IRF。2 个 WAN 电口，6 个 LAN 电口，2 个 SFP 与电口 5～6 组成 Combo。",
    "WX2540H": "Comware V7。默认 0 AP。最大 AP 48。用户 1536。不支持 IRF。4 个 LAN 电口支持 PoE+，本页没有整机供电瓦数。",
    "WX2510H": "Comware V7。默认 0 AP。最大 AP 16。用户 1024。不支持 IRF。",
    "WX5540E": "出厂 V5，可升级 V7。默认 0 AP。最大 AP 1536。用户 30720。支持 IRF。",
    "WX5510E": "出厂 V5，可升级 V7。默认 0 AP。最大 AP 512。用户 10240。支持 IRF。",
    "WBC560": "Comware V7。默认 0 AP。最大 AP 2048。用户 32768。不支持 IRF。本页该列是 2 个千兆电口、2 个万兆 SFP+、1 个 HDM。已有端口串不改。",
    "WAC381": "Comware V7。默认 100 AP。最大 AP：普通 AP 200，面板 AP 400。两套都保留，不写入最大 AP。用户 2048。不支持 IRF。",
    "WAC380-120": "Comware V7。默认 120 AP。最大 AP：普通 AP 136，面板 AP 272。两套都保留，不写入最大 AP。用户 2048。",
    "WAC380-90": "Comware V7。默认 90 AP。最大 AP：普通 AP 90，面板 AP 180。两套都保留，不写入最大 AP。用户 2048。License 写明不支持。",
    "WAC380-60": "Comware V7。默认 60 AP。最大 AP：普通 AP 60，面板 AP 120。两套都保留，不写入最大 AP。用户 2048。License 写明不支持。",
    "WAC380-30": "Comware V7。默认 30 AP。最大 AP：普通 AP 30，面板 AP 60。两套都保留，不写入最大 AP。用户 1024。License 写明不支持。",
    "WX3508H-WiNet": "Comware V7。默认 0 AP。最大 AP 256。用户 4096。支持 IRF。",
    "WX2560H-WiNet": "Comware V7。默认 0 AP。最大 AP 128。用户 3072。不支持 IRF。",
    "G340": "Comware V7。默认 40 AP。最大 AP：普通 AP 128，面板 AP 256。两套都保留，不写入最大 AP。用户 2048。模板保持原样。",
    "MSG360-40": "Comware V7。默认 40 AP。最大 AP：普通 AP 80，面板 AP 160。两套都保留，不写入最大 AP。用户 2048。",
    "MSG360-20": "Comware V7。默认 20 AP。最大 AP：普通 AP 40，面板 AP 80。两套都保留，不写入最大 AP。用户 1024。",
    "MSG360-10-PWR": "Comware V7。默认 10 AP。最大 AP：普通 AP 20，面板 AP 40。两套都保留，不写入最大 AP。用户 1024。已有 PoE 196W 不改。",
    "MSG360-10": "Comware V7。默认 10 AP。最大 AP：普通 AP 20，面板 AP 40。两套都保留，不写入最大 AP。用户 1024。",
    "MSG360-4-PWR": "Comware V7。默认 4 AP。最大 AP：普通 AP 8，面板 AP 16。两套都保留，不写入最大 AP。用户 256。支持 PoE+，本页没有整机供电瓦数。",
    "MSG360-4": "Comware V7。默认 4 AP。最大 AP：普通 AP 8，面板 AP 16。两套都保留，不写入最大 AP。用户 256。",
}

# 空着的最大 AP 写入单一数字。端口只在两端都空时写入。
COLUMN = {
    "WX2540H": {"poe": True},
    "WX2508H-PWR-LTE": {
        "ap": 12,
        "down": "4个100/1000BASE-T LAN",
        "up": "1个100/1000BASE-T WAN；1个Console；1个USB",
        "note": "Comware V7。默认 0 AP。最大 AP 12。用户 1024。支持 PoE+，另有 2 个 4G SIM 和 1 个 Micro SD。本页没有整机供电瓦数。",
    },
    "WX2540H-F": {
        "ap": 48,
        "poe": True,
        "down": "4个100/1000BASE-T LAN（PoE+）",
        "up": "1个100/1000BASE-T WAN；1个Console；1个USB；1个SD",
        "note": "Comware V7。默认 48 AP，最大 AP 48。用户 1536。License 写明不支持。支持 PoE+，本页没有整机供电瓦数。",
    },
    "WX2510H-F": {
        "ap": 16,
        "poe": True,
        "down": "4个100/1000BASE-T LAN（PoE+）",
        "up": "1个100/1000BASE-T WAN；1个Console；1个USB；1个SD",
        "note": "Comware V7。默认 16 AP，最大 AP 16。用户 1024。License 写明不支持。支持 PoE+，本页没有整机供电瓦数。",
    },
}

# 新建整机。max_ap 为 None 表示两套数字，不写入。
NEW = {
    "WX5560X": dict(tpl="T-WL-AC-H", basis="大型园区/核心无线控制器AC", series="WX", ap=None, poe=False,
                    up="1个100/1000BASE-T管理口；1个Console；2个USB",
                    note="Comware V7。默认 0 AP。最大 AP：单卡 8192，双卡 10240。两套都保留，不写入最大 AP。用户 102400。支持 IRF。"),
    "WX3540X": dict(tpl="T-WL-AC-H", basis="大型园区/核心无线控制器AC", series="WX", ap=1536, poe=False,
                    down="8个1000BASE-T", up="8个1000BASE-X SFP；1个管理口；1个Console；2个USB",
                    note="Comware V9。默认 0 AP。最大 AP 1536，插卡可扩展到 2048。只写入 1536。用户 30720。不支持 IRF。"),
    "WX3520X": dict(tpl="T-WL-AC-H", basis="大型园区/核心无线控制器AC", series="WX", ap=768, poe=False,
                    down="8个1000BASE-T", up="8个1000BASE-X SFP；1个管理口；1个Console；2个USB",
                    note="Comware V9。默认 0 AP。最大 AP 768。用户 15360。不支持 IRF。"),
    "WX2580X": dict(tpl="T-WL-AC-H", basis="大型园区/核心无线控制器AC", series="WX", ap=512, poe=False,
                    down="8个100/1000BASE-T；2个2.5G/1000BASE-T", up="2个10GBASE-R SFP+；1个Console；1个USB",
                    note="Comware V7。默认 0 AP。最大 AP 512。用户 8192。不支持 IRF。"),
    "WX2560X": dict(tpl="T-WL-AC-S", basis="中小园区无线控制器AC", series="WX", ap=144, poe=False,
                    down="8个100/1000BASE-T；2个2.5G/1000BASE-T", up="2个10GBASE-R SFP+；1个Console；1个USB",
                    note="Comware V7。默认 0 AP。最大 AP 144。用户 4096。不支持 IRF。"),
    "WCG382": dict(tpl="T-WL-AC-S", basis="中小园区无线控制器AC", series="WCG", ap=200, poe=False,
                   down="8个1000BASE-T", up="8个1000BASE-X SFP；1个管理口；1个Console；2个USB",
                   note="无线中控网关。Comware V9。默认 0 AP。最大 AP 200。用户 8192。不支持 IRF。"),
    "WX3508X-E": dict(tpl="T-WL-AC-S", basis="中小园区无线控制器AC", series="WX", ap=256, poe=False,
                      down="8个1000BASE-T", up="8个1000BASE-X SFP；1个管理口；1个Console；2个USB",
                      note="Comware V9。默认 64 AP。最大 AP 256。用户 10000。不支持 IRF。"),
    "WX2508X-E": dict(tpl="T-WL-AC-S", basis="中小园区无线控制器AC", series="WX", ap=128, poe=False,
                      down="8个100/1000BASE-T；2个2.5G/1000BASE-T", up="2个10GBASE-R SFP+；1个Console；1个USB",
                      note="Comware V7。默认 32 AP。最大 AP 128。用户 8000。不支持 IRF。"),
    "WX2580X-LI": dict(tpl="T-WL-AC-H", basis="大型园区/核心无线控制器AC", series="WX", ap=512, poe=False,
                       down="8个100/1000BASE-T；2个2.5G/1000BASE-T", up="2个10GBASE-R SFP+；1个Console；1个USB",
                       note="Comware V7。默认 0 AP。最大 AP 512。用户 8192。不支持 IRF。"),
    "WX2560X-LI": dict(tpl="T-WL-AC-S", basis="中小园区无线控制器AC", series="WX", ap=256, poe=False,
                       down="8个100/1000BASE-T；2个2.5G/1000BASE-T", up="2个10GBASE-R SFP+；1个Console；1个USB",
                       note="Comware V7。默认 0 AP。最大 AP 256。用户 4096。不支持 IRF。"),
    "WX2550X-LI": dict(tpl="T-WL-AC-S", basis="中小园区无线控制器AC", series="WX", ap=256, poe=False,
                       down="8个100/1000BASE-T", up="2个10GBASE-R SFP+；1个Console；1个USB",
                       note="Comware V7。默认 0 AP。最大 AP 256。用户 4096。不支持 IRF。"),
    "WX2540X-LI": dict(tpl="T-WL-AC-S", basis="中小园区无线控制器AC", series="WX", ap=256, poe=False,
                       down="8个100/1000BASE-T；2个2.5G/1000BASE-T", up="2个10GBASE-R SFP+；1个Console；1个USB",
                       note="Comware V7。默认 0 AP。最大 AP 256。用户 3072。不支持 IRF。"),
    "WX2520X-LI": dict(tpl="T-WL-AC-S", basis="中小园区无线控制器AC", series="WX", ap=128, poe=False,
                       down="8个100/1000BASE-T", up="2个10GBASE-R SFP+；1个Console；1个USB",
                       note="Comware V7。默认 0 AP。最大 AP 128。用户 2048。不支持 IRF。"),
    "WX3520H-F": dict(tpl="T-WL-AC-H", basis="大型园区/核心无线控制器AC", series="WX", ap=512, poe=False,
                      down="8个100/1000BASE-T", up="8个100BASE-FX/1000BASE-X SFP Combo；2个10G SFP+；1个Console",
                      note="Comware V7。默认 64 AP。最大 AP 512。用户 16384。支持 IRF。SFP 与对应电口是 Combo，不另加端口。"),
    "WX3010H-X": dict(tpl="T-WL-AC-S", basis="中小园区无线控制器AC", series="WX", ap=48, poe=True,
                      down="8个2.5G/1000/100BASE-T PoE+", up="2个10G/1G SFP+；1个Console；1个USB",
                      note="Comware V7。默认 0 AP。最大 AP 48。用户 1536。不支持 IRF。支持 PoE+，本页没有整机供电瓦数。"),
    "WX1804H": dict(tpl="T-WL-AP-STD", basis="室内吸顶/面板无线AP", series="WX", ap=4, poe=True, sheet="C_无线网络设备",
                    down="4个100/1000BASE-T LAN（PoE+）", up="1个100/1000BASE-T WAN；1个Console；1个USB",
                    note="Comware V7。默认 0 AP。最大 AP 4。用户 128。不支持 IRF。支持 PoE+，本页没有整机供电瓦数。沿用同名 PWR 款的面板 AP 模板。"),
    "WBC580 G2": dict(tpl="T-WL-AC-H", basis="大型园区/核心无线控制器AC", series="WBC", ap=2048, poe=False,
                      down="4个1000BASE-T", up="1个HDM电口；2个10G SFP+；1个VGA；3个USB",
                      note="Comware V7。默认 0 AP。最大 AP 2048。用户 32768。不支持 IRF。与库内 WBC580 分列。"),
    "VAC1000": dict(tpl="T-WL-AC-H", basis="大型园区/核心无线控制器AC", series="VAC", ap=2048, poe=False,
                    note="Comware V7。默认 32 AP，注明为 180 天临时 License。最大 AP 2048。用户 32768。不支持 IRF。本页没有业务端口。"),
    "WX2510H-WiNet": dict(tpl="T-WL-AC-S", basis="中小园区无线控制器AC", series="WX", ap=16, poe=True,
                          down="4个100/1000BASE-T LAN（PoE+）", up="1个100/1000BASE-T WAN；1个Console；1个USB；1个SD",
                          note="Comware V7。默认 0 AP。最大 AP 16。用户 1024。不支持 IRF。支持 PoE+，本页没有整机供电瓦数。"),
    "G310-P": dict(tpl="T-WL-AC-S", basis="中小园区无线控制器AC", series="G", ap=None, poe=True,
                   down="10个100/1000BASE-T LAN（PoE+）", up="1个Console；1个USB",
                   note="Comware V7。默认 10 AP。最大 AP：普通 AP 32，面板 AP 64。两套都保留，不写入最大 AP。用户 1024。支持 PoE+，本页没有整机供电瓦数。同表还有一列没有型号名，没有另建。"),
    "MSG360-22L-PWR": dict(tpl="T-WL-AP-PRO", basis="高端高密/室外无线AP", series="MSG", ap=None, poe=True,
                           down="22个100/1000BASE-T LAN（PoE+）", up="2个100/1000BASE-T WAN；4个SFP Combo；1个Console；1个USB",
                           note="Comware V7。默认 22 AP。最大 AP：普通 AP 44，面板 AP 88。两套都保留，不写入最大 AP。用户 256。支持 PoE+，本页没有整机供电瓦数。沿用同系列 MSG 模板。"),
    "MSG360-20N": dict(tpl="T-WL-AP-PRO", basis="高端高密/室外无线AP", series="MSG", ap=None, poe=False,
                       down="6个100/1000BASE-T LAN", up="2个100/1000BASE-T WAN；1个Console；2个USB；1个DEBUG",
                       note="Comware V7。默认 20 AP。最大 AP：普通 AP 40，面板 AP 80。两套都保留，不写入最大 AP。用户 1024。沿用同系列 MSG 模板。"),
    "MSG360-10S": dict(tpl="T-WL-AP-STD", basis="室内吸顶/面板无线AP", series="MSG", ap=None, poe=False,
                       down="4个100/1000BASE-T LAN", up="1个100/1000BASE-T WAN；1个Console；1个USB；1个SD",
                       note="Comware V7。默认 10 AP。最大 AP：普通 AP 20，面板 AP 40。两套都保留，不写入最大 AP。用户 1024。沿用同系列 MSG 模板。"),
    "SPM-D26X": dict(tpl="T-SW-ACC-POE", basis="PoE+盒式接入交换机", series="SPM", ap=None, poe=True,
                     sheet="A_以太网交换机", cat="以太网交换机", fam="以太网交换机",
                     down="24个100/1000BASE-T（PoE+）", up="2个10G SFP；1个Console",
                     note="智能 PoE 管理器。操作系统非 Comware。最大 AP 写明不支持。支持 PoE+，本页没有整机供电瓦数。"),
    "SPM-X1-24": dict(tpl="T-SW-ACC-POE", basis="PoE+盒式接入交换机", series="SPM", ap=None, poe=True,
                      sheet="A_以太网交换机", cat="以太网交换机", fam="以太网交换机",
                      down="22个100/1000BASE-T LAN（PoE+）", up="2个100/1000BASE-T WAN；4个SFP Combo；1个Console；1个USB",
                      note="智能 PoE 管理器。Comware V7。最大 AP 写明不支持。支持 PoE+，本页没有整机供电瓦数。Combo 不另加端口。"),
    "SPM-X1-10": dict(tpl="T-SW-ACC-POE", basis="PoE+盒式接入交换机", series="SPM", ap=None, poe=True,
                      sheet="A_以太网交换机", cat="以太网交换机", fam="以太网交换机",
                      down="8个100/1000BASE-T LAN（PoE+）", up="2个100/1000BASE-T WAN；2个1000BASE-X SFP；1个Console；1个USB",
                      note="智能 PoE 管理器。Comware V7。最大 AP 写明不支持。支持 PoE+，本页没有整机供电瓦数。"),
}

CONTROLS = ["WX5500X", "WX3500H", "WX1800H", "WBC580", "MSG360-10-PWR"]


def price_of(ctx, device):
    res = ctx.compute_device(device)
    lic = next((x for x in res["bom_lines"] if x["pn"] == "NET-LIC-AP64"), None)
    packs = (lic["qty"], lic["full_qty"]) if lic else None
    return res["standard_price"], res["full_price"], packs


def frozen(device):
    return (
        device.template_id, device.rack_units, device.expansion_slots, device.poe_power_w,
        device.switching_cap_gbps, device.forwarding_mpps, device.original_price,
    )


def alloc_ids(db):
    used, max_seq = set(), 0
    for sid, seq in db.query(NetworkDevice.standard_id, NetworkDevice.seq_no).all():
        if seq:
            max_seq = max(max_seq, int(seq))
        tail = (sid or "").split("-")[-1]
        if tail.isdigit():
            used.add(int(tail))
    return max(used or {0}) + 1, max_seq + 1, used


def ensure_product(db, device):
    product = db.get(DeviceSpecProduct, device.spec_product_id) if device.spec_product_id else None
    if product is None:
        product = DeviceSpecProduct(
            batch=BATCH, source="原厂产品介绍", manufacturer=MFR, series=device.series,
            model=device.model, device_category="网络", collection_result="已提取", site="H3C官网",
            collect_date="2023-04-15", channel_type="原厂产品介绍",
            channel_note="无线AC产品介绍 6W101", pdf_filename=PDF_REL, field_count=0,
            remark="只写该型号自己的 AP 数和接口。",
        )
        db.add(product)
        db.flush()
        device.spec_product_id = product.id
    elif not product.pdf_filename:
        product.pdf_filename = PDF_REL
    return product


def add_fields(db, product, text):
    existing = {
        (f.section, f.field_name)
        for f in db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).all()
    }
    if (SECTION, "型号规格") in existing:
        return
    order = len(existing)
    for name, value in (("型号规格", text), ("手册存档", PDF_REL)):
        db.add(DeviceSpecField(
            product_id=product.id, section=SECTION, field_name=name, field_value=value, sort_order=order,
        ))
        order += 1
    db.flush()
    product.field_count = order


def touch_summary(device, text):
    summary = device.spec_summary or ""
    if "6W101" in summary:
        return
    device.spec_summary = (summary.rstrip() + " | 产品介绍6W101：" + text[:180]).strip(" |")


def map_status(device):
    if device.verify_status in KEEP:
        return
    if device.verify_status in (None, "", "模型初算") and not device.spec_match_method:
        device.verify_status = "原厂手册已映射"
        device.spec_match_method = "原厂手册/型号精确匹配"


def fill_ports(device, down, up):
    if device.downlink_ports or device.uplink_ports:
        return
    if down:
        device.downlink_ports = down
    if up:
        device.uplink_ports = up


def main():
    apply = "--apply" in sys.argv
    db = SessionLocal()
    try:
        controls = []
        for name in CONTROLS:
            controls.append(db.query(NetworkDevice).filter(
                NetworkDevice.manufacturer == MFR, NetworkDevice.model == name,
                NetworkDevice.is_archived == False,
            ).one())
        ctx = load_network_context(db)
        before_controls = {c.model: (frozen(c), c.max_ap_count, c.is_poe, c.poe_power_w, c.downlink_ports, c.uplink_ports, price_of(ctx, c)) for c in controls}
        updated = []
        names = list(NOTES) + [name for name in COLUMN if name not in NOTES]
        for name in names:
            device = db.query(NetworkDevice).filter(
                NetworkDevice.manufacturer == MFR, NetworkDevice.model == name,
                NetworkDevice.is_archived == False,
            ).one()
            before_ap = device.max_ap_count
            before_ports = (device.downlink_ports, device.uplink_ports)
            before_price = price_of(ctx, device)[:2]
            text = NOTES.get(name) or COLUMN[name]["note"]
            product = ensure_product(db, device)
            add_fields(db, product, text)
            touch_summary(device, text)
            spec = COLUMN.get(name, {})
            if "ap" in spec and device.max_ap_count is None:
                device.max_ap_count = spec["ap"]
            if spec.get("poe") and not device.is_poe:
                device.is_poe = True
            fill_ports(device, spec.get("down"), spec.get("up"))
            if spec:
                map_status(device)
            if device.max_ap_count != before_ap and "ap" not in spec:
                raise SystemExit(f"ap moved {name}")
            if (device.downlink_ports, device.uplink_ports) != before_ports and not spec.get("down"):
                raise SystemExit(f"ports moved {name}")
            updated.append((device, before_price, before_ap))
        number, seq_no, used = alloc_ids(db)
        created = []
        for name, spec in NEW.items():
            exists = db.query(NetworkDevice).filter(
                NetworkDevice.manufacturer == MFR, NetworkDevice.model == name,
                NetworkDevice.is_archived == False,
            ).one_or_none()
            if exists:
                raise SystemExit(f"already exists {name}")
            while number in used:
                number += 1
            device = NetworkDevice(
                seq_no=seq_no, standard_id=f"NET-{number:05d}",
                source_sheet=spec.get("sheet", "C_无线网络设备"), manufacturer=MFR,
                series=spec["series"], model=name,
                category_3=spec.get("cat", "无线网络设备"),
                network_family=spec.get("fam", "无线网络设备"),
                template_id=spec["tpl"], classify_basis=spec["basis"],
                is_poe=spec["poe"], max_ap_count=spec["ap"], form_factor="盒式",
                downlink_ports=spec.get("down"), uplink_ports=spec.get("up"),
                verify_status="原厂手册已映射", spec_match_method="原厂手册/型号精确匹配",
            )
            db.add(device)
            db.flush()
            used.add(number)
            number += 1
            seq_no += 1
            product = ensure_product(db, device)
            add_fields(db, product, spec["note"])
            touch_summary(device, spec["note"])
            created.append(device)
        db.flush()
        ctx2 = load_network_context(db)
        bad = []
        print("--- updated ---")
        price_changed = []
        for device, before_price, before_ap in updated:
            after = price_of(ctx2, device)
            spec = COLUMN.get(device.model, {})
            if device.poe_power_w is not None and device.model != "MSG360-10-PWR":
                if device.model in NOTES and device.poe_power_w:
                    pass
            if device.model == "MSG360-10-PWR" and device.poe_power_w != 196:
                bad.append((device.model, "watt", device.poe_power_w))
            if "ap" in spec and device.max_ap_count != spec["ap"]:
                bad.append((device.model, "ap", device.max_ap_count))
            if "ap" not in spec and device.max_ap_count != before_ap:
                bad.append((device.model, "ap-changed", before_ap, device.max_ap_count))
            if after[:2] != before_price:
                price_changed.append((device.model, before_price, after[:2], after[2], device.max_ap_count))
            print(device.standard_id, device.model, "ap", before_ap, "->", device.max_ap_count, "poe", device.is_poe, "price", before_price, "->", after[:2])
        print("--- created ---")
        for device in created:
            after = price_of(ctx2, device)
            spec = NEW[device.model]
            if device.max_ap_count != spec["ap"] or device.template_id != spec["tpl"] or device.is_poe != spec["poe"]:
                bad.append((device.model, "new", device.max_ap_count, device.template_id, device.is_poe))
            if device.poe_power_w is not None:
                bad.append((device.model, "watt"))
            price_changed.append((device.model, None, after[:2], after[2], device.max_ap_count))
            print("NEW", device.standard_id, device.model, device.template_id, "ap", device.max_ap_count, "poe", device.is_poe, after[:2], after[2])
        for control in controls:
            now = (frozen(control), control.max_ap_count, control.is_poe, control.poe_power_w, control.downlink_ports, control.uplink_ports, price_of(ctx2, control))
            if now != before_controls[control.model]:
                bad.append((control.model, "control"))
        if bad:
            print("unexpected", bad)
            raise SystemExit("spec mismatch")
        audit = {
            "pdf": PDF_REL,
            "updated": [d.model for d, _, _ in updated],
            "created": [d.standard_id + " " + d.model for d in created],
            "price_changed": [
                {"model": a, "before": b, "after": c, "licenses": d, "max_ap": e}
                for a, b, c, d, e in price_changed if b != c
            ],
            "not_created": ["AC插卡", "融合AC平台名", "License BOM", "系列行", "G340同表无名列"],
            "left_unchanged": CONTROLS,
        }
        out = ROOT / "docs/数据纠偏记录" / f"H3C_AC_intro_6W101_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
        if apply:
            PDF_DEST.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(PDF_SRC, PDF_DEST)
            out.write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
            db.commit()
            print("applied", out)
        else:
            db.rollback()
            print("preview rollback")
    finally:
        db.close()


if __name__ == "__main__":
    main()
