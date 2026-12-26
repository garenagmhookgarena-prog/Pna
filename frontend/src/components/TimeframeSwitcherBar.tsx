import React, { useEffect, useState } from 'react';
import { Activity, RefreshCw, ShieldCheck, Timer, Wifi, WifiOff } from 'lucide-react';
import { ALL_TIMEFRAME_METAS, TimeframeCode } from '../types/cockpit';
import { useCockpitStore } from '../store/useCockpitStore';
import { computeCandleCloseCountdown, formatIctClockOnly } from '../utils/formatters';

export const TimeframeSwitcherBar: React.FC = () => {
  const symbol = useCockpitStore((s) => s.symbol);
  const mode = useCockpitStore((s) => s.mode);
  const activeViewTf = useCockpitStore((s) => s.activeViewTf);
  const bid = useCockpitStore((s) => s.bid);
  const ask = useCockpitStore((s) => s.ask);
  const spreadPts = useCockpitStore((s) => s.spreadPts);
  const serverTsUtc = useCockpitStore((s) => s.serverTsUtc);
  const formingBar = useCockpitStore((s) => s.formingBar);
  const account = useCockpitStore((s) => s.account);
  const health = useCockpitStore((s) => s.health);
  const switchTimeframe = useCockpitStore((s) => s.switchTimeframe);
  const switchTradingMode = useCockpitStore((s) => s.switchTradingMode);
  const connectWebSocket = useCockpitStore((s) => s.connectWebSocket);

  // นาฬิกานับถอยหลังสดทุก 1 วินาที (ซิงก์ offset กับเวลาเซิร์ฟเวอร์ Exness UTC+0 ในโหมด LIVE)
  const [nowSec, setNowSec] = useState<number>(() => Math.floor(Date.now() / 1000));
  const [lastSyncPair, setLastSyncPair] = useState<{ srv: number; loc: number }>(() => ({
    srv: serverTsUtc,
    loc: Math.floor(Date.now() / 1000),
  }));

  useEffect(() => {
    setLastSyncPair({ srv: serverTsUtc, loc: Math.floor(Date.now() / 1000) });
  }, [serverTsUtc]);

  useEffect(() => {
    const id = window.setInterval(() => {
      setNowSec(Math.floor(Date.now() / 1000));
    }, 1000);
    return () => window.clearInterval(id);
  }, []);

  const effectiveUtcSec =
    mode === 'SIM'
      ? serverTsUtc
      : lastSyncPair.srv > 0
        ? lastSyncPair.srv + Math.max(0, nowSec - lastSyncPair.loc)
        : nowSec;

  const countdown = computeCandleCloseCountdown(activeViewTf, effectiveUtcSec, formingBar?.time ?? null);

  // คีย์ลัด 1..0 สำหรับสลับไทม์เฟรมทั้ง 10 ระดับทันที (เมื่อไม่ได้พิมพ์ในช่อง input)
  useEffect(() => {
    const onKeyDown = (ev: KeyboardEvent) => {
      const tag = (ev.target as HTMLElement | null)?.tagName?.toLowerCase();
      if (tag === 'input' || tag === 'textarea' || tag === 'select' || ev.ctrlKey || ev.altKey || ev.metaKey) {
        return;
      }
      const found = ALL_TIMEFRAME_METAS.find((m) => m.hotkey === ev.key);
      if (found) {
        ev.preventDefault();
        void switchTimeframe(found.code);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [switchTimeframe]);

  const handleSelectTf = (tf: TimeframeCode) => {
    void switchTimeframe(tf);
  };

  return (
    <header className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 bg-[#0c121e] px-3 py-1.5 text-xs">
      {/* ซ้าย: สวิตช์โหมด LIVE / SIM + สัญลักษณ์ + ราคาสด */}
      <div className="flex items-center gap-2.5">
        <div className="flex items-center rounded-md border border-slate-700 bg-slate-900/90 p-0.5">
          <button
            type="button"
            onClick={() => void switchTradingMode('LIVE')}
            className={`flex items-center gap-1.5 rounded px-2.5 py-1 font-semibold transition ${
              mode === 'LIVE'
                ? 'bg-emerald-600 text-white shadow-sm'
                : 'text-slate-400 hover:text-slate-200'
            }`}
            title="เชื่อมต่อข้อมูลสดและส่งคำสั่งมือเข้าพอร์ต MT5 จริง"
          >
            <span className={`h-2 w-2 rounded-full ${mode === 'LIVE' ? 'bg-emerald-200 animate-pulse' : 'bg-slate-600'}`} />
            <span>LIVE MT5</span>
          </button>
          <button
            type="button"
            onClick={() => void switchTradingMode('SIM')}
            className={`flex items-center gap-1.5 rounded px-2.5 py-1 font-semibold transition ${
              mode === 'SIM'
                ? 'bg-amber-500 text-slate-950 shadow-sm'
                : 'text-slate-400 hover:text-slate-200'
            }`}
            title="โหมดจำลองย้อนหลัง SIM Replay — ตัดขาดการส่งคำสั่งเข้าพอร์ตจริง 100%"
          >
            <span>SIM ซ้อมมือ</span>
          </button>
        </div>

        <div className="flex items-baseline gap-2 border-r border-slate-800 pr-3">
          <span className="font-bold tracking-wide text-slate-100 text-sm">{symbol}</span>
          <span className="font-mono font-bold text-sm text-sky-300 tabular-nums">{bid.toFixed(2)}</span>
          <span className="font-mono text-[11px] text-slate-400 tabular-nums">
            / {ask.toFixed(2)} <span className="text-amber-300/90">({spreadPts} จุด)</span>
          </span>
        </div>

        {/* กลาง: แถบปุ่มสลับครบทั้ง 10 ไทม์เฟรม (M1 | M5★ | M15 | M30 | H1 | H4 | H8 | D1 | W1 | MN) */}
        <div className="flex items-center gap-0.5 rounded-md border border-slate-800 bg-slate-950/80 p-0.5">
          {ALL_TIMEFRAME_METAS.map((tf) => {
            const isActive = activeViewTf === tf.code;
            const isMasterM5 = tf.code === 'M5';
            return (
              <button
                key={tf.code}
                type="button"
                onClick={() => handleSelectTf(tf.code)}
                title={`${tf.ui_label} (คีย์ลัดเลข ${tf.hotkey}) — ${tf.role_th}`}
                className={`relative rounded px-2 py-1 font-mono text-[11px] font-semibold transition ${
                  isActive
                    ? 'bg-sky-500 text-slate-950 shadow-sm'
                    : isMasterM5
                      ? 'text-sky-300 hover:bg-slate-800'
                      : 'text-slate-300 hover:bg-slate-800'
                }`}
              >
                <span>{tf.ui_label}</span>
                {isMasterM5 && (
                  <span className={`ml-0.5 text-[10px] ${isActive ? 'text-slate-950' : 'text-amber-400'}`}>★</span>
                )}
              </button>
            );
          })}
        </div>
      </div>

      {/* ขวา: ป้ายสถานะ Self-Healing Connection Health + นาฬิกาไทย ICT + วินัย SL รายวัน */}
      <div className="flex items-center gap-2.5">
        {/* Self-Healing Connection Health Badge */}
        <div
          className={`flex items-center gap-1.5 rounded-md border px-2 py-1 text-[11px] font-medium ${
            health.wsConnected && (mode === 'SIM' || health.mt5Connected)
              ? 'border-emerald-500/40 bg-emerald-950/50 text-emerald-300'
              : health.wsConnected
                ? 'border-sky-500/40 bg-sky-950/50 text-sky-300'
                : 'border-amber-500/50 bg-amber-950/60 text-amber-200'
          }`}
          title={
            health.lastError
              ? `ระบบเฝ้าระวัง Self-Healing: ${health.lastError}`
              : 'ระบบเฝ้าระวังการเชื่อมต่ออัตโนมัติ (Self-Healing Watchdog) ทำงานปกติ'
          }
        >
          {health.wsConnected ? (
            <Wifi className="h-3.5 w-3.5 text-emerald-400" />
          ) : health.wsReconnecting ? (
            <RefreshCw className="h-3.5 w-3.5 text-amber-400 animate-spin" />
          ) : (
            <WifiOff className="h-3.5 w-3.5 text-rose-400" />
          )}

          <span>
            {!health.wsConnected
              ? `กำลังเชื่อมใหม่เอง (#${health.wsReconnectAttempt})...`
              : mode === 'SIM'
                ? 'พร้อมใช้งาน (SIM Air-Gap)'
                : health.mt5Connected
                  ? 'เชื่อม MT5 สดปกติ'
                  : 'โหมดแคชสำรอง (เฝ้าต่อ MT5 อัตโนมัติ)'}
          </span>

          {!health.wsConnected && (
            <button
              type="button"
              onClick={() => connectWebSocket()}
              className="ml-1 rounded bg-amber-500/20 px-1.5 py-0.5 text-[10px] text-amber-200 hover:bg-amber-500/30"
            >
              ต่อทันที
            </button>
          )}
        </div>

        {/* Master Clean SHA Guard Badge */}
        <div
          className={`hidden md:flex items-center gap-1 rounded border px-2 py-1 text-[11px] ${
            health.masterCleanOk
              ? 'border-slate-700 bg-slate-900/70 text-slate-300'
              : 'border-rose-500/50 bg-rose-950/60 text-rose-200'
          }`}
          title="สถานะตรวจสอบความบริสุทธิ์ SHA-256 ของสมอง maepla_pure_engine.py"
        >
          <ShieldCheck className="h-3.5 w-3.5 text-sky-400" />
          <span>สมอง V3 แท้</span>
        </div>

        {/* ป้ายนับถอยหลังเวลาปิดแท่งเทียนสดทุก 1 วินาที ตามไทม์เฟรมที่เลือก (M1..MN) */}
        <div
          className={`flex items-center gap-1.5 rounded border px-2.5 py-1 font-mono text-[11px] font-semibold tabular-nums transition ${
            countdown.isClosingSoon
              ? 'border-amber-400/80 bg-amber-950/75 text-amber-200 animate-pulse'
              : 'border-sky-500/40 bg-sky-950/50 text-sky-200'
          }`}
          title="เวลานับถอยหลังจนกว่าแท่งเทียนปัจจุบันจะปิดจบสมบูรณ์ (กฎแม่ปลา: ตัดสินใจเมื่อปิดแท่งเท่านั้น)"
        >
          <Timer className="h-3.5 w-3.5 text-amber-400" />
          <span>
            ปิดแท่ง {countdown.uiTfLabel} ใน {countdown.formatted}
          </span>
        </div>

        {/* นาฬิกาเวลาไทย ICT */}
        <div className="flex items-center gap-1.5 rounded border border-slate-800 bg-slate-950 px-2.5 py-1 font-mono text-[11px] text-slate-200 tabular-nums">
          <Activity className="h-3.5 w-3.5 text-sky-400" />
          <span>{formatIctClockOnly(effectiveUtcSec)}</span>
        </div>

        {/* โควตา SL ประจำวัน */}
        <div className="rounded border border-slate-800 bg-slate-900 px-2 py-1 font-mono text-[11px] text-slate-300 tabular-nums">
          วินัย: <span className="font-semibold text-amber-300">{account.daily_sl_count ?? 0}/{account.max_daily_sl ?? 2} SL</span>
        </div>
      </div>
    </header>
  );
};
