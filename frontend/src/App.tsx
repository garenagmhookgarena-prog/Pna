import React, { useEffect } from 'react';
import { MasterCockpitChart } from './chart/MasterCockpitChart';
import { CycleRunDashboard } from './components/CycleRunDashboard';
import { IndicatorPluginModal } from './components/IndicatorPluginModal';
import { LayerAndCoachToolbar } from './components/LayerAndCoachToolbar';
import { ManualTradePanel } from './components/ManualTradePanel';
import { NavigationRoadSignCard } from './components/NavigationRoadSignCard';
import { PhaseTimelineRibbon } from './components/PhaseTimelineRibbon';
import { SimReplayBar } from './components/SimReplayBar';
import { TimeframeSwitcherBar } from './components/TimeframeSwitcherBar';
import { useCockpitStore } from './store/useCockpitStore';

export const App: React.FC = () => {
  const connectWebSocket = useCockpitStore((s) => s.connectWebSocket);
  const disconnectWebSocket = useCockpitStore((s) => s.disconnectWebSocket);
  const tradePanelSide = useCockpitStore((s) => s.tradePanelSide);

  useEffect(() => {
    connectWebSocket();
    return () => {
      disconnectWebSocket();
    };
  }, [connectWebSocket, disconnectWebSocket]);

  return (
    <div className="flex h-screen w-screen flex-col overflow-hidden bg-[#090d16] text-slate-100">
      {/* 1. แถบบนสุด: สวิตช์ LIVE/SIM + ราคาสด + ปุ่มสลับครบ 10 ไทม์เฟรม (M1..MN) + สถานะ Self-Healing */}
      <TimeframeSwitcherBar />

      {/* 2. แถบริบบิ้น 5 เฟสแม่บท (Causal Latch Memory) */}
      <PhaseTimelineRibbon />

      {/* 3. แถบควบคุมโหมดจำลองย้อนหลัง SIM Replay (แสดงเฉพาะเมื่ออยู่ในโหมด SIM) */}
      <SimReplayBar />

      {/* 4. เวทีหลัก: รองรับการย้ายแผงเทรดมือไปฝั่งซ้ายหรือฝั่งขวาได้ทันที 1 คลิก */}
      <div
        className={`flex flex-1 min-h-0 flex-col ${
          tradePanelSide === 'left' ? 'md:flex-row-reverse' : 'md:flex-row'
        } overflow-hidden`}
      >
        <main className="flex flex-1 min-w-0 min-h-0 flex-col overflow-hidden">
          <LayerAndCoachToolbar />
          <CycleRunDashboard />
          <MasterCockpitChart />
          <NavigationRoadSignCard />
        </main>

        <ManualTradePanel />
      </div>

      {/* 5. หน้าต่างตั้งค่า Modular Indicator Plugins */}
      <IndicatorPluginModal />
    </div>
  );
};

export default App;
