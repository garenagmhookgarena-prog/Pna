# MaePla V3.3 Trading Cockpit (ครบชุดพร้อมติดตั้งใช้งานได้ทันที)

ห้องนักบินเทรดทองคำ (`XAUUSDm`) ระบบแผนที่นำทางโครงสร้างแม่ปลาแท้ 10 ไทม์เฟรม (`M1..MN1`) ครบจบใน Repo เดียว (**รวมแกนแม่ปลาแท้ `master_engine/maepla_pure_engine.py` + หน้าจอ `frontend/dist/` ที่คอมไพล์แล้ว** — โคลนลงเครื่องใหม่เปิดใช้งานได้ทันทีโดยไม่ต้องลง Node.js!)

## วิธีติดตั้งและใช้งานบนเครื่องใหม่ (2 ขั้นตอนจบ!)
1. เปิด **MetaTrader 5** บนเครื่อง (เข้าสู่ระบบบัญชีที่มี `XAUUSDm`)
2. โคลนโปรเจกต์แล้วดับเบิลคลิก **`INSTALL_AND_RUN.bat`** (หรือรันใน PowerShell):
```powershell
git clone https://github.com/garenagmhookgarena-prog/Pna.git
cd Pna
pip install -r requirements.txt
python -B run_cockpit.py
```
ครั้งต่อไปแค่ดับเบิลคลิก **`START_MAEPLA_COCKPIT.bat`** เปิดใช้งานได้ทันทีครับ!

## สร้างไฟล์ `.exe` (Optional)
```powershell
python -B build_exe.py
```

## รันชุดทดสอบอัตโนมัติ (17/17 PASS)
```powershell
python -B -m pytest tests/test_v3_3_five_fixes.py tests/test_cockpit_e2e.py -v
```

## โครงสร้างหลักในคลัง
- `master_engine/maepla_pure_engine.py` — แกนคำนวณแม่ปลาแท้ต้นฉบับ (ตรวจ SHA-256 อัตโนมัติทุกครั้งที่เปิด)
- `backend/` — FastAPI + WebSocket 60fps + MT5 Gateway + ตัวตรวจแก้ครบ 5 จุด (`v3_3_logic_auditor.py`) + Execution Router
- `frontend/dist/` — หน้าจอ UI ที่คอมไพล์พร้อมใช้งานทันที (พร้อมซอร์สเต็มใน `frontend/src/`)
- `config/` & `user_plugins/` — ค่าตั้งต้นและปลั๊กอินเสริม
- `tests/` — Unit Tests 5 จุด (`test_v3_3_five_fixes.py`) + E2E Suite (`test_cockpit_e2e.py`)
- `MAEPLA_V3_2_MASTER_SPEC_AND_CHANGELOG.md`, `CHANGELOG_V3_3_FIVE_FIXES.md`, `BACKTEST_ASSUMED_WICK_TARGETING_REPORT.md`
