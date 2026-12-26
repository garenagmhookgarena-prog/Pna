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
import { PriceRulerMeasurement } from '../../types/cockpit';
import { drawRoundedPill, hexToRgba, resolveTimeCoordinate } from '../label_layout/CanvasAABBPlacer';

export interface PriceRulerRenderConfig {
  measurement: PriceRulerMeasurement | null;
  barsTs: number[];
  rulerColor: string;
}

function formatDurationTh(sec: number): string {
  const abs = Math.abs(Math.round(sec));
  if (abs < 60) return `${abs} วินาที`;
  const totalMin = Math.floor(abs / 60);
  if (totalMin < 60) return `${totalMin} นาที`;
  const totalHr = Math.floor(totalMin / 60);
  const remMin = totalMin % 60;
  if (totalHr < 24) {
    return remMin > 0 ? `${totalHr} ชม. ${remMin} น.` : `${totalHr} ชม.`;
  }
  const days = Math.floor(totalHr / 24);
  const remHr = totalHr % 24;
  return remHr > 0 ? `${days} วัน ${remHr} ชม.` : `${days} วัน`;
}

class PriceRulerRenderer implements IPrimitivePaneRenderer {
  constructor(
    private readonly chart: IChartApiBase<Time>,
    private readonly series: ISeriesApi<SeriesType, Time>,
    private readonly cfg: PriceRulerRenderConfig,
  ) {}

  draw(target: CanvasRenderingTarget2D): void {
    const { measurement, barsTs, rulerColor } = this.cfg;
    if (!measurement || barsTs.length === 0) return;

    target.useMediaCoordinateSpace(({ context: ctx, mediaSize }) => {
      const timeScale = this.chart.timeScale();
      const x1Raw = resolveTimeCoordinate(timeScale as never, barsTs, measurement.p1TsUtc);
      const x2Raw = resolveTimeCoordinate(timeScale as never, barsTs, measurement.p2TsUtc);
      const y1 = this.series.priceToCoordinate(measurement.p1Price);
      const y2 = this.series.priceToCoordinate(measurement.p2Price);
      if (x1Raw === null || x2Raw === null || y1 === null || y2 === null) return;

      const left = Math.min(x1Raw, x2Raw);
      const top = Math.min(y1, y2);
      const width = Math.max(4, Math.abs(x2Raw - x1Raw));
      const height = Math.max(4, Math.abs(y2 - y1));

      const diffUsd = measurement.p2Price - measurement.p1Price;
      const diffPts = Math.round(diffUsd * 100);
      const pct = measurement.p1Price !== 0 ? (diffUsd / measurement.p1Price) * 100 : 0;
      const sign = diffUsd >= 0 ? '+' : '';
      const barCount = Math.abs(measurement.p2BarIdx - measurement.p1BarIdx);
      const durTh = formatDurationTh(Math.abs(measurement.p2TsUtc - measurement.p1TsUtc));

      const baseColor = rulerColor || '#38bdf8';

      ctx.save();
      // กล่องวัดระยะโปร่งแสง
      ctx.fillStyle = hexToRgba(baseColor, 0.16);
      ctx.fillRect(left, top, width, height);

      ctx.strokeStyle = hexToRgba(baseColor, 0.92);
      ctx.lineWidth = 1.6;
      ctx.setLineDash(measurement.isDrawing ? [5, 3] : []);
      ctx.strokeRect(left, top, width, height);

      // เส้นกากบาท + ลูกศรกลางกล่อง
      const midX = left + width / 2;
      const midY = top + height / 2;
      ctx.beginPath();
      ctx.strokeStyle = hexToRgba(baseColor, 0.75);
      ctx.lineWidth = 1.2;
      ctx.setLineDash([3, 3]);
      ctx.moveTo(midX, y1);
      ctx.lineTo(midX, y2);
      ctx.moveTo(x1Raw, midY);
      ctx.lineTo(x2Raw, midY);
      ctx.stroke();

      // หัวลูกศรปลายทางแนวตั้ง
      if (height >= 14) {
        const dirY = y2 < y1 ? -1 : 1;
        ctx.beginPath();
        ctx.setLineDash([]);
        ctx.fillStyle = baseColor;
        ctx.moveTo(midX, y2);
        ctx.lineTo(midX - 4.5, y2 - dirY * 7);
        ctx.lineTo(midX + 4.5, y2 - dirY * 7);
        ctx.closePath();
        ctx.fill();
      }

      // หมุดจุดเริ่มและจุดปลาย
      for (const [px, py] of [
        [x1Raw, y1],
        [x2Raw, y2],
      ]) {
        ctx.beginPath();
        ctx.arc(px, py, 3.8, 0, Math.PI * 2);
        ctx.fillStyle = baseColor;
        ctx.fill();
      }

      // กล่องป้ายข้อมูล 3 บรรทัดชัดเจน
      const line1 = `${sign}$${diffUsd.toFixed(2)}  (${sign}${diffPts.toLocaleString()} จุด | ${sign}${pct.toFixed(2)}%)`;
      const line2 = `${barCount} แท่ง  •  ระยะเวลา ${durTh}`;
      const line3 = `${measurement.p1Price.toFixed(2)} → ${measurement.p2Price.toFixed(2)}  [คลิกขวา/ESC ลบ]`;

      ctx.font = '700 11px "JetBrains Mono", "IBM Plex Sans Thai", sans-serif';
      const w1 = ctx.measureText(line1).width;
      ctx.font = '500 10.5px "IBM Plex Sans Thai", "JetBrains Mono", sans-serif';
      const w2 = ctx.measureText(line2).width;
      const w3 = ctx.measureText(line3).width;

      const cardW = Math.max(w1, w2, w3) + 22;
      const cardH = 56;
      const desiredX = Math.max(8, Math.min(mediaSize.width - cardW - 10, midX - cardW / 2));
      const desiredY = top > cardH + 12 ? top - cardH - 8 : Math.min(mediaSize.height - cardH - 22, top + height + 8);

      drawRoundedPill(ctx, desiredX, desiredY, cardW, cardH, 6, 'rgba(9, 13, 22, 0.94)', baseColor, 1.4);

      ctx.textBaseline = 'top';
      ctx.font = '700 11px "JetBrains Mono", "IBM Plex Sans Thai", sans-serif';
      ctx.fillStyle = diffUsd >= 0 ? '#34d399' : '#fb7185';
      ctx.fillText(line1, desiredX + 11, desiredY + 7);

      ctx.font = '500 10.5px "IBM Plex Sans Thai", "JetBrains Mono", sans-serif';
      ctx.fillStyle = '#e2e8f0';
      ctx.fillText(line2, desiredX + 11, desiredY + 23);

      ctx.font = '400 10px "JetBrains Mono", "IBM Plex Sans Thai", sans-serif';
      ctx.fillStyle = '#94a3b8';
      ctx.fillText(line3, desiredX + 11, desiredY + 39);

      ctx.restore();
    });
  }
}

class PriceRulerPaneView implements IPrimitivePaneView {
  constructor(private readonly primitive: PriceRulerPrimitive) {}

  zOrder(): PrimitivePaneViewZOrder {
    return 'top';
  }

  renderer(): IPrimitivePaneRenderer | null {
    return this.primitive.getRenderer();
  }
}

export class PriceRulerPrimitive implements ISeriesPrimitive<Time> {
  private attachedParam: SeriesAttachedParameter<Time, SeriesType> | null = null;
  private readonly paneViewsArr: readonly IPrimitivePaneView[];
  private config: PriceRulerRenderConfig = {
    measurement: null,
    barsTs: [],
    rulerColor: '#38bdf8',
  };

  constructor() {
    this.paneViewsArr = [new PriceRulerPaneView(this)];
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

  setData(cfg: PriceRulerRenderConfig): void {
    this.config = cfg;
    this.attachedParam?.requestUpdate();
  }

  getRenderer(): IPrimitivePaneRenderer | null {
    if (!this.attachedParam) return null;
    return new PriceRulerRenderer(this.attachedParam.chart, this.attachedParam.series, this.config);
  }
}
