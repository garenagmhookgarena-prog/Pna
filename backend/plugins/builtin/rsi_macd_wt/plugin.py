# -*- coding: utf-8 -*-
"""Built-in Plugin: RSI + MACD + WaveTrend (10 TFs Causal)."""
from __future__ import annotations

import sys
from typing import Any

import numpy as np

from backend.plugins.base_plugin import (
    BaseIndicatorPlugin,
    align_series_causal,
    calc_ema,
    calc_wilders_rma,
    filter_closed_bars,
    resolve_source_tf,
)

sys.dont_write_bytecode = True


class RsiMacdWtPlugin(BaseIndicatorPlugin):
    def compute(
        self,
        bars_map: dict[str, dict[str, np.ndarray]],
        view_tf: str,
        as_of_close_ts: int,
        params: dict[str, Any],
    ) -> dict[str, list[dict[str, float | int]]]:
        rsi_p = max(2, int(params.get("rsi_period", 14)))
        m_fast = max(2, int(params.get("macd_fast", 12)))
        m_slow = max(3, int(params.get("macd_slow", 26)))
        m_sig = max(2, int(params.get("macd_signal", 9)))
        src_tf = resolve_source_tf(view_tf, params.get("source_tf"))

        v_bars = filter_closed_bars(bars_map.get(view_tf), as_of_close_ts)
        s_bars = filter_closed_bars(bars_map.get(src_tf), as_of_close_ts)
        n = len(s_bars["ts"])
        if len(v_bars["ts"]) == 0 or n < 5:
            return {"rsi": [], "macd_hist": [], "wt1": []}

        c = s_bars["c"].astype(np.float64)
        h = s_bars["h"].astype(np.float64)
        l = s_bars["l"].astype(np.float64)

        # RSI
        diff = np.diff(c, prepend=c[0])
        gains = np.where(diff > 0, diff, 0.0)
        losses = np.where(diff < 0, -diff, 0.0)
        avg_g = calc_wilders_rma(gains, rsi_p)
        avg_l = calc_wilders_rma(losses, rsi_p)
        rsi = np.full(n, np.nan, dtype=np.float64)
        valid_r = ~np.isnan(avg_g) & ~np.isnan(avg_l)
        rs = np.where(avg_l > 1e-12, avg_g / np.maximum(avg_l, 1e-12), 100.0)
        rsi[valid_r] = 100.0 - (100.0 / (1.0 + rs[valid_r]))

        # MACD Histogram
        macd_line = calc_ema(c, m_fast) - calc_ema(c, m_slow)
        sig_line = calc_ema(macd_line, m_sig)
        macd_hist = macd_line - sig_line

        # WaveTrend (LazyBear n1=10, n2=21)
        ap = (h + l + c) / 3.0
        esa = calc_ema(ap, 10)
        d = calc_ema(np.abs(ap - esa), 10)
        ci = np.where(d > 1e-12, (ap - esa) / (0.015 * np.maximum(d, 1e-12)), 0.0)
        wt1 = calc_ema(ci, 21)

        s_cts = s_bars["close_ts"]
        return {
            "rsi": align_series_causal(v_bars, s_cts, rsi, as_of_close_ts),
            "macd_hist": align_series_causal(v_bars, s_cts, macd_hist, as_of_close_ts),
            "wt1": align_series_causal(v_bars, s_cts, wt1, as_of_close_ts),
        }
