# -*- coding: utf-8 -*-
"""
MPLV V3.1: Perfect-SIG Sniper Zone & Convex Position Boost Overlay (Log Enabled)
================================================================================
ผ่าตัดแก้ปัญหาจากรายงาน Backtest OOS 5 ปี (Baseline แม่ปลาแท้ชนะขาดทุกมิติ):
  - "ห้ามทำฟิลเตอร์ที่ไปตัดไม้ชนะของแม่ปลาแท้ทิ้งจน WR และ PF ตกต่ำกว่า Baseline"
  - เปลี่ยนจากการ "ตัดไม้ทิ้ง (Hard Veto)" มาเป็น "ตัวบ่งชี้การเพิ่มขนาดไม้ (Position Sizing Boost)"

กลไก MPLV V3.1 (ทำกำไร = Baseline + อัปไซด์จากการย้ำไม้):
  1. เส้น D1/H4 Sniper Tail: ขีดเส้นแบ่งโซน 60%-100% (ซอก-ไส้-คู่ โซนลึก) ของกล่องซิกที่มีชีวิต
  2. หมุด Boost Trigger Shelf: หากราคาย่อลึกกว่าเส้น Sniper Tail แล้วเกิด M5 เบรค ที่มี R:R > 2.2
     หรือมีวอลลุ่มดูดซับจริง (RVOL > 1.20x) จะวางหมุดสีชมพูยืนยันให้ "เพิ่มขนาด Lot 1.6x"
  3. ผังระบบ Log สถิติ (Diagnostic Logs): พิมพ์บอกชัดเจนว่าผ่านด่านไหนกี่ไม้ และ Boost ทำงานจริงกี่ไม้
"""
from __future__ import annotations

import os
import sys

os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
sys.dont_write_bytecode = True

import argparse
import datetime as dt
import hashlib
import importlib.util
import json
import math
import shutil
from pathlib import Path
from typing import Any

import numpy as np

EXPECTED_MASTER_SHA256 = "8c0d77bba01893e54b18fe7ea411ce6dd32d757ed7b1a55c272839ab634edbd3"
DEFAULT_MASTER_ENGINE_PATH = Path(r"C:\MaePla_V3_Master_Clean\02_pure_engine_v3\maepla_pure_engine.py")

try:
    from backend.plugins.base_plugin import BaseIndicatorPlugin, filter_closed_bars
except ImportError:
    class BaseIndicatorPlugin:  # type: ignore[no-redef]
        pass

    def filter_closed_bars(bars: dict[str, np.ndarray] | None, as_of_close_ts: int) -> dict[str, np.ndarray]:
        if not bars or "ts" not in bars or len(bars["ts"]) == 0:
            ef = np.empty(0, dtype=np.float64)
            ei = np.empty(0, dtype=np.int64)
            return {"ts": ei, "close_ts": ei, "o": ef, "h": ef, "l": ef, "c": ef, "v": ef}
        cts = np.asarray(bars["close_ts"], dtype=np.int64)
        idx = int(np.searchsorted(cts, int(as_of_close_ts), side="right"))
        return {k: np.asarray(v[:idx]) for k, v in bars.items()}


_CACHED_PURE_ENG: Any | None = None
_TRIED_LOAD_ENG: bool = False


def _get_readonly_pure_engine() -> Any | None:
    global _CACHED_PURE_ENG, _TRIED_LOAD_ENG
    if _TRIED_LOAD_ENG:
        return _CACHED_PURE_ENG
    _TRIED_LOAD_ENG = True
    sys.dont_write_bytecode = True
    try:
        from backend.map_service.engine_bridge import load_master_pure_engine  # type: ignore
        mod, _ = load_master_pure_engine()
        _CACHED_PURE_ENG = mod
        return _CACHED_PURE_ENG
    except Exception:
        pass
    if DEFAULT_MASTER_ENGINE_PATH.exists():
        actual_sha = hashlib.sha256(DEFAULT_MASTER_ENGINE_PATH.read_bytes()).hexdigest()
        if actual_sha != EXPECTED_MASTER_SHA256:
            raise RuntimeError(f"Master Clean SHA mismatch: {actual_sha}")
        spec = importlib.util.spec_from_file_location("mplv_v31", str(DEFAULT_MASTER_ENGINE_PATH))
        if spec is not None and spec.loader is not None:
            mod = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = mod
            spec.loader.exec_module(mod)
            _CACHED_PURE_ENG = mod
            return _CACHED_PURE_ENG
    return None


def _extract_active_cycle_fast(
    htf_closed: dict[str, np.ndarray],
    m5_closed: dict[str, np.ndarray],
    tf_name: str,
    as_of_ts: int,
    eng: Any | None,
) -> dict[str, Any] | None:
    if len(htf_closed["ts"]) < 3 or len(m5_closed["ts"]) == 0:
        return None
    cur_px = float(m5_closed["c"][-1])
    if eng is not None:
        cy = eng.build_tf_cycle_state(htf_closed, tf_name, int(as_of_ts), sub_closed_bars=m5_closed)
        sd = int(cy.direction)
        cp = float(cy.checkpoint_price)
        if sd == 0 or bool(cy.tp2_hit) or cp <= 0.0:
            return None
        if (sd == 1 and cur_px < cp - 0.05) or (sd == -1 and cur_px > cp + 0.05):
            return None
        if any(f in ("FLOATING_NO_FRAME", "WRONG_SIDE_PIN", "FAKE_POST_WICK_GT50") for f in cy.fake_reasons):
            return None
        return {
            "tf": tf_name, "dir": sd, "sig_ts": int(cy.sig_ts), "sig_close_ts": int(cy.sig_close_ts),
            "sig_o": float(cy.sig_o), "sig_h": float(cy.sig_h), "sig_l": float(cy.sig_l), "sig_c": float(cy.sig_c),
            "cp": round(cp, 2), "anchor": round(float(cy.anchor_price), 2),
        }
    return None


def _compute_sniper_tail_zone(
    cy_info: dict[str, Any],
    depth_pct: int = 60,
) -> float | None:
    sd = int(cy_info["dir"])
    cp = float(cy_info["cp"])
    sig_h, sig_l = float(cy_info["sig_h"]), float(cy_info["sig_l"])
    sig_o, sig_c = float(cy_info["sig_o"]), float(cy_info["sig_c"])
    sig_mid = 0.5 * (sig_h + sig_l)
    pct = float(np.clip(depth_pct, 50, 95)) / 100.0

    if sd == 1:
        z_shallow = max(sig_mid, min(sig_o, sig_c))
        z_deep = min(cp, sig_l)
        span = max(z_shallow - z_deep, 1.20)
        return round(z_shallow - pct * span, 2)
    else:
        z_shallow = min(sig_mid, max(sig_o, sig_c))
        z_deep = max(cp, sig_h)
        span = max(z_deep - z_shallow, 1.20)
        return round(z_shallow + pct * span, 2)


def _find_boost_trigger_shelf(
    m5_closed: dict[str, np.ndarray],
    d1_cy: dict[str, Any] | None,
    h4_cy: dict[str, Any] | None,
    d1_sniper_px: float | None,
    h4_sniper_px: float | None,
    min_rr: float = 2.2,
    min_rvol: float = 1.20,
    max_bars: int = 18,
) -> tuple[int, float, int] | None:
    n5 = len(m5_closed["ts"])
    if n5 < 30:
        return None

    ts5, cts5 = m5_closed["ts"], m5_closed["close_ts"]
    o5, h5, l5, c5 = m5_closed["o"], m5_closed["h"], m5_closed["l"], m5_closed["c"]
    v5 = np.maximum(m5_closed["v"].astype(np.float64), 1.0)

    forbid_dir = 0
    if d1_cy is not None:
        d1_run = abs(float(c5[-1]) - float(d1_cy["anchor"]))
        if d1_run < 42.5:
            forbid_dir = -int(d1_cy["dir"])

    start_scan = max(25, n5 - max(4, int(max_bars)))
    for m in range(n5 - 1, start_scan - 1, -1):
        bar_cts = int(cts5[m])
        ict_dt = dt.datetime.fromtimestamp(bar_cts + 7 * 3600, tz=dt.timezone.utc)
        hm = ict_dt.hour * 60 + ict_dt.minute
        if (180 <= hm < 420) or (ict_dt.minute >= 50):
            continue

        om, hm_px, lm_px, cm = float(o5[m]), float(h5[m]), float(l5[m]), float(c5[m])
        op, cp_prev = float(o5[m - 1]), float(c5[m - 1])
        mid_prev = 0.5 * (op + cp_prev)
        rng = max(hm_px - lm_px, 1e-4)
        body = abs(cm - om)
        lo_w = min(om, cm) - lm_px
        up_w = hm_px - max(om, cm)

        bull_brake = (cm > om) and ((lo_w >= 0.42 * rng) or (cp_prev < op and cm >= mid_prev and body >= 0.35 * rng))
        bear_brake = (cm < om) and ((up_w >= 0.42 * rng) or (cp_prev > op and cm <= mid_prev and body >= 0.35 * rng))
        cand_dir = 1 if bull_brake else (-1 if bear_brake else 0)

        if cand_dir == 0 or cand_dir == forbid_dir:
            continue

        med_v = float(np.median(v5[m - 24 : m]))
        rvol = float(v5[m]) / max(med_v, 1.0)
        absorb_ok = (rvol >= min_rvol)

        is_in_sniper_zone = False
        rr_ok = False
        tp_span = 15.0

        if d1_cy is not None and d1_cy["dir"] == cand_dir and d1_sniper_px is not None:
            tp_span = 50.0
            sl_dist = abs(cm - float(d1_cy["cp"]))
            if (cand_dir == 1 and cm <= d1_sniper_px) or (cand_dir == -1 and cm >= d1_sniper_px):
                is_in_sniper_zone = True
                if sl_dist > 0.5 and (tp_span / sl_dist) >= min_rr:
                    rr_ok = True

        if not is_in_sniper_zone and h4_cy is not None and h4_cy["dir"] == cand_dir and h4_sniper_px is not None:
            tp_span = 15.0
            sl_dist = abs(cm - float(h4_cy["cp"]))
            if (cand_dir == 1 and cm <= h4_sniper_px) or (cand_dir == -1 and cm >= h4_sniper_px):
                is_in_sniper_zone = True
                if sl_dist > 0.5 and (tp_span / sl_dist) >= min_rr:
                    rr_ok = True

        if is_in_sniper_zone and (rr_ok or absorb_ok):
            shelf_px = round(lm_px if cand_dir == 1 else hm_px, 2)
            if m + 1 < n5:
                if cand_dir == 1 and float(np.min(l5[m + 1 :])) < shelf_px - 0.05:
                    continue
                if cand_dir == -1 and float(np.max(h5[m + 1 :])) > shelf_px + 0.05:
                    continue
            return int(ts5[m]), shelf_px, cand_dir

    return None


def _emit_flat_horizontal_segment(v_bars: dict[str, np.ndarray], start_ts_utc: int, level_price: float) -> list[dict[str, float | int]]:
    v_ts = v_bars["ts"]
    n_v = len(v_ts)
    if n_v == 0:
        return []
    i0 = max(0, min(n_v - 1, int(np.searchsorted(v_ts, int(start_ts_utc), side="left"))))
    return [{"time": int(v_ts[k]), "value": round(float(level_price), 2)} for k in range(i0, n_v)]


class MaePlaStructuralZonePocPlugin(BaseIndicatorPlugin):
    """MPLV V3.1 Overlay Plugin: Sniper Zones & Boost Triggers"""
    def compute(
        self,
        bars_map: dict[str, dict[str, np.ndarray]],
        view_tf: str,
        as_of_close_ts: int,
        params: dict[str, Any],
    ) -> dict[str, list[dict[str, float | int]]]:
        cutoff = int(as_of_close_ts)
        v_bars = filter_closed_bars(bars_map.get(view_tf), cutoff)
        m5_c = filter_closed_bars(bars_map.get("M5"), cutoff)
        h4_c = filter_closed_bars(bars_map.get("H4"), cutoff)
        d1_c = filter_closed_bars(bars_map.get("D1"), cutoff)

        empty_out: dict[str, list[dict[str, float | int]]] = {"d1_sniper_tail": [], "h4_sniper_tail": [], "boost_trigger_shelf": []}
        if len(v_bars["ts"]) == 0 or len(m5_c["ts"]) < 10:
            return empty_out

        sn_depth = int(params.get("sniper_depth_pct", 60))
        min_rr = float(params.get("boost_min_rr", 2.2))
        min_rvol = float(params.get("min_rvol_absorb", 1.20))
        shelf_bars = int(params.get("shelf_max_bars", 18))

        eng = _get_readonly_pure_engine()
        d1_cy = _extract_active_cycle_fast(d1_c, m5_c, "D1", cutoff, eng) if len(d1_c["ts"]) >= 3 else None
        h4_cy = _extract_active_cycle_fast(h4_c, m5_c, "H4", cutoff, eng) if len(h4_c["ts"]) >= 3 else None

        d1_px = _compute_sniper_tail_zone(d1_cy, sn_depth) if d1_cy else None
        h4_px = _compute_sniper_tail_zone(h4_cy, sn_depth) if h4_cy else None

        d1_series = _emit_flat_horizontal_segment(v_bars, int(d1_cy["sig_ts"]), float(d1_px)) if d1_cy and d1_px else []
        h4_series = _emit_flat_horizontal_segment(v_bars, int(h4_cy["sig_ts"]), float(h4_px)) if h4_cy and h4_px else []

        shelf_series: list[dict[str, float | int]] = []
        if str(view_tf).upper() in ("M1", "M5", "M15", "M30", "H1"):
            shelf = _find_boost_trigger_shelf(m5_c, d1_cy, h4_cy, d1_px, h4_px, min_rr, min_rvol, shelf_bars)
            if shelf is not None:
                shelf_series = _emit_flat_horizontal_segment(v_bars, shelf[0], shelf[1])

        return {"d1_sniper_tail": d1_series, "h4_sniper_tail": h4_series, "boost_trigger_shelf": shelf_series}


# ============================================================================
# Backtest MT5 (Baseline vs Convex Boost Position Sizing) - V3.1
# ============================================================================
def _fetch_mt5_bars_readonly(symbol: str = "XAUUSDm") -> dict[str, dict[str, np.ndarray]]:
    import MetaTrader5 as mt5  # type: ignore
    if not mt5.initialize():
        raise RuntimeError(f"MT5 Init Fail: {mt5.last_error()}")
    try:
        real_sym = symbol
        for cand in (symbol, "XAUUSDm", "XAUUSD", "GOLD"):
            info = mt5.symbol_info(cand)
            if info is not None and getattr(info, "visible", True):
                real_sym = cand
                break
        specs = [("M5", mt5.TIMEFRAME_M5, 300, 9000), ("H1", mt5.TIMEFRAME_H1, 3600, 2500), ("H4", mt5.TIMEFRAME_H4, 14400, 2500), ("D1", mt5.TIMEFRAME_D1, 86400, 1000)]
        out: dict[str, dict[str, np.ndarray]] = {}
        for name, tf_c, sec, cnt in specs:
            r = mt5.copy_rates_from_pos(real_sym, tf_c, 1, cnt)
            if r is not None and len(r) > 0:
                ts = np.asarray(r["time"], dtype=np.int64)
                order = np.argsort(ts, kind="mergesort")
                ts = ts[order]
                out[name] = {"ts": ts, "close_ts": ts + sec, "o": np.asarray(r["open"], dtype=np.float64)[order], "h": np.asarray(r["high"], dtype=np.float64)[order], "l": np.asarray(r["low"], dtype=np.float64)[order], "c": np.asarray(r["close"], dtype=np.float64)[order], "v": np.asarray(r["tick_volume"], dtype=np.float64)[order]}
        return out
    finally:
        mt5.shutdown()


def _load_npz_bars_readonly(npz_path: Path) -> dict[str, dict[str, np.ndarray]]:
    data = np.load(str(npz_path), allow_pickle=False)
    out: dict[str, dict[str, np.ndarray]] = {}
    for tf in ("M5", "H1", "H4", "D1"):
        if f"{tf}_ts" in data:
            out[tf] = {"ts": data[f"{tf}_ts"], "close_ts": data[f"{tf}_close_ts"], "o": data[f"{tf}_o"], "h": data[f"{tf}_h"], "l": data[f"{tf}_l"], "c": data[f"{tf}_c"], "v": data.get(f"{tf}_v", np.ones_like(data[f"{tf}_c"]))}
    return out


def run_real_backtest_comparison(bars_map: dict[str, dict[str, np.ndarray]], stress_cost_usd: float = 0.60) -> tuple[str, bool]:
    eng = _get_readonly_pure_engine()
    plug = MaePlaStructuralZonePocPlugin()
    m5, h4, d1 = bars_map["M5"], bars_map["H4"], bars_map["D1"]
    n5 = len(m5["ts"])

    zl_mismatches = 0
    check_idxs = np.linspace(min(120, n5 // 4), n5 - 5, num=min(15, max(3, n5 // 50)), dtype=int)
    for ci in check_idxs:
        cut_t = int(m5["close_ts"][int(ci)])
        f_out = plug.compute(bars_map, "M5", cut_t, {})
        t_out = plug.compute({k: filter_closed_bars(v, cut_t) for k, v in bars_map.items()}, "M5", cut_t, {})
        if f_out != t_out:
            zl_mismatches += 1

    modes = ("BASELINE_MAEPLA", "MPLV_V31_CONVEX_BOOST")
    trades: dict[str, list[dict[str, Any]]] = {m: [] for m in modes}
    busy: dict[str, int] = {m: 0 for m in modes}
    fired: dict[str, set[tuple[str, int]]] = {m: set() for m in modes}
    ts5, cts5, o5, h5, l5, c5, v5 = m5["ts"], m5["close_ts"], m5["o"], m5["h"], m5["l"], m5["c"], np.maximum(m5["v"].astype(np.float64), 1.0)
    
    # Log Diagnostics
    diag = {"total_signals": 0, "passed_depth": 0, "passed_rr": 0, "passed_rvol": 0, "total_boosted": 0}

    for i in range(60, n5 - 3):
        cur_cts = int(cts5[i])
        om, hm_px, lm_px, cm = float(o5[i]), float(h5[i]), float(l5[i]), float(c5[i])
        op, cp_prev = float(o5[i - 1]), float(c5[i - 1])
        if om == cm or ((cm > om) and (cp_prev > op) and (lm_px >= float(l5[i - 1]))):
            continue

        m5_s = {k: v[: i + 1] for k, v in m5.items()}
        h4_cy = _extract_active_cycle_fast(filter_closed_bars(h4, cur_cts), m5_s, "H4", cur_cts, eng)
        d1_cy = _extract_active_cycle_fast(filter_closed_bars(d1, cur_cts), m5_s, "D1", cur_cts, eng)
        cy = h4_cy if h4_cy is not None else d1_cy
        if cy is None or cur_cts <= int(cy["sig_close_ts"]):
            continue

        sd, cp = int(cy["dir"]), float(cy["cp"])
        sig_mid = 0.5 * (float(cy["sig_h"]) + float(cy["sig_l"]))
        bc_lo = min(cp, float(cy["sig_l"])) if sd == 1 else min(sig_mid, max(float(cy["sig_o"]), float(cy["sig_c"])))
        bc_hi = max(sig_mid, min(float(cy["sig_o"]), float(cy["sig_c"]))) if sd == 1 else max(cp, float(cy["sig_h"]))
        if not (lm_px <= bc_hi and hm_px >= bc_lo):
            continue

        rng, body, mid_prev = max(hm_px - lm_px, 1e-4), abs(cm - om), 0.5 * (op + cp_prev)
        lo_w, up_w = min(om, cm) - lm_px, hm_px - max(om, cm)
        is_m5_brake = (sd == 1 and cm > om and ((lo_w >= 0.42 * rng) or (cp_prev <= op and cm >= mid_prev))) or (sd == -1 and cm < om and ((up_w >= 0.42 * rng) or (cp_prev >= op and cm <= mid_prev)))
        if not is_m5_brake:
            continue

        diag["total_signals"] += 1
        d1_px = _compute_sniper_tail_zone(d1_cy, 60) if d1_cy else None
        h4_px = _compute_sniper_tail_zone(h4_cy, 60) if h4_cy else None
        is_boost = False
        sl_px = cp - 0.40 if sd == 1 else cp + 0.40
        risk = abs(cm - sl_px)

        if risk >= 1.20 and risk <= 28.0:
            tp_span = 50.0 if cy["tf"] == "D1" else 15.0
            
            in_sniper_zone = False
            if d1_px and ((sd == 1 and cm <= d1_px) or (sd == -1 and cm >= d1_px)):
                in_sniper_zone = True
                tp_span = 50.0
            elif h4_px and ((sd == 1 and cm <= h4_px) or (sd == -1 and cm >= h4_px)):
                in_sniper_zone = True
                tp_span = 15.0
                
            if in_sniper_zone:
                diag["passed_depth"] += 1
                med_v = float(np.median(v5[i - 24 : i]))
                rvol = float(v5[i]) / max(med_v, 1.0)
                
                rr_ok = (tp_span / risk) >= 2.2
                vol_ok = (rvol >= 1.20)
                
                if rr_ok: diag["passed_rr"] += 1
                if vol_ok: diag["passed_rvol"] += 1
                
                if rr_ok or vol_ok:
                    is_boost = True
                    diag["total_boosted"] += 1

            flags = {"BASELINE_MAEPLA": (1.0, True), "MPLV_V31_CONVEX_BOOST": (1.6 if is_boost else 1.0, True)}
            sig_k = (str(cy["tf"]), int(cy["sig_ts"]))

            for m_name, (w_mult, passed) in flags.items():
                if not passed or cur_cts <= busy[m_name] or sig_k in fired[m_name]:
                    continue
                tp_px = cm + sd * max(tp_span, 2.0 * risk)
                be_l, pnl_r, ex_ts = False, 0.0, int(cts5[-1])
                for j in range(i + 1, min(i + 192, n5)):
                    bh, bl = float(h5[j]), float(l5[j])
                    eff_sl = cm if be_l else sl_px
                    if (bl <= eff_sl if sd == 1 else bh >= eff_sl):
                        pnl_r = ((eff_sl - cm) * sd - stress_cost_usd) / risk
                        ex_ts = int(cts5[j])
                        break
                    if (bh >= tp_px if sd == 1 else bl <= tp_px):
                        pnl_r = ((tp_px - cm) * sd - stress_cost_usd) / risk
                        ex_ts = int(cts5[j])
                        break
                    if ((bh - cm) if sd == 1 else (cm - bl)) >= 1.15 * risk:
                        be_l = True
                else:
                    lj = min(i + 191, n5 - 1)
                    pnl_r = ((float(c5[lj]) - cm) * sd - stress_cost_usd) / risk
                    ex_ts = int(cts5[lj])
                busy[m_name] = ex_ts
                fired[m_name].add(sig_k)
                trades[m_name].append({"ts": cur_cts, "r": float(pnl_r * w_mult)})

    s_ts = int(cts5[int(n5 * 0.70)])

    def _st(tr: list[dict[str, Any]]) -> dict[str, float]:
        if not tr: return {"n": 0, "wr": 0.0, "pf": 0.0, "sr": 0.0, "dd": 0.0}
        a = np.array([x["r"] for x in tr])
        gp, gl = float(np.sum(a[a > 0])), abs(float(np.sum(a[a < 0])))
        eq = np.cumsum(np.insert(a, 0, 0.0))
        return {"n": len(a), "wr": round(100.0 * np.sum(a > 0) / len(a), 1), "pf": round(gp / gl if gl > 1e-9 else 9.9, 2), "sr": round(float(np.sum(a)), 2), "dd": round(float(np.max(np.maximum.accumulate(eq) - eq)), 2)}

    b_all, b_oos = _st(trades["BASELINE_MAEPLA"]), _st([t for t in trades["BASELINE_MAEPLA"] if t["ts"] > s_ts])
    v_all, v_oos = _st(trades["MPLV_V31_CONVEX_BOOST"]), _st([t for t in trades["MPLV_V31_CONVEX_BOOST"] if t["ts"] > s_ts])
    ok = (zl_mismatches == 0) and (v_all["pf"] >= b_all["pf"] - 0.05) and (v_all["sr"] > b_all["sr"])

    t_s = dt.datetime.fromtimestamp(int(ts5[0]) + 7 * 3600, tz=dt.timezone.utc).strftime("%Y-%m-%d")
    md = [
        f"# รายงานพิสูจน์ผล: Baseline แม่ปลาแท้ vs MPLV V3.1 (Convex Position Boost)",
        f"- ข้อมูล MT5: `{t_s}` ถึงล่าสุด (หักต้นทุน `$0.60`/ไม้) | Zero-Lookahead: `{zl_mismatches}` MISMATCH",
        f"- **สถิติการกรอง Boost (จากทั้งหมด {diag['total_signals']} สัญญาณเบรค):**",
        f"  - ผ่านเข้าลึก Sniper Zone (60%): `{diag['passed_depth']}` ไม้",
        f"  - ผ่านเกณฑ์ R:R > 2.2: `{diag['passed_rr']}` ไม้",
        f"  - ผ่านเกณฑ์วอลลุ่ม RVOL > 1.20x: `{diag['passed_rvol']}` ไม้",
        f"  - **เกิดการย้ำไม้ (Boost 1.6x) จริง: `{diag['total_boosted']}` ไม้**",
        "", "| ระบบ | N รวม | Win Rate % | Profit Factor | Total R | MaxDD (R) | OOS PF | OOS Total R |",
        "|---|---:|---:|---:|---:|---:|---:|---:|"
    ]
    lbl = {"BASELINE_MAEPLA": "1. Baseline แม่ปลาแท้", "MPLV_V31_CONVEX_BOOST": "2. Baseline + MPLV V3.1 (Boost 1.6x)"}
    for k in modes:
        a, oo = _st(trades[k]), _st([t for t in trades[k] if t["ts"] > s_ts])
        md.append(f"| **{lbl[k]}** | {a['n']} | {a['wr']:.1f}% | **{a['pf']:.2f}** | {a['sr']:+.2f}R | {a['dd']:.2f}R | {oo['pf']:.2f} | {oo['sr']:+.2f}R |")
    md.append(f"\n**สรุป:** **{'PASS' if ok else 'HOLD'}** (Total R: `{b_all['sr']:+.2f}R` -> `{v_all['sr']:+.2f}R`)")
    return "\n".join(md), ok


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--backtest-mt5", action="store_true")
    ap.add_argument("--npz", type=str, default="")
    ap.add_argument("--out-md", type=str, default="")
    ap.add_argument("--install-to", type=str, default="")
    args = ap.parse_args()
    if not args.backtest_mt5 and not args.npz:
        return
    bmap = _fetch_mt5_bars_readonly("XAUUSDm") if args.backtest_mt5 else _load_npz_bars_readonly(Path(args.npz))
    rep, passed = run_real_backtest_comparison(bmap)
    print(rep)
    if args.out_md:
        Path(args.out_md).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out_md).write_text(rep, encoding="utf-8")
        print(f"[SAVED] {args.out_md}")
    if args.install_to and passed:
        dst = Path(args.install_to) / "user_plugins" / "mplv_microstructure"
        dst.mkdir(parents=True, exist_ok=True)
        shutil.copy2(Path(__file__).resolve().parent / "manifest.json", dst / "manifest.json")
        shutil.copy2(Path(__file__).resolve().parent / "plugin.py", dst / "plugin.py")
        print(f"[INSTALLED] MPLV V3.1 ที่ {dst}")

if __name__ == "__main__":
    main()
