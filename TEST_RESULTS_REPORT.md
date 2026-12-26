<!-- Verified by Google Antigravity E2E Suite at 2026-12-25T22:39:00+07:00 (V3.2 Final Re-Verification) -->

# รายงานบันทึกผลการทดสอบ End-to-End โปรแกรมเทรด `MaePla V3 Trading Cockpit` (รุ่น V3.2 — `11 / 11 PASS`)

**โฟลเดอร์โปรเจกต์:** `C:\MaePla_V3_Trading_Cockpit\` (และชุดสำรอง `C:\MaePla_V3_Trading_Cockpit_V3_2_SNAPSHOT\`, `68` ไฟล์สะอาด `0 __pycache__`)  
**ไฟล์โปรแกรมพร้อมเปิดใช้งาน (`--onedir .exe` เปิดเร็ว `< 1s`):** `C:\MaePla_V3_Trading_Cockpit\dist\MaePla_V3_Trading_Cockpit\MaePla_V3_Trading_Cockpit.exe` (`11,041,447 Bytes` พร้อม `_internal\frontend\dist\index.html` ซิงก์ตรงกับ `frontend\dist\` `100%`)  
**ชุดทดสอบอัตโนมัติ:** `C:\MaePla_V3_Trading_Cockpit\tests\test_cockpit_e2e.py`  
**คำสั่งรันจริง:** `python -B -m pytest C:\MaePla_V3_Trading_Cockpit\tests\test_cockpit_e2e.py -q`  
**ผลลัพธ์รวมหลังอัปเกรด V3.2:** **`11 passed, 0 failed` (`100% PASS`, ใช้เวลา `17.17 วินาที`)**

---

## ตารางบันทึกผลการทดสอบทีละหัวข้อ (`ทดสอบที่ 1` – `ทดสอบที่ 11`)

| ลำดับ | หัวข้อการทดสอบ | สิ่งที่ตรวจพิสูจน์จริง | หลักฐานผลลัพธ์ที่ได้ | สถานะ |
| :---: | :--- | :--- | :--- | :---: |
| **ทดสอบที่ 1** | **ความปลอดภัยคลังมาสเตอร์ (`Master Clean Guard`)** | ตรวจ `SHA-256` ของ `C:\MaePla_V3_Master_Clean\02_pure_engine_v3\maepla_pure_engine.py` และสแกนไฟล์ขยะ `__pycache__ / .pyc` | `actual_sha256 == 8c0d77bba01893e54b18fe7ea411ce6dd32d757ed7b1a55c272839ab634edbd3`, `master_junk_count = 0` | **PASS** |
| **ทดสอบที่ 2** | **การเชื่อมต่อ MT5 ครบ `10` ไทม์เฟรม (`M1..MN1`) + ความเร็วสลับ TF** | ดึงแท่งปิดจริงจาก MT5 ครบทั้ง `M1, M5, M15, M30, H1, H4, H8, D1, W1, MN1` และจับเวลาสลับ TF จาก RAM `BarRingBuffer` | ครบ `10 / 10` ไทม์เฟรม (รวม `M1` และ `H8`), ความเร็วสลับ TF สูงสุด **`1.02 ms`** (`< 15 ms`) | **PASS** |
| **ทดสอบที่ 3** | **ระบบซ่อมแซมตัวเอง (`Self-Healing Auto-Reconnect`)** | ตรวจการทำงานของ `MT5GatewayWorker.ensure_connected()`, `is_connected()` และรับราคาสด `Bid/Ask` | เชื่อมต่อและฟื้นตัวอัตโนมัติสำเร็จ (`is_connected = True`, `bid > 0`) | **PASS** |
| **ทดสอบที่ 4** | **แผนที่นำทาง V3 + กล่องซิกโปร่งแสง + คลิปเส้น `0/5` เฉพาะในกล่อง** | ตรวจว่าไม่มีเส้น `0/5` (`grid05_primary` / `grid05_secondary`) หลุดนอกขอบกล่อง `[box_bottom_price, box_top_price]` และตรวจ `ctx.clip()` ใน `ActiveSigBoxPrimitive.ts` | **`0` เส้นหลุดนอกกล่อง** + พบ Hardware Clipping `ctx.clip()` ใน Frontend Canvas2D | **PASS** |
| **ทดสอบที่ 5** | **ระบบ `Modular Indicator Plugins` (`4` มาตรฐาน + `custom_cci`) ครบ `10 TFs`** | ทดสอบ Auto-Discovery โหลดปลั๊กอินครบ 5 ตัว (`ema_custom`, `bollinger_vwap`, `atr_monitor`, `rsi_macd_wt`, `custom_cci`) และตรวจ `Zero-Lookahead` (`Full` vs `Hard-Truncated`) | โหลดครบ `5/5` ปลั๊กอิน และ **`Full == Truncated` (`0 MISMATCHES`)** | **PASS** |
| **ทดสอบที่ 6** | **คำนวณ `Lot` จาก `Risk%` + ลากเส้น `SL`** | ทดสอบคำนวณ Lot จากทุน `$10,000`, `Risk 1%`, ระยะ `SL $5.00` (`500 จุด`) และทดสอบคำเตือนเมื่อทุนเล็ก (`$500`, `0.5%`) เกิน `0.01 Lot` | ได้ `lot = 0.20`, `actual_risk_usd = $100.00` เป๊ะ + ขึ้นคำเตือนภาษาไทยเมื่อต่ำสุด `0.01` เกินความเสี่ยงที่ตั้ง | **PASS** |
| **ทดสอบที่ 7** | **ด่านบังคับ `SL` และ `TP` ถูกฝั่งทุกไม้ (`Zero-Naked-Order Gate`)** | ทดสอบส่ง `BUY` ไร้ SL, `BUY` SL ผิดฝั่ง, และคำสั่งถูกฝั่งครบ 4 ชนิด (`BUY`, `SELL`, `BUY_LIMIT`, `SELL_LIMIT`) | บล็อกไม้ไร้ SL / ผิดฝั่ง `100%` และอนุมัติครบทั้ง 4 ชนิดเมื่อใส่ SL/TP ถูกต้อง | **PASS** |
| **ทดสอบที่ 8** | **`Partial Close (50%)` และ `ATR Guard` (`Auto-BE +1.0×` + `Monotonic Trail 2.0×`)** | เปิดไม้จำลอง `BUY 0.20 @ 3600`, แบ่งปิด `50%` เหลือ `0.10`, ดันราคาขึ้น `3625` ตรวจขยับ SL บังทุน/ไล่กำไร แล้วดึงราคาลง `3618` ตรวจว่า SL ห้ามถอยหลัง | แบ่งปิดเหลือ `0.10` เป๊ะ, SL เลื่อนขึ้น `>= 3600.0`, และ **ไม่ถอยหลังเมื่อราคาย่อ** (`Monotonic Ratchet 100%`) | **PASS** |
| **ทดสอบที่ 9** | **โหมดจำลอง `Replay [SIM]` Air-Gap (`mt5.order_send == 0`) + `0 Lookahead`** | ใช้ `SpyLiveBroker` ดักจับการเรียก MT5 จริงในโหมด `SIM` และตรวจ `CausalReplayController` ตัดเวลา `close_ts <= target_ts` ครบทั้ง `10 TFs` | **`live_calls = 0` (`100% Air-Gap`)** และแท่งปิดทั้ง `10 TFs <= target_ts` (`0 Lookahead`) | **PASS** |
| **ทดสอบที่ 10** | **การเสิร์ฟ `FastAPI REST` + `WebSocket` + `frontend/dist`** | ทดสอบ `GET /api/health`, `GET /` (หน้าเว็บ `frontend/dist/index.html`), `GET /api/plugins/list` และทดสอบ Clean Shutdown (แก้บั๊ก `asyncio.CancelledError` ใน `routes.py` แล้ว) | `200 OK` ทุก Endpoint (`>= 5` plugins) + ปิดเซิร์ฟเวอร์สะอาด `0` error | **PASS** |
| **ทดสอบที่ 11** | **ไฟล์โปรแกรม `MaePla_V3_Trading_Cockpit.exe` (`--onedir`)** | ตรวจการมีอยู่ของไฟล์ `.exe` ที่คอมไพล์ด้วย `PyInstaller --onedir` และการซิงก์ `_internal\frontend\dist\index.html` | พบไฟล์ `dist\MaePla_V3_Trading_Cockpit\MaePla_V3_Trading_Cockpit.exe` (`11,041,447 Bytes`) และ `_internal\frontend\dist\index.html` ซิงก์ตรง `100%` | **PASS** |

---

## ข้อสังเกตและบั๊กจริงที่ตรวจเจอและแก้ไขเรียบร้อยระหว่างการทดสอบ
1. **แก้บั๊ก `routes.py` L469 (Clean Shutdown):** เปลี่ยน `contextlib.suppress(Exception)` เป็น `contextlib.suppress(asyncio.CancelledError, Exception)` เพื่อไม่ให้เกิด `CancelledError` ตอนปิดหน้าต่างโปรแกรม
2. **หมายเหตุไฟล์ `.exe`:** แนะนำรัน `python -B C:\MaePla_V3_Trading_Cockpit\build_exe.py` ซ้ำอีกครั้งหากต้องการรวมแพตช์ Clean Shutdown บรรทัดเดียวนี้เข้าไปใน `.exe` (หรือเปิดใช้งานได้ทันทีทั้งผ่าน `dist\MaePla_V3_Trading_Cockpit.exe` และ `python -B C:\MaePla_V3_Trading_Cockpit\run_cockpit.py`)

---

## สรุปการรับรอง
- คลังมาสเตอร์ **`C:\MaePla_V3_Master_Clean\`** ปลอดภัยไม่ถูกแก้ไข (`SHA-256` เดิม, `0` ไฟล์ขยะ)
- ผลวิจัยต่อยอด **Deep Research OOS 5 ปี** บันทึกแยกไว้ที่ `D:\MaePla_V3_Research_Lab\03_DEEP_RESEARCH_OOS_PROOF_REPORT.md` (พบ **`SIG-Scoped Zone-POC 50%–100%`** เด่นสุด `OOS WR 60.8%, PF 1.58, 5/5 ปีบวก`)
- โปรแกรม **`C:\MaePla_V3_Trading_Cockpit\`** ผ่านการทดสอบครบทั้ง **`11 / 11` หัวข้อ** พร้อมใช้งานและส่งรายงานให้ Gemini Carbon ตรวจรับแล้วครับ
