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
import { D07FrameDTO, DEFAULT_LAYER_COLORS, LayerColors, StructuralFrameItemDTO, SwBoxItemDTO } from '../../types/cockpit';
import { CanvasAABBPlacer, drawRoundedPill, hexToRgba, resolveTimeCoordinate } from '../label_layout/CanvasAABBPlacer';

export interface StructuralFramesRenderConfig {
  frames: StructuralFrameItemDTO[];
  swBoxes: SwBoxItemDTO[];
  d07Frames: D07FrameDTO[];
  barsTs: number[];
  curPrice: number;
  showAth: boolean;
  showTouchLines: boolean;
  showD07: boolean;
  showSwBoxes: boolean;
  showCheckpoints: boolean;
  cleanMode?: boolean;
  layerColors?: LayerColors;
  sharedPlacer?: CanvasAABBPlacer;
  collisionTargetPrices?: number[];
}

function dedupeCloseLevels(
  candidates: StructuralFrameItemDTO[],
  curPrice: number,
  minSpacingUsd = 1.0,
): StructuralFrameItemDTO[] {
  if (!candidates || candidates.length === 0) return [];
  const ref = curPrice > 0 ? curPrice : candidates[0].price;
  const sorted = [...candidates]
    .filter((c) => Number.isFinite(c.price) && c.price > 0)
    .sort((a, b) => Math.abs(a.price - ref) - Math.abs(b.price - ref));

  const out: StructuralFrameItemDTO[] = [];
  for (const item of sorted) {
    if (out.some((d) => Math.abs(d.price - item.price) < minSpacingUsd)) continue;
    out.push(item);
  }
  return out;
}

function selectNearestCleanLevels(
  candidates: StructuralFrameItemDTO[],
  curPrice: number,
  maxAbove: number,
  maxBelow: number,
  maxDistUsd: number,
  minSpacingUsd: number,
): StructuralFrameItemDTO[] {
  const deduped = dedupeCloseLevels(candidates, curPrice, minSpacingUsd).filter(
    (c) => Math.abs(c.price - curPrice) <= maxDistUsd,
  );
  const above = deduped
    .filter((c) => c.price >= curPrice)
    .sort((a, b) => a.price - b.price)
    .slice(0, maxAbove);

  const below = deduped
    .filter((c) => c.price < curPrice)
    .sort((a, b) => b.price - a.price)
    .slice(0, maxBelow);

  return [...above, ...below];
}

class StructuralFramesRenderer implements IPrimitivePaneRenderer {
  constructor(
    private readonly chart: IChartApiBase<Time>,
    private readonly series: ISeriesApi<SeriesType, Time>,
    private readonly cfg: StructuralFramesRenderConfig,
  ) {}

  draw(target: CanvasRenderingTarget2D): void {
    const {
      frames,
      swBoxes,
      d07Frames,
      barsTs,
      curPrice,
      cleanMode = false,
      layerColors = DEFAULT_LAYER_COLORS,
      sharedPlacer,
    } = this.cfg;
    if (barsTs.length === 0) return;

    target.useMediaCoordinateSpace(({ context: ctx, mediaSize }) => {
      const timeScale = this.chart.timeScale();
      const xRight = mediaSize.width;
      const lastBarCoord = resolveTimeCoordinate(timeScale as never, barsTs, barsTs[barsTs.length - 1]);
      const lastBarX = lastBarCoord !== null ? lastBarCoord : xRight - 48;
      // ขอบขวาสูงสุดของกรอบ SW ต้องไม่ลากทะลุไปสุดขอบขวาของจอ!
      const maxSwEndX = Math.min(xRight - 8, lastBarX + 24);

      const placer = sharedPlacer ?? new CanvasAABBPlacer(mediaSize.height, 4, 8, 24);

      // 1) กล่องไซด์เวย์ SW (จบเฉพาะช่วงที่เกิดไซด์เวย์จริง end_ts_utc หรือ maxSwEndX — ห้ามลากทะลุขวาสุดจอ!)
      if (this.cfg.showSwBoxes && !cleanMode && Array.isArray(swBoxes)) {
        const activeSw = swBoxes.slice(0, 2);
        for (const sw of activeSw) {
          const bLo = Number(sw.body_lo);
          const bHi = Number(sw.body_hi);
          if (!Number.isFinite(bLo) || !Number.isFinite(bHi) || bHi <= bLo) continue;

          const startTs = sw.start_ts_utc ?? sw.created_ts_utc;
          const x1Raw = startTs ? resolveTimeCoordinate(timeScale as never, barsTs, startTs) : null;
          const x1 = Math.max(0, x1Raw ?? Math.max(0, lastBarX - 180));

          let x2 = maxSwEndX;
          if (sw.end_ts_utc && sw.end_ts_utc > 0) {
            const x2Raw = resolveTimeCoordinate(timeScale as never, barsTs, sw.end_ts_utc);
            if (x2Raw !== null) {
              x2 = Math.min(maxSwEndX, Math.max(x1 + 24, x2Raw));
            }
          }
          if (x2 <= x1 + 12) continue;

          const yBodyTop = this.series.priceToCoordinate(bHi);
          const yBodyBot = this.series.priceToCoordinate(bLo);
          if (yBodyTop === null || yBodyBot === null) continue;

          const top = Math.min(yBodyTop, yBodyBot);
          const height = Math.max(6, Math.abs(yBodyBot - yBodyTop));
          const width = Math.max(16, x2 - x1);

          const swColor = layerColors.swBox || '#d6d3d1';
          const swNoTradeColor = layerColors.swNoTrade || '#ef4444';

          ctx.save();
          ctx.fillStyle = hexToRgba(swColor, 0.04);
          ctx.fillRect(x1, top, width, height);
          ctx.strokeStyle = hexToRgba(swColor, 0.65);
          ctx.lineWidth = 1.15;
          ctx.setLineDash([4, 3]);
          ctx.strokeRect(x1, top, width, height);

          // โซนกลางห้ามเทรด 20%–80%
          const midLo = sw.no_trade_lo ?? sw.no_trade_20 ?? bLo + 0.2 * (bHi - bLo);
          const midHi = sw.no_trade_hi ?? sw.no_trade_80 ?? bLo + 0.8 * (bHi - bLo);
          const yMidTop = this.series.priceToCoordinate(midHi);
          const yMidBot = this.series.priceToCoordinate(midLo);
          if (yMidTop !== null && yMidBot !== null) {
            const mTop = Math.min(yMidTop, yMidBot);
            const mH = Math.max(4, Math.abs(yMidBot - yMidTop));
            ctx.fillStyle = hexToRgba(swNoTradeColor, 0.09);
            ctx.fillRect(x1, mTop, width, mH);

            if (width > 120 && mH > 18) {
              ctx.font = '500 9.5px "IBM Plex Sans Thai", sans-serif';
              ctx.fillStyle = hexToRgba(swNoTradeColor, 0.82);
              ctx.textBaseline = 'middle';
              ctx.fillText(`กลาง SW ${sw.tf || ''} (งดเข้า)`, x1 + 6, mTop + mH / 2);
            }
          }
          ctx.restore();
        }
      }

      // 2) แยกหมวดหมู่เส้นจาก frames
      const athCandidates: StructuralFrameItemDTO[] = [];
      const touchMajorCandidates: StructuralFrameItemDTO[] = [];
      const touchMinorCandidates: StructuralFrameItemDTO[] = [];
      const checkpointCandidates: StructuralFrameItemDTO[] = [];

      for (const item of frames || []) {
        const role = String(item.role || '').toUpperCase();
        const tfUp = String(item.tf || '').toUpperCase();
        if (role.includes('ATH') || tfUp === 'ATH') {
          athCandidates.push(item);
        } else if (role.includes('CHECKPOINT') || role.includes('ROLE_1')) {
          checkpointCandidates.push(item);
        } else if (role.includes('TOUCH') || role.includes('ROLE_4')) {
          if (tfUp === 'W1' || tfUp === 'D1' || tfUp === 'MN1' || tfUp === 'MN') {
            touchMajorCandidates.push(item);
          } else {
            touchMinorCandidates.push(item);
          }
        }
      }

      // (ก) เส้น ATH: โหมดปกติแสดงครบทุกเส้นที่ Engine ส่งมา (ตัดซ้ำ < $1.0) เพื่อให้ซูมดูภาพใหญ่ H4/D1/W1 เห็นครบ 100%!
      // เฉพาะตอนเปิด "✨ โหมดสะอาด" เท่านั้นจึงลดเหลือเฉพาะเส้นใกล้ราคาปัจจุบัน
      const targetPrices = this.cfg.collisionTargetPrices || [];
      const isTargetedPrice = (px: number): boolean =>
        targetPrices.some((tp) => Math.abs(tp - px) <= 2.2);

      if (this.cfg.showAth) {
        const athColor = layerColors.ath || '#facc15';
        const athList = cleanMode
          ? selectNearestCleanLevels(athCandidates, curPrice, 2, 2, 80.0, 1.0)
          : dedupeCloseLevels(athCandidates, curPrice, 1.0);

        for (const item of athList) {
          const y = this.series.priceToCoordinate(item.price);
          if (y === null || y < 4 || y > mediaSize.height - 14) continue;
          const hitTarget = isTargetedPrice(item.price);
          const lineClr = hitTarget ? '#ff7a00' : athColor;

          ctx.save();
          ctx.beginPath();
          ctx.strokeStyle = lineClr;
          ctx.lineWidth = hitTarget ? 2.8 : 1.8;
          ctx.setLineDash(hitTarget ? [] : [8, 4]);
          ctx.moveTo(0, Math.round(y));
          ctx.lineTo(xRight, Math.round(y));
          ctx.stroke();

          const stamp = Number(item.meta?.stamp_count ?? 0);
          const baseTag = stamp > 0 ? `ATH ${item.price.toFixed(2)} (${stamp}x)` : `ATH ${item.price.toFixed(2)}`;
          const shortTag = hitTarget ? `🎯 เป้าชน ${baseTag}` : baseTag;
          ctx.font = '600 10.5px "JetBrains Mono", "IBM Plex Sans Thai", sans-serif';
          const tw = Math.round(ctx.measureText(shortTag).width + 12);
          const placed = placer.place(Math.max(10, xRight - tw - 8), Math.round(y - 9), tw, 18, !hitTarget);
          if (placed) {
            drawRoundedPill(
              ctx,
              placed.x,
              placed.y,
              placed.width,
              placed.height,
              4,
              hitTarget ? 'rgba(124, 45, 18, 0.96)' : 'rgba(20, 16, 6, 0.93)',
              lineClr,
              hitTarget ? 1.6 : 1.1,
            );
            ctx.fillStyle = hitTarget ? '#fef08a' : athColor;
            ctx.textBaseline = 'middle';
            ctx.fillText(shortTag, placed.x + 6, placed.y + placed.height / 2);
          }
          ctx.restore();
        }
      }

      // (ข) เส้นจุดเช็คไร้ Overlap ที่ไม่ได้อยู่ในกล่องซิก
      if (this.cfg.showCheckpoints) {
        const cpColor = layerColors.checkpoint || '#ff3b5c';
        const cpList = cleanMode
          ? selectNearestCleanLevels(checkpointCandidates, curPrice, 1, 1, 60.0, 1.0)
          : dedupeCloseLevels(checkpointCandidates, curPrice, 1.0);

        for (const item of cpList) {
          const y = this.series.priceToCoordinate(item.price);
          if (y === null || y < 4 || y > mediaSize.height - 14) continue;
          const xStartRaw = item.start_ts_utc
            ? resolveTimeCoordinate(timeScale as never, barsTs, item.start_ts_utc)
            : 0;
          const xStart = Math.max(0, xStartRaw ?? 0);

          ctx.save();
          ctx.beginPath();
          ctx.strokeStyle = cpColor;
          ctx.lineWidth = 1.9;
          ctx.setLineDash([]);
          ctx.moveTo(xStart, Math.round(y));
          ctx.lineTo(xRight, Math.round(y));
          ctx.stroke();

          const shortTag = `จุดเช็ค ${item.tf} ${item.price.toFixed(2)}`;
          ctx.font = '600 10px "IBM Plex Sans Thai", "JetBrains Mono", sans-serif';
          const tw = Math.round(ctx.measureText(shortTag).width + 12);
          const placed = placer.place(Math.max(10, xRight - tw - 8), Math.round(y - 9), tw, 17, true);
          if (placed) {
            drawRoundedPill(ctx, placed.x, placed.y, placed.width, placed.height, 4, 'rgba(30, 8, 18, 0.92)', cpColor, 1.0);
            ctx.fillStyle = '#ffe4e6';
            ctx.textBaseline = 'middle';
            ctx.fillText(shortTag, placed.x + 6, placed.y + placed.height / 2);
          }
          ctx.restore();
        }
      }

      // (ค) เส้น Touch-Line (D1/W1/H4/H1): โหมดปกติแสดงครบทุกเส้นที่ Engine ส่งมา (ตัดซ้ำ < $1.0) ไม่ตัดทิ้งเหลือ 4 เส้น!
      // ใช้ CanvasAABBPlacer กันเฉพาะป้ายไม่ให้ซ้อนกัน (หากป้ายบริเวณไหนแน่นเกินไป เส้นยังแสดงครบแต่ซ่อนเฉพาะป้ายที่เบียด)
      if (this.cfg.showTouchLines && !cleanMode) {
        const majorAll = dedupeCloseLevels(touchMajorCandidates, curPrice, 1.0);
        const minorAll = dedupeCloseLevels(
          touchMinorCandidates.filter((m) => !majorAll.some((mj) => Math.abs(mj.price - m.price) < 1.0)),
          curPrice,
          1.0,
        );

        for (const item of [...majorAll, ...minorAll]) {
          const y = this.series.priceToCoordinate(item.price);
          if (y === null || y < 4 || y > mediaSize.height - 14) continue;

          const isMajor = item.tf === 'W1' || item.tf === 'D1' || item.tf === 'MN1' || item.tf === 'MN';
          const isH4 = item.tf === 'H4';
          const isSummoned = Boolean(item.meta?.summoned_by_target);
          const hitTarget = isSummoned || isTargetedPrice(item.price);
          const stroke = hitTarget
            ? '#ff7a00'
            : isMajor
              ? layerColors.touchMajor || '#f472b6'
              : isH4
                ? '#38bdf8'
                : hexToRgba(layerColors.touchMinor || '#cbd5e1', 0.65);
          const textClr = hitTarget
            ? '#fde68a'
            : isMajor
              ? layerColors.touchMajor || '#f472b6'
              : isH4
                ? '#7dd3fc'
                : layerColors.touchMinor || '#cbd5e1';
          const shortTag = isSummoned
            ? `🎯 ไส้ H1 ติดเป้า ${item.price.toFixed(2)}`
            : hitTarget
              ? `🎯 เป้าชน ${item.tf} ${item.price.toFixed(2)}`
              : isMajor
                ? `ปลายไส้ ${item.tf} ${item.price.toFixed(2)}`
                : `แนวสัมผัส ${item.tf} ${item.price.toFixed(2)}`;

          ctx.save();
          ctx.beginPath();
          ctx.strokeStyle = stroke;
          ctx.lineWidth = hitTarget ? 2.4 : isMajor ? 1.45 : isH4 ? 1.3 : 0.95;
          ctx.setLineDash(hitTarget ? [] : isMajor ? [6, 4] : isH4 ? [5, 3] : [2, 4]);
          ctx.moveTo(0, Math.round(y));
          ctx.lineTo(xRight, Math.round(y));
          ctx.stroke();

          ctx.font = '500 10px "IBM Plex Sans Thai", "JetBrains Mono", sans-serif';
          const tw = Math.round(ctx.measureText(shortTag).width + 12);
          const placed = placer.place(Math.max(10, xRight - tw - 8), Math.round(y - 8), tw, 17, true);
          if (placed) {
            drawRoundedPill(ctx, placed.x, placed.y, placed.width, placed.height, 4, 'rgba(12, 18, 30, 0.90)', stroke, 0.9);
            ctx.fillStyle = textClr;
            ctx.textBaseline = 'middle';
            ctx.fillText(shortTag, placed.x + 6, placed.y + placed.height / 2);
          }
          ctx.restore();
        }
      }

      // 3) กรอบวัน D07 (07:00 ±$5.00): แสดงเสมอเมื่อเปิดสวิตช์ showD07 (ไม่ซ่อนใน Clean Mode และไม่ตัดทิ้งเมื่อห่างราคา!)
      if (this.cfg.showD07 && Array.isArray(d07Frames) && d07Frames.length > 0) {
        const d07Color = layerColors.d07 || '#fb923c';
        for (const d07 of d07Frames.slice(-1)) {
          const isMorning = Boolean(d07.is_morning_solid ?? d07.is_morning_session ?? false);
          const hiPx = Number(d07.hi_px ?? d07.hi ?? 0);
          const midPx = Number(d07.mid_px ?? d07.mid ?? 0);
          const loPx = Number(d07.lo_px ?? d07.lo ?? 0);
          if (midPx <= 0) continue;

          const xStartRaw = d07.day_start_ts_utc
            ? resolveTimeCoordinate(timeScale as never, barsTs, d07.day_start_ts_utc)
            : null;
          const xStart = Math.max(0, xStartRaw ?? Math.round(xRight * 0.15));
          const xEnd = Math.min(xRight - 8, lastBarX + 36);
          const spanW = Math.max(36, xEnd - xStart);

          // แถบสีส้มทองชัดเจน คลุมกรอบวัน D07 [loPx .. hiPx] ให้มองเห็นอาณาเขตกรอบวันทันที
          const yHi = this.series.priceToCoordinate(hiPx);
          const yLo = this.series.priceToCoordinate(loPx);
          if (yHi !== null && yLo !== null) {
            const bandTop = Math.min(yHi, yLo);
            const bandH = Math.max(6, Math.abs(yLo - yHi));
            ctx.save();
            ctx.fillStyle = hexToRgba(d07Color, isMorning ? 0.17 : 0.12);
            ctx.fillRect(xStart, bandTop, spanW, bandH);
            ctx.strokeStyle = hexToRgba(d07Color, 0.85);
            ctx.lineWidth = 1.25;
            ctx.strokeRect(xStart, bandTop, spanW, bandH);
            ctx.restore();
          }

          const lines: Array<{ px: number; isMid: boolean }> = [
            { px: hiPx, isMid: false },
            { px: midPx, isMid: true },
            { px: loPx, isMid: false },
          ];

          for (const lv of lines) {
            const y = this.series.priceToCoordinate(lv.px);
            if (y === null || y < 4 || y > mediaSize.height - 12) continue;
            ctx.save();
            ctx.beginPath();
            ctx.strokeStyle = hexToRgba(d07Color, lv.isMid ? 0.96 : 0.80);
            ctx.lineWidth = lv.isMid ? 1.8 : 1.2;
            ctx.setLineDash(lv.isMid ? (isMorning ? [] : [7, 4]) : [4, 4]);
            ctx.moveTo(xStart, Math.round(y));
            ctx.lineTo(xStart + spanW, Math.round(y));
            ctx.stroke();

            if (lv.isMid) {
              const tag = `กรอบวัน D07 (${loPx.toFixed(0)}–${hiPx.toFixed(0)})`;
              ctx.font = '700 10.5px "IBM Plex Sans Thai", "JetBrains Mono", sans-serif';
              const tw = Math.round(ctx.measureText(tag).width + 14);
              // วางป้ายชิดขอบซ้ายของกรอบวัน D07 และห้ามถูกซ่อน (allowDropWhenCrowded = false) เพื่อไม่ให้ชนป้าย ATH/Touch ด้านขวา!
              const pillX = Math.max(8, Math.min(xStart + 8, xRight - tw - 120));
              const placed = placer.place(pillX, Math.round(y - 9), tw, 19, false);
              if (placed) {
                drawRoundedPill(ctx, placed.x, placed.y, placed.width, placed.height, 4, 'rgba(67, 20, 7, 0.95)', d07Color, 1.3);
                ctx.fillStyle = '#ffedd5';
                ctx.textBaseline = 'middle';
                ctx.fillText(tag, placed.x + 7, placed.y + placed.height / 2);
              }
            }
            ctx.restore();
          }
        }
      }
    });
  }
}

class StructuralFramesPaneView implements IPrimitivePaneView {
  constructor(private readonly primitive: StructuralFramesPrimitive) {}

  zOrder(): PrimitivePaneViewZOrder {
    return 'normal';
  }

  renderer(): IPrimitivePaneRenderer | null {
    return this.primitive.getRenderer();
  }
}

export class StructuralFramesPrimitive implements ISeriesPrimitive<Time> {
  private attachedParam: SeriesAttachedParameter<Time, SeriesType> | null = null;
  private readonly paneViewsArr: readonly IPrimitivePaneView[];
  private config: StructuralFramesRenderConfig = {
    frames: [],
    swBoxes: [],
    d07Frames: [],
    barsTs: [],
    curPrice: 0,
    showAth: true,
    showTouchLines: true,
    showD07: true,
    showSwBoxes: true,
    showCheckpoints: true,
    cleanMode: false,
    layerColors: DEFAULT_LAYER_COLORS,
  };

  constructor() {
    this.paneViewsArr = [new StructuralFramesPaneView(this)];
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

  setData(cfg: StructuralFramesRenderConfig): void {
    this.config = cfg;
    this.attachedParam?.requestUpdate();
  }

  getRenderer(): IPrimitivePaneRenderer | null {
    if (!this.attachedParam) return null;
    return new StructuralFramesRenderer(this.attachedParam.chart, this.attachedParam.series, this.config);
  }
}
