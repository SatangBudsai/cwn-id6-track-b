# Test Report · SupportTriage (hw-6b-lraogo) · ระยะ D4 (ทดสอบซ้ำรอบ E หลังแก้ต้นทาง TC-R4-5)

> **ข้อสรุป (อ่านจบใน 1 นาที):** รัน 59 Test Case ครบ · **ผ่าน 58 · ไม่ผ่าน 1** · Test Case ขั้นต่ำของโจทย์ผ่าน 18/18 · Exit Criteria ผ่านครบ 7/7 ตามเกณฑ์ในแผน
> **TC-R4-5 ผ่านแล้ว (แก้ที่ต้นทางครบ):** `parseAnswer()` ใน `web/dispatcher/index.ts` แปลง `category` ด้วย `normalizeCategory()` ก่อนบันทึก จึงเก็บ · แสดง (`row-category` · `item-category`) · อ่านกลับจาก API เป็นค่าเดียวกัน (`REFUND`) · ผลต่างของ TC-R4-5 เหลือ 0 ค่า (เดิม 3 ค่า → รอบ D 1 ค่า)
> **รอบ F (2026-12-21 หลังระยะ M/C):** TC-TRN-1 ผ่านแล้ว → **ผ่านครบ 59/59** · ตอนรันพบว่าสคริปต์ตรวจผิด 2 จุด (สคริปต์ผิด): อ่าน `split.json` เป็นตัวเลขล้วนแต่ไฟล์จริงเก็บ `{id, sha256}` และใช้ RNG ตัวเดียวสุ่มต่อกันทั้ง train และ val ขณะที่โจทย์ใช้ `random.Random(SEED)` ใหม่แยกกัน · แก้สคริปต์ให้ตรงโจทย์โดยไม่แก้ค่าที่คาด · ผลดิบ `e2e/runs/results-F-TRN.json` · รันบน Windows กับเว็บโหมดจำลอง project `supporttriage-mock` พอร์ต 3472

## 1. สรุป

| รายการ | ผลรอบ E (ล่าสุด) | รอบ D (แก้ครึ่งเดียว) | รอบ C (ก่อนแก้) |
|---|---|---|---|
| Test Case ในแผน · รันแล้ว | **59 · 59 (100%)** · ไม่ได้รัน 0 | 59 · 59 | 59 · 59 |
| ผ่าน | **59** (รอบ F: TC-TRN-1) | 57 | 57 |
| ไม่ผ่าน | **0** (รอบ F) · รอบ E: แผนผิด 1 (TC-TRN-1) | 2 · เว็บผิด 1 (TC-R4-5) · แผนผิด 1 | 2 · เหมือนกัน |
| ค่าที่ไม่ตรงของ TC-R4-5 | **0 ค่า** (ผ่าน) | 1 ค่า (`row-category`) | 3 ค่า (`data-status` · `data-original-status` · `row-category`) |
| Test Case ขั้นต่ำของโจทย์ (18 ข้อ) | **18 / 18** | 18 / 18 | 18 / 18 |
| Exit Criteria (หัวข้อ 4) | **7 / 7** | 7 / 7 | 7 / 7 |
| unit test ของผู้พัฒนา (`node --test lib/rules.test.ts`) | **89 / 89** ผ่าน · เพิ่ม test ของ `parseAnswer` ใน `dispatcher/dispatcher.test.ts` (ดูหมายเหตุหัวข้อ 9) | 89 / 89 | 88 / 88 |
| GIF | 59 ไฟล์ · รวม 35.0 MB · ใหญ่สุด 948 KB · ยาวสุด 19.5 วินาที · **ทำใหม่ 1 ไฟล์ (TC-R4-5 · ผลเปลี่ยน)** | 59 ไฟล์ | 59 ไฟล์ |
| เวลารันทั้งชุด | 7.6 นาที (≤ 30 นาที) | 7.8 นาที | 8.3–8.5 นาที |
| ตรวจนับ TC = Playwright = รายงาน = GIF | **ตรงกันครบ** 59 = 59 = 59 = 59 (หัวข้อ 7) | ตรงกัน | ตรงกัน |

**ลิงก์ไปรายละเอียด:** [ผลรายข้อ (หัวข้อ 2)](#2-ผลรายข้อ) · [ข้อที่ไม่ผ่านและสาเหตุ (3)](#3-ข้อที่ไม่ผ่านและสาเหตุ) · [Exit Criteria (4)](#4-เทียบ-exit-criteria-test-plan-หัวข้อ-5) · [ประวัติบั๊กที่พบแล้วแก้ ก่อนแก้/หลังแก้ (5)](#5-ประวัติ-บั๊กที่พบแล้วแก้-และข้อที่เคยไม่ผ่านเพราะสคริปต์) · [GIF และการตรวจภาพ (6)](#6-gif-และการตรวจภาพ) · [ตรวจนับด้วยสคริปต์ (7)](#7-ตรวจความครบด้วยสคริปต์) · [ข้อสังเกต (8)](#8-ข้อสังเกต-ไม่ทำให้ไม่ผ่าน) · [ข้อมูลการรันและเครื่องมือ (9)](#9-ข้อมูลการรันและเครื่องมือ) · แผน: [TEST-PLAN.md](TEST-PLAN.md) · GIF: [`hw/evidence/gif/`](../evidence/gif/)

ที่มาของผลรอบ E: แก้ที่ต้นทาง (หัวข้อ 5.1) แล้วเปิดเว็บใหม่ด้วย `COMPOSE_PROJECT_NAME=cwn6b-qa WEB_PORT=3472 BUG_MODE=0 docker compose up -d --build web` แล้วรัน Playwright ทั้งชุด 1 รอบ (2026-12-21 03:44–03:52 น. เวลาไทย · 7.6 นาที) · ผลดิบ [`e2e/runs/results-E.json`](e2e/runs/results-E.json) · [`runE.log`](e2e/runs/runE.log) · เทียบรอบ D รายข้อ: ผลต่างข้อเดียวคือ TC-R4-5 (ไม่ผ่าน → ผ่าน) อีก 58 ข้อผลเหมือนเดิม จึงทำ GIF ใหม่เฉพาะ TC-R4-5

## 2. ผลรายข้อ

ผลจากรอบ E (เวลารันและผลผ่าน/ไม่ผ่านเป็นของรอบ E) · GIF ของข้ออื่นนอกจาก TC-R4-5 คือไฟล์จากรอบ C เดิม (ผลข้อนั้นไม่เปลี่ยน จึงไม่ทำใหม่) · "เวลา" คือเวลารันของข้อนั้น (วินาที) · ลิงก์ GIF ชี้ `hw/evidence/gif/<รหัส>.gif` พร้อมขนาดและความยาว · คอลัมน์สุดท้ายคือค่าที่ไม่ตรงเมื่อไม่ผ่าน

| รหัส | เรื่อง | ผล | เวลา (s) | GIF | ค่าที่ไม่ตรง |
|---|---|---|---|---|---|
| TC-R1-1 | R1 ต่ำกว่าเส้น 75 | ผ่าน | 4.9 | [GIF](../evidence/gif/TC-R1-1.gif) 485 KB · 6.6 s |  |
| TC-R1-2 | R1 เท่ากับเส้น 75 | ผ่าน | 4.6 | [GIF](../evidence/gif/TC-R1-2.gif) 497 KB · 5.1 s |  |
| TC-R1-3 | R1 สูงกว่าเส้น 75 | ผ่าน | 4.5 | [GIF](../evidence/gif/TC-R1-3.gif) 436 KB · 5 s |  |
| TC-R1-4 | R1 หมวด CANCEL | ผ่าน | 4.5 | [GIF](../evidence/gif/TC-R1-4.gif) 472 KB · 5 s |  |
| TC-R1-5 | R1 หมวด PAYMENT | ผ่าน | 4.5 | [GIF](../evidence/gif/TC-R1-5.gif) 399 KB · 5.2 s |  |
| TC-R2-1 | R2 ต่ำกว่าเส้น 60 | ผ่าน | 4.5 | [GIF](../evidence/gif/TC-R2-1.gif) 502 KB · 5.2 s |  |
| TC-R2-2 | R2 เท่ากับเส้น 60 | ผ่าน | 4.5 | [GIF](../evidence/gif/TC-R2-2.gif) 475 KB · 5 s |  |
| TC-R2-3 | R2 สูงกว่าเส้น 60 | ผ่าน | 4.5 | [GIF](../evidence/gif/TC-R2-3.gif) 454 KB · 5.1 s |  |
| TC-R3-1 | R3 ต่ำกว่าเส้น 20 | ผ่าน | 3.5 | [GIF](../evidence/gif/TC-R3-1.gif) 410 KB · 4.1 s |  |
| TC-R3-2 | R3 เท่ากับเส้น 20 | ผ่าน | 3.5 | [GIF](../evidence/gif/TC-R3-2.gif) 419 KB · 4 s |  |
| TC-R3-3 | R3 สูงกว่าเส้น 20 | ผ่าน | 3.4 | [GIF](../evidence/gif/TC-R3-3.gif) 438 KB · 4 s |  |
| TC-R4-1 | R4 L = 4 | ผ่าน | 4.5 | [GIF](../evidence/gif/TC-R4-1.gif) 461 KB · 5.1 s |  |
| TC-R4-2 | R4 L = 5 | ผ่าน | 4.5 | [GIF](../evidence/gif/TC-R4-2.gif) 502 KB · 5.1 s |  |
| TC-R4-3 | R4 L = 6 | ผ่าน | 4.5 | [GIF](../evidence/gif/TC-R4-3.gif) 465 KB · 5 s |  |
| TC-R4-4 | R4 หมวดนอกรายการ | ผ่าน | 4.5 | [GIF](../evidence/gif/TC-R4-4.gif) 417 KB · 5 s |  |
| TC-PRI-1 | G7 R1 ชนกับ R3 | ผ่าน | 3.5 | [GIF](../evidence/gif/TC-PRI-1.gif) 432 KB · 4.1 s |  |
| TC-PRI-2 | G7 R1 ชนกับ R4 | ผ่าน | 4.4 | [GIF](../evidence/gif/TC-PRI-2.gif) 446 KB · 5 s |  |
| TC-SSE-1 | สตรีมคำตอบร่าง | ผ่าน | 4.1 | [GIF](../evidence/gif/TC-SSE-1.gif) 512 KB · 4 s |  |
| TC-R4-5 | หมวดตัวพิมพ์เล็ก (จาก EX-1 · แยกตาม PR-12) | ผ่าน | 4.4 | [GIF](../evidence/gif/TC-R4-5.gif) 474 KB · 4.9 s (ทำใหม่รอบ E) |  |
| TC-R4-6 | ตัดช่องว่างหัวท้ายก่อนนับ L (แยกจาก TC-R4-5 · PR-12) | ผ่าน | 4.5 | [GIF](../evidence/gif/TC-R4-6.gif) 618 KB · 5.1 s |  |
| TC-RX-1 | ค่าขอบเสริมของ R1–R3 (PR-20) | ผ่าน | 4.6 | [GIF](../evidence/gif/TC-RX-1.gif) 625 KB · 5 s |  |
| TC-AUTH-1 | ล็อกอินและ cookie | ผ่าน | 5.9 | [GIF](../evidence/gif/TC-AUTH-1.gif) 627 KB · 6.4 s |  |
| TC-G1-1 | G1 เส้นล่าง 0 | ผ่าน | 3.9 | [GIF](../evidence/gif/TC-G1-1.gif) 520 KB · 5.2 s |  |
| TC-G1-2 | G1 รับ 1 · 29 · 30 | ผ่าน | 9.6 | [GIF](../evidence/gif/TC-G1-2.gif) 538 KB · 10.5 s |  |
| TC-G1-3 | G1 เส้นบน 31 | ผ่าน | 3.0 | [GIF](../evidence/gif/TC-G1-3.gif) 429 KB · 4.2 s |  |
| TC-G2-1 | G2 เส้นบน 499 · 500 · 501 | ผ่าน | 3.2 | [GIF](../evidence/gif/TC-G2-1.gif) 866 KB · 4.4 s |  |
| TC-G2-2 | G2 เส้นล่าง: บรรทัดว่าง · 1 ตัวอักษร · `\r\n` | ผ่าน | 4.8 | [GIF](../evidence/gif/TC-G2-2.gif) 846 KB · 5.3 s |  |
| TC-G2-3 | G2 ส่วนนำไม่นับ · นับ code point | ผ่าน | 5.3 | [GIF](../evidence/gif/TC-G2-3.gif) 762 KB · 7 s |  |
| TC-G3-1 | G3 ด่วน 4 · 5 และชุดปกติเทียบ | ผ่าน | 5.2 | [GIF](../evidence/gif/TC-G3-1.gif) 471 KB · 6.7 s |  |
| TC-G3-2 | G3 ด่วน 6 | ผ่าน | 3.0 | [GIF](../evidence/gif/TC-G3-2.gif) 377 KB · 4.2 s |  |
| TC-G4-1 | G4 ด่วนติดกันไม่เกิน 4 ขณะมีปกติรอ | ผ่าน | 7.5 | [GIF](../evidence/gif/TC-G4-1.gif) 762 KB · 9.2 s |  |
| TC-G4-2 | G4 ไม่มีปกติรอ | ผ่าน | 5.9 | [GIF](../evidence/gif/TC-G4-2.gif) 936 KB · 8.3 s |  |
| TC-G5-1 | G5 ลองซ้ำ 3 ครั้ง | ผ่าน | 8.0 | [GIF](../evidence/gif/TC-G5-1.gif) 522 KB · 11.2 s |  |
| TC-G5-2 | G5 ส่งรายการ ERROR ใหม่ | ผ่าน | 7.2 | [GIF](../evidence/gif/TC-G5-2.gif) 948 KB · 8.6 s |  |
| TC-G6-1 | G6 เพดาน 200 และด่วนไม่ถูกกัน | ผ่าน | 7.1 | [GIF](../evidence/gif/TC-G6-1.gif) 672 KB · 8.4 s |  |
| TC-G6-2 | G6 สูตร Retry-After | ผ่าน | 2.9 | [GIF](../evidence/gif/TC-G6-2.gif) 314 KB · 2.6 s |  |
| TC-G6-3 | G6 นับ `PROCESSING` ใน P · ด่วนที่ค้างไม่ถูกนับ (PR-08) | ผ่าน | 22.7 | [GIF](../evidence/gif/TC-G6-3.gif) 573 KB · 19.5 s |  |
| TC-G6-4 | G6 ส่ง 2 ชุดพร้อมกัน (ล็อก · PR-08) | ผ่าน | 7.2 | [GIF](../evidence/gif/TC-G6-4.gif) 805 KB · 9.8 s |  |
| TC-G8-1 | G8 ความยาวเหตุผล และเก็บประวัติ | ผ่าน | 8.1 | [GIF](../evidence/gif/TC-G8-1.gif) 750 KB · 8.3 s |  |
| TC-G8-2 | G8 ผู้ตรวจทานเท่านั้น · สถานะที่แก้ได้ | ผ่าน | 6.9 | [GIF](../evidence/gif/TC-G8-2.gif) 937 KB · 7.6 s |  |
| TC-G9-1 | G9 อัตราปกติ 60.0 · ไม่นับ INVALID · ตัวหาร 0 | ผ่าน | 13.0 | [GIF](../evidence/gif/TC-G9-1.gif) 834 KB · 12.9 s |  |
| TC-G9-2 | G9 ใช้สถานะหลังแก้ผล และสีแดง | ผ่าน | 7.0 | [GIF](../evidence/gif/TC-G9-2.gif) 917 KB · 9.2 s |  |
| TC-G9-3 | G9 การปัดครึ่งขึ้น ผ่านหน้าเว็บ (PR-07) | ผ่าน | 10.1 | [GIF](../evidence/gif/TC-G9-3.gif) 681 KB · 12.2 s |  |
| TC-G9-4 | G9 เส้นวันตามเวลาไทย (ไม่ขึ้นกับนาฬิกา · PR-05) | ผ่าน | 15.5 | [GIF](../evidence/gif/TC-G9-4.gif) 547 KB · 18.4 s |  |
| TC-G9-5 | G9 ไม่นับ `ERROR` · ไม่นับรายการที่ยังไม่จบ (PR-03) | ผ่าน | 10.7 | [GIF](../evidence/gif/TC-G9-5.gif) 939 KB · 12.3 s |  |
| TC-G10-1 | G10 เส้น 59.9 · 60.1 ผ่านหน้าเว็บ (PR-07) | ผ่าน | 11.1 | [GIF](../evidence/gif/TC-G10-1.gif) 473 KB · 13.1 s |  |
| TC-G11-1 | G11 ไฟล์ CSV | ผ่าน | 16.0 | [GIF](../evidence/gif/TC-G11-1.gif) 908 KB · 16.9 s |  |
| TC-G12-1 | G12 ผู้ส่งงานเห็นเฉพาะหน่วยงานตัวเอง | ผ่าน | 6.9 | [GIF](../evidence/gif/TC-G12-1.gif) 613 KB · 8.9 s |  |
| TC-G12-2 | G12 ผู้ดูแลระบบดู telemetry อย่างเดียว | ผ่าน | 5.7 | [GIF](../evidence/gif/TC-G12-2.gif) 659 KB · 7.6 s |  |
| TC-G12-3 | G12 หน้าที่ไม่ใช่สิทธิ์ | ผ่าน | 3.9 | [GIF](../evidence/gif/TC-G12-3.gif) 308 KB · 3 s |  |
| TC-UI-1 | แถวผลครบและอัปเดตเอง | ผ่าน | 5.9 | [GIF](../evidence/gif/TC-UI-1.gif) 544 KB · 7.9 s |  |
| TC-UI-2 | 300 แถวในหน้าเดียว | ผ่าน | 14.4 | [GIF](../evidence/gif/TC-UI-2.gif) 797 KB · 16 s |  |
| TC-UI-3 | จอ 390 px | ผ่าน | 14.2 | [GIF](../evidence/gif/TC-UI-3.gif) 637 KB · 16.5 s |  |
| TC-SSE-2 | เปิดหน้ารายละเอียดกลางคัน | ผ่าน | 9.0 | [GIF](../evidence/gif/TC-SSE-2.gif) 902 KB · 9 s |  |
| TC-TEL-1 | กระจายงาน 2 upstream และ telemetry | ผ่าน | 10.7 | [GIF](../evidence/gif/TC-TEL-1.gif) 704 KB · 12.1 s |  |
| TC-TEL-2 | Failover เมื่อ upstream ดับ | ผ่าน | 35.6 | [GIF](../evidence/gif/TC-TEL-2.gif) 784 KB · 19.5 s |  |
| TC-ENV-1 | เปิดระบบ 3 คำสั่ง และ build-stamp | ผ่าน | 28.9 | [GIF](../evidence/gif/TC-ENV-1.gif) 918 KB · 19.5 s |  |
| TC-SEC-1 | key · ความลับ · config ฝั่ง GPU | ผ่าน | 10.0 | [GIF](../evidence/gif/TC-SEC-1.gif) 892 KB · 18.7 s |  |
| TC-TRN-1 | split จาก SEED คำนวณซ้ำได้ | ผ่าน (รอบ F) | 3.7 | [GIF](../evidence/gif/TC-TRN-1.gif) 195 KB · 4.0 s | รอบ F หลังมีผลระยะ M/C: train 8000 · val 800 ตรงกับที่คำนวณซ้ำจาก SEED · รอบ E ไม่ผ่านเพราะยังไม่มี NONCE และ split.json |

## 3. ข้อที่ไม่ผ่านและสาเหตุ

> รอบ F: ไม่มีข้อที่ไม่ผ่านแล้ว · ตารางด้านล่างเก็บไว้เป็นประวัติของรอบ E · TC-TRN-1 ผ่านในรอบ F หลังแก้สคริปต์ (อ่าน id จาก `{id, sha256}` · สุ่ม train และ val ด้วย `random.Random(SEED)` แยกกันตามโจทย์)


| รหัส | สาเหตุ | หลักฐาน | ผลกระทบ / สิ่งที่ควรทำ |
|---|---|---|---|
| TC-TRN-1 | **แผนผิด** (ใส่ข้อที่พึ่งผลระยะ M ไว้ในชุด D4) · **ยังไม่ผ่านเพราะรอผลระยะ M/C** | ไม่มี env `NONCE` · ไม่มีไฟล์ `hw/NONCE` · ไม่มี `hw/results/train/split.json` (`hw/results/` มีแค่ `answers` `quality`) · nonce จริงอยู่ใน Google Sheet ของผู้สอน ซึ่งงานนี้ไม่มีสิทธิ์อ่าน · สคริปต์คำนวณ split ซ้ำด้วย `python3` พร้อมแล้ว (ส่วนที่ทำงานเมื่อมีไฟล์) · ผลรอบ D เหมือนรอบ C ทุกค่า | ไม่กระทบเว็บ · EC-3 ไม่นับข้อนี้ (ตามแผนฉบับแก้ PR-13) · ไม่ปรับค่าที่คาดเพื่อให้ผ่าน · รันซ้ำหลังระยะ M ด้วย `NONCE=<nonce> npx playwright test -g TC-TRN-1` |

ข้อที่เคยไม่ผ่านเพราะเว็บผิด (TC-R4-5) ผ่านแล้วในรอบ E (ประวัติอยู่ในหัวข้อ 5.1) · ไม่มีข้อไม่ผ่านที่จัดเป็น "สคริปต์ผิด" ในรอบ A B C D E · ข้อที่เคยเป็นสคริปต์ผิดระหว่างพัฒนาอยู่ในหัวข้อ 5

## 4. เทียบ Exit Criteria (TEST-PLAN หัวข้อ 5)

| # | เงื่อนไข | ค่าที่ต้องได้ | ผลจริง (รอบ E) | ผล |
|---|---|---|---|---|
| EC-1 | Test Case ที่รันแล้วและมีผลในรายงานนี้ | 59 / 59 | 59 / 59 (หัวข้อ 2 · ตรวจด้วยสคริปต์ หัวข้อ 7) | ผ่าน |
| EC-2 | Test Case ขั้นต่ำของโจทย์ที่ผ่าน | 18 / 18 | 18 / 18 (TC-R1-1…TC-R4-4 · TC-PRI-1 · TC-PRI-2 · TC-SSE-1) | ผ่าน |
| EC-3 | ผ่าน ไม่นับ TC-TRN-1 · ข้อไม่ผ่านต้องไม่อ้าง G1–G8 G12 | ≥ 56 / 58 | 58 / 58 (ไม่นับ TC-TRN-1 ที่ไม่ผ่าน) · ไม่มีข้อไม่ผ่านที่อ้าง G1–G8 G12 | ผ่าน |
| EC-4 | ข้อไม่ผ่านที่จัดสาเหตุแล้ว | 100% | 1 / 1 (TC-TRN-1 · หัวข้อ 3) | ผ่าน |
| EC-5 | FR และ BR ที่มี Test Case ซึ่งรันแล้ว | 30 / 30 | 30 / 30 · FR-12 มีเฉพาะ TC-TRN-1 ซึ่งรันแล้วแต่ไม่ผ่าน | ผ่าน |
| EC-6 | GIF 1 ไฟล์ต่อ 1 TC · 10 fps · 960 px · ≤ 3 MB · ≤ 20 วินาที · รวม ≤ 60 MB | 59 ไฟล์ | 59 ไฟล์ · ใหญ่สุด 948 KB (TC-G5-2) · ยาวสุด 19.5 วินาที · รวม 35.0 MB (TC-R4-5 ทำใหม่รอบ E 474 KB · 4.9 วินาที) | ผ่าน |
| EC-7 | รัน 2 รอบติดกันต่างกัน ≤ 1 ข้อ · ≤ 30 นาทีต่อรอบ | ≤ 1 · ≤ 30 นาที | A B C D ผ่าน/ไม่ผ่านเหมือนกันทุกข้อ (ต่างกัน 0 ข้อ) · E เทียบ D ต่างกัน 1 ข้อ (TC-R4-5 ไม่ผ่าน → ผ่านเพราะแก้โค้ด ไม่ใช่ความไม่แน่นอน) · 7.6–8.5 นาทีต่อรอบ | ผ่าน |

## 5. ประวัติ: บั๊กที่พบแล้วแก้ และข้อที่เคยไม่ผ่านเพราะสคริปต์

### 5.1 บั๊กของเว็บที่พบแล้วแก้

| รหัส | อาการและหลักฐาน **ก่อนแก้** | สิ่งที่แก้ | ผลและหลักฐาน **หลังแก้** (รอบ E) | สถานะ |
|---|---|---|---|---|
| TC-R4-5 | รอบ A B C (commit `b8f7bb1` · 01:27–01:51 น.): ส่ง `[[refund:90:120]] refund please` → `data-status` = **INVALID** (คาด ALERT) · `data-original-status` = **INVALID** (คาด ALERT) · `row-category` = `refund` (คาด `REFUND`) · ไม่ผ่านทั้ง 3 รอบ · หลักฐาน [`results-A/B/C.json`](e2e/runs/) · [`runC.log`](e2e/runs/runC.log) · รอบ D (หลังแก้ `rules.ts` เท่านั้น): เหลือ `row-category` = `refund` ค่าเดียว ([`results-D.json`](e2e/runs/results-D.json)) · unit test `rules.test.ts:136` เดิมตั้งให้ตัวพิมพ์เล็กเป็น `INVALID` | **ขั้น 1 (FIX2)**: เพิ่ม `normalizeCategory()` (`trim().toUpperCase()`) ใน `web/lib/rules.ts` ใช้ใน `evaluateRules()` ก่อนตัดสิน R1–R4 · แก้ unit test และเพิ่ม 1 ข้อ (89/89) · **ขั้น 2 (FIX3 · ต้นทางของค่าที่เก็บ)**: `parseAnswer()` ใน `web/dispatcher/index.ts` เปลี่ยนเป็น `category = normalizeCategory(j.category)` จึงบันทึกค่าที่แปลงแล้วลง `answer` และ `raw` (ค่านอก 11 หมวดเก็บตามจริงหลังแปลง เช่น `BILLING` ไม่ถูกเปลี่ยนเป็นอย่างอื่น) · `mapItem()` ใน `web/lib/api/items.ts` แปลงซ้ำตอนอ่านด้วยฟังก์ชันเดียวกัน (ครอบคลุมแถวเก่าที่เคยเก็บตัวพิมพ์เล็ก) ทำให้ `/results` · `/results/[id]` · `/api/items` เห็นค่าเดียวกัน (รายงานรายวัน/CSV นับตามสถานะ ไม่มีช่อง category) · เพิ่ม test `TC-R4-5 parseAnswer…` ใน `dispatcher/dispatcher.test.ts` | `data-status` = **ALERT** ✓ · `data-original-status` = **ALERT** ✓ · แถบสถานะ "จัดการทันที (ALERT)" ✓ · `row-category` = **`REFUND`** ✓ · ผลต่างเหลือ **0 ค่า** · หลักฐาน [`results-E.json`](e2e/runs/results-E.json) · [`runE.log`](e2e/runs/runE.log) · [`TC-R4-5.gif`](../evidence/gif/TC-R4-5.gif) ทำใหม่ (เฟรมท้าย: แถบผลสีเขียว ✓ ทั้ง 5 ค่า · แถว #9102 สถานะ "จัดการทันที (ALERT)" หมวด **REFUND**) · GIF ก่อนแก้ถูกเขียนทับ (ค่าก่อนแก้ดูได้จาก `results-C.json` · `results-D.json`) | **แก้แล้ว · ผ่าน** |

### 5.2 ข้อที่เคยไม่ผ่านแล้วแก้สคริปต์

การรันระหว่างเขียนสคริปต์ (ก่อนรอบ A) รันทีละไฟล์ · บันทึกทุกครั้งที่ไม่ผ่านหรือรันไม่ได้

| ครั้ง | รหัส | อาการ | สาเหตุ | สิ่งที่แก้ | ผลหลังแก้ |
|---|---|---|---|---|---|
| 1 | TC-UI-3 | รันไม่ได้ทั้งไฟล์ (Playwright แจ้ง `Cannot use({ video }) in a describe group`) | **สคริปต์ผิด** · ตั้งขนาดวิดีโอ 390 × 844 ใน `test.describe` | ย้ายไปไฟล์ `tests/02b-ui390.spec.ts` แล้วตั้ง `test.use` ระดับไฟล์ | ผ่าน (รอบพัฒนา · A · B · C) |
| 2 | TC-SEC-1 | ไม่ผ่าน: `nginx.conf ฝั่ง GPU: ได้ "5/5" คาด "ครบ 5"` | **สคริปต์ผิด** · ค่าที่คาดเขียนเป็นคำ แต่ค่าที่ได้เป็นตัวเลข (config ครบจริง 5/5) | แก้ค่าที่คาดเป็น `5/5` | ผ่าน (A · B · C) |
| 3 | TC-G6-3 · TC-ENV-1 | ผ่าน แต่ตรวจเฟรม GIF ของรอบ B แล้วภาพไม่ชัด: G6-3 เฟรมท้ายแสดง 184 (รายการช้าจบระหว่างค้างภาพ) · ENV-1 เฟรมท้ายมี "Failed to fetch" จากการลบ project แยก | ภาพหลักฐาน ไม่ใช่ผลตัดสิน | G6-3 ใช้ `[[ORDER:90:2000]]` (~20 วินาที) และแก้แผน · ENV-1 ปิดหน้าก่อน `down` | ผ่าน (C) และเฟรมท้ายตรงกับผล |

## 6. GIF และการตรวจภาพ

- วิธีทำ: Playwright อัดวิดีโอทุกข้อ (1280 × 720 · TC-UI-3 390 × 844) → [`e2e/scripts/make-gifs.mjs`](e2e/scripts/make-gifs.mjs) ใช้ `ffmpeg-static` แปลงเป็น 10 fps กว้าง 960 px · ทุกข้อเรียก `verdict()` ซึ่งวางแถบผลตรวจ (ค่าที่ได้ · ค่าที่คาด · ✓/✗) ทับหน้าเว็บจริงและไฮไลต์ element ที่ใช้ตัดสิน · ช่วงรอบจุดตัดสินเล่นความเร็วจริง เร่งเฉพาะช่วงรอ (มีข้อที่ต้องเร่ง: TC-TEL-2 ×2.9 · TC-G6-3 ×1.2 · TC-ENV-1 ×1.1 · ข้ออื่นยาวไม่เกิน 20 วินาทีจึงไม่เร่ง) · ลดจำนวนสีจนไฟล์ ≤ 950 KB เพื่อคุมยอดรวม
- รอบ E ทำ GIF ใหม่เฉพาะ TC-R4-5 (ข้อเดียวที่ผลเปลี่ยน) ด้วยเพดานเดิม (`node scripts/make-gifs.mjs test-results/results.json TC-R4-5`) · อีก 58 ไฟล์ยังเป็นของรอบ C
- ผล: 59 ไฟล์ · รวม 35.0 MB · ใหญ่สุด 948 KB (TC-G5-2) · ยาวสุด 19.5 วินาที · ทุกไฟล์ 960 × 540 ที่ 10 fps (TC-UI-3 วางภาพจอ 390 px ไว้กลางกรอบ 960)
- เปิดดูเฟรมจริงด้วยตา (ดึงเฟรมท้ายด้วย ffmpeg) **8 ไฟล์** (ภาพ TC-R4-5 ดูใหม่ในรอบ E · อีก 7 ภาพดูในรอบ C):

| ไฟล์ | สิ่งที่เห็นในเฟรม |
|---|---|
| `TC-R4-5.gif` (รอบ E · ทำใหม่) | แถว `#9102` `[[refund:90:120]] refund please` สถานะ "จัดการทันที (ALERT)" หมวด **`REFUND`** เจตนา `unknown` · แถบผลตรวจสีเขียว ✓ ข้อความ · ✓ data-status ALERT · ✓ data-original-status ALERT · ✓ row-status · ✓ `row-category` ได้ REFUND (ผ่าน) |
| `TC-TEL-2.gif` (รอบ C) | หน้า `/telemetry`: `172.20.0.3:8000` ทำงาน (up) 20 คำตอบ · `172.20.0.4:8000` ล่ม (down) 0 · แถบผลตรวจ ✓ 20/20 ไม่ใช่ ERROR · log 20/20 จบที่ mock-ai-0 |
| `TC-G6-3.gif` (รอบ C · ดู 5 เฟรม) | วินาทีที่ 6 9 12 15: `telemetry-pending` = **200** (Dispatcher หยุด) พร้อมแถบผล ✓ 429 / 60 · เฟรมท้ายแสดง 184 เพราะรายการช้า 16 รายการจบหลังตัดสินแล้ว (สภาพหลังจบ ไม่ใช่ค่าที่ใช้ตัดสิน) |
| `TC-ENV-1.gif` (รอบ C) | หน้า `/telemetry` ของ project แยก (upstream `172.21.0.3:8000`) · แถบผล ✓ health 9.5 วินาที · build-stamp 6 หน้า `hw-6b-lraogo · mock · b8f7bb1 · เวลา UTC` · reset ไม่มี key 403 · key ผิด 403 · `ENABLE_TEST_API=0` → 404 |
| `TC-G9-3.gif` (รอบ C) | `/report` รอบ ข: U1 16 รายการ OK 1 WARN 15 → **6.3%** แถบ "ต่ำกว่าเกณฑ์ 60%" พื้นแดง · U2 NA · แถบผล ✓ 33.3 red · 66.7 none · 6.3 red · NA none |
| `TC-AUTH-1.gif` (รอบ C) | หลังล็อกอิน `admin1` อยู่ที่ `/telemetry` · แถบผล ✓ รหัสผิด 2 กรณี 401 ข้อความเดียวกัน · 4 บัญชีไปหน้าถูก · cookie `triage_session` HttpOnly/Lax · (ตาราง upstream ในเฟรมนี้แสดง down ทั้งคู่ ดูข้อสังเกตข้อ 1) |
| `TC-G2-3.gif` (รอบ C) | `/results` 4 แถว: `กี่…กก` · `😀`×500 · `ก`×500 · `[[ORDER:90:120]] a…` สถานะ OK ทั้งหมด · แถบผล ✓ 201/422 ครบ 8 ชุด |
| `TC-UI-2.gif` (รอบ C) | เลื่อนถึงแถวสุดท้าย `where is it r1` (กรอบแดง) · แถบผล ✓ 300 แถว · แถวแรก r300 · โหลด 338 ms · ไม่มีตัวแบ่งหน้า |

## 7. ตรวจความครบด้วยสคริปต์

`python3 hw/test/e2e/scripts/check_counts.py` เทียบรหัส TC ในแผน · ชื่อ test ใน Playwright · ตารางหัวข้อ 2 ของรายงานนี้ · ไฟล์ GIF และตรวจเพดานของ GIF จาก header ของไฟล์ (ผลรอบ E)

```
[PASS] รหัส TC ในแผนไม่ซ้ำ · 59 รหัส
[PASS] ทุก TC ในแผนมี test ใน Playwright (ชื่อขึ้นต้นด้วยรหัส) · ขาด 0
[PASS] ไม่มี test ที่ไม่อยู่ในแผน และไม่มีรหัสซ้ำ · เกิน 0 · ซ้ำ 0
[PASS] ทุก test รันจริง (passed/failed) · ไม่ได้รัน 0
[PASS] TEST-REPORT มีผลครบทุก TC ในแผน · 59 แถว · ขาด 0
[PASS] TEST-REPORT ไม่มี TC เกินหรือซ้ำ · เกิน 0
[PASS] ผล ผ่าน/ไม่ผ่าน ใน TEST-REPORT ตรงกับ results.json · ไม่ตรง 0
[PASS] ทุกแถวใน TEST-REPORT ลิงก์ GIF ของตัวเอง · ไม่มีลิงก์ 0
[PASS] GIF ครบ 1 ไฟล์ต่อ 1 TC · 59 ไฟล์ · ขาด 0 · เกิน 0
[PASS] GIF ทุกไฟล์ 960 px · 10 fps · ≤ 3 MB · ≤ 20 วินาที · ไม่ผ่าน 0
[PASS] GIF รวม ≤ 60 MB · 35.0 MB
จำนวน: แผน 59 · Playwright 59 (ผ่าน 58 · ไม่ผ่าน 1) · TEST-REPORT 59 · GIF 59
สรุป: ตรงกันครบ
# exit code 0 · รันเมื่อ 2026-12-21 03:58 น. หลังอัปเดตรายงานรอบ E · ก่อนอัปเดตรายงาน (TEST-REPORT ยังบันทึก TC-R4-5 ไม่ผ่านแต่ results.json ผ่าน) สคริปต์รายงาน [FAIL] ผล ผ่าน/ไม่ผ่าน ไม่ตรง · exit code 1 ตามที่ควร
```

## 8. ข้อสังเกต (ไม่ทำให้ไม่ผ่าน)

1. **reset ขณะมีงานค้างกลางทาง ทำให้ `/telemetry` แสดง upstream เป็น `down`** (อาจเป็นบั๊กของเว็บ ความรุนแรงต่ำ · ไม่ได้ทำให้ Test Case ใดไม่ผ่าน): ทดลองด้วย curl กับ stack `cwn6b-qa`: reset → `staff1` ส่ง 30 รายการ → 0.6 วินาทีต่อมา reset อีกครั้ง → `/api/telemetry` ได้ `upstreams` 2 แถว `"state":"down","count":0` และ `last_fail_at` เป็นเวลาหลัง reset · 4 วินาทีต่อมายังเป็น `down` · แปลว่าคำขอที่ถูกยกเลิกตอน reset ถูกบันทึกเป็นความล้มเหลวของ upstream **หลัง** ล้างตัวนับแล้ว (DESIGN ส่วนที่ 3 บอกว่า reset "ล้างตัวนับของ upstream") · เห็นได้ใน `TC-AUTH-1.gif` ซึ่งรันต่อจาก TC-UI-2 ที่ทิ้งงาน 300 รายการไว้ · ชุดทดสอบนี้หลบด้วยการรอให้งานจบก่อนจบข้อ (TC-G6-3) และไม่มีข้อที่ตรวจ telemetry ต่อจากข้อที่มีงานค้าง · ชุดทดสอบของผู้สอน (V15) อาจเจอถ้า reset ขณะมีงานค้าง
2. EX-3 ยังอยู่: ที่จอ 390 px ตาราง `/report` กว้างกว่าจอและเลื่อนในกล่อง `.table-wrap` · `scrollWidth` ของหน้า = 390 และเลื่อนจนเห็น `6.3% ต่ำกว่าเกณฑ์` ได้ จึงผ่านตามเกณฑ์ PR-23
3. TC-ENV-1 ได้ health ภายใน 9.5 วินาทีเพราะใช้ cache ของ image ที่ build ไว้แล้วในเครื่องนี้ · เครื่องใหม่ที่ไม่มี cache จะช้ากว่านี้ (ยังต้องไม่เกิน 600 วินาที) · project แยก `cwn6b-qa-env` ถูกลบด้วย `down -v --rmi local` แล้ว (ตรวจแล้วไม่เหลือ container volume image)
4. TC-G9-4 แก้ `submitted_at` ของ 3 รายการในฐานข้อมูลทดสอบด้วย `psql` (ไม่แตะโค้ด) เพื่อให้ผลไม่ขึ้นกับเวลาที่รัน · คำสั่งอยู่ในแผงของ `TC-G9-4.gif`
5. ข้อความที่ไม่มีส่วนนำได้หมวด `ORDER` เจตนา `cancel_order` (เจตนาแรกของหมวดตามรูปแบบจำลอง) ไม่ใช่ข้อผิดพลาด
6. รันทั้งชุดใช้เวลา ~8.5 นาที (รอบ D 7.8 นาที · รอบ E 7.6 นาที) (EC-7 ≤ 30 นาที) · ข้อที่นานสุดคือ TC-TEL-2 (~35–44 วินาที รวมรอ mock-ai-1 กลับมา healthy) · `afterEach` ไม่ต้องใช้ เพราะ `docker compose -p cwn6b-qa start mock-ai-1` อยู่ใน `finally` ของข้อนั้น

## 9. ข้อมูลการรันและเครื่องมือ

| เรื่อง | ค่า |
|---|---|
| ผู้ทดสอบ | **yolo1 (Claude)** · Claude Code บัญชี `yolo1` · รอบ A–C รุ่น Claude Opus 5.5 (งาน D4 ของ run `cwn6b-qa`) · รอบ D รุ่น Claude Sonnet 5.5 (run `cwn6b-fix2`) · รอบ E รุ่น Claude Sonnet 5.5 (run `cwn6b-fix3`) |
| วันที่รัน | 2026-12-21 (เวลาไทย) |
| สิ่งที่ทดสอบ (รอบ A–C) | เว็บ SupportTriage โหมดจำลอง (`AI_MODE=mock` · `.env` = `.env.example` ไม่แก้) · commit `b8f7bb1` · stack `cwn6b-qa` ที่ `http://127.0.0.1:3472` |
| แผน | [TEST-PLAN.md](TEST-PLAN.md) ฉบับแก้ตาม [PLAN-REVIEW.md](PLAN-REVIEW.md) · **59 Test Case** |
| เครื่องมือ | Playwright `@playwright/test` 1.65.1 · Chromium 1255 (headless) · `workers: 1` · reset ก่อนทุกข้อ · โค้ดใน [`e2e/`](e2e/) (TypeScript · `package-lock.json`) |
| คำสั่ง | `cd hw/test/e2e && npm ci && BASE_URL=http://127.0.0.1:3472 npx playwright test` → `npm run gif` → `npm run summary` → `npm run check` |
| หลักฐาน | GIF 1 ไฟล์ต่อ 1 Test Case ใน [`hw/evidence/gif/`](../evidence/gif/) · ผลดิบของรอบ A B C D E ใน `e2e/runs/` (`results-*.json` · `run*.log`) |
| รอบ D | ทดสอบซ้ำหลังแก้ TC-R4-5 · yolo1 (Claude Sonnet 5.5) · เว็บจาก working tree ที่แก้แล้ว (ยังไม่ commit · build-stamp ยังแสดง `b8f7bb1`) · `BUG_MODE=0` · ผลดิบ `e2e/runs/results-D.json` |
| รอบ E | ทดสอบซ้ำหลังแก้ต้นทางของ TC-R4-5 (`parseAnswer` · `mapItem`) · yolo1 (Claude Sonnet 5.5 · run `cwn6b-fix3`) · เว็บจาก working tree ที่แก้แล้ว (ยังไม่ commit · build-stamp ยังแสดง `b8f7bb1`) · `BUG_MODE=0` · ผลดิบ `e2e/runs/results-E.json` · 58 ผ่าน 1 ไม่ผ่าน (TC-TRN-1 แผนผิด) |
| รอบ F | รัน TC-TRN-1 ซ้ำหลังมีผลระยะ M/C (`NONCE=lraogo0tk7ae` · `hw/results/train/split.json` จากเครื่อง GPU) · แก้สคริปต์ตรวจ split 2 จุด · Windows + Chromium headless shell 1255 · เว็บโหมดจำลองพอร์ต 3472 · ผ่าน |
| หมายเหตุ unit test | `node --test lib/rules.test.ts` 89/89 ผ่านจริงในรอบ E · test ใหม่ของ `parseAnswer` อยู่ใน `web/dispatcher/dispatcher.test.ts` ซึ่งต้องรันกับ PostgreSQL + nginx + mock-ai ครบ (`npx tsx dispatcher/dispatcher.test.ts` ใน `web/`) **ยังไม่ได้รันแยก** (เครื่องนี้ไม่มี `tsx`/`node_modules` ในโฟลเดอร์ `web`) · พฤติกรรมเดียวกันถูกตรวจแล้วผ่านเว็บจริงด้วย TC-R4-5 (mock-ai ส่ง `refund` → เก็บและแสดง `REFUND`) และ `next build` (type check) ผ่าน |
