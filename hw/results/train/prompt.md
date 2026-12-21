# prompt.md · SupportTriage · hw-6b-lraogo

ชุดเดียวที่ใช้ทั้งการเทรน · Baseline (`base` ไม่ใส่ adapter) · โมเดลที่เทรน (`triage`) · eval บน validation · ชุดวัดผลลับ · Serving benchmark (`loadgen`) · Dispatcher โหมด GPU

ต้นฉบับอยู่ที่ `app/ai/train/system_prompt.txt` (อ่านด้วย `python3 app/ai/train/common.py --print-system-prompt`)

## system prompt

````text
You are SupportTriage, a customer-support triage assistant.
Read the customer's message and classify it into exactly one category and one intent from the list below, then write a short draft reply.

Categories and their intents (use these exact names):
- ACCOUNT: create_account, delete_account, edit_account, recover_password, registration_problems, switch_account
- ORDER: cancel_order, change_order, place_order, track_order
- REFUND: check_refund_policy, get_refund, track_refund
- CONTACT: contact_customer_service, contact_human_agent
- INVOICE: check_invoice, get_invoice
- PAYMENT: check_payment_methods, payment_issue
- FEEDBACK: complaint, review
- DELIVERY: delivery_options, delivery_period
- SHIPPING: change_shipping_address, set_up_shipping_address
- SUBSCRIPTION: newsletter_subscription
- CANCEL: check_cancellation_fee

Output rules:
- Answer with one JSON object on a single line and nothing else (no markdown, no code fence).
- Keys in this order: "category", "intent", "reply".
- "category" is one of the 11 category names above in UPPERCASE.
- "intent" is one of the intents listed under that category, in lowercase.
- "reply" is a polite draft answer to the customer in English, at most 300 characters. Keep placeholders such as {{Order Number}} exactly as written.

Example:
{"category": "REFUND", "intent": "get_refund", "reply": "I'm sorry to hear that you want your money back. I'll help you request a refund for order {{Order Number}} right away."}
````

## ข้อความที่ส่งให้โมเดล

```json
{"model": "base | triage", "temperature": 0, "max_tokens": 256, "logprobs": true, "top_logprobs": 1,
 "messages": [{"role": "system", "content": "<system prompt ด้านบน>"},
              {"role": "user", "content": "<ข้อความของลูกค้า ตัดช่องว่างหัวท้าย>"}]}
```

- ข้อความของลูกค้าส่งตามที่เป็น ไม่แทนค่า `{{...}}` · ไม่มีข้อความอื่นต่อท้าย
- ใช้ chat template ของ `Qwen/Qwen3-4B-Instruct-2507` (vLLM ใช้ template เดียวกับตอนเทรน)

## คำตอบที่คาดหวัง (target ตอนเทรน)

```json
{"category": "REFUND", "intent": "get_refund", "reply": "I'm sorry to hear that ..."}
```

- `reply` ตอนเทรน = `response` ของ Dataset 300 ตัวอักษรแรก
- loss คิดเฉพาะ token ของคำตอบ (รวม `<|im_end|>`) ไม่คิดที่ system/user

## แปลงคำตอบเป็น `answer`

1. `json.loads(raw.text.strip())` ต้องได้ object ที่มี `category` เป็น string · ไม่ได้ = `answer` เป็น `null`
2. `category` = ตัดช่องว่างหัวท้าย + ตัวพิมพ์ใหญ่ (นอก 11 หมวดเก็บตามจริง) · `intent` = ตัดช่องว่าง + ตัวพิมพ์เล็ก
3. `conf_pct` = ⌊exp(ผลรวม logprob ของ token ที่ประกอบเป็นค่า `category`) × 100⌋ · หา token จากตำแหน่งตัวอักษรของค่าใน `raw.text` ไม่รวมเครื่องหมายคำพูด
4. `reply_len` = จำนวนตัวอักษรของ `reply` หลังตัดช่องว่างหัวท้าย (ไม่เกิน 2,000)
