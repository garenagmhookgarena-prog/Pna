# -*- coding: utf-8 -*-
"""
Exact Risk & Lot Size Calculator (MT5 tick_value / tick_size / volume_step)
===========================================================================
- คำนวณ Lot แม่นยำจาก Risk% หรือจำนวนเงินเสี่ยง $USD คงที่ + ระยะ SL
- แจ้งเตือนชัดเจนเมื่อ L_raw < volume_min (0.01 Lot) ว่าความเสี่ยงจริงเกิน % ที่ตั้งไว้
"""
from __future__ import annotations

import math
import sys
from typing import Any

sys.dont_write_bytecode = True


def calculate_risk_lot(
    equity_or_balance: float,
    risk_pct: float | None,
    risk_usd_override: float | None,
    entry_price: float,
    sl_price: float,
    tp_price: float | None,
    symbol_specs: dict[str, Any],
) -> dict[str, Any]:
    acct = max(float(equity_or_balance), 0.0)
    if risk_usd_override is not None and float(risk_usd_override) > 0.0:
        r_target = float(risk_usd_override)
        eff_pct = (r_target / acct * 100.0) if acct > 0 else 0.0
    else:
        eff_pct = max(float(risk_pct or 1.0), 0.01)
        r_target = acct * (eff_pct / 100.0)

    tick_size = max(float(symbol_specs.get("trade_tick_size", 0.01)), 1e-9)
    tick_value = max(float(symbol_specs.get("trade_tick_value", 1.0)), 1e-9)
    v_step = max(float(symbol_specs.get("volume_step", 0.01)), 1e-6)
    v_min = max(float(symbol_specs.get("volume_min", 0.01)), v_step)
    v_max = max(float(symbol_specs.get("volume_max", 100.0)), v_min)

    sl_dist_usd = abs(float(entry_price) - float(sl_price))
    sl_pts = int(round(sl_dist_usd * 100.0))

    if sl_dist_usd < tick_size:
        return {
            "ok": False,
            "error_th": "ระยะ SL แคบเกินไป กรุณาลากเส้น SL ให้ห่างจากราคาเข้า",
            "lot": v_min,
            "raw_lot": 0.0,
            "risk_target_usd": round(r_target, 2),
            "actual_risk_usd": 0.0,
            "actual_risk_pct": 0.0,
            "sl_dist_usd": 0.0,
            "sl_pts_maepla": 0,
            "tp_pts_maepla": 0,
            "tp_profit_usd": 0.0,
            "rr_ratio": 0.0,
            "min_lot_exceeds_risk": False,
            "warning_th": "",
        }

    loss_per_lot = (sl_dist_usd / tick_size) * tick_value
    raw_lot = r_target / max(loss_per_lot, 1e-9)

    floored = math.floor(raw_lot / v_step) * v_step
    clamped = max(v_min, min(v_max, floored))
    # ป้องกัน floating point artifact เช่น 0.15000000000000002
    decimals = max(0, len(str(v_step).split(".")[1].rstrip("0"))) if "." in str(v_step) else 2
    final_lot = round(clamped, max(decimals, 2))

    actual_risk_usd = round(final_lot * loss_per_lot, 2)
    actual_risk_pct = round((actual_risk_usd / acct * 100.0) if acct > 0 else 0.0, 2)

    min_exceeds = (raw_lot < v_min)
    warn_th = ""
    if min_exceeds:
        warn_th = f"⚠️ ต่ำสุด {v_min:.2f} Lot จะเสี่ยงจริง -${actual_risk_usd:.2f} ({actual_risk_pct:.2f}% เกินเป้า {eff_pct:.2f}% ที่ตั้งไว้!)"

    tp_dist_usd = abs(float(tp_price) - float(entry_price)) if tp_price is not None else 0.0
    tp_pts = int(round(tp_dist_usd * 100.0))
    tp_profit_usd = round(final_lot * ((tp_dist_usd / tick_size) * tick_value), 2) if tp_price is not None else 0.0
    rr_ratio = round(tp_dist_usd / sl_dist_usd, 2) if (tp_price is not None and sl_dist_usd > 0) else 0.0

    return {
        "ok": True,
        "error_th": "",
        "lot": final_lot,
        "raw_lot": round(raw_lot, 4),
        "risk_target_usd": round(r_target, 2),
        "actual_risk_usd": actual_risk_usd,
        "actual_risk_pct": actual_risk_pct,
        "sl_dist_usd": round(sl_dist_usd, 2),
        "sl_pts_maepla": sl_pts,
        "tp_dist_usd": round(tp_dist_usd, 2),
        "tp_pts_maepla": tp_pts,
        "tp_profit_usd": tp_profit_usd,
        "rr_ratio": rr_ratio,
        "min_lot_exceeds_risk": min_exceeds,
        "warning_th": warn_th,
    }
