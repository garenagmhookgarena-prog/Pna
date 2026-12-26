r"""
Thai Human-Friendly Display Mapper (ภาษาไทยธรรมชาติ 100% — 0 โค้ดย่อ/Enum ดิบบนหน้าจอ!)
ตามสเปก TASK_03 ส่วนที่ 2.5
"""
from __future__ import annotations

import re
import sys

sys.dont_write_bytecode = True

PHASE_DISPLAY_MAP: dict[str, tuple[str, str, str]] = {
    # phase_code: (short_th, full_badge_th, color_hex)
    "MAP_PHASE_1_ACTIVE_RUN": (
        "เฟส 1: วิ่งตามรอบ",
        "เฟส 1: วิ่งตามรอบซิกหลัก (ห้ามดักสวนกลางทาง)",
        "#10b981",
    ),
    "MAP_PHASE_2_BODY_COLLECT_PULLBACK": (
        "เฟส 2: ย่อเก็บบอดี้",
        "เฟส 2: ย่อเก็บบอดี้ในคลื่น (เฝ้ารอ M5 เบรคในกล่องซิก)",
        "#06b6d4",
    ),
    "MAP_PHASE_3_IMPACT_RENDEZVOUS": (
        "เฟส 3: ปะทะด่านใหญ่",
        "เฟส 3: ปะทะด่านใหญ่ครบรอบ (ทับมือรอดูอาการปิดแท่ง)",
        "#f59e0b",
    ),
    "MAP_PHASE_4_POST_IMPACT_PULLBACK": (
        "เฟส 4: พักตัวหลังชน (ล็อก!)",
        "เฟส 4: พักตัวหลังชนด่านใหญ่ (ล็อกทิศพักตัวสู่แนวแม่เหล็ก)",
        "#f43f5e",
    ),
    "MAP_PHASE_5_LOCKED_SW_BOX": (
        "เฟส 5: กล่อง SW",
        "เฟส 5: สะสมในกล่องไซด์เวย์ (เล่นชิดขอบ — งดเข้าโซนกลาง)",
        "#8b5cf6",
    ),
}

PA_TYPE_TH: dict[str, str] = {
    "PAT1": "พินบาร์กลับตัว",
    "PAT2": "คู่แท่งสวนสีเกินครึ่งเนื้อ",
    "PAT3_1": "3 แท่งพักกลางกลับตัว",
    "PAT3_2": "3 แท่งกดโลว์-ยกไฮกลับตัว",
    "PAT3_3": "3 แท่งทยอยกินเกินครึ่งเนื้อ",
    "DOJI": "โดจิสยายปีกเลือกทาง",
    "NONE": "ยังไม่เกิดชุดซิก",
}

PIN_CLASS_TH: dict[str, str] = {
    "PIN_REVERSAL": "พินบาร์กลับตัว",
    "PIN_RUN_FATHER_CHON": "พินรันรอบพ่อชล (ส่งแรงไปต่อ)",
    "PIN_WRONG_SIDE_FAKE": "พินเกิดผิดฝั่ง (ซิกหลอก)",
}

M5_BRAKE_CAT_TH: dict[str, str] = {
    "M5_BRAKE_PIN_FLIP": "M5 เบรค: ไส้ทิ่มกรอบแล้วสับสีปิดยืน",
    "M5_BRAKE_PA50_AT_FRAME": "M5 เบรค: ชุดกลับตัวเกินครึ่งเนื้อชิดกรอบ",
    "M5_BRAKE_5STEP_EXHAUSTION": "M5 เบรค: ชะลอแรงครบสเต็ป (พ้นแท่งรถสิบล้อ)",
    "M5_BRAKE_6_BASE_PATTERNS": "M5 เบรค: โครงสร้างฐาน W / ยอด M / ยืนกรอบสำเร็จ",
    "NONE": "ยังไม่พบอาการ M5 เบรคชิดกรอบสำคัญ",
}

M5_BASE_6_TH: dict[str, str] = {
    "UP_EQUAL_BASE_W": "ฐานเสมอทรง W ดันราคาขึ้น",
    "UP_HIGHER_LOW_RETEST": "ฐานยกขึ้น ย้อนรีเทสจุด 2",
    "UP_STAND_FRAME_CONTINUE": "ยืนกรอบได้พร้อมไปต่อ",
    "DN_EQUAL_TOP_M": "ยอดเสมอทรง M กดราคาลง",
    "DN_LOWER_HIGH_RETEST": "ยอดต่ำลง รีเทสหลุดกรอบ",
    "DN_FAIL_FRAME_CONTINUE": "หลุดกรอบปิดใต้ต้านต่อเนื่อง",
    "NONE": "",
}

FIVE_STEP_TH: dict[str, str] = {
    "STEP1_GIANT_TRUCK_NO_BLOCK": "สเต็ป 1: แท่งยักษ์รถสิบล้อ (ห้ามขวาง!)",
    "STEP2_WEAKENING": "สเต็ป 2: แท่งเริ่มหดชะลอแรง",
    "STEP3_REJECTION": "สเต็ป 3: ถอดไส้ปฏิเสธกรอบ",
    "STEP4_COLOR_FLIP": "สเต็ป 4: สับสีเบรกหยุดราคา",
    "STEP5_RETEST": "สเต็ป 5: ย่อรีเทสไม่หลุดฐานเดิม",
    "NEUTRAL": "สภาวะปกติ",
}

MIN50_MODE_TH: dict[str, str] = {
    "DEEP_BODY_COLLECT": "คาดต้นชั่วโมงหน้า: ย้อนเก็บบอดี้ลึก",
    "SHALLOW_BURST_CONTINUE": "คาดต้นชั่วโมงหน้า: ย่อตื้นแล้ววิ่งต่อทันที",
    "MID_HOUR_COLLECTING": "กำลังสะสมแรงกลางชั่วโมง (จังหวะ 15–45)",
    "LATE_DRAG_NO_RETURN": "ลากย้อนเลยนาทีที่ 45 (เสี่ยงรูดไส้เปลี่ยนชั่วโมง)",
    "NEUTRAL": "ติดตามจังหวะ 15–30–45–50 ตามปกติ",
}

ROLE_LABEL_TH: dict[str, str] = {
    "ROLE_1_CHECKPOINT": "จุดเช็คไร้ Overlap",
    "ROLE_2_ASSUMED_ANCHOR": "สมอไส้อนุมาน (ระยะที่ 1)",
    "ROLE_3_BODY_COLLECT": "โซนเก็บบอดี้ 3 สาย",
    "ROLE_4_SPEEDBUMP": "ด่านชะลอกลางทาง (ห้ามสวน)",
    "ROLE_5_IMPACT_WALL": "ด่านปะทะใหญ่ครบรอบ",
    "ROLE_6_SW_CONFINEMENT": "กล่องไซด์เวย์ SW (บล็อกโซนกลาง)",
    "ROLE_7_TARGET_MAGNET": "แนวแม่เหล็กเป้าหมายปลายทาง",
}

FRAME_TYPE_TH: dict[str, str] = {
    "ATH": "ATH พ่อชล",
    "TOUCH_W1": "ปลายไส้ W1",
    "TOUCH_D1": "ปลายไส้ D1",
    "TOUCH_H4": "แนวสัมผัส H4",
    "TOUCH_H1": "แนวสัมผัส H1",
    "D1_WICK": "ปลายไส้ D1",
    "W1_WICK": "ปลายไส้ W1",
    "D07_LO": "กรอบวันล่าง D07",
    "D07_HI": "กรอบวันบน D07",
    "D07_MID": "เส้นกลางกรอบวัน D07",
    "SW_H4_EDGE": "ขอบกล่อง SW H4",
    "SW_H1_EDGE": "ขอบกล่อง SW H1",
    "BC_H4": "โซนเก็บบอดี้ H4",
    "BC_H1": "โซนเก็บบอดี้ H1",
    "GRID_05": "กรอบ 0/5",
    "NONE": "กรอบใกล้เคียง",
}

COLLISION_STATUS_TH: dict[str, str] = {
    "C1_APPROACHING_IMPACT": "กำลังเข้าใกล้จุดนัดพบชนกรอบใหญ่",
    "C2_IMPACT_ACTIVE": "ชนด่านใหญ่แล้ว — รอแท่งปิด H1 ชี้ขาด!",
    "C3_REVERSAL_CONFIRMED": "ยืนกรอบไม่ได้ + ปิดซิก H1 สวน (เริ่มพักตัวลง)",
    "C4_BREAKOUT_HELD": "ปิดเนื้อยืนพ้นด่านใหญ่เต็มแท่ง (พร้อมไปต่อ)",
}

FAKE_SIG_TH: dict[str, str] = {
    "FLOATING_NO_FRAME": "ซิกลอยกลางอากาศนอกกรอบ 80%",
    "WRONG_SIDE_PIN": "พินบาร์เกิดผิดฝั่งกรอบ",
    "WRONG_SIDE_PA": "ซิกเกิดผิดฝั่งกรอบ (ติดแนวฝั่งตรงข้าม)",
    "POSITION_PENDING_CONFIRM": "ตำแหน่งซิกรอยืนยันบทบาทแนวสลับ",
    "COUNTER_AT_HALF_REST_50": "ซิกสวนตรงจุดพักครึ่ง 50% ของคลื่นใหญ่",
    "INTO_LEFT_CONGESTION_WALL": "พุ่งอัดก้อนสะสมซ้ายมือระยะประชิด",
}

COACH_PROFILE_TH: dict[str, str] = {
    "COACH_MAEPLA_55": "สายแม่ปลา (สูตร 55 + กรอบวัน + เก็บ 3 ส่วน)",
    "COACH_FATHER_CHON_ATH_PIN": "สายพ่อชล (ATH 19:00 + สแตมป์การ์ด + พินรันรอบ)",
    "COACH_AJ_BOY_CYCLE_CASCADE": "สาย อ.บอย (ไส้อนุมานรีเซ็ต + จุดเช็คไร้ Overlap)",
    "COACH_LUKKAEW_ZOK_M5": "สายครูลูกแก้ว (ซอก–ไส้–คู่ + M5 เบรค 6 ฐาน–ยอด)",
    "COACH_JAA_MORNING_05": "สายโค้ชจ๋า (3 เส้นทางเช้า 07:00 + ยืนกรอบ 0/5)",
    "COACH_PRO_ANK_MIN50": "สายโปรแอ๊งค์ (พยากรณ์นาทีที่ 50 + เปลี่ยนชั่วโมง H1)",
}

_ENUM_CLEAN_PATTERNS: tuple[tuple[str, str], ...] = (
    ("MAP_PHASE_1_ACTIVE_RUN", "เฟส 1 วิ่งตามรอบ"),
    ("MAP_PHASE_2_BODY_COLLECT_PULLBACK", "เฟส 2 ย่อเก็บบอดี้"),
    ("MAP_PHASE_3_IMPACT_RENDEZVOUS", "เฟส 3 ปะทะด่านใหญ่"),
    ("MAP_PHASE_4_POST_IMPACT_PULLBACK", "เฟส 4 พักตัวหลังชนด่าน"),
    ("MAP_PHASE_5_LOCKED_SW_BOX", "เฟส 5 กล่องไซด์เวย์"),
    ("M5_BRAKE_PIN_FLIP", "ไส้ทิ่มกรอบสับสี"),
    ("M5_BRAKE_PA50_AT_FRAME", "ชุดกลับตัวเกินครึ่งเนื้อชิดกรอบ"),
    ("M5_BRAKE_5STEP_EXHAUSTION", "เบรกชะลอแรงครบสเต็ป"),
    ("M5_BRAKE_6_BASE_PATTERNS", "โครงสร้าง 6 ฐาน–ยอด"),
    ("UP_EQUAL_BASE_W", "ฐานเสมอทรง W"),
    ("UP_HIGHER_LOW_RETEST", "ฐานยกย้อนรีเทส"),
    ("UP_STAND_FRAME_CONTINUE", "ยืนกรอบขึ้นต่อ"),
    ("DN_EQUAL_TOP_M", "ยอดเสมอทรง M"),
    ("DN_LOWER_HIGH_RETEST", "ยอดต่ำลงรีเทส"),
    ("DN_FAIL_FRAME_CONTINUE", "หลุดกรอบลงต่อ"),
    ("RUN_EARLY", "ต้นรอบ"),
    ("RUN_MID", "กลางรอบค้าง"),
    ("EXHAUSTED", "ครบรอบเต็มพิกัด"),
    ("REST_CONT", "พักค้ำไปต่อ"),
    ("REST_DOJI", "พักโดจิ"),
    ("REST_REV", "พักกลับทิศ"),
    ("BREAKOUT", "ทะลุกรอบ"),
    ("ALIGNED_NORMAL", "โครงสร้างสอดคล้องกัน"),
    ("CASCADE_H1_PULLING_H4", "H1 กำลังดึงรอบ H4"),
    ("CASCADE_H1_SW_BOX_FORMING", "H1 กำลังล้อมกรอบไซด์เวย์"),
    ("WIDE_RUN_FULL", "กรอบกว้าง ถือรันรอบเต็มได้"),
    ("MID_H1_H4_TP1", "กรอบกลาง หวังรอบ H1–H4 TP1"),
    ("NARROW_SCALP_500", "กรอบแคบ เก็บสั้นด่านละ 500 จุด"),
    ("TOUCH_D1", "ปลายไส้ D1"),
    ("TOUCH_H4", "แนวสัมผัส H4"),
    ("TOUCH_H1", "แนวสัมผัส H1"),
    ("TOUCH_W1", "ปลายไส้ W1"),
    ("D1_WICK", "ปลายไส้ D1"),
    ("W1_WICK", "ปลายไส้ W1"),
)


def map_phase_display(phase_code: str) -> tuple[str, str, str]:
    return PHASE_DISPLAY_MAP.get(
        phase_code,
        ("ติดตามโครงสร้าง", "ติดตามโครงสร้างราคาตามแผนที่แม่ปลา", "#64748b"),
    )


def map_pa_label(pa_type: str, pin_class: str = "") -> str:
    if pa_type == "PAT1" and pin_class in PIN_CLASS_TH:
        return PIN_CLASS_TH[pin_class]
    return PA_TYPE_TH.get(pa_type, "ชุดแท่งเทียนซิก")


def map_direction_th(direction: int) -> str:
    if direction > 0:
        return "ขาขึ้น"
    if direction < 0:
        return "ขาลง"
    return "ออกข้าง"


def map_frame_type_th(frame_type: str) -> str:
    return FRAME_TYPE_TH.get(frame_type, frame_type)


def map_m5_brake_label(primary_cat: str, base_pattern: str = "", anchor_frame_type: str = "", anchor_px: float | None = None) -> str:
    base = M5_BRAKE_CAT_TH.get(primary_cat, "M5 เบรคชิดกรอบ")
    bp = M5_BASE_6_TH.get(base_pattern, "")
    fr = map_frame_type_th(anchor_frame_type)
    px_txt = f" {anchor_px:.0f}" if anchor_px is not None else ""
    if bp:
        return f"{base} ({bp}) ชิด{fr}{px_txt}"
    return f"{base} ชิด{fr}{px_txt}"


def map_min50_forecast_th(mode: str, h1_minute: int) -> str:
    base = MIN50_MODE_TH.get(mode, "ติดตามจังหวะ 15–30–45–50 ตามปกติ")
    return f"นาทีที่ {h1_minute:02d} ของชั่วโมง H1 • {base}"


def humanize_thai_sentence(raw_text: str) -> str:
    """ล้างรหัส Enum ดิบที่หลุดมาจากเอนจินให้กลายเป็นภาษาไทยสละสลวย 100%"""
    if not raw_text:
        return ""
    s = str(raw_text)
    for k, v in _ENUM_CLEAN_PATTERNS:
        if k in s:
            s = s.replace(k, v)
    # ลบช่องว่างซ้ำ
    s = re.sub(r"\s{2,}", " ", s).strip()
    return s
