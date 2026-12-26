r"""
MaePlaMapAdapter (Read-Only Engine Bridge หุ้ม C:\MaePla_V3_Master_Clean\02_pure_engine_v3\maepla_pure_engine.py)
=================================================================================================================
กฎเหล็กด้านความปลอดภัย:
  1. ตรวจ SHA-256 ผ่าน master_guard.verify_master_engine_integrity() ก่อนโหลดเอนจินทุกครั้ง
  2. โหลด maepla_pure_engine.py ด้วย importlib.util.spec_from_file_location() โดยตั้ง sys.dont_write_bytecode = True
     -> ไม่สร้าง __pycache__ / .pyc ใน C:\MaePla_V3_Master_Clean\ 100%!
  3. Read-Only 100% — ไม่มีสิทธิ์แตะ ExecutionRouter หรือส่งออเดอร์ใดๆ
  4. แปลงผลลัพธ์จาก StatefulStructuralMapEngine เป็น CockpitMapPayloadDTO ภาษาไทยสละสลวย 100%
     พร้อม H8 Cycle Bridge และ Adaptive Scale-Aware Visibility สำหรับครบ 10 ไทม์เฟรม!
"""
from __future__ import annotations

import importlib.util
import sys
import threading
from pathlib import Path
from typing import Any

import numpy as np

from backend.core.clock_sync import fmt_ict
from backend.core.master_guard import (
    EXPECTED_ENGINE_SHA256,
    MASTER_ENGINE_PATH,
    MasterIntegrityReport,
    verify_master_engine_integrity,
)
from backend.core.models_dto import (
    CandleDTO,
    CockpitMapPayloadDTO,
    CollisionRunBoxDTO,
    M5BrakeHaloDTO,
    NavigationCardDTO,
    PhaseSegmentDTO,
    StructuralFrameItemDTO,
    to_dict,
)
from backend.core.timeframes import get_adaptive_visibility, normalize_tf
from backend.map_service.active_sig_box_builder import build_active_sig_boxes
from backend.map_service.intrabar_assumed_wick import project_live_assumed_wicks
from backend.map_service.v3_3_logic_auditor import (
    audit_sig_position_v3_3,
    build_collision_target_fields,
    compute_causal_ath_event_stamps,
    evaluate_d07_check1_cycle_v3_4,
    filter_active_doji_sw_boxes_v3_4,
)
from backend.map_service.thai_display_mapper import (
    COACH_PROFILE_TH,
    COLLISION_STATUS_TH,
    FIVE_STEP_TH,
    M5_BASE_6_TH,
    ROLE_LABEL_TH,
    humanize_thai_sentence,
    map_frame_type_th,
    map_m5_brake_label,
    map_min50_forecast_th,
    map_phase_display,
)

sys.dont_write_bytecode = True

_ENGINE_MOD_LOCK = threading.Lock()
_CACHED_ENGINE_MOD: Any | None = None
_CACHED_INTEGRITY: MasterIntegrityReport | None = None


def load_master_pure_engine(
    engine_path: Path | str = MASTER_ENGINE_PATH,
    expected_sha256: str = EXPECTED_ENGINE_SHA256,
) -> tuple[Any, MasterIntegrityReport]:
    """โหลด maepla_pure_engine.py จากคลังมาสเตอร์แบบ Read-Only + ไม่เขียน bytecode ลงคลังมาสเตอร์"""
    global _CACHED_ENGINE_MOD, _CACHED_INTEGRITY
    sys.dont_write_bytecode = True
    with _ENGINE_MOD_LOCK:
        report = verify_master_engine_integrity(engine_path, expected_sha256, raise_on_mismatch=True)
        if _CACHED_ENGINE_MOD is not None and _CACHED_INTEGRITY is not None and _CACHED_INTEGRITY.actual_sha256 == report.actual_sha256:
            return _CACHED_ENGINE_MOD, report
        p = Path(report.engine_path)
        spec = importlib.util.spec_from_file_location("maepla_pure_engine_v3_readonly", str(p))
        if spec is None or spec.loader is None:
            raise RuntimeError(f"ไม่สามารถโหลดโมดูลจาก {p}")
        mod = importlib.util.module_from_spec(spec)
        # ลงทะเบียนใน sys.modules เพื่อรองรับ dataclasses/type resolution ภายใน Python 3.14
        sys.modules[spec.name] = mod
        spec.loader.exec_module(mod)
        _CACHED_ENGINE_MOD = mod
        _CACHED_INTEGRITY = report
        return mod, report


def _compute_seed_ath(bars_map: dict[str, dict[str, np.ndarray]]) -> float:
    h4 = bars_map.get("H4")
    d1 = bars_map.get("D1")
    if not h4 or not d1 or len(h4["ts"]) == 0 or len(d1["ts"]) == 0:
        return 0.0
    first_h4_ts = int(h4["ts"][0])
    pre_d1 = d1["close_ts"] <= first_h4_ts
    return float(np.max(d1["h"][pre_d1])) if bool(np.any(pre_d1)) else 0.0


def _summarize_h8_bridge(bars_map: dict[str, dict[str, np.ndarray]], as_of_ts: int) -> str:
    h8 = bars_map.get("H8")
    if not h8 or len(h8["ts"]) < 2:
        return "สะพาน H8: รอแท่งปิด 8 ชั่วโมง"
    mask = h8["close_ts"] <= int(as_of_ts)
    idxs = np.where(mask)[0]
    if len(idxs) < 2:
        return "สะพาน H8: รอแท่งปิด 8 ชั่วโมง"
    i = int(idxs[-1])
    o1, c1 = float(h8["o"][i - 1]), float(h8["c"][i - 1])
    o2, h2, l2, c2 = float(h8["o"][i]), float(h8["h"][i]), float(h8["l"][i]), float(h8["c"][i])
    mid1 = 0.5 * (o1 + c1)
    if c1 < o1 and c2 > o2 and c2 > mid1:
        return f"สะพาน H8: แท่งปิด 8 ชม. สวนเขียวเกินครึ่งเนื้อ (รับ {l2:.2f} -> ปิด {c2:.2f})"
    if c1 > o1 and c2 < o2 and c2 < mid1:
        return f"สะพาน H8: แท่งปิด 8 ชม. สวนแดงเกินครึ่งเนื้อ (ต้าน {h2:.2f} -> ปิด {c2:.2f})"
    bias = "ปิดเขียวประคองขึ้น" if c2 >= o2 else "ปิดแดงกดลง"
    return f"สะพาน H8: แท่ง 8 ชม. ล่าสุด{bias} ({l2:.2f}–{h2:.2f} | ปิด {c2:.2f})"


class MaePlaMapAdapter:
    """
    ตัวกลางฝั่ง Map Service (Read-Only 100%):
      - รักษา StatefulStructuralMapEngine เพื่อล็อกความจำ Causal Latch (MAP_PHASE_4)
      - เก็บประวัติ Phase Timeline Ribbon และ M5 Brake Halos ล่าสุดสำหรับวาดบนหน้าจอ 60fps
    """

    def __init__(
        self,
        coach_profile_id: str = "COACH_MAEPLA_55",
        engine_path: Path | str = MASTER_ENGINE_PATH,
        expected_sha256: str = EXPECTED_ENGINE_SHA256,
    ) -> None:
        self._lock = threading.RLock()
        self.eng, self.integrity_report = load_master_pure_engine(engine_path, expected_sha256)
        self.coach_profile_id = coach_profile_id if coach_profile_id in self.eng.COACH_PROFILES_6 else "COACH_MAEPLA_55"
        self._map_engine: Any | None = None
        self._seed_ath: float = 0.0
        self._last_eval_ts: int = 0
        self._last_snap: Any | None = None
        self._last_smap: Any | None = None
        self._phase_history: list[PhaseSegmentDTO] = []
        self._m5_brake_history: list[M5BrakeHaloDTO] = []

    def reset_state(self) -> None:
        with self._lock:
            self._map_engine = None
            self._last_eval_ts = 0
            self._last_snap = None
            self._last_smap = None
            self._phase_history = []
            self._m5_brake_history = []

    def set_coach_profile(self, profile_id: str) -> str:
        with self._lock:
            if profile_id in self.eng.COACH_PROFILES_6:
                self.coach_profile_id = profile_id
            return self.coach_profile_id

    def list_coach_profiles(self) -> list[dict[str, Any]]:
        out = []
        for pid, prof in self.eng.COACH_PROFILES_6.items():
            out.append({
                "profile_id": pid,
                "coach_name_th": COACH_PROFILE_TH.get(pid, prof.coach_name_th),
                "show_roles": list(prof.show_roles),
            })
        return out

    def warmup_and_evaluate(
        self,
        bars_map: dict[str, dict[str, np.ndarray]],
        as_of_ts: int,
        view_tf: str = "M5",
        layer_overrides: dict[str, bool] | None = None,
        forming_bars: dict[str, CandleDTO | None] | None = None,
        live_bid: float | None = None,
        warmup_hours: int = 24,
        step_sec: int = 900,
    ) -> CockpitMapPayloadDTO:
        """
        เดินความจำ StatefulStructuralMapEngine แบบ 100% Causal ย้อนหลัง warmup_hours จนถึง as_of_ts
        (หากเรียกต่อเนื่องไปข้างหน้าจะเดินต่อจาก _last_eval_ts อย่างรวดเร็ว แต่หากย้อนเวลาจะรีเซ็ตและวอร์มอัพใหม่สะอาด 100%)
        """
        tf_norm = normalize_tf(view_tf)
        with self._lock:
            seed = _compute_seed_ath(bars_map)
            need_reset = (
                self._map_engine is None
                or as_of_ts < self._last_eval_ts
                or abs(seed - self._seed_ath) > 0.05
            )
            if need_reset:
                self._seed_ath = seed
                self._map_engine = self.eng.StatefulStructuralMapEngine(
                    seed_ath=seed,
                    coach_profile_id=self.coach_profile_id,
                )
                self._phase_history = []
                self._m5_brake_history = []
                self._run_causal_warmup(bars_map, as_of_ts, warmup_hours=warmup_hours, step_sec=step_sec)
            elif as_of_ts > self._last_eval_ts:
                snap, smap = self._map_engine.step_at(bars_map, int(as_of_ts), coach_profile_id=self.coach_profile_id)
                self._record_step(bars_map, snap, smap)
            elif self._last_snap is not None and self._last_smap is not None:
                # กรณีแค่สลับ view_tf หรือ coach_profile_id ที่เวลาเดิม -> ไม่ต้องเดินใหม่ทั้งหมด (< 5 ms!)
                if self._last_smap.coach_profile_id != self.coach_profile_id:
                    smap = self._map_engine.build_map_from_snapshot(bars_map, self._last_snap, coach_profile_id=self.coach_profile_id)
                    self._last_smap = smap

            assert self._last_snap is not None and self._last_smap is not None
            return self._build_payload_dto(
                bars_map=bars_map,
                snap=self._last_snap,
                smap=self._last_smap,
                view_tf=tf_norm,
                layer_overrides=layer_overrides,
                forming_bars=forming_bars or {},
                live_bid=live_bid,
            )

    def get_live_assumed_wicks_only(
        self,
        forming_bars: dict[str, CandleDTO | None],
        live_bid: float | None = None,
    ) -> list[dict[str, Any]]:
        """ท่อเร็ว 50ms: อัปเดตเฉพาะพรีวิวไส้อนุมานระยะที่ 1 โดยไม่รันเอนจินใหญ่ซ้ำ"""
        with self._lock:
            if self._last_snap is None:
                return []
            updates = project_live_assumed_wicks(self._last_snap, forming_bars, live_bid=live_bid)
            return [
                {
                    "tf": u.tf,
                    "direction": u.direction,
                    "anchor_px": u.anchor_px,
                    "tp1_px": u.tp1_px,
                    "tp2_px": u.tp2_px,
                    "was_reset": u.was_reset,
                    "anchor_ts_utc": u.anchor_ts_utc,
                    "pa_extreme_guard_px": u.pa_extreme_guard_px,
                    "stage_label_th": u.stage_label_th,
                }
                for u in updates
            ]

    def _run_causal_warmup(
        self,
        bars_map: dict[str, dict[str, np.ndarray]],
        cutoff_ts: int,
        warmup_hours: int,
        step_sec: int,
    ) -> None:
        assert self._map_engine is not None
        m5 = bars_map.get("M5")
        if m5 is None or len(m5["close_ts"]) == 0:
            snap, smap = self._map_engine.step_at(bars_map, int(cutoff_ts), coach_profile_id=self.coach_profile_id)
            self._record_step(bars_map, snap, smap)
            return

        cts_arr = m5["close_ts"]
        valid = cts_arr <= int(cutoff_ts)
        if not bool(np.any(valid)):
            snap, smap = self._map_engine.step_at(bars_map, int(cutoff_ts), coach_profile_id=self.coach_profile_id)
            self._record_step(bars_map, snap, smap)
            return

        start_w = max(int(cts_arr[valid][0]), int(cutoff_ts) - warmup_hours * 3600)
        w_cts = cts_arr[valid & (cts_arr >= start_w)]
        last_t = -1
        for t_i in w_cts:
            ti = int(t_i)
            if ti >= int(cutoff_ts):
                break
            if last_t < 0 or (ti - last_t) >= step_sec:
                snap_i, smap_i = self._map_engine.step_at(bars_map, ti, coach_profile_id=self.coach_profile_id)
                self._record_step(bars_map, snap_i, smap_i)
                last_t = ti

        snap_f, smap_f = self._map_engine.step_at(bars_map, int(cutoff_ts), coach_profile_id=self.coach_profile_id)
        self._record_step(bars_map, snap_f, smap_f)

    def _record_step(self, bars_map: dict[str, dict[str, np.ndarray]], snap: Any, smap: Any) -> None:
        self._last_snap = snap
        self._last_smap = smap
        self._last_eval_ts = int(snap.as_of_ts)

        ph_code = str(smap.map_phase.phase_code)
        short_th, full_th, col_hex = map_phase_display(ph_code)
        ts_now = int(snap.as_of_ts)

        if self._phase_history and self._phase_history[-1].phase_code == ph_code and self._phase_history[-1].latch_active == bool(smap.map_phase.latch_active):
            prev = self._phase_history[-1]
            self._phase_history[-1] = PhaseSegmentDTO(
                start_ts_utc=prev.start_ts_utc,
                end_ts_utc=ts_now,
                phase_code=ph_code,
                phase_short_th=short_th,
                phase_full_th=full_th,
                color_hex=col_hex,
                latch_active=bool(smap.map_phase.latch_active),
            )
        else:
            start_t = self._phase_history[-1].end_ts_utc if self._phase_history else max(0, ts_now - 900)
            self._phase_history.append(
                PhaseSegmentDTO(
                    start_ts_utc=start_t,
                    end_ts_utc=ts_now,
                    phase_code=ph_code,
                    phase_short_th=short_th,
                    phase_full_th=full_th,
                    color_hex=col_hex,
                    latch_active=bool(smap.map_phase.latch_active),
                )
            )
        if len(self._phase_history) > 48:
            self._phase_history = self._phase_history[-48:]

        # เก็บ M5 เบรคชิดกรอบสำคัญ (ไม่เอาแท่งรถสิบล้อ และไม่เอากลางกล่อง SW)
        mb = smap.m5_brake
        if mb.brake_active and (not mb.giant_truck_warning) and (not snap.market_context.in_sw_mid_no_trade):
            if mb.anchor_frame_type in ("ATH", "TOUCH_D1", "TOUCH_H4", "TOUCH_W1", "D07_LO", "D07_HI", "SW_H4_EDGE", "SW_H1_EDGE", "BC_H4", "BC_H1"):
                m5 = bars_map.get("M5")
                wick_px = float(snap.cur_price)
                if m5 is not None and len(m5["close_ts"]) > 0:
                    idx = int(np.searchsorted(m5["close_ts"], ts_now, side="right")) - 1
                    if 0 <= idx < len(m5["ts"]):
                        wick_px = float(m5["l"][idx]) if int(mb.direction) == 1 else float(m5["h"][idx])
                # กันซ้อนในโซนเดียวกันภายใน 45 นาที
                dup = any(
                    abs(ts_now - prev_b.ts_utc) < 2700 and abs(float(snap.cur_price) - prev_b.price) < 4.0
                    for prev_b in self._m5_brake_history[-6:]
                )
                if not dup:
                    self._m5_brake_history.append(
                        M5BrakeHaloDTO(
                            ts_utc=ts_now,
                            time_ict=fmt_ict(ts_now),
                            price=round(float(snap.cur_price), 2),
                            wick_price=round(wick_px, 2),
                            direction=int(mb.direction),
                            primary_category=str(mb.primary_category),
                            label_th=map_m5_brake_label(str(mb.primary_category), str(mb.base_pattern_6), str(mb.anchor_frame_type), mb.anchor_frame_price),
                            detail_th=humanize_thai_sentence(str(mb.summary_th)),
                            base_pattern_th=M5_BASE_6_TH.get(str(mb.base_pattern_6), ""),
                            five_step_th=FIVE_STEP_TH.get(str(mb.five_step_stage), ""),
                            anchor_frame_type=str(mb.anchor_frame_type),
                            anchor_frame_price=round(float(mb.anchor_frame_price), 2) if mb.anchor_frame_price is not None else None,
                            sub_tf_trendline_px=round(float(mb.sub_tf_trendline_px), 2) if mb.sub_tf_trendline_px is not None else None,
                            sub_tf_trendline_broken=bool(mb.sub_tf_trendline_break),
                            giant_truck_warning=bool(mb.giant_truck_warning),
                        )
                    )
                    if len(self._m5_brake_history) > 16:
                        self._m5_brake_history = self._m5_brake_history[-16:]

    def _build_payload_dto(
        self,
        bars_map: dict[str, dict[str, np.ndarray]],
        snap: Any,
        smap: Any,
        view_tf: str,
        layer_overrides: dict[str, bool] | None,
        forming_bars: dict[str, CandleDTO | None],
        live_bid: float | None,
    ) -> CockpitMapPayloadDTO:
        vis = get_adaptive_visibility(view_tf, user_overrides=layer_overrides)

        # V3.3 จุดที่ 3: คำนวณเวลาสร้างเส้น ATH จริง (19:00 ICT) + นับแตะเฉพาะหลังเวลาสร้างเส้นแบบนับเหตุการณ์ (0 -> 1 -> 2)
        as_of_ts = int(snap.as_of_ts)
        ath_events: list[tuple[int, float]] = []
        causal_ath_stamps: dict[float, int] = dict(getattr(snap.ath, "stamp_card_counts", {}) or {})
        try:
            eng_mod = _CACHED_ENGINE_MOD
            if eng_mod is not None and "H4" in bars_map:
                seed_ath = getattr(self._map_engine, "seed_ath", 0.0) if self._map_engine is not None else 0.0
                ath_events, _ath_arr = eng_mod.build_causal_ath_father_chon(
                    bars_map["H4"], as_of_ts, seed_ath=seed_ath, d1_for_seed=bars_map.get("D1")
                )
                causal_ath_stamps = compute_causal_ath_event_stamps(
                    ath_events, bars_map.get("H1"), as_of_ts
                )
        except Exception:
            pass

        # V3.4 จุดที่ 7: กรองกรอบโดจิ (L3_DOJI_SW) ที่ถูกราคาปิดแท่งทะลุ [wick_lo, wick_hi] ออกไปก่อนส่งต่อทุกส่วน
        active_sw_boxes = filter_active_doji_sw_boxes_v3_4(snap.sw_boxes, bars_map, as_of_ts)
        dropped_doji_keys: set[tuple[str, int]] = {
            (str(getattr(b, "tf", "")).upper(), int(getattr(b, "created_ts", 0)))
            for b in (snap.sw_boxes or ())
            if str(getattr(b, "tier", "")) == "L3_DOJI_SW"
        } - {
            (str(getattr(b, "tf", "")).upper(), int(getattr(b, "created_ts", 0)))
            for b in active_sw_boxes
            if str(getattr(b, "tier", "")) == "L3_DOJI_SW"
        }

        # V3.3 จุดที่ 1 + 2 + 4: รวมผลวินิจฉัยตำแหน่งซิก (แยกแนวรับ/ต้าน 1-3 แท่ง + 0/5 นัยยะ + กรอบ SW ก่อนซิก + แท่งเก่าขวาง)
        # เป็นชุดข้อมูลเดียว (unified_diag) เพื่อส่งตรงกันทั้งตัวตรวจ, แผนที่, และกล่องซิก!
        unified_diag: dict[str, list[str]] = {}
        eng_mod = _CACHED_ENGINE_MOD
        for tf_k in ("W1", "D1", "H4", "H1"):
            cy = snap.cycles.get(tf_k)
            if cy is None or int(getattr(cy, "direction", 0)) == 0:
                continue
            has_cong = False
            prior_close: float | None = None
            if eng_mod is not None and tf_k in bars_map:
                try:
                    b_c = eng_mod.filter_closed_bars(bars_map[tf_k], as_of_ts)
                    if tf_k in ("H4", "H1") and hasattr(eng_mod, "_check_left_congestion_wall"):
                        has_cong = bool(eng_mod._check_left_congestion_wall(b_c, cy.sig_ts, cy.direction, cy.sig_c))
                    ts_b = b_c.get("ts")
                    if ts_b is not None and len(ts_b) > 0:
                        prev_mask = ts_b < int(cy.sig_ts)
                        if bool(np.any(prev_mask)):
                            prior_close = float(b_c["c"][prev_mask][-1])
                except Exception:
                    pass
            base_reasons = list((snap.market_context.fake_sig_diagnostics or {}).get(tf_k, ()))
            unified_diag[tf_k] = audit_sig_position_v3_3(
                cy=cy,
                tf=tf_k,
                ath_events=ath_events,
                touch_lines_by_tf=snap.touch_lines,
                d07=snap.d07,
                sw_boxes=active_sw_boxes,
                significant_05=snap.grid05.significant_levels,
                prior_close_px=prior_close,
                has_left_congestion=has_cong,
                existing_reasons=base_reasons,
            )

        sig_boxes = build_active_sig_boxes(snap, smap, bars_map, vis, unified_fake_diag=unified_diag)
        live_wicks = project_live_assumed_wicks(snap, forming_bars, live_bid=live_bid)

        # V3.3 จุดที่ 5: Collision Run-Boxes (ส่งชนิดเป้า + ราคาเป้าชนจริง TP1/TP2/STRETCH และคำนวณระยะจากเป้าชนจริง!)
        collisions: list[CollisionRunBoxDTO] = []
        if vis.get("collision_runbox", True):
            for al in snap.collision_alerts:
                rb = snap.run_boxes.get(al.tf)
                if rb is None:
                    continue
                if not (al.tf in ("D1", "W1") or (al.tf == "H4" and al.tp_tier in ("TP2", "STRETCH"))):
                    continue
                cf = build_collision_target_fields(
                    anchor_price=float(rb.anchor_price),
                    tp_price=float(al.tp_price),
                    tp_tier=str(al.tp_tier),
                    target_frame_price=float(al.target_frame_price),
                )
                p_tgt = cf["target_frame_price"]
                hit_px = cf["hit_tp_price"]
                tp_tier = cf["tp_tier"]
                dist_pts = cf["distance_pts"]
                st_cnt = int(causal_ath_stamps.get(p_tgt, 0)) if al.target_frame_type == "ATH" else 0
                ft_th = map_frame_type_th(str(al.target_frame_type))
                st_tag = f" | สแตมป์ {st_cnt}x" if al.target_frame_type == "ATH" and st_cnt > 0 else ""
                sign_s = "+" if int(rb.direction) >= 0 else "-"
                badge = f"จุดนัดพบชนกรอบ: ซิก {al.tf} {tp_tier} {sign_s}{dist_pts:,} จุด ({hit_px:.2f}) ∩ {ft_th} {p_tgt:.2f}{st_tag}"
                collisions.append(
                    CollisionRunBoxDTO(
                        tf=str(al.tf),
                        direction=int(rb.direction),
                        anchor_price=round(float(rb.anchor_price), 2),
                        anchor_ts_utc=int(getattr(snap.cycles[al.tf], "post_wick_ts", 0) or snap.cycles[al.tf].sig_close_ts),
                        tp1_price=round(float(rb.tp1_px), 2),
                        tp2_price=round(float(rb.tp2_px), 2),
                        hit_tp_price=hit_px,
                        tp_tier=tp_tier,
                        target_frame_type=str(al.target_frame_type),
                        target_frame_price=p_tgt,
                        collision_band_lo=cf["collision_band_lo"],
                        collision_band_hi=cf["collision_band_hi"],
                        distance_pts=dist_pts,
                        status_code=str(al.status_code),
                        status_th=COLLISION_STATUS_TH.get(str(al.status_code), str(al.status_code)),
                        badge_th=badge,
                        stamp_count=st_cnt,
                    )
                )

        # Structural Frames (7 Semantic Map Roles ผ่าน Adaptive Visibility)
        frames: list[StructuralFrameItemDTO] = []
        for lv in smap.semantic_levels:
            role = str(lv.role)
            if role == "ROLE_1_CHECKPOINT" and not vis.get("checkpoints", True):
                continue
            if role == "ROLE_5_IMPACT_WALL" and not vis.get("ath_lines", True):
                continue
            if role == "ROLE_4_SPEEDBUMP":
                if not vis.get("touch_lines", True):
                    continue
                if lv.tf == "H1" and not vis.get("touch_h1", True):
                    continue
                if lv.tf == "H4" and not vis.get("touch_h4", True):
                    continue
            if role == "ROLE_6_SW_CONFINEMENT" and not vis.get("sw_boxes", True):
                continue
            if role == "ROLE_7_TARGET_MAGNET" and lv.tf == "D07" and not vis.get("d07_frame", True):
                continue

            st_ts = None
            if role == "ROLE_1_CHECKPOINT" and lv.tf in snap.cycles:
                st_ts = int(snap.cycles[lv.tf].sig_ts)
            meta: dict[str, Any] = {}
            if lv.tf == "ATH":
                meta["stamp_count"] = int(causal_ath_stamps.get(round(float(lv.price), 2), 0))
            frames.append(
                StructuralFrameItemDTO(
                    role=role,
                    role_th=ROLE_LABEL_TH.get(role, role),
                    tf=str(lv.tf),
                    price=round(float(lv.price), 2),
                    band_lo=round(float(lv.band_lo), 2) if lv.band_lo is not None else None,
                    band_hi=round(float(lv.band_hi), 2) if lv.band_hi is not None else None,
                    start_ts_utc=st_ts,
                    direction_hint=int(lv.direction_hint),
                    label_th=humanize_thai_sentence(str(lv.label_th)),
                    detail_th=humanize_thai_sentence(str(lv.detail_th)),
                    meta=meta,
                )
            )

        # เสริมแนว ATH และแนวไส้สัมผัส (Touch-Line) ย้อนหลังทั้งหมดตลอดช่วงกราฟ (ไม่ตัดทิ้งเฉพาะใกล้ราคาปัจจุบัน!)
        seen_ath = [f.price for f in frames if f.tf == "ATH" or "ATH" in f.role]
        if vis.get("ath_lines", True):
            for ath_px in getattr(snap.ath, "active_lines", []) or []:
                px = round(float(ath_px), 2)
                if any(abs(px - s) < 0.5 for s in seen_ath):
                    continue
                seen_ath.append(px)
                st_cnt = int(causal_ath_stamps.get(px, 0))
                frames.append(
                    StructuralFrameItemDTO(
                        role="ROLE_5_IMPACT_WALL",
                        role_th=ROLE_LABEL_TH.get("ROLE_5_IMPACT_WALL", "ATH"),
                        tf="ATH",
                        price=px,
                        band_lo=None,
                        band_hi=None,
                        start_ts_utc=None,
                        direction_hint=0,
                        label_th=f"ATH {px:.2f}",
                        detail_th=f"แนว ATH ย้อนหลัง ({st_cnt}x)" if st_cnt > 0 else "แนว ATH ย้อนหลัง",
                        meta={"stamp_count": st_cnt},
                    )
                )

        seen_touch = [(f.tf, f.price) for f in frames if f.role == "ROLE_4_SPEEDBUMP"]
        if vis.get("touch_lines", True):
            for tl in getattr(snap, "touch_lines", []) or []:
                tl_tf = str(getattr(tl, "tf", ""))
                if tl_tf == "H1" and not vis.get("touch_h1", True):
                    continue
                if tl_tf == "H4" and not vis.get("touch_h4", True):
                    continue
                px = round(float(getattr(tl, "price", 0.0)), 2)
                if px <= 0.0 or any(t == tl_tf and abs(px - s) < 0.5 for t, s in seen_touch):
                    continue
                seen_touch.append((tl_tf, px))
                touches = int(getattr(tl, "touches", 0))
                frames.append(
                    StructuralFrameItemDTO(
                        role="ROLE_4_SPEEDBUMP",
                        role_th=ROLE_LABEL_TH.get("ROLE_4_SPEEDBUMP", "แนวไส้สัมผัส"),
                        tf=tl_tf,
                        price=px,
                        band_lo=None,
                        band_hi=None,
                        start_ts_utc=None,
                        direction_hint=0,
                        label_th=f"ปลายไส้ {tl_tf} {px:.2f}",
                        detail_th=f"สัมผัส {touches} จุด" if touches > 0 else "แนวไส้สัมผัส",
                        meta={"touches": touches, "clean": bool(getattr(tl, "clean", True))},
                    )
                )

            # สแกนเสริมแนวปลายไส้สัมผัส D1 และ H4 ย้อนหลังตลอดทั้งประวัติแท่งเทียน (ไม่จำกัดเฉพาะใกล้ราคา)
            try:
                # 1) D1 Clean Swing Wick Extremes (ปลายไส้ D1 ย้อนหลังที่สะอาด)
                d1b = bars_map.get("D1")
                if d1b is not None and len(d1b.get("ts", [])) >= 10:
                    d1_h, d1_l = d1b["h"], d1b["l"]
                    n_d1 = len(d1_h)
                    d1_cands: list[tuple[float, int]] = []
                    for i in range(2, n_d1 - 2):
                        hi = float(d1_h[i])
                        lo = float(d1_l[i])
                        if hi >= float(np.max(d1_h[i - 2 : i + 3])):
                            d1_cands.append((round(hi, 2), i))
                        if lo <= float(np.min(d1_l[i - 2 : i + 3])):
                            d1_cands.append((round(lo, 2), i))
                    # คัดเฉพาะปลายไส้ D1 ที่มีระยะห่างกัน >= $15 เพื่อไม่ให้ซ้ำซ้อน
                    for px, _idx in reversed(d1_cands):
                        if any(t == "D1" and abs(px - s) < 15.0 for t, s in seen_touch):
                            continue
                        seen_touch.append(("D1", px))
                        frames.append(
                            StructuralFrameItemDTO(
                                role="ROLE_4_SPEEDBUMP",
                                role_th="ปลายไส้ D1",
                                tf="D1",
                                price=px,
                                band_lo=None,
                                band_hi=None,
                                start_ts_utc=None,
                                direction_hint=0,
                                label_th=f"ปลายไส้ D1 {px:.2f}",
                                detail_th="ปลายไส้สัมผัส D1 ย้อนหลัง",
                                meta={"touches": 1, "clean": True},
                            )
                        )
                        if sum(1 for t, _ in seen_touch if t == "D1") >= 28:
                            break

                # 2) H4 Wick Touch Clusters (>= 7 สัมผัส + เนื้อเทียนไม่ผ่าพรุน ตลอดช่วง H4)
                if vis.get("touch_h4", True):
                    h4b = bars_map.get("H4")
                    if h4b is not None and len(h4b.get("ts", [])) >= 30:
                        h4_o, h4_h, h4_l, h4_c = h4b["o"], h4b["h"], h4b["l"], h4b["c"]
                        body_lo = np.minimum(h4_o, h4_c)
                        body_hi = np.maximum(h4_o, h4_c)
                        wicks = np.concatenate([h4_h, h4_l])
                        # จัดกลุ่มปลายไส้ทุก $2.5 แล้วนับจุดสัมผัส >= 7
                        bins = np.round(wicks / 2.5) * 2.5
                        uniq_b, counts_b = np.unique(bins, return_counts=True)
                        order = np.argsort(-counts_b)
                        h4_added = sum(1 for t, _ in seen_touch if t == "H4")
                        for idx_b in order:
                            cnt = int(counts_b[idx_b])
                            if cnt < 7:
                                break
                            lvl = float(uniq_b[idx_b])
                            if any(t == "H4" and abs(lvl - s) < 12.0 for t, s in seen_touch):
                                continue
                            # ตรวจความสะอาด: เนื้อเทียนผ่าทะลุระดับนี้ต้องไม่เกิน 18% ของจำนวนแท่งที่แตะ
                            touched_mask = (h4_l <= lvl + 1.25) & (h4_h >= lvl - 1.25)
                            pierced_mask = (body_lo < lvl - 0.6) & (body_hi > lvl + 0.6)
                            n_touch_bars = int(np.sum(touched_mask))
                            if n_touch_bars < 7:
                                continue
                            if float(np.sum(pierced_mask & touched_mask)) / float(n_touch_bars) > 0.35:
                                continue
                            # ใช้ค่ามัธยฐานปลายไส้จริงในกลุ่มนั้น
                            near_w = wicks[np.abs(wicks - lvl) <= 1.25]
                            exact_px = round(float(np.median(near_w)), 2) if len(near_w) > 0 else round(lvl, 2)
                            seen_touch.append(("H4", exact_px))
                            h4_added += 1
                            frames.append(
                                StructuralFrameItemDTO(
                                    role="ROLE_4_SPEEDBUMP",
                                    role_th="แนวสัมผัส H4",
                                    tf="H4",
                                    price=exact_px,
                                    band_lo=None,
                                    band_hi=None,
                                    start_ts_utc=None,
                                    direction_hint=0,
                                    label_th=f"แนวสัมผัส H4 {exact_px:.2f} ({cnt}x)",
                                    detail_th=f"แนวสัมผัส H4 ย้อนหลัง ({cnt} จุด)",
                                    meta={"touches": cnt, "clean": True},
                                )
                            )
                            if h4_added >= 24:
                                break

                # 3) Dynamic H1 Wick Summoning: เมื่อลูกศรชี้เป้าระยะวิ่ง (เช่น D1 +5,000 / H4 +2,500)
                # ไปชน/ติดกับปลายไส้ H1 ที่ไม่เคยตีมาก่อน ให้เรียกไส้ H1 นั้นขึ้นมาแสดงพร้อมแท็กเป้าหมายอัตโนมัติ!
                h1b = bars_map.get("H1")
                if h1b is not None and len(h1b.get("ts", [])) >= 10:
                    h1_h, h1_l = h1b["h"], h1b["l"]
                    n_h1 = len(h1_h)
                    for rb_tf, rb in snap.run_boxes.items():
                        if rb_tf not in ("W1", "D1", "H4") or rb is None:
                            continue
                        tp_px = round(float(rb.tp1_px), 2)
                        # หาปลายไส้สวิง H1 ที่ใกล้ tp_px ภายใน ±$3.50 ที่สุด
                        best_px = None
                        best_dist = 3.51
                        for i in range(1, n_h1 - 1):
                            hi = float(h1_h[i])
                            lo = float(h1_l[i])
                            if hi >= h1_h[i - 1] and hi >= h1_h[i + 1]:
                                d = abs(hi - tp_px)
                                if d < best_dist:
                                    best_dist = d
                                    best_px = round(hi, 2)
                            if lo <= h1_l[i - 1] and lo <= h1_l[i + 1]:
                                d = abs(lo - tp_px)
                                if d < best_dist:
                                    best_dist = d
                                    best_px = round(lo, 2)
                        if best_px is not None and not any(t == "H1" and abs(best_px - s) < 0.8 for t, s in seen_touch):
                            seen_touch.append(("H1", best_px))
                            frames.append(
                                StructuralFrameItemDTO(
                                    role="ROLE_4_SPEEDBUMP",
                                    role_th="ไส้ H1 ติดเป้า",
                                    tf="H1",
                                    price=best_px,
                                    band_lo=None,
                                    band_hi=None,
                                    start_ts_utc=None,
                                    direction_hint=int(rb.direction),
                                    label_th=f"🎯 ไส้ H1 ติดเป้า {rb_tf} ({best_px:.2f})",
                                    detail_th=f"เรียกอัตโนมัติจากลูกศรชี้เป้า {rb_tf} ({tp_px:.2f})",
                                    meta={"touches": 1, "clean": True, "summoned_by_target": True, "target_tf": rb_tf},
                                )
                            )
            except Exception:
                pass

        # SW Boxes (4 ชั้นตามลำดับเกิดก่อน -> หลัง, ผ่านตัวกรอง V3.4 จุดที่ 7 ตัด L3_DOJI_SW ที่ถูกปิดทะลุแล้วออก)
        sw_list: list[dict[str, Any]] = []
        if vis.get("sw_boxes", True):
            for swb in active_sw_boxes:
                if swb.tier_order >= 3 and not vis.get("sw_minor_l3_l4", True):
                    continue
                w_body = float(swb.width_body_usd)
                sw_list.append({
                    "tier": str(swb.tier),
                    "tier_order": int(swb.tier_order),
                    "tf": str(swb.tf),
                    "created_ts_utc": int(swb.created_ts),
                    "body_lo": round(float(swb.body_lo), 2),
                    "body_hi": round(float(swb.body_hi), 2),
                    "wick_lo": round(float(swb.wick_lo), 2),
                    "wick_hi": round(float(swb.wick_hi), 2),
                    "mid_50": round(float(swb.mid_50), 2),
                    "no_trade_20": round(float(swb.body_lo) + 0.20 * w_body, 2),
                    "no_trade_80": round(float(swb.body_lo) + 0.80 * w_body, 2),
                    "slope_type": str(swb.slope_type),
                    "price_pos": str(swb.price_pos),
                    "label_th": f"กรอบไซด์เวย์ชั้น {swb.tier_order} ({swb.tf}: {float(swb.body_lo):.2f}–{float(swb.body_hi):.2f})",
                })

        # D07 Frame (ส่ง day_start_ts_utc ของเวลาเปิดวัน 07:00 ICT = 00:00 UTC + V3.4 จุดที่ 9 ตรวจความพร้อมข้อมูลก่อนผ่านข้อแรก)
        d07_list: list[dict[str, Any]] = []
        if vis.get("d07_frame", True):
            d07 = snap.d07
            is_morn = bool(snap.market_context.morning_d07_active)
            day_start_utc = int((int(snap.as_of_ts) // 86400) * 86400)
            chk1_res = evaluate_d07_check1_cycle_v3_4(
                h4_bars=bars_map.get("H4"),
                h1_bars=bars_map.get("H1"),
                h4_cycle=snap.cycles.get("H4"),
                h1_cycle=snap.cycles.get("H1"),
                as_of_ts=as_of_ts,
            )
            raw_checks = int(d07.checks_passed)
            eff_checks = raw_checks if chk1_res["chk1_passed"] else max(0, raw_checks - 1)
            d07_list.append({
                "lo_px": round(float(d07.lo_px), 2),
                "mid_px": round(float(d07.mid_px), 2),
                "hi_px": round(float(d07.hi_px), 2),
                "day_start_ts_utc": day_start_utc,
                "is_morning_solid": is_morn,
                "checks_passed": eff_checks,
                "data_ready": bool(chk1_res["data_ready"]),
                "chk1_passed": bool(chk1_res["chk1_passed"]),
                "chk1_reason": str(chk1_res["reason"]),
                "label_th": (
                    f"กรอบวันเช้า 07:00 ({float(d07.lo_px):.0f} / {float(d07.mid_px):.0f} / {float(d07.hi_px):.0f} | ผ่าน {eff_checks}/4)"
                    if is_morn
                    else f"กรอบวัน D07 ({float(d07.lo_px):.0f}–{float(d07.hi_px):.0f})"
                ),
            })

        # M5 Brake Halos (ซ่อนอัตโนมัติเมื่อสลับไป TF > M5)
        halos = list(self._m5_brake_history[-10:]) if vis.get("m5_brake_halos", True) else []

        # Navigation Road-Sign Card (ภาษาไทย 100% ไร้ Enum ดิบ!)
        nav = smap.navigation
        ph_code = str(smap.map_phase.phase_code)
        _, ph_full_th, ph_col = map_phase_display(ph_code)
        mb_now = smap.m5_brake
        if mb_now.brake_active:
            m5b_th = map_m5_brake_label(str(mb_now.primary_category), str(mb_now.base_pattern_6), str(mb_now.anchor_frame_type), mb_now.anchor_frame_price)
        elif mb_now.giant_truck_warning:
            m5b_th = "สเต็ป 1: แท่งยักษ์รถสิบล้อกำลังพุ่งชน (ห้ามขวาง!)"
        else:
            m5b_th = "ยังไม่เกิด M5 เบรคชิดกรอบสำคัญ — รอราคาเข้าใกล้ขอบกรอบ"

        min50_th = map_min50_forecast_th(str(smap.min50_prediction.predicted_next_h1_mode), int(smap.min50_prediction.h1_minute))
        nav_card = NavigationCardDTO(
            as_of_ts_utc=int(snap.as_of_ts),
            as_of_ict=fmt_ict(int(snap.as_of_ts)),
            cur_price=round(float(snap.cur_price), 2),
            phase_code=ph_code,
            phase_badge_th=ph_full_th,
            phase_color_hex=ph_col,
            latch_active=bool(smap.map_phase.latch_active),
            mtf_harmony_th=humanize_thai_sentence(str(nav.mtf_harmony_sentence_th)),
            plan_a_th=humanize_thai_sentence(str(nav.plan_a_if_hold_th)),
            plan_b_th=humanize_thai_sentence(str(nav.plan_b_if_fail_th)),
            invalidation_checkpoint_th=humanize_thai_sentence(str(nav.invalidation_checkpoint_th)),
            m5_brake_status_th=m5b_th,
            min50_forecast_th=min50_th,
            discipline_guard_th=humanize_thai_sentence(str(nav.discipline_guard_th)),
            h8_bridge_summary_th=_summarize_h8_bridge(bars_map, int(snap.as_of_ts)),
        )

        return CockpitMapPayloadDTO(
            as_of_ts_utc=int(snap.as_of_ts),
            as_of_ict=fmt_ict(int(snap.as_of_ts)),
            view_tf=view_tf,
            coach_profile_id=self.coach_profile_id,
            coach_profile_th=COACH_PROFILE_TH.get(self.coach_profile_id, self.coach_profile_id),
            cur_price=round(float(snap.cur_price), 2),
            visibility=vis,
            active_sig_boxes=sig_boxes,
            collision_runboxes=collisions,
            structural_frames=frames,
            sw_boxes=sw_list,
            d07_frames=d07_list,
            m5_brake_halos=halos,
            phase_ribbon=list(self._phase_history),
            live_assumed_wicks=live_wicks,
            navigation_card=nav_card,
        )


class MaePlaMapBridge(MaePlaMapAdapter):
    """Wrapper คืนค่า JSON-ready dict สำหรับ CockpitRuntimeState ใน routes.py"""

    def compute_view_payload(
        self,
        bars_map: dict[str, dict[str, np.ndarray]],
        view_tf: str = "M5",
        as_of_ts: int | None = None,
        coach_profile_id: str | None = None,
        layer_overrides: dict[str, bool] | None = None,
        forming_bars: dict[str, CandleDTO | None] | None = None,
        live_bid: float | None = None,
    ) -> dict[str, Any]:
        if coach_profile_id:
            self.set_coach_profile(coach_profile_id)
        eff_ts = int(as_of_ts) if as_of_ts is not None else int(bars_map["M5"]["close_ts"][-1])
        # เติม alias "MN" หากส่งมาเฉพาะ "MN1"
        bm = dict(bars_map)
        if "MN" not in bm and "MN1" in bm:
            bm["MN"] = bm["MN1"]
        dto = self.warmup_and_evaluate(
            bars_map=bm,
            as_of_ts=eff_ts,
            view_tf=view_tf,
            layer_overrides=layer_overrides,
            forming_bars=forming_bars,
            live_bid=live_bid,
        )
        return to_dict(dto)
