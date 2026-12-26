import { CanvasRenderingTarget2D } from 'fancy-canvas';
import {
  IChartApiBase,
  IPrimitivePaneRenderer,
  IPrimitivePaneView,
  ISeriesApi,
  ISeriesPrimitive,
  PrimitivePaneViewZOrder,
  SeriesAttachedParameter,
  SeriesType,
  Time,
} from 'lightweight-charts';
import { CollisionRunBoxDTO, DEFAULT_LAYER_COLORS, LayerColors, LiveAssumedWickUpdateDTO } from '../../types/cockpit';
import { CanvasAABBPlacer, drawRoundedPill, hexToRgba, resolveTimeCoordinate } from '../label_layout/CanvasAABBPlacer';

export interface CollisionRunBoxRenderConfig {
  items: CollisionRunBoxDTO[];
  liveAssumedWicks: LiveAssumedWickUpdateDTO[];
  barsTs: number[];
  curPrice: number;
  visible: boolean;
  cleanMode?: boolean;
  layerColors?: LayerColors;
  sharedPlacer?: CanvasAABBPlacer;
}

class CollisionRunBoxRenderer implements IPrimitivePaneRenderer {
  constructor(
    private readonly chart: IChartApiBase<Time>,
    private readonly series: ISeriesApi<SeriesType, Time>,
    private readonly cfg: CollisionRunBoxRenderConfig,
  ) {}

  draw(target: CanvasRenderingTarget2D): void {
    if (!this.cfg.visible) return;
    const {
      items,
      liveAssumedWicks,
      barsTs,
      curPrice,
      cleanMode = false,
      layerColors = DEFAULT_LAYER_COLORS,
      sharedPlacer,
    } = this.cfg;
    if ((!items || items.length === 0) && (!liveAssumedWicks || liveAssumedWicks.length === 0)) return;
    if (barsTs.length === 0) return;

    target.useMediaCoordinateSpace(({ context: ctx, mediaSize }) => {
      const timeScale = this.chart.timeScale();
      const xRight = mediaSize.width;
      const lastBarCoord = resolveTimeCoordinate(timeScale as never, barsTs, barsTs[barsTs.length - 1]);
      const lastBarX = lastBarCoord !== null ? lastBarCoord : xRight - 48;
      const xBandEnd = Math.min(xRight - 8, lastBarX + 36);
      const placer = sharedPlacer ?? new CanvasAABBPlacer(mediaSize.height, 4, 10, 24);

      const topCollisions = [...(items || [])]
        .sort((a, b) => Math.abs(a.target_frame_price - curPrice) - Math.abs(b.target_frame_price - curPrice))
        .slice(0, 2);

      for (const rb of topCollisions) {
        const isBuy = rb.direction >= 0;
        const tpSideColor = isBuy ? layerColors.wickTpBuy : layerColors.wickTpSell;

        const rawX = resolveTimeCoordinate(timeScale as never, barsTs, rb.anchor_ts_utc);
        const xAnchor = Math.max(16, Math.min(xBandEnd - 40, rawX ?? 32));
        const yAnchor = this.series.priceToCoordinate(rb.anchor_price);
        // จุดที่ 5: ใช้ราคาเป้าที่ชนจริง (hit_tp_price: TP1 / TP2 / STRETCH) ไม่ยึดติด TP1!
        const hitPx = Number(rb.hit_tp_price && rb.hit_tp_price > 0 ? rb.hit_tp_price : rb.tp1_price);
        const tierTag = rb.tp_tier ? ` ${rb.tp_tier}` : '';
        const yHitTp = this.series.priceToCoordinate(hitPx);

        // ใช้เฉพาะลูกศรชี้เป้า + ป้ายจุดชน (ไม่วาดกรอบโซนทึบ/เส้นประทับแท่งเทียน!)
        if (yHitTp !== null) {
          const distPts =
            Number.isFinite(rb.distance_pts) && rb.distance_pts > 0
              ? Math.round(rb.distance_pts)
              : Math.round(Math.abs(hitPx - rb.anchor_price) * 100);
          const sign = isBuy ? '+' : '-';
          const dirTag = isBuy ? 'BUY' : 'SELL';
          const targetShort = rb.target_frame_type.includes('ATH') ? 'ATH' : rb.target_frame_type;
          const compactBadge = `▸ จุดชน ${dirTag}: ${rb.tf}${tierTag} ${sign}${distPts.toLocaleString()} (${hitPx.toFixed(2)}) ∩ ${targetShort} ${rb.target_frame_price.toFixed(2)}`;

          // จุดเป้าเล็กๆ ที่ปลายลูกศร (ไม่ลากกรอบโซนบังแท่งเทียน)
          ctx.save();
          ctx.beginPath();
          ctx.arc(xAnchor, yHitTp, 4.0, 0, Math.PI * 2);
          ctx.fillStyle = tpSideColor;
          ctx.fill();
          ctx.restore();

          ctx.font = '600 10.5px "IBM Plex Sans Thai", "JetBrains Mono", sans-serif';
          const bw = Math.min(xRight - 140, ctx.measureText(compactBadge).width + 14);
          const leftAlignedX = Math.max(12, Math.min(xAnchor + 10, xRight - bw - 140));
          const placed = placer.place(leftAlignedX, Math.round(yHitTp - 9), bw, 18, true);
          if (placed) {
            drawRoundedPill(
              ctx,
              placed.x,
              placed.y,
              placed.width,
              placed.height,
              4,
              'rgba(10, 15, 25, 0.93)',
              tpSideColor,
              1.2,
            );
            ctx.fillStyle = '#f8fafc';
            ctx.textBaseline = 'middle';
            ctx.fillText(compactBadge, placed.x + 7, placed.y + placed.height / 2);
          }
        }

        // หมุดสมอไส้อนุมาน + ลูกศรเส้นตั้งวัดระยะวิ่งไปยังเป้าที่ชนจริง (TP1/TP2/STRETCH)!
        if (yAnchor !== null && yHitTp !== null) {
          ctx.save();
          ctx.beginPath();
          ctx.arc(xAnchor, yAnchor, 4.8, 0, Math.PI * 2);
          ctx.fillStyle = hexToRgba(tpSideColor, 0.35);
          ctx.fill();
          ctx.lineWidth = 1.7;
          ctx.strokeStyle = tpSideColor;
          ctx.stroke();

          ctx.beginPath();
          ctx.strokeStyle = hexToRgba(tpSideColor, 0.9);
          ctx.lineWidth = 1.6;
          ctx.setLineDash([4, 3]);
          ctx.moveTo(xAnchor, yAnchor);
          ctx.lineTo(xAnchor, yHitTp);
          ctx.stroke();

          const dirSign = yHitTp < yAnchor ? -1 : 1;
          ctx.beginPath();
          ctx.setLineDash([]);
          ctx.fillStyle = tpSideColor;
          ctx.moveTo(xAnchor, yHitTp);
          ctx.lineTo(xAnchor - 4.5, yHitTp - dirSign * 7.5);
          ctx.lineTo(xAnchor + 4.5, yHitTp - dirSign * 7.5);
          ctx.closePath();
          ctx.fill();

          if (!cleanMode) {
            const anchorTxt = `ไส้อนุมาน ${rb.tf} (${isBuy ? 'BUY' : 'SELL'}) ${rb.anchor_price.toFixed(2)}`;
            ctx.font = '600 10px "IBM Plex Sans Thai", "JetBrains Mono", sans-serif';
            const aw = ctx.measureText(anchorTxt).width + 12;
            const placedAnc = placer.place(xAnchor + 8, yAnchor - 8, aw, 17, true);
            if (placedAnc) {
              drawRoundedPill(
                ctx,
                placedAnc.x,
                placedAnc.y,
                placedAnc.width,
                placedAnc.height,
                4,
                'rgba(10, 15, 25, 0.9)',
                tpSideColor,
                1.0,
              );
              ctx.fillStyle = '#f1f5f9';
              ctx.textBaseline = 'middle';
              ctx.fillText(anchorTxt, placedAnc.x + 6, placedAnc.y + placedAnc.height / 2);
            }
          }
          ctx.restore();
        }
      }

      if (!cleanMode) {
        for (const lw of (liveAssumedWicks || []).slice(0, 1)) {
          const alreadyInRunBox = topCollisions.some(
            (it) => it.tf === lw.tf && Math.abs(it.anchor_price - lw.anchor_px) < 0.1,
          );
          if (alreadyInRunBox) continue;

          const isBuy = lw.direction >= 0;
          const tpSideColor = isBuy ? layerColors.wickTpBuy : layerColors.wickTpSell;
          const rawX = resolveTimeCoordinate(timeScale as never, barsTs, lw.anchor_ts_utc);
          const xAnc = Math.max(16, Math.min(xBandEnd - 30, rawX ?? 40));
          const yAnc = this.series.priceToCoordinate(lw.anchor_px);
          const yTp1 = this.series.priceToCoordinate(lw.tp1_px);
          if (yAnc === null) continue;

          ctx.save();
          ctx.beginPath();
          ctx.arc(xAnc, yAnc, 4.2, 0, Math.PI * 2);
          ctx.fillStyle = tpSideColor;
          ctx.fill();

          if (yTp1 !== null) {
            ctx.beginPath();
            ctx.strokeStyle = hexToRgba(tpSideColor, 0.8);
            ctx.lineWidth = 1.4;
            ctx.setLineDash([4, 3]);
            ctx.moveTo(xAnc, yAnc);
            ctx.lineTo(xAnc, yTp1);
            ctx.stroke();
          }
          ctx.restore();
        }
      }
    });
  }
}

class CollisionRunBoxPaneView implements IPrimitivePaneView {
  constructor(private readonly primitive: CollisionRunBoxPrimitive) {}

  zOrder(): PrimitivePaneViewZOrder {
    return 'normal';
  }

  renderer(): IPrimitivePaneRenderer | null {
    return this.primitive.getRenderer();
  }
}

export class CollisionRunBoxPrimitive implements ISeriesPrimitive<Time> {
  private attachedParam: SeriesAttachedParameter<Time, SeriesType> | null = null;
  private readonly paneViewsArr: readonly IPrimitivePaneView[];
  private config: CollisionRunBoxRenderConfig = {
    items: [],
    liveAssumedWicks: [],
    barsTs: [],
    curPrice: 0,
    visible: true,
    cleanMode: false,
    layerColors: DEFAULT_LAYER_COLORS,
  };

  constructor() {
    this.paneViewsArr = [new CollisionRunBoxPaneView(this)];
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

  setData(cfg: CollisionRunBoxRenderConfig): void {
    this.config = cfg;
    this.attachedParam?.requestUpdate();
  }

  getRenderer(): IPrimitivePaneRenderer | null {
    if (!this.attachedParam) return null;
    return new CollisionRunBoxRenderer(this.attachedParam.chart, this.attachedParam.series, this.config);
  }
}
