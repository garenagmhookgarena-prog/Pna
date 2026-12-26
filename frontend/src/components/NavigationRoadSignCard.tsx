import React, { useRef, useState } from 'react';
import { ChevronDown, ChevronUp, Clock, Compass, GitBranch, GripHorizontal, ShieldAlert } from 'lucide-react';
import { useCockpitStore } from '../store/useCockpitStore';

const LS_KEY_NAV_HEIGHT = 'maepla_v3_nav_bar_height_v1';
const LS_KEY_NAV_COLLAPSED = 'maepla_v3_nav_bar_collapsed_v1';

function loadNavHeight(): number {
  if (typeof window === 'undefined') return 118;
  try {
    const v = Number(window.localStorage.getItem(LS_KEY_NAV_HEIGHT));
    return Number.isFinite(v) && v >= 72 && v <= 360 ? v : 118;
  } catch {
    return 118;
  }
}

function loadNavCollapsed(): boolean {
  if (typeof window === 'undefined') return false;
  try {
    return window.localStorage.getItem(LS_KEY_NAV_COLLAPSED) === '1';
  } catch {
    return false;
  }
}

export const NavigationRoadSignCard: React.FC = () => {
  const nav = useCockpitStore((s) => s.mapData?.navigation_card);
  const activeViewTf = useCockpitStore((s) => s.activeViewTf);
  const bid = useCockpitStore((s) => s.bid);

  const [heightPx, setHeightPx] = useState<number>(() => loadNavHeight());
  const [collapsed, setCollapsed] = useState<boolean>(() => loadNavCollapsed());
  const dragStartRef = useRef<{ startY: number; startH: number } | null>(null);

  const harmony =
    nav?.mtf_harmony_th ||
    `แผนที่นำทางโครงสร้างแม่ปลา V3 (${activeViewTf}) • ราคาปัจจุบัน ${bid.toFixed(2)} — รออ่านแท่งปิดสมบูรณ์ตามลำดับศักดิ์ เทรนด์ > กรอบ > ซิก`;
  const planA =
    nav?.plan_a_th ||
    'แผน A (ตามกรอบปะทะ/กล่องซิก): เฝ้ารอราคาย่อเก็บบอดี้เข้าโซน 50%-100% ในกล่องซิก แล้วเกิดอาการ M5 เบรคชิดด่าน 0/5 หลัก';
  const planB =
    nav?.plan_b_th ||
    'แผน B (ทางแยกยกเลิก): หากแท่งปิดทะลุทำลายจุดเช็คไร้ Overlap ให้ถอดกล่องซิกเดิมทันที ไม่ฝืนดักสวนกลางอากาศ';
  const checkpoint = nav?.invalidation_checkpoint_th || 'จุดเช็คไร้ Overlap: ยึดปลายไส้หลังซิกแท้ของไทม์เฟรมที่ถือแผน';
  const m5Status = nav?.m5_brake_status_th || 'อาการ M5 ล่าสุด: เฝ้าสังเกตวงกลม M5 เบรคชิดกรอบสำคัญ';
  const min50 = nav?.min50_forecast_th || 'พยากรณ์นาทีที่ 50: ประเมินความลึกการย่อเก็บบอดี้ต้นชั่วโมงถัดไป';
  const discipline = nav?.discipline_guard_th || 'วินัยพอร์ต: ห้ามออกไม้ไร้ SL/TP • งดเข้าโซนกลางกล่อง SW 20%-80%';

  const toggleCollapsed = () => {
    const next = !collapsed;
    setCollapsed(next);
    try {
      window.localStorage.setItem(LS_KEY_NAV_COLLAPSED, next ? '1' : '0');
    } catch {
      // ignore
    }
  };

  const handleResizePointerDown = (e: React.PointerEvent<HTMLDivElement>) => {
    e.preventDefault();
    if (collapsed) {
      setCollapsed(false);
    }
    dragStartRef.current = { startY: e.clientY, startH: collapsed ? 118 : heightPx };
    e.currentTarget.setPointerCapture(e.pointerId);
  };

  const handleResizePointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!dragStartRef.current) return;
    // ลากขึ้น (clientY ลดลง) -> ความสูงเพิ่มขึ้น
    const deltaY = dragStartRef.current.startY - e.clientY;
    const nextH = Math.max(74, Math.min(360, Math.round(dragStartRef.current.startH + deltaY)));
    setHeightPx(nextH);
  };

  const handleResizePointerUp = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!dragStartRef.current) return;
    dragStartRef.current = null;
    if (e.currentTarget.hasPointerCapture(e.pointerId)) {
      e.currentTarget.releasePointerCapture(e.pointerId);
    }
    try {
      window.localStorage.setItem(LS_KEY_NAV_HEIGHT, String(heightPx));
    } catch {
      // ignore
    }
  };

  return (
    <section
      style={{ height: collapsed ? 36 : heightPx }}
      className="relative flex shrink-0 flex-col border-t border-slate-800 bg-[#0c1320] text-xs transition-[height] duration-75"
    >
      {/* แถบจับลากปรับความสูงขึ้น-ลง (Vertical Drag Resize Handle) */}
      <div
        onPointerDown={handleResizePointerDown}
        onPointerMove={handleResizePointerMove}
        onPointerUp={handleResizePointerUp}
        onPointerCancel={handleResizePointerUp}
        title="คลิกค้างแล้วลากขึ้น-ลงเพื่อปรับขนาดแผงป้ายนำทางตามต้องการ"
        className="group flex h-2.5 w-full cursor-ns-resize items-center justify-center bg-slate-900/90 hover:bg-sky-500/25 transition"
      >
        <GripHorizontal className="h-3 w-4 text-slate-600 group-hover:text-sky-400" />
      </div>

      {/* แถบหัวป้ายนำทาง + ปุ่มย่อ/ขยาย (Collapse / Expand) */}
      <div className="flex items-center justify-between gap-2 px-3 py-1">
        <div className="flex min-w-0 items-center gap-2">
          <Compass className="h-4 w-4 text-sky-400 shrink-0" />
          <span className="font-bold text-sky-300 shrink-0">ป้ายนำทางแม่ปลา V3:</span>
          <span className="truncate text-slate-100 font-medium">{harmony}</span>
        </div>

        <div className="flex shrink-0 items-center gap-2">
          {nav?.phase_badge_th && (
            <span className="hidden sm:inline-block rounded border border-sky-500/40 bg-sky-950/70 px-2 py-0.5 text-[11px] font-semibold text-sky-200">
              {nav.phase_badge_th}
            </span>
          )}
          <button
            type="button"
            onClick={toggleCollapsed}
            title={collapsed ? 'ขยายแผงทางแยก แผน A / แผน B' : 'พับเก็บแผงป้ายนำทางเพื่อเพิ่มพื้นที่กราฟ'}
            className="flex items-center gap-1 rounded border border-slate-700 bg-slate-900 px-2 py-0.5 text-[10.5px] font-semibold text-slate-300 hover:border-sky-400/50 hover:text-slate-100"
          >
            {collapsed ? (
              <>
                <ChevronUp className="h-3.5 w-3.5 text-sky-400" />
                <span>ขยายแผน</span>
              </>
            ) : (
              <>
                <ChevronDown className="h-3.5 w-3.5 text-slate-400" />
                <span>ย่อเก็บ</span>
              </>
            )}
          </button>
        </div>
      </div>

      {/* เนื้อหา แผน A / แผน B (ซ่อนเมื่อกดพับเก็บ, เลื่อนอ่านได้เมื่อปรับขนาด) */}
      {!collapsed && (
        <div className="flex-1 overflow-y-auto px-3 pb-2 pt-0.5">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-2">
            <div className="lg:col-span-7 grid grid-cols-1 md:grid-cols-2 gap-1.5">
              <div className="rounded border border-emerald-500/30 bg-emerald-950/25 px-2.5 py-1.5">
                <div className="flex items-center gap-1 font-semibold text-emerald-300 mb-0.5">
                  <GitBranch className="h-3.5 w-3.5" />
                  <span>ทางแยก แผน A</span>
                </div>
                <p className="text-[11.5px] leading-snug text-slate-200">{planA}</p>
              </div>

              <div className="rounded border border-amber-500/30 bg-amber-950/25 px-2.5 py-1.5">
                <div className="flex items-center gap-1 font-semibold text-amber-300 mb-0.5">
                  <GitBranch className="h-3.5 w-3.5" />
                  <span>ทางแยก แผน B (สลับหน้า/ยกเลิก)</span>
                </div>
                <p className="text-[11.5px] leading-snug text-slate-200">{planB}</p>
              </div>
            </div>

            <div className="lg:col-span-5 flex flex-col justify-between rounded border border-slate-800 bg-slate-950/70 px-2.5 py-1.5 text-[11px] space-y-1">
              <div className="flex items-center justify-between gap-2">
                <span className="flex items-center gap-1 font-semibold text-rose-300">
                  <ShieldAlert className="h-3.5 w-3.5 text-[#ff3b5c]" />
                  <span>{checkpoint}</span>
                </span>
                <span className="text-slate-400 hidden sm:inline">{discipline}</span>
              </div>
              <div className="flex flex-wrap items-center justify-between gap-2 text-slate-300">
                <span>• {m5Status}</span>
                <span className="flex items-center gap-1 text-cyan-300">
                  <Clock className="h-3 w-3" /> {min50}
                </span>
              </div>
            </div>
          </div>
        </div>
      )}
    </section>
  );
};
