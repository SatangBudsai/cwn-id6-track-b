แบบทดสอบจบการศึกษา Teaching CWN

ชื่อ-นามสกุล: สตางค์ บุตรสัย
รหัสพนักงาน: 33455
เลขผู้สอบ: 6
repository นี้: แทร็ก B ข้อ 5 SupportTriage

แทร็ก A: ข้อ 10 CoolerCheck
github.com/SatangBudsai/cwn-id6-track-a

แทร็ก B: ข้อ 5 SupportTriage
github.com/SatangBudsai/cwn-id6-track-b

---

## สรุปผล (แทร็ก B · ข้อ 5 SupportTriage · ป้ายเครื่อง `hw-6b-lraogo`)

| เรื่อง | ผล | ไฟล์ |
|---|---|---|
| LoRA บน Qwen3-4B-Instruct-2507 · 2× RTX 3090 (instance 67060903) | checkpoint step-106 · macro F1 category บน validation 0.993 (Baseline 0.912) · intent 97.8% | [COMPARE.md](hw/results/train/COMPARE.md) |
| ชุดลับ 200 รายการ | baseline และ trained ครบ 200/200 · error 0 | `hw/results/quality/` |
| Serving c1 → c2 → c3 (vLLM) | ความจุ c1 2 · c2 64 · c3 128 คน | [SERVING.md](hw/results/serving/SERVING.md) |
| Failover (หยุด GPU 1 ที่วินาทีที่ 30 · ผู้ใช้ 64 คน) | error [0,30) 0 · [30,40) 32 (สตรีมที่ถูกตัดตอนหยุด GPU) · [40,90) 0 · ผ่าน | `hw/results/serving/failover_timeline.json` |
| เว็บโหมด GPU (C1) | 10 รายการผ่านเว็บได้สถานะ (OK 9 · ALERT 1) · upstream 8001 และ 8002 | [E2E.md](hw/results/deploy/E2E.md) · [gpu-e2e.gif](hw/evidence/gif/gpu-e2e.gif) · [gpu-load.gif](hw/evidence/gif/gpu-load.gif) · [gpu-failover.gif](hw/evidence/gif/gpu-failover.gif) |
| Test Case ของเว็บ | 59/59 ผ่าน · Exit Criteria 7/7 | [TEST-REPORT.md](hw/test/TEST-REPORT.md) |
| ค่าเช่า GPU จริง | 2.6180 USD | [cost.md](hw/results/cost.md) |
| ข้อสรุปส่งมอบ | ส่งมอบได้ | [DELIVERY.md](hw/DELIVERY.md) |

### สิ่งที่ไม่เป็นไปตามแผน

- **ช่วง train ยาว 190.6 นาที เกินเพดาน 60 นาที** (K5 · และ K4 K15 ไม่ผ่านตามไปด้วย): รอบแรกเทรนครบงบแต่ OOM ตอน validation (batch 32) ก่อนบันทึก checkpoint · รอบสอง (val batch 4) ถูกเส้นตายของ session ส่ง SIGTERM ระหว่าง validation · train.py บันทึก adapter step-106 ได้หลังจากนั้น แต่ session บันทึกว่าล้ม จึงยังไม่ปิดช่วง train · ช่วง train ปิดเมื่อสั่งรันต่อ (08:09Z)
- `cluster.sh smoke` ล้มเพราะตัวตรวจเอง 2 จุด: vLLM 0.35 ส่ง logprob ของ token หยุดมาในก้อนที่ content ว่าง และ JSON ของ triage ไม่มีช่องว่างหลัง `:` · แก้ตัวตรวจแล้วรันต่อ (ไม่ได้แก้ serving)
- `vast_backcheck.mp4` ไม่มี: ต้องล็อกอิน Vast.ai ในเบราว์เซอร์ภายใน 60 นาทีหลังลบเครื่อง แต่ไม่ได้ล็อกอิน
- `vast_billing.csv` ดึงด้วย `vastai show invoices-v1 --charges` (API เดียวกับหน้า Billing) หลังลบเครื่อง 1 ชั่วโมง เพราะไม่ได้ล็อกอินหน้าเว็บ
- `ssh3.vast.ai` ใช้ DNS ไม่ได้ชั่วคราวช่วง pack · ต่อ ssh ตรงไปที่ IP ของเครื่อง
