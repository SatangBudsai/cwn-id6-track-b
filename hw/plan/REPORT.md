# REPORT · cwn6b

**run:** `cwn6b-20261220-225522` · `/workspace/.agent-team/cwn6b-20261220-225522` · โจทย์: สร้างระบบ SupportTriage (แทร็ก B จัดหมวดข้อความและสตรีมคำตอบร่าง) ป้ายเครื่อง hw-6b-lraogo: เว็บ Next.js พอร์ต 3430 + PostgreSQL Outbox + Dispatcher + โหมดจำลอง (nginx · mock-ai-0 · mock-ai-1) เปิดด้วย docker compose 3 คำสั่ง และชุด AI: เทรน QLoRA ของ Qwen3-4B-Instruct-2507 · vLLM บน 2 GPU · วัดผล · loadgen แบบสตรีม · failover · Live Training Dashboard ตามสเปกใน /workspace/plans/cwn6b/spec/ ทุกข้อ

## ตารางบล็อก (แผน vs จริง)

| บล็อก | สกิล | บัญชีแผน | บัญชีจริง | นาทีแผน | นาทีจริง | tokens (ไม่รวม cache read) | ครั้ง | สถานะ | ไฟล์ผล |
|---|---|---|---|---|---|---|---|---|---|
| **B01** | 🧠 yolo | yolo1(ทำ) | yolo1(ทำ) | 2.17 | 3.63 | 50,664 | 1 | ok | ✅ docker-compose.yml |
| B02 | 🏆 best_of | yolo1(ตอบ), yolo2(ตอบ), yolo2(ตัดสิน) | yolo1(ตอบ), yolo1(ตัดสิน) | 2.82 | 1.68 | 23,849 | 3 | ok | ✅ web/public/logo.svg |
| **B03** | 🧠 yolo | yolo1(ทำ) | yolo1(ทำ) | 5.42 | 1.40 | 45,011 | 1 | ok | ✅ web/db/schema.sql |
| B04 | 🧠 yolo | yolo1(ทำ) | yolo1(ทำ) | 5.42 | 5.20 | 111,548 | 1 | ok | ✅ web/lib/rules.ts |
| B05 | 🧠 yolo | yolo1(ทำ) | yolo1(ทำ) | 2.17 | 2.82 | 37,751 | 1 | ok | ✅ nginx/nginx.conf |
| B06 | 🔍 review | yolo1(ทำ), yolo2(ตรวจ) | yolo1(ทำ), yolo1(ตรวจ) | 14.09 | 8.78 | 202,816 | 2 | ok | ✅ web/dispatcher/index.ts |
| **B07** | 🧠 yolo | yolo1(ทำ) | yolo1(ทำ) | 10.84 | 9.45 | 179,336 | 1 | ok | ✅ web/app/api/submit/route.ts |
| **B08** | 🧠 yolo | yolo1(ทำ) | yolo1(ทำ) | 10.84 | 8.75 | 186,573 | 1 | ok | ✅ web/app/results/page.tsx |
| B09 | 🔍 review | yolo1(ทำ), yolo2(ตรวจ) | yolo1(ทำ), yolo1(ตรวจ) | 14.09 | 16.73 | 294,622 | 2 | ok | ✅ ai/train/train.py |
| B10 | 🧠 yolo | yolo1(ทำ) | yolo1(ทำ) | 5.42 | 8.47 | 148,110 | 1 | ok | ✅ ai/serve/cluster.sh |
| B11 | 🧠 yolo | yolo1(ทำ) | yolo1(ทำ) | 5.42 | 7.20 | 147,569 | 1 | ok | ✅ ai/loadgen/loadgen.py |
| B13 | ⚖️ debate | yolo1(ตอบ), yolo2(ตอบ), yolo2(ตัดสิน) | yolo1(ตอบ), yolo1(ตัดสิน) | 2.82 | 2.93 | 136,802 | 3 | ok | ✅ web/dispatcher/expected.json |
| **B12** | 🧠 yolo | yolo1(ทำ) | yolo1(ทำ) | 5.42 | 11.30 | 103,207 | 1 | ok | ✅ TEST.md |

- tokens รวมของบล็อก **1,667,858** = ผลรวมจาก ledger ของ run (19 การเรียก) **1,667,858** ✅ ตรงกัน
- การเรียกที่ไม่ใช่บล็อก (ตรวจความพร้อม ฯลฯ): 0 ครั้ง · 0 tokens (ไม่นับในตาราง)
- เวลารวม: แผน 34.7 นาที · จริง 76.1 นาที
- บล็อกเสร็จ 13/13

## ภาพ

![Gantt จริง](gantt-actual.png)

![แผน vs จริง](compare.png)

## ความต่างระหว่างแผนกับของจริง

- B02: แผน yolo1(ตอบ), yolo2(ตอบ), yolo2(ตัดสิน) → จริง yolo1(ตอบ), yolo1(ตัดสิน)
- B06: แผน yolo1(ทำ), yolo2(ตรวจ) → จริง yolo1(ทำ), yolo1(ตรวจ)
- B09: แผน yolo1(ทำ), yolo2(ตรวจ) → จริง yolo1(ทำ), yolo1(ตรวจ)
- B13: แผน yolo1(ตอบ), yolo2(ตอบ), yolo2(ตัดสิน) → จริง yolo1(ตอบ), yolo1(ตัดสิน)
- แผนให้ `yolo2` ตรวจและตัดสิน แต่บัญชีนี้ไม่ได้ล็อกอินตลอดการรัน จึงใช้ `yolo1` แทนโดยเริ่มบทสนทนาใหม่ ผู้ตรวจไม่เห็นบทสนทนาของผู้เขียน

## ตัวปรับเวลา k (calib.json)

`/workspace/plans/calib.json`: {"yolo": 0.4753, "best_of": 0.2591, "review": 0.3925, "debate": 0.4514}

k = นาทีจริง ÷ นาทีแผน (ก่อนคูณ k) แยกตามสกิล · `plan` ครั้งถัดไปคูณเวลาแต่ละบล็อกด้วย k ของสกิลนั้น

## จำนวนรอบของแต่ละบล็อก

| บล็อก | สกิล | รอบ | การเรียกโมเดล |
|---|---|---|---|
| B01 | yolo | 1 | B01 |
| B02 | best_of | 1 | B02#A · B02#B · B02#judge |
| B03 | yolo | 1 | B03 |
| B04 | yolo | 1 | B04 |
| B05 | yolo | 1 | B05 |
| B06 | review | 1 | B06#w1 · B06#r1 |
| B07 | yolo | 1 | B07 |
| B08 | yolo | 1 | B08 |
| B09 | review | 1 | B09#w1 · B09#r1 |
| B10 | yolo | 1 | B10 |
| B11 | yolo | 1 | B11 |
| B13 | debate | 1 | B13#A · B13#B · B13#judge |
| B12 | yolo | 1 | B12 |

## บล็อกที่คลาดจากแผนมากที่สุด · B12 (แผน 5.4 นาที · จริง 11.3 นาที)

- **สาเหตุ:** แผนคิดเวลาจากจำนวน token แต่ B12 ใช้เวลาส่วนใหญ่กับ `npm ci` · `npm run build` · การสร้าง image · smoke test 17 ข้อ และการสร้าง web ใหม่ด้วย `BUG_MODE=1`
- **งานที่แผนไม่ได้คิดไว้:** ไม่มีบล็อกใดเป็นเจ้าของ `web/instrumentation.ts` ทำให้ไม่มีใครเรียก Dispatcher และ `web/Dockerfile` ไม่ได้คัดลอก `public/` กับ `db/` B12 จึงต้องเติมให้ครบก่อนทดสอบ
- **ทดสอบซ้ำ:** V16 รอบแรกผ่านโดยไม่ได้เกิด failover จริง เพราะสั่งหยุด mock ช้ากว่าที่รายการส่งเสร็จ จึงแก้ลำดับการทดสอบแล้วรันใหม่
- **บทเรียน:** ระบุเจ้าของไฟล์ที่เชื่อมบล็อกเข้าด้วยกันตั้งแต่แตกงาน และให้ขนาดของบล็อกรวมระบบเป็น L

## เหตุการณ์ระหว่างรัน

- **รันต่อ 1 ครั้ง (`--resume`):** เพื่อเปลี่ยนผู้ตรวจจาก `yolo2` เป็น `yolo1`
- **เวลารวมจริง 76.1 นาที** รวมช่วงที่ไม่มีงานเดินระหว่างรอ `yolo2`
- B06 และ B09 ผ่านการตรวจในรอบแรก

## แก้ไขหลังรวมระบบ · run `cwn6b-fix1`

- ให้ทีม (`yolo1`) แก้และทดสอบต่อหลังจบ 13 บล็อก ผลอยู่ใน [`app/TEST.md`](../app/TEST.md)
- ไฟล์ของ run นี้อยู่ใน [`agent-team/fix1/`](../agent-team/fix1/) ไม่รวมในตารางด้านบน
- แก้ที่อยู่ `.git` ใน compose (`../.git` → `../../.git`) · อัปเกรด `next` 15.1.6 → 15.5.31 และ `postcss` (เดิมมีช่องโหว่ critical 1 · high 2 เหลือ 0)
- ทดสอบใน clone ใหม่ตามโครง `hw/app` จริง: smoke V1–V17 ผ่าน 17/17 · Dispatcher test 11/11 · V16 ตามสเปกได้ OK ครบ 20 รายการ
