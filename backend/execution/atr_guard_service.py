# -*- coding: utf-8 -*-
"""
ATR Guard Service (Auto-BE +1.0xATR & Monotonic ATR Trailing Stop 2.0xATR)
==========================================================================
- ทำงานเฉพาะเมื่อมนุษย์เปิดสวิตช์ราย Ticket บนไม้ที่มนุษย์เปิดเอง
- คำนวณ ATR แบบ Wilder's RMA 14 แท่งปิดสมบูรณ์ล่าสุด (pos >= 1) จาก TF ที่เลือก (M5/M15/H1 หรือ TF ใดก็ได้ใน 10 TFs)
- Auto-BE: เมื่อกำไร >= +1.0 x ATR -> ขยับ SL มาล็อกหน้าทุน (open_price +- be_buffer_usd)
- Monotonic ATR Trail:
  * BUY : sl_cand = peak_price - 2.0 x ATR -> ขยับขึ้นเฉพาะเมื่อ sl_cand >= sl_cur + step_min (ห้ามถอยหลัง!)
  * SELL: sl_cand = trough_price + 2.0 x ATR -> ขยับลงเฉพาะเมื่อ sl_cand <= sl_cur - step_min (ห้ามถอยหลัง!)
"""
from __future__ import annotations

import dataclasses
import sys
from typing import Any

import numpy as np

from backend.plugins.base_plugin import ALL_10_TIMEFRAMES, calc_atr_wilder, filter_closed_bars

sys.dont_write_bytecode = True


@dataclasses.dataclass
class TicketGuardConfig:
    ticket: int
    atr_tf: str = "M15"
    atr_period: int = 14
    auto_be_enabled: bool = False
    auto_be_mult: float = 1.0
    be_buffer_usd: float = 0.20
    trail_enabled: bool = False
    trail_mult: float = 2.0
    min_step_usd: float = 0.15
    be_triggered: bool = False
    peak_price: float | None = None
    trough_price: float | None = None
    last_atr_usd: float = 0.0
    state_label_th: str = "ปิดอยู่"


class AtrGuardService:
    def __init__(self) -> None:
        self.configs: dict[int, TicketGuardConfig] = {}

    def set_ticket_guard(
        self,
        ticket: int,
        atr_tf: str = "M15",
        auto_be_enabled: bool | None = None,
        trail_enabled: bool | None = None,
        auto_be_mult: float = 1.0,
        trail_mult: float = 2.0,
        be_buffer_usd: float = 0.20,
    ) -> TicketGuardConfig:
        tkt = int(ticket)
        tf = str(atr_tf).upper()
        if tf not in ALL_10_TIMEFRAMES:
            tf = "M15"
        cfg = self.configs.get(tkt) or TicketGuardConfig(ticket=tkt)
        cfg.atr_tf = tf
        if auto_be_enabled is not None:
            cfg.auto_be_enabled = bool(auto_be_enabled)
        if trail_enabled is not None:
            cfg.trail_enabled = bool(trail_enabled)
        cfg.auto_be_mult = max(0.2, float(auto_be_mult))
        cfg.trail_mult = max(0.5, float(trail_mult))
        cfg.be_buffer_usd = max(0.0, float(be_buffer_usd))
        cfg.state_label_th = self._build_label(cfg)
        self.configs[tkt] = cfg
        return cfg

    @staticmethod
    def _build_label(cfg: TicketGuardConfig) -> str:
        if not cfg.auto_be_enabled and not cfg.trail_enabled:
            return "ปิดอยู่"
        parts = []
        if cfg.auto_be_enabled:
            parts.append("BE ล็อกแล้ว" if cfg.be_triggered else f"รอ BE +{cfg.auto_be_mult:.1f}×ATR")
        if cfg.trail_enabled:
            parts.append(f"Trail {cfg.trail_mult:.1f}×ATR")
        return f"{cfg.atr_tf}: " + " + ".join(parts)

    @staticmethod
    def compute_latest_atr(bars_map: dict[str, dict[str, np.ndarray]], tf: str, as_of_close_ts: int, period: int = 14) -> float:
        closed = filter_closed_bars(bars_map.get(tf), as_of_close_ts)
        if len(closed["ts"]) < period + 1:
            return 0.0
        atr_arr = calc_atr_wilder(closed["h"], closed["l"], closed["c"], period)
        val = float(atr_arr[-1])
        return round(val, 2) if (not np.isnan(val) and val > 0.0) else 0.0

    def evaluate_positions(
        self,
        positions: list[dict[str, Any]],
        bars_map: dict[str, dict[str, np.ndarray]],
        as_of_close_ts: int,
        bid: float,
        ask: float,
        modify_callback: Any,
    ) -> list[dict[str, Any]]:
        """
        ประเมินทุก Ticket ที่เปิดอยู่:
          - อัปเดต peak/trough
          - คำนวณ candidate SL จาก Auto-BE (+1.0×ATR) และ Monotonic ATR Trail (2.0×ATR)
          - บังคับทิศทางเดียว (ห้ามถอย SL ย้อนกลับเด็ดขาด!)
        """
        events: list[dict[str, Any]] = []
        active_tickets = {int(p["ticket"]) for p in positions}
        for stale in [k for k in self.configs if k not in active_tickets]:
            del self.configs[stale]

        for pos in positions:
            tkt = int(pos["ticket"])
            cfg = self.configs.get(tkt)
            if cfg is None or (not cfg.auto_be_enabled and not cfg.trail_enabled):
                continue

            atr_usd = self.compute_latest_atr(bars_map, cfg.atr_tf, as_of_close_ts, cfg.atr_period)
            cfg.last_atr_usd = atr_usd
            if atr_usd <= 0.0:
                continue

            direction = str(pos["direction"]).upper()
            open_px = float(pos["open_price"])
            cur_sl = float(pos["sl"])
            cur_tp = float(pos["tp"])
            cur_px = float(bid) if direction == "BUY" else float(ask)

            if direction == "BUY":
                cfg.peak_price = cur_px if cfg.peak_price is None else max(cfg.peak_price, cur_px)
                target_sl = cur_sl

                if cfg.auto_be_enabled and (not cfg.be_triggered) and (cur_px - open_px) >= cfg.auto_be_mult * atr_usd:
                    be_sl = round(open_px + cfg.be_buffer_usd, 2)
                    if be_sl > target_sl and be_sl < cur_px - 0.10:
                        target_sl = be_sl
                        cfg.be_triggered = True

                if cfg.trail_enabled and cfg.peak_price is not None:
                    trail_cand = round(cfg.peak_price - cfg.trail_mult * atr_usd, 2)
                    if trail_cand >= cur_sl + cfg.min_step_usd and trail_cand > target_sl and trail_cand < cur_px - 0.10:
                        target_sl = trail_cand

                if target_sl > cur_sl + 1e-6:
                    res = modify_callback(tkt, target_sl, cur_tp)
                    if res.get("ok"):
                        events.append({"ticket": tkt, "old_sl": cur_sl, "new_sl": target_sl, "atr_usd": atr_usd, "tf": cfg.atr_tf})

            else:  # SELL
                cfg.trough_price = cur_px if cfg.trough_price is None else min(cfg.trough_price, cur_px)
                target_sl = cur_sl

                if cfg.auto_be_enabled and (not cfg.be_triggered) and (open_px - cur_px) >= cfg.auto_be_mult * atr_usd:
                    be_sl = round(open_px - cfg.be_buffer_usd, 2)
                    if (cur_sl <= 0.0 or be_sl < target_sl) and be_sl > cur_px + 0.10:
                        target_sl = be_sl
                        cfg.be_triggered = True

                if cfg.trail_enabled and cfg.trough_price is not None:
                    trail_cand = round(cfg.trough_price + cfg.trail_mult * atr_usd, 2)
                    if (cur_sl <= 0.0 or trail_cand <= cur_sl - cfg.min_step_usd) and (target_sl <= 0.0 or trail_cand < target_sl) and trail_cand > cur_px + 0.10:
                        target_sl = trail_cand

                if target_sl > 0.0 and (cur_sl <= 0.0 or target_sl < cur_sl - 1e-6):
                    res = modify_callback(tkt, target_sl, cur_tp)
                    if res.get("ok"):
                        events.append({"ticket": tkt, "old_sl": cur_sl, "new_sl": target_sl, "atr_usd": atr_usd, "tf": cfg.atr_tf})

            cfg.state_label_th = self._build_label(cfg)

        return events
