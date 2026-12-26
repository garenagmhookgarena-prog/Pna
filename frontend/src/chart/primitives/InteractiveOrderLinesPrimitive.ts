import { CanvasRenderingTarget2D } from 'fancy-canvas';
import {
  IPrimitivePaneRenderer,
  IPrimitivePaneView,
  ISeriesApi,
  ISeriesPrimitive,
  PrimitivePaneViewZOrder,
  SeriesAttachedParameter,
  SeriesType,
  Time,
} from 'lightweight-charts';
import { LotSizingPreview, OpenPositionDTO, StagedOrderPlan } from '../../types/cockpit';
import { drawRoundedPill } from '../label_layout/CanvasAABBPlacer';

export type DragLineTarget =
  | { kind: 'staged_entry' }
  | { kind: 'staged_sl' }
  | { kind: 'staged_tp' }
  | { kind: 'pos_sl'; ticket: number; tp: number }
  | { kind: 'pos_tp'; ticket: number; sl: number };

export interface InteractiveOrderLinesConfig {
  staged: StagedOrderPlan;
  preview: LotSizingPreview;
  positions: OpenPositionDTO[];
  activeDrag: DragLineTarget | null;
  visible: boolean;
}

class InteractiveOrderLinesRenderer implements IPrimitivePaneRenderer {
  constructor(
    private readonly series: ISeriesApi<SeriesType, Time>,
    private readonly cfg: InteractiveOrderLinesConfig,
  ) {}

  draw(target: CanvasRenderingTarget2D): void {
    if (!this.cfg.visible) return;
    const { staged, preview, positions, activeDrag } = this.cfg;

    target.useMediaCoordinateSpace(({ context: ctx, mediaSize }) => {
      const w = mediaSize.width;

      // 1) วาดเส้นไม้ที่เปิดอยู่จริง (Active Positions: Open / SL / TP)
      for (const pos of positions || []) {
        const yOpen = this.series.priceToCoordinate(pos.open_price);
        if (yOpen !== null) {
          this.drawOrderLine(
            ctx,
            w,
            yOpen,
            pos.direction === 'BUY' ? '#22c55e' : '#f43f5e',
            [],
            1.4,
            `#${pos.ticket} ${pos.direction} ${pos.lot.toFixed(2)} Lot @ ${pos.open_price.toFixed(2)} (${pos.profit_usd >= 0 ? '+' : ''}$${pos.profit_usd.toFixed(2)})`,
            'rgba(15, 23, 42, 0.92)',
            false,
          );
        }
        if (pos.sl > 0) {
          const ySl = this.series.priceToCoordinate(pos.sl);
          if (ySl !== null) {
            const isDragging = activeDrag?.kind === 'pos_sl' && activeDrag.ticket === pos.ticket;
            this.drawOrderLine(
              ctx,
              w,
              ySl,
              '#ef4444',
              [4, 3],
              isDragging ? 2.4 : 1.5,
              `☰ SL #${pos.ticket}: ${pos.sl.toFixed(2)} (ลากปรับได้)`,
              'rgba(69, 10, 10, 0.92)',
              true,
            );
          }
        }
        if (pos.tp > 0) {
          const yTp = this.series.priceToCoordinate(pos.tp);
          if (yTp !== null) {
            const isDragging = activeDrag?.kind === 'pos_tp' && activeDrag.ticket === pos.ticket;
            this.drawOrderLine(
              ctx,
              w,
              yTp,
              '#10b981',
              [4, 3],
              isDragging ? 2.4 : 1.5,
              `☰ TP #${pos.ticket}: ${pos.tp.toFixed(2)} (ลากปรับได้)`,
              'rgba(6, 78, 59, 0.92)',
              true,
            );
          }
        }
      }

      // 2) วาดเส้นวางแผนออเดอร์ใหม่ (Staged Order Lines: Entry / SL / TP — คงอยู่ข้ามทั้ง 10 TFs!)
      if (!staged.enabled) return;

      const yEntry = this.series.priceToCoordinate(staged.entryPrice);
      const ySl = this.series.priceToCoordinate(staged.slPrice);
      const yTp = this.series.priceToCoordinate(staged.tpPrice);

      // แรเงาโซน R:R เบาๆ ด้านขวาของกราฟเพื่อให้เห็นสัดส่วนชัดเจนไม่บังแท่งเทียน
      const shadeX = Math.max(0, w - 180);
      if (yEntry !== null && ySl !== null) {
        ctx.fillStyle = 'rgba(244, 63, 94, 0.08)';
        ctx.fillRect(shadeX, Math.min(yEntry, ySl), w - shadeX, Math.abs(ySl - yEntry));
      }
      if (yEntry !== null && yTp !== null) {
        ctx.fillStyle = 'rgba(16, 185, 129, 0.08)';
        ctx.fillRect(shadeX, Math.min(yEntry, yTp), w - shadeX, Math.abs(yTp - yEntry));
      }

      if (yEntry !== null) {
        const isDragging = activeDrag?.kind === 'staged_entry';
        const sideTh =
          staged.orderSide === 'BUY'
            ? 'เตรียม BUY สด'
            : staged.orderSide === 'SELL'
              ? 'เตรียม SELL สด'
              : staged.orderSide === 'BUY_LIMIT'
                ? 'ตั้งรอ BUY LIMIT'
                : 'ตั้งรอ SELL LIMIT';
        this.drawOrderLine(
          ctx,
          w,
          yEntry,
          '#38bdf8',
          staged.useMarketEntry ? [6, 3] : [],
          isDragging ? 2.5 : 1.8,
          `☰ ${sideTh} @ ${staged.entryPrice.toFixed(2)} | ขนาด ${preview.lot.toFixed(2)} Lot`,
          'rgba(12, 74, 110, 0.95)',
          !staged.useMarketEntry,
        );
      }

      if (ySl !== null) {
        const isDragging = activeDrag?.kind === 'staged_sl';
        this.drawOrderLine(
          ctx,
          w,
          ySl,
          '#fb7185',
          [5, 3],
          isDragging ? 2.6 : 1.9,
          `☰ ลากตั้ง SL: ${staged.slPrice.toFixed(2)} | ${preview.sl_pts_maepla.toLocaleString()} จุด | เสี่ยง -$${preview.actual_risk_usd.toFixed(2)} (${preview.actual_risk_pct.toFixed(2)}%) → ${preview.lot.toFixed(2)} Lot`,
          'rgba(76, 5, 25, 0.95)',
          true,
        );
      }

      if (yTp !== null) {
        const isDragging = activeDrag?.kind === 'staged_tp';
        this.drawOrderLine(
          ctx,
          w,
          yTp,
          '#34d399',
          [5, 3],
          isDragging ? 2.6 : 1.9,
          `☰ ลากตั้ง TP: ${staged.tpPrice.toFixed(2)} | +${preview.tp_pts_maepla.toLocaleString()} จุด | เป้า +$${preview.tp_profit_usd.toFixed(2)} (1:${preview.rr_ratio.toFixed(2)}R)`,
          'rgba(6, 78, 59, 0.95)',
          true,
        );
      }
    });
  }

  private drawOrderLine(
    ctx: CanvasRenderingContext2D,
    canvasWidth: number,
    y: number,
    color: string,
    dash: number[],
    lineWidth: number,
    label: string,
    pillBg: string,
    draggable: boolean,
  ): void {
    ctx.save();
    ctx.beginPath();
    ctx.strokeStyle = color;
    ctx.lineWidth = lineWidth;
    ctx.setLineDash(dash);
    ctx.moveTo(0, y);
    ctx.lineTo(canvasWidth, y);
    ctx.stroke();

    ctx.font = '600 10.5px "IBM Plex Sans Thai", "JetBrains Mono", sans-serif';
    const tw = ctx.measureText(label).width + 16;
    const x = Math.max(10, canvasWidth - tw - 12);
    drawRoundedPill(ctx, x, y - 10, tw, 20, 5, pillBg, color, draggable ? 1.4 : 1.0);
    ctx.fillStyle = '#f8fafc';
    ctx.textBaseline = 'middle';
    ctx.fillText(label, x + 8, y);
    ctx.restore();
  }
}

class InteractiveOrderLinesPaneView implements IPrimitivePaneView {
  constructor(private readonly primitive: InteractiveOrderLinesPrimitive) {}

  zOrder(): PrimitivePaneViewZOrder {
    return 'top';
  }

  renderer(): IPrimitivePaneRenderer | null {
    return this.primitive.getRenderer();
  }
}

export class InteractiveOrderLinesPrimitive implements ISeriesPrimitive<Time> {
  private attachedParam: SeriesAttachedParameter<Time, SeriesType> | null = null;
  private readonly paneViewsArr: readonly IPrimitivePaneView[];
  private config: InteractiveOrderLinesConfig = {
    staged: {
      enabled: false,
      orderSide: 'SELL',
      useMarketEntry: true,
      entryPrice: 0,
      slPrice: 0,
      tpPrice: 0,
      riskPct: 1,
      customRiskUsd: null,
      armed: false,
    },
    preview: {
      ok: true,
      error_th: '',
      lot: 0.01,
      raw_lot: 0.01,
      risk_target_usd: 100,
      actual_risk_usd: 100,
      actual_risk_pct: 1,
      sl_dist_usd: 5,
      sl_pts_maepla: 500,
      tp_dist_usd: 15,
      tp_pts_maepla: 1500,
      tp_profit_usd: 300,
      rr_ratio: 3,
      min_lot_exceeds_risk: false,
      warning_th: '',
    },
    positions: [],
    activeDrag: null,
    visible: true,
  };

  constructor() {
    this.paneViewsArr = [new InteractiveOrderLinesPaneView(this)];
  }

  attached(param: SeriesAttachedParameter<Time, SeriesType>): void {
    this.attachedParam = param;
  }

  detached(): void {
    this.attachedParam = null;
  }

  paneViews(): readonly IPrimitivePaneView[] {
    return this.paneViewsArr;
  }

  setData(cfg: InteractiveOrderLinesConfig): void {
    this.config = cfg;
    this.attachedParam?.requestUpdate();
  }

  /**
   * ตรวจว่าพิกัดเมาส์ Y อยู่ใกล้เส้น SL / TP / Entry เส้นใดในระยะ 9px เพื่อจับลากสด 60fps
   */
  hitTestLine(mouseY: number, thresholdPx = 9): DragLineTarget | null {
    if (!this.attachedParam || !this.config.visible) return null;
    const series = this.attachedParam.series;
    const { staged, positions } = this.config;

    let best: { dist: number; target: DragLineTarget } | null = null;
    const check = (price: number, target: DragLineTarget) => {
      if (!Number.isFinite(price) || price <= 0) return;
      const y = series.priceToCoordinate(price);
      if (y === null) return;
      const d = Math.abs(mouseY - y);
      if (d <= thresholdPx && (!best || d < best.dist)) {
        best = { dist: d, target };
      }
    };

    if (staged.enabled) {
      check(staged.slPrice, { kind: 'staged_sl' });
      check(staged.tpPrice, { kind: 'staged_tp' });
      if (!staged.useMarketEntry) {
        check(staged.entryPrice, { kind: 'staged_entry' });
      }
    }

    for (const pos of positions || []) {
      if (pos.sl > 0) check(pos.sl, { kind: 'pos_sl', ticket: pos.ticket, tp: pos.tp });
      if (pos.tp > 0) check(pos.tp, { kind: 'pos_tp', ticket: pos.ticket, sl: pos.sl });
    }

    return best ? (best as { dist: number; target: DragLineTarget }).target : null;
  }

  coordinateToPrice(mouseY: number): number | null {
    if (!this.attachedParam) return null;
    const p = this.attachedParam.series.coordinateToPrice(mouseY);
    return p === null ? null : Number(Number(p).toFixed(2));
  }

  getRenderer(): IPrimitivePaneRenderer | null {
    if (!this.attachedParam) return null;
    return new InteractiveOrderLinesRenderer(this.attachedParam.series, this.config);
  }
}
