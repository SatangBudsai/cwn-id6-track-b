# e2e · Playwright ของ SupportTriage

ชุดทดสอบตาม [`../TEST-PLAN.md`](../TEST-PLAN.md) (59 Test Case · ชื่อ test ขึ้นต้นด้วยรหัส TC) · ผลอยู่ใน [`../TEST-REPORT.md`](../TEST-REPORT.md)

```bash
cd hw/test/e2e
npm ci                                   # @playwright/test 1.65.1 · ffmpeg-static
BASE_URL=http://127.0.0.1:3472 COMPOSE_PROJECT_NAME=cwn6b-qa npx playwright test   # worker เดียว · reset ก่อนทุกข้อ
npm run gif                              # วิดีโอ → hw/evidence/gif/<รหัส TC>.gif (10 fps · 960 px · ≤ 3 MB · ≤ 20 วินาที)
npm run summary                          # แถวตารางผลรายข้อ
npm run check                            # รหัส TC ในแผน = test = TEST-REPORT = GIF และเพดานของ GIF
```

| ตัวแปร | ค่าเริ่มต้น | ใช้ทำอะไร |
|---|---|---|
| `BASE_URL` | `http://127.0.0.1:3472` | เว็บที่ทดสอบ |
| `COMPOSE_PROJECT_NAME` | `cwn6b-qa` | project ของ docker ที่ TC-TEL-2 หยุด/เปิด `mock-ai-1` และ TC-G9-4 ใช้ `psql` |
| `TEST_KEY` | `hw-test-key` | header `X-Test-Key` ของ API ทดสอบ |
| `ENV_PROJECT` · `ENV_PORT` | `cwn6b-qa-env` · `3473` | project แยกของ TC-ENV-1 (สร้างแล้วลบเองตอนจบ) |
| `NONCE` | — | TC-TRN-1 (หรือไฟล์ `hw/NONCE`) |
| `PLAYWRIGHT_BROWSERS_PATH` | `/ms-playwright` | ที่อยู่ Chromium 1255 |

- `tests/01-rules` R1–R4 G7 · `02-sse-ui` `02b-ui390` สตรีมและหน้าผล · `03-auth-g1-g3` · `04-g4-g6` · `05-g8-g12` · `06-tel-sec-trn` · `99-env` (รันท้ายสุด)
- `lib/helpers.ts` ล็อกอิน ส่งงาน รอสถานะ log ของ NGINX docker และ `verdict()` ที่วางแถบผลตรวจบนหน้าเว็บสำหรับ GIF · `lib/fixtures.ts` reset และบันทึกจุดตัดสิน
- `runs/` เก็บผลดิบของรอบ A B C ที่ใช้ใน TEST-REPORT · `test-results/` และวิดีโอดิบไม่ commit (ดู `.gitignore`)
- ระยะ D5: รันคำสั่งเดียวกันกับเว็บที่เปิด `BUG_MODE=1` แล้วเทียบกับ `runs/results-C.json`
