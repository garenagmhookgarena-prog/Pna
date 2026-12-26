# MaePla V3 Trading Cockpit (V3.3)

ห้องนักบินเทรดทองคำ (`XAUUSDm`) ระบบแผนที่นำทางโครงสร้างแม่ปลาแท้ 10 ไทม์เฟรม (`M1, M5, M15, M30, H1, H4, H8, D1, W1, MN1`) พร้อม:
- **Zero-Lookahead 100%** + ตัวตรวจแก้ครบ 5 จุด (`v3_3_logic_auditor.py`, Unit Test + E2E ผ่าน `17/17`)
- **MT5 Live Feed + Self-Healing Auto-Reconnect** + **SIM Replay Air-Gap**
- **TradingView Lightweight Charts (60fps)**: กล่องซิก 50%–100%, เส้น `0/5` นัยยะเฉพาะซิก `H4+`, `ATH` ย้อนหลัง + สแตมป์นับเหตุการณ์หลังสร้างเส้น, แนวสัมผัส `D1/H4`, กรอบวัน `D07`, `Dynamic H1 Wick Summoning`, ลูกศรชี้เป้า `TP1/TP2/STRETCH`, `CycleRunDashboard`, ไม้บรรทัด `Shift+คลิกซ้าย` / `คลิกขวา` ลบ, ปรับสีอิสระ 14 เลเยอร์
- **Manual Trade Panel**: `Risk%`, ลากตั้ง SL/TP คำนวณ Lot อัตโนมัติ, `Partial Close`, `ATR Guard`, ย้ายซ้าย/ขวาได้
- **Modular Indicator Plugins**: รองรับปลั๊กอินเสริมใน `user_plugins/`

## การติดตั้งและเปิดใช้งาน

### 1. ติดตั้งแพ็กเกจ Python & Frontend
```powershell
pip install fastapi uvicorn orjson websockets numpy pytest MetaTrader5 pyinstaller
cd frontend
npm install
npm run build
cd ..
```

### 2. เปิดใช้งานโปรแกรม
> หมายเหตุ: ระบบอ่านแกนคำนวณแบบ Read-Only จาก `C:\MaePla_V3_Master_Clean\02_pure_engine_v3\maepla_pure_engine.py` (ตั้งค่าพาธได้ใน `config/cockpit_settings.json`)
```powershell
python -B run_cockpit.py
```

### 3. คอมไพล์เป็นไฟล์ `.exe` แบบแยกโฟลเดอร์ (`--onedir`)
```powershell
python -B build_exe.py
```

### 4. รันชุดทดสอบอัตโนมัติ
```powershell
python -B -m pytest tests/test_v3_3_five_fixes.py tests/test_cockpit_e2e.py -v
```

## เอกสารหลักในคลัง
- `MAEPLA_V3_2_MASTER_SPEC_AND_CHANGELOG.md` — สเปกลอจิกฉบับสมบูรณ์
- `CHANGELOG_V3_3_FIVE_FIXES.md` — บันทึกการแก้ไข 5 จุด (V3.3)
- `BACKTEST_ASSUMED_WICK_TARGETING_REPORT.md` — ผลพิสูจน์ Backtest ไส้อนุมาน 18 เดือน
- `TEST_RESULTS_REPORT.md` — ผลรันชุดทดสอบ E2E
- `docs/PART_2_ENGINE_AND_BACKTEST.md` & `docs/PART_3_UI_AND_OPERATIONS_GUIDE.md`
