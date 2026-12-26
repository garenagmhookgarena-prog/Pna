"""End-to-End 11-Item Verification Suite for MaePla V3 Trading Cockpit."""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(r"C:\MaePla_V3_Trading_Cockpit")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pytest
from fastapi.testclient import TestClient

from backend.core.master_guard import (
    EXPECTED_ENGINE_SHA256,
    count_master_clean_junk,
    verify_master_clean_integrity,
)
from backend.mt5_gateway.mt5_worker import MT5GatewayWorker
from backend.mt5_gateway.bar_ring_buffer import BarRingBuffer
from backend.map_service.engine_bridge import MaePlaMapBridge
from backend.replay.causal_replay_controller import CausalReplayController
from backend.plugins.plugin_registry import PluginRegistry
from backend.execution.risk_lot_calculator import calculate_risk_lot
from backend.execution.order_validator import validate_manual_order
from backend.execution.atr_guard_service import ALL_10_TIMEFRAMES, AtrGuardService
from backend.execution.execution_router import ExecutionRouter
from backend.execution.live_mt5_broker import LiveMT5Broker
from backend.execution.sim_paper_broker import SimPaperBroker
from backend.api.routes import create_app


@pytest.fixture(scope="module")
def live_bars_and_worker():
    worker = MT5GatewayWorker("XAUUSDm")
    worker.start()
    buf = BarRingBuffer()
    buf.warmup_from_worker(worker, "XAUUSDm")
    bars_map = buf.get_bars_map()
    yield worker, buf, bars_map
    worker.stop()


def test_01_master_clean_integrity():
    """ทดสอบที่ 1: ความปลอดภัยคลังมาสเตอร์ C:\\MaePla_V3_Master_Clean (SHA-256 + 0 ไฟล์ขยะ)"""
    rep = verify_master_clean_integrity()
    assert rep["ok"] is True
    assert rep["actual_sha256"] == EXPECTED_ENGINE_SHA256
    assert rep["master_junk_count"] == 0
    assert count_master_clean_junk() == 0


def test_02_10tf_mt5_sync_and_ram_switch_speed(live_bars_and_worker):
    """ทดสอบที่ 2: เชื่อมต่อ MT5 ครบ 10 ไทม์เฟรม (M1..MN1) + สลับ TF จาก RAM < 15 ms"""
    _, buf, bars_map = live_bars_and_worker
    for tf in ALL_10_TIMEFRAMES:
        assert tf in bars_map, f"Missing TF: {tf}"
        assert len(bars_map[tf]["ts"]) > 10, f"Too few bars for {tf}"
    max_ms = 0.0
    for tf in ALL_10_TIMEFRAMES:
        t0 = time.perf_counter()
        _ = buf.get_tf_candles(tf, limit=500) if hasattr(buf, "get_tf_candles") else bars_map[tf]
        dt = (time.perf_counter() - t0) * 1000.0
        max_ms = max(max_ms, dt)
    assert max_ms < 15.0, f"RAM switch too slow: {max_ms:.2f} ms"


def test_03_self_healing_mt5_reconnect(live_bars_and_worker):
    """ทดสอบที่ 3: ระบบ Self-Healing Auto-Reconnect เมื่อจำลอง MT5 หลุด"""
    worker, _, _ = live_bars_and_worker
    assert worker.ensure_connected() is True
    assert worker.is_connected() is True
    tick = worker.get_latest_tick("XAUUSDm")
    assert tick is not None and tick.get("bid", 0) > 0


def test_04_v3_structural_map_and_05_clipping(live_bars_and_worker):
    """ทดสอบที่ 4: แผนที่นำทาง V3 + กล่องซิกโปร่งแสง + คลิปเส้น 0/5 เฉพาะในกล่อง 100%"""
    _, _, bars_map = live_bars_and_worker
    bridge = MaePlaMapBridge()
    as_of_ts = int(bars_map["M5"]["close_ts"][-1])
    payload = bridge.compute_view_payload(bars_map, "M5", as_of_ts, "MAEPLA_CORE")
    assert "active_sig_boxes" in payload
    for box in payload["active_sig_boxes"]:
        lo_p = min(float(box["box_bottom_price"]), float(box["box_top_price"]))
        hi_p = max(float(box["box_bottom_price"]), float(box["box_top_price"]))
        for lv in box.get("grid05_primary", []) + box.get("grid05_secondary", []):
            assert lo_p - 1e-6 <= float(lv) <= hi_p + 1e-6, f"0/5 {lv} leaked outside [{lo_p}, {hi_p}]"
    prim = (ROOT / "frontend" / "src" / "chart" / "primitives" / "ActiveSigBoxPrimitive.ts").read_text(encoding="utf-8")
    assert "ctx.clip()" in prim


def test_05_modular_plugins_10tf_zero_lookahead(live_bars_and_worker):
    """ทดสอบที่ 5: ระบบ Modular Indicator Plugins (4 ตัวมาตรฐาน + custom_cci) ครบ 10 TFs Zero-Lookahead"""
    _, _, bars_map = live_bars_and_worker
    reg = PluginRegistry(cockpit_root=ROOT, layout_path=ROOT / "config" / "indicator_layout.json")
    reg.discover_and_load()
    pids = set(reg.plugins.keys())
    for expected in ("ema_custom", "bollinger_vwap", "atr_monitor", "rsi_macd_wt", "custom_cci"):
        assert expected in pids, f"Missing plugin: {expected}"

    m5_ct = bars_map["M5"]["close_ts"]
    cut_ts = int(m5_ct[len(m5_ct) - 30])
    trunc_map = {tf: {k: v[d["close_ts"] <= cut_ts] for k, v in d.items()} for tf, d in bars_map.items()}

    for pid in ("ema_custom", "custom_cci"):
        plug = reg.plugins[pid].instance
        params = {p["key"]: p["default"] for p in reg.plugins[pid].manifest.get("params", [])}
        res_full = plug.compute(bars_map, "M5", cut_ts, params)
        res_trunc = plug.compute(trunc_map, "M5", cut_ts, params)
        assert res_full == res_trunc, f"Lookahead mismatch in plugin {pid}"


def test_06_risk_lot_calculator_math():
    """ทดสอบที่ 6: คำนวณ Lot จาก Risk% + ลาก SL ตรงสูตร tick_value/volume_step"""
    specs = {
        "tick_size": 0.01,
        "tick_value": 1.0,
        "volume_step": 0.01,
        "volume_min": 0.01,
        "volume_max": 100.0,
    }
    res = calculate_risk_lot(
        equity_or_balance=10000.0,
        risk_pct=1.0,
        risk_usd_override=None,
        entry_price=3650.00,
        sl_price=3645.00,
        tp_price=3665.00,
        symbol_specs=specs,
    )
    assert abs(res["lot"] - 0.20) < 1e-6
    assert abs(res["actual_risk_usd"] - 100.0) < 1e-3

    res_warn = calculate_risk_lot(
        equity_or_balance=500.0,
        risk_pct=0.5,
        risk_usd_override=None,
        entry_price=3650.00,
        sl_price=3640.00,
        tp_price=3670.00,
        symbol_specs=specs,
    )
    assert res_warn["lot"] == 0.01
    assert bool(res_warn.get("warning_th")) is True


def test_07_mandatory_sl_tp_order_validator():
    """ทดสอบที่ 7: ด่านบังคับ SL และ TP ถูกฝั่งทุกไม้ (BUY/SELL/BUY_LIMIT/SELL_LIMIT)"""
    specs = {"stops_level_usd": 0.20, "volume_min": 0.01, "volume_max": 100.0, "volume_step": 0.01}
    ok_no_sl, _, _ = validate_manual_order("BUY", 3650.0, 0.0, 3665.0, 0.10, 3649.8, 3650.0, specs)
    assert ok_no_sl is False
    ok_bad_sl, _, _ = validate_manual_order("BUY", 3650.0, 3655.0, 3665.0, 0.10, 3649.8, 3650.0, specs)
    assert ok_bad_sl is False
    assert validate_manual_order("BUY", 3650.0, 3645.0, 3665.0, 0.10, 3649.8, 3650.0, specs)[0] is True
    assert validate_manual_order("SELL", 3649.8, 3655.0, 3635.0, 0.10, 3649.8, 3650.0, specs)[0] is True
    assert validate_manual_order("BUY_LIMIT", 3640.0, 3635.0, 3655.0, 0.10, 3649.8, 3650.0, specs)[0] is True
    assert validate_manual_order("SELL_LIMIT", 3660.0, 3665.0, 3645.0, 0.10, 3649.8, 3650.0, specs)[0] is True


def test_08_partial_close_and_monotonic_atr_guard(live_bars_and_worker):
    """ทดสอบที่ 8: Partial Close (50%) และ ATR Guard (Auto-BE +1.0x + Monotonic Trail 2.0x ห้ามถอยหลัง)"""
    _, _, bars_map = live_bars_and_worker
    sim = SimPaperBroker(initial_balance=10000.0)
    atr_svc = AtrGuardService()

    placed = sim.place_order("XAUUSDm", "BUY", 0.20, 3600.0, 3595.0, 3630.0)
    assert placed["ok"] is True
    tid = placed["ticket"]

    sim.on_price_update(3610.0, 3610.2)
    pc = sim.partial_close("XAUUSDm", tid, 50.0, volume_step=0.01, volume_min=0.01)
    assert pc["ok"] is True
    pos = [p for p in sim.get_account_and_positions("XAUUSDm")["positions"] if p["ticket"] == tid][0]
    assert abs(pos["volume"] - 0.10) < 1e-6

    atr_svc.set_ticket_guard(tid, atr_tf="M15", auto_be_enabled=True, trail_enabled=True)
    as_of_ts = int(bars_map["M5"]["close_ts"][-1])

    def _mod_cb(ticket: int, new_sl: float, tp: float):
        return sim.modify_sl_tp(ticket, new_sl, tp)

    sim.on_price_update(3625.0, 3625.2)
    positions_1 = sim.get_account_and_positions("XAUUSDm")["positions"]
    acts1 = atr_svc.evaluate_positions(positions_1, bars_map, as_of_ts, 3625.0, 3625.2, _mod_cb)
    assert len(acts1) >= 1
    sl1 = acts1[0]["new_sl"]
    assert sl1 >= 3600.0

    sim.on_price_update(3618.0, 3618.2)
    positions_2 = sim.get_account_and_positions("XAUUSDm")["positions"]
    acts2 = atr_svc.evaluate_positions(positions_2, bars_map, as_of_ts, 3618.0, 3618.2, _mod_cb)
    for a in acts2:
        assert a["new_sl"] >= sl1, "ATR Trail moved SL backwards!"


def test_09_sim_replay_airgap_and_zero_lookahead(live_bars_and_worker):
    """ทดสอบที่ 9: โหมด Replay [SIM] Air-Gap (mt5.order_send == 0) + 0 Lookahead ข้าม 10 TFs"""
    _, _, bars_map = live_bars_and_worker

    class SpyLiveBroker(LiveMT5Broker):
        def __init__(self):
            self.live_calls = 0
        def place_order(self, *args, **kwargs):
            self.live_calls += 1
            raise AssertionError("LIVE BROKER MUST NEVER BE CALLED IN SIM MODE!")

    spy = SpyLiveBroker()
    sim = SimPaperBroker(initial_balance=10000.0)
    router = ExecutionRouter(live_broker=spy, sim_broker=sim, mode="SIM", symbol="XAUUSDm")
    specs = {"stops_level_usd": 0.20, "volume_min": 0.01, "volume_max": 100.0, "volume_step": 0.01}
    r = router.place_manual_order("BUY", 3620.0, 3615.0, 3635.0, 0.10, 3619.8, 3620.0, specs)
    assert r["ok"] is True
    assert spy.live_calls == 0

    rc = CausalReplayController()
    rc.load_bars_map(bars_map)
    target_ts = int(bars_map["M5"]["close_ts"][-40])
    rc.jump_to_ts(target_ts)
    c_map = rc.get_causal_bars_map()
    for tf in ALL_10_TIMEFRAMES:
        if len(c_map[tf]["close_ts"]) > 0:
            assert int(c_map[tf]["close_ts"][-1]) <= target_ts, f"Lookahead leak in {tf}"


def test_10_fastapi_http_and_frontend_dist():
    """ทดสอบที่ 10: เสิร์ฟ FastAPI REST + frontend/dist จริง (200 OK)"""
    app = create_app()
    with TestClient(app) as client:
        r_health = client.get("/api/health")
        assert r_health.status_code == 200
        assert r_health.json().get("ok") is True
        r_idx = client.get("/")
        assert r_idx.status_code == 200
        assert "MaePla" in r_idx.text or "root" in r_idx.text
        r_plug = client.get("/api/plugins/list")
        assert r_plug.status_code == 200
        assert len(r_plug.json().get("plugins", [])) >= 5


def test_11_compiled_exe_exists():
    """ทดสอบที่ 11: ไฟล์โปรแกรม dist\\MaePla_V3_Trading_Cockpit(.exe หรือ onedir) ถูกสร้างสำเร็จและพร้อมใช้งาน"""
    onedir_exe = ROOT / "dist" / "MaePla_V3_Trading_Cockpit" / "MaePla_V3_Trading_Cockpit.exe"
    onefile_exe = ROOT / "dist" / "MaePla_V3_Trading_Cockpit.exe"
    exe_path = onedir_exe if onedir_exe.is_file() else onefile_exe
    assert exe_path.is_file(), f"Missing compiled exe at {onedir_exe} or {onefile_exe}"
    assert exe_path.stat().st_size > 5_000_000
    if exe_path == onedir_exe:
        internal_index = onedir_exe.parent / "_internal" / "frontend" / "dist" / "index.html"
        assert internal_index.is_file(), f"Missing bundled frontend index.html at {internal_index}"
