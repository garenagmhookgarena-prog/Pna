import { create } from 'zustand';
import {
  AccountSummaryDTO,
  ALL_TIMEFRAME_METAS,
  CandleBar,
  CockpitMapPayloadDTO,
  DEFAULT_LAYER_COLORS,
  IndicatorOutputDTO,
  LayerColors,
  LotSizingPreview,
  OpenPositionDTO,
  OrderSideType,
  PluginRegistryItem,
  PriceRulerMeasurement,
  StagedOrderPlan,
  SymbolSpecs,
  TimeframeCode,
  TradingMode,
} from '../types/cockpit';
import { computeLotPreviewLocal, formatUtcToIct } from '../utils/formatters';

export interface BackendHealthState {
  wsConnected: boolean;
  wsReconnecting: boolean;
  wsReconnectAttempt: number;
  backendOk: boolean;
  mt5Connected: boolean;
  masterCleanOk: boolean;
  lastError: string;
  lastHeartbeatTs: number;
}

export interface LayerOverrides {
  sig_d1: boolean;
  sig_h4: boolean;
  sig_h1: boolean;
  sig_h8: boolean;
  sig_w1: boolean;
  ath_lines: boolean;
  touch_lines: boolean;
  d07_frame: boolean;
  sw_boxes: boolean;
  collision_runbox: boolean;
  m5_brake_halos: boolean;
  grid05_in_sig_box: boolean;
  body_collect_zones: boolean;
  checkpoints: boolean;
}

export const COACH_PROFILES: ReadonlyArray<{ id: string; labelTh: string; descTh: string }> = [
  { id: 'COACH_MAEPLA_55', labelTh: 'แม่ปลา (ต้นแบบเต็มระบบ)', descTh: 'ครบทุกชั้น: กล่องซิก + จี้กรอบชน +5,000 ∩ ATH + M5 เบรค' },
  { id: 'COACH_FATHER_CHON', labelTh: 'พ่อชล (รอบใหญ่ & พัก 50%)', descTh: 'เน้น MN/W1/D1, ATH พ่อชล 19:00, พินรันรอบ และพักครึ่ง 50%' },
  { id: 'COACH_BOY_CYCLE', labelTh: 'อ.บอย (วงจรกราฟ & จุดเช็ค)', descTh: 'เน้นจุดเช็คไร้ Overlap, การย่อเก็บบอดี้ และท่าพักตัว 80%' },
  { id: 'COACH_LUKKAEW_M5', labelTh: 'ครูลูกแก้ว (ซอก-ไส้-คู่ & M5)', descTh: 'เน้นโซนซอก-ไส้-คู่ในกล่องซิก และอาการ M5 เบรค 4 หมวด' },
  { id: 'COACH_JA_D07', labelTh: 'โค้ชจ๋า (กรอบวัน 07:00 & ยืนกรอบ)', descTh: 'เน้นกรอบวันเช้า D07 ±$5 และเช็กลิสต์ยืน/หลุดกรอบ' },
  { id: 'COACH_INFINITY_SWING', labelTh: 'สายถือรันรอบใหญ่ (W1/D1)', descTh: 'เน้นโครงสร้าง D1/W1, กรอบส้ม ATH หลายชั้น และโดจิเลือกทาง' },
];

function getApiBase(): string {
  if (typeof window === 'undefined') return 'http://127.0.0.1:8765';
  const { protocol, hostname, port } = window.location;
  if (port === '5173' || port === '4173') {
    return '';
  }
  if (protocol === 'file:') {
    return 'http://127.0.0.1:8765';
  }
  return `${protocol}//${hostname}${port ? `:${port}` : ''}`;
}

function getWsUrl(): string {
  if (typeof window === 'undefined') return 'ws://127.0.0.1:8765/ws/cockpit';
  const { protocol, hostname, port } = window.location;
  if (protocol === 'file:') {
    return 'ws://127.0.0.1:8765/ws/cockpit';
  }
  const wsProto = protocol === 'https:' ? 'wss:' : 'ws:';
  return `${wsProto}//${hostname}${port ? `:${port}` : ''}/ws/cockpit`;
}

let wsInstance: WebSocket | null = null;
let wsReconnectTimer: number | null = null;
let wsPingTimer: number | null = null;
let simPlayTimer: number | null = null;

const LS_KEY_LAYER_COLORS = 'maepla_v3_layer_colors_v1';
const LS_KEY_PANEL_SIDE = 'maepla_v3_trade_panel_side_v1';

function loadSavedLayerColors(): LayerColors {
  if (typeof window === 'undefined') return { ...DEFAULT_LAYER_COLORS };
  try {
    const raw = window.localStorage.getItem(LS_KEY_LAYER_COLORS);
    if (!raw) return { ...DEFAULT_LAYER_COLORS };
    const parsed = JSON.parse(raw) as Partial<LayerColors>;
    return { ...DEFAULT_LAYER_COLORS, ...parsed };
  } catch {
    return { ...DEFAULT_LAYER_COLORS };
  }
}

function loadSavedTradePanelSide(): 'right' | 'left' {
  if (typeof window === 'undefined') return 'right';
  try {
    const raw = window.localStorage.getItem(LS_KEY_PANEL_SIDE);
    return raw === 'left' ? 'left' : 'right';
  } catch {
    return 'right';
  }
}

const DEFAULT_SPECS: SymbolSpecs = {
  symbol: 'XAUUSDm',
  digits: 2,
  point: 0.01,
  tick_size: 0.01,
  tick_value: 1.0,
  trade_tick_size: 0.01,
  trade_tick_value: 1.0,
  contract_size: 100,
  volume_min: 0.01,
  volume_max: 100.0,
  volume_step: 0.01,
  stops_level_pts: 10,
  stops_level_usd: 0.1,
  bid: 3639.2,
  ask: 3639.38,
  spread_usd: 0.18,
  spread_maepla_pts: 18,
  is_live_mt5: false,
};

export interface CockpitStoreState {
  symbol: string;
  mode: TradingMode;
  activeViewTf: TimeframeCode;
  coachProfileId: string;
  asOfTsUtc: number;
  serverTsUtc: number;
  bid: number;
  ask: number;
  spreadPts: number;
  symbolSpecs: SymbolSpecs;
  candles: CandleBar[];
  formingBar: CandleBar | null;
  dataRevision: number;
  mapData: CockpitMapPayloadDTO | null;
  indicatorOutputs: IndicatorOutputDTO[];
  pluginsCatalog: PluginRegistryItem[];
  pluginModalOpen: boolean;

  account: AccountSummaryDTO;
  positions: OpenPositionDTO[];
  pendingOrders: OpenPositionDTO[];

  layerToggles: LayerOverrides;
  userLayerTouched: Record<string, boolean>;
  cleanMode: boolean;
  layerColors: LayerColors;
  dismissedSigIds: Record<string, boolean>;
  rulerToolActive: boolean;
  rulerMeasurement: PriceRulerMeasurement | null;
  tradePanelSide: 'right' | 'left';

  stagedOrder: StagedOrderPlan;
  lotPreview: LotSizingPreview;
  lastOrderFeedback: { ok: boolean; text: string; ts: number } | null;

  simPlaying: boolean;
  simSpeed: number;
  simStepTf: TimeframeCode;

  health: BackendHealthState;

  // Actions
  connectWebSocket: () => void;
  disconnectWebSocket: () => void;
  switchTimeframe: (tf: TimeframeCode) => Promise<void>;
  setCoachProfile: (profileId: string) => void;
  toggleLayer: (key: keyof LayerOverrides) => void;
  toggleCleanMode: () => void;
  resetLayersToAdaptive: () => void;
  setLayerColor: (key: keyof LayerColors, hex: string) => void;
  resetLayerColors: () => void;
  clearActiveSigBoxes: () => void;
  restoreActiveSigBoxes: () => void;
  setRulerToolActive: (active: boolean) => void;
  setRulerMeasurement: (m: PriceRulerMeasurement | null) => void;
  toggleTradePanelSide: () => void;
  setPluginModalOpen: (open: boolean) => void;

  // Staged Order & Interactive Drag Actions (persist across all 10 TFs!)
  initOrToggleStagedOrder: (side?: OrderSideType) => void;
  setOrderSide: (side: OrderSideType) => void;
  updateStagedPrices: (patch: Partial<Pick<StagedOrderPlan, 'entryPrice' | 'slPrice' | 'tpPrice' | 'useMarketEntry'>>) => void;
  setRiskPreset: (pct: number | null, customUsd?: number | null) => void;
  setOrderArmed: (armed: boolean) => void;
  recalcLotPreview: () => void;
  submitManualOrder: () => Promise<void>;

  // Position & ATR Guard Actions
  partialClosePosition: (ticket: number, pct: number) => Promise<void>;
  movePositionBreakeven: (ticket: number) => Promise<void>;
  modifyPositionSlTp: (ticket: number, sl: number, tp: number) => Promise<void>;
  updateTicketAtrGuard: (
    ticket: number,
    patch: { atr_tf?: TimeframeCode; auto_be_enabled?: boolean; trail_enabled?: boolean },
  ) => Promise<void>;

  // Plugin Actions
  refreshPluginsList: () => Promise<void>;
  togglePlugin: (pluginId: string, enabled: boolean) => Promise<void>;
  savePluginConfig: (
    pluginId: string,
    payload: {
      params?: Record<string, unknown>;
      plots?: Record<string, { color: string; width: number; visible: boolean }>;
      slot?: 'overlay' | 'subpane';
      enabled?: boolean;
    },
  ) => Promise<void>;

  // Mode & SIM Replay Actions
  switchTradingMode: (mode: TradingMode) => Promise<void>;
  simStep: (steps?: number) => Promise<void>;
  simJumpToUtc: (targetTsUtc: number) => Promise<void>;
  simReset: () => Promise<void>;
  setSimStepTf: (tf: TimeframeCode) => void;
  setSimPlaying: (playing: boolean, speed?: number) => void;
}

function getAdaptiveDefaultLayers(tf: TimeframeCode): LayerOverrides {
  const meta = ALL_TIMEFRAME_METAS.find((m) => m.code === tf) ?? ALL_TIMEFRAME_METAS[1];
  const r = meta.rank;
  return {
    sig_d1: r <= 7,
    sig_h4: r <= 5,
    sig_h1: r <= 4,
    sig_h8: tf === 'H8',
    sig_w1: r >= 7,
    ath_lines: true,
    touch_lines: true,
    d07_frame: r <= 5,
    sw_boxes: r <= 6,
    collision_runbox: r <= 7,
    m5_brake_halos: r <= 1,
    grid05_in_sig_box: r <= 5,
    body_collect_zones: r <= 5,
    checkpoints: true,
  };
}

export const useCockpitStore = create<CockpitStoreState>((set, get) => {
  const applySnapshotPayload = (payload: Record<string, unknown>) => {
    const tfRaw = String(payload.active_view_tf || get().activeViewTf || 'M5').toUpperCase() as TimeframeCode;
    const bid = Number(payload.bid ?? get().bid ?? 3639.2);
    const ask = Number(payload.ask ?? get().ask ?? 3639.38);
    const specsRaw = (payload.symbol_specs as Partial<SymbolSpecs> | undefined) ?? {};
    const mergedSpecs: SymbolSpecs = {
      ...get().symbolSpecs,
      ...specsRaw,
      bid,
      ask,
      spread_maepla_pts: Number(payload.spread_maepla_pts ?? Math.round((ask - bid) * 100)),
    };

    const candles = Array.isArray(payload.candles) ? (payload.candles as CandleBar[]) : get().candles;
    const formingBar = (payload.forming_bar as CandleBar | null | undefined) ?? null;
    const mapData = (payload.map_data as CockpitMapPayloadDTO | undefined) ?? get().mapData;
    const indicatorOutputs = Array.isArray(payload.indicator_outputs)
      ? (payload.indicator_outputs as IndicatorOutputDTO[])
      : get().indicatorOutputs;
    const pluginsCatalog = Array.isArray(payload.plugins_catalog)
      ? (payload.plugins_catalog as PluginRegistryItem[])
      : get().pluginsCatalog;

    const acctWrap = (payload.account_and_positions as Record<string, unknown> | undefined) ?? {};
    const acct = (acctWrap.account as Partial<AccountSummaryDTO> | undefined) ?? {};
    const positions = Array.isArray(acctWrap.positions) ? (acctWrap.positions as OpenPositionDTO[]) : get().positions;
    const pendingOrders = Array.isArray(acctWrap.pending_orders)
      ? (acctWrap.pending_orders as OpenPositionDTO[])
      : get().pendingOrders;

    const healthRaw = (payload.health as Record<string, unknown> | undefined) ?? {};
    const mode = (String(payload.mode || healthRaw.mode || get().mode) === 'LIVE' ? 'LIVE' : 'SIM') as TradingMode;
    const asOfTs = Number(payload.as_of_ts ?? mapData?.as_of_ts_utc ?? get().asOfTsUtc ?? Math.floor(Date.now() / 1000));

    // Adaptive Scale-Aware Layer Visibility (เคารพปุ่มที่ผู้ใช้กด Override ไว้)
    const adaptive = getAdaptiveDefaultLayers(tfRaw);
    const touched = get().userLayerTouched;
    const curLayers = get().layerToggles;
    const nextLayers: LayerOverrides = { ...adaptive };
    (Object.keys(adaptive) as Array<keyof LayerOverrides>).forEach((k) => {
      if (touched[k]) {
        nextLayers[k] = curLayers[k];
      }
    });

    // หากแผนออเดอร์ตั้งเป็นราคาตลาดสด ให้อัปเดตราคาเข้าตาม Bid/Ask ปัจจุบันโดยคงเส้น SL/TP เดิมไว้ข้ามทุก TF!
    const st = get().stagedOrder;
    let nextStaged = st;
    if (!st.enabled && bid > 0 && st.entryPrice <= 0) {
      nextStaged = {
        ...st,
        entryPrice: Number(ask.toFixed(2)),
        slPrice: Number((ask - 5.0).toFixed(2)),
        tpPrice: Number((ask + 15.0).toFixed(2)),
      };
    } else if (st.enabled && st.useMarketEntry && (st.orderSide === 'BUY' || st.orderSide === 'SELL')) {
      const mktPx = st.orderSide === 'BUY' ? ask : bid;
      nextStaged = { ...st, entryPrice: Number(mktPx.toFixed(2)) };
    }

    const nextEquity = Number(acct.equity ?? get().account.equity ?? 10000);
    const nextPreview = computeLotPreviewLocal({
      equity: nextEquity,
      riskPct: nextStaged.riskPct,
      customRiskUsd: nextStaged.customRiskUsd,
      entryPrice: nextStaged.entryPrice,
      slPrice: nextStaged.slPrice,
      tpPrice: nextStaged.tpPrice,
      specs: mergedSpecs,
    });

    set((prev) => ({
      symbol: String(payload.symbol || prev.symbol),
      mode,
      activeViewTf: tfRaw,
      asOfTsUtc: asOfTs,
      serverTsUtc: asOfTs,
      bid,
      ask,
      spreadPts: Number(payload.spread_maepla_pts ?? Math.round((ask - bid) * 100)),
      symbolSpecs: mergedSpecs,
      candles,
      formingBar,
      dataRevision: prev.dataRevision + 1,
      mapData: mapData && !('error' in (mapData as unknown as Record<string, unknown>)) ? mapData : prev.mapData,
      indicatorOutputs,
      pluginsCatalog,
      layerToggles: nextLayers,
      stagedOrder: nextStaged,
      lotPreview: nextPreview,
      account: {
        balance: Number(acct.balance ?? prev.account.balance ?? 10000),
        equity: nextEquity,
        free_margin: Number(acct.free_margin ?? prev.account.free_margin ?? 10000),
        daily_sl_count: Number(acct.daily_sl_count ?? prev.account.daily_sl_count ?? 0),
        max_daily_sl: Number(acct.max_daily_sl ?? 2),
      },
      positions,
      pendingOrders,
      health: {
        ...prev.health,
        backendOk: Boolean(healthRaw.backend_ok ?? true),
        mt5Connected: Boolean(healthRaw.mt5_connected ?? false),
        masterCleanOk: Boolean(healthRaw.master_clean_ok ?? true),
        lastError: String(healthRaw.last_error ?? ''),
        lastHeartbeatTs: Date.now(),
      },
    }));
  };

  const applyTickDelta = (payload: Record<string, unknown>) => {
    const state = get();
    const bid = Number(payload.bid ?? state.bid);
    const ask = Number(payload.ask ?? state.ask);
    const spreadPts = Number(payload.spread_maepla_pts ?? Math.round((ask - bid) * 100));
    const forming = (payload.forming_bar as CandleBar | null | undefined) ?? state.formingBar;
    const acct = (payload.account as Partial<AccountSummaryDTO> | undefined) ?? {};
    const positions = Array.isArray(payload.positions) ? (payload.positions as OpenPositionDTO[]) : state.positions;
    const pendingOrders = Array.isArray(payload.pending_orders)
      ? (payload.pending_orders as OpenPositionDTO[])
      : state.pendingOrders;
    const healthRaw = (payload.health as Record<string, unknown> | undefined) ?? {};

    let nextMapData = state.mapData;
    if (nextMapData && Array.isArray(payload.live_assumed_wick_updates)) {
      nextMapData = {
        ...nextMapData,
        live_assumed_wicks: payload.live_assumed_wick_updates as CockpitMapPayloadDTO['live_assumed_wicks'],
      };
    }

    let nextStaged = state.stagedOrder;
    if (nextStaged.enabled && nextStaged.useMarketEntry && (nextStaged.orderSide === 'BUY' || nextStaged.orderSide === 'SELL')) {
      const mktPx = nextStaged.orderSide === 'BUY' ? ask : bid;
      if (Math.abs(mktPx - nextStaged.entryPrice) >= 0.01) {
        nextStaged = { ...nextStaged, entryPrice: Number(mktPx.toFixed(2)) };
      }
    }

    const nextEquity = Number(acct.equity ?? state.account.equity);
    const nextPreview = computeLotPreviewLocal({
      equity: nextEquity,
      riskPct: nextStaged.riskPct,
      customRiskUsd: nextStaged.customRiskUsd,
      entryPrice: nextStaged.entryPrice,
      slPrice: nextStaged.slPrice,
      tpPrice: nextStaged.tpPrice,
      specs: { ...state.symbolSpecs, bid, ask },
    });

    set((prev) => ({
      bid,
      ask,
      spreadPts,
      serverTsUtc: Number(payload.server_ts_utc ?? prev.serverTsUtc),
      formingBar: forming,
      mapData: nextMapData,
      stagedOrder: nextStaged,
      lotPreview: nextPreview,
      account: {
        ...prev.account,
        balance: Number(acct.balance ?? prev.account.balance),
        equity: nextEquity,
        free_margin: Number(acct.free_margin ?? prev.account.free_margin),
      },
      positions,
      pendingOrders,
      health: {
        ...prev.health,
        backendOk: Boolean(healthRaw.backend_ok ?? true),
        mt5Connected: Boolean(healthRaw.mt5_connected ?? prev.health.mt5Connected),
        masterCleanOk: Boolean(healthRaw.master_clean_ok ?? prev.health.masterCleanOk),
        lastError: String(healthRaw.last_error ?? ''),
        lastHeartbeatTs: Date.now(),
      },
    }));
  };

  return {
    symbol: 'XAUUSDm',
    mode: 'SIM',
    activeViewTf: 'M5',
    coachProfileId: 'COACH_MAEPLA_55',
    asOfTsUtc: Math.floor(Date.now() / 1000),
    serverTsUtc: Math.floor(Date.now() / 1000),
    bid: 3639.2,
    ask: 3639.38,
    spreadPts: 18,
    symbolSpecs: DEFAULT_SPECS,
    candles: [],
    formingBar: null,
    dataRevision: 0,
    mapData: null,
    indicatorOutputs: [],
    pluginsCatalog: [],
    pluginModalOpen: false,

    account: {
      balance: 10000,
      equity: 10000,
      free_margin: 10000,
      daily_sl_count: 0,
      max_daily_sl: 2,
    },
    positions: [],
    pendingOrders: [],

    layerToggles: getAdaptiveDefaultLayers('M5'),
    userLayerTouched: {},
    cleanMode: false,
    layerColors: loadSavedLayerColors(),
    dismissedSigIds: {},
    rulerToolActive: false,
    rulerMeasurement: null,
    tradePanelSide: loadSavedTradePanelSide(),

    stagedOrder: {
      enabled: true,
      orderSide: 'SELL',
      useMarketEntry: true,
      entryPrice: 3639.2,
      slPrice: 3644.2,
      tpPrice: 3624.2,
      riskPct: 1.0,
      customRiskUsd: null,
      armed: false,
    },
    lotPreview: computeLotPreviewLocal({
      equity: 10000,
      riskPct: 1.0,
      customRiskUsd: null,
      entryPrice: 3639.2,
      slPrice: 3644.2,
      tpPrice: 3624.2,
      specs: DEFAULT_SPECS,
    }),
    lastOrderFeedback: null,

    simPlaying: false,
    simSpeed: 2,
    simStepTf: 'M5',

    health: {
      wsConnected: false,
      wsReconnecting: false,
      wsReconnectAttempt: 0,
      backendOk: false,
      mt5Connected: false,
      masterCleanOk: true,
      lastError: '',
      lastHeartbeatTs: 0,
    },

    connectWebSocket: () => {
      if (wsInstance && (wsInstance.readyState === WebSocket.OPEN || wsInstance.readyState === WebSocket.CONNECTING)) {
        return;
      }
      if (wsReconnectTimer !== null) {
        window.clearTimeout(wsReconnectTimer);
        wsReconnectTimer = null;
      }

      const url = getWsUrl();
      try {
        const ws = new WebSocket(url);
        wsInstance = ws;

        ws.onopen = () => {
          set((prev) => ({
            health: {
              ...prev.health,
              wsConnected: true,
              wsReconnecting: false,
              wsReconnectAttempt: 0,
              backendOk: true,
              lastHeartbeatTs: Date.now(),
            },
          }));
          // ซิงก์ไทม์เฟรมที่ผู้ใช้กำลังเปิดดูทันทีเมื่อต่อติดใหม่ (Self-Healing Sync)
          const curTf = get().activeViewTf;
          ws.send(JSON.stringify({ action: 'switch_view_tf', tf: curTf }));

          if (wsPingTimer !== null) window.clearInterval(wsPingTimer);
          wsPingTimer = window.setInterval(() => {
            if (ws.readyState === WebSocket.OPEN) {
              ws.send(JSON.stringify({ action: 'ping' }));
            }
          }, 5000);
        };

        ws.onmessage = (ev) => {
          try {
            const msg = JSON.parse(String(ev.data)) as Record<string, unknown>;
            const msgType = String(msg.type || '');
            if (msgType === 'init_snapshot' || msgType === 'tf_switched_snapshot' || msgType === 'bar_closed_map_update') {
              applySnapshotPayload(msg);
            } else if (msgType === 'tick_delta') {
              applyTickDelta(msg);
            } else if (msgType === 'pong') {
              const hr = (msg.health as Record<string, unknown> | undefined) ?? {};
              set((prev) => ({
                health: {
                  ...prev.health,
                  wsConnected: true,
                  backendOk: true,
                  mt5Connected: Boolean(hr.mt5_connected ?? prev.health.mt5Connected),
                  lastHeartbeatTs: Date.now(),
                },
              }));
            }
          } catch {
            // ignore malformed frame
          }
        };

        ws.onerror = () => {
          set((prev) => ({
            health: { ...prev.health, wsConnected: false, wsReconnecting: true },
          }));
        };

        ws.onclose = () => {
          if (wsPingTimer !== null) {
            window.clearInterval(wsPingTimer);
            wsPingTimer = null;
          }
          wsInstance = null;
          const attempt = get().health.wsReconnectAttempt + 1;
          const backoffMs = Math.min(10000, Math.round(750 * Math.pow(1.5, Math.min(attempt, 6))));
          set((prev) => ({
            health: {
              ...prev.health,
              wsConnected: false,
              wsReconnecting: true,
              wsReconnectAttempt: attempt,
            },
          }));
          wsReconnectTimer = window.setTimeout(() => {
            get().connectWebSocket();
          }, backoffMs);
        };
      } catch (err) {
        const attempt = get().health.wsReconnectAttempt + 1;
        set((prev) => ({
          health: {
            ...prev.health,
            wsConnected: false,
            wsReconnecting: true,
            wsReconnectAttempt: attempt,
            lastError: String(err),
          },
        }));
        wsReconnectTimer = window.setTimeout(() => {
          get().connectWebSocket();
        }, 2000);
      }
    },

    disconnectWebSocket: () => {
      if (wsReconnectTimer !== null) {
        window.clearTimeout(wsReconnectTimer);
        wsReconnectTimer = null;
      }
      if (wsPingTimer !== null) {
        window.clearInterval(wsPingTimer);
        wsPingTimer = null;
      }
      if (simPlayTimer !== null) {
        window.clearInterval(simPlayTimer);
        simPlayTimer = null;
      }
      if (wsInstance) {
        wsInstance.onclose = null;
        wsInstance.close();
        wsInstance = null;
      }
    },

    switchTimeframe: async (tf: TimeframeCode) => {
      const prevTf = get().activeViewTf;
      if (tf === prevTf && get().candles.length > 0) return;

      // อัปเดต UI ทันที + ปรับ Adaptive Visibility (คงเส้น Entry/SL/TP เดิมไว้ 100%)
      const adaptive = getAdaptiveDefaultLayers(tf);
      const touched = get().userLayerTouched;
      const curLayers = get().layerToggles;
      const nextLayers: LayerOverrides = { ...adaptive };
      (Object.keys(adaptive) as Array<keyof LayerOverrides>).forEach((k) => {
        if (touched[k]) nextLayers[k] = curLayers[k];
      });
      set({ activeViewTf: tf, layerToggles: nextLayers });

      if (wsInstance && wsInstance.readyState === WebSocket.OPEN) {
        wsInstance.send(JSON.stringify({ action: 'switch_view_tf', tf }));
        return;
      }

      try {
        const res = await fetch(`${getApiBase()}/api/switch_tf`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ tf }),
        });
        if (res.ok) {
          const snap = (await res.json()) as Record<string, unknown>;
          applySnapshotPayload(snap);
        }
      } catch (err) {
        set((prev) => ({ health: { ...prev.health, lastError: String(err) } }));
      }
    },

    setCoachProfile: (profileId: string) => {
      let preset: Partial<LayerOverrides> = {};
      if (profileId === 'COACH_MAEPLA_55') {
        preset = { sig_d1: true, sig_h4: true, sig_h1: true, ath_lines: true, collision_runbox: true, m5_brake_halos: true, d07_frame: true, sw_boxes: true };
      } else if (profileId === 'COACH_FATHER_CHON') {
        preset = { sig_w1: true, sig_d1: true, sig_h4: true, ath_lines: true, collision_runbox: true };
      } else if (profileId === 'COACH_BOY_CYCLE') {
        preset = { sig_d1: true, sig_h4: true, sig_h1: true, checkpoints: true, body_collect_zones: true, sw_boxes: true };
      } else if (profileId === 'COACH_LUKKAEW_M5') {
        preset = { sig_h4: true, sig_h1: true, body_collect_zones: true, grid05_in_sig_box: true, m5_brake_halos: true };
      } else if (profileId === 'COACH_JA_D07') {
        preset = { d07_frame: true, sig_h4: true, sig_h1: true, grid05_in_sig_box: true, m5_brake_halos: true };
      } else if (profileId === 'COACH_INFINITY_SWING') {
        preset = { sig_w1: true, sig_d1: true, ath_lines: true, touch_lines: true, m5_brake_halos: false };
      }
      set((prev) => ({
        coachProfileId: profileId,
        layerToggles: { ...prev.layerToggles, ...preset },
      }));
    },

    toggleLayer: (key: keyof LayerOverrides) => {
      set((prev) => ({
        layerToggles: { ...prev.layerToggles, [key]: !prev.layerToggles[key] },
        userLayerTouched: { ...prev.userLayerTouched, [key]: true },
      }));
    },

    toggleCleanMode: () => {
      set((prev) => {
        const nextClean = !prev.cleanMode;
        if (nextClean) {
          return {
            cleanMode: true,
            layerToggles: {
              ...prev.layerToggles,
              sig_d1: true,
              sig_h4: true,
              sig_h1: true,
              checkpoints: true,
              ath_lines: true,
              d07_frame: true,
              collision_runbox: true,
              body_collect_zones: true,
              touch_lines: false,
              sw_boxes: false,
              grid05_in_sig_box: false,
            },
          };
        }
        return {
          cleanMode: false,
          userLayerTouched: {},
          layerToggles: getAdaptiveDefaultLayers(prev.activeViewTf),
        };
      });
    },

    resetLayersToAdaptive: () => {
      const tf = get().activeViewTf;
      set({
        cleanMode: false,
        dismissedSigIds: {},
        userLayerTouched: {},
        layerToggles: getAdaptiveDefaultLayers(tf),
      });
    },

    setLayerColor: (key: keyof LayerColors, hex: string) => {
      const next = { ...get().layerColors, [key]: hex };
      try {
        window.localStorage.setItem(LS_KEY_LAYER_COLORS, JSON.stringify(next));
      } catch {
        // ignore
      }
      set({ layerColors: next });
    },

    resetLayerColors: () => {
      const defaults = { ...DEFAULT_LAYER_COLORS };
      try {
        window.localStorage.removeItem(LS_KEY_LAYER_COLORS);
      } catch {
        // ignore
      }
      set({ layerColors: defaults });
    },

    clearActiveSigBoxes: () => {
      const boxes = get().mapData?.active_sig_boxes ?? [];
      const nextDismissed: Record<string, boolean> = { ...get().dismissedSigIds };
      for (const b of boxes) {
        if (b.id) nextDismissed[b.id] = true;
      }
      set({ dismissedSigIds: nextDismissed });
    },

    restoreActiveSigBoxes: () => {
      set((prev) => ({
        dismissedSigIds: {},
        layerToggles: {
          ...prev.layerToggles,
          sig_d1: true,
          sig_h4: true,
          sig_h1: true,
        },
      }));
    },

    setRulerToolActive: (active: boolean) => {
      set({ rulerToolActive: active });
    },

    setRulerMeasurement: (m: PriceRulerMeasurement | null) => {
      set({ rulerMeasurement: m });
    },

    toggleTradePanelSide: () => {
      const nextSide = get().tradePanelSide === 'right' ? 'left' : 'right';
      try {
        window.localStorage.setItem(LS_KEY_PANEL_SIDE, nextSide);
      } catch {
        // ignore
      }
      set({ tradePanelSide: nextSide });
    },

    setPluginModalOpen: (open: boolean) => set({ pluginModalOpen: open }),

    initOrToggleStagedOrder: (side?: OrderSideType) => {
      const state = get();
      const targetSide = side ?? state.stagedOrder.orderSide;
      const isBuy = targetSide === 'BUY' || targetSide === 'BUY_LIMIT';
      const isMarket = targetSide === 'BUY' || targetSide === 'SELL';
      const baseEntry = isMarket
        ? isBuy
          ? state.ask
          : state.bid
        : isBuy
          ? Number((state.bid - 3.0).toFixed(2))
          : Number((state.ask + 3.0).toFixed(2));
      const sl = isBuy ? Number((baseEntry - 5.0).toFixed(2)) : Number((baseEntry + 5.0).toFixed(2));
      const tp = isBuy ? Number((baseEntry + 15.0).toFixed(2)) : Number((baseEntry - 15.0).toFixed(2));

      const nextStaged: StagedOrderPlan = {
        ...state.stagedOrder,
        enabled: side ? true : !state.stagedOrder.enabled,
        orderSide: targetSide,
        useMarketEntry: isMarket,
        entryPrice: Number(baseEntry.toFixed(2)),
        slPrice: sl,
        tpPrice: tp,
        armed: false,
      };
      const preview = computeLotPreviewLocal({
        equity: state.account.equity,
        riskPct: nextStaged.riskPct,
        customRiskUsd: nextStaged.customRiskUsd,
        entryPrice: nextStaged.entryPrice,
        slPrice: nextStaged.slPrice,
        tpPrice: nextStaged.tpPrice,
        specs: state.symbolSpecs,
      });
      set({ stagedOrder: nextStaged, lotPreview: preview });
    },

    setOrderSide: (side: OrderSideType) => {
      const state = get();
      const isBuy = side === 'BUY' || side === 'BUY_LIMIT';
      const isMarket = side === 'BUY' || side === 'SELL';
      const entry = isMarket
        ? isBuy
          ? state.ask
          : state.bid
        : isBuy
          ? Math.min(state.stagedOrder.entryPrice, Number((state.ask - 1.5).toFixed(2)))
          : Math.max(state.stagedOrder.entryPrice, Number((state.bid + 1.5).toFixed(2)));

      const slDist = Math.max(2.0, Math.abs(state.stagedOrder.entryPrice - state.stagedOrder.slPrice) || 5.0);
      const tpDist = Math.max(4.0, Math.abs(state.stagedOrder.tpPrice - state.stagedOrder.entryPrice) || 15.0);
      const sl = isBuy ? Number((entry - slDist).toFixed(2)) : Number((entry + slDist).toFixed(2));
      const tp = isBuy ? Number((entry + tpDist).toFixed(2)) : Number((entry - tpDist).toFixed(2));

      const nextStaged: StagedOrderPlan = {
        ...state.stagedOrder,
        enabled: true,
        orderSide: side,
        useMarketEntry: isMarket,
        entryPrice: Number(entry.toFixed(2)),
        slPrice: sl,
        tpPrice: tp,
        armed: false,
      };
      const preview = computeLotPreviewLocal({
        equity: state.account.equity,
        riskPct: nextStaged.riskPct,
        customRiskUsd: nextStaged.customRiskUsd,
        entryPrice: nextStaged.entryPrice,
        slPrice: nextStaged.slPrice,
        tpPrice: nextStaged.tpPrice,
        specs: state.symbolSpecs,
      });
      set({ stagedOrder: nextStaged, lotPreview: preview });
    },

    updateStagedPrices: (patch) => {
      const state = get();
      const nextStaged: StagedOrderPlan = {
        ...state.stagedOrder,
        ...patch,
      };
      if (patch.entryPrice !== undefined && (nextStaged.orderSide === 'BUY' || nextStaged.orderSide === 'SELL')) {
        // หากผู้ใช้ลากเส้น Entry ของไม้ Market บนกราฟ ให้สลับเป็น Limit อัตโนมัติหากอยู่ฝั่งรอรับ
        if (patch.useMarketEntry === false) {
          nextStaged.orderSide = nextStaged.orderSide === 'BUY' ? 'BUY_LIMIT' : 'SELL_LIMIT';
        }
      }
      const preview = computeLotPreviewLocal({
        equity: state.account.equity,
        riskPct: nextStaged.riskPct,
        customRiskUsd: nextStaged.customRiskUsd,
        entryPrice: nextStaged.entryPrice,
        slPrice: nextStaged.slPrice,
        tpPrice: nextStaged.tpPrice,
        specs: state.symbolSpecs,
      });
      set({ stagedOrder: nextStaged, lotPreview: preview });
    },

    setRiskPreset: (pct: number | null, customUsd: number | null = null) => {
      const state = get();
      const nextStaged: StagedOrderPlan = {
        ...state.stagedOrder,
        riskPct: pct,
        customRiskUsd: customUsd,
      };
      const preview = computeLotPreviewLocal({
        equity: state.account.equity,
        riskPct: nextStaged.riskPct,
        customRiskUsd: nextStaged.customRiskUsd,
        entryPrice: nextStaged.entryPrice,
        slPrice: nextStaged.slPrice,
        tpPrice: nextStaged.tpPrice,
        specs: state.symbolSpecs,
      });
      set({ stagedOrder: nextStaged, lotPreview: preview });
    },

    setOrderArmed: (armed: boolean) => {
      set((prev) => ({ stagedOrder: { ...prev.stagedOrder, armed } }));
    },

    recalcLotPreview: () => {
      const state = get();
      const preview = computeLotPreviewLocal({
        equity: state.account.equity,
        riskPct: state.stagedOrder.riskPct,
        customRiskUsd: state.stagedOrder.customRiskUsd,
        entryPrice: state.stagedOrder.entryPrice,
        slPrice: state.stagedOrder.slPrice,
        tpPrice: state.stagedOrder.tpPrice,
        specs: state.symbolSpecs,
      });
      set({ lotPreview: preview });
    },

    submitManualOrder: async () => {
      const state = get();
      const { stagedOrder, lotPreview } = state;

      // ด่านบังคับความปลอดภัยฝั่ง UI (Zero-Naked-Order Gate)
      if (!stagedOrder.slPrice || stagedOrder.slPrice <= 0 || !stagedOrder.tpPrice || stagedOrder.tpPrice <= 0) {
        set({
          lastOrderFeedback: {
            ok: false,
            text: 'ไม่อนุญาตให้ส่งคำสั่งที่ไม่มี SL หรือ TP (บังคับระบุทั้ง SL และ TP ทุกไม้)',
            ts: Date.now(),
          },
        });
        return;
      }

      const isBuy = stagedOrder.orderSide === 'BUY' || stagedOrder.orderSide === 'BUY_LIMIT';
      if (isBuy && !(stagedOrder.slPrice < stagedOrder.entryPrice && stagedOrder.tpPrice > stagedOrder.entryPrice)) {
        set({
          lastOrderFeedback: {
            ok: false,
            text: 'ฝั่งซื้อ (BUY): ต้องวาง SL ต่ำกว่าราคาเข้า และวาง TP สูงกว่าราคาเข้า',
            ts: Date.now(),
          },
        });
        return;
      }
      if (!isBuy && !(stagedOrder.slPrice > stagedOrder.entryPrice && stagedOrder.tpPrice < stagedOrder.entryPrice)) {
        set({
          lastOrderFeedback: {
            ok: false,
            text: 'ฝั่งขาย (SELL): ต้องวาง SL สูงกว่าราคาเข้า และวาง TP ต่ำกว่าราคาเข้า',
            ts: Date.now(),
          },
        });
        return;
      }

      if (!stagedOrder.armed) {
        set({
          lastOrderFeedback: {
            ok: false,
            text: 'กรุณากดปุ่ม "ปลดล็อกยืนยันคำสั่ง" ก่อนยิงออเดอร์เพื่อป้องกันนิ้วเบียด',
            ts: Date.now(),
          },
        });
        return;
      }

      try {
        const res = await fetch(`${getApiBase()}/api/trade/place`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            order_type: stagedOrder.orderSide,
            entry_price: stagedOrder.useMarketEntry ? null : stagedOrder.entryPrice,
            sl_price: stagedOrder.slPrice,
            tp_price: stagedOrder.tpPrice,
            lot: lotPreview.lot,
            comment: `MaePlaV3_${state.activeViewTf}`,
          }),
        });
        const data = (await res.json()) as Record<string, unknown>;
        const ok = Boolean(data.ok);
        const acctWrap = (data.account_and_positions as Record<string, unknown> | undefined) ?? {};
        set((prev) => ({
          stagedOrder: { ...prev.stagedOrder, armed: false },
          positions: Array.isArray(acctWrap.positions) ? (acctWrap.positions as OpenPositionDTO[]) : prev.positions,
          pendingOrders: Array.isArray(acctWrap.pending_orders)
            ? (acctWrap.pending_orders as OpenPositionDTO[])
            : prev.pendingOrders,
          lastOrderFeedback: {
            ok,
            text: ok
              ? `ส่งคำสั่ง ${stagedOrder.orderSide} ${lotPreview.lot.toFixed(2)} Lot สำเร็จ (${state.mode})`
              : String(data.error_th || data.detail || 'ส่งคำสั่งไม่สำเร็จ'),
            ts: Date.now(),
          },
        }));
      } catch (err) {
        set({
          lastOrderFeedback: { ok: false, text: `ข้อผิดพลาดเครือข่าย: ${String(err)}`, ts: Date.now() },
        });
      }
    },

    partialClosePosition: async (ticket: number, pct: number) => {
      try {
        const res = await fetch(`${getApiBase()}/api/trade/partial_close`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ ticket, close_pct: pct }),
        });
        const data = (await res.json()) as Record<string, unknown>;
        const acctWrap = (data.account_and_positions as Record<string, unknown> | undefined) ?? {};
        set((prev) => ({
          positions: Array.isArray(acctWrap.positions) ? (acctWrap.positions as OpenPositionDTO[]) : prev.positions,
          lastOrderFeedback: {
            ok: Boolean(data.ok),
            text: Boolean(data.ok)
              ? `แบ่งปิด #${ticket} (${pct}%) เรียบร้อย`
              : String(data.error_th || 'แบ่งปิดไม่สำเร็จ'),
            ts: Date.now(),
          },
        }));
      } catch (err) {
        set({ lastOrderFeedback: { ok: false, text: String(err), ts: Date.now() } });
      }
    },

    movePositionBreakeven: async (ticket: number) => {
      try {
        const res = await fetch(`${getApiBase()}/api/trade/breakeven`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ ticket, be_buffer_usd: 0.2 }),
        });
        const data = (await res.json()) as Record<string, unknown>;
        const acctWrap = (data.account_and_positions as Record<string, unknown> | undefined) ?? {};
        set((prev) => ({
          positions: Array.isArray(acctWrap.positions) ? (acctWrap.positions as OpenPositionDTO[]) : prev.positions,
          lastOrderFeedback: {
            ok: Boolean(data.ok),
            text: Boolean(data.ok)
              ? `ขยับ SL บังหน้าทุน (BE) ไม้ #${ticket} สำเร็จ`
              : String(data.error_th || 'ขยับ BE ไม่สำเร็จ'),
            ts: Date.now(),
          },
        }));
      } catch (err) {
        set({ lastOrderFeedback: { ok: false, text: String(err), ts: Date.now() } });
      }
    },

    modifyPositionSlTp: async (ticket: number, sl: number, tp: number) => {
      try {
        const res = await fetch(`${getApiBase()}/api/trade/modify_sl_tp`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ ticket, sl_price: sl, tp_price: tp }),
        });
        const data = (await res.json()) as Record<string, unknown>;
        const acctWrap = (data.account_and_positions as Record<string, unknown> | undefined) ?? {};
        set((prev) => ({
          positions: Array.isArray(acctWrap.positions) ? (acctWrap.positions as OpenPositionDTO[]) : prev.positions,
        }));
      } catch {
        // ignore
      }
    },

    updateTicketAtrGuard: async (ticket, patch) => {
      const curPos = get().positions.find((p) => p.ticket === ticket);
      const curGuard = curPos?.atr_guard;
      try {
        const res = await fetch(`${getApiBase()}/api/atr_guard`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            ticket,
            atr_tf: patch.atr_tf ?? curGuard?.atr_tf ?? 'M15',
            auto_be_enabled: patch.auto_be_enabled ?? curGuard?.auto_be_enabled ?? false,
            trail_enabled: patch.trail_enabled ?? curGuard?.trail_enabled ?? false,
            auto_be_mult: 1.0,
            trail_mult: 2.0,
          }),
        });
        const data = (await res.json()) as Record<string, unknown>;
        const acctWrap = (data.account_and_positions as Record<string, unknown> | undefined) ?? {};
        set((prev) => ({
          positions: Array.isArray(acctWrap.positions) ? (acctWrap.positions as OpenPositionDTO[]) : prev.positions,
        }));
      } catch {
        // ignore
      }
    },

    refreshPluginsList: async () => {
      try {
        const res = await fetch(`${getApiBase()}/api/plugins/list`);
        if (res.ok) {
          const data = (await res.json()) as { plugins?: PluginRegistryItem[] };
          if (Array.isArray(data.plugins)) {
            set({ pluginsCatalog: data.plugins });
          }
        }
      } catch {
        // ignore
      }
    },

    togglePlugin: async (pluginId: string, enabled: boolean) => {
      try {
        const res = await fetch(`${getApiBase()}/api/plugins/toggle`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ plugin_id: pluginId, enabled }),
        });
        if (res.ok) {
          const data = (await res.json()) as {
            config?: PluginRegistryItem['config'];
            indicator_outputs?: IndicatorOutputDTO[];
          };
          set((prev) => ({
            indicatorOutputs: Array.isArray(data.indicator_outputs) ? data.indicator_outputs : prev.indicatorOutputs,
            pluginsCatalog: prev.pluginsCatalog.map((p) =>
              p.plugin_id === pluginId && data.config ? { ...p, config: data.config } : p,
            ),
          }));
        }
      } catch {
        // ignore
      }
    },

    savePluginConfig: async (pluginId, payload) => {
      try {
        const res = await fetch(`${getApiBase()}/api/plugins/config`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ plugin_id: pluginId, ...payload }),
        });
        if (res.ok) {
          const data = (await res.json()) as {
            config?: PluginRegistryItem['config'];
            indicator_outputs?: IndicatorOutputDTO[];
          };
          set((prev) => ({
            indicatorOutputs: Array.isArray(data.indicator_outputs) ? data.indicator_outputs : prev.indicatorOutputs,
            pluginsCatalog: prev.pluginsCatalog.map((p) =>
              p.plugin_id === pluginId && data.config ? { ...p, config: data.config } : p,
            ),
          }));
        }
      } catch {
        // ignore
      }
    },

    switchTradingMode: async (targetMode: TradingMode) => {
      if (targetMode === 'LIVE') {
        get().setSimPlaying(false);
      }
      try {
        const res = await fetch(`${getApiBase()}/api/replay/mode`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ mode: targetMode }),
        });
        const data = (await res.json()) as Record<string, unknown>;
        if (res.ok && data.snapshot) {
          applySnapshotPayload(data.snapshot as Record<string, unknown>);
        } else {
          set({
            lastOrderFeedback: {
              ok: false,
              text: String(data.detail || 'ไม่สามารถสลับโหมดได้ (ตรวจว่าเปิดโปรแกรม MT5 แล้ว)'),
              ts: Date.now(),
            },
          });
        }
      } catch (err) {
        set({
          lastOrderFeedback: { ok: false, text: `สลับโหมดไม่สำเร็จ: ${String(err)}`, ts: Date.now() },
        });
      }
    },

    simStep: async (steps = 1) => {
      if (get().mode !== 'SIM') return;
      try {
        const res = await fetch(`${getApiBase()}/api/replay/step`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ step_tf: get().simStepTf, steps }),
        });
        if (res.ok) {
          const snap = (await res.json()) as Record<string, unknown>;
          applySnapshotPayload(snap);
        }
      } catch {
        // ignore
      }
    },

    simJumpToUtc: async (targetTsUtc: number) => {
      if (get().mode !== 'SIM') return;
      try {
        const res = await fetch(`${getApiBase()}/api/replay/jump`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ target_ts: Math.floor(targetTsUtc) }),
        });
        if (res.ok) {
          const snap = (await res.json()) as Record<string, unknown>;
          applySnapshotPayload(snap);
          set({
            lastOrderFeedback: {
              ok: true,
              text: `กระโดดเวลาจำลองไปที่ ${formatUtcToIct(targetTsUtc, false, true)} (10-TF Causal Cutoff)`,
              ts: Date.now(),
            },
          });
        }
      } catch {
        // ignore
      }
    },

    simReset: async () => {
      get().setSimPlaying(false);
      try {
        const res = await fetch(`${getApiBase()}/api/replay/reset`, { method: 'POST' });
        if (res.ok) {
          const snap = (await res.json()) as Record<string, unknown>;
          applySnapshotPayload(snap);
        }
      } catch {
        // ignore
      }
    },

    setSimStepTf: (tf: TimeframeCode) => set({ simStepTf: tf }),

    setSimPlaying: (playing: boolean, speed?: number) => {
      if (simPlayTimer !== null) {
        window.clearInterval(simPlayTimer);
        simPlayTimer = null;
      }
      const nextSpeed = speed ?? get().simSpeed;
      set({ simPlaying: playing, simSpeed: nextSpeed });
      if (playing && get().mode === 'SIM') {
        const intervalMs = Math.max(120, Math.round(1000 / Math.max(1, nextSpeed)));
        simPlayTimer = window.setInterval(() => {
          if (get().mode !== 'SIM' || !get().simPlaying) {
            get().setSimPlaying(false);
            return;
          }
          void get().simStep(1);
        }, intervalMs);
      }
    },
  };
});
