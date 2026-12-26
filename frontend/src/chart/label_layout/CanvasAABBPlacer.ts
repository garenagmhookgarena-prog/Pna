/**
 * CanvasAABBPlacer — อัลกอริทึมจัดเรียงป้ายภาษาไทยบน HTML5 Canvas2D ไม่ให้ชนทับกัน
 * รองรับการขยับหลบแนวตั้ง (Nudge Up/Down) แบบลำดับความสำคัญ (Priority-First) ใน O(N)
 */
export interface RectAABB {
  x: number;
  y: number;
  width: number;
  height: number;
}

export class CanvasAABBPlacer {
  private placed: RectAABB[] = [];
  private minY: number;
  private maxY: number;
  private readonly topMargin: number;
  private readonly bottomMargin: number;
  private readonly pad: number;

  constructor(canvasHeight: number, paddingPx = 4, topMargin = 8, bottomMargin = 24) {
    this.topMargin = topMargin;
    this.bottomMargin = bottomMargin;
    this.minY = topMargin;
    this.maxY = Math.max(topMargin + 40, canvasHeight - bottomMargin);
    this.pad = paddingPx;
  }

  reset(canvasHeight?: number): void {
    this.placed.length = 0;
    if (canvasHeight !== undefined && canvasHeight > 0) {
      this.minY = this.topMargin;
      this.maxY = Math.max(this.topMargin + 40, canvasHeight - this.bottomMargin);
    }
  }

  private intersects(a: RectAABB, b: RectAABB): boolean {
    return !(
      a.x + a.width + this.pad < b.x ||
      b.x + b.width + this.pad < a.x ||
      a.y + a.height + this.pad < b.y ||
      b.y + b.height + this.pad < a.y
    );
  }

  private hasCollision(cand: RectAABB): boolean {
    for (let i = 0; i < this.placed.length; i++) {
      if (this.intersects(cand, this.placed[i])) return true;
    }
    return false;
  }

  /**
   * คำนวณตำแหน่ง Y ที่ไม่ชนกับป้ายที่วางไปก่อนหน้า
   * คืนค่า null หากพื้นที่แน่นเกินไปและ allowDropWhenCrowded = true
   */
  place(x: number, desiredY: number, width: number, height: number, allowDropWhenCrowded = false): RectAABB | null {
    const clampedY = Math.max(this.minY, Math.min(this.maxY - height, desiredY));
    const base: RectAABB = { x, y: clampedY, width, height };
    if (!this.hasCollision(base)) {
      this.placed.push(base);
      return base;
    }

    // จำกัดระยะหลบสูงสุดไม่เกิน 1 ขั้น (~22px) เพื่อไม่ให้ป้ายลอยหลุดห่างจากเส้นราคาจริงเวลาซูมออกไกล!
    const step = Math.max(14, Math.ceil(height + this.pad));
    for (let k = 1; k <= 1; k++) {
      const upY = clampedY - k * step;
      if (upY >= this.minY) {
        const upCand: RectAABB = { x, y: upY, width, height };
        if (!this.hasCollision(upCand)) {
          this.placed.push(upCand);
          return upCand;
        }
      }
      const downY = clampedY + k * step;
      if (downY + height <= this.maxY) {
        const downCand: RectAABB = { x, y: downY, width, height };
        if (!this.hasCollision(downCand)) {
          this.placed.push(downCand);
          return downCand;
        }
      }
    }

    if (allowDropWhenCrowded) {
      return null;
    }
    this.placed.push(base);
    return base;
  }
}

/**
 * แปลงเวลา Unix Epoch UTC+0 ให้เป็นพิกัดแกน X บนกราฟของไทม์เฟรมปัจจุบัน (รองรับครบ M1..MN1)
 * ใช้ Binary Search หาแท่งแรกที่ bar.time >= targetTsUtc (หรือแท่งซ้ายสุดหากอยู่นอกช่วง)
 */
export function resolveTimeCoordinate(
  timeScale: { timeToCoordinate: (t: never) => number | null; logicalToCoordinate: (l: never) => number | null },
  barsTs: readonly number[],
  targetTsUtc: number,
): number | null {
  if (!barsTs || barsTs.length === 0) return null;

  const direct = timeScale.timeToCoordinate(targetTsUtc as never);
  if (direct !== null) return direct;

  if (targetTsUtc <= barsTs[0]) {
    const c0 = timeScale.timeToCoordinate(barsTs[0] as never);
    return c0 !== null ? c0 : 0;
  }

  const lastIdx = barsTs.length - 1;
  if (targetTsUtc >= barsTs[lastIdx]) {
    const cLast = timeScale.timeToCoordinate(barsTs[lastIdx] as never);
    if (cLast !== null) return cLast;
    return timeScale.logicalToCoordinate(lastIdx as never);
  }

  let lo = 0;
  let hi = lastIdx;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (barsTs[mid] < targetTsUtc) {
      lo = mid + 1;
    } else {
      hi = mid;
    }
  }

  const snappedTs = barsTs[lo];
  const coord = timeScale.timeToCoordinate(snappedTs as never);
  if (coord !== null) return coord;
  return timeScale.logicalToCoordinate(lo as never);
}

export function drawRoundedPill(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  w: number,
  h: number,
  radius: number,
  fillStyle: string,
  strokeStyle?: string,
  lineWidth = 1,
): void {
  const r = Math.min(radius, w / 2, h / 2);
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + w, y, x + w, y + h, r);
  ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r);
  ctx.arcTo(x, y, x + w, y, r);
  ctx.closePath();
  ctx.fillStyle = fillStyle;
  ctx.fill();
  if (strokeStyle) {
    ctx.strokeStyle = strokeStyle;
    ctx.lineWidth = lineWidth;
    ctx.stroke();
  }
}

export function hexToRgba(hex: string, alpha: number): string {
  const clean = String(hex || '#38bdf8').replace('#', '').trim();
  if (clean.length === 3) {
    const r = parseInt(clean[0] + clean[0], 16);
    const g = parseInt(clean[1] + clean[1], 16);
    const b = parseInt(clean[2] + clean[2], 16);
    return `rgba(${r}, ${g}, ${b}, ${alpha})`;
  }
  if (clean.length >= 6) {
    const r = parseInt(clean.slice(0, 2), 16);
    const g = parseInt(clean.slice(2, 4), 16);
    const b = parseInt(clean.slice(4, 6), 16);
    if (Number.isFinite(r) && Number.isFinite(g) && Number.isFinite(b)) {
      return `rgba(${r}, ${g}, ${b}, ${alpha})`;
    }
  }
  return `rgba(56, 189, 248, ${alpha})`;
}
