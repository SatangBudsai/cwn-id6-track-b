# Test Plan · SupportTriage (hw-6b-lraogo)

| เรื่อง | ค่า |
|---|---|
| ผู้เขียน | **yolo1 (Claude)** · Claude Code บัญชี `yolo1` รุ่น Claude Opus 5.5 · ระยะ D2 · แก้ตามผลตรวจในระยะ D4 (รอบแก้ D3) |
| วันที่ | 2026-12-21 (ฉบับแก้ตาม `PLAN-REVIEW.md` PR-00–PR-28) |
| สิ่งที่ทดสอบ | เว็บ SupportTriage โหมดจำลอง (`AI_MODE=mock`) ใน `hw/app` · commit `b8f7bb1` |
| อ้างอิง | [REQUIREMENTS.md](../docs/REQUIREMENTS.md) (FR-01–FR-14 · G1–G12 · R1–R4 · NFR) · [TEST-DATA.md](../docs/TEST-DATA.md) · [DESIGN.md](../docs/DESIGN.md) · PROBLEM.md หัวข้อ 9 · [CHARTERS.md](CHARTERS.md) · [EXPLORATION.md](EXPLORATION.md) · [PLAN-REVIEW.md](PLAN-REVIEW.md) |
| จำนวน Test Case | **59** (ขั้นต่ำของโจทย์หัวข้อ 9 ครบ 18 ข้อ ใช้รหัสเดิม · ฉบับแรก 54 ข้อ เพิ่ม 5 ข้อตามผลตรวจ: TC-R4-6 · TC-RX-1 · TC-G6-3 · TC-G6-4 · TC-G9-5) |
| ผู้ตรวจไขว้ (D3) | ตรวจโดย Claude Code บัญชี `yolo1` คนละบทสนทนากับผู้เขียน · **ไม่ใช่การตรวจข้ามค่าย** เพราะไม่มีบัญชี Codex ให้ใช้ (ดู PR-00) · ผลอยู่ใน `PLAN-REVIEW.md` |

## 1. ขอบเขต

**ในขอบเขต:** ทุกหน้าและ API ของเว็บในโหมดจำลอง · กติกา G1–G12 และ R1–R4 ที่ค่าขอบ · การสตรีม SSE · Dispatcher (G4 G5 G6) · NGINX `least_conn` และ Failover ของโหมดจำลอง · สิทธิ์ · รายงานและ CSV · จอ 390 px และ 300 แถว · การตรวจแบบอ่านไฟล์ (static) ของ config ฝั่ง GPU และการคำนวณ split ซ้ำจาก SEED

**นอกขอบเขต:** การรันบน GPU จริง (NFR-01 NFR-02 NFR-03 NFR-04 NFR-08 วัดในระยะ C/M) · ความถูกต้องของโมเดลจริง · การล่าบั๊กด้วย `BUG_MODE=1` (ระยะ D5 ใช้ชุด Test Case นี้รันซ้ำ) · เบราว์เซอร์อื่นนอกจาก Chromium

**ช่องว่างที่รู้แล้ว (ไม่มี Test Case · PR-26):** G5 กรณีเกิน 60 วินาที สตรีมขาดก่อน `[DONE]` และ JSON แปลงไม่ได้ ทำไม่ได้ในโหมดจำลอง (mock มีแค่ `poison` และ `fail2`) · G4 กรณีด่วนติดกันหลายรายการตอนไม่มีปกติรอแล้วมีปกติเข้ามากลางทาง (`urgent_streak` ≥ 4 ต้องหยิบปกติทันที) ไม่มีข้อตรวจตรง ๆ · การปิด process ของเว็บกลางคัน (DESIGN 6.4 แถวสุดท้าย)

## 2. สภาพแวดล้อมและการเตรียม

| เรื่อง | ค่า |
|---|---|
| เปิดระบบ | `cd hw/app && cp -n .env.example .env && COMPOSE_PROJECT_NAME=cwn6b-qa WEB_PORT=3472 docker compose up -d --build` · ใช้ `cp -n` เสมอ (ไม่เขียนทับ `.env` เดิม) |
| ตัวแปรของชุดทดสอบ | `BASE_URL` (ค่าเริ่มต้น `http://127.0.0.1:3472`) · `COMPOSE_PROJECT_NAME` (ค่าเริ่มต้น `cwn6b-qa`) · **ทุกคำสั่ง docker ในแผนนี้ใส่ `-p $COMPOSE_PROJECT_NAME` เสมอ** ห้ามเรียก `docker compose` ที่ไม่ระบุ project (จะไปโดน project ค่าเริ่มต้นใน `.env`) (PR-04) |
| เครื่องมือ | Playwright (Chromium) ใน `test/e2e/` · `workers: 1` · อัดวิดีโอทุกข้อ แล้วแปลงเป็น `hw/evidence/gif/<รหัส TC>.gif` ด้วย `ffmpeg-static` |
| GIF (PR-14) | 10 fps · กว้าง 960 px · ≤ 3 MB · ≤ 20 วินาที · ทุกข้อเรียก `mark()` ณ จุดที่ตัดสินผล (เช่น แถวที่มี `data-status` ปรากฏ) และแสดงแถบผลตรวจบนหน้าเว็บ · ตัวแปลงเก็บช่วงรอบจุด `mark()` ด้วยความเร็วจริง และเร่งเฉพาะช่วงรอระหว่างจุด (ส่งชุดใหญ่ · รอ Dispatcher · สร้างระบบใหม่) จนรวมไม่เกิน 20 วินาที · ข้อมูลจำนวนมาก (TC-UI-2 · TC-G6-x · TC-G10-1) เตรียมผ่าน API แล้วตรวจผลบนหน้าเว็บ |
| ก่อนทุก Test Case (S0) | `POST /api/test/reset` พร้อม `X-Test-Key: hw-test-key` → ได้ `{"ok":true,...}` · Dispatcher ทำงาน · `data-seq` เริ่มที่ 1 · **ทุก Test Case ตั้งต้นเองได้ ไม่มีข้อใดพึ่งข้อมูลของข้ออื่น** (PR-02) |
| log ของ NGINX | `POST /api/test/reset` ไม่ล้าง `hw/app/logs/nginx_access.log` · ข้อที่ตรวจ log ต้องจำจำนวนบรรทัด (offset) ก่อนส่ง แล้วนับเฉพาะบรรทัดใหม่ที่ `$uri` = `/v1/chat/completions` (PR-01) |
| บัญชี | `staff1` (U1) · `staff2` (U2) · `reviewer1` · `admin1` · รหัส `Hw-test-pass` |
| คำย่อ | "ส่ง" = กรอก `submit-text` (บรรทัดละ 1 ข้อความ) แล้วกด `submit-send` · "ส่งผ่าน API" = `POST /api/submit` ด้วย cookie ของผู้ใช้นั้น (ใช้เตรียมข้อมูลจำนวนมาก) · "รอจบ" = รอจนทุก `result-row` ของชุดมี `data-status` เป็น `OK` `WARN` `ALERT` `INVALID` หรือ `ERROR` (ไม่เกิน 60 วินาที) · "หยุด/เปิด" = `POST /api/test/dispatcher` `{"paused": true/false}` · "ปฏิเสธ" = API ตอบ **422** + `submit-error` มีข้อความ + ไม่มีแถวใหม่ (PR-22) · ⏎ = ขึ้นบรรทัดใหม่ · ␣ = ช่องว่าง |
| ข้อมูล OK / WARN สั้น | OK = `[[ORDER:90:20]] where is it` · WARN = `[[ORDER:50:20]] where is it` (คำตอบร่าง 20 ตัว ใช้เวลาประมวลผลสั้น) |

### Entry Criteria
1. `GET /api/health` ตอบ 200 `{"status":"ok"}` ภายใน 600 วินาทีหลังเปิดระบบ
2. ล็อกอินได้ครบ 4 บัญชี และ `POST /api/test/reset` ตอบ 200
3. unit test ของเว็บ (`npm test`) รันได้ (ผลผ่านหรือไม่ผ่านบันทึกแยก · เป็นหลักฐานเสริม ไม่ใช่ Test Case)

## 3. Test Case

ระดับ: **E2E** = Playwright ผ่านหน้าเว็บ · **API** = Playwright `request` ยิง API โดยตรง (ใช้เมื่อหน้าเว็บไม่มีทางทำ เช่นอ่าน header) · **Static** = ตรวจไฟล์ด้วยสคริปต์ · ทุกข้อ (รวม API และ Static) แสดงค่าที่ตรวจได้บนหน้าเว็บเพื่ออัด GIF

### 3.1 Test Case ขั้นต่ำของโจทย์ (หัวข้อ 9 · 18 ข้อ) · R1–R4 · G7 · SSE

ขั้นตอนร่วมของ TC-R1-1 ถึง TC-PRI-2: S0 → ล็อกอิน `staff1` → ส่งข้อความในคอลัมน์ "ข้อมูลทดสอบ" (1 บรรทัด ชุดปกติ) → รอจบ → ที่ `/results` อ่าน `data-status` ของแถวนั้น คำกำกับสถานะ (`row-status`) · หมวด `row-category` · ความมั่นใจ `row-conf` (แสดงเป็น `74%`) · เจตนา `row-intent` (PR-21)

| รหัส | เรื่อง | ขั้นตอน | ข้อมูลทดสอบ | ผลที่คาดหวัง (ตรวจได้) | อ้างอิง | ระดับ |
|---|---|---|---|---|---|---|
| TC-R1-1 | R1 ต่ำกว่าเส้น 75 | ขั้นตอนร่วม | `[[REFUND:74:120]] refund please` | `data-status="WARN"` · `data-original-status="WARN"` · `row-category` = `REFUND` · `row-conf` มี `74` · `row-intent` ไม่ว่าง | R1 · FR-05 | E2E |
| TC-R1-2 | R1 เท่ากับเส้น 75 | ขั้นตอนร่วม | `[[REFUND:75:120]] refund please` | `data-status="ALERT"` | R1 · FR-05 | E2E |
| TC-R1-3 | R1 สูงกว่าเส้น 75 | ขั้นตอนร่วม | `[[REFUND:76:120]] refund please` | `data-status="ALERT"` | R1 · FR-05 | E2E |
| TC-R1-4 | R1 หมวด CANCEL | ขั้นตอนร่วม | `[[CANCEL:75:120]] cancellation fee` | `data-status="ALERT"` | R1 · FR-05 | E2E |
| TC-R1-5 | R1 หมวด PAYMENT | ขั้นตอนร่วม | `[[PAYMENT:75:120]] card declined` | `data-status="ALERT"` | R1 · FR-05 | E2E |
| TC-R2-1 | R2 ต่ำกว่าเส้น 60 | ขั้นตอนร่วม | `[[ORDER:59:120]] where is it` | `data-status="WARN"` | R2 · FR-05 | E2E |
| TC-R2-2 | R2 เท่ากับเส้น 60 | ขั้นตอนร่วม | `[[ORDER:60:120]] where is it` | `data-status="OK"` | R2 · FR-05 | E2E |
| TC-R2-3 | R2 สูงกว่าเส้น 60 | ขั้นตอนร่วม | `[[ORDER:61:120]] where is it` | `data-status="OK"` | R2 · FR-05 | E2E |
| TC-R3-1 | R3 ต่ำกว่าเส้น 20 | ขั้นตอนร่วม | `[[ORDER:90:19]] where is it` | `data-status="WARN"` | R3 · FR-05 | E2E |
| TC-R3-2 | R3 เท่ากับเส้น 20 | ขั้นตอนร่วม | `[[ORDER:90:20]] where is it` | `data-status="OK"` | R3 · FR-05 | E2E |
| TC-R3-3 | R3 สูงกว่าเส้น 20 | ขั้นตอนร่วม | `[[ORDER:90:21]] where is it` | `data-status="OK"` | R3 · FR-05 | E2E |
| TC-R4-1 | R4 L = 4 | ขั้นตอนร่วม | `help` | `data-status="INVALID"` | R4 · FR-05 | E2E |
| TC-R4-2 | R4 L = 5 | ขั้นตอนร่วม | `helps` | `data-status="OK"` | R4 · FR-05 | E2E |
| TC-R4-3 | R4 L = 6 | ขั้นตอนร่วม | `help!!` | `data-status="OK"` | R4 · FR-05 | E2E |
| TC-R4-4 | R4 หมวดนอกรายการ | ขั้นตอนร่วม | `[[BILLING:90:120]] refund please` | `data-status="INVALID"` · `row-category` = `BILLING` ตามจริง | R4 · FR-05 | E2E |
| TC-PRI-1 | G7 R1 ชนกับ R3 | ขั้นตอนร่วม | `[[PAYMENT:90:10]] card declined` | `data-status="ALERT"` (ไม่ใช่ `WARN`) | G7 · R1 · R3 · FR-05 | E2E |
| TC-PRI-2 | G7 R1 ชนกับ R4 | ขั้นตอนร่วม | `[[REFUND:90:120]] hi` (L 2) | `data-status="INVALID"` (ไม่ใช่ `ALERT`) | G7 · R1 · R4 · FR-05 | E2E |
| TC-SSE-1 | สตรีมคำตอบร่าง | 1) S0 · หยุด 2) `staff1` ส่งข้อมูลทดสอบ 3) เปิด `/results/<id>` ของรายการนั้น 4) เปิด 5) อ่าน `reply-draft` `data-length` และ `data-status` ทุก ≤ 50 ms จน `data-status` เป็นสถานะสุดท้าย · นับ event ของ `EventSource` ในหน้า (PR-11) | `[[ORDER:90:120]] where is it` | `data-length` เพิ่มขึ้น **≥ 3 ครั้ง** ขณะ `data-status` ยังไม่ใช่สถานะสุดท้าย · สุดท้าย `data-status="OK"` `data-length="120"` · `data-ttft-ms` ตรงกับ `^[1-9][0-9]*$` · มีคำขอ `GET /api/items/<id>/stream` ที่ `content-type` เป็น `text/event-stream` · ได้ event `draft` ≥ 3 ครั้งก่อน `done` | FR-07 | E2E |

### 3.2 R4 เพิ่มเติม · ค่าขอบเสริม · ล็อกอิน

| รหัส | เรื่อง | ขั้นตอน | ข้อมูลทดสอบ | ผลที่คาดหวัง (ตรวจได้) | อ้างอิง | ระดับ |
|---|---|---|---|---|---|---|
| TC-R4-5 | หมวดตัวพิมพ์เล็ก (จาก EX-1 · แยกตาม PR-12) | ขั้นตอนร่วม | `[[refund:90:120]] refund please` | `row-category` = `REFUND` และ `data-status="ALERT"` · เหตุผล: PROBLEM.md หัวข้อ 4 ช่อง `category` "ตัวพิมพ์ใหญ่ ตัดช่องว่างหัวท้าย" เป็นกติกาแปลงค่าที่เว็บต้องทำ (ผลชี้ขาดของ D3 ใน PLAN-REVIEW.md) · ข้อขัดแย้ง: unit test ของผู้พัฒนา `lib/rules.test.ts:136` ตีความตรงข้าม | R4 · R1 · FR-05 | E2E |
| TC-R4-6 | ตัดช่องว่างหัวท้ายก่อนนับ L (แยกจาก TC-R4-5 · PR-12) | S0 → `staff1` ส่ง 3 บรรทัดในชุดเดียว → รอจบ | `␣␣helps␣␣` ⏎ `␣␣help␣␣` ⏎ `[[ORDER:90:120]]␣␣␣help␣␣` | บรรทัด 1 `OK` (L 5) · บรรทัด 2 `INVALID` (L 4) · บรรทัด 3 `INVALID` (L 4) | R4 · FR-05 | E2E |
| TC-RX-1 | ค่าขอบเสริมของ R1–R3 (PR-20) | S0 → `staff1` ส่ง 7 บรรทัดในชุดเดียว → รอจบ → อ่านทีละแถวตาม `data-item` | 1 `[[CANCEL:74:120]] cancellation fee` · 2 `[[PAYMENT:74:120]] card declined` · 3 `[[ACCOUNT:59:120]] reset my password` · 4 `[[REFUND:74:19]] refund please` · 5 `[[ORDER:90:0]] where is it` · 6 `[[ORDER:0:120]] where is it` · 7 `[[ORDER:100:120]] where is it` | 1 `WARN` · 2 `WARN` · 3 `WARN` (R2 ใช้ทุกหมวด) · 4 `WARN` · 5 `WARN` (R3) · 6 `WARN` (R2) · 7 `OK` | R1 · R2 · R3 · FR-05 | E2E |
| TC-AUTH-1 | ล็อกอินและ cookie | 1) ที่ `/login` กรอก `staff1` + `wrong-pass` 2) กรอก `nosuchuser` + `wrong-pass` 3) ล็อกอินถูกทีละบัญชีทั้ง 4 แล้วอ่าน URL และ cookie ของ session | รหัสผิด `wrong-pass` · รหัสถูก `Hw-test-pass` | ข้อ 1 และ 2: ยังอยู่ `/login` · `login-error` แสดงข้อความ**เดียวกัน**ทั้งสองกรณี · API ตอบ 401 · ข้อ 3: `staff1` `staff2` → `/submit` · `reviewer1` → `/results` · `admin1` → `/telemetry` · cookie มี `HttpOnly` และ `SameSite=Lax` | FR-01 · G12 | E2E |

### 3.3 กติกากลาง G1–G6 (ค่าขอบ)

| รหัส | เรื่อง | ขั้นตอน | ข้อมูลทดสอบ | ผลที่คาดหวัง (ตรวจได้) | อ้างอิง | ระดับ |
|---|---|---|---|---|---|---|
| TC-G1-1 | G1 เส้นล่าง 0 | S0 → `staff1` กด `submit-send` โดย textarea ว่าง และอีกครั้งด้วยบรรทัดช่องว่างล้วน | `""` · `"   "` | ปฏิเสธทั้ง 2 ครั้ง (422 · `submit-error` มีข้อความ) · `/results` มี 0 แถว | G1 · FR-02 | E2E |
| TC-G1-2 | G1 รับ 1 · 29 · 30 | S0 → `staff1` ส่ง 3 ชุดต่อกัน → รอจบ | `where is it <i>` จำนวน 1 · 29 · 30 บรรทัด | ไม่มี `submit-error` ทั้ง 3 ชุด (201) · `/results` มี 60 แถว · ชุด 30 ได้สถานะสุดท้ายครบภายใน 60 วินาทีนับจากกดส่ง | G1 · FR-02 · FR-03 · NFR-06 | E2E |
| TC-G1-3 | G1 เส้นบน 31 | S0 → `staff1` ส่ง 31 บรรทัด | `where is it <i>` × 31 | ปฏิเสธ (422) · `submit-error` บอกว่าเกิน 30 · `/results` มี **0** แถว (ไม่บันทึกบางส่วน) | G1 · FR-02 | E2E |
| TC-G2-1 | G2 เส้นบน 499 · 500 · 501 | S0 → `staff1` ส่ง 3 ชุดแยกกัน · ชุดที่ 3 มี 2 บรรทัด | ชุด 1 `a`×499 · ชุด 2 `a`×500 · ชุด 3 `where is it` ⏎ `a`×501 | ชุด 1 และ 2 รับ · ชุด 3 ปฏิเสธ (422) `submit-error` ระบุบรรทัดที่ 2 · `/results` มี 2 แถว (บรรทัด `where is it` ของชุด 3 ไม่ถูกบันทึก) | G2 · FR-02 | E2E |
| TC-G2-2 | G2 เส้นล่าง: บรรทัดว่าง · 1 ตัวอักษร · `\r\n` | S0 → `staff1` ส่ง 3 ชุดผ่านหน้าเว็บ แล้วส่ง 2 ชุดผ่าน API (PR-27) | ชุด 1 `where is it` ⏎⏎ `where is it` · ชุด 2 `where is it` ⏎ (ขึ้นบรรทัดท้าย · EX-2) · ชุด 3 `a` · API ชุด 4 `where is it\r\nwhere is it` · API ชุด 5 `where is it\n␣␣␣\nwhere is it` | ชุด 1 และ 2 ปฏิเสธทั้งชุด `submit-error` ระบุ "บรรทัดที่ 2" · ชุด 3 รับ แล้วได้ `data-status="INVALID"` (R4) · ชุด 4 รับ 201 นับ 2 รายการ · ชุด 5 ปฏิเสธ 422 ระบุบรรทัดที่ 2 · `/results` มี 3 แถว | G2 · R4 · FR-02 | E2E + API |
| TC-G2-3 | G2 ส่วนนำไม่นับ · นับ code point | S0 → `staff1` ส่ง 8 ชุดแยกกัน (PR-06) | 1 `[[ORDER:90:120]] ` + `a`×500 · 2 `ก`×500 · 3 `ก`×501 · 4 `😀`×500 · 5 `😀`×501 · 6 `กี่`×166 + `กก` (500 code point · 168 grapheme) · 7 ชุด 6 + `ก` (501) · 8 `[[ORDER:90:120]] ` + `a`×501 | รับ: 1 2 4 6 (ได้สถานะสุดท้าย `OK`) · ปฏิเสธ (422): 3 5 7 8 · `/results` มี 4 แถว | G2 · FR-02 | E2E |
| TC-G3-1 | G3 ด่วน 4 · 5 และชุดปกติเทียบ | S0 → `staff1` ติ๊ก `submit-urgent` (ตรวจว่า checked) ส่ง 4 บรรทัด → ติ๊กใหม่ (ตรวจว่า checked) ส่ง 5 บรรทัด → ไม่ติ๊ก ส่ง 1 บรรทัด → รอจบ (PR-15) | `where is it u<i>` × 4 และ × 5 · ปกติ `where is it n1` | รับทั้ง 3 ชุด · `/results` = **10** แถว · `data-urgent="true"` 9 แถว · `data-urgent="false"` 1 แถว (`n1`) | G3 · FR-02 | E2E |
| TC-G3-2 | G3 ด่วน 6 | S0 → `staff1` ติ๊กด่วน ส่ง 6 บรรทัด | `where is it u<i>` × 6 | ปฏิเสธ (422) · `submit-error` บอกว่าชุดด่วนเกิน 5 · `/results` มี 0 แถว | G3 · FR-02 | E2E |
| TC-G4-1 | G4 ด่วนติดกันไม่เกิน 4 ขณะมีปกติรอ | S0 → หยุด → `staff1` ส่งปกติ 10 → `staff1` ส่งด่วน 5 → `staff2` ส่งด่วน 5 → เปิด → รอจบ → `reviewer1` อ่าน `data-seq` `data-urgent` ทุกแถว | ปกติ `where is it n1…n10` · ด่วน `where is it ua1…ua5` และ `ub1…ub5` | เรียงตาม `data-seq` 1–20 ได้ `ด ด ด ด ป ด ด ด ด ป ด ด ป ป ป ป ป ป ป ป` · ด่วนทุกรายการมี `data-seq` < ปกติรายการที่ 3 (seq 13) · ในกลุ่มเดียวกันเรียงตามเวลาที่รับ (`ua1…ua5` ก่อน `ub1…ub5` · `n1` ก่อน `n2`) · `data-seq` ไม่ซ้ำ | G4 · FR-04 | E2E |
| TC-G4-2 | G4 ไม่มีปกติรอ | S0 → หยุด → `staff1` ส่งด่วน 5 → `staff2` ส่งด่วน 5 → เปิด → รอจบ | ด่วน 10 รายการ | `data-seq` 1–10 เป็นด่วนทั้งหมดติดกัน (ด่วนติดกันเกิน 4 ได้เมื่อไม่มีปกติรอ) | G4 · FR-04 | E2E |
| TC-G5-1 | G5 ลองซ้ำ 3 ครั้ง | S0 → จำจำนวนบรรทัดของ `nginx_access.log` (offset) → `staff1` ส่ง 3 บรรทัดในชุดเดียว → รอจบ → รออีก ≥ 3 วินาทีหลังแถว poison เป็น `ERROR` → นับเฉพาะบรรทัดใหม่ที่ `$uri` = `/v1/chat/completions` (PR-01) | `where is it fail2` ⏎ `where is it poison` ⏎ `where is it` | fail2: `OK` `data-attempts="3"` · poison: `ERROR` `data-attempts="3"` · บรรทัดที่ 3: `OK` `data-attempts="1"` · บรรทัดใหม่ใน log: status 500 = **5** (2 + 3) · status 200 = **2** · รวม **7** (ไม่มีครั้งที่ 4 ของ poison) | G5 · FR-04 | E2E |
| TC-G5-2 | G5 ส่งรายการ ERROR ใหม่ | S0 → `staff1` ส่ง 2 บรรทัด → รอจบ → offset ของ log → กด `resend` (`getByTestId('resend')`) ในแถว `ERROR` → รอจบ (PR-02 · PR-19) | `where is it poison` ⏎ `where is it ok` | ปุ่ม `resend` มีเฉพาะแถว `ERROR` (1 ปุ่ม) · หลังกดมีแถวใหม่ที่ `data-id` ใหม่ ข้อความเดิม `data-status="ERROR"` `data-attempts="3"` `data-unit="U1"` · แถวเดิมยังอยู่สถานะ `ERROR` · `/results` = 3 แถว · log บรรทัดใหม่ status 500 = **3** | G5 · FR-04 | E2E |
| TC-G6-1 | G6 เพดาน 200 และด่วนไม่ถูกกัน | S0 → หยุด → ส่งผ่าน API: `staff1` ปกติ 30 × 6 แล้ว `staff2` 19 (P = 199 · รับ) → ส่ง 1 (P + n = 200 · รับ) → ที่หน้าเว็บ `staff1` ส่ง 1 (201) → ส่งด่วน 5 ที่หน้าเว็บ → `admin1` อ่าน `telemetry-pending` | `where is it q<i>` | 199 และ 200 รับ (201) · ครั้งที่ 201: API ตอบ **429** + header `Retry-After: 60` · `submit-error` แสดงให้ลองใหม่ในอีก 1 นาที · ไม่มีแถวใหม่ · ด่วน 5 รับ · `telemetry-pending` = **200** · รวม 205 แถว | G6 · FR-03 · FR-10 | E2E + API |
| TC-G6-2 | G6 สูตร Retry-After | S0 → หยุด → ส่งผ่าน API ปกติ 30 × 6 + 20 (P = 200) → ส่งปกติ 8 → ส่งปกติ 9 ที่หน้าเว็บ → อ่าน header (PR-02) | ปกติ 8 · 9 บรรทัด | 8: 429 `Retry-After: 60` · 9: 429 `Retry-After: 120` (= max(60, ⌈9 ÷ 8⌉ × 60)) · `submit-error` บอก 2 นาที · ไม่มีแถวใหม่ (200 แถว) | G6 · FR-03 | API + E2E |
| TC-G6-3 | G6 นับ `PROCESSING` ใน P · ด่วนที่ค้างไม่ถูกนับ (PR-08) | S0 → (Dispatcher ทำงาน) `staff1` ส่งปกติ 16 รายการที่ตอบช้า → รอจนทั้ง 16 เป็น `PROCESSING` → หยุด → `staff2` ส่งด่วน 5 (ค้าง `QUEUED`) → ส่งผ่าน API ปกติ 30 × 6 (P = 196) → ส่ง 4 (P + n = 200) → ส่ง 1 ที่หน้าเว็บ (201) → `admin1` อ่าน `telemetry-pending` → เปิด → รอให้ 16 รายการจบ | ช้า `[[ORDER:90:2000]] slow p<i>` (สตรีม ~20 วินาที ให้ค่า P คงที่ตลอดช่วงตรวจ) · ปกติ `where is it q<i>` | 4 รับ (201) · 1 ได้ **429** `Retry-After: 60` · `telemetry-pending` = **200** (16 `PROCESSING` + 184 `QUEUED`) ขณะยังมีด่วน 5 ค้าง | G6 · FR-03 | E2E + API |
| TC-G6-4 | G6 ส่ง 2 ชุดพร้อมกัน (ล็อก · PR-08) | S0 → หยุด → ส่งผ่าน API ปกติ 30 × 6 (P = 180) → `staff1` และ `staff2` ส่งชุดปกติ 20 บรรทัดพร้อมกันด้วย `Promise.all` → `reviewer1` เปิด `/results` · `admin1` เปิด `/telemetry` | `where is it c<i>` | ได้ 201 **1** ชุด และ 429 **1** ชุด · `result-row` = 200 · `telemetry-pending` = 200 | G6 · FR-03 | E2E + API |

### 3.4 กติกากลาง G8–G12

| รหัส | เรื่อง | ขั้นตอน | ข้อมูลทดสอบ | ผลที่คาดหวัง (ตรวจได้) | อ้างอิง | ระดับ |
|---|---|---|---|---|---|---|
| TC-G8-1 | G8 ความยาวเหตุผล และเก็บประวัติ | S0 → `staff1` ส่ง `[[ORDER:50:120]] where is it` × 2 (WARN) → `reviewer1` เปิด `override-open` แถวที่ 1 เลือก `OK` กรอกเหตุผล 9 ตัว → กรอก 9 ตัวมีช่องว่างหัวท้าย → กรอก 10 ตัว → แถวที่ 2 กรอก 11 ตัว → แก้แถวที่ 1 ซ้ำเป็น `ALERT` → เปิด `/results/<id>` ของแถวที่ 1 (PR-17) | `ผิดหมวดนะ` (9) · `␣␣ผิดหมวดนะ␣␣` (9 หลังตัด) · `ผิดหมวดนะ1` (10) · `ผิดหมวดนะ12` (11) · `แก้ครั้งที่สองนะครับ` | 9 และ 9-หลังตัด: `override-error` มีข้อความ · `data-status` ยังเป็น `WARN` · 10 และ 11: รับ `data-status="OK"` · `data-original-status="WARN"` · `row-override` แสดงผู้แก้ `reviewer1` เวลา และเหตุผล · แก้ซ้ำ: `data-status="ALERT"` และ `data-original-status` ยังเป็น `WARN` · `override-history` มี 2 รายการ `WARN→OK` และ `OK→ALERT` ทั้งคู่ `data-by="reviewer1"` | G8 · FR-08 | E2E |
| TC-G8-2 | G8 ผู้ตรวจทานเท่านั้น · สถานะที่แก้ได้ | S0 → `staff1` ส่ง `[[ORDER:50:120]] where is it` และ `where is it poison` → รอจบ → `staff1` และ `admin1` เปิด `/results` → ยิง `POST /api/items/<id>/override` ด้วย cookie ของ `staff1` `admin1` และไม่มี cookie → `reviewer1` ยิงด้วย `status: "ERROR"` · แก้รายการ `ERROR` · หยุด แล้วส่ง 1 รายการ แก้รายการที่ยัง `QUEUED` (PR-17) | เหตุผล `ผิดหมวดนะ12` สถานะ `OK` | `staff1` ไม่เห็น `override-open` · `admin1` เปิด `/results` ไม่ได้ (พาไป `/login`) · API: `staff1` 403 · `admin1` 403 · ไม่ล็อกอิน 401 · สถานะยังเป็น `WARN` · `override-status` มีตัวเลือกเฉพาะ `OK` `WARN` `ALERT` `INVALID` · `status: "ERROR"` → 422 · แก้รายการ `ERROR` → 4xx (ปฏิเสธ) · แก้รายการ `QUEUED` → 4xx (ปฏิเสธ) | G8 · G12 · FR-08 · FR-11 | E2E + API |
| TC-G9-1 | G9 อัตราปกติ 60.0 · ไม่นับ INVALID · ตัวหาร 0 | S0 → `reviewer1` เปิด `/report` ก่อนส่ง (PR-25) → `staff1` ส่ง 5 บรรทัด → `staff2` ส่ง 2 บรรทัด → รอจบ → `reviewer1` เปิด `/report` | U1: `[[ORDER:90:120]] where is it a/b/c` + `[[ORDER:50:120]] where is it d/e` · U2: `help` ⏎ `help` | ก่อนส่ง: `report-row` 2 แถว (U1 U2) `data-total="0"` `data-ok-rate="NA"` · `report-date` = วันนี้ตามเวลา Asia/Bangkok · U1: `data-total="5"` `data-n-ok="3"` `data-n-warn="2"` `data-ok-rate="60.0"` `data-alert="none"` · U2: `data-total="2"` `data-n-invalid="2"` `data-ok-rate="NA"` `data-alert="none"` | G9 · G10 · FR-09 | E2E |
| TC-G9-2 | G9 ใช้สถานะหลังแก้ผล และสีแดง | S0 → เตรียมข้อมูลเหมือน TC-G9-1 → `reviewer1` แก้ OK 2 รายการของ U1 เป็น `WARN` และ WARN 1 รายการเป็น `ALERT` (เหตุผล ≥ 10 ตัว) → เปิด `/report` ใหม่ (PR-02) | เหตุผล `ทดสอบสีแดงของรายงาน` | U1: `data-n-ok="1"` `data-n-warn="3"` `data-n-alert="1"` `data-ok-rate="20.0"` **`data-alert="red"`** · แถวมีคำกำกับ (เช่น "ต่ำกว่าเกณฑ์") ไม่ใช่สีอย่างเดียว | G9 · G10 · FR-08 · FR-09 · NFR-07 | E2E |
| TC-G9-3 | G9 การปัดครึ่งขึ้น ผ่านหน้าเว็บ (PR-07) | รอบ ก: S0 → ส่งผ่าน API `staff1` OK 1 + WARN 2 · `staff2` OK 2 + WARN 1 → รอจบ → `reviewer1` เปิด `/report` · รอบ ข: S0 → `staff1` OK 1 + WARN 15 → รอจบ → เปิด `/report` | ข้อมูล OK / WARN สั้น (หัวข้อ 2) | รอบ ก: U1 `33.3` `red` · U2 `66.7` `none` · รอบ ข: U1 `6.3` `red` · U2 `NA` `none` | G9 · G10 · FR-09 | E2E |
| TC-G9-4 | G9 เส้นวันตามเวลาไทย (ไม่ขึ้นกับนาฬิกา · PR-05) | S0 → `staff1` ส่ง 3 รายการ → รอจบ → ตั้ง `submitted_at` ของ 3 รายการด้วย `docker exec <db> psql … UPDATE items SET submitted_at = …` (แก้ข้อมูลทดสอบ ไม่ใช่โค้ด) → `reviewer1` เปิด `/report` เลือก `report-date` = D แล้ว D+1 | D = `2026-12-01` · `2026-12-01T16:59:59Z` · `2026-12-01T17:00:00Z` · `2026-12-01T17:00:01Z` · ข้อความ OK สั้น | วัน D: U1 `data-total="1"` (23:59:59 น.) · วัน D+1: U1 `data-total="2"` (00:00:00 น. และ 00:00:01 น.) · วันนี้: U1 `data-total="0"` | G9 · FR-09 | E2E |
| TC-G9-5 | G9 ไม่นับ `ERROR` · ไม่นับรายการที่ยังไม่จบ (PR-03) | S0 → `staff1` ส่ง 2 บรรทัด → รอจบ → `reviewer1` เปิด `/report` → ดาวน์โหลด CSV → หยุด → `staff2` ส่ง 1 รายการ (ค้าง `QUEUED`) → เปิด `/report` ใหม่ | U1: `where is it poison` ⏎ `[[ORDER:90:120]] where is it` · U2: `where is it` | U1: `data-n-error="1"` `data-n-ok="1"` `data-total="2"` `data-ok-rate="100.0"` · CSV แถว U1 ช่อง `error` = 1 · U2 ขณะค้าง: `data-total="0"` `data-ok-rate="NA"` | G9 · G11 · FR-09 | E2E |
| TC-G10-1 | G10 เส้น 59.9 · 60.1 ผ่านหน้าเว็บ (PR-07) | S0 → ส่งผ่าน API ชุดละ ≤ 30 ขณะ Dispatcher ทำงาน: `staff1` OK 82 + WARN 55 (137) · `staff2` OK 83 + WARN 55 (138) → รอจบ → `reviewer1` เปิด `/report` · (60.0 ครอบโดย TC-G9-1) | ข้อมูล OK / WARN สั้น | U1 `data-ok-rate="59.9"` `data-alert="red"` · U2 `data-ok-rate="60.1"` `data-alert="none"` | G10 · G9 · FR-09 | E2E |
| TC-G11-1 | G11 ไฟล์ CSV | S0 → เตรียมข้อมูลเหมือน TC-G9-1 → `reviewer1` กด `report-export-csv` → อ่านไฟล์ที่ดาวน์โหลด → แก้ OK 2 → WARN และ WARN 1 → ALERT แล้วดาวน์โหลดอีกครั้ง → เปลี่ยน `report-date` เป็นเมื่อวาน แล้วดาวน์โหลด (PR-24) | — | บรรทัดแรก = `date,unit,total,ok,warn,alert,invalid,error,ok_rate` ตรงตัว · ไฟล์ 3 บรรทัด (หัว + U1 + U2) · `<วันนี้>,U1,5,3,2,0,0,0,60.0` · `<วันนี้>,U2,2,0,0,0,2,0,NA` · ทุกตัวเลขเท่ากับ `data-*` ของ `report-row` · หลังแก้ผล: `…,U1,5,1,3,1,0,0,20.0` · เมื่อวาน: U1 U2 `total` 0 `ok_rate` `NA` | G11 · FR-09 | E2E |
| TC-G12-1 | G12 ผู้ส่งงานเห็นเฉพาะหน่วยงานตัวเอง | S0 → `staff1` ส่ง `where is it U1 only` และ `where is it poison U1` → รอจบ → `staff2` เปิด `/results` · เปิด `/results/<id>` · ยิง `/api/items/<id>` · `/api/items/<id>/stream` · `POST /api/items/<id>/resubmit` (รายการ `ERROR` ของ U1) → ไม่ล็อกอินยิง `/api/items/<id>/stream` → `reviewer1` เปิด `/results` (PR-18) | — | `staff2`: 0 `result-row` · `/results/<id>` พาไป `/login` หรือ 403 · API ทั้งสามของ `staff2` 403 (หรือ 404 ที่ไม่บอกว่ามีรายการ) · stream ไม่ล็อกอิน 401 · `reviewer1` เห็น 2 แถว `data-unit="U1"` | G12 · FR-11 · FR-06 | E2E + API |
| TC-G12-2 | G12 ผู้ดูแลระบบดู telemetry อย่างเดียว | S0 → `staff1` ส่ง `where is it secret-T1` → รอจบ → หยุด → `staff1` ส่ง `where is it secret-T2` (ค้าง) → `admin1` เปิด `/submit` `/results` `/report` → ยิง `POST /api/submit` · `GET /api/items` · `GET /api/report` · `GET /api/report.csv` · `POST /api/items/<id>/resubmit` → เปิด `/telemetry` และ `GET /api/telemetry` (PR-10 · PR-18) | — | 3 หน้าแรกพาไป `/login` หรือ 403 · API ทั้งห้า 403 · `/telemetry` เปิดได้ · HTML ของหน้าและ JSON ของ `/api/telemetry` ไม่มีคำว่า `secret-T1` `secret-T2` หรือ `where is it` | G12 · FR-10 · FR-11 · NFR-05 | E2E + API |
| TC-G12-3 | G12 หน้าที่ไม่ใช่สิทธิ์ | `staff1` เปิด `/telemetry` `/report` และยิง `/api/report` `/api/report.csv` `/api/telemetry` · `reviewer1` เปิด `/submit` `/telemetry` และยิง `POST /api/items/<id>/resubmit` · ไม่ล็อกอินเปิด `/results` และยิง `/api/items` (PR-18) | — | ทุกหน้าพาไป `/login` หรือ 403 · API ของ `staff1` 403 · ส่งใหม่ของ `reviewer1` 403 · `/api/items` ไม่ล็อกอิน 401 | G12 · FR-11 | E2E + API |

### 3.5 หน้าผล · สตรีม · สถานะระบบ · การเปิดระบบ · ความลับ · เทรน

| รหัส | เรื่อง | ขั้นตอน | ข้อมูลทดสอบ | ผลที่คาดหวัง (ตรวจได้) | อ้างอิง | ระดับ |
|---|---|---|---|---|---|---|
| TC-UI-1 | แถวผลครบและอัปเดตเอง | S0 → หยุด → `staff1` ส่ง 1 บรรทัด → เปิด `/results` (ไม่รีโหลดอีก) → ตรวจแถวที่ค้าง (PR-25) → เปิด → รอ ≤ 10 วินาที | `[[REFUND:90:120]] refund please` | ขณะค้าง: `data-status="QUEUED"` `data-seq=""` `data-attempts="0"` · แถวเปลี่ยนเป็น `ALERT` โดยไม่รีโหลด · แถวแสดงข้อความต้นฉบับ `row-category` `REFUND` `row-intent` ไม่ว่าง `row-conf` `90%` และสถานะเป็นคำ (`row-status` ไม่ว่าง) · `data-item="1"` `data-unit="U1"` `data-urgent="false"` `data-original-status="ALERT"` `data-seq="1"` `data-attempts="1"` `data-upstream` (ไม่ว่าง) `data-request-id` (ไม่ว่าง) | FR-06 · NFR-07 | E2E |
| TC-UI-2 | 300 แถวในหน้าเดียว | S0 → ส่งผ่าน API `staff1` 30 บรรทัด × 10 ชุด (ได้ 429 ให้รอแล้วส่งซ้ำ) → เปิด `/results` | `where is it r1…r300` | `result-row` = **300** · ไม่มีตัวแบ่งหน้า · แถวแรกเป็น `r300` แถวสุดท้ายเป็น `r1` (ใหม่อยู่บน) · หน้าโหลดถึงแถวแรก ≤ 5,000 ms | FR-06 · NFR-07 | E2E |
| TC-UI-3 | จอ 390 px | S0 → ส่งผ่าน API `staff1` 3 รายการ (รวมข้อความยาว 200 ตัว) → รอจบ → ตั้ง viewport 390 × 844 → เปิด `/login` · `/submit` (`staff1`) · `/results` · `/results/<id>` · `/report` · กด `override-open` (`reviewer1`) · `/telemetry` (`admin1`) (PR-02 · PR-23) | ข้อมูลที่เตรียมในข้อนี้ | ทุกหน้า `document.documentElement.scrollWidth` ≤ 390 · `submit-send` `override-open` `override-submit` `report-export-csv` อยู่ในจอและกดได้ · มี `build-stamp` · ตาราง `/report` เลื่อนจน `data-ok-rate` และคำกำกับอยู่ในจอได้ · EX-3 (ตารางกว้างกว่าจอในกล่องเลื่อน) เป็นข้อสังเกต ไม่ทำให้ไม่ผ่าน | NFR-07 · FR-06 · FR-09 | E2E |
| TC-SSE-2 | เปิดหน้ารายละเอียดกลางคัน | S0 → หยุด → `staff1` ส่ง → เปิด → รอ 1.5 วินาที → เปิด `/results/<id>` → อ่าน `reply-draft` `data-length` ทันทีและอีก 1 วินาที → รอจบ | `[[ORDER:90:600]] long draft please` | ครั้งแรกความยาว > 0 (ได้ `snapshot` ของส่วนที่มาแล้ว) · 1 วินาทีต่อมายาวขึ้น · สุดท้ายยาว 600 และมีแต่ค่าของ `reply` (ตัว `x` ล้วน ไม่มี `{` หรือ `"category"`) · `data-ttft-ms` จำนวนเต็ม > 0 | FR-07 | E2E |
| TC-TEL-1 | กระจายงาน 2 upstream และ telemetry | S0 → offset ของ log → `staff1` ส่ง 30 บรรทัดที่หน้าเว็บ → จับเวลาจนจบ → `admin1` เปิด `/telemetry` → อ่านบรรทัดใหม่ของ `nginx_access.log` | `where is it t<i>` × 30 | จบครบ 30 ภายใน **60 วินาที** · `upstream-row` 2 แถว `data-state="up"` และ `data-count` > 0 ทั้งคู่ (รวม = 30) · `telemetry-pending` = 0 · `data-request-id` ทั้ง 30 อยู่ในบรรทัดใหม่ของ log · บรรทัดใหม่มี upstream 2 ที่อยู่ | FR-10 · FR-13 · NFR-06 | E2E |
| TC-TEL-2 | Failover เมื่อ upstream ดับ | S0 → หา IP ของ mock-ai-0 และ mock-ai-1 ด้วย `docker inspect` (PR-09) → offset ของ log → `docker compose -p $COMPOSE_PROJECT_NAME stop mock-ai-1` → รอ 10 วินาที → `staff1` ส่ง 20 บรรทัด → รอจบ → `admin1` เปิด `/telemetry` → `docker compose -p $COMPOSE_PROJECT_NAME start mock-ai-1` (ทำใน `finally` เสมอ) แล้วรอ healthy | `where is it f<i>` × 20 | 20 แถวได้สถานะสุดท้ายที่ไม่ใช่ `ERROR` · แถวของ IP mock-ai-0 `data-state="up"` และ `data-count` = **20** · ทุกบรรทัดใหม่ของ log จบที่ mock-ai-0 (ที่อยู่สุดท้ายใน `$upstream_addr`) · ถ้า log มีการลองไป mock-ai-1 แล้ว แถวของ IP นั้นต้อง `data-state="down"` · ถ้าไม่มีแถวของ mock-ai-1 เลย ให้ผ่านได้เฉพาะเมื่อ log ไม่มีการลองไป mock-ai-1 (บันทึกว่า "ไม่มีแถว") · ห้ามมีแถวของ mock-ai-1 ที่ `up` | FR-10 · FR-13 · FR-04 | E2E |
| TC-ENV-1 | เปิดระบบ 3 คำสั่ง และ build-stamp | รันเป็นข้อสุดท้าย บน **project แยก** `cwn6b-qa-env` พอร์ต 3473 (ไม่แตะ stack หลัก · PR-04): 1) `cp -n .env.example .env` และตรวจว่า `.env` เท่ากับ `.env.example` 2) `WEB_PORT=3473 docker compose -p cwn6b-qa-env up -d --build` จับเวลาจนได้ `/api/health` 200 3) เปิดทุกหน้า (ส่ง 1 รายการเพื่อเปิด `/results/<id>`) 4) ยิง `POST /api/test/reset` ไม่มี `X-Test-Key` และ key ผิด แล้วตรวจว่ารายการยังอยู่ 5) สร้าง `web` ใหม่ด้วย `ENABLE_TEST_API=0` แล้วยิง reset ด้วย key ถูก (PR-16) 6) `docker compose -p cwn6b-qa-env down -v --rmi local` | `.env.example` ตามที่ commit | health ตอบ 200 `{"status":"ok"}` ภายใน **600 วินาที** · ทุกหน้า (`/login` `/submit` `/results` `/results/<id>` `/report` `/telemetry`) มี `build-stamp` แสดง `hw-6b-lraogo` · `mock` · commit สั้นเท่ากับ `git rev-parse --short HEAD` · เวลา UTC · reset ไม่มี key / key ผิด → **403** และรายการยังอยู่ · `ENABLE_TEST_API=0` → **404** | FR-14 · NFR-06 | E2E + API |
| TC-SEC-1 | key · ความลับ · config ฝั่ง GPU | 1) จากใน container `web` ยิง `POST http://nginx:8080/v1/chat/completions` ไม่มี `Authorization` และ `Bearer wrong` 2) `docker logs <web>` ค้นข้อความลูกค้าที่ชุดทดสอบส่ง 3) `git grep -nE 'sk-[A-Za-z0-9]{20,}\|hf_[A-Za-z0-9]{20,}\|AKIA[0-9A-Z]{16}\|ghp_[A-Za-z0-9]{20,}\|BEGIN [A-Z ]*PRIVATE KEY'` และ `git ls-files` หาไฟล์ `.env` 4) เปิดทุกหน้าในเบราว์เซอร์ แล้วค้นค่า `AI_API_KEY` `TEST_KEY` `POSTGRES_PASSWORD` ของ `.env` ในทุกไฟล์ `/_next/static/**` ที่หน้าโหลด 5) ตรวจ `hw/app/ai/serve/nginx.conf` (PR-16) | ข้อความ `where is it` · `refund please` | 1) **401** ทั้งสองแบบ 2) พบข้อความลูกค้า **0** บรรทัด 3) ไม่พบ pattern ของ key จริง · ไม่มีไฟล์ `.env` ใน git 4) ไม่พบค่าลับในไฟล์ JS/CSS ที่เบราว์เซอร์โหลด 5) มี `least_conn` · upstream `8001` และ `8002` · `proxy_buffering off` · `return 401` เมื่อ key ผิด | NFR-05 · FR-13 · FR-04 | API + Static |
| TC-TRN-1 | split จาก SEED คำนวณซ้ำได้ | อ่าน NONCE จาก env `NONCE` หรือไฟล์ `hw/NONCE` → `SEED = int(sha256(NONCE)[:8], 16)` → `กองเทรน` (i mod 10 ∈ 0–7) และ `กอง validation` (i mod 10 = 8) จาก 26,872 แถว → `rng = random.Random(SEED)` · `sorted(rng.sample(เทรน, 8000))` แล้ว `sorted(rng.sample(validation, 800))` → เทียบกับ `hw/results/train/split.json` key `train` และ `validation` (PR-13) | SEED ตามสูตรในโจทย์กลาง | รายการเลขแถวตรงกัน 100% · ขนาด 8,000 และ 800 · ไม่มีแถวที่ i mod 10 = 9 · ไม่มีเลขแถวซ้ำระหว่างชุดเทรนกับ validation · ถ้ายังไม่มี NONCE หรือ `split.json` = **ไม่ผ่าน** (จัดเป็น "แผนผิด: ข้อนี้พึ่งผลระยะ M ที่ยังไม่เกิด" และไม่นับใน EC-3) | FR-12 · NFR-08 | Static |

## 4. Traceability FR/BR → Test Case

### 4.1 Functional Requirements (14 ข้อ)

| Requirement | Test Case | จำนวน |
|---|---|---|
| FR-01 ล็อกอิน | TC-AUTH-1 | 1 |
| FR-02 ส่งข้อความเป็นชุด | TC-G1-1 · TC-G1-2 · TC-G1-3 · TC-G2-1 · TC-G2-2 · TC-G2-3 · TC-G3-1 · TC-G3-2 | 8 |
| FR-03 Outbox และเพดานคิว | TC-G1-2 · TC-G6-1 · TC-G6-2 · TC-G6-3 · TC-G6-4 | 5 |
| FR-04 Dispatcher | TC-G4-1 · TC-G4-2 · TC-G5-1 · TC-G5-2 · TC-TEL-2 · TC-SEC-1 | 6 |
| FR-05 คิดสถานะ | TC-R1-1 · TC-R1-2 · TC-R1-3 · TC-R1-4 · TC-R1-5 · TC-R2-1 · TC-R2-2 · TC-R2-3 · TC-R3-1 · TC-R3-2 · TC-R3-3 · TC-R4-1 · TC-R4-2 · TC-R4-3 · TC-R4-4 · TC-R4-5 · TC-R4-6 · TC-RX-1 · TC-PRI-1 · TC-PRI-2 | 20 |
| FR-06 หน้าผล | TC-UI-1 · TC-UI-2 · TC-UI-3 · TC-G12-1 | 4 |
| FR-07 สตรีมคำตอบร่าง | TC-SSE-1 · TC-SSE-2 | 2 |
| FR-08 แก้ผล | TC-G8-1 · TC-G8-2 · TC-G9-2 | 3 |
| FR-09 รายงานรายวัน | TC-G9-1 · TC-G9-2 · TC-G9-3 · TC-G9-4 · TC-G9-5 · TC-G10-1 · TC-G11-1 · TC-UI-3 | 8 |
| FR-10 สถานะระบบ | TC-G6-1 · TC-G12-2 · TC-TEL-1 · TC-TEL-2 | 4 |
| FR-11 สิทธิ์ตามบทบาท | TC-G8-2 · TC-G12-1 · TC-G12-2 · TC-G12-3 | 4 |
| FR-12 เทรนและวัดผล | TC-TRN-1 | 1 |
| FR-13 Serving | TC-TEL-1 · TC-TEL-2 · TC-SEC-1 | 3 |
| FR-14 โหมดจำลอง API ทดสอบ build-stamp | TC-ENV-1 | 1 |

### 4.2 Business Rules (16 ข้อ)

| Rule | Test Case | จำนวน |
|---|---|---|
| G1 ขนาดชุด | TC-G1-1 · TC-G1-2 · TC-G1-3 | 3 |
| G2 ขนาดรายการ | TC-G2-1 · TC-G2-2 · TC-G2-3 | 3 |
| G3 งานด่วน | TC-G3-1 · TC-G3-2 | 2 |
| G4 ลำดับ 4 : 1 | TC-G4-1 · TC-G4-2 | 2 |
| G5 ลองซ้ำ 3 ครั้ง | TC-G5-1 · TC-G5-2 | 2 |
| G6 เพดาน 429 | TC-G6-1 · TC-G6-2 · TC-G6-3 · TC-G6-4 | 4 |
| G7 ลำดับสถานะ | TC-PRI-1 · TC-PRI-2 | 2 |
| G8 การแก้ผล | TC-G8-1 · TC-G8-2 | 2 |
| G9 อัตราปกติรายวัน | TC-G9-1 · TC-G9-2 · TC-G9-3 · TC-G9-4 · TC-G9-5 · TC-G10-1 | 6 |
| G10 สีแดงในรายงาน | TC-G9-1 · TC-G9-2 · TC-G9-3 · TC-G10-1 | 4 |
| G11 ไฟล์ CSV | TC-G11-1 · TC-G9-5 | 2 |
| G12 สิทธิ์ | TC-AUTH-1 · TC-G8-2 · TC-G12-1 · TC-G12-2 · TC-G12-3 | 5 |
| R1 เรื่องเงิน | TC-R1-1 · TC-R1-2 · TC-R1-3 · TC-R1-4 · TC-R1-5 · TC-PRI-1 · TC-PRI-2 · TC-R4-5 · TC-RX-1 | 9 |
| R2 ไม่มั่นใจ | TC-R2-1 · TC-R2-2 · TC-R2-3 · TC-RX-1 | 4 |
| R3 คำตอบร่างสั้น | TC-R3-1 · TC-R3-2 · TC-R3-3 · TC-PRI-1 · TC-RX-1 | 5 |
| R4 ข้อความใช้ไม่ได้ | TC-R4-1 · TC-R4-2 · TC-R4-3 · TC-R4-4 · TC-R4-5 · TC-R4-6 · TC-PRI-2 · TC-G2-2 | 8 |

### 4.3 ค่าขอบของ G1–G12 ที่ครอบ

| กติกา | ค่าขอบตาม REQUIREMENTS.md | Test Case |
|---|---|---|
| G1 | 0 · 1 · 2(ครอบด้วย 29) · 29 · 30 · 31 | TC-G1-1 · TC-G1-2 · TC-G1-3 |
| G2 | 0 (บรรทัดว่าง · ช่องว่างล้วนกลางชุด) · 1 · 499 · 500 · 501 · ส่วนนำ 500/501 · ภาษาไทย 500/501 · emoji 500/501 · grapheme ≠ code point · `\r\n` | TC-G2-1 · TC-G2-2 · TC-G2-3 |
| G3 | 4 · 5 · 6 | TC-G3-1 · TC-G3-2 |
| G4 | ด่วนติดกัน 3 → ด่วน · 4 → ปกติ · 5 ขณะมีปกติรอ = ผิด · ไม่มีปกติรอ → ติดกันได้ | TC-G4-1 · TC-G4-2 |
| G5 | ล้ม 2 ครั้งแล้วสำเร็จ · ล้ม 3 ครั้ง → ERROR · ไม่มีครั้งที่ 4 · ส่งใหม่ | TC-G5-1 · TC-G5-2 |
| G6 | P + n = 199 · 200 · 201 · เกิน 8 → 60 · เกิน 9 → 120 · ด่วนไม่ถูกนับ · `PROCESSING` ถูกนับ · 2 ชุดพร้อมกัน | TC-G6-1 … TC-G6-4 |
| G7 | R1+R3 → ALERT · R1+R4 → INVALID | TC-PRI-1 · TC-PRI-2 |
| G8 | 9 · 10 · 11 · 9 หลังตัดช่องว่าง · ประวัติ 2 ครั้ง · สถานะเป้าหมายนอก 4 ค่า | TC-G8-1 · TC-G8-2 |
| G9 | 1/3 · 1/16 · 2/3 · 0/0 → NA · 23:59:59 · 00:00:00 · 00:00:01 · หลังแก้ผล · ไม่นับ ERROR · ไม่นับรายการที่ยังไม่จบ | TC-G9-1 … TC-G9-5 |
| G10 | 59.9 · 60.0 · 60.1 · 20.0 (ผ่านหน้าเว็บทั้งหมด) | TC-G10-1 · TC-G9-1 · TC-G9-2 · TC-G9-3 |
| G11 | ลำดับคอลัมน์ · ตัวเลขตรง `report-row` · หลังแก้ผล · วันอื่น · ช่อง `error` | TC-G11-1 · TC-G9-5 |
| G12 | 4 บทบาท × หน้า/API/SSE/ส่งใหม่/รายงาน/telemetry | TC-AUTH-1 · TC-G8-2 · TC-G12-1 … TC-G12-3 |

### 4.4 Non-Functional Requirements → Test Case (PR-28)

| NFR | Test Case | หมายเหตุ |
|---|---|---|
| NFR-01 ความเร็วของคำตอบร่าง | — | วัดในระยะ C (GPU จริง) · ในโหมดจำลองตรวจแค่ว่า `data-ttft-ms` เป็นจำนวนเต็ม (TC-SSE-1) |
| NFR-02 ความสำเร็จของคำขอ | — | วัดในระยะ C |
| NFR-03 คุณภาพของโมเดล | — | วัดในระยะ M |
| NFR-04 ทนความเสียหาย | TC-TEL-2 (โหมดจำลอง) | ค่าจริงวัดในระยะ C |
| NFR-05 ความลับของข้อมูลลูกค้า | TC-SEC-1 · TC-G12-2 | |
| NFR-06 เวลาเปิดระบบและเวลาจบชุด | TC-ENV-1 · TC-G1-2 · TC-TEL-1 | |
| NFR-07 ใช้งานได้จริง | TC-UI-1 · TC-UI-2 · TC-UI-3 · TC-G9-2 | |
| NFR-08 เวลาเทรน | TC-TRN-1 (เฉพาะ split) | เวลาเทรนวัดในระยะ M |

### 4.5 การตรวจด้วยสคริปต์

สคริปต์ [`check_plan.py`](check_plan.py) อ่านไฟล์นี้กับ `docs/REQUIREMENTS.md` แล้วตรวจ 6 ข้อ: (1) รหัส TC ในตารางหัวข้อ 3 ไม่ซ้ำ (2) จำนวน TC อยู่ในช่วง 40–70 (3) มี TC ขั้นต่ำ 18 รหัสของโจทย์ครบ (4) ทุก FR และ BR ใน REQUIREMENTS.md ปรากฏในตาราง Traceability และมี TC ≥ 1 ข้อ (5) TC ทุกรหัสที่อ้างใน Traceability มีอยู่จริงในหัวข้อ 3 (6) ทุก TC ในหัวข้อ 3 ถูกอ้างใน Traceability อย่างน้อย 1 ครั้ง

ผลที่รันจริง (`python3 hw/test/check_plan.py`) หลังแก้ตาม PLAN-REVIEW:

```
[PASS] รหัส TC ไม่ซ้ำ · 59 รหัส · ซ้ำ 0
[PASS] จำนวน TC อยู่ในช่วง 40–70 · 59 ข้อ
[PASS] TC ขั้นต่ำของโจทย์ครบ 18 · ขาด 0
[PASS] ทุก FR (14 ข้อ: FR-01…FR-14) มี TC ≥ 1 · ไม่มี TC: 0
[PASS] Traceability ของ FR ตรงกับคอลัมน์อ้างอิงของ TC · ไม่ตรง: 0
[PASS] ทุก BR (16 ข้อ: G1…R4) มี TC ≥ 1 · ไม่มี TC: 0
[PASS] Traceability ของ BR ตรงกับคอลัมน์อ้างอิงของ TC · ไม่ตรง: 0
[PASS] TC ที่อ้างใน Traceability มีอยู่จริง · ไม่มีในหัวข้อ 3: 0
[PASS] ทุก TC ถูกอ้างใน Traceability · ไม่ถูกอ้าง: 0
จำนวนตามกลุ่ม: AUTH 1 · ENV 1 · G 28 · PRI 2 · R 17 · RX 1 · SEC 1 · SSE 2 · TEL 2 · TRN 1 · UI 3
สรุป: ผ่านทุกข้อ
# exit code 0 · รันเมื่อ 2026-12-21 หลังแก้ตาม PLAN-REVIEW
```

## 5. Exit Criteria

ระยะ D4 ถือว่าจบเมื่อเป็นจริงครบทุกข้อ

| # | เงื่อนไข | ค่า |
|---|---|---|
| EC-1 | Test Case ที่รันแล้วและมีผลบันทึกใน `TEST-REPORT.md` | **59 / 59 (100%)** |
| EC-2 | Test Case ขั้นต่ำของโจทย์หัวข้อ 9 ที่ผ่าน | **18 / 18 (100%)** |
| EC-3 | Test Case ที่ผ่าน **ไม่นับ TC-TRN-1** (พึ่งผลระยะ M · PR-13) | **≥ 56 / 58 (≥ 96%)** และข้อที่ไม่ผ่านต้องไม่ใช่ข้อที่อ้าง G1–G8 หรือ G12 · TC-TRN-1 รายงานแยก |
| EC-4 | ข้อที่ไม่ผ่านที่จัดสาเหตุแล้ว (เว็บผิด / แผนผิด / สคริปต์ผิด) | **100%** |
| EC-5 | FR และ BR ที่มี Test Case ซึ่งรันแล้วอย่างน้อย 1 ข้อ | **30 / 30** (FR 14 + BR 16) |
| EC-6 | GIF ใน `hw/evidence/gif/` | **1 ไฟล์ต่อ 1 Test Case (59 ไฟล์)** · 10 fps · กว้าง 960 px · แต่ละไฟล์ ≤ 3 MB และ ≤ 20 วินาที · รวม **≤ 60 MB** |
| EC-7 | ความนิ่งของผล | รันทั้งชุด 2 รอบติดกัน ผลต่างกัน **≤ 1** Test Case · ใช้เวลารันทั้งชุด ≤ 30 นาที |

## 6. ความเสี่ยงของแผน

| ความเสี่ยง | ผลกระทบ | วิธีลด |
|---|---|---|
| Test Case ที่ต้องหยุด Dispatcher ชนกันถ้ารันขนาน | `data-seq` และ P เพี้ยน | รัน Playwright แบบ `workers: 1` · reset ก่อนทุกข้อ · ทุกข้อตั้งต้นเอง |
| TC-TEL-2 หยุด container | ข้อถัดไปเหลือ upstream ตัวเดียว | `docker compose -p cwn6b-qa start mock-ai-1` ใน `finally` และรอ healthy |
| TC-ENV-1 สร้างระบบใหม่ | ลบข้อมูลของ stack หลัก หรือของ project อื่น | ใช้ project แยก `cwn6b-qa-env` ระบุ `-p` ทุกคำสั่ง · ลบเฉพาะ project นั้นตอนจบ · รันเป็นข้อสุดท้าย |
| TC-G6-3 รายการช้ายังสตรีมอยู่ตอนข้อถัดไป reset | ตัวส่งของ Dispatcher ไม่ว่าง ข้อถัดไปช้า | รอให้ 16 รายการจบก่อนจบข้อ |
| TC-G9-4 แก้ `submitted_at` ในฐานข้อมูล | เป็นการแก้ข้อมูล ไม่ใช่ผ่านหน้าเว็บ | แก้เฉพาะ 3 รายการของข้อนั้นใน stack ทดสอบ · ไม่แตะโค้ด · บันทึกคำสั่งใน TEST-REPORT |
| TC-R4-5 อาจเป็น "แผนผิด" ถ้าผู้สอนถือว่าส่วนนำของโหมดจำลองต้องเป็นตัวพิมพ์ใหญ่ | ตัดสินผิด | D3 ชี้ขาดแล้วว่าค่าที่คาดถูก (PLAN-REVIEW) · TEST-REPORT อ้าง PROBLEM.md หัวข้อ 4 และ `lib/rules.test.ts:136` |
| TC-TRN-1 ขึ้นกับผลระยะ M ที่ยังไม่มี | ไม่ผ่านเพราะยังไม่มีไฟล์ | ไม่นับใน EC-3 · จัดเป็น "แผนผิด" (ใส่ข้อที่พึ่งผลระยะ M ไว้ในชุด D4) และรันซ้ำหลังระยะ M |
