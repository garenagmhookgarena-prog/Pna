import React from 'react';
import { Shield } from 'lucide-react';
import { ALL_TIMEFRAME_METAS, OpenPositionDTO, TimeframeCode } from '../types/cockpit';
import { useCockpitStore } from '../store/useCockpitStore';

interface Props {
  position: OpenPositionDTO;
}

const QUICK_ATR_TFS: TimeframeCode[] = ['M5', 'M15', 'H1'];

export const AtrGuardControls: React.FC<Props> = ({ position }) => {
  const updateTicketAtrGuard = useCockpitStore((s) => s.updateTicketAtrGuard);

  const guard = position.atr_guard ?? {
    atr_tf: 'M15' as TimeframeCode,
    auto_be_enabled: false,
    trail_enabled: false,
    be_triggered: false,
    last_atr_usd: 0,
    state_label_th: 'ปิดอยู่',
  };

  const atrPts = Math.round((guard.last_atr_usd || 0) * 100);

  return (
    <div className="mt-2 rounded border border-slate-800 bg-slate-950/80 p-2 text-[11px] space-y-1.5">
      <div className="flex items-center justify-between gap-1">
        <span className="flex items-center gap-1 font-semibold text-cyan-300">
          <Shield className="h-3.5 w-3.5" />
          <span>ผู้ช่วยคุ้มกันไม้ ATR Guard</span>
        </span>
        <span className="font-mono text-[10.5px] text-slate-300 tabular-nums">
          {guard.last_atr_usd > 0 ? `ATR ${guard.atr_tf} = $${guard.last_atr_usd.toFixed(2)} (${atrPts} จุด)` : guard.state_label_th}
        </span>
      </div>

      {/* ปุ่มด่วน M5 / M15 / H1 + Dropdown ครบ 10 TFs */}
      <div className="flex items-center justify-between gap-1">
        <div className="flex items-center gap-1">
          {QUICK_ATR_TFS.map((tf) => (
            <button
              key={tf}
              type="button"
              onClick={() => void updateTicketAtrGuard(position.ticket, { atr_tf: tf })}
              className={`rounded px-1.5 py-0.5 font-mono text-[10.5px] font-semibold transition ${
                guard.atr_tf === tf
                  ? 'bg-cyan-500 text-slate-950'
                  : 'bg-slate-800 text-slate-300 hover:bg-slate-700'
              }`}
            >
              {tf}
            </button>
          ))}
        </div>

        <select
          value={guard.atr_tf}
          onChange={(e) => void updateTicketAtrGuard(position.ticket, { atr_tf: e.target.value as TimeframeCode })}
          className="rounded border border-slate-700 bg-slate-900 px-1.5 py-0.5 font-mono text-[10.5px] text-slate-200 focus:outline-none"
          title="เลือกไทม์เฟรมคำนวณ ATR ได้ครบทั้ง 10 ไทม์เฟรม"
        >
          {ALL_TIMEFRAME_METAS.map((m) => (
            <option key={m.code} value={m.code}>
              ATR {m.ui_label}
            </option>
          ))}
        </select>
      </div>

      {/* สวิตช์ Auto-BE (+1.0xATR) และ Monotonic ATR Trail (2.0xATR) */}
      <div className="grid grid-cols-2 gap-1.5 pt-0.5">
        <label className="flex items-center gap-1.5 rounded border border-slate-800 bg-slate-900/70 px-2 py-1 cursor-pointer hover:border-slate-700">
          <input
            type="checkbox"
            checked={guard.auto_be_enabled}
            onChange={(e) => void updateTicketAtrGuard(position.ticket, { auto_be_enabled: e.target.checked })}
            className="accent-cyan-400"
          />
          <span className="text-slate-200">
            Auto-BE <span className="font-mono text-cyan-300">(+1.0×)</span>
          </span>
        </label>

        <label className="flex items-center gap-1.5 rounded border border-slate-800 bg-slate-900/70 px-2 py-1 cursor-pointer hover:border-slate-700">
          <input
            type="checkbox"
            checked={guard.trail_enabled}
            onChange={(e) => void updateTicketAtrGuard(position.ticket, { trail_enabled: e.target.checked })}
            className="accent-emerald-400"
          />
          <span className="text-slate-200">
            ATR Trail <span className="font-mono text-emerald-300">(2.0×)</span>
          </span>
        </label>
      </div>
    </div>
  );
};
