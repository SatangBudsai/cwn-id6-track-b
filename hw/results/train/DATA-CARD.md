# DATA-CARD · SupportTriage · hw-6b-lraogo

## ที่มา

| เรื่อง | ค่า |
|---|---|
| Dataset | [`bitext/Bitext-customer-support-llm-chatbot-training-dataset`](https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset) split `train` |
| ที่โหลดจริง | `https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset` |
| revision (commit) | `430d1a89bd93bd1fa23c16f29dd53e73f0087443` |
| สัญญาอนุญาต | `cdla-sharing-1.0` (ตามหน้า Dataset บน Hugging Face) |
| จำนวนแถวทั้งหมด | 26,872 (โจทย์กำหนด 26,872) |
| คอลัมน์ที่ใช้ | `instruction` (input) · `category` · `intent` · `response` (300 ตัวอักษรแรกเป็น `reply`) |
| ตัวแทนค่า | ใช้ตามที่เป็น เช่น `{{Order Number}}` ไม่แทนค่า |

## การแบ่งข้อมูล

- `SEED` = `int(sha256(NONCE)[:8], 16)` = **330301749**
- กองเทรน = แถว i (เริ่ม 0) ที่ i mod 10 = 0–7 · กอง validation = i mod 10 = 8 · **i mod 10 = 9 ห้ามใช้**
- train = `sorted(random.Random(SEED).sample(กองเทรน, 8000))`
- validation = `sorted(random.Random(SEED).sample(กอง validation, 800))`
- `split.json`: `id` = เลขแถว i เป็น string · `sha256` = sha256 ของ `instruction` UTF-8 หลังตัดช่องว่างหัวท้าย
- ไม่ใช้แถวนอกรายการที่เลือกในการเทรน เลือก checkpoint หรือปรับ prompt

| ชุด | จำนวน | ช่วงเลขแถว |
|---|---:|---|
| train | 8,000 | 0–26870 |
| validation | 800 | 8–26858 |

## ตรวจแถวที่ห้ามใช้

- แถวใน train/validation ที่ i mod 10 = 9: **0** (assert ในสคริปต์)
- แถวใน train ที่ข้อความ (ตัดช่องว่างหัวท้าย) ตรงกับข้อความของแถว i mod 10 = 9: **254** · แบบ normalize (ตัวพิมพ์เล็ก ยุบช่องว่าง): 295
- แถวใน validation ที่ตรงแบบเดียวกัน: **27** · normalize: 30
- ข้อความซ้ำเหล่านี้มาจาก Dataset ที่มีประโยคซ้ำกันในหลายแถว (ไม่ได้ใช้แถวที่ห้าม) · การแบ่งต้องตรงสูตรจึงไม่ตัดออก · ชุดวัดผลลับไม่ซ้ำกับแถวที่ใช้เทรนตามที่โจทย์ระบุ

## สถิติของชุดเทรน

- ความยาว `instruction`: เฉลี่ย 46.8 · ต่ำสุด 8 · สูงสุด 92 ตัวอักษร
- ความยาว `response`: เฉลี่ย 638.8 · ต่ำสุด 57 · สูงสุด 2472 ตัวอักษร
- `response` ที่ยาวเกิน 300 จึงถูกตัด: 7,500 จาก 8,000 (93.8%)

### จำนวนแยกตามหมวด

| category | ทั้ง Dataset | train | validation |
|---|---:|---:|---:|
| `ACCOUNT` | 5,986 | 1,795 | 195 |
| `ORDER` | 3,988 | 1,203 | 118 |
| `REFUND` | 2,992 | 913 | 75 |
| `CONTACT` | 1,999 | 586 | 67 |
| `INVOICE` | 1,999 | 587 | 58 |
| `PAYMENT` | 1,998 | 580 | 57 |
| `FEEDBACK` | 1,997 | 580 | 51 |
| `DELIVERY` | 1,994 | 619 | 58 |
| `SHIPPING` | 1,970 | 546 | 56 |
| `SUBSCRIPTION` | 999 | 314 | 29 |
| `CANCEL` | 950 | 277 | 36 |
| **รวม** | **26,872** | **8,000** | **800** |

### จำนวนแยกตามเจตนา

| category | intent | train | validation |
|---|---|---:|---:|
| `ACCOUNT` | `create_account` | 314 | 33 |
| `ACCOUNT` | `delete_account` | 295 | 31 |
| `ACCOUNT` | `edit_account` | 278 | 31 |
| `ACCOUNT` | `recover_password` | 309 | 28 |
| `ACCOUNT` | `registration_problems` | 304 | 37 |
| `ACCOUNT` | `switch_account` | 295 | 35 |
| `ORDER` | `cancel_order` | 309 | 40 |
| `ORDER` | `change_order` | 282 | 18 |
| `ORDER` | `place_order` | 334 | 24 |
| `ORDER` | `track_order` | 278 | 36 |
| `REFUND` | `check_refund_policy` | 307 | 19 |
| `REFUND` | `get_refund` | 302 | 29 |
| `REFUND` | `track_refund` | 304 | 27 |
| `CONTACT` | `contact_customer_service` | 297 | 34 |
| `CONTACT` | `contact_human_agent` | 289 | 33 |
| `INVOICE` | `check_invoice` | 286 | 22 |
| `INVOICE` | `get_invoice` | 301 | 36 |
| `PAYMENT` | `check_payment_methods` | 302 | 35 |
| `PAYMENT` | `payment_issue` | 278 | 22 |
| `FEEDBACK` | `complaint` | 285 | 26 |
| `FEEDBACK` | `review` | 295 | 25 |
| `DELIVERY` | `delivery_options` | 324 | 27 |
| `DELIVERY` | `delivery_period` | 295 | 31 |
| `SHIPPING` | `change_shipping_address` | 255 | 28 |
| `SHIPPING` | `set_up_shipping_address` | 291 | 28 |
| `SUBSCRIPTION` | `newsletter_subscription` | 314 | 29 |
| `CANCEL` | `check_cancellation_fee` | 277 | 36 |
| | **รวม** | **8,000** | **800** |

## คำตอบเป้าหมาย

JSON 1 บรรทัด ช่องเรียง `category` · `intent` · `reply` (`json.dumps(..., ensure_ascii=False)` · `reply` = `response[:300]`) · system prompt และรูปแบบข้อความอยู่ใน `prompt.md`
