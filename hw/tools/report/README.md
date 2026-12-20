# hw/tools/report · สร้างกราฟและรายงานจากไฟล์ผลดิบ

`make_report.py` อ่านไฟล์ผลที่เครื่องเช่าสร้าง (**ไม่แก้ไฟล์ใดใน `hw/results`**) แล้วเขียน

| ไฟล์ที่สร้าง | จาก |
|---|---|
| `hw/results/train/COMPARE.md` | `val_predictions.jsonl` · `train-log.csv` · `val-log.csv` · `train-config.json` · `model-card.json` · `hidden_wrong_ids.json` |
| `hw/results/serving/SERVING.md` | `loadgen_raw.jsonl` · `summary.json` · `failover_timeline.json` · `nginx*.conf` · `nginx_error.log` · `serve_settings.json` |
| `hw/DELIVERY.md` | ทั้งสองข้างบน + `docs/USER-STORIES.md` · `test/TEST-PLAN.md` · `test/TEST-REPORT.md` · `results/cost.md` · `results/quality/*` |
| `hw/evidence/charts/*.png` | กราฟทั้งหมด (พื้นทึบ · ชุดสีเดียว · ไม่มีแกน y คู่) |

```bash
pip install -r hw/tools/report/requirements.txt      # matplotlib (ฟอนต์ไทย: Garuda/Loma หรือ Noto Sans Thai/Sarabun)
python3 hw/tools/report/make_report.py               # ทั้งหมด
python3 hw/tools/report/make_report.py --only train|serving|delivery
python3 hw/tools/report/make_report.py --candidates 15   # ช่วยเลือก id ชุดลับที่ควรเปิดดูด้วยตา
```

- ไม่มีตัวเลขผลที่พิมพ์ด้วยมือ · ถ้าไฟล์ผลที่ต้องใช้ยังไม่มี สคริปต์**หยุด (exit 2) โดยไม่เขียนอะไร** และบอกว่าขาดไฟล์ใด
- `--hw <โฟลเดอร์>` ชี้โฟลเดอร์ `hw` อื่น (ใช้ทดสอบด้วยข้อมูลสังเคราะห์ใน `/tmp`)
- ตัวชี้วัดใช้สูตรของโจทย์ด้วยเศษส่วนแน่นอน (ไม่มีความคลาดของ float) · ค่า Serving คำนวณซ้ำจาก `loadgen_raw.jsonl` ตามนิยาม `hw_checker` แล้วเทียบกับ `summary.json`

## ไฟล์ที่คนต้องเติม (สคริปต์ไม่เดาให้)

**`hw/results/train/hidden_wrong_ids.json`** · รายการชุดวัดผลลับที่โมเดลที่เทรนตอบผิด 3–10 id ที่ผู้ตรวจเปิดดูข้อความจริงด้วยตาแล้ว (M4b) · ตัวอย่างที่ [`hidden_wrong_ids.example.json`](hidden_wrong_ids.example.json)

```json
{"reviewer": "ชื่อผู้ตรวจ",
 "items": [{"id": "00c97746", "group": "ข้อความกำกวมหลายหมวด", "truth_category": "REFUND", "cause": "ลูกค้าพูดถึงทั้งคืนเงินและยกเลิก"}]}
```
`id` ต้องอยู่ใน `results/quality/predictions.jsonl` · `group` ใช้จัดกลุ่มตามสาเหตุ · `truth_category` ไม่บังคับ (ถ้าตรงกับหมวดที่โมเดลตอบ สคริปต์จะเตือนให้ตรวจซ้ำ)

**`hw/results/serving/serve_settings.json`** · ค่า `--max-num-seqs` ที่ใช้จริงของแต่ละแบบ (ไฟล์ผลดิบไม่มีค่านี้) · ตัวอย่างที่ [`serve_settings.example.json`](serve_settings.example.json) · ถ้าไม่มี `SERVING.md` จะเขียนเตือนไว้ในช่องนั้น · `max_fails` `fail_timeout` upstream อ่านจาก `nginx*.conf` เอง

**`hw/results/quality/hidden_score.json`** (ไม่บังคับ · เมื่อผู้สอนแจ้งผลชุดวัดผลลับ) · `{"baseline": {"macro_f1_category": 0.231}, "trained": {"macro_f1_category": 0.941}}` · ไม่มีไฟล์นี้ `DELIVERY.md` จะเขียนว่า "ยังไม่ทราบ"

## เกณฑ์ข้อสรุปส่งมอบ (หัวข้อ 2 ของ `DELIVERY.md`)

ส่งมอบได้ = ทุกข้อผ่าน: Exit Criteria ของ Test Plan (ตาม TEST-REPORT) · User Story ระดับ Must ผ่านทุก Test Case · Test Case ขั้นต่ำของโจทย์ครบ · ผลต่าง macro F1 บน validation ≥ 0.050 · predictions ครบตาม manifest · `summary.json` ตรงข้อมูลดิบ · ความจุทั้ง 3 แบบ > 0 · Failover error ช่วง [40, 90) = 0 · (macro F1 ชุดลับ ≥ 0.850 เมื่อทราบค่า)

Test Case ของแต่ละ User Story มาจากตาราง Traceability ใน TEST-PLAN §4: เรื่องที่อ้างกติกาเฉพาะ (G/R) ใช้ Test Case ของกติกานั้น · เรื่องที่อ้างเฉพาะ FR/NFR ใช้ของ FR/NFR

## ชุดสีและกราฟ

ชุดสีมาจาก dataviz reference palette สามช่องแรก (น้ำเงิน `#2a78d6` · ส้ม `#eb6834` · เขียวอมฟ้า `#1baf7a`) ตรวจแล้วด้วย `validate_palette.js --pairs all` (ผ่านทุกเกณฑ์ ยกเว้นคำเตือน contrast ของสีเขียวอมฟ้า → ใส่ตัวเลขกำกับทุกแท่งและใช้ลายเส้น/จุดซ้ำช่องสี) · Baseline = ส้ม · โมเดลที่เทรน = น้ำเงิน · c1 c2 c3 = น้ำเงิน ส้ม เขียวอมฟ้า · สีแดงใช้เฉพาะเส้นเกณฑ์และสถานะไม่ผ่านพร้อมข้อความ · พื้นหลังทึบ `#fcfcfb` อ่านได้ทั้งโหมดสว่างและมืดของ GitHub
