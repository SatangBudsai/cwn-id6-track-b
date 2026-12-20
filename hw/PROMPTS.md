# พรอมต์ที่ใช้จริง · SupportTriage

บันทึกตามลำดับเวลา · คำตอบของ AI อยู่ใน [results/answers/](results/answers/)

## ขั้นเตรียม · ระยะ A (A1–A4) · B1 · B2

**เครื่องมือ:** Claude Code (Opus 5.5) บนเครื่องเรา · 20 ธันวาคม 2569

พรอมต์ของผู้ใช้ในการสนทนาที่ทำให้เกิดงานช่วงนี้ (คัดลอกตามจริง):

```text
เขียนแผนมาให้หน่อยว่าต้องทำอะไรยังไงบ้างแบบละเอียด แต่ยังไม่ต้องเริ่มทำ
```

```text
ทำให้เลยได้ไหมที่ทำได้ฉันจะกลับมาดูอีกที
```

ไม่มีพรอมต์แยกรายขั้น: Claude Code อ่านโจทย์กลางและไฟล์โจทย์แล้วทำ A1–A4 · B1 · B2 ต่อกันในรอบเดียว
คำตอบ: [A1-A4.md](results/answers/A1-A4.md) · [B1-B2.md](results/answers/B1-B2.md)

## B3 · ให้ทีม AI สร้างโค้ด

**เครื่องมือ:** `agent-team` ใน container `multi-account` · บัญชี `yolo1` (Claude) · run `cwn6b-20261220-225522` · 20–21 ธันวาคม 2569

พรอมต์ของผู้ใช้ที่กำหนดทีม (คัดลอกตามจริง):

```text
โดนที่ yolo1 ของฉันมี quota มากกว่า yolo2 ให้เน้นไปที่ yolo1 และไม่ต้องใช้ cyolo1 เพราะฉันไม่มี codex
```

พรอมต์ที่ส่งให้แต่ละบล็อก (คัดลอกจาก `graph.json` ของ run):

<details><summary>B01 · โครง Docker Compose และ Next.js</summary>

```text
เป้าหมายรวมของโปรเจกต์: สร้างระบบ SupportTriage (แทร็ก B จัดหมวดข้อความและสตรีมคำตอบร่าง) ป้ายเครื่อง hw-6b-lraogo: เว็บ Next.js พอร์ต 3430 + PostgreSQL Outbox + Dispatcher + โหมดจำลอง (nginx · mock-ai-0 · mock-ai-1) เปิดด้วย docker compose 3 คำสั่ง และชุด AI: เทรน QLoRA ของ Qwen3-4B-Instruct-2507 · vLLM บน 2 GPU · วัดผล · loadgen แบบสตรีม · failover · Live Training Dashboard ตามสเปกใน /workspace/plans/cwn6b/spec/ ทุกข้อ
คุณรับผิดชอบบล็อก B01 (1 ใน 13 บล็อก): โครง Docker Compose และ Next.js
รายละเอียดงาน: อ่านก่อนเริ่ม: /workspace/plans/cwn6b/spec/DESIGN.md และ /workspace/plans/cwn6b/spec/REQUIREMENTS.md · สร้าง docker-compose.yml · .env.example (ค่าตาม DESIGN หัวข้อ 7 ส่วนที่ 1) · web/Dockerfile · web/package.json (Next.js App Router + TypeScript + pg ล็อกรุ่นด้วย package-lock.json) · หน้าเปล่าพอร์ต 3430 · /api/health ที่ต่อฐานข้อมูลจริง · healthcheck ทุก service · mount .git แบบอ่านอย่างเดียวตาม DESIGN 6.9 · ห้ามใส่ key หรือรหัสผ่านจริงในไฟล์ใด อ่านจาก environment เท่านั้น · สภาพแวดล้อม: docker ใน container นี้ใช้ทดสอบได้ ให้ตั้ง COMPOSE_PROJECT_NAME=cwn6b-<รหัสบล็อก> ไม่เปิดพอร์ตชนบล็อกอื่น (ทดสอบผ่าน docker network หรือพอร์ตสุ่ม) และ down -v เฉพาะ project ของตัวเองเมื่อทดสอบเสร็จ ห้ามแตะ container อื่น · ห้ามรัน git commit/push · ห้ามเช่าเครื่องหรือเรียกบริการที่เสียเงิน
ไฟล์ผลที่ต้องเขียน: /workspace/plans/cwn6b/app/docker-compose.yml (โฟลเดอร์ทำงานร่วมของทีม = /workspace/plans/cwn6b/app)
เกณฑ์เสร็จ (ต้องตรวจได้): docker compose config ผ่าน และมี service web db nginx mock-ai-0 mock-ai-1 ครบ
ห้ามแก้หรือลบไฟล์ของบล็อกอื่น เขียนเฉพาะไฟล์ที่ระบุในรายละเอียดงานของบล็อกนี้ (ไฟล์หลัก docker-compose.yml)
ห้ามทำงานนอกโฟลเดอร์ app/ ของแผนนี้
เมื่อเสร็จ ตอบสั้น ๆ 1–2 บรรทัดว่าเขียนไฟล์อะไร (path) และผ่านเกณฑ์เสร็จหรือไม่
```

</details>

<details><summary>B02 · โลโก้</summary>

```text
เป้าหมายรวมของโปรเจกต์: สร้างระบบ SupportTriage (แทร็ก B จัดหมวดข้อความและสตรีมคำตอบร่าง) ป้ายเครื่อง hw-6b-lraogo: เว็บ Next.js พอร์ต 3430 + PostgreSQL Outbox + Dispatcher + โหมดจำลอง (nginx · mock-ai-0 · mock-ai-1) เปิดด้วย docker compose 3 คำสั่ง และชุด AI: เทรน QLoRA ของ Qwen3-4B-Instruct-2507 · vLLM บน 2 GPU · วัดผล · loadgen แบบสตรีม · failover · Live Training Dashboard ตามสเปกใน /workspace/plans/cwn6b/spec/ ทุกข้อ
คุณรับผิดชอบบล็อก B02 (1 ใน 13 บล็อก): โลโก้
รายละเอียดงาน: โลโก้แบนเรียบ 2 สี ไม่มีตัวอักษร: กล่องข้อความ 3 กล่องที่ถูกจัดเรียงเป็นชั้น ห้ามใช้เครื่องหมายการค้าของยี่ห้อจริง · ตอบเป็นโค้ด SVG ล้วน ไม่มี code fence ไม่มีคำอธิบาย
ผลของบล็อกนี้คือเนื้อหาของไฟล์ /workspace/plans/cwn6b/app/web/public/logo.svg — ตอบเป็นเนื้อหาไฟล์ฉบับเต็มในคำตอบ ไม่ต้องเขียนไฟล์เอง (ระบบบันทึกคำตอบที่ชนะลงไฟล์นี้ให้)
เกณฑ์เสร็จ (ต้องตรวจได้): SVG ไฟล์เดียวที่ถูกต้องตาม XML viewBox จัตุรัส 2 สี อ่านออกที่ 32 px ไม่มีตัวอักษรและไม่มีลิงก์ภายนอก
ห้ามแก้หรือลบไฟล์ใด ๆ ใน app/
ตอบเนื้อหาไฟล์ฉบับเต็มเท่านั้น
```

</details>

<details><summary>B03 · Schema PostgreSQL และ seed</summary>

```text
เป้าหมายรวมของโปรเจกต์: สร้างระบบ SupportTriage (แทร็ก B จัดหมวดข้อความและสตรีมคำตอบร่าง) ป้ายเครื่อง hw-6b-lraogo: เว็บ Next.js พอร์ต 3430 + PostgreSQL Outbox + Dispatcher + โหมดจำลอง (nginx · mock-ai-0 · mock-ai-1) เปิดด้วย docker compose 3 คำสั่ง และชุด AI: เทรน QLoRA ของ Qwen3-4B-Instruct-2507 · vLLM บน 2 GPU · วัดผล · loadgen แบบสตรีม · failover · Live Training Dashboard ตามสเปกใน /workspace/plans/cwn6b/spec/ ทุกข้อ
คุณรับผิดชอบบล็อก B03 (1 ใน 13 บล็อก): Schema PostgreSQL และ seed
รายละเอียดงาน: อ่านก่อนเริ่ม: /workspace/plans/cwn6b/spec/DESIGN.md และ /workspace/plans/cwn6b/spec/REQUIREMENTS.md · สร้าง web/db/schema.sql ตาม ER หัวข้อ 2 (index สำหรับ status+urgent+submitted_at และ unit+submitted_at) · web/db/migrate.ts รันตอนเริ่มเว็บ · seed 4 บัญชีด้วยรหัสผ่านที่ hash แล้ว เฉพาะ AI_MODE=mock · web/lib/db.ts (pool ใน globalThis) · สภาพแวดล้อม: docker ใน container นี้ใช้ทดสอบได้ ให้ตั้ง COMPOSE_PROJECT_NAME=cwn6b-<รหัสบล็อก> ไม่เปิดพอร์ตชนบล็อกอื่น (ทดสอบผ่าน docker network หรือพอร์ตสุ่ม) และ down -v เฉพาะ project ของตัวเองเมื่อทดสอบเสร็จ ห้ามแตะ container อื่น · ห้ามรัน git commit/push · ห้ามเช่าเครื่องหรือเรียกบริการที่เสียเงิน
ไฟล์ผลที่ต้องเขียน: /workspace/plans/cwn6b/app/web/db/schema.sql (โฟลเดอร์ทำงานร่วมของทีม = /workspace/plans/cwn6b/app)
เกณฑ์เสร็จ (ต้องตรวจได้): รันซ้ำ 2 ครั้งบนฐานข้อมูลเปล่าและฐานข้อมูลเดิมไม่ error และมี 4 บัญชีเมื่อ AI_MODE=mock
ไฟล์ของบล็อกก่อนหน้าที่ต้องอ่านก่อนเริ่ม (อ่านเองจากไฟล์ ไม่ต้องให้ใครส่งเนื้อหามา):
- /workspace/plans/cwn6b/app/docker-compose.yml (ผลของ B01: โครง Docker Compose และ Next.js)
ห้ามแก้หรือลบไฟล์ของบล็อกอื่น เขียนเฉพาะไฟล์ที่ระบุในรายละเอียดงานของบล็อกนี้ (ไฟล์หลัก web/db/schema.sql)
ห้ามทำงานนอกโฟลเดอร์ app/ ของแผนนี้
เมื่อเสร็จ ตอบสั้น ๆ 1–2 บรรทัดว่าเขียนไฟล์อะไร (path) และผ่านเกณฑ์เสร็จหรือไม่
```

</details>

<details><summary>B04 · กติกาธุรกิจและ unit test ทุกค่าขอบ</summary>

```text
เป้าหมายรวมของโปรเจกต์: สร้างระบบ SupportTriage (แทร็ก B จัดหมวดข้อความและสตรีมคำตอบร่าง) ป้ายเครื่อง hw-6b-lraogo: เว็บ Next.js พอร์ต 3430 + PostgreSQL Outbox + Dispatcher + โหมดจำลอง (nginx · mock-ai-0 · mock-ai-1) เปิดด้วย docker compose 3 คำสั่ง และชุด AI: เทรน QLoRA ของ Qwen3-4B-Instruct-2507 · vLLM บน 2 GPU · วัดผล · loadgen แบบสตรีม · failover · Live Training Dashboard ตามสเปกใน /workspace/plans/cwn6b/spec/ ทุกข้อ
คุณรับผิดชอบบล็อก B04 (1 ใน 13 บล็อก): กติกาธุรกิจและ unit test ทุกค่าขอบ
รายละเอียดงาน: อ่านก่อนเริ่ม: /workspace/plans/cwn6b/spec/DESIGN.md และ /workspace/plans/cwn6b/spec/REQUIREMENTS.md · และ /workspace/plans/cwn6b/spec/TEST-DATA.md /workspace/plans/cwn6b/spec/BUGS-SECRET.md · เขียน web/lib/rules.ts เป็นฟังก์ชันบริสุทธิ์: R1–R4 · G7 · ตรวจ G1 G2 G3 · เลือกกลุ่มของ G4 จาก urgent_streak · Retry-After ของ G6 · ความยาวเหตุผล G8 · อัตราปกติ G9 และสีแดง G10 คิดด้วยจำนวนเต็ม · วันตาม Asia/Bangkok · CSV G11 · ตารางสิทธิ์ G12 · web/lib/rules.test.ts ใช้ node:test · สภาพแวดล้อม: docker ใน container นี้ใช้ทดสอบได้ ให้ตั้ง COMPOSE_PROJECT_NAME=cwn6b-<รหัสบล็อก> ไม่เปิดพอร์ตชนบล็อกอื่น (ทดสอบผ่าน docker network หรือพอร์ตสุ่ม) และ down -v เฉพาะ project ของตัวเองเมื่อทดสอบเสร็จ ห้ามแตะ container อื่น · ห้ามรัน git commit/push · ห้ามเช่าเครื่องหรือเรียกบริการที่เสียเงิน
ไฟล์ผลที่ต้องเขียน: /workspace/plans/cwn6b/app/web/lib/rules.ts (โฟลเดอร์ทำงานร่วมของทีม = /workspace/plans/cwn6b/app)
เกณฑ์เสร็จ (ต้องตรวจได้): unit test ครบทุกแถวของ TEST-DATA.md ผ่านทั้งหมด และ BUG_MODE=1 ทำให้ผิดเฉพาะ 3 จุดใน BUGS-SECRET.md
ไฟล์ของบล็อกก่อนหน้าที่ต้องอ่านก่อนเริ่ม (อ่านเองจากไฟล์ ไม่ต้องให้ใครส่งเนื้อหามา):
- /workspace/plans/cwn6b/app/docker-compose.yml (ผลของ B01: โครง Docker Compose และ Next.js)
ห้ามแก้หรือลบไฟล์ของบล็อกอื่น เขียนเฉพาะไฟล์ที่ระบุในรายละเอียดงานของบล็อกนี้ (ไฟล์หลัก web/lib/rules.ts)
ห้ามทำงานนอกโฟลเดอร์ app/ ของแผนนี้
เมื่อเสร็จ ตอบสั้น ๆ 1–2 บรรทัดว่าเขียนไฟล์อะไร (path) และผ่านเกณฑ์เสร็จหรือไม่
```

</details>

<details><summary>B05 · Mock AI และ NGINX โหมดจำลอง</summary>

```text
เป้าหมายรวมของโปรเจกต์: สร้างระบบ SupportTriage (แทร็ก B จัดหมวดข้อความและสตรีมคำตอบร่าง) ป้ายเครื่อง hw-6b-lraogo: เว็บ Next.js พอร์ต 3430 + PostgreSQL Outbox + Dispatcher + โหมดจำลอง (nginx · mock-ai-0 · mock-ai-1) เปิดด้วย docker compose 3 คำสั่ง และชุด AI: เทรน QLoRA ของ Qwen3-4B-Instruct-2507 · vLLM บน 2 GPU · วัดผล · loadgen แบบสตรีม · failover · Live Training Dashboard ตามสเปกใน /workspace/plans/cwn6b/spec/ ทุกข้อ
คุณรับผิดชอบบล็อก B05 (1 ใน 13 บล็อก): Mock AI และ NGINX โหมดจำลอง
รายละเอียดงาน: อ่านก่อนเริ่ม: /workspace/plans/cwn6b/spec/DESIGN.md และ /workspace/plans/cwn6b/spec/REQUIREMENTS.md · สร้าง nginx/nginx.conf (least_conn · max_fails=1 fail_timeout=10s · proxy_next_upstream error timeout non_idempotent · proxy_connect_timeout 2s · log_format hw · ตรวจ API key) และ mock-ai/ ตาม DESIGN หัวข้อ 5 และ 7 ส่วนที่ 3: poison · fail2 อ่านจาก X-Attempt · MOCK_DELAY_MS · สตรีม SSE รูปแบบ OpenAI พร้อม logprobs ที่คำนวณกลับแล้วได้ conf_pct ตรงกับส่วนนำทุกค่า 0–100 · reply เป็น x ทีละ 10 ตัวห่าง 100 ms · proxy_buffering off · สภาพแวดล้อม: docker ใน container นี้ใช้ทดสอบได้ ให้ตั้ง COMPOSE_PROJECT_NAME=cwn6b-<รหัสบล็อก> ไม่เปิดพอร์ตชนบล็อกอื่น (ทดสอบผ่าน docker network หรือพอร์ตสุ่ม) และ down -v เฉพาะ project ของตัวเองเมื่อทดสอบเสร็จ ห้ามแตะ container อื่น · ห้ามรัน git commit/push · ห้ามเช่าเครื่องหรือเรียกบริการที่เสียเงิน
ไฟล์ผลที่ต้องเขียน: /workspace/plans/cwn6b/app/nginx/nginx.conf (โฟลเดอร์ทำงานร่วมของทีม = /workspace/plans/cwn6b/app)
เกณฑ์เสร็จ (ต้องตรวจได้): curl ผ่าน nginx ได้ header X-Upstream และ X-Request-Id ล็อกตรงรูปแบบ hw และหยุด mock-ai-1 แล้วคำขอถัดไปยังได้ 200
ไฟล์ของบล็อกก่อนหน้าที่ต้องอ่านก่อนเริ่ม (อ่านเองจากไฟล์ ไม่ต้องให้ใครส่งเนื้อหามา):
- /workspace/plans/cwn6b/app/docker-compose.yml (ผลของ B01: โครง Docker Compose และ Next.js)
ห้ามแก้หรือลบไฟล์ของบล็อกอื่น เขียนเฉพาะไฟล์ที่ระบุในรายละเอียดงานของบล็อกนี้ (ไฟล์หลัก nginx/nginx.conf)
ห้ามทำงานนอกโฟลเดอร์ app/ ของแผนนี้
เมื่อเสร็จ ตอบสั้น ๆ 1–2 บรรทัดว่าเขียนไฟล์อะไร (path) และผ่านเกณฑ์เสร็จหรือไม่
```

</details>

<details><summary>B06 · Outbox และ Dispatcher</summary>

```text
เป้าหมายรวมของโปรเจกต์: สร้างระบบ SupportTriage (แทร็ก B จัดหมวดข้อความและสตรีมคำตอบร่าง) ป้ายเครื่อง hw-6b-lraogo: เว็บ Next.js พอร์ต 3430 + PostgreSQL Outbox + Dispatcher + โหมดจำลอง (nginx · mock-ai-0 · mock-ai-1) เปิดด้วย docker compose 3 คำสั่ง และชุด AI: เทรน QLoRA ของ Qwen3-4B-Instruct-2507 · vLLM บน 2 GPU · วัดผล · loadgen แบบสตรีม · failover · Live Training Dashboard ตามสเปกใน /workspace/plans/cwn6b/spec/ ทุกข้อ
คุณรับผิดชอบบล็อก B06 (1 ใน 13 บล็อก): Outbox และ Dispatcher
รายละเอียดงาน: อ่านก่อนเริ่ม: /workspace/plans/cwn6b/spec/DESIGN.md และ /workspace/plans/cwn6b/spec/REQUIREMENTS.md · ทำ DESIGN หัวข้อ 6 ทั้งหมด: รับชุดใน transaction พร้อม advisory lock · หยิบงานโดยล็อก dispatcher_state · ส่งพร้อมกัน 16 ตัว · ลองซ้ำ 3 ครั้ง timeout 60 วินาที · กู้รายการ PROCESSING ตอนเปิดใหม่ · upstream_stats จาก X-Upstream ที่อาจมีหลายที่อยู่ · pause/resume/reset · อ่านสตรีม · แยกค่า reply ทีละ chunk · คิด conf_pct จาก logprobs ของค่า category · ส่ง chunk ผ่าน EventEmitter ใน globalThis · สภาพแวดล้อม: docker ใน container นี้ใช้ทดสอบได้ ให้ตั้ง COMPOSE_PROJECT_NAME=cwn6b-<รหัสบล็อก> ไม่เปิดพอร์ตชนบล็อกอื่น (ทดสอบผ่าน docker network หรือพอร์ตสุ่ม) และ down -v เฉพาะ project ของตัวเองเมื่อทดสอบเสร็จ ห้ามแตะ container อื่น · ห้ามรัน git commit/push · ห้ามเช่าเครื่องหรือเรียกบริการที่เสียเงิน · ใช้ค่าคาดหวังจากผลของ B13 ใน test ของ Dispatcher ถ้าเห็นว่าค่าใดขัดกับ DESIGN ให้รายงานพร้อมเหตุผล ห้ามแก้ให้ตรงเงียบ ๆ
ไฟล์ผลที่ต้องเขียน: /workspace/plans/cwn6b/app/web/dispatcher/index.ts (โฟลเดอร์ทำงานร่วมของทีม = /workspace/plans/cwn6b/app)
เกณฑ์เสร็จ (ต้องตรวจได้): ทดสอบกับฐานข้อมูลและ mock จริง: ลำดับ ด4 ป1 ด4 ป1 ด2 ป8 · fail2 ได้ attempts 3 · poison ได้ ERROR attempts 3 · ส่งพร้อมกันหลายชุดแล้ว P ไม่เกิน 200
ไฟล์ของบล็อกก่อนหน้าที่ต้องอ่านก่อนเริ่ม (อ่านเองจากไฟล์ ไม่ต้องให้ใครส่งเนื้อหามา):
- /workspace/plans/cwn6b/app/web/db/schema.sql (ผลของ B03: Schema PostgreSQL และ seed)
- /workspace/plans/cwn6b/app/web/lib/rules.ts (ผลของ B04: กติกาธุรกิจและ unit test ทุกค่าขอบ)
- /workspace/plans/cwn6b/app/nginx/nginx.conf (ผลของ B05: Mock AI และ NGINX โหมดจำลอง)
- {{file:B13}} (ผลของ B13: ค่าคาดหวังของ Dispatcher)
ห้ามแก้หรือลบไฟล์ของบล็อกอื่น เขียนเฉพาะไฟล์ที่ระบุในรายละเอียดงานของบล็อกนี้ (ไฟล์หลัก web/dispatcher/index.ts)
ห้ามทำงานนอกโฟลเดอร์ app/ ของแผนนี้
เมื่อเสร็จ ตอบสั้น ๆ 1–2 บรรทัดว่าเขียนไฟล์อะไร (path) และผ่านเกณฑ์เสร็จหรือไม่
```

</details>

<details><summary>B07 · API ของเว็บ</summary>

```text
เป้าหมายรวมของโปรเจกต์: สร้างระบบ SupportTriage (แทร็ก B จัดหมวดข้อความและสตรีมคำตอบร่าง) ป้ายเครื่อง hw-6b-lraogo: เว็บ Next.js พอร์ต 3430 + PostgreSQL Outbox + Dispatcher + โหมดจำลอง (nginx · mock-ai-0 · mock-ai-1) เปิดด้วย docker compose 3 คำสั่ง และชุด AI: เทรน QLoRA ของ Qwen3-4B-Instruct-2507 · vLLM บน 2 GPU · วัดผล · loadgen แบบสตรีม · failover · Live Training Dashboard ตามสเปกใน /workspace/plans/cwn6b/spec/ ทุกข้อ
คุณรับผิดชอบบล็อก B07 (1 ใน 13 บล็อก): API ของเว็บ
รายละเอียดงาน: อ่านก่อนเริ่ม: /workspace/plans/cwn6b/spec/DESIGN.md และ /workspace/plans/cwn6b/spec/REQUIREMENTS.md · สร้าง API: auth login/logout · submit (422 · 429 พร้อม Retry-After) · items · resubmit · override · report และ report.csv · telemetry · test/reset และ test/dispatcher (เปิดเมื่อ ENABLE_TEST_API=1 และ X-Test-Key ตรง) · items/[id]/stream แบบ SSE ตาม DESIGN 5.3 ตรวจสิทธิ์ก่อนเปิดสตรีม · เรียกกติกาจาก web/lib/rules.ts เท่านั้น ไม่เขียนตัวเลขกติกาซ้ำ · สภาพแวดล้อม: docker ใน container นี้ใช้ทดสอบได้ ให้ตั้ง COMPOSE_PROJECT_NAME=cwn6b-<รหัสบล็อก> ไม่เปิดพอร์ตชนบล็อกอื่น (ทดสอบผ่าน docker network หรือพอร์ตสุ่ม) และ down -v เฉพาะ project ของตัวเองเมื่อทดสอบเสร็จ ห้ามแตะ container อื่น · ห้ามรัน git commit/push · ห้ามเช่าเครื่องหรือเรียกบริการที่เสียเงิน
ไฟล์ผลที่ต้องเขียน: /workspace/plans/cwn6b/app/web/app/api/submit/route.ts (โฟลเดอร์ทำงานร่วมของทีม = /workspace/plans/cwn6b/app)
เกณฑ์เสร็จ (ต้องตรวจได้): ทุกเส้นทางตรวจสิทธิ์ที่ server: ไม่ล็อกอินได้ 401 บทบาทผิดได้ 403 และ staff2 อ่านรายการของ U1 ไม่ได้
ไฟล์ของบล็อกก่อนหน้าที่ต้องอ่านก่อนเริ่ม (อ่านเองจากไฟล์ ไม่ต้องให้ใครส่งเนื้อหามา):
- /workspace/plans/cwn6b/app/web/db/schema.sql (ผลของ B03: Schema PostgreSQL และ seed)
- /workspace/plans/cwn6b/app/web/lib/rules.ts (ผลของ B04: กติกาธุรกิจและ unit test ทุกค่าขอบ)
ห้ามแก้หรือลบไฟล์ของบล็อกอื่น เขียนเฉพาะไฟล์ที่ระบุในรายละเอียดงานของบล็อกนี้ (ไฟล์หลัก web/app/api/submit/route.ts)
ห้ามทำงานนอกโฟลเดอร์ app/ ของแผนนี้
เมื่อเสร็จ ตอบสั้น ๆ 1–2 บรรทัดว่าเขียนไฟล์อะไร (path) และผ่านเกณฑ์เสร็จหรือไม่
```

</details>

<details><summary>B08 · หน้าเว็บทุกหน้า</summary>

```text
เป้าหมายรวมของโปรเจกต์: สร้างระบบ SupportTriage (แทร็ก B จัดหมวดข้อความและสตรีมคำตอบร่าง) ป้ายเครื่อง hw-6b-lraogo: เว็บ Next.js พอร์ต 3430 + PostgreSQL Outbox + Dispatcher + โหมดจำลอง (nginx · mock-ai-0 · mock-ai-1) เปิดด้วย docker compose 3 คำสั่ง และชุด AI: เทรน QLoRA ของ Qwen3-4B-Instruct-2507 · vLLM บน 2 GPU · วัดผล · loadgen แบบสตรีม · failover · Live Training Dashboard ตามสเปกใน /workspace/plans/cwn6b/spec/ ทุกข้อ
คุณรับผิดชอบบล็อก B08 (1 ใน 13 บล็อก): หน้าเว็บทุกหน้า
รายละเอียดงาน: อ่านก่อนเริ่ม: /workspace/plans/cwn6b/spec/DESIGN.md และ /workspace/plans/cwn6b/spec/REQUIREMENTS.md · สร้าง /login /submit /results /report /telemetry /results/[id] (reply-draft · data-ttft-ms ต่อ SSE) และ build-stamp ทุกหน้า · ภาษาไทย · สถานะมีคำกำกับทุกครั้ง · ใช้ได้ที่จอกว้าง 390 px · /results อัปเดตเองทุก 1 วินาที · แสดงข้อความเต็ม หมวด เจตนา ความมั่นใจ · หลังแก้ผลแสดงสถานะเดิม ผู้แก้ เวลา เหตุผล · สภาพแวดล้อม: docker ใน container นี้ใช้ทดสอบได้ ให้ตั้ง COMPOSE_PROJECT_NAME=cwn6b-<รหัสบล็อก> ไม่เปิดพอร์ตชนบล็อกอื่น (ทดสอบผ่าน docker network หรือพอร์ตสุ่ม) และ down -v เฉพาะ project ของตัวเองเมื่อทดสอบเสร็จ ห้ามแตะ container อื่น · ห้ามรัน git commit/push · ห้ามเช่าเครื่องหรือเรียกบริการที่เสียเงิน · โลโก้อยู่ที่ /logo.svg (บล็อก B12 จะวางไฟล์ให้) ต้องไม่พังถ้ายังไม่มีไฟล์
ไฟล์ผลที่ต้องเขียน: /workspace/plans/cwn6b/app/web/app/results/page.tsx (โฟลเดอร์ทำงานร่วมของทีม = /workspace/plans/cwn6b/app)
เกณฑ์เสร็จ (ต้องตรวจได้): data-testid และ data-* ครบทุกตัวใน DESIGN หัวข้อ 7 ส่วนที่ 4 และหน้า /results แสดง 300 แถวได้
ไฟล์ของบล็อกก่อนหน้าที่ต้องอ่านก่อนเริ่ม (อ่านเองจากไฟล์ ไม่ต้องให้ใครส่งเนื้อหามา):
- /workspace/plans/cwn6b/app/web/app/api/submit/route.ts (ผลของ B07: API ของเว็บ)
ห้ามแก้หรือลบไฟล์ของบล็อกอื่น เขียนเฉพาะไฟล์ที่ระบุในรายละเอียดงานของบล็อกนี้ (ไฟล์หลัก web/app/results/page.tsx)
ห้ามทำงานนอกโฟลเดอร์ app/ ของแผนนี้
เมื่อเสร็จ ตอบสั้น ๆ 1–2 บรรทัดว่าเขียนไฟล์อะไร (path) และผ่านเกณฑ์เสร็จหรือไม่
```

</details>

<details><summary>B09 · เตรียมข้อมูล เทรน และวัด validation</summary>

```text
เป้าหมายรวมของโปรเจกต์: สร้างระบบ SupportTriage (แทร็ก B จัดหมวดข้อความและสตรีมคำตอบร่าง) ป้ายเครื่อง hw-6b-lraogo: เว็บ Next.js พอร์ต 3430 + PostgreSQL Outbox + Dispatcher + โหมดจำลอง (nginx · mock-ai-0 · mock-ai-1) เปิดด้วย docker compose 3 คำสั่ง และชุด AI: เทรน QLoRA ของ Qwen3-4B-Instruct-2507 · vLLM บน 2 GPU · วัดผล · loadgen แบบสตรีม · failover · Live Training Dashboard ตามสเปกใน /workspace/plans/cwn6b/spec/ ทุกข้อ
คุณรับผิดชอบบล็อก B09 (1 ใน 13 บล็อก): เตรียมข้อมูล เทรน และวัด validation
รายละเอียดงาน: อ่าน /workspace/plans/cwn6b/spec/PROBLEM.md หัวข้อ 2 3 6 และ /workspace/plans/cwn6b/spec/README_hw.md หัวข้อ 'รูปแบบของไฟล์ผล' · สร้าง ai/train/prepare_data.py train.py eval_val.py · SEED คิดจาก NONCE · เขียน split.json train-config.json train-log.csv (ทุก optimizer step) val-log.csv (ทุก epoch) model-card.json curves.png DATA-CARD.md · หยุดเองก่อนครบ 55 นาที · เลือกแถวตามสูตร random.Random(SEED) · ห้ามใช้แถวที่ i mod 10 = 9 · คำตอบเป้าหมาย JSON category intent reply (response 300 ตัวอักษรแรก) · system prompt มี 11 หมวดและ 27 เจตนา บันทึกที่ prompt.md · ใช้ warmup_steps ไม่ใช้ warmup_ratio · สภาพแวดล้อม: docker ใน container นี้ใช้ทดสอบได้ ให้ตั้ง COMPOSE_PROJECT_NAME=cwn6b-<รหัสบล็อก> ไม่เปิดพอร์ตชนบล็อกอื่น (ทดสอบผ่าน docker network หรือพอร์ตสุ่ม) และ down -v เฉพาะ project ของตัวเองเมื่อทดสอบเสร็จ ห้ามแตะ container อื่น · ห้ามรัน git commit/push · ห้ามเช่าเครื่องหรือเรียกบริการที่เสียเงิน
ไฟล์ผลที่ต้องเขียน: /workspace/plans/cwn6b/app/ai/train/train.py (โฟลเดอร์ทำงานร่วมของทีม = /workspace/plans/cwn6b/app)
เกณฑ์เสร็จ (ต้องตรวจได้): โหมด --smoke กับข้อมูลชุดเล็กสร้างไฟล์ครบและตรง schema ทุกช่อง ทุกบรรทัดมี tag ที่ถูก
ไฟล์ของบล็อกก่อนหน้าที่ต้องอ่านก่อนเริ่ม (อ่านเองจากไฟล์ ไม่ต้องให้ใครส่งเนื้อหามา):
- /workspace/plans/cwn6b/app/docker-compose.yml (ผลของ B01: โครง Docker Compose และ Next.js)
ห้ามแก้หรือลบไฟล์ของบล็อกอื่น เขียนเฉพาะไฟล์ที่ระบุในรายละเอียดงานของบล็อกนี้ (ไฟล์หลัก ai/train/train.py)
ห้ามทำงานนอกโฟลเดอร์ app/ ของแผนนี้
เมื่อเสร็จ ตอบสั้น ๆ 1–2 บรรทัดว่าเขียนไฟล์อะไร (path) และผ่านเกณฑ์เสร็จหรือไม่
```

</details>

<details><summary>B10 · Serving บน 2 GPU</summary>

```text
เป้าหมายรวมของโปรเจกต์: สร้างระบบ SupportTriage (แทร็ก B จัดหมวดข้อความและสตรีมคำตอบร่าง) ป้ายเครื่อง hw-6b-lraogo: เว็บ Next.js พอร์ต 3430 + PostgreSQL Outbox + Dispatcher + โหมดจำลอง (nginx · mock-ai-0 · mock-ai-1) เปิดด้วย docker compose 3 คำสั่ง และชุด AI: เทรน QLoRA ของ Qwen3-4B-Instruct-2507 · vLLM บน 2 GPU · วัดผล · loadgen แบบสตรีม · failover · Live Training Dashboard ตามสเปกใน /workspace/plans/cwn6b/spec/ ทุกข้อ
คุณรับผิดชอบบล็อก B10 (1 ใน 13 บล็อก): Serving บน 2 GPU
รายละเอียดงาน: อ่านก่อนเริ่ม: /workspace/plans/cwn6b/spec/DESIGN.md และ /workspace/plans/cwn6b/spec/REQUIREMENTS.md · สร้างสคริปต์เปิด vLLM พอร์ต 8001 (GPU 0) และ 8002 (GPU 1) พร้อม adapter ชื่อ triage และโมเดลตั้งต้นชื่อ base · nginx_c1.conf nginx_c2.conf nginx.conf (c3) · cluster.sh มีคำสั่ง up-c1 up-c2 up-c3 stop-gpu1 down และรอจนพร้อม · ตั้ง CUDA_VISIBLE_DEVICES ต่อกลุ่ม · API key อยู่ในไฟล์แยกที่ include · สภาพแวดล้อม: docker ใน container นี้ใช้ทดสอบได้ ให้ตั้ง COMPOSE_PROJECT_NAME=cwn6b-<รหัสบล็อก> ไม่เปิดพอร์ตชนบล็อกอื่น (ทดสอบผ่าน docker network หรือพอร์ตสุ่ม) และ down -v เฉพาะ project ของตัวเองเมื่อทดสอบเสร็จ ห้ามแตะ container อื่น · ห้ามรัน git commit/push · ห้ามเช่าเครื่องหรือเรียกบริการที่เสียเงิน
ไฟล์ผลที่ต้องเขียน: /workspace/plans/cwn6b/app/ai/serve/cluster.sh (โฟลเดอร์ทำงานร่วมของทีม = /workspace/plans/cwn6b/app)
เกณฑ์เสร็จ (ต้องตรวจได้): bash -n ผ่าน · nginx -t ผ่านทั้ง 3 ไฟล์ · server ในโหมด fake model ตอบตรง contract
ไฟล์ของบล็อกก่อนหน้าที่ต้องอ่านก่อนเริ่ม (อ่านเองจากไฟล์ ไม่ต้องให้ใครส่งเนื้อหามา):
- /workspace/plans/cwn6b/app/docker-compose.yml (ผลของ B01: โครง Docker Compose และ Next.js)
ห้ามแก้หรือลบไฟล์ของบล็อกอื่น เขียนเฉพาะไฟล์ที่ระบุในรายละเอียดงานของบล็อกนี้ (ไฟล์หลัก ai/serve/cluster.sh)
ห้ามทำงานนอกโฟลเดอร์ app/ ของแผนนี้
เมื่อเสร็จ ตอบสั้น ๆ 1–2 บรรทัดว่าเขียนไฟล์อะไร (path) และผ่านเกณฑ์เสร็จหรือไม่
```

</details>

<details><summary>B11 · วัดชุดลับ loadgen failover และ dashboard</summary>

```text
เป้าหมายรวมของโปรเจกต์: สร้างระบบ SupportTriage (แทร็ก B จัดหมวดข้อความและสตรีมคำตอบร่าง) ป้ายเครื่อง hw-6b-lraogo: เว็บ Next.js พอร์ต 3430 + PostgreSQL Outbox + Dispatcher + โหมดจำลอง (nginx · mock-ai-0 · mock-ai-1) เปิดด้วย docker compose 3 คำสั่ง และชุด AI: เทรน QLoRA ของ Qwen3-4B-Instruct-2507 · vLLM บน 2 GPU · วัดผล · loadgen แบบสตรีม · failover · Live Training Dashboard ตามสเปกใน /workspace/plans/cwn6b/spec/ ทุกข้อ
คุณรับผิดชอบบล็อก B11 (1 ใน 13 บล็อก): วัดชุดลับ loadgen failover และ dashboard
รายละเอียดงาน: อ่าน /workspace/plans/cwn6b/spec/README_hw.md หัวข้อ 'การวัดคุณภาพบนชุดวัดผลลับ' 'การวัด Serving' และ 'ระบบหลักฐาน' ทั้งหมด · สร้าง ai/eval/eval_hidden.py (ลำดับ ORDER · พร้อมกัน 4 · ไม่ส่งซ้ำ) · ai/loadgen/loadgen.py (c1 c2 c3 ตามกติกาหยุด) · ai/loadgen/failover.py · ai/loadgen/summarize.py · dashboard/ (4 ช่องตามขั้นที่ 4) · dashboard/capture.py จับภาพทุก 20 วินาทีพร้อมเบลออีเมล ยอดเงิน และ key · สภาพแวดล้อม: docker ใน container นี้ใช้ทดสอบได้ ให้ตั้ง COMPOSE_PROJECT_NAME=cwn6b-<รหัสบล็อก> ไม่เปิดพอร์ตชนบล็อกอื่น (ทดสอบผ่าน docker network หรือพอร์ตสุ่ม) และ down -v เฉพาะ project ของตัวเองเมื่อทดสอบเสร็จ ห้ามแตะ container อื่น · ห้ามรัน git commit/push · ห้ามเช่าเครื่องหรือเรียกบริการที่เสียเงิน
ไฟล์ผลที่ต้องเขียน: /workspace/plans/cwn6b/app/ai/loadgen/loadgen.py (โฟลเดอร์ทำงานร่วมของทีม = /workspace/plans/cwn6b/app)
เกณฑ์เสร็จ (ต้องตรวจได้): รันกับ mock แล้ว summary.json คำนวณซ้ำจาก loadgen_raw.jsonl ได้ตรง และนิยาม percentile ผ่านตัวอย่าง 20 ค่าในโจทย์
ไฟล์ของบล็อกก่อนหน้าที่ต้องอ่านก่อนเริ่ม (อ่านเองจากไฟล์ ไม่ต้องให้ใครส่งเนื้อหามา):
- /workspace/plans/cwn6b/app/ai/train/train.py (ผลของ B09: เตรียมข้อมูล เทรน และวัด validation)
- /workspace/plans/cwn6b/app/ai/serve/cluster.sh (ผลของ B10: Serving บน 2 GPU)
ห้ามแก้หรือลบไฟล์ของบล็อกอื่น เขียนเฉพาะไฟล์ที่ระบุในรายละเอียดงานของบล็อกนี้ (ไฟล์หลัก ai/loadgen/loadgen.py)
ห้ามทำงานนอกโฟลเดอร์ app/ ของแผนนี้
เมื่อเสร็จ ตอบสั้น ๆ 1–2 บรรทัดว่าเขียนไฟล์อะไร (path) และผ่านเกณฑ์เสร็จหรือไม่
```

</details>

<details><summary>B13 · ค่าคาดหวังของ Dispatcher</summary>

```text
เป้าหมายรวมของโปรเจกต์: สร้างระบบ SupportTriage (แทร็ก B จัดหมวดข้อความและสตรีมคำตอบร่าง) ป้ายเครื่อง hw-6b-lraogo: เว็บ Next.js พอร์ต 3430 + PostgreSQL Outbox + Dispatcher + โหมดจำลอง (nginx · mock-ai-0 · mock-ai-1) เปิดด้วย docker compose 3 คำสั่ง และชุด AI: เทรน QLoRA ของ Qwen3-4B-Instruct-2507 · vLLM บน 2 GPU · วัดผล · loadgen แบบสตรีม · failover · Live Training Dashboard ตามสเปกใน /workspace/plans/cwn6b/spec/ ทุกข้อ
คุณรับผิดชอบบล็อก B13 (1 ใน 13 บล็อก): ค่าคาดหวังของ Dispatcher
รายละเอียดงาน: อ่าน /workspace/plans/cwn6b/spec/REQUIREMENTS.md /workspace/plans/cwn6b/spec/DESIGN.md หัวข้อ 6 และ /workspace/plans/cwn6b/spec/TEST-DATA.md · คำนวณด้วยมือทีละขั้น ห้ามเดา: (1) ลำดับหยิบงานเมื่อค้างด่วน 4 ปกติ 1 ด่วน 4 ปกติ 1 ด่วน 2 ปกติ 8 ตามตัวอย่างใน TEST-DATA (2) ลำดับเมื่อมีด่วนอย่างเดียว 7 รายการ (3) ลำดับเมื่อ urgent_streak=4 ค้างมาจากรอบก่อนแล้วมีปกติเข้ามา 1 (4) attempts และสถานะสุดท้ายของ fail2 และ poison (5) รับหรือปฏิเสธเมื่อ P+n เท่ากับ 199 200 201 พร้อม Retry-After · โครง JSON: {"cases":[{"id","input","expected","reason"}]} · ผู้ตัดสินต้องใส่ JSON ฉบับเต็มที่ถูกในช่อง answer
ผลของบล็อกนี้คือเนื้อหาของไฟล์ /workspace/plans/cwn6b/app/web/dispatcher/expected.json — ตอบเป็นเนื้อหาไฟล์ฉบับเต็มในคำตอบ ไม่ต้องเขียนไฟล์เอง (ระบบบันทึกคำตอบที่ถูกลงไฟล์นี้ให้)
เกณฑ์เสร็จ (ต้องตรวจได้): JSON ล้วน มีครบ 5 กรณี ทุกกรณีมี input expected และ reason ที่อ้างรหัส BR หรือหัวข้อ DESIGN
ห้ามแก้หรือลบไฟล์ใด ๆ ใน app/
ตอบเนื้อหาไฟล์ฉบับเต็มเท่านั้น
```

</details>

<details><summary>B12 · รวมระบบและ smoke test</summary>

```text
เป้าหมายรวมของโปรเจกต์: สร้างระบบ SupportTriage (แทร็ก B จัดหมวดข้อความและสตรีมคำตอบร่าง) ป้ายเครื่อง hw-6b-lraogo: เว็บ Next.js พอร์ต 3430 + PostgreSQL Outbox + Dispatcher + โหมดจำลอง (nginx · mock-ai-0 · mock-ai-1) เปิดด้วย docker compose 3 คำสั่ง และชุด AI: เทรน QLoRA ของ Qwen3-4B-Instruct-2507 · vLLM บน 2 GPU · วัดผล · loadgen แบบสตรีม · failover · Live Training Dashboard ตามสเปกใน /workspace/plans/cwn6b/spec/ ทุกข้อ
คุณรับผิดชอบบล็อก B12 (1 ใน 13 บล็อก): รวมระบบและ smoke test
รายละเอียดงาน: อ่านก่อนเริ่ม: /workspace/plans/cwn6b/spec/DESIGN.md และ /workspace/plans/cwn6b/spec/REQUIREMENTS.md · แก้จุดที่แต่ละบล็อกต่อกันไม่ลงตัว · เขียน test/smoke.mjs ที่ไล่ V1–V17 ตาม DESIGN หัวข้อ 7 ส่วนที่ 5 · รันสิ่งที่รันได้ใน container แล้วบันทึกผลจริงใน TEST.md ข้อที่ยังไม่ได้รันให้เขียนว่ายังไม่ได้รัน · สภาพแวดล้อม: docker ใน container นี้ใช้ทดสอบได้ ให้ตั้ง COMPOSE_PROJECT_NAME=cwn6b-<รหัสบล็อก> ไม่เปิดพอร์ตชนบล็อกอื่น (ทดสอบผ่าน docker network หรือพอร์ตสุ่ม) และ down -v เฉพาะ project ของตัวเองเมื่อทดสอบเสร็จ ห้ามแตะ container อื่น · ห้ามรัน git commit/push · ห้ามเช่าเครื่องหรือเรียกบริการที่เสียเงิน · คัดลอก SVG จากผลของ B02 ไปที่ web/public/logo.svg และ JSON จากผลของ B13 ไปที่ web/dispatcher/expected.json (ตัด code fence ถ้ามี)
ไฟล์ผลที่ต้องเขียน: /workspace/plans/cwn6b/app/TEST.md (โฟลเดอร์ทำงานร่วมของทีม = /workspace/plans/cwn6b/app)
เกณฑ์เสร็จ (ต้องตรวจได้): npm ci และ npm run build ผ่าน · unit test ผ่านทั้งหมด · สคริปต์ smoke ตรวจ V1–V17 มีครบ และ TEST.md บันทึกผลจริงรวมข้อที่ไม่ผ่าน
ไฟล์ของบล็อกก่อนหน้าที่ต้องอ่านก่อนเริ่ม (อ่านเองจากไฟล์ ไม่ต้องให้ใครส่งเนื้อหามา):
- {{file:B02}} (ผลของ B02: โลโก้)
- /workspace/plans/cwn6b/app/web/dispatcher/index.ts (ผลของ B06: Outbox และ Dispatcher)
- /workspace/plans/cwn6b/app/web/app/results/page.tsx (ผลของ B08: หน้าเว็บทุกหน้า)
- /workspace/plans/cwn6b/app/ai/loadgen/loadgen.py (ผลของ B11: วัดชุดลับ loadgen failover และ dashboard)
บล็อกนี้เป็นบล็อกรวมระบบ/ทดสอบสุดท้าย (รันคนเดียว) แก้ไฟล์ของบล็อกอื่นได้เท่าที่จำเป็นเพื่อรวมและทดสอบ
ห้ามทำงานนอกโฟลเดอร์ app/ ของแผนนี้
เมื่อเสร็จ ตอบสั้น ๆ 1–2 บรรทัดว่าเขียนไฟล์อะไร (path) และผ่านเกณฑ์เสร็จหรือไม่
```

</details>

<details><summary>FIX1 · แก้ไขหลังรวมระบบ (run cwn6b-fix1)</summary>

```text
คุณดูแลการแก้ไขหลังรวมระบบของแอปที่ /workspace/plans/cwn6b/app (สเปก: /workspace/plans/cwn6b/spec/DESIGN.md และ /workspace/plans/cwn6b/spec/README_hw.md หัวข้อ "ข้อกำหนดของเว็บเพื่อการตรวจ")
ในการส่งงานจริง แอปนี้จะอยู่ที่ <repo>/hw/app ดังนั้น .git ของ repository อยู่ที่ ../../.git ไม่ใช่ ../.git
1) แก้ค่าเริ่มต้นของ GIT_DIR_HOST ทั้งใน docker-compose.yml และ .env.example ให้ถูก และแก้ข้อความใน TEST.md ที่บอกว่า ../.git ถูกต้อง
2) ทำให้ npm audit ของ web ไม่มีช่องโหว่ระดับ high ถ้าทำได้โดยไม่เปลี่ยน major version ของ next (ห้าม --force) ถ้าทำไม่ได้ให้บันทึกเหตุผลใน TEST.md
3) ทดสอบในโครงจริง: สร้าง git repo ชั่วคราวใน /workspace/plans/_tmp_b คัดลอกแอปไปที่ hw/app (ไม่เอา node_modules .next logs/*.log) commit แล้ว git clone ไปอีกโฟลเดอร์ จากนั้นใน hw/app ของตัว clone รันแค่ cp .env.example .env และ docker compose up -d --build (COMPOSE_PROJECT_NAME=cwn6b-fix · ตั้ง WEB_PORT ให้ไม่ชนพอร์ตอื่น) ต้องได้ /api/health 200 และ build-stamp แสดง hw-6b-lraogo กับรหัส commit ของ clone ตรงกับ git rev-parse --short HEAD และ git status ใน clone ต้องไม่มีโฟลเดอร์ .git แปลกปลอมเพิ่ม
4) รัน test/smoke.mjs V1-V17 ครบกับ clone นั้น และทดสอบ V16 ตามสเปกตรง ๆ: docker compose stop mock-ai-1 รอ 10 วินาที ส่ง 20 รายการ ต้องจบโดยไม่มี ERROR ครบ 20
5) ถ้าเจอบั๊กในแอปให้แก้ที่ /workspace/plans/cwn6b/app แล้วทดสอบซ้ำ ห้ามแก้ test ให้ผ่านโดยไม่แก้สาเหตุ ห้ามเปลี่ยนกติกาธุรกิจ
6) เสร็จแล้ว docker compose -p cwn6b-fix down -v ลบ /workspace/plans/_tmp_b และลบ web/node_modules web/.next และ __pycache__ ใน /workspace/plans/cwn6b/app · เพิ่มหัวข้อ "แก้ไขหลังรวมระบบ" ใน TEST.md พร้อมผลจริง
ห้ามแตะ container อื่น ห้าม git push ห้ามเช่าเครื่องหรือเรียกบริการที่เสียเงิน ต้องจบก่อนนาทีที่ 35 และตอบเป็นผลสุดท้าย ไม่ใช่สถานะรอผล
7) ก่อนทดสอบข้อ 4 ให้รัน web/dispatcher/dispatcher.test.ts กับฐานข้อมูลและ mock จริงของ project cwn6b-fix (B12 ยังไม่ได้รัน) และรัน smoke V1-V17 ครบทั้งชุดหลังการแก้ V16 ล่าสุด บันทึกผลจริงใน TEST.md
```

</details>

ผล: [plan/REPORT.md](plan/REPORT.md) · [app/TEST.md](app/TEST.md)

## ระยะ D และงานเตรียมระยะ C · ให้ทีม AI ทดสอบ แก้บั๊ก และเตรียมสคริปต์ GPU

**พรอมต์จริงของผู้สอบ** (พิมพ์ในแชตกับ Claude Code ผู้ประสานงาน · คัดลอกตามที่พิมพ์):

> ทำให้เลยได้ไหมที่ทำได้ฉันจะกลับมาดูอีกที
> ทำให้เสร็จทั้งหมดทุกข้อทดสอบต่างๆให้เรียบร้อยและต้องการให้ออกแบบรายงานให้ดีดูง่าย และทำตามการบ้านทั้งหมดและถ้ามีการใช้ robot flow ให้จัดการ setting ให้หมดเลย
> และถ้าอันไหนต้องการ key ทำให้เลย
> โอเครถ้าโคาต้ามาแล้วทำต่อจนเสร็จ

Claude Code (ผู้ประสานงาน) แปลงคำสั่งเป็นงานของทีมด้านล่าง ส่งผ่านสกิล `agent-team` · ทุกงานรันด้วยบัญชี `yolo1` (Claude Code) เพราะไม่มีบัญชี Codex · รุ่นและผลอยู่ใน `ledger.jsonl` ของแต่ละ run

### ระยะ D (D1–D5) (run `cwn6b-qa`)

<details><summary>D12 · opus · ผล: ok</summary>

```text
โปรเจกต์ SupportTriage (hw-6b-lraogo) · repo clone ที่ /workspace/plans/cwn6b/repo · โจทย์กลาง /workspace/plans/cwn6b/spec/README_hw.md · โจทย์ข้อนี้ /workspace/plans/cwn6b/spec/PROBLEM.md · เอกสาร /workspace/plans/cwn6b/repo/hw/docs/
กติการ่วม:
- โหมดจำลองเท่านั้น เปิดเว็บด้วย cd /workspace/plans/cwn6b/repo/hw/app && cp -n .env.example .env && COMPOSE_PROJECT_NAME=cwn6b-qa WEB_PORT=3472 docker compose up -d --build แล้วใช้ http://127.0.0.1:3472 ถ้าเปิดอยู่แล้วใช้ต่อได้ ห้ามแตะ container อื่น
- ห้ามเปิดอ่าน hw/docs/BUGS-SECRET.md และห้ามอ่านบรรทัดที่เกี่ยวกับ BUG_MODE ในซอร์ส (ระยะ D5 ต้องล่าบั๊กโดยไม่เห็นเฉลย)
- ห้าม git commit/push ห้ามเช่าเครื่องหรือเรียกบริการที่เสียเงิน ห้ามแก้โค้ดใน hw/app ถ้าพบบั๊กของเว็บให้บันทึก
- เขียนเอกสารเป็นภาษาไทยอ่านง่าย รายงานเฉพาะสิ่งที่รันจริง ข้อที่ไม่ผ่านต้องเขียนว่าไม่ผ่าน
- คำตอบสุดท้ายต้องเป็นผลที่จบแล้ว ไม่ใช่สถานะรอผล
งาน D1 และ D2:
1) hw/test/CHARTERS.md: Test Charter อย่างน้อย 5 ใบ (ภารกิจ · ขอบเขต · ความเสี่ยง · เวลา · ข้อมูลที่ใช้)
2) สำรวจเว็บจริงด้วย playwright-cli (npm i -g @playwright/cli ถ้ายังไม่มี ใช้ chromium ใน /ms-playwright) ทุก Charter แล้วเขียน hw/test/EXPLORATION.md โดยแต่ละข้อเขียน "ผลที่คาด" ก่อน "ผลที่พบ" รวมจอ 390 px และ /results 300 แถว
3) hw/test/TEST-PLAN.md: 40-55 Test Case รหัส TC-... มี Test Case ขั้นต่ำของโจทย์ข้อนี้หัวข้อ 9 ครบ (18 ข้อ) โดยใช้รหัสเดิม · รวม TC-SSE-1 · ค่าขอบของ G1-G12 · ทุก FR และ BR ใน REQUIREMENTS.md มี Test Case อย่างน้อย 1 ข้อ พร้อมตาราง Traceability FR/BR → TC · แต่ละข้อมี ขั้นตอน ข้อมูลทดสอบ ผลที่คาดหวังที่ตรวจได้ · Exit Criteria เป็นตัวเลขอย่างน้อย 3 ข้อ · ระบุผู้เขียนว่า yolo1 (Claude)
ตรวจด้วยสคริปต์ว่าทุก FR/BR ถูกอ้างถึงและรหัสไม่ซ้ำ
```

</details>

<details><summary>D3 · opus · ผล: ok</summary>

```text
โปรเจกต์ SupportTriage (hw-6b-lraogo) · repo clone ที่ /workspace/plans/cwn6b/repo · โจทย์กลาง /workspace/plans/cwn6b/spec/README_hw.md · โจทย์ข้อนี้ /workspace/plans/cwn6b/spec/PROBLEM.md · เอกสาร /workspace/plans/cwn6b/repo/hw/docs/
กติการ่วม:
- โหมดจำลองเท่านั้น เปิดเว็บด้วย cd /workspace/plans/cwn6b/repo/hw/app && cp -n .env.example .env && COMPOSE_PROJECT_NAME=cwn6b-qa WEB_PORT=3472 docker compose up -d --build แล้วใช้ http://127.0.0.1:3472 ถ้าเปิดอยู่แล้วใช้ต่อได้ ห้ามแตะ container อื่น
- ห้ามเปิดอ่าน hw/docs/BUGS-SECRET.md และห้ามอ่านบรรทัดที่เกี่ยวกับ BUG_MODE ในซอร์ส (ระยะ D5 ต้องล่าบั๊กโดยไม่เห็นเฉลย)
- ห้าม git commit/push ห้ามเช่าเครื่องหรือเรียกบริการที่เสียเงิน ห้ามแก้โค้ดใน hw/app ถ้าพบบั๊กของเว็บให้บันทึก
- เขียนเอกสารเป็นภาษาไทยอ่านง่าย รายงานเฉพาะสิ่งที่รันจริง ข้อที่ไม่ผ่านต้องเขียนว่าไม่ผ่าน
- คำตอบสุดท้ายต้องเป็นผลที่จบแล้ว ไม่ใช่สถานะรอผล
งาน D3: คุณเป็นผู้ตรวจอิสระ ไม่ใช่ผู้เขียน ตรวจ hw/test/TEST-PLAN.md เทียบโจทย์ DESIGN และ REQUIREMENTS หาช่องว่าง ค่าที่คาดผิด ขั้นตอนที่ตรวจผลไม่ได้ และค่าขอบที่ขาด เขียน hw/test/PLAN-REVIEW.md เป็นตาราง รหัส · ความรุนแรง (สูง/กลาง/ต่ำ) · ปัญหา · หลักฐานอ้างอิง · ข้อเสนอ · ช่อง "ผลการแก้" เว้นไว้ให้ผู้แก้เติม
บรรทัดแรก ๆ ต้องระบุตามจริง: ผู้เขียน yolo1 (Claude Code) · ผู้ตรวจ yolo1 (Claude Code) คนละบทสนทนา · ไม่ใช่การตรวจข้ามค่าย เพราะไม่มีบัญชี Codex · ห้ามแก้ TEST-PLAN.md เอง
```

</details>

<details><summary>D4 · opus · ผล: ok</summary>

```text
โปรเจกต์ SupportTriage (hw-6b-lraogo) · repo clone ที่ /workspace/plans/cwn6b/repo · โจทย์กลาง /workspace/plans/cwn6b/spec/README_hw.md · โจทย์ข้อนี้ /workspace/plans/cwn6b/spec/PROBLEM.md · เอกสาร /workspace/plans/cwn6b/repo/hw/docs/
กติการ่วม:
- โหมดจำลองเท่านั้น เปิดเว็บด้วย cd /workspace/plans/cwn6b/repo/hw/app && cp -n .env.example .env && COMPOSE_PROJECT_NAME=cwn6b-qa WEB_PORT=3472 docker compose up -d --build แล้วใช้ http://127.0.0.1:3472 ถ้าเปิดอยู่แล้วใช้ต่อได้ ห้ามแตะ container อื่น
- ห้ามเปิดอ่าน hw/docs/BUGS-SECRET.md และห้ามอ่านบรรทัดที่เกี่ยวกับ BUG_MODE ในซอร์ส (ระยะ D5 ต้องล่าบั๊กโดยไม่เห็นเฉลย)
- ห้าม git commit/push ห้ามเช่าเครื่องหรือเรียกบริการที่เสียเงิน ห้ามแก้โค้ดใน hw/app ถ้าพบบั๊กของเว็บให้บันทึก
- เขียนเอกสารเป็นภาษาไทยอ่านง่าย รายงานเฉพาะสิ่งที่รันจริง ข้อที่ไม่ผ่านต้องเขียนว่าไม่ผ่าน
- คำตอบสุดท้ายต้องเป็นผลที่จบแล้ว ไม่ใช่สถานะรอผล
งาน D3 (แก้) และ D4:
1) แก้ TEST-PLAN.md ตามข้อรุนแรงสูงทุกข้อและข้อกลางที่สมเหตุผล แล้วเติมช่อง "ผลการแก้" ใน PLAN-REVIEW.md ทุกข้อ
2) hw/test/e2e/: โปรเจกต์ Playwright (TypeScript · package-lock.json) ชื่อ test ขึ้นต้นด้วยรหัส TC ตรงกับแผนทุกข้อ รันผ่านเบราว์เซอร์จริง ไม่ใช่เรียก API อย่างเดียว อ่าน BASE จาก env · reset ข้อมูลก่อนแต่ละข้อ · worker เดียว
3) อัดวิดีโอแต่ละข้อแล้วแปลงเป็น GIF ด้วย ffmpeg-static (npm) ที่ hw/evidence/gif/<รหัส TC>.gif: 10 fps กว้าง 960 px ไม่เกิน 3 MB ยาวไม่เกิน 20 วินาที (ตัดหรือเร่งเฉพาะส่วนรอได้) รวมทุกไฟล์ต้องไม่เกิน 60 MB ภาพต้องเห็นผลที่ใช้ตัดสินของข้อนั้นจริง ไม่ใช่หน้าว่าง ให้เปิดดูเฟรมตัวอย่างอย่างน้อย 6 ไฟล์
4) รันครบทุกข้อ แล้วเขียน hw/test/TEST-REPORT.md: สรุปจำนวน · ตารางผลรายข้อพร้อมลิงก์ GIF · ข้อที่ไม่ผ่านจัดเป็น เว็บผิด / แผนผิด / สคริปต์ผิด พร้อมหลักฐาน · เทียบ Exit Criteria · ข้อที่เคยไม่ผ่านแล้วแก้สคริปต์ต้องบันทึกประวัติ
5) ตรวจด้วยสคริปต์ว่าจำนวน TC ในแผน รายงาน test และ GIF ตรงกันครบ · ใส่ .gitignore กัน node_modules test-results วิดีโอดิบ
```

</details>

<details><summary>D5 · sonnet · ผล: ok</summary>

```text
โปรเจกต์ SupportTriage (hw-6b-lraogo) · repo clone ที่ /workspace/plans/cwn6b/repo · โจทย์กลาง /workspace/plans/cwn6b/spec/README_hw.md · โจทย์ข้อนี้ /workspace/plans/cwn6b/spec/PROBLEM.md · เอกสาร /workspace/plans/cwn6b/repo/hw/docs/
กติการ่วม:
- โหมดจำลองเท่านั้น เปิดเว็บด้วย cd /workspace/plans/cwn6b/repo/hw/app && cp -n .env.example .env && COMPOSE_PROJECT_NAME=cwn6b-qa WEB_PORT=3472 docker compose up -d --build แล้วใช้ http://127.0.0.1:3472 ถ้าเปิดอยู่แล้วใช้ต่อได้ ห้ามแตะ container อื่น
- ห้ามเปิดอ่าน hw/docs/BUGS-SECRET.md และห้ามอ่านบรรทัดที่เกี่ยวกับ BUG_MODE ในซอร์ส (ระยะ D5 ต้องล่าบั๊กโดยไม่เห็นเฉลย)
- ห้าม git commit/push ห้ามเช่าเครื่องหรือเรียกบริการที่เสียเงิน ห้ามแก้โค้ดใน hw/app ถ้าพบบั๊กของเว็บให้บันทึก
- เขียนเอกสารเป็นภาษาไทยอ่านง่าย รายงานเฉพาะสิ่งที่รันจริง ข้อที่ไม่ผ่านต้องเขียนว่าไม่ผ่าน
- คำตอบสุดท้ายต้องเป็นผลที่จบแล้ว ไม่ใช่สถานะรอผล
งาน D5 ล่าบั๊ก: คุณไม่รู้ว่าบั๊กคืออะไร ห้ามเปิด BUGS-SECRET.md ห้ามอ่านซอร์สเพื่อหาบั๊ก
1) เปิดเว็บใหม่ด้วย BUG_MODE=1 ใน project เดิม (BUG_MODE=1 COMPOSE_PROJECT_NAME=cwn6b-qa WEB_PORT=3472 docker compose up -d web)
2) รันชุดทดสอบ hw/test/e2e ทั้งชุด โดยไม่เขียนทับ GIF เดิมใน hw/evidence/gif เก็บผลดิบ (JSON reporter) ภาพหน้าจอของข้อที่ไม่ผ่าน และล็อกไว้ใน hw/test/evidence/bughunt/
3) เขียน hw/test/BUG-HUNT.md: จับได้กี่ข้อจาก 3 · แต่ละบั๊ก: พฤติกรรมที่ผิด กติกาที่เกี่ยว รหัส TC ที่จับได้ ค่าที่คาดกับค่าที่พบ · ตัวเลขต้องตรงกับผลรัน · ถ้าคิดว่าจับไม่ครบ ให้เขียนสาเหตุและ Test Case ที่ควรเพิ่ม
4) เปิดกลับเป็น BUG_MODE=0 ตรวจว่า TC ที่จับบั๊กกลับมาผ่าน แล้ว docker compose -p cwn6b-qa down -v
```

</details>

### แก้บั๊ก · ทดสอบซ้ำ · สคริปต์ GPU · ตัวสร้างรายงาน (run `cwn6b-fix2`)

<details><summary>FIX2 · opus · ผล: ok</summary>

```text
โปรเจกต์ SupportTriage (hw-6b-lraogo) · repo clone ที่ /workspace/plans/cwn6b/repo (ต้นฉบับโค้ดตอนนี้คือ /workspace/plans/cwn6b/repo/hw/app) · โจทย์กลาง /workspace/plans/cwn6b/spec/README_hw.md · โจทย์ข้อนี้ /workspace/plans/cwn6b/spec/PROBLEM.md · สเปก /workspace/plans/cwn6b/spec/DESIGN.md
กติกาการทำงาน: ห้าม git commit/push · ห้ามเช่าเครื่องหรือเรียกบริการที่เสียเงิน · ห้ามแตะ container ของงานอื่น · ห้ามแก้ recorder.py · ห้ามเปลี่ยนกติกาธุรกิจ · ห้ามเปิดหรือแก้ hw/docs/BUGS-SECRET.md และส่วน BUG_MODE · เครื่องมี RAM จำกัด อย่ารันงานหนักพร้อมกัน · รายงานเฉพาะผลที่รันจริง · คำตอบสุดท้ายต้องเป็นผลที่จบแล้ว
งานอื่นรันพร้อมกันใน repo เดียวกัน แก้เฉพาะไฟล์ที่งานนี้ระบุ
งานแก้บั๊ก (ไฟล์ใน hw/app/nginx hw/app/docker-compose.yml hw/app/ai/train hw/app/ai/serve hw/app/ai/eval และ hw/app/TEST.md):
1) NGINX โหมดจำลองต้องตอบ 401 เมื่อ Authorization ไม่มีหรือ key ไม่ตรงกับค่าจริงตาม DESIGN (ตอนนี้รับ key อะไรก็ได้) โดย key มาจาก AI_API_KEY มีค่าเริ่มต้นของโหมดจำลอง ต้องยังเปิดเว็บได้ด้วย cp .env.example .env && docker compose up -d --build อย่างเดียว ห้ามใส่ key จริงในไฟล์ที่ commit · ทดสอบ 3 กรณี ไม่มี/ผิด/ถูก
2) ตรวจว่าไฟล์ asset ของ Release อยู่ใน <hw>/results/train/weights/ และ sha256 ใน model-card.json ตรงกับไฟล์จริง รัน train smoke ซ้ำให้ check_outputs ผ่านครบ · ตรวจความเข้ากันของ vllm กับ transformers รุ่น 5 ตามข้อควรระวังในโจทย์กลาง (แยก venv ของ vllm ออกจาก venv ของการเทรนถ้าจำเป็น)
2.1) TC-R4-5 แก้เว็บ: category จาก AI ต้องตัดช่องว่างหัวท้ายและแปลงเป็นตัวพิมพ์ใหญ่ก่อนตัดสิน ตาม PROBLEM หัวข้อ 4 แก้ที่ hw/app/web/lib และ unit test ที่ขัดกับโจทย์ (rules.test.ts แถวบรรทัด 136) พร้อมอธิบายใน TEST.md
3) ทดสอบใน git clone ชั่วคราวตามโครง hw/app จริง (COMPOSE_PROJECT_NAME=cwn6b-fix2 พอร์ตไม่ชน) รัน test/smoke.mjs V1-V17 ครบ แล้ว down -v และลบของชั่วคราว · บันทึกใน TEST.md
```

</details>

<details><summary>RETEST · sonnet · ผล: ok</summary>

```text
โปรเจกต์ SupportTriage (hw-6b-lraogo) · repo clone ที่ /workspace/plans/cwn6b/repo (ต้นฉบับโค้ดตอนนี้คือ /workspace/plans/cwn6b/repo/hw/app) · โจทย์กลาง /workspace/plans/cwn6b/spec/README_hw.md · โจทย์ข้อนี้ /workspace/plans/cwn6b/spec/PROBLEM.md · สเปก /workspace/plans/cwn6b/spec/DESIGN.md
กติกาการทำงาน: ห้าม git commit/push · ห้ามเช่าเครื่องหรือเรียกบริการที่เสียเงิน · ห้ามแตะ container ของงานอื่น · ห้ามแก้ recorder.py · ห้ามเปลี่ยนกติกาธุรกิจ · ห้ามเปิดหรือแก้ hw/docs/BUGS-SECRET.md และส่วน BUG_MODE · เครื่องมี RAM จำกัด อย่ารันงานหนักพร้อมกัน · รายงานเฉพาะผลที่รันจริง · คำตอบสุดท้ายต้องเป็นผลที่จบแล้ว
งานอื่นรันพร้อมกันใน repo เดียวกัน แก้เฉพาะไฟล์ที่งานนี้ระบุ
งานทดสอบซ้ำหลังแก้บั๊ก TC-R4-5 (หมวดตัวพิมพ์เล็กต้องถูกแปลงเป็นตัวพิมพ์ใหญ่และตัดช่องว่างก่อนตัดสิน ตาม PROBLEM หัวข้อ 4): เปิดเว็บจากโค้ดที่แก้แล้วด้วย cd /workspace/plans/cwn6b/repo/hw/app && COMPOSE_PROJECT_NAME=cwn6b-qa WEB_PORT=3472 BUG_MODE=0 docker compose up -d --build
1) รันชุด hw/test/e2e ทั้งชุด 1 รอบ (regression) ไม่เขียนทับ GIF เดิมของข้อที่ผลไม่เปลี่ยน · ทำ GIF ใหม่เฉพาะข้อที่ผลเปลี่ยน ให้เพดานเดิม
2) อัปเดต hw/test/TEST-REPORT.md ตามผลจริง: สรุปจำนวน ตารางรายข้อ Exit Criteria และประวัติบั๊กที่พบแล้วแก้ (ก่อนแก้/หลังแก้ พร้อมหลักฐาน) · TC-TRN-1 ยังไม่ผ่านได้เพราะรอผลระยะ M/C ให้เขียนตามจริง ห้ามแก้ค่าที่คาดเพื่อให้ผ่าน
3) ปรับหน้าแรกของ TEST-REPORT.md ให้อ่านจบใน 1 นาที: ข้อสรุป ตารางตัวเลขหลัก และลิงก์ไปรายละเอียด · รันสคริปต์ตรวจนับ TC = GIF = รายงาน · เปิดเว็บทิ้งไว้ให้งานถัดไป
```

</details>

<details><summary>GPURUN · opus · ผล: ok</summary>

```text
โปรเจกต์ SupportTriage (hw-6b-lraogo) · repo clone ที่ /workspace/plans/cwn6b/repo (ต้นฉบับโค้ดตอนนี้คือ /workspace/plans/cwn6b/repo/hw/app) · โจทย์กลาง /workspace/plans/cwn6b/spec/README_hw.md · โจทย์ข้อนี้ /workspace/plans/cwn6b/spec/PROBLEM.md · สเปก /workspace/plans/cwn6b/spec/DESIGN.md
กติกาการทำงาน: ห้าม git commit/push · ห้ามเช่าเครื่องหรือเรียกบริการที่เสียเงิน · ห้ามแตะ container ของงานอื่น · ห้ามแก้ recorder.py · ห้ามเปลี่ยนกติกาธุรกิจ · ห้ามเปิดหรือแก้ hw/docs/BUGS-SECRET.md และส่วน BUG_MODE · เครื่องมี RAM จำกัด อย่ารันงานหนักพร้อมกัน · รายงานเฉพาะผลที่รันจริง · คำตอบสุดท้ายต้องเป็นผลที่จบแล้ว
งานอื่นรันพร้อมกันใน repo เดียวกัน แก้เฉพาะไฟล์ที่งานนี้ระบุ
งานสคริปต์รัน GPU ครบวงจร สร้าง hw/app/ai/run/ เท่านั้น (ถ้าต้องแก้ไฟล์อื่นใน hw/app/ai หรือ hw/app/dashboard เพราะเจอบั๊กจริง ให้แก้ได้และบันทึก) อ่านหัวข้อ ระบบหลักฐาน · การวัด Serving · การวัดคุณภาพ · K1-K15 ในโจทย์กลางให้ละเอียดก่อน
เครื่องที่เช่า: image pytorch/pytorch CUDA 12.x · 2 GPU 24 GB เท่ากัน · แอปอยู่ ~/hw/app · HW_ROOT=~/hw · ชุดวัดผลลับอยู่ ~/hidden_eval (นอก results) · recorder ถูกเปิดก่อนแล้ว
1) hw/app/ai/run/session.sh <step> มีขั้น: install · preflight · data · train · eval · serve · load · failover · pack และ all-until-serve · ทุกขั้นเขียน ~/hw/PHASE ตรงตามตารางก่อนเริ่มงาน · รันซ้ำหลังหลุดได้โดยไม่เขียนทับผลที่สมบูรณ์ · มี log แยกนอก results · ออก exit code จริง · รันผ่าน nohup/tmux ได้
   preflight ตรวจ: torch.cuda.is_available และ 2 GPU · /usr/bin/nvidia-smi · ดิสก์ว่าง · nginx ffmpeg · recorder ยังทำงานและ push ล่าสุดสำเร็จ · nonce และ tag ตรง · ไฟล์ hidden_eval ตรง manifest.csv ทุก sha256
   install ติดตั้งและดาวน์โหลดโมเดลตั้งแต่ช่วง setup เพื่อไม่กินเวลา train · pin รุ่นที่เข้ากันได้
   train จำกัดให้ช่วง train ทั้งช่วงไม่เกิน 55 นาที และมีค่าเริ่มต้นที่คาดว่าจบใน 25-40 นาทีบน RTX 3090 เพราะงบจำกัด
   eval วัด validation (macro_f1_category และ acc_intent) และชุดลับ baseline กับ trained ผ่าน NGINX แบบที่ 3 รวมไม่เกิน 60 นาที
   load และ failover เรียกสคริปต์เดิมให้ครบตามกติกา แล้วรัน summarize.py --check
   pack รวมวิดีโอ timelapse ด้วย ffmpeg ตามโจทย์ก่อนเข้า teardown และตรวจว่า weights อยู่ใน heartbeat แล้ว
2) hw/app/ai/run/local.md: ลำดับคำสั่งฝั่งเครื่องเรา (Windows 11 + Git Bash มี python node ssh scp) แบบคัดลอกวางได้: ส่งไฟล์ · tunnel · dashboard · capture · ต่อเว็บ AI_MODE=gpu · ดึงผลกลับ · ลบเครื่อง · backcheck · ห้ามใส่ key จริง
3) ซ้อมจริงทุกขั้นด้วย FAKE_MODEL=1 ในโฟลเดอร์ HOME จำลองนอก repo (ข้าม GPU และใช้ข้อมูลสังเคราะห์ ย่อเวลาได้เฉพาะโหมดซ้อม) พร้อม recorder จำลองหรือ stub nvidia-smi แล้วเขียน hw/app/ai/run/check_evidence.py ที่ตรวจ K2 K4 K5 K7 K8 K9 K10 K11 K15 จากไฟล์ผลจริงได้เอง รันกับผลซ้อมแล้วแสดงผลจริง · ลบของชั่วคราวเมื่อเสร็จ ไม่ให้ผลซ้อมหลงเหลือใน hw/results
```

</details>

<details><summary>REPORTGEN · sonnet · ผล: ok</summary>

```text
โปรเจกต์ SupportTriage (hw-6b-lraogo) · repo clone ที่ /workspace/plans/cwn6b/repo (ต้นฉบับโค้ดตอนนี้คือ /workspace/plans/cwn6b/repo/hw/app) · โจทย์กลาง /workspace/plans/cwn6b/spec/README_hw.md · โจทย์ข้อนี้ /workspace/plans/cwn6b/spec/PROBLEM.md · สเปก /workspace/plans/cwn6b/spec/DESIGN.md
กติกาการทำงาน: ห้าม git commit/push · ห้ามเช่าเครื่องหรือเรียกบริการที่เสียเงิน · ห้ามแตะ container ของงานอื่น · ห้ามแก้ recorder.py · ห้ามเปลี่ยนกติกาธุรกิจ · ห้ามเปิดหรือแก้ hw/docs/BUGS-SECRET.md และส่วน BUG_MODE · เครื่องมี RAM จำกัด อย่ารันงานหนักพร้อมกัน · รายงานเฉพาะผลที่รันจริง · คำตอบสุดท้ายต้องเป็นผลที่จบแล้ว
งานอื่นรันพร้อมกันใน repo เดียวกัน แก้เฉพาะไฟล์ที่งานนี้ระบุ
งานออกแบบรายงานให้อ่านง่ายและสวย สร้าง hw/tools/report/ เท่านั้น: make_report.py (python + matplotlib) อ่านไฟล์ผลดิบจริงแล้วสร้างกราฟกับเอกสาร ห้ามพิมพ์ตัวเลขผลด้วยมือและห้ามมีตัวเลขสมมติ ถ้าไฟล์ผลยังไม่มีให้หยุดพร้อมบอกว่าขาดไฟล์ใด
เอกสารที่สร้าง (ภาษาไทย · Markdown ที่แสดงบน GitHub ได้ทั้งโหมดสว่างและมืด):
- hw/results/train/COMPARE.md: ตาราง Baseline กับโมเดลที่เทรนบน validation ตามทศนิยมของโจทย์ คำนวณจาก val_predictions.jsonl · กราฟ loss และ metric · Overfitting อ้างค่า ≥ 2 epoch จากล็อก · ช่องรายการชุดลับที่ตอบผิด (3-10 id) ให้คนตรวจด้วยตาเติมผ่านไฟล์ JSON แยก ห้ามเดา
- hw/results/serving/SERVING.md: ความจุ 3 แบบ · อัตราส่วน c2÷c1 c3÷c2 · p95 · throughput · error · TTFT · ค่าที่ตั้งจริง · Failover 3 ช่วง · คอขวดอ้างตัวเลข ≥ 2 ค่า
- hw/DELIVERY.md: หน้าเดียวที่ผู้บริหารอ่านจบใน 1 นาทีด้านบน (ข้อสรุปส่งมอบได้/ไม่ได้ · การ์ดตัวเลขหลักเป็นตาราง · ภาพสรุป 1 ภาพ) แล้วตามด้วยตาราง User Story → Requirement → Test Case → ผล ครบทุก Must · ผล Serving · สิ่งที่ยังไม่ผ่านตามจริง · ต้นทุน · ลิงก์หลักฐาน · เทียบ Exit Criteria จาก TEST-PLAN กับ TEST-REPORT และ summary.json
กราฟ: ชุดสีเดียวทั้งหมด แยกได้สำหรับคนตาบอดสี · มีชื่อแกน หน่วย และตัวเลขกำกับ · ไม่ใช้แกน y คู่ · ฟอนต์ไทยแสดงถูก · พื้นหลังทึบอ่านได้ทั้งสองโหมด · กราฟที่อ่านไฟล์ผลเขียนที่ hw/evidence/charts/ ห้ามแก้ไฟล์ใดที่เครื่องเช่าสร้างใน hw/results
ทดสอบด้วยข้อมูลสังเคราะห์ใน /tmp เท่านั้น เปิดดูภาพทุกภาพด้วยตาแล้วแก้จนอ่านง่าย · ห้ามทิ้งเอกสารหรือภาพที่มาจากข้อมูลสังเคราะห์ไว้ใน repo · เก็บภาพตัวอย่างไว้ที่ /workspace/plans/cwn6b/report-preview/ ให้หัวหน้าตรวจ
```

</details>

### แก้ TC-R4-5 ให้ครบ (run `cwn6b-fix3`)

<details><summary>FIX3 · sonnet · ผล: ok</summary>

```text
โปรเจกต์ SupportTriage (hw-6b-lraogo) · repo clone ที่ /workspace/plans/cwn6b/repo · โจทย์ /workspace/plans/cwn6b/spec/PROBLEM.md · สเปก /workspace/plans/cwn6b/spec/DESIGN.md
งาน: TC-R4-5 ยังไม่ผ่านครบ (ดู hw/test/TEST-REPORT.md) เว็บตัดสินสถานะถูกแล้ว แต่ยังเก็บและแสดง category เป็นค่าดิบตัวพิมพ์เล็ก PROBLEM หัวข้อ 4 กำหนดช่อง category = ค่าที่โมเดลตอบ ตัวพิมพ์ใหญ่ ตัดช่องว่างหัวท้าย และค่าที่ไม่อยู่ใน 11 หมวดให้เก็บตามจริงหลังแปลงแล้ว
1) แก้ที่ต้นทางใน hw/app/web (จุดที่แปลงคำตอบของ AI ก่อนบันทึก) ให้ค่าที่เก็บ แสดง และส่งออกเป็นค่าที่แปลงแล้วตรงกันทุกที่ · เพิ่ม unit test · ห้ามอ่าน hw/docs/BUGS-SECRET.md และส่วน BUG_MODE ห้ามเปลี่ยนกติกาอื่น
2) เปิดเว็บใหม่ cd /workspace/plans/cwn6b/repo/hw/app && COMPOSE_PROJECT_NAME=cwn6b-qa WEB_PORT=3472 BUG_MODE=0 docker compose up -d --build web แล้วรันชุด hw/test/e2e ทั้งชุด 1 รอบ ทำ GIF ใหม่เฉพาะข้อที่ผลเปลี่ยน
3) อัปเดต hw/test/TEST-REPORT.md และ hw/app/TEST.md ตามผลจริง รันสคริปต์ตรวจนับ TC = GIF = รายงาน · เปิดเว็บทิ้งไว้
ห้าม git commit/push ห้ามแตะ container อื่น ห้ามแก้ไฟล์ใน hw/app/ai/run (งานอื่นกำลังแก้) คำตอบสุดท้ายต้องเป็นผลที่จบแล้ว
```

</details>

### ซ้อม GPU รอบ 2 ด้วย recorder.py ตัวจริง (run `cwn6b-reh2`)

<details><summary>REH2 · opus · ผล: ok</summary>

```text
โปรเจกต์ repo clone ที่ /workspace/plans/cwn6b/repo · โจทย์กลาง /workspace/plans/cwn6b/spec/README_hw.md · recorder ตัวจริงของผู้สอนอยู่ที่ /workspace/plans/cwn6b/spec/recorder.py (sha256 954d3c36…4f3a · ห้ามแก้ ห้าม commit สำเนา)
งานซ้อมรอบ 2: การซ้อมรอบแรก (hw/app/ai/run/REHEARSAL.md) ใช้ mock_recorder.py จึงยังไม่ยืนยันรูปแบบ heartbeat จริง
1) ซ้อม session.sh ทุกขั้นอีกครั้งด้วย FAKE_MODEL=1 แต่ใช้ recorder.py ตัวจริง (คัดลอกเข้า HOME จำลอง ตรวจ sha256 ก่อนใช้) push ไป bare repo ในเครื่องแทน GitHub · ใช้ stub nvidia-smi เดิมที่ /usr/bin/nvidia-smi
2) ปรับ check_evidence.py และ session.sh (การรอ heartbeat · การตรวจ push · pack) ให้ตรงรูปแบบจริงของ recorder.py จนตรวจ K2 K4 K5 K7 K8 K9 K10 K11 K15 ผ่านจากผลซ้อมนี้ · ปิด recorder ด้วย kill (SIGTERM) แล้วต้องเห็น final_push=ok
3) รัน hw/tools/report/make_report.py กับผลซ้อมใน HOME จำลอง (ส่ง path ผ่านตัวเลือก ไม่เขียนลง repo) ตรวจว่าตัวเลขในเอกสารและกราฟตรงกับ summary.json และ loadgen_raw.jsonl รวมจำนวน error ของ Failover ทั้งในการ์ดและเส้นเวลา · ถ้าไม่ตรงให้แก้ make_report.py
4) อัปเดต REHEARSAL.md ตามผลจริง (รอบ 2) · ลบของชั่วคราว · ห้ามทิ้งผลซ้อมใน hw/results
ห้าม git commit/push · ห้ามเช่าเครื่องหรือเรียกบริการที่เสียเงิน · ห้ามแตะ container ของงานอื่น · RAM จำกัด อย่ารันงานหนักพร้อมกัน · คำตอบสุดท้ายต้องเป็นผลที่จบแล้ว
```

</details>

