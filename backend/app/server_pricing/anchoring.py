"""底座锚定（D-049）：用在售代际整机价格倒推隐含底座，锚定 B_2U 等底座参数，并检查锚定依据是否变化。

隐含底座 = (折算价 − 内存 − 硬盘 − RAID − GPU) ÷ 品牌系数 − CPU 小计，各部件按样本实际配置、部件库现价计价；
再除以模板相对底座参数的形态系数（如 1U 为 K_1U），还原为对应的底座参数。

锚定规则：
  - B_2U：成交样本隐含底座中位数（同一合并组按台数加权视为 1 条）；
  - B_E、B_GPU8：只有公布价，取公布价隐含中位 × 公布价折成交比（2U 双路成交隐含中位 ÷ 公布价隐含中位）；
  - B_4S、B_GPU：无在售代际样本，按原锚定报价（P_4S、P_GPU）以现价部件重新扣减；
  - 用底座倒推的国产 CPU 价随 B_2U 同步：鲲鹏 64 核按原成交样本重算，腾云 S2500、FT-2000+/64 按底座差额平移。
只纳入在售代际；鲲鹏等国产 CPU 价是用底座从成交价倒推的，排除以免循环。

底座是固定值，部件价的行情变动会直接传到整机价。但纠正锚定样本里用到的部件价（如核对后改 6430 现价）时，
底座应随之重算。每次标定或确认后记录锚定读到的全部部件价 / 参数值作为基线；之后这些值有变化，
check() 重新估算并给出差异与影响预览，由人判断是重新标定（纠正证据）还是忽略（行情变动）。
"""
from __future__ import annotations

import json
import re
import statistics
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Callable, Dict, List, Optional, Tuple

from openpyxl import load_workbook
from sqlalchemy.orm import Session

from app.models.server_pricing import ServerDevice, ServerPricingAnchorLog, ServerPricingParam
from .calibration import ConfigPricer, load_intel_rcp
from .config_parser import parse_title
from .engine import PricingContext

PILOT = Path(__file__).resolve().parents[3] / "pilot"
DEAL_GLOB = "成交价采集/成交价样本_*.xlsx"
PUBLIC_GLOB = "整机价格采集/配置解析结果_*.xlsx"
RCP_GLOB = "整机价格采集/英特尔至强建议零售价_*.json"
PUBLIC_MANUFACTURER = "联想/Lenovo"
IN_SALE = {"SPR", "XEON6", "AMD9", "HYGON"}

# 模型价按 3 年原厂质保口径；样本质保每多（少）1 年，按整机价的 5% 折算
BASE_WARRANTY_YEARS = 3
WARRANTY_RATE_PER_YEAR = 0.05
# 2025-10 内存大涨前的成交按涨价前部件库价（每 32GB）对比
MEMORY_SURGE_DATE = "2025-10-01"
PRE_SURGE_MEM32 = {"DDR4": 1699, "DDR5": 2209}

# 鲲鹏 64 核单价的来源样本：2026-11-06 大兴安岭医保局直购 TaiShan 200-2280（2×64 核 / 4×32G / 4×960G）
KP_DEAL_PRICE = 62100

BASE_PARAMS = ("B_2U", "B_E", "B_GPU8", "B_4S", "B_GPU")
DOMESTIC_PARAMS = ("P_CPU_KP", "P_CPU_S2500", "P_CPU_FT64")
ACTION_ANCHOR = "重新标定"
ACTION_IGNORE = "忽略（行情变动）"
ACTION_AUTO = "自动确认（底座不变）"


class AnchorError(Exception):
    pass


def _latest(pattern: str) -> Path:
    files = sorted(PILOT.glob(pattern))
    if not files:
        raise AnchorError(f"缺少样本文件 pilot/{pattern}")
    return files[-1]


def _rows(ws):
    it = ws.iter_rows(values_only=True)
    head = next(it)
    for r in it:
        if any(v is not None for v in r):
            yield dict(zip(head, r))


def load_public_samples(path: Path):
    """配置解析结果中主记录、整机、有价、已匹配设备库的商品。"""
    wb = load_workbook(path, read_only=True)
    for r in _rows(wb["解析结果"]):
        if r["是否主记录"] == "是" and r["商品类型"] == "整机" and r["商品价格(去重后)"] and r["设备库型号"]:
            yield r


def warranty_adjusted(r: Dict[str, Any]) -> float:
    years = float(r.get("质保年限") or BASE_WARRANTY_YEARS)
    return (float(r["成交单价"]) - float(r.get("剔除金额") or 0)) / (
        1 + (years - BASE_WARRANTY_YEARS) * WARRANTY_RATE_PER_YEAR)


def _record_deps(ctx: PricingContext) -> Dict[str, Optional[float]]:
    """让上下文记下读到的每个部件价与参数值（底座参数是锚定结果，不算依据）。"""
    deps: Dict[str, Optional[float]] = {}
    part_price, symbol, spare_price = ctx.part_price, ctx.symbol, ctx.spare_price

    def rec_part(pn, strict=False):
        v = part_price(pn, strict)
        if pn:
            deps[f"部件 {pn}"] = v
        return v

    def rec_spare(part):
        v = spare_price(part)
        if part is not None and v is not None:
            deps[f"备件 {part.pn}"] = v
        return v

    def rec_symbol(name):
        v = symbol(name)
        if name and not name.upper().startswith("B_"):
            deps[f"参数 {name.upper()}"] = v
        return v

    ctx.part_price, ctx.symbol, ctx.spare_price = rec_part, rec_symbol, rec_spare
    return deps


def dep_values(ctx: PricingContext, names) -> Dict[str, Optional[float]]:
    out = {}
    for n in names:
        kind, key = n.split(" ", 1)
        try:
            if kind == "部件":
                out[n] = ctx.part_price(key)
            elif kind == "备件":
                out[n] = ctx.spare_price(ctx._parts.get(key))
            else:
                out[n] = ctx.symbol(key)
        except Exception:
            out[n] = None
    return out


def root_param(ctx: PricingContext, template_id: Optional[str]) -> Tuple[Optional[str], Optional[float]]:
    """模板底座公式里的底座参数名，以及模板底座 ÷ 该参数的形态系数。"""
    tpl = ctx._templates.get(template_id or "")
    m = re.search(r"\bB_\w+", (tpl.base_formula or "") if tpl else "")
    if not m:
        return None, None
    amt = ctx.template_amounts(template_id)
    root = ctx.symbol(m.group(0))
    return m.group(0), (amt.base / root if amt and amt.base and root else None)


def _implied(cp, price: float) -> float:
    return (price - cp.memory - cp.disk - cp.raid - cp.gpu - cp.cpu_unbranded) / cp.brand - cp.cpu_branded


@dataclass
class Estimate:
    values: Dict[str, float]
    basis: Dict[str, str]
    deps: Dict[str, Optional[float]]
    deal_rows: List[list] = field(default_factory=list)
    pub_rows: List[list] = field(default_factory=list)
    per_root: Dict[str, List[Tuple[str, float]]] = field(default_factory=dict)
    pub_root: Dict[str, List[float]] = field(default_factory=dict)


def estimate(db: Session, ctx: PricingContext) -> Estimate:
    """按当前部件价估算各底座参数与随底座倒推的国产 CPU 价。ctx 需新建（未缓存），用于记录依据。"""
    deps = _record_deps(ctx)
    rcp = load_intel_rcp(_latest(RCP_GLOB))
    pricer = ConfigPricer(ctx, rcp)
    pre = ConfigPricer(ctx, rcp, mem_unit32=PRE_SURGE_MEM32)

    deal_rows, groups = [], defaultdict(list)
    for r in _rows(load_workbook(_latest(DEAL_GLOB), read_only=True)["整机样本"]):
        short = r.get("配置简写（解析用）")
        dev = db.get(ServerDevice, r["设备库ID"]) if r.get("设备库ID") else None
        if not short or dev is None or (r.get("进统计") or "是") == "否":
            continue
        cfg = parse_title(short)
        gen = cfg.cpu.generation if cfg.cpu else dev.generation
        if gen not in IN_SALE:
            continue
        deal_date = str(r.get("日期") or "")
        cp = (pre if deal_date and deal_date < MEMORY_SURGE_DATE else pricer).price(dev, cfg)
        root, k = root_param(ctx, dev.template_id)
        if cp.total is None or not k:
            continue
        adjusted = warranty_adjusted(r)
        base = _implied(cp, adjusted)
        key = r.get("合并组") or f"样本{r['序号']}"
        groups[(root, key)].append((base / k, float(r.get("数量") or 1)))
        deal_rows.append([r["序号"], r["价格口径"], deal_date, dev.model, dev.template_id, gen, short, round(adjusted),
                          round(cp.cpu_subtotal), round(cp.memory), round(cp.disk), round(cp.raid), round(cp.gpu),
                          cp.brand, root, round(k, 3), round(base), round(base / k), key])

    per_root: Dict[str, List[Tuple[str, float]]] = defaultdict(list)
    for (root, key), vals in groups.items():
        per_root[root].append((key, sum(v * q for v, q in vals) / sum(q for _, q in vals)))

    pub_rows, pub_root = [], defaultdict(list)
    devices = {d.model: d for d in db.query(ServerDevice).filter(ServerDevice.manufacturer == PUBLIC_MANUFACTURER)}
    for r in load_public_samples(_latest(PUBLIC_GLOB)):
        dev = devices.get(r["设备库型号"])
        if dev is None:
            continue
        cfg = parse_title(r["商品标题"])
        gen = cfg.cpu.generation if cfg.cpu else dev.generation
        if gen not in IN_SALE | {"AMD"}:
            continue
        cp = pricer.price(dev, cfg)
        root, k = root_param(ctx, dev.template_id)
        if cp.total is None or not k:
            continue
        price = float(r["商品价格(去重后)"])
        norm = _implied(cp, price) / k
        pub_root[root].append(norm)
        pub_rows.append([dev.model, dev.template_id, gen, r["商品标题"], price, round(cp.cpu_subtotal),
                         round(cp.memory + cp.disk + cp.raid + cp.gpu), cp.brand, root, round(k, 3), round(norm)])

    for need in (per_root.get("B_2U"), pub_root.get("B_2U"), pub_root.get("B_E"), pub_root.get("B_GPU8")):
        if not need:
            raise AnchorError("样本不足：2U 双路成交 / 公布价、入门单路公布价、八卡公布价均需至少 1 条")
    s = ctx.symbol
    med = statistics.median
    deal_2u = med(v for _, v in per_root["B_2U"])
    k_pub = deal_2u / med(pub_root["B_2U"])
    values = {
        "B_2U": round(deal_2u, -2),
        "B_E": round(med(pub_root["B_E"]) * k_pub, -2),
        "B_GPU8": round(med(pub_root["B_GPU8"]) * k_pub, -2),
        "B_4S": round(s("P_4S") - (4 * ctx.sample_price("CPU-5218") + 8 * s("P_MEM32") + 4 * s("P_HDD24")
                                   + s("P_RAID730")), -2),
        "B_GPU": round(s("P_GPU") - (2 * ctx.sample_price("CPU-4310") + 8 * s("P_MEM32") + 4 * s("P_SSD384")
                                     + 4 * s("P_GPU4090")), -2),
    }
    basis = {
        "B_2U": f"在售代际成交样本 {len(per_root['B_2U'])} 组隐含底座中位 {deal_2u:,.0f}",
        "B_E": f"入门单路公布价 {len(pub_root['B_E'])} 条隐含底座中位 {med(pub_root['B_E']):,.0f}"
               f" × 公布价折成交比 {k_pub:.2f}",
        "B_GPU8": f"八卡机公布价 {len(pub_root['B_GPU8'])} 条隐含底座中位 {med(pub_root['B_GPU8']):,.0f}"
                  f" × 公布价折成交比 {k_pub:.2f}",
        "B_4S": "无在售代际样本：P_4S −（4 颗 5218 + 8 条 32GB DDR4 + 4 块 2.4TB + 730-8i），部件按样本时点价"
                "（停产 CPU 取备件价，D-065）",
        "B_GPU": "无在售代际样本：P_GPU −（2 颗 4310 + 8 条 32GB DDR4 + 4 块 3.84TB + 4 块 4090），部件按样本时点价"
                 "（停产 CPU 取备件价，D-065）",
    }
    delta_2u = values["B_2U"] - s("B_2U")
    kp = round((KP_DEAL_PRICE - values["B_2U"] - 4 * s("P_MEM32") - 4 * s("P_SSD960")) / 2, -2)
    values.update({
        "P_CPU_KP": kp,
        "P_CPU_S2500": round(s("P_CPU_S2500") - delta_2u / 2, -2),
        "P_CPU_FT64": round(s("P_CPU_FT64") - delta_2u * s("K_1S"), -2),
    })
    basis.update({
        "P_CPU_KP": f"2026-11-06 大兴安岭医保局直购 TaiShan 200-2280（2×64 核 / 4×32G / 4×960G）成交 "
                    f"{KP_DEAL_PRICE:,}，扣除底座 {values['B_2U']:,.0f}、内存、硬盘后每颗约 {kp:,.0f}。48 / 32 核按核数折算",
        "P_CPU_S2500": "单颗。2023-06-16 成交 88500 扣掉 2U 底座、4 条 32GB、3 块 480GB 和麒麟三年授权 10560；"
                       "随 B_2U 差额 ÷ 2 平移",
        "P_CPU_FT64": "单颗。SR358F V2 的 35000 配置扣掉单路底座、2 条 32GB、4TB、480GB 档固态和 RAID；"
                      "随单路底座（B_2U × K_1S）差额平移",
    })
    return Estimate(values, basis, deps, deal_rows, pub_rows, dict(per_root), dict(pub_root))


def _simulated(ctx: PricingContext, values: Dict[str, float]) -> PricingContext:
    cols = [c.name for c in ServerPricingParam.__table__.columns]
    params = []
    for p in ctx.params:
        q = SimpleNamespace(**{c: getattr(p, c) for c in cols})
        if q.name in values:
            q.value, q.formula = values[q.name], None
        params.append(q)
    return PricingContext(params=params, parts=ctx.parts, cpu_maps=ctx.cpu_maps, templates=ctx.templates,
                          boms=ctx.boms, brands=ctx.brands)


def preview(db: Session, ctx: PricingContext, values: Dict[str, float]) -> Dict[str, Any]:
    """按新参数试算全部设备，返回整体与按底座参数分组的变化。"""
    sim = _simulated(ctx, values)
    groups: Dict[str, List[float]] = defaultdict(list)
    changed, delta = 0, 0.0
    for d in db.query(ServerDevice):
        a, b = ctx.compute_device(d)["corrected_price"], sim.compute_device(d)["corrected_price"]
        if (a or 0) == (b or 0):
            continue
        changed += 1
        delta += (b or 0) - (a or 0)
        if a and b:
            groups[root_param(ctx, d.template_id)[0] or "其他（国产 CPU 等）"].append(b / a)
    return {
        "changed_devices": changed, "total_delta": round(delta, 2),
        "by_base": [{"base": k, "devices": len(v), "median_ratio": round(statistics.median(v), 3),
                     "min_ratio": round(min(v), 3), "max_ratio": round(max(v), 3)}
                    for k, v in sorted(groups.items(), key=lambda kv: -len(kv[1]))],
    }


def _proposals(ctx: PricingContext, est: Estimate) -> List[Dict[str, Any]]:
    out = []
    for name in (*BASE_PARAMS, *DOMESTIC_PARAMS):
        cur = ctx.symbol(name)
        new = est.values[name]
        out.append({"name": name, "current": cur, "proposed": new,
                    "delta": round(new - (cur or 0), 2), "basis": est.basis[name]})
    return out


def latest_log(db: Session) -> Optional[ServerPricingAnchorLog]:
    return db.query(ServerPricingAnchorLog).order_by(ServerPricingAnchorLog.id.desc()).first()


def record_baseline(db: Session, build_ctx: Callable[[Session], PricingContext], action: str,
                    note: Optional[str] = None, result: Optional[Any] = None) -> ServerPricingAnchorLog:
    """以当前部件价 / 参数值为基线。依据名称取自一次新的估算，保证覆盖锚定读到的全部值。"""
    est = estimate(db, build_ctx(db))
    deps = dep_values(build_ctx(db), est.deps)
    log = ServerPricingAnchorLog(action=action, dep_prices=json.dumps(deps, ensure_ascii=False),
                                 result=json.dumps(result, ensure_ascii=False) if result is not None else None,
                                 note=note)
    db.add(log)
    db.commit()
    return log


def check(db: Session, build_ctx: Callable[[Session], PricingContext]) -> Dict[str, Any]:
    log = latest_log(db)
    if log is None:
        return {"status": "no_baseline"}
    info = {"anchored_at": log.created_at.isoformat(sep=" ", timespec="seconds") if log.created_at else None,
            "last_action": log.action}
    ctx = build_ctx(db)
    base = json.loads(log.dep_prices)
    now = dep_values(ctx, base)
    changed = [{"name": n, "before": base[n], "after": now[n]} for n in base
               if (base[n] is None) != (now[n] is None)
               or (base[n] is not None and abs(base[n] - now[n]) > 0.005)]
    if not changed:
        return {"status": "ok", **info}
    est = estimate(db, build_ctx(db))
    proposals = _proposals(ctx, est)
    if all(abs(p["delta"]) < 0.5 for p in proposals):
        record_baseline(db, build_ctx, ACTION_AUTO, note="改价不影响底座：" + "、".join(c["name"] for c in changed))
        return {"status": "ok", **info, "auto_confirmed": changed}
    values = {p["name"]: p["proposed"] for p in proposals}
    return {"status": "stale", **info, "changed": changed, "proposals": proposals,
            "preview": preview(db, ctx, values)}


def apply(db: Session, build_ctx: Callable[[Session], PricingContext], note: Optional[str] = None) -> Dict[str, Any]:
    """按当前部件价重新标定，写入底座参数与国产 CPU 价，并记录新基线。"""
    ctx = build_ctx(db)
    est = estimate(db, build_ctx(db))
    proposals = _proposals(ctx, est)
    impact = preview(db, ctx, est.values)
    params = {p.name: p for p in db.query(ServerPricingParam).filter(ServerPricingParam.name.in_(est.values))}
    missing = set(est.values) - set(params)
    if missing:
        raise AnchorError(f"推算规则缺少参数：{'、'.join(sorted(missing))}")
    stamp = f"{date.today():%Y-%m-%d} 重新锚定（D-049）"
    for name, v in est.values.items():
        p = params[name]
        p.value, p.formula = v, None
        p.note = f"{stamp}：{est.basis[name]}" if name.startswith("B_") else est.basis[name]
    db.commit()
    record_baseline(db, build_ctx, ACTION_ANCHOR, note=note, result=proposals)
    return {"proposals": proposals, "impact": impact}


def ignore(db: Session, build_ctx: Callable[[Session], PricingContext], note: Optional[str] = None) -> Dict[str, Any]:
    """确认本次改价属于行情变动，底座不动，以当前值为新基线。"""
    log = record_baseline(db, build_ctx, ACTION_IGNORE, note=note)
    return {"anchored_at": log.created_at.isoformat(sep=" ", timespec="seconds") if log.created_at else None}
