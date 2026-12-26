# -*- coding: utf-8 -*-
"""
SIM Paper Broker (100% Air-Gapped from MetaTrader 5)
====================================================
- จำลองบัญชีเทรด, Market/Limit Orders, SL/TP Intrabar Match, Partial Close, Modify SL/TP
- ห้าม import หรือเรียกใช้ MetaTrader5 โดยเด็ดขาด!
"""
from __future__ import annotations

import math
import sys
from typing import Any

sys.dont_write_bytecode = True


class SimPaperBroker:
    def __init__(self, initial_balance: float = 10000.0, tick_size: float = 0.01, tick_value: float = 1.0) -> None:
        self.initial_balance = float(initial_balance)
        self.balance = float(initial_balance)
        self.tick_size = float(tick_size)
        self.tick_value = float(tick_value)
        self._next_ticket = 900001
        self.positions: list[dict[str, Any]] = []
        self.pending_orders: list[dict[str, Any]] = []
        self.closed_history: list[dict[str, Any]] = []
        self.last_bid: float = 3600.0
        self.last_ask: float = 3600.20

    def reset(self, initial_balance: float | None = None) -> None:
        if initial_balance is not None:
            self.initial_balance = float(initial_balance)
        self.balance = self.initial_balance
        self._next_ticket = 900001
        self.positions.clear()
        self.pending_orders.clear()
        self.closed_history.clear()

    def _calc_pnl(self, direction: str, entry_px: float, cur_px: float, volume: float) -> float:
        sd = 1 if direction == "BUY" else -1
        diff = (cur_px - entry_px) * sd
        return round((diff / max(self.tick_size, 1e-9)) * self.tick_value * volume, 2)

    def on_price_update(self, bid: float, ask: float, bar_high: float | None = None, bar_low: float | None = None, ts: int = 0) -> None:
        self.last_bid = float(bid)
        self.last_ask = float(ask)
        lo_chk = float(bar_low) if bar_low is not None else min(bid, ask)
        hi_chk = float(bar_high) if bar_high is not None else max(bid, ask)

        # 1) ตรวจจับคู่ Pending Limit Orders (Causal: ใช้ราคาแท่ง/Tick ปัจจุบันเท่านั้น)
        still_pending: list[dict[str, Any]] = []
        for ord_item in self.pending_orders:
            ep = float(ord_item["entry_price"])
            ot = ord_item["order_type"]
            triggered = (ot == "BUY_LIMIT" and lo_chk <= ep) or (ot == "SELL_LIMIT" and hi_chk >= ep)
            if triggered:
                direction = "BUY" if ot == "BUY_LIMIT" else "SELL"
                self.positions.append({
                    "ticket": ord_item["ticket"],
                    "symbol": ord_item["symbol"],
                    "direction": direction,
                    "volume": float(ord_item["volume"]),
                    "open_price": round(ep, 2),
                    "sl": float(ord_item["sl"]),
                    "tp": float(ord_item["tp"]),
                    "open_ts": int(ts),
                    "comment": ord_item.get("comment", "SIM_LIMIT"),
                })
            else:
                still_pending.append(ord_item)
        self.pending_orders = still_pending

        # 2) ตรวจ SL-First แล้วค่อย TP สำหรับออเดอร์ที่เปิดอยู่
        still_open: list[dict[str, Any]] = []
        for pos in self.positions:
            d = pos["direction"]
            sl = float(pos["sl"])
            tp = float(pos["tp"])
            hit_sl = (sl > 0) and ((lo_chk <= sl) if d == "BUY" else (hi_chk >= sl))
            hit_tp = (tp > 0) and ((hi_chk >= tp) if d == "BUY" else (lo_chk <= tp))
            if hit_sl or hit_tp:
                exit_px = sl if hit_sl else tp
                reason = "SL" if hit_sl else "TP"
                pnl = self._calc_pnl(d, float(pos["open_price"]), exit_px, float(pos["volume"]))
                self.balance = round(self.balance + pnl, 2)
                self.closed_history.append({
                    **pos,
                    "close_price": round(exit_px, 2),
                    "close_ts": int(ts),
                    "profit_usd": pnl,
                    "close_reason": reason,
                })
            else:
                still_open.append(pos)
        self.positions = still_open

    def get_account_and_positions(self, symbol: str) -> dict[str, Any]:
        enriched: list[dict[str, Any]] = []
        floating = 0.0
        for p in self.positions:
            cur_px = self.last_bid if p["direction"] == "BUY" else self.last_ask
            pnl = self._calc_pnl(p["direction"], float(p["open_price"]), cur_px, float(p["volume"]))
            floating += pnl
            pts = int(round(((cur_px - float(p["open_price"])) * (1 if p["direction"] == "BUY" else -1)) * 100.0))
            enriched.append({
                **p,
                "current_price": round(cur_px, 2),
                "profit_usd": pnl,
                "profit_pts_maepla": pts,
            })
        equity = round(self.balance + floating, 2)
        return {
            "mode": "SIM",
            "account": {
                "balance": round(self.balance, 2),
                "equity": equity,
                "free_margin": round(max(0.0, equity - len(enriched) * 100.0), 2),
                "margin_level": 9999.0,
            },
            "positions": enriched,
            "pending_orders": list(self.pending_orders),
            "closed_history": self.closed_history[-50:],
        }

    def place_order(
        self,
        symbol: str,
        order_type: str,
        lot: float,
        entry_price: float,
        sl_price: float,
        tp_price: float,
        comment: str = "SIM_Manual",
    ) -> dict[str, Any]:
        tkt = self._next_ticket
        self._next_ticket += 1
        otype = order_type.upper()
        if otype in ("BUY", "SELL"):
            pos = {
                "ticket": tkt,
                "symbol": symbol,
                "direction": otype,
                "volume": round(float(lot), 2),
                "open_price": round(float(entry_price), 2),
                "sl": round(float(sl_price), 2),
                "tp": round(float(tp_price), 2),
                "open_ts": 0,
                "comment": comment,
            }
            self.positions.append(pos)
            return {"ok": True, "ticket": tkt, "mode": "SIM", "status": "FILLED", "position": pos}

        pend = {
            "ticket": tkt,
            "symbol": symbol,
            "order_type": otype,
            "volume": round(float(lot), 2),
            "entry_price": round(float(entry_price), 2),
            "sl": round(float(sl_price), 2),
            "tp": round(float(tp_price), 2),
            "comment": comment,
        }
        self.pending_orders.append(pend)
        return {"ok": True, "ticket": tkt, "mode": "SIM", "status": "PENDING", "order": pend}

    def modify_sl_tp(self, ticket: int, sl_price: float, tp_price: float | None = None) -> dict[str, Any]:
        for p in self.positions:
            if int(p["ticket"]) == int(ticket):
                p["sl"] = round(float(sl_price), 2)
                if tp_price is not None:
                    p["tp"] = round(float(tp_price), 2)
                return {"ok": True, "ticket": int(ticket), "sl": p["sl"], "tp": p["tp"], "mode": "SIM"}
        return {"ok": False, "error_th": f"ไม่พบออเดอร์ SIM #{ticket}"}

    def partial_close(self, symbol: str, ticket: int, close_pct: float, volume_step: float = 0.01, volume_min: float = 0.01) -> dict[str, Any]:
        for idx, p in enumerate(self.positions):
            if int(p["ticket"]) != int(ticket):
                continue
            cur_vol = float(p["volume"])
            pct = max(0.01, min(100.0, float(close_pct)))
            if pct >= 99.9 or cur_vol <= volume_min + 1e-9:
                close_vol = cur_vol
            else:
                close_vol = round(max(volume_min, math.floor(cur_vol * (pct / 100.0) / volume_step) * volume_step), 2)
                close_vol = min(close_vol, cur_vol)

            cur_px = self.last_bid if p["direction"] == "BUY" else self.last_ask
            pnl = self._calc_pnl(p["direction"], float(p["open_price"]), cur_px, close_vol)
            self.balance = round(self.balance + pnl, 2)
            rem = round(cur_vol - close_vol, 2)
            self.closed_history.append({
                **p,
                "volume": close_vol,
                "close_price": round(cur_px, 2),
                "profit_usd": pnl,
                "close_reason": f"PARTIAL_{int(round(pct))}PCT" if rem > 0 else "MANUAL_CLOSE",
            })
            if rem <= 1e-9:
                self.positions.pop(idx)
            else:
                p["volume"] = rem
            return {"ok": True, "ticket": int(ticket), "closed_volume": close_vol, "remaining_volume": max(0.0, rem), "realized_usd": pnl, "mode": "SIM"}
        return {"ok": False, "error_th": f"ไม่พบออเดอร์ SIM #{ticket}"}

    def cancel_pending(self, ticket: int) -> dict[str, Any]:
        for idx, o in enumerate(self.pending_orders):
            if int(o["ticket"]) == int(ticket):
                self.pending_orders.pop(idx)
                return {"ok": True, "ticket": int(ticket), "mode": "SIM"}
        return {"ok": False, "error_th": f"ไม่พบคำสั่ง Pending #{ticket}"}
