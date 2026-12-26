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
import { ActiveSigBoxDTO, DEFAULT_LAYER_COLORS, LayerColors } from '../../types/cockpit';
import { CanvasAABBPlacer, drawRoundedPill, hexToRgba, resolveTimeCoordinate } from '../label_layout/CanvasAABBPlacer';

export interface ActiveSigBoxRenderConfig {
  boxes: ActiveSigBoxDTO[];
  barsTs: number[];
  curPrice: number;
  showGrid05InBox: boolean;
  showSecondaryGrid05?: boolean;
  showBodyCollect: boolean;
  showCheckpoints: boolean;
  cleanMode?: boolean;
  layerColors?: LayerColors;
  sharedPlacer?: CanvasAABBPlacer;
}

function formatCompactBoxHeader(box: ActiveSigBoxDTO): string {
  const dirTh = box.direction >= 0 ? 'BUY ขาขึ้น' : 'SELL ขาลง';
  const paCode = (box.pa_type || '').toUpperCase().replace('_', '-');
  const paTag = paCode && paCode !== 'NONE' ? ` (${paCode})` : '';
  const cpTag =
    Number.isFinite(box.checkpoint_price) && box.checkpoint_price > 0
      ? ` · จุดเช็ค ${box.checkpoint_price.toFixed(2)}`
      : '';
  return `ซิก ${box.tf} ${dirTh}${paTag}${cpTag}`;
}

class ActiveSigBoxRenderer implements IPrimitivePaneRenderer {
  constructor(
    private readonly chart: IChartApiBase<Time>,
    private readonly series: ISeriesApi<SeriesType, Time>,
    private readonly cfg: ActiveSigBoxRenderConfig,
  ) {}

  draw(target: CanvasRenderingTarget2D): void {
    const {
      boxes,
      barsTs,
      curPrice,
      showGrid05InBox,
      showSecondaryGrid05 = false,
      showBodyCollect,
      showCheckpoints,
      cleanMode = false,
      layerColors = DEFAULT_LAYER_COLORS,
      sharedPlacer,
    } = this.cfg;

    target.useMediaCoordinateSpace(({ context: ctx, mediaSize }) => {
      // รีเซ็ต sharedPlacer ต่อเฟรมที่ Primitive แรกเสมอ
      const placer = sharedPlacer ?? new CanvasAABBPlacer(mediaSize.height, 4, 8, 24);
      if (sharedPlacer) {
        sharedPlacer.reset(mediaSize.height);
      }
      if (!boxes || boxes.length === 0 || barsTs.length === 0) return;

      const timeScale = this.chart.timeScale();
      const xRightEdge = mediaSize.width;
      const lastBarCoord = resolveTimeCoordinate(timeScale as never, barsTs, barsTs[barsTs.length - 1]);
      const lastBarX = lastBarCoord !== null ? lastBarCoord : xRightEdge - 48;
      // หยุดลากกล่องซิกทะลุไปสุดขอบขวา! จบแค่แท่งปัจจุบัน + 36px เท่านั้น
      const xBoxEnd = Math.min(xRightEdge - 8, lastBarX + 36);

      const rankOrder: Record<string, number> = { W1: 1, D1: 2, H8: 3, H4: 4, H1: 5 };
      const sorted = [...boxes].sort((a, b) => (rankOrder[a.tf] ?? 9) - (rankOrder[b.tf] ?? 9));

      for (const box of sorted) {
        const isBuy = box.direction >= 0;
        const sideHex = isBuy ? layerColors.sigBuy : layerColors.sigSell;
        const tfAlpha = box.tf === 'D1' || box.tf === 'W1' ? 0.06 : box.tf === 'H4' ? 0.08 : 0.095;
        const borderWidth = box.tf === 'D1' || box.tf === 'W1' ? 1.9 : box.tf === 'H4' ? 1.55 : 1.3;

        const rawX = resolveTimeCoordinate(timeScale as never, barsTs, box.start_ts_utc);
        const xStart = Math.max(0, Math.min(xBoxEnd - 24, rawX ?? 0));

        const yTopCoord = this.series.priceToCoordinate(box.box_top_price);
        const yBotCoord = this.series.priceToCoordinate(box.box_bottom_price);
        if (yTopCoord === null || yBotCoord === null) continue;

        const rectTop = Math.min(yTopCoord, yBotCoord);
        const rectHeight = Math.max(6, Math.abs(yBotCoord - yTopCoord));
        const rectWidth = Math.max(16, xBoxEnd - xStart);

        // =========================================================================
        // HARDWARE CANVAS2D CLIPPING REGION:
        // บังคับคลิปเส้น 0/5 หลัก (สูงสุด <= 3 เส้นใกล้ราคาปัจจุบัน), โซนเก็บบอดี้ 50%-100%,
        // และซอก-ไส้-คู่ ให้อยู่เฉพาะข้างในอาณาเขตกล่องซิก [xStart .. xBoxEnd] เท่านั้น 100%!
        // =========================================================================
        ctx.save();
        ctx.beginPath();
        ctx.rect(xStart, rectTop, rectWidth, rectHeight);
        ctx.fillStyle = hexToRgba(sideHex, tfAlpha);
        ctx.fill();
        ctx.clip(); // <--- STRICT HARDWARE CLIPPING INSIDE ACTIVE-SIG BOX

        if (showBodyCollect) {
          this.drawBodyCollectAndZokSaiKoo(ctx, box, xStart, xBoxEnd, sideHex, cleanMode);
        }

        if (showGrid05InBox && !cleanMode) {
          this.drawClippedGrid05Lines(
            ctx,
            box,
            xStart,
            xBoxEnd,
            curPrice,
            layerColors.grid05,
            showSecondaryGrid05,
          );
        }

        ctx.restore();
        // ======================= END CLIPPING REGION =============================

        // วาดเส้นขอบกล่องซิกตามสี BUY (sigBuy) / SELL (sigSell) ชัดเจน ไม่ปนกัน!
        ctx.save();
        ctx.strokeStyle = hexToRgba(sideHex, 0.9);
        ctx.lineWidth = borderWidth;
        ctx.setLineDash(box.is_fake_sig ? [4, 4] : []);
        ctx.strokeRect(xStart, rectTop, rectWidth, rectHeight);

        // วาดเส้นจุดเช็คไร้ Overlap [R1] ประจำกล่องซิก
        if (showCheckpoints && Number.isFinite(box.checkpoint_price) && box.checkpoint_price > 0) {
          const yChk = this.series.priceToCoordinate(box.checkpoint_price);
          if (yChk !== null && yChk >= 4 && yChk <= mediaSize.height - 14) {
            const cpColor = layerColors.checkpoint || '#ff3b5c';
            ctx.beginPath();
            ctx.strokeStyle = cpColor;
            ctx.lineWidth = box.is_confirmed_checkpoint ? 2.0 : 1.4;
            ctx.setLineDash(box.is_confirmed_checkpoint ? [] : [5, 3]);
            ctx.moveTo(xStart, yChk);
            ctx.lineTo(xBoxEnd, yChk);
            ctx.stroke();

            const chkLabel = box.is_confirmed_checkpoint
              ? `จุดเช็ค ${box.tf} ${box.checkpoint_price.toFixed(2)}`
              : `คุ้มครอง PA ${box.tf} ${box.checkpoint_price.toFixed(2)}`;
            ctx.font = '600 10.5px "IBM Plex Sans Thai", "JetBrains Mono", sans-serif';
            const tw = ctx.measureText(chkLabel).width + 12;
            const pillX = Math.max(xStart + 6, xRightEdge - tw - 8);
            const placedChk = placer.place(pillX, yChk - 9, tw, 18, true);
            if (placedChk) {
              drawRoundedPill(
                ctx,
                placedChk.x,
                placedChk.y,
                placedChk.width,
                placedChk.height,
                4,
                'rgba(24, 9, 18, 0.92)',
                cpColor,
                1.1,
              );
              ctx.fillStyle = '#ffe4e6';
              ctx.textBaseline = 'middle';
              ctx.fillText(chkLabel, placedChk.x + 6, placedChk.y + placedChk.height / 2);
            }
          }
        }

        // ป้ายหัวกล่องวางชิดมุมบนซ้ายของกล่อง (เหนือขอบกล่องหรือชิดมุมบนซ้ายสุด ไม่ทับแท่งเทียน และซ่อนในโหมดสะอาด!)
        if (!cleanMode) {
          const badgeText = formatCompactBoxHeader(box);
          ctx.font = '600 10px "IBM Plex Sans Thai", "JetBrains Mono", sans-serif';
          const badgeW = Math.min(Math.max(120, rectWidth), ctx.measureText(badgeText).width + 14);
          if (rectHeight >= 18) {
            // วางชิดมุมบนซ้ายเหนือกรอบเล็กน้อย (rectTop - 19) เพื่อไม่ให้ไปทับแท่งเทียนข้างในกล่อง
            const desiredBadgeY = rectTop > 26 ? rectTop - 19 : rectTop + 3;
            const placed = placer.place(xStart + 2, desiredBadgeY, badgeW, 17, true);
            if (placed) {
              drawRoundedPill(
                ctx,
                placed.x,
                placed.y,
                placed.width,
                placed.height,
                4,
                'rgba(9, 14, 24, 0.92)',
                sideHex,
                1.1,
              );
              ctx.fillStyle = hexToRgba(sideHex, 0.98);
              ctx.textBaseline = 'middle';
              ctx.fillText(badgeText, placed.x + 7, placed.y + placed.height / 2);

              // จุดที่ 4: แสดงป้ายคำเตือนตำแหน่ง/สิ่งกีดขวางแยกจากการยืนยันไส้หลังซิกให้ชัดเจน (เช่น ผิดฝั่ง / ขวางแท่งเก่า / ซิกลอย)
              if (box.fake_reasons_th && box.fake_reasons_th.length > 0) {
                const shortWarns = box.fake_reasons_th.map((w) => {
                  if (w.includes('ผิดฝั่ง')) return 'ผิดฝั่ง';
                  if (w.includes('ก้อนสะสม')) return 'ขวางแท่งเก่า';
                  if (w.includes('ลอยกลางอากาศ')) return 'ซิกลอย';
                  if (w.includes('รอยืนยัน')) return 'รอยืนยันแนว';
                  if (w.includes('พักครึ่ง')) return 'สวนพัก 50%';
                  return w.slice(0, 14);
                });
                const warnTxt = `⚠ ${shortWarns.slice(0, 2).join(' · ')}`;
                ctx.font = '600 9.5px "IBM Plex Sans Thai", sans-serif';
                const ww = Math.round(ctx.measureText(warnTxt).width + 12);
                const placedWarn = placer.place(placed.x + placed.width + 6, placed.y, ww, 17, true);
                if (placedWarn) {
                  drawRoundedPill(
                    ctx,
                    placedWarn.x,
                    placedWarn.y,
                    placedWarn.width,
                    placedWarn.height,
                    4,
                    'rgba(69, 26, 3, 0.94)',
                    '#f59e0b',
                    1.05,
                  );
                  ctx.fillStyle = '#fde68a';
                  ctx.textBaseline = 'middle';
                  ctx.fillText(warnTxt, placedWarn.x + 6, placedWarn.y + placedWarn.height / 2);
                }
              }
            }
          }
        }

        ctx.restore();
      }
    });
  }

  private drawBodyCollectAndZokSaiKoo(
    ctx: CanvasRenderingContext2D,
    box: ActiveSigBoxDTO,
    xStart: number,
    xBoxEnd: number,
    sideHex: string,
    cleanMode: boolean,
  ): void {
    if (Number.isFinite(box.body_collect_top) && Number.isFinite(box.body_collect_bottom)) {
      const y1 = this.series.priceToCoordinate(box.body_collect_top);
      const y2 = this.series.priceToCoordinate(box.body_collect_bottom);
      if (y1 !== null && y2 !== null) {
        const top = Math.min(y1, y2);
        const h = Math.max(2, Math.abs(y2 - y1));
        ctx.fillStyle = hexToRgba(sideHex, 0.13);
        ctx.fillRect(xStart, top, xBoxEnd - xStart, h);
      }
    }

    if (cleanMode) return;

    const drawSubBand = (band: number[] | null, color: string, label: string) => {
      if (!band || band.length === 0) return;
      const px = band.length >= 2 ? (band[0] + band[1]) / 2 : band[0];
      const y = this.series.priceToCoordinate(px);
      if (y === null) return;
      ctx.save();
      ctx.beginPath();
      ctx.strokeStyle = color;
      ctx.lineWidth = 1.0;
      ctx.setLineDash([3, 4]);
      ctx.moveTo(xStart, y);
      ctx.lineTo(xBoxEnd, y);
      ctx.stroke();
      if (xBoxEnd - xStart > 130) {
        ctx.font = '500 9.5px "IBM Plex Sans Thai", sans-serif';
        ctx.fillStyle = color;
        ctx.textBaseline = 'bottom';
        ctx.fillText(`${label} ${px.toFixed(1)}`, xStart + 6, y - 2);
      }
      ctx.restore();
    };

    drawSubBand(box.zok_sai_koo_shallow, 'rgba(103, 232, 249, 0.8)', 'ซอกไส้คู่');
    drawSubBand(box.zok_sai_koo_deep, 'rgba(253, 224, 71, 0.75)', 'ซอกไส้คู่ลึก');
  }

  private drawClippedGrid05Lines(
    ctx: CanvasRenderingContext2D,
    box: ActiveSigBoxDTO,
    xStart: number,
    xBoxEnd: number,
    curPrice: number,
    grid05Color: string,
    showSecondaryGrid05: boolean,
  ): void {
    const lo = Math.min(box.box_bottom_price, box.box_top_price);
    const hi = Math.max(box.box_bottom_price, box.box_top_price);
    const refPx = curPrice > 0 ? curPrice : (lo + hi) / 2;

    const validPrimary = (box.grid05_primary || [])
      .filter((lv) => lv >= lo - 1e-6 && lv <= hi + 1e-6)
      .sort((a, b) => Math.abs(a - refPx) - Math.abs(b - refPx))
      .slice(0, 3);

    const primarySet = new Set<number>();
    for (const lv of validPrimary) {
      primarySet.add(Math.round(lv * 100));
      const y = this.series.priceToCoordinate(lv);
      if (y === null) continue;
      ctx.save();
      ctx.beginPath();
      ctx.strokeStyle = hexToRgba(grid05Color || '#f8fafc', 0.75);
      ctx.lineWidth = 1.1;
      ctx.setLineDash([5, 5]);
      ctx.moveTo(xStart, y);
      ctx.lineTo(xBoxEnd, y);
      ctx.stroke();

      if (xBoxEnd - xStart > 100) {
        ctx.font = '600 9.5px "JetBrains Mono", "IBM Plex Sans Thai", monospace';
        ctx.fillStyle = hexToRgba(grid05Color || '#f8fafc', 0.88);
        ctx.textBaseline = 'bottom';
        ctx.fillText(`0/5 (${lv.toFixed(0)})`, xStart + 6, y - 2);
      }
      ctx.restore();
    }

    if (showSecondaryGrid05) {
      const validSec = (box.grid05_secondary || [])
        .filter((lv) => lv >= lo - 1e-6 && lv <= hi + 1e-6 && !primarySet.has(Math.round(lv * 100)))
        .sort((a, b) => Math.abs(a - refPx) - Math.abs(b - refPx))
        .slice(0, 2);

      for (const lv of validSec) {
        const y = this.series.priceToCoordinate(lv);
        if (y === null) continue;
        ctx.save();
        ctx.beginPath();
        ctx.strokeStyle = hexToRgba(grid05Color || '#94a3b8', 0.3);
        ctx.lineWidth = 0.8;
        ctx.setLineDash([2, 5]);
        ctx.moveTo(xStart, y);
        ctx.lineTo(xBoxEnd, y);
        ctx.stroke();
        ctx.restore();
      }
    }
  }
}

class ActiveSigBoxPaneView implements IPrimitivePaneView {
  constructor(private readonly primitive: ActiveSigBoxPrimitive) {}

  zOrder(): PrimitivePaneViewZOrder {
    return 'bottom';
  }

  renderer(): IPrimitivePaneRenderer | null {
    return this.primitive.getRenderer();
  }
}

export class ActiveSigBoxPrimitive implements ISeriesPrimitive<Time> {
  private attachedParam: SeriesAttachedParameter<Time, SeriesType> | null = null;
  private readonly paneViewsArr: readonly IPrimitivePaneView[];
  private config: ActiveSigBoxRenderConfig = {
    boxes: [],
    barsTs: [],
    curPrice: 0,
    showGrid05InBox: true,
    showSecondaryGrid05: false,
    showBodyCollect: true,
    showCheckpoints: true,
    cleanMode: false,
    layerColors: DEFAULT_LAYER_COLORS,
  };

  constructor() {
    this.paneViewsArr = [new ActiveSigBoxPaneView(this)];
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

  setData(cfg: ActiveSigBoxRenderConfig): void {
    this.config = cfg;
    this.attachedParam?.requestUpdate();
  }

  getRenderer(): IPrimitivePaneRenderer | null {
    if (!this.attachedParam) return null;
    return new ActiveSigBoxRenderer(this.attachedParam.chart, this.attachedParam.series, this.config);
  }
}
