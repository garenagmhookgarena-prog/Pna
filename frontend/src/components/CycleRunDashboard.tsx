import React, { useState } from 'react';
import { useCockpitStore } from '../store/useCockpitStore';

const TF_DEFAULT_TARGET_PTS: Record<string, number> = {
  W1: 15000,
  D1: 5000,
  H8: 2500,
  H4: 1500,
  H1: 1000,
};

const TF_RANK: Record<string, number> = {
  W1: 1,
  D1: 2,
  H8: 3,
  H4: 4,
  H1: 5,
};

export const CycleRunDashboard: React.FC = () => {
  const mapData = useCockpitStore((s) => s.mapData);
  const bid = useCockpitStore((s) => s.bid);
  const activeViewTf = useCockpitStore((s) => s.activeViewTf);
  const [collapsed, setCollapsed] = useState(false);

  const curPx = Number(bid || mapData?.cur_price || 0);
  const boxes = mapData?.active_sig_boxes ?? [];
  const collisions = mapData?.collision_runboxes ?? [];

  if (boxes.length === 0 && collisions.length === 0) return null;

  // รวมรายการรอบ BUY / SELL ต่อไทม์เฟรมแบบไม่ซ้ำ
  const rows = [...boxes]
    .sort((a, b) => (TF_RANK[a.tf] ?? 9) - (TF_RANK[b.tf] ?? 9))
    .map((b) => {
      const isBuy = b.direction >= 0;
      const anchor = Number(b.assumed_anchor_price || b.checkpoint_price || 0);
      const tp1 = Number(b.tp1_price || 0);
      const runPts =
        anchor > 0 && curPx > 0
          ? Math.round(((isBuy ? curPx - anchor : anchor - curPx) * 100))
          : 0;
      const targetPts =
        anchor > 0 && tp1 > 0
          ? Math.round(Math.abs(tp1 - anchor) * 100)
          : TF_DEFAULT_TARGET_PTS[b.tf] ?? 1500;
      const pct = targetPts > 0 ? Math.max(0, Math.min(150, Math.round((runPts / targetPts) * 100))) : 0;
      const remPts = Math.max(0, targetPts - Math.max(0, runPts));
      return {
        id: b.id,
        tf: b.tf,
        isBuy,
        anchor,
        tp1,
        runPts,
        targetPts,
        remPts,
        pct,
        isCurrentTf: b.tf === activeViewTf,
      };
    });

  return (
    <div className="flex items-center gap-2 border-b border-slate-800/80 bg-[#0b1220]/95 px-3 py-1 text-[11px] overflow-x-auto">
      <button
        type="button"
        onClick={() => setCollapsed((v) => !v)}
        className="shrink-0 rounded border border-slate-700/80 bg-slate-900/90 px-2 py-0.5 font-semibold text-sky-300 hover:bg-slate-800"
        title="ย่อ/ขยายแดชบอร์ดระยะวิ่งรอบ BUY / SELL"
      >
        📊 แดชบอร์ดระยะวิ่งรอบ {collapsed ? '▸' : '▾'}
      </button>

      {!collapsed && (
        <div className="flex items-center gap-2">
          {rows.map((r) => (
            <div
              key={r.id}
              className={`flex items-center gap-2 rounded border px-2 py-0.5 whitespace-nowrap ${
                r.isBuy
                  ? 'border-emerald-500/40 bg-emerald-950/35 text-emerald-100'
                  : 'border-rose-500/40 bg-rose-950/35 text-rose-100'
              } ${r.isCurrentTf ? 'ring-1 ring-amber-400/70' : ''}`}
            >
              <span
                className={`rounded px-1.5 py-0.2 font-bold ${
                  r.isBuy ? 'bg-emerald-500/25 text-emerald-300' : 'bg-rose-500/25 text-rose-300'
                }`}
              >
                {r.tf} {r.isBuy ? 'BUY ▲' : 'SELL ▼'}
              </span>
              <span className="font-mono text-slate-300">
                สมอ {r.anchor.toFixed(2)}
              </span>
              <span className={`font-mono font-bold ${r.runPts >= 0 ? 'text-emerald-300' : 'text-amber-300'}`}>
                วิ่งแล้ว {r.runPts >= 0 ? '+' : ''}
                {r.runPts.toLocaleString()} / {r.targetPts.toLocaleString()} จุด
              </span>
              <div className="h-1.5 w-14 overflow-hidden rounded-full bg-slate-800">
                <div
                  className={`h-full ${r.isBuy ? 'bg-emerald-400' : 'bg-rose-400'}`}
                  style={{ width: `${Math.min(100, r.pct)}%` }}
                />
              </div>
              <span className="font-mono text-[10px] text-slate-400">
                ({r.pct}%{r.remPts > 0 ? ` · เหลือ ${r.remPts.toLocaleString()}` : ' · ถึงเป้า!'})
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
