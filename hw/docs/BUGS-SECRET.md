# Bugs ของ `BUG_MODE=1` · SupportTriage

**ข้อ 5 SupportTriage** · แทร็ก B · เลขผู้สอบ 6 · ป้ายเครื่อง `hw-6b-lraogo` · [ไฟล์โจทย์](https://github.com/Tuchsanai/Teaching_CWN2026/blob/main/05_Final_Homework/problems/05_supporttriage.md) · [โจทย์กลาง](https://github.com/Tuchsanai/Teaching_CWN2026/blob/main/05_Final_Homework/README.md)

> เอกสารเฉลยของระยะ D5 ผู้ล่าบั๊กเปิดไฟล์นี้หลังสรุปผลใน `test/BUG-HUNT.md` แล้วเท่านั้น

| รหัส | กติกา | `BUG_MODE=0` | `BUG_MODE=1` | ค่าขอบที่ผิด | ผลที่ถูก | ผลที่ผิด | Test Case ที่ควรจับได้ |
|---|---|---|---|---|---|---|---|
| BUG-01 | R1 | หมวดเรื่องเงิน `conf_pct` ≥ 75 → `ALERT` | `conf_pct` > 75 → `ALERT` | `conf_pct` = 75 (`[[REFUND:75:120]] refund please`) | `ALERT` | `WARN` | TC-R1-2 · TC-R1-4 · TC-R1-5 |
| BUG-02 | R4 | L < 5 → `INVALID` | L < 4 → `INVALID` | L = 4 (`help`) | `INVALID` | `OK` | TC-R4-1 |
| BUG-03 | G6 | รับเมื่อ P + n ≤ 200 | รับเมื่อ P + n < 200 | P + n = 200 | รับ | 429 | TC-G6-2 |

แผนการทำใน `web/lib/rules.ts` (ไฟล์เดียวที่รู้จัก `BUG_MODE`):

```ts
const BUG = process.env.BUG_MODE === '1' ? 1 : 0;
export const MONEY_ALERT_MIN = 75 + BUG;     // R1: conf_pct >= 75 เป็น ALERT
export const MIN_MESSAGE_LEN = 5 - BUG;      // R4: L < 5 เป็น INVALID
export const QUEUE_MAX = 200 - BUG;          // G6: รับเมื่อ P + n <= 200
```

- ทั้ง 3 ข้ออยู่ในกลุ่ม R1–R4 และ G3–G6 และผิดเฉพาะที่ค่าขอบ รายการทั่วไปยังได้ผลถูก
- หน้าเว็บ ล็อก และ API ไม่บอกว่าเปิด `BUG_MODE` อยู่
