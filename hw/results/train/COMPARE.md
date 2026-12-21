# COMPARE · Baseline เทียบโมเดลที่เทรน (validation) · hw-6b-lraogo

> สร้างอัตโนมัติโดย `hw/tools/report/make_report.py` จากไฟล์ใน `results/train/` · ทุกตัวเลขคำนวณซ้ำได้ด้วยคำสั่งท้ายเอกสาร · สร้างเมื่อ 2026-12-21 (เวลาไทย)

| รายการ | ค่า (จาก train-config.json · model-card.json) |
|---|---|
| โมเดลตั้งต้น | `Qwen/Qwen3-4B-Instruct-2507` |
| วิธีเทรน | lora · lora_rank 16 |
| epoch · batch · learning rate | 1 · 16 · 0.0002 |
| seed · GPU | 330301749 · 1 |
| checkpoint ที่เลือก (จาก validation) | step-106 |
| เวลาเทรน | 1,065 วินาที (17.8 นาที) |
| จำนวนข้อความ validation (M) | 800 (Baseline 800) |

## 1. ตัวชี้วัดบน validation

สูตรตามโจทย์: `macro_f1_category` = ค่าเฉลี่ย F1 ของหมวดที่มีในเฉลย (ทศนิยม 3 ตำแหน่ง · เฉลี่ยค่าที่ยังไม่ปัดแล้วปัดครั้งเดียว) · `acc_intent` และ `json_valid_pct` ทศนิยม 1 ตำแหน่ง · `answer` เป็น `null` หรือหมวดนอก 11 หมวด นับเป็นตอบผิด

| ตัวชี้วัด | Baseline | โมเดลที่เทรน | ผลต่าง (เทรน − Baseline) | หน่วย |
|---|--:|--:|--:|---|
| **`macro_f1_category`** (ตัวชี้วัดหลัก) | 0.912 | **0.993** | **+0.081** | 0–1 |
| `acc_intent` | 83.8 | 97.8 | +14.0 | % |
| `json_valid_pct` | 100.0 | 100.0 | +0.0 | % |
| แถวที่ error (status ≠ 200 หรือมี `error`) | 0 | 0 |  | แถว |

- เกณฑ์ของโจทย์ (ใช้กับชุดวัดผลลับ): ผลต่าง `macro_f1_category` ≥ **0.050** · บน validation ของเรา ผลต่าง = **+0.081** → ✅ ผ่านเกณฑ์ (เทียบด้วยค่าที่ปัดแล้ว)

![แท่งเทียบ Baseline กับโมเดลที่เทรนใน 3 ตัวชี้วัด](../../evidence/charts/val_compare.png)

### F1 รายหมวด

| หมวด | n (เฉลย) | Baseline F1 | เทรน F1 | เทรน TP | เทรน FP | เทรน FN |
|---|--:|--:|--:|--:|--:|--:|
| DELIVERY | 58 | 0.946 | **0.973** | 55 | 0 | 3 |
| CANCEL | 36 | 0.615 | **0.986** | 36 | 1 | 0 |
| ORDER | 118 | 0.952 | **0.987** | 118 | 3 | 0 |
| FEEDBACK | 51 | 0.842 | **0.990** | 50 | 0 | 1 |
| REFUND | 75 | 0.919 | **0.993** | 75 | 1 | 0 |
| ACCOUNT | 195 | 0.992 | **0.997** | 194 | 0 | 1 |
| CONTACT | 67 | 0.985 | **1.000** | 67 | 0 | 0 |
| INVOICE | 58 | 1.000 | **1.000** | 58 | 0 | 0 |
| PAYMENT | 57 | 0.934 | **1.000** | 57 | 0 | 0 |
| SHIPPING | 56 | 0.982 | **1.000** | 56 | 0 | 0 |
| SUBSCRIPTION | 29 | 0.866 | **1.000** | 29 | 0 | 0 |

![แท่งแนวนอนเทียบ F1 รายหมวด](../../evidence/charts/val_per_category.png)

## 2. กราฟ loss และตัวชี้วัดระหว่างเทรน

![กราฟซ้าย loss เทรนเทียบ validation · กราฟขวา macro F1 บน validation ต่อ epoch เทียบเส้น Baseline](../../evidence/charts/train_curves.png)

ค่าต่อ epoch (`train_loss` = ค่าเฉลี่ยของ step ทั้งหมดใน epoch นั้นจาก `train-log.csv` · `val_loss` และ `val_metric` จาก `val-log.csv`)

| epoch | step ที่วัด | train_loss (เฉลี่ย) | val_loss | val_loss − train_loss | val_metric (macro F1) |
|--:|--:|--:|--:|--:|--:|
| 0 | 106 | — | 0.6018 | — | 0.9930 |

## 3. Overfitting

⚠️ `val-log.csv` มีเพียง 1 epoch · ต้องมี ≥ 2 epoch จึงสรุปได้ (เกณฑ์ M4c)

## 4. รายการชุดวัดผลลับที่โมเดลที่เทรนตอบผิด (ตรวจด้วยตา)

⚠️ **ยังไม่มีรายการ** · คนตรวจต้องเปิดดูข้อความของชุดวัดผลลับเองแล้วเติมไฟล์ `results/train/hidden_wrong_ids.json` (3–10 `id` พร้อมสาเหตุ) จากนั้นรัน `make_report.py --only train` ซ้ำ · รูปแบบไฟล์ดู `hw/tools/report/README.md` · สคริปต์ไม่เดารายการให้

## 5. คำนวณซ้ำ

```bash
python3 hw/tools/report/make_report.py --only train
```

สคริปต์อ่าน `val_predictions.jsonl` (แยกตามช่อง `model`) · `train-log.csv` · `val-log.csv` · `train-config.json` · `model-card.json` และเขียนกราฟที่ `hw/evidence/charts/` · ไม่แก้ไฟล์ใน `results/`
