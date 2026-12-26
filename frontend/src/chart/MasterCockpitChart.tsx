import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  CandlestickData,
  CandlestickSeries,
  ColorType,
  createChart,
  CrosshairMode,
  IChartApi,
  IPaneApi,
  ISeriesApi,
  LineData,
  LineSeries,
  TickMarkType,
  Time,
  UTCTimestamp,
} from 'lightweight-charts';
import { useCockpitStore } from '../store/useCockpitStore';
import { formatUtcToIct, isDateOnlyTimeframe } from '../utils/formatters';
import { CanvasAABBPlacer } from './label_layout/CanvasAABBPlacer';
import { ActiveSigBoxPrimitive } from './primitives/ActiveSigBoxPrimitive';
import { CollisionRunBoxPrimitive } from './primitives/CollisionRunBoxPrimitive';
import { StructuralFramesPrimitive } from './primitives/StructuralFramesPrimitive';
import { M5BrakeHaloPrimitive } from './primitives/M5BrakeHaloPrimitive';
import { DragLineTarget, InteractiveOrderLinesPrimitive } from './primitives/InteractiveOrderLinesPrimitive';
import { PriceRulerPrimitive } from './primitives/PriceRulerPrimitive';

export const MasterCockpitChart: React.FC = () => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const candleSeriesRef = useRef<ISeriesApi<'Candlestick', Time> | null>(null);

  const sigBoxPrimRef = useRef<ActiveSigBoxPrimitive | null>(null);
  const collisionPrimRef = useRef<CollisionRunBoxPrimitive | null>(null);
  const structuralPrimRef = useRef<StructuralFramesPrimitive | null>(null);
  const m5HaloPrimRef = useRef<M5BrakeHaloPrimitive | null>(null);
  const orderLinesPrimRef = useRef<InteractiveOrderLinesPrimitive | null>(null);
  const rulerPrimRef = useRef<PriceRulerPrimitive | null>(null);
  const sharedPlacerRef = useRef<CanvasAABBPlacer>(new CanvasAABBPlacer(800, 4, 8, 24));

  const indicatorSeriesRef = useRef<ISeriesApi<'Line', Time>[]>([]);
  const subPanesRef = useRef<IPaneApi<Time>[]>([]);
  const dragTargetRef = useRef<DragLineTarget | null>(null);
  const pendingPosModifyRef = useRef<{ ticket: number; sl: number; tp: number } | null>(null);
  const rulerDragStartedRef = useRef<boolean>(false);
  const activeTfRef = useRef(useCockpitStore.getState().activeViewTf);

  const [cursorStyle, setCursorStyle] = useState<'crosshair' | 'ns-resize'>('crosshair');

  const activeViewTf = useCockpitStore((s) => s.activeViewTf);
  const symbolSpecs = useCockpitStore((s) => s.symbolSpecs);
  const candles = useCockpitStore((s) => s.candles);
  const dataRevision = useCockpitStore((s) => s.dataRevision);
  const formingBar = useCockpitStore((s) => s.formingBar);
  const mapData = useCockpitStore((s) => s.mapData);
  const indicatorOutputs = useCockpitStore((s) => s.indicatorOutputs);
  const layerToggles = useCockpitStore((s) => s.layerToggles);
  const layerColors = useCockpitStore((s) => s.layerColors);
  const dismissedSigIds = useCockpitStore((s) => s.dismissedSigIds);
  const cleanMode = useCockpitStore((s) => s.cleanMode);
  const bid = useCockpitStore((s) => s.bid);
  const stagedOrder = useCockpitStore((s) => s.stagedOrder);
  const lotPreview = useCockpitStore((s) => s.lotPreview);
  const positions = useCockpitStore((s) => s.positions);
  const mode = useCockpitStore((s) => s.mode);
  const rulerToolActive = useCockpitStore((s) => s.rulerToolActive);
  const rulerMeasurement = useCockpitStore((s) => s.rulerMeasurement);

  const updateStagedPrices = useCockpitStore((s) => s.updateStagedPrices);
  const modifyPositionSlTp = useCockpitStore((s) => s.modifyPositionSlTp);
  const setRulerToolActive = useCockpitStore((s) => s.setRulerToolActive);
  const setRulerMeasurement = useCockpitStore((s) => s.setRulerMeasurement);

  activeTfRef.current = activeViewTf;

  const barsTs = useMemo(() => {
    const arr = candles.map((c) => c.time);
    if (formingBar && (arr.length === 0 || formingBar.time > arr[arr.length - 1])) {
      arr.push(formingBar.time);
    }
    return arr;
  }, [candles, formingBar]);

  // กดปุ่ม ESC เพื่อลบไม้บรรทัดวัดราคาทันที
  useEffect(() => {
    const onKeyDown = (ev: KeyboardEvent) => {
      if (ev.key === 'Escape') {
        const st = useCockpitStore.getState();
        if (st.rulerMeasurement || st.rulerToolActive) {
          ev.preventDefault();
          st.setRulerMeasurement(null);
          st.setRulerToolActive(false);
        }
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, []);

  // 1) สร้างอินสแตนซ์ Lightweight Charts v5.4 + Custom Canvas2D Primitives ครั้งเดียว
  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;

    const chart = createChart(el, {
      autoSize: true,
      layout: {
        background: { type: ColorType.Solid, color: '#090d16' },
        textColor: '#94a3b8',
        fontFamily: '"JetBrains Mono", "IBM Plex Sans Thai", sans-serif',
        fontSize: 11,
        panes: {
          separatorColor: '#1e293b',
          separatorHoverColor: '#38bdf8',
          enableResize: true,
        },
      },
      grid: {
        vertLines: { color: 'rgba(30, 41, 59, 0.35)' },
        horzLines: { color: 'rgba(30, 41, 59, 0.35)' },
      },
      crosshair: {
        mode: CrosshairMode.Normal,
        vertLine: { color: 'rgba(56, 189, 248, 0.45)', width: 1, labelBackgroundColor: '#0c4a6e' },
        horzLine: { color: 'rgba(56, 189, 248, 0.45)', width: 1, labelBackgroundColor: '#0c4a6e' },
      },
      rightPriceScale: {
        borderColor: '#1e293b',
        scaleMargins: { top: 0.08, bottom: 0.08 },
      },
      localization: {
        locale: 'th-TH',
        timeFormatter: (time: Time) => {
          const ts = typeof time === 'number' ? time : 0;
          const dateOnly = isDateOnlyTimeframe(activeTfRef.current);
          return formatUtcToIct(ts, dateOnly, false);
        },
      },
      timeScale: {
        borderColor: '#1e293b',
        timeVisible: true,
        secondsVisible: false,
        rightOffset: 12,
        barSpacing: 8,
        tickMarkFormatter: (time: Time, tickMarkType: TickMarkType) => {
          const ts = typeof time === 'number' ? time : 0;
          const dateOnly =
            isDateOnlyTimeframe(activeTfRef.current) ||
            tickMarkType === TickMarkType.Year ||
            tickMarkType === TickMarkType.Month ||
            tickMarkType === TickMarkType.DayOfMonth;
          if (dateOnly) {
            return formatUtcToIct(ts, true, false);
          }
          const full = formatUtcToIct(ts, false, false);
          return full.split(' ')[1] || full;
        },
      },
    });

    const candleSeries = chart.addSeries(CandlestickSeries, {
      upColor: '#10b981',
      downColor: '#f43f5e',
      borderUpColor: '#34d399',
      borderDownColor: '#fb7185',
      wickUpColor: '#34d399',
      wickDownColor: '#fb7185',
      priceFormat: {
        type: 'price',
        precision: 2,
        minMove: 0.01,
      },
    });

    const structuralPrim = new StructuralFramesPrimitive();
    const sigBoxPrim = new ActiveSigBoxPrimitive();
    const collisionPrim = new CollisionRunBoxPrimitive();
    const m5HaloPrim = new M5BrakeHaloPrimitive();
    const orderLinesPrim = new InteractiveOrderLinesPrimitive();
    const rulerPrim = new PriceRulerPrimitive();

    candleSeries.attachPrimitive(sigBoxPrim);
    candleSeries.attachPrimitive(collisionPrim);
    candleSeries.attachPrimitive(structuralPrim);
    candleSeries.attachPrimitive(m5HaloPrim);
    candleSeries.attachPrimitive(orderLinesPrim);
    candleSeries.attachPrimitive(rulerPrim);

    chartRef.current = chart;
    candleSeriesRef.current = candleSeries;
    structuralPrimRef.current = structuralPrim;
    sigBoxPrimRef.current = sigBoxPrim;
    collisionPrimRef.current = collisionPrim;
    m5HaloPrimRef.current = m5HaloPrim;
    orderLinesPrimRef.current = orderLinesPrim;
    rulerPrimRef.current = rulerPrim;

    return () => {
      chart.remove();
      chartRef.current = null;
      candleSeriesRef.current = null;
    };
  }, []);

  // 2) ปรับความแม่นยำทศนิยมตาม symbol_info.digits และตั้งค่าแกนเวลาเมื่อสลับ 10 TFs
  useEffect(() => {
    const chart = chartRef.current;
    const series = candleSeriesRef.current;
    if (!chart || !series) return;

    const digits = Math.max(2, Math.min(3, symbolSpecs.digits || 2));
    series.applyOptions({
      priceFormat: {
        type: 'price',
        precision: digits,
        minMove: Number(Math.pow(10, -digits).toFixed(digits)),
      },
    });

    chart.applyOptions({
      timeScale: {
        timeVisible: !isDateOnlyTimeframe(activeViewTf),
        secondsVisible: false,
      },
    });
  }, [activeViewTf, symbolSpecs.digits]);

  // 3) อัปเดตชุดแท่งเทียนหลักเมื่อเปลี่ยน Snapshot / สลับไทม์เฟรมใน 10 TFs
  useEffect(() => {
    const series = candleSeriesRef.current;
    if (!series) return;

    const formatted: CandlestickData<Time>[] = candles.map((b) => ({
      time: b.time as UTCTimestamp,
      open: b.open,
      high: b.high,
      low: b.low,
      close: b.close,
    }));

    if (
      formingBar &&
      Number.isFinite(formingBar.time) &&
      (formatted.length === 0 || formingBar.time >= (formatted[formatted.length - 1].time as number))
    ) {
      if (formatted.length > 0 && formingBar.time === (formatted[formatted.length - 1].time as number)) {
        formatted[formatted.length - 1] = {
          time: formingBar.time as UTCTimestamp,
          open: formingBar.open,
          high: formingBar.high,
          low: formingBar.low,
          close: formingBar.close,
        };
      } else {
        formatted.push({
          time: formingBar.time as UTCTimestamp,
          open: formingBar.open,
          high: formingBar.high,
          low: formingBar.low,
          close: formingBar.close,
        });
      }
    }

    series.setData(formatted);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [dataRevision]);

  // 4) อัปเดตแท่งกำลังวิ่ง (pos=0) แบบ Delta 60fps ทุก Tick
  useEffect(() => {
    const series = candleSeriesRef.current;
    if (!series || !formingBar || !Number.isFinite(formingBar.time)) return;
    const lastClosedTs = candles.length > 0 ? candles[candles.length - 1].time : 0;
    if (formingBar.time < lastClosedTs) return;
    try {
      series.update({
        time: formingBar.time as UTCTimestamp,
        open: formingBar.open,
        high: formingBar.high,
        low: formingBar.low,
        close: formingBar.close,
      });
    } catch {
      // ignore out-of-order tick during TF transition
    }
  }, [formingBar, candles]);

  // 5) อัปเดต Custom Canvas2D Primitives โครงสร้างแม่ปลา V3 + สีแยก BUY/SELL สด 60fps
  useEffect(() => {
    const sigBoxesAll = mapData?.active_sig_boxes ?? [];
    const filteredSigBoxes = sigBoxesAll.filter((b) => {
      if (b.id && dismissedSigIds[b.id]) return false;
      if (b.tf === 'D1') return layerToggles.sig_d1;
      if (b.tf === 'H4') return layerToggles.sig_h4;
      if (b.tf === 'H1') return layerToggles.sig_h1;
      if (b.tf === 'H8') return layerToggles.sig_h8;
      if (b.tf === 'W1') return layerToggles.sig_w1;
      return true;
    });

    const curPx = Number(mapData?.cur_price || bid || (candles.length > 0 ? candles[candles.length - 1].close : 0));
    const sharedPlacer = sharedPlacerRef.current;

    sigBoxPrimRef.current?.setData({
      boxes: filteredSigBoxes,
      barsTs,
      curPrice: curPx,
      showGrid05InBox: layerToggles.grid05_in_sig_box,
      showSecondaryGrid05: false,
      showBodyCollect: layerToggles.body_collect_zones,
      showCheckpoints: layerToggles.checkpoints,
      cleanMode,
      layerColors,
      sharedPlacer,
    });

    collisionPrimRef.current?.setData({
      items: mapData?.collision_runboxes ?? [],
      liveAssumedWicks: mapData?.live_assumed_wicks ?? [],
      barsTs,
      curPrice: curPx,
      visible: layerToggles.collision_runbox,
      cleanMode,
      layerColors,
      sharedPlacer,
    });

    const collisionTargets = (mapData?.collision_runboxes ?? []).flatMap((c) => [
      Number(c.target_frame_price || 0),
      Number(c.hit_tp_price && c.hit_tp_price > 0 ? c.hit_tp_price : c.tp1_price || 0),
    ]).filter((v) => Number.isFinite(v) && v > 0);

    structuralPrimRef.current?.setData({
      frames: mapData?.structural_frames ?? [],
      swBoxes: mapData?.sw_boxes ?? [],
      d07Frames: mapData?.d07_frames ?? [],
      barsTs,
      curPrice: curPx,
      showAth: layerToggles.ath_lines,
      showTouchLines: layerToggles.touch_lines,
      showD07: layerToggles.d07_frame,
      showSwBoxes: layerToggles.sw_boxes,
      showCheckpoints: layerToggles.checkpoints,
      cleanMode,
      layerColors,
      sharedPlacer,
      collisionTargetPrices: collisionTargets,
    });

    m5HaloPrimRef.current?.setData({
      halos: mapData?.m5_brake_halos ?? [],
      barsTs,
      visible: layerToggles.m5_brake_halos,
      cleanMode,
      layerColors,
    });
  }, [mapData, barsTs, layerToggles, layerColors, dismissedSigIds, cleanMode, bid, candles]);

  // 6) อัปเดตเส้นออเดอร์ลากสด + ไม้บรรทัดวัดราคา
  useEffect(() => {
    orderLinesPrimRef.current?.setData({
      staged: stagedOrder,
      preview: lotPreview,
      positions,
      activeDrag: dragTargetRef.current,
      visible: true,
    });
  }, [stagedOrder, lotPreview, positions]);

  useEffect(() => {
    rulerPrimRef.current?.setData({
      measurement: rulerMeasurement,
      barsTs,
      rulerColor: layerColors.ruler || '#38bdf8',
    });
  }, [rulerMeasurement, barsTs, layerColors.ruler]);

  // 7) จัดการ Modular Indicator Plugin Slots
  useEffect(() => {
    const chart = chartRef.current;
    if (!chart) return;

    for (const s of indicatorSeriesRef.current) {
      try {
        chart.removeSeries(s);
      } catch {
        // ignore
      }
    }
    indicatorSeriesRef.current = [];

    const panesNow = chart.panes();
    for (let idx = panesNow.length - 1; idx >= 1; idx--) {
      try {
        chart.removePane(idx);
      } catch {
        // ignore
      }
    }
    subPanesRef.current = [];

    const activePlugins = (indicatorOutputs || []).filter((p) => p.enabled);
    for (const plug of activePlugins) {
      if (plug.slot === 'overlay') {
        for (const plot of plug.plots || []) {
          if (!plot.visible) continue;
          const pts = plug.series?.[plot.plot_id] ?? [];
          if (pts.length === 0) continue;
          const ls = chart.addSeries(LineSeries, {
            color: plot.color || '#facc15',
            lineWidth: Math.max(1, Math.min(4, Math.round(plot.width || 2))) as 1 | 2 | 3 | 4,
            priceLineVisible: false,
            lastValueVisible: true,
            title: `${plug.display_name_th} (${plot.label_th})`,
          });
          const data: LineData<Time>[] = pts.map((pt) => ({
            time: pt.time as UTCTimestamp,
            value: pt.value,
          }));
          ls.setData(data);
          indicatorSeriesRef.current.push(ls);
        }
      } else {
        const visiblePlots = (plug.plots || []).filter((pl) => pl.visible && (plug.series?.[pl.plot_id]?.length ?? 0) > 0);
        if (visiblePlots.length === 0) continue;
        const pane = chart.addPane(false);
        try {
          pane.setHeight(125);
        } catch {
          // ignore
        }
        subPanesRef.current.push(pane);

        for (const plot of visiblePlots) {
          const pts = plug.series?.[plot.plot_id] ?? [];
          const ls = pane.addSeries(LineSeries, {
            color: plot.color || '#22d3ee',
            lineWidth: Math.max(1, Math.min(4, Math.round(plot.width || 2))) as 1 | 2 | 3 | 4,
            priceLineVisible: false,
            lastValueVisible: true,
            title: `${plot.label_th}`,
          });
          const data: LineData<Time>[] = pts.map((pt) => ({
            time: pt.time as UTCTimestamp,
            value: pt.value,
          }));
          ls.setData(data);
          indicatorSeriesRef.current.push(ls);
        }
      }
    }
  }, [indicatorOutputs]);

  // Helper แปลงพิกัดเมาส์ (x, y) เป็น (price, tsUtc, barIdx) สำหรับไม้บรรทัดวัดราคา
  const resolveChartPoint = (mouseX: number, mouseY: number): { price: number; tsUtc: number; barIdx: number } | null => {
    const chart = chartRef.current;
    const series = candleSeriesRef.current;
    if (!chart || !series || barsTs.length === 0) return null;

    const rawPrice = series.coordinateToPrice(mouseY);
    if (rawPrice === null || !Number.isFinite(Number(rawPrice))) return null;

    const logical = chart.timeScale().coordinateToLogical(mouseX);
    const barIdx =
      logical !== null && Number.isFinite(Number(logical))
        ? Math.max(0, Math.min(barsTs.length - 1, Math.round(Number(logical))))
        : barsTs.length - 1;
    const tsUtc = barsTs[barIdx] ?? barsTs[barsTs.length - 1];

    return {
      price: Number(Number(rawPrice).toFixed(2)),
      tsUtc,
      barIdx,
    };
  };

  // 8) ระบบคลิกจับลากเส้น Entry / SL / TP + ไม้บรรทัดวัดราคา (Shift + คลิกซ้าย วาด / คลิกขวา ลบ)
  const handlePointerDown = (e: React.PointerEvent<HTMLDivElement>) => {
    // คลิกขวา (button === 2): ลบไม้บรรทัดทันทีเมื่อมีไม้บรรทัดอยู่
    if (e.button === 2) {
      if (rulerMeasurement || rulerToolActive) {
        e.preventDefault();
        e.stopPropagation();
        rulerDragStartedRef.current = false;
        setRulerMeasurement(null);
        setRulerToolActive(false);
        chartRef.current?.applyOptions({ handleScroll: true, handleScale: true });
      }
      return;
    }

    if (e.button !== 0) return;

    const prim = orderLinesPrimRef.current;
    const chart = chartRef.current;
    const el = containerRef.current;
    if (!prim || !chart || !el) return;

    const rect = el.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;

    // โหมดไม้บรรทัดวัดราคา: Shift + คลิกซ้าย หรือเมื่อเปิดปุ่ม 📏 บน Toolbar
    if (e.shiftKey || rulerToolActive || rulerMeasurement?.isDrawing) {
      const pt = resolveChartPoint(x, y);
      if (!pt) return;

      e.preventDefault();
      e.stopPropagation();

      // หากกำลังวาดจุดที่ 1 ค้างอยู่ แล้วคลิกซ้ายครั้งที่ 2 -> ล็อกจุดที่ 2 จบการวัด
      if (rulerMeasurement && rulerMeasurement.isDrawing) {
        rulerDragStartedRef.current = false;
        setRulerMeasurement({
          ...rulerMeasurement,
          p2Price: pt.price,
          p2TsUtc: pt.tsUtc,
          p2BarIdx: pt.barIdx,
          isDrawing: false,
        });
        setRulerToolActive(false);
        chart.applyOptions({ handleScroll: true, handleScale: true });
        return;
      }

      // เริ่มจุดที่ 1 ของไม้บรรทัด
      rulerDragStartedRef.current = true;
      el.setPointerCapture(e.pointerId);
      chart.applyOptions({ handleScroll: false, handleScale: false });
      setRulerMeasurement({
        p1Price: pt.price,
        p1TsUtc: pt.tsUtc,
        p1BarIdx: pt.barIdx,
        p2Price: pt.price,
        p2TsUtc: pt.tsUtc,
        p2BarIdx: pt.barIdx,
        isDrawing: true,
      });
      return;
    }

    // ตรวจจับการลากเส้นออเดอร์ Entry / SL / TP
    const hit = prim.hitTestLine(y, 10);
    if (hit) {
      dragTargetRef.current = hit;
      el.setPointerCapture(e.pointerId);
      chart.applyOptions({ handleScroll: false, handleScale: false });
      e.preventDefault();
      e.stopPropagation();
    }
  };

  const handlePointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    const prim = orderLinesPrimRef.current;
    const el = containerRef.current;
    if (!prim || !el) return;

    const rect = el.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;

    // อัปเดตพรีวิวสดของไม้บรรทัดวัดราคา 60fps ขณะขยับเมาส์
    if (rulerMeasurement && rulerMeasurement.isDrawing) {
      const pt = resolveChartPoint(x, y);
      if (pt) {
        setRulerMeasurement({
          ...rulerMeasurement,
          p2Price: pt.price,
          p2TsUtc: pt.tsUtc,
          p2BarIdx: pt.barIdx,
          isDrawing: true,
        });
      }
      return;
    }

    if (!dragTargetRef.current) {
      const hoverHit = prim.hitTestLine(y, 10);
      const nextCursor = hoverHit ? 'ns-resize' : 'crosshair';
      if (nextCursor !== cursorStyle) setCursorStyle(nextCursor);
      return;
    }

    const newPrice = prim.coordinateToPrice(y);
    if (newPrice === null || newPrice <= 0) return;

    const target = dragTargetRef.current;
    if (target.kind === 'staged_sl') {
      updateStagedPrices({ slPrice: newPrice });
    } else if (target.kind === 'staged_tp') {
      updateStagedPrices({ tpPrice: newPrice });
    } else if (target.kind === 'staged_entry') {
      updateStagedPrices({ entryPrice: newPrice, useMarketEntry: false });
    } else if (target.kind === 'pos_sl') {
      pendingPosModifyRef.current = { ticket: target.ticket, sl: newPrice, tp: target.tp };
      prim.setData({
        staged: stagedOrder,
        preview: lotPreview,
        positions: positions.map((p) => (p.ticket === target.ticket ? { ...p, sl: newPrice } : p)),
        activeDrag: target,
        visible: true,
      });
    } else if (target.kind === 'pos_tp') {
      pendingPosModifyRef.current = { ticket: target.ticket, sl: target.sl, tp: newPrice };
      prim.setData({
        staged: stagedOrder,
        preview: lotPreview,
        positions: positions.map((p) => (p.ticket === target.ticket ? { ...p, tp: newPrice } : p)),
        activeDrag: target,
        visible: true,
      });
    }
  };

  const finishDrag = (e: React.PointerEvent<HTMLDivElement>) => {
    const chart = chartRef.current;
    const el = containerRef.current;

    // กรณีผู้ใช้กด Shift + ลากเมาส์แล้วปล่อยคลิก (Drag-Measure): หากลากห่างจากจุดแรกพอสมควร ให้ล็อกจุดที่ 2 ทันที!
    // แต่หากแค่คลิกสั้นๆ 1 ครั้ง ให้คงโหมด isDrawing=true ไว้เพื่อรอคลิกจุดที่ 2 ตามสเปก!
    if (rulerDragStartedRef.current && rulerMeasurement && rulerMeasurement.isDrawing) {
      rulerDragStartedRef.current = false;
      if (el && el.hasPointerCapture(e.pointerId)) {
        el.releasePointerCapture(e.pointerId);
      }
      const movedBars = Math.abs(rulerMeasurement.p2BarIdx - rulerMeasurement.p1BarIdx);
      const movedPrice = Math.abs(rulerMeasurement.p2Price - rulerMeasurement.p1Price);
      if (movedBars >= 1 || movedPrice >= 0.35) {
        setRulerMeasurement({ ...rulerMeasurement, isDrawing: false });
        setRulerToolActive(false);
        chart?.applyOptions({ handleScroll: true, handleScale: true });
      }
      return;
    }

    if (!dragTargetRef.current) return;
    if (el && el.hasPointerCapture(e.pointerId)) {
      el.releasePointerCapture(e.pointerId);
    }
    dragTargetRef.current = null;
    chart?.applyOptions({ handleScroll: true, handleScale: true });

    if (pendingPosModifyRef.current) {
      const { ticket, sl, tp } = pendingPosModifyRef.current;
      pendingPosModifyRef.current = null;
      void modifyPositionSlTp(ticket, sl, tp);
    } else {
      orderLinesPrimRef.current?.setData({
        staged: stagedOrder,
        preview: lotPreview,
        positions,
        activeDrag: null,
        visible: true,
      });
    }
  };

  const handleContextMenu = (e: React.MouseEvent<HTMLDivElement>) => {
    if (rulerMeasurement || rulerToolActive) {
      e.preventDefault();
      e.stopPropagation();
      setRulerMeasurement(null);
      setRulerToolActive(false);
      chartRef.current?.applyOptions({ handleScroll: true, handleScale: true });
    }
  };

  return (
    <div
      className={`relative w-full h-full flex-1 min-h-0 select-none ${
        mode === 'SIM' ? 'ring-2 ring-inset ring-amber-500/50' : ''
      }`}
    >
      {/* ป้ายลายน้ำโหมดจำลอง SIM REPLAY */}
      {mode === 'SIM' && (
        <div className="pointer-events-none absolute top-2.5 left-3 z-20 flex items-center gap-2 rounded-md border border-amber-400/60 bg-amber-950/85 px-2.5 py-1 text-xs font-semibold text-amber-200 shadow-lg">
          <span className="inline-block h-2 w-2 rounded-full bg-amber-400 animate-pulse" />
          <span>โหมดจำลอง SIM REPLAY — ตัดขาดการส่งคำสั่งเข้าพอร์ตจริง 100%</span>
        </div>
      )}

      {/* ป้ายแนะนำโหมดไม้บรรทัดเมื่อกดปุ่ม 📏 */}
      {(rulerToolActive || rulerMeasurement?.isDrawing) && (
        <div className="pointer-events-none absolute top-2.5 left-1/2 -translate-x-1/2 z-20 rounded-md border border-sky-400/70 bg-sky-950/90 px-3 py-1 text-xs font-semibold text-sky-100 shadow-lg">
          📏 โหมดไม้บรรทัดวัดราคา: คลิกจุดที่ 1 → เลื่อนไปจุดที่ 2 (คลิกขวา หรือกด ESC เพื่อลบ)
        </div>
      )}

      <div
        ref={containerRef}
        style={{ cursor: rulerToolActive ? 'crosshair' : cursorStyle }}
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={finishDrag}
        onPointerCancel={finishDrag}
        onContextMenu={handleContextMenu}
        className="w-full h-full"
      />
    </div>
  );
};
