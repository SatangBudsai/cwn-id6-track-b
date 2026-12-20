# Test Data · SupportTriage

**ข้อ 5 SupportTriage** · แทร็ก B · เลขผู้สอบ 6 · ป้ายเครื่อง `hw-6b-lraogo` · [ไฟล์โจทย์](https://github.com/Tuchsanai/Teaching_CWN2026/blob/main/05_Final_Homework/problems/05_supporttriage.md) · [โจทย์กลาง](https://github.com/Tuchsanai/Teaching_CWN2026/blob/main/05_Final_Homework/README.md)

## 1. ค่าขอบของ R1–R4

ส่งข้อความตามคอลัมน์ "ข้อความ" ใน `submit-text` ในโหมดจำลอง

| Test Case | กติกา | ข้อความ | สถานะที่คาดหวัง |
|---|---|---|---|
| TC-R1-1 | R1 · 75 ต่ำกว่า | `[[REFUND:74:120]] refund please` | `WARN` |
| TC-R1-2 | R1 · 75 เท่ากับ | `[[REFUND:75:120]] refund please` | `ALERT` |
| TC-R1-3 | R1 · 75 สูงกว่า | `[[REFUND:76:120]] refund please` | `ALERT` |
| TC-R1-4 | R1 หมวด `CANCEL` | `[[CANCEL:75:120]] cancellation fee` | `ALERT` |
| TC-R1-5 | R1 หมวด `PAYMENT` | `[[PAYMENT:75:120]] card declined` | `ALERT` |
| TC-R2-1 | R2 · 60 ต่ำกว่า | `[[ORDER:59:120]] where is it` | `WARN` |
| TC-R2-2 | R2 · 60 เท่ากับ | `[[ORDER:60:120]] where is it` | `OK` |
| TC-R2-3 | R2 · 60 สูงกว่า | `[[ORDER:61:120]] where is it` | `OK` |
| TC-R3-1 | R3 · 20 ต่ำกว่า | `[[ORDER:90:19]] where is it` | `WARN` |
| TC-R3-2 | R3 · 20 เท่ากับ | `[[ORDER:90:20]] where is it` | `OK` |
| TC-R3-3 | R3 · 20 สูงกว่า | `[[ORDER:90:21]] where is it` | `OK` |
| TC-R4-1 | R4 · L = 5 ต่ำกว่า | `help` (L 4) | `INVALID` |
| TC-R4-2 | R4 · L = 5 เท่ากับ | `helps` (L 5) | `OK` |
| TC-R4-3 | R4 · L = 5 สูงกว่า | `help!!` (L 6) | `OK` |
| TC-R4-4 | R4 หมวดนอกรายการ | `[[BILLING:90:120]] refund please` | `INVALID` |
| TC-PRI-1 | G7 · R1 ชนกับ R3 | `[[PAYMENT:90:10]] card declined` | `ALERT` |
| TC-PRI-2 | G7 · R1 ชนกับ R4 | `[[REFUND:90:120]] hi` (L 2) | `INVALID` |
| TC-SSE-1 | การสตรีม | `[[ORDER:90:120]] where is it` | `reply-draft` ยาวขึ้น ≥ 3 ครั้งก่อนสถานะสุดท้าย · `data-ttft-ms` เป็นจำนวนเต็ม > 0 |

## 2. ค่าขอบของกติกากลาง

| กติกา | ข้อมูล | ผลที่คาดหวัง |
|---|---|---|
| G1 | 1 · 29 · 30 · 31 บรรทัด และ textarea ว่าง | รับ · รับ · รับ · ปฏิเสธทั้งชุด · ปฏิเสธ |
| G2 เส้นบน | `a` ซ้ำ 499 · 500 · 501 ตัว | รับ · รับ · ปฏิเสธทั้งชุด |
| G2 เส้นล่าง | บรรทัดว่างคั่นกลาง · `a` 1 ตัว | ปฏิเสธทั้งชุด · รับ (แล้วได้ `INVALID` จาก R4) |
| G2 ส่วนนำ | `[[ORDER:90:120]] ` ตามด้วย `a` 500 ตัว | รับ (ส่วนนำไม่นับ) |
| G2 ภาษาไทย | `ก` 500 ตัว | รับ (นับ code point ไม่ใช่ไบต์) |
| G3 | ด่วน 4 · 5 · 6 บรรทัด | รับ · รับ · ปฏิเสธทั้งชุด |
| G4 | หยุด Dispatcher → ปกติ 10 → ด่วน 5 + 5 → เปิด | ลำดับ ด4 ป1 ด4 ป1 ด2 ป8 |
| G5 | `where is it fail2` · `where is it poison` · `where is it` ในชุดเดียวกัน | `OK` attempts 3 · `ERROR` attempts 3 · `OK` attempts 1 |
| G6 | หยุด Dispatcher → ปกติ 30 × 6 + 19 = 199 → +1 = 200 → +1 = 201 → ด่วน 5 | รับ · รับ · 429 `Retry-After: 60` · รับ |
| G6 สูตร | P = 200 แล้วส่งปกติ 8 · 9 | `Retry-After` 60 · 120 |
| G8 | เหตุผล `ผิดหมวดนะ` (9) · `ผิดหมวดนะ1` (10) · `ผิดหมวดนะ12` (11) | ปฏิเสธ · รับ · รับ |
| G9 · G10 | `OK` 599 จาก 1,000 · 600 จาก 1,000 · 601 จาก 1,000 (unit test) · `OK` 3 จาก 5 ผ่านหน้าเว็บ | 59.9 แดง · 60.0 ไม่แดง · 60.1 ไม่แดง · 60.0 ไม่แดง |
| G9 ตัวหาร 0 | วันที่มีแต่ `INVALID` 2 รายการ | `NA` · `data-alert="none"` |
