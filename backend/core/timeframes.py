r"""
สเปกครบ 10 ไทม์เฟรมมาตรฐานของ MaePla V3 Trading Cockpit:
M1, M5, M15, M30, H1, H4, H8, D1, W1, MN1
พร้อมกฎ Adaptive Scale-Aware Layer Visibility เพื่อกันกราฟรกเมื่อสลับ TF
"""
from __future__ import annotations

import sys
from dataclasses import dataclass

sys.dont_write_bytecode = True


@dataclass(frozen=True)
class TimeframeSpec:
    code: str                   # "M1".."MN1"
    ui_label: str               # "M1".."MN"
    hotkey: str                 # "1".."0"
    tf_sec: int                 # วินาทีต่อแท่งโดยประมาณ (MN1 = 2592000 เป็นค่าอ้างอิงลำดับศักดิ์)
    rank: int                   # 0 (M1) .. 9 (MN1)
    cache_bars: int             # จำนวนแท่งแคชใน RingBuffer
    mt5_attr: str               # ชื่อค่าคงที่ในโมดูล MetaTrader5
    engine_tf: str | None       # แมปชื่อ TF ที่ส่งเข้า maepla_pure_engine.py (MN1 -> "MN", H8 -> None)
    is_date_only_axis: bool     # D1/W1/MN1 แสดงเฉพาะวันที่บนแกนเวลา
    role_th: str


TIMEFRAME_SPECS: tuple[TimeframeSpec, ...] = (
    TimeframeSpec("M1",  "M1",  "1", 60,      0, 9000, "TIMEFRAME_M1",  "M1",  False, "ซูมเบรกจุลภาคชิดกรอบ & เส้นประคองย่อ M1"),
    TimeframeSpec("M5",  "M5",  "2", 300,     1, 9000, "TIMEFRAME_M5",  "M5",  False, "หน้าจอหลักเริ่มต้น — ฉายโครงสร้างใหญ่ครบ + M5 เบรค + นาทีที่ 50"),
    TimeframeSpec("M15", "M15", "3", 900,     2, 3500, "TIMEFRAME_M15", "M15", False, "บีบจุดเช็คย่อยสายที่ 3 & จังหวะ 15-30-45"),
    TimeframeSpec("M30", "M30", "4", 1800,    3, 2500, "TIMEFRAME_M30", "M30", False, "จุดเช็คย่อย M30 & กรอบไซด์เวย์ชั้น L4"),
    TimeframeSpec("H1",  "H1",  "5", 3600,    4, 2000, "TIMEFRAME_H1",  "H1",  False, "TF ต่ำสุดที่นับเป็น SIG จริง (เป้ารอบ 1,000 จุด)"),
    TimeframeSpec("H4",  "H4",  "6", 14400,   5, 2500, "TIMEFRAME_H4",  "H4",  False, "6 แท่ง/วัน (07,11,15,19,23,03 ICT) — แกนรอบ 1,500/3,000 จุด"),
    TimeframeSpec("H8",  "H8",  "7", 28800,   6, 1500, "TIMEFRAME_H8",  None,  False, "3 แท่ง/วัน (07,15,23 ICT) — สะพานเชื่อมโครงสร้าง H4-D1"),
    TimeframeSpec("D1",  "D1",  "8", 86400,   7, 1000, "TIMEFRAME_D1",  "D1",  True,  "เปลี่ยนแท่ง 07:00 ICT — รอบหลัก TP1 5,000 / TP2 10,000 จุด"),
    TimeframeSpec("W1",  "W1",  "9", 604800,  8, 260,  "TIMEFRAME_W1",  "W1",  True,  "เทรนด์ใหญ่ ปลายไส้ 1 ไส้เกินพอ (TP1 15,000 / TP2 30,000)"),
    TimeframeSpec("MN1", "MN",  "0", 2592000, 9, 120,  "TIMEFRAME_MN1", "MN",  True,  "ศักดิ์สูงสุด เทรนด์ชนะกรอบ (เป้ารอบ 85,000 จุด)"),
)

ALL_TIMEFRAMES: tuple[str, ...] = tuple(s.code for s in TIMEFRAME_SPECS)
TF_BY_CODE: dict[str, TimeframeSpec] = {s.code: s for s in TIMEFRAME_SPECS}

# รหัส Alias เช่น "MN" -> "MN1"
TF_ALIASES: dict[str, str] = {
    "MN": "MN1",
    "MN1": "MN1",
    "M1": "M1",
    "M5": "M5",
    "M15": "M15",
    "M30": "M30",
    "H1": "H1",
    "H4": "H4",
    "H8": "H8",
    "D1": "D1",
    "W1": "W1",
}


def normalize_tf(tf: str) -> str:
    key = str(tf).strip().upper()
    if key not in TF_ALIASES:
        raise ValueError(f"ไม่รองรับไทม์เฟรม '{tf}' (รองรับเฉพาะ {ALL_TIMEFRAMES})")
    return TF_ALIASES[key]


def tf_rank(tf: str) -> int:
    return TF_BY_CODE[normalize_tf(tf)].rank


def tf_seconds(tf: str) -> int:
    return TF_BY_CODE[normalize_tf(tf)].tf_sec


def get_mt5_timeframe_const(tf: str, mt5_module: object) -> int:
    spec = TF_BY_CODE[normalize_tf(tf)]
    return int(getattr(mt5_module, spec.mt5_attr))


def get_adaptive_visibility(view_tf: str, user_overrides: dict[str, bool] | None = None) -> dict[str, bool]:
    """
    กฎ Adaptive Scale-Aware Layer Visibility ตาม TASK_03 ส่วนที่ 1.2:
      - M1 / M5: เปิดครบทุกชั้นรวม M5 เบรค, D07, SW L1..L4, กล่องซิก D1/H4/H1
      - M15 / M30 / H1: ซ่อนวงกลม M5 เบรคอัตโนมัติ (กันซ้อนแน่นในแท่งเดียว) แต่คงกล่อง D1/H4/H1 ครบ
      - H4 / H8: ซ่อน M5 เบรค, ซ่อนกล่อง H1 และ D07 รายวัน, คงกล่อง D1/H4/H8 + ATH + Touch + SW ใหญ่
      - D1 / W1 / MN1: ซ่อนเลเยอร์ย่อยกว่า D1 อัตโนมัติ เหลือเฉพาะ D1/W1 + ATH + Touch D1/W1 + เส้นออเดอร์
    ผู้ใช้สามารถส่ง user_overrides เพื่อบังคับเปิด/ปิดเฉพาะชั้นได้เสมอ
    """
    tf = normalize_tf(view_tf)
    r = tf_rank(tf)
    vis: dict[str, bool] = {
        "sig_d1": r <= tf_rank("D1"),
        "sig_h4": r <= tf_rank("H4"),
        "sig_h1": r <= tf_rank("H1"),
        "sig_h8": tf == "H8",
        "sig_w1": r >= tf_rank("D1"),
        "ath_lines": True,
        "touch_lines": True,
        "touch_h1": r <= tf_rank("H1"),
        "touch_h4": r <= tf_rank("H8"),
        "touch_d1_w1": True,
        "d07_frame": r <= tf_rank("D1"),
        "sw_boxes": r <= tf_rank("H8"),
        "sw_minor_l3_l4": r <= tf_rank("M30"),
        "collision_runbox": r <= tf_rank("D1"),
        "m5_brake_halos": r <= tf_rank("M5"),
        "grid05_in_sig_box": r <= tf_rank("H4"),
        "body_collect_zones": r <= tf_rank("H4"),
        "checkpoints": True,
        "order_lines": True,
    }
    if user_overrides:
        for k, v in user_overrides.items():
            if k in vis and isinstance(v, bool):
                vis[k] = v
    return vis


def list_timeframe_metadata() -> list[dict[str, object]]:
    return [
        {
            "code": s.code,
            "ui_label": s.ui_label,
            "hotkey": s.hotkey,
            "tf_sec": s.tf_sec,
            "rank": s.rank,
            "cache_bars": s.cache_bars,
            "is_date_only_axis": s.is_date_only_axis,
            "role_th": s.role_th,
        }
        for s in TIMEFRAME_SPECS
    ]
