# DELIVERY · รายงานส่งมอบ SupportTriage · hw-6b-lraogo

> สร้างอัตโนมัติโดย `hw/tools/report/make_report.py` จากไฟล์ผลดิบ · 2026-12-21 (เวลาไทย) · ไม่มีตัวเลขที่พิมพ์ด้วยมือ

## ข้อสรุป: ✅ ส่งมอบได้

ผ่านทุกเกณฑ์ส่งมอบในหัวข้อ 2 · ผลชุดวัดผลลับยังรอผู้สอนแจ้ง

| 🧪 ทดสอบเว็บ | 🎯 คุณภาพโมเดล | 🚀 ความจุ (แบบที่ 3) | 🛟 Failover | 💵 ต้นทุน |
|---:|---:|---:|---:|---:|
| **59 / 59** | **0.993** | **128** คน | **ผ่าน** | **$2.62** |
| ผ่าน · ไม่ผ่าน 0<br>Must ผ่านครบ 18/18 เรื่อง | macro F1 บน validation<br>Baseline 0.912 · ผลต่าง +0.081 | c1 2 · c2 64<br>c2÷c1 32.00 · c3÷c2 2.00 | error ช่วง [40, 90) = 0<br>[30, 40) = 32 | ค่าเช่า GPU จริง (1 เครื่อง) |

![ภาพสรุปส่งมอบ 4 ช่อง: ผลทดสอบเว็บ คุณภาพโมเดล ความจุ 3 แบบ และ Failover](evidence/charts/delivery_summary.png)

## 2. เกณฑ์ตัดสินส่งมอบ

ส่งมอบได้ = ทุกข้อด้านล่างที่ไม่ใช่ "ยังไม่ทราบ" ผ่าน

| # | เกณฑ์ | ผล | ค่าจริง |
|--:|---|---|---|
| 1 | Exit Criteria ของ Test Plan ผ่านครบ (ตาม TEST-REPORT) | ✅ ผ่าน | 7 / 7 ข้อผ่าน |
| 2 | User Story ระดับ Must ผ่านทุก Test Case | ✅ ผ่าน | 18 / 18 เรื่อง |
| 3 | Test Case ขั้นต่ำของโจทย์ (หัวข้อ 9) ผ่านครบ | ✅ ผ่าน | 18 / 18 |
| 4 | โมเดลที่เทรนดีกว่า Baseline บน validation ≥ 0.050 | ✅ ผ่าน | 0.993 − 0.912 = +0.081 |
| 5 | ไฟล์ predictions ของชุดวัดผลลับครบตาม `manifest.csv` | ✅ ผ่าน | trained 200/200 · baseline 200/200 · ขาด 0 · ซ้ำ 0 |
| 6 | `summary.json` ตรงกับค่าที่คำนวณซ้ำจาก `loadgen_raw.jsonl` (≤ 1%) | ✅ ผ่าน | ตรงทุกค่า |
| 7 | Serving ผ่าน SLO อย่างน้อย 1 ขั้นในทั้ง 3 แบบ | ✅ ผ่าน | c1 = 2 · c2 = 64 · c3 = 128 |
| 8 | Failover: error ของช่วง [40, 90) = 0 | ✅ ผ่าน | 0 error จาก 949 คำขอ |
| 9 | macro_f1_category บนชุดวัดผลลับ ≥ 0.850 | ⏳ ยังไม่ทราบ | ยังไม่ทราบ · ผู้สอนแจ้งค่าหลังตรวจ (ใส่ใน `results/quality/hidden_score.json` เมื่อทราบ) |

## 3. User Story → Requirement → Test Case → ผล

Test Case ของแต่ละเรื่องมาจากตาราง Traceability ใน [TEST-PLAN.md](test/TEST-PLAN.md) §4 · เรื่องที่อ้างกติกาเฉพาะ (G/R) ใช้ Test Case ของกติกานั้น · เรื่องที่อ้างเฉพาะ FR/NFR ใช้ Test Case ของ FR/NFR · ผลจาก [TEST-REPORT.md](test/TEST-REPORT.md) · ลิงก์ของ Test Case ชี้ GIF หลักฐาน · ❌ = ไม่ผ่าน

| User Story | ระดับ | ต้องการ | Requirement | Test Case | ผล |
|---|---|---|---|---|---|
| **US-01** | Must | เจ้าหน้าที่: วางข้อความลูกค้าหลายข้อความพร้อมกัน บรรทัดละข้อความ ครั้งละไม่เกิน 30 | `FR-02` · `G1` | [`TC-G1-1`](evidence/gif/TC-G1-1.gif) [`TC-G1-2`](evidence/gif/TC-G1-2.gif) [`TC-G1-3`](evidence/gif/TC-G1-3.gif) | ✅ ผ่านครบ 3/3 |
| **US-02** | Must | เจ้าหน้าที่: รู้ทันทีเมื่อมีข้อความยาวเกิน 500 ตัวอักษรหรือบรรทัดว่าง | `FR-02` · `G2` | [`TC-G2-1`](evidence/gif/TC-G2-1.gif) [`TC-G2-2`](evidence/gif/TC-G2-2.gif) [`TC-G2-3`](evidence/gif/TC-G2-3.gif) | ✅ ผ่านครบ 3/3 |
| **US-03** | Must | หัวหน้ากะ: ให้ระบบบอกหมวดและเจตนาของแต่ละข้อความ | `FR-05` · `FR-06` | [`TC-R1-1`](evidence/gif/TC-R1-1.gif) [`TC-R1-2`](evidence/gif/TC-R1-2.gif) [`TC-R1-3`](evidence/gif/TC-R1-3.gif) [`TC-R1-4`](evidence/gif/TC-R1-4.gif) [`TC-R1-5`](evidence/gif/TC-R1-5.gif) [`TC-R2-1`](evidence/gif/TC-R2-1.gif) [`TC-R2-2`](evidence/gif/TC-R2-2.gif) [`TC-R2-3`](evidence/gif/TC-R2-3.gif) [`TC-R3-1`](evidence/gif/TC-R3-1.gif) [`TC-R3-2`](evidence/gif/TC-R3-2.gif) [`TC-R3-3`](evidence/gif/TC-R3-3.gif) [`TC-R4-1`](evidence/gif/TC-R4-1.gif) [`TC-R4-2`](evidence/gif/TC-R4-2.gif) [`TC-R4-3`](evidence/gif/TC-R4-3.gif) [`TC-R4-4`](evidence/gif/TC-R4-4.gif) [`TC-R4-5`](evidence/gif/TC-R4-5.gif) [`TC-R4-6`](evidence/gif/TC-R4-6.gif) [`TC-RX-1`](evidence/gif/TC-RX-1.gif) [`TC-PRI-1`](evidence/gif/TC-PRI-1.gif) [`TC-PRI-2`](evidence/gif/TC-PRI-2.gif) [`TC-UI-1`](evidence/gif/TC-UI-1.gif) [`TC-UI-2`](evidence/gif/TC-UI-2.gif) [`TC-UI-3`](evidence/gif/TC-UI-3.gif) [`TC-G12-1`](evidence/gif/TC-G12-1.gif) | ✅ ผ่านครบ 24/24 |
| **US-04** | Must | เจ้าหน้าที่: เห็นคำตอบร่างขึ้นมาทีละคำระหว่างที่โมเดลยังตอบไม่จบ | `FR-07` | [`TC-SSE-1`](evidence/gif/TC-SSE-1.gif) [`TC-SSE-2`](evidence/gif/TC-SSE-2.gif) | ✅ ผ่านครบ 2/2 |
| **US-05** | Must | เจ้าหน้าที่: ติ๊กชุดด่วนไม่เกิน 5 ข้อความสำหรับลูกค้าที่รอสายอยู่ | `FR-02` · `G3` | [`TC-G3-1`](evidence/gif/TC-G3-1.gif) [`TC-G3-2`](evidence/gif/TC-G3-2.gif) | ✅ ผ่านครบ 2/2 |
| **US-06** | Must | หัวหน้ากะ: ให้งานด่วนแซงคิวติดกันได้ไม่เกิน 4 ข้อความเมื่อมีงานปกติรอ | `FR-04` · `G4` | [`TC-G4-1`](evidence/gif/TC-G4-1.gif) [`TC-G4-2`](evidence/gif/TC-G4-2.gif) | ✅ ผ่านครบ 2/2 |
| **US-07** | Must | หัวหน้ากะ: ให้เรื่องเงินที่ระบบมั่นใจขึ้นว่าต้องจัดการทันที และที่ไม่มั่นใจให้คนดูก่อน | `FR-05` · `R1` | [`TC-R1-1`](evidence/gif/TC-R1-1.gif) [`TC-R1-2`](evidence/gif/TC-R1-2.gif) [`TC-R1-3`](evidence/gif/TC-R1-3.gif) [`TC-R1-4`](evidence/gif/TC-R1-4.gif) [`TC-R1-5`](evidence/gif/TC-R1-5.gif) [`TC-PRI-1`](evidence/gif/TC-PRI-1.gif) [`TC-PRI-2`](evidence/gif/TC-PRI-2.gif) [`TC-R4-5`](evidence/gif/TC-R4-5.gif) [`TC-RX-1`](evidence/gif/TC-RX-1.gif) | ✅ ผ่านครบ 9/9 |
| **US-08** | Must | หัวหน้ากะ: ให้หมวดอื่นที่ระบบไม่มั่นใจขึ้นว่าต้องดู | `FR-05` · `R2` | [`TC-R2-1`](evidence/gif/TC-R2-1.gif) [`TC-R2-2`](evidence/gif/TC-R2-2.gif) [`TC-R2-3`](evidence/gif/TC-R2-3.gif) [`TC-RX-1`](evidence/gif/TC-RX-1.gif) | ✅ ผ่านครบ 4/4 |
| **US-09** | Must | เจ้าหน้าที่: รู้ว่าคำตอบร่างใดสั้นจนใช้ไม่ได้ | `FR-05` · `R3` | [`TC-R3-1`](evidence/gif/TC-R3-1.gif) [`TC-R3-2`](evidence/gif/TC-R3-2.gif) [`TC-R3-3`](evidence/gif/TC-R3-3.gif) [`TC-PRI-1`](evidence/gif/TC-PRI-1.gif) [`TC-RX-1`](evidence/gif/TC-RX-1.gif) | ✅ ผ่านครบ 5/5 |
| **US-10** | Must | หัวหน้ากะ: ให้ข้อความสั้นกว่า 5 ตัวอักษรหรือหมวดนอกรายการขึ้นว่าใช้ไม่ได้ | `FR-05` · `R4` | [`TC-R4-1`](evidence/gif/TC-R4-1.gif) [`TC-R4-2`](evidence/gif/TC-R4-2.gif) [`TC-R4-3`](evidence/gif/TC-R4-3.gif) [`TC-R4-4`](evidence/gif/TC-R4-4.gif) [`TC-R4-5`](evidence/gif/TC-R4-5.gif) [`TC-R4-6`](evidence/gif/TC-R4-6.gif) [`TC-PRI-2`](evidence/gif/TC-PRI-2.gif) [`TC-G2-2`](evidence/gif/TC-G2-2.gif) | ✅ ผ่านครบ 8/8 |
| **US-11** | Must | หัวหน้ากะ: ให้ข้อความที่เข้าหลายเงื่อนไขขึ้นป้ายที่หนักที่สุด | `FR-05` · `G7` | [`TC-PRI-1`](evidence/gif/TC-PRI-1.gif) [`TC-PRI-2`](evidence/gif/TC-PRI-2.gif) | ✅ ผ่านครบ 2/2 |
| **US-12** | Must | หัวหน้ากะ: แก้ป้ายที่ผิดพร้อมเหตุผลอย่างน้อย 10 ตัวอักษร โดยยังเห็นป้ายเดิม | `FR-08` · `G8` | [`TC-G8-1`](evidence/gif/TC-G8-1.gif) [`TC-G8-2`](evidence/gif/TC-G8-2.gif) | ✅ ผ่านครบ 2/2 |
| **US-13** | Must | หัวหน้ากะ: ดูรายงานรายวันแยกทีมพร้อมอัตราปกติและสีแดง | `FR-09` · `G9` · `G10` | [`TC-G9-1`](evidence/gif/TC-G9-1.gif) [`TC-G9-2`](evidence/gif/TC-G9-2.gif) [`TC-G9-3`](evidence/gif/TC-G9-3.gif) [`TC-G9-4`](evidence/gif/TC-G9-4.gif) [`TC-G9-5`](evidence/gif/TC-G9-5.gif) [`TC-G10-1`](evidence/gif/TC-G10-1.gif) | ✅ ผ่านครบ 6/6 |
| **US-14** | Should | หัวหน้ากะ: ดาวน์โหลดรายงานเป็น CSV | `FR-09` · `G11` | [`TC-G11-1`](evidence/gif/TC-G11-1.gif) [`TC-G9-5`](evidence/gif/TC-G9-5.gif) | ✅ ผ่านครบ 2/2 |
| **US-15** | Must | เจ้าหน้าที่: เห็นเฉพาะข้อความของทีมตัวเอง | `FR-01` · `FR-11` · `G12` | [`TC-AUTH-1`](evidence/gif/TC-AUTH-1.gif) [`TC-G8-2`](evidence/gif/TC-G8-2.gif) [`TC-G12-1`](evidence/gif/TC-G12-1.gif) [`TC-G12-2`](evidence/gif/TC-G12-2.gif) [`TC-G12-3`](evidence/gif/TC-G12-3.gif) | ✅ ผ่านครบ 5/5 |
| **US-16** | Must | เจ้าหน้าที่ไอที: ดูคิวค้างและเครื่องที่ทำงานโดยไม่เห็นข้อความลูกค้า | `FR-10` · `FR-11` · `G12` | [`TC-AUTH-1`](evidence/gif/TC-AUTH-1.gif) [`TC-G8-2`](evidence/gif/TC-G8-2.gif) [`TC-G12-1`](evidence/gif/TC-G12-1.gif) [`TC-G12-2`](evidence/gif/TC-G12-2.gif) [`TC-G12-3`](evidence/gif/TC-G12-3.gif) | ✅ ผ่านครบ 5/5 |
| **US-17** | Must | เจ้าหน้าที่: ให้ระบบลองใหม่เองไม่เกิน 3 ครั้ง แล้วส่งข้อความที่ไม่สำเร็จใหม่ได้ | `FR-04` · `G5` | [`TC-G5-1`](evidence/gif/TC-G5-1.gif) [`TC-G5-2`](evidence/gif/TC-G5-2.gif) | ✅ ผ่านครบ 2/2 |
| **US-18** | Must | เจ้าหน้าที่ไอที: ให้ระบบบอกตรง ๆ ว่าเต็มเมื่องานปกติค้างเกิน 200 ข้อความ | `FR-03` · `G6` | [`TC-G6-1`](evidence/gif/TC-G6-1.gif) [`TC-G6-2`](evidence/gif/TC-G6-2.gif) [`TC-G6-3`](evidence/gif/TC-G6-3.gif) [`TC-G6-4`](evidence/gif/TC-G6-4.gif) | ✅ ผ่านครบ 4/4 |
| **US-19** | Must | เจ้าหน้าที่ไอที: ให้ข้อความไปได้เฉพาะเครื่องที่เช่าเองโดยใช้ key และ GPU อีกใบรับงานต่อเมื่อใบหนึ่งดับ | `FR-10` · `FR-13` · `NFR-04` · `NFR-05` | [`TC-G6-1`](evidence/gif/TC-G6-1.gif) [`TC-G12-2`](evidence/gif/TC-G12-2.gif) [`TC-TEL-1`](evidence/gif/TC-TEL-1.gif) [`TC-TEL-2`](evidence/gif/TC-TEL-2.gif) [`TC-SEC-1`](evidence/gif/TC-SEC-1.gif) | ✅ ผ่านครบ 5/5 |
| **US-20** | Should | เจ้าหน้าที่: ให้คำแรกขึ้นภายใน 2 วินาทีและไหลต่อเนื่อง | `FR-07` · `FR-13` · `NFR-01` · `NFR-02` | [`TC-SSE-1`](evidence/gif/TC-SSE-1.gif) [`TC-SSE-2`](evidence/gif/TC-SSE-2.gif) [`TC-TEL-1`](evidence/gif/TC-TEL-1.gif) [`TC-TEL-2`](evidence/gif/TC-TEL-2.gif) [`TC-SEC-1`](evidence/gif/TC-SEC-1.gif) | ✅ ผ่านครบ 5/5 |
| **US-21** | Should | หัวหน้ากะ: ให้ระบบแม่นทุกหมวด รวมหมวดที่มีน้อย | `FR-12` · `NFR-03` | [`TC-TRN-1`](evidence/gif/TC-TRN-1.gif) | ✅ ผ่านครบ 1/1 |
| **US-22** | Could | หัวหน้ากะ: เห็นเรื่องที่ต้องจัดการทันทีเด่นกว่าแถวอื่น | `FR-06` · `NFR-07` | [`TC-UI-1`](evidence/gif/TC-UI-1.gif) [`TC-UI-2`](evidence/gif/TC-UI-2.gif) [`TC-UI-3`](evidence/gif/TC-UI-3.gif) [`TC-G12-1`](evidence/gif/TC-G12-1.gif) [`TC-G9-2`](evidence/gif/TC-G9-2.gif) | ✅ ผ่านครบ 5/5 |

สรุป: Must 18/18 เรื่องผ่านทุก Test Case · Test Case ทั้งหมด 59 ผ่าน · 0 ไม่ผ่าน

## 4. ผล Serving (GPU จริง)

| แบบ | ความจุ (คน) | TTFT p95 ที่ความจุ (ms) | speed p5 ที่ความจุ (tps) | throughput ที่ความจุ (คำขอ/วินาที) | error ที่ความจุ (%) |
|---|--:|--:|--:|--:|--:|
| **แบบที่ 1 (c1)** | **2** | 1,519 | 63.52 | 0.75 | 0.00 |
| **แบบที่ 2 (c2)** | **64** | 263 | 24.84 | 20.12 | 0.00 |
| **แบบที่ 3 (c3)** | **128** | 375 | 25.85 | 41.42 | 0.00 |

SLO: TTFT p95 ≤ 2,000 ms · speed p5 ≥ 15 tps · error < 1% · Failover: error [0, 30) = 0 · [30, 40) = 32 · [40, 90) = 0 (✅ ผ่าน) · รายละเอียดและคอขวด: [SERVING.md](results/serving/SERVING.md)

## 5. ผลโมเดล

| ชุดที่วัด | Baseline | โมเดลที่เทรน | ผลต่าง | เกณฑ์ |
|---|--:|--:|--:|---|
| validation (800 ข้อความ) | 0.912 | **0.993** | +0.081 | ≥ +0.050 ✅ |
| ชุดวัดผลลับ | ผู้สอนแจ้งภายหลัง | ผู้สอนแจ้งภายหลัง | — | เป้า ≥ 0.850 |

ชุดวัดผลลับตอบครบตาม manifest: trained 200/200 (error 0 · `answer` เป็น null 0) · baseline 200/200 (error 0 · null 0) · รายละเอียด: [COMPARE.md](results/train/COMPARE.md)

## 6. สิ่งที่ยังไม่ผ่านตามจริง

**Test Case ที่ไม่ผ่าน** (คัดจาก [TEST-REPORT.md](test/TEST-REPORT.md) §3 · สาเหตุและผลกระทบตามผู้ทดสอบ)

| Test Case | เรื่อง | สาเหตุ | ผลกระทบ / สิ่งที่ควรทำ |
|---|---|---|---|
| [`TC-TRN-1`](evidence/gif/TC-TRN-1.gif) | split จาก SEED คำนวณซ้ำได้ | **แผนผิด** (ใส่ข้อที่พึ่งผลระยะ M ไว้ในชุด D4) · **ยังไม่ผ่านเพราะรอผลระยะ M/C** | ไม่กระทบเว็บ · EC-3 ไม่นับข้อนี้ (ตามแผนฉบับแก้ PR-13) · ไม่ปรับค่าที่คาดเพื่อให้ผ่าน · รันซ้ำหลังระยะ M ด้วย `NONCE=<nonce> npx playwright test -g TC-TRN-1` |

- ⚠️ รายการชุดวัดผลลับที่ตอบผิด (3–10 id) ใน COMPARE.md: ยังไม่มีไฟล์ `hidden_wrong_ids.json` · ต้องให้คนตรวจด้วยตา

## 7. ต้นทุน

ยอดรวมจาก [`results/cost.md`](results/cost.md): **$2.62**

| instance id | ป้ายเครื่อง | รุ่น GPU | ราคาต่อชั่วโมง (รวม) | เริ่ม (UTC) | ลบเครื่อง (UTC) | ค่า GPU | ค่า disk | ค่ารับส่งข้อมูล | **ยอดรวม (USD)** |
|---|---|---|---:|---|---|---:|---:|---:|---:|
| 67060903 | hw-6b-lraogo | 2× RTX 3090 | $0.4163 | 2026-12-21T03:14:12Z | 2026-12-21T09:12:49Z | $1.8260 | $0.5760 | $0.2160 | **$2.6180** |
| ประเภท | รายการ | USD |
|---|---|---:|
| gpu | 5.707 hours at $0.320/hour | 1.8260 |
| disk | 5.985 hours at $0.096/hour | 0.5760 |
| bwd | 13.5 GB Downloaded at $0.016/GB | 0.2110 |
| bwu | 0.3 GB Uploaded at $0.016/GB | 0.0050 |

## 8. ลิงก์หลักฐาน

- **เอกสารออกแบบ:** [User Stories](docs/USER-STORIES.md) · [Requirements](docs/REQUIREMENTS.md) · [Design](docs/DESIGN.md) · [Test Data](docs/TEST-DATA.md)
- **การทดสอบ:** [Test Plan](test/TEST-PLAN.md) · [Plan Review](test/PLAN-REVIEW.md) · [Test Report](test/TEST-REPORT.md) · [GIF ทุก Test Case](evidence/gif) · [Charters](test/CHARTERS.md) · [Exploration](test/EXPLORATION.md)
- **โมเดล:** [COMPARE.md](results/train/COMPARE.md) · [val_predictions.jsonl](results/train/val_predictions.jsonl) · [train-log.csv](results/train/train-log.csv) · [val-log.csv](results/train/val-log.csv) · [train-config.json](results/train/train-config.json) · [model-card.json](results/train/model-card.json) · [predictions.jsonl (ชุดลับ)](results/quality/predictions.jsonl) · [baseline_predictions.jsonl](results/quality/baseline_predictions.jsonl)
- **Serving:** [SERVING.md](results/serving/SERVING.md) · [summary.json](results/serving/summary.json) · [loadgen_raw.jsonl](results/serving/loadgen_raw.jsonl) · [failover_timeline.json](results/serving/failover_timeline.json) · [nginx_access.log](results/serving/nginx_access.log) · [nginx_error.log](results/serving/nginx_error.log) · [nginx.conf](results/serving/nginx.conf)
- **กราฟ (สร้างจากไฟล์ดิบ):** [สรุปส่งมอบ](evidence/charts/delivery_summary.png) · [loss และ metric](evidence/charts/train_curves.png) · [ความจุ](evidence/charts/serving_capacity.png) · [ผลรายขั้น](evidence/charts/serving_levels.png) · [Failover](evidence/charts/failover.png)
- **อื่น ๆ:** [ต้นทุน](results/cost.md) · [แผนงานและ Gantt](plan/PLAN.md) · [รายงานแผนเทียบของจริง](plan/REPORT.md)

## 9. เทียบ Exit Criteria: TEST-PLAN กับ TEST-REPORT

ซ้าย = เงื่อนไขในแผน ([TEST-PLAN.md](test/TEST-PLAN.md) §5) · ขวา = ผลจริงที่ผู้ทดสอบรายงาน ([TEST-REPORT.md](test/TEST-REPORT.md) §4) · คอลัมน์ "ตรวจซ้ำ" คือค่าที่สคริปต์นับเองจากตารางผลรายข้อและไฟล์ GIF

| EC | เงื่อนไข | ค่าที่ต้องได้ (แผน) | ผลจริง (รายงาน) | ผล | ตรวจซ้ำ |
|---|---|---|---|---|---|
| EC-1 | Test Case ที่รันแล้วและมีผลบันทึกใน `TEST-REPORT.md` | **59 / 59 (100%)** | 59 / 59 (หัวข้อ 2 · ตรวจด้วยสคริปต์ หัวข้อ 7) | ✅ ผ่าน | 59 / 59 รหัสในแผนมีผล |
| EC-2 | Test Case ขั้นต่ำของโจทย์หัวข้อ 9 ที่ผ่าน | **18 / 18 (100%)** | 18 / 18 (TC-R1-1…TC-R4-4 · TC-PRI-1 · TC-PRI-2 · TC-SSE-1) | ✅ ผ่าน | 18 / 18 ผ่าน |
| EC-3 | Test Case ที่ผ่าน **ไม่นับ TC-TRN-1** (พึ่งผลระยะ M · PR-13) | **≥ 56 / 58 (≥ 96%)** และข้อที่ไม่ผ่านต้องไม่ใช่ข้อที่อ้าง G1–G8 หรือ G12 · TC-TRN-1 รายงานแยก | 58 / 58 (ไม่นับ TC-TRN-1 ที่ไม่ผ่าน) · ไม่มีข้อไม่ผ่านที่อ้าง G1–G8 G12 | ✅ ผ่าน | 58 / 58 ผ่าน |
| EC-4 | ข้อที่ไม่ผ่านที่จัดสาเหตุแล้ว (เว็บผิด / แผนผิด / สคริปต์ผิด) | **100%** | 1 / 1 (TC-TRN-1 · หัวข้อ 3) | ✅ ผ่าน | 1 / 0 ข้อที่ไม่ผ่านมีสาเหตุ |
| EC-5 | FR และ BR ที่มี Test Case ซึ่งรันแล้วอย่างน้อย 1 ข้อ | **30 / 30** (FR 14 + BR 16) | 30 / 30 · FR-12 มีเฉพาะ TC-TRN-1 ซึ่งรันแล้วแต่ไม่ผ่าน | ✅ ผ่าน | — |
| EC-6 | GIF ใน `hw/evidence/gif/` | **1 ไฟล์ต่อ 1 Test Case (59 ไฟล์)** · 10 fps · กว้าง 960 px · แต่ละไฟล์ ≤ 3 MB และ ≤ 20 วินาที · รวม **≤ 60 MB** | 59 ไฟล์ · ใหญ่สุด 948 KB (TC-G5-2) · ยาวสุด 19.5 วินาที · รวม 35.0 MB (TC-R4-5 ทำใหม่รอบ E 474 KB · 4.9 วินาที) | ✅ ผ่าน | GIF 62 ไฟล์ · ขาด 0 |
| EC-7 | ความนิ่งของผล | รันทั้งชุด 2 รอบติดกัน ผลต่างกัน **≤ 1** Test Case · ใช้เวลารันทั้งชุด ≤ 30 นาที | A B C D ผ่าน/ไม่ผ่านเหมือนกันทุกข้อ (ต่างกัน 0 ข้อ) · E เทียบ D ต่างกัน 1 ข้อ (TC-R4-5 ไม่ผ่าน → ผ่านเพราะแก้โค้ด ไม่ใช่ความไม่แน่นอน) · 7.6–8.5 นาทีต่อรอบ | ✅ ผ่าน | — |

**เทียบกับ `summary.json` (Serving)**

| เกณฑ์ | ค่าในไฟล์ | ผล |
|---|---|---|
| ความจุ c1 · c2 · c3 | 2 · 64 · 128 | ✅ ทุกแบบต้อง > 0 |
| ค่าใน `summary.json` ตรงกับข้อมูลดิบ (≤ 1%) | 24,721 แถวดิบ | ✅ ตรง |
| จำนวนผู้ใช้ Failover = max(1, ⌊ความจุ c3 × 0.5⌋) | 64 (คาด 64) | ✅ |
| error ช่วง [40, 90) = 0 | 0 | ✅ |
