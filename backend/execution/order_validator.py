# -*- coding: utf-8 -*-
"""
Zero-Naked-Order Validator (Mandatory SL & TP Safety Contract)
==============================================================
- บังคับต้องมีทั้ง SL และ TP ถูกต้องตามฝั่งทุกไม้ (BUY / SELL / BUY_LIMIT / SELL_LIMIT)
- ห้ามยิงไม้ไร้ SL เด็ดขาด 100%!
"""
from __future__ import annotations

import sys
from typing import Any

sys.dont_write_bytecode = True

VALID_ORDER_TYPES = ("BUY", "SELL", "BUY_LIMIT", "SELL_LIMIT")


def validate_manual_order(
    order_type: str,
    entry_price: float | None,
    sl_price: float | None,
    tp_price: float | None,
    lot: float,
    bid: float,
    ask: float,
    symbol_specs: dict[str, Any],
) -> tuple[bool, str, float]:
    otype = str(order_type or "").upper().strip()
    if otype not in VALID_ORDER_TYPES:
        return False, f"ชนิดคำสั่งไม่ถูกต้อง: {order_type} (รองรับเฉพาะ {VALID_ORDER_TYPES})", 0.0

    if sl_price is None or float(sl_price) <= 0.0:
        return False, "ห้ามส่งคำสั่งไร้ SL! กรุณาวางเส้น Stop Loss ก่อนส่งออเดอร์", 0.0
    if tp_price is None or float(tp_price) <= 0.0:
        return False, "บังคับต้องระบุ TP! กรุณาวางเส้น Take Profit ก่อนส่งออเดอร์", 0.0

    sl = float(sl_price)
    tp = float(tp_price)
    v_min = float(symbol_specs.get("volume_min", 0.01))
    v_max = float(symbol_specs.get("volume_max", 100.0))
    if float(lot) < v_min - 1e-9 or float(lot) > v_max + 1e-9:
        return False, f"ขนาด Lot ({lot}) อยู่นอกช่วงอนุญาต [{v_min}, {v_max}]", 0.0

    point = max(float(symbol_specs.get("point", 0.01)), 1e-6)
    stops_level_pts = float(symbol_specs.get("trade_stops_level", 0))
    min_stop_dist = max(stops_level_pts * point, 0.10)

    if otype == "BUY":
        eff_entry = float(ask)
        if sl >= eff_entry - min_stop_dist:
            return False, f"ฝั่ง BUY ต้องตั้ง SL ({sl:.2f}) ต่ำกว่าราคาเข้า Ask ({eff_entry:.2f}) อย่างน้อย ${min_stop_dist:.2f}", eff_entry
        if tp <= eff_entry + min_stop_dist:
            return False, f"ฝั่ง BUY ต้องตั้ง TP ({tp:.2f}) สูงกว่าราคาเข้า Ask ({eff_entry:.2f}) อย่างน้อย ${min_stop_dist:.2f}", eff_entry
    elif otype == "SELL":
        eff_entry = float(bid)
        if sl <= eff_entry + min_stop_dist:
            return False, f"ฝั่ง SELL ต้องตั้ง SL ({sl:.2f}) สูงกว่าราคาเข้า Bid ({eff_entry:.2f}) อย่างน้อย ${min_stop_dist:.2f}", eff_entry
        if tp >= eff_entry - min_stop_dist:
            return False, f"ฝั่ง SELL ต้องตั้ง TP ({tp:.2f}) ต่ำกว่าราคาเข้า Bid ({eff_entry:.2f}) อย่างน้อย ${min_stop_dist:.2f}", eff_entry
    elif otype == "BUY_LIMIT":
        if entry_price is None or float(entry_price) <= 0.0:
            return False, "BUY LIMIT ต้องระบุราคาเข้าที่ชัดเจน", 0.0
        eff_entry = float(entry_price)
        if eff_entry >= float(ask) - min_stop_dist:
            return False, f"BUY LIMIT ต้องตั้งราคาเข้า ({eff_entry:.2f}) ต่ำกว่าราคา Ask ปัจจุบัน ({ask:.2f})", eff_entry
        if sl >= eff_entry - min_stop_dist:
            return False, f"BUY LIMIT ต้องตั้ง SL ({sl:.2f}) ต่ำกว่าราคาเข้า ({eff_entry:.2f})", eff_entry
        if tp <= eff_entry + min_stop_dist:
            return False, f"BUY LIMIT ต้องตั้ง TP ({tp:.2f}) สูงกว่าราคาเข้า ({eff_entry:.2f})", eff_entry
    else:  # SELL_LIMIT
        if entry_price is None or float(entry_price) <= 0.0:
            return False, "SELL LIMIT ต้องระบุราคาเข้าที่ชัดเจน", 0.0
        eff_entry = float(entry_price)
        if eff_entry <= float(bid) + min_stop_dist:
            return False, f"SELL LIMIT ต้องตั้งราคาเข้า ({eff_entry:.2f}) สูงกว่าราคา Bid ปัจจุบัน ({bid:.2f})", eff_entry
        if sl <= eff_entry + min_stop_dist:
            return False, f"SELL LIMIT ต้องตั้ง SL ({sl:.2f}) สูงกว่าราคาเข้า ({eff_entry:.2f})", eff_entry
        if tp >= eff_entry - min_stop_dist:
            return False, f"SELL LIMIT ต้องตั้ง TP ({tp:.2f}) ต่ำกว่าราคาเข้า ({eff_entry:.2f})", eff_entry

    return True, "", round(eff_entry, 2)
