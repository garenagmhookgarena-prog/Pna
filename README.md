# MaePla V3.4 Trading Cockpit (ครบชุดพร้อมติดตั้งใช้งานได้ทันที — แก้ครบ 9 จุด)

ห้องนักบินเทรดทองคำ (`XAUUSDm`) ระบบแผนที่นำทางโครงสร้างแม่ปลาแท้ 10 ไทม์เฟรม (`M1, M5, M15, M30, H1, H4, H8, D1, W1, MN1`)  
รวมครบใน Repo เดียว (**แกนแม่ปลาแท้ `master_engine/maepla_pure_engine.py` + หน้าจอ `frontend/dist/` ที่คอมไพล์แล้ว**) โคลนลงเครื่องใหม่เปิดใช้งานได้ทันทีโดยไม่ต้องลง Node.js

> 📖 **อ่านคู่มือติดตั้งฉบับละเอียด + แก้ปัญหาเบื้องต้น:** [`INSTALL_GUIDE_TH.md`](INSTALL_GUIDE_TH.md)

---

## ติดตั้งและใช้งานบน Windows (3 ขั้นตอนจบ!)

### สิ่งที่ต้องมี
- **Python 3.10+** (ตอนติดตั้งติ๊ก **`Add python.exe to PATH`**)
- **MetaTrader 5** (เปิดทิ้งไว้และมีสัญลักษณ์ `XAUUSDm` ใน Market Watch)

### ขั้นตอน
1. **โหลดโปรแกรม:**
   ```powershell
   git clone https://github.com/garenagmhookgarena-prog/Pna.git
   ```
   *(หรือกดปุ่มสีเขียว `<> Code` → `Download ZIP` แล้วแตกไฟล์)*
2. **ติดตั้งและเปิดครั้งแรก:** ดับเบิลคลิก **`INSTALL_AND_RUN.bat`** (รอติดตั้งแพ็กเกจ ~20 วินาที แล้วหน้าต่างโปรแกรมจะเด้งขึ้นมาเองที่ `http://127.0.0.1:8765`)
3. **เปิดใช้งานครั้งต่อไป:** เปิด MT5 แล้วดับเบิลคลิก **`START_MAEPLA_COCKPIT.bat`**

---

## คำสั่งเสริมสำหรับผู้พัฒนา / ทดสอบ
- **ติดตั้งและรันผ่าน PowerShell:**
  ```powershell
  cd Pna
  python -m pip install -r requirements.txt
  python -B run_cockpit.py
  ```
- **รันโหมดจำลอง (ไม่ต้องเปิด MT5):**
  ```powershell
  python -B run_cockpit.py --sim-only
  ```
- **สร้างไฟล์ `.exe` แยกโฟลเดอร์ (`--onedir`):**
  ```powershell
  python -B build_exe.py
  ```
- **รันชุดทดสอบอัตโนมัติ (Unit Test แก้ครบ 9 จุด + E2E ครบ 21 ข้อ):**
  ```powershell
  python -B -m pytest tests/test_v3_3_five_fixes.py tests/test_cockpit_e2e.py -v
  ```

---

## คีย์ลัดสำคัญบนหน้าจอ
- **สลับไทม์เฟรม:** ปุ่มเลข `1` (`M1`) – `0` (`MN`)
- **ไม้บรรทัดวัดราคา:** `Shift + คลิกซ้าย` ลากวัด / `คลิกขวา` หรือ `ESC` ลบ
- **ปรับสี 14 เลเยอร์:** ปุ่ม `🎨 สีเลเยอร์` (แยกสีฝั่ง BUY / SELL อัตโนมัติ)
- **ย้ายแผงเข้าออเดอร์ ซ้าย/ขวา:** ปุ่ม `⇄ ย้ายซ้าย/ขวา`

---

## เอกสารประกอบในคลัง
- [`INSTALL_GUIDE_TH.md`](INSTALL_GUIDE_TH.md) — คู่มือการติดตั้งและแก้ปัญหาเบื้องต้นฉบับละเอียด
- [`MAEPLA_V3_2_MASTER_SPEC_AND_CHANGELOG.md`](MAEPLA_V3_2_MASTER_SPEC_AND_CHANGELOG.md) — สเปกลอจิกแม่ปลาแท้ฉบับเต็ม
- [`CHANGELOG_V3_4_NINE_FIXES.md`](CHANGELOG_V3_4_NINE_FIXES.md) — บันทึกการแก้ไขครบทั้ง 9 จุด (V3.4: ข้อ 1–5 + ข้อ 6–9)
- [`CHANGELOG_V3_3_FIVE_FIXES.md`](CHANGELOG_V3_3_FIVE_FIXES.md) — บันทึกการแก้ไข 5 จุดแรก (V3.3)
- [`BACKTEST_ASSUMED_WICK_TARGETING_REPORT.md`](BACKTEST_ASSUMED_WICK_TARGETING_REPORT.md) — รายงาน Backtest ไส้อนุมาน 18 เดือน Zero-Lookahead
- [`TEST_RESULTS_REPORT.md`](TEST_RESULTS_REPORT.md) — รายงานผลรันชุดทดสอบ E2E
