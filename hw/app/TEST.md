# TEST.md · SupportTriage · hw-6b-lraogo (B12 รวมระบบและ smoke test)

วันที่ทดสอบ: 2026-12-21 · Node v22.23.5 · Docker Compose v5.8.0 · project `cwn6b-b12` (ไม่เปิดพอร์ตบน host · ทดสอบผ่าน IP ของ container ใน docker network · `down -v` แล้ว)

## สิ่งที่ B12 แก้เพื่อให้แต่ละบล็อกต่อกันได้
- เพิ่ม `web/instrumentation.ts`: เรียก `ensureMigrated()` แล้วตามด้วย `startDispatcher()` (เฉพาะ runtime nodejs ถ้าล้มจะลองใหม่ทุก 2 วินาที) ถ้าไม่มีไฟล์นี้ทุกรายการจะค้างที่ QUEUED
- `web/Dockerfile` stage run: เพิ่ม `COPY public` (ให้ `/logo.svg` ใช้ได้) และ `COPY db` (migrate.ts อ่าน `schema.sql` ตอนรัน)
- ลบ `web/src/` ของ B01 เพราะไม่ถูกใช้แล้ว (Next.js ใช้ `web/app/` แทน)
- `web/package.json`: เพิ่มสคริปต์ `npm test` (`node --test lib/rules.test.ts`)
- `web/public/logo.svg` คัดลอกจาก B02 · `web/dispatcher/expected.json` คัดลอกจาก B13 (5 กรณี G4/G5/G6)
- ไฟล์สำหรับทดสอบ: `test/smoke.mjs`, `test/compose.sh` (compose ของ project `cwn6b-b12` ใช้ `.env.example`), `test/compose.smoke.yml` (`ports: !reset []` และ mount `.git` จำลองจาก `test/fixtures/git`)

## ผลที่รันจริง
| ขั้น | คำสั่ง | ผล |
|---|---|---|
| ติดตั้ง | `cd web && npm ci` | ผ่าน |
| build | `cd web && npm run build` | ผ่าน (25 เส้นทาง) |
| unit test | `cd web && npm test` | ผ่าน **88/88** (13 suite, fail 0) |
| เปิดระบบ | `test/compose.sh up -d --build` | ผ่าน ทั้ง 5 service healthy และ `/api/health` ตอบ `{"status":"ok"}` |
| smoke | `node test/smoke.mjs --base http://<ip web>:3430 --compose test/compose.sh` | **PASS 17 · FAIL 0 · SKIP 0** |

### smoke V1–V17 (ผลจริง)
| รหัส | ผล | รายละเอียด |
|---|---|---|
| V1 | PASS | 5 service healthy · 4 บัญชีล็อกอินได้และไปหน้าที่ถูกต้อง · รหัสผิดได้ 401 และหน้าแสดง `login-error` · `build-stamp` มี STUDENT_TAG |
| V2 | PASS | R1: TC-R1-1…5 ได้สถานะตรงทุกข้อ |
| V3 | PASS | R2: TC-R2-1…3 |
| V4 | PASS | R3: TC-R3-1…3 |
| V5 | PASS | R4: TC-R4-1…4 |
| V6 | PASS | G7: TC-PRI-1 ได้ ALERT · TC-PRI-2 ได้ INVALID |
| V7 | PASS | G1/G2: 12 กรณี (1/29/30/31 บรรทัด, textarea ว่าง, 499/500/501 ตัว, มีบรรทัดว่าง, `a`, ส่วนนำ+500, `ก`×500) และชุดที่ถูกปฏิเสธไม่บันทึกแถวใดเลย |
| V8 | PASS | G3: ด่วน 4 และ 5 รับ · 6 ได้ 422 และไม่บันทึก |
| V9 | PASS | G4: ลำดับ `UUUUNUUUUNUUNNNNNNNN` ตรงกับ expected.json ของ B13 · seq 1..20 |
| V10 | PASS | G5: fail2 ได้ OK ใน 3 ครั้ง · poison ได้ ERROR ใน 3 ครั้ง · ปกติได้ OK ใน 1 ครั้ง · ปุ่มส่งใหม่สร้างรายการใหม่และเก็บรายการเดิมไว้ |
| V11 | PASS | G6: 199 รับ · ถึง 200 รับ · 201 ได้ 429 (`Retry-After` 60) · ด่วนรับ · P=200 ส่งเพิ่ม 8 ได้ 60 และ 9 ได้ 120 · telemetry pending=200 |
| V12 | PASS | G8: เหตุผล 9 ตัวได้ 422 · 10 และ 11 ตัวรับ · staff/admin ได้ 403 · ไม่ล็อกอินได้ 401 · `original_status` คงเป็น WARN |
| V13 | PASS | G9–G11: U1 OK 3 จาก 5 ได้ `60.0` ไม่แดง · U2 มีแต่ INVALID ได้ `NA`/none · `/api/report`, CSV และหน้า `/report` ตรงกัน (59.9/60.1 ตรวจใน unit test) |
| V14 | PASS | G12: staff เห็นเฉพาะหน่วยงานตัวเอง · staff2 เปิด detail/stream/resubmit ของ U1 ได้ 403 ทั้งหมด · ไม่ล็อกอินได้ 401 |
| V15 | PASS | 30 รายการเสร็จใน 2.8 วินาที · 2 upstream ได้ 15 และ 15 รายการ · nginx_access.log มี request_id ครบ 30/30 · SSE ได้ draft 12 ครั้ง ttft 204 ms |
| V16 | PASS | config มี `proxy_next_upstream error timeout non_idempotent` และ `proxy_connect_timeout 2s` · `kill mock-ai-0` แล้วส่ง 20 รายการ ได้ OK ครบ 20 · X-Upstream มีหลายค่า 9 รายการ · telemetry แสดง down 1 ตัว |
| V17 | PASS | สร้าง web ใหม่ด้วย BUG_MODE=1: `[[REFUND:75…]]` ได้ WARN · `help` ได้ OK · P+n=200 ได้ 429 · ค่าที่ไม่ใช่ขอบยังได้ผลถูก แล้วสร้างกลับเป็น BUG_MODE=0 |

หมายเหตุ: รอบเต็มรอบแรกผ่าน 17/17 แต่ใน V16 รอบนั้นสั่ง `stop` ช้ากว่าที่รายการส่งเสร็จ จึงยังไม่ได้ทดสอบ failover จริง ผมเลยแก้ V16 ให้ `kill` ก่อนส่ง และตรวจว่ามี X-Upstream หลายค่าและมีตัวที่ down แล้วรันเฉพาะ V16 ใหม่ ผลผ่าน (ตามตาราง) แต่หลังแก้ V16 ยังไม่ได้รันครบทั้ง 17 ข้ออีกรอบ (รันครบแล้วในหัวข้อ [แก้ไขหลังรวมระบบ](#แก้ไขหลังรวมระบบ): 17/17)

## สิ่งที่ยังไม่ได้รัน
- ~~`npx tsx dispatcher/dispatcher.test.ts` (B06): B12 ไม่ได้รัน~~ → รันแล้วผ่าน 11/11 ดู [แก้ไขหลังรวมระบบ](#แก้ไขหลังรวมระบบ)
- ฝั่ง AI ทั้งหมด (QLoRA train, vLLM บน 2 GPU, eval_hidden, loadgen, failover.py, dashboard) ยังไม่ได้รัน เพราะไม่มี GPU และห้ามเช่าเครื่อง (`train.py --smoke` และ fake_vllm ทดสอบไว้ในบล็อก B09/B10)
- โหมด GPU ของเว็บ (`AI_MODE` ที่ไม่ใช่ mock) และการทดสอบผ่านเบราว์เซอร์จริง (Playwright) ยังไม่ได้รัน smoke ตรวจผ่าน API และ HTML ที่ render ฝั่ง server เท่านั้น
- ~~การ build ใน container ยังได้คำเตือนว่า `next@15.1.6` มีช่องโหว่ (CVE-2025-66478)~~ → อัปเกรดเป็น `next@15.5.31` แล้ว ดู [แก้ไขหลังรวมระบบ](#แก้ไขหลังรวมระบบ)

## แก้ไขหลังรวมระบบ

วันที่ 2026-12-21 · project `cwn6b-fix` · ทดสอบในโครงจริงของ repository (`<repo>/hw/app`) ทุกผลด้านล่างรันจริง แล้ว `docker compose -p cwn6b-fix down -v` เรียบร้อย

### สิ่งที่แก้
| เรื่อง | แก้อะไร |
|---|---|
| ที่อยู่ `.git` | ตอนส่งงาน แอปอยู่ที่ `<repo>/hw/app` โฟลเดอร์ `.git` จึงอยู่ที่ **`../../.git`** ไม่ใช่ `../.git` แก้ค่าเริ่มต้นของ `GIT_DIR_HOST` ใน `docker-compose.yml` (`${GIT_DIR_HOST:-../../.git}`) และใน `.env.example` (`GIT_DIR_HOST=../../.git`) · ถ้าใช้ `../.git` ตามเดิม Docker จะสร้างโฟลเดอร์ว่าง `hw/.git` ขึ้นมาเอง ทำให้ `build-stamp` แสดง `unknown` · (TEST.md ฉบับ B12 ไม่ได้ระบุ `../.git` ไว้ตรง ๆ แต่ทดสอบด้วย `.git` จำลองจาก `test/fixtures/git` เท่านั้น จึงไม่เคยตรวจที่อยู่จริง) |
| npm audit | `next` 15.1.6 → **15.5.31** (major 15 เดิม ไม่ใช้ `--force`) · `next@15.5.31` ยังล็อก `postcss@8.4.31` ที่มีช่องโหว่ระดับ high ไว้ จึงเพิ่ม `"overrides": {"postcss": "8.5.35"}` ใน `web/package.json` · ผล `npm audit` = **found 0 vulnerabilities** (ก่อนแก้: 1 critical + 2 high จาก next · postcss · sharp) |
| ไฟล์ที่ไม่ต้อง commit | เพิ่ม `.gitignore` (`.env` · `logs/*.log` · `web/node_modules/` · `web/.next/` · `__pycache__/`) และ `logs/.gitkeep` เพื่อให้ clone มีโฟลเดอร์ `logs/` อยู่แล้ว |

ไม่ได้แก้โค้ดของแอป เพราะทุกข้อด้านล่างผ่านโดยไม่พบบั๊ก และไม่ได้เปลี่ยนกติกาธุรกิจหรือชุดทดสอบ

### ผลที่รันจริง
| ขั้น | คำสั่ง | ผล |
|---|---|---|
| build | `cd web && npm run build` (next 15.5.31) | ผ่าน |
| unit test | `cd web && npm test` | ผ่าน **88/88** |
| npm audit | `cd web && npm audit` | **0 vulnerabilities** |
| โครง repository จริง | `git init` ที่ `_tmp_b/src` · คัดลอกแอปไป `hw/app` (ไม่เอา `node_modules` `.next` `logs/*.log`) · commit · `git clone` ไป `_tmp_b/clone` | commit ของ clone `525cca1` |
| เปิดระบบ | ใน `clone/hw/app`: `cp .env.example .env` · `COMPOSE_PROJECT_NAME=cwn6b-fix WEB_PORT=3479 docker compose up -d --build` (ไม่แก้ไฟล์ใด) | 5 service healthy ใน 81 วินาที · `GET /api/health` → **200** `{"status":"ok"}` |
| build-stamp | `curl /login` | `data-student-tag="hw-6b-lraogo"` · `data-ai-mode="mock"` · `data-commit="525cca1"` = `git rev-parse --short HEAD` ของ clone ✔ |
| git status ของ clone | `git status --short --ignored` · `find . -name .git` | ไม่มีไฟล์ที่ไม่ได้ track · มีเฉพาะ `.env` และ `logs/*.log` ที่ถูก ignore · ไม่มีโฟลเดอร์ `.git` แปลกปลอม (มีเฉพาะ `.git` ของ clone) |
| next ใน image | `docker exec cwn6b-fix-web-1 …next/package.json` | 15.5.31 |
| dispatcher test (B06) | หยุด `web` ชั่วคราว (ไม่ให้มี Dispatcher 2 ตัวแย่งงานกัน) แล้วรัน `npx tsx dispatcher/dispatcher.test.ts` ใน `node:22-alpine` บน network `cwn6b-fix_default` (`DATABASE_URL=…@db:5432/triage` · `AI_BASE_URL=http://nginx:8080` · `NGINX_LOG` = `logs` ของ clone) แล้วเปิด `web` คืน | **11/11 passed** (B13-1 G4 `UUUUNUUUUNUUNNNNNNNN` · B13-4 G5 · G6 P ≤ 200 · ชุด 30 รายการ 1.1 วินาที · pause · กู้ PROCESSING) |
| smoke ครบชุด (หลังแก้ V16 ของ B12) | `node test/smoke.mjs --base http://127.0.0.1:3479 --compose <docker compose -p cwn6b-fix ใน clone>` | **PASS 17 · FAIL 0 · SKIP 0** (41 วินาที) |
| V16 ตามสเปกตรง ๆ | `docker compose stop mock-ai-1` → รอ 10 วินาที → reset → staff1 ส่ง 20 รายการ | **OK 20/20 ไม่มี ERROR** ภายใน 3.8 วินาที · attempts = 1 ทุกรายการ · X-Upstream: 12 รายการตรงไป mock-ai-0 · 8 รายการ `172.19.0.3:8000, 172.19.0.4:8000` (nginx ย้ายไป upstream ที่ยังอยู่) · telemetry: mock-ai-1 `down` count 0 · mock-ai-0 `up` count 20 |

smoke รอบนี้: V1 5 service healthy + 4 บัญชี · V2–V6 ตรงตาม TEST-DATA · V7 12 กรณี · V8 · V9 `UUUUNUUUUNUUNNNNNNNN` · V10 fail2 OK/3 poison ERROR/3 · V11 201 → 429 (60) · V12 · V13 · V14 · V15 30 รายการ 2.8 วินาที upstream 14/16 nginx log 30/30 · V16 (`kill mock-ai-0`) 20/20 OK · V17 BUG_MODE=1 จับได้ 3 ข้อแล้วสร้างกลับเป็น 0

### เก็บกวาด
`docker compose -p cwn6b-fix down -v` (ลบ container · volume · network และ image `cwn6b-fix-*`) · ลบ `/workspace/plans/_tmp_b` · ลบ `web/node_modules` · `web/.next` · `__pycache__` ในโฟลเดอร์แอป

## แก้ไขรอบ FIX2

วันที่ 2026-12-21 · project `cwn6b-fix2` · WEB_PORT 3482 · ผลทุกข้อด้านล่างรันจริง แล้ว `docker compose -p cwn6b-fix2 down -v --rmi local` และลบของชั่วคราวทั้งหมด

### สิ่งที่แก้
| เรื่อง | ไฟล์ | แก้อะไร |
|---|---|---|
| 1 · NGINX ตรวจ key จาก `AI_API_KEY` | `nginx/nginx.conf` · `nginx/templates/api_key.conf.template` (ใหม่) · `docker-compose.yml` | เดิม key `mock-ai-key` เขียนตายตัวใน `map` ของ `nginx.conf` ถ้าเปลี่ยน `AI_API_KEY` ใน `.env` แล้ว NGINX จะไม่รู้ ตอนนี้ `nginx.conf` ทำแบบเดียวกับเครื่องที่เช่า (DESIGN 5.3 · `ai/serve/api_key.conf.example`) คือ `include /etc/nginx/api_key.conf` ในบล็อก server แล้ว `if ($key_ok = 0) { return 401; }` · ไฟล์ `api_key.conf` สร้างตอนเริ่ม container โดย `20-envsubst-on-templates.sh` ของ image nginx จากแม่แบบ (`NGINX_ENVSUBST_OUTPUT_DIR=/etc/nginx` · `NGINX_ENVSUBST_FILTER=^AI_API_KEY$` ให้แทนเฉพาะตัวแปรนี้) · ค่าเริ่มต้นโหมดจำลอง `${AI_API_KEY:-mock-ai-key}` ทั้ง nginx และ web (เดิม web เป็น `${AI_API_KEY:-}`) · ไม่มี key จริงในไฟล์ที่ commit |
| 2.1 · TC-R4-5 | `web/lib/rules.ts` · `web/lib/rules.test.ts` | เพิ่ม `normalizeCategory()` (ตัดช่องว่างหัวท้าย + ตัวพิมพ์ใหญ่ · ไม่ใช่ string → `null`) และให้ `evaluateRules`/`computeStatus` แปลงก่อนตัดสิน R1–R4 ตาม PROBLEM หัวข้อ 4 (`category` = "ค่าที่โมเดลตอบ (ตัวพิมพ์ใหญ่ ตัดช่องว่างหัวท้าย)") · ค่านอก 11 หมวดยังเป็น `INVALID` (R4) · ไม่แตะค่าคงที่ของ BUG_MODE |
| 2.1 · unit test ที่ขัดกับโจทย์ | `web/lib/rules.test.ts` (เดิมบรรทัด 136) | test เดิม `R4: หมวดว่าง/null/ตัวพิมพ์เล็ก → INVALID` คาดว่า `'order'` → `INVALID` ซึ่งขัดกับ PROBLEM หัวข้อ 4 (ต้องแปลงเป็น `ORDER` ก่อน จึงได้ `OK`) จึงเอา `'order'` ออก แล้วเพิ่ม `'   '` และ `' billing '` (ยัง `INVALID`) · เพิ่ม test `TC-R4-5` (`' refund '` 75 → ALERT · `'order'` → OK · `' Order '` 59 → WARN · `'payment\t'` 74 → WARN · `'\tcancel'` + reply 10 → ALERT · `' refund '` แต่ L 2 → INVALID) |
| 2 · แยก venv ของ vLLM | `ai/train/README.md` · `ai/train/requirements.txt` · `ai/serve/requirements-vllm.txt` (ใหม่) · `ai/serve/cluster.sh` (ข้อความแจ้งเมื่อไม่พบ vllm) | metadata ของ vllm 0.35.0 บน PyPI (ตรวจ 2026-12-21) ล็อก `torch==2.14.0` และ `transformers>=5.16.1,<5.26.0` ถ้าติดตั้งรวมกับ venv ของการเทรน torch CUDA ของ image จะถูกแทนที่ จึงเขียนวิธีแยก `~/venv-train` (`--system-site-packages`) กับ `~/venv-vllm` แล้วเรียกผ่าน `VLLM_BIN=~/venv-vllm/bin/vllm` (ทั้ง `cluster.sh` และ `vllm_replica.sh` รองรับ `VLLM_BIN` อยู่แล้ว) · ไม่ได้แก้โค้ดเทรน |

### ผลที่รันจริง
| ขั้น | คำสั่ง | ผล |
|---|---|---|
| unit test | `cd web && npm test` | ผ่าน **89/89** (เดิม 88 + TC-R4-5) · test ใหม่รันกับ `rules.ts` ของ HEAD เดิม **ไม่ผ่าน** (pass 88 · fail 1) จึงยืนยันว่าจับบั๊กได้ |
| train smoke (transformers 5) | `rm -rf ai/train/.smoke && HF_HOME=/tmp/b09hf python train.py --smoke` (venv: torch 2.16.0+cpu · transformers **5.27.1** · peft 0.22.0 · ไม่ตั้ง `HF_HUB_OFFLINE`) | เสร็จใน 48 วินาที · เลือก `epoch-2` · มีแค่ FutureWarning ว่า `gradient_checkpointing_enable` จะถูกเอาออกใน transformers 6 |
| check_outputs | `python check_outputs.py --smoke` | **PASS 68 · FAIL 0** |
| M3 + check ครบ | `fake_vllm.py --port 18731` แล้ว `eval_val.py --smoke --base-url http://127.0.0.1:18731` แล้ว `check_outputs.py --smoke --require-val-predictions` | **PASS 81 · FAIL 0** |
| asset ของ Release | ตรวจ `.smoke/results/train/` (ชุดจริงคือ `<hw>/results/train/` = `C.default_out_dir(False)` · บนเครื่องเช่าตั้ง `HW_ROOT=~/hw` ได้) | `weights/adapter.tar.gz` (ภายในเป็น `adapter/` · `adapter_config.json` · `adapter_model.safetensors`) · sha256 `ed96a5fc…f87` และ bytes 44654 ใน `model-card.json` ตรงกับ `sha256sum` ของไฟล์จริง · `weights/` ถูก ignore ใน `.gitignore` ของ repository |
| transformers ในช่วงของ vllm | venv ซ้อนที่ใช้ torch/peft ชุดเดิม + `transformers 5.25.1` (รุ่นสูงสุดที่ vllm 0.35.0 ยอมรับ) · `train.py --smoke` + `check_outputs.py --smoke` | ผ่าน **68/0** (29 วินาที) |
| clone ชั่วคราว | `git clone` repository นี้ → คัดลอก `hw/app` ของ working tree (ไม่เอา `node_modules` `.next` `.smoke` `.env` `logs/*.log`) → commit ใน clone ชั่วคราวเท่านั้น → `git clone` อีกชั้น | commit ของ clone `53f9abd` · `git status --short --ignored` ว่าง |
| เปิดระบบ | ใน `clone/hw/app`: `cp .env.example .env` · `COMPOSE_PROJECT_NAME=cwn6b-fix2 WEB_PORT=3482 docker compose up -d --build` (ไม่แก้ไฟล์ใด) | 5 service healthy · log ของ nginx: `Running envsubst on /etc/nginx/templates/api_key.conf.template to /etc/nginx/api_key.conf` · `nginx -t` ผ่าน |
| NGINX 3 กรณี | `wget` ใน container nginx → `POST :8080/v1/chat/completions` | ไม่มี `Authorization` → **401** · `Bearer wrong-key` → **401** · `Bearer mock-ai-key` → **200** · เพิ่มเติม: `mock-ai-key` (ไม่มี Bearer) → 401 · `Bearer mock-ai-key-extra` → 401 · `bearer mock-ai-key` (ตัวเล็ก) → 401 · `/healthz` ไม่ใช้ key → 200 |
| เปลี่ยน key ผ่าน env | `AI_API_KEY=fix2-custom-key docker compose up -d nginx web` | `api_key.conf` เปลี่ยนเป็น key ใหม่เอง · `Bearer mock-ai-key` → 401 · `Bearer fix2-custom-key` → 200 · web ได้ key เดียวกัน · แล้วสร้างกลับเป็นค่าเริ่มต้น |
| smoke ครบชุด | `node test/smoke.mjs --base http://127.0.0.1:3482 --compose "docker compose -p cwn6b-fix2"` (export `COMPOSE_PROJECT_NAME` และ `WEB_PORT`) | **PASS 17 · FAIL 0 · SKIP 0** (38 วินาที) · V15 30 รายการ 2.8 วินาที upstream 14/16 nginx log 30/30 · V16 20/20 OK หลัง kill mock-ai-0 · V17 BUG_MODE=1 จับได้ 3 ข้อ |
| nginx_access.log ของ clone | นับ status ของ `/v1/` | 200 ×105 · 401 ×6 (ตรงกับที่ยิงเองด้วย key ผิดพอดี เว็บไม่เคยได้ 401) · 500 ×6 (V10 fail2/poison) · 499 ×16 (V16 kill) |
| TC-R4-5 end-to-end | สคริปต์ชั่วคราว: staff1 ส่ง 6 บรรทัดผ่าน `/api/submit` (mock-ai ส่ง category ตามส่วนนำตรง ๆ) | **6/6** `[[ refund :90:120]]` → ALERT · `[[order:90:120]]` → OK · `[[Payment:74:120]]` → WARN · `[[ order :59:120]]` → WARN · `[[ billing :90:120]]` → INVALID · `[[REFUND:90:120]]` → ALERT |

หมายเหตุ: smoke รอบแรกได้ FAIL 17 เพราะผมสั่ง `docker compose up -d nginx web` (ตอนคืนค่า key) โดยไม่ได้ export `WEB_PORT` เว็บจึงไปเปิดที่ 3430 ตาม `.env` แทน 3482 ทุกข้อจึงต่อไม่ได้ (`fetch failed`) ไม่ใช่บั๊กของแอป · สร้าง web ใหม่ที่ 3482 แล้วรันใหม่ทั้งชุด ได้ 17/17 ตามตาราง

### สิ่งที่ยังไม่ได้แก้หรือยังไม่ได้รัน
- `Authorization` ต้องเป็น `Bearer` ตัว B ใหญ่ตรงตัว (`bearer …` ได้ 401) ตรงกับ DESIGN 5.1 และ Dispatcher ส่ง `Bearer` อยู่แล้ว · key ที่มี `"` หรือ `$` จะทำให้ config เสีย (key ที่ `cluster.sh` สร้างเป็นเลขฐาน 16 จึงไม่มีปัญหา)
- vLLM จริงบน GPU ยังไม่ได้ติดตั้งหรือรัน (ไม่มี GPU และห้ามเช่าเครื่อง) · ข้อมูลรุ่นที่ vllm ล็อกได้จาก metadata บน PyPI เท่านั้น · ยังไม่ได้ทดสอบเทรนกับ torch 2.14.0 (ถ้าแยก venv ตามที่เขียนไว้จะไม่ต้องใช้)
- QLoRA บน GPU จริงยังไม่ได้รัน (smoke บน CPU ใช้ LoRA กับโมเดลจิ๋ว)

## แก้ไขรอบ FIX3 · TC-R4-5 ส่วนค่าที่เก็บและแสดง

วันที่ 2026-12-21 · เว็บ project `cwn6b-qa` ที่ `http://127.0.0.1:3472` (`BUG_MODE=0`) · เปิดทิ้งไว้ · ยังไม่ commit

### สิ่งที่แก้
| เรื่อง | ไฟล์ | แก้อะไร |
|---|---|---|
| ต้นทางของค่าที่เก็บ | `web/dispatcher/index.ts` (`parseAnswer`) | เปลี่ยน `category = j.category` เป็น `normalizeCategory(j.category)` (ตัดช่องว่างหัวท้าย + ตัวพิมพ์ใหญ่ · ไม่ใช่ string → `null` · ค่านอก 11 หมวดเก็บตามจริงหลังแปลง) · ค่านี้ถูกใช้ทั้งตอนตัดสินสถานะ และบันทึกลง `answer`/`raw` จึงตรงกันทุกที่ |
| ตอนอ่านกลับ | `web/lib/api/items.ts` (`mapItem`) | แปลงด้วยฟังก์ชันเดียวกัน ครอบคลุมแถวเก่าที่เคยเก็บตัวพิมพ์เล็ก · `/results` `/results/[id]` `/api/items` เห็นค่าเดียวกัน |
| unit test | `web/dispatcher/dispatcher.test.ts` | เพิ่ม `TC-R4-5 parseAnswer เก็บ category ที่แปลงแล้ว` (`refund`→`REFUND` · `  Order \n`→`ORDER` · `REFUND` คงเดิม · ` billing `→`BILLING` · `   `→`''` · ไม่ใช่ string/ไม่มีช่อง→`null` · JSON เสีย→`null`) |

### ผลที่รันจริง
| ขั้น | ผล |
|---|---|
| `node --test lib/rules.test.ts` | ผ่าน 89/89 |
| `docker compose up -d --build web` (รวม `next build` + type check) | build ผ่าน · เว็บ healthy |
| Playwright ทั้งชุด 59 ข้อ 1 รอบ (7.6 นาที) | **ผ่าน 58 · ไม่ผ่าน 1** · TC-R4-5 เปลี่ยนจากไม่ผ่านเป็นผ่าน (`row-category` = `REFUND`) · TC-TRN-1 ไม่ผ่านเหมือนเดิม (แผนผิด · รอผลระยะ M/C) · อีก 57 ข้อเหมือนรอบ D |
| `check_counts.py` | ตรงกันครบ 59 = 59 = 59 = 59 · GIF รวม 35.0 MB |

### ที่ยังไม่ได้รัน
- test ใหม่ใน `dispatcher/dispatcher.test.ts` ยังไม่ได้รันแยก (ต้องใช้ `tsx` + stack ครบ ซึ่งเครื่องนี้ไม่มี `node_modules` ในโฟลเดอร์ `web`) · พฤติกรรมเดียวกันยืนยันแล้วผ่าน TC-R4-5 บนเว็บจริง
- `intent` ที่ PROBLEM หัวข้อ 4 ให้เป็นตัวพิมพ์เล็ก ยังไม่ได้แปลงตอนเก็บ (นอกขอบเขตงาน FIX3 ซึ่งแก้เฉพาะ `category` · ไม่มีกติกา R1–R4 ใช้ `intent`)
