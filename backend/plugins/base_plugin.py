# -*- coding: utf-8 -*-
"""
Base Indicator Plugin & 10-Timeframe Causal Alignment Helpers
==============================================================
- รองรับครบ 10 ไทม์เฟรม: M1, M5, M15, M30, H1, H4, H8, D1, W1, MN1
- 100% Causal (Zero-Lookahead): ใช้เฉพาะแท่งปิดที่มี close_ts <= as_of_close_ts เท่านั้น
- Multi-TF Step Alignment: เมื่อ source_tf สูงกว่า view_tf จะจับคู่เฉพาะแท่งใหญ่ที่ปิดจบแล้ว (htf_close_ts <= view_close_ts)
"""
from __future__ import annotations

import sys
from abc import ABC, abstractmethod
from typing import Any

import numpy as np

sys.dont_write_bytecode = True

ALL_10_TIMEFRAMES: tuple[str, ...] = ("M1", "M5", "M15", "M30", "H1", "H4", "H8", "D1", "W1", "MN1")


def filter_closed_bars(bars: dict[str, np.ndarray] | None, as_of_close_ts: int) -> dict[str, np.ndarray]:
    """ตัดข้อมูลให้เหลือเฉพาะแท่งปิดที่ close_ts <= as_of_close_ts (Zero-Lookahead 100%)"""
    if not bars or "ts" not in bars or len(bars["ts"]) == 0:
        empty_f = np.empty(0, dtype=np.float64)
        empty_i = np.empty(0, dtype=np.int64)
        return {"ts": empty_i, "close_ts": empty_i, "o": empty_f, "h": empty_f, "l": empty_f, "c": empty_f, "v": empty_f}
    cts = np.asarray(bars["close_ts"], dtype=np.int64)
    idx = int(np.searchsorted(cts, int(as_of_close_ts), side="right"))
    return {k: np.asarray(v[:idx]) for k, v in bars.items()}


def resolve_source_tf(view_tf: str, param_source_tf: str | None) -> str:
    tf = str(param_source_tf or "CURRENT").upper()
    if tf == "CURRENT" or tf not in ALL_10_TIMEFRAMES:
        v = str(view_tf).upper()
        return v if v in ALL_10_TIMEFRAMES else "M5"
    return tf


def align_series_causal(
    view_bars: dict[str, np.ndarray],
    src_close_ts: np.ndarray,
    src_values: np.ndarray,
    as_of_close_ts: int,
) -> list[dict[str, float | int]]:
    """
    จัดแนวข้อมูลซีรีส์จาก source_tf ให้ตรงแกนเวลาของ view_tf แบบ Causal 100%:
      - สำหรับแท่งปิดของ view_tf แต่ละแท่ง (view_close_ts <= as_of_close_ts)
      - เลือกค่าล่าสุดของ source_tf ที่มี src_close_ts <= view_close_ts (ไม่มีวันแอบอ่านแท่งอนาคต!)
      - ส่งออกเป็น [{"time": int(bar_ts_utc), "value": float(val)}] สำหรับ Lightweight Charts v5
    """
    v_ts = np.asarray(view_bars["ts"], dtype=np.int64)
    v_cts = np.asarray(view_bars["close_ts"], dtype=np.int64)
    if len(v_ts) == 0 or len(src_close_ts) == 0 or len(src_values) == 0:
        return []

    s_cts = np.asarray(src_close_ts, dtype=np.int64)
    s_val = np.asarray(src_values, dtype=np.float64)
    valid_src_end = int(np.searchsorted(s_cts, int(as_of_close_ts), side="right"))
    if valid_src_end <= 0:
        return []
    s_cts = s_cts[:valid_src_end]
    s_val = s_val[:valid_src_end]

    out: list[dict[str, float | int]] = []
    # np.searchsorted vectorized สำหรับทุกแท่ง view_bars ที่ close_ts <= as_of_close_ts
    valid_v_end = int(np.searchsorted(v_cts, int(as_of_close_ts), side="right"))
    if valid_v_end <= 0:
        return []
    idxs = np.searchsorted(s_cts, v_cts[:valid_v_end], side="right") - 1
    for i in range(valid_v_end):
        si = int(idxs[i])
        if si < 0:
            continue
        val = float(s_val[si])
        if np.isnan(val) or np.isinf(val):
            continue
        out.append({"time": int(v_ts[i]), "value": round(val, 4)})
    return out


def calc_ema(arr: np.ndarray, period: int) -> np.ndarray:
    n = len(arr)
    out = np.full(n, np.nan, dtype=np.float64)
    if n == 0 or period < 1:
        return out
    alpha = 2.0 / (float(period) + 1.0)
    out[0] = float(arr[0])
    for i in range(1, n):
        out[i] = alpha * float(arr[i]) + (1.0 - alpha) * out[i - 1]
    return out


def calc_sma(arr: np.ndarray, period: int) -> np.ndarray:
    n = len(arr)
    out = np.full(n, np.nan, dtype=np.float64)
    if n < period or period < 1:
        return out
    csum = np.cumsum(np.insert(arr.astype(np.float64), 0, 0.0))
    out[period - 1 :] = (csum[period:] - csum[:-period]) / float(period)
    return out


def calc_wilders_rma(arr: np.ndarray, period: int) -> np.ndarray:
    n = len(arr)
    out = np.full(n, np.nan, dtype=np.float64)
    if n < period or period < 1:
        return out
    out[period - 1] = float(np.mean(arr[:period]))
    alpha = 1.0 / float(period)
    for i in range(period, n):
        out[i] = (1.0 - alpha) * out[i - 1] + alpha * float(arr[i])
    return out


def calc_atr_wilder(h: np.ndarray, l: np.ndarray, c: np.ndarray, period: int = 14) -> np.ndarray:
    n = len(c)
    if n < 2:
        return np.full(n, np.nan, dtype=np.float64)
    tr = np.empty(n, dtype=np.float64)
    tr[0] = float(h[0] - l[0])
    tr[1:] = np.maximum(
        h[1:] - l[1:],
        np.maximum(np.abs(h[1:] - c[:-1]), np.abs(l[1:] - c[:-1])),
    )
    return calc_wilders_rma(tr, period)


class BaseIndicatorPlugin(ABC):
    """
    สัญญาปลั๊กอินอินดิเคเตอร์เสริม (แยกขาดจากสมองแม่ปลา 100%):
    - รองรับข้อมูลครบทั้ง 10 ไทม์เฟรม (M1, M5, M15, M30, H1, H4, H8, D1, W1, MN1)
    - ห้ามอ่านแท่งอนาคตเกิน as_of_close_ts (Causal 100%)
    - หากเลือก source_tf สูงกว่า view_tf ให้ align ด้วย close_ts <= bar_close_ts
    """
    @abstractmethod
    def compute(
        self,
        bars_map: dict[str, dict[str, np.ndarray]],
        view_tf: str,
        as_of_close_ts: int,
        params: dict[str, Any],
    ) -> dict[str, list[dict[str, float | int]]]:
        raise NotImplementedError
