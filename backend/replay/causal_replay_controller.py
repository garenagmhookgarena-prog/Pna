r"""
CausalReplayController — โหมดจำลองย้อนหลัง 10 ไทม์เฟรม (`M1..MN1` แบบ 0 Lookahead 100%!)
========================================================================================
กฎเหล็กด้าน Zero-Lookahead ในโหมด [SIM]:
  1. ณ เวลาจำลอง `sim_as_of_ts` ทุกไทม์เฟรมทั้ง 10 ระดับ (`M1, M5, M15, M30, H1, H4, H8, D1, W1, MN1`)
     จะถูกตัด Hard Cutoff เฉพาะแท่งที่ปิดสมบูรณ์แล้ว (`close_ts <= sim_as_of_ts`) เท่านั้น!
  2. สำหรับแท่งกำลังก่อตัว (`forming_bar`) ของไทม์เฟรมใหญ่ (`M15, M30, H1, H4, H8, D1, W1, MN1`):
     **ห้ามอ่านแท่งอนาคตจาก array ดิบของ TF ใหญ่นั้นเด็ดขาด!**
     ต้องประกอบ (synthesize) แท่งกำลังก่อตัวขึ้นสดๆ จากแท่งย่อย `M1` (หรือ `M5` หาก `M1` ไปไม่ถึง)
     เฉพาะแท่งย่อยที่มี `bar_open_ts <= ts` และ `close_ts <= sim_as_of_ts` เท่านั้น!
     -> พิสูจน์ได้ว่าไม่มีวันแอบเห็น High / Low / Close อนาคตของแท่ง H4 / H8 / D1 / W1 / MN1 100%!
"""
from __future__ import annotations

import sys
import threading
from dataclasses import dataclass
from typing import Any

import numpy as np

from backend.core.clock_sync import floor_bar_open_ts_utc, fmt_ict
from backend.core.models_dto import CandleDTO
from backend.core.timeframes import ALL_TIMEFRAMES, TF_BY_CODE, normalize_tf

sys.dont_write_bytecode = True


@dataclass(frozen=True)
class ReplayStatusDTO:
    active: bool
    playing: bool
    speed_x: float
    step_tf: str
    sim_as_of_ts_utc: int
    sim_as_of_ict: str
    min_ts_utc: int
    max_ts_utc: int
    current_bid: float
    current_ask: float
    progress_pct: float


class CausalReplayController:
    """
    ตัวควบคุมเวลาจำลอง [SIM REPLAY] รองรับ Step M1/M5/M15/H1, Play 1x..10x, Pause, Jump วัน-เวลา
    และสร้าง 10-TF Causal Cutoff Dataset แบบ Zero-Lookahead 100%
    """

    def __init__(self, full_bars_10tf: dict[str, dict[str, np.ndarray]] | None = None, spread_usd: float = 0.16) -> None:
        self._lock = threading.RLock()
        self._full: dict[str, dict[str, np.ndarray]] = {}
        self._spread_usd = float(spread_usd)
        self._active: bool = False
        self._playing: bool = False
        self._speed_x: float = 1.0
        self._step_tf: str = "M5"
        self._sim_ts: int = 0
        self._min_ts: int = 0
        self._max_ts: int = 0
        if full_bars_10tf is not None:
            self.load_dataset(full_bars_10tf)

    def load_dataset(self, full_bars_10tf: dict[str, dict[str, np.ndarray]]) -> None:
        with self._lock:
            self._full = {}
            for tf in ALL_TIMEFRAMES:
                src = full_bars_10tf.get(tf)
                if src is not None:
                    self._full[tf] = {k: np.asarray(v).copy() for k, v in src.items()}
            m5 = self._full.get("M5")
            if m5 is not None and len(m5["close_ts"]) > 20:
                self._min_ts = int(m5["close_ts"][min(20, len(m5["close_ts"]) - 1)])
                self._max_ts = int(m5["close_ts"][-1])
                if self._sim_ts < self._min_ts or self._sim_ts > self._max_ts:
                    # เริ่มต้นถอยหลัง ~24 ชม. จากแท่งล่าสุดเพื่อให้กด Step ซ้อมมือได้ทันที
                    default_start = max(self._min_ts, self._max_ts - 24 * 3600)
                    idx = int(np.searchsorted(m5["close_ts"], default_start, side="left"))
                    self._sim_ts = int(m5["close_ts"][min(idx, len(m5["close_ts"]) - 1)])

    def start_sim(self, start_ts_utc: int | None = None, step_tf: str = "M5") -> ReplayStatusDTO:
        with self._lock:
            self._step_tf = normalize_tf(step_tf)
            self._active = True
            self._playing = False
            if start_ts_utc is not None and self._min_ts > 0:
                self.jump_to(int(start_ts_utc))
            elif self._sim_ts == 0 and self._max_ts > 0:
                self._sim_ts = max(self._min_ts, self._max_ts - 24 * 3600)
            return self.get_status()

    def stop_sim(self) -> ReplayStatusDTO:
        with self._lock:
            self._active = False
            self._playing = False
            return self.get_status()

    def set_playing(self, playing: bool, speed_x: float | None = None) -> ReplayStatusDTO:
        with self._lock:
            self._playing = bool(playing) if self._active else False
            if speed_x is not None:
                self._speed_x = max(0.5, min(20.0, float(speed_x)))
            return self.get_status()

    def set_step_tf(self, step_tf: str) -> ReplayStatusDTO:
        with self._lock:
            self._step_tf = normalize_tf(step_tf)
            return self.get_status()

    def jump_to(self, target_ts_utc: int) -> ReplayStatusDTO:
        with self._lock:
            if self._max_ts <= 0:
                return self.get_status()
            clamped = max(self._min_ts, min(self._max_ts, int(target_ts_utc)))
            ref = self._full.get(self._step_tf) or self._full.get("M5")
            if ref is not None and len(ref["close_ts"]) > 0:
                idx = int(np.searchsorted(ref["close_ts"], clamped, side="right")) - 1
                idx = max(0, min(idx, len(ref["close_ts"]) - 1))
                self._sim_ts = int(ref["close_ts"][idx])
            else:
                self._sim_ts = clamped
            return self.get_status()

    def step_bars(self, n_bars: int = 1, step_tf: str | None = None) -> ReplayStatusDTO:
        """เดินหน้า (หรือถอยหลังหาก n_bars < 0) ทีละ n แท่งตาม step_tf ที่กำหนด"""
        with self._lock:
            tf = normalize_tf(step_tf) if step_tf is not None else self._step_tf
            ref = self._full.get(tf) or self._full.get("M5")
            if ref is None or len(ref["close_ts"]) == 0:
                return self.get_status()
            cts = ref["close_ts"]
            cur_idx = int(np.searchsorted(cts, self._sim_ts, side="right")) - 1
            next_idx = max(0, min(len(cts) - 1, cur_idx + int(n_bars)))
            self._sim_ts = int(cts[next_idx])
            if next_idx >= len(cts) - 1:
                self._playing = False
            return self.get_status()

    def get_current_bid_ask(self) -> tuple[float, float]:
        with self._lock:
            bid = self._price_at_cutoff(self._sim_ts)
            ask = round(bid + self._spread_usd, 2)
            return bid, ask

    def _price_at_cutoff(self, cutoff_ts: int) -> float:
        for tf in ("M1", "M5"):
            b = self._full.get(tf)
            if b is not None and len(b["close_ts"]) > 0:
                idx = int(np.searchsorted(b["close_ts"], cutoff_ts, side="right")) - 1
                if idx >= 0:
                    return round(float(b["c"][idx]), 2)
        return 0.0

    def get_status(self) -> ReplayStatusDTO:
        with self._lock:
            bid, ask = self.get_current_bid_ask()
            span = max(1, self._max_ts - self._min_ts)
            pct = round(100.0 * max(0, self._sim_ts - self._min_ts) / span, 2) if self._max_ts > self._min_ts else 0.0
            return ReplayStatusDTO(
                active=self._active,
                playing=self._playing,
                speed_x=self._speed_x,
                step_tf=self._step_tf,
                sim_as_of_ts_utc=self._sim_ts,
                sim_as_of_ict=fmt_ict(self._sim_ts) if self._sim_ts > 0 else "",
                min_ts_utc=self._min_ts,
                max_ts_utc=self._max_ts,
                current_bid=bid,
                current_ask=ask,
                progress_pct=pct,
            )

    def get_causal_closed_bars_map(self, cutoff_ts: int | None = None) -> dict[str, dict[str, np.ndarray]]:
        """
        ตัดข้อมูลแบบ Hard Cutoff (close_ts <= cutoff_ts) ครบทั้ง 10 TFs (+ alias "MN" สำหรับเอนจิน)
        รับประกัน 0 Lookahead 100%!
        """
        with self._lock:
            cut = int(self._sim_ts if cutoff_ts is None else cutoff_ts)
            out: dict[str, dict[str, np.ndarray]] = {}
            for tf in ALL_TIMEFRAMES:
                src = self._full.get(tf)
                if src is None or len(src["close_ts"]) == 0:
                    continue
                n_keep = int(np.searchsorted(src["close_ts"], cut, side="right"))
                sliced = {k: arr[:n_keep].copy() for k, arr in src.items()}
                out[tf] = sliced
                eng_key = TF_BY_CODE[tf].engine_tf
                if eng_key is not None and eng_key != tf:
                    out[eng_key] = sliced
            return out

    def synthesize_forming_bar(self, tf: str, cutoff_ts: int | None = None) -> CandleDTO | None:
        """
        สร้างแท่งกำลังก่อตัว (forming_bar) ของไทม์เฟรม tf ณ cutoff_ts จากแท่งย่อย M1/M5 ที่ปิดแล้วเท่านั้น!
        ห้ามแตะแท่งในอนาคตของ array tf ใหญ่เด็ดขาด -> Zero-Lookahead 100%!
        """
        tf_norm = normalize_tf(tf)
        spec = TF_BY_CODE[tf_norm]
        with self._lock:
            cut = int(self._sim_ts if cutoff_ts is None else cutoff_ts)
            bar_open_ts = floor_bar_open_ts_utc(cut, tf_norm, spec.tf_sec)
            # ถ้าแท่งที่เปิดตอน bar_open_ts ปิดจบพอดีที่ cut -> ไม่มี forming_bar ค้าง
            tf_closed = self._full.get(tf_norm)
            if tf_closed is not None and len(tf_closed["close_ts"]) > 0:
                n_c = int(np.searchsorted(tf_closed["close_ts"], cut, side="right"))
                if n_c > 0 and int(tf_closed["ts"][n_c - 1]) >= bar_open_ts:
                    return None

            # เลือกแหล่งแท่งย่อยที่ละเอียดที่สุดที่ครอบคลุม [bar_open_ts, cut]
            sub_candidates = [sub for sub in ("M1", "M5", "M15", "H1") if TF_BY_CODE[sub].tf_sec < spec.tf_sec]
            for sub_tf in sub_candidates:
                sub = self._full.get(sub_tf)
                if sub is None or len(sub["ts"]) == 0:
                    continue
                # เลือกเฉพาะแท่งย่อยที่ ts >= bar_open_ts และ close_ts <= cut (Causal 100%!)
                mask = (sub["ts"] >= bar_open_ts) & (sub["close_ts"] <= cut)
                if not bool(np.any(mask)):
                    continue
                idxs = np.where(mask)[0]
                return CandleDTO(
                    time=int(bar_open_ts),
                    open=round(float(sub["o"][idxs[0]]), 2),
                    high=round(float(np.max(sub["h"][idxs])), 2),
                    low=round(float(np.min(sub["l"][idxs])), 2),
                    close=round(float(sub["c"][idxs[-1]]), 2),
                    volume=int(np.sum(sub["v"][idxs])) if "v" in sub else len(idxs),
                )
            return None

    def get_all_forming_bars(self, cutoff_ts: int | None = None) -> dict[str, CandleDTO | None]:
        return {tf: self.synthesize_forming_bar(tf, cutoff_ts=cutoff_ts) for tf in ALL_TIMEFRAMES}

    def get_causal_candles_for_ui(
        self,
        view_tf: str,
        limit: int = 800,
        cutoff_ts: int | None = None,
    ) -> list[dict[str, Any]]:
        """ดึงแท่งเทียนของ view_tf (ครบทั้งแท่งปิด + forming_bar ที่ประกอบแบบ Zero-Lookahead) สำหรับส่งให้ UI ในโหมด SIM"""
        tf_norm = normalize_tf(view_tf)
        with self._lock:
            cut = int(self._sim_ts if cutoff_ts is None else cutoff_ts)
            closed_map = self.get_causal_closed_bars_map(cut)
            b = closed_map.get(tf_norm)
            out: list[dict[str, Any]] = []
            if b is not None and len(b["ts"]) > 0:
                n = len(b["ts"])
                st = max(0, n - int(limit))
                for i in range(st, n):
                    out.append({
                        "time": int(b["ts"][i]),
                        "open": round(float(b["o"][i]), 2),
                        "high": round(float(b["h"][i]), 2),
                        "low": round(float(b["l"][i]), 2),
                        "close": round(float(b["c"][i]), 2),
                        "volume": int(b["v"][i]) if "v" in b else 0,
                    })
            fb = self.synthesize_forming_bar(tf_norm, cut)
            if fb is not None:
                if not out or fb.time > out[-1]["time"]:
                    out.append({
                        "time": int(fb.time),
                        "open": fb.open,
                        "high": fb.high,
                        "low": fb.low,
                        "close": fb.close,
                        "volume": fb.volume,
                    })
            return out

    # -------------------------------------------------------------------------
    # Compatibility API สำหรับ CockpitRuntimeState ใน routes.py
    # -------------------------------------------------------------------------
    @property
    def sim_as_of_ts(self) -> int:
        with self._lock:
            return int(self._sim_ts)

    def is_ready(self) -> bool:
        with self._lock:
            return self._max_ts > 0 and self._sim_ts > 0

    def load_bars_map(self, bm: dict[str, dict[str, np.ndarray]]) -> ReplayStatusDTO:
        self.load_dataset(bm)
        return self.start_sim(step_tf=self._step_tf)

    def step(self, step_tf: str = "M5", steps: int = 1) -> ReplayStatusDTO:
        return self.step_bars(n_bars=steps, step_tf=step_tf)

    def jump_to_ts(self, target_ts: int) -> ReplayStatusDTO:
        return self.jump_to(target_ts)

    def reset(self) -> ReplayStatusDTO:
        with self._lock:
            self._playing = False
            if self._max_ts > 0:
                default_start = max(self._min_ts, self._max_ts - 24 * 3600)
                return self.jump_to(default_start)
            return self.get_status()

    def get_causal_bars_map(self) -> dict[str, dict[str, np.ndarray]]:
        return self.get_causal_closed_bars_map()

    def get_forming_bar(self, tf: str) -> dict[str, Any] | None:
        fb = self.synthesize_forming_bar(tf)
        if fb is None:
            return None
        return {
            "time": int(fb.time),
            "open": fb.open,
            "high": fb.high,
            "low": fb.low,
            "close": fb.close,
            "volume": fb.volume,
        }
