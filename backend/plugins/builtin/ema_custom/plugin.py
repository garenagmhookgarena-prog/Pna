# -*- coding: utf-8 -*-
"""Built-in Plugin: Custom EMA Ribbon (10 TFs Causal)."""
from __future__ import annotations

import sys
from typing import Any

import numpy as np

from backend.plugins.base_plugin import (
    BaseIndicatorPlugin,
    align_series_causal,
    calc_ema,
    filter_closed_bars,
    resolve_source_tf,
)

sys.dont_write_bytecode = True


class EmaCustomPlugin(BaseIndicatorPlugin):
    def compute(
        self,
        bars_map: dict[str, dict[str, np.ndarray]],
        view_tf: str,
        as_of_close_ts: int,
        params: dict[str, Any],
    ) -> dict[str, list[dict[str, float | int]]]:
        p_fast = max(2, int(params.get("period_fast", 20)))
        p_slow = max(2, int(params.get("period_slow", 50)))
        src_tf = resolve_source_tf(view_tf, params.get("source_tf"))
        v_bars = filter_closed_bars(bars_map.get(view_tf), as_of_close_ts)
        s_bars = filter_closed_bars(bars_map.get(src_tf), as_of_close_ts)
        if len(v_bars["ts"]) == 0 or len(s_bars["ts"]) == 0:
            return {"ema_fast": [], "ema_slow": []}
        ema_f = calc_ema(s_bars["c"], p_fast)
        ema_s = calc_ema(s_bars["c"], p_slow)
        return {
            "ema_fast": align_series_causal(v_bars, s_bars["close_ts"], ema_f, as_of_close_ts),
            "ema_slow": align_series_causal(v_bars, s_bars["close_ts"], ema_s, as_of_close_ts),
        }
