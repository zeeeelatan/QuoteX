"""按 H3C 官网一手产品页与硬件描述补录 S6820/S6850/S6860/S6861/S6880/S6890 未映射整机规格。

规则：
1. 仅写入该型号官网表格明确列出的规格，不跨型号抄写，不使用第三方镜像参数。
2. 43.6mm / 44mm / 88.1mm 毫米尺寸不擅自折算写入 rack_units (U)。
3. 交换容量为双值（如 8Tbps/128Tbps）且无图例时不写入单一浮点列 switching_cap_gbps，仅记录于规格字段。
4. 电源配置字段 power_spec 不写入触发词（双/冗余/redundant/dual/1+1），避免误改定价引擎结果；详细电源槽位与输入电压记于规格详情字段。
5. 官网表格点名但库中无的整机型号（S6850-56HF-G、S6850S-48Y8C-G、S6850-56HF-SAN、S6880-48Y8C）直接新建；系列汇总行保持不变。
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.database import SessionLocal  # noqa: E402
from app.device_spec_files import has_pdf  # noqa: E402
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct  # noqa: E402
from app.models.network_pricing import NetworkDevice  # noqa: E402
from app.network_pricing.engine import load_network_context  # noqa: E402

MFR = "新华三/H3C"
BATCH = "网络-H3C-S68xx深度调研补录_20261207"
COLLECT_DATE = "2026-12-07"
POWER = "发货不带电源"
TRIGGERS = ("双", "冗余", "redundant", "dual", "1+1")
EXPECTED_PRICE = (63500, 76300)

CONTROLS = (
    "S6820", "S6825", "S6850", "S6850-G", "S6860", "S6861", "S6880", "S6890", "S6812[S6813]",
)

# Source registry (all verified primary h3c.com pages archived as PDFs)
SOURCES = {
    "S6820": dict(
        section="官网硬件规格S6820",
        channel="原厂硬件描述",
        url="https://www.h3c.com/cn/d_201907/1213134_30005_0.htm",
        pdf="网络-新华三/H3C-S6820-官网硬件规格-1213134.pdf",
    ),
    "S6850": dict(
        section="官网产品规格S6850",
        channel="官网产品页",
        url="https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Data_Center_Switch/Access_Switch/S6800/S6850/",
        pdf="网络-新华三/H3C-S6850-官网产品规格.pdf",
    ),
    "S6850_HW": dict(
        section="官网硬件描述S6850",
        channel="原厂硬件描述",
        url="https://www.h3c.com/cn/d_202511/2694695_30005_0.htm",
        pdf="网络-新华三/H3C-S6850-官网硬件描述-2694695.pdf",
    ),
    "S6860": dict(
        section="官网产品规格S6860",
        channel="官网产品页",
        url="https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Data_Center_Switch/Access_Switch/S6800/S6860/",
        pdf="网络-新华三/H3C-S6860-官网产品规格.pdf",
    ),
    "S6861": dict(
        section="官网硬件规格S6861",
        channel="原厂硬件描述",
        url="https://www.h3c.com/en/d_202108/1453169_294551_0.htm",
        pdf="网络-新华三/H3C-S6861-官网硬件规格-1453169.pdf",
    ),
    "S6880": dict(
        section="官网产品规格S6880",
        channel="官网产品页",
        url="https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Data_Center_Switch/Access_Switch/S6800/S6880/",
        pdf="网络-新华三/H3C-S6880-官网产品规格.pdf",
    ),
    "S6890": dict(
        section="官网产品规格S6890",
        channel="官网产品页",
        url="https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Data_Center_Switch/Access_Switch/S6800/S6890/",
        pdf="网络-新华三/H3C-S6890-官网产品规格.pdf",
    ),
}

# Each job: exact primary-source verified fields per model column
JOBS = [
    # --- S6820 (3 existing unmapped) ---
    dict(
        model="S6820-32H", src="S6820", slots=None,
        down="32个QSFP28口；2个SFP+口", up=None, fwd=None, cap_text=None,
        dim="43.6×440×540mm（高×宽×深，未标U）", weight="≤15kg",
        pwr_detail="2个电源模块插槽，支持LSVM1AC650(100V～240V AC 50/60Hz, 650W)与LSVM1DC650(-40V～-60V DC, 650W)",
        fan_detail="6个风扇模块插槽（支持LSWM1FANSA/LSWM1FANSAB）",
        note="外形43.6×440×540mm，重量≤15kg。固定32个QSFP28口、2个SFP+口；无扩展卡槽。Console口2个（Mini USB+串行），管理口2个（千兆电+SFP），USB口1个。静态功耗270W～286W，满负荷功耗572W～590W。工作温度0℃～45℃。",
    ),
    dict(
        model="S6820-56HF", src="S6820", slots=None,
        down="48个SFP28口；2个SFP口", up="8个QSFP28口", fwd=None, cap_text=None,
        dim="43.6×440×460mm（高×宽×深，未标U）", weight="≤15kg",
        pwr_detail="2个电源模块插槽，支持LSVM1AC650(100V～240V AC 50/60Hz, 650W)与LSVM1DC650(-40V～-60V DC, 650W)",
        fan_detail="5个风扇模块插槽（支持LSWM1FANSA/LSWM1FANSAB）",
        note="外形43.6×440×460mm，重量≤15kg。固定48个SFP28口、8个QSFP28口、2个SFP口；无扩展卡槽。Console口2个（Mini USB+串行），管理口2个（千兆电+SFP），USB口1个。静态功耗180W～200W，满负荷功耗400W～413W。工作温度0℃～45℃。",
    ),
    dict(
        model="S6820-4C", src="S6820", slots=4,
        down="2个SFP口（业务经4个扩展卡插槽）", up=None, fwd=None, cap_text=None,
        dim="88.1×440×660mm（高×宽×深，未标U）", weight="≤27kg",
        pwr_detail="4个电源模块插槽，支持LSVM1AC650(100V～240V AC 50/60Hz, 650W)与LSVM1DC650(-40V～-60V DC, 650W)",
        fan_detail="2个风扇模块插槽（支持LSWM1BFANSC/LSWM1BFANSCB）",
        note="外形88.1×440×660mm，重量≤27kg。4个扩展卡插槽，固定2个SFP口。Console口2个（Mini USB+串行），管理口2个（千兆电+SFP），USB口1个。静态功耗180W～213W，满负荷功耗610W～635W。工作温度0℃～45℃。",
    ),
    # --- S6850 (1 existing unmapped + 3 new per Rule 4) ---
    dict(
        model="S6850-56HF", src="S6850", slots=None,
        down="48个10/25GE SFP28端口；2个SFP口", up="8个40/100GE QSFP28端口", fwd=2400, cap_text="8Tbps/128Tbps",
        dim="43.6×440×460mm（高×宽×深，硬件描述2694695；未标U）", weight="≤15kg",
        pwr_detail="2个模块化电源槽位，支持热插拔；AC 90V～264V、DC -40V～-72V（支持LSVM1AC650/LSVM1DC650）",
        fan_detail="5块可热插拔风扇模块，前后或后前通风",
        note="外形43.6×440×460mm，满配重量≤15kg。48个10/25GE SFP28口、8个40/100GE QSFP28口、2个SFP口，无插卡槽。交换容量8Tbps/128Tbps，包转发率2400Mpps。静态功耗154W～179W，典型功耗198W～224W，最大功耗400W～413W。",
    ),
    dict(
        model="S6850-56HF-G", src="S6850", slots=None,
        down="48个10/25GE SFP28端口", up="8个40/100GE QSFP28端口", fwd=2400, cap_text="8Tbps/128Tbps",
        dim="440×400×44mm（宽×深×高，未标U）", weight="≤7.6kg",
        pwr_detail="双模块化电源槽位，支持热插拔；AC 90V～290V、DC -36V～-72V",
        fan_detail="5块可热插拔风扇模块，前后或后前通风",
        note="外形440×400×44mm，满配重量≤7.6kg。48个10/25GE SFP28口、8个40/100GE QSFP28口，无插卡槽。交换容量8Tbps/128Tbps，包转发率2400Mpps。静态功耗88W～94W，典型功耗206W～208W。工作温度0℃～45℃。",
    ),
    dict(
        model="S6850S-48Y8C-G", src="S6850", slots=None,
        down="48个10/25GE SFP28端口；4个2.5G SFP口", up="8个40/100GE QSFP28端口", fwd=2400, cap_text="8Tbps/128Tbps",
        dim="440×400×44mm（宽×深×高，未标U）", weight="≤7.1kg",
        pwr_detail="双模块化电源槽位，支持热插拔；AC 90V～290V、DC -36V～-72V",
        fan_detail="4块可热插拔风扇模块，前后或后前通风",
        note="外形440×400×44mm，满配重量≤7.1kg。48个10/25GE SFP28口、4个2.5G SFP口、8个40/100GE QSFP28口，无插卡槽。交换容量8Tbps/128Tbps，包转发率2400Mpps。静态功耗71W～85W，典型功耗90W～100W。工作温度-5℃～45℃。",
    ),
    dict(
        model="S6850-56HF-SAN", src="S6850_HW", slots=None,
        down="48个SFP28口；2个SFP口", up="8个QSFP28口", fwd=None, cap_text=None,
        dim="43.6×440×460mm（高×宽×深，未标U）", weight="≤15kg",
        pwr_detail="2个电源模块插槽，支持LSVM1AC650/LSVM1DC650（交流、直流、高压直流输入）",
        fan_detail="5个风扇模块插槽（支持LSWM1FANSA/LSWM1FANSAB）",
        note="硬件描述2694695独立整机型号（产品代码LS-6850-56HF-SAN，8核2.2GHz，8GB DRAM）。外形43.6×440×460mm，满配重量≤15kg。48个SFP28口、8个QSFP28口、2个SFP口，无扩展卡槽。典型功耗198W～224W，最大功耗400W～413W。",
    ),
    # --- S6860 (3 existing unmapped) ---
    dict(
        model="S6860-30HF", src="S6860", slots=None,
        down="24个SFP+口", up="最大6个QSFP+口；最大2个QSFP28口", fwd=1600, cap_text="4Tbps/80Tbps",
        dim="440×400×44mm（宽×深×高，未标U）", weight="≤10kg",
        pwr_detail="2个模块化电源槽位；AC 90V～290V、DC -36V～-72V（支持PSR250/PSR450系列）",
        fan_detail="4个可热插拔风扇模块，前后或后前通风",
        note="外形440×400×44mm，满配重量≤10kg。24个SFP+口，上行最大6个QSFP+口、最大2个QSFP28口，无插卡槽。交换容量4Tbps/80Tbps，包转发率1600Mpps。工作温度0℃～45℃。",
    ),
    dict(
        model="S6860-54HF", src="S6860", slots=None,
        down="48个SFP+口", up="最大6个QSFP+口；最大2个QSFP28口", fwd=1600, cap_text="4Tbps/80Tbps",
        dim="440×400×44mm（宽×深×高，未标U）", weight="≤10kg",
        pwr_detail="2个模块化电源槽位；AC 90V～290V、DC -36V～-72V（支持PSR250/PSR450系列）",
        fan_detail="4个可热插拔风扇模块，前后或后前通风",
        note="外形440×400×44mm，满配重量≤10kg。48个SFP+口，上行最大6个QSFP+口、最大2个QSFP28口，无插卡槽。交换容量4Tbps/80Tbps，包转发率1600Mpps。工作温度0℃～45℃。",
    ),
    dict(
        model="S6860-54HT", src="S6860", slots=None,
        down="48个10G Base-T接口", up="最大6个QSFP+口；最大2个QSFP28口", fwd=1600, cap_text="4Tbps/80Tbps",
        dim="440×460×44mm（宽×深×高，未标U）", weight="≤10kg",
        pwr_detail="2个模块化电源槽位；AC 90V～290V、DC -36V～-72V（支持PSR450系列）",
        fan_detail="5个可热插拔风扇模块，前后或后前通风",
        note="外形440×460×44mm，满配重量≤10kg。48个10G Base-T电口，上行最大6个QSFP+口、最大2个QSFP28口，无插卡槽。交换容量4Tbps/80Tbps，包转发率1600Mpps。工作温度0℃～45℃。",
    ),
    # --- S6861 (3 existing unmapped) ---
    dict(
        model="S6861-30QF", src="S6861", slots=None,
        down="24个SFP+口", up="6个QSFP+口", fwd=None, cap_text=None,
        dim="44×440×400mm（高×宽×深，未标U）", weight="≤10kg",
        pwr_detail="2个电源模块插槽，支持PSR250-12A/12A1及PSR450-12A/12A1/12AHD/12D（AC 100-240V、HVDC 240-380V、DC -48V～-60V）",
        fan_detail="4个风扇模块插槽（支持LSPM1FANSA/LSPM1FANSB）",
        note="BOM编码0235A3GJ，产品代码LS-6861-30QF。外形44×440×400mm，重量≤10kg。24个SFP+口、6个QSFP+口；无扩展卡槽。Console口2个（Mini USB+串行），管理口2个（千兆电+SFP），USB口1个。最小功耗65W～76W，最大功耗130W～140W。",
    ),
    dict(
        model="S6861-54QF", src="S6861", slots=None,
        down="48个SFP+口", up="6个QSFP+口", fwd=None, cap_text=None,
        dim="44×440×400mm（高×宽×深，未标U）", weight="≤10kg",
        pwr_detail="2个电源模块插槽，支持PSR250-12A/12A1及PSR450-12A/12A1/12AHD/12D（AC 100-240V、HVDC 240-380V、DC -48V～-60V）",
        fan_detail="4个风扇模块插槽（支持LSPM1FANSA/LSPM1FANSB）",
        note="BOM编码0235A3GL，产品代码LS-6861-54QF。外形44×440×400mm，重量≤10kg。48个SFP+口、6个QSFP+口；无扩展卡槽。Console口2个（Mini USB+串行），管理口2个（千兆电+SFP），USB口1个。最小功耗65W～76W，最大功耗166W～178W。",
    ),
    dict(
        model="S6861-54QT", src="S6861", slots=None,
        down="48个1/10GBASE-T电口", up="6个QSFP+口", fwd=None, cap_text=None,
        dim="44×440×460mm（高×宽×深，未标U）", weight="≤10kg",
        pwr_detail="2个电源模块插槽，支持PSR450-12A/12A1/12AHD/12D（AC 100-240V、HVDC 240-380V、DC -48V～-60V）",
        fan_detail="5个风扇模块插槽（支持LSPM1FANSA/LSPM1FANSB）",
        note="BOM编码0235A3GK，产品代码LS-6861-54QT。外形44×440×460mm，重量≤10kg。48个1/10GBASE-T电口、6个QSFP+口；无扩展卡槽。Console口2个（Mini USB+串行），管理口2个（千兆电+SFP），USB口1个。最小功耗95W～108W，最大功耗254W～264W。",
    ),
    # --- S6880 (1 existing unmapped + 1 new per Rule 4) ---
    dict(
        model="S6880-48X8C", src="S6880", slots=None,
        down="48个1/10GE SFP+端口", up="8个40/100GE QSFP28端口", fwd=2800, cap_text="8Tbps/76.8Tbps",
        dim="440×400×43.6mm（宽×深×高，未标U）", weight="≤8.5kg",
        pwr_detail="2个模块化电源槽位；AC 90V～264V、DC -36V～-72V",
        fan_detail="4块可热插拔风扇模块，前后或后前通风",
        note="外形440×400×43.6mm，满配重量≤8.5kg。48个1/10GE SFP+口、8个40/100GE QSFP28口，无扩展卡槽。Console口1个，1个千兆RJ45管理口，1个USB口。交换容量8Tbps/76.8Tbps，包转发率2800Mpps。工作温度0℃～45℃。",
    ),
    dict(
        model="S6880-48Y8C", src="S6880", slots=None,
        down="48个10/25GE SFP28端口", up="8个40/100GE QSFP28端口", fwd=2800, cap_text="8Tbps/76.8Tbps",
        dim="440×400×43.6mm（宽×深×高，未标U）", weight="≤8.5kg",
        pwr_detail="2个模块化电源槽位；AC 90V～264V、DC -36V～-72V",
        fan_detail="4块可热插拔风扇模块，前后或后前通风",
        note="外形440×400×43.6mm，满配重量≤8.5kg。48个10/25GE SFP28口、8个40/100GE QSFP28口，无扩展卡槽。Console口1个，1个千兆RJ45管理口，1个USB口。交换容量8Tbps/76.8Tbps，包转发率2800Mpps。工作温度0℃～45℃。",
    ),
    # --- S6890 (2 existing unmapped) ---
    dict(
        model="S6890-30HF", src="S6890", slots=None,
        down="24个SFP+口", up="6个QSFP28口", fwd=2000, cap_text="4.8Tbps/96Tbps",
        dim="440×460×43.6mm（宽×深×高，未标U）", weight="≤10kg",
        pwr_detail="2个模块化电源槽位；AC 90V～264V、DC -36V～-72V",
        fan_detail="4块可热插拔风扇模块，前后或后前通风",
        note="外形440×460×43.6mm，满配重量≤10kg。24个SFP+口、6个QSFP28口，无插卡槽。Console口1个，Mini USB口1个，带外管理口2个。交换容量4.8Tbps/96Tbps，包转发率2000Mpps。工作温度0℃～45℃。",
    ),
    dict(
        model="S6890-54HF", src="S6890", slots=None,
        down="48个SFP+口", up="6个QSFP28口", fwd=2000, cap_text="4.8Tbps/96Tbps",
        dim="440×460×43.6mm（宽×深×高，未标U）", weight="≤13kg",
        pwr_detail="2个模块化电源槽位；AC 90V～264V、DC -36V～-72V",
        fan_detail="5块可热插拔风扇模块，前后或后前通风",
        note="外形440×460×43.6mm，满配重量≤13kg。48个SFP+口、6个QSFP28口，无插卡槽。Console口1个，Mini USB口1个，带外管理口2个。交换容量4.8Tbps/96Tbps，包转发率2000Mpps。工作温度0℃～45℃。",
    ),
]


def alloc_ids(db):
    used, max_seq = set(), 0
    for sid, seq in db.query(NetworkDevice.standard_id, NetworkDevice.seq_no).all():
        if seq:
            max_seq = max(max_seq, int(seq))
        tail = (sid or "").split("-")[-1]
        if tail.isdigit():
            used.add(int(tail))
    return max(used or {0}) + 1, max_seq + 1, used


def price_of(ctx, device):
    res = ctx.compute_device(device)
    return res["standard_price"], res["full_price"]


def main():
    apply = "--apply" in sys.argv
    if any(word in POWER.lower() for word in TRIGGERS):
        raise SystemExit("power trigger found")
    for key, s in SOURCES.items():
        if not has_pdf(s["pdf"]):
            raise SystemExit(f"missing archived PDF for {key}: {s['pdf']}")

    db = SessionLocal()
    try:
        controls = [
            db.query(NetworkDevice).filter(
                NetworkDevice.manufacturer == MFR,
                NetworkDevice.model == name,
                NetworkDevice.is_archived == False,
            ).one()
            for name in CONTROLS
        ]
        ctx = load_network_context(db)
        before_controls = {
            c.id: (c.template_id, c.expansion_slots, c.verify_status, c.power_spec, c.spec_product_id, price_of(ctx, c))
            for c in controls
        }
        ref = db.query(NetworkDevice).filter(
            NetworkDevice.manufacturer == MFR,
            NetworkDevice.model == "S6850-56HF",
            NetworkDevice.is_archived == False,
        ).one()

        number, seq_no, used = alloc_ids(db)
        updated, created = [], []

        for job in JOBS:
            src = SOURCES[job["src"]]
            model = job["model"]
            device = db.query(NetworkDevice).filter(
                NetworkDevice.manufacturer == MFR,
                NetworkDevice.model == model,
                NetworkDevice.is_archived == False,
            ).one_or_none()
            is_new = device is None
            if is_new:
                while number in used:
                    number += 1
                device = NetworkDevice(
                    seq_no=seq_no,
                    standard_id=f"NET-{number:05d}",
                    source_sheet=ref.source_sheet,
                    manufacturer=MFR,
                    series="S6800",
                    model=model,
                    category_3=ref.category_3,
                    network_family=ref.network_family,
                    template_id="T-SW-DC-TOR",
                    classify_basis=ref.classify_basis,
                    is_poe=False,
                )
                db.add(device)
                db.flush()
                used.add(number)
                number += 1
                seq_no += 1
            else:
                if device.spec_product_id is not None:
                    raise SystemExit(f"{model} already mapped to spec_product_id={device.spec_product_id}")
                if device.template_id != "T-SW-DC-TOR":
                    raise SystemExit(f"{model} unexpected template_id={device.template_id}")

            product = DeviceSpecProduct(
                batch=BATCH,
                source=src["channel"],
                product_code=device.standard_id,
                manufacturer=MFR,
                series="S6800",
                model=model,
                device_category="网络设备",
                collection_result="已提取",
                site="h3c.com",
                page_url=src["url"],
                collect_date=COLLECT_DATE,
                channel_type="官网",
                channel_note=f"{src['channel']}，严格按该型号独立列提取。",
                pdf_filename=src["pdf"],
                field_count=0,
                remark="毫米高度未标U不折算；双值交换容量不取单一数值；主机发货不带电源。",
            )
            db.add(product)
            db.flush()
            device.spec_product_id = product.id

            spec_rows = [
                ("形态/机架高度(U)", f"盒式，{job['dim']}"),
                ("重量", job["weight"]),
                ("槽位数", "无扩展卡槽" if job["slots"] is None else f"{job['slots']}个扩展卡插槽"),
                ("下行/业务接口", job["down"]),
            ]
            if job["up"]:
                spec_rows.append(("上行接口", job["up"]))
            spec_rows.append(("PoE供电", "官方规格未列PoE（数据中心交换机）"))
            if job["cap_text"]:
                spec_rows.append(("交换容量/吞吐量", job["cap_text"]))
            if job["fwd"] is not None:
                spec_rows.append(("包转发率/L7性能", f"{job['fwd']}Mpps"))
            spec_rows.extend([
                ("电源配置", job["pwr_detail"]),
                ("风扇配置", job["fan_detail"]),
                ("型号规格", job["note"]),
                ("来源分级", "A"),
                ("证据存档文件", src["pdf"]),
                ("页面地址", src["url"]),
            ])

            for order, (fname, fval) in enumerate(spec_rows):
                db.add(DeviceSpecField(
                    product_id=product.id,
                    section=src["section"],
                    field_name=fname,
                    field_value=fval,
                    sort_order=order,
                ))
            product.field_count = len(spec_rows)

            device.form_factor = "盒式"
            device.expansion_slots = job["slots"]
            device.downlink_ports = job["down"]
            device.uplink_ports = job["up"]
            device.is_poe = False
            device.forwarding_mpps = float(job["fwd"]) if job["fwd"] is not None else None
            device.power_spec = POWER
            device.source_level = "A"
            device.source_url = src["url"]
            device.evidence_file = src["pdf"]
            device.spec_match_method = f"{src['channel']}/型号精确匹配"
            device.verify_status = "官网已核实"
            slot_txt = "无扩展槽" if job["slots"] is None else f"扩展槽{job['slots']}"
            fwd_txt = f"，包转发{job['fwd']}Mpps" if job["fwd"] is not None else ""
            device.spec_summary = f"{src['section']}：{slot_txt}{fwd_txt}"

            if is_new:
                created.append(device)
            else:
                updated.append(device)

        db.flush()
        ctx2 = load_network_context(db)
        bad = []

        print("--- UPDATED ---")
        for d in updated:
            p = price_of(ctx2, d)
            if p != EXPECTED_PRICE:
                bad.append((d.model, "price", p))
            if d.rack_units is not None or d.switching_cap_gbps is not None:
                bad.append((d.model, "ru-or-cap"))
            print(f"UPD {d.standard_id} {d.model:18s} price={p} slots={d.expansion_slots} fwd={d.forwarding_mpps} down={d.downlink_ports} | up={d.uplink_ports}")

        print("--- CREATED ---")
        for d in created:
            p = price_of(ctx2, d)
            if p != EXPECTED_PRICE:
                bad.append((d.model, "new-price", p))
            if d.rack_units is not None or d.switching_cap_gbps is not None:
                bad.append((d.model, "new-ru-or-cap"))
            print(f"NEW {d.standard_id} {d.model:18s} price={p} slots={d.expansion_slots} fwd={d.forwarding_mpps} down={d.downlink_ports} | up={d.uplink_ports}")

        print("--- CONTROLS ---")
        for c in controls:
            now = (c.template_id, c.expansion_slots, c.verify_status, c.power_spec, c.spec_product_id, price_of(ctx2, c))
            if now != before_controls[c.id]:
                bad.append((c.model, "control-changed"))
            print(f"CTL {c.standard_id} {c.model:18s} verify={c.verify_status} price={now[-1]}")

        if bad:
            print("UNEXPECTED:", bad)
            raise SystemExit("validation failed")

        audit = {
            "batch": BATCH,
            "updated": [f"{d.standard_id} {d.model}" for d in updated],
            "created": [f"{d.standard_id} {d.model}" for d in created],
            "sources": {k: {"url": v["url"], "pdf": v["pdf"]} for k, v in SOURCES.items()},
            "left_unchanged": list(CONTROLS),
        }
        out = ROOT / "docs/数据纠偏记录" / f"H3C_S68xx_deep_research_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        if apply:
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
            db.commit()
            print(f"\nAPPLIED successfully! updated={len(updated)}, created={len(created)}, audit={out}")
        else:
            db.rollback()
            print(f"\nPREVIEW ROLLBACK OK! updated={len(updated)}, created={len(created)}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
