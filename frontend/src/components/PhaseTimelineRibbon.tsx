import React from 'react';
import { Lock } from 'lucide-react';
import { useCockpitStore } from '../store/useCockpitStore';

const FIVE_MASTER_PHASES: ReadonlyArray<{
  key: string;
  num: number;
  titleTh: string;
  hintTh: string;
  activeClass: string;
}> = [
  {
    key: 'PHASE_1',
    num: 1,
    titleTh: 'เฟส 1: วิ่งตามรอบซิกหลัก',
    hintTh: 'ห้ามดักสวนกลางทาง',
    activeClass: 'border-emerald-400 bg-emerald-950/75 text-emerald-200 shadow-emerald-900/30',
  },
  {
    key: 'PHASE_2',
    num: 2,
    titleTh: 'เฟส 2: ย่อเก็บบอดี้ในคลื่น',
    hintTh: 'เฝ้ารอ M5 เบรคในกล่องซิก',
    activeClass: 'border-sky-400 bg-sky-950/75 text-sky-200 shadow-sky-900/30',
  },
  {
    key: 'PHASE_3',
    num: 3,
    titleTh: 'เฟส 3: ปะทะด่านใหญ่ครบรอบ',
    hintTh: 'ทับมือรอดูอาการปิดแท่ง',
    activeClass: 'border-amber-400 bg-amber-950/80 text-amber-200 shadow-amber-900/30',
  },
  {
    key: 'PHASE_4',
    num: 4,
    titleTh: 'เฟส 4: พักตัวหลังชนด่านใหญ่',
    hintTh: 'ล็อกทิศพักตัวสู่แนวแม่เหล็ก',
    activeClass: 'border-purple-400 bg-purple-950/80 text-purple-200 shadow-purple-900/30',
  },
  {
    key: 'PHASE_5',
    num: 5,
    titleTh: 'เฟส 5: สะสมในกล่องไซด์เวย์',
    hintTh: 'เล่นชิดขอบ — งดโซนกลาง 20-80%',
    activeClass: 'border-orange-400 bg-orange-950/75 text-orange-200 shadow-orange-900/30',
  },
];

function matchPhaseIndex(phaseCode: string): number {
  const code = String(phaseCode || '').toUpperCase();
  if (code.includes('PHASE_1') || code.includes('ACTIVE_RUN')) return 1;
  if (code.includes('PHASE_2') || code.includes('BODY_COLLECT')) return 2;
  if (code.includes('PHASE_3') || code.includes('IMPACT') || code.includes('RENDEZVOUS')) return 3;
  if (code.includes('PHASE_4') || code.includes('POST_IMPACT')) return 4;
  if (code.includes('PHASE_5') || code.includes('SW_BOX') || code.includes('LOCKED_SW')) return 5;
  return 1;
}

export const PhaseTimelineRibbon: React.FC = () => {
  const nav = useCockpitStore((s) => s.mapData?.navigation_card);
  const ribbonSegments = useCockpitStore((s) => s.mapData?.phase_ribbon);

  const lastSeg = ribbonSegments && ribbonSegments.length > 0 ? ribbonSegments[ribbonSegments.length - 1] : null;
  const activeCode = nav?.phase_code || lastSeg?.phase_code || 'MAP_PHASE_1_ACTIVE_RUN';
  const activeNum = matchPhaseIndex(activeCode);
  const latchActive = Boolean(nav?.latch_active ?? lastSeg?.latch_active ?? false);

  return (
    <div className="flex items-center justify-between gap-2 border-b border-slate-800/90 bg-[#0b101b] px-3 py-1 text-xs">
      <div className="flex items-center gap-1.5 overflow-x-auto flex-1">
        <span className="shrink-0 font-semibold text-slate-400 mr-1">แถบ 5 เฟสแม่บท:</span>
        {FIVE_MASTER_PHASES.map((ph) => {
          const isCurrent = ph.num === activeNum;
          return (
            <div
              key={ph.key}
              className={`flex items-center gap-1.5 rounded border px-2.5 py-0.5 transition shrink-0 ${
                isCurrent
                  ? `${ph.activeClass} font-semibold shadow-sm`
                  : 'border-slate-800/80 bg-slate-900/40 text-slate-500'
              }`}
              title={`${ph.titleTh} (${ph.hintTh})`}
            >
              <span>{ph.titleTh}</span>
              {isCurrent && (
                <span className="hidden lg:inline text-[11px] opacity-85">• {ph.hintTh}</span>
              )}
              {isCurrent && latchActive && (
                <span className="ml-1 inline-flex items-center gap-0.5 rounded bg-rose-500/25 border border-rose-400/50 px-1.5 py-0.2 text-[10px] font-bold text-rose-200">
                  <Lock className="h-2.5 w-2.5" /> ล็อกเฟส!
                </span>
              )}
            </div>
          );
        })}
      </div>

      {nav?.h8_bridge_summary_th && (
        <div className="hidden 2xl:block shrink-0 rounded border border-blue-500/30 bg-blue-950/40 px-2 py-0.5 text-[11px] text-blue-200">
          สะพาน H8: {nav.h8_bridge_summary_th}
        </div>
      )}
    </div>
  );
};
