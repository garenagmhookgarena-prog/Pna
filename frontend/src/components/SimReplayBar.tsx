import React, { useState } from 'react';
import { FastForward, Pause, Play, RotateCcw, SkipForward } from 'lucide-react';
import { ALL_TIMEFRAME_METAS, TimeframeCode } from '../types/cockpit';
import { useCockpitStore } from '../store/useCockpitStore';
import { formatUtcToIct } from '../utils/formatters';

const SPEED_OPTIONS = [1, 2, 5, 10] as const;

export const SimReplayBar: React.FC = () => {
  const mode = useCockpitStore((s) => s.mode);
  const asOfTsUtc = useCockpitStore((s) => s.asOfTsUtc);
  const simPlaying = useCockpitStore((s) => s.simPlaying);
  const simSpeed = useCockpitStore((s) => s.simSpeed);
  const simStepTf = useCockpitStore((s) => s.simStepTf);

  const simStep = useCockpitStore((s) => s.simStep);
  const simJumpToUtc = useCockpitStore((s) => s.simJumpToUtc);
  const simReset = useCockpitStore((s) => s.simReset);
  const setSimStepTf = useCockpitStore((s) => s.setSimStepTf);
  const setSimPlaying = useCockpitStore((s) => s.setSimPlaying);

  const [jumpDateTimeLocal, setJumpDateTimeLocal] = useState<string>('');

  if (mode !== 'SIM') return null;

  const handleJump = () => {
    if (!jumpDateTimeLocal) return;
    // ตีความค่าที่ผู้ใช้เลือกเป็นเวลาไทย ICT (UTC+7) แล้วแปลงกลับเป็น Unix Epoch UTC+0
    const parsedMs = Date.parse(`${jumpDateTimeLocal}:00+07:00`);
    if (!Number.isNaN(parsedMs) && parsedMs > 0) {
      void simJumpToUtc(Math.floor(parsedMs / 1000));
    }
  };

  return (
    <div className="flex flex-wrap items-center justify-between gap-2 border-b border-amber-500/40 bg-amber-950/35 px-3 py-1.5 text-xs">
      <div className="flex items-center gap-2">
        <span className="rounded bg-amber-400 px-2 py-0.5 text-[11px] font-extrabold text-slate-950">
          SIM REPLAY (10-TF Causal Cutoff)
        </span>
        <span className="font-mono text-amber-200 font-semibold tabular-nums">
          เวลาจำลอง: {formatUtcToIct(asOfTsUtc, false, true)}
        </span>
      </div>

      {/* ปุ่มควบคุม Play / Pause / Step +1 / ความเร็ว / เลือก TF ที่ก้าว */}
      <div className="flex flex-wrap items-center gap-1.5">
        <button
          type="button"
          onClick={() => setSimPlaying(!simPlaying)}
          className={`flex items-center gap-1 rounded px-2.5 py-1 font-semibold transition ${
            simPlaying
              ? 'bg-rose-500 text-white'
              : 'bg-emerald-500 text-slate-950 hover:bg-emerald-400'
          }`}
        >
          {simPlaying ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
          <span>{simPlaying ? 'หยุดชั่วคราว' : 'เล่นเดินหน้า'}</span>
        </button>

        <button
          type="button"
          onClick={() => void simStep(1)}
          disabled={simPlaying}
          className="flex items-center gap-1 rounded border border-amber-400/50 bg-slate-900 px-2.5 py-1 font-semibold text-amber-200 hover:bg-slate-800 disabled:opacity-40"
        >
          <SkipForward className="h-3.5 w-3.5" />
          <span>เดิน +1 แท่ง ({simStepTf})</span>
        </button>

        <button
          type="button"
          onClick={() => void simStep(5)}
          disabled={simPlaying}
          className="flex items-center gap-1 rounded border border-slate-700 bg-slate-900 px-2 py-1 text-slate-200 hover:bg-slate-800 disabled:opacity-40"
        >
          <FastForward className="h-3.5 w-3.5" />
          <span>+5 แท่ง</span>
        </button>

        <select
          value={simStepTf}
          onChange={(e) => setSimStepTf(e.target.value as TimeframeCode)}
          className="rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-[11px] text-slate-200"
          title="เลือกขนาดก้าวเดินต่อครั้ง"
        >
          {ALL_TIMEFRAME_METAS.slice(0, 8).map((m) => (
            <option key={m.code} value={m.code}>
              ก้าวละ {m.ui_label}
            </option>
          ))}
        </select>

        <div className="flex items-center rounded border border-slate-700 bg-slate-950 p-0.5">
          {SPEED_OPTIONS.map((sp) => (
            <button
              key={sp}
              type="button"
              onClick={() => setSimPlaying(simPlaying, sp)}
              className={`rounded px-1.5 py-0.5 font-mono text-[10.5px] ${
                simSpeed === sp ? 'bg-amber-400 text-slate-950 font-bold' : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              {sp}x
            </button>
          ))}
        </div>
      </div>

      {/* กระโดดไปวัน-เวลา ICT (สำหรับเทียบโพสต์โค้ช Facebook) + รีเซ็ตพอร์ตซ้อมมือ */}
      <div className="flex items-center gap-1.5">
        <input
          type="datetime-local"
          value={jumpDateTimeLocal}
          onChange={(e) => setJumpDateTimeLocal(e.target.value)}
          className="rounded border border-slate-700 bg-slate-950 px-2 py-0.5 font-mono text-[11px] text-slate-200"
          title="ระบุวันและเวลาไทย (ICT) เพื่อกระโดดไปตรวจสอบย้อนหลังแบบไม่เห็นอนาคต"
        />
        <button
          type="button"
          onClick={handleJump}
          className="rounded border border-amber-400/50 bg-amber-500/20 px-2 py-1 text-[11px] font-semibold text-amber-200 hover:bg-amber-500/30"
        >
          กระโดดไปเวลา ICT
        </button>
        <button
          type="button"
          onClick={() => void simReset()}
          className="flex items-center gap-1 rounded border border-slate-700 bg-slate-900 px-2 py-1 text-[11px] text-slate-300 hover:bg-slate-800"
          title="รีเซ็ตพอร์ตจำลองและเวลาเริ่มต้น"
        >
          <RotateCcw className="h-3 w-3" />
          <span>รีเซ็ต SIM</span>
        </button>
      </div>
    </div>
  );
};
