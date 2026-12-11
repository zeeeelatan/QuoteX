"""按安装指导 6W109《硬件描述》补录库内同名机型。

只使用系统特性表里按型号印出的尺寸、端口、PoE 和功耗。
高度只有毫米、未写 U 的不改机架高度。交流和直流两套 PoE 功率同时存在时不选一个写入功率。
出厂只预装一个电源模块的双槽机型，不把「双」写入电源配置。
"""
from __future__ import annotations

import json
import re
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

PDF_SRC = ROOT / "pilot/H3C S5560S-SI&S5500V3-SI&S5130S-SI[LI]&S5120V2-SI[LI]&S5110V2-SI&S5000V3-EI&S5000V5-EI&S3100V3-SI安装指导-6W109-硬件描述.pdf"
PDF_REL = "网络-新华三/H3C-安装指导-6W109-硬件描述.pdf"
PDF_DEST = ROOT / "data/device_specs/pdfs" / PDF_REL
MFR = "新华三/H3C"
SECTION = "安装指导6W109"
PLACEHOLDER = "官方规格未列电源冗余方式"
VOLTAGE = "100V～240V AC，50/60Hz"
BATCH = "新华三安装指导补录_20261204"

COMMON = [
    ("资料", "安装指导 6W109 硬件描述。额定输入 100V～240V AC，50/60Hz。工作温度 -5ºC～45ºC，湿度 5%～95%（非凝露）。"),
    ("机架高度", "特性表只给出毫米。43.6mm 或 44mm 未标成 U，不改已有机架高度。"),
]


def spec(poe, poe_w, down, up, size, ports, poe_text, consume, cool, power):
    return {
        "poe": poe,
        "poe_w": poe_w,
        "down": down,
        "up": up,
        "fields": [
            ("外形尺寸", size),
            ("端口", ports),
            ("PoE", poe_text),
            ("功耗", consume),
            ("散热", cool),
            ("电源", power),
        ],
    }


AC = "额定 100V～240V AC，50/60Hz；最大 90V～264V AC，47～63Hz。固定交流口，未写标配双电源。"
AC290 = "可插拔电源。PSR75-12A 额定 100V～240V AC，50/60Hz，最大 90V～290V AC，47～63Hz，另有 240V DC / 180V～320V DC。出厂插槽 1 预装 PSR75-12A，插槽 2 为假面板。功耗分单模块和双模块两种，不把双电源写入标配。"
FAN_L = "固定风扇，左侧进风，右侧及电源侧出风。"
NAT = "无风扇自然散热。"

MODELS = {
    "S5560S-28P-SI": spec(False, None, "24个10/100/1000BASE-T", "4个SFP", "440×160×43.6mm，重量≤2.5kg。", "24 个千兆电口，4 个 SFP。1 个串行 Console。", "非 PoE 机型。", "静态 9W，满负荷 23W。", NAT, AC),
    "S5560S-52P-SI": spec(False, None, "48个10/100/1000BASE-T", "4个SFP", "440×230×43.6mm，重量≤3.5kg。", "48 个千兆电口，4 个 SFP。1 个串行 Console。", "非 PoE 机型。", "静态 18W，满负荷 41W。", FAN_L, AC),
    "S5560S-28S-SI": spec(False, None, "24个10/100/1000BASE-T", "4个SFP+", "440×160×43.6mm，重量≤2.5kg。", "24 个千兆电口，4 个 SFP+。串行 Console 与 Micro USB Console 不能同时使用，同时连接时仅 Micro USB 生效。", "非 PoE 机型。", "静态 10W，满负荷 24W。", "固定风扇，左侧、右侧及端口侧进风，电源侧出风。", AC),
    "S5560S-52S-SI": spec(False, None, "48个10/100/1000BASE-T", "4个SFP+", "440×230×43.6mm，重量≤3.5kg。", "48 个千兆电口，4 个 SFP+。串行 Console 与 Micro USB Console 互斥。", "非 PoE 机型。", "静态 19W，满负荷 44W。", "固定风扇，左侧进风，右侧及电源侧出风。", AC),
    "S5560S-28F-SI": spec(False, None, None, None, "440×360×43.6mm，重量≤6kg。", "8 个千兆电口与对应 SFP 组成 Combo；24 个 SFP，其中最后 8 个与电口组成 Combo；4 个 SFP+。1 个管理以太网口。不把 Combo 再加成额外端口。", "非 PoE 机型。", "单 PSR75-12A：静态 15W，满负荷 45W。双 PSR75-12A：静态 17W，满负荷 48W。", "固定风扇，左侧及端口侧进风，右侧出风。", AC290),
    "S5560S-28DP-SI": spec(False, None, None, None, "重量≤8kg。尺寸数字与 S5560S-28F-SI 印在同一格左侧，为 440×360×43.6mm。", "24 个千兆电口，最后 8 个与 SFP 组成 Combo；12 个 SFP，前 8 个与电口组成 Combo。1 个 USB。无 SFP+。", "非 PoE 机型。", "单 PSR75-12A：静态 12W，满负荷 29W。双 PSR75-12A：静态 13W，满负荷 32W。", "固定风扇，左侧及端口侧进风，右侧出风。", AC290),
    "S5500V3-24P-SI": spec(False, None, "24个10/100/1000BASE-T", "2个SFP，2个SFP+", "440×160×43.6mm，重量≤2.5kg。", "24 个千兆电口，2 个 SFP，2 个 SFP+。串行 Console 与 Micro USB Console 互斥。", "非 PoE 机型。", "静态 10W，满负荷 24W。", "固定风扇，左侧、右侧及端口侧进风，电源侧出风。", AC),
    "S5500V3-48P-SI": spec(False, None, "48个10/100/1000BASE-T", None, "440×230×43.6mm，重量≤3.5kg。", "48 个千兆电口。表 1-4 该列没有印出 SFP/SFP+ 个数；前面板示意图标有这两种口。不补个数。", "非 PoE 机型。", "静态 19W，满负荷 44W。", FAN_L, AC),
    "S5130S-28S-SI": spec(False, None, "24个10/100/1000BASE-T", "4个SFP+", "440×160×43.6mm，重量≤2.5kg。与同列 LI 款相同。", "24 个千兆电口，4 个 SFP+。串行 Console 与 Micro USB Console 互斥。", "非 PoE 机型。", "静态 10W，满负荷 24W。", "固定风扇，左侧、右侧及端口侧进风，电源侧出风。", AC),
    "S5130S-28S-LI": spec(False, None, "24个10/100/1000BASE-T", "4个SFP+", "440×160×43.6mm，重量≤2.5kg。与同列 SI 款相同。", "24 个千兆电口，4 个 SFP+。", "非 PoE 机型。", "静态 10W，满负荷 24W。", "固定风扇，左侧、右侧及端口侧进风，电源侧出风。", AC),
    "S5130S-28S-LI-MM": spec(False, None, "24个10/100/1000BASE-T", "4个SFP+，其中28口内置光模块", "440×160×43.6mm，重量≤2.5kg。", "24 个千兆电口，4 个 SFP+。编号 28 口内置光模块。", "非 PoE 机型。", "静态 10W，满负荷 24W。与 S5130S-28S-LI 同列。", "固定风扇，左侧、右侧及端口侧进风，电源侧出风。", AC),
    "S5130S-52S-SI": spec(False, None, "48个10/100/1000BASE-T", "4个SFP+", "440×230×43.6mm，重量≤3.5kg。", "48 个千兆电口。SFP+ 行的「4个」从 28S 列写起并覆盖非 28F 机型；内置光模块说明只点名 28 口的 MM/SM 款。", "非 PoE 机型。", "静态 19W，满负荷 44W。", FAN_L, AC),
    "S5130S-52S-LI": spec(False, None, "48个10/100/1000BASE-T", "4个SFP+", "440×230×43.6mm，重量≤3.5kg。与 S5130S-52S-SI 同列。", "48 个千兆电口，SFP+ 为 4 个。", "非 PoE 机型。", "静态 19W，满负荷 44W。", FAN_L, AC),
    "S5130S-28F-SI": spec(False, None, None, None, "440×360×43.6mm，重量≤6kg。", "8 个千兆电口与 SFP 组成 Combo；24 个 SFP，最后 8 个与电口组成 Combo。1 个管理以太网口。后面板 2 个电源槽。", "非 PoE 机型。", "单 PSR75-12A：静态 15W，满负荷 45W。双 PSR75-12A：静态 17W，满负荷 48W。", "固定风扇，左侧及端口侧进风，右侧出风。", "后面板 2 个可插拔电源槽，模块为 PSR75-12A。额定 100V～240V AC，最大 90V～290V AC，另有直流范围。不把双槽写成标配双电源。"),
    "S5120V2-10P-SI": spec(False, None, "8个10/100/1000BASE-T", "2个SFP", "266×161×43.6mm，重量≤1.5kg。与 S5120V2-10P-LI 同列。", "8 个千兆电口，2 个 SFP。1 个串行 Console。", "非 PoE 机型。", "静态 7W，满负荷 12W。", NAT, AC),
    "S5120V2-10P-LI": spec(False, None, "8个10/100/1000BASE-T", "2个SFP", "266×161×43.6mm，重量≤1.5kg。", "8 个千兆电口，2 个 SFP。", "非 PoE 机型。表 1-9，不是 PWR 款。", "静态 7W，满负荷 12W。", NAT, AC),
    "S5120V2-20P-LI": spec(False, None, "16个10/100/1000BASE-T", "4个SFP", "330×230×43.6mm，重量≤2kg。", "16 个千兆电口，4 个 SFP。", "非 PoE 机型。", "静态 9W，满负荷 19W。", NAT, AC),
    "S5120V2-28P-SI": spec(False, None, "24个10/100/1000BASE-T", "4个SFP", "440×160×43.6mm，重量≤2.5kg。与 S5120V2-28P-LI 同列。", "24 个千兆电口，4 个 SFP。", "非 PoE 机型。", "静态 9W，满负荷 23W。", NAT, AC),
    "S5120V2-28P-LI": spec(False, None, "24个10/100/1000BASE-T", "4个SFP", "440×160×43.6mm，重量≤2.5kg。", "24 个千兆电口，4 个 SFP。", "非 PoE 机型。", "静态 9W，满负荷 23W。", NAT, AC),
    "S5120V2-52P-SI": spec(False, None, "48个10/100/1000BASE-T", "4个SFP", "440×230×43.6mm，重量≤3.5kg。与 S5120V2-52P-LI 同列。", "48 个千兆电口，4 个 SFP。", "非 PoE 机型。", "静态 18W，满负荷 41W。", FAN_L, AC),
    "S5120V2-52P-LI": spec(False, None, "48个10/100/1000BASE-T", "4个SFP", "440×230×43.6mm，重量≤3.5kg。", "48 个千兆电口，4 个 SFP。", "非 PoE 机型。", "静态 18W，满负荷 41W。", FAN_L, AC),
    "S5120V2-10P-PWR-LI": spec(True, 125, None, None, "330×230×43.6mm，重量≤3kg。", "8 个千兆电口，2 个 SFP。", "PoE+。单端口最大 30W。PoE 总功率 125W。", "静态 13W。满负荷 153W，含 PoE。", NAT, AC),
    "S5120V2-28P-PWR-LI": spec(True, 170, None, None, "440×260×43.6mm，重量≤4kg。", "24 个千兆电口，4 个 SFP。", "PoE+。单端口最大 30W。PoE 总功率 170W。直流供电说明只覆盖 HPWR 和 52P-PWR，不含本型号。", "静态 19W。满负荷 230W，含 PoE。", "固定风扇，左侧及端口侧进风，右侧出风。", AC),
    "S5120V2-52P-PWR-LI": spec(True, None, None, None, "440×400×43.6mm，重量≤6kg。", "48 个千兆电口，4 个 SFP。", "PoE+。单端口最大 30W。交流 PoE 总功率 370W，直流 RPS 为 740W。两套都保留，不选一个写入功率。", "静态：交流 36W，直流 26W。满负荷：交流 467W，直流 807W，均含 PoE。", FAN_L, AC + "另支持直流，须使用 RPS1600-A。交流+直流是两种输入，不写入标配双电源。"),
    "S5120V2-28P-HPWR-LI": spec(True, None, None, None, "440×260×43.6mm，重量≤4.5kg。", "28 个千兆电口，最后 4 个与 SFP 组成 Combo；4 个 SFP 与对应电口组成 Combo。", "PoE+。单端口最大 30W。Combo 电口不支持 PoE。交流 PoE 总功率 370W，直流 RPS 为 740W。", "静态：交流 23W，直流 16W。满负荷：交流 446W，直流 790W，均含 PoE。", "固定风扇，左侧及端口侧进风，右侧出风。", AC + "另支持直流，须使用 RPS1600-A。"),
    "S5110V2-52P-SI": spec(False, None, "48个10/100/1000BASE-T", "4个SFP", "440×230×43.6mm，重量≤3.5kg。", "48 个千兆电口，4 个 SFP。1 个串行 Console。", "非 PoE 机型。", "静态 18W，满负荷 41W。", FAN_L, AC),
    "S5016PV3-EI": spec(False, None, "16个10/100/1000BASE-T", "4个SFP", "330×230×43.6mm，重量≤2kg。", "16 个千兆电口，4 个 SFP。", "非 PoE 机型。", "静态 9W，满负荷 19W。", NAT, AC),
    "S5024PV3-EI": spec(False, None, "24个10/100/1000BASE-T", "4个SFP", "440×160×43.6mm，重量≤2.5kg。", "24 个千兆电口，4 个 SFP。", "非 PoE 机型。", "静态 9W，满负荷 23W。", NAT, AC),
    "S5048PV3-EI": spec(False, None, "48个10/100/1000BASE-T", "4个SFP", "440×230×43.6mm，重量≤3.5kg。", "48 个千兆电口，4 个 SFP。", "非 PoE 机型。", "静态 18W，满负荷 41W。", "固定风扇，左侧进风，右侧及电源侧出风。", AC),
    "S5024FV3-EI": spec(False, None, None, None, "440×260×43.6mm，重量≤3kg。", "2 个千兆电口与对应 SFP 组成 Combo；28 个 SFP，其中 25、26 口与电口组成 Combo。", "非 PoE 机型。", "静态 12W，满负荷 37W。", "固定风扇，右侧及端口侧进风，电源侧出风。", AC),
    "S5024PV3-EI-PWR": spec(True, 170, "24个10/100/1000BASE-T", "4个SFP", "440×260×43.6mm，重量≤4kg。", "24 个千兆电口，4 个 SFP。", "PoE+。单端口最大 30W。PoE 总功率 170W。直流说明只覆盖 HPWR 和 S5048PV3-EI-PWR。", "静态 19W。满负荷 230W，含 PoE。", "固定风扇，左侧及端口侧进风，右侧出风。", AC),
    "S5024PV3-EI-HPWR": spec(True, None, "24个10/100/1000BASE-T", "4个SFP", "440×260×43.6mm，重量≤4.5kg。", "24 个千兆电口，4 个 SFP。", "PoE+。单端口最大 30W。交流 PoE 总功率 370W，直流 RPS 为 740W。", "静态：交流 19W，直流 11W。满负荷：交流 448W，直流 782W，均含 PoE。", "固定风扇，左侧及端口侧进风，右侧出风。", AC + "另支持直流，须使用 RPS1600-A。"),
    "S5048PV3-EI-PWR": spec(True, None, "48个10/100/1000BASE-T", "4个SFP", "440×400×43.6mm，重量≤6kg。", "48 个千兆电口，4 个 SFP。", "PoE+。单端口最大 30W。交流 PoE 总功率 370W，直流 RPS 为 740W。", "静态：交流 36W，直流 26W。满负荷：交流 467W，直流 807W，均含 PoE。", FAN_L, AC + "另支持直流，须使用 RPS1600-A。"),
    "S5008PV5-EI": spec(False, None, None, None, "264×162×44mm，重量≤1kg。", "8 个千兆电口，2 个 SFP。", "非 PoE 机型。", "静态 5W，满负荷 12W。", NAT, AC),
    "S5024PV5-EI": spec(False, None, None, None, "440×160×43.6mm，重量≤2.5kg。", "24 个千兆电口，4 个 SFP。", "非 PoE 机型。", "静态 9W，满负荷 23W。", NAT, AC),
    "S5008PV5-EI-HPWR": spec(True, 125, None, None, "330×162×44mm，重量≤1.5kg。", "8 个千兆电口，2 个 SFP。", "PoE+。单端口最大 30W。PoE 总功率 125W。原记录的 30W 是单端口最大值，总功率改为 125W。", "静态 5W。满负荷 150W，含 PoE。", NAT, AC),
    "S5024PV5-EI-PWR": spec(True, 240, None, None, "440×260×43.6mm，重量≤4kg。", "24 个千兆电口，4 个 SFP。", "PoE+。单端口最大 30W。PoE 总功率 240W。", "静态 15W。满负荷 294W，含 PoE。", "固定风扇，左侧及端口侧进风，右侧出风。", AC),
    "S5024PV5-EI-HPWR": spec(True, 370, None, None, "440×260×43.6mm，重量≤4.5kg。", "24 个千兆电口，4 个 SFP。", "PoE+。单端口最大 30W。PoE 总功率 370W。", "静态 19W。满负荷 448W，含 PoE。", "固定风扇，左侧及端口侧进风，右侧出风。", AC),
    "S5048PV5-EI-PWR": spec(True, 370, None, None, "440×400×43.6mm，重量≤6kg。", "48 个千兆电口，4 个 SFP。", "PoE+。单端口最大 30W。PoE 总功率 370W。", "静态 36W。满负荷 467W，含 PoE。", FAN_L, AC),
    "S3100V3-10TP-SI": spec(False, None, None, None, "266×161×43.6mm，重量≤1.5kg。", "4 个 10/100BASE-T，4 个 10/100/1000BASE-T，2 个 SFP。", "非 PoE 机型。表 1-16。", "静态 6.5W，满负荷 11W。", NAT, AC),
    "S3100V3-18TP-SI": spec(False, None, None, None, "266×161×43.6mm，重量≤1.5kg。", "8 个 10/100BASE-T，8 个 10/100/1000BASE-T，2 个 SFP。", "非 PoE 机型。", "静态 7W，满负荷 15W。", NAT, AC),
    "S3100V3-28TP-SI": spec(False, None, None, None, "440×160×43.6mm，重量≤2.5kg。", "16 个 10/100BASE-T，8 个 10/100/1000BASE-T，4 个 SFP。", "非 PoE 机型。", "静态 9W，满负荷 19W。", NAT, AC),
    "S3100V3-52TP-SI": spec(False, None, None, None, "440×230×43.6mm，重量≤3.5kg。", "32 个 10/100BASE-T，16 个 10/100/1000BASE-T，4 个 SFP。", "非 PoE 机型。", "静态 18W，满负荷 33W。", FAN_L, AC),
    "S3100V3-10TP-PWR-SI": spec(True, 125, None, None, "330×230×43.6mm，重量≤3kg。", "4 个 10/100BASE-T，4 个 10/100/1000BASE-T，2 个 SFP。", "PoE+。单端口最大 30W。PoE 总功率 125W。", "静态 13W。满负荷 150W，含 PoE。", NAT, AC),
    "S3100V3-20TP-PWR-SI": spec(True, 185, None, None, "330×230×43.6mm，重量≤3kg。", "8 个 10/100BASE-T，8 个 10/100/1000BASE-T，4 个 SFP。", "PoE+。单端口最大 30W。PoE 总功率 185W。", "静态 18W。满负荷 220W，含 PoE。", "固定风扇，左侧及端口侧进风，右侧出风。", AC),
    "S3100V3-28TP-PWR-SI": spec(True, None, None, None, "440×260×43.6mm，重量≤4.5kg。", "16 个 10/100BASE-T；12 个千兆电口，最后 4 个与 SFP 组成 Combo；4 个 SFP 与对应电口组成 Combo。", "PoE+。单端口最大 30W。Combo 电口不支持 PoE。交流 PoE 总功率 370W，直流 RPS 为 740W。", "静态：交流 23W，直流 16W。满负荷：交流 439W，直流 788W，均含 PoE。", "固定风扇，左侧进风，右侧出风。", AC + "仅本 PoE 款支持直流，须使用 RPS1600-A。"),
}


def norm(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9]", "", value or "").upper()


def price_of(ctx, device):
    res = ctx.compute_device(device)
    return res["standard_price"], res["full_price"]


def expected_price(before, had_placeholder):
    if had_placeholder and before == (11900, 13700):
        return (9500, 13700)
    if had_placeholder and before == (7800, 9600):
        return (5400, 9600)
    return before


def main():
    apply = "--apply" in sys.argv
    by_norm = {norm(name): name for name in MODELS}
    db = SessionLocal()
    try:
        devices = []
        for device in db.query(NetworkDevice).filter(
            NetworkDevice.manufacturer == MFR,
            NetworkDevice.is_archived == False,
        ).all():
            key = norm(device.model)
            if key.startswith("LS"):
                continue
            if key in by_norm:
                devices.append(device)
        found = {norm(d.model) for d in devices}
        missing = [name for name in MODELS if norm(name) not in found]
        ctx = load_network_context(db)
        before = {d.id: price_of(ctx, d) for d in devices}
        placeholder = {d.id: d.power_spec in (None, "", PLACEHOLDER) and d.power_spec == PLACEHOLDER for d in devices}
        for device in devices:
            spec_row = MODELS[by_norm[norm(device.model)]]
            product = db.get(DeviceSpecProduct, device.spec_product_id) if device.spec_product_id else None
            if product is None:
                product = DeviceSpecProduct(
                    batch=BATCH,
                    source="原厂安装指导",
                    manufacturer=MFR,
                    series=device.series,
                    model=device.model,
                    device_category="网络",
                    collection_result="已提取",
                    site="H3C官网",
                    collect_date="2021-04-21",
                    channel_type="原厂安装指导",
                    channel_note="资料版本6W109硬件描述，按系统特性表型号列提取",
                    pdf_filename=PDF_REL,
                    field_count=0,
                    remark="只补硬件描述原文，未改模板。",
                )
                db.add(product)
                db.flush()
                device.spec_product_id = product.id
            existing = {
                (f.section, f.field_name)
                for f in db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).all()
            }
            order = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).count()
            for name, value in COMMON + spec_row["fields"] + [("手册存档", PDF_REL)]:
                if (SECTION, name) in existing:
                    continue
                db.add(DeviceSpecField(
                    product_id=product.id, section=SECTION, field_name=name, field_value=value, sort_order=order,
                ))
                order += 1
            db.flush()
            product.field_count = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == product.id).count()
            if device.power_spec in (None, "", PLACEHOLDER):
                device.power_spec = VOLTAGE
            device.is_poe = bool(spec_row["poe"])
            if spec_row["poe_w"] is not None and (device.poe_power_w is None or (device.model == "S5008PV5-EI-HPWR" and device.poe_power_w == 30)):
                device.poe_power_w = spec_row["poe_w"]
            if not device.downlink_ports and not device.uplink_ports:
                if spec_row["down"]:
                    device.downlink_ports = spec_row["down"]
                if spec_row["up"]:
                    device.uplink_ports = spec_row["up"]
            if not device.form_factor:
                device.form_factor = "盒式"
            note = spec_row["fields"][1][1]
            if not device.spec_summary:
                device.spec_summary = note
            elif "6W109" not in device.spec_summary:
                device.spec_summary = device.spec_summary.rstrip() + " | 6W109：" + note
            if not device.spec_match_method:
                device.spec_match_method = "原厂手册/型号精确匹配"
            if device.verify_status in (None, "", "模型初算"):
                device.verify_status = "原厂手册已映射"
            if not device.source_level:
                device.source_level = "A"
            if not device.evidence_file:
                device.evidence_file = PDF_REL
        ctx2 = load_network_context(db)
        bad = []
        changed = []
        for device in devices:
            db.flush()
            after = price_of(ctx2, device)
            want = expected_price(before[device.id], placeholder[device.id])
            if after != want:
                bad.append((device.standard_id, device.model, before[device.id], after, want))
            elif after != before[device.id]:
                changed.append((device.model, before[device.id], after))
        print("matched", len(devices), "missing_in_library", len(missing))
        print("missing", ", ".join(missing))
        print("price_changed", len(changed))
        for row in changed:
            print(" ", row)
        if bad:
            print("unexpected", bad)
            raise SystemExit("price mismatch")
        audit = {
            "pdf": str(PDF_SRC),
            "matched": [d.model for d in devices],
            "missing_in_library": missing,
            "price_changed": [{"model": a, "before": b, "after": c} for a, b, c in changed],
        }
        out = ROOT / "docs/数据纠偏记录" / f"H3C_6W109_hw_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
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
