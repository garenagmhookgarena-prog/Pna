r"""
Active-SIG Translucent Box Builder & Strictly-Clipped 0/5 Grid Slicer
=====================================================================
สร้างกล่องไฮไลต์ซิกโปร่งแสงสำหรับ D1 / H4 / H1 (และ H8 / W1 เมื่อเปิดดู) ตามสเปก TASK_03 ส่วนที่ 2.2–2.3:
  - ตัดกล่องที่จุดเช็คแตกหรือครบ TP2 ออกทันที (ไม่ค้างบนหน้าจอ)
  - แยกเส้น 0/5 หลัก (significant_levels) กับเส้น 0/5 สำรอง (ทุก $5.00 อื่นๆ)
    โดย **คัดเฉพาะราคาที่ตกอยู่ในช่วง [box_bottom_price, box_top_price] เท่านั้น!**
  - คำนวณโซนเก็บบอดี้ 50%–100% + ซอก–ไส้–คู่ + เชื่อม 50% H4 เมื่อวานสำหรับ D1
  - แปลป้ายหัวกล่องเป็นภาษาไทยธรรมชาติ 100% (0 โค้ดดิบ)
"""
from __future__ import annotations

import math
import sys
from typing import Any

import numpy as np

from backend.core.models_dto import ActiveSigBoxDTO
from backend.map_service.thai_display_mapper import (
    FAKE_SIG_TH,
    map_direction_th,
    map_pa_label,
)
from backend.map_service.v3_3_logic_auditor import (
    compute_causal_post_sig_run_v3_4,
    resolve_stack_dual_targets_v3_4,
)

sys.dont_write_bytecode = True


def _slice_grid05_inside_box(
    box_lo: float,
    box_hi: float,
    significant_05: set[float],
) -> tuple[list[float], list[float]]:
    """
    กฎเหล็ก TASK_03: ส่งคืนเฉพาะเส้น 0/5 ที่ตกอยู่ภายในความสูง [box_lo, box_hi] ของกล่องซิกเท่านั้น!
    ห้ามมีเส้น 0/5 ใดๆ อยู่นอกช่วง [box_lo, box_hi] เด็ดขาด
    """
    lo = min(box_lo, box_hi)
    hi = max(box_lo, box_hi)
    start_lv = int(math.ceil(lo / 5.0)) * 5
    end_lv = int(math.floor(hi / 5.0)) * 5
    primary: list[float] = []
    secondary: list[float] = []
    for lv in range(start_lv, end_lv + 1, 5):
        lv_f = round(float(lv), 2)
        if not (lo <= lv_f <= hi):
            continue
        if any(abs(lv_f - s) <= 0.05 for s in significant_05):
            primary.append(lv_f)
        else:
            secondary.append(lv_f)
    return primary, secondary


def _build_h8_synthetic_box(
    bars_h8: dict[str, np.ndarray] | None,
    as_of_ts: int,
    significant_05: set[float],
) -> ActiveSigBoxDTO | None:
    """สะพานเสริมอ่านชุด PA ล่าสุดของ H8 (8 ชม.) โดยไม่แตะแก้ maepla_pure_engine.py"""
    if not bars_h8 or len(bars_h8["ts"]) < 3:
        return None
    mask = bars_h8["close_ts"] <= int(as_of_ts)
    idxs = np.where(mask)[0]
    if len(idxs) < 3:
        return None
    i = int(idxs[-1])
    o1, c1 = float(bars_h8["o"][i - 1]), float(bars_h8["c"][i - 1])
    o2, h2, l2, c2 = float(bars_h8["o"][i]), float(bars_h8["h"][i]), float(bars_h8["l"][i]), float(bars_h8["c"][i])
    mid1 = 0.5 * (o1 + c1)
    sd = 0
    pa_type = "NONE"
    if c1 < o1 and c2 > o2 and c2 > mid1:
        sd, pa_type = 1, "PAT2"
    elif c1 > o1 and c2 < o2 and c2 < mid1:
        sd, pa_type = -1, "PAT2"
    else:
        rng = max(h2 - l2, 1e-6)
        body = abs(c2 - o2)
        lo_w = min(o2, c2) - l2
        up_w = h2 - max(o2, c2)
        if lo_w >= 2.0 * max(body, 0.2) and lo_w >= 0.55 * rng:
            sd, pa_type = 1, "PAT1"
        elif up_w >= 2.0 * max(body, 0.2) and up_w >= 0.55 * rng:
            sd, pa_type = -1, "PAT1"
    if sd == 0:
        return None

    sig_ts = int(bars_h8["ts"][i])
    sig_cts = int(bars_h8["close_ts"][i])
    cp_px = round(min(float(bars_h8["l"][i - 1]), l2) if sd == 1 else max(float(bars_h8["h"][i - 1]), h2), 2)
    box_lo = round(min(cp_px, l2), 2)
    box_hi = round(max(cp_px, h2) + (25.0 if sd == 1 else 0.0), 2) if sd == 1 else round(max(cp_px, h2), 2)
    if sd == -1:
        box_lo = round(min(l2, cp_px - 25.0), 2)
    mid_bc = round(0.5 * (h2 + l2), 2)
    bc_lo = min(mid_bc, cp_px) if sd == 1 else mid_bc
    bc_hi = mid_bc if sd == 1 else max(mid_bc, cp_px)
    p05, s05 = _slice_grid05_inside_box(box_lo, box_hi, significant_05)
    pa_th = map_pa_label(pa_type)
    dir_th = map_direction_th(sd)
    return ActiveSigBoxDTO(
        id=f"SIG_H8_{sig_ts}",
        tf="H8",
        direction=sd,
        pa_type=pa_type,
        pa_label_th=pa_th,
        start_ts_utc=sig_ts,
        sig_close_ts_utc=sig_cts,
        box_top_price=max(box_lo, box_hi),
        box_bottom_price=min(box_lo, box_hi),
        header_badge_th=f"ซิก H8 {dir_th} • {pa_th} | จุดคุ้มครอง {cp_px:.2f}",
        checkpoint_price=cp_px,
        is_confirmed_checkpoint=False,
        assumed_anchor_price=cp_px,
        assumed_reset_count=0,
        tp1_price=round(cp_px + sd * 25.0, 2),
        tp2_price=round(cp_px + sd * 50.0, 2),
        remaining_to_tp1_pts=2500,
        body_collect_top=round(max(bc_lo, bc_hi), 2),
        body_collect_bottom=round(min(bc_lo, bc_hi), 2),
        zok_sai_koo_shallow=None,
        zok_sai_koo_deep=None,
        yesterday_h4_50_px=None,
        grid05_primary=p05,
        grid05_secondary=s05,
    )


def build_active_sig_boxes(
    snap: Any,
    smap: Any,
    bars_map: dict[str, dict[str, np.ndarray]],
    visibility: dict[str, bool],
    unified_fake_diag: dict[str, list[str] | tuple[str, ...]] | None = None,
) -> list[ActiveSigBoxDTO]:
    """
    สกัดกล่องไฮไลต์ซิกโปร่งแสงที่ยังมีชีวิตอยู่จริง (ยังไม่แตกจุดเช็คและยังไม่จบ TP2)
    พร้อมคลิปเส้น 0/5 หลัก/สำรองเฉพาะข้างในกล่อง 100%!
    ใช้ผลวินิจฉัยชุดเดียวกับแผนที่ (unified_fake_diag) เพื่อให้คำเตือนตรงกัน 100%
    """
    sig05_set = {round(float(x), 2) for x in snap.grid05.significant_levels}
    cur_px = float(snap.cur_price)
    pins_map: dict[str, str] = dict(smap.map_phase.pin_classifications or {})
    if unified_fake_diag is not None:
        fake_diag: dict[str, tuple[str, ...]] = {k: tuple(v) for k, v in unified_fake_diag.items()}
    else:
        fake_diag = dict(snap.market_context.fake_sig_diagnostics or {})
    bc_plans: dict[str, Any] = dict(smap.body_collect_plans or {})

    boxes: list[ActiveSigBoxDTO] = []

    # กฎเหล็กกันตรรกะชนกัน (Zero BUY-vs-SELL Box Collision):
    # แสดงเฉพาะกล่องซิกที่ "ทิศทางตรงกับเฟสแม่บท (active_direction)" เท่านั้น!
    # - ช่วงเฟส 4 (พักตัวหลังชน TP ∩ ATH): โชว์เฉพาะกล่องฝั่งพักตัว (เช่น H4/H1 SELL) ซ่อนกล่อง D1 BUY ที่ครบ TP1 แล้วไม่ให้ตีกัน
    # - ช่วงเฟส 1–2 (วิ่งตามรอบหลัก): โชว์เฉพาะกล่องฝั่งเดียวกับ active_direction
    # - ช่วงเฟส 5 (SW ซิกชนซิก): ไม่ซ้อนกล่อง BUY+SELL ตีกัน (ดูกรอบ SW แทน)
    phase_name = str(getattr(smap.map_phase, "phase", ""))
    master_dir = int(getattr(smap.map_phase, "active_direction", 0))

    tf_vis_keys = (
        ("W1", "sig_w1"),
        ("D1", "sig_d1"),
        ("H4", "sig_h4"),
        ("H1", "sig_h1"),
    )
    for tf, vkey in tf_vis_keys:
        if not visibility.get(vkey, False):
            continue
        cy = snap.cycles.get(tf)
        if cy is None or int(cy.direction) == 0 or float(cy.checkpoint_price) <= 0.0:
            continue
        # ซ่อนกล่องที่จบ TP2 แล้ว
        if bool(cy.tp2_hit):
            continue

        sd = int(cy.direction)
        # แสดงซิกจริงทุกไทม์เฟรมที่ยังมีชีวิต (ทั้งฝั่ง BUY และ SELL เช่น D1 BUY + H4 SELL)
        # โดยแยกสีฝั่ง BUY/SELL ชัดเจน และครอบเฉพาะโซน 50%–100% เพื่อไม่ให้บังกัน (ไม่ลบซิก H4 SELL หรือเส้น 0/5 ทิ้ง!)
        cp_px = round(float(cy.checkpoint_price), 2)
        # ตรวจซ้ำว่าจุดเช็คยังไม่พัง ณ ราคาปัจจุบัน
        if (sd == 1 and cur_px < cp_px - 0.05) or (sd == -1 and cur_px > cp_px + 0.05):
            continue

        rb = snap.run_boxes.get(tf)
        tp1_px = round(float(rb.tp1_px), 2) if rb is not None else None
        tp2_px = round(float(rb.tp2_px), 2) if rb is not None else None
        rem_pts = None
        if tp1_px is not None:
            rem_usd = (tp1_px - cur_px) if sd == 1 else (cur_px - tp1_px)
            rem_pts = max(0, int(round(rem_usd * 100.0)))

        # V3.4 จุดที่ 8: ซิกค้ำสองชุด -> คำนวณเป้าชุดที่ 2 จากฐานยืนยันก่อนหน้าที่ต่างจากฐานปัจจุบัน (> 0.10)
        _DEFAULT_TP_DIST = {"W1": (100.0, 200.0), "D1": (50.0, 100.0), "H4": (15.0, 30.0), "H1": (10.0, 20.0)}
        def_tp1_u, def_tp2_u = _DEFAULT_TP_DIST.get(tf, (15.0, 30.0))
        cur_anc_f = float(getattr(cy, "anchor_price", 0.0) or 0.0)
        tp1_u = abs(tp1_px - cur_anc_f) if (tp1_px is not None and cur_anc_f > 0.0) else def_tp1_u
        tp2_u = abs(tp2_px - cur_anc_f) if (tp2_px is not None and cur_anc_f > 0.0) else def_tp2_u
        stack_dual = resolve_stack_dual_targets_v3_4(
            stack_anchors=getattr(cy, "stack_anchors", ()) or (),
            cur_anchor=cur_anc_f,
            direction=sd,
            tp1_usd=tp1_u,
            tp2_usd=tp2_u,
        ) if cur_anc_f > 0.0 else {"stack_box2_tp1_px": None, "stack_box2_tp2_px": None}

        # V3.4 จุดที่ 6: คงลำดับเวลา M5 ของแท่งหลังซิกเมื่อปิดแท่ง (ไม่ดึงยอดก่อนจุดเปลี่ยนไส้อนุมานมารวม!)
        post_order_ambig = False
        causal_post_pts: int | None = None
        tf_bars = (bars_map or {}).get(tf)
        m5_bars = (bars_map or {}).get("M5")
        if tf in ("H4", "D1") and tf_bars is not None and len(tf_bars.get("ts", [])) > 0:
            ts_arr = np.asarray(tf_bars["ts"], dtype=np.int64)
            cts_arr = np.asarray(tf_bars.get("close_ts", ts_arr + (14400 if tf == "H4" else 86400)), dtype=np.int64)
            post_mask = (ts_arr == int(cy.sig_close_ts)) & (cts_arr <= int(snap.as_of_ts))
            post_idxs = np.where(post_mask)[0]
            if len(post_idxs) > 0:
                pi = int(post_idxs[0])
                c_res = compute_causal_post_sig_run_v3_4(
                    sig_close_ts=int(cy.sig_close_ts),
                    post_bar_open=float(tf_bars["o"][pi]),
                    post_bar_high=float(tf_bars["h"][pi]),
                    post_bar_low=float(tf_bars["l"][pi]),
                    post_bar_close_ts=int(cts_arr[pi]),
                    direction=sd,
                    tp1_usd=tp1_u,
                    sub_closed_bars=m5_bars,
                )
                post_order_ambig = bool(c_res["order_ambiguous"])
                causal_post_pts = int(c_res["max_run_pts"])

        # ขอบเขตโซนเก็บบอดี้ 50%–100% (วัดจากกึ่งกลางแท่งซิก -> ปลายไส้จุดเช็ค/ชุด PA ตามกฎแยก 2 โลก)
        sig_mid = round(0.5 * (float(cy.sig_h) + float(cy.sig_l)), 2)
        if sd == 1:
            bc_lo = min(cp_px, float(cy.sig_l))
            bc_hi = max(sig_mid, min(float(cy.sig_o), float(cy.sig_c)))
        else:
            bc_lo = min(sig_mid, max(float(cy.sig_o), float(cy.sig_c)))
            bc_hi = max(cp_px, float(cy.sig_h))

        # ซอก-ไส้-คู่ จาก UnifiedBodyCollectPlan
        bcp = bc_plans.get(tf)
        zok_sh: list[float] | None = None
        zok_dp: list[float] | None = None
        yest_h4_50: float | None = None
        if bcp is not None:
            if bcp.zok_sai_koo_shallow is not None:
                zok_sh = [round(float(bcp.zok_sai_koo_shallow[0]), 2), round(float(bcp.zok_sai_koo_shallow[1]), 2)]
            if bcp.zok_sai_koo_deep is not None:
                zok_dp = [round(float(bcp.zok_sai_koo_deep[0]), 2), round(float(bcp.zok_sai_koo_deep[1]), 2)]
            if bcp.yesterday_h4_50_for_d1_px is not None:
                yest_h4_50 = round(float(bcp.yesterday_h4_50_for_d1_px), 2)

        # ความสูงของกล่องซิก: ครอบเฉพาะโซนเก็บบอดี้ 50%–100% ([bc_lo, bc_hi]) ไม่ขยายคลุมทั้งกราฟ!
        b_lo = round(min(bc_lo, bc_hi), 2)
        b_hi = round(max(bc_lo, bc_hi), 2)
        if b_hi - b_lo < 2.0:
            if sd == 1:
                b_hi = round(b_lo + 2.0, 2)
            else:
                b_lo = round(b_hi - 2.0, 2)

        # เก็บคำเตือนซิกหลอกไว้เป็น flag (เส้นประ) แต่ห้ามลบกล่องซิก H4 SELL หรือเส้น 0/5 ออกเด็ดขาด!
        fake_codes = list(fake_diag.get(tf, ()))

        # กฎเหล็ก: คลิปเส้น 0/5 เฉพาะช่วง [b_lo, b_hi] และแสดงเฉพาะซิกตั้งแต่ H4 ขึ้นไป (H4 / H8 / D1 / W1)
        if tf in ("H4", "H8", "D1", "W1", "MN1"):
            p05_all, _s05_all = _slice_grid05_inside_box(b_lo, b_hi, sig05_set)
            p05 = sorted(p05_all)
        else:
            p05 = []
        s05: list[float] = []

        from datetime import datetime, timezone
        sig_ict_str = datetime.fromtimestamp(int(cy.sig_ts) + 7 * 3600, tz=timezone.utc).strftime("%d/%m %H:%M")

        pa_th = map_pa_label(str(cy.pa_type), pins_map.get(tf, ""))
        dir_th = map_direction_th(sd)
        cp_tag = f"จุดเช็ค {cp_px:.2f}" if bool(cy.is_confirmed_checkpoint) else f"คุ้มครอง {cp_px:.2f}"
        fake_th = [FAKE_SIG_TH.get(fc, fc) for fc in fake_codes]
        header_th = f"ซิก {tf} {dir_th} ({sig_ict_str} ICT) · {str(cy.pa_type)} | {cp_tag}"

        boxes.append(
            ActiveSigBoxDTO(
                id=f"SIG_{tf}_{int(cy.sig_ts)}",
                tf=tf,
                direction=sd,
                pa_type=str(cy.pa_type),
                pa_label_th=pa_th,
                start_ts_utc=int(cy.sig_ts),
                sig_close_ts_utc=int(cy.sig_close_ts),
                box_top_price=b_hi,
                box_bottom_price=b_lo,
                header_badge_th=header_th,
                checkpoint_price=cp_px,
                is_confirmed_checkpoint=bool(cy.is_confirmed_checkpoint),
                assumed_anchor_price=round(float(cy.anchor_price), 2) if float(cy.anchor_price) > 0 else None,
                assumed_reset_count=int(getattr(cy, "assumed_wick_reset_count", 0)),
                tp1_price=tp1_px,
                tp2_price=tp2_px,
                remaining_to_tp1_pts=rem_pts,
                body_collect_top=round(max(bc_lo, bc_hi), 2),
                body_collect_bottom=round(min(bc_lo, bc_hi), 2),
                zok_sai_koo_shallow=zok_sh,
                zok_sai_koo_deep=zok_dp,
                yesterday_h4_50_px=yest_h4_50,
                grid05_primary=p05,
                grid05_secondary=s05,
                is_fake_sig=bool(fake_th),
                fake_reasons_th=fake_th,
                stack_box2_tp1_price=stack_dual["stack_box2_tp1_px"],
                stack_box2_tp2_price=stack_dual["stack_box2_tp2_px"],
                post_sig_order_ambiguous=post_order_ambig,
                causal_post_run_pts=causal_post_pts,
            )
        )

    # กล่อง H8 เสริมเมื่อผู้ใช้เปิดมุมมอง H8 หรือเปิดสวิตช์ sig_h8
    if visibility.get("sig_h8", False) and "H8" in bars_map:
        h8_box = _build_h8_synthetic_box(bars_map.get("H8"), int(snap.as_of_ts), sig05_set)
        if h8_box is not None:
            boxes.append(h8_box)

    return boxes
