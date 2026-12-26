# คู่มือการติดตั้งและใช้งาน — MaePla V3.3 Trading Cockpit

> คลังนี้รวมครบทุกไฟล์ที่จำเป็นแล้ว (**แกนแม่ปลาแท้ `master_engine/maepla_pure_engine.py` + หน้าจอ `frontend/dist/` ที่บิลด์ไว้แล้ว**) ไม่ต้องลง Node.js และไม่ต้องย้ายโฟลเดอร์อื่นแยก

---

## สิ่งที่ต้องมีบนเครื่อง Windows
1. **Windows 10 / 11 (64-bit)** (มี Microsoft Edge ติดเครื่องอยู่แล้ว)
2. **Python 3.10 ขึ้นไป** — ดาวน์โหลดที่ https://www.python.org/downloads/
   - ⚠️ **สำคัญ:** ตอนกดติดตั้ง Python ให้ติ๊กช่อง **`Add python.exe to PATH`** ด้านล่างสุดด้วย
3. **MetaTrader 5 (MT5)** — เปิดโปรแกรมและล็อกอินบัญชีที่มีกราฟทองคำ (`XAUUSDm` / `XAUUSD` / `GOLD`) พร้อมเปิด `Algo Trading` หากต้องการกดส่งออเดอร์จากหน้าจอ

---

## วิธีที่ 1: ติดตั้งและเปิดใช้งานแบบ 1 คลิก (แนะนำ — ง่ายที่สุด)

### ขั้นที่ 1: ดาวน์โหลดโปรแกรมลงเครื่อง
- **แบบใช้ Git** (เปิด PowerShell / Command Prompt):
  ```powershell
  git clone https://github.com/garenagmhookgarena-prog/Pna.git
  ```
- **หรือแบบไม่ใช้ Git:** เข้าหน้าเว็บ https://github.com/garenagmhookgarena-prog/Pna → กดปุ่มสีเขียว **`<> Code`** → กด **`Download ZIP`** → แตกไฟล์วางไว้ที่ไหนก็ได้ (เช่น `C:\Pna`)

### ขั้นที่ 2: เปิด MetaTrader 5 ทิ้งไว้
- เปิด MT5 และเช็กว่ามีสัญลักษณ์ **`XAUUSDm`** (หรือ `XAUUSD`) แสดงในหน้าต่าง Market Watch

### ขั้นที่ 3: ติดตั้งและเปิดโปรแกรม
- เข้าไปในโฟลเดอร์ที่โหลดมา แล้วดับเบิลคลิก **`INSTALL_AND_RUN.bat`**
- รอติดตั้งแพ็กเกจ Python ครั้งแรกประมาณ 15–30 วินาที จากนั้นหน้าต่างโปรแกรม **MaePla V3.3 Trading Cockpit** จะเด้งขึ้นมาอัตโนมัติที่ `http://127.0.0.1:8765`

### การเปิดใช้งานครั้งต่อไป
- แค่เปิด MT5 แล้วดับเบิลคลิก **`START_MAEPLA_COCKPIT.bat`** ได้ทันที (ไม่ต้องติดตั้งใหม่)

---

## วิธีที่ 2: ติดตั้งและรันผ่าน PowerShell ด้วยตัวเอง
```powershell
git clone https://github.com/garenagmhookgarena-prog/Pna.git
cd Pna
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -B run_cockpit.py
```

---

## วิธีที่ 3: สร้างไฟล์ `.exe` (หากต้องการพกพาเป็นโปรแกรมแยก)
```powershell
python -B build_exe.py
```
ไฟล์โปรแกรมจะถูกสร้างที่ `dist\MaePla_V3_Trading_Cockpit\MaePla_V3_Trading_Cockpit.exe`

---

## วิธีอัปเดตโปรแกรมเมื่อมีเวอร์ชันใหม่บน GitHub
เปิด PowerShell ในโฟลเดอร์โปรแกรมแล้วรัน:
```powershell
git pull origin main
python -m pip install -r requirements.txt
```

---

## การแก้ไขปัญหาเบื้องต้น (Troubleshooting)

| อาการที่พบ | วิธีแก้ไข |
|---|---|
| กด `INSTALL_AND_RUN.bat` แล้วขึ้น `'python' is not recognized` | ลง Python ใหม่และติ๊กช่อง **`Add python.exe to PATH`** จากนั้นปิด-เปิดหน้าต่างใหม่ |
| หน้าจอขึ้นสถานะไม่เชื่อมต่อ MT5 | ตรวจสอบว่าเปิดโปรแกรม **MetaTrader 5** ไว้แล้ว และมีสัญลักษณ์ `XAUUSDm` ใน Market Watch (หากใช้ชื่อสัญลักษณ์อื่น แก้ใน `config\cockpit_settings.json` ช่อง `"symbol"`) |
| หน้าต่างเว็บค้างเวอร์ชันเก่า | กด **`Ctrl + Shift + R`** เพื่อรีเฟรชล้างแคช |
| ต้องการสลับทดสอบโหมดจำลองโดยไม่ต่อ MT5 | รันคำสั่ง `python -B run_cockpit.py --sim-only` |
| ต้องการตรวจความสมบูรณ์ของระบบ (17 ข้อ) | รันคำสั่ง `python -B -m pytest tests/test_v3_3_five_fixes.py tests/test_cockpit_e2e.py -v` |

---

## คีย์ลัดและฟีเจอร์เด่นบนหน้าจอ
- **สลับ 10 ไทม์เฟรม:** กดปุ่มตัวเลข `1` (`M1`) ถึง `0` (`MN`)
- **ไม้บรรทัดวัดราคา:** กด **`Shift + คลิกซ้าย`** ลากวัดระยะ / กด **`คลิกขวา`** หรือ **`ESC`** เพื่อลบ
- **ยกเลิกเส้น SL/TP ที่ค้างอยู่:** กดปุ่ม `✕ ยกเลิกแผน` หรือกด **`ESC`**
- **ปรับสี 14 เลเยอร์:** กดปุ่ม **`🎨 สีเลเยอร์`** บนแถบด้านบน (บันทึกอัตโนมัติ)
- **ย้ายแผงออเดอร์ ซ้าย/ขวา:** กดปุ่ม **`⇄ ย้ายซ้าย/ขวา`** บนหัวแผงเข้าออเดอร์
- **ปรับความสูงแผงแผน A/B ด้านล่าง:** ลากแถบขอบบนของแผงด้านล่างขึ้น-ลงได้อิสระ
