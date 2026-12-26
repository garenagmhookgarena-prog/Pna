r"""
Data Transfer Objects (DTOs) กลางสำหรับระบบ MaePla V3 Trading Cockpit
ออกแบบให้ serialize ผ่าน orjson ได้รวดเร็ว (< 1 ms) และเป็นสัญญาตรงระหว่าง Backend กับ Frontend TypeScript
"""
from __future__ import annotations

import sys
from dataclasses import asdict, dataclass, field
from typing import Any

sys.dont_write_bytecode = True


@dataclass(frozen=True)
class CandleDTO:
    time: int           # Unix Epoch UTC+0 (ห้ามบวก +7!)
    open: float
    high: float
    low: float
    close: float
    volume: int = 0


@dataclass(frozen=True)
class SymbolSpecsDTO:
    symbol: str
    digits: int
    point: float
    tick_size: float
    tick_value: float
    contract_size: float
    volume_min: float
    volume_max: float
    volume_step: float
    stops_level_pts: int
    stops_level_usd: float
    bid: float
    ask: float
    spread_usd: float
    spread_maepla_pts: int
    is_live_mt5: bool


@dataclass(frozen=True)
class ConnectionHealthDTO:
    connected: bool
    mode: str                   # "LIVE" | "SIM"
    source: str                 # "MT5_LIVE" | "OFFLINE_CACHE" | "SIM_REPLAY"
    symbol: str
    reconnect_attempts: int
    last_error_th: str
    last_tick_ts_utc: int
    last_sync_latency_ms: float
    master_sha_verified: bool
    master_junk_count: int
    healthy: bool


@dataclass(frozen=True)
class ActiveSigBoxDTO:
    id: str                     # เช่น "SIG_H4_1766592000"
    tf: str                     # "D1" | "H4" | "H1" | "H8" | "W1"
    direction: int              # +1 ขาขึ้น | -1 ขาลง
    pa_type: str
    pa_label_th: str
    start_ts_utc: int           # เวลาเริ่มแท่งชุด PA (UTC+0)
    sig_close_ts_utc: int
    box_top_price: float
    box_bottom_price: float
    header_badge_th: str
    checkpoint_price: float
    is_confirmed_checkpoint: bool
    assumed_anchor_price: float | None
    assumed_reset_count: int
    tp1_price: float | None
    tp2_price: float | None
    remaining_to_tp1_pts: int | None
    body_collect_top: float
    body_collect_bottom: float
    zok_sai_koo_shallow: list[float] | None
    zok_sai_koo_deep: list[float] | None
    yesterday_h4_50_px: float | None
    grid05_primary: list[float]
    grid05_secondary: list[float]
    is_fake_sig: bool = False
    fake_reasons_th: list[str] = field(default_factory=list)
    stack_box2_tp1_price: float | None = None
    stack_box2_tp2_price: float | None = None
    post_sig_order_ambiguous: bool = False
    causal_post_run_pts: int | None = None


@dataclass(frozen=True)
class LiveAssumedWickUpdateDTO:
    tf: str
    direction: int
    anchor_px: float
    tp1_px: float
    tp2_px: float
    was_reset: bool
    anchor_ts_utc: int
    pa_extreme_guard_px: float
    stage_label_th: str


@dataclass(frozen=True)
class CollisionRunBoxDTO:
    tf: str
    direction: int
    anchor_price: float
    anchor_ts_utc: int
    tp1_price: float
    tp2_price: float
    target_frame_type: str
    target_frame_price: float
    collision_band_lo: float
    collision_band_hi: float
    distance_pts: int
    status_code: str
    status_th: str
    badge_th: str
    stamp_count: int
    hit_tp_price: float = 0.0
    tp_tier: str = "TP1"


@dataclass(frozen=True)
class M5BrakeHaloDTO:
    ts_utc: int
    time_ict: str
    price: float
    wick_price: float
    direction: int
    primary_category: str
    label_th: str
    detail_th: str
    base_pattern_th: str
    five_step_th: str
    anchor_frame_type: str
    anchor_frame_price: float | None
    sub_tf_trendline_px: float | None
    sub_tf_trendline_broken: bool
    giant_truck_warning: bool


@dataclass(frozen=True)
class StructuralFrameItemDTO:
    role: str
    role_th: str
    tf: str
    price: float
    band_lo: float | None
    band_hi: float | None
    start_ts_utc: int | None
    direction_hint: int
    label_th: str
    detail_th: str
    meta: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PhaseSegmentDTO:
    start_ts_utc: int
    end_ts_utc: int
    phase_code: str
    phase_short_th: str
    phase_full_th: str
    color_hex: str
    latch_active: bool


@dataclass(frozen=True)
class NavigationCardDTO:
    as_of_ts_utc: int
    as_of_ict: str
    cur_price: float
    phase_code: str
    phase_badge_th: str
    phase_color_hex: str
    latch_active: bool
    mtf_harmony_th: str
    plan_a_th: str
    plan_b_th: str
    invalidation_checkpoint_th: str
    m5_brake_status_th: str
    min50_forecast_th: str
    discipline_guard_th: str
    h8_bridge_summary_th: str


@dataclass(frozen=True)
class CockpitMapPayloadDTO:
    as_of_ts_utc: int
    as_of_ict: str
    view_tf: str
    coach_profile_id: str
    coach_profile_th: str
    cur_price: float
    visibility: dict[str, bool]
    active_sig_boxes: list[ActiveSigBoxDTO]
    collision_runboxes: list[CollisionRunBoxDTO]
    structural_frames: list[StructuralFrameItemDTO]
    sw_boxes: list[dict[str, Any]]
    d07_frames: list[dict[str, Any]]
    m5_brake_halos: list[M5BrakeHaloDTO]
    phase_ribbon: list[PhaseSegmentDTO]
    live_assumed_wicks: list[LiveAssumedWickUpdateDTO]
    navigation_card: NavigationCardDTO


def to_dict(obj: Any) -> Any:
    if hasattr(obj, "__dataclass_fields__"):
        return asdict(obj)
    return obj
