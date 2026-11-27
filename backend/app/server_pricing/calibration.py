"""按实际配置计价，用于把公布价折算到模板标准配置后再与模型比较（阶段 3 校准）。

实际配置价与模型标准配置价用同一套公式：
    ROUND((CPU 小计 + 底座) × 品牌系数 + 内存 + 硬盘 + RAID + GPU)
其中底座、品牌系数取设备所归模板与厂商，CPU/内存/硬盘/RAID/GPU 按商品标题解析出的实际配置计价：
- CPU：部件库有该型号（CPU-<型号>，D-051 CPU 型号价格表）的直接取型号现价；
  没有的至强可扩展 / 至强 6 按同代标准 CPU 现价 × 英特尔建议零售价（RCP）比折算；
  EPYC 4004 按 AMD 公开价 × 在售代际国内现价与 RCP 之比（6430 部件价 ÷ 6430 RCP）；
  其余按 CPU 对照的档次部件价。
- 内存：按每 GB 单价，DDR5 代际（SPR/XEON6/AMD9 及 EPYC 4004）用 DDR5 部件，其余用 DDR4。
- 硬盘：SSD/NVMe 按 480G/960G/3.84T 部件价分段插值；SAS 按 2.4T 10K 部件价推算；SATA 按 2T/4T 部件价线性插值。
- RAID：标题写明阵列卡按 730-8i 部件价；板载或未写为 0。
- GPU：有部件价的按部件价，没有的列为缺口，该样本不进入统计。
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from .config_parser import Cpu, Disk, ParsedConfig
from .engine import BRAND_NEUTRAL_GENERATIONS, PricingContext, excel_round

DDR5_GENERATIONS = {"SPR", "XEON6", "AMD9"}
DDR5_FAMILIES = {"EPYC 4004"}

MEM_DDR4 = "4X77A08633"
MEM_DDR5 = "MEM-DDR5-32"
SSD_POINTS = (("4XB7A72438", 480), ("4XB7A72439", 960), ("4XB7A72441", 3840))
SAS_REF = ("4XB7A83970", 2400)
SATA_POINTS = (("7XB7A00049", 2000), ("7XB7A00050", 4000))
RAID_CARD = "7Y37A01083"
# 停产型号的国内现价与 RCP 无关，美元换算只能取在售代际的型号
RCP_REF_SKU = "6430"

# AMD 官网公开价（美元，1ku），英特尔 RCP 未覆盖
AMD_USD = {
    "4124P": 149, "4244P": 229, "4344P": 329, "4364P": 399, "4464P": 429, "4484PX": 599,
    "4564P": 699, "4584PX": 699,
}

GPU_PARTS = {"4090": "GPU-RTX4090", "910": "NPU-ASCEND910", "ATLAS300I": "GPU-ATLAS300I", "L20": "GPU-L20",
             "PRO5000": "GPU-RTXPRO5000"}

SKU_RE = re.compile(r"(\d{4}[A-Z+]{0,3})")


def _interp(points: List[tuple], x: float) -> float:
    """分段线性插值，两端按端段斜率外推，最低不低于首点价格的 30%。"""
    pts = sorted(points)
    if len(pts) == 1:
        return pts[0][1] * x / pts[0][0]
    if x <= pts[0][0]:
        (x0, y0), (x1, y1) = pts[0], pts[1]
    elif x >= pts[-1][0]:
        (x0, y0), (x1, y1) = pts[-2], pts[-1]
    else:
        i = next(i for i in range(1, len(pts)) if x <= pts[i][0])
        (x0, y0), (x1, y1) = pts[i - 1], pts[i]
    y = y0 + (x - x0) * (y1 - y0) / (x1 - x0)
    return max(y, pts[0][1] * 0.3)


@dataclass
class ConfigPrice:
    cpu_unit: Optional[float] = None
    cpu_qty: int = 0
    cpu_basis: str = ""
    cpu_subtotal: float = 0.0
    # 官网价口径的 CPU 不乘品牌系数（D-052）
    cpu_official: bool = False
    base: float = 0.0
    brand: float = 1.0
    memory: float = 0.0
    disk: float = 0.0
    raid: float = 0.0
    gpu: float = 0.0
    total: Optional[float] = None

    @property
    def cpu_branded(self) -> float:
        return 0.0 if self.cpu_official else self.cpu_subtotal

    @property
    def cpu_unbranded(self) -> float:
        return self.cpu_subtotal if self.cpu_official else 0.0
    notes: List[str] = field(default_factory=list)
    gaps: List[str] = field(default_factory=list)


class ConfigPricer:
    def __init__(self, ctx: PricingContext, rcp: Optional[Dict[str, float]] = None,
                 mem_unit32: Optional[Dict[str, float]] = None):
        self.ctx = ctx
        self.rcp = rcp or {}
        # 每 32GB 内存单价 {"DDR4": 元, "DDR5": 元}；用于按成交时点的内存价对比，缺省取部件库现价
        self.mem_unit32 = mem_unit32 or {}
        ref = self.ctx.part_price(f"CPU-{RCP_REF_SKU}")
        self.fx = ref / self.rcp[RCP_REF_SKU] if ref and self.rcp.get(RCP_REF_SKU) else None

    # ---------- CPU ----------
    def _ref_cpu(self, generation: str):
        mapped = self.ctx.cpu_for("2S", generation, "标准")
        if mapped is None:
            return None, None
        m = SKU_RE.search(mapped.pn or "")
        sku = m.group(1) if m else None
        return mapped, sku if sku in self.rcp else None

    def _sample_unit(self, pn: str) -> tuple[Optional[float], bool]:
        """样本成交时点的部件价与是否官网价口径；取备件价时按渠道价口径（乘品牌系数）。"""
        part = self.ctx._parts.get(pn)
        spare = self.ctx.spare_price(part) if part is not None else None
        if spare is not None:
            return spare, False
        return self.ctx.part_price(pn), self.ctx.is_official(pn)

    def cpu_unit(self, cpu: Cpu, socket: str) -> tuple[Optional[float], str, bool]:
        """返回 (单价, 依据, 是否官网价口径)。按比例推算的价格沿用参照 CPU 的口径。"""
        official = self.ctx.is_official
        sku = cpu.model.replace("EPYC ", "").replace("海光", "")
        pn = "CPU-" + re.sub(r"\s+", "", sku).upper()
        direct, direct_official = self._sample_unit(pn) if pn in self.ctx._parts else (None, False)
        if direct:
            return direct, f"型号现价 {pn}", direct_official
        if cpu.vendor == "Intel" and sku in self.rcp:
            mapped, ref_sku = self._ref_cpu(cpu.generation)
            if mapped is not None and ref_sku:
                ref_price, ref_official = self._sample_unit(mapped.pn)
                if ref_price:
                    unit = ref_price * self.rcp[sku] / self.rcp[ref_sku]
                    return unit, f"{mapped.pn} 现价 × RCP {self.rcp[sku]:g}/{self.rcp[ref_sku]:g}", ref_official
        if sku in AMD_USD and self.fx:
            return AMD_USD[sku] * self.fx, f"AMD 公开价 ${AMD_USD[sku]} × {self.fx:.2f}", official(f"CPU-{RCP_REF_SKU}")
        mapped = self.ctx.cpu_for(socket, cpu.generation, cpu.tier)
        if mapped is None and socket != "1S":
            mapped = self.ctx.cpu_for("1S", cpu.generation, cpu.tier)
        if mapped is None:
            return None, f"缺 CPU 键 {socket}|{cpu.generation}|{cpu.tier}", False
        part = self.ctx._parts.get(mapped.pn)
        if part is not None and self.ctx.spare_price(part) is not None:
            return self.ctx.spare_price(part), f"CPU 对照 {mapped.pn}（备件价）", False
        price, _ = self.ctx.map_unit_price(mapped)
        return price, f"CPU 对照 {mapped.pn}", official(mapped.pn)

    # ---------- 内存 / 硬盘 ----------
    def is_ddr5(self, cfg: ParsedConfig, template_id: str) -> bool:
        declared = re.findall(r"DDR([45])", (cfg.title or "").upper())
        if declared:
            return declared[0] == "5"
        if cfg.cpu is not None:
            if cfg.cpu.family in DDR5_FAMILIES:
                return True
            if cfg.cpu.generation:
                return cfg.cpu.generation in DDR5_GENERATIONS
        return template_id.endswith("D5")

    def memory_price(self, gb: float, ddr5: bool) -> float:
        unit = self.mem_unit32.get("DDR5" if ddr5 else "DDR4")
        if unit is None:
            unit = self.ctx.part_price(MEM_DDR5 if ddr5 else MEM_DDR4)
        return unit / 32 * gb

    def disk_price(self, d: Disk) -> float:
        if d.kind in ("SSD", "NVMe"):
            unit = _interp([(gb, self.ctx.part_price(pn)) for pn, gb in SSD_POINTS], d.size_gb)
        elif d.kind == "SAS":
            pn, gb = SAS_REF
            ref = self.ctx.part_price(pn)
            unit = ref * (0.36 + 0.64 * d.size_gb / gb)
        else:
            unit = _interp([(gb, self.ctx.part_price(pn)) for pn, gb in SATA_POINTS], d.size_gb)
        return unit * d.qty

    # ---------- 整机 ----------
    def price(self, device, cfg: ParsedConfig) -> ConfigPrice:
        out = ConfigPrice()
        tid = (device.template_id or "").strip()
        tpl = self.ctx._templates.get(tid)
        amt = self.ctx.template_amounts(tid) if tpl else None
        if amt is None or amt.base is None:
            out.gaps.append(f"模板 {tid or '空'} 无底座价")
            return out
        out.base = amt.base
        socket = tpl.socket or "2S"

        if cfg.cpu is None:
            out.gaps.append("未识别 CPU")
        else:
            out.cpu_unit, out.cpu_basis, out.cpu_official = self.cpu_unit(cfg.cpu, socket)
            out.cpu_qty = cfg.cpu.qty or 1
            if cfg.cpu.qty_default:
                out.notes.append("CPU 颗数未写明，按 1 颗")
            if out.cpu_unit is None:
                out.gaps.append(out.cpu_basis)
            else:
                out.cpu_subtotal = out.cpu_unit * out.cpu_qty

        gen = (device.generation or "").strip()
        out.brand = 1.0 if gen in BRAND_NEUTRAL_GENERATIONS else self.ctx.brand_coefficient(device.manufacturer)

        if cfg.memory_total_gb:
            ddr5 = self.is_ddr5(cfg, tid)
            out.memory = self.memory_price(cfg.memory_total_gb, ddr5)
            out.notes.append(f"内存 {cfg.memory_total_gb:g}GB {'DDR5' if ddr5 else 'DDR4'}")
        else:
            out.notes.append("标题无内存，按 0 计")
        if cfg.disks:
            out.disk = sum(self.disk_price(d) for d in cfg.disks)
        else:
            out.notes.append("标题无硬盘，按 0 计")
        if cfg.raid and cfg.raid != "板载RAID":
            out.raid = self.ctx.part_price(RAID_CARD) or 0.0
        for g in cfg.gpus:
            key = re.sub(r"\s|GEFORCE|RTX|ASCEND|昇腾", "", g.model.upper())
            pn = GPU_PARTS.get(key) or GPU_PARTS.get(re.sub(r"(?<=910)[BC]?\d?$", "", key))
            price = self.ctx.part_price(pn) if pn else None
            if price is None:
                out.gaps.append(f"显卡 {g.model} 无部件价")
            else:
                out.gpu += price * g.qty

        if not out.gaps:
            out.total = excel_round((out.cpu_branded + out.base) * out.brand + out.cpu_unbranded
                                    + out.memory + out.disk + out.raid + out.gpu, 0)
        return out


def load_intel_rcp(path) -> Dict[str, float]:
    """英特尔建议零售价 JSON → {SKU: 美元}，区间价取中值。"""
    import json

    rcp: Dict[str, float] = {}
    for row in json.loads(open(path, encoding="utf-8").read()):
        if not row.get("rcp"):
            continue
        m = re.search(r"\b(\d{4}[A-Z+]{0,3})\b", row["name"])
        vals = [float(v.replace(",", "")) for v in re.findall(r"[\d,]+\.\d+", row["rcp"])]
        if m and vals:
            rcp.setdefault(m.group(1), sum(vals) / len(vals))
    return rcp
