# -*- coding: utf-8 -*-
"""
Live MT5 Broker (Human-in-the-Loop Only)
========================================
- ส่งคำสั่งเข้า MT5 ผ่าน MT5GatewayWorker (Single-Thread Affinity)
- รองรับ: BUY / SELL / BUY_LIMIT / SELL_LIMIT, Partial Close, Modify SL/TP, Breakeven
"""
from __future__ import annotations

import math
import sys
from typing import Any

sys.dont_write_bytecode = True


class LiveMT5Broker:
    def __init__(self, mt5_worker: Any) -> None:
        self.worker = mt5_worker

    def get_account_and_positions(self, symbol: str) -> dict[str, Any]:
        return self.worker.get_account_and_positions(symbol)

    def place_order(
        self,
        symbol: str,
        order_type: str,
        lot: float,
        entry_price: float,
        sl_price: float,
        tp_price: float,
        comment: str = "MaePlaV3_Manual",
    ) -> dict[str, Any]:
        return self.worker.place_manual_order(
            symbol=symbol,
            order_type=order_type,
            lot=float(lot),
            entry_price=float(entry_price),
            sl_price=float(sl_price),
            tp_price=float(tp_price),
            comment=comment,
        )

    def modify_sl_tp(self, ticket: int, sl_price: float, tp_price: float | None = None) -> dict[str, Any]:
        return self.worker.modify_position_sl_tp(ticket=int(ticket), sl_price=float(sl_price), tp_price=tp_price)

    def partial_close(self, symbol: str, ticket: int, close_pct: float, volume_step: float = 0.01, volume_min: float = 0.01) -> dict[str, Any]:
        snap = self.worker.get_account_and_positions(symbol)
        pos = next((p for p in snap.get("positions", []) if int(p["ticket"]) == int(ticket)), None)
        if pos is None:
            return {"ok": False, "error_th": f"ไม่พบออเดอร์ #{ticket}"}
        cur_vol = float(pos["volume"])
        pct = max(0.01, min(100.0, float(close_pct)))
        if pct >= 99.9:
            target_vol = cur_vol
        else:
            raw_v = cur_vol * (pct / 100.0)
            target_vol = round(max(volume_min, math.floor(raw_v / volume_step) * volume_step), 2)
            target_vol = min(target_vol, cur_vol)
        return self.worker.close_position_volume(symbol=symbol, ticket=int(ticket), volume=target_vol)
