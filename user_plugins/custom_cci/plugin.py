# -*- coding: utf-8 -*-
"""User Plugin Example: Commodity Channel Index (CCI) — 10 TFs Causal."""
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


class CustomCciPlugin(BaseIndicatorPlugin):
    def compute(
        self,
        bars_map: dict[str, dict[str, np.ndarray]],
        view_tf: str,
        as_of_close_ts: int,
        params: dict[str, Any],
    ) -> dict[str, list[dict[str, float | int]]]:
        period = max(2, int(params.get("period", 20)))
        src_tf = resolve_source_tf(view_tf, params.get("source_tf"))
        v_bars = filter_closed_bars(bars_map.get(view_tf), as_of_close_ts)
        s_bars = filter_closed_bars(bars_map.get(src_tf), as_of_close_ts)
        n = len(s_bars["ts"])
        if len(v_bars["ts"]) == 0 or n < period:
            return {"cci": []}

        tp = (s_bars["h"].astype(np.float64) + s_bars["l"].astype(np.float64) + s_bars["c"].astype(np.float64)) / 3.0
        sma = calc_sma(tp, period)
        cci = np.full(n, np.nan, dtype=np.float64)
        for i in range(period - 1, n):
            win = tp[i - period + 1 : i + 1]
            md = float(np.mean(np.abs(win - sma[i])))
            cci[i] = (tp[i] - sma[i]) / (0.015 * md) if md > 1e-12 else 0.0

        return {"cci": align_series_causal(v_bars, s_bars["close_ts"], cci, as_of_close_ts)}
