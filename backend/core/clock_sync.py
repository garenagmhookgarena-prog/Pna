r"""
Zero-Drift Clock Sync Protocol (Exness UTC+0 <-> เวลาไทย ICT UTC+7)
กฎเหล็ก: ห้ามบวก +7 ชั่วโมงทับลงใน timestamp ดิบ (ts_utc) ที่ส่งเข้า maepla_pure_engine.py เด็ดขาด!
ใช้โมดูลนี้เฉพาะการแปลงเป็นข้อความแสดงผล ICT, คำนวณ close_ts รายเดือน MN1 จริง, และคัดกรองแท่งสั้นเช้าวันจันทร์ 05:00-07:00 ICT
"""
from __future__ import annotations

import calendar
import sys
from datetime import datetime, timezone

import numpy as np

sys.dont_write_bytecode = True

ICT_OFFSET_SEC = 7 * 3600


def fmt_ict(ts_utc: int, include_sec: bool = False) -> str:
    dt = datetime.fromtimestamp(int(ts_utc) + ICT_OFFSET_SEC, tz=timezone.utc)
    return dt.strftime("%Y-%m-%d %H:%M:%S" if include_sec else "%Y-%m-%d %H:%M")


def fmt_ict_short(ts_utc: int) -> str:
    dt = datetime.fromtimestamp(int(ts_utc) + ICT_OFFSET_SEC, tz=timezone.utc)
    return dt.strftime("%d/%m %H:%M")


def fmt_ict_date(ts_utc: int) -> str:
    dt = datetime.fromtimestamp(int(ts_utc) + ICT_OFFSET_SEC, tz=timezone.utc)
    return dt.strftime("%d/%m/%Y")


def ict_hour_minute(ts_utc: int) -> tuple[int, int]:
    sec_day = (int(ts_utc) + ICT_OFFSET_SEC) % 86400
    return sec_day // 3600, (sec_day % 3600) // 60


def is_dead_session_03_07_ict(ts_utc: int) -> bool:
    hr, _ = ict_hour_minute(ts_utc)
    return 3 <= hr < 7


def is_monday_short_bar_utc(ts_utc: int, tf: str) -> bool:
    """
    ตรวจสอบแท่งสั้นเปิดตลาดเช้าวันจันทร์ 05:00-07:00 ICT (= อาทิตย์ 22:00-23:59 UTC บน Exness)
    สำหรับ D1: แท่งที่เปิดวันอาทิตย์ UTC (weekday == 6) เป็นแท่งสั้น < 2 ชม. ต้องตั้ง m1_count < 360 เพื่อให้เอนจินข้ามตามกฎแม่ปลา
    """
    dt_utc = datetime.fromtimestamp(int(ts_utc), tz=timezone.utc)
    if tf.upper() == "D1":
        return dt_utc.weekday() == 6
    return False


def compute_next_month_start_utc(ts_utc: int) -> int:
    dt = datetime.fromtimestamp(int(ts_utc), tz=timezone.utc)
    year = dt.year + (1 if dt.month == 12 else 0)
    month = 1 if dt.month == 12 else dt.month + 1
    return int(datetime(year, month, 1, 0, 0, 0, tzinfo=timezone.utc).timestamp())


def compute_close_ts_array(ts_arr: np.ndarray, tf: str, tf_sec: int) -> np.ndarray:
    """
    คำนวณ close_ts ของแต่ละแท่งอย่างแม่นยำ (รองรับ MN1 ที่จำนวนวันต่อเดือนไม่เท่ากัน)
    """
    n = len(ts_arr)
    if n == 0:
        return np.empty(0, dtype=np.int64)
    tf_u = tf.upper()
    if tf_u in ("MN", "MN1"):
        out = np.empty(n, dtype=np.int64)
        for i in range(n):
            if i + 1 < n:
                out[i] = int(ts_arr[i + 1])
            else:
                out[i] = compute_next_month_start_utc(int(ts_arr[i]))
        return out
    return ts_arr.astype(np.int64) + np.int64(tf_sec)


def floor_bar_open_ts_utc(ts_utc: int, tf: str, tf_sec: int) -> int:
    """หาเวลาเปิดแท่ง (open_ts UTC+0) ของไทม์เฟรมที่กำหนด ณ ts_utc"""
    tf_u = tf.upper()
    if tf_u in ("MN", "MN1"):
        dt = datetime.fromtimestamp(int(ts_utc), tz=timezone.utc)
        return int(datetime(dt.year, dt.month, 1, 0, 0, 0, tzinfo=timezone.utc).timestamp())
    if tf_u == "W1":
        # สัปดาห์ MT5 Exness เริ่มวันอาทิตย์ 00:00 UTC (weekday() == 6 -> days_since_sun = 0)
        dt = datetime.fromtimestamp(int(ts_utc), tz=timezone.utc)
        days_since_sun = (dt.weekday() + 1) % 7
        sun_dt = datetime(dt.year, dt.month, dt.day, 0, 0, 0, tzinfo=timezone.utc)
        return int(sun_dt.timestamp()) - days_since_sun * 86400
    return (int(ts_utc) // tf_sec) * tf_sec


def days_in_month_utc(ts_utc: int) -> int:
    dt = datetime.fromtimestamp(int(ts_utc), tz=timezone.utc)
    return calendar.monthrange(dt.year, dt.month)[1]
