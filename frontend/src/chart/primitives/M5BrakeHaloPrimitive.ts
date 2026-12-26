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
import { DEFAULT_LAYER_COLORS, LayerColors, M5BrakeHaloDTO } from '../../types/cockpit';
import { drawRoundedPill, hexToRgba, resolveTimeCoordinate } from '../label_layout/CanvasAABBPlacer';

export interface M5BrakeHaloRenderConfig {
  halos: M5BrakeHaloDTO[];
  barsTs: number[];
  visible: boolean;
  cleanMode?: boolean;
  layerColors?: LayerColors;
}

/**
 * แปลงหมวดหมู่ M5 เบรคเป็นคำไทยสั้นกระชับเต็มคำ 100% (ห้ามตัดคำเป็น ... เด็ดขาด!)
 */
function formatCleanM5BrakeTag(halo: M5BrakeHaloDTO): string {
  const cat = String(halo.primary_category || '').toUpperCase();
  const raw = String(halo.label_th || '');
  if (halo.giant_truck_warning) return 'M5 แท่งใหญ่ห้ามขวาง';
  if (cat.includes('PIN_FLIP') || raw.includes('ไส้ทิ่ม') || raw.includes('สับสี')) return 'M5 ไส้ดีด';
  if (cat.includes('PA50') || raw.includes('เกินครึ่ง') || raw.includes('กลืน')) return 'M5 กลืนกิน';
  if (cat.includes('5STEP') || raw.includes('ชะลอ') || raw.includes('สเต็ป')) return 'M5 ชะลอแรง';
  if (cat.includes('6_BASE') || raw.includes('ฐาน') || raw.includes('ยืนกรอบ') || raw.includes('หลุดกรอบ')) {
    return 'M5 เบรคแนว';
  }
  return 'M5 เบรคแนว';
}

/**
 * M5BrakeHaloRenderer — ปักพิกัดด้วย Math.round(x), Math.round(y) แบบ Deterministic 100%
 * ไม่ผูกกับ sharedPlacer ที่เปลี่ยนสถานะระหว่าง Crosshair Redraw -> ป้ายนิ่งสนิท 0px jitter เวลาเอาเมาส์ชี้!
 */
class M5BrakeHaloRenderer implements IPrimitivePaneRenderer {
  constructor(
    private readonly chart: IChartApiBase<Time>,
    private readonly series: ISeriesApi<SeriesType, Time>,
    private readonly cfg: M5BrakeHaloRenderConfig,
  ) {}

  draw(target: CanvasRenderingTarget2D): void {
    if (!this.cfg.visible) return;
    const { halos, barsTs, cleanMode = false, layerColors = DEFAULT_LAYER_COLORS } = this.cfg;
    if (!halos || halos.length === 0 || barsTs.length === 0) return;

    target.useMediaCoordinateSpace(({ context: ctx, mediaSize }) => {
      const timeScale = this.chart.timeScale();
      const baseColor = layerColors.m5Brake || '#38bdf8';

      const recentHalos = halos.slice(-3);
      for (let idx = 0; idx < recentHalos.length; idx++) {
        const halo = recentHalos[idx];
        const isLatest = idx === recentHalos.length - 1;
        const xRaw = resolveTimeCoordinate(timeScale as never, barsTs, halo.ts_utc);
        if (xRaw === null || xRaw < 10 || xRaw > mediaSize.width - 10) continue;

        const targetPx = Number.isFinite(halo.wick_price) && halo.wick_price > 0 ? halo.wick_price : halo.price;
        const yRaw = this.series.priceToCoordinate(targetPx);
        if (yRaw === null || yRaw < 10 || yRaw > mediaSize.height - 10) continue;

        // Pixel-Locked integer coordinates: 0px jitter on mouse hover / crosshair redraw!
        const x = Math.round(xRaw);
        const y = Math.round(yRaw);

        ctx.save();
        const strokeClr = halo.giant_truck_warning ? '#fb923c' : baseColor;

        ctx.beginPath();
        ctx.arc(x, y, 9.5, 0, Math.PI * 2);
        ctx.fillStyle = hexToRgba(strokeClr, 0.15);
        ctx.fill();
        ctx.strokeStyle = strokeClr;
        ctx.lineWidth = 1.8;
        ctx.stroke();

        ctx.beginPath();
        ctx.arc(x, y, 3.2, 0, Math.PI * 2);
        ctx.strokeStyle = '#e0f2fe';
        ctx.lineWidth = 1.1;
        ctx.stroke();

        // ปักป้ายภาษาไทยเต็มคำเฉพาะจุดล่าสุด 1 จุด ด้วยพิกัด Math.round คงที่ตายตัว 100% (ไม่ใช้ sharedPlacer!)
        if (!cleanMode && isLatest) {
          const cleanTag = formatCleanM5BrakeTag(halo);
          ctx.font = '600 10px "IBM Plex Sans Thai", sans-serif';
          const tw = Math.round(ctx.measureText(cleanTag).width + 12);
          const th = 18;
          const fixedX = Math.round(Math.max(8, Math.min(mediaSize.width - tw - 120, x - tw / 2)));
          const rawY = halo.direction >= 0 ? y + 14 : y - 14 - th;
          const fixedY = Math.round(Math.max(8, Math.min(mediaSize.height - th - 24, rawY)));

          drawRoundedPill(ctx, fixedX, fixedY, tw, th, 4, 'rgba(9, 18, 32, 0.94)', strokeClr, 1.0);
          ctx.fillStyle = '#f0f9ff';
          ctx.textBaseline = 'middle';
          ctx.fillText(cleanTag, fixedX + 6, Math.round(fixedY + th / 2));
        }

        ctx.restore();
      }
    });
  }
}

class M5BrakeHaloPaneView implements IPrimitivePaneView {
  constructor(private readonly primitive: M5BrakeHaloPrimitive) {}

  zOrder(): PrimitivePaneViewZOrder {
    return 'top';
  }

  renderer(): IPrimitivePaneRenderer | null {
    return this.primitive.getRenderer();
  }
}

export class M5BrakeHaloPrimitive implements ISeriesPrimitive<Time> {
  private attachedParam: SeriesAttachedParameter<Time, SeriesType> | null = null;
  private readonly paneViewsArr: readonly IPrimitivePaneView[];
  private config: M5BrakeHaloRenderConfig = {
    halos: [],
    barsTs: [],
    visible: true,
    cleanMode: false,
    layerColors: DEFAULT_LAYER_COLORS,
  };

  constructor() {
    this.paneViewsArr = [new M5BrakeHaloPaneView(this)];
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

  setData(cfg: M5BrakeHaloRenderConfig): void {
    this.config = cfg;
    this.attachedParam?.requestUpdate();
  }

  getRenderer(): IPrimitivePaneRenderer | null {
    if (!this.attachedParam) return null;
    return new M5BrakeHaloRenderer(this.attachedParam.chart, this.attachedParam.series, this.config);
  }
}
