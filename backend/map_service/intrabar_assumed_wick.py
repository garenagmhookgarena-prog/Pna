r"""
LiveAssumedWickProjector (Stage-1 Intrabar Assumed Wick Reset)
==============================================================
อัปเดตสมอไส้อนุมานระยะที่ 1 แบบเรียลไทม์จากแท่งกำลังวิ่ง (pos=0) โดยไม่แตะต้องสถานะแท่งปิดของ maepla_pure_engine.py:
  - เมื่อซิก D1/H4/H1 อยู่ในระยะที่ 1 (anchor_stage == 1, แท่งหลังซิกยังไม่ปิดจบ)
  - หากราคาแท่งกำลังวิ่งทำ Low ใหม่ต่ำกว่าสมอเดิม (ขาขึ้น) หรือ High ใหม่สูงกว่าสมอเดิม (ขาลง)
    โดยยังไม่แตะทำลายปลายไส้ชุด PA เดิม (pa_extreme_guard_px)
    -> รีเซ็ตสมอไส้อนุมานและขยับ TP1 / TP2 ล่วงหน้าทันทีตามกฎ อ.บอย!
"""
from __future__ import annotations

import sys
from typing import Any

from backend.core.models_dto import CandleDTO, LiveAssumedWickUpdateDTO

sys.dont_write_bytecode = True

_TP_DIST_USD: dict[str, tuple[float, float]] = {
    "W1": (150.0, 300.0),
    "D1": (50.0, 100.0),
    "H4": (15.0, 30.0),
    "H1": (10.0, 20.0),
}


def project_live_assumed_wicks(
    snap: Any,
    forming_bars: dict[str, CandleDTO | None],
    live_bid: float | None = None,
) -> list[LiveAssumedWickUpdateDTO]:
    """
    คำนวณสมอไส้อนุมานสดสำหรับ TF ที่ยังอยู่ในระยะที่ 1 (ไม่เปลี่ยน state ของ PureSnapshot!)
    """
    updates: list[LiveAssumedWickUpdateDTO] = []
    m5_live = forming_bars.get("M5") or forming_bars.get("M1")

    for tf in ("D1", "H4", "H1"):
        cy = snap.cycles.get(tf)
        if cy is None or int(cy.direction) == 0 or float(cy.anchor_price) <= 0.0:
            continue
        sd = int(cy.direction)
        base_anchor = float(cy.anchor_price)
        pa_guard = float(cy.checkpoint_price) if float(cy.checkpoint_price) > 0.0 else (float(cy.sig_l) if sd == 1 else float(cy.sig_h))
        tp1_d, tp2_d = _TP_DIST_USD.get(tf, (15.0, 30.0))

        eff_anchor = base_anchor
        was_reset = False
        anchor_ts = int(getattr(cy, "post_wick_ts", 0) or getattr(cy, "sig_close_ts", 0))

        # รีเซ็ตสดได้เฉพาะ Stage-1 (ยังไม่ยืนยันจุดเช็คจริง)
        if (not bool(cy.is_confirmed_checkpoint)) and int(cy.anchor_stage) == 1:
            cand_extremes: list[tuple[float, int]] = []
            tf_live = forming_bars.get(tf)
            if tf_live is not None and tf_live.time >= int(cy.sig_close_ts):
                cand_extremes.append((tf_live.low if sd == 1 else tf_live.high, int(tf_live.time)))
            if m5_live is not None and m5_live.time >= int(cy.sig_close_ts):
                cand_extremes.append((m5_live.low if sd == 1 else m5_live.high, int(m5_live.time)))
            if live_bid is not None and live_bid > 0.0:
                cand_extremes.append((float(live_bid), anchor_ts))

            for ex_px, ex_ts in cand_extremes:
                if sd == 1:
                    # ทำไส้ล่างใหม่ลึกกว่าสมอเดิม แต่ยังไม่ทะลุจุดคุ้มครอง PA เดิม
                    if pa_guard <= ex_px < eff_anchor - 0.02:
                        eff_anchor = round(ex_px, 2)
                        anchor_ts = ex_ts
                        was_reset = True
                else:
                    if eff_anchor + 0.02 < ex_px <= pa_guard:
                        eff_anchor = round(ex_px, 2)
                        anchor_ts = ex_ts
                        was_reset = True

        tp1_px = round(eff_anchor + sd * tp1_d, 2)
        tp2_px = round(eff_anchor + sd * tp2_d, 2)
        if bool(cy.is_confirmed_checkpoint):
            stg_th = "ระยะที่ 2: ไส้หลังซิกแท้ (ยืนยันจุดเช็คแล้ว)"
        elif was_reset:
            stg_th = "ระยะที่ 1: รีเซ็ตไส้อนุมานใหม่สด (ยังไม่ปิดแท่ง)"
        else:
            stg_th = "ระยะที่ 1: ไส้อนุมานชั่วคราว (รอปิดแท่งยืนยัน)"

        updates.append(
            LiveAssumedWickUpdateDTO(
                tf=tf,
                direction=sd,
                anchor_px=round(eff_anchor, 2),
                tp1_px=tp1_px,
                tp2_px=tp2_px,
                was_reset=was_reset,
                anchor_ts_utc=anchor_ts,
                pa_extreme_guard_px=round(pa_guard, 2),
                stage_label_th=stg_th,
            )
        )
    return updates
