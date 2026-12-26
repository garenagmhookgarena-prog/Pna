# -*- coding: utf-8 -*-
"""
Execution Router (Hard Air-Gap LIVE vs SIM)
============================================
- โหมด LIVE: ส่งคำสั่งผ่าน LiveMT5Broker (เฉพาะเมื่อมนุษย์กดปุ่มยืนยันเท่านั้น)
- โหมด SIM : ตัดขาดจาก LiveMT5Broker 100% — ส่งทุกคำสั่งเข้า SimPaperBroker เท่านั้น
  (Gate 5 Verification: ในโหมด SIM ห้ามเรียก mt5.order_send แม้แต่ครั้งเดียว!)
"""
from __future__ import annotations

import sys
from typing import Any

from .atr_guard_service import AtrGuardService
from .live_mt5_broker import LiveMT5Broker
from .order_validator import validate_manual_order
from .risk_lot_calculator import calculate_risk_lot
from .sim_paper_broker import SimPaperBroker

sys.dont_write_bytecode = True


class ExecutionRouter:
    def __init__(
        self,
        live_broker: LiveMT5Broker | None = None,
        sim_broker: SimPaperBroker | None = None,
        mode: str = "SIM",
        symbol: str = "XAUUSDm",
    ) -> None:
        self.live_broker = live_broker
        self.sim_broker = sim_broker if sim_broker is not None else SimPaperBroker()
        self.atr_guard = AtrGuardService()
        self.symbol = symbol
        self.mode = "LIVE" if (str(mode).upper() == "LIVE" and live_broker is not None) else "SIM"

    def set_mode(self, mode: str) -> str:
        m = str(mode).upper().strip()
        if m == "LIVE" and self.live_broker is None:
            raise RuntimeError("ไม่สามารถสลับเป็น LIVE ได้: ไม่ได้เชื่อมต่อ LiveMT5Broker")
        self.mode = "LIVE" if m == "LIVE" else "SIM"
        return self.mode

    def _active_broker(self) -> Any:
        if self.mode == "SIM":
            return self.sim_broker
        if self.live_broker is None:
            raise RuntimeError("LiveMT5Broker ไม่พร้อมใช้งาน")
        return self.live_broker

    def get_account_and_positions(self) -> dict[str, Any]:
        snap = self._active_broker().get_account_and_positions(self.symbol)
        # แนบสถานะ ATR Guard รายไม้
        for p in snap.get("positions", []):
            tkt = int(p["ticket"])
            g = self.atr_guard.configs.get(tkt)
            p["atr_guard"] = {
                "atr_tf": g.atr_tf if g else "M15",
                "auto_be_enabled": g.auto_be_enabled if g else False,
                "trail_enabled": g.trail_enabled if g else False,
                "be_triggered": g.be_triggered if g else False,
                "last_atr_usd": g.last_atr_usd if g else 0.0,
                "state_label_th": g.state_label_th if g else "ปิดอยู่",
            }
        snap["mode"] = self.mode
        return snap

    def calc_lot(
        self,
        risk_pct: float | None,
        risk_usd_override: float | None,
        entry_price: float,
        sl_price: float,
        tp_price: float | None,
        symbol_specs: dict[str, Any],
    ) -> dict[str, Any]:
        acct_snap = self.get_account_and_positions()
        equity = float(acct_snap.get("account", {}).get("equity", 10000.0))
        res = calculate_risk_lot(
            equity_or_balance=equity,
            risk_pct=risk_pct,
            risk_usd_override=risk_usd_override,
            entry_price=entry_price,
            sl_price=sl_price,
            tp_price=tp_price,
            symbol_specs=symbol_specs,
        )
        res["equity_used"] = equity
        res["mode"] = self.mode
        return res

    def place_manual_order(
        self,
        order_type: str,
        entry_price: float | None,
        sl_price: float | None,
        tp_price: float | None,
        lot: float,
        bid: float,
        ask: float,
        symbol_specs: dict[str, Any],
        comment: str = "MaePlaV3_Manual",
    ) -> dict[str, Any]:
        ok_val, err_th, eff_entry = validate_manual_order(
            order_type=order_type,
            entry_price=entry_price,
            sl_price=sl_price,
            tp_price=tp_price,
            lot=lot,
            bid=bid,
            ask=ask,
            symbol_specs=symbol_specs,
        )
        if not ok_val:
            return {"ok": False, "error_th": err_th, "mode": self.mode}

        # Hard Air-Gap: ในโหมด SIM ห้ามแตะ self.live_broker โดยเด็ดขาด!
        if self.mode == "SIM":
            return self.sim_broker.place_order(
                symbol=self.symbol,
                order_type=order_type,
                lot=float(lot),
                entry_price=eff_entry,
                sl_price=float(sl_price),
                tp_price=float(tp_price),
                comment=comment,
            )

        assert self.live_broker is not None
        return self.live_broker.place_order(
            symbol=self.symbol,
            order_type=order_type,
            lot=float(lot),
            entry_price=eff_entry,
            sl_price=float(sl_price),
            tp_price=float(tp_price),
            comment=comment,
        )

    def partial_close(self, ticket: int, close_pct: float, symbol_specs: dict[str, Any]) -> dict[str, Any]:
        v_step = float(symbol_specs.get("volume_step", 0.01))
        v_min = float(symbol_specs.get("volume_min", 0.01))
        if self.mode == "SIM":
            return self.sim_broker.partial_close(self.symbol, ticket, close_pct, v_step, v_min)
        assert self.live_broker is not None
        return self.live_broker.partial_close(self.symbol, ticket, close_pct, v_step, v_min)

    def move_to_breakeven(self, ticket: int, be_buffer_usd: float = 0.20) -> dict[str, Any]:
        snap = self.get_account_and_positions()
        pos = next((p for p in snap.get("positions", []) if int(p["ticket"]) == int(ticket)), None)
        if pos is None:
            return {"ok": False, "error_th": f"ไม่พบออเดอร์ #{ticket}"}
        sd = 1 if str(pos["direction"]).upper() == "BUY" else -1
        be_sl = round(float(pos["open_price"]) + sd * float(be_buffer_usd), 2)
        return self.modify_sl_tp(ticket=ticket, sl_price=be_sl, tp_price=float(pos["tp"]))

    def modify_sl_tp(self, ticket: int, sl_price: float, tp_price: float | None = None) -> dict[str, Any]:
        if self.mode == "SIM":
            return self.sim_broker.modify_sl_tp(ticket, sl_price, tp_price)
        assert self.live_broker is not None
        return self.live_broker.modify_sl_tp(ticket, sl_price, tp_price)

    def tick_atr_guard(
        self,
        bars_map: dict[str, dict[str, Any]],
        as_of_close_ts: int,
        bid: float,
        ask: float,
    ) -> list[dict[str, Any]]:
        snap = self.get_account_and_positions()
        positions = snap.get("positions", [])
        if not positions:
            return []
        return self.atr_guard.evaluate_positions(
            positions=positions,
            bars_map=bars_map,
            as_of_close_ts=as_of_close_ts,
            bid=bid,
            ask=ask,
            modify_callback=self.modify_sl_tp,
        )
