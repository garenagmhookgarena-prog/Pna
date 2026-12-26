# -*- coding: utf-8 -*-
r"""
Unit Tests ครบทั้ง 5 จุดตามรายงาน C:\เอกสารชุดใหม่\01_สาเหตุและวิธีแก้_5_จุด.txt (V3.3)
รันด้วย: python -B -m pytest tests/test_v3_3_five_fixes.py -v
"""
from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.core.master_guard import verify_master_engine_integrity
from backend.map_service.active_sig_box_builder import build_active_sig_boxes
from backend.map_service.v3_3_logic_auditor import (
    audit_sig_position_v3_3,
    build_collision_target_fields,
    compute_causal_ath_event_stamps,
    compute_causal_post_sig_run_v3_4,
    evaluate_d07_check1_cycle_v3_4,
    filter_active_doji_sw_boxes_v3_4,
    filter_independent_sw_boxes,
    resolve_stack_dual_targets_v3_4,
)


@dataclass
class _MockCycle:
    direction: int
    pa_type: str
    sig_ts: int
    sig_close_ts: int
    sig_o: float
    sig_h: float
    sig_l: float
    sig_c: float
    checkpoint_price: float
    is_confirmed_checkpoint: bool = True
    anchor_price: float = 1000.0
    assumed_wick_reset_count: int = 0
    tp2_hit: bool = False
    fake_reasons: tuple[str, ...] = ()


@dataclass
class _MockTouch:
    tf: str
    price: float
    role: str
    clean: bool = True
    last_touch_ts: int = 0
    confirmed_role: str = ""


@dataclass
class _MockSwBox:
    tier: str
    tier_order: int
    tf: str
    created_ts: int
    body_lo: float
    body_hi: float
    wick_lo: float
    wick_hi: float
    confirmed_ts: int = 0


def test_fix_1_all_8_pa_wrong_side_and_generic_05_does_not_bypass() -> None:
    """
    จุดที่ 1: ทดสอบ 4 รูปแบบ PA (PAT2, PAT3_1, PAT3_2, PAT3_3) ทั้งขาขึ้นและขาลง รวม 8 ชุด
    - ถูกฝั่ง -> ไม่เตือน
    - ผิดฝั่ง -> ต้องเตือน WRONG_SIDE_PA ทั้ง 8 ชุด
    - ไม่มีแนว (แม้ไส้ใกล้เลข 0/5 ทั่วไป เช่น 1001.50 แต่ไม่อยู่ใน significant_05) -> ต้องเตือน FLOATING_NO_FRAME
    - แนว FLIP ที่ยืนยันฝั่งจริงแล้วต้องผ่าน, แนว FLIP ที่ยังไม่ยืนยันต้องเตือน POSITION_PENDING_CONFIRM
    """
    pa_types = ("PAT2", "PAT3_1", "PAT3_2", "PAT3_3")
    sig_ts = 1_700_000_000
    for pa in pa_types:
        for sd in (1, -1):
            wick_px = 1001.50  # ห่าง 1000.00 แค่ 1.50 (เดิมเลข 0/5 ทั่วไปทำให้รอดคำเตือน!)
            cy = _MockCycle(
                direction=sd,
                pa_type=pa,
                sig_ts=sig_ts,
                sig_close_ts=sig_ts + 14400,
                sig_o=1004.0 if sd == 1 else 999.0,
                sig_h=1008.0 if sd == 1 else wick_px,
                sig_l=wick_px if sd == 1 else 995.0,
                sig_c=1007.0 if sd == 1 else 996.0,
                checkpoint_price=wick_px,
            )

            # (ก) ถูกฝั่ง: BUY บน SUP / SELL บน RES -> ไม่มีคำเตือน
            good_role = "SUP" if sd == 1 else "RES"
            r_good = audit_sig_position_v3_3(
                cy, "H4", [], {"H4": [_MockTouch("H4", wick_px, good_role)]}, None, [], []
            )
            assert "WRONG_SIDE_PA" not in r_good and "FLOATING_NO_FRAME" not in r_good, (pa, sd, r_good)

            # (ข) ผิดฝั่ง: สลับบทบาทแนว -> ต้องเตือน WRONG_SIDE_PA ครบทั้ง 8 ชุด!
            bad_role = "RES" if sd == 1 else "SUP"
            r_bad = audit_sig_position_v3_3(
                cy, "H4", [], {"H4": [_MockTouch("H4", wick_px, bad_role)]}, None, [], []
            )
            assert "WRONG_SIDE_PA" in r_bad, f"Expected WRONG_SIDE_PA for {pa} dir={sd}, got {r_bad}"

            # (ค) ไม่มีแนว + ไม่มี significant_05 -> แม้ใกล้ 1000.00 <= 1.50 ต้องเตือน FLOATING_NO_FRAME!
            r_none = audit_sig_position_v3_3(cy, "H4", [], {}, None, [], [])
            assert "FLOATING_NO_FRAME" in r_none, f"Expected FLOATING_NO_FRAME for {pa} dir={sd}, got {r_none}"

            # (ง) มี significant_05 จริง (1000.00) -> ผ่านได้
            r_sig05 = audit_sig_position_v3_3(cy, "H4", [], {}, None, [], [1000.00])
            assert "FLOATING_NO_FRAME" not in r_sig05 and "WRONG_SIDE_PA" not in r_sig05

    # (จ) แนว FLIP: ยืนยันฝั่งรับ (ราคาปิดก่อนหน้าอยู่เหนือแนว) -> BUY ผ่าน; ถ้าระบุฝั่งไม่ได้ -> POSITION_PENDING_CONFIRM
    cy_buy = _MockCycle(1, "PAT2", sig_ts, sig_ts + 14400, 1003.0, 1008.0, 1000.5, 1007.0, 1000.5)
    flip_touch = _MockTouch("H4", 1000.0, "FLIP", last_touch_ts=sig_ts - 14400)
    assert audit_sig_position_v3_3(cy_buy, "H4", [], {"H4": [flip_touch]}, None, [], [], prior_close_px=1004.0) == []
    r_pend = audit_sig_position_v3_3(cy_buy, "H4", [], {"H4": [flip_touch]}, None, [], [], prior_close_px=None)
    assert "POSITION_PENDING_CONFIRM" in r_pend


def test_fix_2_concurrent_sw_box_cannot_self_certify_sig() -> None:
    """
    จุดที่ 2: แท่งที่ 6 (ยังไม่มีกรอบ) -> แท่งที่ 7 (เกิดซิก + กรอบ SW ขอบล่าง 1002.50 พร้อมกัน) -> แท่งที่ 8
    - กรอบ SW ที่เพิ่งเกิดพร้อมซิกต้องไม่ย้อนกลับมารับรองซิกแท่งที่ 7 -> ยังต้องเตือน FLOATING_NO_FRAME
    - เมื่อมีกรอบ SW เดิมที่ยืนยัน *ก่อน* ชุดซิกเริ่ม (เช่น แท่งที่ 5) -> ต้องรับรองได้ตามปกติ
    """
    t0 = 1_700_000_000
    h4 = 14400
    bar6_ts = t0 + 6 * h4
    bar7_ts = t0 + 7 * h4
    bar8_ts = t0 + 8 * h4

    cy_bar7 = _MockCycle(
        direction=1,
        pa_type="PAT2",
        sig_ts=bar7_ts,
        sig_close_ts=bar8_ts,
        sig_o=1003.5,
        sig_h=1009.0,
        sig_l=1002.50,
        sig_c=1008.0,
        checkpoint_price=1002.50,
    )

    # กรอบ SW เพิ่งเกิดพร้อมแท่งที่ 7 (confirmed_ts == bar7_ts)
    sw_new_bar7 = _MockSwBox("SW_L2", 2, "H4", created_ts=bar7_ts, body_lo=1003.0, body_hi=1009.0, wick_lo=1002.50, wick_hi=1010.0, confirmed_ts=bar7_ts)
    indep, conc = filter_independent_sw_boxes([sw_new_bar7], sig_start_ts=bar6_ts)
    assert len(indep) == 0 and len(conc) == 1

    r_self = audit_sig_position_v3_3(cy_bar7, "H4", [], {}, None, [sw_new_bar7], [])
    assert "FLOATING_NO_FRAME" in r_self, f"Self-created SW box must NOT certify its own SIG! got {r_self}"

    # เพิ่มกรอบ SW เดิมที่ยืนยันก่อนหน้า (แท่งที่ 4 < sig_start_ts=bar6_ts) -> ต้องรับรองได้
    sw_old_bar4 = _MockSwBox("SW_L1", 1, "H4", created_ts=t0 + 4 * h4, body_lo=1003.0, body_hi=1012.0, wick_lo=1002.50, wick_hi=1013.0, confirmed_ts=t0 + 4 * h4)
    r_old = audit_sig_position_v3_3(cy_bar7, "H4", [], {}, None, [sw_new_bar7, sw_old_bar4], [])
    assert "FLOATING_NO_FRAME" not in r_old


def test_fix_3_ath_stamp_counts_only_post_creation_events() -> None:
    """
    จุดที่ 3: เส้น ATH 1010 เกิดเวลา 19:00 น. (t_create)
    - ก่อนเกิดเส้นมีแท่ง H1 แตะ 1010 สองครั้ง -> หลังเกิดเส้นยังไม่แตะ: ต้องได้ 0
    - กลับมาแตะครั้งแรกหลัง 19:00 (2 แท่งติดกันในโซน) -> ต้องได้ 1
    - ออกจากโซน (< 1009.0) แล้วกลับมาแตะอีกครั้ง -> ต้องได้ 2
    """
    t_create = 1_700_046_000  # 19:00 ICT
    h1_sec = 3600
    # 2 แท่งก่อนสร้างเส้น (แตะ 1010), แล้ว 2 แท่งหลังสร้างเส้น (ยังห่างโซน)
    ts = np.array([
        t_create - 3 * h1_sec,
        t_create - 2 * h1_sec,
        t_create,              # หลังสร้างเส้น: อยู่ต่ำ 1005-1007 (ยังไม่แตะ)
        t_create + 1 * h1_sec, # หลังสร้างเส้น: 1006-1008 (ยังไม่แตะ)
        t_create + 2 * h1_sec, # กลับมาแตะครั้งที่ 1 (แท่ง A)
        t_create + 3 * h1_sec, # ค้างในโซนต่อเนื่อง (ยังนับเหตุการณ์ที่ 1)
        t_create + 4 * h1_sec, # ออกจากโซนชัดเจน (1004-1007)
        t_create + 5 * h1_sec, # กลับมาแตะครั้งที่ 2!
    ], dtype=np.int64)
    cts = ts + h1_sec
    h = np.array([1010.2, 1010.1, 1007.0, 1008.0, 1010.0, 1010.3, 1007.0, 1010.1], dtype=np.float64)
    l = np.array([1008.0, 1008.5, 1005.0, 1006.0, 1008.8, 1009.4, 1004.0, 1008.5], dtype=np.float64)
    h1_bars = {"ts": ts, "close_ts": cts, "h": h, "l": l}
    ath_events = [(t_create, 1010.0)]

    # 1) หลังเกิดเส้น 2 แท่ง (ยังไม่เคยกลับมาแตะ) -> ต้องได้ 0 (ไม่รวม 2 แท่งก่อน 19:00!)
    st_0 = compute_causal_ath_event_stamps(ath_events, h1_bars, as_of_ts=int(cts[3]))
    assert st_0[1010.0] == 0, f"Expected 0 before first post-creation touch, got {st_0}"

    # 2) หลังกลับมาแตะครั้งแรก (รวม 2 แท่งติดกันในโซน) -> ต้องได้ 1
    st_1 = compute_causal_ath_event_stamps(ath_events, h1_bars, as_of_ts=int(cts[5]))
    assert st_1[1010.0] == 1, f"Expected 1 event after first return, got {st_1}"

    # 3) ออกจากโซนแล้วกลับมาแตะอีกครั้ง -> ต้องได้ 2
    st_2 = compute_causal_ath_event_stamps(ath_events, h1_bars, as_of_ts=int(cts[7]))
    assert st_2[1010.0] == 2, f"Expected 2 events after exit & re-entry, got {st_2}"


def test_fix_4_left_congestion_warning_reaches_sig_box_and_clears_independently() -> None:
    """
    จุดที่ 4: เมื่อตรวจพบกลุ่มแท่งเก่าขวาง (INTO_LEFT_CONGESTION_WALL) เหตุผลเตือนต้องส่งถึงกล่องซิกตรงกัน
    และเมื่อเอากลุ่มแท่งขวางออก คำเตือนข้อนี้หาย แต่คำเตือนอื่น (เช่น FLOATING_NO_FRAME) ต้องยังอยู่
    """
    sig_ts = 1_700_000_000
    cy = _MockCycle(1, "PAT2", sig_ts, sig_ts + 14400, 1003.0, 1008.0, 1001.5, 1007.0, 1001.5)
    snap = SimpleNamespace(
        as_of_ts=sig_ts + 14400,
        cur_price=1006.0,
        grid05=SimpleNamespace(significant_levels=()),
        cycles={"H4": cy},
        run_boxes={},
        market_context=SimpleNamespace(fake_sig_diagnostics={}),
    )
    smap = SimpleNamespace(
        map_phase=SimpleNamespace(phase="MAP_PHASE_1_ACTIVE_RUN", active_direction=1, pin_classifications={}),
        body_collect_plans={},
    )

    # (ก) พบกลุ่มแท่งขวาง + ลอยนอกกรอบ -> กล่องซิกต้องได้รับทั้ง 2 คำเตือนตรงกับตัวตรวจ
    diag_with_cong = audit_sig_position_v3_3(cy, "H4", [], {}, None, [], [], has_left_congestion=True)
    assert "INTO_LEFT_CONGESTION_WALL" in diag_with_cong and "FLOATING_NO_FRAME" in diag_with_cong
    boxes_with = build_active_sig_boxes(snap, smap, {}, {"sig_h4": True}, unified_fake_diag={"H4": diag_with_cong})
    assert len(boxes_with) == 1
    assert any("ก้อนสะสม" in r for r in boxes_with[0].fake_reasons_th)
    assert any("ลอยกลางอากาศ" in r for r in boxes_with[0].fake_reasons_th)

    # (ข) เอากลุ่มแท่งขวางออก -> คำเตือนก้อนสะสมหาย แต่คำเตือนลอยนอกกรอบยังอยู่ครบ
    diag_no_cong = audit_sig_position_v3_3(cy, "H4", [], {}, None, [], [], has_left_congestion=False)
    assert "INTO_LEFT_CONGESTION_WALL" not in diag_no_cong and "FLOATING_NO_FRAME" in diag_no_cong
    boxes_without = build_active_sig_boxes(snap, smap, {}, {"sig_h4": True}, unified_fake_diag={"H4": diag_no_cong})
    assert len(boxes_without) == 1
    assert not any("ก้อนสะสม" in r for r in boxes_without[0].fake_reasons_th)
    assert any("ลอยกลางอากาศ" in r for r in boxes_without[0].fake_reasons_th)


def test_fix_5_h4_collision_arrow_matches_actual_tp2_and_stretch_targets() -> None:
    """
    จุดที่ 5: ฐาน 1,000 -> H4 TP2 (1030 / 970, ระยะ 3,000 จุด) และ STRETCH (1060 / 940, ระยะ 6,000 จุด)
    ต้องใช้ราคาเป้าที่ชนจริงคำนวณระยะและส่งปลายลูกศร ไม่ย้อนกลับไปใช้ TP1 (1015 / 985)!
    """
    cases = [
        (1000.0, 1030.0, "TP2", 1030.0, 3000),
        (1000.0, 1060.0, "STRETCH", 1060.0, 6000),
        (1000.0, 970.0, "TP2", 970.0, 3000),
        (1000.0, 940.0, "STRETCH", 940.0, 6000),
    ]
    for anc, hit_tp, tier, frame_px, expected_pts in cases:
        cf = build_collision_target_fields(anc, hit_tp, tier, frame_px)
        assert cf["tp_tier"] == tier
        assert cf["hit_tp_price"] == hit_tp
        assert cf["distance_pts"] == expected_pts
        assert cf["target_frame_price"] == frame_px


def test_fix_6_post_sig_h4_run_preserves_m5_order_buy_and_sell() -> None:
    """
    จุดที่ 6 (V3.4): แท่ง H4 หลังซิก Open=1009.50, High=1022.00, Low=1006.50, Close=1015.00 (48 แท่ง M5)
    - กรณี ก (BUY): ขึ้น 1022 ก่อน -> ย่อ 1006.50 -> ขึ้น 1015 => ระยะหลังจุดเปลี่ยนไส้ต้อง = 850 จุด และ tp1_hit=False!
    - กรณี ข (BUY): ลง 1006.50 ก่อน -> ขึ้น 1022 => ระยะจริง = 1,550 จุด และ tp1_hit=True!
    - กลับทิศเป็น SELL ทั้ง 2 กรณี + กรณีเกิดสุดขั้วทั้งสองใน M5 แท่งเดียวกัน => order_ambiguous=True, tp1_hit=False
    """
    t0 = 1_700_000_000
    t_close = t0 + 14400
    m5_ts = np.array([t0 + i * 300 for i in range(48)], dtype=np.int64)
    m5_cts = m5_ts + 300

    # --- ขาขึ้น (BUY, TP1 = 15.00 USD / 1,500 จุด) ---
    # กรณี ก: แท่งที่ 5 ขึ้น 1022 ก่อน, แท่งที่ 20 ลง 1006.50, แท่งที่ 40 ขึ้น 1015.00
    h_a = np.full(48, 1011.0, dtype=np.float64)
    l_a = np.full(48, 1009.0, dtype=np.float64)
    h_a[5] = 1022.0
    l_a[20] = 1006.50
    h_a[40] = 1015.0
    res_a = compute_causal_post_sig_run_v3_4(t0, 1009.5, 1022.0, 1006.5, t_close, 1, 15.0, {"ts": m5_ts, "close_ts": m5_cts, "h": h_a, "l": l_a})
    assert res_a["anchor_price"] == 1006.50
    assert res_a["max_run_pts"] == 850
    assert res_a["tp1_hit"] is False
    assert res_a["order_ambiguous"] is False

    # กรณี ข: แท่งที่ 5 ลง 1006.50 ก่อน, แท่งที่ 20 ขึ้น 1022.00
    h_b = np.full(48, 1011.0, dtype=np.float64)
    l_b = np.full(48, 1009.0, dtype=np.float64)
    l_b[5] = 1006.50
    h_b[20] = 1022.0
    res_b = compute_causal_post_sig_run_v3_4(t0, 1009.5, 1022.0, 1006.5, t_close, 1, 15.0, {"ts": m5_ts, "close_ts": m5_cts, "h": h_b, "l": l_b})
    assert res_b["anchor_price"] == 1006.50
    assert res_b["max_run_pts"] == 1550
    assert res_b["tp1_hit"] is True
    assert res_b["order_ambiguous"] is False

    # --- ขาลง (SELL, กลับทิศสมมาตรรอบ 1009.50) ---
    # กรณี ก (SELL): ลง 997 ก่อน -> เด้ง 1012.50 -> ลงแค่ 1004.00 => ระยะจริง 850 จุด, tp1_hit=False
    h_sa = np.full(48, 1010.0, dtype=np.float64)
    l_sa = np.full(48, 1008.0, dtype=np.float64)
    l_sa[5] = 997.0
    h_sa[20] = 1012.50
    l_sa[40] = 1004.0
    res_sa = compute_causal_post_sig_run_v3_4(t0, 1009.5, 1012.5, 997.0, t_close, -1, 15.0, {"ts": m5_ts, "close_ts": m5_cts, "h": h_sa, "l": l_sa})
    assert res_sa["anchor_price"] == 1012.50
    assert res_sa["max_run_pts"] == 850
    assert res_sa["tp1_hit"] is False

    # กรณี ข (SELL): เด้ง 1012.50 ก่อน -> ทุบลง 997.00 => ระยะจริง 1,550 จุด, tp1_hit=True
    h_sb = np.full(48, 1010.0, dtype=np.float64)
    l_sb = np.full(48, 1008.0, dtype=np.float64)
    h_sb[5] = 1012.50
    l_sb[20] = 997.0
    res_sb = compute_causal_post_sig_run_v3_4(t0, 1009.5, 1012.5, 997.0, t_close, -1, 15.0, {"ts": m5_ts, "close_ts": m5_cts, "h": h_sb, "l": l_sb})
    assert res_sb["anchor_price"] == 1012.50
    assert res_sb["max_run_pts"] == 1550
    assert res_sb["tp1_hit"] is True

    # กรณี ค: ทั้ง 1006.50 และ 1022.00 เกิดใน M5 แท่งเดียวกัน (แท่งที่ 10) -> order_ambiguous=True และไม่รับรอง tp1_hit
    h_amb = np.full(48, 1011.0, dtype=np.float64)
    l_amb = np.full(48, 1009.0, dtype=np.float64)
    l_amb[10] = 1006.50
    h_amb[10] = 1022.00
    res_amb = compute_causal_post_sig_run_v3_4(t0, 1009.5, 1022.0, 1006.5, t_close, 1, 15.0, {"ts": m5_ts, "close_ts": m5_cts, "h": h_amb, "l": l_amb})
    assert res_amb["order_ambiguous"] is True
    assert res_amb["tp1_hit"] is False


def test_fix_7_broken_doji_sw_box_is_removed_while_wick_poke_stays() -> None:
    """
    จุดที่ 7 (V3.4): กรอบโดจิ H4 (1,000–1,008)
    - แท่งต่อมาปิด 1,012 และ 996 (ปิดทะลุกรอบ) -> ต้องถูกตัดออกจากรายการกรอบที่ยังมีผลทันที
    - กรณีแค่ไส้แทง 1,011 แต่ราคาปิดกลับเข้า 1,006 -> กรอบต้องยังอยู่
    """
    t0 = 1_700_000_000
    h4 = 14400
    doji_box = _MockSwBox("L3_DOJI_SW", 3, "H4", created_ts=t0, body_lo=1003.0, body_hi=1005.0, wick_lo=1000.0, wick_hi=1008.0)

    # (ก) ปิดทะลุ 1,012 แล้วปิดทะลุ 996 -> ต้องถูกตัดทิ้ง
    bars_broken = {
        "H4": {
            "ts": np.array([t0, t0 + h4, t0 + 2 * h4], dtype=np.int64),
            "close_ts": np.array([t0 + h4, t0 + 2 * h4, t0 + 3 * h4], dtype=np.int64),
            "h": np.array([1008.0, 1014.0, 1009.0], dtype=np.float64),
            "l": np.array([1000.0, 1004.0, 995.0], dtype=np.float64),
            "c": np.array([1004.0, 1012.0, 996.0], dtype=np.float64),
        }
    }
    kept_broken = filter_active_doji_sw_boxes_v3_4([doji_box], bars_broken, as_of_ts=t0 + 3 * h4)
    assert len(kept_broken) == 0, f"Broken L3_DOJI_SW must be removed! got {kept_broken}"

    # (ข) ไส้แทงออก 1,011 แต่ปิดกลับเข้า 1,006 -> ต้องยังคงกรอบไว้
    bars_wick_only = {
        "H4": {
            "ts": np.array([t0, t0 + h4], dtype=np.int64),
            "close_ts": np.array([t0 + h4, t0 + 2 * h4], dtype=np.int64),
            "h": np.array([1008.0, 1011.0], dtype=np.float64),
            "l": np.array([1000.0, 1001.0], dtype=np.float64),
            "c": np.array([1004.0, 1006.0], dtype=np.float64),
        }
    }
    kept_wick = filter_active_doji_sw_boxes_v3_4([doji_box], bars_wick_only, as_of_ts=t0 + 2 * h4)
    assert len(kept_wick) == 1


def test_fix_8_stack_sig_two_distinct_anchors_produce_two_targets() -> None:
    """
    จุดที่ 8 (V3.4): ซิกค้ำ H4 ขาขึ้นสองชุด ฐานยืนยัน 1,006.50 และ 1,009.00 (ระยะ TP1=15, TP2=30)
    - สองฐานต่างกัน -> เป้าหลัก 1,024.00 / 1,039.00 และเป้าชุดที่สอง 1,021.50 / 1,036.50
    - ฐานซ้ำ ([1,009.00, 1,009.00]) -> เป้าชุดที่สองต้องเป็น None ไม่แสดงซ้ำ
    """
    res_dual = resolve_stack_dual_targets_v3_4([1006.50, 1009.00], 1009.00, 1, 15.0, 30.0)
    assert res_dual["primary_tp1_px"] == 1024.00
    assert res_dual["primary_tp2_px"] == 1039.00
    assert res_dual["stack_box2_anchor"] == 1006.50
    assert res_dual["stack_box2_tp1_px"] == 1021.50
    assert res_dual["stack_box2_tp2_px"] == 1036.50

    res_dup = resolve_stack_dual_targets_v3_4([1009.00, 1009.00], 1009.00, 1, 15.0, 30.0)
    assert res_dup["primary_tp1_px"] == 1024.00
    assert res_dup["stack_box2_tp1_px"] is None
    assert res_dup["stack_box2_tp2_px"] is None


def test_fix_9_d07_check1_fails_when_h4_data_missing() -> None:
    """
    จุดที่ 9 (V3.4): กรอบวัน D07 ห้ามผ่านข้อแรก (chk1) อัตโนมัติเมื่อไม่มีข้อมูลแท่ง H4
    - ไม่มี H4/H1 -> data_ready=False, chk1_passed=False, reason='INSUFFICIENT_CYCLE_DATA'
    - มีแท่ง H4 ปิด >= 3 แท่งพร้อมสถานะวงจร -> data_ready=True, chk1_passed=True (โดยไม่บังคับต้องมีซิก H1)
    """
    t0 = 1_700_000_000
    h4 = 14400
    res_missing = evaluate_d07_check1_cycle_v3_4(None, None, None, None, as_of_ts=t0 + 4 * h4)
    assert res_missing["data_ready"] is False
    assert res_missing["chk1_passed"] is False
    assert res_missing["reason"] == "INSUFFICIENT_CYCLE_DATA"

    h4_bars = {
        "ts": np.array([t0, t0 + h4, t0 + 2 * h4], dtype=np.int64),
        "close_ts": np.array([t0 + h4, t0 + 2 * h4, t0 + 3 * h4], dtype=np.int64),
    }
    res_ready = evaluate_d07_check1_cycle_v3_4(
        h4_bars=h4_bars,
        h1_bars=None,
        h4_cycle=SimpleNamespace(cycle_state="ACTIVE_RUN"),
        h1_cycle=None,
        as_of_ts=t0 + 4 * h4,
    )
    assert res_ready["data_ready"] is True
    assert res_ready["chk1_passed"] is True


def test_master_clean_remains_untouched_and_zero_junk() -> None:
    rep = verify_master_engine_integrity()
    assert rep.ok is True
    assert rep.master_junk_count == 0
