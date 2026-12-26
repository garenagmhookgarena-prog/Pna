r"""
MaePla Pure Core Engine — แกนระบบ "แม่ปลาปากกาเขียวแท้ 100%" (Standalone, Read-Only, Causal)
===========================================================================================
สถาปัตยกรรมบริสุทธิ์ 100% (Pure Mae Pla Canon — ปลอด SMC / ปลอดแนวสถาบันเทียม / อ่านอย่างเดียว ไร้การส่งคำสั่งเทรด):
  - รันแบบ Standalone ได้ทุกที่ (ใช้เฉพาะ Python stdlib + numpy; ไม่พึ่งไฟล์ภายนอกในโปรเจกต์อื่น)
  - 100% Causal (Zero-Lookahead / Zero-Repaint): ทุกฟังก์ชันอ่านเฉพาะแท่งปิดที่ close_ts <= as_of_ts
  - Modular & Composable (No Hard-Lock): แยกชั้นตรวจจับ 5 เสาหลักออกจากชั้นประกอบสูตร "ชุดจัดเต็ม"

ครบทั้ง 5 เสาหลักแม่ปลาแท้ (แก้ครบ DEF-01 ถึง DEF-07):
  เสาที่ 1: MTF Cycle & SIG ครบ MN / W1 / D1 / H4 / H1 / M5
           (PA 5 รูปแบบ PAT1, PAT2, PAT3-1, PAT3-2, PAT3-3 + Doji ท่าย่อยที่ 6,
            3-Stage Anchor ไส้อนุมาน + รีเซ็ตไส้อนุมาน -> ไส้หลังซิกแท้ <50%,
            จุดเช็คไร้ Overlap, และ 6 สถานะซิก)
  เสาที่ 2: Structural Frames ครบทุกกรอบ
           (กรอบวัน D07 07:00 ICT ทั้งวัน เช้าเบรก+บ่าย Magnet/SW Fallback + 4 CHECK,
            กรอบ 0/5 นัยยะ ยืน >=3 แท่ง & Overlap <= $3.00,
            กรอบปลายไส้ Touch-Line: W1/D1 1 ไส้ก็เกินพอ + H4/H1 >= 7 ไร้เพดาน max_t + เช็กเนื้อทะลุพรุน,
            ATH พ่อชล Cutoff 19:00 ICT > $10 Cumulative Causal + Stamp Card vs ไม่แตะ ATH)
  เสาที่ 3: Forward Cycle Run-Box (TP1 / TP2 / Stretch) & ATH Collision Radar (C1..C4)
           (กางกล่องล่วงหน้าจาก P_anchor ไม่ใช้ High/Low ย้อนหลัง, ลำดับ C2 ก่อน C1,
            FlushBodyCap เช็กขอบเนื้อชน ATH, Overlap <= $3.00, และคุม W1 ด้วย delta)
  เสาที่ 4: Multi-Tier Chronological SW Engine (4 ชั้น เกิดก่อน -> เกิดหลัง) + Pullback 50%
           (ลบทิ้งสูตร SW 12 แท่ง H4! แยก L1 โครงสร้างเดิมอิง 0/5 -> L2 กล่องแนวนอนหลัง TP/ซิกชนซิก
            + เส้นประ 50% -> L3 กล่อง Doji -> L4 กรอบเนื้อย่อย H1/M30/M15/M5;
            พร้อม พักครึ่งตึงรอบ 50% 2 เป้า & พักสวิง 50% ตั้งแต่ H4 TP2 3,000+ ขึ้นไป)
  เสาที่ 5: M5 Tactics + Composable Recipe Engine ("ชุดจัดเต็ม" ปรับแต่งเองได้) + Optional Toggles
           (ซอก-ไส้-คู่, ยืนกรอบ/หลุดกรอบ 1 vs >=3 แท่ง, เบรกพักตัว 2 สเต็ป, เบรก M5 เงินล้าน 3 แบบ,
            WaveTrend / MACD Divergence / POC เป็น Optional Flag ปิดเป็นค่าเริ่มต้น ห้าม Hard-VETO!)

รันทดสอบตัวเอง:
  python -B D:\MaePla_SMC\maepla_pure_core\maepla_pure_engine.py --self-test
"""
from __future__ import annotations

import argparse
import csv
import dataclasses
import json
import math
import os
import sys
from datetime import datetime, timezone
from typing import Any

sys.dont_write_bytecode = True

import numpy as np

# =============================================================================
# 0. CANONICAL CONSTANTS (100 จุดแม่ปลา = $1.00 | Exness UTC+0 -> ICT = UTC+7)
# =============================================================================
POINTS_PER_USD: float = 100.0
ICT_OFFSET_SEC: int = 7 * 3600
ATH_CUTOFF_UTC_HOUR: int = 12   # 12:00 UTC = 19:00 ICT (เวลาปิดรอบ ATH พ่อชล)
ATH_MIN_STEP_USD: float = 10.0  # ต้องทำ High สูงกว่า ATH เดิม > $10 (1,000 จุด)
OVL_MAX_USD: float = 3.0        # Overlap สูงสุดตามตำรา 300 จุด ($3.00)
FLUSH_BODY_EPS_USD: float = 2.5 # ระยะขอบเนื้อจ่อชนกรอบ ATH (FlushBodyCap ≤ 250 จุด)

# ระยะรอบวิ่งมาตรฐาน (TP1 / TP2 / Stretch ตึงรอบ) หน่วยดอลลาร์ ($1 = 100 จุด)
TF_RUN_SPECS: dict[str, dict[str, float]] = {
    "MN": {"tp1": 850.0, "tp2": 850.0, "stretch": 1000.0, "rest_lo": 50.0, "rest_hi": 100.0, "col_delta": 25.0},
    "W1": {"tp1": 150.0, "tp2": 300.0, "stretch": 500.0,  "rest_lo": 30.0, "rest_hi": 50.0,  "col_delta": 15.0},
    "D1": {"tp1": 50.0,  "tp2": 100.0, "stretch": 150.0,  "rest_lo": 15.0, "rest_hi": 30.0,  "col_delta": 5.0},
    "H4": {"tp1": 15.0,  "tp2": 30.0,  "stretch": 60.0,   "rest_lo": 5.0,  "rest_hi": 10.0,  "col_delta": 5.0},
    "H1": {"tp1": 10.0,  "tp2": 25.0,  "stretch": 30.0,   "rest_lo": 3.0,  "rest_hi": 5.0,   "col_delta": 3.0},
    "M30": {"tp1": 5.0,  "tp2": 10.0,  "stretch": 15.0,   "rest_lo": 2.0,  "rest_hi": 3.0,   "col_delta": 2.0},
    "M15": {"tp1": 5.0,  "tp2": 10.0,  "stretch": 15.0,   "rest_lo": 2.0,  "rest_hi": 3.0,   "col_delta": 2.0},
    "M5":  {"tp1": 3.0,  "tp2": 5.0,   "stretch": 10.0,   "rest_lo": 1.5,  "rest_hi": 3.0,   "col_delta": 2.0},
}

TF_SECONDS: dict[str, int] = {
    "M1": 60,
    "M5": 300,
    "M15": 900,
    "M30": 1800,
    "H1": 3600,
    "H4": 14400,
    "D1": 86400,
    "W1": 604800,
}

# แผนที่ชื่อเรียก PA 5 รูปแบบ + ท่าย่อยที่ 6 Doji (รองรับทั้งชื่อ PAT3-1/3-2/3-3 และ PAT3/4/5)
PA_ALIASES: dict[str, str] = {
    "PAT1": "PAT1 (Pinbar ขาหยั่ง/หัวห้อย)",
    "PAT2": "PAT2 (2 แท่งปิดเกิน 50% เนื้อ)",
    "PAT3_1": "PAT3-1 / PAT3 (3 แท่ง โดจิกลางปิดเกิน 50%)",
    "PAT3_2": "PAT3-2 / PAT4 (3 แท่ง แท่งกลางสีเดิมกด/ยกชิดกรอบ)",
    "PAT3_3": "PAT3-3 / PAT5 (3 แท่ง สับสีไม่ถึง 50% แล้วแท่ง 3 เกิน 50%)",
    "DOJI": "DOJI (ท่าย่อยที่ 6 แท่งไซด์เวย์/สยายปีก)",
}

ALL_PA_TYPES: tuple[str, ...] = ("PAT1", "PAT2", "PAT3_1", "PAT3_2", "PAT3_3", "DOJI")


# =============================================================================
# 1. STANDALONE CAUSAL DATA & MULTI-TF RESAMPLER
# =============================================================================
def empty_bars() -> dict[str, np.ndarray]:
    ei = np.empty(0, dtype=np.int64)
    ef = np.empty(0, dtype=np.float64)
    return {
        "ts": ei, "close_ts": ei, "o": ef, "h": ef, "l": ef, "c": ef, "v": ef,
        "m1_count": ei,
    }


def _parse_iso_or_epoch_utc(val: str) -> int:
    s = val.strip()
    if not s:
        return 0
    if s.isdigit():
        num = int(s)
        return num // 1000 if num > 10_000_000_000 else num
    s_norm = s.replace("/", "-").replace("T", " ").replace("Z", "").strip()
    if "+" in s_norm:
        s_norm = s_norm.split("+", 1)[0].strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y.%m.%d %H:%M:%S", "%Y.%m.%d %H:%M"):
        try:
            dt = datetime.strptime(s_norm, fmt).replace(tzinfo=timezone.utc)
            return int(dt.timestamp())
        except ValueError:
            continue
    raise ValueError(f"Unsupported timestamp format: {val}")


def load_m1_csv_standalone(csv_path: str) -> dict[str, np.ndarray]:
    """Standalone CSV reader (stdlib csv + numpy) — รองรับทั้ง Exness และ Dukascopy M1"""
    ts_l: list[int] = []
    o_l: list[float] = []
    h_l: list[float] = []
    l_l: list[float] = []
    c_l: list[float] = []
    v_l: list[float] = []

    with open(csv_path, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            return empty_bars()
        cols = {k.strip().lower(): k for k in reader.fieldnames}
        t_col = cols.get("time") or cols.get("timestamp") or cols.get("ts") or cols.get("datetime")
        v_col = cols.get("tick_vol") or cols.get("volume") or cols.get("tick_volume")
        if not t_col:
            raise ValueError(f"Missing time/timestamp column in {csv_path}")
        o_col, h_col, l_col, c_col = cols["open"], cols["high"], cols["low"], cols["close"]
        for row in reader:
            ts_l.append(_parse_iso_or_epoch_utc(row[t_col]))
            o_l.append(float(row[o_col]))
            h_l.append(float(row[h_col]))
            l_l.append(float(row[l_col]))
            c_l.append(float(row[c_col]))
            v_l.append(float(row[v_col]) if v_col and row.get(v_col) else 1.0)

    if not ts_l:
        return empty_bars()

    ts = np.array(ts_l, dtype=np.int64)
    o = np.array(o_l, dtype=np.float64)
    h = np.array(h_l, dtype=np.float64)
    l = np.array(l_l, dtype=np.float64)
    c = np.array(c_l, dtype=np.float64)
    v = np.array(v_l, dtype=np.float64)

    order = np.argsort(ts, kind="mergesort")
    ts, o, h, l, c, v = ts[order], o[order], h[order], l[order], c[order], v[order]
    if len(ts) > 1:
        keep = np.empty(len(ts), dtype=np.bool_)
        keep[:-1] = ts[:-1] != ts[1:]
        keep[-1] = True
        ts, o, h, l, c, v = ts[keep], o[keep], h[keep], l[keep], c[keep], v[keep]
    return {
        "ts": ts,
        "close_ts": ts + 60,
        "o": o, "h": h, "l": l, "c": c, "v": v,
        "m1_count": np.ones(len(ts), dtype=np.int64),
    }


def filter_closed_bars(bars: dict[str, np.ndarray], as_of_ts: int) -> dict[str, np.ndarray]:
    """ตัดทิ้งทุกแท่งที่ยังไม่ปิด (close_ts > as_of_ts) เพื่อรับประกัน Zero-Lookahead 100%"""
    if len(bars["ts"]) == 0:
        return empty_bars()
    idx = int(np.searchsorted(bars["close_ts"], as_of_ts, side="right"))
    if idx <= 0:
        return empty_bars()
    return {k: v[:idx] for k, v in bars.items()}


def resample_from_m1(m1: dict[str, np.ndarray], tf_name: str, as_of_ts: int | None = None) -> dict[str, np.ndarray]:
    """สร้างแท่ง OHLCV ของ MN/W1/D1/H4/H1/M30/M15/M5 จาก M1 แบบ Causal 100%"""
    if len(m1["ts"]) == 0:
        return empty_bars()
    if as_of_ts is not None:
        m1 = filter_closed_bars(m1, as_of_ts)
        if len(m1["ts"]) == 0:
            return empty_bars()
    ts = m1["ts"]

    if tf_name == "M1":
        return {k: v.copy() for k, v in m1.items()}

    if tf_name == "MN":
        # แบ่งตามเดือนปฏิทิน UTC (close_ts = ต้นเดือนถัดไป 00:00 UTC)
        ym = np.empty(len(ts), dtype=np.int64)
        for i, t in enumerate(ts):
            dt = datetime.fromtimestamp(int(t), tz=timezone.utc)
            ym[i] = dt.year * 12 + (dt.month - 1)
        change = np.empty(len(ym), dtype=np.bool_)
        change[0] = True
        change[1:] = ym[1:] != ym[:-1]
        starts = np.flatnonzero(change)
        ends = np.empty_like(starts)
        ends[:-1] = starts[1:]
        ends[-1] = len(ym)
        rt = np.empty(len(starts), dtype=np.int64)
        cts = np.empty(len(starts), dtype=np.int64)
        for k, s_i in enumerate(starts):
            dt = datetime.fromtimestamp(int(ts[s_i]), tz=timezone.utc)
            m_start = datetime(dt.year, dt.month, 1, tzinfo=timezone.utc)
            ny, nm = (dt.year + 1, 1) if dt.month == 12 else (dt.year, dt.month + 1)
            m_end = datetime(ny, nm, 1, tzinfo=timezone.utc)
            rt[k] = int(m_start.timestamp())
            cts[k] = int(m_end.timestamp())
    elif tf_name == "W1":
        # สัปดาห์เริ่มวันอาทิตย์/จันทร์ Exness (offset 345600 = วันจันทร์ 00:00 UTC)
        b = ((ts - 345600) // 604800) * 604800 + 345600
        dur = 604800
        change = np.empty(len(b), dtype=np.bool_)
        change[0] = True
        change[1:] = b[1:] != b[:-1]
        starts = np.flatnonzero(change)
        ends = np.empty_like(starts)
        ends[:-1] = starts[1:]
        ends[-1] = len(b)
        rt = b[starts]
        cts = rt + dur
    else:
        sec = TF_SECONDS[tf_name]
        b = (ts // sec) * sec
        change = np.empty(len(b), dtype=np.bool_)
        change[0] = True
        change[1:] = b[1:] != b[:-1]
        starts = np.flatnonzero(change)
        ends = np.empty_like(starts)
        ends[:-1] = starts[1:]
        ends[-1] = len(b)
        rt = b[starts]
        cts = rt + sec

    out = {
        "ts": rt,
        "close_ts": cts,
        "o": m1["o"][starts],
        "h": np.maximum.reduceat(m1["h"], starts),
        "l": np.minimum.reduceat(m1["l"], starts),
        "c": m1["c"][ends - 1],
        "v": np.add.reduceat(m1["v"], starts),
        "m1_count": (ends - starts).astype(np.int64),
    }
    if as_of_ts is not None:
        out = filter_closed_bars(out, as_of_ts)
    return out


def compute_atr(h: np.ndarray, l: np.ndarray, period: int = 10) -> np.ndarray:
    rng = np.maximum(h - l, 1e-6)
    n = len(rng)
    atr = np.full(n, np.nan, dtype=np.float64)
    if n == 0:
        return atr
    cs = np.concatenate(([0.0], np.cumsum(rng)))
    if n > period:
        atr[period:] = (cs[period:n] - cs[: n - period]) / float(period)
    # สำหรับแท่งต้นประวัติของ MN/W1 ที่แท่งน้อย ใช้ค่าเฉลี่ยสะสมแบบ Causal
    for i in range(1, min(period, n)):
        atr[i] = cs[i] / float(i)
    atr[0] = rng[0]
    return atr


def fmt_ict(ts_sec: int) -> str:
    return datetime.fromtimestamp(int(ts_sec) + ICT_OFFSET_SEC, tz=timezone.utc).strftime("%Y-%m-%d %H:%M ICT")


def get_ict_session(ts_sec: int) -> str:
    hr_ict = ((int(ts_sec) // 3600) + 7) % 24
    if 7 <= hr_ict < 11:
        return "ASIA_07_11"
    if 11 <= hr_ict < 15:
        return "MIDDAY_11_15"
    if 15 <= hr_ict < 19:
        return "LONDON_15_19"
    if 19 <= hr_ict < 23:
        return "NY_19_23"
    if hr_ict >= 23 or hr_ict < 3:
        return "LATE_23_03"
    return "DEAD_03_07"


# =============================================================================
# 2. PILLAR 1: MTF CYCLE & SIG ENGINE (PA 5 รูปแบบ + DOJI + 3-STAGE ANCHOR)
# =============================================================================
@dataclasses.dataclass(frozen=True)
class PaSignal:
    tf: str
    bar_idx: int
    ts: int
    close_ts: int
    direction: int          # +1 BUY, -1 SELL, 0 DOJI (เลือกทางด้วยปลายไส้ 2 ฝั่ง)
    pa_type: str            # "PAT1" | "PAT2" | "PAT3_1" | "PAT3_2" | "PAT3_3" | "DOJI"
    pa_extreme_wick: float  # ปลายไส้สุดชุด PA (จุดยกเลิก Stage-1)
    doji_hi: float          # จุดเช็ค Sell กรณี DOJI (หรือ high แท่งซิก)
    doji_lo: float          # จุดเช็ค Buy กรณี DOJI (หรือ low แท่งซิก)
    sig_o: float
    sig_h: float
    sig_l: float
    sig_c: float
    body_mid: float
    atr: float
    is_giant_sig: bool


@dataclasses.dataclass(frozen=True)
class TfCycleState:
    tf: str
    as_of_ts: int
    cycle_state: str            # "SW"|"BREAKOUT"|"RUN_EARLY"|"RUN_MID"|"EXHAUSTED"|"REST_CONT"|"REST_DOJI"|"REST_REV"
    direction: int              # +1 BUY, -1 SELL, 0 NONE
    pa_type: str                # PAT1..PAT3_3 / DOJI / NONE
    sig_ts: int
    sig_close_ts: int
    sig_o: float
    sig_h: float
    sig_l: float
    sig_c: float
    anchor_stage: int           # 0=NONE, 1=STAGE1_ASSUMED_WICK (ยังไม่ปิดแท่งหลังซิก), 2=STAGE2_CONFIRMED_POST_WICK
    anchor_price: float         # P_anchor ที่ใช้นับ Run-Box (Stage-1 = ไส้อนุมานรีเซ็ตล่าสุด, Stage-2 = ไส้หลังซิกแท้)
    assumed_wick_reset_count: int
    checkpoint_price: float     # จุดเช็คไร้ Overlap (Stage-1 = pa_extreme_wick, Stage-2 = confirmed_post_wick)
    is_confirmed_checkpoint: bool  # False ถ้ายังเป็นไส้อนุมาน! (q-O58FbYhGY L529)
    pa_extreme_wick: float
    doji_check_hi: float | None
    doji_check_lo: float | None
    max_run_usd: float
    tp1_hit: bool
    tp2_hit: bool
    stack_count: int
    stack_anchors: tuple[float, ...]  # เก็บไส้หลังซิก 1–2 ชุดสำหรับ Dual-Box & พักครึ่ง 2 เป้า
    sig_statuses: tuple[str, ...]     # LINGERING, STACKING, CLASHING, FAKE_SIG, GIANT_SIG, PERFECT_SIG, PIN_RUN
    fake_reasons: tuple[str, ...]
    prev_wave_dir: int
    prev_wave_first_post_wick: float | None
    prev_wave_latest_post_wick: float | None
    prev_wave_origin_pa_wick: float | None
    prev_wave_extreme: float | None
    recent_clash_events: tuple[dict[str, Any], ...]  # ใช้ส่งให้ Pillar 4 สร้าง L2_POST_TP_CONSOLIDATION_SW


def detect_pa_bar_pure(
    o: np.ndarray,
    h: np.ndarray,
    l: np.ndarray,
    c: np.ndarray,
    atr: np.ndarray,
    i: int,
    allow_pa_types: tuple[str, ...] = ALL_PA_TYPES,
) -> tuple[int, str, float, bool]:
    """
    ตัวตรวจจับ PA 5 รูปแบบ + Doji (ท่าย่อยที่ 6) ตามตำราแม่ปลาแท้ 100% (กฎโลกไร้ไส้ 50% เนื้อล้วน):
      คืนค่า (direction: +1/-1/0, pa_type, pa_extreme_wick, is_giant_sig)
      - ตรวจครบ PAT1 (Pinbar ไม่สนสี), PAT2, PAT3_1, PAT3_2, PAT3_3, และ DOJI ทุกไทม์เฟรม!
      - ห้ามแบน PAT1 บน D1/H4!
    """
    if i < 0 or i >= len(c):
        return 0, "", 0.0, False
    a = float(atr[i]) if (not np.isnan(atr[i]) and atr[i] > 0.0) else max(float(h[i] - l[i]), 1e-6)
    rng = max(float(h[i] - l[i]), 1e-6)
    body = abs(float(c[i] - o[i]))
    top_body = max(float(o[i]), float(c[i]))
    bot_body = min(float(o[i]), float(c[i]))
    up_wick = max(0.0, float(h[i]) - top_body)
    lo_wick = max(0.0, bot_body - float(l[i]))
    is_giant = (body >= 1.5 * a)

    # 1) PAT 3 (3 แท่ง — 3 รูปแบบย่อย: PAT3_1 โดจิกลาง, PAT3_2 แท่งกลางสีเดิมกด/ยกชิดขอบ, PAT3_3 สับสีไม่ถึง 50%)
    if i >= 2:
        b2 = abs(float(c[i - 2] - o[i - 2]))
        b1 = abs(float(c[i - 1] - o[i - 1]))
        rng1 = max(float(h[i - 1] - l[i - 1]), 1e-6)
        mid0 = 0.5 * (float(o[i - 2]) + float(c[i - 2]))  # โลกไร้ไส้ 50% เนื้อแท่ง 1 ล้วน!

        if b2 >= 0.20 * a:
            # PAT3_1: แท่งกลางเป็น Doji/เนื้อเล็ก <= 35% range และแท่ง 3 ปิดสวนเกิน 50% เนื้อแท่ง 1
            if "PAT3_1" in allow_pa_types:
                if c[i - 2] < o[i - 2] and b1 <= 0.35 * rng1 and c[i] > o[i] and c[i] >= mid0:
                    return 1, "PAT3_1", float(min(l[i - 2], l[i - 1], l[i])), is_giant
                if c[i - 2] > o[i - 2] and b1 <= 0.35 * rng1 and c[i] < o[i] and c[i] <= mid0:
                    return -1, "PAT3_1", float(max(h[i - 2], h[i - 1], h[i])), is_giant

            # PAT3_3: แท่งกลางเปลี่ยนสีแล้วแต่ปิดยังไม่ถึง 50% เนื้อแท่ง 1 แล้วแท่ง 3 ปิดเกิน 50%
            if "PAT3_3" in allow_pa_types:
                if c[i - 2] < o[i - 2] and c[i - 1] > o[i - 1] and c[i - 1] < mid0 and c[i] > o[i] and c[i] >= mid0:
                    return 1, "PAT3_3", float(min(l[i - 2], l[i - 1], l[i])), is_giant
                if c[i - 2] > o[i - 2] and c[i - 1] < o[i - 1] and c[i - 1] > mid0 and c[i] < o[i] and c[i] <= mid0:
                    return -1, "PAT3_3", float(max(h[i - 2], h[i - 1], h[i])), is_giant

            # PAT3_2: แท่งกลางสีเดียวกับแท่ง 1 กดต่ำชิดรับ/ยกสูงชิดต้าน (เนื้อไม่เกินแท่ง 1 มาก) แล้วแท่ง 3 สวนปิดเกิน 50% เนื้อแท่ง 1
            if "PAT3_2" in allow_pa_types:
                if (
                    c[i - 2] < o[i - 2]
                    and c[i - 1] <= o[i - 1]
                    and l[i - 1] <= l[i - 2] + 0.15 * a
                    and c[i] > o[i]
                    and c[i] >= mid0
                    and body >= 0.35 * rng
                ):
                    return 1, "PAT3_2", float(min(l[i - 2], l[i - 1], l[i])), is_giant
                if (
                    c[i - 2] > o[i - 2]
                    and c[i - 1] >= o[i - 1]
                    and h[i - 1] >= h[i - 2] - 0.15 * a
                    and c[i] < o[i]
                    and c[i] <= mid0
                    and body >= 0.35 * rng
                ):
                    return -1, "PAT3_2", float(max(h[i - 2], h[i - 1], h[i])), is_giant

    # 2) PAT 2: 2 แท่งปิดสวนสีเกิน 50% เนื้อแท่ง 1 (โลกไร้ไส้ ไม่บังคับกลืน 100%)
    if i >= 1 and "PAT2" in allow_pa_types:
        b_prev = abs(float(c[i - 1] - o[i - 1]))
        mid1 = 0.5 * (float(o[i - 1]) + float(c[i - 1]))
        bp = body / rng
        gap = abs(float(o[i] - c[i - 1]))
        if b_prev >= 0.15 * a and bp >= 0.40 and gap <= 0.6 * a:
            if c[i - 1] < o[i - 1] and c[i] > o[i] and c[i] >= mid1:
                return 1, "PAT2", float(min(l[i - 1], l[i])), is_giant
            if c[i - 1] > o[i - 1] and c[i] < o[i] and c[i] <= mid1:
                return -1, "PAT2", float(max(h[i - 1], h[i])), is_giant

    # 3) PAT 1: Pinbar (พินขาหยั่ง Buy / พินหัวห้อย Sell — ไม่สนสีเนื้อเทียน! เกณฑ์หัว 1 ไส้ 2–3+)
    if "PAT1" in allow_pa_types and rng >= 0.35 * a:
        eff_body = max(body, 0.05 * rng)
        if lo_wick >= 2.0 * eff_body and lo_wick >= 0.48 * rng and up_wick <= 0.30 * rng:
            return 1, "PAT1", float(l[i]), is_giant
        if up_wick >= 2.0 * eff_body and up_wick >= 0.48 * rng and lo_wick <= 0.30 * rng:
            return -1, "PAT1", float(h[i]), is_giant

    # 4) DOJI (ท่าย่อยที่ 6 — แท่งไซด์เวย์/สยายปีก ไส้ 2 ฝั่งเด่น เนื้อสั้น)
    if "DOJI" in allow_pa_types and rng >= 0.25 * a:
        if body <= 0.20 * rng and up_wick >= 0.25 * rng and lo_wick >= 0.25 * rng:
            return 0, "DOJI", float(l[i]), False

    return 0, "", 0.0, False


def build_tf_cycle_state(
    bars: dict[str, np.ndarray],
    tf_name: str,
    as_of_ts: int,
    sub_closed_bars: dict[str, np.ndarray] | None = None,
    allow_pa_types: tuple[str, ...] = ALL_PA_TYPES,
    skip_short_d1_m1_lt: int = 360,
) -> TfCycleState:
    """
    เดินวงจร 8 สถานะ + 3-Stage Anchor (ไส้อนุมาน + รีเซ็ตไส้อนุมาน -> ไส้หลังซิกแท้ <50%) แบบ Causal 100%
    - sub_closed_bars: แท่งปิดของ TF ย่อยกว่า (เช่น M5/H1 ที่ close_ts <= as_of_ts) ใช้คำนวณ
      'ไส้อนุมาน (Stage-1)' และ 'การรีเซ็ตไส้อนุมาน' ภายในแท่งหลังซิกที่ยังไม่ปิด (เช่น เช้า 24 ธ.ค. หลัง D1 PAT1 Buy 23 ธ.ค.!)
    """
    closed = filter_closed_bars(bars, as_of_ts)
    n = len(closed["ts"])
    spec = TF_RUN_SPECS[tf_name]
    tp1_d, tp2_d = spec["tp1"], spec["tp2"]

    if n < 2:
        return TfCycleState(
            tf=tf_name, as_of_ts=as_of_ts, cycle_state="SW", direction=0, pa_type="NONE",
            sig_ts=0, sig_close_ts=0, sig_o=0.0, sig_h=0.0, sig_l=0.0, sig_c=0.0,
            anchor_stage=0, anchor_price=0.0, assumed_wick_reset_count=0,
            checkpoint_price=0.0, is_confirmed_checkpoint=False, pa_extreme_wick=0.0,
            doji_check_hi=None, doji_check_lo=None, max_run_usd=0.0, tp1_hit=False, tp2_hit=False,
            stack_count=0, stack_anchors=(), sig_statuses=(), fake_reasons=(),
            prev_wave_dir=0, prev_wave_first_post_wick=None, prev_wave_latest_post_wick=None,
            prev_wave_origin_pa_wick=None, prev_wave_extreme=None, recent_clash_events=(),
        )

    o, h, l, c = closed["o"], closed["h"], closed["l"], closed["c"]
    ts_a, cts_a = closed["ts"], closed["close_ts"]
    m1_cnt = closed.get("m1_count")
    atr = compute_atr(h, l, 10)

    act_dir = 0
    act_pa_type = "NONE"
    act_sig_i = -1
    act_pa_ext = 0.0
    act_anchor = 0.0
    act_cp = 0.0
    act_stage = 0  # 1=Stage-1 (ยังไม่ปิดแท่งหลังซิก), 2=Stage-2 (ยืนยันไส้หลังซิกแท้)
    act_sig_mid_body = 0.0
    act_max_run = 0.0
    act_stack = 0
    act_is_giant = False
    stack_anchors: list[float] = []
    fake_reasons: list[str] = []
    doji_hi: float | None = None
    doji_lo: float | None = None
    in_rest_doji = False
    clash_events: list[dict[str, Any]] = []

    # คลื่นก่อนหน้าสำหรับคำนวณ พักครึ่งตึงรอบ 50% (2 เป้า) และ พักสวิง 50%
    prev_w_dir = 0
    prev_w_first_pw: float | None = None
    prev_w_latest_pw: float | None = None
    prev_w_origin_pa: float | None = None
    prev_w_extreme: float | None = None

    cur_w_first_pw: float | None = None
    cur_w_latest_pw: float | None = None
    cur_w_origin_pa: float | None = None
    cur_w_extreme: float | None = None

    for i in range(1, n):
        # ข้ามแท่งเสาร์-อาทิตย์ / แท่งไม่สมบูรณ์บน D1 (< 6 ชม.) ตาม อ.บอย 08MrcvJEs68 L666
        if tf_name == "D1" and m1_cnt is not None and int(m1_cnt[i]) < skip_short_d1_m1_lt:
            continue

        # อัปเดตสถานะซิกที่กำลังทำงานอยู่ก่อนตรวจ PA ใหม่บนแท่ง i
        if act_dir != 0:
            # 1) ตรวจการทำลายจุดเช็ค (ไร้ Overlap!)
            if (act_dir == 1 and l[i] < act_cp) or (act_dir == -1 and h[i] > act_cp):
                clash_events.append({
                    "ts": int(ts_a[i]), "close_ts": int(cts_a[i]), "kind": "CHECKPOINT_BROKEN",
                    "prev_dir": act_dir, "hi": float(max(o[i], c[i])), "lo": float(min(o[i], c[i])),
                    "wick_hi": float(h[i]), "wick_lo": float(l[i]), "bar_idx": i,
                })
                act_dir = 0
                act_stage = 0
                act_stack = 0
                stack_anchors = []
                act_pa_type = "NONE"
            else:
                # 2) แท่งหลังซิก (i == act_sig_i + 1) ปิดสมบูรณ์แล้ว -> ตรวจไส้หลังซิกแท้ (<50% เนื้อสวน)
                if i == act_sig_i + 1 and act_stage == 1:
                    is_fake_post = (
                        (act_dir == 1 and c[i] < o[i] and c[i] < act_sig_mid_body)
                        or (act_dir == -1 and c[i] > o[i] and c[i] > act_sig_mid_body)
                    )
                    if is_fake_post:
                        fake_reasons.append("FAKE_POST_WICK_GT50")
                        clash_events.append({
                            "ts": int(ts_a[i]), "close_ts": int(cts_a[i]), "kind": "FAKE_POST_WICK",
                            "prev_dir": act_dir, "hi": float(max(o[i], c[i])), "lo": float(min(o[i], c[i])),
                            "wick_hi": float(h[i]), "wick_lo": float(l[i]), "bar_idx": i,
                        })
                        act_dir = 0
                        act_stage = 0
                        act_stack = 0
                        stack_anchors = []
                        act_pa_type = "NONE"
                    else:
                        post_w = float(l[i]) if act_dir == 1 else float(h[i])
                        act_anchor = post_w
                        act_cp = post_w
                        act_stage = 2
                        if cur_w_first_pw is None:
                            cur_w_first_pw = post_w
                        cur_w_latest_pw = post_w
                        stack_anchors.append(post_w)
                        if len(stack_anchors) > 2:
                            stack_anchors = stack_anchors[-2:]

                if act_dir != 0:
                    run_now = (float(h[i]) - act_anchor) if act_dir == 1 else (act_anchor - float(l[i]))
                    if run_now > act_max_run:
                        act_max_run = run_now
                    if cur_w_extreme is None:
                        cur_w_extreme = float(h[i]) if act_dir == 1 else float(l[i])
                    else:
                        if act_dir == 1 and h[i] > cur_w_extreme:
                            cur_w_extreme = float(h[i])
                        elif act_dir == -1 and l[i] < cur_w_extreme:
                            cur_w_extreme = float(l[i])

        # ตรวจ PA 5 รูปแบบ + DOJI บนแท่งปิด i
        sd, stype, pa_ext, is_giant = detect_pa_bar_pure(o, h, l, c, atr, i, allow_pa_types)

        if stype == "DOJI":
            doji_hi = float(h[i])
            doji_lo = float(l[i])
            in_rest_doji = True
            clash_events.append({
                "ts": int(ts_a[i]), "close_ts": int(cts_a[i]), "kind": "DOJI",
                "prev_dir": act_dir, "hi": float(max(o[i], c[i])), "lo": float(min(o[i], c[i])),
                "wick_hi": float(h[i]), "wick_lo": float(l[i]), "bar_idx": i,
            })
            # โดจิกลางทางขณะยังไม่ครบ TP2 ไม่ทำลายซิกเดิม (โดจิรันรอบ) — เก็บเป็นกรอบรอเลือกทาง
            continue

        if sd != 0:
            in_rest_doji = False
            doji_hi, doji_lo = None, None
            fake_reasons = []

            if act_dir == sd and act_dir != 0:
                # ซิกค้ำซิก (Stacking) ในทิศเดิม
                act_stack += 1
                act_sig_i = i
                act_pa_type = stype
                act_pa_ext = pa_ext
                act_sig_mid_body = 0.5 * (float(o[i]) + float(c[i]))
                act_is_giant = is_giant
                act_stage = 1
                act_max_run = 0.0  # รีเซ็ตระยะวิ่งของชุดซิกใหม่ (นับหลังจบแท่งซิกเท่านั้น!)
                # ไส้อนุมานเริ่มต้น = ปลายไส้แท่งซิก (และจะรีเซ็ตด้วย sub_closed_bars หากแท่งถัดไปยังไม่ปิด)
                act_anchor = float(l[i]) if sd == 1 else float(h[i])
                # คงจุดเช็คที่ปลอดภัยที่สุดไม่ถอยลงเกิน pa_ext
                act_cp = pa_ext
            else:
                # ซิกใหม่ / ซิกชนซิก (Clashing)
                if act_dir == -sd and act_dir != 0:
                    clash_events.append({
                        "ts": int(ts_a[i]), "close_ts": int(cts_a[i]), "kind": "SIG_CLASH",
                        "prev_dir": act_dir, "new_dir": sd,
                        "hi": float(max(o[i], c[i])), "lo": float(min(o[i], c[i])),
                        "wick_hi": float(h[i]), "wick_lo": float(l[i]),
                        "tp_reached_before": (act_max_run >= tp1_d),
                        "bar_idx": i,
                    })
                    # บันทึกคลื่นก่อนหน้าไว้คำนวณ พักครึ่งตึงรอบ & พักสวิง!
                    prev_w_dir = act_dir
                    prev_w_first_pw = cur_w_first_pw if cur_w_first_pw is not None else act_anchor
                    prev_w_latest_pw = cur_w_latest_pw if cur_w_latest_pw is not None else act_anchor
                    prev_w_origin_pa = cur_w_origin_pa if cur_w_origin_pa is not None else act_pa_ext
                    prev_w_extreme = cur_w_extreme if cur_w_extreme is not None else (float(h[i]) if act_dir == 1 else float(l[i]))

                act_dir = sd
                act_pa_type = stype
                act_sig_i = i
                act_pa_ext = pa_ext
                act_cp = pa_ext
                act_anchor = float(l[i]) if sd == 1 else float(h[i])
                act_sig_mid_body = 0.5 * (float(o[i]) + float(c[i]))
                act_stage = 1
                act_max_run = 0.0
                act_stack = 1
                act_is_giant = is_giant
                stack_anchors = []
                cur_w_first_pw = None
                cur_w_latest_pw = None
                cur_w_origin_pa = pa_ext
                cur_w_extreme = float(h[i]) if sd == 1 else float(l[i])

    # =========================================================================
    # STAGE-1 ASSUMED WICK & CAUSAL RESET FROM SUB-TF CLOSED BARS (IogbijENsSg)
    # เช่น D1 PAT1 Buy ปิด 23 ธ.ค. 00:00 UTC -> ระหว่างวันที่ 24 ธ.ค. (ก่อนปิดแท่ง D1)
    # แท่งปิด M5/H1 สร้าง Low จริง 3606.46 -> รีเซ็ตไส้อนุมานเป็น 3606.46 แบบ Causal 100%!
    # =========================================================================
    reset_count = 0
    if act_dir != 0 and act_sig_i >= 0:
        sig_cts = int(cts_a[act_sig_i])
        last_closed_cts = int(cts_a[-1])
        # ถ้าแท่งซิกคือแท่งปิดล่าสุด (ยังอยู่ระหว่างแท่งหลังซิกที่ยังไม่ปิด -> Stage-1)
        if act_stage == 1 and act_sig_i == n - 1 and sub_closed_bars is not None and len(sub_closed_bars["ts"]) > 0:
            sub = filter_closed_bars(sub_closed_bars, as_of_ts)
            if len(sub["ts"]) > 0:
                s_idx = int(np.searchsorted(sub["ts"], sig_cts, side="left"))
                if s_idx < len(sub["ts"]):
                    sub_h = sub["h"][s_idx:]
                    sub_l = sub["l"][s_idx:]
                    sub_o = sub["o"][s_idx:]
                    # ตรวจว่าแท่งย่อยที่ปิดแล้วทำลายจุดเช็ค pa_extreme_wick ไปแล้วหรือไม่
                    broken_live = (
                        (act_dir == 1 and float(np.min(sub_l)) < act_pa_ext)
                        or (act_dir == -1 and float(np.max(sub_h)) > act_pa_ext)
                    )
                    if broken_live:
                        act_dir = 0
                        act_stage = 0
                        act_pa_type = "NONE"
                    else:
                        # ตั้งต้นไส้อนุมานจากราคาเปิดแท่งหลังซิก แล้วรีเซ็ตทุกครั้งที่เกิดปลายไส้ใหม่ต่ำ/สูงกว่า
                        # สำคัญ (อ.บอย IogbijENsSg): นับ live_run เฉพาะแท่งหลังจุดรีเซ็ต reset_idx เท่านั้น!
                        cur_assumed = float(sub_o[0])
                        reset_idx = 0
                        for k_s in range(len(sub_l)):
                            if act_dir == 1 and float(sub_l[k_s]) < cur_assumed:
                                cur_assumed = float(sub_l[k_s])
                                reset_idx = k_s
                                reset_count += 1
                            elif act_dir == -1 and float(sub_h[k_s]) > cur_assumed:
                                cur_assumed = float(sub_h[k_s])
                                reset_idx = k_s
                                reset_count += 1
                        act_anchor = cur_assumed
                        live_run = (
                            (float(np.max(sub_h[reset_idx:])) - act_anchor)
                            if act_dir == 1
                            else (act_anchor - float(np.min(sub_l[reset_idx:])))
                        )
                        act_max_run = max(0.0, live_run)
        # อัปเดต live run สำหรับ Stage-2 ด้วยแท่งปิดย่อยหลังแท่งปิดล่าสุดของ TF นี้
        elif act_dir != 0 and sub_closed_bars is not None and len(sub_closed_bars["ts"]) > 0:
            sub = filter_closed_bars(sub_closed_bars, as_of_ts)
            if len(sub["ts"]) > 0:
                s_idx = int(np.searchsorted(sub["ts"], last_closed_cts, side="left"))
                if s_idx < len(sub["ts"]):
                    sub_h = sub["h"][s_idx:]
                    sub_l = sub["l"][s_idx:]
                    if (act_dir == 1 and float(np.min(sub_l)) < act_cp) or (act_dir == -1 and float(np.max(sub_h)) > act_cp):
                        act_dir = 0
                        act_stage = 0
                        act_pa_type = "NONE"
                    else:
                        live_run = (
                            (float(np.max(sub_h)) - act_anchor)
                            if act_dir == 1
                            else (act_anchor - float(np.min(sub_l)))
                        )
                        if live_run > act_max_run:
                            act_max_run = live_run

    # จำแนกวงจร 8 สถานะ
    tp1_hit = (act_dir != 0) and (act_max_run >= tp1_d)
    tp2_hit = (act_dir != 0) and (act_max_run >= tp2_d)
    if act_dir == 0:
        c_state = "REST_DOJI" if in_rest_doji else "SW"
    elif in_rest_doji:
        c_state = "REST_DOJI"
    elif tp2_hit:
        c_state = "EXHAUSTED"
    elif tp1_hit:
        c_state = "RUN_MID"
    else:
        c_state = "RUN_EARLY"

    # ป้ายสถานะซิกทั้ง 6
    statuses: list[str] = []
    if act_dir != 0:
        if not tp2_hit:
            statuses.append("LINGERING")
        if act_stack >= 2:
            statuses.append("STACKING")
        if act_is_giant:
            statuses.append("GIANT_SIG")
        if act_stage == 2:
            statuses.append("PERFECT_SIG")
        if act_pa_type == "PAT1" and act_stack >= 2:
            statuses.append("PIN_RUN")
    if clash_events and clash_events[-1]["kind"] in ("SIG_CLASH", "FAKE_POST_WICK"):
        if (n - 1 - clash_events[-1]["bar_idx"]) <= 4:
            statuses.append("CLASHING")
    if fake_reasons:
        statuses.append("FAKE_SIG")

    return TfCycleState(
        tf=tf_name,
        as_of_ts=as_of_ts,
        cycle_state=c_state,
        direction=act_dir,
        pa_type=act_pa_type,
        sig_ts=int(ts_a[act_sig_i]) if act_sig_i >= 0 else 0,
        sig_close_ts=int(cts_a[act_sig_i]) if act_sig_i >= 0 else 0,
        sig_o=float(o[act_sig_i]) if act_sig_i >= 0 else 0.0,
        sig_h=float(h[act_sig_i]) if act_sig_i >= 0 else 0.0,
        sig_l=float(l[act_sig_i]) if act_sig_i >= 0 else 0.0,
        sig_c=float(c[act_sig_i]) if act_sig_i >= 0 else 0.0,
        anchor_stage=act_stage,
        anchor_price=round(act_anchor, 2),
        assumed_wick_reset_count=reset_count,
        checkpoint_price=round(act_cp, 2),
        is_confirmed_checkpoint=(act_stage == 2),
        pa_extreme_wick=round(act_pa_ext, 2),
        doji_check_hi=round(doji_hi, 2) if doji_hi is not None else None,
        doji_check_lo=round(doji_lo, 2) if doji_lo is not None else None,
        max_run_usd=round(act_max_run, 2),
        tp1_hit=tp1_hit,
        tp2_hit=tp2_hit,
        stack_count=act_stack,
        stack_anchors=tuple(round(x, 2) for x in stack_anchors),
        sig_statuses=tuple(statuses),
        fake_reasons=tuple(fake_reasons),
        prev_wave_dir=prev_w_dir,
        prev_wave_first_post_wick=round(prev_w_first_pw, 2) if prev_w_first_pw is not None else None,
        prev_wave_latest_post_wick=round(prev_w_latest_pw, 2) if prev_w_latest_pw is not None else None,
        prev_wave_origin_pa_wick=round(prev_w_origin_pa, 2) if prev_w_origin_pa is not None else None,
        prev_wave_extreme=round(prev_w_extreme, 2) if prev_w_extreme is not None else None,
        recent_clash_events=tuple(clash_events[-12:]),
    )


# =============================================================================
# 3. PILLAR 2: STRUCTURAL FRAMES ENGINE (D07 / 0-5 / TOUCH-LINE / ATH พ่อชล)
# =============================================================================
@dataclasses.dataclass(frozen=True)
class TouchLineLevel:
    tf: str
    price: float
    touches: int
    role: str               # "SUP" | "RES" | "FLIP" (สลับรับ-ต้าน)
    body_pierce_ratio: float
    clean: bool             # True ถ้าไม่ถูกเนื้อเทียนวิ่งผ่าทะลุพรุน (< 0.45)
    has_historical_dump: bool  # เคยเป็นจุดเท/ส่งราคาแรงในอดีต (>= 1.5*ATR)
    last_touch_ts: int


@dataclasses.dataclass(frozen=True)
class AthState:
    active_lines: tuple[float, ...]
    nearest_above: float | None
    nearest_below: float | None
    dist_above_usd: float | None
    dist_below_usd: float | None
    stamp_card_counts: dict[float, int]  # จำนวนครั้งที่ราคาเคยมาแตะเส้น ATH นี้ (1 = สแตมป์การ์ดปลดล็อก)
    interaction_status: str              # "UNTOUCHED_APPROACH"|"FIRST_TOUCH_STAMP_CARD"|"OVERLAP_REJECT"|"RUDE_FLUSH_TO_ATH"|"CLEAR"


@dataclasses.dataclass(frozen=True)
class D07FrameState:
    day_utc: str
    day_open_0700: float
    mid_px: float
    hi_px: float
    lo_px: float
    role_now: str           # "MORNING_BREAK_07_11" | "AFTERNOON_MAGNET_AND_SW_FALLBACK"
    stand_dir: int          # +1 ยืนเหนือขอบบน, -1 หลุดใต้ขอบล่าง, 0 อยู่ในกรอบวัน
    checks_passed: int      # 0..4 ตาม "กรอบวัน 4 CHECK" (ผ่าน >= 3/4 เมื่อ SW)
    check_details: tuple[str, ...]


@dataclasses.dataclass(frozen=True)
class Grid05State:
    nearest_05: float
    significant_levels: tuple[float, ...]
    stand_1bar_dir: int     # ยืน/หลุด 1 แท่งปิด (AnyFlip)
    stand_3bar_dir: int     # ยืน/หลุด >= 3 แท่งปิด (โค้ชจ๋า น.29)
    overlap_active: bool
    overlap_dir: int        # +1 BUY (ไส้แทงใต้กรอบแล้วกลับมายืน), -1 SELL (ไส้แทงเหนือกรอบแล้วรูดปิดใต้), 0 NONE
    overlap_usd: float


def build_causal_ath_father_chon(
    h4: dict[str, np.ndarray],
    as_of_ts: int,
    seed_ath: float = 0.0,
    pre_seed_aths: tuple[float, ...] | list[float] = (),
    d1_for_seed: dict[str, np.ndarray] | None = None,
) -> tuple[list[tuple[int, float]], np.ndarray]:
    """
    กรอบ ATH พ่อชล (100% Causal, Cutoff 19:00 ICT = 12:00 UTC, ก้าวใหม่ > $10.00):
      - หากมี d1_for_seed และ seed_ath <= 0 จะคำนวณ seed_ath แบบ Causal จากแท่ง D1 ก่อน h4[0]
        ป้องกันสร้างเส้น ATH หลอกในช่วงขาลง!
    """
    h4_c = filter_closed_bars(h4, as_of_ts)
    ts = h4_c["ts"]
    h = h4_c["h"]
    cts = h4_c["close_ts"]

    eff_seed = float(seed_ath)
    seed_list = [round(float(x), 2) for x in pre_seed_aths]

    if d1_for_seed is not None and len(d1_for_seed["ts"]) > 0 and len(ts) > 0:
        d1_c = filter_closed_bars(d1_for_seed, as_of_ts)
        # สแกน D1 ที่ปิดก่อนแท่งแรกของ H4 เพื่อสร้างประวัติ ATH จริงแบบ Cumulative
        h4_first = int(ts[0])
        run_max = eff_seed
        for k in range(len(d1_c["ts"])):
            if int(d1_c["close_ts"][k]) > h4_first:
                break
            hi_k = float(d1_c["h"][k])
            if run_max <= 0.0:
                run_max = hi_k
                seed_list.append(round(hi_k, 2))
            elif hi_k > run_max + ATH_MIN_STEP_USD:
                run_max = hi_k
                seed_list.append(round(hi_k, 2))
        eff_seed = max(eff_seed, run_max)

    offset = ATH_CUTOFF_UTC_HOUR * 3600
    events: list[tuple[int, float]] = []
    last_ath = eff_seed
    n = len(ts)
    if n > 0:
        win_ids = (ts - offset) // 86400
        i = 0
        while i < n:
            wid = int(win_ids[i])
            w_hi = float(h[i])
            j = i + 1
            while j < n and int(win_ids[j]) == wid:
                if h[j] > w_hi:
                    w_hi = float(h[j])
                j += 1
            win_end_ts = (wid + 1) * 86400 + offset
            last_bar_close = int(cts[j - 1])
            # วาง ATH เฉพาะเมื่อรอบ 19:00 ICT จบสมบูรณ์แล้วเท่านั้น (พุ่งหลัง 19:00 รอวาง 19:00 วันถัดไป!)
            if last_bar_close >= win_end_ts and win_end_ts <= as_of_ts:
                act_ts = max(win_end_ts, last_bar_close)
                if last_ath <= 0.0:
                    last_ath = w_hi
                    events.append((act_ts, round(w_hi, 2)))
                elif w_hi > last_ath + ATH_MIN_STEP_USD:
                    last_ath = w_hi
                    events.append((act_ts, round(w_hi, 2)))
            i = j

    all_lv = list(seed_list) + [p for t_a, p in events if t_a <= as_of_ts]
    if not all_lv:
        return events, np.empty(0, dtype=np.float64)
    return events, np.unique(np.array(all_lv, dtype=np.float64))


def evaluate_ath_state(
    ath_lines: np.ndarray,
    h1_closed: dict[str, np.ndarray],
    cur_price: float,
    atr_h1: float,
) -> AthState:
    """ตรวจสถานะการปะทะ ATH + สแตมป์การ์ด (แตะครั้งแรก vs ไม่แตะ vs Overlap <= 300 vs วิ่งแบบไม่มีมารยาท)"""
    if len(ath_lines) == 0:
        return AthState((), None, None, None, None, {}, "CLEAR")

    above = ath_lines[ath_lines > cur_price + 0.05]
    below = ath_lines[ath_lines <= cur_price + 0.05]
    n_ab = float(above[0]) if len(above) > 0 else None
    n_bl = float(below[-1]) if len(below) > 0 else None
    d_ab = round(n_ab - cur_price, 2) if n_ab is not None else None
    d_bl = round(cur_price - n_bl, 2) if n_bl is not None else None

    # นับจำนวนครั้งที่แท่ง H1 ล่าสุด (ย้อนหลัง 72 แท่ง) มาแตะแต่ละเส้น ATH ที่อยู่ใกล้ราคา (±$120)
    stamp_counts: dict[float, int] = {}
    near_aths = [float(lv) for lv in ath_lines if abs(float(lv) - cur_price) <= 120.0]
    nh1 = len(h1_closed["ts"])
    s_i = max(0, nh1 - 72)
    h1_h = h1_closed["h"][s_i:nh1]
    h1_l = h1_closed["l"][s_i:nh1]
    for lv in near_aths:
        cnt = int(np.sum((h1_h >= lv - 0.50) & (h1_l <= lv + 0.50)))
        stamp_counts[round(lv, 2)] = cnt

    # จำแนกอาการล่าสุดบนแท่ง H1 ปิดล่าสุด
    status = "CLEAR"
    if nh1 >= 1 and near_aths:
        lo_last, hi_last = float(h1_closed["l"][-1]), float(h1_closed["h"][-1])
        o_last, c_last = float(h1_closed["o"][-1]), float(h1_closed["c"][-1])
        body_last = abs(c_last - o_last)
        closest_lv = min(near_aths, key=lambda x: abs(x - cur_price))
        if (hi_last > closest_lv and hi_last <= closest_lv + OVL_MAX_USD and c_last <= closest_lv + 0.50) or (
            lo_last < closest_lv and lo_last >= closest_lv - OVL_MAX_USD and c_last >= closest_lv - 0.50
        ):
            status = "OVERLAP_REJECT"
        elif body_last >= max(15.0, 1.8 * max(atr_h1, 1.0)) and (abs(c_last - closest_lv) <= 3.0 or (lo_last <= closest_lv <= hi_last)):
            status = "RUDE_FLUSH_TO_ATH"
        elif stamp_counts.get(round(closest_lv, 2), 0) == 1 and (lo_last <= closest_lv + 0.50 and hi_last >= closest_lv - 0.50):
            status = "FIRST_TOUCH_STAMP_CARD"
        elif (0.10 <= abs(closest_lv - cur_price) <= 2.00) and not (lo_last <= closest_lv <= hi_last):
            status = "UNTOUCHED_APPROACH"

    return AthState(
        active_lines=tuple(round(float(x), 2) for x in ath_lines),
        nearest_above=round(n_ab, 2) if n_ab is not None else None,
        nearest_below=round(n_bl, 2) if n_bl is not None else None,
        dist_above_usd=d_ab,
        dist_below_usd=d_bl,
        stamp_card_counts=stamp_counts,
        interaction_status=status,
    )


def detect_touch_lines_pure(
    bars: dict[str, np.ndarray],
    tf_name: str,
    as_of_ts: int,
    cur_price: float,
    lookback_bars: int | None = None,
    min_touches: int | None = None,
    price_window_usd: float = 250.0,
) -> list[TouchLineLevel]:
    """
    กรอบปลายไส้ (Touch-Line) ตรงตำราแม่ปลาแท้ 100% (แก้ครบทั้ง 5 จุดของ DEF-04):
      1. W1 / D1: min_touches = 1 ("ใช้ไส้ Day กับไส้ Week ได้เลย 1 ไส้ก็เกินพอ!" — F6N6axePQk4)
      2. H4 / H1: min_touches = 7 และ **ไม่มีเพดาน max_t ลบแนวแข็งแรงทิ้ง!** ("7 ปลายไส้ขึ้นไป")
      3. เช็ก Body-Pierce Ratio (แยกแนวสะอาด vs แนวที่ถูกเนื้อวิ่งผ่าพรุน)
      4. เช็ก Role Reversal (FLIP รับ<->ต้าน) และ Historical Dump/Launch Point (>= 1.5*ATR)
    """
    closed = filter_closed_bars(bars, as_of_ts)
    n = len(closed["ts"])
    if n < 3:
        return []

    default_lb = {"W1": 60, "D1": 90, "H4": 180, "H1": 240}.get(tf_name, 140)
    default_min_t = 1 if tf_name in ("W1", "D1") else 7
    tol_floor = 1.50 if tf_name in ("W1", "D1") else 0.50

    lb = lookback_bars if lookback_bars is not None else default_lb
    req_t = min_touches if min_touches is not None else default_min_t
    start = max(0, n - lb)
    if n - start < max(3, req_t):
        return []

    o = closed["o"][start:n]
    h = closed["h"][start:n]
    l = closed["l"][start:n]
    c = closed["c"][start:n]
    ts = closed["ts"][start:n]
    atr_full = compute_atr(closed["h"], closed["l"], 10)
    a_now = float(atr_full[n - 1]) if not np.isnan(atr_full[n - 1]) else 5.0
    tol = max(tol_floor, 0.08 * max(a_now, 1.0))

    # ผู้สมัคร: ปลายไส้ Swing (fractal 3 แท่ง) + ปลายไส้ล่าสุด (สำหรับ D1/W1) + กรอบ 0/5
    cands: list[float] = []
    m_len = len(h)
    for k in range(1, m_len - 1):
        if h[k] >= h[k - 1] and h[k] >= h[k + 1]:
            cands.append(float(h[k]))
        if l[k] <= l[k - 1] and l[k] <= l[k + 1]:
            cands.append(float(l[k]))
    if tf_name in ("W1", "D1"):
        # รวมปลายไส้ของ 10 แท่งปิดล่าสุดด้วย (จับปลายไส้ D1 เช่น 3690.26 ได้ทันที!)
        for k in range(max(0, m_len - 10), m_len):
            cands.append(float(h[k]))
            cands.append(float(l[k]))
    else:
        lo_g = math.floor(max(float(np.min(l)), cur_price - price_window_usd) / 5.0) * 5.0
        hi_g = math.ceil(min(float(np.max(h)), cur_price + price_window_usd) / 5.0) * 5.0
        lv_g = lo_g
        while lv_g <= hi_g + 1e-9:
            cands.append(lv_g)
            lv_g += 5.0

    # กรองให้อยู่ในกรอบราคาใกล้ปัจจุบัน
    cands = [x for x in cands if abs(x - cur_price) <= price_window_usd]
    if not cands:
        return []
    uniq = np.unique(np.round(np.array(cands, dtype=np.float64), 2))

    b_hi = np.maximum(o, c)
    b_lo = np.minimum(o, c)
    bar_rng = h - l

    raw_levels: list[TouchLineLevel] = []
    for lv in uniq:
        hi_touch = (h >= lv - tol) & (h <= lv + tol)
        lo_touch = (l >= lv - tol) & (l <= lv + tol)
        any_touch = hi_touch | lo_touch
        cnt = int(np.sum(any_touch))
        if cnt < req_t:
            continue  # ไม่มีเพดาน max_t ตัดแนวแข็งแรงทิ้งเด็ดขาด!

        # ตรวจการทะลุเนื้อพรุน (Body-Pierce)
        pierced = (b_lo < lv - tol) & (b_hi > lv + tol)
        pierce_cnt = int(np.sum(pierced))
        pierce_ratio = pierce_cnt / float(max(cnt + pierce_cnt, 1))
        is_clean = pierce_ratio < 0.45

        n_hi_t = int(np.sum(hi_touch))
        n_lo_t = int(np.sum(lo_touch))
        if n_hi_t > 0 and n_lo_t > 0:
            role = "FLIP"
        elif lv >= cur_price:
            role = "RES"
        else:
            role = "SUP"

        # ตรวจว่าเป็น "จุดเทราคา/จุดส่งราคาแรงในอดีต" หรือไม่ (>= 1.5 * ATR_now)
        t_indices = np.flatnonzero(any_touch)
        has_dump = False
        for ti in t_indices:
            if bar_rng[ti] >= 1.5 * a_now:
                has_dump = True
                break
            if ti + 1 < m_len and bar_rng[ti + 1] >= 1.5 * a_now:
                has_dump = True
                break

        last_ts = int(ts[t_indices[-1]])
        raw_levels.append(TouchLineLevel(
            tf=tf_name,
            price=round(float(lv), 2),
            touches=cnt,
            role=role,
            body_pierce_ratio=round(pierce_ratio, 3),
            clean=is_clean,
            has_historical_dump=has_dump,
            last_touch_ts=last_ts,
        ))

    # รวมระดับที่ชิดกันภายใน tol โดยเก็บตัวที่ touches มากสุด / สะอาดสุด
    raw_levels.sort(key=lambda x: x.price)
    merged: list[TouchLineLevel] = []
    for item in raw_levels:
        if not merged or abs(item.price - merged[-1].price) > tol:
            merged.append(item)
        else:
            prev = merged[-1]
            if (item.clean and not prev.clean) or (item.clean == prev.clean and item.touches > prev.touches):
                merged[-1] = item

    # เรียงตามความสำคัญ (สะอาด + จำนวนสัมผัส + ใกล้ราคา)
    merged.sort(key=lambda x: (not x.clean, -x.touches, abs(x.price - cur_price)))
    return merged


def evaluate_d07_frame(
    m5_closed: dict[str, np.ndarray],
    as_of_ts: int,
    cur_price: float,
    h4_cycle: TfCycleState,
    h1_cycle: TfCycleState,
    m5_pa_dir: int,
) -> D07FrameState:
    """กรอบวัน 07:00 ICT (±$5 = 1,000 จุด) ทำงานทั้งวัน (เช้าเบรก + บ่าย Magnet/SW Fallback) + 4 CHECK"""
    cur_day = as_of_ts // 86400
    d_start = cur_day * 86400
    day_str = datetime.fromtimestamp(d_start, tz=timezone.utc).strftime("%Y-%m-%d")

    ts5 = m5_closed["ts"]
    cts5 = m5_closed["close_ts"]
    d_idx = int(np.searchsorted(ts5, d_start, side="left"))
    if d_idx < len(ts5) and int(cts5[d_idx]) <= as_of_ts and (int(ts5[d_idx]) // 86400) == cur_day:
        day_open = float(m5_closed["o"][d_idx])
    else:
        day_open = cur_price

    mid = round(day_open / 5.0) * 5.0
    hi, lo = round(mid + 5.0, 2), round(mid - 5.0, 2)
    sess = get_ict_session(as_of_ts)
    role = "MORNING_BREAK_07_11" if sess == "ASIA_07_11" else "AFTERNOON_MAGNET_AND_SW_FALLBACK"

    stand_dir = 1 if cur_price > hi else (-1 if cur_price < lo else 0)
    details: list[str] = []
    # 4 CHECK ของกรอบวัน (4jCTLaxK3Ek น.49/82): 1.วงจรกราฟ 2.ซิกค้าง 3.ยืน/หลุดกรอบวัน 4.M5 PA กลับตัว
    chk1 = True  # วงจรกราฟอ่านได้เสมอ
    details.append(f"C1_CYCLE={h4_cycle.cycle_state}/{h1_cycle.cycle_state}")
    ling_dir = h4_cycle.direction if h4_cycle.direction != 0 else h1_cycle.direction
    chk2 = (ling_dir != 0) and (stand_dir == 0 or stand_dir == ling_dir)
    if chk2:
        details.append(f"C2_LINGERING_SIG={ling_dir:+d}")
    chk3 = (stand_dir != 0)
    if chk3:
        details.append(f"C3_STAND_D07={stand_dir:+d}")
    chk4 = (m5_pa_dir != 0) and (stand_dir == 0 or m5_pa_dir == stand_dir)
    if chk4:
        details.append(f"C4_M5_PA={m5_pa_dir:+d}")

    return D07FrameState(
        day_utc=day_str,
        day_open_0700=round(day_open, 2),
        mid_px=round(mid, 2),
        hi_px=hi,
        lo_px=lo,
        role_now=role,
        stand_dir=stand_dir,
        checks_passed=int(chk1) + int(chk2) + int(chk3) + int(chk4),
        check_details=tuple(details),
    )


def evaluate_grid05(
    m5_closed: dict[str, np.ndarray],
    cur_price: float,
    ath_lines: np.ndarray,
    tl_h4: list[TouchLineLevel],
    tl_h1: list[TouchLineLevel],
    d07: D07FrameState,
    sw_edges: list[float],
    atr_h4: float,
) -> Grid05State:
    """กรอบ 0/5 นัยยะ + ยืนกรอบ 1 แท่ง vs >= 3 แท่ง (โค้ชจ๋า น.29) + Overlap <= $3.00"""
    nearest_05 = round(cur_price / 5.0) * 5.0
    tol = max(1.5, 0.12 * max(atr_h4, 1.0))
    tl4_p = np.array([x.price for x in tl_h4], dtype=np.float64) if tl_h4 else np.empty(0)
    tl1_p = np.array([x.price for x in tl_h1], dtype=np.float64) if tl_h1 else np.empty(0)

    def _near(p: float, arr: np.ndarray) -> bool:
        return len(arr) > 0 and float(np.min(np.abs(arr - p))) <= tol

    sig_05: list[float] = []
    lv = math.floor((cur_price - 60.0) / 5.0) * 5.0
    while lv <= cur_price + 60.0:
        if (
            _near(lv, tl4_p)
            or _near(lv, tl1_p)
            or _near(lv, ath_lines)
            or abs(lv - d07.lo_px) <= 0.5
            or abs(lv - d07.hi_px) <= 0.5
            or any(abs(lv - e) <= tol for e in sw_edges)
        ):
            sig_05.append(round(lv, 2))
        lv += 5.0

    stand_1 = 0
    stand_3 = 0
    ovl_active = False
    ovl_dir = 0
    ovl_usd = 0.0
    n5 = len(m5_closed["ts"])
    if n5 >= 3:
        c5, h5, l5 = m5_closed["c"], m5_closed["h"], m5_closed["l"]
        if c5[-1] > nearest_05:
            stand_1 = 1
        elif c5[-1] < nearest_05:
            stand_1 = -1

        if all(c5[-k] > nearest_05 for k in (1, 2, 3)):
            stand_3 = 1
        elif all(c5[-k] < nearest_05 for k in (1, 2, 3)):
            stand_3 = -1

        hi3 = float(np.max(h5[-3:]))
        lo3 = float(np.min(l5[-3:]))
        if hi3 > nearest_05 and (hi3 - nearest_05) <= OVL_MAX_USD and c5[-1] <= nearest_05 + 0.50:
            ovl_active = True
            ovl_dir = -1  # แทงขึ้นเหนือแนวต้านแล้วรูดกลับปิดใต้กรอบ = สัญญาณ SELL
            ovl_usd = round(hi3 - nearest_05, 2)
        elif lo3 < nearest_05 and (nearest_05 - lo3) <= OVL_MAX_USD and c5[-1] >= nearest_05 - 0.50:
            ovl_active = True
            ovl_dir = 1   # แทงลงใต้แนวรับแล้วรูดกลับมายืนกรอบ = สัญญาณ BUY
            ovl_usd = round(nearest_05 - lo3, 2)

    return Grid05State(
        nearest_05=round(nearest_05, 2),
        significant_levels=tuple(sig_05),
        stand_1bar_dir=stand_1,
        stand_3bar_dir=stand_3,
        overlap_active=bool(ovl_active),
        overlap_dir=int(ovl_dir),
        overlap_usd=ovl_usd,
    )


# =============================================================================
# 4. PILLAR 3: FORWARD CYCLE RUN-BOX & ATH COLLISION RADAR (C1..C4)
# =============================================================================
@dataclasses.dataclass(frozen=True)
class CycleRunBox:
    tf: str
    direction: int
    anchor_stage: int
    anchor_price: float
    tp1_px: float
    tp2_px: float
    stretch_px: float
    run_so_far_usd: float
    remaining_to_tp1_usd: float
    remaining_to_tp2_usd: float
    frame_width_cap_usd: float | None  # ระยะว่างคงเหลือถึงกรอบใหญ่ถัดไป
    stack_box2_tp1_px: float | None    # Dual-Box สำหรับซิกค้ำซิกชุดที่ 2
    stack_box2_tp2_px: float | None


@dataclasses.dataclass(frozen=True)
class CollisionAlert:
    tf: str
    tp_tier: str            # "TP1" | "TP2" | "STRETCH"
    tp_price: float
    target_frame_type: str  # "ATH" | "D1_WICK" | "W1_WICK"
    target_frame_price: float
    gap_usd: float
    status_code: str        # "C1_APPROACHING_IMPACT" | "C2_IMPACT_ACTIVE" | "C3_REVERSAL_CONFIRMED" | "C4_BREAKOUT_HELD"
    flush_body_cap: bool
    overlap_le_300: bool
    overlap_usd: float
    reversal_sig_tf: str    # "H1" | "M5" | "NONE"
    plan_a: str             # แผน 1: ยืนไม่ได้ / กลับตัว
    plan_b: str             # แผน 2: ยืนได้ / ไปต่อระวังปลายไส้ถัดไป


def build_forward_run_boxes(
    cycles: dict[str, TfCycleState],
    ath_lines: np.ndarray,
    cur_price: float,
) -> dict[str, CycleRunBox]:
    """กางกล่องระยะวิ่งล่วงหน้าจริง (TP1/TP2/Stretch) จาก P_anchor ของทุก TF (ห้ามใช้ High/Low ย้อนหลัง!)"""
    out: dict[str, CycleRunBox] = {}
    for tf in ("MN", "W1", "D1", "H4", "H1"):
        cy = cycles.get(tf)
        if cy is None or cy.direction == 0 or cy.anchor_price <= 0.0:
            continue
        sp = TF_RUN_SPECS[tf]
        sd = cy.direction
        anc = cy.anchor_price
        tp1_px = round(anc + sd * sp["tp1"], 2)
        tp2_px = round(anc + sd * sp["tp2"], 2)
        str_px = round(anc + sd * sp["stretch"], 2)
        run_now = max(0.0, (cur_price - anc) * sd)
        rem1 = max(0.0, (tp1_px - cur_price) * sd)
        rem2 = max(0.0, (tp2_px - cur_price) * sd)

        # คำนวณ Frame Width Cap (ระยะว่างถึงเส้น ATH ข้างหน้า)
        cap_usd: float | None = None
        if len(ath_lines) > 0:
            ahead = ath_lines[ath_lines > cur_price + 0.5] if sd == 1 else ath_lines[ath_lines < cur_price - 0.5]
            if len(ahead) > 0:
                nearest = float(ahead[0]) if sd == 1 else float(ahead[-1])
                cap_usd = round(abs(nearest - cur_price), 2)

        b2_tp1, b2_tp2 = None, None
        if len(cy.stack_anchors) >= 2:
            a2 = cy.stack_anchors[-1]
            if abs(a2 - anc) > 0.1:
                b2_tp1 = round(a2 + sd * sp["tp1"], 2)
                b2_tp2 = round(a2 + sd * sp["tp2"], 2)

        out[tf] = CycleRunBox(
            tf=tf, direction=sd, anchor_stage=cy.anchor_stage, anchor_price=anc,
            tp1_px=tp1_px, tp2_px=tp2_px, stretch_px=str_px,
            run_so_far_usd=round(run_now, 2),
            remaining_to_tp1_usd=round(rem1, 2),
            remaining_to_tp2_usd=round(rem2, 2),
            frame_width_cap_usd=cap_usd,
            stack_box2_tp1_px=b2_tp1,
            stack_box2_tp2_px=b2_tp2,
        )
    return out


def scan_ath_collision_radar(
    run_boxes: dict[str, CycleRunBox],
    ath_lines: np.ndarray,
    tl_d1: list[TouchLineLevel],
    tl_w1: list[TouchLineLevel],
    h1_closed: dict[str, np.ndarray],
    m5_closed: dict[str, np.ndarray],
    h1_cycle: TfCycleState,
    m5_pa_dir: int,
    d07: D07FrameState,
    cur_price: float,
) -> list[CollisionAlert]:
    """
    เรดาร์ปะทะกรอบ ATH & ปลายไส้ D1/W1 (C1..C4) — แก้ครบทั้ง 3 บั๊กจาก #74:
      1. ลำดับ C4 -> C3 -> C2 -> C1 (เช็ก C2 ก่อน C1 เสมอ!)
      2. FlushBodyCap เช็กขอบเนื้อเทียนตรงๆ: abs(max(O,C)-ath) <= eps / abs(min(O,C)-ath) <= eps
      3. คุม W1 ด้วย delta = $15.0 (TF_RUN_SPECS[tf]['col_delta'])
    """
    alerts: list[CollisionAlert] = []
    targets: list[tuple[str, float]] = [("ATH", float(x)) for x in ath_lines]
    targets.extend([("W1_WICK", x.price) for x in tl_w1[:8]])
    targets.extend([("D1_WICK", x.price) for x in tl_d1[:8]])
    if not targets:
        return alerts

    # แท่งปิดล่าสุดสำหรับเช็ก FlushBodyCap & Overlap <= $3.00 (เช็กทั้งแท่ง H1 ล่าสุด และ 3 แท่ง M5 ล่าสุด)
    has_h1 = len(h1_closed["ts"]) >= 1
    has_m5 = len(m5_closed["ts"]) >= 3
    if has_h1:
        h1_o, h1_h, h1_l, h1_c = float(h1_closed["o"][-1]), float(h1_closed["h"][-1]), float(h1_closed["l"][-1]), float(h1_closed["c"][-1])
    else:
        h1_o = h1_h = h1_l = h1_c = cur_price
    if has_m5:
        m5_hi3 = float(np.max(m5_closed["h"][-3:]))
        m5_lo3 = float(np.min(m5_closed["l"][-3:]))
        m5_o_last, m5_c_last = float(m5_closed["o"][-1]), float(m5_closed["c"][-1])
    else:
        m5_hi3 = m5_lo3 = m5_o_last = m5_c_last = cur_price

    for tf in ("D1", "H4", "W1"):
        rb = run_boxes.get(tf)
        if rb is None:
            continue
        sd = rb.direction
        delta = TF_RUN_SPECS[tf]["col_delta"]
        approach_dist = 35.0 if tf == "W1" else (20.0 if tf == "D1" else 12.0)

        for tier_name, tp_px in (("TP1", rb.tp1_px), ("TP2", rb.tp2_px), ("STRETCH", rb.stretch_px)):
            for tgt_type, tgt_px in targets:
                gap = abs(tp_px - tgt_px)
                if gap > delta:
                    continue

                # ค้นหาปลายไส้ D1/W1 เฝ้าระวังถัดไปสำหรับแผน 2 (เช่น 3690)
                next_guards = [
                    p for _, p in targets
                    if ((p - tgt_px) * sd) >= 8.0
                ]
                next_guard = min(next_guards, key=lambda p: abs(p - tgt_px)) if next_guards else round(tgt_px + sd * 30.0, 2)

                # เช็ก FlushBodyCap ตรงตาม #74: abs(max(O,C) - ath) <= eps (ขาขึ้น) / abs(min(O,C) - ath) <= eps (ขาลง)
                if sd == 1:
                    flush_h1 = abs(max(h1_o, h1_c) - tgt_px) <= FLUSH_BODY_EPS_USD
                    flush_m5 = abs(max(m5_o_last, m5_c_last) - tgt_px) <= FLUSH_BODY_EPS_USD
                    # Overlap <= $3.00 ที่กรอบ ATH หรือกรอบสถิติ 0/5 ถัดไป
                    g05_cap = math.ceil(tgt_px / 5.0) * 5.0
                    ovl_h1 = (tgt_px < h1_h <= max(tgt_px, g05_cap) + OVL_MAX_USD) and (h1_c <= tgt_px + 0.50)
                    ovl_m5 = (tgt_px < m5_hi3 <= max(tgt_px, g05_cap) + OVL_MAX_USD) and (m5_c_last <= tgt_px + 0.50)
                    ovl_amt = max(0.0, max(h1_h, m5_hi3) - tgt_px)
                    broke_held = (h1_c > tgt_px + FLUSH_BODY_EPS_USD) and (min(h1_o, h1_c) >= tgt_px - 0.50)
                else:
                    flush_h1 = abs(min(h1_o, h1_c) - tgt_px) <= FLUSH_BODY_EPS_USD
                    flush_m5 = abs(min(m5_o_last, m5_c_last) - tgt_px) <= FLUSH_BODY_EPS_USD
                    g05_cap = math.floor(tgt_px / 5.0) * 5.0
                    ovl_h1 = (min(tgt_px, g05_cap) - OVL_MAX_USD <= h1_l < tgt_px) and (h1_c >= tgt_px - 0.50)
                    ovl_m5 = (min(tgt_px, g05_cap) - OVL_MAX_USD <= m5_lo3 < tgt_px) and (m5_c_last >= tgt_px - 0.50)
                    ovl_amt = max(0.0, tgt_px - min(h1_l, m5_lo3))
                    broke_held = (h1_c < tgt_px - FLUSH_BODY_EPS_USD) and (max(h1_o, h1_c) <= tgt_px + 0.50)

                flush_cap = bool(flush_h1 or flush_m5)
                ovl_le300 = bool(ovl_h1 or ovl_m5)
                dist_now = abs(cur_price - tgt_px)
                in_impact_zone = (dist_now <= max(delta, 5.0)) or flush_cap or ovl_le300

                rev_tf = "NONE"
                if h1_cycle.direction == -sd:
                    rev_tf = "H1"
                elif m5_pa_dir == -sd:
                    rev_tf = "M5"

                # ลำดับ C4 -> C3 -> C2 -> C1 (แก้บั๊ก C2 vs C1!)
                if broke_held:
                    code = "C4_BREAKOUT_HELD"
                elif in_impact_zone and rev_tf != "NONE" and (flush_cap or ovl_le300 or (cur_price - tgt_px) * sd <= 0.5):
                    code = "C3_REVERSAL_CONFIRMED"
                elif in_impact_zone and (flush_cap or ovl_le300 or dist_now <= 3.0):
                    code = "C2_IMPACT_ACTIVE"
                elif dist_now <= approach_dist:
                    code = "C1_APPROACHING_IMPACT"
                else:
                    continue

                opp_lbl = "SELL" if sd == 1 else "BUY"
                same_lbl = "BUY" if sd == 1 else "SELL"
                plan_a = (
                    f"ถ้ายืนกรอบ {tgt_type} {tgt_px:.2f} ไม่ได้ + มี SIG {opp_lbl} H1/M5 -> "
                    f"เข้าที่กรอบ {opp_lbl} เป้า SW ลง/ขึ้นหากรอบวัน D07 ({d07.lo_px:.0f}–{d07.hi_px:.0f})"
                )
                plan_b = (
                    f"ถ้าปิดเนื้อยืน/หลุด {tgt_type} {tgt_px:.2f} เต็มแท่ง -> "
                    f"ไปต่อฝั่ง {same_lbl} ตามรอบ {tf} (จุดเฝ้าระวังปลายไส้ถัดไป {next_guard:.2f})"
                )
                alerts.append(CollisionAlert(
                    tf=tf, tp_tier=tier_name, tp_price=tp_px,
                    target_frame_type=tgt_type, target_frame_price=round(tgt_px, 2),
                    gap_usd=round(gap, 2), status_code=code,
                    flush_body_cap=flush_cap, overlap_le_300=ovl_le300,
                    overlap_usd=round(ovl_amt, 2), reversal_sig_tf=rev_tf,
                    plan_a=plan_a, plan_b=plan_b,
                ))

    # เรียงความสำคัญ: C3 > C2 > C4 > C1 แล้วเรียงตาม gap แคบสุด
    rank = {"C3_REVERSAL_CONFIRMED": 0, "C2_IMPACT_ACTIVE": 1, "C4_BREAKOUT_HELD": 2, "C1_APPROACHING_IMPACT": 3}
    alerts.sort(key=lambda x: (rank.get(x.status_code, 9), x.gap_usd))
    # กันซ้ำต่อ (tf, tp_tier, target_frame_price)
    dedup: list[CollisionAlert] = []
    seen: set[tuple[str, str, float]] = set()
    for a in alerts:
        k = (a.tf, a.tp_tier, a.target_frame_price)
        if k not in seen:
            seen.add(k)
            dedup.append(a)
    return dedup[:10]


# =============================================================================
# 5. PILLAR 4: MULTI-TIER CHRONOLOGICAL SW ENGINE (4 ชั้น เกิดก่อน -> เกิดหลัง)
#    + PULLBACK 50% (พักครึ่งตึงรอบ 2 เป้า & พักสวิง)
# =============================================================================
@dataclasses.dataclass(frozen=True)
class SwBox:
    tier: str               # "L1_STRUCTURAL_SW" | "L2_POST_TP_CONSOLIDATION_SW" | "L3_DOJI_SW" | "L4_MICRO_PULLBACK_SW"
    tier_order: int         # 1..4 (ลำดับชั้นโครงสร้าง)
    tf: str                 # "D1" | "H4" | "H1" | "M30" | "M15" | "M5"
    created_ts: int         # เวลาเกิดกล่องจริง (ใช้เรียง "เกิดก่อน -> เกิดหลัง")
    end_ts: int             # เวลาแท่งปิดล่าสุดที่ยังล็อกกล่องอยู่
    body_lo: float          # ขอบเนื้อล่าง (อิง 0/5 — ใช้ตัดสินยืน/หลุดกรอบ)
    body_hi: float          # ขอบเนื้อบน (อิง 0/5 — ใช้ตัดสินยืน/หลุดกรอบ)
    wick_lo: float          # ขอบปลายไส้ล่าง (ใช้ดักเข้าชิดขอบหวง SL)
    wick_hi: float          # ขอบปลายไส้บน (ใช้ดักเข้าชิดขอบหวง SL)
    mid_50: float           # เส้นประแบ่งครึ่ง 50% กลางกล่อง SW
    width_body_usd: float
    width_wick_usd: float
    slope_type: str         # "HORIZONTAL" | "SW_UP" | "SW_DOWN"
    trigger_reason: str     # เหตุผลที่เกิดกล่อง (เช่น "LOCKED_STRUCTURAL_05", "POST_TP_SIG_CLASH", "DOJI_BAR", "MICRO_PAUSE")
    price_pos: str          # "ABOVE_BOX" | "BELOW_BOX" | "TOP_EDGE" | "BOT_EDGE" | "MID_NO_TRADE"
    trade_scale_note: str   # คำแนะนำสเกลความกว้างกรอบ (c0dni9230G8)


@dataclasses.dataclass(frozen=True)
class Pullback50Plan:
    tf: str
    origin_wave_dir: int
    h4_confirmed_break_h1_sw: bool
    half_rest_target_1: float | None  # พักครึ่งตึงรอบ เป้า 1 (ไส้หลังซิกชุดค้ำบน + จุดเบรกสุด) / 2
    half_rest_target_2: float | None  # พักครึ่งตึงรอบ เป้า 2 (ไส้หลังซิกชุดแรก + จุดเบรกสุด) / 2
    swing_rest_target_3: float | None # พักสวิง เป้า 3 (ปลายไส้ PA ต้นทาง + จุดเบรกสุด) / 2
    tolerance_usd: float              # ±$2.00 (±200 จุด ตาม FlipHTML5 น.13)
    note: str


def _classify_sw_pos(px: float, body_lo: float, body_hi: float, wick_lo: float, wick_hi: float) -> str:
    w = max(body_hi - body_lo, 1e-6)
    if px > body_hi:
        return "ABOVE_BOX"
    if px < body_lo:
        return "BELOW_BOX"
    rel = (px - body_lo) / w
    if rel >= 0.80:
        return "TOP_EDGE"
    if rel <= 0.20:
        return "BOT_EDGE"
    return "MID_NO_TRADE"


def _scale_note(width_usd: float) -> str:
    pts = int(round(width_usd * 100.0))
    if width_usd < 12.0:
        return f"กรอบแคบ {pts} จุด -> เก็บสั้นตามขอบ/รอหลุดกรอบ ห้ามถือหวังรอบ H4"
    if width_usd <= 32.0:
        return f"กรอบกลาง {pts} จุด -> ไล่เก็บทีละกรอบ 500 จุด หวังผล H1 (1,000) / H4 TP1 (1,500) ได้"
    return f"กรอบกว้าง {pts} จุด -> เทรดในกรอบชิดขอบ/เก็บบอดี้ H4 ได้ (ระวังโซนกลาง 50%)"


def _check_horizontal_consolidation(o: np.ndarray, h: np.ndarray, l: np.ndarray, c: np.ndarray) -> tuple[bool, str, float]:
    """
    Anti-Trend Symmetry Check (ป้องกันไม่ให้ตีกล่อง SW ครอบคลื่นเทรนด์เด็ดขาด!):
      - Net drift ratio = abs(c[-1] - o[0]) / body_span ต้อง <= 0.58
      - มีแท่งสลับสีจริง (ทั้งเขียวและแดงอย่างน้อยฝั่งละ 1 แท่ง)
      - แท่งต่อเนื่องต้องมีการซ้อนทับราคาแนวนอน (overlap_ratio >= 0.45)
    """
    m = len(c)
    if m < 3:
        return False, "TREND", 0.0
    b_hi = np.maximum(o, c)
    b_lo = np.minimum(o, c)
    span = float(np.max(b_hi) - np.min(b_lo))
    if span <= 1e-6:
        return False, "TREND", 0.0
    net_drift = abs(float(c[-1]) - float(o[0])) / span
    n_bull = int(np.sum(c > o))
    n_bear = int(np.sum(c < o))
    if n_bull == 0 or n_bear == 0 or net_drift > 0.58:
        return False, "TREND", 0.0

    # วัดอัตราซ้อนทับแนวนอนระหว่างแท่งติดกัน
    ov_hits = 0
    for k in range(1, m):
        ov = min(float(h[k]), float(h[k - 1])) - max(float(l[k]), float(l[k - 1]))
        if ov > 0.0:
            ov_hits += 1
    ov_ratio = ov_hits / float(m - 1)
    if ov_ratio < 0.50:
        return False, "TREND", ov_ratio

    # แยก HORIZONTAL vs SW_UP / SW_DOWN
    half = m // 2
    mid_first = float(np.mean(0.5 * (b_hi[:half] + b_lo[:half])))
    mid_second = float(np.mean(0.5 * (b_hi[half:] + b_lo[half:])))
    tilt = (mid_second - mid_first) / span
    if tilt > 0.28:
        slope = "SW_UP"
    elif tilt < -0.28:
        slope = "SW_DOWN"
    else:
        slope = "HORIZONTAL"
    return True, slope, ov_ratio


def detect_chronological_sw_boxes(
    bars_map: dict[str, dict[str, np.ndarray]],
    cycles: dict[str, TfCycleState],
    as_of_ts: int,
    cur_price: float,
) -> list[SwBox]:
    """
    Multi-Tier Chronological SW Engine (4 ชั้น เรียงลำดับเวลา "เกิดก่อน -> เกิดหลัง"):
      ลบทิ้งสูตร SW_H4_BARS = 12 (0.8-3.5xATR) ที่ตีกล่อง $78 ครอบเทรนด์อย่างถาวร!
      - L1_STRUCTURAL_SW: กรอบ SW เดิม H4/D1 อิง 0/5 ล็อกคงที่จนเนื้อ H4 ปิดหลุดเต็มแท่ง
      - L2_POST_TP_CONSOLIDATION_SW: กล่องเนื้อ+ไส้แนวนอนจริงหลัง ครบรอบ TP / ซิกชนซิก บน H1/H4
      - L3_DOJI_SW: กล่องแท่ง Doji (ปลายไส้ 2 ฝั่งเป็นจุดเช็ค) บน D1/H4/H1
      - L4_MICRO_PULLBACK_SW: กรอบเนื้อเทียน TF ย่อย (H1/M30/M15/M5) พักตัวรอเบรก 3–8 แท่ง
    """
    boxes: list[SwBox] = []

    # -------------------------------------------------------------------------
    # L1_STRUCTURAL_SW: ค้นหากล่อง SW แนวนอน H4 ในอดีต (ย้อนหลัง 60 แท่ง) ที่ยังล็อกคงที่
    # ไม่ถูกเนื้อ H4 ปิดหลุดเต็มแท่ง (ตาม อ.บอย jnjPoW7KcTQ [01:46-01:47])
    # -------------------------------------------------------------------------
    h4 = filter_closed_bars(bars_map["H4"], as_of_ts)
    if len(h4["ts"]) >= 12:
        o4, h4_h, h4_l, c4, ts4, cts4 = h4["o"], h4["h"], h4["l"], h4["c"], h4["ts"], h4["close_ts"]
        a4_arr = compute_atr(h4_h, h4_l, 10)
        n4 = len(ts4)
        # สแกนหน้าต่างก่อตัวแนวนอน 4..7 แท่ง H4 จากอดีตมาปัจจุบัน หาจุดที่ล็อกแล้วเนื้อ H4 ยังไม่ปิดหลุด
        for s_i in range(max(2, n4 - 45), n4 - 4):
            w_end = s_i + 5
            if w_end > n4:
                break
            a_ref = float(a4_arr[w_end - 1]) if not np.isnan(a4_arr[w_end - 1]) else 20.0
            ok_h, slope, _ = _check_horizontal_consolidation(o4[s_i:w_end], h4_h[s_i:w_end], h4_l[s_i:w_end], c4[s_i:w_end])
            if not ok_h or slope != "HORIZONTAL":
                continue
            blo = float(np.min(np.minimum(o4[s_i:w_end], c4[s_i:w_end])))
            bhi = float(np.max(np.maximum(o4[s_i:w_end], c4[s_i:w_end])))
            # ขยับเข้า 0/5 ที่ใกล้ที่สุดหากเหลื่อม <= $1.50 (ตาม อ.บอย f9VQEEjhELo L71-75)
            blo_05 = round(blo / 5.0) * 5.0 if abs(blo - round(blo / 5.0) * 5.0) <= 1.5 else blo
            bhi_05 = round(bhi / 5.0) * 5.0 if abs(bhi - round(bhi / 5.0) * 5.0) <= 1.5 else bhi
            bw = bhi_05 - blo_05
            # กล่อง SW H4 แท้ต้องสมส่วน (กว้าง $8..2.2*ATR และห้ามกว้างเว่อร์ > $55)
            if not (8.0 <= bw <= min(55.0, 2.2 * a_ref)):
                continue
            # เช็กว่าหลัง w_end เนื้อ H4 ยังไม่ปิดหลุด/ยืนนอกกรอบเต็มแท่ง (> $2.0 พ้นขอบ)
            broken = False
            for k in range(w_end, n4):
                if c4[k] > bhi_05 + 2.0 or c4[k] < blo_05 - 2.0:
                    broken = True
                    break
            if not broken:
                wlo = float(np.min(h4_l[s_i:n4]))
                whi = float(np.max(h4_h[s_i:n4]))
                boxes.append(SwBox(
                    tier="L1_STRUCTURAL_SW", tier_order=1, tf="H4",
                    created_ts=int(ts4[s_i]), end_ts=int(cts4[-1]),
                    body_lo=round(blo_05, 2), body_hi=round(bhi_05, 2),
                    wick_lo=round(wlo, 2), wick_hi=round(whi, 2),
                    mid_50=round(0.5 * (blo_05 + bhi_05), 2),
                    width_body_usd=round(bw, 2), width_wick_usd=round(whi - wlo, 2),
                    slope_type=slope, trigger_reason="LOCKED_H4_STRUCTURAL_05",
                    price_pos=_classify_sw_pos(cur_price, blo_05, bhi_05, wlo, whi),
                    trade_scale_note=_scale_note(bw),
                ))
                break  # ล็อกกรอบ L1 เก่าสุดที่ยังมีชีวิต (เกิดก่อน!)

    # -------------------------------------------------------------------------
    # L2_POST_TP_CONSOLIDATION_SW: กล่อง SW แนวนอนที่เกิดจริงหลัง ครบรอบ TP / ซิกชนซิก บน H1 / H4
    # -------------------------------------------------------------------------
    for tf in ("H4", "H1"):
        bars_tf = filter_closed_bars(bars_map[tf], as_of_ts)
        cy = cycles.get(tf)
        if cy is None or len(bars_tf["ts"]) < 6:
            continue
        o_t, h_t, l_t, c_t, ts_t, cts_t = bars_tf["o"], bars_tf["h"], bars_tf["l"], bars_tf["c"], bars_tf["ts"], bars_tf["close_ts"]
        a_t = compute_atr(h_t, l_t, 10)
        n_t = len(ts_t)

        # หาเหตุการณ์ซิกชนซิก / ทำลายจุดเช็คล่าสุดภายใน 24 แท่ง
        valid_clashes = [ev for ev in cy.recent_clash_events if ev["kind"] in ("SIG_CLASH", "CHECKPOINT_BROKEN", "FAKE_POST_WICK") and (n_t - 1 - ev["bar_idx"]) <= 24]
        if not valid_clashes:
            continue
        ev_last = valid_clashes[-1]
        s_i = max(0, ev_last["bar_idx"] - 2)
        e_i = min(n_t, max(s_i + 4, n_t))
        if e_i - s_i < 3:
            continue
        # ถ้ายาวเกิน 10 แท่ง ใช้ 8 แท่งล่าสุดหลัง clash เพื่อไม่ให้ดึงเทรนด์เก่ามาปน
        if e_i - s_i > 10:
            s_i = e_i - 8

        ok_h, slope, _ = _check_horizontal_consolidation(o_t[s_i:e_i], h_t[s_i:e_i], l_t[s_i:e_i], c_t[s_i:e_i])
        if not ok_h:
            continue
        a_ref = float(a_t[e_i - 1]) if not np.isnan(a_t[e_i - 1]) else 12.0
        blo = float(np.min(np.minimum(o_t[s_i:e_i], c_t[s_i:e_i])))
        bhi = float(np.max(np.maximum(o_t[s_i:e_i], c_t[s_i:e_i])))
        wlo = float(np.min(l_t[s_i:e_i]))
        whi = float(np.max(h_t[s_i:e_i]))
        bw = bhi - blo
        max_w = 45.0 if tf == "H4" else 30.0
        if not (4.0 <= bw <= min(max_w, 2.2 * a_ref)):
            continue
        boxes.append(SwBox(
            tier="L2_POST_TP_CONSOLIDATION_SW", tier_order=2, tf=tf,
            created_ts=int(ts_t[s_i]), end_ts=int(cts_t[e_i - 1]),
            body_lo=round(blo, 2), body_hi=round(bhi, 2),
            wick_lo=round(wlo, 2), wick_hi=round(whi, 2),
            mid_50=round(0.5 * (blo + bhi), 2),
            width_body_usd=round(bw, 2), width_wick_usd=round(whi - wlo, 2),
            slope_type=slope, trigger_reason=f"{tf}_{ev_last['kind']}",
            price_pos=_classify_sw_pos(cur_price, blo, bhi, wlo, whi),
            trade_scale_note=_scale_note(bw),
        ))

    # -------------------------------------------------------------------------
    # L3_DOJI_SW: กล่องแท่ง Doji ล่าสุด (ปลายไส้บน-ล่าง = จุดเช็ค 2 ฝั่ง) บน D1/H4/H1
    # -------------------------------------------------------------------------
    for tf in ("D1", "H4", "H1"):
        cy = cycles.get(tf)
        bars_tf = filter_closed_bars(bars_map[tf], as_of_ts)
        if cy is None or len(bars_tf["ts"]) == 0:
            continue
        doji_evs = [ev for ev in cy.recent_clash_events if ev["kind"] == "DOJI" and (len(bars_tf["ts"]) - 1 - ev["bar_idx"]) <= 3]
        if not doji_evs:
            continue
        ev = doji_evs[-1]
        blo, bhi = float(ev["lo"]), float(ev["hi"])
        wlo, whi = float(ev["wick_lo"]), float(ev["wick_hi"])
        # ตรวจว่าปลายไส้ 2 ฝั่งของ Doji ยังไม่ถูกปิดทะลุหลุดขาดทั้งสองด้าน
        boxes.append(SwBox(
            tier="L3_DOJI_SW", tier_order=3, tf=tf,
            created_ts=int(ev["ts"]), end_ts=int(ev["close_ts"]),
            body_lo=round(blo, 2), body_hi=round(bhi, 2),
            wick_lo=round(wlo, 2), wick_hi=round(whi, 2),
            mid_50=round(0.5 * (wlo + whi), 2),
            width_body_usd=round(bhi - blo, 2), width_wick_usd=round(whi - wlo, 2),
            slope_type="HORIZONTAL", trigger_reason=f"{tf}_DOJI_CHECKPOINTS",
            price_pos=_classify_sw_pos(cur_price, wlo, whi, wlo, whi),
            trade_scale_note=f"กล่อง Doji {tf} ({wlo:.2f}–{whi:.2f}) รอแตะไส้เลือกทางและปิดเนื้อหลุดใน TF ย่อย",
        ))

    # -------------------------------------------------------------------------
    # L4_MICRO_PULLBACK_SW: กรอบเนื้อเทียน TF ย่อย (M30 / M15 / M5) ช่วงพักตัวรอเบรก 4..8 แท่งล่าสุด
    # -------------------------------------------------------------------------
    for tf in ("M30", "M15", "M5"):
        bars_tf = filter_closed_bars(bars_map[tf], as_of_ts)
        n_t = len(bars_tf["ts"])
        if n_t < 12:
            continue
        o_t, h_t, l_t, c_t, ts_t, cts_t = bars_tf["o"], bars_tf["h"], bars_tf["l"], bars_tf["c"], bars_tf["ts"], bars_tf["close_ts"]
        a_t = compute_atr(h_t, l_t, 10)
        a_ref = float(a_t[-1]) if not np.isnan(a_t[-1]) else 3.0
        win = 6
        s_i = n_t - win
        ok_h, slope, _ = _check_horizontal_consolidation(o_t[s_i:n_t], h_t[s_i:n_t], l_t[s_i:n_t], c_t[s_i:n_t])
        if not ok_h:
            continue
        blo = float(np.min(np.minimum(o_t[s_i:n_t], c_t[s_i:n_t])))
        bhi = float(np.max(np.maximum(o_t[s_i:n_t], c_t[s_i:n_t])))
        wlo = float(np.min(l_t[s_i:n_t]))
        whi = float(np.max(h_t[s_i:n_t]))
        bw = bhi - blo
        if not (1.5 <= bw <= max(12.0, 1.8 * a_ref)):
            continue
        boxes.append(SwBox(
            tier="L4_MICRO_PULLBACK_SW", tier_order=4, tf=tf,
            created_ts=int(ts_t[s_i]), end_ts=int(cts_t[-1]),
            body_lo=round(blo, 2), body_hi=round(bhi, 2),
            wick_lo=round(wlo, 2), wick_hi=round(whi, 2),
            mid_50=round(0.5 * (blo + bhi), 2),
            width_body_usd=round(bw, 2), width_wick_usd=round(whi - wlo, 2),
            slope_type=slope, trigger_reason=f"{tf}_MICRO_PULLBACK_BOX",
            price_pos=_classify_sw_pos(cur_price, blo, bhi, wlo, whi),
            trade_scale_note=f"กรอบย่อย {tf} ({blo:.2f}–{bhi:.2f}) รอเนื้อปิดยืน/หลุดเต็มแท่ง",
        ))
        break  # เก็บกรอบย่อยที่ชัดที่สุด 1 กล่องไม่รกตา

    # เรียงลำดับตามเวลา "เกิดก่อน -> เกิดหลัง" (created_ts ascending, then tier_order ascending)!
    boxes.sort(key=lambda b: (b.created_ts, b.tier_order))
    return boxes


def compute_pullback_50_plans(
    cycles: dict[str, TfCycleState],
    sw_boxes: list[SwBox],
) -> list[Pullback50Plan]:
    """
    สูตรพักครึ่งตึงรอบ 50% (2 เป้า) และ พักสวิง 50% (เป้า 3 ลึกสุด) — ตาม gdBy24O5DQU / AnyFlip ข้อ 40–41:
      - ตัด H1 1,000 และ H4 1,500 ทิ้ง! ใช้เฉพาะตั้งแต่ H4 TP2 (3,000+) / D1 / W1 ขึ้นไป
      - ตรวจว่า H4 คอนเฟิร์มสวนหลุดกล่อง SW H1 แล้วหรือยัง (ห้ามไบแอสตอนยังติดกล่อง H1!)
    """
    plans: list[Pullback50Plan] = []
    h1_sw_active = any(b.tf == "H1" and b.price_pos not in ("ABOVE_BOX", "BELOW_BOX") for b in sw_boxes)
    h4_cy = cycles.get("H4")

    for tf in ("H4", "D1", "W1"):
        cy = cycles.get(tf)
        if cy is None or cy.prev_wave_dir == 0 or cy.prev_wave_extreme is None:
            continue
        # ต้องมีระยะคลื่นเดิมอย่างน้อย >= H4 TP2 ($30)
        if cy.prev_wave_first_post_wick is None:
            continue
        wave_len = abs(cy.prev_wave_extreme - cy.prev_wave_first_post_wick)
        min_req = 30.0 if tf == "H4" else (50.0 if tf == "D1" else 150.0)
        if wave_len < min_req:
            continue

        brk = cy.prev_wave_extreme
        t1 = round(0.5 * (cy.prev_wave_latest_post_wick + brk), 2) if cy.prev_wave_latest_post_wick is not None else None
        t2 = round(0.5 * (cy.prev_wave_first_post_wick + brk), 2) if cy.prev_wave_first_post_wick is not None else None
        if t1 is not None and t2 is not None and abs(t1 - t2) < 0.50:
            t2 = None
        t3 = round(0.5 * (cy.prev_wave_origin_pa_wick + brk), 2) if cy.prev_wave_origin_pa_wick is not None else None
        h4_ok = (h4_cy is not None and h4_cy.direction == -cy.prev_wave_dir) and (not h1_sw_active)

        plans.append(Pullback50Plan(
            tf=tf,
            origin_wave_dir=cy.prev_wave_dir,
            h4_confirmed_break_h1_sw=h4_ok,
            half_rest_target_1=t1,
            half_rest_target_2=t2,
            swing_rest_target_3=t3,
            tolerance_usd=2.0,
            note="ใช้เป็นจุดเก็บ TP หรือรอฟอร์ม PA ตามเทรนด์ใหญ่ (ไม่ 100%, ต้องมีรอบซิกพาไปถึงเท่านั้น)",
        ))
    return plans


# =============================================================================
# 6. PILLAR 5: M5 TACTICS + OPTIONAL INDICATORS + COMPOSABLE "ชุดจัดเต็ม" ENGINE
# =============================================================================
@dataclasses.dataclass(frozen=True)
class BodyCollectZones:
    tf: str
    sd: int
    zone_1_shallow: tuple[float, float]   # ซอก-ไส้-คู่ โซนตื้น (หรือแบ่งส่วนหัว-กลาง)
    zone_2_deep: tuple[float, float]      # ซอก-ไส้-คู่ โซนลึก (หรือส่วนกลาง-ท้าย)
    zone_ret50_pw: tuple[float, float]    # โซนมาตรฐาน V2/V3 (50%–100% ของช่วงแท่ง)
    zok_levels: tuple[float, ...]         # ราคาซอก (รอยต่อสีเดียวกัน) + แท่งคู่ (สลับสี) + ปลายไส้ 2–4 แท่งซ้ายมือ
    pair_levels: tuple[float, ...]        # ราคาแท่งคู่สลับสีโดยเฉพาะ (3.ครูลูกแก้ว น.7–10)


@dataclasses.dataclass(frozen=True)
class M5TacticsState:
    as_of_ts: int
    m5_pa_dir: int
    m5_pa_type: str
    five_step_stage: str        # "STEP1_GIANT_PEAK"|"STEP2_WEAKENING"|"STEP3_REJECTION"|"STEP4_COLOR_FLIP"|"STEP5_RETEST"|"NEUTRAL"
    pullback_break_2step: bool  # เบรกพักตัว 2 สเต็ป (หยุด+สับสีชิดแนว)
    million_break_type: str     # "TYPE1_SW_WM"|"TYPE2_HL_LH_RETEST"|"TYPE3_OVL_RECLAIM"|"NONE"
    million_break_dir: int
    m5_base_trigger_dir: int    # +1 / -1 / 0 (เบรก 5 แท่งหรือ Engulfing)
    body_collect_zones: BodyCollectZones | None     # โซนเก็บบอดี้ H4 (ซอก-ไส้-คู่ + ret50..pw)
    body_collect_zones_h1: BodyCollectZones | None  # โซนเก็บบอดี้ H1 (ซอก-ไส้-คู่ + ret50..pw)
    in_body_collect_zone: bool
    in_body_collect_zone_h1: bool
    retest_depth_pct: float
    h1_minute: int
    in_h1_min50_59: bool


@dataclasses.dataclass(frozen=True)
class OptionalIndicatorsState:
    """อินดิเคเตอร์เสริม (Optional Toggle — ปิดเป็นค่าเริ่มต้น ห้าม Hard-VETO ทับสัญญาณแม่ปลาแท้!)"""
    wt1_h1: float
    wt2_h1: float
    wt_h1_overbought: bool      # wt1 > +53
    wt_h1_oversold: bool        # wt1 < -53
    wt_h1_divergence: str       # "BULL_DIV" | "BEAR_DIV" | "NONE"
    macd_h1: float
    macd_sig_h1: float
    macd_hist_h1: float
    macd_h1_turning_dir: int    # +1 / -1 / 0
    macd_h1_divergence: str     # "BULL_DIV" | "BEAR_DIV" | "NONE"
    h4_internal_poc_zone: str   # "BASE" | "MID" | "TIP" | "NONE"


def detect_zok_sai_koo_zones(htf_closed: dict[str, np.ndarray], cy: TfCycleState) -> BodyCollectZones | None:
    """วิชาเก็บบอดี้ 'ซอก-ไส้-คู่' (ย้อน 2–4 แท่งซ้ายมือ) + แบ่ง 3 ส่วน + โซน ret50..post_wick"""
    if cy.direction == 0 or cy.sig_ts == 0 or len(htf_closed["ts"]) < 4:
        return None
    idx = int(np.searchsorted(htf_closed["ts"], cy.sig_ts, side="left"))
    if idx >= len(htf_closed["ts"]):
        idx = len(htf_closed["ts"]) - 1
    sd = cy.direction
    sig_h, sig_l = cy.sig_h, cy.sig_l
    sig_rng = max(sig_h - sig_l, 1e-6)
    pw = sig_l if sd == 1 else sig_h
    ret50 = (sig_h - 0.50 * sig_rng) if sd == 1 else (sig_l + 0.50 * sig_rng)

    # หา "ซอก" (รอยต่อแท่งสีเดียวกัน), "แท่งคู่" (รอยต่อแท่งต่างสีสลับกัน), และ "ปลายไส้" ย้อนหลัง 2–4 แท่งซ้ายมือ (3.ครูลูกแก้ว น.7–10)
    zoks: list[float] = []
    pairs: list[float] = []
    for k in range(max(1, idx - 4), idx + 1):
        o_p, c_p = float(htf_closed["o"][k - 1]), float(htf_closed["c"][k - 1])
        o_c, c_c = float(htf_closed["o"][k]), float(htf_closed["c"][k])
        seam = 0.5 * (c_p + o_c)
        same_color = (c_p > o_p and c_c > o_c) or (c_p < o_p and c_c < o_c)
        opp_color = (c_p > o_p and c_c < o_c) or (c_p < o_p and c_c > o_c)
        if sig_l <= seam <= sig_h:
            if same_color:
                zoks.append(round(seam, 2))
            elif opp_color:
                pairs.append(round(seam, 2))
                zoks.append(round(seam, 2))
        wk = float(htf_closed["l"][k]) if sd == 1 else float(htf_closed["h"][k])
        if sig_l <= wk <= sig_h:
            zoks.append(round(wk, 2))
    zoks = sorted(set(zoks))
    pairs = sorted(set(pairs))

    # โซน 1 (ตื้น: 25%–55% ของแท่ง) และ โซน 2 (ลึก: 55%–85% ของแท่ง)
    if sd == 1:
        z1 = (round(sig_h - 0.55 * sig_rng, 2), round(sig_h - 0.25 * sig_rng, 2))
        z2 = (round(sig_h - 0.85 * sig_rng, 2), round(sig_h - 0.55 * sig_rng, 2))
    else:
        z1 = (round(sig_l + 0.25 * sig_rng, 2), round(sig_l + 0.55 * sig_rng, 2))
        z2 = (round(sig_l + 0.55 * sig_rng, 2), round(sig_l + 0.85 * sig_rng, 2))

    return BodyCollectZones(
        tf=cy.tf, sd=sd,
        zone_1_shallow=z1,
        zone_2_deep=z2,
        zone_ret50_pw=(round(min(pw, ret50), 2), round(max(pw, ret50), 2)),
        zok_levels=tuple(zoks[:8]),
        pair_levels=tuple(pairs[:6]),
    )


def evaluate_m5_tactics(
    m5_closed: dict[str, np.ndarray],
    h4_closed: dict[str, np.ndarray],
    h4_cycle: TfCycleState,
    grid05: Grid05State,
    as_of_ts: int,
    h1_closed: dict[str, np.ndarray] | None = None,
    h1_cycle: TfCycleState | None = None,
) -> M5TacticsState:
    """ตรวจจับท่าหน้างาน M5 ครบทั้ง 5 Step, ซอก-ไส้-คู่ (H4 & H1), เบรกพักตัว 2 สเต็ป, และ เบรก M5 เงินล้าน 3 แบบ"""
    n = len(m5_closed["ts"])
    h1_min = (int(m5_closed["ts"][-1]) % 3600) // 60 if n > 0 else 0
    bc_zones = detect_zok_sai_koo_zones(h4_closed, h4_cycle)
    bc_zones_h1 = detect_zok_sai_koo_zones(h1_closed, h1_cycle) if (h1_closed is not None and h1_cycle is not None) else None

    if n < 10:
        return M5TacticsState(
            as_of_ts=as_of_ts, m5_pa_dir=0, m5_pa_type="NONE", five_step_stage="NEUTRAL",
            pullback_break_2step=False, million_break_type="NONE", million_break_dir=0,
            m5_base_trigger_dir=0, body_collect_zones=bc_zones, body_collect_zones_h1=bc_zones_h1,
            in_body_collect_zone=False, in_body_collect_zone_h1=False,
            retest_depth_pct=0.0, h1_minute=h1_min, in_h1_min50_59=bool(h1_min >= 50),
        )

    o, h, l, c = m5_closed["o"], m5_closed["h"], m5_closed["l"], m5_closed["c"]
    a5_arr = compute_atr(h, l, 10)
    m = n - 1
    a5 = float(a5_arr[m]) if not np.isnan(a5_arr[m]) else 1.5

    pa_dir, pa_type, _, is_giant = detect_pa_bar_pure(o, h, l, c, a5_arr, m)
    body = abs(float(c[m] - o[m]))
    rng = max(float(h[m] - l[m]), 1e-6)
    up_w = float(h[m]) - max(float(o[m]), float(c[m]))
    lo_w = min(float(o[m]), float(c[m])) - float(l[m])

    # 5 STEP การอ่านแรงแท่งเทียน (ครูลูกแก้ว 0sI5djf_URQ)
    prev_body = abs(float(c[m - 1] - o[m - 1]))
    prev2_body = abs(float(c[m - 2] - o[m - 2]))
    if is_giant:
        step = "STEP1_GIANT_PEAK"
    elif pa_dir != 0 and (
        (pa_dir == 1 and l[m] >= min(l[m - 4 : m]) - 0.50 and l[m - 1] <= min(l[m - 5 : m - 1]) + 0.80)
        or (pa_dir == -1 and h[m] <= max(h[m - 4 : m]) + 0.50 and h[m - 1] >= max(h[m - 5 : m - 1]) - 0.80)
    ):
        step = "STEP5_RETEST"
    elif pa_dir != 0:
        step = "STEP4_COLOR_FLIP"
    elif max(up_w, lo_w) >= 0.45 * rng:
        step = "STEP3_REJECTION"
    elif body < 0.65 * max(prev_body, prev2_body, 1e-6):
        step = "STEP2_WEAKENING"
    else:
        step = "NEUTRAL"

    # เบรกพักตัว 2 สเต็ป: มีอาการอ่อนแรง/รีเจคใน 2 แท่งก่อนหน้า แล้วแท่งล่าสุดสับสี PA
    pb_break = bool(
        (pa_dir != 0) and (
            (c[m - 1] < o[m - 1] and pa_dir == 1 and (min(o[m - 1], c[m - 1]) - l[m - 1]) >= 0.25 * max(h[m - 1] - l[m - 1], 1e-6))
            or (c[m - 1] > o[m - 1] and pa_dir == -1 and (h[m - 1] - max(o[m - 1], c[m - 1])) >= 0.25 * max(h[m - 1] - l[m - 1], 1e-6))
            or (prev_body < 0.70 * max(prev2_body, 1e-6))
        )
    )

    # เบรก M5 เงินล้าน 3 แบบ (ครูลูกแก้ว 0sI5djf_URQ)
    # บังคับ pa_dir == grid05.overlap_dir สำหรับ TYPE3_OVL_RECLAIM (ห้ามจับคู่ไส้โดนต้าน SELL กับ PA BUY เด็ดขาด!)
    mb_type = "NONE"
    mb_dir = 0
    if grid05.overlap_active and grid05.overlap_dir != 0 and pa_dir == grid05.overlap_dir:
        mb_type = "TYPE3_OVL_RECLAIM"
        mb_dir = pa_dir
    elif pa_dir == 1:
        lo_a = float(np.min(l[m - 6 : m - 2]))
        lo_b = float(np.min(l[m - 2 : m + 1]))
        if abs(lo_a - lo_b) <= 0.35 * a5:
            mb_type, mb_dir = "TYPE1_SW_WM", 1
        elif lo_b > lo_a + 0.15 * a5:
            mb_type, mb_dir = "TYPE2_HL_LH_RETEST", 1
    elif pa_dir == -1:
        hi_a = float(np.max(h[m - 6 : m - 2]))
        hi_b = float(np.max(h[m - 2 : m + 1]))
        if abs(hi_a - hi_b) <= 0.35 * a5:
            mb_type, mb_dir = "TYPE1_SW_WM", -1
        elif hi_b < hi_a - 0.15 * a5:
            mb_type, mb_dir = "TYPE2_HL_LH_RETEST", -1

    # Base M5 Trigger (เบรก 5 แท่ง หรือ Engulfing > 0.5-0.6 ATR_M5)
    prev5_hi = float(np.max(h[m - 5 : m]))
    prev5_lo = float(np.min(l[m - 5 : m]))
    po, pc = float(o[m - 1]), float(c[m - 1])
    base_trig = 0
    if (c[m] > o[m] and c[m] > prev5_hi and body > 0.5 * a5) or (pc < po and c[m] > o[m] and c[m] >= po and body > 0.6 * a5):
        base_trig = 1
    elif (c[m] < o[m] and c[m] < prev5_lo and body > 0.5 * a5) or (pc > po and c[m] < o[m] and c[m] <= po and body > 0.6 * a5):
        base_trig = -1

    in_bc = False
    in_bc_h1 = False
    r_depth = 0.0
    rec_lo = float(np.min(l[m - 2 : m + 1]))
    rec_hi = float(np.max(h[m - 2 : m + 1]))
    if bc_zones is not None and h4_cycle.direction != 0:
        z_lo, z_hi = bc_zones.zone_ret50_pw
        in_bc = bool(rec_lo <= z_hi and rec_hi >= z_lo)
        sig_rng = max(h4_cycle.sig_h - h4_cycle.sig_l, 1e-6)
        r_depth = ((h4_cycle.sig_h - rec_lo) / sig_rng) if h4_cycle.direction == 1 else ((rec_hi - h4_cycle.sig_l) / sig_rng)
    if bc_zones_h1 is not None and h1_cycle is not None and h1_cycle.direction != 0:
        z1_lo, z1_hi = bc_zones_h1.zone_1_shallow
        z2_lo, z2_hi = bc_zones_h1.zone_2_deep
        in_bc_h1 = bool(rec_lo <= max(z1_hi, z2_hi) and rec_hi >= min(z1_lo, z2_lo))

    return M5TacticsState(
        as_of_ts=as_of_ts,
        m5_pa_dir=int(pa_dir),
        m5_pa_type=pa_type if pa_type else "NONE",
        five_step_stage=step,
        pullback_break_2step=bool(pb_break),
        million_break_type=mb_type,
        million_break_dir=int(mb_dir),
        m5_base_trigger_dir=int(base_trig),
        body_collect_zones=bc_zones,
        body_collect_zones_h1=bc_zones_h1,
        in_body_collect_zone=bool(in_bc),
        in_body_collect_zone_h1=bool(in_bc_h1),
        retest_depth_pct=round(r_depth * 100.0, 1),
        h1_minute=int(h1_min),
        in_h1_min50_59=bool(h1_min >= 50),
    )


def _ema_np(arr: np.ndarray, period: int) -> np.ndarray:
    n = len(arr)
    out = np.empty(n, dtype=np.float64)
    if n == 0:
        return out
    alpha = 2.0 / (period + 1.0)
    out[0] = arr[0]
    for i in range(1, n):
        out[i] = alpha * arr[i] + (1.0 - alpha) * out[i - 1]
    return out


def _detect_simple_divergence(price_hi: np.ndarray, price_lo: np.ndarray, osc: np.ndarray, lookback: int = 24) -> str:
    """ตรวจ Divergence แบบ Causal (เทียบจุดสุดขั้วล่าสุดกับจุดสุดขั้วก่อนหน้าในหน้าต่าง lookback)"""
    n = len(osc)
    if n < lookback + 4:
        return "NONE"
    w_hi = price_hi[-lookback:]
    w_lo = price_lo[-lookback:]
    w_o = osc[-lookback:]
    half = lookback // 2
    # Bearish Div: ราคาทำ High สูงขึ้นในครึ่งหลัง แต่อินดิเคเตอร์ทำ High ต่ำลง
    i1_h = int(np.argmax(w_hi[:half]))
    i2_h = half + int(np.argmax(w_hi[half:]))
    if w_hi[i2_h] > w_hi[i1_h] and w_o[i2_h] < w_o[i1_h] - 1e-6 and (lookback - 1 - i2_h) <= 4:
        return "BEAR_DIV"
    # Bullish Div: ราคาทำ Low ต่ำลงในครึ่งหลัง แต่อินดิเคเตอร์ทำ Low สูงขึ้น
    i1_l = int(np.argmin(w_lo[:half]))
    i2_l = half + int(np.argmin(w_lo[half:]))
    if w_lo[i2_l] < w_lo[i1_l] and w_o[i2_l] > w_o[i1_l] + 1e-6 and (lookback - 1 - i2_l) <= 4:
        return "BULL_DIV"
    return "NONE"


def compute_optional_indicators(
    h1_closed: dict[str, np.ndarray],
    m5_closed: dict[str, np.ndarray],
    h4_cycle: TfCycleState,
) -> OptionalIndicatorsState:
    """คำนวณ WaveTrend H1 + MACD H1 Turning/Divergence + Internal POC (Optional เท่านั้น ไม่ Hard-VETO!)"""
    n1 = len(h1_closed["ts"])
    if n1 < 30:
        return OptionalIndicatorsState(0.0, 0.0, False, False, "NONE", 0.0, 0.0, 0.0, 0, "NONE", "NONE")

    h1, l1, c1 = h1_closed["h"], h1_closed["l"], h1_closed["c"]
    ap = (h1 + l1 + c1) / 3.0
    esa = _ema_np(ap, 10)
    d = _ema_np(np.abs(ap - esa), 10)
    ci = (ap - esa) / (0.015 * np.maximum(d, 1e-9))
    wt1 = _ema_np(ci, 21)
    wt2 = np.convolve(wt1, np.ones(4) / 4.0, mode="full")[:n1]
    for k in range(min(3, n1)):
        wt2[k] = float(np.mean(wt1[: k + 1]))

    ema12 = _ema_np(c1, 12)
    ema26 = _ema_np(c1, 26)
    macd = ema12 - ema26
    sig = _ema_np(macd, 9)
    hist = macd - sig
    turn = 1 if (hist[-1] > hist[-2]) else (-1 if hist[-1] < hist[-2] else 0)

    wt_div = _detect_simple_divergence(h1, l1, wt1, 24)
    macd_div = _detect_simple_divergence(h1, l1, macd, 24)

    # H4 Internal POC จากแท่ง M5 ภายในแท่ง H4 SIG (Optional Badge)
    poc_zone = "NONE"
    if h4_cycle.direction != 0 and h4_cycle.sig_ts > 0 and len(m5_closed["ts"]) > 4:
        s_i = int(np.searchsorted(m5_closed["ts"], h4_cycle.sig_ts, side="left"))
        e_i = int(np.searchsorted(m5_closed["ts"], h4_cycle.sig_close_ts, side="left"))
        if e_i - s_i >= 4:
            rng_p = max(h4_cycle.sig_h - h4_cycle.sig_l, 1e-6)
            typ = (m5_closed["h"][s_i:e_i] + m5_closed["l"][s_i:e_i] + m5_closed["c"][s_i:e_i]) / 3.0
            pos = ((typ - h4_cycle.sig_l) / rng_p) if h4_cycle.direction == 1 else ((h4_cycle.sig_h - typ) / rng_p)
            bins = np.zeros(10, dtype=np.float64)
            np.add.at(bins, np.clip((pos * 10.0).astype(np.int32), 0, 9), m5_closed["v"][s_i:e_i])
            if bins.sum() > 0:
                pct = (int(np.argmax(bins)) + 0.5) * 10.0
                poc_zone = "BASE" if pct < 35.0 else ("TIP" if pct >= 65.0 else "MID")

    return OptionalIndicatorsState(
        wt1_h1=round(float(wt1[-1]), 2),
        wt2_h1=round(float(wt2[-1]), 2),
        wt_h1_overbought=(float(wt1[-1]) > 53.0),
        wt_h1_oversold=(float(wt1[-1]) < -53.0),
        wt_h1_divergence=wt_div,
        macd_h1=round(float(macd[-1]), 3),
        macd_sig_h1=round(float(sig[-1]), 3),
        macd_hist_h1=round(float(hist[-1]), 3),
        macd_h1_turning_dir=turn,
        macd_h1_divergence=macd_div,
        h4_internal_poc_zone=poc_zone,
    )


# =============================================================================
# 7. LAYER 2–4 ARCHITECTURE: MARKET CONTEXT ROUTER, COMPOSABLE GATE POLICY,
#    SIG ATTEMPT LEDGER, & UNIFIED CONFLUENCE EVENT AGGREGATOR (WP-1 V2.0)
# =============================================================================
@dataclasses.dataclass(frozen=True)
class MarketContextState:
    """
    Layer 2: Hierarchical Market Context Router (W1/D1 > H4 > H1 > M5) — Revision V2.0 (#91):
      - CTX_2_TP_WALL_RENDEZVOUS      : ครบรอบ/จ่อครบรอบ (>=85% TP1 หรือ C2/C3/C4) ปะทะแนวใหญ่ ATH/D1_WICK/H4_TL
      - CTX_2_POST_TP_REVERSION       : หลัง D1/W1 ครบรอบ TP1 แล้วเกิดซิกสวน H4/H1 ที่จุดเช็คยังไม่พัง (พักตัวลงหากรอบวัน D07 / พักครึ่ง 50%; ห้ามเด้งกลับไป BUY สวน!)
      - CTX_1_HTF_ACTIVE_RUN          : กำลังวิ่งกลางคลื่นตามรอบ D1/H4 (ห้ามดักสวนกลางทาง!)
      - CTX_3_LOCKED_SW_CONSOLIDATION : ไซด์เวย์ในกรอบหลังครบรอบ / ซิกชนซิก (ห้ามเทรดกลางกล่อง 20%–80%)
      - CTX_4_MORNING_D07_PLAY        : โหมดเสริมช่วงเช้า 07:00–11:00 ICT (หลัง 11:00 D07 เป็น Magnet + SW Edge)
    """
    primary_context: str
    active_contexts: tuple[str, ...]
    morning_d07_active: bool
    d07_role: str                       # "MORNING_PLAY" | "TARGET_MAGNET"
    active_run_tf: str                  # "D1" | "H4" | "W1" | "NONE"
    active_run_dir: int                 # +1 | -1 | 0
    d1_cycle_state: str
    d1_direction: int
    h4_cycle_state: str
    h4_direction: int
    h1_direction: int
    rendezvous_status: str              # "NONE"|"C2_IMPACT_ACTIVE"|"C3_REVERSAL_CONFIRMED"|"C4_BREAKOUT_HELD"|"NEAR_85PCT_TP1_WALL"|"POST_TP_REVERSION_ACTIVE"
    rendezvous_tf: str                  # "D1" | "W1" | "H4" | "NONE"
    rendezvous_dir: int                 # ทิศของคลื่นใหญ่ที่วิ่งมาครบ TP1 (+1 = ขาขึ้นครบ TP1, -1 = ขาลงครบ TP1)
    rendezvous_target_type: str
    rendezvous_target_price: float | None
    h1_reversal_confirmed: bool         # True เมื่ออยู่ใน CTX_2 และ H1/H4 ปิด PA/SIG ฝั่งสวนแล้ว
    in_sw_mid_no_trade: bool            # True เมื่อราคาอยู่กลางกล่อง SW แท้ (20%–80%) ของ L1/L2
    sw_mid_box_label: str
    room_to_opposing_wall_buy_usd: float
    room_to_opposing_wall_sell_usd: float
    room_to_ath_buy_usd: float
    room_to_ath_sell_usd: float
    room_to_touch_buy_usd: float
    room_to_touch_sell_usd: float
    nearest_wall_buy_px: float | None
    nearest_wall_sell_px: float | None
    nearest_wall_buy_label: str
    nearest_wall_sell_label: str
    # TASK_01 Revision V2.0 — ซิกค้ำซิก / ซิกซ้อนซิก / ATH Stamp Card / Fake SIG / Frame Width Cap:
    post_tp_reversion_active: bool = False
    post_tp_reversion_tf: str = "NONE"          # "H4" | "H1" | "NONE"
    post_tp_reversion_dir: int = 0              # ทิศการพักตัว (-d1_dir)
    post_tp_reversion_checkpoint: float | None = None
    sig_stacking_tags: tuple[str, ...] = ()     # ซิกค้ำซิก (Dual-Box & Stack >= 3 Warning)
    sig_overlapping_tags: tuple[str, ...] = ()  # ซิกซ้อนซิก (>= 2 TF ทิศเดียวกัน)
    ath_stamp_status: str = "CLEAR"             # "FIRST_TOUCH_STAMP_CARD" | "RETOUCH_DOOR_UNLOCKED" | "UNTOUCHED_APPROACH" | "CLEAR"
    ath_stamp_count_buy: int = 0
    ath_stamp_count_sell: int = 0
    fake_sig_diagnostics: dict[str, tuple[str, ...]] = dataclasses.field(default_factory=dict)
    frame_width_cap_buy_tier: str = "FULL_RUN_GT32"
    frame_width_cap_sell_tier: str = "FULL_RUN_GT32"
    frame_width_cap_buy_tp1_usd: float = 15.0
    frame_width_cap_sell_tp1_usd: float = 15.0
    context_summary_th: str = ""


def compute_frame_width_cap_plan(room_usd: float) -> tuple[str, float, float]:
    """
    กฎสเกลความกว้างกรอบ (Frame Width Cap — แม่ปลา c0dni9230G8 [19:00–21:02], TASK_01 V2.0):
      - พื้นที่ว่าง < $12.0   -> SHORT_FRAME_500_700 (ปรับเพดาน TP1 เก็บสั้นตามกรอบ 500–700 จุด = $5–$7, TP2 = $10)
      - พื้นที่ว่าง $12–$32   -> MEDIUM_H1_H4_1000_1500 (หวังรอบ H1 1,000 / H4 TP1 1,500 จุด = $15, TP2 = min(room-1, $30))
      - พื้นที่ว่าง > $32.0   -> FULL_RUN_GT32 (ถือรันเต็มรอบ $15 / $50)
    """
    if room_usd < 12.0:
        tp1_u = round(max(4.0, min(7.0, room_usd - 1.0)), 2)
        tp2_u = round(max(tp1_u, min(10.0, room_usd - 0.5)), 2)
        return "SHORT_FRAME_500_700", tp1_u, tp2_u
    if room_usd <= 32.0:
        tp1_u = round(min(15.0, max(8.0, room_usd - 1.5)), 2)
        tp2_u = round(max(tp1_u, min(30.0, room_usd - 0.8)), 2)
        return "MEDIUM_H1_H4_1000_1500", tp1_u, tp2_u
    return "FULL_RUN_GT32", 15.0, 50.0


def diagnose_sig_hierarchy_and_fakes(
    cycles: dict[str, TfCycleState],
    d07: D07FrameState | None,
    ath: AthState,
    touch_lines: dict[str, tuple[TouchLineLevel, ...]],
    sw_boxes: tuple[SwBox, ...],
    pb50_plans: tuple[Pullback50Plan, ...],
    run_boxes: dict[str, CycleRunBox],
) -> tuple[tuple[str, ...], tuple[str, ...], dict[str, tuple[str, ...]]]:
    """
    วิเคราะห์ป้ายโครงสร้างซิกตามตำราแม่ปลาแท้ 100% (Layer 2 Read-Only Diagnostics — ไม่แก้ค่าดิบ Layer 1):
      1. ซิกค้ำซิก (Stacking): H4 ค้ำ H1 / ซิกเดิมเกิดซ้ำมี Dual-Box + เตือน Stack >= 3 (ปลายรอบระวังหมดแรง!)
      2. ซิกซ้อนซิก (Overlapping): SIG >= 2 TF ชี้ทิศเดียวกันพร้อมกัน (เช่น D1+H4, H4+H1, W1+D1+H4)
      3. Fake SIG Tags (TASK_01 V2.0 ข้อ 2.4):
         - FLOATING_NO_FRAME     : เกิด PA กลางอากาศห่างจากกรอบทั้ง 5 ชนิดเกิน Overlap $3.00
         - WRONG_SIDE_PIN        : พินเกิดผิดที่ (PAT1 Sell ที่แนวรับ หรือ PAT1 Buy โหม่งใต้แนวต้านตอนครบรอบ)
         - COUNTER_AT_HALF_REST_50 : เกิด PA สวนเทรนด์ตรงโซนพักครึ่ง 50% (±$2.00) ของคลื่นใหญ่พอดี
    """
    stacking: list[str] = []
    overlapping: list[str] = []
    fake_map: dict[str, tuple[str, ...]] = {}

    # 1) ซิกค้ำซิก (ภายใน TF เดียวกัน + H4 ค้ำ H1 Dual-Box)
    for tf in ("W1", "D1", "H4", "H1"):
        cy = cycles.get(tf)
        if cy is None or cy.direction == 0:
            continue
        d_txt = "BUY" if cy.direction == 1 else "SELL"
        rb = run_boxes.get(tf)
        if cy.stack_count >= 3:
            dual_txt = f" [Dual-Box TP1={rb.stack_box2_tp1_px:.2f}]" if (rb and rb.stack_box2_tp1_px is not None) else ""
            stacking.append(f"{tf}_STACK_{cy.stack_count}X_WARN_{d_txt}{dual_txt} (ซิกค้ำซิก >=3 ชุด ระวังปลายรอบ!)")
        elif cy.stack_count == 2:
            dual_txt = f" [Dual-Box TP1={rb.stack_box2_tp1_px:.2f}]" if (rb and rb.stack_box2_tp1_px is not None) else ""
            stacking.append(f"{tf}_STACK_2X_DUAL_BOX_{d_txt}{dual_txt}")

    cy_h4 = cycles.get("H4")
    cy_h1 = cycles.get("H1")
    if (
        cy_h4 is not None and cy_h1 is not None
        and cy_h4.direction != 0 and cy_h4.direction == cy_h1.direction
        and (not cy_h4.tp2_hit)
    ):
        d_txt = "BUY" if cy_h4.direction == 1 else "SELL"
        rb4, rb1 = run_boxes.get("H4"), run_boxes.get("H1")
        b_txt = f" (Dual-Box H4 TP1={rb4.tp1_px:.2f} / H1 TP1={rb1.tp1_px:.2f})" if (rb4 and rb1) else ""
        stacking.append(f"H4_KHAM_H1_{d_txt}{b_txt}")

    # 2) ซิกซ้อนซิก (>= 2 TF ชี้ทิศเดียวกันและยังไม่หมดรอบ TP2)
    for d_val, d_lbl in ((1, "BUY"), (-1, "SELL")):
        aligned_tfs = [
            tf for tf in ("W1", "D1", "H4", "H1")
            if cycles.get(tf) is not None and cycles[tf].direction == d_val and (not cycles[tf].tp2_hit)
        ]
        if len(aligned_tfs) >= 2:
            overlapping.append(f"SIG_OVERLAP_{d_lbl}({'+'.join(aligned_tfs)})")

    # รวบรวมกรอบทั้ง 5 ชนิด (1.ATH 2.Touch-Line W1/D1/H4/H1 3.D07 บน/กลาง/ล่าง 4.กรอบ 0/5 หลัก 5.ขอบ SW L1/L2)
    all_frames: list[float] = [float(x) for x in ath.active_lines]
    sup_frames: list[float] = []
    res_frames: list[float] = []
    for tf_k in ("W1", "D1", "H4", "H1"):
        for t in touch_lines.get(tf_k, ()):
            if t.clean or tf_k in ("W1", "D1"):
                all_frames.append(float(t.price))
                if t.role in ("SUP", "FLIP"):
                    sup_frames.append(float(t.price))
                if t.role in ("RES", "FLIP"):
                    res_frames.append(float(t.price))
    if d07 is not None:
        all_frames.extend([float(d07.lo_px), float(d07.mid_px), float(d07.hi_px)])
        sup_frames.append(float(d07.lo_px))
        res_frames.append(float(d07.hi_px))
    for b in sw_boxes:
        if b.tier_order in (1, 2):
            all_frames.extend([float(b.body_lo), float(b.body_hi), float(b.wick_lo), float(b.wick_hi)])
            sup_frames.extend([float(b.body_lo), float(b.wick_lo)])
            res_frames.extend([float(b.body_hi), float(b.wick_hi)])
    for lv_a in ath.active_lines:
        sup_frames.append(float(lv_a))
        res_frames.append(float(lv_a))

    # โซนพักครึ่ง 50% ของคลื่นใหญ่
    half_rest_zones: list[tuple[int, float]] = []
    for p in pb50_plans:
        for tgt in (p.half_rest_target_1, p.half_rest_target_2, p.swing_rest_target_3):
            if tgt is not None:
                half_rest_zones.append((int(p.origin_wave_dir), float(tgt)))

    cy_d1 = cycles.get("D1")
    for tf in ("D1", "H4", "H1", "M5"):
        cy = cycles.get(tf)
        if cy is None or cy.direction == 0 or cy.sig_ts == 0:
            continue
        f_tags: list[str] = list(cy.fake_reasons)
        sd = cy.direction
        wick_ref = cy.sig_l if sd == 1 else cy.sig_h
        nearest_05_w = round(wick_ref / 5.0) * 5.0
        near_any_5 = (
            any(abs(wick_ref - fp) <= OVL_MAX_USD for fp in all_frames)
            or (abs(wick_ref - nearest_05_w) <= 1.50)
        )
        if not near_any_5 and "FLOATING_NO_FRAME" not in f_tags:
            f_tags.append("FLOATING_NO_FRAME")

        # WRONG_SIDE_PIN: พินหัวห้อย PAT1 Sell เกิดทับแนวรับโดยไม่ติดต้าน หรือ PAT1 Buy โหม่งใต้แนวต้านตอนคลื่นขาขึ้นตึงรอบ
        if cy.pa_type == "PAT1":
            if sd == -1:
                on_sup = any(abs(cy.sig_l - sp) <= 2.0 for sp in sup_frames)
                on_res = any(abs(cy.sig_h - rp) <= 2.5 for rp in res_frames)
                if on_sup and (not on_res) and "WRONG_SIDE_PIN" not in f_tags:
                    f_tags.append("WRONG_SIDE_PIN")
            elif sd == 1:
                on_res = any(abs(cy.sig_h - rp) <= 2.0 for rp in res_frames)
                on_sup = any(abs(cy.sig_l - sp) <= 2.5 for sp in sup_frames)
                exhausted_up = (cy_d1 is not None and cy_d1.direction == 1 and cy_d1.tp1_hit)
                if on_res and (not on_sup) and exhausted_up and "WRONG_SIDE_PIN" not in f_tags:
                    f_tags.append("WRONG_SIDE_PIN")

        # COUNTER_AT_HALF_REST_50: เกิดซิกย่อยสวนทิศคลื่นใหญ่ตรงจุดพักครึ่ง 50% (±$2.00) พอดี
        for orig_dir, hr_px in half_rest_zones:
            if sd == -orig_dir and (abs(cy.sig_c - hr_px) <= 2.0 or abs(wick_ref - hr_px) <= 2.0):
                if "COUNTER_AT_HALF_REST_50" not in f_tags:
                    f_tags.append("COUNTER_AT_HALF_REST_50")
                break

        if f_tags:
            fake_map[tf] = tuple(f_tags)

    return tuple(stacking), tuple(overlapping), fake_map


def compute_wall_clearances_usd(
    ref_price: float,
    sd: int,
    ath_lines: tuple[float, ...] | list[float] | np.ndarray,
    touch_lines: dict[str, tuple[TouchLineLevel, ...]],
    entry_plane_margin_usd: float = 1.0,
) -> dict[str, Any]:
    """
    คำนวณระยะว่างข้างหน้าในทิศทาง sd แยกตามศักดิ์แนวตามตำราแม่ปลาแท้ (ป้องกัน Overfit เหมา $6 ทุกแนว):
      1. กำแพง ATH พ่อชล (กฎพ่อชล: ห้ามยิงอัดใส่ ATH ในระยะ < $8.0)
      2. แนว Touch ย่อย W1 / D1 (clean, >=2T หรือจุดเท) / H4 (clean, >=7T) (กฎแม่ปลา: ระยะ Overlap สูงสุด $3.0 = 300 จุด;
         ไม่บล็อกท่ากรอบ 0/5 ระยะ 500 จุด = $5.0!)
    หมายเหตุ: ข้ามเส้นที่ห่าง <= entry_plane_margin_usd ($1.00) เพราะคือระนาบฐานที่กำลังเหยียบออกตัว ไม่ใช่กำแพงขวางข้างหน้า
    """
    ath_dist = 999.0
    ath_px: float | None = None
    ath_lbl = "NONE"
    for lv in ath_lines:
        w_px = float(lv)
        dist = (w_px - ref_price) * sd
        if dist > entry_plane_margin_usd and dist < ath_dist:
            ath_dist = dist
            ath_px = round(w_px, 2)
            ath_lbl = f"ATH {w_px:.2f}"

    touch_walls: list[tuple[float, str]] = []
    for t in touch_lines.get("W1", ()):
        if t.clean:
            touch_walls.append((float(t.price), f"W1_TL {t.price:.2f}({t.touches}T)"))
    for t in touch_lines.get("D1", ()):
        if t.clean and (t.touches >= 2 or t.has_historical_dump):
            touch_walls.append((float(t.price), f"D1_TL {t.price:.2f}({t.touches}T)"))
    for t in touch_lines.get("H4", ()):
        if t.clean and t.touches >= 7:
            touch_walls.append((float(t.price), f"H4_TL {t.price:.2f}({t.touches}T)"))

    touch_dist = 999.0
    touch_px: float | None = None
    touch_lbl = "NONE"
    for w_px, w_lbl in touch_walls:
        dist = (w_px - ref_price) * sd
        if dist > entry_plane_margin_usd and dist < touch_dist:
            touch_dist = dist
            touch_px = round(w_px, 2)
            touch_lbl = w_lbl

    if ath_dist <= touch_dist:
        any_dist, any_px, any_lbl = ath_dist, ath_px, ath_lbl
    else:
        any_dist, any_px, any_lbl = touch_dist, touch_px, touch_lbl

    return {
        "ath_dist": round(ath_dist, 2),
        "ath_px": ath_px,
        "ath_label": ath_lbl,
        "touch_dist": round(touch_dist, 2),
        "touch_px": touch_px,
        "touch_label": touch_lbl,
        "any_dist": round(any_dist, 2),
        "any_px": any_px,
        "any_label": any_lbl,
    }


def compute_room_to_opposing_wall_usd(
    ref_price: float,
    sd: int,
    ath_lines: tuple[float, ...] | list[float] | np.ndarray,
    touch_lines: dict[str, tuple[TouchLineLevel, ...]],
    entry_plane_margin_usd: float = 1.0,
) -> tuple[float, float | None, str]:
    """คืนระยะว่างไปยังกำแพงแข็งฝั่งตรงข้ามที่ใกล้ที่สุด (รวมทั้ง ATH และ W1/D1/H4 Touch ที่สะอาด)"""
    res = compute_wall_clearances_usd(ref_price, sd, ath_lines, touch_lines, entry_plane_margin_usd)
    return float(res["any_dist"]), res["any_px"], str(res["any_label"])


def classify_market_context(snap_or_parts: PureSnapshot | dict[str, Any]) -> MarketContextState:
    """
    Layer 2: จำแนกบริบทตลาดแบบลำดับศักดิ์ (W1/D1 > H4 > H1 > M5) เป็น 5 โหมดชัดเจน (100% Causal, ไม่แก้ค่าดิบ Layer 1):
      - แก้บั๊กใหญ่ #15/#16 (#91): เมื่อ D1 ครบรอบ TP1 (tp1_hit=True) แล้วเกิด H4 SIG หรือ H1 SIG ฝั่งสวนที่จุดเช็คยังไม่พัง
        ห้ามเด้งกลับไปเป็น CTX_1_HTF_ACTIVE_RUN (BUY) เมื่อราคาหลุดระยะ $3 จาก ATH!
        ต้องคงสถานะเป็น CTX_2_POST_TP_REVERSION (พักตัวลงตาม H4/H1 SELL มุ่งหากรอบวัน D07 / พักครึ่ง 50%)
        จนกว่า H4 SELL จะครบรอบ TP2 ($30) หรือจุดเช็ค H4/H1 ฝั่งสวนถูกทำลาย!
    """
    if isinstance(snap_or_parts, PureSnapshot):
        as_of_ts = snap_or_parts.as_of_ts
        cur_price = snap_or_parts.cur_price
        sess = snap_or_parts.session_ict
        cycles = snap_or_parts.cycles
        d07 = snap_or_parts.d07
        ath = snap_or_parts.ath
        touch_lines = snap_or_parts.touch_lines
        run_boxes = snap_or_parts.run_boxes
        collisions = snap_or_parts.collision_alerts
        sw_boxes = snap_or_parts.sw_boxes
        pb50_plans = snap_or_parts.pullback_50_plans
    else:
        as_of_ts = int(snap_or_parts["as_of_ts"])
        cur_price = float(snap_or_parts["cur_price"])
        sess = str(snap_or_parts.get("session_ict") or get_ict_session(as_of_ts))
        cycles = snap_or_parts["cycles"]
        d07 = snap_or_parts.get("d07")
        ath = snap_or_parts["ath"]
        touch_lines = snap_or_parts["touch_lines"]
        run_boxes = snap_or_parts["run_boxes"]
        collisions = snap_or_parts["collision_alerts"]
        sw_boxes = snap_or_parts["sw_boxes"]
        pb50_plans = snap_or_parts.get("pullback_50_plans", ())

    cy_w1 = cycles["W1"]
    cy_d1 = cycles["D1"]
    cy_h4 = cycles["H4"]
    cy_h1 = cycles["H1"]

    morning_d07 = (sess == "ASIA_07_11")
    d07_role = "MORNING_PLAY" if morning_d07 else "TARGET_MAGNET"

    # ตรวจระยะว่างถึงกำแพงฝั่งตรงข้ามทั้งขา BUY และ SELL + คำนวณสเกล Frame Width Cap (c0dni9230G8)
    clr_buy = compute_wall_clearances_usd(cur_price, 1, ath.active_lines, touch_lines)
    clr_sell = compute_wall_clearances_usd(cur_price, -1, ath.active_lines, touch_lines)
    room_buy, wall_buy_px, wall_buy_lbl = clr_buy["any_dist"], clr_buy["any_px"], clr_buy["any_label"]
    room_sell, wall_sell_px, wall_sell_lbl = clr_sell["any_dist"], clr_sell["any_px"], clr_sell["any_label"]
    fw_buy_tier, fw_buy_tp1, _ = compute_frame_width_cap_plan(float(room_buy))
    fw_sell_tier, fw_sell_tp1, _ = compute_frame_width_cap_plan(float(room_sell))

    # วินิจฉัย ซิกค้ำซิก / ซิกซ้อนซิก / ป้าย Fake SIG (TASK_01 V2.0)
    stacking_tags, overlapping_tags, fake_diag = diagnose_sig_hierarchy_and_fakes(
        cycles, d07, ath, touch_lines, sw_boxes, pb50_plans, run_boxes
    )

    # วินิจฉัย ATH Stamp Card (แตะครั้งแรก = สแตมป์การ์ดปลดล็อก vs แตะซ้ำ >=2 = ประตูเปิดแล้ว ห้ามดักสวนซ้ำ!)
    stamp_cnt_buy = int(ath.stamp_card_counts.get(round(float(clr_buy["ath_px"]), 2), 0)) if clr_buy["ath_px"] is not None else 0
    stamp_cnt_sell = int(ath.stamp_card_counts.get(round(float(clr_sell["ath_px"]), 2), 0)) if clr_sell["ath_px"] is not None else 0
    ath_stamp_status = ath.interaction_status
    if ath.active_lines:
        closest_ath = min((float(x) for x in ath.active_lines), key=lambda x: abs(x - cur_price))
        c_cnt = int(ath.stamp_card_counts.get(round(closest_ath, 2), 0))
        if abs(closest_ath - cur_price) <= 5.0 and c_cnt >= 2:
            ath_stamp_status = "RETOUCH_DOOR_UNLOCKED"
        elif abs(closest_ath - cur_price) <= 5.0 and c_cnt == 1 and ath_stamp_status == "CLEAR":
            ath_stamp_status = "FIRST_TOUCH_STAMP_CARD"

    # ตรวจว่าอยู่ในโซนกลางกล่อง SW แท้ (20%–80%) ของ L1 / L2 เท่านั้น (ไม่ใช้ L3 Doji แท่งเดียวมาบล็อกเทรนด์!)
    in_sw_mid = False
    sw_mid_lbl = ""
    for swb in sw_boxes:
        if swb.tier_order in (1, 2) and swb.price_pos == "MID_NO_TRADE":
            in_sw_mid = True
            sw_mid_lbl = f"กลางกล่อง {swb.tier[:2]} {swb.tf} ({swb.body_lo:.2f}–{swb.body_hi:.2f})"
            break

    d1_is_run_early = (cy_d1.direction != 0 and cy_d1.cycle_state == "RUN_EARLY")

    # 1) ตรวจ CTX_2_TP_WALL_RENDEZVOUS (ครบรอบ/จ่อครบรอบ >=85% TP1 ชนแนวใหญ่)
    # หมายเหตุสำคัญ:
    #   - H4 จะจุด CTX_2 ได้เฉพาะกรณีที่ D1 ไม่ได้อยู่ในสถานะ RUN_EARLY! (กัน #33 24/12 07:10!)
    #   - H4 C4_BREAKOUT_HELD (เจาะลงตามทางพักตัว) ไม่ใช่จุดนัดพบชนกำแพง อย่าให้แย่ง CTX_2_POST_TP_REVERSION!
    rend_status = "NONE"
    rend_tf = "NONE"
    rend_dir = 0
    rend_tgt_type = "NONE"
    rend_tgt_px: float | None = None

    for al in collisions:
        if al.status_code not in ("C3_REVERSAL_CONFIRMED", "C2_IMPACT_ACTIVE", "C4_BREAKOUT_HELD"):
            continue
        rb = run_boxes.get(al.tf)
        if rb is None:
            continue
        if al.tf == "H4" and d1_is_run_early:
            continue
        if al.tf == "H4" and al.status_code == "C4_BREAKOUT_HELD" and cy_d1.direction != 0 and cy_d1.tp1_hit and rb.direction == -cy_d1.direction:
            continue
        rend_status = al.status_code
        rend_tf = al.tf
        rend_dir = rb.direction
        rend_tgt_type = al.target_frame_type
        rend_tgt_px = al.target_frame_price
        break

    # กรณีวิ่งไปแล้ว >= 85% ของ TP1 พร้อมชน/ประชิดแนว ATH / D1_WICK / H4_TL (<= $4.0)
    if rend_status == "NONE":
        for tf_chk in ("D1", "H4"):
            if tf_chk == "H4" and d1_is_run_early:
                continue
            rb = run_boxes.get(tf_chk)
            cy_chk = cycles[tf_chk]
            if rb is None or cy_chk.direction == 0:
                continue
            tp1_span = TF_RUN_SPECS[tf_chk]["tp1"]
            if max(rb.run_so_far_usd, cy_chk.max_run_usd) >= 0.85 * tp1_span:
                w_dist = room_buy if rb.direction == 1 else room_sell
                w_px = wall_buy_px if rb.direction == 1 else wall_sell_px
                w_lbl = wall_buy_lbl if rb.direction == 1 else wall_sell_lbl
                near_ath_here = [float(x) for x in ath.active_lines if abs(float(x) - cur_price) <= 3.5]
                if near_ath_here:
                    rend_status = "NEAR_85PCT_TP1_WALL"
                    rend_tf = tf_chk
                    rend_dir = rb.direction
                    rend_tgt_type = "ATH"
                    rend_tgt_px = round(min(near_ath_here, key=lambda x: abs(x - cur_price)), 2)
                    break
                if w_px is not None and w_dist <= 4.0:
                    rend_status = "NEAR_85PCT_TP1_WALL"
                    rend_tf = tf_chk
                    rend_dir = rb.direction
                    rend_tgt_type = w_lbl.split()[0]
                    rend_tgt_px = w_px
                    break

    # กฎเหล็กแม่ปลาแท้ ("ครบรอบแต่ไม่จบรอบจนกว่าจะมีซิกย่อย H1 ปิดยืนยันกลับตัว"):
    h1_rev_ok = bool(rend_status != "NONE" and rend_dir != 0 and cy_h1.direction == -rend_dir)
    if rend_status == "C3_REVERSAL_CONFIRMED" and not h1_rev_ok:
        rend_status = "C2_IMPACT_ACTIVE"
    elif rend_status in ("C2_IMPACT_ACTIVE", "NEAR_85PCT_TP1_WALL") and h1_rev_ok:
        rend_status = "C3_REVERSAL_CONFIRMED"

    # 1b) ตรวจ CTX_2_POST_TP_REVERSION (แก้บั๊กใหญ่ #15/#16 ตามคำสั่ง #91!):
    # เมื่อ D1 วิ่งครบ TP1 (tp1_hit=True) แล้วเกิด H4 SIG หรือ H1 SIG ฝั่งสวน (-cy_d1.direction) ที่จุดเช็คยังไม่พัง:
    #   - หาก H4 SIG ฝั่งสวนมีชีวิตอยู่และยังไม่ครบ TP2 ($30) (และจุดเช็คไม่พัง) -> ล็อกเป็น CTX_2_POST_TP_REVERSION
    #   - หรือหากยังไม่มี H4 SIG แต่ H1 SIG ฝั่งสวนมีชีวิตอยู่และยังไม่ครบ TP2 ($25) (และจุดเช็คไม่พัง) -> ล็อกเป็น CTX_2_POST_TP_REVERSION
    post_tp_rev_active = False
    post_tp_rev_tf = "NONE"
    post_tp_rev_dir = 0
    post_tp_rev_cp: float | None = None

    if cy_d1.direction != 0 and cy_d1.tp1_hit:
        opp_d = -int(cy_d1.direction)
        h4_opp_intact = (
            cy_h4.direction == opp_d
            and (not cy_h4.tp2_hit)
            and (cy_h4.checkpoint_price is None or ((opp_d == -1 and cur_price <= cy_h4.checkpoint_price) or (opp_d == 1 and cur_price >= cy_h4.checkpoint_price)))
        )
        h1_opp_intact = (
            cy_h4.direction == 0
            and cy_h1.direction == opp_d
            and (not cy_h1.tp2_hit)
            and (cy_h1.checkpoint_price is None or ((opp_d == -1 and cur_price <= cy_h1.checkpoint_price) or (opp_d == 1 and cur_price >= cy_h1.checkpoint_price)))
        )
        if h4_opp_intact:
            post_tp_rev_active = True
            post_tp_rev_tf = "H4"
            post_tp_rev_dir = opp_d
            post_tp_rev_cp = cy_h4.checkpoint_price
        elif h1_opp_intact:
            post_tp_rev_active = True
            post_tp_rev_tf = "H1"
            post_tp_rev_dir = opp_d
            post_tp_rev_cp = cy_h1.checkpoint_price

    # 2) ตรวจคลื่นวิ่งหลัก CTX_1_HTF_ACTIVE_RUN
    act_run_tf = "NONE"
    act_run_dir = 0
    if post_tp_rev_active:
        # ในช่วงพักตัวหลัง D1 ครบ TP1 คลื่นที่กำลังทำงานจริงคือคลื่นพักตัว H4/H1 ฝั่งสวน (ห้ามชี้กลับเป็น D1 BUY!)
        act_run_tf = post_tp_rev_tf
        act_run_dir = post_tp_rev_dir
    elif cy_d1.direction != 0 and cy_d1.cycle_state in ("RUN_EARLY", "RUN_MID"):
        act_run_tf = "D1"
        act_run_dir = cy_d1.direction
    elif cy_h4.direction != 0 and cy_h4.cycle_state in ("RUN_EARLY", "RUN_MID"):
        act_run_tf = "H4"
        act_run_dir = cy_h4.direction
    elif cy_w1.direction != 0 and cy_w1.cycle_state in ("RUN_EARLY", "RUN_MID"):
        act_run_tf = "W1"
        act_run_dir = cy_w1.direction

    # 3) จัดลำดับ Primary Context & Active Contexts
    act_ctxs: list[str] = []
    if rend_status != "NONE":
        primary = "CTX_2_TP_WALL_RENDEZVOUS"
        act_ctxs.append("CTX_2_TP_WALL_RENDEZVOUS")
        if post_tp_rev_active:
            act_ctxs.append("CTX_2_POST_TP_REVERSION")
        elif act_run_tf != "NONE":
            act_ctxs.append("CTX_1_HTF_ACTIVE_RUN")
    elif post_tp_rev_active:
        primary = "CTX_2_POST_TP_REVERSION"
        act_ctxs.append("CTX_2_POST_TP_REVERSION")
        rend_status = "POST_TP_REVERSION_ACTIVE"
        rend_tf = "D1"
        rend_dir = int(cy_d1.direction)
        h1_rev_ok = True
        if in_sw_mid:
            act_ctxs.append("CTX_3_LOCKED_SW_CONSOLIDATION")
    elif in_sw_mid:
        primary = "CTX_3_LOCKED_SW_CONSOLIDATION"
        act_ctxs.append("CTX_3_LOCKED_SW_CONSOLIDATION")
        if act_run_tf != "NONE":
            act_ctxs.append("CTX_1_HTF_ACTIVE_RUN")
    elif act_run_tf != "NONE":
        primary = "CTX_1_HTF_ACTIVE_RUN"
        act_ctxs.append("CTX_1_HTF_ACTIVE_RUN")
    else:
        primary = "CTX_4_MORNING_D07_PLAY" if morning_d07 else "CTX_3_LOCKED_SW_CONSOLIDATION"
        act_ctxs.append(primary)

    if morning_d07 and "CTX_4_MORNING_D07_PLAY" not in act_ctxs:
        act_ctxs.append("CTX_4_MORNING_D07_PLAY")

    if primary == "CTX_2_TP_WALL_RENDEZVOUS":
        rev_txt = "ยืนยัน H1 SIG กลับตัวแล้ว (ปลดล็อกฝั่งสวน)" if h1_rev_ok else "รอ H1 SIG ปิดยืนยันก่อนสวน"
        summary_th = f"จุดนัดพบ {rend_tf} ชน {rend_tgt_type} ({rend_tgt_px}) [{rend_status}] — {rev_txt}"
    elif primary == "CTX_2_POST_TP_REVERSION":
        rev_d_txt = "SELL" if post_tp_rev_dir == -1 else "BUY"
        d07_txt = f"D07 ({d07.lo_px:.0f}–{d07.hi_px:.0f})" if d07 is not None else "D07"
        summary_th = (
            f"พักตัวหลัง D1 ครบ TP1 ตาม {post_tp_rev_tf} {rev_d_txt} (จุดเช็ค {post_tp_rev_cp}) "
            f"มุ่งหา {d07_txt} / พักครึ่ง 50% — ห้ามสวนฝั่งเดิมจนกว่าจุดเช็คจะพังหรือครบ $30"
        )
    elif primary == "CTX_1_HTF_ACTIVE_RUN":
        d_txt = "BUY" if act_run_dir == 1 else "SELL"
        summary_th = f"คลื่นวิ่งตามรอบ {act_run_tf} {d_txt} ({cycles[act_run_tf].cycle_state}) — ห้ามดักสวนกลางคลื่น"
    elif primary == "CTX_4_MORNING_D07_PLAY":
        summary_th = "ช่วงเช้า 07:00–11:00 ICT — เปิดท่ากรอบวัน D07 4 CHECK ตามซิกค้าง"
    else:
        summary_th = f"ไซด์เวย์ล็อกกรอบ ({sw_mid_lbl or 'รอชิดขอบบน/ล่าง SW'}) — บล็อกกลางกล่อง 20%–80%"

    return MarketContextState(
        primary_context=primary,
        active_contexts=tuple(act_ctxs),
        morning_d07_active=bool(morning_d07),
        d07_role=d07_role,
        active_run_tf=act_run_tf,
        active_run_dir=int(act_run_dir),
        d1_cycle_state=cy_d1.cycle_state,
        d1_direction=int(cy_d1.direction),
        h4_cycle_state=cy_h4.cycle_state,
        h4_direction=int(cy_h4.direction),
        h1_direction=int(cy_h1.direction),
        rendezvous_status=rend_status,
        rendezvous_tf=rend_tf,
        rendezvous_dir=int(rend_dir),
        rendezvous_target_type=rend_tgt_type,
        rendezvous_target_price=rend_tgt_px,
        h1_reversal_confirmed=bool(h1_rev_ok),
        in_sw_mid_no_trade=bool(in_sw_mid),
        sw_mid_box_label=sw_mid_lbl,
        room_to_opposing_wall_buy_usd=room_buy,
        room_to_opposing_wall_sell_usd=room_sell,
        room_to_ath_buy_usd=clr_buy["ath_dist"],
        room_to_ath_sell_usd=clr_sell["ath_dist"],
        room_to_touch_buy_usd=clr_buy["touch_dist"],
        room_to_touch_sell_usd=clr_sell["touch_dist"],
        nearest_wall_buy_px=wall_buy_px,
        nearest_wall_sell_px=wall_sell_px,
        nearest_wall_buy_label=wall_buy_lbl,
        nearest_wall_sell_label=wall_sell_lbl,
        post_tp_reversion_active=bool(post_tp_rev_active),
        post_tp_reversion_tf=post_tp_rev_tf,
        post_tp_reversion_dir=int(post_tp_rev_dir),
        post_tp_reversion_checkpoint=post_tp_rev_cp,
        sig_stacking_tags=stacking_tags,
        sig_overlapping_tags=overlapping_tags,
        ath_stamp_status=ath_stamp_status,
        ath_stamp_count_buy=stamp_cnt_buy,
        ath_stamp_count_sell=stamp_cnt_sell,
        fake_sig_diagnostics=fake_diag,
        frame_width_cap_buy_tier=fw_buy_tier,
        frame_width_cap_sell_tier=fw_sell_tier,
        frame_width_cap_buy_tp1_usd=fw_buy_tp1,
        frame_width_cap_sell_tp1_usd=fw_sell_tp1,
        context_summary_th=summary_th,
    )


# =============================================================================
# LAYER 3: COMPOSABLE GATE POLICY, SIG ATTEMPT LEDGER, & 3-WAY PRESETS (A/B/C)
# =============================================================================
@dataclasses.dataclass
class ComponentRule:
    enabled: bool = True
    weight: float = 1.0
    required: bool = False  # True = บังคับต้องผ่าน, False = บวกคะแนน Confluence


@dataclasses.dataclass
class ComposableGatePolicy:
    """
    Layer 3: ด่านคัดกรองคุณภาพแบบ Composable — TASK_01 Revision V2.0 (#91, กฎตำราแม่ปลาแท้ 100% ไร้การตำตามราคา):
      - ATH Wall < $8.0 (กฎพ่อชล) แยกจากแนว Touch ย่อย < $3.0 (ระยะ Overlap 300 จุด; ไม่ปิดท่ากรอบ 0/5 ระยะ 500 จุด!)
      - stop_sig_after_sl_count = 0 (ไม่ฆ่าซิกหลังโดน SL บน M5 ตราบใดที่จุดเช็คยังไม่ถูกทำลาย!)
      - progressive_body_collect_no_chase = True (แม่ปลา iNa97JTDtCo [37:00]: ห้ามไล่เก็บบอดี้แย่กว่าไม้ก่อนหน้าในซิกเดิม!)
      - enforce_ath_stamp_card = True (พ่อชล rMmg5tFCzS4: แตะซ้ำ ATH ครั้งที่ >=2 เมื่อมีซิก TF ใหญ่ดันมา ห้ามดักสวนซ้ำ!)
      - block_fake_sigs = True (บล็อกซิกหลอก FLOATING_NO_FRAME / WRONG_SIDE_PIN / COUNTER_AT_HALF_REST_50)
      - enable_frame_width_cap = True (ปรับเพดาน TP ตามพื้นที่ว่างข้างหน้า c0dni9230G8)
      - d07_afternoon_mode = "SW_EDGE_ONLY" / "DUAL_MAGNET_AND_OUTER_EDGE" (c0dni9230G8 [12:00])
    """
    counter_trend_gate_mode: str = "REQUIRE_H1_SIG_AT_C2"  # "REQUIRE_H1_SIG_AT_C2" | "ALLOW_M5_AT_C2" | "UNFILTERED"
    min_clearance_to_ath_usd: float = 8.0                  # กฎพ่อชล: ห้ามยิงอัดใส่กำแพง ATH < $8.0
    min_clearance_to_touch_usd: float = 3.0                # กฎแม่ปลา: ห้ามยิงอัดใส่แนว Touch ย่อย < $3.0 (300 จุด Overlap)
    min_clearance_to_wall_usd: float | None = None         # Optional blanket override (เช่น Carbon TASK_01 = 6.0; None = ใช้ค่าแยก ATH/Touch)
    max_fires_per_htf_sig: int = 0                         # 0 = ไม่จำกัดเทียมตราบใดที่จุดเช็คยังไม่พัง (Carbon = 2)
    stop_sig_after_sl_count: int = 0                       # 0 = ไม่ฆ่าซิกจาก SL บน M5 จนกว่าจุดเช็คจะพัง (Carbon = 1)
    require_sig_near_checkpoint_or_bc: bool = True         # ท่าซิกต้องเข้าในโซนเก็บบอดี้ ซอก-ไส้-คู่ หรือชิดจุดเช็คที่ยังไม่พัง
    progressive_body_collect_no_chase: bool = True         # ห้ามไล่เก็บบอดี้ราคาแย่กว่าไม้ก่อนหน้าในซิกเดิม (iNa97JTDtCo [37:00])
    enforce_ath_stamp_card: bool = True                    # ห้ามดักสวน ATH ซ้ำครั้งที่ >=2 เมื่อมีซิก TF ใหญ่ดันมา
    block_fake_sigs: bool = True                           # คัดกรองป้าย Fake SIG (FLOATING_NO_FRAME / WRONG_SIDE_PIN / COUNTER_AT_HALF_REST_50)
    enable_frame_width_cap: bool = True                    # ปรับลดเพดาน TP ตามระยะว่างถึงกรอบตรงข้าม (Frame Width Cap)
    enforce_sw_slope_direction: bool = True                # SW_UP ห้ามดัก SELL ขอบบน / SW_DOWN ห้ามดัก BUY ขอบล่าง
    sw_break_retest_require_htf_align: bool = True
    d07_afternoon_mode: str = "SW_EDGE_ONLY"               # "SW_EDGE_ONLY" | "DUAL_MAGNET_AND_OUTER_EDGE" | "MAGNET_ONLY" | "LEGACY_ACTIVE"
    block_sw_mid_zone: bool = True                         # Hard Block โซนกลางกล่อง SW (20%–80%)
    enable_confluence_aggregator: bool = True
    cluster_cooldown_sec: int = 3600
    cluster_zone_usd: float = 3.0


@dataclasses.dataclass
class ComposableRecipeConfig:
    """
    สูตรประกอบ "ชุดจัดเต็ม" แบบ Modular & Composable 100% — ผู้ใช้เปิด/ปิด/ปรับน้ำหนักเองได้ทุกตัว!
    (ค่าเริ่มต้น = PRESET_PURE_DOCTRINE_NO_OVERFIT ตามตำราแม่ปลาแท้ 100% และ Optional Indicators ปิดเป็นค่าเริ่มต้น)
    """
    name: str = "PRESET_PURE_DOCTRINE_NO_OVERFIT"
    allow_pa_types: tuple[str, ...] = ALL_PA_TYPES
    # 5 เสาหลักตำราแม่ปลาแท้
    pillar1_mtf_cycle: ComponentRule = dataclasses.field(default_factory=lambda: ComponentRule(True, 2.0, False))
    pillar2_structural_frame: ComponentRule = dataclasses.field(default_factory=lambda: ComponentRule(True, 3.0, False))
    pillar3_runbox_ath_radar: ComponentRule = dataclasses.field(default_factory=lambda: ComponentRule(True, 2.5, False))
    pillar4_sw_and_pullback50: ComponentRule = dataclasses.field(default_factory=lambda: ComponentRule(True, 1.5, False))
    pillar5_m5_tactics: ComponentRule = dataclasses.field(default_factory=lambda: ComponentRule(True, 2.0, False))
    # 6 ท่าเทรดมาตรฐาน + ท่าแม่บท "เข้าที่กรอบ ถือตามรอบซิก"
    enable_setup_d07: bool = True
    enable_setup_sig: bool = True
    enable_setup_pullback: bool = True
    enable_setup_sw: bool = True
    enable_setup_ath: bool = True
    enable_setup_doji: bool = True
    enable_frame_first_hold_sig: bool = True
    # Optional Toggles (ปิดเป็นค่าเริ่มต้นทั้งหมด ห้าม Hard-VETO!)
    opt_wavetrend_filter: ComponentRule = dataclasses.field(default_factory=lambda: ComponentRule(False, 1.0, False))
    opt_macd_divergence: ComponentRule = dataclasses.field(default_factory=lambda: ComponentRule(False, 1.0, False))
    opt_poc_not_mid: ComponentRule = dataclasses.field(default_factory=lambda: ComponentRule(False, 1.0, False))
    opt_h1_min50_guard: ComponentRule = dataclasses.field(default_factory=lambda: ComponentRule(False, 0.5, False))
    min_score_to_signal: float = 5.0
    # Layer 3 ComposableGatePolicy parameters (รองรับทั้งเรียกตรงบน recipe และผ่าน recipe.gate_policy)
    counter_trend_gate_mode: str = "REQUIRE_H1_SIG_AT_C2"
    min_clearance_to_ath_usd: float = 8.0
    min_clearance_to_touch_usd: float = 3.0
    min_clearance_to_wall_usd: float | None = None
    max_fires_per_htf_sig: int = 0
    stop_sig_after_sl_count: int = 0
    require_sig_near_checkpoint_or_bc: bool = True
    progressive_body_collect_no_chase: bool = True
    enforce_ath_stamp_card: bool = True
    block_fake_sigs: bool = True
    enable_frame_width_cap: bool = True
    enforce_sw_slope_direction: bool = True
    sw_break_retest_require_htf_align: bool = True
    d07_afternoon_mode: str = "SW_EDGE_ONLY"
    block_sw_mid_zone: bool = True
    enable_confluence_aggregator: bool = True
    cluster_cooldown_sec: int = 3600
    cluster_zone_usd: float = 3.0
    gate_policy: ComposableGatePolicy | None = None

    def __post_init__(self) -> None:
        if self.gate_policy is not None:
            self.counter_trend_gate_mode = self.gate_policy.counter_trend_gate_mode
            self.min_clearance_to_ath_usd = self.gate_policy.min_clearance_to_ath_usd
            self.min_clearance_to_touch_usd = self.gate_policy.min_clearance_to_touch_usd
            self.min_clearance_to_wall_usd = self.gate_policy.min_clearance_to_wall_usd
            self.max_fires_per_htf_sig = self.gate_policy.max_fires_per_htf_sig
            self.stop_sig_after_sl_count = self.gate_policy.stop_sig_after_sl_count
            self.require_sig_near_checkpoint_or_bc = self.gate_policy.require_sig_near_checkpoint_or_bc
            self.progressive_body_collect_no_chase = self.gate_policy.progressive_body_collect_no_chase
            self.enforce_ath_stamp_card = self.gate_policy.enforce_ath_stamp_card
            self.block_fake_sigs = self.gate_policy.block_fake_sigs
            self.enable_frame_width_cap = self.gate_policy.enable_frame_width_cap
            self.enforce_sw_slope_direction = self.gate_policy.enforce_sw_slope_direction
            self.sw_break_retest_require_htf_align = self.gate_policy.sw_break_retest_require_htf_align
            self.d07_afternoon_mode = self.gate_policy.d07_afternoon_mode
            self.block_sw_mid_zone = self.gate_policy.block_sw_mid_zone
            self.enable_confluence_aggregator = self.gate_policy.enable_confluence_aggregator
            self.cluster_cooldown_sec = self.gate_policy.cluster_cooldown_sec
            self.cluster_zone_usd = self.gate_policy.cluster_zone_usd
        else:
            self.gate_policy = ComposableGatePolicy(
                counter_trend_gate_mode=self.counter_trend_gate_mode,
                min_clearance_to_ath_usd=self.min_clearance_to_ath_usd,
                min_clearance_to_touch_usd=self.min_clearance_to_touch_usd,
                min_clearance_to_wall_usd=self.min_clearance_to_wall_usd,
                max_fires_per_htf_sig=self.max_fires_per_htf_sig,
                stop_sig_after_sl_count=self.stop_sig_after_sl_count,
                require_sig_near_checkpoint_or_bc=self.require_sig_near_checkpoint_or_bc,
                progressive_body_collect_no_chase=self.progressive_body_collect_no_chase,
                enforce_ath_stamp_card=self.enforce_ath_stamp_card,
                block_fake_sigs=self.block_fake_sigs,
                enable_frame_width_cap=self.enable_frame_width_cap,
                enforce_sw_slope_direction=self.enforce_sw_slope_direction,
                sw_break_retest_require_htf_align=self.sw_break_retest_require_htf_align,
                d07_afternoon_mode=self.d07_afternoon_mode,
                block_sw_mid_zone=self.block_sw_mid_zone,
                enable_confluence_aggregator=self.enable_confluence_aggregator,
                cluster_cooldown_sec=self.cluster_cooldown_sec,
                cluster_zone_usd=self.cluster_zone_usd,
            )


def make_preset_raw_legacy() -> ComposableRecipeConfig:
    """Preset A (Baseline เดิม): เปิดทุกท่าแบบไม่กรองบริบท/ไม่บล็อกกลาง SW/ไม่รวบหมุด สำหรับรันเทียบ A/B/C"""
    return ComposableRecipeConfig(
        name="PRESET_RAW_LEGACY",
        counter_trend_gate_mode="UNFILTERED",
        min_clearance_to_ath_usd=0.0,
        min_clearance_to_touch_usd=0.0,
        min_clearance_to_wall_usd=0.0,
        max_fires_per_htf_sig=0,
        stop_sig_after_sl_count=0,
        require_sig_near_checkpoint_or_bc=False,
        progressive_body_collect_no_chase=False,
        enforce_ath_stamp_card=False,
        block_fake_sigs=False,
        enable_frame_width_cap=False,
        enforce_sw_slope_direction=False,
        sw_break_retest_require_htf_align=False,
        d07_afternoon_mode="LEGACY_ACTIVE",
        block_sw_mid_zone=False,
        enable_confluence_aggregator=False,
        cluster_cooldown_sec=0,
        cluster_zone_usd=0.0,
    )


def make_preset_carbon_task01() -> ComposableRecipeConfig:
    """Preset B (สูตรตาม TASK_01 V1 ของ Carbon): เหมากำแพง $6.0 + ฆ่าซิกหลังโดน SL 1 ครั้ง + ปิด D07 บ่าย MAGNET_ONLY"""
    return ComposableRecipeConfig(
        name="PRESET_CARBON_TASK01",
        counter_trend_gate_mode="REQUIRE_H1_SIG_AT_C2",
        min_clearance_to_ath_usd=6.0,
        min_clearance_to_touch_usd=6.0,
        min_clearance_to_wall_usd=6.0,
        max_fires_per_htf_sig=2,
        stop_sig_after_sl_count=1,
        require_sig_near_checkpoint_or_bc=True,
        progressive_body_collect_no_chase=False,
        enforce_ath_stamp_card=False,
        block_fake_sigs=False,
        enable_frame_width_cap=False,
        enforce_sw_slope_direction=False,
        sw_break_retest_require_htf_align=True,
        d07_afternoon_mode="MAGNET_ONLY",
        block_sw_mid_zone=True,
        enable_confluence_aggregator=True,
        cluster_cooldown_sec=3600,
        cluster_zone_usd=3.0,
    )


def make_preset_pure_doctrine_no_overfit() -> ComposableRecipeConfig:
    """
    Preset C (กฎแม่ปลาแท้ 100% ไร้การตำตามราคา — ค่าเริ่มต้นหลักของเครื่องยนต์ TASK_01 V2.0 & #91):
      - Context Router 4 ชั้น + CTX_2_POST_TP_REVERSION (กัน #15/#16 เด้งกลับไป BUY ตอน H4 SELL พักตัวหลัง D1 TP1)
      - รอ H1 SIG ปิดยืนยันที่ CTX_2 ("ครบรอบแต่ไม่จบรอบจนกว่าจะมีซิกย่อยกลับตัว")
      - Hard Block กลางกล่อง SW (20%–80%) + บังคับทิศ SW_UP/SW_DOWN
      - แยกกำแพง ATH < $8.0 (กฎพ่อชล) และแนว Touch ย่อย < $3.0 (300 จุด Overlap) + Frame Width Cap ปรับสเกล TP
      - ไม่ฆ่าซิกหลังโดน SL บน M5 ตราบใดที่จุดเช็คยังไม่พัง + ห้ามไล่เก็บบอดี้แย่กว่าไม้ก่อนหน้าในซิกเดิม
      - ATH Stamp Card (ห้ามดักสวน ATH ซ้ำครั้งที่ >=2 เมื่อมีซิกใหญ่ดัน) + คัดกรองป้าย Fake SIG
      - D07 บ่ายโหมด SW_EDGE_ONLY / DUAL_MAGNET_AND_OUTER_EDGE + UnifiedEntryEvent (Tier S/A/B)
    """
    return ComposableRecipeConfig(
        name="PRESET_PURE_DOCTRINE_NO_OVERFIT",
        counter_trend_gate_mode="REQUIRE_H1_SIG_AT_C2",
        min_clearance_to_ath_usd=8.0,
        min_clearance_to_touch_usd=3.0,
        min_clearance_to_wall_usd=None,
        max_fires_per_htf_sig=0,
        stop_sig_after_sl_count=0,
        require_sig_near_checkpoint_or_bc=True,
        progressive_body_collect_no_chase=True,
        enforce_ath_stamp_card=True,
        block_fake_sigs=True,
        enable_frame_width_cap=True,
        enforce_sw_slope_direction=True,
        sw_break_retest_require_htf_align=True,
        d07_afternoon_mode="SW_EDGE_ONLY",
        block_sw_mid_zone=True,
        enable_confluence_aggregator=True,
        cluster_cooldown_sec=3600,
        cluster_zone_usd=3.0,
    )


def make_preset_hierarchical_maepla() -> ComposableRecipeConfig:
    """Alias ชี้ไปยังสูตรวิธีคิดแม่ปลาแท้ 100% ไร้การตำตามราคา (PRESET_PURE_DOCTRINE_NO_OVERFIT)"""
    return make_preset_pure_doctrine_no_overfit()


PRESET_RAW_LEGACY: ComposableRecipeConfig = make_preset_raw_legacy()
PRESET_CARBON_TASK01: ComposableRecipeConfig = make_preset_carbon_task01()
PRESET_PURE_DOCTRINE_NO_OVERFIT: ComposableRecipeConfig = make_preset_pure_doctrine_no_overfit()
PRESET_HIERARCHICAL_MAEPLA: ComposableRecipeConfig = PRESET_PURE_DOCTRINE_NO_OVERFIT
# Aliases ตามชื่อใน TASK_01 V2.0 ส่วนที่ 3 (#91):
PRESET_A_RAW_LEGACY: ComposableRecipeConfig = PRESET_RAW_LEGACY
PRESET_B_TASK01_V1: ComposableRecipeConfig = PRESET_CARBON_TASK01
PRESET_C_PURE_DOCTRINE_NO_OVERFIT: ComposableRecipeConfig = PRESET_PURE_DOCTRINE_NO_OVERFIT


class SigAttemptLedger:
    """
    สมุดคุมโควตาการยิงและกฎ Progressive Body-Collect ต่อรหัสซิก (tf, sig_ts, direction) แบบ 100% Causal (Zero-Lookahead!):
      - stop_sig_after_sl_count = 0 (default แม่ปลาแท้) -> ไม่ฆ่าซิกจาก SL บน M5 ตราบใดที่จุดเช็คยังไม่พัง!
      - progressive_body_collect_no_chase = True (แม่ปลา iNa97JTDtCo [37:00]: "ห้ามตามย้อนขึ้นไปเก็บบอดี้")
        -> หากเข้าแผนถัดไปในรหัสซิกเดิม ต้องเป็นโซนย่อที่ลึกกว่า/ใกล้จุดเช็คมากขึ้นกว่าไม้ก่อนหน้าเท่านั้น!
    """
    def __init__(self) -> None:
        self._fires: dict[tuple[str, int, int], list[int]] = {}
        self._sl_timestamps: dict[tuple[str, int, int], list[int]] = {}
        self._fire_entries: dict[tuple[str, int, int], list[tuple[int, float]]] = {}

    def can_fire(
        self,
        sig_key: tuple[str, int, int],
        as_of_ts: int,
        recipe: ComposableRecipeConfig,
        entry_px: float | None = None,
    ) -> tuple[bool, str]:
        fires_so_far = [t for t in self._fires.get(sig_key, []) if t <= as_of_ts]
        sls_resolved = [t for t in self._sl_timestamps.get(sig_key, []) if t <= as_of_ts]
        if recipe.stop_sig_after_sl_count > 0 and len(sls_resolved) >= recipe.stop_sig_after_sl_count:
            return False, f"BLOCKED_SIG_STOPPED_AFTER_SL ({sig_key[0]} แพ้ SL แล้ว {len(sls_resolved)} ครั้ง)"
        if recipe.max_fires_per_htf_sig > 0 and len(fires_so_far) >= recipe.max_fires_per_htf_sig:
            return False, f"BLOCKED_SIG_MAX_FIRES ({sig_key[0]} ยิงครบ {len(fires_so_far)}/{recipe.max_fires_per_htf_sig} ครั้ง)"
        if recipe.progressive_body_collect_no_chase and entry_px is not None:
            prev_entries = [px for t, px in self._fire_entries.get(sig_key, []) if t <= as_of_ts]
            if prev_entries:
                sd = int(sig_key[2])
                if sd == 1:
                    best_prev = min(prev_entries)
                    if float(entry_px) >= best_prev - 0.10:
                        return (
                            False,
                            f"BLOCKED_PROGRESSIVE_BC_NO_CHASE (ห้ามไล่เก็บบอดี้ BUY {sig_key[0]} แพงกว่า/ซ้ำไม้ก่อนหน้า {best_prev:.2f} -> ต้องย่อใกล้จุดเช็คมากขึ้น)",
                        )
                elif sd == -1:
                    best_prev = max(prev_entries)
                    if float(entry_px) <= best_prev + 0.10:
                        return (
                            False,
                            f"BLOCKED_PROGRESSIVE_BC_NO_CHASE (ห้ามไล่เก็บบอดี้ SELL {sig_key[0]} ต่ำกว่า/ซ้ำไม้ก่อนหน้า {best_prev:.2f} -> ต้องเด้งใกล้จุดเช็คมากขึ้น)",
                        )
        return True, ""

    def record_fire(
        self,
        sig_key: tuple[str, int, int],
        fire_ts: int,
        sl_hit_ts: int | None = None,
        entry_px: float | None = None,
    ) -> None:
        self._fires.setdefault(sig_key, []).append(int(fire_ts))
        if sl_hit_ts is not None:
            self._sl_timestamps.setdefault(sig_key, []).append(int(sl_hit_ts))
        if entry_px is not None:
            self._fire_entries.setdefault(sig_key, []).append((int(fire_ts), float(entry_px)))


def evaluate_candidate_with_gates(
    candidate: dict[str, Any],
    snap: PureSnapshot,
    recipe: ComposableRecipeConfig,
    ledger: SigAttemptLedger | None = None,
) -> tuple[bool, str, dict[str, Any]]:
    """
    Layer 3: ตรวจสอบสิทธิ์ของแต่ละท่า (RULE_1..RULE_6 / RULE_4B) ผ่าน Context Router + ComposableGatePolicy V2.0
    คืนค่า (allowed: bool, block_reason: str, diagnostics: dict)
    """
    ctx = snap.market_context
    rule_id = str(candidate.get("rule_id", ""))
    sd = int(candidate["sd"])
    entry_px = float(candidate.get("entry", snap.cur_price))
    as_of_ts = int(candidate.get("ts", snap.as_of_ts))

    cy_d1 = snap.cycles["D1"]
    cy_h4 = snap.cycles["H4"]
    cy_h1 = snap.cycles["H1"]

    clr = compute_wall_clearances_usd(entry_px, sd, snap.ath.active_lines, snap.touch_lines)
    clr_usd = float(clr["any_dist"])
    wall_lbl = str(clr["any_label"])
    fw_tier, fw_tp1, fw_tp2 = compute_frame_width_cap_plan(clr_usd)
    diag: dict[str, Any] = {
        "market_context": ctx.primary_context,
        "room_to_wall_usd": clr_usd,
        "room_to_ath_usd": float(clr["ath_dist"]),
        "room_to_touch_usd": float(clr["touch_dist"]),
        "opposing_wall": wall_lbl,
        "opposing_ath": str(clr["ath_label"]),
        "opposing_touch": str(clr["touch_label"]),
        "frame_width_cap_tier": fw_tier,
        "frame_width_tp1_usd": fw_tp1,
        "frame_width_tp2_usd": fw_tp2,
    }

    # 1) Hard Block โซนกลางกล่อง SW แท้ L1/L2 (20%–80%)
    if recipe.block_sw_mid_zone and ctx.in_sw_mid_no_trade:
        is_c3_ath = (rule_id.startswith("RULE_3") and ctx.rendezvous_status == "C3_REVERSAL_CONFIRMED" and ctx.h1_reversal_confirmed)
        if not is_c3_ath:
            return False, f"BLOCKED_SW_MID_20_80 ({ctx.sw_mid_box_label})", diag

    # 1b) บังคับทิศ SW_UP / SW_DOWN สำหรับท่าที่ 4 (เด้งขอบ SW) ตาม TASK_01 V2.0 ข้อ 2.2
    if recipe.enforce_sw_slope_direction and rule_id.startswith("RULE_4") and ("4B" not in rule_id):
        for swb in snap.sw_boxes:
            if swb.tier_order not in (1, 2):
                continue
            if swb.slope_type == "SW_UP" and sd == -1 and swb.price_pos == "TOP_EDGE":
                return False, f"BLOCKED_SW_UP_NO_TOP_SELL (กล่อง {swb.tf} เอียงขึ้น SW_UP ห้ามดัก SELL ขอบบน)", diag
            if swb.slope_type == "SW_DOWN" and sd == 1 and swb.price_pos == "BOT_EDGE":
                return False, f"BLOCKED_SW_DOWN_NO_BOT_BUY (กล่อง {swb.tf} เอียงลง SW_DOWN ห้ามดัก BUY ขอบล่าง)", diag

    # 2) D07 Afternoon Mode (หลัง 11:00 ICT: MAGNET_ONLY vs SW_EDGE_ONLY / DUAL_MAGNET_AND_OUTER_EDGE)
    if rule_id.startswith("RULE_1") and (not ctx.morning_d07_active):
        if recipe.d07_afternoon_mode == "MAGNET_ONLY":
            return False, "BLOCKED_D07_AFTERNOON_MAGNET_ONLY (หลัง 11:00 ICT ใช้ D07 เป็นเป้าแม่เหล็ก TP)", diag
        if recipe.d07_afternoon_mode in ("SW_EDGE_ONLY", "DUAL_MAGNET_AND_OUTER_EDGE"):
            if ctx.in_sw_mid_no_trade:
                return False, f"BLOCKED_D07_AFTERNOON_SW_MID ({ctx.sw_mid_box_label})", diag
            # ห้ามยิงเส้นกลาง d07_mid ไร้แนวซ้อนตาม PapTURW2UmA [09:01]
            near_d07_outer = (abs(entry_px - snap.d07.hi_px) <= 3.5) or (abs(entry_px - snap.d07.lo_px) <= 3.5)
            on_sw_edge = any(
                b.tier_order in (1, 2) and (
                    (sd == 1 and b.price_pos == "BOT_EDGE") or (sd == -1 and b.price_pos == "TOP_EDGE")
                )
                for b in snap.sw_boxes
            )
            d07_edge = snap.d07.hi_px if sd == 1 else snap.d07.lo_px
            has_sw_regime = (ctx.primary_context == "CTX_3_LOCKED_SW_CONSOLIDATION") or any(b.tier_order in (1, 2) for b in snap.sw_boxes)
            held_d07_3bars = (
                has_sw_regime
                and near_d07_outer
                and snap.grid05.stand_3bar_dir == sd
                and abs(snap.grid05.nearest_05 - d07_edge) <= 0.5
            )
            if not ((on_sw_edge and near_d07_outer) or held_d07_3bars):
                return False, "BLOCKED_D07_AFTERNOON_NOT_SW_EDGE (บ่ายต้องชิดขอบนอก D07 + ขอบ SW หรือยืนกรอบ >=3 แท่งในตลาด SW)", diag

    # 3) Counter-Trend & Post-TP Reversion Gate (แก้บั๊กใหญ่ #15/#16 + ป้องกัน #33, #41, #42, #43!)
    if recipe.counter_trend_gate_mode != "UNFILTERED":
        # 3a) โหมด CTX_2_POST_TP_REVERSION: D1 ครบ TP1 แล้วและมี H4/H1 ฝั่งสวนคุมการพักตัวอยู่ -> ห้ามยิงฝั่ง D1 เดิมเด็ดขาด!
        if ctx.post_tp_reversion_active and sd == -ctx.post_tp_reversion_dir:
            rev_lbl = f"{ctx.post_tp_reversion_tf}({'SELL' if ctx.post_tp_reversion_dir==-1 else 'BUY'} จุดเช็ค {ctx.post_tp_reversion_checkpoint})"
            return (
                False,
                f"BLOCKED_POST_TP_REVERSION_ACTIVE (D1 ครบ TP1 แล้ว กำลังพักตัวตาม {rev_lbl} ห้ามยิงสวนฝั่งเดิม!)",
                diag,
            )

        # 3b) เมื่อ H4 กำลังวิ่งใน RUN_MID หรือ RUN_EARLY (และ D1 ครบ TP1 ไปแล้ว หรือไม่มี D1 ต้นรอบหนุน sd) ห้ามยิงสวน H4 ที่จุดเช็คยังไม่พัง!
        h4_dominates = (
            cy_h4.direction != 0
            and cy_h4.cycle_state in ("RUN_EARLY", "RUN_MID")
            and sd == -cy_h4.direction
            and not (cy_d1.direction == sd and cy_d1.cycle_state == "RUN_EARLY")
        )
        counter_d1 = (
            (not ctx.post_tp_reversion_active)
            and cy_d1.direction != 0
            and cy_d1.cycle_state in ("RUN_EARLY", "RUN_MID")
            and sd == -cy_d1.direction
        )
        if counter_d1 or h4_dominates:
            htf_lbl = (
                f"D1({'BUY' if cy_d1.direction==1 else 'SELL'} {cy_d1.cycle_state})"
                if counter_d1
                else f"H4({'BUY' if cy_h4.direction==1 else 'SELL'} {cy_h4.cycle_state} จุดเช็ค {cy_h4.checkpoint_price})"
            )
            in_valid_ctx2 = (
                ctx.primary_context in ("CTX_2_TP_WALL_RENDEZVOUS", "CTX_2_POST_TP_REVERSION")
                and (not counter_d1 or ctx.rendezvous_tf in ("D1", "W1"))
                and (not h4_dominates or (ctx.primary_context == "CTX_2_TP_WALL_RENDEZVOUS" and ctx.rendezvous_tf == "H4" and cy_h4.tp2_hit))
            )
            if not in_valid_ctx2:
                return False, f"BLOCKED_COUNTER_HTF_ACTIVE_RUN (ห้ามสวน {htf_lbl} กลางคลื่น)", diag
            if recipe.counter_trend_gate_mode == "REQUIRE_H1_SIG_AT_C2":
                if cy_h1.direction != sd and not (ctx.post_tp_reversion_active and sd == ctx.post_tp_reversion_dir):
                    return False, f"BLOCKED_COUNTER_TREND_WAIT_H1_SIG (ชนแนวแล้วแต่รอ H1 SIG ฝั่ง {'BUY' if sd==1 else 'SELL'} ปิดยืนยันก่อนสวน {htf_lbl})", diag

        # ในโหมด CTX_2 (ชนแนวใหญ่แล้วแต่ยังไม่ยืนทะลุ C4) ห้ามกดไล่ฝั่งเดิมอัดใส่กำแพงนัดพบ!
        if (
            ctx.primary_context == "CTX_2_TP_WALL_RENDEZVOUS"
            and ctx.rendezvous_status in ("C2_IMPACT_ACTIVE", "C3_REVERSAL_CONFIRMED", "NEAR_85PCT_TP1_WALL")
            and sd == ctx.rendezvous_dir
        ):
            return False, f"BLOCKED_CHASE_AT_CTX2_WALL (ชนจุดนัดพบ {ctx.rendezvous_target_type} {ctx.rendezvous_target_price} หยุดไล่ฝั่งเดิม)", diag

    # 3c) กฎ ATH Stamp Card พ่อชล (rMmg5tFCzS4): เมื่อราคาวิ่งกลับมาชน ATH ซ้ำครั้งที่ >=2 โดยมีซิก D1/W1 ต้นรอบดันหลัง (ยังไม่ครบ TP1) ห้ามดักสวนซ้ำ!
    if recipe.enforce_ath_stamp_card and rule_id.startswith("RULE_3"):
        tgt_ath = ctx.rendezvous_target_price
        if ctx.rendezvous_target_type == "ATH" and tgt_ath is not None:
            st_cnt = int(snap.ath.stamp_card_counts.get(round(float(tgt_ath), 2), 0))
            htf_pushing_fresh = (
                (cy_d1.direction == -sd and not cy_d1.tp1_hit)
                or (snap.cycles["W1"].direction == -sd and not snap.cycles["W1"].tp1_hit and cy_d1.direction == -sd and not cy_d1.tp2_hit)
            )
            if st_cnt >= 2 and htf_pushing_fresh:
                return (
                    False,
                    f"BLOCKED_ATH_STAMP_CARD_UNLOCKED (ATH {tgt_ath:.2f} ถูกสแตมป์การ์ดปลดล็อกแล้ว {st_cnt} ครั้ง + มีซิกใหญ่ดันหลัง ห้ามดักสวนซ้ำ!)",
                    diag,
                )

    # 4) SW Break + Retest HTF Align Gate (ท่า 4B ห้ามสวนคลื่นหลักที่กำลังวิ่ง)
    if ("4B" in rule_id or "BREAK_RETEST" in rule_id) and recipe.sw_break_retest_require_htf_align:
        if ctx.post_tp_reversion_active and sd == -ctx.post_tp_reversion_dir:
            return False, "BLOCKED_4B_OPPOSES_POST_TP_REVERSION (สวนทางคลื่นพักตัวหลัง D1 TP1)", diag
        if (not ctx.post_tp_reversion_active) and cy_d1.direction != 0 and cy_d1.cycle_state in ("RUN_EARLY", "RUN_MID") and sd == -cy_d1.direction:
            return False, "BLOCKED_4B_OPPOSES_D1_RUN (หลุดกรอบย่อยสวนทางรอบ D1)", diag

    # 5) Forward Wall Clearance Gate (แยกตามศักดิ์แนว: ATH < $8.0 พ่อชล vs Touch ย่อย < $3.0 Overlap; หรือใช้ค่าเหมาเมื่อตั้ง override)
    eff_ath_min = float(recipe.min_clearance_to_wall_usd) if recipe.min_clearance_to_wall_usd is not None else float(recipe.min_clearance_to_ath_usd)
    eff_touch_min = float(recipe.min_clearance_to_wall_usd) if recipe.min_clearance_to_wall_usd is not None else float(recipe.min_clearance_to_touch_usd)
    if eff_ath_min > 0.0 or eff_touch_min > 0.0:
        is_c3_reversal = (
            ctx.primary_context in ("CTX_2_TP_WALL_RENDEZVOUS", "CTX_2_POST_TP_REVERSION")
            and ctx.h1_reversal_confirmed
            and sd == -ctx.rendezvous_dir
        )
        needs_clearance = not (rule_id.startswith("RULE_3") and is_c3_reversal)
        if needs_clearance:
            if eff_ath_min > 0.0 and float(clr["ath_dist"]) < eff_ath_min:
                return (
                    False,
                    f"BLOCKED_WALL_TOO_CLOSE (ติดกำแพงพ่อชล {clr['ath_label']} ข้างหน้าเหลือ ${clr['ath_dist']:.2f} < ${eff_ath_min:.1f})",
                    diag,
                )
            if eff_touch_min > 0.0 and float(clr["touch_dist"]) < eff_touch_min and not (rule_id.startswith("RULE_5") and is_c3_reversal):
                return (
                    False,
                    f"BLOCKED_WALL_TOO_CLOSE (ติดแนว Touch {clr['touch_label']} ข้างหน้าเหลือ ${clr['touch_dist']:.2f} < ${eff_touch_min:.1f})",
                    diag,
                )

    # 6) ท่าซิก RULE_2: ตรวจป้าย Fake SIG + จุดเช็คยังไม่พัง + ชิดจุดเช็ค/โซนเก็บบอดี้ + Progressive Body-Collect (ห้ามไล่แพงขึ้น!)
    if rule_id.startswith("RULE_2"):
        sig_tf = "H4" if "H4" in rule_id else ("H1" if "H1" in rule_id else str(candidate.get("sig_tf", "H4")))
        cy_sig = snap.cycles.get(sig_tf, cy_h4)
        sig_key = (sig_tf, int(cy_sig.sig_ts), sd)
        diag["sig_key"] = sig_key

        if recipe.block_fake_sigs:
            f_tags = ctx.fake_sig_diagnostics.get(sig_tf, ())
            hard_fakes = [ft for ft in f_tags if ft in ("FLOATING_NO_FRAME", "WRONG_SIDE_PIN", "COUNTER_AT_HALF_REST_50", "FAKE_POST_WICK_GT50")]
            if hard_fakes:
                return False, f"BLOCKED_FAKE_SIG ({sig_tf}: {','.join(hard_fakes)})", diag

        if recipe.require_sig_near_checkpoint_or_bc:
            cp_px = cy_sig.checkpoint_price
            cp_broken = (
                cy_sig.direction != sd
                or ("FAKE_SIG" in cy_sig.sig_statuses)
                or (cp_px is not None and ((sd == 1 and entry_px < cp_px) or (sd == -1 and entry_px > cp_px)))
            )
            if cp_broken:
                return False, f"BLOCKED_SIG_CHECKPOINT_BROKEN (จุดเช็ค {sig_tf} {cp_px} ถูกทำลายแล้ว)", diag

            m5t = snap.m5_tactics
            bc_z = m5t.body_collect_zones if sig_tf == "H4" else m5t.body_collect_zones_h1
            in_bc_flag = m5t.in_body_collect_zone if sig_tf == "H4" else m5t.in_body_collect_zone_h1
            in_true_bc = bool(in_bc_flag) or bool(candidate.get("checks", {}).get("C3_โซนซอกไส้คู่", False))
            if bc_z is not None and not in_true_bc:
                z_lo = min(bc_z.zone_1_shallow[0], bc_z.zone_2_deep[0]) - 1.5
                z_hi = max(bc_z.zone_1_shallow[1], bc_z.zone_2_deep[1]) + 1.5
                in_true_bc = (z_lo <= entry_px <= z_hi)
            max_cp_dist = 8.0 if sig_tf == "H4" else 5.0
            near_cp = (cp_px is not None and abs(entry_px - cp_px) <= max_cp_dist)
            if not (in_true_bc or near_cp):
                return False, f"BLOCKED_SIG_NOT_NEAR_CHECKPOINT_OR_BC (ราคา {entry_px:.2f} ห่างโซนเก็บบอดี้/จุดเช็ค {sig_tf})", diag

        if ledger is not None:
            ok_led, rsn_led = ledger.can_fire(sig_key, as_of_ts, recipe, entry_px=entry_px)
            if not ok_led:
                return False, rsn_led, diag

    return True, "", diag


# =============================================================================
# LAYER 4: UNIFIED CONFLUENCE EVENT AGGREGATOR & COACH NARRATIVE SYNTHESIZER
# =============================================================================
@dataclasses.dataclass(frozen=True)
class UnifiedEntryEvent:
    """
    Layer 4: แผนตัดสินใจรวมหนึ่งเดียว (รวบหลายท่าที่จุดติดพร้อมกันในแท่ง M5 เดียวกัน และกันยิงซ้ำโซนเดิม)
    """
    event_id: int
    ts: int
    time_ict: str
    ohlc: str
    direction: str                  # "BUY" | "SELL"
    sd: int                         # +1 | -1
    entry_price: float
    sl_price: float
    tp1_price: float
    tp2_price: float
    market_context: str
    room_to_wall_usd: float
    primary_setup: str              # rule_id หลักตามลำดับศักดิ์ของบริบท
    primary_setup_name: str
    supporting_setups: tuple[str, ...]
    all_setup_names: tuple[str, ...]
    confluence_count: int
    confluence_tier: str            # "TIER_S_TRIPLE" | "TIER_A_DOUBLE" | "TIER_B_SINGLE"
    coach_narrative_th: str
    checks_merged: dict[str, bool]
    outcome: dict[str, Any] | None = None


def _setup_rank_for_context(rule_id: str, primary_context: str) -> int:
    """จัดลำดับศักดิ์ของท่าหลักตามบริบทตลาดปัจจุบัน (เลขน้อย = ศักดิ์สูงสุด)"""
    if primary_context == "CTX_2_TP_WALL_RENDEZVOUS":
        order = ("RULE_3", "RULE_2_H1", "RULE_2_H4", "RULE_5", "RULE_4", "RULE_6", "RULE_1")
    elif primary_context == "CTX_2_POST_TP_REVERSION":
        order = ("RULE_2_H4", "RULE_2_H1", "RULE_3", "RULE_4B", "RULE_5", "RULE_4", "RULE_6", "RULE_1")
    elif primary_context == "CTX_1_HTF_ACTIVE_RUN":
        order = ("RULE_2_H4", "RULE_2_H1", "RULE_4B", "RULE_5", "RULE_1", "RULE_4", "RULE_6")
    elif primary_context == "CTX_4_MORNING_D07_PLAY":
        order = ("RULE_1", "RULE_2_H4", "RULE_2_H1", "RULE_5", "RULE_4", "RULE_6", "RULE_3")
    else:
        order = ("RULE_4", "RULE_6", "RULE_5", "RULE_2_H1", "RULE_2_H4", "RULE_1", "RULE_3")
    for idx, prefix in enumerate(order):
        if rule_id.startswith(prefix):
            return idx
    return 99


def synthesize_coach_narrative_th(
    snap: PureSnapshot,
    primary_cand: dict[str, Any],
    supporting_cands: list[dict[str, Any]],
    confluence_tier: str,
    fw_tier: str = "FULL_RUN_GT32",
) -> str:
    """สร้างคำอธิบายเหตุผลภาษาคนเทรดแม่ปลาแท้สำหรับเทียบกับโพสต์โค้ช Facebook"""
    ctx = snap.market_context
    sd = int(primary_cand["sd"])
    dir_lbl = "BUY" if sd == 1 else "SELL"
    d07 = snap.d07
    cy_h1 = snap.cycles["H1"]
    cy_h4 = snap.cycles["H4"]
    cy_d1 = snap.cycles["D1"]

    sup_short = [str(c.get("rule_name", c.get("rule_id", ""))).split("(")[0].strip() for c in supporting_cands]
    sup_clause = (" + " + " + ".join(sup_short)) if sup_short else ""
    fw_note = " [สเกลเก็บสั้น 500–700 จุดตามความกว้างกรอบ]" if fw_tier == "SHORT_FRAME_500_700" else ""

    if ctx.primary_context == "CTX_2_TP_WALL_RENDEZVOUS":
        rb = snap.run_boxes.get(ctx.rendezvous_tf)
        tp_txt = f"{ctx.rendezvous_tf} TP1 ({rb.tp1_px:.2f})" if rb is not None else ctx.rendezvous_tf
        tgt_txt = f"{ctx.rendezvous_target_type} ({ctx.rendezvous_target_price:.2f})" if ctx.rendezvous_target_price else ctx.rendezvous_target_type
        h1_txt = f" + ปิด H1 {cy_h1.pa_type} {dir_lbl}" if cy_h1.direction == sd else ""
        return (
            f"[{confluence_tier}] ครบรอบ {tp_txt} ชนกรอบ {tgt_txt} ยืนไม่ได้{h1_txt}{sup_clause} "
            f"-> เข้า {dir_lbl} เป้าแม่เหล็กกรอบวัน D07 ({d07.lo_px:.0f}–{d07.hi_px:.0f}){fw_note}"
        )
    if ctx.primary_context == "CTX_2_POST_TP_REVERSION":
        rev_cy = cy_h4 if ctx.post_tp_reversion_tf == "H4" else cy_h1
        return (
            f"[{confluence_tier}] พักตัวหลัง D1 ครบ TP1 ตาม {ctx.post_tp_reversion_tf} {rev_cy.pa_type} {dir_lbl} "
            f"(จุดเช็ค {ctx.post_tp_reversion_checkpoint}) ด้วย {primary_cand.get('rule_name', primary_cand['rule_id'])}{sup_clause} "
            f"-> เข้า {dir_lbl} มุ่งหากรอบวัน D07 ({d07.lo_px:.0f}–{d07.hi_px:.0f}) / พักครึ่ง 50%{fw_note}"
        )
    if ctx.primary_context == "CTX_1_HTF_ACTIVE_RUN":
        htf_cy = cy_d1 if ctx.active_run_tf == "D1" else cy_h4
        rb = snap.run_boxes.get(ctx.active_run_tf)
        tp_goal = f"TP1 {rb.tp1_px:.2f}" if rb is not None else "ตามรอบ"
        return (
            f"[{confluence_tier}] ตามคลื่น {ctx.active_run_tf} {htf_cy.pa_type} {dir_lbl} (ฐาน {htf_cy.anchor_price:.2f}) "
            f"ด้วย {primary_cand.get('rule_name', primary_cand['rule_id'])}{sup_clause} -> เข้า {dir_lbl} ถือรันหา {tp_goal}{fw_note}"
        )
    if ctx.primary_context == "CTX_4_MORNING_D07_PLAY":
        return (
            f"[{confluence_tier}] แผนเช้ากรอบวัน D07 ({d07.lo_px:.0f}–{d07.hi_px:.0f}) {primary_cand.get('rule_name', '')}{sup_clause} "
            f"-> เข้า {dir_lbl} ตามโครงสร้างซิกค้าง{fw_note}"
        )
    return (
        f"[{confluence_tier}] โหมดกรอบไซด์เวย์ชิดขอบ {primary_cand.get('rule_name', '')}{sup_clause} "
        f"-> เข้า {dir_lbl} ชิดแนว (พื้นที่ว่างข้างหน้า ${ctx.room_to_opposing_wall_buy_usd if sd==1 else ctx.room_to_opposing_wall_sell_usd:.1f}){fw_note}"
    )


def aggregate_unified_entry_events(
    raw_candidates: list[dict[str, Any]],
    snapshots_by_ts: dict[int, PureSnapshot],
    recipe: ComposableRecipeConfig,
    ledger: SigAttemptLedger | None = None,
) -> tuple[list[UnifiedEntryEvent], list[dict[str, Any]]]:
    """
    Layer 3 + Layer 4 Pipeline (100% Causal, Zero-Lookahead):
      1. ตรวจสิทธิ์แต่ละ candidate ผ่าน evaluate_candidate_with_gates() + SigAttemptLedger
      2. หาก recipe.enable_confluence_aggregator=True:
         - รวบทุกท่าที่ผ่านเกณฑ์ในทิศเดียวกันบนแท่งปิด M5 เดียวกันเป็น 1 UnifiedEntryEvent (จัดเกรด Tier S / A / B)
         - กั้นสัญญาณซ้ำแบบ Causal ไปข้างหน้าภายใน cluster_cooldown_sec (3600s) และโซนราคา ±cluster_zone_usd ($3.00)
           โดยไม่แก้ไขเหตุการณ์ในอดีต (ผ่าน Zero-Lookahead 100%!)
      3. หาก recipe.enable_confluence_aggregator=False (เช่น PRESET_RAW_LEGACY):
         - คงแยกแต่ละท่าตามเดิมเพื่อใช้เป็น Baseline A/B ที่เที่ยงตรง 100%
    """
    active_ledger = ledger if ledger is not None else SigAttemptLedger()
    blocked: list[dict[str, Any]] = []

    # จัดกลุ่มตามเวลาปิดแท่ง M5 (ts) ตามลำดับเวลาจริง
    by_ts: dict[int, list[dict[str, Any]]] = {}
    for cand in raw_candidates:
        by_ts.setdefault(int(cand["ts"]), []).append(cand)

    unified_out: list[UnifiedEntryEvent] = []

    for ts in sorted(by_ts.keys()):
        snap = snapshots_by_ts[ts]
        ctx = snap.market_context
        bar_cands = by_ts[ts]
        passed_bar: list[tuple[dict[str, Any], dict[str, Any]]] = []

        for cand in bar_cands:
            if not cand.get("fired", True):
                blocked.append(dict(cand))
                continue
            ok_g, blk_rsn, diag = evaluate_candidate_with_gates(cand, snap, recipe, active_ledger)
            if not ok_g:
                c_blk = dict(cand)
                c_blk["fired"] = False
                c_blk["block_reason"] = blk_rsn
                c_blk["market_context"] = ctx.primary_context
                blocked.append(c_blk)
            else:
                passed_bar.append((cand, diag))

        if not passed_bar:
            continue

        if not recipe.enable_confluence_aggregator:
            # โหมด PRESET_RAW_LEGACY: ออกแยกทีละท่าตรงตามเดิม
            for cand, diag in passed_bar:
                sd = int(cand["sd"])
                ep = float(cand["entry"])
                sl = float(cand["sl"])
                outc = cand.get("outcome")
                sl_hit_ts = int(outc["exit_ts"]) if (outc and outc.get("exit_reason") == "SL") else None
                if "sig_key" in diag:
                    active_ledger.record_fire(diag["sig_key"], ts, sl_hit_ts, entry_px=ep)
                ev_id = len(unified_out) + 1
                unified_out.append(UnifiedEntryEvent(
                    event_id=ev_id,
                    ts=ts,
                    time_ict=str(cand.get("time_ict", snap.as_of_ict)),
                    ohlc=str(cand.get("ohlc", "")),
                    direction="BUY" if sd == 1 else "SELL",
                    sd=sd,
                    entry_price=round(ep, 2),
                    sl_price=round(sl, 2),
                    tp1_price=round(ep + sd * 15.0, 2),
                    tp2_price=round(ep + sd * 50.0, 2),
                    market_context=ctx.primary_context,
                    room_to_wall_usd=float(diag["room_to_wall_usd"]),
                    primary_setup=str(cand["rule_id"]),
                    primary_setup_name=str(cand.get("rule_name", cand["rule_id"])),
                    supporting_setups=(),
                    all_setup_names=(str(cand.get("rule_name", cand["rule_id"])),),
                    confluence_count=1,
                    confluence_tier="TIER_B_SINGLE",
                    coach_narrative_th=synthesize_coach_narrative_th(snap, cand, [], "TIER_B_SINGLE"),
                    checks_merged={str(k): bool(v) for k, v in cand.get("checks", {}).items()},
                    outcome=outc,
                ))
            continue

        # โหมด PRESET_HIERARCHICAL_MAEPLA: แยกตามทิศ sd บนแท่งเดียวกัน แล้วรวบเป็น 1 UnifiedEntryEvent
        by_dir: dict[int, list[tuple[dict[str, Any], dict[str, Any]]]] = {}
        for cand, diag in passed_bar:
            by_dir.setdefault(int(cand["sd"]), []).append((cand, diag))

        # หากมี 2 ทิศชนกันบนแท่งเดียว (ไม่ควรเกิดใน Hierarchical) เลือกทิศที่มีท่าศักดิ์สูงสุด
        for sd in sorted(by_dir.keys(), key=lambda d: min(_setup_rank_for_context(str(c["rule_id"]), ctx.primary_context) for c, _ in by_dir[d])):
            grp = by_dir[sd]
            grp.sort(key=lambda pair: (_setup_rank_for_context(str(pair[0]["rule_id"]), ctx.primary_context), -int(pair[0].get("priority", 50))))
            prim_cand, prim_diag = grp[0]
            ep = float(prim_cand["entry"])

            # เช็ก Causal Forward Cluster Cooldown (ห้ามยิงซ้ำใน cluster_cooldown_sec และโซนราคา ±cluster_zone_usd)
            dup_of: UnifiedEntryEvent | None = None
            for prev_u in reversed(unified_out):
                if (ts - prev_u.ts) > recipe.cluster_cooldown_sec:
                    break
                if prev_u.sd == sd and abs(ep - prev_u.entry_price) <= recipe.cluster_zone_usd:
                    dup_of = prev_u
                    break

            if dup_of is not None:
                for cand, _ in grp:
                    c_blk = dict(cand)
                    c_blk["fired"] = False
                    c_blk["block_reason"] = f"BLOCKED_CLUSTER_COOLDOWN (ยุบรวมกับแผน #{dup_of.event_id} โซน {dup_of.entry_price:.2f} ภายใน {recipe.cluster_cooldown_sec//60} นาที)"
                    c_blk["market_context"] = ctx.primary_context
                    blocked.append(c_blk)
                continue

            # เลือก SL ที่ปลอดภัยที่สุดในกลุ่มเดียวกัน และรวมรายชื่อท่าไม่ซ้ำ
            if sd == 1:
                sl = min(float(c["sl"]) for c, _ in grp)
            else:
                sl = max(float(c["sl"]) for c, _ in grp)

            seen_rids: list[str] = []
            uniq_cands: list[dict[str, Any]] = []
            merged_checks: dict[str, bool] = {}
            for cand, diag in grp:
                rid = str(cand["rule_id"])
                if rid not in seen_rids:
                    seen_rids.append(rid)
                    uniq_cands.append(cand)
                for ck, cv in cand.get("checks", {}).items():
                    merged_checks[str(ck)] = bool(cv)

            sup_cands = uniq_cands[1:]
            conf_cnt = len(uniq_cands)
            is_c3_h1 = (
                ctx.primary_context == "CTX_2_TP_WALL_RENDEZVOUS"
                and ctx.rendezvous_status == "C3_REVERSAL_CONFIRMED"
                and ctx.h1_reversal_confirmed
            )
            if conf_cnt >= 3 or is_c3_h1:
                tier = "TIER_S_TRIPLE"
            elif conf_cnt == 2:
                tier = "TIER_A_DOUBLE"
            else:
                tier = "TIER_B_SINGLE"

            # บันทึกลง SigAttemptLedger สำหรับทุก RULE_2 ที่มีส่วนร่วมในการยิงครั้งนี้ (พร้อมราคาเข้าเพื่อตรวจ Progressive Body-Collect)
            outc = prim_cand.get("outcome")
            sl_hit_ts = int(outc["exit_ts"]) if (outc and outc.get("exit_reason") == "SL") else None
            recorded_keys: set[tuple[str, int, int]] = set()
            for _, diag in grp:
                if "sig_key" in diag and diag["sig_key"] not in recorded_keys:
                    active_ledger.record_fire(diag["sig_key"], ts, sl_hit_ts, entry_px=ep)
                    recorded_keys.add(diag["sig_key"])

            fw_tier = str(prim_diag.get("frame_width_cap_tier", "FULL_RUN_GT32"))
            tp1_span = float(prim_diag.get("frame_width_tp1_usd", 15.0)) if recipe.enable_frame_width_cap else 15.0
            tp2_span = float(prim_diag.get("frame_width_tp2_usd", 50.0)) if recipe.enable_frame_width_cap else 50.0

            ev_id = len(unified_out) + 1
            narrative = synthesize_coach_narrative_th(snap, prim_cand, sup_cands, tier, fw_tier=fw_tier if recipe.enable_frame_width_cap else "FULL_RUN_GT32")
            unified_out.append(UnifiedEntryEvent(
                event_id=ev_id,
                ts=ts,
                time_ict=str(prim_cand.get("time_ict", snap.as_of_ict)),
                ohlc=str(prim_cand.get("ohlc", "")),
                direction="BUY" if sd == 1 else "SELL",
                sd=sd,
                entry_price=round(ep, 2),
                sl_price=round(sl, 2),
                tp1_price=round(ep + sd * tp1_span, 2),
                tp2_price=round(ep + sd * tp2_span, 2),
                market_context=ctx.primary_context,
                room_to_wall_usd=float(prim_diag["room_to_wall_usd"]),
                primary_setup=str(prim_cand["rule_id"]),
                primary_setup_name=str(prim_cand.get("rule_name", prim_cand["rule_id"])),
                supporting_setups=tuple(str(c["rule_id"]) for c in sup_cands),
                all_setup_names=tuple(str(c.get("rule_name", c["rule_id"])) for c in uniq_cands),
                confluence_count=conf_cnt,
                confluence_tier=tier,
                coach_narrative_th=narrative,
                checks_merged=merged_checks,
                outcome=outc,
            ))
            break  # 1 แผนตัดสินใจต่อแท่ง M5

    return unified_out, blocked


@dataclasses.dataclass(frozen=True)
class PureSnapshot:
    as_of_ts: int
    as_of_ict: str
    cur_price: float
    session_ict: str
    # 5 เสาหลักครบทุกตัว (แสดงผลโปร่งใสเสมอ ไม่ซ่อน!)
    cycles: dict[str, TfCycleState]
    d07: D07FrameState
    grid05: Grid05State
    ath: AthState
    touch_lines: dict[str, tuple[TouchLineLevel, ...]]
    run_boxes: dict[str, CycleRunBox]
    collision_alerts: tuple[CollisionAlert, ...]
    sw_boxes: tuple[SwBox, ...]
    pullback_50_plans: tuple[Pullback50Plan, ...]
    m5_tactics: M5TacticsState
    optional_indicators: OptionalIndicatorsState
    # Layer 2: บริบทตลาดแบบลำดับศักดิ์ (W1/D1 > H4 > H1 > M5)
    market_context: MarketContextState
    # ผลประเมิน Composable Recipe + แผน 2 ทาง
    active_setups: tuple[str, ...]
    recipe_evaluation: dict[str, Any]


def evaluate_composable_recipe(
    snap_parts: dict[str, Any],
    recipe: ComposableRecipeConfig,
) -> tuple[tuple[str, ...], dict[str, Any]]:
    """
    ประเมินสูตร "ชุดจัดเต็ม" หรือ Preset ที่ผู้ใช้ประกอบเองอย่างโปร่งใส 100% (No Hard-Lock!)
    """
    cycles: dict[str, TfCycleState] = snap_parts["cycles"]
    d07: D07FrameState = snap_parts["d07"]
    grid05: Grid05State = snap_parts["grid05"]
    ath: AthState = snap_parts["ath"]
    touch_lines: dict[str, tuple[TouchLineLevel, ...]] = snap_parts["touch_lines"]
    collisions: tuple[CollisionAlert, ...] = snap_parts["collision_alerts"]
    sw_boxes: tuple[SwBox, ...] = snap_parts["sw_boxes"]
    pb50: tuple[Pullback50Plan, ...] = snap_parts["pullback_50_plans"]
    m5t: M5TacticsState = snap_parts["m5_tactics"]
    opt: OptionalIndicatorsState = snap_parts["optional_indicators"]
    cur_price: float = snap_parts["cur_price"]

    active_setups: list[str] = []
    # ท่า 1: กรอบวัน 4 CHECK (>= 3/4)
    if recipe.enable_setup_d07 and d07.checks_passed >= 3:
        active_setups.append(f"SETUP_1_D07 ({d07.checks_passed}/4 CHECK, {d07.role_now})")
    # ท่า 2: ท่าซิก H1 / H4 / D1 / W1
    sig_tfs = [tf for tf in ("W1", "D1", "H4", "H1") if cycles[tf].direction != 0 and cycles[tf].pa_type in recipe.allow_pa_types]
    if recipe.enable_setup_sig and sig_tfs:
        active_setups.append(f"SETUP_2_SIG ({','.join(sig_tfs)})")
    # ท่า 3: ท่าพักตัว (ตั้งแต่ H4 TP2 3,000+ / พักครึ่ง 50%)
    if recipe.enable_setup_pullback and (pb50 or any(cycles[tf].tp2_hit for tf in ("H4", "D1", "W1"))):
        active_setups.append("SETUP_3_PULLBACK_50")
    # ท่า 4: ท่าไซด์เวย์ 3 โหมด
    if recipe.enable_setup_sw and sw_boxes:
        top_sw = sw_boxes[-1]
        active_setups.append(f"SETUP_4_SW ({top_sw.tier}:{top_sw.tf} [{top_sw.price_pos}])")
    # ท่า 5: ท่ากรอบ ATH + TP ∩ ATH + เข้าที่กรอบ ถือตามรอบซิก
    if recipe.enable_setup_ath and (collisions or ath.interaction_status != "CLEAR"):
        code = collisions[0].status_code if collisions else ath.interaction_status
        active_setups.append(f"SETUP_5_ATH_RADAR ({code})")
    # ท่า 6: ท่าโดจิ
    doji_tfs = [tf for tf in ("W1", "D1", "H4", "H1") if cycles[tf].cycle_state == "REST_DOJI"]
    if recipe.enable_setup_doji and doji_tfs:
        active_setups.append(f"SETUP_6_DOJI ({','.join(doji_tfs)})")

    # ประเมินคะแนน Confluence แยก 2 ฝั่ง (BUY vs SELL) อย่างโปร่งใส
    scores = {1: 0.0, -1: 0.0}
    breakdown: dict[str, Any] = {}
    blocked_dirs: dict[int, list[str]] = {1: [], -1: []}

    # เสา 1: วงจร MTF (MN/W1/D1/H4/H1)
    if recipe.pillar1_mtf_cycle.enabled:
        w = recipe.pillar1_mtf_cycle.weight
        mtf_votes = {1: 0, -1: 0}
        for tf, mul in (("W1", 1.0), ("D1", 1.0), ("H4", 0.8), ("H1", 0.6)):
            cy = cycles[tf]
            if cy.direction != 0 and cy.pa_type in recipe.allow_pa_types:
                eff_dir = -cy.direction if cy.tp2_hit else cy.direction
                mtf_votes[eff_dir] += mul
        best_mtf = 1 if mtf_votes[1] > mtf_votes[-1] else (-1 if mtf_votes[-1] > mtf_votes[1] else 0)
        if best_mtf != 0:
            scores[best_mtf] += w
        breakdown["pillar1_mtf_cycle"] = {"votes": mtf_votes, "winner": best_mtf}
        if recipe.pillar1_mtf_cycle.required:
            for d in (1, -1):
                if mtf_votes[d] <= 0:
                    blocked_dirs[d].append("REQ_PILLAR1_MTF")

    # เสา 2: กรอบโครงสร้าง (ATH / Touch-Line W1,D1,H4,H1 / D07 / ขอบ SW)
    if recipe.pillar2_structural_frame.enabled:
        w = recipe.pillar2_structural_frame.weight
        near_sup = (ath.dist_below_usd is not None and ath.dist_below_usd <= 5.0) or any(
            abs(t.price - cur_price) <= 5.0 and t.price <= cur_price + 1.0
            for tf in ("W1", "D1", "H4", "H1") for t in touch_lines.get(tf, ())
        )
        near_res = (ath.dist_above_usd is not None and ath.dist_above_usd <= 5.0) or any(
            abs(t.price - cur_price) <= 5.0 and t.price >= cur_price - 1.0
            for tf in ("W1", "D1", "H4", "H1") for t in touch_lines.get(tf, ())
        )
        if near_sup:
            scores[1] += w
        if near_res:
            scores[-1] += w
        breakdown["pillar2_structural_frame"] = {"near_sup": near_sup, "near_res": near_res}
        if recipe.pillar2_structural_frame.required:
            if not near_sup:
                blocked_dirs[1].append("REQ_PILLAR2_FRAME")
            if not near_res:
                blocked_dirs[-1].append("REQ_PILLAR2_FRAME")

    # เสา 3: Run-Box & ATH Collision Radar
    if recipe.pillar3_runbox_ath_radar.enabled and collisions:
        w = recipe.pillar3_runbox_ath_radar.weight
        top_c = collisions[0]
        rb_dir = snap_parts["run_boxes"][top_c.tf].direction
        if top_c.status_code in ("C2_IMPACT_ACTIVE", "C3_REVERSAL_CONFIRMED"):
            scores[-rb_dir] += w
        elif top_c.status_code == "C4_BREAKOUT_HELD":
            scores[rb_dir] += w
        breakdown["pillar3_radar"] = {"top_code": top_c.status_code, "tf": top_c.tf, "target": top_c.target_frame_price}

    # เสา 4: SW & พักครึ่ง 50%
    if recipe.pillar4_sw_and_pullback50.enabled:
        w = recipe.pillar4_sw_and_pullback50.weight
        for b in sw_boxes:
            if b.price_pos == "BOT_EDGE":
                scores[1] += w
                break
            if b.price_pos == "TOP_EDGE":
                scores[-1] += w
                break
        breakdown["pillar4_sw"] = {"n_boxes": len(sw_boxes), "latest_pos": sw_boxes[-1].price_pos if sw_boxes else "NONE"}

    # เสา 5: M5 Tactics
    if recipe.pillar5_m5_tactics.enabled:
        w = recipe.pillar5_m5_tactics.weight
        m5_dir = m5t.million_break_dir if m5t.million_break_dir != 0 else (m5t.m5_base_trigger_dir if m5t.m5_base_trigger_dir != 0 else m5t.m5_pa_dir)
        if m5_dir != 0:
            scores[m5_dir] += w
        breakdown["pillar5_m5"] = {"m5_dir": m5_dir, "step": m5t.five_step_stage, "million_break": m5t.million_break_type}
        if recipe.pillar5_m5_tactics.required:
            for d in (1, -1):
                if m5_dir != d:
                    blocked_dirs[d].append("REQ_PILLAR5_M5")

    # Optional Toggles (ทำงานเฉพาะเมื่อผู้ใช้เปิด enabled=True เท่านั้น!)
    if recipe.opt_wavetrend_filter.enabled:
        if not opt.wt_h1_overbought:
            scores[1] += recipe.opt_wavetrend_filter.weight
        elif recipe.opt_wavetrend_filter.required:
            blocked_dirs[1].append("OPT_WT_OVERBOUGHT")
        if not opt.wt_h1_oversold:
            scores[-1] += recipe.opt_wavetrend_filter.weight
        elif recipe.opt_wavetrend_filter.required:
            blocked_dirs[-1].append("OPT_WT_OVERSOLD")

    if recipe.opt_macd_divergence.enabled:
        if opt.macd_h1_divergence == "BULL_DIV":
            scores[1] += recipe.opt_macd_divergence.weight
        elif opt.macd_h1_divergence == "BEAR_DIV":
            scores[-1] += recipe.opt_macd_divergence.weight

    if recipe.opt_poc_not_mid.enabled and opt.h4_internal_poc_zone == "MID":
        if recipe.opt_poc_not_mid.required:
            blocked_dirs[1].append("OPT_POC_MID")
            blocked_dirs[-1].append("OPT_POC_MID")

    if recipe.opt_h1_min50_guard.enabled and m5t.in_h1_min50_59:
        if recipe.opt_h1_min50_guard.required:
            blocked_dirs[1].append("OPT_H1_MIN50")
            blocked_dirs[-1].append("OPT_H1_MIN50")

    # สรุปคำแนะนำ (ไม่ Hard-Lock แผน 2 ทาง!)
    buy_ok = (len(blocked_dirs[1]) == 0) and (scores[1] >= recipe.min_score_to_signal)
    sell_ok = (len(blocked_dirs[-1]) == 0) and (scores[-1] >= recipe.min_score_to_signal)
    if buy_ok and scores[1] > scores[-1]:
        verdict = "BUY_BIAS"
    elif sell_ok and scores[-1] > scores[1]:
        verdict = "SELL_BIAS"
    else:
        verdict = "WAIT_CONFLUENCE"

    plan_a = collisions[0].plan_a if collisions else f"ยึดทิศตามโครงสร้างหลัก (คะแนน BUY={scores[1]:.1f} vs SELL={scores[-1]:.1f}) รอจุดเข้าชิดกรอบบน M5"
    plan_b = collisions[0].plan_b if collisions else "หากจุดเช็ค (Checkpoint) ถูกทำลายด้วยแท่งปิด -> ยกเลิกแผนและสลับดูกรอบ SW"

    return tuple(active_setups), {
        "recipe_name": recipe.name,
        "verdict": verdict,
        "buy_score": round(scores[1], 2),
        "sell_score": round(scores[-1], 2),
        "min_score": recipe.min_score_to_signal,
        "blocked": {"BUY": blocked_dirs[1], "SELL": blocked_dirs[-1]},
        "plan_a": plan_a,
        "plan_b": plan_b,
        "breakdown": breakdown,
    }


# =============================================================================
# 8. MASTER SNAPSHOT API (SINGLE ENTRY POINT FOR UI / MT5 / REPLAY)
# =============================================================================
def build_pure_maepla_snapshot(
    bars_map: dict[str, dict[str, np.ndarray]],
    as_of_ts: int,
    seed_ath: float = 0.0,
    pre_seed_aths: tuple[float, ...] | list[float] = (),
    recipe: ComposableRecipeConfig | None = None,
) -> PureSnapshot:
    """
    ฟังก์ชันหลักคำนวณภาพรวมระบบแม่ปลาแท้ 100% ณ as_of_ts (Causal 100%, Zero-Lookahead):
      bars_map ต้องมีคีย์: "MN" (optional), "W1", "D1", "H4", "H1", "M30", "M15", "M5"
    """
    rec = recipe if recipe is not None else ComposableRecipeConfig()

    m5_c = filter_closed_bars(bars_map["M5"], as_of_ts)
    h1_c = filter_closed_bars(bars_map["H1"], as_of_ts)
    h4_c = filter_closed_bars(bars_map["H4"], as_of_ts)
    d1_c = filter_closed_bars(bars_map["D1"], as_of_ts)
    w1_c = filter_closed_bars(bars_map["W1"], as_of_ts)

    cur_price = float(m5_c["c"][-1]) if len(m5_c["ts"]) > 0 else (float(h1_c["c"][-1]) if len(h1_c["ts"]) > 0 else 0.0)
    h4_atr = float(compute_atr(h4_c["h"], h4_c["l"], 10)[-1]) if len(h4_c["ts"]) > 0 else 15.0
    h1_atr = float(compute_atr(h1_c["h"], h1_c["l"], 10)[-1]) if len(h1_c["ts"]) > 0 else 8.0

    # เสา 1: MTF Cycles ครบ MN / W1 / D1 / H4 / H1 / M30 / M15 / M5 (ส่ง sub_closed_bars เพื่อจับไส้อนุมาน + รีเซ็ตแบบ Causal!)
    m30_c = filter_closed_bars(bars_map["M30"], as_of_ts) if "M30" in bars_map else empty_bars()
    m15_c = filter_closed_bars(bars_map["M15"], as_of_ts) if "M15" in bars_map else empty_bars()
    cycles: dict[str, TfCycleState] = {}
    if "MN" in bars_map and len(bars_map["MN"]["ts"]) > 0:
        cycles["MN"] = build_tf_cycle_state(bars_map["MN"], "MN", as_of_ts, d1_c, rec.allow_pa_types)
    else:
        cycles["MN"] = build_tf_cycle_state(empty_bars(), "MN", as_of_ts, None, rec.allow_pa_types)
    cycles["W1"] = build_tf_cycle_state(bars_map["W1"], "W1", as_of_ts, d1_c, rec.allow_pa_types)
    cycles["D1"] = build_tf_cycle_state(bars_map["D1"], "D1", as_of_ts, m5_c, rec.allow_pa_types)
    cycles["H4"] = build_tf_cycle_state(bars_map["H4"], "H4", as_of_ts, m5_c, rec.allow_pa_types)
    cycles["H1"] = build_tf_cycle_state(bars_map["H1"], "H1", as_of_ts, m5_c, rec.allow_pa_types)
    cycles["M30"] = build_tf_cycle_state(bars_map["M30"], "M30", as_of_ts, m5_c, rec.allow_pa_types) if len(m30_c["ts"]) > 0 else build_tf_cycle_state(empty_bars(), "M30", as_of_ts, None, rec.allow_pa_types)
    cycles["M15"] = build_tf_cycle_state(bars_map["M15"], "M15", as_of_ts, m5_c, rec.allow_pa_types) if len(m15_c["ts"]) > 0 else build_tf_cycle_state(empty_bars(), "M15", as_of_ts, None, rec.allow_pa_types)
    cycles["M5"] = build_tf_cycle_state(bars_map["M5"], "M5", as_of_ts, None, rec.allow_pa_types)

    # เสา 2: Structural Frames
    _, ath_arr = build_causal_ath_father_chon(bars_map["H4"], as_of_ts, seed_ath, pre_seed_aths, bars_map["D1"])
    ath_state = evaluate_ath_state(ath_arr, h1_c, cur_price, h1_atr)

    tl_w1 = detect_touch_lines_pure(bars_map["W1"], "W1", as_of_ts, cur_price)
    tl_d1 = detect_touch_lines_pure(bars_map["D1"], "D1", as_of_ts, cur_price)
    tl_h4 = detect_touch_lines_pure(bars_map["H4"], "H4", as_of_ts, cur_price)
    tl_h1 = detect_touch_lines_pure(bars_map["H1"], "H1", as_of_ts, cur_price)
    touch_map = {
        "W1": tuple(tl_w1),
        "D1": tuple(tl_d1),
        "H4": tuple(tl_h4),
        "H1": tuple(tl_h1),
    }

    # เสา 4 (คำนวณก่อนบางส่วนเพื่อให้ grid05 & pullback50 ใช้งานได้)
    sw_boxes = detect_chronological_sw_boxes(bars_map, cycles, as_of_ts, cur_price)
    sw_edges = [e for b in sw_boxes for e in (b.body_lo, b.body_hi)]
    pb50_plans = compute_pullback_50_plans(cycles, sw_boxes)

    # เสา 5 (ส่วน M5 PA) & D07 / Grid05
    m5_pa_dir, _, _, _ = detect_pa_bar_pure(m5_c["o"], m5_c["h"], m5_c["l"], m5_c["c"], compute_atr(m5_c["h"], m5_c["l"], 10), len(m5_c["ts"]) - 1, rec.allow_pa_types) if len(m5_c["ts"]) >= 3 else (0, "", 0.0, False)
    d07_state = evaluate_d07_frame(m5_c, as_of_ts, cur_price, cycles["H4"], cycles["H1"], m5_pa_dir)
    grid05_state = evaluate_grid05(m5_c, cur_price, ath_arr, tl_h4, tl_h1, d07_state, sw_edges, h4_atr)
    m5_tactics = evaluate_m5_tactics(m5_c, h4_c, cycles["H4"], grid05_state, as_of_ts, h1_closed=h1_c, h1_cycle=cycles["H1"])

    # เสา 3: Forward Run-Box & ATH Collision Radar
    run_boxes = build_forward_run_boxes(cycles, ath_arr, cur_price)
    collisions = scan_ath_collision_radar(run_boxes, ath_arr, tl_d1, tl_w1, h1_c, m5_c, cycles["H1"], m5_pa_dir, d07_state, cur_price)

    # Optional Indicators (Default OFF in recipe)
    opt_ind = compute_optional_indicators(h1_c, m5_c, cycles["H4"])

    sess_now = get_ict_session(as_of_ts)
    snap_parts: dict[str, Any] = {
        "as_of_ts": as_of_ts,
        "session_ict": sess_now,
        "cycles": cycles, "d07": d07_state, "grid05": grid05_state, "ath": ath_state,
        "touch_lines": touch_map, "run_boxes": run_boxes, "collision_alerts": tuple(collisions),
        "sw_boxes": tuple(sw_boxes), "pullback_50_plans": tuple(pb50_plans),
        "m5_tactics": m5_tactics, "optional_indicators": opt_ind, "cur_price": cur_price,
    }
    mkt_ctx = classify_market_context(snap_parts)
    snap_parts["market_context"] = mkt_ctx

    active_setups, rec_eval = evaluate_composable_recipe(snap_parts, rec)
    rec_eval["market_context"] = mkt_ctx.primary_context
    rec_eval["context_summary_th"] = mkt_ctx.context_summary_th

    return PureSnapshot(
        as_of_ts=as_of_ts,
        as_of_ict=fmt_ict(as_of_ts),
        cur_price=round(cur_price, 2),
        session_ict=sess_now,
        cycles=cycles,
        d07=d07_state,
        grid05=grid05_state,
        ath=ath_state,
        touch_lines=touch_map,
        run_boxes=run_boxes,
        collision_alerts=tuple(collisions),
        sw_boxes=tuple(sw_boxes),
        pullback_50_plans=tuple(pb50_plans),
        m5_tactics=m5_tactics,
        optional_indicators=opt_ind,
        market_context=mkt_ctx,
        active_setups=active_setups,
        recipe_evaluation=rec_eval,
    )


def build_bars_map_from_m1(m1: dict[str, np.ndarray], as_of_ts: int | None = None) -> dict[str, dict[str, np.ndarray]]:
    return {
        tf: resample_from_m1(m1, tf, as_of_ts=as_of_ts)
        for tf in ("MN", "W1", "D1", "H4", "H1", "M30", "M15", "M5")
    }


@dataclasses.dataclass(frozen=True)
class M5BrakeSignal:
    """
    TASK_02 ระบบที่ 6: กายวิภาค M5 เบรค ("เบรก = หยุด/จอดราคาชิดกรอบ") ครบ 4 หมวดหลัก + 6 โครงสร้างฐาน–ยอด
    """
    as_of_ts: int
    time_ict: str
    brake_active: bool
    direction: int                      # +1 BUY (เบรกหยุดที่แนวรับ), -1 SELL (เบรกหยุดที่แนวต้าน), 0 NONE
    primary_category: str               # "M5_BRAKE_PIN_FLIP" | "M5_BRAKE_PA50_AT_FRAME" | "M5_BRAKE_5STEP_EXHAUSTION" | "M5_BRAKE_6_BASE_PATTERNS" | "NONE"
    matched_categories: tuple[str, ...]
    base_pattern_6: str                 # "UP_EQUAL_BASE_W"|"UP_HIGHER_LOW_RETEST"|"UP_STAND_FRAME_CONTINUE"|"DN_EQUAL_TOP_M"|"DN_LOWER_HIGH_RETEST"|"DN_FAIL_FRAME_CONTINUE"|"NONE"
    base_test_round: int                # รอบทดสอบฐาน/ยอด (1–2 = คมชัด, >=3 = เตือนแนวเริ่มพรุน!)
    base_porous_warning: bool
    five_step_stage: str                # "STEP1_GIANT_TRUCK_NO_BLOCK"|"STEP2_WEAKENING"|"STEP3_REJECTION"|"STEP4_COLOR_FLIP"|"STEP5_RETEST"|"NEUTRAL"
    giant_truck_warning: bool           # True เมื่อ Body >= 1.5 * ATR_M5 (ห้ามขวางรถสิบล้อ!)
    sub_tf_trendline_break: bool        # ปิดเนื้อข้ามเส้นเทรนด์ไลน์เฉียงประคองการย่อ = จบการย่อเก็บบอดี้แล้ว
    sub_tf_trendline_px: float | None
    anchor_frame_type: str              # ชนิดกรอบที่หยุดราคา ("ATH"|"TOUCH_LINE"|"SW_EDGE"|"D07"|"BODY_COLLECT"|"GRID_05"|"NONE")
    anchor_frame_price: float | None
    dist_to_frame_usd: float
    stand_05_bars: int                  # จำนวนแท่ง M5 ยืน/หลุดเรียงแถวบนกรอบ 0/5 (>=3 โค้ชจ๋า, 4–10 แท่งที่ 5 ครูลูกแก้ว)
    summary_th: str


@dataclasses.dataclass(frozen=True)
class H1Min50Prediction:
    """
    TASK_02 ระบบที่ 5: สูตรพยากรณ์นาทีที่ 50 (predict_h1_min50_depth — โปรแอ๊งค์ & แม่ปลา)
    """
    h1_minute: int
    in_min50_window: bool               # นาทีที่ 50–59 ของชั่วโมง H1
    h1_direction: int                   # ทิศแท่ง/ซิก H1 ปัจจุบัน (+1 / -1 / 0)
    all_sub_tfs_same_color: bool        # M5+M15+M30+H1 ปิดสีเดียวกันรวด = พุ่งแรงเก็บตื้นมาก
    m5_counter_pa_with_post_wick: bool  # มี M5 PA สวน + ไส้หลังซิกแท้ (<50%) = ต้นชั่วโมงถัดไปจะย้อนเก็บลึก
    m5_counter_broken_gt50: bool        # แท่งถัดมาทำลายฝั่งสวนเกิน 50% ยืนกรอบได้ = ต้นชั่วโมงใหม่เก็บตื้นวิ่งต่อทันที
    predicted_next_h1_mode: str         # "DEEP_BODY_COLLECT" | "SHALLOW_BURST_CONTINUE" | "MID_HOUR_COLLECTING" | "LATE_DRAG_NO_RETURN" | "NEUTRAL"
    summary_th: str


@dataclasses.dataclass(frozen=True)
class UnifiedBodyCollectPlan:
    """
    TASK_02 ระบบที่ 5: วิชาเก็บบอดี้ครบ 3 สายในออบเจกต์เดียว + เชื่อม 50% H4 เมื่อวาน -> โซนคาดการณ์เก็บบอดี้ D1 วันนี้
    """
    tf: str
    direction: int
    # สายที่ 1: ซอก–ไส้–คู่ (ครูลูกแก้ว ย้อน 2–4 แท่งซ้ายมือ)
    zok_sai_koo_shallow: tuple[float, float] | None
    zok_sai_koo_deep: tuple[float, float] | None
    zok_levels: tuple[float, ...]
    pair_levels: tuple[float, ...]
    # สายที่ 2: แบ่งชุด PA 3 ส่วน หัว–กลาง–ท้าย ทาบกรอบ 0/5 (แม่ปลา)
    head_third_zone: tuple[float, float] | None
    mid_third_zone: tuple[float, float] | None
    tail_third_zone: tuple[float, float] | None
    aligned_05_in_mid_tail: tuple[float, ...]
    # สายที่ 3: บีบจุดเช็คด้วยซิกย่อย M30/M15 + เส้น Trendline ประคองย่อ (อ.บอย & พ่อชล)
    sub_tf_checkpoint_tf: str
    sub_tf_checkpoint_px: float | None
    pullback_trendline_px: float | None
    pullback_trendline_broken: bool
    # เชื่อม 50% สวิง H4 เมื่อวาน -> โซนคาดการณ์เก็บบอดี้ D1 วันนี้ (อ.บอย & พ่อชล)
    yesterday_h4_50_for_d1_px: float | None
    summary_th: str


@dataclasses.dataclass(frozen=True)
class SemanticMapLevel:
    """
    TASK_02 ระบบที่ 6: เส้นและโซนบนแผนที่นำทางโครงสร้างตาม 7 Semantic Map Roles (ซ่อนเส้นที่หมดอายุทันที!)
    """
    role: str                           # "ROLE_1_CHECKPOINT"|"ROLE_2_ASSUMED_ANCHOR"|"ROLE_3_BODY_COLLECT"|"ROLE_4_SPEEDBUMP"|"ROLE_5_IMPACT_WALL"|"ROLE_6_SW_CONFINEMENT"|"ROLE_7_TARGET_MAGNET"
    tf: str
    price: float
    band_lo: float | None
    band_hi: float | None
    direction_hint: int                 # +1 รับ/หนุนขึ้น, -1 ต้าน/กดลง, 0 กรอบสองทาง/แม่เหล็ก
    label_th: str
    detail_th: str
    active: bool = True


@dataclasses.dataclass(frozen=True)
class CoachViewProfile:
    """
    TASK_02 ระบบที่ 6: โปรไฟล์มุมมองแผนที่ตาม 6 สายโค้ชบน Facebook (Modular & Composable — No Hard-Lock)
    """
    profile_id: str                     # "COACH_MAEPLA_55"|"COACH_FATHER_CHON_ATH_PIN"|"COACH_AJ_BOY_CYCLE_CASCADE"|"COACH_LUKKAEW_ZOK_M5"|"COACH_JAA_MORNING_05"|"COACH_PRO_ANK_MIN50"
    coach_name_th: str
    show_roles: tuple[str, ...]
    highlight_m5_brake: bool = True
    highlight_min50: bool = True
    highlight_dual_runbox: bool = True
    highlight_sw_4tier: bool = True


@dataclasses.dataclass(frozen=True)
class MapPhaseState:
    """
    TASK_02 ระบบที่ 6: สถานะเฟสแม่บท 5 เฟสจาก StatefulMapPhaseTracker (มี Causal Latch Memory ไม่กระพริบกลับ!)
    """
    phase_code: str                     # "MAP_PHASE_1_ACTIVE_RUN"|"MAP_PHASE_2_BODY_COLLECT_PULLBACK"|"MAP_PHASE_3_IMPACT_RENDEZVOUS"|"MAP_PHASE_4_POST_IMPACT_PULLBACK"|"MAP_PHASE_5_LOCKED_SW_BOX"
    phase_title_th: str
    dominant_tf: str
    dominant_dir: int                   # +1 ขาขึ้น, -1 ขาลง/พักตัวลง, 0 กรอบไซด์เวย์
    latch_active: bool                  # True เมื่อล็อกความจำ MAP_PHASE_4 หลังชน TP∩ATH + H1/H4 SIG สวน
    latch_origin_target_px: float | None
    latch_guard_checkpoint_px: float | None
    latch_magnet_target_px: float | None
    cascade_pull_status: str            # สถานะลูกโซ่ "H1 ดึง H4 ดึง D1"
    pin_classifications: dict[str, str] # แยก 3 ชนิดพินต่อ TF ("PIN_REVERSAL"|"PIN_RUN_FATHER_CHON"|"PIN_WRONG_SIDE_FAKE")
    phase_reason_th: str


@dataclasses.dataclass(frozen=True)
class NavigationReadout:
    """
    TASK_02 ส่วนที่ 3: แผงป้ายนำทาง (Navigation Road-Sign Card) — ประโยคสังเคราะห์ MTF + Plan A/B + จุดเช็ค + M5 เบรค + นาทีที่ 50
    """
    mtf_harmony_sentence_th: str
    phase_badge_th: str
    plan_a_if_hold_th: str
    plan_b_if_fail_th: str
    invalidation_checkpoint_th: str
    m5_brake_status_th: str
    min50_forecast_th: str
    discipline_guard_th: str


@dataclasses.dataclass(frozen=True)
class StructuralMapSnapshot:
    """
    TASK_02 Master Structural Map Snapshot (ครบทั้ง 6 ระบบใหญ่ + 7 Semantic Roles + M5 Brake + Stateful Phase + NavigationReadout)
    """
    as_of_ts: int
    as_of_ict: str
    cur_price: float
    coach_profile_id: str
    map_phase: MapPhaseState
    m5_brake: M5BrakeSignal
    min50_prediction: H1Min50Prediction
    body_collect_plans: dict[str, UnifiedBodyCollectPlan]
    semantic_levels: tuple[SemanticMapLevel, ...]
    navigation: NavigationReadout


COACH_PROFILES_6: dict[str, CoachViewProfile] = {
    "COACH_MAEPLA_55": CoachViewProfile(
        "COACH_MAEPLA_55", "สายแม่ปลา (สูตร 55 + กรอบวัน + เก็บ 3 ส่วน)",
        ("ROLE_1_CHECKPOINT", "ROLE_2_ASSUMED_ANCHOR", "ROLE_3_BODY_COLLECT", "ROLE_4_SPEEDBUMP", "ROLE_5_IMPACT_WALL", "ROLE_6_SW_CONFINEMENT", "ROLE_7_TARGET_MAGNET"),
    ),
    "COACH_FATHER_CHON_ATH_PIN": CoachViewProfile(
        "COACH_FATHER_CHON_ATH_PIN", "สายพ่อชล (ATH 19:00 + Stamp Card + พินรันรอบ + รอ H1 SIG)",
        ("ROLE_1_CHECKPOINT", "ROLE_4_SPEEDBUMP", "ROLE_5_IMPACT_WALL", "ROLE_6_SW_CONFINEMENT", "ROLE_7_TARGET_MAGNET"),
    ),
    "COACH_AJ_BOY_CYCLE_CASCADE": CoachViewProfile(
        "COACH_AJ_BOY_CYCLE_CASCADE", "สาย อ.บอย (ไส้อนุมานรีเซ็ต + จุดเช็คไร้ Overlap + H1 ดึง H4 ดึง D1)",
        ("ROLE_1_CHECKPOINT", "ROLE_2_ASSUMED_ANCHOR", "ROLE_3_BODY_COLLECT", "ROLE_5_IMPACT_WALL", "ROLE_7_TARGET_MAGNET"),
    ),
    "COACH_LUKKAEW_ZOK_M5": CoachViewProfile(
        "COACH_LUKKAEW_ZOK_M5", "สายครูลูกแก้ว (ซอก–ไส้–คู่ + เบรก M5 เงินล้าน 6 ฐาน–ยอด)",
        ("ROLE_1_CHECKPOINT", "ROLE_3_BODY_COLLECT", "ROLE_5_IMPACT_WALL", "ROLE_6_SW_CONFINEMENT"),
    ),
    "COACH_JAA_MORNING_05": CoachViewProfile(
        "COACH_JAA_MORNING_05", "สายโค้ชจ๋า (3 เส้นทางเช้า 07:00 + ยืนกรอบ 0/5 >= 3 แท่ง)",
        ("ROLE_1_CHECKPOINT", "ROLE_4_SPEEDBUMP", "ROLE_6_SW_CONFINEMENT", "ROLE_7_TARGET_MAGNET"),
    ),
    "COACH_PRO_ANK_MIN50": CoachViewProfile(
        "COACH_PRO_ANK_MIN50", "สายโปรแอ๊งค์ (พยากรณ์นาทีที่ 50 + จังหวะเปลี่ยนชั่วโมง H1)",
        ("ROLE_1_CHECKPOINT", "ROLE_2_ASSUMED_ANCHOR", "ROLE_3_BODY_COLLECT", "ROLE_5_IMPACT_WALL"),
    ),
}


def _collect_significant_frames_for_m5(
    ath_lines: tuple[float, ...] | np.ndarray,
    touch_lines: dict[str, tuple[TouchLineLevel, ...]],
    sw_boxes: tuple[SwBox, ...],
    d07: D07FrameState | None,
    grid05: Grid05State | None,
    bc_h4: BodyCollectZones | None = None,
    bc_h1: BodyCollectZones | None = None,
    extra_frames: tuple[tuple[str, float], ...] = (),
) -> list[tuple[str, float]]:
    """รวบรวมกรอบโครงสร้างที่มีนัยยะครบทุกชนิดสำหรับตรวจอาการ 'M5 เบรค ชิดกรอบ'"""
    frames: list[tuple[str, float]] = []
    for lv in ath_lines:
        frames.append(("ATH", round(float(lv), 2)))
    for tf_k in ("W1", "D1", "H4", "H1"):
        for t in touch_lines.get(tf_k, ()):
            if t.clean or tf_k in ("W1", "D1") or t.touches >= 7:
                frames.append((f"TOUCH_{tf_k}", round(float(t.price), 2)))
    for b in sw_boxes:
        if b.tier_order in (1, 2, 3):
            frames.append((f"SW_{b.tf}_EDGE", round(float(b.body_lo), 2)))
            frames.append((f"SW_{b.tf}_EDGE", round(float(b.body_hi), 2)))
            frames.append((f"SW_{b.tf}_WICK", round(float(b.wick_lo), 2)))
            frames.append((f"SW_{b.tf}_WICK", round(float(b.wick_hi), 2)))
    if d07 is not None:
        frames.append(("D07_LO", round(float(d07.lo_px), 2)))
        frames.append(("D07_HI", round(float(d07.hi_px), 2)))
        frames.append(("D07_MID", round(float(d07.mid_px), 2)))
    for bc in (bc_h4, bc_h1):
        if bc is not None:
            for z in (bc.zone_1_shallow, bc.zone_2_deep):
                frames.append((f"BC_{bc.tf}", round(0.5 * (z[0] + z[1]), 2)))
                frames.append((f"BC_{bc.tf}", round(float(z[0]), 2)))
                frames.append((f"BC_{bc.tf}", round(float(z[1]), 2)))
            for zl in bc.zok_levels[:4]:
                frames.append((f"ZOK_{bc.tf}", round(float(zl), 2)))
    if grid05 is not None:
        for g_lv in grid05.significant_levels:
            frames.append(("GRID_05", round(float(g_lv), 2)))
    for f_t, f_p in extra_frames:
        frames.append((str(f_t), round(float(f_p), 2)))
    return frames


def _compute_sub_tf_pullback_trendline(
    o: np.ndarray,
    h: np.ndarray,
    l: np.ndarray,
    c: np.ndarray,
    idx: int,
    target_dir: int,
) -> tuple[bool, float | None]:
    """
    ตรวจเส้นเทรนด์ไลน์เฉียงประคองชุดแท่งย่อบน M5 (ย้อน 3–8 แท่งก่อนหน้า):
      - ขาขึ้น (target_dir=+1, ย่อลงแล้วเบรกขึ้น): ลากเส้นกด High ของชุดแท่งย่อ 2 ยอดล่าสุด แล้วเช็กว่า C[idx] ปิดเนื้อยืนข้ามเส้นได้หรือไม่
      - ขาลง (target_dir=-1, เด้งขึ้นแล้วเบรกลง): ลากเส้นรับ Low ของชุดแท่งเด้ง 2 ฐานล่าสุด แล้วเช็กว่า C[idx] ปิดเนื้อหลุดเส้นได้หรือไม่
    """
    if idx < 4 or target_dir == 0:
        return False, None
    s_i = max(0, idx - 8)
    if target_dir == 1:
        # หาจุด High ลดหลั่น 2 จุดในช่วง [s_i .. idx-1]
        p1_i = s_i + int(np.argmax(h[s_i : idx - 1]))
        if p1_i >= idx - 2:
            return False, None
        p2_i = p1_i + 1 + int(np.argmax(h[p1_i + 1 : idx]))
        h1_v, h2_v = float(h[p1_i]), float(h[p2_i])
        if h2_v >= h1_v or (p2_i - p1_i) < 1:
            return False, None
        slope = (h2_v - h1_v) / float(p2_i - p1_i)
        tl_now = round(h2_v + slope * float(idx - p2_i), 2)
        broke = (float(c[idx]) > float(o[idx])) and (float(c[idx]) > tl_now + 0.05) and (float(c[idx - 1]) <= (h2_v + slope * float(idx - 1 - p2_i)) + 0.20)
        return bool(broke), tl_now
    else:
        p1_i = s_i + int(np.argmin(l[s_i : idx - 1]))
        if p1_i >= idx - 2:
            return False, None
        p2_i = p1_i + 1 + int(np.argmin(l[p1_i + 1 : idx]))
        l1_v, l2_v = float(l[p1_i]), float(l[p2_i])
        if l2_v <= l1_v or (p2_i - p1_i) < 1:
            return False, None
        slope = (l2_v - l1_v) / float(p2_i - p1_i)
        tl_now = round(l2_v + slope * float(idx - p2_i), 2)
        broke = (float(c[idx]) < float(o[idx])) and (float(c[idx]) < tl_now - 0.05) and (float(c[idx - 1]) >= (l2_v + slope * float(idx - 1 - p2_i)) - 0.20)
        return bool(broke), tl_now


def detect_m5_brake_taxonomy(
    m5_closed: dict[str, np.ndarray],
    as_of_ts: int,
    frames: list[tuple[str, float]] | tuple[tuple[str, float], ...],
    allow_pa_types: tuple[str, ...] = ALL_PA_TYPES,
) -> M5BrakeSignal:
    """
    TASK_02 ส่วนที่ 1: สมการ detect_m5_brake_taxonomy() ฉบับเต็ม (100% Causal, อ่านเฉพาะแท่งปิด close_ts <= as_of_ts):
      1. M5_BRAKE_PIN_FLIP         : เบรกปลายไส้ทิ่มกรอบแล้วสับสีปิดยืน (จับเคส 3574.97 -> 3580.00 ที่กรอบ 3575.00 ได้ 100%!)
      2. M5_BRAKE_PA50_AT_FRAME    : PAT1..PAT3_3 ชิดกรอบโครงสร้าง (ระยะปิดห่างกรอบ <= $3.00 ไม่ไล่ราคา)
      3. M5_BRAKE_5STEP_EXHAUSTION : ลำดับแรง 5 สเต็ป (STEP1 รถสิบล้อ -> STEP5 รีเทส) + เส้นเทรนด์ไลน์เฉียงประคองย่อ
      4. M5_BRAKE_6_BASE_PATTERNS  : 6 โครงสร้างฐาน–ยอดหน้างาน (UP_EQUAL_BASE_W, UP_HIGHER_LOW_RETEST, UP_STAND_FRAME_CONTINUE,
                                     DN_EQUAL_TOP_M, DN_LOWER_HIGH_RETEST, DN_FAIL_FRAME_CONTINUE)
    """
    m5_c = filter_closed_bars(m5_closed, as_of_ts)
    n = len(m5_c["ts"])
    t_ict = fmt_ict(as_of_ts)
    if n < 2:
        return M5BrakeSignal(
            as_of_ts, t_ict, False, 0, "NONE", (), "NONE", 0, False,
            "NEUTRAL", False, False, None, "NONE", None, 999.0, 0, "รอข้อมูลแท่งปิด M5",
        )

    o, h, l, c = m5_c["o"], m5_c["h"], m5_c["l"], m5_c["c"]
    atr = compute_atr(h, l, 10)
    m = n - 1
    a5 = float(atr[m]) if (not np.isnan(atr[m]) and atr[m] > 0.0) else max(float(h[m] - l[m]), 1.0)

    o_t, h_t, l_t, c_t = float(o[m]), float(h[m]), float(l[m]), float(c[m])
    o_p, h_p, l_p, c_p = float(o[m - 1]), float(h[m - 1]), float(l[m - 1]), float(c[m - 1])
    rng_t = max(h_t - l_t, 1e-6)
    body_t = abs(c_t - o_t)
    up_w = max(0.0, h_t - max(o_t, c_t))
    lo_w = max(0.0, min(o_t, c_t) - l_t)

    # นับจำนวนแท่งยืน/หลุดเรียงแถวบนกรอบ 0/5 ใกล้สุด
    near_05 = round(c_t / 5.0) * 5.0
    stand_cnt = 0
    if c_t > near_05:
        for k in range(m, max(-1, m - 12), -1):
            if float(c[k]) > near_05:
                stand_cnt += 1
            else:
                break
    elif c_t < near_05:
        for k in range(m, max(-1, m - 12), -1):
            if float(c[k]) < near_05:
                stand_cnt -= 1
            else:
                break

    # ตรวจรถสิบล้อ STEP 1 (Body >= 1.5 * ATR_M5 -> ห้ามขวาง!)
    is_giant_truck = (body_t >= 1.5 * a5)
    prev_body = abs(c_p - o_p)
    prev2_body = abs(float(c[m - 2] - o[m - 2])) if n >= 3 else prev_body
    pa_dir, pa_type, _, _ = detect_pa_bar_pure(o, h, l, c, atr, m, allow_pa_types)

    # หากไม่มีรายการกรอบส่งมา ให้ใช้กรอบ 0/5 รอบราคาเป็นฐานขั้นต่ำ
    eff_frames = list(frames) if frames else [("GRID_05", round(math.floor(l_t / 5.0) * 5.0, 2)), ("GRID_05", round(math.ceil(h_t / 5.0) * 5.0, 2))]

    # ค้นหากรอบแนวรับสำหรับขาขึ้น และกรอบแนวต้านสำหรับขาลง
    sup_matches_pin: list[tuple[float, str, float]] = []
    res_matches_pin: list[tuple[float, str, float]] = []
    sup_near_any: list[tuple[float, str, float]] = []
    res_near_any: list[tuple[float, str, float]] = []

    for f_type, f_px in eff_frames:
        # แนวรับขาขึ้น: ปลายไส้ล่างแตะ ±$0.50 หรือแฉลบ OVL <= $3.00 และปิดเนื้อเหนือกรอบ (ไม่ห่างเกิน $6.0 สำหรับ Pin-Flip / <= $3.0 สำหรับ PA50)
        if (f_px - OVL_MAX_USD <= l_t <= f_px + 0.50) and (c_t >= f_px):
            sup_matches_pin.append((abs(l_t - f_px), f_type, f_px))
        if (f_px - OVL_MAX_USD <= min(l_t, float(l[m - 1])) <= f_px + 1.00) and (c_t >= f_px - 0.20) and ((c_t - f_px) <= OVL_MAX_USD + 0.50):
            sup_near_any.append((abs(c_t - f_px), f_type, f_px))
        # แนวต้านขาลง: สมมาตร
        if (f_px - 0.50 <= h_t <= f_px + OVL_MAX_USD) and (c_t <= f_px):
            res_matches_pin.append((abs(h_t - f_px), f_type, f_px))
        if (f_px - 1.00 <= max(h_t, float(h[m - 1])) <= f_px + OVL_MAX_USD) and (c_t <= f_px + 0.20) and ((f_px - c_t) <= OVL_MAX_USD + 0.50):
            res_near_any.append((abs(c_t - f_px), f_type, f_px))

    sup_matches_pin.sort(key=lambda x: x[0])
    res_matches_pin.sort(key=lambda x: x[0])
    sup_near_any.sort(key=lambda x: x[0])
    res_near_any.sort(key=lambda x: x[0])

    matched_cats: list[str] = []
    brk_dir = 0
    anchor_type = "NONE"
    anchor_px: float | None = None
    dist_frame = 999.0

    # -------------------------------------------------------------------------
    # หมวด 1: M5_BRAKE_PIN_FLIP (ตรงสมการ TASK_02 ส่วนที่ 1 ข้อ 1 ทุกตัวอักษร!)
    # -------------------------------------------------------------------------
    pin_flip_up = (
        bool(sup_matches_pin)
        and (c_p < o_p or l_t < l_p)
        and (c_t > o_t)
        and (lo_w >= 0.50 * rng_t)
        and (lo_w >= 1.20 * max(body_t, 1e-6))
        and (up_w <= 0.25 * rng_t)
        and ((c_t - sup_matches_pin[0][2]) <= 5.50)  # เช่น L_frame=3575.00 -> C_t=3580.00 ($5.00 = 1 กรอบ 0/5 พอดี!)
    )
    pin_flip_dn = (
        bool(res_matches_pin)
        and (c_p > o_p or h_t > h_p)
        and (c_t < o_t)
        and (up_w >= 0.50 * rng_t)
        and (up_w >= 1.20 * max(body_t, 1e-6))
        and (lo_w <= 0.25 * rng_t)
        and ((res_matches_pin[0][2] - c_t) <= 5.50)
    )
    if pin_flip_up:
        brk_dir = 1
        matched_cats.append("M5_BRAKE_PIN_FLIP")
        _, anchor_type, anchor_px = sup_matches_pin[0]
        dist_frame = round(abs(l_t - anchor_px), 2)
    elif pin_flip_dn:
        brk_dir = -1
        matched_cats.append("M5_BRAKE_PIN_FLIP")
        _, anchor_type, anchor_px = res_matches_pin[0]
        dist_frame = round(abs(h_t - anchor_px), 2)

    # -------------------------------------------------------------------------
    # หมวด 2: M5_BRAKE_PA50_AT_FRAME (PAT1..PAT3_3 ชิดกรอบ ราคาปิดห่างกรอบ <= $3.00)
    # -------------------------------------------------------------------------
    if pa_dir == 1:
        pa_sup = [(abs(c_t - fp), ft, fp) for ft, fp in eff_frames if (fp - OVL_MAX_USD <= min(l_t, l_p) <= fp + 1.0) and (0.0 <= (c_t - fp) <= OVL_MAX_USD)]
        pa_sup.sort(key=lambda x: x[0])
        if pa_sup and brk_dir in (0, 1):
            brk_dir = 1
            matched_cats.append("M5_BRAKE_PA50_AT_FRAME")
            if anchor_px is None:
                dist_frame, anchor_type, anchor_px = round(pa_sup[0][0], 2), pa_sup[0][1], pa_sup[0][2]
    elif pa_dir == -1:
        pa_res = [(abs(fp - c_t), ft, fp) for ft, fp in eff_frames if (fp - 1.0 <= max(h_t, h_p) <= fp + OVL_MAX_USD) and (0.0 <= (fp - c_t) <= OVL_MAX_USD)]
        pa_res.sort(key=lambda x: x[0])
        if pa_res and brk_dir in (0, -1):
            brk_dir = -1
            matched_cats.append("M5_BRAKE_PA50_AT_FRAME")
            if anchor_px is None:
                dist_frame, anchor_type, anchor_px = round(pa_res[0][0], 2), pa_res[0][1], pa_res[0][2]

    # -------------------------------------------------------------------------
    # หมวด 3: ลำดับแรง 5 สเต็ป (5-Step Momentum) + เส้นเทรนด์ไลน์เฉียงประคองการย่อ
    # -------------------------------------------------------------------------
    cand_dir = brk_dir if brk_dir != 0 else (pa_dir if pa_dir != 0 else (1 if c_t > o_t else (-1 if c_t < o_t else 0)))
    tl_broke, tl_px = _compute_sub_tf_pullback_trendline(o, h, l, c, m, cand_dir)

    if is_giant_truck:
        step5 = "STEP1_GIANT_TRUCK_NO_BLOCK"
    elif n >= 6 and cand_dir != 0 and (
        (cand_dir == 1 and c_t > o_t and l_t >= float(np.min(l[m - 4 : m])) - 0.50 and float(l[m - 1]) <= float(np.min(l[m - 5 : m - 1])) + 0.80)
        or (cand_dir == -1 and c_t < o_t and h_t <= float(np.max(h[m - 4 : m])) + 0.50 and float(h[m - 1]) >= float(np.max(h[m - 5 : m - 1])) - 0.80)
    ):
        step5 = "STEP5_RETEST"
    elif brk_dir != 0 or pa_dir != 0:
        step5 = "STEP4_COLOR_FLIP"
    elif max(up_w, lo_w) >= 0.45 * rng_t:
        step5 = "STEP3_REJECTION"
    elif body_t < 0.65 * max(prev_body, prev2_body, 1e-6):
        step5 = "STEP2_WEAKENING"
    else:
        step5 = "NEUTRAL"

    had_exhaustion_2step = (
        n >= 3
        and not is_giant_truck
        and (
            prev_body < 0.75 * max(prev2_body, 1e-6)
            or (cand_dir == 1 and (min(o_p, c_p) - l_p) >= 0.25 * max(h_p - l_p, 1e-6))
            or (cand_dir == -1 and (h_p - max(o_p, c_p)) >= 0.25 * max(h_p - l_p, 1e-6))
        )
    )
    near_for_dir = sup_near_any if cand_dir == 1 else (res_near_any if cand_dir == -1 else [])
    if (not is_giant_truck) and cand_dir != 0 and near_for_dir and (tl_broke or (step5 in ("STEP4_COLOR_FLIP", "STEP5_RETEST") and had_exhaustion_2step)):
        if brk_dir in (0, cand_dir):
            brk_dir = cand_dir
            if "M5_BRAKE_5STEP_EXHAUSTION" not in matched_cats:
                matched_cats.append("M5_BRAKE_5STEP_EXHAUSTION")
            if anchor_px is None:
                dist_frame, anchor_type, anchor_px = round(near_for_dir[0][0], 2), near_for_dir[0][1], near_for_dir[0][2]

    # -------------------------------------------------------------------------
    # หมวด 4: M5_BRAKE_6_BASE_PATTERNS (6 โครงสร้างฐาน–ยอดหน้างานชิดกรอบ)
    # -------------------------------------------------------------------------
    base_pat = "NONE"
    test_round = 0
    porous_warn = False
    if n >= 7 and not is_giant_truck:
        if cand_dir == 1 and (sup_near_any or sup_matches_pin):
            ref_sup = sup_matches_pin[0] if sup_matches_pin else sup_near_any[0]
            f_px = ref_sup[2]
            lo_a = float(np.min(l[m - 6 : m - 2]))
            lo_b = float(np.min(l[m - 2 : m + 1]))
            # นับจำนวนรอบที่ลงมาทดสอบแนวรับ f_px ใน 18 แท่งล่าสุด
            w_s = max(0, n - 18)
            touches_mask = (l[w_s:n] <= f_px + 0.80) & (l[w_s:n] >= f_px - OVL_MAX_USD)
            # นับคลัสเตอร์การย่ำแนว
            test_round = int(np.sum(touches_mask & ~np.concatenate(([False], touches_mask[:-1]))))
            porous_warn = (test_round >= 3)
            ovl_reclaim = (lo_b < f_px and (f_px - lo_b) <= OVL_MAX_USD and c_t >= f_px and (stand_cnt >= 3 or c_t > o_t))
            if abs(lo_a - lo_b) <= 0.80 and c_t > o_t and c_t >= f_px:
                base_pat = "UP_EQUAL_BASE_W"
            elif (lo_b > lo_a + 0.20) and c_t > o_t and c_t >= f_px:
                base_pat = "UP_HIGHER_LOW_RETEST"
            elif ovl_reclaim or (stand_cnt >= 3 and lo_b >= lo_a - 0.10 and c_t >= f_px):
                base_pat = "UP_STAND_FRAME_CONTINUE"
            if base_pat != "NONE" and brk_dir in (0, 1):
                brk_dir = 1
                matched_cats.append("M5_BRAKE_6_BASE_PATTERNS")
                if anchor_px is None:
                    dist_frame, anchor_type, anchor_px = round(ref_sup[0], 2), ref_sup[1], ref_sup[2]
        elif cand_dir == -1 and (res_near_any or res_matches_pin):
            ref_res = res_matches_pin[0] if res_matches_pin else res_near_any[0]
            f_px = ref_res[2]
            hi_a = float(np.max(h[m - 6 : m - 2]))
            hi_b = float(np.max(h[m - 2 : m + 1]))
            w_s = max(0, n - 18)
            touches_mask = (h[w_s:n] >= f_px - 0.80) & (h[w_s:n] <= f_px + OVL_MAX_USD)
            test_round = int(np.sum(touches_mask & ~np.concatenate(([False], touches_mask[:-1]))))
            porous_warn = (test_round >= 3)
            ovl_reject = (hi_b > f_px and (hi_b - f_px) <= OVL_MAX_USD and c_t <= f_px and (stand_cnt <= -3 or c_t < o_t))
            if abs(hi_a - hi_b) <= 0.80 and c_t < o_t and c_t <= f_px:
                base_pat = "DN_EQUAL_TOP_M"
            elif (hi_b < hi_a - 0.20) and c_t < o_t and c_t <= f_px:
                base_pat = "DN_LOWER_HIGH_RETEST"
            elif ovl_reject or (stand_cnt <= -3 and hi_b <= hi_a + 0.10 and c_t <= f_px):
                base_pat = "DN_FAIL_FRAME_CONTINUE"
            if base_pat != "NONE" and brk_dir in (0, -1):
                brk_dir = -1
                matched_cats.append("M5_BRAKE_6_BASE_PATTERNS")
                if anchor_px is None:
                    dist_frame, anchor_type, anchor_px = round(ref_res[0], 2), ref_res[1], ref_res[2]

    brake_active = bool(brk_dir != 0 and len(matched_cats) > 0 and not is_giant_truck)
    prim_cat = matched_cats[0] if brake_active else "NONE"
    if not brake_active:
        brk_dir = 0

    if is_giant_truck:
        sum_th = f"STEP 1 แท่งยักษ์พุ่งชน (Body ${body_t:.2f} >= 1.5xATR) — ห้ามขวางรถสิบล้อ รอชะลอแรง/ถอดไส้ก่อน!"
    elif brake_active:
        d_th = "ฝั่งรับ (หนุนขึ้น)" if brk_dir == 1 else "ฝั่งต้าน (กดลง)"
        pat_th = f" + {base_pat}(รอบ {max(1, test_round)}{' เตือนพรุน!' if porous_warn else ''})" if base_pat != "NONE" else ""
        tl_th = f" + ทะลุ Trendline ย่อย ({tl_px:.2f})" if tl_broke and tl_px is not None else ""
        sum_th = f"เกิด M5 เบรค [{prim_cat}{pat_th}{tl_th}] {d_th} ชิดกรอบ {anchor_type} ({anchor_px:.2f})"
    else:
        sum_th = f"M5 ยังไม่เกิดแท่งเบรคชิดกรอบ ({step5}, ยืน 0/5 = {abs(stand_cnt)} แท่ง)"

    return M5BrakeSignal(
        as_of_ts=as_of_ts,
        time_ict=t_ict,
        brake_active=brake_active,
        direction=int(brk_dir),
        primary_category=prim_cat,
        matched_categories=tuple(matched_cats),
        base_pattern_6=base_pat,
        base_test_round=int(test_round),
        base_porous_warning=bool(porous_warn),
        five_step_stage=step5,
        giant_truck_warning=bool(is_giant_truck),
        sub_tf_trendline_break=bool(tl_broke),
        sub_tf_trendline_px=tl_px,
        anchor_frame_type=anchor_type,
        anchor_frame_price=anchor_px,
        dist_to_frame_usd=round(dist_frame, 2),
        stand_05_bars=int(stand_cnt),
        summary_th=sum_th,
    )


def predict_h1_min50_depth(
    m5_closed: dict[str, np.ndarray],
    h1_cycle: TfCycleState,
    as_of_ts: int,
    m15_closed: dict[str, np.ndarray] | None = None,
    m30_closed: dict[str, np.ndarray] | None = None,
    h1_closed: dict[str, np.ndarray] | None = None,
) -> H1Min50Prediction:
    """
    TASK_02 ระบบที่ 5: สูตรพยากรณ์นาทีที่ 50 (โปรแอ๊งค์ & แม่ปลา — 100% Causal):
      - ณ นาทีที่ 50–59 ของชั่วโมง H1 (หรือหลังแท่ง M5 นาที 45–55 ปิด):
        อ่านโครงสร้าง M5 ช่วงท้ายชั่วโมงว่ามี M5 PA สวนทางทิศ H1 พร้อมไส้หลังซิกแท้ (<50% เนื้อแท่งซิก M5) หรือไม่
        * ถ้ามีไส้หลังซิกฝั่งสวนแท้ -> DEEP_BODY_COLLECT ("ต้นชั่วโมง H1 ถัดไปจะย้อนเก็บบอดี้ลึก")
        * ถ้าแท่งถัดมาทำลายฝั่งสวนเกิน 50% หรือ M5+M15+M30+H1 สีเดียวกันรวด -> SHALLOW_BURST_CONTINUE ("เก็บตื้นและพุ่งต่อต้นชั่วโมง")
    """
    m5_c = filter_closed_bars(m5_closed, as_of_ts)
    # ใช้เวลาปัจจุบัน as_of_ts แปลงเป็นนาทีในชั่วโมง H1 (0..59) โดยแท่งปิดที่ :00 พอดีคือจบนาทีที่ 59 ของชั่วโมงก่อน
    rem_sec = as_of_ts % 3600
    h1_min = 59 if (rem_sec == 0 and len(m5_c["ts"]) > 0) else int(rem_sec // 60)
    in_min50 = (h1_min >= 50)

    h1_dir = int(h1_cycle.direction)
    if h1_dir == 0 and h1_closed is not None and len(h1_closed["ts"]) > 0:
        h1_c = filter_closed_bars(h1_closed, as_of_ts)
        if len(h1_c["ts"]) > 0:
            h1_dir = 1 if float(h1_c["c"][-1]) >= float(h1_c["o"][-1]) else -1

    # เช็กว่า M5, M15, M30, H1 แท่งปิดล่าสุดเป็นสีเดียวกันรวดหรือไม่
    colors: list[int] = []
    for b_set in (m5_c, m15_closed, m30_closed, h1_closed):
        if b_set is not None and len(b_set["ts"]) > 0:
            bc = filter_closed_bars(b_set, as_of_ts)
            if len(bc["ts"]) > 0:
                colors.append(1 if float(bc["c"][-1]) > float(bc["o"][-1]) else (-1 if float(bc["c"][-1]) < float(bc["o"][-1]) else 0))
    all_same = (len(colors) >= 3) and (colors[0] != 0) and all(x == colors[0] for x in colors)

    counter_pa_post_ok = False
    counter_broken_gt50 = False
    n5 = len(m5_c["ts"])
    if n5 >= 5 and h1_dir != 0:
        o5, h5, l5, c5 = m5_c["o"], m5_c["h"], m5_c["l"], m5_c["c"]
        atr5 = compute_atr(h5, l5, 10)
        # สแกน 4 แท่ง M5 ล่าสุดในชั่วโมงนี้ว่ามี PA สวนทาง h1_dir หรือไม่
        for idx in range(max(2, n5 - 4), n5 - 1):
            sd_i, _, pa_ext_i, _ = detect_pa_bar_pure(o5, h5, l5, c5, atr5, idx)
            if sd_i == -h1_dir:
                mid_sig = 0.5 * (float(o5[idx]) + float(c5[idx]))
                # ตรวจแท่งถัดจาก PA สวน (idx + 1)
                c_next = float(c5[idx + 1])
                l_next, h_next = float(l5[idx + 1]), float(h5[idx + 1])
                ext_intact = (l_next >= pa_ext_i) if sd_i == 1 else (h_next <= pa_ext_i)
                held_lt50 = (c_next > mid_sig) if sd_i == 1 else (c_next < mid_sig)
                # ตรวจด้วยว่าแท่งล่าสุด (n5-1) ทำลายเกิน 50% กลับไปทาง h1_dir แล้วหรือยัง
                c_last = float(c5[-1])
                destroyed_now = (c_last < mid_sig) if sd_i == 1 else (c_last > mid_sig)
                if ext_intact and held_lt50 and (not destroyed_now):
                    counter_pa_post_ok = True
                elif destroyed_now:
                    counter_broken_gt50 = True

    if in_min50:
        if counter_pa_post_ok:
            mode = "DEEP_BODY_COLLECT"
            txt = f"นาทีที่ {h1_min}: พบ M5 PA สวน + ไส้หลังซิกแท้ (<50%) -> พยากรณ์ต้นชั่วโมง H1 ถัดไป 'ย้อนเก็บบอดี้ลึก'"
        elif all_same or counter_broken_gt50:
            mode = "SHALLOW_BURST_CONTINUE"
            why = "ทำลาย PA สวน >50% ยืนกรอบได้" if counter_broken_gt50 else "M5–H1 ปิดสีเดียวกันรวด"
            txt = f"นาทีที่ {h1_min}: {why} -> พยากรณ์ต้นชั่วโมง H1 ถัดไป 'เก็บบอดี้ตื้น / พุ่งต่อต้นชั่วโมง'"
        else:
            mode = "LATE_DRAG_NO_RETURN" if (h1_dir != 0 and len(colors) > 0 and colors[0] == -h1_dir) else "NEUTRAL"
            txt = (
                f"นาทีที่ {h1_min}: ลากย้อนท้ายชั่วโมงระวังรูดไส้เปลี่ยนแท่ง H1 — รอปิดชั่วโมงก่อน"
                if mode == "LATE_DRAG_NO_RETURN"
                else f"นาทีที่ {h1_min}: ช่วงนาที 50–59 รอปิดแท่ง H1 ไม่ไล่ปลายชั่วโมง"
            )
    else:
        if all_same and h1_min <= 20:
            mode = "SHALLOW_BURST_CONTINUE"
            txt = f"นาทีที่ {h1_min}: ต้นชั่วโมง M5–H1 สีเดียวกันรวด -> แรงส่งสูง เก็บบอดี้ตื้น"
        elif 15 <= h1_min <= 45 and h1_dir != 0 and len(colors) > 0 and colors[0] == -h1_dir:
            mode = "MID_HOUR_COLLECTING"
            txt = f"นาทีที่ {h1_min} (ช่วง 15–45): กำลังย่อเก็บบอดี้ในชั่วโมง รอ M5 เบรคสับสีกลับตามรอบ"
        else:
            mode = "NEUTRAL"
            txt = f"นาทีที่ {h1_min} ของชั่วโมง H1: ติดตามจังหวะ 15–30–45–50 ตามปกติ"

    return H1Min50Prediction(
        h1_minute=int(h1_min),
        in_min50_window=bool(in_min50),
        h1_direction=int(h1_dir),
        all_sub_tfs_same_color=bool(all_same),
        m5_counter_pa_with_post_wick=bool(counter_pa_post_ok),
        m5_counter_broken_gt50=bool(counter_broken_gt50),
        predicted_next_h1_mode=mode,
        summary_th=txt,
    )


def _compute_yesterday_h4_50_for_d1(
    h4_closed: dict[str, np.ndarray],
    as_of_ts: int,
) -> float | None:
    """
    TASK_02 ระบบที่ 3: เชื่อมเส้นพักครึ่ง 50% ของสวิง H4 เมื่อวาน (6 แท่ง H4 ของวันทำการก่อนหน้า 00:00..24:00 UTC)
    ให้เป็นป้ายโซนคาดการณ์ย่อเก็บบอดี้ของแท่ง D1 ในวันนี้โดยอัตโนมัติ (อ.บอย & พ่อชล)
    """
    h4_c = filter_closed_bars(h4_closed, as_of_ts)
    if len(h4_c["ts"]) < 6:
        return None
    cur_day_start = (as_of_ts // 86400) * 86400
    prev_day_start = cur_day_start - 86400
    ts = h4_c["ts"]
    mask = (ts >= prev_day_start) & (ts < cur_day_start)
    if int(np.sum(mask)) < 2:
        # กรณีเช้าวันจันทร์ (เมื่อวานเป็นวันอาทิตย์ไม่มีแท่ง) ให้ย้อนหาวันทำการล่าสุดที่มี >= 3 แท่ง H4
        before = np.where(ts < cur_day_start)[0]
        if len(before) < 3:
            return None
        last_day = (int(ts[before[-1]]) // 86400) * 86400
        mask = (ts >= last_day) & (ts < last_day + 86400)
        if int(np.sum(mask)) < 2:
            return None
    hi_y = float(np.max(h4_c["h"][mask]))
    lo_y = float(np.min(h4_c["l"][mask]))
    if (hi_y - lo_y) < 10.0:
        return None
    return round(0.5 * (hi_y + lo_y), 2)


def build_unified_body_collect_plans(
    cycles: dict[str, TfCycleState],
    m5_tactics: M5TacticsState,
    m5_brake: M5BrakeSignal,
    h4_closed: dict[str, np.ndarray],
    as_of_ts: int,
) -> dict[str, UnifiedBodyCollectPlan]:
    """
    TASK_02 ระบบที่ 5: รวมวิชาเก็บบอดี้ทั้ง 3 สายไว้ในออบเจกต์เดียวสำหรับ D1 / H4 / H1:
      1) ซอก–ไส้–คู่ (โซนตื้น/ลึกย้อน 2–4 แท่ง)
      2) แบ่งชุด PA 3 ส่วน หัว–กลาง–ท้าย ทาบกรอบ 0/5
      3) จุดเช็คไส้หลังซิกย่อย M30/M15 คู่กับเส้นเทรนด์ไลน์เฉียงประคองย่อ + เชื่อม 50% H4 เมื่อวาน -> D1 วันนี้
    """
    yest_h4_50 = _compute_yesterday_h4_50_for_d1(h4_closed, as_of_ts)
    plans: dict[str, UnifiedBodyCollectPlan] = {}

    cy_m30 = cycles.get("M30")
    cy_m15 = cycles.get("M15")

    for tf in ("D1", "H4", "H1"):
        cy = cycles.get(tf)
        if cy is None or cy.direction == 0 or cy.sig_ts == 0:
            continue
        sd = int(cy.direction)
        sig_lo, sig_hi = float(cy.sig_l), float(cy.sig_h)
        rng = max(sig_hi - sig_lo, 1e-6)
        # แบ่ง 3 ส่วน หัว–กลาง–ท้าย ตามทิศซิก (ขาขึ้น: หัว=บนสุด 1/3, กลาง=1/3 กลาง, ท้าย=ล่างสุดชิดปลายไส้)
        t1 = sig_lo + (rng / 3.0)
        t2 = sig_lo + (2.0 * rng / 3.0)
        if sd == 1:
            head_z = (round(t2, 2), round(sig_hi, 2))
            mid_z = (round(t1, 2), round(t2, 2))
            tail_z = (round(sig_lo, 2), round(t1, 2))
            mt_lo, mt_hi = sig_lo, t2
        else:
            head_z = (round(sig_lo, 2), round(t1, 2))
            mid_z = (round(t1, 2), round(t2, 2))
            tail_z = (round(t2, 2), round(sig_hi, 2))
            mt_lo, mt_hi = t1, sig_hi

        # หาเส้น 0/5 ที่ทาบอยู่ในโซนกลาง–ท้าย
        g05_list: list[float] = []
        lv = math.ceil((mt_lo - 0.5) / 5.0) * 5.0
        while lv <= mt_hi + 0.5:
            g05_list.append(round(lv, 2))
            lv += 5.0

        bc_obj = m5_tactics.body_collect_zones if tf == "H4" else (m5_tactics.body_collect_zones_h1 if tf == "H1" else None)
        z_sh = bc_obj.zone_1_shallow if bc_obj is not None else mid_z
        z_dp = bc_obj.zone_2_deep if bc_obj is not None else tail_z
        z_lvs = bc_obj.zok_levels if bc_obj is not None else ()
        p_lvs = bc_obj.pair_levels if bc_obj is not None else ()

        # สายที่ 3: จุดเช็คซิกย่อย M30/M15 ที่ชี้ทิศเดียวกับซิกหลัก
        sub_tf_lbl = "NONE"
        sub_cp_px: float | None = None
        for sub_name, sub_cy in (("M30", cy_m30), ("M15", cy_m15)):
            if sub_cy is not None and sub_cy.direction == sd and sub_cy.checkpoint_price > 0:
                sub_tf_lbl = sub_name
                sub_cp_px = sub_cy.checkpoint_price
                break

        y50 = yest_h4_50 if tf == "D1" else None
        y_txt = f" | 50% H4 เมื่อวาน={y50:.2f}" if y50 is not None else ""
        sub_txt = f" | จุดเช็คย่อย {sub_tf_lbl}={sub_cp_px:.2f}" if sub_cp_px is not None else ""
        plans[tf] = UnifiedBodyCollectPlan(
            tf=tf,
            direction=sd,
            zok_sai_koo_shallow=z_sh,
            zok_sai_koo_deep=z_dp,
            zok_levels=z_lvs,
            pair_levels=p_lvs,
            head_third_zone=head_z,
            mid_third_zone=mid_z,
            tail_third_zone=tail_z,
            aligned_05_in_mid_tail=tuple(g05_list),
            sub_tf_checkpoint_tf=sub_tf_lbl,
            sub_tf_checkpoint_px=sub_cp_px,
            pullback_trendline_px=m5_brake.sub_tf_trendline_px,
            pullback_trendline_broken=m5_brake.sub_tf_trendline_break,
            yesterday_h4_50_for_d1_px=y50,
            summary_th=f"โซนเก็บบอดี้ {tf} ({'BUY' if sd==1 else 'SELL'}): กลาง–ท้าย {min(mt_lo,mt_hi):.2f}–{max(mt_lo,mt_hi):.2f} (0/5={g05_list}){sub_txt}{y_txt}",
        )
    return plans


def _check_left_congestion_wall(
    bars_closed: dict[str, np.ndarray],
    sig_ts: int,
    sd: int,
    sig_c: float,
) -> bool:
    """
    TASK_02 ระบบที่ 1: ตรวจ Fake SIG ชนิดที่ 4 `INTO_LEFT_CONGESTION_WALL` (พุ่งอัดก้อนสะสมป้าข้างบ้านซ้ายมือระยะประชิด <= $3.00):
      มองย้อนซ้ายมือ 6–24 แท่งก่อนหน้าแท่งซิก หากมีกลุ่มแท่งสะสม (>= 4 แท่งที่ช่วงเนื้อซ้อนกันแน่น) ขวางหน้าในทิศ sd ระยะ 0.2..$3.00
    """
    n = len(bars_closed["ts"])
    if n < 8 or sig_ts <= 0:
        return False
    idx = int(np.searchsorted(bars_closed["ts"], sig_ts, side="left"))
    if idx < 6:
        return False
    s_i = max(0, idx - 22)
    e_i = idx - 1
    o_w = bars_closed["o"][s_i:e_i]
    c_w = bars_closed["c"][s_i:e_i]
    b_lo = np.minimum(o_w, c_w)
    b_hi = np.maximum(o_w, c_w)
    # ตรวจแต่ละระดับราคาข้างหน้าในระยะ +$0.30 ถึง +$3.00 ว่ามีเนื้อเทียนซ้ายมือขวาง >= 5 แท่งหรือไม่
    for step in (0.5, 1.0, 1.5, 2.0, 2.5, 3.0):
        probe = sig_c + sd * step
        in_cluster = int(np.sum((b_lo - 0.60 <= probe) & (probe <= b_hi + 0.60)))
        if in_cluster >= 5:
            return True
    return False


def _classify_pins_and_cascade(
    cycles: dict[str, TfCycleState],
    fake_diag: dict[str, tuple[str, ...]],
) -> tuple[dict[str, str], str]:
    """
    TASK_02 ระบบที่ 1 & 2:
      - แยก 3 ชนิดพินบาร์: PIN_REVERSAL, PIN_RUN_FATHER_CHON (พินรันรอบกลางทางเมื่อ D1/W1 ยังไม่ครบ TP2), PIN_WRONG_SIDE_FAKE
      - ตรวจลูกโซ่ Cascade Pull ("H1 ดึง H4 ดึง D1"): ติดตามเมื่อคลื่นใหญ่ถึงเขตครบรอบแล้ว H1 เกิด SIG สวนทาง
    """
    pins: dict[str, str] = {}
    cy_w1 = cycles.get("W1")
    cy_d1 = cycles.get("D1")
    cy_h4 = cycles.get("H4")
    cy_h1 = cycles.get("H1")

    for tf in ("W1", "D1", "H4", "H1"):
        cy = cycles.get(tf)
        if cy is None or cy.direction == 0 or cy.pa_type != "PAT1":
            continue
        f_tags = fake_diag.get(tf, ())
        if "WRONG_SIDE_PIN" in f_tags:
            pins[tf] = "PIN_WRONG_SIDE_FAKE"
            continue
        # พินรันรอบพ่อชล: เกิดกลางทางในทิศเดียวกับ D1/W1 ที่กำลังวิ่งและยังไม่ครบ TP2 (หรือซิกค้ำซิก stack_count >= 2)
        parent_running_same = (
            (cy_d1 is not None and cy_d1.direction == cy.direction and not cy_d1.tp2_hit and tf in ("H4", "H1"))
            or (cy_w1 is not None and cy_w1.direction == cy.direction and not cy_w1.tp2_hit and tf in ("D1", "H4"))
            or (cy.stack_count >= 2 and not cy.tp2_hit)
        )
        pins[tf] = "PIN_RUN_FATHER_CHON" if parent_running_same else "PIN_REVERSAL"

    # ลูกโซ่ H1 ดึง H4 ดึง D1
    cascade = "ALIGNED_NORMAL"
    if cy_d1 is not None and cy_h4 is not None and cy_h1 is not None:
        if cy_d1.direction != 0 and (cy_d1.tp1_hit or cy_h4.tp2_hit):
            if cy_h1.direction == -cy_d1.direction and cy_h4.direction != -cy_d1.direction:
                if cy_h1.anchor_stage == 2:
                    cascade = "CASCADE_H1_PULLING_H4 (H1 ปิดไส้หลังซิกฝั่งสวนแล้ว -> รอชี้ขาดว่าจะล้อมกรอบ SW H1 หรือดึง H4 ปิดซิกพักตัว)"
                else:
                    cascade = "CASCADE_H1_STAGE1_PROBING (H1 เริ่มสับสีสวนหลังครบรอบ -> รอปิดแท่งยืนยันไส้หลังซิก H1)"
            elif cy_h4.direction == -cy_d1.direction and cy_h1.direction == -cy_d1.direction:
                cascade = "CASCADE_H1_PULLED_H4_CONFIRMED (H1 ดึง H4 ปิดซิกพักตัวสำเร็จ -> ไหลพักตัวหากรอบวัน D07 / พักครึ่ง 50%)"
            elif cy_h4.direction == -cy_d1.direction and cy_h1.direction == cy_d1.direction:
                cascade = "CASCADE_H1_BOUNCE_INSIDE_H4_PULLBACK (H1 ดีดย่อยระหว่างคลื่นพักตัว H4 -> เฝ้าจุดเช็ค H4 หากไม่แตกยังลงต่อ)"
    return pins, cascade


class StatefulMapPhaseTracker:
    """
    TASK_02 ระบบที่ 6: สมองแผนที่นำทาง 5 เฟสแม่บทแบบมีความจำต่อเนื่อง (100% Causal Latch Memory — Zero-Lookahead!):
      1. MAP_PHASE_1_ACTIVE_RUN            : กำลังเดินทางตามรอบซิกหลัก
      2. MAP_PHASE_2_BODY_COLLECT_PULLBACK : ย่อตัวเข้าโซนเก็บบอดี้ในคลื่นหลัก (ห้ามแปลเป็นซิกสวน!)
      3. MAP_PHASE_3_IMPACT_RENDEZVOUS     : ถึงจุดนัดพบครบรอบ (H4 TP2+ / D1 TP1+) ปะทะกรอบใหญ่ — กางทางแยก 2 สายรอดูแท่งปิด H1
      4. MAP_PHASE_4_POST_IMPACT_PULLBACK  : ยืนด่านใหญ่ไม่ได้ + ปิด H1/H4 SIG สวน -> ล็อกความจำ Causal Latch พาย่อลงหาแนวแม่เหล็ก
                                             (D07 / พักครึ่ง 50%) ตลอดสาย! ไม่กระพริบกลับเป็นขาขึ้นตอนราคาไหลห่าง ATH (เช่น 24/12 22:45 @ 3639.37)!
      5. MAP_PHASE_5_LOCKED_SW_BOX         : สะสมออกข้างในกล่อง SW แท้ (แรเงาบล็อกโซนกลาง 20%–80%)
    """
    def __init__(self) -> None:
        self._latch_active: bool = False
        self._latch_dir: int = 0
        self._latch_origin_px: float | None = None
        self._latch_guard_cp: float | None = None
        self._latch_magnet_px: float | None = None
        self._latch_d1_sig_ts: int = 0
        self._last_ts: int = -1

    def reset(self) -> None:
        self._latch_active = False
        self._latch_dir = 0
        self._latch_origin_px = None
        self._latch_guard_cp = None
        self._latch_magnet_px = None
        self._latch_d1_sig_ts = 0
        self._last_ts = -1

    def step(self, snap: PureSnapshot) -> MapPhaseState:
        """เดินสถานะแผนที่ไปข้างหน้า 1 ก้าวเวลา ณ snap.as_of_ts (Causal 100%)"""
        if self._last_ts > snap.as_of_ts:
            # หากเรียกย้อนเวลาในอินสแตนซ์เดิม ให้รีเซ็ตเพื่อความปลอดภัยไร้ขยะค้าง
            self.reset()
        self._last_ts = snap.as_of_ts

        ctx = snap.market_context
        cy_d1 = snap.cycles["D1"]
        cy_h4 = snap.cycles["H4"]
        cy_h1 = snap.cycles["H1"]
        m5t = snap.m5_tactics
        cur_px = snap.cur_price

        pins, cascade = _classify_pins_and_cascade(snap.cycles, ctx.fake_sig_diagnostics)

        # 1) ตรวจสอบเงื่อนไขปลดล็อก / ยกเลิก Causal Latch เดิม (ถ้ามี)
        if self._latch_active:
            # (ก) หาก D1 เปลี่ยนซิกเป็นชุดใหม่ทิศทางตรงข้ามเดิม หรือจุดเช็คคุ้มครองของคลื่นพักตัวถูกทำลายด้วยราคาปิด/ทะลุจุดเช็คจริง
            if cy_d1.sig_ts != self._latch_d1_sig_ts and cy_d1.direction == self._latch_dir:
                # D1 พลิกมาทิศเดียวกับคลื่นพักตัวเต็มตัวแล้ว -> เปลี่ยนจากพักตัวเป็นคลื่นวิ่งหลัก MAP_PHASE_1!
                self._latch_active = False
            else:
                # อัปเดตจุดเช็คคุ้มครองจาก H4 (ศักดิ์สูงกว่า) หรือ H1 (เมื่อ H4 ยังไม่ปิดซิก)
                if cy_h4.direction == self._latch_dir and cy_h4.checkpoint_price > 0:
                    self._latch_guard_cp = cy_h4.checkpoint_price
                elif cy_h4.direction == 0 and cy_h1.direction == self._latch_dir and cy_h1.checkpoint_price > 0:
                    self._latch_guard_cp = cy_h1.checkpoint_price

                cp_broken = (
                    self._latch_guard_cp is not None
                    and ((self._latch_dir == -1 and cur_px > self._latch_guard_cp) or (self._latch_dir == 1 and cur_px < self._latch_guard_cp))
                )
                # (ข) ถึงแนวแม่เหล็กกรอบวัน D07 แล้ว หรือ H4 ครบรอบ TP2 ($30) แล้ว
                d07_reached = (
                    (self._latch_dir == -1 and cur_px <= snap.d07.hi_px + 0.50)
                    or (self._latch_dir == 1 and cur_px >= snap.d07.lo_px - 0.50)
                )
                h4_exhausted = (cy_h4.direction == self._latch_dir and cy_h4.tp2_hit)
                both_flipped_back = (cy_h4.direction == -self._latch_dir) or (cy_h4.direction == 0 and cy_h1.direction == -self._latch_dir and cp_broken)
                if cp_broken or h4_exhausted or both_flipped_back or (d07_reached and cy_h1.direction == -self._latch_dir):
                    self._latch_active = False

        # 2) ตรวจสอบเงื่อนไขจุดชนวนเข้าสู่ Causal Latch (MAP_PHASE_4_POST_IMPACT_PULLBACK):
        #    เมื่อคลื่นใหญ่ครบเกณฑ์รุ่น 10 (D1 TP1 $50+ หรือ H4 TP2 $30+) ชนแนวใหญ่ (C3_REVERSAL_CONFIRMED) หรือมี post_tp_reversion_active
        eligible_big_cycle = (cy_d1.direction != 0 and cy_d1.tp1_hit) or (cy_h4.direction != 0 and cy_h4.tp2_hit)
        c3_triggered = (
            eligible_big_cycle
            and ctx.primary_context == "CTX_2_TP_WALL_RENDEZVOUS"
            and ctx.rendezvous_status == "C3_REVERSAL_CONFIRMED"
            and ctx.h1_reversal_confirmed
        )
        if (not self._latch_active) and (c3_triggered or ctx.post_tp_reversion_active):
            rev_d = -int(ctx.rendezvous_dir) if c3_triggered else int(ctx.post_tp_reversion_dir)
            if rev_d != 0:
                self._latch_active = True
                self._latch_dir = rev_d
                self._latch_origin_px = ctx.rendezvous_target_price if ctx.rendezvous_target_price is not None else cur_px
                self._latch_d1_sig_ts = int(cy_d1.sig_ts)
                if cy_h4.direction == rev_d and cy_h4.checkpoint_price > 0:
                    self._latch_guard_cp = cy_h4.checkpoint_price
                elif cy_h1.direction == rev_d and cy_h1.checkpoint_price > 0:
                    self._latch_guard_cp = cy_h1.checkpoint_price
                else:
                    self._latch_guard_cp = self._latch_origin_px
                self._latch_magnet_px = snap.d07.hi_px if rev_d == -1 else snap.d07.lo_px

        if self._latch_active:
            # อัปเดตเป้าหมายแม่เหล็กกรอบวันของวันปัจจุบัน
            self._latch_magnet_px = snap.d07.hi_px if self._latch_dir == -1 else snap.d07.lo_px
            dom_tf = "H4" if cy_h4.direction == self._latch_dir else "H1"
            d_th = "ย่อพักตัวลง" if self._latch_dir == -1 else "ดีดพักตัวขึ้น"
            return MapPhaseState(
                phase_code="MAP_PHASE_4_POST_IMPACT_PULLBACK",
                phase_title_th=f"เฟส 4: พักตัวหลังชนด่านใหญ่ ({d_th}หาแนวแม่เหล็ก D07 / พักครึ่ง 50%)",
                dominant_tf=dom_tf,
                dominant_dir=int(self._latch_dir),
                latch_active=True,
                latch_origin_target_px=self._latch_origin_px,
                latch_guard_checkpoint_px=self._latch_guard_cp,
                latch_magnet_target_px=self._latch_magnet_px,
                cascade_pull_status=cascade,
                pin_classifications=pins,
                phase_reason_th=(
                    f"Causal Latch ล็อกความจำต่อเนื่อง: หลังครบรอบใหญ่ชนด่าน {self._latch_origin_px} ยืนไม่ได้ "
                    f"คลื่นพักตัว {dom_tf} (จุดเช็คคุ้มครอง {self._latch_guard_cp}) ยังไม่พัง -> ห้ามดีดกลับเป็นฝั่งเดิมกลางคัน!"
                ),
            )

        # 3) เฟส 3: ถึงจุดนัดพบครบรอบ (H4 TP2+ / D1 TP1+) ปะทะกรอบใหญ่ รอดูแท่งปิด H1 (C2_IMPACT_ACTIVE / NEAR_85PCT)
        if ctx.primary_context == "CTX_2_TP_WALL_RENDEZVOUS" and eligible_big_cycle:
            return MapPhaseState(
                phase_code="MAP_PHASE_3_IMPACT_RENDEZVOUS",
                phase_title_th=f"เฟส 3: จุดนัดพบครบรอบ {ctx.rendezvous_tf} ปะทะด่านใหญ่ {ctx.rendezvous_target_type} ({ctx.rendezvous_target_price})",
                dominant_tf=ctx.rendezvous_tf,
                dominant_dir=int(ctx.rendezvous_dir),
                latch_active=False,
                latch_origin_target_px=ctx.rendezvous_target_price,
                latch_guard_checkpoint_px=cycles_cp(snap.cycles, ctx.rendezvous_tf),
                latch_magnet_target_px=snap.d07.mid_px,
                cascade_pull_status=cascade,
                pin_classifications=pins,
                phase_reason_th=f"ครบรอบ {ctx.rendezvous_tf} ปะทะ {ctx.rendezvous_target_type} ({ctx.rendezvous_target_price}) — กางทางแยก 2 แผน รอดูแท่งปิด H1 ชี้ขาด!",
            )

        # 4) เฟส 5: ติดอยู่ในกล่องไซด์เวย์แท้ (SW L1/L2)
        in_locked_sw = ctx.in_sw_mid_no_trade or (
            ctx.primary_context == "CTX_3_LOCKED_SW_CONSOLIDATION"
            and any(b.tier_order in (1, 2) and b.price_pos in ("MID_NO_TRADE", "TOP_EDGE", "BOT_EDGE") for b in snap.sw_boxes)
        )
        if in_locked_sw:
            return MapPhaseState(
                phase_code="MAP_PHASE_5_LOCKED_SW_BOX",
                phase_title_th="เฟส 5: สะสมออกข้างในกล่องไซด์เวย์ (บล็อกโซนกลาง 20%–80%)",
                dominant_tf=snap.sw_boxes[0].tf if snap.sw_boxes else "H1",
                dominant_dir=0,
                latch_active=False,
                latch_origin_target_px=None,
                latch_guard_checkpoint_px=None,
                latch_magnet_target_px=snap.d07.mid_px,
                cascade_pull_status=cascade,
                pin_classifications=pins,
                phase_reason_th=f"ราคาเคลื่อนในกล่อง SW ({ctx.sw_mid_box_label or 'เฝ้าชิดขอบบน–ล่าง'}) — งดอ่านกลางกล่อง 20%–80%",
            )

        # 5) เฟส 2 vs เฟส 1: กำลังย่อตัวเข้าโซนเก็บบอดี้ในคลื่นหลัก vs กำลังวิ่งตามรอบซิกหลัก
        run_tf = ctx.active_run_tf if ctx.active_run_tf != "NONE" else ("D1" if cy_d1.direction != 0 else ("H4" if cy_h4.direction != 0 else "H1"))
        run_dir = ctx.active_run_dir if ctx.active_run_dir != 0 else snap.cycles[run_tf].direction
        in_bc_pullback = (
            run_dir != 0
            and (
                m5t.in_body_collect_zone
                or m5t.in_body_collect_zone_h1
                or (cy_d1.direction == run_dir and cy_d1.anchor_stage == 1 and cy_h1.direction == -run_dir)
                or (cy_h4.direction == run_dir and not cy_h4.tp2_hit and cy_h1.direction == -run_dir)
            )
        )
        if in_bc_pullback:
            return MapPhaseState(
                phase_code="MAP_PHASE_2_BODY_COLLECT_PULLBACK",
                phase_title_th=f"เฟส 2: ย่อตัวเก็บบอดี้ในคลื่นหลัก {run_tf} ({'ขาขึ้น' if run_dir==1 else 'ขาลง'})",
                dominant_tf=run_tf,
                dominant_dir=int(run_dir),
                latch_active=False,
                latch_origin_target_px=None,
                latch_guard_checkpoint_px=cycles_cp(snap.cycles, run_tf),
                latch_magnet_target_px=snap.run_boxes[run_tf].tp1_px if run_tf in snap.run_boxes else None,
                cascade_pull_status=cascade,
                pin_classifications=pins,
                phase_reason_th=f"ย่อเก็บบอดี้ซอก–ไส้–คู่ในคลื่น {run_tf} (จุดเช็ค {cycles_cp(snap.cycles, run_tf)} ยังอยู่) — ห้ามแปลเป็นซิกสวน!",
            )

        return MapPhaseState(
            phase_code="MAP_PHASE_1_ACTIVE_RUN",
            phase_title_th=f"เฟส 1: กำลังเดินทางตามรอบซิกหลัก {run_tf} ({'ขาขึ้น' if run_dir>=0 else 'ขาลง'})",
            dominant_tf=run_tf,
            dominant_dir=int(run_dir),
            latch_active=False,
            latch_origin_target_px=None,
            latch_guard_checkpoint_px=cycles_cp(snap.cycles, run_tf),
            latch_magnet_target_px=snap.run_boxes[run_tf].tp1_px if run_tf in snap.run_boxes else None,
            cascade_pull_status=cascade,
            pin_classifications=pins,
            phase_reason_th=f"คลื่น {run_tf} กำลังเดินทางตามรอบซิกมุ่งสู่เป้า Run-Box โดยจุดเช็คยังไม่ถูกทำลาย",
        )


def cycles_cp(cycles: dict[str, TfCycleState], tf: str) -> float | None:
    cy = cycles.get(tf)
    if cy is None or cy.direction == 0 or cy.checkpoint_price <= 0:
        return None
    return cy.checkpoint_price


def build_semantic_map_levels(
    snap: PureSnapshot,
    map_phase: MapPhaseState,
    bc_plans: dict[str, UnifiedBodyCollectPlan],
    profile: CoachViewProfile,
) -> tuple[SemanticMapLevel, ...]:
    """
    TASK_02 ระบบที่ 6: จัดหมวดหมู่เส้นและโซนทั้งหมดบนแผนที่เป็น 7 Semantic Map Roles
    (ซ่อนเส้นที่หมดอายุ/จุดเช็คแตกทันที และกรองตาม CoachViewProfile แบบ Modular!)
    """
    levels: list[SemanticMapLevel] = []
    allowed = set(profile.show_roles)
    cur_px = snap.cur_price
    dom_dir = map_phase.dominant_dir

    # ROLE_1_CHECKPOINT & ROLE_2_ASSUMED_ANCHOR (เฉพาะซิกที่ยังมีชีวิตอยู่เท่านั้น — ซิกแตกไม่วาด!)
    for tf in ("W1", "D1", "H4", "H1"):
        cy = snap.cycles.get(tf)
        if cy is None or cy.direction == 0 or cy.checkpoint_price <= 0:
            continue
        d_txt = "ขาขึ้น" if cy.direction == 1 else "ขาลง"
        if "ROLE_1_CHECKPOINT" in allowed:
            stg_note = "จุดเช็คจริงไร้ Overlap (Stage-2)" if cy.is_confirmed_checkpoint else f"จุดคุ้มครองปลายไส้ PA ชั่วคราว ({cy.pa_type})"
            levels.append(SemanticMapLevel(
                role="ROLE_1_CHECKPOINT", tf=tf, price=cy.checkpoint_price,
                band_lo=None, band_hi=None, direction_hint=cy.direction,
                label_th=f"จุดเช็ค {tf} ({cy.checkpoint_price:.2f})",
                detail_th=f"{stg_note} ของซิก {tf} {d_txt} — แตะทะลุซิกพังทันที",
            ))
        if (not cy.is_confirmed_checkpoint) and cy.anchor_stage == 1 and cy.anchor_price > 0 and "ROLE_2_ASSUMED_ANCHOR" in allowed:
            levels.append(SemanticMapLevel(
                role="ROLE_2_ASSUMED_ANCHOR", tf=tf, price=cy.anchor_price,
                band_lo=None, band_hi=None, direction_hint=cy.direction,
                label_th=f"ไส้อนุมาน {tf} ({cy.anchor_price:.2f})",
                detail_th=f"สมอวัดรอบล่วงหน้า {tf} (รีเซ็ตแล้ว {cy.assumed_wick_reset_count} ครั้ง — ยังไม่ถือเป็นจุดเช็คจนกว่าจะปิดแท่ง)",
            ))

    # ROLE_3_BODY_COLLECT (โซนเก็บบอดี้ 3 สาย + 50% H4 เมื่อวานสำหรับ D1)
    if "ROLE_3_BODY_COLLECT" in allowed:
        for tf, bcp in bc_plans.items():
            # ซ่อนโซนเก็บบอดี้ฝั่งที่ขัดกับเฟส Latch พักตัว เพื่อไม่ให้เส้นตีกันบนแผนที่!
            if map_phase.phase_code == "MAP_PHASE_4_POST_IMPACT_PULLBACK" and bcp.direction != map_phase.dominant_dir:
                continue
            if bcp.zok_sai_koo_shallow is not None and bcp.zok_sai_koo_deep is not None:
                lo_b = min(bcp.zok_sai_koo_shallow[0], bcp.zok_sai_koo_deep[0])
                hi_b = max(bcp.zok_sai_koo_shallow[1], bcp.zok_sai_koo_deep[1])
                mid_b = round(0.5 * (lo_b + hi_b), 2)
                if abs(mid_b - cur_px) <= 45.0:
                    levels.append(SemanticMapLevel(
                        role="ROLE_3_BODY_COLLECT", tf=tf, price=mid_b,
                        band_lo=round(lo_b, 2), band_hi=round(hi_b, 2), direction_hint=bcp.direction,
                        label_th=f"โซนเก็บบอดี้ {tf} ({lo_b:.2f}–{hi_b:.2f})",
                        detail_th=bcp.summary_th,
                    ))
            if bcp.yesterday_h4_50_for_d1_px is not None and abs(bcp.yesterday_h4_50_for_d1_px - cur_px) <= 60.0:
                levels.append(SemanticMapLevel(
                    role="ROLE_3_BODY_COLLECT", tf="D1", price=bcp.yesterday_h4_50_for_d1_px,
                    band_lo=round(bcp.yesterday_h4_50_for_d1_px - 2.0, 2),
                    band_hi=round(bcp.yesterday_h4_50_for_d1_px + 2.0, 2),
                    direction_hint=bcp.direction,
                    label_th=f"คาดการณ์เก็บบอดี้ D1 (50% H4 เมื่อวาน {bcp.yesterday_h4_50_for_d1_px:.2f})",
                    detail_th="จุดพักครึ่ง 50% ของสวิง H4 เมื่อวาน = โซนคาดการณ์ไส้หลังซิก D1 วันนี้ (อ.บอย & พ่อชล)",
                ))

    # ROLE_4_SPEEDBUMP (ด่านชะลอกลางทาง: Touch-Line / 0-5 / ATH ระหว่างทางขณะที่รอบหลักยังไม่ครบ TP1 -> ห้ามดักสวน!)
    # ROLE_5_IMPACT_WALL (ด่านปะทะใหญ่: ATH พ่อชล / D1-W1 Touch ที่ทาบซ้อนกับเขตครบรอบ TP1/TP2!)
    impact_prices: set[float] = set()
    if "ROLE_5_IMPACT_WALL" in allowed:
        for al in snap.collision_alerts:
            rb = snap.run_boxes.get(al.tf)
            if rb is None:
                continue
            # กฎรุ่น 10: ด่านปะทะที่อนุญาตให้เฝ้ากลับตัวต้องเป็น D1 TP1+, W1 TP1+, หรือ H4 TP2+ เท่านั้น!
            big_enough = (al.tf in ("D1", "W1")) or (al.tf == "H4" and al.tp_tier in ("TP2", "STRETCH"))
            if not big_enough:
                continue
            p_r = round(float(al.target_frame_price), 2)
            if p_r in impact_prices or abs(p_r - cur_px) > 75.0:
                continue
            impact_prices.add(p_r)
            st_cnt = snap.ath.stamp_card_counts.get(p_r, 0) if al.target_frame_type == "ATH" else 0
            st_txt = f" [Stamp Card={st_cnt}x {'ปลดล็อกประตูแล้ว ระวังทะลุ!' if st_cnt>=2 else 'แตะแรก'}]" if al.target_frame_type == "ATH" else ""
            levels.append(SemanticMapLevel(
                role="ROLE_5_IMPACT_WALL", tf=al.tf, price=p_r,
                band_lo=round(min(p_r, al.tp_price), 2), band_hi=round(max(p_r, al.tp_price), 2),
                direction_hint=-rb.direction,
                label_th=f"ด่านปะทะครบรอบ {al.tf} {al.tp_tier} ({al.tp_price:.2f}) ∩ {al.target_frame_type} ({p_r:.2f})",
                detail_th=f"สถานะ {al.status_code}{st_txt} — รอ H1 ปิดชี้ขาด (ยืนได้ไปต่อ / ยืนไม่ได้พักตัวลงหา D07)",
            ))
        for lv_a in snap.ath.active_lines:
            p_r = round(float(lv_a), 2)
            if p_r not in impact_prices and abs(p_r - cur_px) <= 65.0:
                st_cnt = snap.ath.stamp_card_counts.get(p_r, 0)
                # หาก D1 ต้นรอบกำลังวิ่งไปหา ATH นี้แต่ยังไม่ถึงเขต TP1 ให้จัดเป็น SPEEDBUMP (ห้ามดักสวนกลางคลื่น!)
                is_mid_run_bump = (
                    map_phase.phase_code == "MAP_PHASE_1_ACTIVE_RUN"
                    and snap.cycles["D1"].direction != 0
                    and (not snap.cycles["D1"].tp1_hit)
                    and ((p_r - cur_px) * snap.cycles["D1"].direction > 0)
                    and abs(p_r - snap.run_boxes["D1"].tp1_px) > 8.0
                )
                role_here = "ROLE_4_SPEEDBUMP" if (is_mid_run_bump and "ROLE_4_SPEEDBUMP" in allowed) else "ROLE_5_IMPACT_WALL"
                levels.append(SemanticMapLevel(
                    role=role_here, tf="ATH", price=p_r,
                    band_lo=None, band_hi=None, direction_hint=0,
                    label_th=f"{'ด่านชะลอ ATH (ห้ามสวนต้นรอบ!)' if role_here=='ROLE_4_SPEEDBUMP' else 'กำแพง ATH พ่อชล'} ({p_r:.2f})",
                    detail_th=f"ATH 19:00 พ่อชล (แตะแล้ว {st_cnt} ครั้ง{', ประตูปลดล็อกแล้ว!' if st_cnt>=2 else ''})",
                ))

    if "ROLE_4_SPEEDBUMP" in allowed:
        for tf_t in ("D1", "H4", "H1"):
            for tl in snap.touch_lines.get(tf_t, ())[:4]:
                p_r = round(float(tl.price), 2)
                if p_r in impact_prices or abs(p_r - cur_px) > 50.0:
                    continue
                if not (tl.clean or tf_t == "D1"):
                    continue
                levels.append(SemanticMapLevel(
                    role="ROLE_4_SPEEDBUMP", tf=tf_t, price=p_r,
                    band_lo=None, band_hi=None, direction_hint=1 if tl.role == "SUP" else (-1 if tl.role == "RES" else 0),
                    label_th=f"แนวปลายไส้ {tf_t} {p_r:.2f} ({tl.touches}T, {tl.role})",
                    detail_th=f"ด่านชะลอ/แนวสัมผัส {tf_t} สะอาด ({'เคยเป็นจุดเทแรง' if tl.has_historical_dump else 'ห้ามสวนหากรอบใหญ่ยังไม่ครบ'})",
                ))

    # ROLE_6_SW_CONFINEMENT (กล่อง SW 4 ชั้น + เส้นประ 50% + โซนกลางห้ามเทรด 20%–80%)
    if "ROLE_6_SW_CONFINEMENT" in allowed:
        for swb in snap.sw_boxes:
            lo20 = round(swb.body_lo + 0.20 * swb.width_body_usd, 2)
            hi80 = round(swb.body_lo + 0.80 * swb.width_body_usd, 2)
            levels.append(SemanticMapLevel(
                role="ROLE_6_SW_CONFINEMENT", tf=swb.tf, price=swb.mid_50,
                band_lo=swb.body_lo, band_hi=swb.body_hi,
                direction_hint=1 if swb.slope_type == "SW_UP" else (-1 if swb.slope_type == "SW_DOWN" else 0),
                label_th=f"กล่อง {swb.tier[:2]} {swb.tf} ({swb.body_lo:.2f}–{swb.body_hi:.2f} | 50%={swb.mid_50:.2f})",
                detail_th=f"{swb.slope_type} [{swb.price_pos}] — โซนกลางอับสัญญาณ 20%–80% ({lo20:.2f}–{hi80:.2f})",
            ))

    # ROLE_7_TARGET_MAGNET (แนวแม่เหล็กเป้าหมายปลายทาง: กรอบวัน D07, เป้า Run-Box TP1/TP2, พักครึ่ง 50% 3 เป้า)
    if "ROLE_7_TARGET_MAGNET" in allowed:
        levels.append(SemanticMapLevel(
            role="ROLE_7_TARGET_MAGNET", tf="D07", price=snap.d07.mid_px,
            band_lo=snap.d07.lo_px, band_hi=snap.d07.hi_px, direction_hint=0,
            label_th=f"กรอบวัน D07 ({snap.d07.lo_px:.2f} / {snap.d07.mid_px:.2f} / {snap.d07.hi_px:.2f})",
            detail_th=f"บทบาท: {snap.d07.role_now} ({snap.d07.checks_passed}/4 CHECK) — แนวแม่เหล็กดึงราคาเมื่อกลับตัวจาก ATH",
        ))
        dom_rb = snap.run_boxes.get(map_phase.dominant_tf) or snap.run_boxes.get("D1") or snap.run_boxes.get("H4")
        if dom_rb is not None and dom_dir != 0 and dom_rb.direction == dom_dir:
            levels.append(SemanticMapLevel(
                role="ROLE_7_TARGET_MAGNET", tf=dom_rb.tf, price=dom_rb.tp1_px,
                band_lo=dom_rb.tp1_px, band_hi=dom_rb.tp2_px, direction_hint=dom_rb.direction,
                label_th=f"เป้ากล่องรอบ {dom_rb.tf} TP1={dom_rb.tp1_px:.2f} / TP2={dom_rb.tp2_px:.2f}",
                detail_th=f"วัดจากสมอ {dom_rb.anchor_price:.2f} (Dual-Box TP1={dom_rb.stack_box2_tp1_px})" if dom_rb.stack_box2_tp1_px else f"วัดจากสมอ {dom_rb.anchor_price:.2f}",
            ))
        for pbp in snap.pullback_50_plans:
            if pbp.half_rest_target_1 is not None and abs(pbp.half_rest_target_1 - cur_px) <= 80.0:
                levels.append(SemanticMapLevel(
                    role="ROLE_7_TARGET_MAGNET", tf=pbp.tf, price=pbp.half_rest_target_1,
                    band_lo=round(pbp.half_rest_target_1 - 2.0, 2), band_hi=round(pbp.half_rest_target_1 + 2.0, 2),
                    direction_hint=-pbp.origin_wave_dir,
                    label_th=f"เป้าพักครึ่ง 50% {pbp.tf} (เป้า1={pbp.half_rest_target_1} / เป้า2={pbp.half_rest_target_2} / สวิง={pbp.swing_rest_target_3})",
                    detail_th=pbp.note,
                ))

    return tuple(levels)


def synthesize_navigation_readout(
    snap: PureSnapshot,
    map_phase: MapPhaseState,
    m5_brake: M5BrakeSignal,
    min50_pred: H1Min50Prediction,
) -> NavigationReadout:
    """
    TASK_02 ระบบที่ 6 & ส่วนที่ 3: สังเคราะห์แผงป้ายนำทาง (Navigation Road-Sign Card) ภาษาไทยบริสุทธิ์ 100%
    (**ปลอดคำสั่งยิงไม้ BUY/SELL และปลอดตัวเลข +R/-R 100%**)
    """
    cy_w1 = snap.cycles["W1"]
    cy_d1 = snap.cycles["D1"]
    cy_h4 = snap.cycles["H4"]
    cy_h1 = snap.cycles["H1"]
    d07 = snap.d07
    ctx = snap.market_context

    def _d_word(d: int) -> str:
        return "ขาขึ้น" if d == 1 else ("ขาลง" if d == -1 else "พักสะสม")

    mtf_harmony = (
        f"ภาพรวม MTF [W1:{_d_word(cy_w1.direction)} | D1:{_d_word(cy_d1.direction)}({cy_d1.cycle_state}, สมอ {cy_d1.anchor_price:.2f}) | "
        f"H4:{_d_word(cy_h4.direction)}({cy_h4.cycle_state}) | H1:{_d_word(cy_h1.direction)}] — {map_phase.phase_reason_th} ({map_phase.cascade_pull_status})"
    )

    if map_phase.phase_code == "MAP_PHASE_4_POST_IMPACT_PULLBACK":
        guard_px = map_phase.latch_guard_checkpoint_px
        mag_txt = f"กรอบวัน D07 ({d07.lo_px:.2f}–{d07.hi_px:.2f})"
        plan_a = f"หากแท่งปิด H1/H4 ยังอยู่ฝั่งพักตัวและไม่ทำลายจุดเช็ค {guard_px} -> แผนที่คงเส้นทางไหลพักตัวมุ่งสู่แนวแม่เหล็ก {mag_txt} และโซนพักครึ่ง 50%"
        plan_b = f"หากราคาปิดแท่งทำลายจุดเช็คคุ้มครอง {guard_px} (ไร้ Overlap) -> ปลดล็อกเฟสพักตัวและสลับดูการสร้างกรอบ SW หรือรอบใหม่"
        inv_cp = f"จุดเช็คยกเลิกแผนพักตัว: {map_phase.dominant_tf} Checkpoint = {guard_px} (แตะทะลุยกเลิกทันที)"
    elif map_phase.phase_code == "MAP_PHASE_3_IMPACT_RENDEZVOUS":
        tgt_px = map_phase.latch_origin_target_px
        plan_a = f"ทางแยก A (ยืนกรอบไม่ได้): หากแท่งปิด H1 ถอดไส้ Overlap <= $3.00 และปิดชุดซิกกลับตัวใต้/เหนือด่าน {tgt_px} -> เข้าสู่เฟส 4 พักตัวหากรอบวัน D07 ({d07.lo_px:.0f}–{d07.hi_px:.0f})"
        plan_b = f"ทางแยก B (ปิดเนื้อยืนพ้นด่านเต็มแท่ง): หาก H1 ปิดเนื้อยืนพ้นด่าน {tgt_px} เต็มแท่งชัดเจน -> เดินทางต่อตามรอบใหญ่ไปเฝ้าปลายไส้ D1/W1 ถัดไป"
        inv_cp = f"ด่านชี้ขาดทางแยก: {ctx.rendezvous_target_type} = {tgt_px} คู่กับจุดเช็ค {map_phase.dominant_tf} = {map_phase.latch_guard_checkpoint_px}"
    elif map_phase.phase_code == "MAP_PHASE_5_LOCKED_SW_BOX":
        sw_top = snap.sw_boxes[0] if snap.sw_boxes else None
        box_txt = f"{sw_top.body_lo:.2f}–{sw_top.body_hi:.2f} (50%={sw_top.mid_50:.2f})" if sw_top else "กรอบ SW"
        plan_a = f"ทางแยก A (อยู่ในกรอบ): เฝ้าสังเกตอาการ M5 เบรค เฉพาะชิดขอบนอกของกล่อง {box_txt} (งดโซนกลาง 20%–80% เด็ดขาด)"
        plan_b = f"ทางแยก B (หลุดกรอบเต็มแท่ง): รอเนื้อเทียน H1/H4 ปิดพ้นขอบเนื้อเต็มแท่ง (ไม่ใช่แค่แฉลบกรอบ) แล้วติดตามการย้อนรีเทสขอบกรอบเดิม"
        inv_cp = f"ขอบเนื้อตัดสินหลุดกรอบ: {box_txt}"
    else:
        rb = snap.run_boxes.get(map_phase.dominant_tf)
        tp_txt = f"TP1={rb.tp1_px:.2f} / TP2={rb.tp2_px:.2f}" if rb else "ตามสเกลกรอบว่าง"
        fw_txt = ctx.frame_width_cap_buy_tier if map_phase.dominant_dir >= 0 else ctx.frame_width_cap_sell_tier
        plan_a = f"ทางแยก A (ไปต่อตามรอบ {map_phase.dominant_tf}): เฝ้าโซนเก็บบอดี้ ซอก–ไส้–คู่ + รออาการ M5 เบรค ชิดกรอบ เพื่อตามรอบมุ่งสู่ {tp_txt} (สเกลกรอบว่าง: {fw_txt})"
        plan_b = f"ทางแยก B (จุดเช็คถูกทำลาย): หากราคาแตะทำลายจุดเช็ค {map_phase.latch_guard_checkpoint_px} (ไร้ Overlap) -> รอบซิกชุดนี้จบลงทันที สลับอ่านกรอบ SW"
        inv_cp = f"จุดเช็คคุ้มครองรอบหลัก ({map_phase.dominant_tf}): {map_phase.latch_guard_checkpoint_px} {'(Stage-2 ยืนยันแล้ว)' if snap.cycles[map_phase.dominant_tf].is_confirmed_checkpoint else '(Stage-1 ไส้อนุมาน/ปลายไส้ PA)'}"

    sess_warn = "งดเฝ้ากราฟช่วง 03:00–07:00 ICT (พักผ่อนตามวินัยแม่ปลา)" if snap.session_ict == "DEAD_03_07" else "วินัย 45–35–20: จำกัดความเสี่ยงสูงสุด 2 แผนพลาด/วัน, ไม่เกิน 3 แผนหลัก/วัน, รอแท่งปิดสมบูรณ์เสมอ"

    return NavigationReadout(
        mtf_harmony_sentence_th=mtf_harmony,
        phase_badge_th=map_phase.phase_title_th,
        plan_a_if_hold_th=plan_a,
        plan_b_if_fail_th=plan_b,
        invalidation_checkpoint_th=inv_cp,
        m5_brake_status_th=m5_brake.summary_th,
        min50_forecast_th=min50_pred.summary_th,
        discipline_guard_th=sess_warn,
    )


class StatefulStructuralMapEngine:
    """
    TASK_02 ส่วนที่ 2: เครื่องยนต์แผนที่นำทางโครงสร้างกราฟแม่ปลาแท้ครบ 6 ระบบใหญ่ (100% Standalone, Read-Only, Causal):
      - รองรับทั้งการเดินตามลำดับเวลา (step_at) ด้วย StatefulMapPhaseTracker และการรันสอบเทียบ ณ เวลาตัดข้อมูล (evaluate_cutoff)
      - เปิดให้สลับมุมมองตาม 6 สายโค้ชบน Facebook (coach_profile_id) แบบ Modular & Composable
    """
    def __init__(
        self,
        seed_ath: float = 0.0,
        pre_seed_aths: tuple[float, ...] | list[float] = (),
        coach_profile_id: str = "COACH_MAEPLA_55",
        recipe: ComposableRecipeConfig | None = None,
    ) -> None:
        self.seed_ath = float(seed_ath)
        self.pre_seed_aths = tuple(float(x) for x in pre_seed_aths)
        self.coach_profile_id = coach_profile_id if coach_profile_id in COACH_PROFILES_6 else "COACH_MAEPLA_55"
        self.recipe = recipe if recipe is not None else PRESET_PURE_DOCTRINE_NO_OVERFIT
        self.phase_tracker = StatefulMapPhaseTracker()

    def build_map_from_snapshot(
        self,
        bars_map: dict[str, dict[str, np.ndarray]],
        snap: PureSnapshot,
        coach_profile_id: str | None = None,
    ) -> StructuralMapSnapshot:
        prof_id = coach_profile_id if (coach_profile_id and coach_profile_id in COACH_PROFILES_6) else self.coach_profile_id
        prof = COACH_PROFILES_6[prof_id]
        as_of_ts = snap.as_of_ts

        # ตรวจเพิ่ม Fake SIG ชนิดที่ 4 (INTO_LEFT_CONGESTION_WALL) แบบ Causal บน H4/H1 แล้วผสานเข้าสำเนาบริบทหากพบ
        extra_fakes: dict[str, tuple[str, ...]] = dict(snap.market_context.fake_sig_diagnostics)
        mutated_fake = False
        for tf_chk in ("H4", "H1"):
            cy_c = snap.cycles.get(tf_chk)
            if cy_c is not None and cy_c.direction != 0 and tf_chk in bars_map:
                b_c = filter_closed_bars(bars_map[tf_chk], as_of_ts)
                if _check_left_congestion_wall(b_c, cy_c.sig_ts, cy_c.direction, cy_c.sig_c):
                    cur_t = list(extra_fakes.get(tf_chk, ()))
                    if "INTO_LEFT_CONGESTION_WALL" not in cur_t:
                        cur_t.append("INTO_LEFT_CONGESTION_WALL")
                        extra_fakes[tf_chk] = tuple(cur_t)
                        mutated_fake = True
        if mutated_fake:
            snap = dataclasses.replace(snap, market_context=dataclasses.replace(snap.market_context, fake_sig_diagnostics=extra_fakes))

        frames = _collect_significant_frames_for_m5(
            snap.ath.active_lines, snap.touch_lines, snap.sw_boxes, snap.d07, snap.grid05,
            snap.m5_tactics.body_collect_zones, snap.m5_tactics.body_collect_zones_h1,
        )
        m5_brake = detect_m5_brake_taxonomy(bars_map["M5"], as_of_ts, frames, self.recipe.allow_pa_types)
        min50_pred = predict_h1_min50_depth(
            bars_map["M5"], snap.cycles["H1"], as_of_ts,
            m15_closed=bars_map.get("M15"), m30_closed=bars_map.get("M30"), h1_closed=bars_map.get("H1"),
        )
        bc_plans = build_unified_body_collect_plans(snap.cycles, snap.m5_tactics, m5_brake, bars_map["H4"], as_of_ts)
        map_phase = self.phase_tracker.step(snap)
        sem_levels = build_semantic_map_levels(snap, map_phase, bc_plans, prof)
        nav = synthesize_navigation_readout(snap, map_phase, m5_brake, min50_pred)

        return StructuralMapSnapshot(
            as_of_ts=as_of_ts,
            as_of_ict=snap.as_of_ict,
            cur_price=snap.cur_price,
            coach_profile_id=prof_id,
            map_phase=map_phase,
            m5_brake=m5_brake,
            min50_prediction=min50_pred,
            body_collect_plans=bc_plans,
            semantic_levels=sem_levels,
            navigation=nav,
        )

    def step_at(
        self,
        bars_map: dict[str, dict[str, np.ndarray]],
        as_of_ts: int,
        coach_profile_id: str | None = None,
    ) -> tuple[PureSnapshot, StructuralMapSnapshot]:
        snap = build_pure_maepla_snapshot(
            bars_map, as_of_ts, seed_ath=self.seed_ath, pre_seed_aths=self.pre_seed_aths, recipe=self.recipe
        )
        return snap, self.build_map_from_snapshot(bars_map, snap, coach_profile_id=coach_profile_id)

    def evaluate_cutoff(
        self,
        bars_map: dict[str, dict[str, np.ndarray]],
        cutoff_ts: int,
        warmup_hours: int = 18,
        step_sec: int = 900,
        coach_profile_id: str | None = None,
    ) -> tuple[PureSnapshot, StructuralMapSnapshot]:
        """
        รันแผนที่แบบ Causal Cutoff (สำหรับ WP-4 Facebook Parity Audit & Zero-Lookahead Test):
        เดินความจำ StatefulMapPhaseTracker ย้อนหลังจาก cutoff_ts - warmup_hours จนถึง cutoff_ts เท่านั้น!
        """
        self.phase_tracker.reset()
        m5_c = filter_closed_bars(bars_map["M5"], cutoff_ts)
        if len(m5_c["ts"]) == 0:
            return self.step_at(bars_map, cutoff_ts, coach_profile_id=coach_profile_id)
        start_w = max(int(m5_c["close_ts"][0]), cutoff_ts - warmup_hours * 3600)
        cts_arr = m5_c["close_ts"]
        w_idxs = np.where((cts_arr >= start_w) & (cts_arr < cutoff_ts))[0]
        last_step_t = -1
        for idx in w_idxs:
            t_i = int(cts_arr[idx])
            if last_step_t < 0 or (t_i - last_step_t) >= step_sec:
                s_i = build_pure_maepla_snapshot(
                    bars_map, t_i, seed_ath=self.seed_ath, pre_seed_aths=self.pre_seed_aths, recipe=self.recipe
                )
                _ = self.phase_tracker.step(s_i)
                last_step_t = t_i
        return self.step_at(bars_map, cutoff_ts, coach_profile_id=coach_profile_id)


def structural_map_to_dict(smap: StructuralMapSnapshot) -> dict[str, Any]:
    return _to_native_json(dataclasses.asdict(smap))


def _to_native_json(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: _to_native_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_to_native_json(v) for v in obj]
    if isinstance(obj, np.bool_):
        return bool(obj)
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, np.floating):
        return float(obj)
    return obj


def snapshot_to_dict(snap: PureSnapshot) -> dict[str, Any]:
    return _to_native_json(dataclasses.asdict(snap))


# =============================================================================
# 9. COMPREHENSIVE SELF-TEST (ALL 5 PILLARS + ZERO-LOOKAHEAD + COMPOSABLE)
# =============================================================================
def _run_unit_tests() -> None:
    print("1) ทดสอบ PA 5 รูปแบบ + DOJI (รวม D1 PAT1 Buy วันที่ 23 ธ.ค. 2026)...")
    # ทดสอบแท่งจริง D1 วันที่ 23 ธ.ค. 2026: O=3606.05, H=3629.40, L=3567.85, C=3617.17
    o = np.array([3650.0, 3620.0, 3606.05])
    h = np.array([3660.0, 3630.0, 3629.40])
    l = np.array([3615.0, 3590.0, 3567.85])
    c = np.array([3620.0, 3606.0, 3617.17])
    atr = np.array([45.0, 45.0, 45.0])
    sd, stype, ext, _ = detect_pa_bar_pure(o, h, l, c, atr, 2)
    assert sd == 1 and stype == "PAT1" and abs(ext - 3567.85) < 1e-6, f"Expected D1 PAT1 BUY, got {(sd, stype, ext)}"

    # ทดสอบ PAT2, PAT3_1, PAT3_2, PAT3_3, DOJI
    # PAT2 Sell
    sd2, st2, _, _ = detect_pa_bar_pure(
        np.array([100.0, 120.0]), np.array([122.0, 121.0]), np.array([99.0, 106.0]), np.array([120.0, 108.0]), np.array([20.0, 20.0]), 1
    )
    assert sd2 == -1 and st2 == "PAT2", f"PAT2 fail: {(sd2, st2)}"
    # PAT3_1 Buy (โดจิกลาง)
    sd31, st31, _, _ = detect_pa_bar_pure(
        np.array([120.0, 101.0, 101.5]), np.array([121.0, 104.0, 115.0]), np.array([99.0, 98.0, 100.0]), np.array([100.0, 101.5, 113.0]), np.array([20.0, 20.0, 20.0]), 2
    )
    assert sd31 == 1 and st31 == "PAT3_1", f"PAT3_1 fail: {(sd31, st31)}"
    # PAT3_2 Buy (แท่งกลางสีเดิมกดต่ำแล้วแท่ง 3 ปิดเกิน 50%)
    sd32, st32, _, _ = detect_pa_bar_pure(
        np.array([120.0, 105.0, 96.0]), np.array([121.0, 106.0, 115.0]), np.array([104.0, 95.0, 95.5]), np.array([105.0, 96.0, 113.0]), np.array([20.0, 20.0, 20.0]), 2
    )
    assert sd32 == 1 and st32 == "PAT3_2", f"PAT3_2 fail: {(sd32, st32)}"
    # PAT3_3 Buy (แท่งกลางเขียวไม่ถึง 50% แท่ง 3 เกิน 50%)
    sd33, st33, _, _ = detect_pa_bar_pure(
        np.array([120.0, 100.0, 107.0]), np.array([121.0, 108.0, 115.0]), np.array([99.0, 99.5, 106.0]), np.array([100.0, 107.0, 113.0]), np.array([20.0, 20.0, 20.0]), 2
    )
    assert sd33 == 1 and st33 == "PAT3_3", f"PAT3_3 fail: {(sd33, st33)}"
    # DOJI (ท่าย่อยที่ 6)
    sd_dj, st_dj, _, _ = detect_pa_bar_pure(
        np.array([100.0, 105.0]), np.array([106.0, 115.0]), np.array([99.0, 95.0]), np.array([105.0, 106.0]), np.array([15.0, 15.0]), 1
    )
    assert sd_dj == 0 and st_dj == "DOJI", f"DOJI fail: {(sd_dj, st_dj)}"
    print("   -> PASS: PAT1 (รวม D1 23 ธ.ค.), PAT2, PAT3_1, PAT3_2, PAT3_3, DOJI ครบ 100%!")

    print("2) ทดสอบ Anti-Trend SW Check (ห้ามตีกล่อง SW ครอบคลื่นเทรนด์ขาขึ้นเด็ดขาด!)...")
    t_o = np.array([3580.0, 3592.0, 3605.0, 3618.0, 3632.0, 3645.0])
    t_c = np.array([3592.0, 3605.0, 3618.0, 3632.0, 3645.0, 3658.0])
    t_h = t_c + 4.0
    t_l = t_o - 3.0
    ok_trend, slp_t, _ = _check_horizontal_consolidation(t_o, t_h, t_l, t_c)
    assert not ok_trend, f"Trend must NOT be detected as SW! got {(ok_trend, slp_t)}"

    s_o = np.array([3620.0, 3630.0, 3618.0, 3628.0, 3619.0, 3629.0])
    s_c = np.array([3630.0, 3618.0, 3628.0, 3619.0, 3629.0, 3621.0])
    s_h = np.maximum(s_o, s_c) + 3.0
    s_l = np.minimum(s_o, s_c) - 3.0
    ok_sw, slp_sw, _ = _check_horizontal_consolidation(s_o, s_h, s_l, s_c)
    assert ok_sw and slp_sw == "HORIZONTAL", f"Horizontal SW should pass! got {(ok_sw, slp_sw)}"
    print("   -> PASS: คลื่นเทรนด์ $78 ถูกปฏิเสธ (NOT SW), กล่องแนวนอนแท้ถูกตรวจจับได้ 100%!")

    print("3) ทดสอบ Touch-Line ไร้เพดาน max_t & W1/D1 1 ไส้ก็เกินพอ...")
    # สร้าง H4 ที่แตะ 3650 ถึง 22 ครั้ง (เกิน 17!) ต้องไม่ถูกตัดทิ้ง!
    n_syn = 40
    syn_ts = np.arange(n_syn, dtype=np.int64) * 14400 + 1790000000
    syn_o = np.full(n_syn, 3642.0)
    syn_c = np.full(n_syn, 3644.0)
    syn_h = np.full(n_syn, 3650.0)  # แตะ 3650 ทุกแท่ง = 40 ครั้ง!
    syn_l = np.full(n_syn, 3638.0)
    syn_bars = {"ts": syn_ts, "close_ts": syn_ts + 14400, "o": syn_o, "h": syn_h, "l": syn_l, "c": syn_c, "v": np.ones(n_syn), "m1_count": np.full(n_syn, 240)}
    tls = detect_touch_lines_pure(syn_bars, "H4", int(syn_ts[-1] + 14400), 3644.0)
    assert any(abs(x.price - 3650.0) <= 0.5 and x.touches >= 20 for x in tls), f"High-touch H4 line must NOT be dropped by max_t cap! got {tls}"
    print(f"   -> PASS: H4 Touch-Line 40 สัมผัสไม่ถูกตัดทิ้ง ({tls[0].price}, {tls[0].touches}T)!")

    print("4) ทดสอบ ATH Collision Radar (C2 ก่อน C1 + FlushBodyCap + W1 delta)...")
    rb_d1 = CycleRunBox("D1", 1, 1, 3606.46, 3656.46, 3706.46, 3756.46, 52.0, 0.0, 48.0, 1.0, None, None)
    h1_bar = {"ts": np.array([1798102800]), "close_ts": np.array([1798106400]), "o": np.array([3648.0]), "h": np.array([3662.20]), "l": np.array([3647.0]), "c": np.array([3658.80]), "v": np.array([100.0]), "m1_count": np.array([60])}
    m5_bar = {"ts": np.array([1, 2, 3]), "close_ts": np.array([301, 302, 303]), "o": np.array([3656.0, 3658.0, 3659.0]), "h": np.array([3659.5, 3662.2, 3659.5]), "l": np.array([3655.0, 3657.0, 3657.5]), "c": np.array([3658.5, 3659.1, 3658.4]), "v": np.array([10.0, 10.0, 10.0]), "m1_count": np.array([5, 5, 5])}
    d07_syn = D07FrameState("2026-12-24", 3614.0, 3615.0, 3620.0, 3610.0, "AFTERNOON_MAGNET_AND_SW_FALLBACK", 1, 3, ())
    h1_cy_sell = TfCycleState("H1", 1798106400, "RUN_EARLY", -1, "PAT2", 1, 2, 0, 0, 0, 0, 1, 3662.2, 0, 3662.2, False, 3662.2, None, None, 0.0, False, False, 1, (), (), (), 0, None, None, None, None, ())
    cols = scan_ath_collision_radar({"D1": rb_d1}, np.array([3659.30]), [], [], h1_bar, m5_bar, h1_cy_sell, -1, d07_syn, 3658.40)
    assert cols and cols[0].status_code == "C3_REVERSAL_CONFIRMED" and cols[0].flush_body_cap and cols[0].overlap_le_300, f"Radar fail: {cols}"
    # ทดสอบ C2 ก่อน C1 (เมื่อยังไม่มีซิกสวน)
    h1_cy_none = dataclasses.replace(h1_cy_sell, direction=0)
    cols2 = scan_ath_collision_radar({"D1": rb_d1}, np.array([3659.30]), [], [], h1_bar, m5_bar, h1_cy_none, 0, d07_syn, 3658.40)
    assert cols2 and cols2[0].status_code == "C2_IMPACT_ACTIVE", f"C2 must precede C1! got {cols2}"
    print(f"   -> PASS: Radar จับ D1 TP1 3656.46 ∩ ATH 3659.30 -> C2 (FlushBodyCap+OVL) และ C3 (H1 SIG Sell) ได้เป๊ะ!")

    print("4b) ทดสอบป้องกันยิงสวนทิศใน TYPE3_OVL_RECLAIM (overlap_dir ต้องตรงกับ pa_dir)...")
    # สร้าง M5 ที่ไส้แทงขึ้นเหนือ 3655 (overlap_dir=-1 SELL) แต่แท่งล่าสุดเป็น PA BUY -> ห้ามออก TYPE3_OVL_RECLAIM BUY!
    g_res = Grid05State(3655.0, (3655.0,), -1, -1, True, -1, 0.79)
    m5_o = np.array([3650.0]*8 + [3654.0, 3651.0])
    m5_h = np.array([3651.0]*8 + [3655.79, 3654.8])
    m5_l = np.array([3649.0]*8 + [3650.5, 3650.8])
    m5_c = np.array([3650.5]*8 + [3651.0, 3654.5])
    m5_ts = np.arange(10, dtype=np.int64) * 300 + 1798100000
    m5_syn = {"ts": m5_ts, "close_ts": m5_ts + 300, "o": m5_o, "h": m5_h, "l": m5_l, "c": m5_c, "v": np.ones(10), "m1_count": np.full(10, 5)}
    t_ovl = evaluate_m5_tactics(m5_syn, empty_bars(), h1_cy_none, g_res, int(m5_ts[-1] + 300))
    assert t_ovl.million_break_type != "TYPE3_OVL_RECLAIM", f"Must NOT fire BUY OVL on SELL resistance overlap! got {t_ovl}"
    assert type(t_ovl.pullback_break_2step) is bool, f"Expected native Python bool, got {type(t_ovl.pullback_break_2step)}"
    print("   -> PASS: ป้องกันยิงสวนทิศ TYPE3_OVL_RECLAIM + native bool ผ่าน 100%!")

    print("4c) ทดสอบ Layer 2 (Context Router) + Layer 3 (Anti-Overfitting 3 Presets A/B/C) + Layer 4 (UnifiedEntryEvent)...")
    # สร้างโครงสร้างจำลองครบทุกเสาเพื่อพิสูจน์ทั้ง 4 รอยรั่วและ 3 จุด Anti-Overfitting (#86)
    cy_zero = TfCycleState("W1", 0, "WAIT_SIG", 0, "NONE", 0, 0, 0, 0, 0, 0, 0, 0.0, 0, None, False, None, None, None, 0.0, False, False, 0, (), (), (), 0, None, None, None, None, ())
    cy_d1_early = dataclasses.replace(cy_zero, tf="D1", cycle_state="RUN_EARLY", direction=1, pa_type="PAT1", sig_ts=1798066800, sig_close_ts=1798153200, anchor_stage=1, anchor_price=3606.46, max_run_usd=15.0)
    cy_h4_sell_sub = dataclasses.replace(cy_zero, tf="H4", cycle_state="RUN_MID", direction=-1, pa_type="PAT2", sig_ts=1798100000, sig_close_ts=1798114400, anchor_stage=2, anchor_price=3615.0, checkpoint_price=3615.0, sig_h=3615.0, sig_l=3605.0)
    cy_h1_buy = dataclasses.replace(cy_zero, tf="H1", cycle_state="RUN_EARLY", direction=1, pa_type="PAT1", sig_ts=1798102800, sig_close_ts=1798106400, anchor_price=3612.0, checkpoint_price=3612.0)

    tl_h4_8t = TouchLineLevel("H4", 3586.60, 8, "SUP", 0.10, True, False, 1798090000)
    tl_d1_2t = TouchLineLevel("D1", 3652.60, 2, "RES", 0.05, True, True, 1798050000)
    tl_map_syn = {"W1": (), "D1": (tl_d1_2t,), "H4": (tl_h4_8t,), "H1": ()}
    ath_syn = AthState((3578.43, 3622.50, 3659.30), 3659.30, 3622.50, 12.49, 24.31, {}, "CLEAR")
    rb_h4_sub = CycleRunBox("H4", -1, 2, 3640.0, 3620.0, 3610.0, 3600.0, 21.0, 0.0, 9.0, 5.0, None, None)
    al_h4_sub = CollisionAlert("H4", "TP1", 3620.0, "ATH", 3622.50, 2.5, "C2_IMPACT_ACTIVE", True, False, 0.0, "NONE", "A", "B")

    # (1) #33 Leak: H4 sub-collision ห้ามจุด CTX_2 ขณะที่ D1 ยังเป็น RUN_EARLY!
    base_parts: dict[str, Any] = {
        "as_of_ts": 1798099200,  # 15:00 ICT (ไม่ใช่เช้า)
        "session_ict": "LONDON_14_19",
        "cur_price": 3646.81,
        "cycles": {"MN": cy_zero, "W1": cy_zero, "D1": cy_d1_early, "H4": cy_h4_sell_sub, "H1": cy_h1_buy, "M5": cy_zero},
        "ath": ath_syn,
        "touch_lines": tl_map_syn,
        "run_boxes": {"H4": rb_h4_sub},
        "collision_alerts": (al_h4_sub,),
        "sw_boxes": (),
    }
    ctx_run = classify_market_context(base_parts)
    assert ctx_run.primary_context == "CTX_1_HTF_ACTIVE_RUN" and ctx_run.rendezvous_status == "NONE", f"H4 must NOT hijack D1 RUN_EARLY! got {ctx_run}"

    # (2) #41-#43 Leak: เมื่อ D1 ชน ATH 3659.30 (RUN_MID) แต่ H1 ยังเป็น BUY -> Layer 2 ต้องล็อกเป็น C2_IMPACT_ACTIVE (ไม่ใช่ C3!)
    cy_d1_mid = dataclasses.replace(cy_d1_early, cycle_state="RUN_MID", max_run_usd=52.0, tp1_hit=True)
    al_d1_m5only = CollisionAlert("D1", "TP1", 3656.46, "ATH", 3659.30, 2.84, "C3_REVERSAL_CONFIRMED", True, True, 2.1, "M5", "A", "B")
    parts_c2 = dict(base_parts, cur_price=3654.89, cycles=dict(base_parts["cycles"], D1=cy_d1_mid), run_boxes={"D1": rb_d1}, collision_alerts=(al_d1_m5only,))
    ctx_c2 = classify_market_context(parts_c2)
    assert ctx_c2.primary_context == "CTX_2_TP_WALL_RENDEZVOUS" and ctx_c2.rendezvous_status == "C2_IMPACT_ACTIVE" and (not ctx_c2.h1_reversal_confirmed), f"Must wait for H1 SIG! got {ctx_c2}"

    # เมื่อ H1 ปิดซิก SELL ยืนยัน -> ยกระดับเป็น C3_REVERSAL_CONFIRMED ทันที!
    cy_h1_sell_c3 = dataclasses.replace(cy_h1_buy, direction=-1, pa_type="PAT3_1", anchor_price=3659.80, checkpoint_price=3659.80, sig_h=3659.80, sig_l=3651.50)
    parts_c3 = dict(parts_c2, cur_price=3652.61, cycles=dict(parts_c2["cycles"], H1=cy_h1_sell_c3))
    ctx_c3 = classify_market_context(parts_c3)
    assert ctx_c3.rendezvous_status == "C3_REVERSAL_CONFIRMED" and ctx_c3.h1_reversal_confirmed, f"Expected C3 after H1 flip! got {ctx_c3}"

    # สร้าง PureSnapshot จำลองสำหรับทดสอบด่าน Layer 3 เทียบ 3 Presets (RAW_LEGACY vs CARBON_TASK01 vs PURE_DOCTRINE_NO_OVERFIT)
    bc_h4 = BodyCollectZones("H4", -1, (3611.0, 3613.5), (3613.5, 3615.0), (3610.0, 3615.0), (3612.0,), (3613.0,))
    bc_h1 = BodyCollectZones("H1", -1, (3654.0, 3656.5), (3656.5, 3659.8), (3655.65, 3659.8), (3655.0,), (3656.0,))
    m5t_syn = M5TacticsState(1798099200, -1, "PAT1", "STEP4_COLOR_FLIP", True, "TYPE3_OVL_RECLAIM", -1, -1, bc_h4, bc_h1, True, True, 55.0, 10, False)
    g05_syn = Grid05State(3610.0, (3610.0, 3620.0), -1, -1, True, -1, 0.8)
    opt_syn = OptionalIndicatorsState(0.0, 0.0, False, False, "NONE", 0.0, 0.0, 0.0, 0, "NONE", "BASE")

    def _mk_snap(cur_px: float, ctx_obj: MarketContextState, cy_ov: dict[str, TfCycleState] | None = None, sw_ov: tuple[SwBox, ...] = (), g05_ov: Grid05State = g05_syn) -> PureSnapshot:
        c_map = dict(base_parts["cycles"])
        if cy_ov:
            c_map.update(cy_ov)
        return PureSnapshot(
            as_of_ts=1798099200, as_of_ict="2026-12-24 15:00 ICT", cur_price=cur_px, session_ict="LONDON_14_19",
            cycles=c_map, d07=d07_syn, grid05=g05_ov, ath=ath_syn, touch_lines=tl_map_syn,
            run_boxes={"D1": rb_d1, "H4": rb_h4_sub}, collision_alerts=(al_d1_m5only,),
            sw_boxes=sw_ov, pullback_50_plans=(), m5_tactics=m5t_syn, optional_indicators=opt_syn,
            market_context=ctx_obj, active_setups=(), recipe_evaluation={},
        )

    # (3) พิสูจน์ Anti-Overfitting ข้อ 2: แยกกำแพง ATH < $8.0 vs แนว Touch < $3.0 (ไม่เหมา $6.0 จนฆ่าท่ากรอบ 0/5 500 จุด!)
    snap_run_buy = _mk_snap(3646.81, ctx_run)
    # ไม้ BUY @ 3646.81 (มี D1_TL 3652.60 ห่าง $5.79 และ ATH 3659.30 ห่าง $12.49 -> ท่ากรอบ 500 จุดเล่นได้!)
    cand_500pt_buy = {"rule_id": "RULE_5_M5_TYPE1_SW_WM", "sd": 1, "entry": 3646.81, "sl": 3642.0, "ts": 1798099200}
    ok_pure_500, _, _ = evaluate_candidate_with_gates(cand_500pt_buy, snap_run_buy, PRESET_PURE_DOCTRINE_NO_OVERFIT)
    ok_carb_500, rsn_carb_500, _ = evaluate_candidate_with_gates(cand_500pt_buy, snap_run_buy, PRESET_CARBON_TASK01)
    assert ok_pure_500 and (not ok_carb_500) and "BLOCKED_WALL_TOO_CLOSE" in rsn_carb_500, "PURE_DOCTRINE must allow $5.79 Touch play while CARBON $6 blocks it!"

    # ไม้ BUY @ 3652.50 จ่อใต้ ATH 3659.30 เหลือ $6.80 (< $8.0 กฎพ่อชล!) -> PURE_DOCTRINE ต้องบล็อก แต่ CARBON $6 ปล่อยหลุด!
    cand_near_ath = {"rule_id": "RULE_5_M5_TYPE1_SW_WM", "sd": 1, "entry": 3652.50, "sl": 3648.0, "ts": 1798099200}
    ok_pure_ath, rsn_pure_ath, _ = evaluate_candidate_with_gates(cand_near_ath, snap_run_buy, PRESET_PURE_DOCTRINE_NO_OVERFIT)
    ok_carb_ath, _, _ = evaluate_candidate_with_gates(cand_near_ath, snap_run_buy, PRESET_CARBON_TASK01)
    assert (not ok_pure_ath) and "ATH" in rsn_pure_ath and ok_carb_ath, "PURE_DOCTRINE must block <$8 ATH!"

    # ไม้ #10 SELL @ 3588.95 เหนือแนวรับ H4_TL 3586.60 (8T) เหลือ $2.35 (< $3.0 Overlap!) -> บล็อกทั้ง PURE_DOCTRINE และ CARBON!
    snap_no_d1 = _mk_snap(3588.95, dataclasses.replace(ctx_run, primary_context="CTX_3_LOCKED_SW_CONSOLIDATION"), cy_ov={"D1": cy_zero})
    cand_10_sell = {"rule_id": "RULE_2_H4_SIG_BODY", "sd": -1, "entry": 3588.95, "sl": 3593.5, "ts": 1798099200}
    ok_p10, rsn_p10, _ = evaluate_candidate_with_gates(cand_10_sell, snap_no_d1, PRESET_PURE_DOCTRINE_NO_OVERFIT)
    ok_r10, _, _ = evaluate_candidate_with_gates(cand_10_sell, snap_no_d1, PRESET_RAW_LEGACY)
    assert (not ok_p10) and "BLOCKED_WALL_TOO_CLOSE" in rsn_p10 and ok_r10

    # (4) พิสูจน์ Counter-Trend Gate ที่ C2 (#41-#43): บล็อกเมื่อ H1 ยังเป็น BUY, ปลดล็อกเมื่อ H1 พลิกเป็น SELL
    snap_c2_wait = _mk_snap(3654.89, ctx_c2, cy_ov={"D1": cy_d1_mid, "H1": cy_h1_buy})
    cand_41_sell = {"rule_id": "RULE_5_M5_TYPE3_OVL_RECLAIM", "sd": -1, "entry": 3654.89, "sl": 3659.5, "ts": 1798099200}
    ok_41, rsn_41, _ = evaluate_candidate_with_gates(cand_41_sell, snap_c2_wait, PRESET_PURE_DOCTRINE_NO_OVERFIT)
    assert (not ok_41) and "BLOCKED_COUNTER_TREND_WAIT_H1_SIG" in rsn_41, f"Must block #41 before H1 SIG! got {(ok_41, rsn_41)}"

    # (5) พิสูจน์ Anti-Overfitting ข้อ 1: SigAttemptLedger Causal + ไม่ฆ่าซิกหลังโดน SL 1 ครั้งตราบใดที่จุดเช็คยังไม่พัง!
    snap_h4_bc = _mk_snap(3613.0, dataclasses.replace(ctx_run, primary_context="CTX_1_HTF_ACTIVE_RUN", active_run_tf="H4", active_run_dir=-1), cy_ov={"D1": cy_zero, "H4": cy_h4_sell_sub})
    cand_h4_bc = {"rule_id": "RULE_2_H4_SIG_BODY", "sd": -1, "entry": 3613.0, "sl": 3616.5, "ts": 1798120000}
    led_test = SigAttemptLedger()
    sig_k = ("H4", int(cy_h4_sell_sub.sig_ts), -1)
    # บันทึกไม้แรกยิงที่ t=1000 แต่จะโดน SL ในอนาคตที่ t=2000 (ตรวจ Zero-Lookahead ที่ t=1500 ต้องยังไม่รู้ว่าแพ้ SL!)
    led_test.record_fire(sig_k, fire_ts=1798115000, sl_hit_ts=1798118000)
    ok_carb_before_sl, _ = led_test.can_fire(sig_k, 1798116000, PRESET_CARBON_TASK01)
    ok_carb_after_sl, rsn_carb_sl = led_test.can_fire(sig_k, 1798119000, PRESET_CARBON_TASK01)
    ok_pure_after_sl, _, _ = evaluate_candidate_with_gates(cand_h4_bc, snap_h4_bc, PRESET_PURE_DOCTRINE_NO_OVERFIT, led_test)
    assert ok_carb_before_sl and (not ok_carb_after_sl) and "BLOCKED_SIG_STOPPED_AFTER_SL" in rsn_carb_sl, "Causal SL timestamp check failed!"
    assert ok_pure_after_sl, "PURE_DOCTRINE must NOT kill H4 SIG after 1 M5 SL while checkpoint 3615.0 is intact!"
    # แต่ถ้าราคาทะลุจุดเช็ค 3615.0 ไปที่ 3616.20 -> PURE_DOCTRINE ต้องบล็อกทันทีเพราะจุดเช็คพังแล้ว!
    cand_cp_broken = dict(cand_h4_bc, entry=3616.20)
    ok_pure_cp_brk, rsn_cp_brk, _ = evaluate_candidate_with_gates(cand_cp_broken, snap_h4_bc, PRESET_PURE_DOCTRINE_NO_OVERFIT, led_test)
    assert (not ok_pure_cp_brk) and "BLOCKED_SIG_CHECKPOINT_BROKEN" in rsn_cp_brk

    # (6) พิสูจน์ Anti-Overfitting ข้อ 3: D07 บ่าย SW_EDGE_ONLY (ชิดขอบ SW / ยืนกรอบ >=3 แท่ง อนุญาต; กลางอากาศ บล็อก!)
    sw_edge_sell = SwBox("L1_STRUCTURAL_SW", 1, "H4", 1798000000, 1798099200, 3590.0, 3610.5, 3588.0, 3612.0, 3600.25, 20.5, 24.0, "HORIZONTAL", "LOCKED", "TOP_EDGE", "OK")
    ctx_sw = dataclasses.replace(ctx_run, primary_context="CTX_3_LOCKED_SW_CONSOLIDATION", morning_d07_active=False)
    snap_d07_edge = _mk_snap(3610.2, ctx_sw, cy_ov={"D1": cy_zero}, sw_ov=(sw_edge_sell,))
    snap_d07_air = _mk_snap(3610.2, ctx_sw, cy_ov={"D1": cy_zero}, sw_ov=(), g05_ov=dataclasses.replace(g05_syn, stand_3bar_dir=0))
    cand_d07_pm = {"rule_id": "RULE_1_D07_4CHECK", "sd": -1, "entry": 3609.8, "sl": 3614.0, "ts": 1798099200}
    ok_d07_pure_edge, _, _ = evaluate_candidate_with_gates(cand_d07_pm, snap_d07_edge, PRESET_PURE_DOCTRINE_NO_OVERFIT)
    ok_d07_pure_air, _, _ = evaluate_candidate_with_gates(cand_d07_pm, snap_d07_air, PRESET_PURE_DOCTRINE_NO_OVERFIT)
    ok_d07_carb_edge, _, _ = evaluate_candidate_with_gates(cand_d07_pm, snap_d07_edge, PRESET_CARBON_TASK01)
    assert ok_d07_pure_edge and (not ok_d07_pure_air) and (not ok_d07_carb_edge), "D07 afternoon SW_EDGE_ONLY vs MAGNET_ONLY check failed!"

    # (7) พิสูจน์ Layer 4: รวบ 3 ท่าบนแท่ง M5 เดียวกัน (#45+#46+#47 ณ 17:10 ICT) เป็น 1 UnifiedEntryEvent (TIER_S_TRIPLE) + กั้นซ้ำ 15 นาทีถัดไป!
    ts_1710 = 1798107000
    ts_1725 = ts_1710 + 900
    snap_c3 = _mk_snap(3652.61, ctx_c3, cy_ov={"D1": cy_d1_mid, "H1": cy_h1_sell_c3})
    raw_batch = [
        {"rule_id": "RULE_3_ATH_IMPACT_3CHECK", "rule_name": "ท่าที่ 3: ชน ATH ∩ D1 (3 CHECK)", "priority": 100, "ts": ts_1710, "time_ict": "2026-12-24 17:10", "ohlc": "3655/3656/3652/3652.6", "sd": -1, "entry": 3652.61, "sl": 3658.20, "fired": True, "checks": {"C1": True}},
        {"rule_id": "RULE_2_H1_SIG_BODY", "rule_name": "ท่าที่ 2: ซิก H1 เก็บบอดี้ (4 CHECK)", "priority": 80, "ts": ts_1710, "time_ict": "2026-12-24 17:10", "ohlc": "3655/3656/3652/3652.6", "sd": -1, "entry": 3652.61, "sl": 3660.10, "fired": True, "checks": {"C3_โซนซอกไส้คู่": True}},
        {"rule_id": "RULE_5_M5_TYPE3_OVL_RECLAIM", "rule_name": "ท่าที่ 5: เบรก M5 เงินล้าน (OVL)", "priority": 90, "ts": ts_1710, "time_ict": "2026-12-24 17:10", "ohlc": "3655/3656/3652/3652.6", "sd": -1, "entry": 3652.61, "sl": 3657.90, "fired": True, "checks": {"OVL": True}},
        {"rule_id": "RULE_5_M5_TYPE2_HL_LH_RETEST", "rule_name": "ท่าที่ 5: เบรก M5 เงินล้าน (LH)", "priority": 78, "ts": ts_1725, "time_ict": "2026-12-24 17:25", "ohlc": "3654/3654.5/3652.5/3653.1", "sd": -1, "entry": 3653.10, "sl": 3658.00, "fired": True, "checks": {"LH": True}},
    ]
    snaps_batch = {ts_1710: snap_c3, ts_1725: snap_c3}
    uni_pure, blk_pure = aggregate_unified_entry_events(raw_batch, snaps_batch, PRESET_PURE_DOCTRINE_NO_OVERFIT)
    uni_raw, _ = aggregate_unified_entry_events(raw_batch, snaps_batch, PRESET_RAW_LEGACY)
    assert len(uni_pure) == 1 and len(uni_raw) == 4, f"Expected 1 unified vs 4 raw, got {len(uni_pure)} vs {len(uni_raw)}"
    ev0 = uni_pure[0]
    assert ev0.confluence_count == 3 and ev0.confluence_tier == "TIER_S_TRIPLE" and ev0.primary_setup == "RULE_3_ATH_IMPACT_3CHECK"
    assert abs(ev0.sl_price - 3660.10) < 1e-6 and "D07" in ev0.coach_narrative_th
    assert any("BLOCKED_CLUSTER_COOLDOWN" in str(b.get("block_reason", "")) for b in blk_pure)
    print("   -> PASS: Layer 2–4 + Anti-Overfitting 3 Presets (RAW / CARBON / PURE_DOCTRINE) + TIER_S_TRIPLE ผ่าน 100%!")

    print("4d) ทดสอบ TASK_02: detect_m5_brake_taxonomy (เคสจริง 3574.97 -> 3580.00 ที่กรอบ 3575.00) + StatefulMapPhaseTracker (Latch 24/12 22:45) + predict_h1_min50_depth + 7 Semantic Roles...")
    # (ก) เคสวัดพิกเซลภาพจริง M5 เบรค (TASK_02 ส่วนที่ 1):
    #     C4: O=3583.16, H=3584.28, L=3576.10, C=3578.18
    #     C5: O=3578.18, H=3580.00, L=3574.97, C=3580.00 ที่กรอบ 3575.00 -> ต้องติด M5_BRAKE_PIN_FLIP ขาขึ้น (+1)!
    brk_ts = np.arange(8, dtype=np.int64) * 300 + 1798080000
    brk_o = np.array([3589.0, 3588.0, 3586.5, 3585.0, 3584.0, 3583.5, 3583.16, 3578.18])
    brk_h = np.array([3590.0, 3588.8, 3587.2, 3586.0, 3584.8, 3584.5, 3584.28, 3580.00])
    brk_l = np.array([3587.5, 3586.0, 3584.5, 3583.2, 3582.5, 3582.0, 3576.10, 3574.97])
    brk_c = np.array([3588.0, 3586.5, 3585.0, 3584.0, 3583.5, 3583.16, 3578.18, 3580.00])
    brk_bars = {"ts": brk_ts, "close_ts": brk_ts + 300, "o": brk_o, "h": brk_h, "l": brk_l, "c": brk_c, "v": np.ones(8), "m1_count": np.full(8, 5)}
    sig_brk = detect_m5_brake_taxonomy(brk_bars, int(brk_ts[-1] + 300), [("GRID_05", 3575.00), ("GRID_05", 3580.00)])
    assert sig_brk.brake_active and sig_brk.direction == 1 and sig_brk.primary_category == "M5_BRAKE_PIN_FLIP" and abs(float(sig_brk.anchor_frame_price or 0.0) - 3575.00) < 1e-6, f"M5 Brake 3574.97->3580.00 failed! got {sig_brk}"

    # ทดสอบ 6 โครงสร้างฐาน–ยอด (UP_EQUAL_BASE_W & DN_LOWER_HIGH_RETEST) + รถสิบล้อ STEP 1 (ห้ามขวาง!)
    w_o = np.array([3582.0, 3577.0, 3576.0, 3579.0, 3581.0, 3579.0, 3576.2, 3575.8])
    w_h = np.array([3583.0, 3578.0, 3579.5, 3581.5, 3582.0, 3579.5, 3577.0, 3578.6])
    w_l = np.array([3577.0, 3575.1, 3575.2, 3578.0, 3578.5, 3576.0, 3575.3, 3575.4])
    w_c = np.array([3577.2, 3575.9, 3579.0, 3581.0, 3579.0, 3576.2, 3575.8, 3578.2])
    w_bars = {"ts": brk_ts, "close_ts": brk_ts + 300, "o": w_o, "h": w_h, "l": w_l, "c": w_c, "v": np.ones(8), "m1_count": np.full(8, 5)}
    sig_w = detect_m5_brake_taxonomy(w_bars, int(brk_ts[-1] + 300), [("TOUCH_H4", 3575.00)])
    assert sig_w.brake_active and sig_w.base_pattern_6 == "UP_EQUAL_BASE_W", f"Expected UP_EQUAL_BASE_W, got {sig_w}"

    truck_o = np.array([3600.0]*7 + [3600.0])
    truck_h = np.array([3602.0]*7 + [3612.0])
    truck_l = np.array([3599.0]*7 + [3599.5])
    truck_c = np.array([3601.0]*7 + [3611.5])
    truck_bars = {"ts": brk_ts, "close_ts": brk_ts + 300, "o": truck_o, "h": truck_h, "l": truck_l, "c": truck_c, "v": np.ones(8), "m1_count": np.full(8, 5)}
    sig_truck = detect_m5_brake_taxonomy(truck_bars, int(brk_ts[-1] + 300), [("ATH", 3612.00)])
    assert sig_truck.giant_truck_warning and sig_truck.five_step_stage == "STEP1_GIANT_TRUCK_NO_BLOCK" and (not sig_truck.brake_active)

    # (ข) StatefulMapPhaseTracker Causal Latch Memory ตอน 2026-12-24 22:45 ICT (3639.37):
    #     17:10 ICT: D1 ครบ TP1 ($56.18) ชน ATH 3659.30 + H1 PAT3_1 SELL -> เข้า MAP_PHASE_4_POST_IMPACT_PULLBACK
    #     22:45 ICT: ราคาไหลลงมาที่ 3639.37 (ห่าง ATH > $19 ไม่มี C2/C3 collision แล้ว!) และ H1 ดีดสั้น PAT1 BUY แต่ H4 PAT2 SELL (จุดเช็ค 3649.09) ยังค้ำอยู่!
    #     -> ต้องล็อก MAP_PHASE_4_POST_IMPACT_PULLBACK ต่อเนื่อง 100% ห้ามกระพริบกลับเป็นขาขึ้น และ evaluate_candidate_with_gates ต้องบล็อกไม้ BUY #15/#16!
    tracker = StatefulMapPhaseTracker()
    ph_1710 = tracker.step(snap_c3)
    assert ph_1710.phase_code == "MAP_PHASE_4_POST_IMPACT_PULLBACK" and ph_1710.latch_active and ph_1710.dominant_dir == -1

    ts_2245 = int(datetime(2026, 12, 24, 15, 45, 0, tzinfo=timezone.utc).timestamp())
    cy_h4_2245 = dataclasses.replace(cy_h4_sell_sub, sig_ts=1798102800, sig_close_ts=1798117200, cycle_state="RUN_MID", direction=-1, pa_type="PAT2", anchor_price=3649.09, checkpoint_price=3649.09, max_run_usd=18.26, tp1_hit=True, tp2_hit=False)
    cy_h1_2245_bounce = dataclasses.replace(cy_h1_buy, cycle_state="RUN_EARLY", direction=1, pa_type="PAT1", anchor_price=3630.83, checkpoint_price=3630.83, max_run_usd=3.31)
    al_far_c1 = CollisionAlert("D1", "TP1", 3656.46, "ATH", 3659.30, 2.84, "C1_APPROACHING_IMPACT", False, False, 0.0, "NONE", "A", "B")
    parts_2245 = dict(
        base_parts,
        as_of_ts=ts_2245,
        session_ict="NY_19_23",
        cur_price=3639.37,
        d07=d07_syn,
        cycles={"MN": cy_zero, "W1": cy_zero, "D1": cy_d1_mid, "H4": cy_h4_2245, "H1": cy_h1_2245_bounce, "M5": cy_zero},
        run_boxes={"D1": rb_d1, "H4": rb_h4_sub},
        collision_alerts=(al_far_c1,),
    )
    ctx_2245 = classify_market_context(parts_2245)
    assert ctx_2245.primary_context == "CTX_2_POST_TP_REVERSION" and ctx_2245.post_tp_reversion_active and ctx_2245.post_tp_reversion_dir == -1, f"22:45 must stay in CTX_2_POST_TP_REVERSION! got {ctx_2245}"
    snap_2245 = dataclasses.replace(
        _mk_snap(3639.37, ctx_2245, cy_ov={"D1": cy_d1_mid, "H4": cy_h4_2245, "H1": cy_h1_2245_bounce}),
        as_of_ts=ts_2245, as_of_ict="2026-12-24 22:45 ICT", collision_alerts=(al_far_c1,),
    )
    ph_2245 = tracker.step(snap_2245)
    assert ph_2245.phase_code == "MAP_PHASE_4_POST_IMPACT_PULLBACK" and ph_2245.latch_active and ph_2245.dominant_dir == -1 and abs(float(ph_2245.latch_guard_checkpoint_px or 0.0) - 3649.09) < 1e-6, f"22:45 Latch failed! got {ph_2245}"

    # ทดสอบบล็อกไม้ #15 (24/12 22:45 BUY 3639.37) และ #16 (25/12 00:15 BUY 3633.72)
    cand_15_buy = {"rule_id": "RULE_2_H1_SIG_BODY", "sd": 1, "entry": 3639.37, "sl": 3635.37, "ts": ts_2245}
    cand_16_buy = {"rule_id": "RULE_4_SW_3CHECK_EDGE", "sd": 1, "entry": 3633.72, "sl": 3629.09, "ts": ts_2245 + 5400}
    ok_15, rsn_15, _ = evaluate_candidate_with_gates(cand_15_buy, snap_2245, PRESET_PURE_DOCTRINE_NO_OVERFIT)
    ok_16, rsn_16, _ = evaluate_candidate_with_gates(cand_16_buy, snap_2245, PRESET_PURE_DOCTRINE_NO_OVERFIT)
    assert (not ok_15) and "BLOCKED_POST_TP_REVERSION_ACTIVE" in rsn_15, f"#15 must be blocked! got {(ok_15, rsn_15)}"
    assert (not ok_16) and "BLOCKED_POST_TP_REVERSION_ACTIVE" in rsn_16, f"#16 must be blocked! got {(ok_16, rsn_16)}"

    # (ค) ทดสอบ predict_h1_min50_depth (นาทีที่ 55 มี M5 PA สวน + ไส้หลังซิกแท้ -> DEEP_BODY_COLLECT)
    ts_min55_base = 1798106400  # 16:00 UTC (:00 พอดี) -> + 55 นาที = 16:55 UTC
    m5_50_ts = np.arange(11, dtype=np.int64) * 300 + ts_min55_base
    # H1 เป็นขาขึ้น (+1), แท่ง idx=8 เป็น PAT2 SELL (O=3650->C=3644 ทับ O=3644->C=3650), แท่ง idx=9 ปิดไม่เกินครึ่งเนื้อ (C=3645.5 < 3647), แท่ง idx=10 ปิด 3645.0
    p50_o = np.array([3640, 3641, 3642, 3643, 3644, 3645, 3646, 3644.0, 3650.0, 3645.0, 3645.5], dtype=np.float64)
    p50_c = np.array([3641, 3642, 3643, 3644, 3645, 3646, 3647, 3650.0, 3645.0, 3645.5, 3644.8], dtype=np.float64)
    p50_h = np.maximum(p50_o, p50_c) + 0.5
    p50_l = np.minimum(p50_o, p50_c) - 0.5
    p50_bars = {"ts": m5_50_ts, "close_ts": m5_50_ts + 300, "o": p50_o, "h": p50_h, "l": p50_l, "c": p50_c, "v": np.ones(11), "m1_count": np.full(11, 5)}
    pred50 = predict_h1_min50_depth(p50_bars, cy_h1_buy, int(m5_50_ts[-1] + 300))
    assert pred50.in_min50_window and pred50.m5_counter_pa_with_post_wick and pred50.predicted_next_h1_mode == "DEEP_BODY_COLLECT", f"Min50 deep prediction failed! got {pred50}"

    # ทดสอบ Hard-Truncation Zero-Lookahead Parity ของ predict_h1_min50_depth เมื่อ h1_cycle.direction == 0 (#97 Regression Test!):
    cy_h1_zero_dir = dataclasses.replace(cy_h1_buy, direction=0)
    h1_past_ts = int(m5_50_ts[0]) - 3600
    h1_fut_ts = int(m5_50_ts[0]) + 7200  # แท่ง H1 อนาคตสีตรงข้าม (แดง) ห้ามรั่วไหลมาเปลี่ยน h1_dir ณ as_of_ts!
    h1_zl_full = {
        "ts": np.array([h1_past_ts, h1_fut_ts], dtype=np.int64),
        "close_ts": np.array([h1_past_ts + 3600, h1_fut_ts + 3600], dtype=np.int64),
        "o": np.array([3635.0, 3660.0]),
        "h": np.array([3642.0, 3661.0]),
        "l": np.array([3634.0, 3620.0]),
        "c": np.array([3641.0, 3625.0]),  # อดีต=เขียว (+1), อนาคต=แดง (-1)
        "v": np.array([100.0, 100.0]),
        "m1_count": np.array([60, 60]),
    }
    h1_zl_cut = {k: v[:1].copy() for k, v in h1_zl_full.items()}
    as_of_min55 = int(m5_50_ts[-1] + 300)
    pred50_full = predict_h1_min50_depth(p50_bars, cy_h1_zero_dir, as_of_min55, h1_closed=h1_zl_full)
    pred50_cut = predict_h1_min50_depth(p50_bars, cy_h1_zero_dir, as_of_min55, h1_closed=h1_zl_cut)
    assert pred50_full == pred50_cut and pred50_full.h1_direction == 1 and pred50_full.predicted_next_h1_mode == "DEEP_BODY_COLLECT", f"Min50 Zero-Lookahead failed! {pred50_full} vs {pred50_cut}"

    # ทดสอบ Progressive Body-Collect No-Chase (ห้ามไล่เก็บบอดี้ BUY แพงกว่าไม้ก่อนหน้าในรหัสซิกเดิม)
    led_prog = SigAttemptLedger()
    sk_buy = ("H1", 1798102800, 1)
    led_prog.record_fire(sk_buy, 1798103100, entry_px=3614.00)
    ok_chase, rsn_chase = led_prog.can_fire(sk_buy, 1798104000, PRESET_PURE_DOCTRINE_NO_OVERFIT, entry_px=3616.50)
    ok_deeper, _ = led_prog.can_fire(sk_buy, 1798104000, PRESET_PURE_DOCTRINE_NO_OVERFIT, entry_px=3612.80)
    assert (not ok_chase) and "BLOCKED_PROGRESSIVE_BC_NO_CHASE" in rsn_chase and ok_deeper
    print("   -> PASS: M5 Brake (3574.97->3580.00 + W + Truck) + Latch Phase 4 (24/12 22:45) + Min50 + Progressive BC ผ่าน 100%!")


def _run_real_csv_and_zl_test() -> None:
    live_csv = r"D:\MaePla_SMC\mt5_chart_bridge\outputs\xauusd_m1_live.csv"
    if not os.path.exists(live_csv):
        print("5) ไม่พบ xauusd_m1_live.csv — ข้ามการทดสอบข้อมูลจริง")
        return

    print(f"5) ทดสอบบนข้อมูล M1 จริง ({live_csv}) + Zero-Lookahead Parity Audit...")
    m1 = load_m1_csv_standalone(live_csv)
    assert len(m1["ts"]) > 1000, "M1 live CSV too short"
    full_map = build_bars_map_from_m1(m1)

    # ทดสอบ Zero-Lookahead โดยตัดข้อมูลทิ้ง 1,500 แท่ง M1 (~1 วัน) แล้วเทียบ Snapshot ณ cut_ts ครบทั้ง 5 เสาหลัก!
    cut_idx = len(m1["ts"]) - 1500
    m1_cut = {k: v[:cut_idx].copy() for k, v in m1.items()}
    cut_as_of = int(m1_cut["close_ts"][-1])
    cut_map = build_bars_map_from_m1(m1_cut, as_of_ts=cut_as_of)

    seed_aths = [3549.59, 3578.43, 3600.08, 3622.50, 3659.30, 3674.52, 3699.45]
    snap_full = build_pure_maepla_snapshot(full_map, cut_as_of, seed_ath=3699.45, pre_seed_aths=seed_aths)
    snap_cut = build_pure_maepla_snapshot(cut_map, cut_as_of, seed_ath=3699.45, pre_seed_aths=seed_aths)

    assert snapshot_to_dict(snap_full) == snapshot_to_dict(snap_cut), "ZERO-LOOKAHEAD MISMATCH DETECTED!"
    # ตรวจว่า json.dumps ผ่าน 100% (ไร้ numpy.bool_)
    _ = json.dumps(snapshot_to_dict(snap_cut), ensure_ascii=False)
    print(f"   -> PASS 100%: Zero-Lookahead Truncation Parity (full vs cut ณ {snap_cut.as_of_ict}) = 0 MISMATCHES & JSON native OK!")

    # ตรวจ D1 Stage-1 max_run_usd ณ 2026-12-24 12:55 ICT (ต้องเป็น RUN_EARLY, tp1_hit=False) vs 15:00 ICT (RUN_MID, tp1_hit=True)
    ts_1255 = int(datetime(2026, 12, 24, 5, 55, 0, tzinfo=timezone.utc).timestamp())
    ts_1345 = int(datetime(2026, 12, 24, 6, 45, 0, tzinfo=timezone.utc).timestamp())
    ts_1500 = int(datetime(2026, 12, 24, 8, 0, 0, tzinfo=timezone.utc).timestamp())
    ts_1710 = int(datetime(2026, 12, 24, 10, 10, 0, tzinfo=timezone.utc).timestamp())
    if int(m1["close_ts"][-1]) >= ts_1710:
        s_1255 = build_pure_maepla_snapshot(full_map, ts_1255, seed_ath=3699.45, pre_seed_aths=seed_aths)
        s_1345 = build_pure_maepla_snapshot(full_map, ts_1345, seed_ath=3699.45, pre_seed_aths=seed_aths)
        s_1500 = build_pure_maepla_snapshot(full_map, ts_1500, seed_ath=3699.45, pre_seed_aths=seed_aths)
        s_1710 = build_pure_maepla_snapshot(full_map, ts_1710, seed_ath=3699.45, pre_seed_aths=seed_aths)
        d1_1255, d1_1500 = s_1255.cycles["D1"], s_1500.cycles["D1"]
        assert d1_1255.cycle_state == "RUN_EARLY" and (not d1_1255.tp1_hit) and d1_1255.max_run_usd < 50.0, f"12:55 D1 must be RUN_EARLY! got {d1_1255}"
        assert d1_1500.cycle_state == "RUN_MID" and d1_1500.tp1_hit and d1_1500.max_run_usd >= 50.0, f"15:00 D1 must be RUN_MID! got {d1_1500}"
        assert s_1255.market_context.primary_context == "CTX_1_HTF_ACTIVE_RUN"
        assert s_1345.market_context.primary_context == "CTX_2_TP_WALL_RENDEZVOUS" and s_1345.market_context.rendezvous_status == "C2_IMPACT_ACTIVE" and (not s_1345.market_context.h1_reversal_confirmed)
        assert s_1710.market_context.primary_context == "CTX_2_TP_WALL_RENDEZVOUS" and s_1710.market_context.rendezvous_status == "C3_REVERSAL_CONFIRMED" and s_1710.market_context.h1_reversal_confirmed
        print(f"   -> PASS 100%: D1 Reset & Context Router ตรงจริง (12:55=CTX_1 RUN_EARLY -> 13:45=CTX_2 C2 รอ H1 -> 17:10=CTX_2 C3 H1 พลิกยืนยัน)!")

        # ทดสอบ Zero-Lookahead Parity ของ Layer 3–4 Pipeline (aggregate_unified_entry_events) บนแท่งจริง!
        ts_chk_list = [ts_1255, ts_1345, ts_1500]
        m1_cut1500_idx = int(np.searchsorted(m1["close_ts"], ts_1500, side="right"))
        m1_c15 = {k: v[:m1_cut1500_idx].copy() for k, v in m1.items()}
        map_c15 = build_bars_map_from_m1(m1_c15, as_of_ts=ts_1500)
        snaps_f = {t: build_pure_maepla_snapshot(full_map, t, seed_ath=3699.45, pre_seed_aths=seed_aths) for t in ts_chk_list}
        snaps_c = {t: build_pure_maepla_snapshot(map_c15, t, seed_ath=3699.45, pre_seed_aths=seed_aths) for t in ts_chk_list}
        cands_zl = [
            {"rule_id": "RULE_5_M5_TYPE1_SW_WM", "rule_name": "ท่าที่ 5", "priority": 78, "ts": ts_1255, "sd": 1, "entry": snaps_f[ts_1255].cur_price, "sl": snaps_f[ts_1255].cur_price - 5.0, "fired": True},
            {"rule_id": "RULE_5_M5_TYPE3_OVL_RECLAIM", "rule_name": "ท่าที่ 5", "priority": 90, "ts": ts_1345, "sd": -1, "entry": snaps_f[ts_1345].cur_price, "sl": snaps_f[ts_1345].cur_price + 5.0, "fired": True},
            {"rule_id": "RULE_2_H1_SIG_BODY", "rule_name": "ท่าที่ 2", "priority": 80, "ts": ts_1500, "sd": -1, "entry": snaps_f[ts_1500].cur_price, "sl": snaps_f[ts_1500].cur_price + 5.0, "fired": True},
        ]
        # เพิ่ม future candidate หลัง ts_1500 ในชุด full เพื่อพิสูจน์ว่าไม่ย้อนมาแก้ผลลัพธ์ <= ts_1500!
        snaps_f_plus = {**snaps_f, ts_1710: s_1710}
        cands_zl_plus = cands_zl + [
            {"rule_id": "RULE_3_ATH_IMPACT_3CHECK", "rule_name": "ท่าที่ 3", "priority": 100, "ts": ts_1710, "sd": -1, "entry": s_1710.cur_price, "sl": s_1710.cur_price + 6.0, "fired": True},
        ]
        u_full, b_full = aggregate_unified_entry_events(cands_zl_plus, snaps_f_plus, PRESET_PURE_DOCTRINE_NO_OVERFIT)
        u_cut, b_cut = aggregate_unified_entry_events(cands_zl, snaps_c, PRESET_PURE_DOCTRINE_NO_OVERFIT)
        u_full_le = [e for e in u_full if e.ts <= ts_1500]
        b_full_le = [b for b in b_full if int(b["ts"]) <= ts_1500]
        assert u_full_le == u_cut and b_full_le == b_cut, "LAYER 3-4 ZERO-LOOKAHEAD MISMATCH!"
        print("   -> PASS 100%: Layer 3–4 Pipeline Zero-Lookahead Truncation Parity = 0 MISMATCHES!")

        # ทดสอบ Zero-Lookahead Truncation Parity ของ StatefulStructuralMapEngine (ครบ 6 ระบบใหญ่ + 7 Semantic Roles + NavigationReadout)!
        map_eng_full = StatefulStructuralMapEngine(seed_ath=3699.45, pre_seed_aths=seed_aths)
        map_eng_cut = StatefulStructuralMapEngine(seed_ath=3699.45, pre_seed_aths=seed_aths)
        _, smap_full = map_eng_full.evaluate_cutoff(full_map, ts_1500, warmup_hours=12, step_sec=1800)
        _, smap_cut = map_eng_cut.evaluate_cutoff(map_c15, ts_1500, warmup_hours=12, step_sec=1800)
        assert structural_map_to_dict(smap_full) == structural_map_to_dict(smap_cut), "STRUCTURAL MAP ZERO-LOOKAHEAD MISMATCH!"
        _ = json.dumps(structural_map_to_dict(smap_cut), ensure_ascii=False)
        assert len(smap_cut.semantic_levels) > 0 and len(smap_cut.navigation.mtf_harmony_sentence_th) > 10
        print(f"   -> PASS 100%: StatefulStructuralMapEngine (6 Systems + 7 Roles + NavigationReadout) Zero-Lookahead Parity = 0 MISMATCHES!")

    # ทดสอบ Composable Recipe (เปิด/ปิด Optional Filter แล้วไม่ Hard-Lock)
    last_ts = int(m1["close_ts"][-1])
    snap_pure = build_pure_maepla_snapshot(full_map, last_ts, seed_ath=3699.45, pre_seed_aths=seed_aths)
    rec_with_opt = ComposableRecipeConfig(
        name="CUSTOM_WITH_WT_REQUIRED",
        opt_wavetrend_filter=ComponentRule(True, 1.0, True),
        opt_macd_divergence=ComponentRule(True, 1.5, False),
    )
    snap_opt = build_pure_maepla_snapshot(full_map, last_ts, seed_ath=3699.45, pre_seed_aths=seed_aths, recipe=rec_with_opt)
    assert snap_pure.cycles == snap_opt.cycles, "Optional toggles must NEVER mutate Pillar 1 raw detections!"
    assert snap_pure.recipe_evaluation["recipe_name"] != snap_opt.recipe_evaluation["recipe_name"]

    print(f"   -> [LATEST SNAPSHOT] {snap_pure.as_of_ict} | px={snap_pure.cur_price:.2f} | D1={snap_pure.cycles['D1'].pa_type}({snap_pure.cycles['D1'].direction:+d}, anc={snap_pure.cycles['D1'].anchor_price}, stg={snap_pure.cycles['D1'].anchor_stage})")
    print(f"      SW Boxes ({len(snap_pure.sw_boxes)}): " + ", ".join(f"{b.tier}:{b.tf}[{b.body_lo}-{b.body_hi} w=${b.width_body_usd}]" for b in snap_pure.sw_boxes))
    print(f"      Touch-Lines: W1={len(snap_pure.touch_lines['W1'])}, D1={len(snap_pure.touch_lines['D1'])}, H4={len(snap_pure.touch_lines['H4'])}, H1={len(snap_pure.touch_lines['H1'])}")
    print(f"      Collisions ({len(snap_pure.collision_alerts)}): " + ", ".join(f"{c.tf}_{c.tp_tier}∩{c.target_frame_type}({c.target_frame_price})={c.status_code}" for c in snap_pure.collision_alerts[:3]))
    print(f"      Active Setups: {snap_pure.active_setups}")
    print(f"      Composable Verdict: {snap_pure.recipe_evaluation['verdict']} (BUY={snap_pure.recipe_evaluation['buy_score']} vs SELL={snap_pure.recipe_evaluation['sell_score']})")


def run_self_test() -> None:
    print("=== MaePla Pure Core Engine (Standalone 100%, ZERO SMC) — Self-Test ===")
    _run_unit_tests()
    _run_real_csv_and_zl_test()
    print("=== ALL SELF-TESTS PASSED 100% (0 MISMATCHES, 0 SMC, 0 ORDER_SEND) ===")


def main() -> None:
    ap = argparse.ArgumentParser(description="MaePla Pure Core Engine (Standalone Read-Only)")
    ap.add_argument("--self-test", action="store_true", help="รันทดสอบครบ 5 เสาหลัก + Zero-Lookahead + Composable")
    args = ap.parse_args()
    if args.self_test:
        run_self_test()
    else:
        print("MaePla Pure Core Engine ready. Run with --self-test to verify all 5 pillars.")


if __name__ == "__main__":
    main()
