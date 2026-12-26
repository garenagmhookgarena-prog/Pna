r"""
In-Memory 10-TF RingBuffer (M1, M5, M15, M30, H1, H4, H8, D1, W1, MN1)
แยกขาดระหว่าง:
  - closed_bars (pos >= 1): ใช้ส่งเข้า maepla_pure_engine.py (Closed-Bar Only 100%)
  - forming_bar (pos == 0): ใช้ส่ง delta อัปเดตแท่งล่าสุดบนกราฟ 60fps & พรีวิวไส้อนุมาน Stage-1
รองรับการสลับดูครบทั้ง 10 ไทม์เฟรมจาก RAM ใน < 15 ms และมี Offline Disk Cache (NPZ) สำหรับ Self-Healing Fallback
"""
from __future__ import annotations

import sys
import threading
import time
from pathlib import Path
from typing import Any

import numpy as np

from backend.core.clock_sync import compute_close_ts_array, is_monday_short_bar_utc
from backend.core.models_dto import CandleDTO
from backend.core.timeframes import ALL_TIMEFRAMES, TF_BY_CODE, normalize_tf

sys.dont_write_bytecode = True


def _empty_ohlc() -> dict[str, np.ndarray]:
    return {
        "ts": np.empty(0, dtype=np.int64),
        "close_ts": np.empty(0, dtype=np.int64),
        "o": np.empty(0, dtype=np.float64),
        "h": np.empty(0, dtype=np.float64),
        "l": np.empty(0, dtype=np.float64),
        "c": np.empty(0, dtype=np.float64),
        "v": np.empty(0, dtype=np.int64),
        "m1_count": np.empty(0, dtype=np.int32),
    }


def rates_structured_to_bars(rates: Any, tf: str) -> dict[str, np.ndarray]:
    """แปลง MT5 numpy structured array (เรียงเวลาเก่า -> ใหม่) เป็น dict[str, np.ndarray] มาตรฐาน"""
    tf_norm = normalize_tf(tf)
    if rates is None or len(rates) == 0:
        return _empty_ohlc()
    spec = TF_BY_CODE[tf_norm]
    ts = np.asarray(rates["time"], dtype=np.int64)
    o = np.asarray(rates["open"], dtype=np.float64)
    h = np.asarray(rates["high"], dtype=np.float64)
    l = np.asarray(rates["low"], dtype=np.float64)
    c = np.asarray(rates["close"], dtype=np.float64)
    v = np.asarray(rates["tick_volume"], dtype=np.int64) if "tick_volume" in rates.dtype.names else np.ones(len(ts), dtype=np.int64)

    # กันข้อมูลซ้ำหรือสลับลำดับ
    if len(ts) > 1 and not bool(np.all(ts[1:] > ts[:-1])):
        order = np.argsort(ts, kind="mergesort")
        ts, o, h, l, c, v = ts[order], o[order], h[order], l[order], c[order], v[order]
        _, uniq_idx = np.unique(ts, return_index=True)
        ts, o, h, l, c, v = ts[uniq_idx], o[uniq_idx], h[uniq_idx], l[uniq_idx], c[uniq_idx], v[uniq_idx]

    close_ts = compute_close_ts_array(ts, tf_norm, spec.tf_sec)
    if tf_norm == "D1":
        m1_cnt = np.array([180 if is_monday_short_bar_utc(int(t), "D1") else 1440 for t in ts], dtype=np.int32)
    else:
        m1_cnt = np.full(len(ts), max(1, spec.tf_sec // 60), dtype=np.int32)

    return {
        "ts": ts,
        "close_ts": close_ts,
        "o": o,
        "h": h,
        "l": l,
        "c": c,
        "v": v,
        "m1_count": m1_cnt,
    }


class MultiTFRingBuffer:
    """Thread-Safe In-Memory Cache เก็บแท่งปิดสมบูรณ์ (pos>=1) และแท่งกำลังวิ่ง (pos=0) ครบ 10 TFs"""

    def __init__(self, cache_dir: Path | str | None = None) -> None:
        self._lock = threading.RLock()
        self._closed: dict[str, dict[str, np.ndarray]] = {tf: _empty_ohlc() for tf in ALL_TIMEFRAMES}
        self._forming: dict[str, CandleDTO | None] = {tf: None for tf in ALL_TIMEFRAMES}
        self._last_update_ms: float = 0.0
        self._cache_dir = Path(cache_dir) if cache_dir is not None else None

    def set_tf_closed_bars(self, tf: str, bars: dict[str, np.ndarray]) -> bool:
        """
        อัปเดตแท่งปิดของไทม์เฟรม tf (จำกัดไม่เกิน spec.cache_bars)
        คืนค่า True หากมีแท่งปิดใหม่เพิ่มเข้ามา (bar_closed event!)
        """
        tf_norm = normalize_tf(tf)
        cap = TF_BY_CODE[tf_norm].cache_bars
        with self._lock:
            prev = self._closed[tf_norm]
            prev_last_ts = int(prev["ts"][-1]) if len(prev["ts"]) > 0 else -1
            if len(bars["ts"]) > cap:
                sl = slice(-cap, None)
                trimmed = {k: arr[sl].copy() for k, arr in bars.items()}
            else:
                trimmed = {k: arr.copy() for k, arr in bars.items()}
            self._closed[tf_norm] = trimmed
            self._last_update_ms = time.perf_counter() * 1000.0
            new_last_ts = int(trimmed["ts"][-1]) if len(trimmed["ts"]) > 0 else -1
            return new_last_ts > prev_last_ts

    def set_tf_forming_bar(self, tf: str, candle: CandleDTO | None) -> None:
        tf_norm = normalize_tf(tf)
        with self._lock:
            self._forming[tf_norm] = candle

    def get_closed_bars(self, tf: str) -> dict[str, np.ndarray]:
        tf_norm = normalize_tf(tf)
        with self._lock:
            b = self._closed[tf_norm]
            return {k: v.copy() for k, v in b.items()}

    def get_forming_bar(self, tf: str) -> CandleDTO | None:
        tf_norm = normalize_tf(tf)
        with self._lock:
            return self._forming[tf_norm]

    def get_all_10tf_closed(self) -> dict[str, dict[str, np.ndarray]]:
        with self._lock:
            return {tf: {k: v.copy() for k, v in self._closed[tf].items()} for tf in ALL_TIMEFRAMES}

    def get_engine_bars_map(self) -> dict[str, dict[str, np.ndarray]]:
        """
        คืน dict ที่ตรงคีย์มาตรฐานของ maepla_pure_engine.py:
        "MN", "W1", "D1", "H4", "H1", "M30", "M15", "M5" (และแถม "M1", "H8" สำหรับส่วนเสริม)
        """
        with self._lock:
            out: dict[str, dict[str, np.ndarray]] = {}
            for tf in ALL_TIMEFRAMES:
                copied = {k: v.copy() for k, v in self._closed[tf].items()}
                out[tf] = copied
                eng_key = TF_BY_CODE[tf].engine_tf
                if eng_key is not None and eng_key != tf:
                    out[eng_key] = copied
            return out

    def get_candles_for_ui(self, tf: str, limit: int = 800, include_forming: bool = True) -> list[dict[str, Any]]:
        """
        ดึงแท่งเทียนสำหรับส่งให้ Lightweight Charts v5 ทันทีจาก RAM (< 5 ms!)
        """
        tf_norm = normalize_tf(tf)
        with self._lock:
            b = self._closed[tf_norm]
            n = len(b["ts"])
            start = max(0, n - int(limit))
            ts = b["ts"][start:]
            o = b["o"][start:]
            h = b["h"][start:]
            l = b["l"][start:]
            c = b["c"][start:]
            v = b["v"][start:]
            out = [
                {
                    "time": int(ts[i]),
                    "open": round(float(o[i]), 2),
                    "high": round(float(h[i]), 2),
                    "low": round(float(l[i]), 2),
                    "close": round(float(c[i]), 2),
                    "volume": int(v[i]),
                }
                for i in range(len(ts))
            ]
            fb = self._forming[tf_norm]
            if include_forming and fb is not None:
                if not out or fb.time > out[-1]["time"]:
                    out.append({
                        "time": int(fb.time),
                        "open": round(float(fb.open), 2),
                        "high": round(float(fb.high), 2),
                        "low": round(float(fb.low), 2),
                        "close": round(float(fb.close), 2),
                        "volume": int(fb.volume),
                    })
                elif fb.time == out[-1]["time"]:
                    out[-1] = {
                        "time": int(fb.time),
                        "open": round(float(fb.open), 2),
                        "high": round(float(fb.high), 2),
                        "low": round(float(fb.low), 2),
                        "close": round(float(fb.close), 2),
                        "volume": int(fb.volume),
                    }
            return out

    def latest_closed_ts(self, tf: str = "M5") -> int:
        tf_norm = normalize_tf(tf)
        with self._lock:
            arr = self._closed[tf_norm]["close_ts"]
            return int(arr[-1]) if len(arr) > 0 else 0

    def counts_summary(self) -> dict[str, int]:
        with self._lock:
            return {tf: int(len(self._closed[tf]["ts"])) for tf in ALL_TIMEFRAMES}

    def save_offline_cache(self, symbol: str) -> Path | None:
        if self._cache_dir is None:
            return None
        self._cache_dir.mkdir(parents=True, exist_ok=True)
        out_path = self._cache_dir / f"ringbuffer_{symbol}.npz"
        arrays: dict[str, np.ndarray] = {}
        with self._lock:
            for tf in ALL_TIMEFRAMES:
                for k, arr in self._closed[tf].items():
                    arrays[f"{tf}__{k}"] = arr
        np.savez_compressed(out_path, **arrays)
        return out_path

    def load_offline_cache(self, symbol: str) -> bool:
        if self._cache_dir is None:
            return False
        in_path = self._cache_dir / f"ringbuffer_{symbol}.npz"
        if not in_path.exists():
            return False
        data = np.load(in_path)
        loaded_any = False
        with self._lock:
            for tf in ALL_TIMEFRAMES:
                if f"{tf}__ts" not in data:
                    continue
                bars = {
                    k: data[f"{tf}__{k}"].copy()
                    for k in ("ts", "close_ts", "o", "h", "l", "c", "v", "m1_count")
                    if f"{tf}__{k}" in data
                }
                if len(bars.get("ts", ())) > 0:
                    self._closed[tf] = bars
                    loaded_any = True
        return loaded_any


class BarRingBuffer(MultiTFRingBuffer):
    """
    Wrapper เชื่อมตรงกับ CockpitRuntimeState ใน routes.py:
      - warmup_from_worker(worker, symbol)
      - get_bars_map() -> dict[str, dict[str, np.ndarray]] ครบทั้ง 10 TFs (+ alias MN)
    """

    def __init__(self, cache_dir: Path | str | None = None) -> None:
        super().__init__(cache_dir=cache_dir)
        self._linked_worker: Any | None = None

    def warmup_from_worker(self, worker: Any, symbol: str = "XAUUSDm") -> dict[str, int]:
        self._linked_worker = worker
        if worker is not None and hasattr(worker, "ring_buffer"):
            rb = worker.ring_buffer
            for tf in ALL_TIMEFRAMES:
                b = rb.get_closed_bars(tf)
                if len(b["ts"]) > 0:
                    self.set_tf_closed_bars(tf, b)
                fb = rb.get_forming_bar(tf)
                if fb is not None:
                    self.set_tf_forming_bar(tf, fb)
        return self.counts_summary()

    def get_bars_map(self) -> dict[str, dict[str, np.ndarray]]:
        if self._linked_worker is not None and hasattr(self._linked_worker, "ring_buffer"):
            live_map = self._linked_worker.ring_buffer.get_engine_bars_map()
            if live_map and len(live_map.get("M5", {}).get("ts", ())) > 0:
                return live_map
        return self.get_engine_bars_map()
