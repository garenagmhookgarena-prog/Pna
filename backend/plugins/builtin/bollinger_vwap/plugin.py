# -*- coding: utf-8 -*-
"""Built-in Plugin: Bollinger Bands + Causal Daily VWAP (10 TFs)."""
from __future__ import annotations

import sys
from typing import Any

import numpy as np

from backend.plugins.base_plugin import (
    BaseIndicatorPlugin,
    align_series_causal,
    calc_sma,
    filter_closed_bars,
    resolve_source_tf,
)

sys.dont_write_bytecode = True


class BollingerVwapPlugin(BaseIndicatorPlugin):
    def compute(
        self,
        bars_map: dict[str, dict[str, np.ndarray]],
        view_tf: str,
        as_of_close_ts: int,
        params: dict[str, Any],
    ) -> dict[str, list[dict[str, float | int]]]:
        period = max(5, int(params.get("bb_period", 20)))
        std_mul = float(params.get("bb_std", 2.0))
        src_tf = resolve_source_tf(view_tf, params.get("source_tf"))
        v_bars = filter_closed_bars(bars_map.get(view_tf), as_of_close_ts)
        s_bars = filter_closed_bars(bars_map.get(src_tf), as_of_close_ts)
        n = len(s_bars["ts"])
        if len(v_bars["ts"]) == 0 or n == 0:
            return {"bb_upper": [], "bb_mid": [], "bb_lower": [], "daily_vwap": []}

        c = s_bars["c"].astype(np.float64)
        h = s_bars["h"].astype(np.float64)
        l = s_bars["l"].astype(np.float64)
        v = np.maximum(s_bars.get("v", np.ones(n, dtype=np.float64)).astype(np.float64), 1.0)

        mid = calc_sma(c, period)
        upper = np.full(n, np.nan, dtype=np.float64)
        lower = np.full(n, np.nan, dtype=np.float64)
        for i in range(period - 1, n):
            sd = float(np.std(c[i - period + 1 : i + 1]))
            upper[i] = mid[i] + std_mul * sd
            lower[i] = mid[i] - std_mul * sd

        # Causal Daily VWAP (รีเซ็ตทุกวัน UTC+0 = 07:00 ICT)
        typ = (h + l + c) / 3.0
        vwap = np.empty(n, dtype=np.float64)
        cur_day = -1
        cum_pv = 0.0
        cum_v = 0.0
        ts_arr = s_bars["ts"]
        for i in range(n):
            d_id = int(ts_arr[i]) // 86400
            if d_id != cur_day:
                cur_day = d_id
                cum_pv = 0.0
                cum_v = 0.0
            cum_pv += float(typ[i]) * float(v[i])
            cum_v += float(v[i])
            vwap[i] = cum_pv / max(cum_v, 1.0)

        s_cts = s_bars["close_ts"]
        return {
            "bb_upper": align_series_causal(v_bars, s_cts, upper, as_of_close_ts),
            "bb_mid": align_series_causal(v_bars, s_cts, mid, as_of_close_ts),
            "bb_lower": align_series_causal(v_bars, s_cts, lower, as_of_close_ts),
            "daily_vwap": align_series_causal(v_bars, s_cts, vwap, as_of_close_ts),
        }
