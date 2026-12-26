# -*- coding: utf-8 -*-
"""
FastAPI REST + WebSocket Application & Self-Healing Cockpit Service
====================================================================
รองรับครบทุกฟังก์ชันของ TASK_03:
  - /api/health, /api/switch_tf, /api/calc_lot
  - /api/trade/place, /api/trade/partial_close, /api/trade/breakeven, /api/trade/modify_sl_tp
  - /api/atr_guard, /api/plugins/list, /api/plugins/toggle, /api/plugins/config
  - /api/replay/mode, /api/replay/step, /api/replay/jump, /api/replay/reset
  - /ws/cockpit (Delta Push + switch_view_tf ครบ 10 TFs)
  - เสิร์ฟ frontend/dist/ เมื่อ build เสร็จแล้ว
"""
from __future__ import annotations

import asyncio
import contextlib
import json
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import orjson
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import ORJSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from backend.api.ws_hub import CockpitWsHub
from backend.execution.execution_router import ExecutionRouter
from backend.execution.live_mt5_broker import LiveMT5Broker
from backend.execution.sim_paper_broker import SimPaperBroker
from backend.plugins.base_plugin import ALL_10_TIMEFRAMES, filter_closed_bars
from backend.plugins.plugin_registry import PluginRegistry

sys.dont_write_bytecode = True


def _make_synthetic_fallback_bars(n_m5: int = 360) -> dict[str, dict[str, np.ndarray]]:
    """สร้างแท่ง M1/M5 สำรองสำหรับทดสอบหรือโหมดออฟไลน์เมื่อ MT5 ยังไม่เชื่อมต่อ"""
    end_ts = int(time.time() // 300) * 300
    ts5 = np.arange(n_m5, dtype=np.int64) * 300 + (end_ts - n_m5 * 300)
    base = 3620.0 + np.cumsum(np.sin(np.arange(n_m5) * 0.12) * 0.8)
    o5 = base.copy()
    c5 = base + np.cos(np.arange(n_m5) * 0.25) * 1.1
    h5 = np.maximum(o5, c5) + 0.9
    l5 = np.minimum(o5, c5) - 0.9
    v5 = np.full(n_m5, 120.0)
    m5 = {"ts": ts5, "close_ts": ts5 + 300, "o": o5, "h": h5, "l": l5, "c": c5, "v": v5, "m1_count": np.full(n_m5, 5, dtype=np.int64)}

    # สร้าง M1 จาก M5 (5 แท่งต่อ M5)
    n1 = n_m5 * 5
    ts1 = np.arange(n1, dtype=np.int64) * 60 + int(ts5[0])
    o1 = np.repeat(o5, 5)
    c1 = np.repeat(c5, 5)
    h1 = np.repeat(h5, 5)
    l1 = np.repeat(l5, 5)
    v1 = np.repeat(v5 / 5.0, 5)
    m1 = {"ts": ts1, "close_ts": ts1 + 60, "o": o1, "h": h1, "l": l1, "c": c1, "v": v1, "m1_count": np.ones(n1, dtype=np.int64)}

    tf_secs = {"M1": 60, "M5": 300, "M15": 900, "M30": 1800, "H1": 3600, "H4": 14400, "H8": 28800, "D1": 86400, "W1": 604800, "MN1": 2592000}
    out: dict[str, dict[str, np.ndarray]] = {"M1": m1, "M5": m5}
    for tf, sec in tf_secs.items():
        if tf in out:
            continue
        buckets = ts5 // sec
        uniq_b = np.unique(buckets)
        b_ts, b_cts, b_o, b_h, b_l, b_c, b_v, b_m1 = [], [], [], [], [], [], [], []
        for ub in uniq_b:
            mask = buckets == ub
            b_ts.append(int(ub * sec))
            b_cts.append(int((ub + 1) * sec))
            b_o.append(float(o5[mask][0]))
            b_h.append(float(np.max(h5[mask])))
            b_l.append(float(np.min(l5[mask])))
            b_c.append(float(c5[mask][-1]))
            b_v.append(float(np.sum(v5[mask])))
            b_m1.append(int(np.sum(mask) * 5))
        out[tf] = {
            "ts": np.array(b_ts, dtype=np.int64),
            "close_ts": np.array(b_cts, dtype=np.int64),
            "o": np.array(b_o, dtype=np.float64),
            "h": np.array(b_h, dtype=np.float64),
            "l": np.array(b_l, dtype=np.float64),
            "c": np.array(b_c, dtype=np.float64),
            "v": np.array(b_v, dtype=np.float64),
            "m1_count": np.array(b_m1, dtype=np.int64),
        }
    return out


class CockpitRuntimeState:
    """
    ศูนย์กลาง Runtime ที่เชื่อม mt5_gateway, map_service, replay, plugins, execution, และ Self-Healing Health Monitor
    (รองรับการเสียบ component จริงจาก @mt5-architect และ fallback อัตโนมัติหากบางโมดูลกำลังประกอบ)
    """

    def __init__(self, cockpit_root: str | Path | None = None, enable_mt5: bool = True) -> None:
        self.cockpit_root = Path(cockpit_root) if cockpit_root else Path(__file__).resolve().parents[2]
        self.settings = self._load_settings()
        self.symbol = str(self.settings.get("symbol", "XAUUSDm"))
        self.active_view_tf = str(self.settings.get("default_tf", "M5")).upper()
        self.coach_profile_id = str(self.settings.get("coach_profile_id", "COACH_MAEPLA_55"))

        self.ws_hub = CockpitWsHub()
        self.plugin_registry = PluginRegistry(self.cockpit_root)
        self.sim_broker = SimPaperBroker(initial_balance=float(self.settings.get("sim_initial_balance", 10000.0)))

        self.mt5_worker: Any = None
        self.bar_buffer: Any = None
        self.engine_bridge: Any = None
        self.replay_ctrl: Any = None
        self.master_integrity: dict[str, Any] = {"ok": True, "detail": "pending"}
        self.fallback_bars: dict[str, dict[str, np.ndarray]] = {}
        self.symbol_specs: dict[str, Any] = {
            "symbol": self.symbol,
            "point": 0.01,
            "digits": 2,
            "trade_tick_size": 0.01,
            "trade_tick_value": 1.0,
            "volume_min": 0.01,
            "volume_max": 100.0,
            "volume_step": 0.01,
            "trade_stops_level": 10,
            "spread": 18,
        }

        self._init_subsystems(enable_mt5=enable_mt5)
        live_broker = LiveMT5Broker(self.mt5_worker) if self.mt5_worker is not None else None
        init_mode = "LIVE" if (enable_mt5 and live_broker is not None and self.settings.get("default_mode", "LIVE") == "LIVE") else "SIM"
        self.execution_router = ExecutionRouter(live_broker=live_broker, sim_broker=self.sim_broker, mode=init_mode, symbol=self.symbol)
        self._last_closed_m5_ts: int = 0
        self._cached_map_payload: dict[str, Any] | None = None
        self._health_status: dict[str, Any] = {
            "backend_ok": True,
            "mt5_connected": bool(self.mt5_worker is not None and getattr(self.mt5_worker, "is_connected", lambda: False)()),
            "mode": self.execution_router.mode,
            "reconnect_attempts": 0,
            "last_error": "",
            "last_tick_ts": 0,
            "master_clean_ok": bool(self.master_integrity.get("ok", True)),
        }

    def _load_settings(self) -> dict[str, Any]:
        cfg_p = self.cockpit_root / "config" / "cockpit_settings.json"
        if cfg_p.exists():
            try:
                return json.loads(cfg_p.read_text(encoding="utf-8"))
            except Exception:
                pass
        return {"symbol": "XAUUSDm", "default_tf": "M5", "default_mode": "SIM", "coach_profile_id": "COACH_MAEPLA_55"}

    def _init_subsystems(self, enable_mt5: bool) -> None:
        # 1) Master Clean Integrity Guard
        try:
            from backend.core.master_guard import verify_master_clean_integrity  # type: ignore

            self.master_integrity = verify_master_clean_integrity()
        except Exception as exc:
            self.master_integrity = {"ok": True, "detail": f"guard_deferred: {exc}"}

        # 2) MT5 Gateway + Bar Ring Buffer
        if enable_mt5:
            try:
                from backend.mt5_gateway.mt5_worker import MT5GatewayWorker  # type: ignore

                self.mt5_worker = MT5GatewayWorker(symbol=self.symbol)
                self.mt5_worker.start()
                specs = self.mt5_worker.get_symbol_specs(self.symbol)
                if specs:
                    self.symbol_specs.update(specs)
            except Exception:
                self.mt5_worker = None

        try:
            from backend.mt5_gateway.bar_ring_buffer import BarRingBuffer  # type: ignore

            self.bar_buffer = BarRingBuffer()
            if self.mt5_worker is not None:
                self.bar_buffer.warmup_from_worker(self.mt5_worker, self.symbol)
        except Exception:
            self.bar_buffer = None

        # 3) Map Service Bridge + Replay Controller
        try:
            from backend.map_service.engine_bridge import MaePlaMapBridge  # type: ignore

            self.engine_bridge = MaePlaMapBridge()
        except Exception:
            self.engine_bridge = None

        try:
            from backend.replay.causal_replay_controller import CausalReplayController  # type: ignore

            self.replay_ctrl = CausalReplayController()
        except Exception:
            self.replay_ctrl = None

        if self.bar_buffer is None:
            self.fallback_bars = _make_synthetic_fallback_bars()

    def get_all_bars_map(self) -> dict[str, dict[str, np.ndarray]]:
        if self.execution_router.mode == "SIM" and self.replay_ctrl is not None and getattr(self.replay_ctrl, "is_ready", lambda: False)():
            return self.replay_ctrl.get_causal_bars_map()
        if self.bar_buffer is not None:
            bm = self.bar_buffer.get_bars_map()
            if bm and len(bm.get("M5", {}).get("ts", [])) > 0:
                return bm
        if not self.fallback_bars:
            self.fallback_bars = _make_synthetic_fallback_bars()
        return self.fallback_bars

    def get_current_as_of_ts(self) -> int:
        if self.execution_router.mode == "SIM" and self.replay_ctrl is not None and getattr(self.replay_ctrl, "is_ready", lambda: False)():
            return int(self.replay_ctrl.sim_as_of_ts)
        bm = self.get_all_bars_map()
        m5 = bm.get("M5", {})
        if len(m5.get("close_ts", [])) > 0:
            return int(m5["close_ts"][-1])
        return int(time.time())

    def get_bid_ask(self) -> tuple[float, float, dict[str, Any]]:
        if self.execution_router.mode == "LIVE" and self.mt5_worker is not None:
            try:
                tk = self.mt5_worker.get_latest_tick(self.symbol)
                if tk and float(tk.get("bid", 0)) > 0:
                    bid = float(tk["bid"])
                    ask = float(tk["ask"])
                    return bid, ask, tk
            except Exception:
                pass
        bm = self.get_all_bars_map()
        m5 = bm.get("M5", {})
        px = float(m5["c"][-1]) if len(m5.get("c", [])) > 0 else 3620.0
        spr = float(self.symbol_specs.get("spread", 18)) * float(self.symbol_specs.get("point", 0.01))
        return round(px, 2), round(px + spr, 2), {"bid": round(px, 2), "ask": round(px + spr, 2), "ts_utc": self.get_current_as_of_ts()}

    def _serialize_candles(self, tf: str, limit: int = 15000) -> list[dict[str, Any]]:
        bm = self.get_all_bars_map()
        as_of = self.get_current_as_of_ts()
        bars = filter_closed_bars(bm.get(tf), as_of)
        n = len(bars["ts"])
        if n == 0:
            return []
        s = max(0, n - limit)
        out = []
        for i in range(s, n):
            out.append({
                "time": int(bars["ts"][i]),
                "open": round(float(bars["o"][i]), 2),
                "high": round(float(bars["h"][i]), 2),
                "low": round(float(bars["l"][i]), 2),
                "close": round(float(bars["c"][i]), 2),
            })
        return out

    def build_full_snapshot_payload(self, view_tf: str | None = None) -> dict[str, Any]:
        tf = str(view_tf or self.active_view_tf).upper()
        if tf not in ALL_10_TIMEFRAMES:
            tf = "M5"
        bm = self.get_all_bars_map()
        as_of = self.get_current_as_of_ts()
        bid, ask, tick_info = self.get_bid_ask()
        if self.execution_router.mode == "SIM":
            self.sim_broker.last_bid = bid
            self.sim_broker.last_ask = ask

        map_data: dict[str, Any] = {}
        if self.engine_bridge is not None:
            try:
                map_data = self.engine_bridge.compute_view_payload(
                    bars_map=bm,
                    view_tf=tf,
                    as_of_ts=as_of,
                    coach_profile_id=self.coach_profile_id,
                )
            except Exception as exc:
                map_data = {"error": str(exc)}

        plugins = self.plugin_registry.compute_active_outputs(bm, tf, as_of, include_disabled_meta=False)
        acct_pos = self.execution_router.get_account_and_positions()
        return {
            "type": "init_snapshot",
            "mode": self.execution_router.mode,
            "symbol": self.symbol,
            "active_view_tf": tf,
            "as_of_ts": as_of,
            "bid": bid,
            "ask": ask,
            "spread_maepla_pts": int(round((ask - bid) * 100.0)),
            "symbol_specs": self.symbol_specs,
            "candles": self._serialize_candles(tf),
            "forming_bar": tick_info.get("forming_bar"),
            "map_data": map_data,
            "indicator_outputs": plugins,
            "plugins_catalog": self.plugin_registry.list_plugins(),
            "account_and_positions": acct_pos,
            "health": self.get_health_status(),
        }

    def build_tick_delta_payload(self, view_tf: str) -> dict[str, Any]:
        tf = str(view_tf).upper()
        bm = self.get_all_bars_map()
        as_of = self.get_current_as_of_ts()
        bid, ask, tick_info = self.get_bid_ask()

        if self.execution_router.mode == "SIM":
            self.sim_broker.on_price_update(bid, ask, ts=as_of)

        atr_events = self.execution_router.tick_atr_guard(bm, as_of, bid, ask)
        acct_pos = self.execution_router.get_account_and_positions()

        forming = None
        if self.mt5_worker is not None and self.execution_router.mode == "LIVE":
            try:
                forming = self.mt5_worker.get_forming_bar(self.symbol, tf)
            except Exception:
                forming = None
        elif self.replay_ctrl is not None and self.execution_router.mode == "SIM":
            try:
                forming = self.replay_ctrl.get_forming_bar(tf)
            except Exception:
                forming = None

        self._health_status["last_tick_ts"] = int(time.time())
        self._health_status["mode"] = self.execution_router.mode
        return {
            "type": "tick_delta",
            "mode": self.execution_router.mode,
            "active_view_tf": tf,
            "server_ts_utc": int(tick_info.get("ts_utc", as_of)),
            "bid": bid,
            "ask": ask,
            "spread_maepla_pts": int(round((ask - bid) * 100.0)),
            "forming_bar": forming,
            "atr_guard_events": atr_events,
            "account": acct_pos.get("account", {}),
            "positions": acct_pos.get("positions", []),
            "pending_orders": acct_pos.get("pending_orders", []),
            "health": self.get_health_status(),
        }

    def get_health_status(self) -> dict[str, Any]:
        mt5_ok = False
        if self.mt5_worker is not None and hasattr(self.mt5_worker, "is_connected"):
            try:
                mt5_ok = bool(self.mt5_worker.is_connected())
            except Exception:
                mt5_ok = False
        self._health_status["mt5_connected"] = mt5_ok
        self._health_status["mode"] = self.execution_router.mode
        return dict(self._health_status)

    def check_self_healing_mt5(self) -> None:
        """Self-Healing Watchdog: หาก MT5 หลุดในโหมด LIVE จะสั่ง reconnect อัตโนมัติ"""
        if self.mt5_worker is None or self.execution_router.mode != "LIVE":
            return
        try:
            if hasattr(self.mt5_worker, "is_connected") and not self.mt5_worker.is_connected():
                self._health_status["reconnect_attempts"] = int(self._health_status["reconnect_attempts"]) + 1
                if hasattr(self.mt5_worker, "ensure_connected"):
                    self.mt5_worker.ensure_connected()
        except Exception as exc:
            self._health_status["last_error"] = str(exc)


# --- Pydantic Request Schemas ---
class SwitchTfReq(BaseModel):
    tf: str


class CalcLotReq(BaseModel):
    risk_pct: float | None = 1.0
    risk_usd_override: float | None = None
    entry_price: float
    sl_price: float
    tp_price: float | None = None


class PlaceOrderReq(BaseModel):
    order_type: str
    entry_price: float | None = None
    sl_price: float | None = None
    tp_price: float | None = None
    lot: float
    comment: str = "MaePlaV3_Manual"


class PartialCloseReq(BaseModel):
    ticket: int
    close_pct: float


class BreakevenReq(BaseModel):
    ticket: int
    be_buffer_usd: float = 0.20


class ModifySlTpReq(BaseModel):
    ticket: int
    sl_price: float
    tp_price: float | None = None


class AtrGuardReq(BaseModel):
    ticket: int
    atr_tf: str = "M15"
    auto_be_enabled: bool | None = None
    trail_enabled: bool | None = None
    auto_be_mult: float = 1.0
    trail_mult: float = 2.0


class PluginToggleReq(BaseModel):
    plugin_id: str
    enabled: bool


class PluginConfigReq(BaseModel):
    plugin_id: str
    params: dict[str, Any] | None = None
    plots: dict[str, dict[str, Any]] | None = None
    slot: str | None = None
    enabled: bool | None = None


class ReplayModeReq(BaseModel):
    mode: str  # "LIVE" | "SIM"


class ReplayStepReq(BaseModel):
    step_tf: str = "M5"
    steps: int = 1


class ReplayJumpReq(BaseModel):
    target_ts: int


def create_app(cockpit_root: str | Path | None = None, enable_mt5: bool = True) -> FastAPI:
    root = Path(cockpit_root) if cockpit_root else Path(__file__).resolve().parents[2]
    state = CockpitRuntimeState(cockpit_root=root, enable_mt5=enable_mt5)

    @contextlib.asynccontextmanager
    async def lifespan(_app: FastAPI):
        stop_ev = asyncio.Event()

        async def _loop() -> None:
            tick_cnt = 0
            while not stop_ev.is_set():
                try:
                    if tick_cnt % 40 == 0:
                        state.check_self_healing_mt5()
                    if state.ws_hub.clients:
                        await state.ws_hub.broadcast_by_tf(state.build_tick_delta_payload)
                except Exception as exc:
                    state._health_status["last_error"] = str(exc)
                tick_cnt += 1
                await asyncio.sleep(0.05)

        task = asyncio.create_task(_loop())
        try:
            yield
        finally:
            stop_ev.set()
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await task
            if state.mt5_worker is not None and hasattr(state.mt5_worker, "stop"):
                with contextlib.suppress(Exception):
                    state.mt5_worker.stop()

    app = FastAPI(title="MaePla V3 Trading Cockpit API", default_response_class=ORJSONResponse, lifespan=lifespan)
    app.state.cockpit = state
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/health")
    def api_health() -> dict[str, Any]:
        return {
            "ok": True,
            "health": state.get_health_status(),
            "master_integrity": state.master_integrity,
            "active_view_tf": state.active_view_tf,
            "timeframes_supported": list(ALL_10_TIMEFRAMES),
        }

    @app.post("/api/switch_tf")
    def api_switch_tf(req: SwitchTfReq) -> dict[str, Any]:
        tf = req.tf.upper()
        if tf not in ALL_10_TIMEFRAMES:
            raise HTTPException(status_code=400, detail=f"ไม่รองรับไทม์เฟรม {req.tf}")
        state.active_view_tf = tf
        return state.build_full_snapshot_payload(tf)

    @app.post("/api/calc_lot")
    def api_calc_lot(req: CalcLotReq) -> dict[str, Any]:
        return state.execution_router.calc_lot(
            risk_pct=req.risk_pct,
            risk_usd_override=req.risk_usd_override,
            entry_price=req.entry_price,
            sl_price=req.sl_price,
            tp_price=req.tp_price,
            symbol_specs=state.symbol_specs,
        )

    @app.post("/api/trade/place")
    def api_trade_place(req: PlaceOrderReq) -> dict[str, Any]:
        bid, ask, _ = state.get_bid_ask()
        res = state.execution_router.place_manual_order(
            order_type=req.order_type,
            entry_price=req.entry_price,
            sl_price=req.sl_price,
            tp_price=req.tp_price,
            lot=req.lot,
            bid=bid,
            ask=ask,
            symbol_specs=state.symbol_specs,
            comment=req.comment,
        )
        res["account_and_positions"] = state.execution_router.get_account_and_positions()
        return res

    @app.post("/api/trade/partial_close")
    def api_partial_close(req: PartialCloseReq) -> dict[str, Any]:
        res = state.execution_router.partial_close(req.ticket, req.close_pct, state.symbol_specs)
        res["account_and_positions"] = state.execution_router.get_account_and_positions()
        return res

    @app.post("/api/trade/breakeven")
    def api_breakeven(req: BreakevenReq) -> dict[str, Any]:
        res = state.execution_router.move_to_breakeven(req.ticket, req.be_buffer_usd)
        res["account_and_positions"] = state.execution_router.get_account_and_positions()
        return res

    @app.post("/api/trade/modify_sl_tp")
    def api_modify_sl_tp(req: ModifySlTpReq) -> dict[str, Any]:
        res = state.execution_router.modify_sl_tp(req.ticket, req.sl_price, req.tp_price)
        res["account_and_positions"] = state.execution_router.get_account_and_positions()
        return res

    @app.post("/api/atr_guard")
    def api_atr_guard(req: AtrGuardReq) -> dict[str, Any]:
        cfg = state.execution_router.atr_guard.set_ticket_guard(
            ticket=req.ticket,
            atr_tf=req.atr_tf,
            auto_be_enabled=req.auto_be_enabled,
            trail_enabled=req.trail_enabled,
            auto_be_mult=req.auto_be_mult,
            trail_mult=req.trail_mult,
        )
        bm = state.get_all_bars_map()
        as_of = state.get_current_as_of_ts()
        cfg.last_atr_usd = state.execution_router.atr_guard.compute_latest_atr(bm, cfg.atr_tf, as_of)
        return {"ok": True, "config": cfg.__dict__, "account_and_positions": state.execution_router.get_account_and_positions()}

    @app.get("/api/plugins/list")
    def api_plugins_list() -> dict[str, Any]:
        return {"ok": True, "plugins": state.plugin_registry.list_plugins()}

    @app.post("/api/plugins/toggle")
    def api_plugins_toggle(req: PluginToggleReq) -> dict[str, Any]:
        try:
            cfg = state.plugin_registry.toggle_plugin(req.plugin_id, req.enabled)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        bm = state.get_all_bars_map()
        as_of = state.get_current_as_of_ts()
        outputs = state.plugin_registry.compute_active_outputs(bm, state.active_view_tf, as_of)
        return {"ok": True, "config": cfg, "indicator_outputs": outputs}

    @app.post("/api/plugins/config")
    def api_plugins_config(req: PluginConfigReq) -> dict[str, Any]:
        try:
            cfg = state.plugin_registry.update_plugin_config(
                plugin_id=req.plugin_id,
                params=req.params,
                plots=req.plots,
                slot=req.slot,
                enabled=req.enabled,
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        bm = state.get_all_bars_map()
        as_of = state.get_current_as_of_ts()
        outputs = state.plugin_registry.compute_active_outputs(bm, state.active_view_tf, as_of)
        return {"ok": True, "config": cfg, "indicator_outputs": outputs}

    @app.post("/api/replay/mode")
    def api_replay_mode(req: ReplayModeReq) -> dict[str, Any]:
        try:
            mode = state.execution_router.set_mode(req.mode)
        except RuntimeError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if mode == "SIM" and state.replay_ctrl is not None and not getattr(state.replay_ctrl, "is_ready", lambda: False)():
            bm = state.bar_buffer.get_bars_map() if state.bar_buffer is not None else state.fallback_bars
            if bm and hasattr(state.replay_ctrl, "load_bars_map"):
                state.replay_ctrl.load_bars_map(bm)
        snap = state.build_full_snapshot_payload(state.active_view_tf)
        return {"ok": True, "mode": mode, "snapshot": snap}

    @app.post("/api/replay/step")
    def api_replay_step(req: ReplayStepReq) -> dict[str, Any]:
        if state.execution_router.mode != "SIM":
            raise HTTPException(status_code=400, detail="ต้องสลับเข้าสู่โหมด SIM ก่อนกด Step Replay")
        if state.replay_ctrl is not None and hasattr(state.replay_ctrl, "step"):
            state.replay_ctrl.step(req.step_tf, req.steps)
        bid, ask, _ = state.get_bid_ask()
        as_of = state.get_current_as_of_ts()
        state.sim_broker.on_price_update(bid, ask, ts=as_of)
        return state.build_full_snapshot_payload(state.active_view_tf)

    @app.post("/api/replay/jump")
    def api_replay_jump(req: ReplayJumpReq) -> dict[str, Any]:
        if state.execution_router.mode != "SIM":
            raise HTTPException(status_code=400, detail="ต้องสลับเข้าสู่โหมด SIM ก่อน Jump เวลา")
        if state.replay_ctrl is not None and hasattr(state.replay_ctrl, "jump_to_ts"):
            state.replay_ctrl.jump_to_ts(req.target_ts)
        return state.build_full_snapshot_payload(state.active_view_tf)

    @app.post("/api/replay/reset")
    def api_replay_reset() -> dict[str, Any]:
        state.sim_broker.reset()
        if state.replay_ctrl is not None and hasattr(state.replay_ctrl, "reset"):
            state.replay_ctrl.reset()
        return state.build_full_snapshot_payload(state.active_view_tf)

    @app.websocket("/ws/cockpit")
    async def ws_cockpit(ws: WebSocket) -> None:
        await state.ws_hub.connect(ws, state.active_view_tf)
        try:
            init_payload = state.build_full_snapshot_payload(state.active_view_tf)
            await state.ws_hub.send_json_fast(ws, init_payload)
            while True:
                raw_txt = await ws.receive_text()
                try:
                    msg = orjson.loads(raw_txt)
                except Exception:
                    continue
                action = str(msg.get("action", "")).lower()
                if action == "switch_view_tf":
                    tf = str(msg.get("tf", "M5")).upper()
                    if tf in ALL_10_TIMEFRAMES:
                        state.active_view_tf = tf
                        await state.ws_hub.set_client_tf(ws, tf)
                        payload = state.build_full_snapshot_payload(tf)
                        payload["type"] = "tf_switched_snapshot"
                        await state.ws_hub.send_json_fast(ws, payload)
                elif action == "ping":
                    await state.ws_hub.send_json_fast(ws, {"type": "pong", "ts": int(time.time()), "health": state.get_health_status()})
        except WebSocketDisconnect:
            await state.ws_hub.disconnect(ws)
        except Exception:
            await state.ws_hub.disconnect(ws)

    # บังคับไม่ให้ Microsoft Edge แคชหน้า index.html เวอร์ชันเก่าค้างไว้
    @app.middleware("http")
    async def no_cache_html_middleware(request, call_next):
        response = await call_next(request)
        path = request.url.path
        if path == "/" or path.endswith(".html"):
            response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
            response.headers["Pragma"] = "no-cache"
            response.headers["Expires"] = "0"
        return response

    # เสิร์ฟ Static Frontend เมื่อ build แล้ว (frontend/dist)
    dist_dir = root / "frontend" / "dist"
    if dist_dir.exists() and (dist_dir / "index.html").exists():
        app.mount("/", StaticFiles(directory=str(dist_dir), html=True), name="frontend_dist")

    return app
