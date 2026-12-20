#!/usr/bin/env bash
# inner.sh · ทำงานใน container ซ้อม · HOME=/root คือ HOME จำลอง (mount จาก /tmp นอก repo) · ผลสรุปเขียนที่ /out
set -uo pipefail
export HOME=/root FAKE_MODEL=1 NONCE=lraogorehrs1 STUDENT_TAG=hw-6b-lraogo
# recorder.py ตัวจริงของผู้สอน (1.0-rc1 · ค่าคงที่ในไฟล์: heartbeat 60 s · 5 s ช่วง eval/load/failover/teardown · push 600 s)
RECORDER_SHA256_OFFICIAL=954d3c36115e00a9f0d90f5f1024283e3d6addc6126e3ac0ead50517545d4f3a
export FAKE_VLLM_BASE_MISS=DELIVERY,SHIPPING              # fake_vllm: base เดา 2 หมวดนี้ไม่ได้ → trained ดีกว่า baseline (K9)
export REH_WARMUP_S=2 REH_MEASURE_S=8                      # ย่อเวลาต่อขั้นของ load (ซ้อมเท่านั้น)
export C2_MAX_NUM_SEQS=4 C3_MAX_NUM_SEQS=4                 # fake_vllm อิ่มเร็ว · กติกาหยุดทำงานเร็ว
export TRAIN_ARGS="--epochs 20 --batch-size 4 --micro-batch-size 1 --val-batch-size 2"   # โมเดลจิ๋วบน CPU: logits 151k คำ ใช้ RAM มาก
export INSTANCE_ID=29990001 HF_HOME=/root/.cache/huggingface
S="bash /root/hw/app/ai/run/session.sh"
OUT=/out/steps.txt
note() { echo "$*" | tee -a "$OUT"; }
step() { local t0=$SECONDS; echo; echo "################ $* ################"; "$@"; local rc=$?
         echo "################ exit $rc · $((SECONDS - t0)) s ################"; note "$* => exit $rc ($((SECONDS - t0)) s)"; return $rc; }

: > "$OUT"
mkdir -p /root/hw/results /root/hw-run
echo setup > /root/hw/PHASE
# evidence-live: bare repo แทน GitHub + clone ตาม README ขั้นที่ 1–2
git init -q --bare /root/remote.git
git -C /root init -q -b evidence-live evidence
mkdir -p /root/evidence/evidence/live && echo "$STUDENT_TAG" > /root/evidence/evidence/live/TAG
git -C /root/evidence add -A && git -C /root/evidence -c user.name=reh -c user.email=reh@x.invalid commit -q -m "evidence-live: init"
git -C /root/evidence remote add origin /root/remote.git && git -C /root/evidence push -q -u origin evidence-live
python3 /reh/make_hidden.py --out /root/hidden_eval --truth /out/hidden_truth.csv --n 40
printf 'NONCE=%s\nSTUDENT_TAG=%s\nAI_API_KEY=%s\n' "$NONCE" "$STUDENT_TAG" "rehearsal-only-key-0123456789abcdef" > /root/hw-run/session.env
chmod 600 /root/hw-run/session.env
# recorder.py ถูกคัดลอกเข้า HOME จำลองโดย rehearse.sh · ตรวจ sha256 ก่อนใช้ทุกครั้ง
got="$(sha256sum /root/recorder.py | cut -d' ' -f1)"
[[ "$got" == "$RECORDER_SHA256_OFFICIAL" ]] || { note "recorder.py sha256 $got ไม่ตรงของผู้สอน · หยุด"; exit 1; }
note "recorder.py sha256 ตรงของผู้สอน (${got:0:16}…)"
printf '{"id": %s, "label": "%s", "num_gpus": 2, "gpu_name": "RTX 3090", "extra_env": null, "onstart": null}\n' \
  "$INSTANCE_ID" "$STUDENT_TAG" > /root/evidence/evidence/live/vast_instance_start.json
# เปิดตาม README ขั้นที่ 2 · Vast.ai ตั้ง VAST_CONTAINERLABEL=C.<id> ให้ทุก process (recorder อ่าน instance id จากค่านี้)
(cd /root && VAST_CONTAINERLABEL="C.$INSTANCE_ID" setsid nohup python3 recorder.py --nonce "$NONCE" --examinee 6b \
   --repo ~/evidence --watch ~/hw/results --phase-file ~/hw/PHASE > ~/recorder.log 2>&1 < /dev/null &)
setsid nohup python3 /reh/frame_feeder.py --hw-root /root/hw --live /root/evidence/evidence/live > /out/feeder.log 2>&1 < /dev/null &
FEEDER=$!
for _ in $(seq 60); do grep -q "push: " /root/recorder.log && break; sleep 1; done
note "recorder เริ่ม: $(head -n 1 /root/recorder.log | cut -c1-160) · $(grep -m1 'push: ' /root/recorder.log)"

# 1) all-until-serve ผ่าน nohup · ระหว่างเทรน "หลุด" (ฆ่า session ทั้ง process group) แล้วสั่งซ้ำต้องต่อกับ train.py เดิม
cd /root
setsid nohup bash -c "$S all-until-serve; echo \$? > /root/hw-run/all1.rc" > /out/all1.out 2>&1 < /dev/null &
SPID=$!
for _ in $(seq 900); do
  n="$(($(wc -l < /root/hw/results/train/train-log.csv 2>/dev/null || echo 1) - 1))"
  [[ "$n" -ge 40 ]] && break; sleep 1
done
TPID="$(cat /root/hw-run/state/train.pid 2>/dev/null)"
kill -KILL -- "-$SPID" 2>/dev/null
note "จำลองหลุด: ฆ่า session (pgid $SPID) ตอน train-log มี $n บรรทัด · train.py worker pid ${TPID:-?} ยังทำงาน: $(kill -0 "${TPID:-0}" 2>/dev/null && echo ใช่ || echo ไม่)"
step $S all-until-serve

# 2) สั่งซ้ำหลังครบ: ทุกขั้นต้องข้ามและไม่เขียนทับไฟล์ผล
sha256sum /root/hw/results/train/train-log.csv /root/hw/results/train/weights/adapter.tar.gz \
  /root/hw/results/quality/predictions.jsonl /root/hw/results/train/val_predictions.jsonl > /out/sha_before.txt
step $S all-until-serve
sha256sum /root/hw/results/train/train-log.csv /root/hw/results/train/weights/adapter.tar.gz \
  /root/hw/results/quality/predictions.jsonl /root/hw/results/train/val_predictions.jsonl > /out/sha_after.txt
cmp -s /out/sha_before.txt /out/sha_after.txt && note "สั่งซ้ำ: ไฟล์ผลไม่ถูกเขียนทับ (sha256 เท่าเดิม 4 ไฟล์)" || note "สั่งซ้ำ: ไฟล์ผลเปลี่ยน!"

# 3) load: lock กันขั้นซ้อน · ตัดกลางทาง (ทั้ง session และ loadgen worker) แล้วสั่งซ้ำต้องทำต่อจากขั้นถัดไป
setsid bash -c "$S load" > /out/load-killed.out 2>&1 < /dev/null &
LPID=$!
sleep 30
step $S eval
for f in /root/hw-run/state/loadgen_*.pid /root/hw-run/state/cluster_*.pid; do [[ -e "$f" ]] && kill -KILL -- "-$(cat "$f")" 2>/dev/null; done
kill -KILL -- "-$LPID" 2>/dev/null; sleep 1
note "load ถูกตัดกลางทาง: loadgen_raw มี $(wc -l < /root/hw/results/serving/loadgen_raw.jsonl) บรรทัด"
step $S load
step $S failover
step $S pack
step $S status

# 4) preflight ต้องจับ hidden_eval ที่ไม่ตรง manifest ได้ (ทดสอบด้านลบ · สำเนาชั่วคราว)
cp -r /root/hidden_eval /tmp/hidden_bad && echo "tampered" >> "/tmp/hidden_bad/$(sed -n 2p /tmp/hidden_bad/manifest.csv | cut -d, -f1).txt"
python3 /root/hw/app/ai/run/preflight.py --fake --hidden /tmp/hidden_bad --nonce "$NONCE" --tag "$STUDENT_TAG" \
  --min-disk-gb 1 > /out/preflight_negative.txt 2>&1
note "preflight กับ hidden_eval ที่ถูกแก้ 1 ไฟล์ => exit $? · $(grep 'hidden_eval sha256' /out/preflight_negative.txt)"
rm -rf /tmp/hidden_bad

# preflight (ส่วน recorder) กับ heartbeat จริงทั้งไฟล์ ก่อนปิด recorder
python3 /root/hw/app/ai/run/preflight.py --fake --nonce "$NONCE" --tag "$STUDENT_TAG" --min-disk-gb 1 > /out/preflight_late.txt 2>&1
note "preflight หลัง pack => exit $? · $(grep -cE '^ *FAIL' /out/preflight_late.txt) FAIL · $(grep -E 'hash chain|static.recorder|last_push|nonce/tag|^ *\S+ +push ' /out/preflight_late.txt | sed 's/  */ /g' | cut -c1-90 | tr '\n' '|')"

# 5) ปิด recorder แบบ README (kill <pid> = SIGTERM ไม่ใช่ -9) → heartbeat exit + push รอบสุดท้าย (push timeout 60 s)
RPID="$(pgrep -f "python3 recorder.py" | head -n 1)"
kill "$RPID"
for _ in $(seq 150); do grep -q final_push /root/recorder.log && break; sleep 1; done
note "recorder (kill $RPID): $(tail -n 1 /root/recorder.log)"
kill "$FEEDER" 2>/dev/null

# 6) ตรวจหลักฐานจากไฟล์ผลจริง: working copy (มีเฉลยสังเคราะห์) และ clone ใหม่จาก remote (แบบผู้ตรวจ)
git clone -q --branch evidence-live /root/remote.git /root/evidence-check
cmp -s /root/evidence/evidence/live/heartbeat.jsonl /root/evidence-check/evidence/live/heartbeat.jsonl \
  && note "heartbeat บน remote = working copy"
python3 /root/hw/app/ai/run/check_evidence.py --results /root/hw/results --evidence /root/evidence --app /root/hw/app \
  --nonce "$NONCE" --hidden-truth /out/hidden_truth.csv --json /out/check_evidence.json > /out/check_evidence.txt 2>&1
note "check_evidence (working copy + เฉลยสังเคราะห์) => exit $?"
python3 /root/hw/app/ai/run/check_evidence.py --results /root/hw/results --evidence /root/evidence-check \
  --app /root/hw/app > /out/check_evidence_remote.txt 2>&1
note "check_evidence (clone จาก remote · ไม่มีเฉลย) => exit $?"

cp -r /root/hw-run/logs /out/session-logs
cp /root/recorder.log /root/hw-run/state/preflight.json /root/evidence/evidence/live/heartbeat.jsonl /out/ 2>/dev/null
git -C /root/remote.git log --format='%ct %an %s' evidence-live > /out/remote_log.txt
ls -la /root/evidence/evidence/live/timelapse > /out/timelapse.txt
( cd /root/hw/results && find . -type f | sort ) > /out/results-files.txt
cp /root/hw/results/serving/summary.json /root/hw/results/serving/failover_timeline.json /out/ 2>/dev/null
note "ไฟล์ผลซ้อม $(wc -l < /out/results-files.txt) ไฟล์ (อยู่ใน HOME จำลองเท่านั้น)"
