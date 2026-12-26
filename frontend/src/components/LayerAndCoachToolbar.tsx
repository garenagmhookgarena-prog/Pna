import React, { useState } from 'react';
import {
  Eraser,
  Eye,
  Layers,
  Palette,
  RotateCcw,
  Ruler,
  SlidersHorizontal,
  Sparkles,
  UserCheck,
  X,
} from 'lucide-react';
import { COACH_PROFILES, LayerOverrides, useCockpitStore } from '../store/useCockpitStore';
import { LayerColors } from '../types/cockpit';

const LAYER_BUTTONS: ReadonlyArray<{
  key: keyof LayerOverrides;
  labelTh: string;
  colorDot: string;
}> = [
  { key: 'sig_d1', labelTh: 'ซิก D1', colorDot: 'bg-emerald-400' },
  { key: 'sig_h4', labelTh: 'ซิก H4', colorDot: 'bg-rose-400' },
  { key: 'sig_h1', labelTh: 'ซิก H1', colorDot: 'bg-teal-400' },
  { key: 'sig_h8', labelTh: 'ซิก H8', colorDot: 'bg-blue-400' },
  { key: 'grid05_in_sig_box', labelTh: '0/5 ในกล่อง', colorDot: 'bg-slate-100' },
  { key: 'body_collect_zones', labelTh: 'โซนเก็บบอดี้', colorDot: 'bg-emerald-300' },
  { key: 'checkpoints', labelTh: 'จุดเช็คไร้ OVL', colorDot: 'bg-[#ff3b5c]' },
  { key: 'collision_runbox', labelTh: 'จี้กรอบชน TP', colorDot: 'bg-amber-400' },
  { key: 'ath_lines', labelTh: 'ATH พ่อชล', colorDot: 'bg-yellow-400' },
  { key: 'd07_frame', labelTh: 'กรอบวัน D07', colorDot: 'bg-orange-400' },
  { key: 'touch_lines', labelTh: 'ปลายไส้ Touch', colorDot: 'bg-pink-400' },
  { key: 'sw_boxes', labelTh: 'กรอบ SW', colorDot: 'bg-stone-300' },
  { key: 'm5_brake_halos', labelTh: 'M5 เบรค', colorDot: 'bg-sky-300' },
];

const COLOR_PICKER_ITEMS: ReadonlyArray<{ key: keyof LayerColors; labelTh: string }> = [
  { key: 'sigBuy', labelTh: 'กล่องซิกฝั่ง BUY (ขาขึ้น)' },
  { key: 'sigSell', labelTh: 'กล่องซิกฝั่ง SELL (ขาลง)' },
  { key: 'wickTpBuy', labelTh: 'ไส้อนุมาน / วัดเป้า TP ฝั่ง BUY' },
  { key: 'wickTpSell', labelTh: 'ไส้อนุมาน / วัดเป้า TP ฝั่ง SELL' },
  { key: 'checkpoint', labelTh: 'เส้นจุดเช็คไร้ Overlap' },
  { key: 'ath', labelTh: 'เส้น ATH พ่อชล' },
  { key: 'd07', labelTh: 'กรอบวัน D07 (07:00 ±$5)' },
  { key: 'touchMajor', labelTh: 'ปลายไส้ใหญ่ (D1 / W1)' },
  { key: 'touchMinor', labelTh: 'แนวสัมผัสย่อย (H4 / H1)' },
  { key: 'grid05', labelTh: 'เส้น 0/5 หลักในกล่องซิก' },
  { key: 'swBox', labelTh: 'ขอบกรอบไซด์เวย์ (SW)' },
  { key: 'swNoTrade', labelTh: 'โซนกลาง SW งดเข้า (20-80%)' },
  { key: 'm5Brake', labelTh: 'วงกลมอาการ M5 เบรค' },
  { key: 'ruler', labelTh: 'ไม้บรรทัดวัดราคา' },
];

export const LayerAndCoachToolbar: React.FC = () => {
  const layerToggles = useCockpitStore((s) => s.layerToggles);
  const layerColors = useCockpitStore((s) => s.layerColors);
  const cleanMode = useCockpitStore((s) => s.cleanMode);
  const dismissedSigIds = useCockpitStore((s) => s.dismissedSigIds);
  const rulerToolActive = useCockpitStore((s) => s.rulerToolActive);
  const rulerMeasurement = useCockpitStore((s) => s.rulerMeasurement);
  const coachProfileId = useCockpitStore((s) => s.coachProfileId);
  const indicatorOutputs = useCockpitStore((s) => s.indicatorOutputs);
  const stagedOrder = useCockpitStore((s) => s.stagedOrder);

  const toggleLayer = useCockpitStore((s) => s.toggleLayer);
  const toggleCleanMode = useCockpitStore((s) => s.toggleCleanMode);
  const resetLayersToAdaptive = useCockpitStore((s) => s.resetLayersToAdaptive);
  const setLayerColor = useCockpitStore((s) => s.setLayerColor);
  const resetLayerColors = useCockpitStore((s) => s.resetLayerColors);
  const clearActiveSigBoxes = useCockpitStore((s) => s.clearActiveSigBoxes);
  const restoreActiveSigBoxes = useCockpitStore((s) => s.restoreActiveSigBoxes);
  const setRulerToolActive = useCockpitStore((s) => s.setRulerToolActive);
  const setRulerMeasurement = useCockpitStore((s) => s.setRulerMeasurement);
  const setCoachProfile = useCockpitStore((s) => s.setCoachProfile);
  const setPluginModalOpen = useCockpitStore((s) => s.setPluginModalOpen);
  const initOrToggleStagedOrder = useCockpitStore((s) => s.initOrToggleStagedOrder);

  const [colorPopoverOpen, setColorPopoverOpen] = useState(false);

  const activePluginCount = indicatorOutputs.filter((p) => p.enabled).length;
  const hasDismissedSigs = Object.keys(dismissedSigIds).length > 0;

  return (
    <div className="relative flex flex-wrap items-center justify-between gap-1.5 border-b border-slate-800/80 bg-[#0d1422] px-2.5 py-1 text-[11px]">
      {/* ซ้าย: ปุ่มโหมดสะอาด + ปุ่มเปิด-ปิดเลเยอร์ + ปุ่มล้างโซนซิก */}
      <div className="flex flex-wrap items-center gap-1">
        <button
          type="button"
          onClick={() => toggleCleanMode()}
          title="สลับโหมดสะอาดตา: แสดงเฉพาะกล่องซิกหลัก + จุดเช็ค + ATH + กรอบวัน D07 + แถบชนกรอบ"
          className={`mr-0.5 flex items-center gap-1 rounded border px-2 py-0.5 font-bold transition ${
            cleanMode
              ? 'border-amber-400 bg-amber-500 text-slate-950 shadow-sm'
              : 'border-amber-500/50 bg-amber-950/50 text-amber-200 hover:bg-amber-900/60'
          }`}
        >
          <Sparkles className="h-3.5 w-3.5" />
          <span>✨ โหมดสะอาด</span>
        </button>

        <span className="flex items-center gap-1 text-slate-400 mr-0.5 font-medium">
          <Layers className="h-3.5 w-3.5 text-sky-400" /> ชั้นแผนที่:
        </span>

        {LAYER_BUTTONS.map((btn) => {
          const on = layerToggles[btn.key];
          return (
            <button
              key={btn.key}
              type="button"
              onClick={() => toggleLayer(btn.key)}
              className={`flex items-center gap-1 rounded border px-1.5 py-0.5 font-medium transition ${
                on
                  ? 'border-slate-600 bg-slate-800/90 text-slate-100'
                  : 'border-slate-800/70 bg-slate-950/50 text-slate-500 hover:text-slate-300'
              }`}
            >
              <span className={`h-2 w-2 rounded-full ${on ? btn.colorDot : 'bg-slate-700'}`} />
              <span>{btn.labelTh}</span>
            </button>
          );
        })}

        {/* ปุ่มล้างโซนซิกที่ค้างอยู่ หรือ กดคืนค่าโซนซิก */}
        {hasDismissedSigs ? (
          <button
            type="button"
            onClick={() => restoreActiveSigBoxes()}
            title="เรียกคืนกล่องซิกที่ซ่อนไว้กลับมาแสดงผล"
            className="ml-0.5 flex items-center gap-1 rounded border border-emerald-500/50 bg-emerald-950/60 px-2 py-0.5 font-semibold text-emerald-200 hover:bg-emerald-900/60"
          >
            <RotateCcw className="h-3 w-3" />
            <span>คืนโซนซิก</span>
          </button>
        ) : (
          <button
            type="button"
            onClick={() => clearActiveSigBoxes()}
            title="ซ่อน/ล้างกล่องซิกที่ค้างอยู่บนหน้าจอปัจจุบันออกชั่วคราวทันที"
            className="ml-0.5 flex items-center gap-1 rounded border border-rose-500/40 bg-rose-950/40 px-2 py-0.5 font-medium text-rose-200 hover:bg-rose-900/50"
          >
            <Eraser className="h-3 w-3" />
            <span>🧹 ล้างโซนซิก</span>
          </button>
        )}

        <button
          type="button"
          onClick={() => resetLayersToAdaptive()}
          title="รีเซ็ตการซ่อน/แสดงเลเยอร์อัตโนมัติตามสเกลไทม์เฟรมปัจจุบัน"
          className="flex items-center gap-1 rounded border border-slate-800 bg-slate-900/70 px-1.5 py-0.5 text-slate-400 hover:border-slate-700 hover:text-slate-200"
        >
          <RotateCcw className="h-3 w-3" />
          <span>อัตโนมัติ</span>
        </button>
      </div>

      {/* ขวา: ไม้บรรทัด 📏 + ตั้งค่าสีเลเยอร์ 🎨 + เส้นวางแผน SL/TP + โปรไฟล์โค้ช + อินดิเคเตอร์เสริม (fx+) */}
      <div className="flex flex-wrap items-center gap-1.5">
        {/* ปุ่มไม้บรรทัดวัดราคา (Shift + คลิกซ้าย วาด / คลิกขวา ลบ) */}
        <button
          type="button"
          onClick={() => {
            if (rulerToolActive || rulerMeasurement) {
              setRulerMeasurement(null);
              setRulerToolActive(false);
            } else {
              setRulerToolActive(true);
            }
          }}
          title="ไม้บรรทัดวัดระยะราคา (คีย์ลัด: Shift + คลิกซ้าย วาด / คลิกขวา หรือ ESC ลบ)"
          className={`flex items-center gap-1 rounded border px-2 py-0.5 font-semibold transition ${
            rulerToolActive || rulerMeasurement
              ? 'border-sky-400 bg-sky-500 text-slate-950 shadow-sm'
              : 'border-slate-700 bg-slate-900 text-slate-200 hover:bg-slate-800'
          }`}
        >
          <Ruler className="h-3.5 w-3.5" />
          <span>📏 วัดระยะ</span>
        </button>

        {/* ปุ่มตั้งค่าสีเลเยอร์ 🎨 (แยกสี BUY / SELL ทุกเลเยอร์สด 60fps) */}
        <div className="relative">
          <button
            type="button"
            onClick={() => setColorPopoverOpen((v) => !v)}
            title="ปรับแต่งสีแยกฝั่ง BUY / SELL และสีเส้นโครงสร้างทุกเลเยอร์"
            className={`flex items-center gap-1 rounded border px-2 py-0.5 font-semibold transition ${
              colorPopoverOpen
                ? 'border-purple-400 bg-purple-600 text-white'
                : 'border-purple-500/50 bg-purple-950/50 text-purple-200 hover:bg-purple-900/60'
            }`}
          >
            <Palette className="h-3.5 w-3.5" />
            <span>🎨 สีเลเยอร์</span>
          </button>

          {colorPopoverOpen && (
            <div className="absolute right-0 top-7 z-40 w-80 rounded-lg border border-slate-700 bg-[#0c1322] p-3 shadow-2xl">
              <div className="flex items-center justify-between border-b border-slate-800 pb-2 mb-2">
                <span className="font-bold text-slate-100 text-xs">🎨 ตั้งค่าสีแยกฝั่ง BUY / SELL & เลเยอร์</span>
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => resetLayerColors()}
                    className="rounded border border-slate-700 bg-slate-900 px-2 py-0.5 text-[10.5px] text-slate-300 hover:bg-slate-800"
                  >
                    คืนค่าเดิม
                  </button>
                  <button
                    type="button"
                    onClick={() => setColorPopoverOpen(false)}
                    className="rounded p-0.5 text-slate-400 hover:bg-slate-800 hover:text-slate-100"
                  >
                    <X className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>

              <div className="max-h-72 overflow-y-auto space-y-1.5 pr-1">
                {COLOR_PICKER_ITEMS.map((item) => (
                  <label
                    key={item.key}
                    className="flex items-center justify-between rounded border border-slate-800/80 bg-slate-950/70 px-2 py-1 cursor-pointer hover:border-slate-700"
                  >
                    <span className="text-[11px] text-slate-200">{item.labelTh}</span>
                    <div className="flex items-center gap-1.5">
                      <span className="font-mono text-[10px] text-slate-400 uppercase">{layerColors[item.key]}</span>
                      <input
                        type="color"
                        value={layerColors[item.key]}
                        onChange={(e) => setLayerColor(item.key, e.target.value)}
                        className="h-5 w-6 cursor-pointer border-0 bg-transparent p-0"
                      />
                    </div>
                  </label>
                ))}
              </div>
            </div>
          )}
        </div>

        <button
          type="button"
          onClick={() => initOrToggleStagedOrder()}
          className={`flex items-center gap-1 rounded border px-2 py-0.5 font-semibold transition ${
            stagedOrder.enabled
              ? 'border-sky-500/60 bg-sky-950/70 text-sky-200'
              : 'border-slate-800 bg-slate-900 text-slate-400 hover:text-slate-200'
          }`}
          title="เปิด/ซ่อนเส้นพรีวิวลาก Entry / SL / TP บนกราฟ"
        >
          <Eye className="h-3.5 w-3.5" />
          <span>เส้นวางแผน SL/TP</span>
        </button>

        <div className="flex items-center gap-1 rounded border border-slate-700/80 bg-slate-900/90 px-1.5 py-0.5">
          <UserCheck className="h-3.5 w-3.5 text-amber-400" />
          <select
            value={coachProfileId}
            onChange={(e) => setCoachProfile(e.target.value)}
            className="bg-transparent text-[11px] font-medium text-slate-200 focus:outline-none cursor-pointer"
            title="เลือกโปรไฟล์มุมมองตามสายโค้ชแม่ปลา 6 สาย"
          >
            {COACH_PROFILES.map((c) => (
              <option key={c.id} value={c.id} className="bg-slate-900 text-slate-100">
                {c.labelTh}
              </option>
            ))}
          </select>
        </div>

        <button
          type="button"
          onClick={() => setPluginModalOpen(true)}
          className="flex items-center gap-1 rounded border border-cyan-500/50 bg-cyan-950/60 px-2.5 py-0.5 font-semibold text-cyan-200 hover:bg-cyan-900/70 transition"
          title="เปิดหน้าต่างเพิ่ม/ลบ/ตั้งค่าสี Indicator เสริมแยกอิสระ (Overlay & Sub-Pane)"
        >
          <SlidersHorizontal className="h-3.5 w-3.5" />
          <span>อินดิเคเตอร์ (fx+)</span>
          {activePluginCount > 0 && (
            <span className="ml-0.5 rounded-full bg-cyan-400 px-1.5 text-[10px] font-bold text-slate-950">
              {activePluginCount}
            </span>
          )}
        </button>
      </div>
    </div>
  );
};
