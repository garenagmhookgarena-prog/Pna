# -*- coding: utf-8 -*-
"""Built-in Plugin: Wilder ATR Monitor (Supports all 10 TFs Causal)."""
from __future__ import annotations

import sys
from typing import Any

import numpy as np

from backend.plugins.base_plugin import (
    BaseIndicatorPlugin,
    align_series_causal,
    calc_atr_wilder,
    filter_closed_bars,
    resolve_source_tf,
)

sys.dont_write_bytecode = True


class AtrMonitorPlugin(BaseIndicatorPlugin):
    def compute(
        self,
        bars_map: dict[str, dict[str, np.ndarray]],
        view_tf: str,
        as_of_close_ts: int,
        params: dict[str, Any],
    ) -> dict[str, list[dict[str, float | int]]]:
        period = max(2, int(params.get("period", 14)))
        src_tf = resolve_source_tf(view_tf, params.get("source_tf", "M15"))
        v_bars = filter_closed_bars(bars_map.get(view_tf), as_of_close_ts)
        s_bars = filter_closed_bars(bars_map.get(src_tf), as_of_close_ts)
        if len(v_bars["ts"]) == 0 or len(s_bars["ts"]) < period + 1:
            return {"atr_usd": []}
        atr_vals = calc_atr_wilder(s_bars["h"], s_bars["l"], s_bars["c"], period)
        return {"atr_usd": align_series_causal(v_bars, s_bars["close_ts"], atr_vals, as_of_close_ts)}
