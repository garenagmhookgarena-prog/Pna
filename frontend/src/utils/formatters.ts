import { SymbolSpecs, TimeframeCode } from '../types/cockpit';

const ICT_OFFSET_SEC = 7 * 3600;

/**
 * แปลง Unix Epoch UTC+0 (จาก Exness MT5) เป็นสตริงเวลาไทย ICT (UTC+7)
 * กฎเหล็ก: ห้ามบวก +7 ชั่วโมงทับลงใน ts ที่ส่งให้เอนจินหรือข้อมูลแท่งดิบเด็ดขาด!
 * ใช้ฟังก์ชันนี้เฉพาะในชั้นแสดงผล (Display Formatter) เท่านั้น
 */
export function formatUtcToIct(tsUtcSec: number, dateOnly = false, withSeconds = false): string {
  if (!Number.isFinite(tsUtcSec) || tsUtcSec <= 0) return '-';
  const d = new Date((tsUtcSec + ICT_OFFSET_SEC) * 1000);
  const dd = String(d.getUTCDate()).padStart(2, '0');
  const mm = String(d.getUTCMonth() + 1).padStart(2, '0');
  const yy = String(d.getUTCFullYear()).slice(-2);
  if (dateOnly) {
    return `${dd}/${mm}/${yy}`;
  }
  const hh = String(d.getUTCHours()).padStart(2, '0');
  const mi = String(d.getUTCMinutes()).padStart(2, '0');
  if (withSeconds) {
    const ss = String(d.getUTCSeconds()).padStart(2, '0');
    return `${dd}/${mm} ${hh}:${mi}:${ss} ICT`;
  }
  return `${dd}/${mm} ${hh}:${mi}`;
}

export function formatIctClockOnly(tsUtcSec: number): string {
  if (!Number.isFinite(tsUtcSec) || tsUtcSec <= 0) return '--:--:-- ICT';
  const d = new Date((tsUtcSec + ICT_OFFSET_SEC) * 1000);
  const hh = String(d.getUTCHours()).padStart(2, '0');
  const mi = String(d.getUTCMinutes()).padStart(2, '0');
  const ss = String(d.getUTCSeconds()).padStart(2, '0');
  return `${hh}:${mi}:${ss} ICT`;
}

export function isDateOnlyTimeframe(tf: TimeframeCode): boolean {
  return tf === 'D1' || tf === 'W1' || tf === 'MN1';
}

/**
 * คำนวณเวลาที่เหลือจนกว่าจะปิดแท่งของไทม์เฟรมปัจจุบัน (รองรับครบทั้ง 10 TFs: M1..MN1 บน Exness UTC+0)
 * คืนค่า { remainSec, formatted, isClosingSoon } สำหรับแสดงป้าย "ปิดแท่ง M5 ใน 03:42"
 */
export function computeCandleCloseCountdown(
  tf: TimeframeCode,
  nowUtcSec: number,
  formingBarStartUtc?: number | null,
): { remainSec: number; formatted: string; isClosingSoon: boolean; uiTfLabel: string } {
  const uiTfLabel = tf === 'MN1' ? 'MN' : tf;
  const safeNow = Number.isFinite(nowUtcSec) && nowUtcSec > 0 ? Math.floor(nowUtcSec) : Math.floor(Date.now() / 1000);

  let nextCloseUtc = 0;
  if (tf === 'MN1') {
    const baseSec =
      formingBarStartUtc && formingBarStartUtc > 0 && formingBarStartUtc <= safeNow ? formingBarStartUtc : safeNow;
    const d = new Date(baseSec * 1000);
    const nextMonthUtcMs = Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + 1, 1, 0, 0, 0);
    nextCloseUtc = Math.floor(nextMonthUtcMs / 1000);
  } else if (tf === 'W1') {
    const weekSec = 604800;
    if (formingBarStartUtc && formingBarStartUtc > 0 && formingBarStartUtc <= safeNow) {
      nextCloseUtc = formingBarStartUtc + weekSec;
    } else {
      // Unix Epoch 1970-01-01 = วันพฤหัส; วันอาทิตย์ 00:00 UTC (เปิดสัปดาห์) = offset 3 วัน (259200 วินาที)
      const offset = 259200;
      const elapsedInWeek = (((safeNow - offset) % weekSec) + weekSec) % weekSec;
      nextCloseUtc = safeNow + (weekSec - elapsedInWeek);
    }
  } else {
    const secMap: Record<string, number> = {
      M1: 60,
      M5: 300,
      M15: 900,
      M30: 1800,
      H1: 3600,
      H4: 14400,
      H8: 28800,
      D1: 86400,
    };
    const period = secMap[tf] ?? 300;
    if (formingBarStartUtc && formingBarStartUtc > 0 && formingBarStartUtc <= safeNow && safeNow - formingBarStartUtc < period) {
      nextCloseUtc = formingBarStartUtc + period;
    } else {
      nextCloseUtc = (Math.floor(safeNow / period) + 1) * period;
    }
  }

  const remainSec = Math.max(0, nextCloseUtc - safeNow);
  let formatted = '00:00';
  if (remainSec >= 86400) {
    const days = Math.floor(remainSec / 86400);
    const hrs = Math.floor((remainSec % 86400) / 3600);
    const mins = Math.floor((remainSec % 3600) / 60);
    formatted = `${days}วัน ${String(hrs).padStart(2, '0')}:${String(mins).padStart(2, '0')}`;
  } else if (remainSec >= 3600) {
    const hrs = Math.floor(remainSec / 3600);
    const mins = Math.floor((remainSec % 3600) / 60);
    const secs = remainSec % 60;
    formatted = `${String(hrs).padStart(2, '0')}:${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
  } else {
    const mins = Math.floor(remainSec / 60);
    const secs = remainSec % 60;
    formatted = `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
  }

  const soonThreshold = tf === 'M1' ? 10 : tf === 'M5' ? 30 : 60;
  return {
    remainSec,
    formatted,
    isClosingSoon: remainSec <= soonThreshold,
    uiTfLabel,
  };
}

export function computeLotPreviewLocal(params: {
  equity: number;
  riskPct: number | null;
  customRiskUsd: number | null;
  entryPrice: number;
  slPrice: number;
  tpPrice: number;
  specs: SymbolSpecs;
}): {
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
} {
  const acct = Math.max(params.equity || 10000, 0);
  let rTarget = 0;
  let effPct = 1.0;
  if (params.customRiskUsd !== null && params.customRiskUsd > 0) {
    rTarget = params.customRiskUsd;
    effPct = acct > 0 ? (rTarget / acct) * 100 : 0;
  } else {
    effPct = Math.max(params.riskPct ?? 1.0, 0.01);
    rTarget = acct * (effPct / 100.0);
  }

  const tickSize = Math.max(params.specs.trade_tick_size ?? params.specs.tick_size ?? 0.01, 1e-9);
  const tickValue = Math.max(params.specs.trade_tick_value ?? params.specs.tick_value ?? 1.0, 1e-9);
  const vStep = Math.max(params.specs.volume_step || 0.01, 1e-6);
  const vMin = Math.max(params.specs.volume_min || 0.01, vStep);
  const vMax = Math.max(params.specs.volume_max || 100.0, vMin);

  const slDistUsd = Math.abs(params.entryPrice - params.slPrice);
  const slPts = Math.round(slDistUsd * 100);
  const tpDistUsd = Math.abs(params.tpPrice - params.entryPrice);
  const tpPts = Math.round(tpDistUsd * 100);

  if (!Number.isFinite(slDistUsd) || slDistUsd < tickSize) {
    return {
      ok: false,
      error_th: 'กรุณาวางเส้น SL ให้ห่างจากราคาเข้า',
      lot: vMin,
      raw_lot: 0,
      risk_target_usd: Number(rTarget.toFixed(2)),
      actual_risk_usd: 0,
      actual_risk_pct: 0,
      sl_dist_usd: 0,
      sl_pts_maepla: 0,
      tp_dist_usd: Number(tpDistUsd.toFixed(2)),
      tp_pts_maepla: tpPts,
      tp_profit_usd: 0,
      rr_ratio: 0,
      min_lot_exceeds_risk: false,
      warning_th: '',
    };
  }

  const lossPerLot = (slDistUsd / tickSize) * tickValue;
  const rawLot = rTarget / Math.max(lossPerLot, 1e-9);
  const floored = Math.floor(rawLot / vStep) * vStep;
  const clamped = Math.max(vMin, Math.min(vMax, floored));
  const finalLot = Number(clamped.toFixed(2));

  const actualRiskUsd = Number((finalLot * lossPerLot).toFixed(2));
  const actualRiskPct = acct > 0 ? Number(((actualRiskUsd / acct) * 100).toFixed(2)) : 0;
  const minExceeds = rawLot < vMin;
  const warningTh = minExceeds
    ? `⚠️ ต่ำสุด ${vMin.toFixed(2)} Lot จะเสี่ยงจริง -$${actualRiskUsd.toFixed(2)} (${actualRiskPct.toFixed(2)}% เกินเป้า ${effPct.toFixed(2)}% ที่ตั้งไว้!)`
    : '';

  const tpProfitUsd = Number((finalLot * ((tpDistUsd / tickSize) * tickValue)).toFixed(2));
  const rrRatio = slDistUsd > 0 ? Number((tpDistUsd / slDistUsd).toFixed(2)) : 0;

  return {
    ok: true,
    error_th: '',
    lot: finalLot,
    raw_lot: Number(rawLot.toFixed(4)),
    risk_target_usd: Number(rTarget.toFixed(2)),
    actual_risk_usd: actualRiskUsd,
    actual_risk_pct: actualRiskPct,
    sl_dist_usd: Number(slDistUsd.toFixed(2)),
    sl_pts_maepla: slPts,
    tp_dist_usd: Number(tpDistUsd.toFixed(2)),
    tp_pts_maepla: tpPts,
    tp_profit_usd: tpProfitUsd,
    rr_ratio: rrRatio,
    min_lot_exceeds_risk: minExceeds,
    warning_th: warningTh,
  };
}
