import React, { useEffect, useState } from 'react';
import { AlertTriangle, ArrowLeftRight, CheckCircle2, Lock, Unlock, Wallet, X } from 'lucide-react';
import { OrderSideType } from '../types/cockpit';
import { useCockpitStore } from '../store/useCockpitStore';
import { AtrGuardControls } from './AtrGuardControls';

const RISK_PRESETS = [0.5, 1, 2, 3, 5] as const;
const PARTIAL_CLOSE_PCTS = [25, 33, 50, 75, 100] as const;

export const ManualTradePanel: React.FC = () => {
  const mode = useCockpitStore((s) => s.mode);
  const bid = useCockpitStore((s) => s.bid);
  const ask = useCockpitStore((s) => s.ask);
  const account = useCockpitStore((s) => s.account);
  const stagedOrder = useCockpitStore((s) => s.stagedOrder);
  const lotPreview = useCockpitStore((s) => s.lotPreview);
  const positions = useCockpitStore((s) => s.positions);
  const pendingOrders = useCockpitStore((s) => s.pendingOrders);
  const lastOrderFeedback = useCockpitStore((s) => s.lastOrderFeedback);
  const tradePanelSide = useCockpitStore((s) => s.tradePanelSide);

  const initOrToggleStagedOrder = useCockpitStore((s) => s.initOrToggleStagedOrder);
  const toggleTradePanelSide = useCockpitStore((s) => s.toggleTradePanelSide);
  const setOrderSide = useCockpitStore((s) => s.setOrderSide);
  const updateStagedPrices = useCockpitStore((s) => s.updateStagedPrices);
  const setRiskPreset = useCockpitStore((s) => s.setRiskPreset);
  const setOrderArmed = useCockpitStore((s) => s.setOrderArmed);
  const submitManualOrder = useCockpitStore((s) => s.submitManualOrder);
  const partialClosePosition = useCockpitStore((s) => s.partialClosePosition);
  const movePositionBreakeven = useCockpitStore((s) => s.movePositionBreakeven);

  const [customMode, setCustomMode] = useState<'none' | 'pct' | 'usd'>('none');
  const [customInput, setCustomInput] = useState<string>('1.5');

  const isBuySide = stagedOrder.orderSide === 'BUY' || stagedOrder.orderSide === 'BUY_LIMIT';
  const slValid =
    stagedOrder.slPrice > 0 &&
    (isBuySide ? stagedOrder.slPrice < stagedOrder.entryPrice : stagedOrder.slPrice > stagedOrder.entryPrice);
  const tpValid =
    stagedOrder.tpPrice > 0 &&
    (isBuySide ? stagedOrder.tpPrice > stagedOrder.entryPrice : stagedOrder.tpPrice < stagedOrder.entryPrice);
  const canSendOrder = slValid && tpValid && lotPreview.ok && stagedOrder.armed;

  const handleCancelStagedOrder = () => {
    setOrderArmed(false);
    if (stagedOrder.enabled) {
      initOrToggleStagedOrder();
    }
  };

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && (stagedOrder.enabled || stagedOrder.armed)) {
        setOrderArmed(false);
        if (stagedOrder.enabled) initOrToggleStagedOrder();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [stagedOrder.enabled, stagedOrder.armed, setOrderArmed, initOrToggleStagedOrder]);

  const handleQuickActionClick = async (targetSide: OrderSideType) => {
    if (!stagedOrder.enabled || stagedOrder.orderSide !== targetSide) {
      setOrderSide(targetSide);
      return;
    }
    if (!stagedOrder.armed) {
      setOrderArmed(true);
      return;
    }
    await submitManualOrder();
  };

  return (
    <aside
      className={`flex h-full w-full md:w-[335px] shrink-0 flex-col ${
        tradePanelSide === 'left' ? 'border-r' : 'border-l'
      } border-slate-800 bg-[#0d1320] text-xs overflow-y-auto`}
    >
      {/* หัวแผง: ข้อมูลพอร์ต + ปุ่มย้ายซ้าย/ขวา + ป้ายโหมด */}
      <div className="border-b border-slate-800 bg-[#0a0f1a] p-3">
        <div className="flex items-center justify-between gap-1 mb-1.5">
          <span className="flex items-center gap-1.5 font-bold text-slate-100 text-[13px]">
            <Wallet className="h-4 w-4 text-sky-400" />
            <span>แผงเทรดมือ</span>
          </span>
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={() => toggleTradePanelSide()}
              title="สลับฝั่งแผงเข้าออเดอร์ไปซ้ายหรือขวาของหน้าจอ"
              className="flex items-center gap-1 rounded border border-slate-700 bg-slate-900 px-2 py-0.5 text-[10.5px] font-semibold text-slate-200 hover:border-sky-400/60 hover:bg-slate-800 transition"
            >
              <ArrowLeftRight className="h-3 w-3 text-sky-400" />
              <span>⇄ {tradePanelSide === 'right' ? 'ย้ายซ้าย' : 'ย้ายขวา'}</span>
            </button>
            <span
              className={`rounded px-2 py-0.5 text-[10.5px] font-bold ${
                mode === 'LIVE'
                  ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/40'
                  : 'bg-amber-500/20 text-amber-300 border border-amber-500/50'
              }`}
            >
              {mode === 'LIVE' ? 'LIVE' : 'SIM'}
            </span>
          </div>
        </div>

        <div className="grid grid-cols-2 gap-2 rounded border border-slate-800/90 bg-slate-950/70 p-2 font-mono tabular-nums">
          <div>
            <div className="text-[10px] text-slate-400">ยอดคงเหลือ (Balance)</div>
            <div className="text-xs font-semibold text-slate-200">${account.balance.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</div>
          </div>
          <div>
            <div className="text-[10px] text-slate-400">มูลค่าสุทธิ (Equity)</div>
            <div className="text-xs font-bold text-sky-300">${account.equity.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</div>
          </div>
        </div>
      </div>

      {/* ส่วนที่ 1: ปุ่มเลือกความเสี่ยงด่วน Risk% */}
      <div className="border-b border-slate-800 p-3 space-y-2">
        <div className="flex items-center justify-between">
          <span className="font-semibold text-slate-200">ความเสี่ยงต่อไม้ (Risk%):</span>
          <span className="font-mono text-rose-300 font-semibold tabular-nums">
            เสี่ยงจริง -${lotPreview.actual_risk_usd.toFixed(2)} ({lotPreview.actual_risk_pct.toFixed(2)}%)
          </span>
        </div>

        <div className="grid grid-cols-6 gap-1">
          {RISK_PRESETS.map((pct) => {
            const active = customMode === 'none' && stagedOrder.customRiskUsd === null && stagedOrder.riskPct === pct;
            return (
              <button
                key={pct}
                type="button"
                onClick={() => {
                  setCustomMode('none');
                  setRiskPreset(pct, null);
                }}
                className={`rounded border py-1 font-mono text-[11px] font-semibold transition ${
                  active
                    ? 'border-sky-400 bg-sky-500 text-slate-950'
                    : 'border-slate-700 bg-slate-900 text-slate-300 hover:bg-slate-800'
                }`}
              >
                {pct}%
              </button>
            );
          })}
          <button
            type="button"
            onClick={() => setCustomMode(customMode === 'none' ? 'pct' : 'none')}
            className={`rounded border py-1 text-[11px] font-semibold transition ${
              customMode !== 'none'
                ? 'border-amber-400 bg-amber-500 text-slate-950'
                : 'border-slate-700 bg-slate-900 text-slate-300 hover:bg-slate-800'
            }`}
            title="กำหนดความเสี่ยงเองเป็น % หรือ $USD"
          >
            ตั้งเอง
          </button>
        </div>

        {customMode !== 'none' && (
          <div className="flex items-center gap-1.5 pt-1">
            <select
              value={customMode}
              onChange={(e) => {
                const m = e.target.value as 'pct' | 'usd';
                setCustomMode(m);
                const val = Math.max(0.01, Number(customInput) || 1);
                if (m === 'pct') setRiskPreset(val, null);
                else setRiskPreset(null, val);
              }}
              className="rounded border border-slate-700 bg-slate-900 px-2 py-1 text-[11px] text-slate-200"
            >
              <option value="pct">กำหนดเป็น %</option>
              <option value="usd">กำหนดเป็น $USD</option>
            </select>
            <input
              type="number"
              step="0.1"
              min="0.05"
              value={customInput}
              onChange={(e) => {
                setCustomInput(e.target.value);
                const val = Number(e.target.value);
                if (Number.isFinite(val) && val > 0) {
                  if (customMode === 'pct') setRiskPreset(val, null);
                  else setRiskPreset(null, val);
                }
              }}
              className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1 font-mono text-xs text-slate-100 tabular-nums focus:border-sky-400 focus:outline-none"
            />
          </div>
        )}

        {lotPreview.min_lot_exceeds_risk && (
          <div className="flex items-start gap-1.5 rounded border border-amber-500/50 bg-amber-950/60 p-2 text-[11px] text-amber-200">
            <AlertTriangle className="h-4 w-4 text-amber-400 shrink-0 mt-0.5" />
            <span>{lotPreview.warning_th}</span>
          </div>
        )}
      </div>

      {/* ส่วนที่ 2: เส้นวางแผน ราคาเข้า / SL (บังคับ) / TP (บังคับ) + ขนาด Lot อัตโนมัติ */}
      <div className="border-b border-slate-800 p-3 space-y-2.5">
        <div className="flex items-center justify-between">
          <span className="font-semibold text-slate-200">วางแผนไม้ (ลากเส้นบนกราฟได้):</span>
          <span className="rounded bg-sky-500/20 border border-sky-400/50 px-2 py-0.5 font-mono text-xs font-bold text-sky-200 tabular-nums">
            {lotPreview.lot.toFixed(2)} Lot
          </span>
        </div>

        {/* ราคาเข้า (Entry) */}
        <div className="space-y-1">
          <div className="flex items-center justify-between text-[11px]">
            <span className="text-slate-300">ราคาเข้า ({stagedOrder.useMarketEntry ? 'ราคาตลาดสด' : 'ตั้งรอลิมิต'}):</span>
            <label className="flex items-center gap-1 text-slate-400 cursor-pointer">
              <input
                type="checkbox"
                checked={stagedOrder.useMarketEntry}
                onChange={(e) => {
                  const useMkt = e.target.checked;
                  if (useMkt) {
                    const nextSide = isBuySide ? 'BUY' : 'SELL';
                    setOrderSide(nextSide);
                  } else {
                    const nextSide = isBuySide ? 'BUY_LIMIT' : 'SELL_LIMIT';
                    setOrderSide(nextSide);
                  }
                }}
                className="accent-sky-400"
              />
              <span>ตามตลาดสด</span>
            </label>
          </div>
          <input
            type="number"
            step="0.1"
            disabled={stagedOrder.useMarketEntry}
            value={stagedOrder.entryPrice}
            onChange={(e) => {
              const v = Number(e.target.value);
              if (Number.isFinite(v)) updateStagedPrices({ entryPrice: v, useMarketEntry: false });
            }}
            className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1 font-mono text-xs text-sky-200 tabular-nums disabled:opacity-70 focus:border-sky-400 focus:outline-none"
          />
        </div>

        {/* SL บังคับทุกไม้ */}
        <div className="space-y-1">
          <div className="flex items-center justify-between text-[11px]">
            <span className="font-semibold text-rose-300">SL ตัดขาดทุน (บังคับทุกไม้):</span>
            <span className="font-mono text-slate-400 tabular-nums">{lotPreview.sl_pts_maepla.toLocaleString()} จุด</span>
          </div>
          <div className="flex items-center gap-1">
            <input
              type="number"
              step="0.1"
              value={stagedOrder.slPrice}
              onChange={(e) => {
                const v = Number(e.target.value);
                if (Number.isFinite(v)) updateStagedPrices({ slPrice: v });
              }}
              className={`w-full rounded border px-2.5 py-1 font-mono text-xs tabular-nums focus:outline-none ${
                slValid
                  ? 'border-rose-500/50 bg-slate-950 text-rose-200 focus:border-rose-400'
                  : 'border-rose-500 bg-rose-950/60 text-rose-100'
              }`}
            />
            <button
              type="button"
              onClick={() => {
                const base = stagedOrder.entryPrice || bid;
                updateStagedPrices({ slPrice: Number((isBuySide ? base - 3.0 : base + 3.0).toFixed(2)) });
              }}
              className="shrink-0 rounded border border-slate-700 bg-slate-900 px-1.5 py-1 font-mono text-[10.5px] text-slate-300 hover:bg-slate-800"
              title="ตั้ง SL ระยะ 300 จุดแม่ปลา ($3.00)"
            >
              300จุด
            </button>
            <button
              type="button"
              onClick={() => {
                const base = stagedOrder.entryPrice || bid;
                updateStagedPrices({ slPrice: Number((isBuySide ? base - 5.0 : base + 5.0).toFixed(2)) });
              }}
              className="shrink-0 rounded border border-slate-700 bg-slate-900 px-1.5 py-1 font-mono text-[10.5px] text-slate-300 hover:bg-slate-800"
              title="ตั้ง SL ระยะ 500 จุดแม่ปลา ($5.00)"
            >
              500จุด
            </button>
          </div>
        </div>

        {/* TP บังคับทุกไม้ */}
        <div className="space-y-1">
          <div className="flex items-center justify-between text-[11px]">
            <span className="font-semibold text-emerald-300">TP เป้าทำกำไร (บังคับทุกไม้):</span>
            <span className="font-mono text-emerald-300/90 tabular-nums">
              +{lotPreview.tp_pts_maepla.toLocaleString()} จุด (+${lotPreview.tp_profit_usd.toFixed(2)} | 1:{lotPreview.rr_ratio.toFixed(1)}R)
            </span>
          </div>
          <div className="flex items-center gap-1">
            <input
              type="number"
              step="0.1"
              value={stagedOrder.tpPrice}
              onChange={(e) => {
                const v = Number(e.target.value);
                if (Number.isFinite(v)) updateStagedPrices({ tpPrice: v });
              }}
              className={`w-full rounded border px-2.5 py-1 font-mono text-xs tabular-nums focus:outline-none ${
                tpValid
                  ? 'border-emerald-500/50 bg-slate-950 text-emerald-200 focus:border-emerald-400'
                  : 'border-rose-500 bg-rose-950/60 text-rose-100'
              }`}
            />
            <button
              type="button"
              onClick={() => {
                const base = stagedOrder.entryPrice || ask;
                updateStagedPrices({ tpPrice: Number((isBuySide ? base + 10.0 : base - 10.0).toFixed(2)) });
              }}
              className="shrink-0 rounded border border-slate-700 bg-slate-900 px-1.5 py-1 font-mono text-[10.5px] text-slate-300 hover:bg-slate-800"
              title="เป้ารอบ H1 = 1,000 จุด ($10.00)"
            >
              +1,000
            </button>
            <button
              type="button"
              onClick={() => {
                const base = stagedOrder.entryPrice || ask;
                updateStagedPrices({ tpPrice: Number((isBuySide ? base + 15.0 : base - 15.0).toFixed(2)) });
              }}
              className="shrink-0 rounded border border-slate-700 bg-slate-900 px-1.5 py-1 font-mono text-[10.5px] text-slate-300 hover:bg-slate-800"
              title="เป้ารอบ H4 TP1 = 1,500 จุด ($15.00)"
            >
              +1,500
            </button>
          </div>
        </div>

        {(!slValid || !tpValid) && (
          <div className="rounded border border-rose-500/50 bg-rose-950/50 px-2 py-1 text-[11px] text-rose-200">
            ด่านนิรภัย: ต้องวาง SL และ TP ให้ถูกฝั่งก่อนจึงจะปลดล็อกส่งคำสั่งได้
          </div>
        )}

        {/* สวิตช์ Arm / Confirm ป้องกันกดพลาด */}
        <button
          type="button"
          onClick={() => setOrderArmed(!stagedOrder.armed)}
          disabled={!slValid || !tpValid || !lotPreview.ok}
          className={`flex w-full items-center justify-center gap-1.5 rounded border py-1.5 font-semibold transition disabled:opacity-40 ${
            stagedOrder.armed
              ? 'border-amber-400 bg-amber-500/20 text-amber-200'
              : 'border-slate-700 bg-slate-900 text-slate-300 hover:bg-slate-800'
          }`}
        >
          {stagedOrder.armed ? <Unlock className="h-3.5 w-3.5 text-amber-300" /> : <Lock className="h-3.5 w-3.5" />}
          <span>{stagedOrder.armed ? 'ปลดล็อกแล้ว — คลิกปุ่มคำสั่งด้านล่างเพื่อส่งทันที' : 'กดปลดล็อกปุ่มส่งคำสั่ง (กันนิ้วเบียด)'}</span>
        </button>

        {/* ปุ่มคำสั่งมือครบ 4 รูปแบบ: BUY / SELL / BUY LIMIT / SELL LIMIT */}
        <div className="grid grid-cols-2 gap-1.5">
          <button
            type="button"
            onClick={() => void handleQuickActionClick('BUY')}
            className={`rounded py-2 font-bold transition ${
              stagedOrder.orderSide === 'BUY'
                ? canSendOrder
                  ? 'bg-emerald-500 text-slate-950 shadow-md hover:bg-emerald-400'
                  : 'bg-emerald-900/70 border border-emerald-400 text-emerald-100'
                : 'bg-slate-900 border border-slate-700 text-emerald-300 hover:bg-slate-800'
            }`}
          >
            {stagedOrder.orderSide === 'BUY' && canSendOrder ? `ยืนยัน BUY ${lotPreview.lot.toFixed(2)}` : 'BUY สด'}
          </button>

          <button
            type="button"
            onClick={() => void handleQuickActionClick('SELL')}
            className={`rounded py-2 font-bold transition ${
              stagedOrder.orderSide === 'SELL'
                ? canSendOrder
                  ? 'bg-rose-500 text-white shadow-md hover:bg-rose-400'
                  : 'bg-rose-900/70 border border-rose-400 text-rose-100'
                : 'bg-slate-900 border border-slate-700 text-rose-300 hover:bg-slate-800'
            }`}
          >
            {stagedOrder.orderSide === 'SELL' && canSendOrder ? `ยืนยัน SELL ${lotPreview.lot.toFixed(2)}` : 'SELL สด'}
          </button>

          <button
            type="button"
            onClick={() => void handleQuickActionClick('BUY_LIMIT')}
            className={`rounded py-1.5 text-[11.5px] font-semibold transition ${
              stagedOrder.orderSide === 'BUY_LIMIT'
                ? canSendOrder
                  ? 'bg-teal-400 text-slate-950 font-bold'
                  : 'bg-teal-950 border border-teal-400 text-teal-200'
                : 'bg-slate-900 border border-slate-800 text-teal-300/90 hover:bg-slate-800'
            }`}
          >
            {stagedOrder.orderSide === 'BUY_LIMIT' && canSendOrder ? 'ส่ง BUY LIMIT' : 'BUY LIMIT'}
          </button>

          <button
            type="button"
            onClick={() => void handleQuickActionClick('SELL_LIMIT')}
            className={`rounded py-1.5 text-[11.5px] font-semibold transition ${
              stagedOrder.orderSide === 'SELL_LIMIT'
                ? canSendOrder
                  ? 'bg-orange-400 text-slate-950 font-bold'
                  : 'bg-orange-950 border border-orange-400 text-orange-200'
                : 'bg-slate-900 border border-slate-800 text-orange-300/90 hover:bg-slate-800'
            }`}
          >
            {stagedOrder.orderSide === 'SELL_LIMIT' && canSendOrder ? 'ส่ง SELL LIMIT' : 'SELL LIMIT'}
          </button>
        </div>

        {(stagedOrder.enabled || stagedOrder.armed) && (
          <button
            type="button"
            onClick={handleCancelStagedOrder}
            className="flex w-full items-center justify-center gap-1.5 rounded border border-slate-600 bg-slate-800/90 py-1.5 text-[11.5px] font-semibold text-slate-200 hover:border-rose-400 hover:bg-rose-950/60 hover:text-rose-200 transition"
            title="ยกเลิกแผนและซ่อนเส้น Entry / SL / TP ออกจากกราฟ (กด ESC ได้)"
          >
            <X className="h-3.5 w-3.5" />
            <span>ยกเลิกแผน / ซ่อนเส้น SL-TP (ESC)</span>
          </button>
        )}

        {lastOrderFeedback && (
          <div
            className={`flex items-start gap-1.5 rounded border p-2 text-[11px] ${
              lastOrderFeedback.ok
                ? 'border-emerald-500/40 bg-emerald-950/50 text-emerald-200'
                : 'border-rose-500/40 bg-rose-950/50 text-rose-200'
            }`}
          >
            {lastOrderFeedback.ok ? (
              <CheckCircle2 className="h-4 w-4 text-emerald-400 shrink-0 mt-0.5" />
            ) : (
              <AlertTriangle className="h-4 w-4 text-rose-400 shrink-0 mt-0.5" />
            )}
            <span>{lastOrderFeedback.text}</span>
          </div>
        )}
      </div>

      {/* ส่วนที่ 3: แผงบริหารไม้ที่ถืออยู่ + Partial Close + BE ทันที + ATR Guard รายไม้ */}
      <div className="p-3 space-y-2 flex-1">
        <div className="flex items-center justify-between">
          <span className="font-bold text-slate-200">ไม้ที่ถืออยู่ ({positions.length})</span>
          {pendingOrders.length > 0 && (
            <span className="text-[11px] text-amber-300">รอลิมิต {pendingOrders.length} ไม้</span>
          )}
        </div>

        {positions.length === 0 ? (
          <div className="rounded border border-dashed border-slate-800 bg-slate-950/40 p-3 text-center text-[11px] text-slate-500">
            ยังไม่มีไม้ที่เปิดอยู่ • ระบบไม่เปิดไม้เองอัตโนมัติ (Human-in-the-Loop 100%)
          </div>
        ) : (
          <div className="space-y-2.5">
            {positions.map((pos) => {
              const isProfit = pos.profit_usd >= 0;
              return (
                <div
                  key={pos.ticket}
                  className="rounded-md border border-slate-700/90 bg-slate-900/80 p-2.5 space-y-1.5"
                >
                  <div className="flex items-center justify-between font-mono tabular-nums">
                    <div className="flex items-center gap-1.5">
                      <span
                        className={`rounded px-1.5 py-0.5 text-[10.5px] font-bold ${
                          pos.direction === 'BUY'
                            ? 'bg-emerald-500/20 text-emerald-300'
                            : 'bg-rose-500/20 text-rose-300'
                        }`}
                      >
                        {pos.direction}
                      </span>
                      <span className="font-bold text-slate-100">{pos.lot.toFixed(2)}</span>
                      <span className="text-slate-400">@{pos.open_price.toFixed(2)}</span>
                    </div>
                    <span className={`font-bold text-xs ${isProfit ? 'text-emerald-400' : 'text-rose-400'}`}>
                      {isProfit ? '+' : ''}${pos.profit_usd.toFixed(2)}
                    </span>
                  </div>

                  <div className="flex items-center justify-between text-[10.5px] font-mono text-slate-400 tabular-nums">
                    <span>#{pos.ticket}</span>
                    <span>SL: {pos.sl > 0 ? pos.sl.toFixed(2) : '-'}</span>
                    <span>TP: {pos.tp > 0 ? pos.tp.toFixed(2) : '-'}</span>
                  </div>

                  {/* ปุ่ม Partial Close 25 / 33 / 50 / 75 / 100% */}
                  <div className="grid grid-cols-5 gap-1 pt-0.5">
                    {PARTIAL_CLOSE_PCTS.map((pct) => (
                      <button
                        key={pct}
                        type="button"
                        onClick={() => void partialClosePosition(pos.ticket, pct)}
                        className={`rounded border py-1 font-mono text-[10.5px] font-semibold transition ${
                          pct === 100
                            ? 'border-rose-500/50 bg-rose-950/60 text-rose-200 hover:bg-rose-900'
                            : 'border-slate-700 bg-slate-950 text-slate-200 hover:bg-slate-800'
                        }`}
                        title={`แบ่งปิดกำไร ${pct}% ของไม้ #${pos.ticket}`}
                      >
                        {pct === 100 ? 'ปิด100%' : `${pct}%`}
                      </button>
                    ))}
                  </div>

                  {/* ปุ่มดึง SL มาบังหน้าทุน BE ทันที */}
                  <button
                    type="button"
                    onClick={() => void movePositionBreakeven(pos.ticket)}
                    className="w-full rounded border border-sky-500/40 bg-sky-950/50 py-1 text-[11px] font-semibold text-sky-200 hover:bg-sky-900/60 transition"
                  >
                    ดึง SL บังหน้าทุน (BE) ทันที
                  </button>

                  {/* สวิตช์ผู้ช่วยคุ้มกันไม้ ATR Guard ราย Ticket */}
                  <AtrGuardControls position={pos} />
                </div>
              );
            })}
          </div>
        )}
      </div>
    </aside>
  );
};
