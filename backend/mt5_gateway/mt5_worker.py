r"""
MT5GatewayWorker — Single-Thread Affinity Worker + Self-Healing Auto-Reconnect Watchdog
=======================================================================================
หลักวิศวกรรม:
  1. ไลบรารี MetaTrader5 C-API บน Windows ไม่รองรับการเรียกข้าม Thread พร้อมกัน
     -> ทุกคำสั่ง MT5 (initialize, copy_rates_from_pos, symbol_info_tick, account_info, positions_get, order_send)
        ต้องวิ่งผ่านคิวของ Dedicated Worker Thread เดียวเท่านั้น!
  2. Self-Healing Auto-Reconnect Watchdog:
     - ตรวจสุขภาพการเชื่อมต่อ MT5 ต่อเนื่อง (terminal_info() + symbol_info_tick())
     - หาก MT5 หลุด/รีสตาร์ท/เปลี่ยนบัญชี -> ทำ Auto-Reconnect แบบ Exponential Backoff (1s -> 2s -> 4s -> max 15s)
       และโหลดแท่งทั้ง 10 TFs กลับเข้า MultiTFRingBuffer อัตโนมัติโดยโปรแกรมไม่แครช!
     - หากเปิดเครื่องตอนไม่มี MT5 หรือยังไม่ล็อกอิน -> Fallback ใช้ Offline Disk Cache (NPZ) ทันทีให้เปิด UI และเล่น SIM Replay ได้ 100%!
  3. รองรับคำสั่งส่งออเดอร์เฉพาะเมื่อเรียกผ่าน invoke_mt5() จาก LiveMT5Broker (Human-in-the-Loop เท่านั้น)
"""
from __future__ import annotations

import queue
import sys
import threading
import time
from concurrent.futures import Future
from pathlib import Path
from typing import Any, Callable

from backend.core.master_guard import verify_master_engine_integrity
from backend.core.models_dto import CandleDTO, ConnectionHealthDTO, SymbolSpecsDTO
from backend.core.timeframes import ALL_TIMEFRAMES, TF_BY_CODE, get_mt5_timeframe_const, normalize_tf
from backend.mt5_gateway.bar_ring_buffer import MultiTFRingBuffer, rates_structured_to_bars
from backend.mt5_gateway.symbol_specs import default_xauusd_specs, fetch_symbol_specs_from_mt5

sys.dont_write_bytecode = True


class MT5GatewayWorker:
    """Dedicated Single-Thread MT5 Gateway พร้อม 10-TF RingBuffer และ Self-Healing Watchdog"""

    def __init__(
        self,
        symbol: str = "XAUUSDm",
        symbol_fallbacks: tuple[str, ...] = ("XAUUSDm", "XAUUSD", "GOLD"),
        cache_dir: Path | str | None = None,
        health_check_interval_sec: float = 2.0,
        reconnect_base_sec: float = 1.0,
        reconnect_max_sec: float = 15.0,
        mt5_module_override: Any | None = None,
        auto_connect: bool = True,
    ) -> None:
        self.requested_symbol = symbol
        self.active_symbol = symbol
        self.symbol_fallbacks = symbol_fallbacks
        self.ring_buffer = MultiTFRingBuffer(cache_dir=cache_dir)
        self.health_check_interval_sec = float(health_check_interval_sec)
        self.reconnect_base_sec = float(reconnect_base_sec)
        self.reconnect_max_sec = float(reconnect_max_sec)
        self._mt5_override = mt5_module_override
        self._auto_connect = bool(auto_connect)

        self._cmd_q: queue.Queue[tuple[Callable[[Any], Any], Future[Any]] | None] = queue.Queue()
        self._stop_evt = threading.Event()
        self._thread: threading.Thread | None = None
        self._state_lock = threading.RLock()

        # สถานะสุขภาพและข้อมูลล่าสุด
        self._connected: bool = False
        self._source: str = "OFFLINE_CACHE"
        self._reconnect_attempts: int = 0
        self._next_reconnect_mono: float = 0.0
        self._last_health_mono: float = 0.0
        self._last_error_th: str = ""
        self._last_tick_ts_utc: int = 0
        self._last_sync_latency_ms: float = 0.0
        self._active_view_tf: str = "M5"
        self._specs: SymbolSpecsDTO = default_xauusd_specs(symbol)
        self._account: dict[str, float] = {"balance": 10000.0, "equity": 10000.0, "free_margin": 10000.0, "margin": 0.0, "profit": 0.0}
        self._on_bar_closed_cb: Callable[[str, int], None] | None = None

        # ตรวจ Master Guard ตอนสร้าง Gateway
        rep = verify_master_engine_integrity(raise_on_mismatch=False)
        self._master_sha_verified = rep.ok
        self._master_junk_count = rep.master_junk_count

    def set_bar_closed_callback(self, cb: Callable[[str, int], None] | None) -> None:
        self._on_bar_closed_cb = cb

    def set_active_view_tf(self, tf: str) -> None:
        tf_norm = normalize_tf(tf)
        with self._state_lock:
            self._active_view_tf = tf_norm

    def start(self, wait_initial_sync_sec: float = 8.0) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_evt.clear()
        ready_evt = threading.Event()
        self._thread = threading.Thread(
            target=self._run_loop,
            args=(ready_evt,),
            name="MT5GatewaySingleThread",
            daemon=True,
        )
        self._thread.start()
        ready_evt.wait(timeout=wait_initial_sync_sec)

    def stop(self) -> None:
        self._stop_evt.set()
        self._cmd_q.put(None)
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=3.0)
        self._thread = None

    def invoke_mt5(self, fn: Callable[[Any], Any], timeout_sec: float = 10.0) -> Any:
        """
        ส่งฟังก์ชันเข้าไปรันใน MT5 Single-Thread เท่านั้น (รับพารามิเตอร์ mt5_module)
        ใช้สำหรับ LiveMT5Broker / การดึงข้อมูลพิเศษอย่างปลอดภัย 100%
        """
        if self._thread is None or not self._thread.is_alive():
            raise RuntimeError("MT5GatewayWorker ยังไม่ได้ start()")
        fut: Future[Any] = Future()
        self._cmd_q.put((fn, fut))
        return fut.result(timeout=timeout_sec)

    def get_specs(self) -> SymbolSpecsDTO:
        with self._state_lock:
            return self._specs

    def get_account_info(self) -> dict[str, float]:
        with self._state_lock:
            return dict(self._account)

    def get_health(self, mode: str = "LIVE") -> ConnectionHealthDTO:
        with self._state_lock:
            src = "SIM_REPLAY" if mode == "SIM" else self._source
            return ConnectionHealthDTO(
                connected=self._connected,
                mode=mode,
                source=src,
                symbol=self.active_symbol,
                reconnect_attempts=self._reconnect_attempts,
                last_error_th=self._last_error_th,
                last_tick_ts_utc=self._last_tick_ts_utc,
                last_sync_latency_ms=round(self._last_sync_latency_ms, 2),
                master_sha_verified=self._master_sha_verified,
                master_junk_count=self._master_junk_count,
                healthy=(self._connected or len(self.ring_buffer.get_closed_bars("M5")["ts"]) > 0),
            )

    def force_reconnect_now(self) -> bool:
        """สั่งให้ Worker ตรวจและเชื่อม MT5 ใหม่ทันที (ใช้ทดสอบ Self-Healing ได้ด้วย)"""
        def _do(mt5_mod: Any) -> bool:
            return self._attempt_connect_and_full_sync(mt5_mod)
        return bool(self.invoke_mt5(_do, timeout_sec=12.0))

    # -------------------------------------------------------------------------
    # Compatibility & Human-in-the-Loop Trade API สำหรับ routes.py & LiveMT5Broker
    # -------------------------------------------------------------------------
    def is_connected(self) -> bool:
        with self._state_lock:
            return bool(self._connected)

    def ensure_connected(self) -> bool:
        if self.is_connected():
            return True
        if self._thread is None or not self._thread.is_alive():
            self.start()
            return self.is_connected()
        return self.force_reconnect_now()

    def get_symbol_specs(self, symbol: str | None = None) -> dict[str, Any]:
        s = self.get_specs()
        return {
            "symbol": symbol or s.symbol,
            "digits": s.digits,
            "point": s.point,
            "trade_tick_size": s.tick_size,
            "trade_tick_value": s.tick_value,
            "contract_size": s.contract_size,
            "volume_min": s.volume_min,
            "volume_max": s.volume_max,
            "volume_step": s.volume_step,
            "trade_stops_level": s.stops_level_pts,
            "stops_level_usd": s.stops_level_usd,
            "bid": s.bid,
            "ask": s.ask,
            "spread": s.spread_maepla_pts,
            "spread_usd": s.spread_usd,
            "is_live_mt5": s.is_live_mt5,
        }

    def get_forming_bar(self, symbol: str | None = None, tf: str = "M5") -> dict[str, Any] | None:
        fb = self.ring_buffer.get_forming_bar(tf)
        if fb is None:
            return None
        return {
            "time": int(fb.time),
            "open": round(float(fb.open), 2),
            "high": round(float(fb.high), 2),
            "low": round(float(fb.low), 2),
            "close": round(float(fb.close), 2),
            "volume": int(fb.volume),
        }

    def get_latest_tick(self, symbol: str | None = None) -> dict[str, Any]:
        with self._state_lock:
            s = self._specs
            ts_u = self._last_tick_ts_utc
            vtf = self._active_view_tf
        return {
            "symbol": symbol or s.symbol,
            "bid": s.bid,
            "ask": s.ask,
            "spread_usd": s.spread_usd,
            "spread_maepla_pts": s.spread_maepla_pts,
            "ts_utc": ts_u,
            "forming_bar": self.get_forming_bar(symbol, vtf),
        }

    def get_account_and_positions(self, symbol: str | None = None) -> dict[str, Any]:
        sym = symbol or self.active_symbol
        if not self.is_connected() or self._thread is None or not self._thread.is_alive():
            return {"account": self.get_account_info(), "positions": [], "pending_orders": []}

        def _fetch(mt5_mod: Any) -> dict[str, Any]:
            if mt5_mod is None:
                return {"account": self.get_account_info(), "positions": [], "pending_orders": []}
            acc = mt5_mod.account_info()
            acc_d = {
                "balance": round(float(acc.balance), 2),
                "equity": round(float(acc.equity), 2),
                "free_margin": round(float(acc.margin_free), 2),
                "margin": round(float(acc.margin), 2),
                "profit": round(float(acc.profit), 2),
            } if acc is not None else self.get_account_info()

            pos_raw = mt5_mod.positions_get(symbol=sym) or ()
            positions = []
            for p in pos_raw:
                is_buy = int(getattr(p, "type", 0)) == 0
                op_px = float(getattr(p, "price_open", 0.0))
                cur_px = float(getattr(p, "price_current", op_px))
                pnl_pts = int(round(((cur_px - op_px) if is_buy else (op_px - cur_px)) * 100.0))
                positions.append({
                    "ticket": int(p.ticket),
                    "symbol": str(p.symbol),
                    "side": "BUY" if is_buy else "SELL",
                    "volume": round(float(p.volume), 2),
                    "entry_price": round(op_px, 2),
                    "current_price": round(cur_px, 2),
                    "sl": round(float(getattr(p, "sl", 0.0)), 2),
                    "tp": round(float(getattr(p, "tp", 0.0)), 2),
                    "profit_usd": round(float(getattr(p, "profit", 0.0)), 2),
                    "profit_pts": pnl_pts,
                    "open_time": int(getattr(p, "time", 0)),
                    "comment": str(getattr(p, "comment", "")),
                })

            ord_raw = mt5_mod.orders_get(symbol=sym) or ()
            pending = []
            for o in ord_raw:
                otype = int(getattr(o, "type", 0))
                type_lbl = "BUY_LIMIT" if otype == 2 else ("SELL_LIMIT" if otype == 3 else f"PENDING_{otype}")
                pending.append({
                    "ticket": int(o.ticket),
                    "symbol": str(o.symbol),
                    "order_type": type_lbl,
                    "volume": round(float(o.volume_current), 2),
                    "entry_price": round(float(o.price_open), 2),
                    "sl": round(float(getattr(o, "sl", 0.0)), 2),
                    "tp": round(float(getattr(o, "tp", 0.0)), 2),
                    "comment": str(getattr(o, "comment", "")),
                })
            return {"account": acc_d, "positions": positions, "pending_orders": pending}

        try:
            return self.invoke_mt5(_fetch, timeout_sec=5.0)
        except Exception:
            return {"account": self.get_account_info(), "positions": [], "pending_orders": []}

    def place_manual_order(
        self,
        symbol: str,
        order_type: str,
        lot: float,
        entry_price: float,
        sl_price: float,
        tp_price: float,
        comment: str = "MaePlaV3_Manual",
    ) -> dict[str, Any]:
        """ส่งคำสั่งเทรดมือผ่าน MT5 Single-Thread (เรียกจาก LiveMT5Broker เท่านั้น!)"""
        if not self.is_connected():
            return {"ok": False, "error_th": "MT5 ยังไม่ได้เชื่อมต่อ ไม่สามารถส่งคำสั่งจริงได้"}

        def _send(mt5_mod: Any) -> dict[str, Any]:
            ot = str(order_type).upper()
            tick = mt5_mod.symbol_info_tick(symbol)
            if tick is None:
                return {"ok": False, "error_th": f"อ่านราคาสด {symbol} ไม่ได้"}
            if ot == "BUY":
                action, mt_type, px = mt5_mod.TRADE_ACTION_DEAL, mt5_mod.ORDER_TYPE_BUY, float(tick.ask)
            elif ot == "SELL":
                action, mt_type, px = mt5_mod.TRADE_ACTION_DEAL, mt5_mod.ORDER_TYPE_SELL, float(tick.bid)
            elif ot == "BUY_LIMIT":
                action, mt_type, px = mt5_mod.TRADE_ACTION_PENDING, mt5_mod.ORDER_TYPE_BUY_LIMIT, float(entry_price)
            elif ot == "SELL_LIMIT":
                action, mt_type, px = mt5_mod.TRADE_ACTION_PENDING, mt5_mod.ORDER_TYPE_SELL_LIMIT, float(entry_price)
            else:
                return {"ok": False, "error_th": f"ไม่รองรับชนิดคำสั่ง {order_type}"}

            req = {
                "action": action,
                "symbol": symbol,
                "volume": round(float(lot), 2),
                "type": mt_type,
                "price": round(px, 2),
                "sl": round(float(sl_price), 2),
                "tp": round(float(tp_price), 2),
                "deviation": 30,
                "magic": 20260303,
                "comment": str(comment)[:31],
                "type_time": mt5_mod.ORDER_TIME_GTC,
                "type_filling": mt5_mod.ORDER_FILLING_IOC,
            }
            res = mt5_mod.order_send(req)
            if res is None:
                return {"ok": False, "error_th": f"order_send คืนค่า None ({mt5_mod.last_error()})"}
            ok = int(res.retcode) in (mt5_mod.TRADE_RETCODE_DONE, mt5_mod.TRADE_RETCODE_PLACED)
            return {
                "ok": ok,
                "ticket": int(getattr(res, "order", 0) or getattr(res, "deal", 0)),
                "retcode": int(res.retcode),
                "price": round(float(getattr(res, "price", px)), 2),
                "comment": str(getattr(res, "comment", "")),
                "error_th": "" if ok else f"MT5 ปฏิเสธคำสั่ง (retcode={res.retcode}: {getattr(res, 'comment', '')})",
            }

        return self.invoke_mt5(_send, timeout_sec=8.0)

    def modify_position_sl_tp(self, ticket: int, sl_price: float, tp_price: float | None = None) -> dict[str, Any]:
        if not self.is_connected():
            return {"ok": False, "error_th": "MT5 ยังไม่ได้เชื่อมต่อ"}

        def _mod(mt5_mod: Any) -> dict[str, Any]:
            pos_list = mt5_mod.positions_get(ticket=int(ticket))
            if not pos_list:
                return {"ok": False, "error_th": f"ไม่พบออเดอร์ #{ticket}"}
            p = pos_list[0]
            new_tp = float(p.tp) if tp_price is None else float(tp_price)
            req = {
                "action": mt5_mod.TRADE_ACTION_SLTP,
                "position": int(ticket),
                "symbol": str(p.symbol),
                "sl": round(float(sl_price), 2),
                "tp": round(new_tp, 2),
            }
            res = mt5_mod.order_send(req)
            if res is None:
                return {"ok": False, "error_th": f"แก้ SL/TP ไม่สำเร็จ ({mt5_mod.last_error()})"}
            ok = int(res.retcode) == mt5_mod.TRADE_RETCODE_DONE
            return {"ok": ok, "ticket": int(ticket), "sl": round(float(sl_price), 2), "tp": round(new_tp, 2), "retcode": int(res.retcode), "error_th": "" if ok else f"retcode={res.retcode}"}

        return self.invoke_mt5(_mod, timeout_sec=8.0)

    def close_position_volume(self, symbol: str, ticket: int, volume: float) -> dict[str, Any]:
        if not self.is_connected():
            return {"ok": False, "error_th": "MT5 ยังไม่ได้เชื่อมต่อ"}

        def _close(mt5_mod: Any) -> dict[str, Any]:
            pos_list = mt5_mod.positions_get(ticket=int(ticket))
            if not pos_list:
                return {"ok": False, "error_th": f"ไม่พบออเดอร์ #{ticket}"}
            p = pos_list[0]
            is_buy = int(p.type) == 0
            tick = mt5_mod.symbol_info_tick(symbol)
            if tick is None:
                return {"ok": False, "error_th": f"อ่านราคาสด {symbol} ไม่ได้"}
            req = {
                "action": mt5_mod.TRADE_ACTION_DEAL,
                "position": int(ticket),
                "symbol": symbol,
                "volume": round(min(float(volume), float(p.volume)), 2),
                "type": mt5_mod.ORDER_TYPE_SELL if is_buy else mt5_mod.ORDER_TYPE_BUY,
                "price": round(float(tick.bid if is_buy else tick.ask), 2),
                "deviation": 30,
                "magic": 20260303,
                "comment": "MaePlaV3_PartialClose",
                "type_time": mt5_mod.ORDER_TIME_GTC,
                "type_filling": mt5_mod.ORDER_FILLING_IOC,
            }
            res = mt5_mod.order_send(req)
            if res is None:
                return {"ok": False, "error_th": f"แบ่งปิดไม่สำเร็จ ({mt5_mod.last_error()})"}
            ok = int(res.retcode) == mt5_mod.TRADE_RETCODE_DONE
            return {"ok": ok, "ticket": int(ticket), "closed_volume": req["volume"], "retcode": int(res.retcode), "error_th": "" if ok else f"retcode={res.retcode}"}

        return self.invoke_mt5(_close, timeout_sec=8.0)

    # -------------------------------------------------------------------------
    # Internal Single-Thread Event Loop
    # -------------------------------------------------------------------------
    def _import_mt5(self) -> Any | None:
        if self._mt5_override is not None:
            return self._mt5_override
        try:
            import MetaTrader5 as mt5  # type: ignore
            return mt5
        except Exception as exc:
            with self._state_lock:
                self._last_error_th = f"ไม่พบแพ็กเกจ MetaTrader5 ({exc})"
            return None

    def _run_loop(self, ready_evt: threading.Event) -> None:
        mt5 = self._import_mt5()
        if self._auto_connect and mt5 is not None:
            ok = self._attempt_connect_and_full_sync(mt5)
            if not ok:
                self._try_load_offline_cache()
        else:
            self._try_load_offline_cache()
        ready_evt.set()

        while not self._stop_evt.is_set():
            # 1) รับคำสั่งจากคิวแบบ non-blocking สั้นๆ (~40ms) เพื่อรักษาจังหวะ 25fps/50ms tick poll
            try:
                item = self._cmd_q.get(timeout=0.04)
                if item is None:
                    break
                fn, fut = item
                try:
                    res = fn(mt5)
                    if not fut.done():
                        fut.set_result(res)
                except Exception as exc:
                    if not fut.done():
                        fut.set_exception(exc)
            except queue.Empty:
                pass

            if not self._auto_connect or mt5 is None:
                continue

            now_m = time.monotonic()
            # 2) Self-Healing Watchdog: หากหลุดการเชื่อมต่อ -> ลองเชื่อมใหม่ตาม exponential backoff
            if not self._connected:
                if now_m >= self._next_reconnect_mono:
                    self._attempt_connect_and_full_sync(mt5)
                continue

            # 3) Fast Tick + Forming Bar Poll
            try:
                self._poll_live_tick_and_bars(mt5)
            except Exception as exc:
                self._mark_disconnected(f"การดึงข้อมูลสดจาก MT5 ขัดข้อง: {exc}")
                continue

            # 4) Periodic Health Check (ทุก health_check_interval_sec)
            if (now_m - self._last_health_mono) >= self.health_check_interval_sec:
                self._last_health_mono = now_m
                t_info = mt5.terminal_info()
                if t_info is None or not getattr(t_info, "connected", True):
                    self._mark_disconnected("MT5 Terminal ขาดการเชื่อมต่อเซิร์ฟเวอร์ — กำลังเชื่อมใหม่อัตโนมัติ")

        if mt5 is not None and self._connected and self._mt5_override is None:
            try:
                mt5.shutdown()
            except Exception:
                pass

    def _mark_disconnected(self, reason_th: str) -> None:
        with self._state_lock:
            self._connected = False
            self._source = "OFFLINE_CACHE"
            self._reconnect_attempts += 1
            delay = min(self.reconnect_max_sec, self.reconnect_base_sec * (2 ** min(self._reconnect_attempts - 1, 5)))
            self._next_reconnect_mono = time.monotonic() + delay
            self._last_error_th = f"{reason_th} (ลองใหม่ใน {delay:.0f} วินาที)"

    def _try_load_offline_cache(self) -> bool:
        for sym in (self.requested_symbol, *self.symbol_fallbacks):
            if self.ring_buffer.load_offline_cache(sym):
                with self._state_lock:
                    self.active_symbol = sym
                    self._source = "OFFLINE_CACHE"
                    b_m5 = self.ring_buffer.get_closed_bars("M5")
                    if len(b_m5["c"]) > 0:
                        last_c = float(b_m5["c"][-1])
                        self._specs = default_xauusd_specs(sym, bid=last_c)
                        self._last_tick_ts_utc = int(b_m5["close_ts"][-1])
                return True
        return False

    def _attempt_connect_and_full_sync(self, mt5: Any) -> bool:
        t0 = time.perf_counter()
        if mt5 is None:
            self._mark_disconnected("โมดูล MetaTrader5 ไม่พร้อมใช้งาน")
            return False
        try:
            if not mt5.initialize():
                self._mark_disconnected(f"เปิดเชื่อมต่อ MT5 ไม่สำเร็จ ({mt5.last_error()})")
                return False

            chosen_sym = None
            for cand in (self.requested_symbol, *self.symbol_fallbacks):
                info = mt5.symbol_info(cand)
                if info is None:
                    mt5.symbol_select(cand, True)
                    info = mt5.symbol_info(cand)
                if info is not None:
                    chosen_sym = str(info.name)
                    break

            if chosen_sym is None:
                self._mark_disconnected(f"ไม่พบสัญลักษณ์ {self.requested_symbol} ใน MT5")
                return False

            # โหลดครบทั้ง 10 ไทม์เฟรมเข้า In-Memory RingBuffer!
            loaded_tfs = 0
            for tf in ALL_TIMEFRAMES:
                spec = TF_BY_CODE[tf]
                mt5_tf = get_mt5_timeframe_const(tf, mt5)
                # pos=1: เฉพาะแท่งปิดสมบูรณ์ (Closed-Bar Only!)
                rates_closed = mt5.copy_rates_from_pos(chosen_sym, mt5_tf, 1, spec.cache_bars)
                if rates_closed is not None and len(rates_closed) > 0:
                    bars = rates_structured_to_bars(rates_closed, tf)
                    self.ring_buffer.set_tf_closed_bars(tf, bars)
                    loaded_tfs += 1
                # pos=0: แท่งกำลังก่อตัว (Forming Bar)
                rate_live = mt5.copy_rates_from_pos(chosen_sym, mt5_tf, 0, 1)
                if rate_live is not None and len(rate_live) > 0:
                    r0 = rate_live[0]
                    self.ring_buffer.set_tf_forming_bar(
                        tf,
                        CandleDTO(
                            time=int(r0["time"]),
                            open=float(r0["open"]),
                            high=float(r0["high"]),
                            low=float(r0["low"]),
                            close=float(r0["close"]),
                            volume=int(r0["tick_volume"]) if "tick_volume" in rate_live.dtype.names else 0,
                        ),
                    )

            specs = fetch_symbol_specs_from_mt5(mt5, chosen_sym)
            acc = mt5.account_info()
            dt_ms = (time.perf_counter() - t0) * 1000.0

            with self._state_lock:
                self.active_symbol = chosen_sym
                self._connected = True
                self._source = "MT5_LIVE"
                self._reconnect_attempts = 0
                self._last_error_th = ""
                self._last_sync_latency_ms = dt_ms
                self._last_health_mono = time.monotonic()
                if specs is not None:
                    self._specs = specs
                if acc is not None:
                    self._account = {
                        "balance": round(float(acc.balance), 2),
                        "equity": round(float(acc.equity), 2),
                        "free_margin": round(float(acc.margin_free), 2),
                        "margin": round(float(acc.margin), 2),
                        "profit": round(float(acc.profit), 2),
                    }
                tick = mt5.symbol_info_tick(chosen_sym)
                if tick is not None:
                    self._last_tick_ts_utc = int(tick.time)

            # บันทึก Offline Cache ไว้เผื่อ MT5 หลุดครั้งหน้า
            if loaded_tfs >= 8:
                try:
                    self.ring_buffer.save_offline_cache(chosen_sym)
                except Exception:
                    pass
            return True
        except Exception as exc:
            self._mark_disconnected(f"ข้อผิดพลาดขณะซิงก์ MT5: {exc}")
            return False

    def _poll_live_tick_and_bars(self, mt5: Any) -> None:
        sym = self.active_symbol
        t0 = time.perf_counter()
        tick = mt5.symbol_info_tick(sym)
        if tick is None:
            raise RuntimeError("symbol_info_tick คืนค่า None")

        specs = fetch_symbol_specs_from_mt5(mt5, sym)
        acc = mt5.account_info()
        with self._state_lock:
            view_tf = self._active_view_tf
            self._last_tick_ts_utc = int(tick.time)
            if specs is not None:
                self._specs = specs
            if acc is not None:
                self._account = {
                    "balance": round(float(acc.balance), 2),
                    "equity": round(float(acc.equity), 2),
                    "free_margin": round(float(acc.margin_free), 2),
                    "margin": round(float(acc.margin), 2),
                    "profit": round(float(acc.profit), 2),
                }

        # อัปเดตแท่งกำลังก่อตัว (pos=0) ของ view_tf + M5 + M1 และเช็กว่ามีแท่งปิดใหม่หรือไม่
        check_tfs = list(dict.fromkeys([view_tf, "M5", "M1"]))
        closed_events: list[tuple[str, int]] = []
        for tf in check_tfs:
            mt5_tf = get_mt5_timeframe_const(tf, mt5)
            r2 = mt5.copy_rates_from_pos(sym, mt5_tf, 0, 2)
            if r2 is None or len(r2) == 0:
                continue
            live_row = r2[-1]
            self.ring_buffer.set_tf_forming_bar(
                tf,
                CandleDTO(
                    time=int(live_row["time"]),
                    open=float(live_row["open"]),
                    high=float(live_row["high"]),
                    low=float(live_row["low"]),
                    close=float(live_row["close"]),
                    volume=int(live_row["tick_volume"]) if "tick_volume" in r2.dtype.names else 0,
                ),
            )
            if len(r2) >= 2:
                closed_row_ts = int(r2[-2]["time"])
                cur_closed = self.ring_buffer.get_closed_bars(tf)
                prev_last_ts = int(cur_closed["ts"][-1]) if len(cur_closed["ts"]) > 0 else -1
                if closed_row_ts > prev_last_ts:
                    # มีแท่งปิดใหม่! ดึงแท่งปิดล่าสุดทั้งชุดของ TF นั้น (และถ้า M5 ปิด -> รีเฟรช TF ใหญ่ที่อาจปิดพร้อมกันด้วย)
                    refresh_list = ALL_TIMEFRAMES if tf == "M5" else (tf,)
                    for rtf in refresh_list:
                        spec_r = TF_BY_CODE[rtf]
                        rmt5 = get_mt5_timeframe_const(rtf, mt5)
                        rc = mt5.copy_rates_from_pos(sym, rmt5, 1, spec_r.cache_bars)
                        if rc is not None and len(rc) > 0:
                            is_new = self.ring_buffer.set_tf_closed_bars(rtf, rates_structured_to_bars(rc, rtf))
                            if is_new and rtf == tf:
                                closed_events.append((tf, self.ring_buffer.latest_closed_ts(tf)))

        with self._state_lock:
            self._last_sync_latency_ms = (time.perf_counter() - t0) * 1000.0

        if self._on_bar_closed_cb is not None:
            for tf_ev, cts_ev in closed_events:
                try:
                    self._on_bar_closed_cb(tf_ev, cts_ev)
                except Exception:
                    pass
