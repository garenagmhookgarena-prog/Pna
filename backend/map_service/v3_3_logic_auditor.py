# -*- coding: utf-8 -*-
r"""
MaePla V3.3 Structural Logic Auditor (แก้ไขครบ 5 จุดตามรายงานตรวจเทียบแม่ปลา V3.2)
=================================================================================
- ห้ามแตะแก้ C:\MaePla_V3_Master_Clean\ (Read-Only 100%) — ทำงานในชั้น Adapter ของ Cockpit
- แก้ครบทั้ง 5 จุดอย่างแม่นยำและทดสอบได้แบบ Unit Test:
  1. ซิก 1–3 แท่งทุกรูปแบบแยกตรวจแนวรับ (BUY) ออกจากแนวต้าน (SELL) + เลข 0/5 ต้องอยู่ใน significant_levels จริง
  2. กรอบ SW ที่เพิ่งเกิดพร้อมซิกห้ามย้อนมารับรองตำแหน่งซิกของตัวเอง (ต้องยืนยันก่อนชุดซิกเริ่ม)
  3. ตัวนับแตะ ATH นับเฉพาะแท่ง H1 หลังเวลาสร้างเส้น 19:00 ICT แบบนับเหตุการณ์ (ออกจากโซนแล้วกลับมาถึงนับเพิ่ม)
  4. รวมคำเตือนกลุ่มแท่งเก่าขวาง (INTO_LEFT_CONGESTION_WALL) + คำเตือนตำแหน่งเป็นชุดเดียวส่งถึงทั้งแผนที่และกล่องซิก
  5. สร้างข้อมูลจุดชนเป้า (Collision) จากราคาเป้าที่ชนจริง (TP1 / TP2 / STRETCH) ไม่ยึดติด TP1
"""
from __future__ import annotations

import sys
from typing import Any

import numpy as np

sys.dont_write_bytecode = True

OVL_MAX_USD = 3.00
GRID05_SIG_TOL_USD = 1.50
TF_SEC_MAP = {
    "M1": 60,
    "M5": 300,
    "M15": 900,
    "M30": 1800,
    "H1": 3600,
    "H4": 14400,
    "H8": 28800,
    "D1": 86400,
    "W1": 604800,
    "MN": 2592000,
    "MN1": 2592000,
}


def compute_pa_sequence_start_ts(sig_ts: int, pa_type: str, tf: str) -> int:
    """คำนวณเวลาเปิดของแท่งแรกในชุด PA (PAT1=1 แท่ง, PAT2=2 แท่ง, PAT3_*=3 แท่ง)"""
    sec = TF_SEC_MAP.get(str(tf).upper(), 14400)
    pt = str(pa_type or "").upper()
    if pt.startswith("PAT3"):
        return int(sig_ts) - 2 * sec
    if pt == "PAT2":
        return int(sig_ts) - sec
    return int(sig_ts)


def filter_independent_sw_boxes(
    sw_boxes: list[Any] | tuple[Any, ...],
    sig_start_ts: int,
) -> tuple[list[Any], list[Any]]:
    """
    จุดที่ 2: แยกกรอบไซด์เวย์ที่ยืนยันก่อนชุดซิกเริ่ม (หลักฐานอิสระ) ออกจากกรอบที่เพิ่งเกิดพร้อมซิก
    คืนค่า (independent_boxes, concurrent_boxes)
    """
    independent: list[Any] = []
    concurrent: list[Any] = []
    for b in sw_boxes or ():
        # ใช้เวลาที่กรอบยืนยันครบเงื่อนไข (confirmed_ts ถ้ามี, ไม่เช่นนั้นใช้ created_ts)
        conf_ts = int(getattr(b, "confirmed_ts", 0) or getattr(b, "created_ts", 0))
        if conf_ts > 0 and conf_ts < int(sig_start_ts):
            independent.append(b)
        else:
            concurrent.append(b)
    return independent, concurrent


def resolve_touch_role_at_sig(
    touch: Any,
    sig_ts: int,
    ref_close_px: float | None = None,
) -> str:
    """
    จุดที่ 1: ระบุบทบาทแนวสัมผัส ณ เวลาเกิดซิก ("SUP" | "RES" | "PENDING")
    - SUP -> "SUP", RES -> "RES"
    - FLIP -> ตรวจบทบาทที่ยืนยันแล้ว ณ เวลาเกิดซิกจากราคาอ้างอิงก่อนเกิดซิก (เหนือแนว=SUP, ใต้แนว=RES)
              หากไม่มีข้อมูลยืนยันให้คืน "PENDING"
    """
    role = str(getattr(touch, "role", "")).upper()
    if role == "SUP":
        return "SUP"
    if role == "RES":
        return "RES"
    if role == "FLIP":
        last_t = int(getattr(touch, "last_touch_ts", 0) or 0)
        if last_t > int(sig_ts):
            return "PENDING"
        confirmed_role = str(getattr(touch, "confirmed_role", "")).upper()
        if confirmed_role in ("SUP", "RES"):
            return confirmed_role
        if ref_close_px is not None:
            px = float(getattr(touch, "price", 0.0))
            if ref_close_px > px + 0.50:
                return "SUP"
            if ref_close_px < px - 0.50:
                return "RES"
        return "PENDING"
    return "PENDING"


def compute_causal_ath_event_stamps(
    ath_events: list[tuple[int, float]],
    h1_closed: dict[str, np.ndarray] | None,
    as_of_ts: int,
    tol_usd: float = 0.50,
    exit_buf_usd: float = 1.00,
) -> dict[float, int]:
    """
    จุดที่ 3: นับจำนวนเหตุการณ์กลับมาแตะเส้น ATH เฉพาะ *หลัง* เวลาสร้างเส้น (19:00 ICT)
    - แยกแท่งสร้างยอดออกจากการกลับมาทดสอบ (เริ่มนับเฉพาะแท่งที่เปิดหลัง created_ts)
    - นับเป็นจำนวนเหตุการณ์ (Event-based): ออกจากโซน [lv-exit_buf, lv+exit_buf] แล้วกลับมาแตะใหม่จึงนับเพิ่ม +1
    """
    out: dict[float, int] = {}
    if not ath_events:
        return out
    if h1_closed is None or len(h1_closed.get("ts", [])) == 0:
        for _cts, lv in ath_events:
            out[round(float(lv), 2)] = 0
        return out

    ts_arr = np.asarray(h1_closed["ts"], dtype=np.int64)
    cts_arr = np.asarray(h1_closed.get("close_ts", ts_arr + 3600), dtype=np.int64)
    h_arr = np.asarray(h1_closed["h"], dtype=np.float64)
    l_arr = np.asarray(h1_closed["l"], dtype=np.float64)

    valid_mask = cts_arr <= int(as_of_ts)
    ts_v = ts_arr[valid_mask]
    h_v = h_arr[valid_mask]
    l_v = l_arr[valid_mask]

    for created_ts, lv_raw in ath_events:
        lv = round(float(lv_raw), 2)
        # กรองเฉพาะแท่งที่เปิดหลังเวลาสร้างเส้น ATH เท่านั้น (ไม่นับแท่งก่อนสร้างหรือแท่งที่สร้างยอดเอง!)
        after_idx = np.where(ts_v >= int(created_ts))[0]
        event_count = 0
        # เริ่มต้นจากนอกโซนหลังเวลาสร้างเส้น หากแท่งแรกหลังสร้างเส้นยังติดยอดเดิมอยู่ต้องออกจากโซนก่อนจึงนับเป็นการกลับมาทดสอบ
        in_zone = False
        has_left_after_create = False
        for idx in after_idx:
            hi = float(h_v[idx])
            lo = float(l_v[idx])
            touches = (hi >= lv - tol_usd) and (lo <= lv + tol_usd)
            outside = (hi < lv - exit_buf_usd) or (lo > lv + exit_buf_usd)
            if not has_left_after_create:
                if outside:
                    has_left_after_create = True
                    in_zone = False
                elif touches:
                    # กลับมาแตะโดยไม่ได้ต่อเนื่องจากยอดที่กำลังสร้าง -> นับเป็นเหตุการณ์แรก
                    event_count += 1
                    in_zone = True
                    has_left_after_create = True
                continue
            if touches:
                if not in_zone:
                    event_count += 1
                    in_zone = True
            elif outside:
                in_zone = False
        out[lv] = event_count
    return out


def audit_sig_position_v3_3(
    cy: Any,
    tf: str,
    ath_events: list[tuple[int, float]],
    touch_lines_by_tf: dict[str, Any],
    d07: Any,
    sw_boxes: list[Any] | tuple[Any, ...],
    significant_05: list[float] | tuple[float, ...],
    prior_close_px: float | None = None,
    has_left_congestion: bool = False,
    existing_reasons: list[str] | tuple[str, ...] = (),
) -> list[str]:
    """
    จุดที่ 1 + 2 + 4: ตรวจตำแหน่งและสิ่งกีดขวางของซิกอย่างเป็นอิสระจากการยืนยันไส้หลังซิก
    - ใช้กับทุกรูปแบบ PA (1, 2, 3 แท่ง) ทั้งขาขึ้น (+1) และขาลง (-1)
    - แยกแนวรับ (sup_frames) และแนวต้าน (res_frames) ชัดเจน
    - รับรองเลข 0/5 เฉพาะที่อยู่ใน significant_05 เท่านั้น (ไม่ให้เลขหาร 5 ทั่วไปผ่านฟรี)
    - รับรองกรอบ SW เฉพาะกรอบที่ยืนยัน *ก่อน* ชุดซิกเริ่มเท่านั้น
    - ผสาน INTO_LEFT_CONGESTION_WALL เข้าชุดคำเตือนเดียวกับแผนที่และกล่องซิก
    """
    if cy is None or int(getattr(cy, "direction", 0)) == 0 or int(getattr(cy, "sig_ts", 0)) == 0:
        return []

    sd = int(cy.direction)
    sig_ts = int(cy.sig_ts)
    pa_type = str(getattr(cy, "pa_type", "NONE"))
    sig_start_ts = compute_pa_sequence_start_ts(sig_ts, pa_type, tf)

    # คงเฉพาะคำเตือนที่ไม่ใช่ผลเก่าของ FLOATING_NO_FRAME / WRONG_SIDE_PIN (คำนวณใหม่แบบแม่นยำ V3.3)
    reasons: list[str] = [
        r for r in existing_reasons if r not in ("FLOATING_NO_FRAME", "WRONG_SIDE_PIN", "WRONG_SIDE_PA")
    ]

    sup_frames: list[float] = []
    res_frames: list[float] = []
    pending_flip_frames: list[float] = []

    # 1) ATH ที่สร้างเสร็จก่อนชุดซิกเริ่ม (แยกฝั่งตามราคาอ้างอิงก่อนเกิดซิก)
    for created_ts, ath_px in ath_events or ():
        if int(created_ts) > sig_ts:
            continue
        ap = float(ath_px)
        if prior_close_px is not None:
            if prior_close_px >= ap - 0.50:
                sup_frames.append(ap)
            else:
                res_frames.append(ap)
        else:
            # หากไม่ส่ง prior_close_px ใช้ตำแหน่งเทียบเปิดแท่งซิก
            sig_o = float(getattr(cy, "sig_o", ap))
            if sig_o >= ap:
                sup_frames.append(ap)
            else:
                res_frames.append(ap)

    # 2) Touch-Lines (W1 / D1 / H4 / H1 ที่สะอาด) แยกฝั่งรับ/ต้านชัดเจน
    for tf_k in ("W1", "D1", "H4", "H1"):
        for t in (touch_lines_by_tf or {}).get(tf_k, ()):
            if not (bool(getattr(t, "clean", True)) or tf_k in ("W1", "D1")):
                continue
            r_resolved = resolve_touch_role_at_sig(t, sig_ts, ref_close_px=prior_close_px)
            px = float(getattr(t, "price", 0.0))
            if r_resolved == "SUP":
                sup_frames.append(px)
            elif r_resolved == "RES":
                res_frames.append(px)
            else:
                pending_flip_frames.append(px)

    # 3) กรอบวัน D07 (ขอบล่าง=รับ, ขอบบน=ต้าน)
    if d07 is not None:
        sup_frames.append(float(getattr(d07, "lo_px", 0.0)))
        res_frames.append(float(getattr(d07, "hi_px", 0.0)))

    # 4) กรอบ SW: นับเฉพาะกรอบที่ยืนยัน *ก่อน* ชุดซิกเริ่มเท่านั้น (จุดที่ 2!)
    indep_sw, _concurrent_sw = filter_independent_sw_boxes(sw_boxes, sig_start_ts)
    for b in indep_sw:
        if int(getattr(b, "tier_order", 1)) in (1, 2):
            sup_frames.extend([float(b.body_lo), float(b.wick_lo)])
            res_frames.extend([float(b.body_hi), float(b.wick_hi)])

    # 5) 0/5 ที่มีหลักฐานกรอบจริงรองรับเท่านั้น (ห้ามใช้ round(wick/5)*5 ทั่วไป!)
    sig05_list = [float(x) for x in (significant_05 or ())]

    # ตรวจไส้ทั้งจุดเช็คชุด PA และไส้แท่งซิก
    wick_ref = float(cy.sig_l) if sd == 1 else float(cy.sig_h)
    opp_wick = float(cy.sig_h) if sd == 1 else float(cy.sig_l)

    near_sup = any(abs(wick_ref - sp) <= OVL_MAX_USD for sp in sup_frames)
    near_res = any(abs(wick_ref - rp) <= OVL_MAX_USD for rp in res_frames)
    near_opp_res = any(abs(opp_wick - rp) <= OVL_MAX_USD for rp in res_frames)
    near_opp_sup = any(abs(opp_wick - sp) <= OVL_MAX_USD for sp in sup_frames)
    near_sig05 = any(abs(wick_ref - g05) <= GRID05_SIG_TOL_USD for g05 in sig05_list)
    near_pending = any(abs(wick_ref - pf) <= OVL_MAX_USD for pf in pending_flip_frames)

    if sd == 1:
        has_valid_side = near_sup or near_sig05
        is_wrong_side = (not has_valid_side) and (near_res or near_opp_res)
    else:
        has_valid_side = near_res or near_sig05
        is_wrong_side = (not has_valid_side) and (near_sup or near_opp_sup)

    if is_wrong_side:
        tag = "WRONG_SIDE_PIN" if pa_type == "PAT1" else "WRONG_SIDE_PA"
        if tag not in reasons:
            reasons.append(tag)
    elif not has_valid_side:
        if near_pending:
            if "POSITION_PENDING_CONFIRM" not in reasons:
                reasons.append("POSITION_PENDING_CONFIRM")
        else:
            if "FLOATING_NO_FRAME" not in reasons:
                reasons.append("FLOATING_NO_FRAME")

    if has_left_congestion and "INTO_LEFT_CONGESTION_WALL" not in reasons:
        reasons.append("INTO_LEFT_CONGESTION_WALL")

    return reasons


def build_collision_target_fields(
    anchor_price: float,
    tp_price: float,
    tp_tier: str,
    target_frame_price: float,
) -> dict[str, Any]:
    """
    จุดที่ 5: คำนวณราคาเป้าที่ชนจริงและระยะวิ่งจากเป้าที่ชน (TP1 / TP2 / STRETCH) โดยไม่อ้างเป้าแรกซ้ำ
    """
    anc = round(float(anchor_price), 2)
    hit_px = round(float(tp_price), 2)
    tgt_px = round(float(target_frame_price), 2)
    dist_pts = int(round(abs(hit_px - anc) * 100.0))
    return {
        "tp_tier": str(tp_tier or "TP1").upper(),
        "hit_tp_price": hit_px,
        "target_frame_price": tgt_px,
        "distance_pts": dist_pts,
        "collision_band_lo": round(min(tgt_px, hit_px) - 1.5, 2),
        "collision_band_hi": round(max(tgt_px, hit_px) + 1.5, 2),
    }
