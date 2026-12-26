export type TimeframeCode =
  | 'M1'
  | 'M5'
  | 'M15'
  | 'M30'
  | 'H1'
  | 'H4'
  | 'H8'
  | 'D1'
  | 'W1'
  | 'MN1';

export type TradingMode = 'LIVE' | 'SIM';

export type OrderSideType = 'BUY' | 'SELL' | 'BUY_LIMIT' | 'SELL_LIMIT';

export interface TimeframeMeta {
  code: TimeframeCode;
  ui_label: string;
  hotkey: string;
  tf_sec: number;
  rank: number;
  is_date_only_axis: boolean;
  role_th: string;
}

export const ALL_TIMEFRAME_METAS: readonly TimeframeMeta[] = [
  { code: 'M1', ui_label: 'M1', hotkey: '1', tf_sec: 60, rank: 0, is_date_only_axis: false, role_th: 'ซูมเบรกจุลภาคชิดกรอบ & เส้นประคองย่อ M1' },
  { code: 'M5', ui_label: 'M5', hotkey: '2', tf_sec: 300, rank: 1, is_date_only_axis: false, role_th: 'หน้าจอหลักเริ่มต้น — ฉายโครงสร้างใหญ่ครบ + M5 เบรค + นาทีที่ 50' },
  { code: 'M15', ui_label: 'M15', hotkey: '3', tf_sec: 900, rank: 2, is_date_only_axis: false, role_th: 'บีบจุดเช็คย่อยสายที่ 3 & จังหวะ 15-30-45' },
  { code: 'M30', ui_label: 'M30', hotkey: '4', tf_sec: 1800, rank: 3, is_date_only_axis: false, role_th: 'จุดเช็คย่อย M30 & กรอบไซด์เวย์ชั้น L4' },
  { code: 'H1', ui_label: 'H1', hotkey: '5', tf_sec: 3600, rank: 4, is_date_only_axis: false, role_th: 'TF ต่ำสุดที่นับเป็น SIG จริง (เป้ารอบ 1,000 จุด)' },
  { code: 'H4', ui_label: 'H4', hotkey: '6', tf_sec: 14400, rank: 5, is_date_only_axis: false, role_th: '6 แท่ง/วัน (07,11,15,19,23,03 ICT) — แกนรอบ 1,500/3,000 จุด' },
  { code: 'H8', ui_label: 'H8', hotkey: '7', tf_sec: 28800, rank: 6, is_date_only_axis: false, role_th: '3 แท่ง/วัน (07,15,23 ICT) — สะพานเชื่อมโครงสร้าง H4-D1' },
  { code: 'D1', ui_label: 'D1', hotkey: '8', tf_sec: 86400, rank: 7, is_date_only_axis: true, role_th: 'เปลี่ยนแท่ง 07:00 ICT — รอบหลัก TP1 5,000 / TP2 10,000 จุด' },
  { code: 'W1', ui_label: 'W1', hotkey: '9', tf_sec: 604800, rank: 8, is_date_only_axis: true, role_th: 'เทรนด์ใหญ่ ปลายไส้ 1 ไส้เกินพอ (TP1 15,000 / TP2 30,000)' },
  { code: 'MN1', ui_label: 'MN', hotkey: '0', tf_sec: 2592000, rank: 9, is_date_only_axis: true, role_th: 'ศักดิ์สูงสุด เทรนด์ชนะกรอบ (เป้ารอบ 85,000 จุด)' },
] as const;

export interface CandleBar {
  time: number; // Unix Epoch UTC+0 (ห้ามบวก +7!)
  open: number;
  high: number;
  low: number;
  close: number;
  volume?: number;
}

export interface SymbolSpecs {
  symbol: string;
  digits: number;
  point: number;
  tick_size: number;
  tick_value: number;
  trade_tick_size?: number;
  trade_tick_value?: number;
  contract_size: number;
  volume_min: number;
  volume_max: number;
  volume_step: number;
  stops_level_pts: number;
  stops_level_usd: number;
  bid: number;
  ask: number;
  spread_usd: number;
  spread_maepla_pts: number;
  is_live_mt5: boolean;
}

export interface ConnectionHealth {
  connected: boolean;
  mode: TradingMode;
  source: string; // 'MT5_LIVE' | 'OFFLINE_CACHE' | 'SIM_REPLAY'
  symbol: string;
  reconnect_attempts: number;
  last_error_th: string;
  last_tick_ts_utc: number;
  last_sync_latency_ms: number;
  master_sha_verified: boolean;
  master_junk_count: number;
  healthy: boolean;
}

export interface ActiveSigBoxDTO {
  id: string;
  tf: 'D1' | 'H4' | 'H1' | 'H8' | 'W1' | string;
  direction: number; // +1 | -1
  pa_type: string;
  pa_label_th: string;
  start_ts_utc: number;
  sig_close_ts_utc: number;
  box_top_price: number;
  box_bottom_price: number;
  header_badge_th: string;
  checkpoint_price: number;
  is_confirmed_checkpoint: boolean;
  assumed_anchor_price: number | null;
  assumed_reset_count: number;
  tp1_price: number | null;
  tp2_price: number | null;
  remaining_to_tp1_pts: number | null;
  body_collect_top: number;
  body_collect_bottom: number;
  zok_sai_koo_shallow: number[] | null;
  zok_sai_koo_deep: number[] | null;
  yesterday_h4_50_px: number | null;
  grid05_primary: number[];
  grid05_secondary: number[];
  is_fake_sig?: boolean;
  fake_reasons_th?: string[];
}

export interface LiveAssumedWickUpdateDTO {
  tf: string;
  direction: number;
  anchor_px: number;
  tp1_px: number;
  tp2_px: number;
  was_reset: boolean;
  anchor_ts_utc: number;
  pa_extreme_guard_px: number;
  stage_label_th: string;
}

export interface CollisionRunBoxDTO {
  tf: string;
  direction: number;
  anchor_price: number;
  anchor_ts_utc: number;
  tp1_price: number;
  tp2_price: number;
  hit_tp_price?: number;
  tp_tier?: string;
  target_frame_type: string;
  target_frame_price: number;
  collision_band_lo: number;
  collision_band_hi: number;
  distance_pts: number;
  status_code: string;
  status_th: string;
  badge_th: string;
  stamp_count: number;
}

export interface M5BrakeHaloDTO {
  ts_utc: number;
  time_ict: string;
  price: number;
  wick_price: number;
  direction: number;
  primary_category: string;
  label_th: string;
  detail_th: string;
  base_pattern_th: string;
  five_step_th: string;
  anchor_frame_type: string;
  anchor_frame_price: number | null;
  sub_tf_trendline_px: number | null;
  sub_tf_trendline_broken: boolean;
  giant_truck_warning: boolean;
}

export interface StructuralFrameItemDTO {
  role: string;
  role_th: string;
  tf: string;
  price: number;
  band_lo: number | null;
  band_hi: number | null;
  start_ts_utc: number | null;
  direction_hint: number;
  label_th: string;
  detail_th: string;
  meta?: Record<string, unknown>;
}

export interface SwBoxItemDTO {
  id?: string;
  level?: string;
  tier?: string;
  tier_order?: number;
  tf?: string;
  start_ts_utc?: number;
  created_ts_utc?: number;
  end_ts_utc?: number;
  body_lo: number;
  body_hi: number;
  wick_lo?: number;
  wick_hi?: number;
  mid_50?: number;
  no_trade_lo?: number;
  no_trade_hi?: number;
  no_trade_20?: number;
  no_trade_80?: number;
  label_th?: string;
  is_active?: boolean;
}

export interface D07FrameDTO {
  day_start_ts_utc?: number;
  mid?: number;
  hi?: number;
  lo?: number;
  mid_px?: number;
  hi_px?: number;
  lo_px?: number;
  is_morning_session?: boolean;
  is_morning_solid?: boolean;
  checks_passed?: number;
  label_th?: string;
}

export interface PhaseSegmentDTO {
  start_ts_utc: number;
  end_ts_utc: number;
  phase_code: string;
  phase_short_th: string;
  phase_full_th: string;
  color_hex: string;
  latch_active: boolean;
}

export interface NavigationCardDTO {
  as_of_ts_utc: number;
  as_of_ict: string;
  cur_price: number;
  phase_code: string;
  phase_badge_th: string;
  phase_color_hex: string;
  latch_active: boolean;
  mtf_harmony_th: string;
  plan_a_th: string;
  plan_b_th: string;
  invalidation_checkpoint_th: string;
  m5_brake_status_th: string;
  min50_forecast_th: string;
  discipline_guard_th: string;
  h8_bridge_summary_th: string;
}

export interface CockpitMapPayloadDTO {
  as_of_ts_utc: number;
  as_of_ict: string;
  view_tf: TimeframeCode;
  coach_profile_id: string;
  coach_profile_th: string;
  cur_price: number;
  visibility: Record<string, boolean>;
  active_sig_boxes: ActiveSigBoxDTO[];
  collision_runboxes: CollisionRunBoxDTO[];
  structural_frames: StructuralFrameItemDTO[];
  sw_boxes: SwBoxItemDTO[];
  d07_frames: D07FrameDTO[];
  m5_brake_halos: M5BrakeHaloDTO[];
  phase_ribbon: PhaseSegmentDTO[];
  live_assumed_wicks: LiveAssumedWickUpdateDTO[];
  navigation_card: NavigationCardDTO;
}

export interface TicketAtrGuardState {
  atr_tf: TimeframeCode;
  auto_be_enabled: boolean;
  trail_enabled: boolean;
  be_triggered: boolean;
  last_atr_usd: number;
  state_label_th: string;
}

export interface OpenPositionDTO {
  ticket: number;
  symbol: string;
  direction: 'BUY' | 'SELL' | string;
  order_type?: string;
  lot: number;
  open_price: number;
  current_price?: number;
  sl: number;
  tp: number;
  profit_usd: number;
  profit_pts_maepla?: number;
  comment?: string;
  open_ts_utc?: number;
  atr_guard?: TicketAtrGuardState;
}

export interface AccountSummaryDTO {
  balance: number;
  equity: number;
  free_margin: number;
  daily_sl_count?: number;
  max_daily_sl?: number;
}

export interface PluginPlotMeta {
  plot_id: string;
  label_th: string;
  style: string;
  color: string;
  width: number;
  visible: boolean;
}

export interface IndicatorOutputDTO {
  plugin_id: string;
  display_name_th: string;
  enabled: boolean;
  slot: 'overlay' | 'subpane';
  params?: Record<string, unknown>;
  plots: PluginPlotMeta[];
  series: Record<string, Array<{ time: number; value: number }>>;
}

export interface PluginManifestParam {
  key: string;
  label_th: string;
  type: 'int' | 'float' | 'bool' | 'select' | string;
  default: unknown;
  min?: number;
  max?: number;
  step?: number;
  options?: string[];
}

export interface PluginRegistryItem {
  plugin_id: string;
  is_user_plugin: boolean;
  manifest: {
    plugin_id: string;
    display_name_th: string;
    version: string;
    default_slot: 'overlay' | 'subpane';
    allow_slot_switch?: boolean;
    params: PluginManifestParam[];
    plots: Array<{
      plot_id: string;
      label_th: string;
      style: string;
      default_color: string;
      default_width: number;
      default_visible: boolean;
    }>;
  };
  config: {
    plugin_id: string;
    enabled: boolean;
    slot: 'overlay' | 'subpane';
    params: Record<string, unknown>;
    plots: Record<string, { color: string; width: number; visible: boolean }>;
  };
}

export interface StagedOrderPlan {
  enabled: boolean;
  orderSide: OrderSideType;
  useMarketEntry: boolean;
  entryPrice: number;
  slPrice: number;
  tpPrice: number;
  riskPct: number | null;
  customRiskUsd: number | null;
  armed: boolean;
}

export interface LotSizingPreview {
  ok: boolean;
  error_th: string;
  lot: number;
  raw_lot: number;
  risk_target_usd: number;
  actual_risk_usd: number;
  actual_risk_pct: number;
  sl_dist_usd: number;
  sl_pts_maepla: number;
  tp_dist_usd: number;
  tp_pts_maepla: number;
  tp_profit_usd: number;
  rr_ratio: number;
  min_lot_exceeds_risk: boolean;
  warning_th: string;
}

export interface SimReplayState {
  active: boolean;
  playing: boolean;
  speed: number;
  stepTf: 'M1' | 'M5' | TimeframeCode;
  simAsOfTsUtc: number;
  simAsOfIct: string;
  minTsUtc?: number;
  maxTsUtc?: number;
}

export interface LayerColors {
  sigBuy: string;
  sigSell: string;
  wickTpBuy: string;
  wickTpSell: string;
  checkpoint: string;
  ath: string;
  d07: string;
  touchMajor: string;
  touchMinor: string;
  grid05: string;
  swBox: string;
  swNoTrade: string;
  m5Brake: string;
  ruler: string;
}

export const DEFAULT_LAYER_COLORS: LayerColors = {
  sigBuy: '#10b981',     // เขียวมรกต (กล่องซิกฝั่ง BUY)
  sigSell: '#f43f5e',    // แดงกุหลาบ (กล่องซิกฝั่ง SELL)
  wickTpBuy: '#22c55e',  // เขียวสด (ไส้อนุมาน/เส้นวัด TP ฝั่ง BUY)
  wickTpSell: '#f97316', // ส้มแดง (ไส้อนุมาน/เส้นวัด TP ฝั่ง SELL)
  checkpoint: '#ff3b5c', // จุดเช็คไร้ Overlap
  ath: '#facc15',        // เส้น ATH พ่อชล
  d07: '#fb923c',        // กรอบวัน D07 (07:00 ±$5)
  touchMajor: '#f472b6', // ปลายไส้ D1/W1
  touchMinor: '#cbd5e1', // แนวสัมผัส H4/H1
  grid05: '#f8fafc',     // เส้น 0/5 หลักในกล่องซิก
  swBox: '#d6d3d1',      // ขอบกรอบ SW
  swNoTrade: '#ef4444',  // เขตกลาง SW ห้ามเทรด 20-80%
  m5Brake: '#38bdf8',    // วงกลม M5 เบรค
  ruler: '#38bdf8',      // ไม้บรรทัดวัดราคา
};

export interface PriceRulerMeasurement {
  p1Price: number;
  p1TsUtc: number;
  p1BarIdx: number;
  p2Price: number;
  p2TsUtc: number;
  p2BarIdx: number;
  isDrawing: boolean;
}
