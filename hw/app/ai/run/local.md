# local.md · ลำดับคำสั่งฝั่งเครื่องเรา (Windows 11 + Git Bash) · SupportTriage แทร็ก B

คัดลอกวางทีละบล็อกใน **Git Bash** ที่ root ของ repository (`cwn-id6-track-b`) · ทุกค่าในวงเล็บมุม `<…>` ต้องแทนเอง
**ห้ามใส่ key จริงลงไฟล์ใน repository** · ค่าลับอยู่ในตัวแปรของ shell หรือใน `$HOME/hw-local/` (นอก repository) เท่านั้น

บนเครื่องที่เช่า งานทั้งหมดอยู่ใน `bash ~/hw/app/ai/run/session.sh <ขั้น>` (อ่านหัวไฟล์ `session.sh`) · ล็อกอยู่ที่ `~/hw-run/logs/`
(นอก `~/hw/results`) · ขั้นที่ครบแล้วจะข้าม จึงสั่งซ้ำหลัง SSH หลุดได้ · exit code `75` = มีขั้นอื่นรันอยู่

| ลำดับ | ทำอะไร | ช่วง (`PHASE`) |
|---|---|---|
| 0 | ตัวแปร · โฟลเดอร์นอก repository | — |
| 1 | เช่าเครื่อง → `vast_instance_start.json` | — |
| 2 | เปิด recorder (งานแรกบนเครื่อง) | `setup` |
| 3 | ส่งไฟล์ · `session.env` · hidden_eval | `setup` |
| 4 | `session.sh install` + `preflight` | `setup` |
| 5 | tunnel · dashboard · capture | — |
| 6 | `session.sh all-until-serve` (data → train → eval → serve) | `setup` → `train` → `eval` → `serve` |
| 7 | เว็บโหมด GPU · ขั้น C1 | `serve` |
| 8 | `session.sh load` · `session.sh failover` + GIF หน้า `/telemetry` | `load` · `failover` |
| 9 | `session.sh pack` | → `teardown` |
| 10 | `vast_instance_end.json` · ดึงผลกลับ · ปิด recorder · ตรวจหลักฐาน | `teardown` |
| 11 | ลบเครื่อง · `instances_empty.txt` · backcheck · บิล · push ปิดงาน | — |

---

## 0 · ตัวแปร

```bash
export NONCE='<nonce 12 ตัวของข้อแทร็ก B>'
export TAG="hw-6b-${NONCE:0:6}"                 # ต้องเป็น hw-6b-lraogo ให้ตรงกับ nginx*.conf และ .env.example
export GH_REPO='<owner>/cwn-id6-track-b'
export LOCAL="$HOME/hw-local"                    # นอก repository: ไฟล์ลับ · ภาพ · ผลที่ดึงกลับ
mkdir -p "$LOCAL" "$LOCAL/frames" "$LOCAL/pull"
echo "$TAG"
```

## 1 · เช่าเครื่องและเก็บ `vast_instance_start.json`

เช่าด้วยสกิล `vastai`: image `pytorch/pytorch:<รุ่น ≥ 2.6>-cuda12.x-cudnn9-runtime` (torch < 2.6 ใช้กับรุ่นที่ pin ไม่ได้) · 2 GPU รุ่นเดียวกัน ≥ 24 GB · disk ≥ 80 GB · label = `$TAG`

```bash
export INSTANCE_ID='<instance id>'
export VAST_HOST='<ip หรือ sshN.vast.ai>' VAST_PORT='<ssh port>'
export SSH_OPTS="-p $VAST_PORT -o ServerAliveInterval=30 -o StrictHostKeyChecking=accept-new"
export SSH="ssh $SSH_OPTS -o BatchMode=yes root@$VAST_HOST"
export SCP="scp -P $VAST_PORT -o BatchMode=yes"
vastai show instance "$INSTANCE_ID" --raw | python -c "
import json, sys
d = json.load(sys.stdin)
for k in ('extra_env', 'jupyter_token', 'onstart', 'ssh_key'):
    if k in d: d[k] = None
print(json.dumps(d, indent=1))" > "$LOCAL/vast_instance_start.json"
python -c "import json; d=json.load(open('$LOCAL/vast_instance_start.json')); print(d.get('label'), d.get('num_gpus'), d.get('gpu_name'))"
$SSH 'nvidia-smi -L && python3 -c "import torch;print(torch.cuda.is_available(), torch.cuda.device_count())"'   # ต้องได้ True 2
```

## 2 · เปิด recorder เป็นงานแรก

image `pytorch/pytorch` ไม่มี git จึงติดตั้ง git อย่างเดียวก่อน แล้วเปิด recorder ทันที (ติดตั้งอย่างอื่นหลังจากนี้)

```bash
sha256sum t0_kit/recorder.py                     # ต้องเป็น 954d3c36115e00a9f0d90f5f1024283e3d6addc6126e3ac0ead50517545d4f3a
$SCP t0_kit/recorder.py root@$VAST_HOST:/root/recorder.py
$SSH 'sha256sum ~/recorder.py && (command -v git || (apt-get update -qq && apt-get install -y -qq git >/dev/null)) && git --version'
ssh $SSH_OPTS -t root@$VAST_HOST                 # เข้าแบบโต้ตอบ แล้วพิมพ์บล็อกถัดไปบนเครื่องที่เช่า
```

บนเครื่องที่เช่า (token วางผ่าน `read -s` ไม่ขึ้นจอ ไม่ลงไฟล์ history):

```bash
read -rs GH_EVIDENCE_TOKEN && export GH_EVIDENCE_TOKEN       # วาง github_pat_… แล้วกด Enter
git clone --branch evidence-live --single-branch \
  "https://x-access-token:${GH_EVIDENCE_TOKEN}@github.com/<owner>/cwn-id6-track-b.git" ~/evidence
unset GH_EVIDENCE_TOKEN
mkdir -p ~/hw/results ~/hw-run && echo setup > ~/hw/PHASE
cd ~ && nohup python3 recorder.py --nonce '<NONCE>' --examinee 6b \
  --repo ~/evidence --watch ~/hw/results --phase-file ~/hw/PHASE > ~/recorder.log 2>&1 &
sleep 5; tail -n 3 ~/recorder.log; tail -n 1 ~/evidence/evidence/live/heartbeat.jsonl | head -c 300; echo
# ต้องเห็น "recorder 1.0-rc1 tag=hw-6b-<nonce6> instance_id=<id> (env)" และ "push: ok" (push ทันทีหลังบรรทัดแรก แล้วทุก 10 นาที)
# instance_id=None → ปิด recorder (kill <pid>) แล้วเปิดใหม่โดยเพิ่ม --instance-id <id> (heartbeat ต่อโซ่เดิมเอง)
exit
```

```bash
$SCP "$LOCAL/vast_instance_start.json" root@$VAST_HOST:/root/evidence/evidence/live/vast_instance_start.json
```

## 3 · ส่งไฟล์ · `session.env` · hidden_eval

```bash
tar -czf "$LOCAL/hw-app.tgz" --exclude=node_modules --exclude=__pycache__ --exclude=.next \
  --exclude=.run --exclude=.secrets --exclude=.smoke --exclude=dashboard/frames --exclude=dashboard/static \
  -C hw app/ai app/dashboard app/.env.example
$SCP "$LOCAL/hw-app.tgz" root@$VAST_HOST:/root/hw-app.tgz
$SSH 'mkdir -p ~/hw && tar -xzf ~/hw-app.tgz -C ~/hw && rm ~/hw-app.tgz \
  && find ~/hw/app -type f \( -name "*.sh" -o -name "*.py" -o -name "*.conf" -o -name "*.txt" \) -exec sed -i "s/\r$//" {} + \
  && ls ~/hw/app/ai/run'

# ชุดวัดผลลับของข้อ 5 (zip จาก t0_kit/hidden_eval/) · แตกไว้ที่ ~/hidden_eval (นอก ~/hw/results)
$SCP '<path ของ hidden_eval zip ของข้อ 5>' root@$VAST_HOST:/root/hidden_eval.zip
$SSH 'cd ~ && python3 -m zipfile -e hidden_eval.zip ~/ && rm hidden_eval.zip && ls ~/hidden_eval | wc -l'   # 201 (200 + manifest.csv)

# API key ของ NGINX: สร้างบนเครื่องเรา เก็บใน $LOCAL (นอก repository) แล้วส่งไปที่ ~/hw-run/session.env (chmod 600)
python -c "import secrets; print(secrets.token_hex(24))" > "$LOCAL/ai_api_key"
$SSH 'mkdir -p ~/hw-run && umask 077 && cat > ~/hw-run/session.env' <<EOF
NONCE=$NONCE
STUDENT_TAG=$TAG
AI_API_KEY=$(cat "$LOCAL/ai_api_key")
INSTANCE_ID=$INSTANCE_ID
EOF
$SSH 'ls -l ~/hw-run/session.env'
```

## 4 · install + preflight (ช่วง `setup`)

`install` ติดตั้ง nginx ffmpeg tmux … · `~/venv-train` (torch ของ image + `ai/run/requirements-train.txt`) · `~/venv-vllm`
(`ai/serve/requirements-vllm.txt`) · ดาวน์โหลด `Qwen/Qwen3-4B-Instruct-2507` และ Dataset ลง HF cache ตั้งแต่ตอนนี้ (10–20 นาที)

```bash
$SSH 'nohup bash ~/hw/app/ai/run/session.sh install > ~/hw-run/nohup-install.out 2>&1 < /dev/null &'
$SSH 'tail -n 5 ~/hw-run/nohup-install.out'                   # ดูซ้ำจนขึ้น "จบ install exit 0"
$SSH 'bash ~/hw/app/ai/run/session.sh preflight'; echo "preflight exit $?"   # ต้อง 0 (FAIL = ห้ามเริ่ม train)
```

preflight ตรวจ: `torch.cuda` + 2 GPU (ทั้ง 2 venv) · `/usr/bin/nvidia-smi` · ดิสก์ · nginx ≥ 1.18 · ffmpeg libx264 · recorder ทำงาน
sha256 ตรง และ push ล่าสุดสำเร็จ · nonce/tag ตรงทุกจุด · hidden_eval ตรง `manifest.csv` ทุก sha256 · HF cache · พอร์ตว่าง

## 5 · tunnel · dashboard · capture (เปิดค้างไว้คนละหน้าต่าง Git Bash)

ใช้ key ของ ssh ที่ไม่ต้องพิมพ์รหัส (`ssh-add` แล้ว) เพราะ dashboard เรียก `ssh` ซ้ำทุกไม่กี่วินาที

```bash
# หน้าต่าง A: tunnel ให้เว็บบนเครื่องเราเรียก NGINX ของเครื่องที่เช่า (พอร์ต 8080 → 127.0.0.1:18080)
ssh $SSH_OPTS -N -L 18080:127.0.0.1:8080 root@$VAST_HOST
```

```bash
# หน้าต่าง B: Live Training Dashboard → เปิด http://127.0.0.1:8765/ ดูว่าครบ 4 ช่อง
python hw/app/dashboard/server.py --nonce "$NONCE" --tag "$TAG" --remote "$SSH"
```

```bash
# หน้าต่าง C: จับภาพทุก 20 วินาทีเฉพาะช่วง train/eval แล้ว scp ขึ้นเครื่องทันที (ภาพเก็บใน $LOCAL ไม่ใช่ใน repository)
$SSH 'mkdir -p ~/evidence/evidence/live/timelapse/frames'
python hw/app/dashboard/capture.py --storage-state "$HOME/secrets/vast_state.json" \
  --ssh "$SSH" --scp "$SCP -q" --frames "$LOCAL/frames" \
  --scp-dest "root@$VAST_HOST:/root/evidence/evidence/live/timelapse/frames/"
```

## 6 · data → train → eval → serve

```bash
$SSH 'nohup bash ~/hw/app/ai/run/session.sh all-until-serve > ~/hw-run/nohup-all.out 2>&1 < /dev/null &'
$SSH 'bash ~/hw/app/ai/run/session.sh status; tail -n 8 ~/hw-run/nohup-all.out'      # ดูซ้ำได้ตลอด
```

- ช่วง `train` ทั้งช่วงไม่เกิน 55 นาที (`TRAIN_PHASE_MAX_MIN`) · `train.py` เองหยุดที่ 38 นาที (`TRAIN_TIME_MIN` · LoRA bf16 1 epoch)
  จบแล้ว session เปลี่ยนเป็น `eval` ทันทีเพื่อปิดช่วง train (K5)
- ช่วง `eval` ไม่เกิน 58 นาที: เปิดแบบที่ 3 → ชุดลับ baseline → trained (ผ่าน NGINX :8080 · พร้อมกัน 4) → validation 2 โมเดล
- SSH หลุด: worker (train.py · eval · loadgen) ทำต่อเอง · สั่งบรรทัดแรกซ้ำได้ session จะต่อกับ worker เดิม
- ล้มกลางทาง: ดู `~/hw-run/logs/<ขั้น>-*.log` และ `~/hw-run/logs/<worker>.log` แล้วสั่งซ้ำ (ขั้นที่ครบจะข้าม)

## 7 · เว็บโหมด GPU + ขั้น C1 (ช่วง `serve`)

```bash
cd hw/app
docker compose down                               # ปิดเว็บโหมดจำลองที่ใช้พอร์ต 3430 (ถ้าเปิดอยู่)
cp .env.example .env.gpu                          # .env.* ถูก ignore · ห้าม commit
sed -i -e 's/^AI_MODE=.*/AI_MODE=gpu/' -e 's/^ENABLE_TEST_API=.*/ENABLE_TEST_API=0/' \
  -e 's|^AI_BASE_URL=.*|AI_BASE_URL=http://host.docker.internal:18080|' \
  -e "s|^AI_API_KEY=.*|AI_API_KEY=$(cat "$LOCAL/ai_api_key")|" \
  -e 's/^COMPOSE_PROJECT_NAME=.*/COMPOSE_PROJECT_NAME=supporttriage-gpu/' .env.gpu
printf 'INSTANCE_ID=%s\nSEED_PASSWORD=%s\n' "$INSTANCE_ID" '<รหัสผ่านบัญชีโหมด GPU ที่ตั้งเอง>' >> .env.gpu
docker compose --env-file .env.gpu -f docker-compose.yml -f ai/run/compose.gpu.yml up -d --build db web
curl -s http://127.0.0.1:3430/api/health; echo
cd ../..
```

- เปิด `http://127.0.0.1:3430` ตรวจ `build-stamp`: `hw-6b-…` · `AI_MODE=gpu` · commit · instance id · เวลา UTC
  (`compose.gpu.yml` ส่ง `INSTANCE_ID` ให้ web เพราะ `docker-compose.yml` หลักไม่ส่ง)
- ถ้าเว็บเรียก NGINX ไม่ได้ (`host.docker.internal` ไม่ถึง tunnel) ให้เปิด tunnel ใหม่ด้วย `-L 0.0.0.0:18080:127.0.0.1:8080`
- C1: ดึง 10 รายการแรกของ `ORDER` (ข้อมูลชุดลับ เก็บนอก repository) แล้ววางทั้ง 10 บรรทัดใน `/submit` ด้วย `staff1`
  ระหว่างอัด `evidence/gif/gpu-e2e.gif` (หน้า `/telemetry` ต้องเห็น upstream ทั้ง 2 กลุ่ม `up`) แล้วเขียน `results/deploy/E2E.md`

```bash
$SCP root@$VAST_HOST:/root/hw-run/c1_items.txt "$LOCAL/c1_items.txt"
cat "$LOCAL/c1_items.txt"
```

## 8 · load และ failover (+ GIF หน้า `/telemetry`)

```bash
$SSH 'nohup bash ~/hw/app/ai/run/session.sh load > ~/hw-run/nohup-load.out 2>&1 < /dev/null &'
$SSH 'bash ~/hw/app/ai/run/session.sh status; tail -n 5 ~/hw-run/nohup-load.out'   # ~35–45 นาที · อัด gpu-load.gif ช่วง c3
```

`load` รัน c1 → c2 → c3 ทีละขั้น N ตามกติกาหยุด (หลุดแล้วสั่งซ้ำ = ทำต่อจากขั้นถัดไป) แล้วรัน `summarize.py --check`
ช่วง c1/c2 replica GPU 1 ยังเปิดอยู่ (`KEEP_GPU1=1`) แต่ NGINX ของ c1/c2 ไม่ส่งงานไปหา

```bash
$SSH 'bash ~/hw/app/ai/run/session.sh failover'; echo "failover exit $?"           # 90 วินาที · อัด gpu-failover.gif วินาทีที่ 25–45
```

## 9 · pack (ก่อนเข้า teardown)

```bash
$SSH 'bash ~/hw/app/ai/run/session.sh pack'; echo "pack exit $?"
```

pack: ปิด vLLM/NGINX (ล็อกนิ่ง) → `train.mp4` `eval.mp4` (ffmpeg 1 fps ≤ 10 MB) + `timelapse/frames.csv` → รอ heartbeat
→ ตรวจว่า sha256 ของ `adapter.tar.gz` อยู่ใน heartbeat ก่อน teardown (K5) และ sha256 ปัจจุบันของทุกไฟล์ใน results อยู่ใน heartbeat
→ `~/hw-run/pack/results-$TAG.tar.gz` + `sha256sums.txt` → เขียน `teardown` · ถ้าไม่ผ่านจะไม่เข้า teardown

## 10 · teardown: instance end · ดึงผลกลับ · ปิด recorder · ตรวจหลักฐาน

```bash
vastai show instance "$INSTANCE_ID" --raw | python -c "
import json, sys
d = json.load(sys.stdin)
for k in ('extra_env', 'jupyter_token', 'onstart', 'ssh_key'):
    if k in d: d[k] = None
print(json.dumps(d, indent=1))" > "$LOCAL/vast_instance_end.json"
$SCP "$LOCAL/vast_instance_end.json" root@$VAST_HOST:/root/evidence/evidence/live/vast_instance_end.json

# ดึงผลกลับ (ห้ามแก้ไฟล์) แล้วตรวจ sha256 ทุกไฟล์
$SCP root@$VAST_HOST:/root/hw-run/pack/results-$TAG.tar.gz root@$VAST_HOST:/root/hw-run/pack/sha256sums.txt "$LOCAL/pull/"
( cd "$LOCAL/pull" && rm -rf results && tar -xzf "results-$TAG.tar.gz" && cd results && sha256sum -c --quiet ../sha256sums.txt \
  && echo "sha256 ตรงทุกไฟล์" )
cp "$LOCAL/pull/results/train/weights/adapter.tar.gz" "$LOCAL/adapter.tar.gz"      # asset ของ Release hw-final

# ปิด recorder ด้วย SIGTERM (kill <pid> · ไม่ใช้ -9) แล้วรอบรรทัด "exit on signal 15 final_push=ok lines=<n>" (push timeout 60 s)
$SSH 'kill "$(pgrep -f "python3 recorder.py")"; for i in $(seq 90); do grep -q final_push ~/recorder.log && break; sleep 2; done
      tail -n 2 ~/recorder.log; grep -q "final_push=ok" ~/recorder.log && echo "final push สำเร็จ" || echo "final push ไม่สำเร็จ · ดู recorder.log"'

# ตรวจบน GitHub: commit ล่าสุดของ evidence-live มี heartbeat ช่วง teardown แล้วตรวจหลักฐานด้วย check_evidence.py
rm -rf "$LOCAL/evidence-live" && git clone -q --branch evidence-live --single-branch "https://github.com/$GH_REPO.git" "$LOCAL/evidence-live"
tail -n 1 "$LOCAL/evidence-live/evidence/live/heartbeat.jsonl" | head -c 200; echo
python hw/app/ai/run/check_evidence.py --results "$LOCAL/pull/results" --evidence "$LOCAL/evidence-live" \
  --app hw/app --nonce "$NONCE" --json "$LOCAL/check_evidence.json"; echo "check_evidence exit $?"
```

คัดลอกผลเข้า repository (ไม่เอา `weights/` และ symlink `train/adapter` · ไฟล์อื่นห้ามแก้แม้ 1 ไบต์):

```bash
( cd "$LOCAL/pull/results" && tar -cf - --exclude=./train/weights --exclude=./train/adapter . ) | ( cd hw/results && tar -xf - )
git status --short hw/results | head -30
```

## 11 · ลบเครื่อง · instances_empty · backcheck · บิล · push ปิดงาน

```bash
vastai destroy instance "$INSTANCE_ID"
sleep 20; { date -u '+%Y-%m-%dT%H:%M:%SZ'; vastai show instances; } > "$LOCAL/instances_empty.txt"; cat "$LOCAL/instances_empty.txt"

# ภายใน 60 นาทีหลังลบเครื่อง: Billing (รายการของ $TAG) → Instances ว่าง · นาฬิกา UTC + nonce มุมจอ · เบลออีเมล ยอดคงเหลือ key
python hw/app/ai/run/backcheck.py --storage-state "$HOME/secrets/vast_state.json" --nonce "$NONCE" --tag "$TAG" \
  --out "$LOCAL/vast_backcheck.mp4"
start "$LOCAL/vast_backcheck.mp4"                # เปิดดูทุกเฟรมก่อน push
```

- หลังลบเครื่อง 1–24 ชั่วโมง: หน้า Billing ของ Vast.ai → export CSV → บันทึกเป็น `$LOCAL/vast_billing.csv`
- push ไฟล์ปิดงานขึ้น `evidence-live` จากเครื่องเรา (เพิ่มไฟล์เท่านั้น · ห้ามแก้ไฟล์อื่น · ห้าม force push):

```bash
cd "$LOCAL/evidence-live" && git pull -q --ff-only
cp "$LOCAL/instances_empty.txt" "$LOCAL/vast_backcheck.mp4" "$LOCAL/vast_billing.csv" evidence/live/
git add evidence/live/instances_empty.txt evidence/live/vast_backcheck.mp4 evidence/live/vast_billing.csv
git status --short && git commit -m "evidence-live: ปิดงาน (instances_empty · backcheck · billing)" && git push origin evidence-live
cd -
```

- ลบ fine-grained token: GitHub → Settings → Developer settings → Fine-grained tokens → `hw-evidence-6b` → Delete
- `results/cost.md` จากแถวของ instance ใน `vast_billing.csv` · Release: `gh release create hw-final "$LOCAL/adapter.tar.gz" --title hw-final --notes weights`
- ลบ `$LOCAL/c1_items.txt` (ข้อความชุดลับ) และ `$LOCAL/ai_api_key` เมื่อไม่ใช้แล้ว

## ซ้อมก่อนเช่าจริง (ไม่เสียเงิน · ไม่ใช้ GPU)

```bash
RECORDER_PY=t0_kit/recorder.py bash hw/app/ai/run/rehearsal/rehearse.sh   # container ซ้อม: FAKE_MODEL=1 · recorder.py ตัวจริง
                                                  # (ตรวจ sha256 · push ไป bare repo) · nvidia-smi stub · ~15 นาที · ผลดู REHEARSAL.md
bash hw/app/ai/run/rehearsal/rehearse.sh clean    # ลบ container · image · /tmp/cwn6b-gpurun-reh
```
