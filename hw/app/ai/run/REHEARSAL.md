# REHEARSAL · ซ้อม session.sh ก่อนเช่า GPU จริง (FAKE_MODEL=1 · ไม่เสียเงิน)

ซ้อมทุกขั้นของ `session.sh` ใน container แยก (`rehearsal/rehearse.sh`) · HOME จำลองอยู่ที่ `/tmp/cwn6b-gpurun-reh` นอก repo
ไม่มี GPU: `nvidia-smi` เป็น stub (`rehearsal/nvidia-smi` mount เป็น `/usr/bin/nvidia-smi`) · vLLM เป็น `fake_vllm.py` · เทรนโมเดลจิ๋วบน CPU
evidence-live push ไป bare repo `~/remote.git` ใน HOME จำลองแทน GitHub · ไฟล์ผลซ้อมไม่อยู่ใน `hw/results` (ลบหลังซ้อมแล้ว)

```bash
RECORDER_PY=<พาธ t0_kit/recorder.py> bash hw/app/ai/run/rehearsal/rehearse.sh   # ~15 นาที · ผลที่ /tmp/cwn6b-gpurun-reh/out
bash hw/app/ai/run/rehearsal/rehearse.sh clean                                    # ลบ container · image · /tmp/cwn6b-gpurun-reh
```

| รอบ | วันที่ (UTC) | recorder | ผล |
|---|---|---|---|
| 1 | 2026-12-20 ~20:54–21:07 | `mock_recorder.py` (เขียนจากคำบรรยายใน README · ลบแล้ว) | ทุกขั้น exit 0 · K9 FAIL (โมเดลจำลองให้ base = trained) · K10 WARN (ย่อเวลา load) · **ยังไม่ยืนยันรูปแบบ heartbeat จริง** |
| **2** | **2026-12-20 21:36–21:51** | **`recorder.py` ตัวจริงของผู้สอน 1.0-rc1 (sha256 `954d3c36…4f3a` ตรวจก่อนใช้)** | **ทุกขั้น exit 0 · `final_push=ok` · check_evidence K1 K2 K3 K4 K5 K7 K8 K9 K11 K15 PASS · K10 WARN เฉพาะเวลาที่ย่อ** |

## รอบ 2 · ขั้นที่รันและผล

| ขั้นใน `inner.sh` | ผลจริง |
|---|---|
| ตรวจ sha256 ของ `recorder.py` ที่คัดลอกเข้า HOME จำลอง แล้วเปิดตาม README ขั้นที่ 2 (`VAST_CONTAINERLABEL=C.29990001`) | ตรง `954d3c36115e00a9…` · log `recorder 1.0-rc1 tag=hw-6b-lraogo instance_id=29990001 (env)` · `push: ok` ภายใน 0.04 วินาทีหลังบรรทัดแรก |
| `all-until-serve` ผ่าน nohup แล้ว "หลุด" (ฆ่า process group ของ session) ตอน train-log มี 40 บรรทัด · สั่งซ้ำ | train.py worker ยังทำงาน · สั่งซ้ำต่อกับ worker เดิม → exit 0 (418 วินาที) · ช่วง train 7 นาที 2 วินาที |
| สั่ง `all-until-serve` ซ้ำหลังครบ | exit 0 (5 วินาที) · sha256 ของ 4 ไฟล์ผลเท่าเดิม |
| `load` ใน background + `eval` ซ้อน | `eval` ได้ exit 75 (lock) |
| ตัด `load` กลางทาง (ฆ่า session + loadgen worker ตอน raw มี 19 บรรทัด) แล้วสั่งซ้ำ | exit 0 (241 วินาที) · ทำต่อจากขั้นถัดไป · ความจุ c1 = 2 · c2 = 8 · c3 = 16 |
| `failover` | exit 0 (102 วินาที) · N_f = 8 · หยุด GPU 1 ที่วินาทีที่ 30.04 · error [0,30) 0 · [30,40) 4 · [40,90) 0 |
| `pack` | exit 0 (10 วินาที) · รอ heartbeat หลังเก็บไฟล์ 3 วินาที · adapter.tar.gz อยู่ใน heartbeat ก่อน teardown · ไฟล์ผล 26/26 อยู่ใน heartbeat · `last_push=ok` · **เห็น heartbeat ช่วง teardown บน `origin/evidence-live` ภายใน 5 วินาทีหลังเข้า teardown** |
| preflight กับ hidden_eval ที่ถูกแก้ 1 ไฟล์ | exit 1 (จับได้: sha256 ไม่ตรง 1) |
| preflight หลัง pack (heartbeat 97 บรรทัด) | PASS 26 · WARN 0 · FAIL 0 (nonce/tag · static.recorder_sha256 · hash chain · last_push · push บน remote) |
| `kill <pid>` (SIGTERM) | `exit on signal 15 final_push=ok lines=98` ภายใน 1 วินาที |
| clone ใหม่จาก remote เทียบ working copy · `check_evidence.py` 2 แบบ | heartbeat บน remote = working copy · exit 0 ทั้งคู่ (working copy + เฉลยสังเคราะห์ · clone จาก remote ไม่มีเฉลย) |

`check_evidence.py` (working copy + เฉลยสังเคราะห์):

| K | ผล | ตัวเลขจากการซ้อม |
|---|---|---|
| K1 | PASS | static.recorder_sha256 9 บรรทัด = ของผู้สอน · hash chain 98 บรรทัด ขาด 0 · seq ต่อเนื่อง · บรรทัดสุดท้าย reason=exit phase=teardown |
| K2 | PASS | ช่อง `tag` ทั้ง 98 บรรทัด = hw-6b-lraogo · instance_id 29990001 ตรง vast_instance_start.json · seed ตรงสูตร · tag ทุกล็อก |
| K3 (ประมาณ) | PASS | push สำเร็จ 4 ครั้ง (เริ่ม · +10 นาที · เข้า teardown · exit) · ช่วงห่างมากสุด 10.0 นาที |
| K4 | PASS | uuid ชุดเดียว · train มัธยฐาน util GPU0 92 · eval/load ทั้ง 2 ใบมี mem ≥ 500 และ util > 0 |
| K5 | PASS | ช่วง train 7.0 นาที · train-log 320 · val-log 20 บรรทัด อยู่ในช่วงทั้งหมด · adapter.tar.gz อยู่ใน heartbeat ก่อน teardown |
| K7 · K8 | PASS | request_id 1:1 (predictions 40 · baseline 40 · loadgen_raw 1,145) · eval 50/50 · c3 224/224 |
| K9 | PASS | macro F1 บนเฉลยสังเคราะห์ trained 0.909 · baseline 0.712 (+0.197) · validation 1.000 vs 0.730 |
| K10 | WARN | ค่าคำนวณซ้ำตรง summary.json ทุกขั้นและ Failover · WARN เพราะซ้อมย่อเวลาต่อขั้นเป็น 2 + 8 วินาที (ของจริง 10 + 60 · ใช้ได้เฉพาะ FAKE_MODEL=1) |
| K11 | PASS | connect() ไป 8002 ไม่ได้ที่วินาทีหยุด · heartbeat GPU1 20,503 → 3 MiB ที่ +2.8 วินาที |
| K15 | PASS | 23 ภาพอยู่ใน heartbeat · เวลาภาพ → heartbeat แรกที่มี sha256 มากสุด 50.3 วินาที · ช่วงห่าง 19.8–20.2 วินาที |

`make_report.py --hw /tmp/cwn6b-gpurun-reh/home/hw --charts …/out/charts` (เขียนเฉพาะใน HOME จำลอง) แล้วตรวจด้วยสคริปต์แยกที่คำนวณเองจาก
`loadgen_raw.jsonl`: ตัวเลข 44 จุดตรงทั้งหมด (Failover 3 ช่วง: คำขอ/error/stream_broken ใน summary.json · SERVING.md · แท่งซ้าย ·
ผลรวมของเส้นเวลาแต่ละช่วง · การ์ดและบรรทัดสรุปใน DELIVERY.md · ความจุ 3 แบบ · คำขอ/error%/throughput 17 ขั้น) และ COMPARE.md ตรง val_metrics.json

## รูปแบบ heartbeat จริง (recorder 1.0-rc1) ที่ต่างจาก mock รอบ 1

| เรื่อง | mock รอบ 1 | ของจริง |
|---|---|---|
| ป้ายเครื่อง | `label` + `examinee` | **`tag` = `hw-<--examinee>-<nonce[:6]>`** (ไม่มี label) |
| sha256 ของ recorder / nvidia-smi | ทุกบรรทัด (ระดับบนสุด) | ใน **`static`** เฉพาะบรรทัดแรก ทุก seq%60 phase-change และ exit · มี `recorder_version` `proc_gpu_information_sha256` |
| GPU | `name` · 7 ช่อง | **`model`** · เพิ่ม `mem_total_mb` · nvidia-smi ล้ม → `gpu_error` |
| files | `{"results/…": sha}` · `evidence/live/…` | **`{"results/…"\|"live/…": {"sha256", "bytes"}}`** · ไม่ข้ามไฟล์ .tmp · ไฟล์ > 64 MB hash ซ้ำไม่บ่อยกว่า 30 วินาที |
| hash chain | บรรทัดแรก `null` | บรรทัดแรก `"0"×64` · `prev_hash` = sha256(บรรทัดก่อนหน้าไม่รวม `\n`) · เปิดใหม่ต่อโซ่เดิม |
| ช่องอื่น | — | `seq` · `reason` (start · interval · phase-change · exit) · `last_push` · `last_push_ok_utc` · `instance_id_source` |
| instance id | ตั้งจาก env ของ mock | อ่าน `CONTAINER_ID` / `VAST_CONTAINERLABEL` (ตัด `C.`) · /proc/1/environ · /etc/environment · หรือ `--instance-id` |
| จังหวะ | ตั้งได้ | ค่าคงที่: 60 วินาที (วัดได้ 60.08–60.30) · 5 วินาทีช่วง eval load failover **teardown** (5.03–5.08) · บรรทัดทันทีเมื่อ PHASE เปลี่ยน · push หลังบรรทัดแรกแล้วทุก 600 วินาที · เข้า teardown push ทันที · push ล้มลองทุก 60 วินาที |
| log | `push ok` | `push: ok` · `push-failed: …` · `exit on signal 15 final_push=ok lines=<n>` |

## สิ่งที่แก้หลังรอบ 2

- `check_evidence.py`: อ่านช่อง `tag` · ตรวจ instance_id เทียบ vast_instance_start.json · **เพิ่ม K1** (static.recorder_sha256 · hash chain แบบตรงตัว · seq · บรรทัด exit · gpu_error) ·
  **เพิ่ม K3 แบบประมาณ** (last_push_ok_utc + commit ของ cwn-recorder) · K15 นับ "ถึงช้า" = sha256 ไม่อยู่ใน heartbeat แรกที่เวลา ≥ เวลาภาพ + 60 วินาที (เดิมเทียบส่วนต่างตรง ๆ ซึ่งช่วง train ที่ heartbeat ทุก 60 วินาทีอาจเกินได้เองแม้ภาพถึงตรงเวลา) และนับเป็น FAIL
- `preflight.py`: ตรวจ `tag` ตรงตัว · instance_id · gpus/gpu_error · static.recorder_sha256 · hash chain ทั้งไฟล์ (เดิมเดา 2 แบบเป็นคำเตือน) · `last_push`
- `steplib.py`: `hb-push` (last_push = ok และสำเร็จไม่เกิน 11 นาที) · `remote-hb` (fetch `origin/evidence-live` จนมี heartbeat ของ phase ที่ต้องการ)
- `session.sh`: `pack` เตือนเมื่อ push ล่าสุดไม่ ok · หลังเขียน teardown รอ heartbeat ช่วง teardown ขึ้น remote (README ขั้นที่ 7.2) · `status` แสดงสถานะ push · การรอ heartbeat เดิม (`HB_WAIT_S=90`) พอกับรอบ 60 วินาที (รอจริง 54 วินาทีตอนปิดช่วง train)
- `make_report.py`: **ไทม์ไลน์ Failover ไม่ตรงการ์ด** · คำขอที่เริ่มก่อนวินาทีที่ 30 แต่ค้างตอนหยุด (นับใน [30, 40)) เดิมอยู่ที่แท่ง 25–30 วินาที (รอบนี้ error 3 จาก 4 อยู่ก่อนเส้นหยุด ขณะที่การ์ดบอก [0, 30) = 0) → วางที่แท่ง 30–35 · เขียนผลรวม error ของแต่ละช่วงบนเส้นเวลา ·
  นับช่วงด้วยนิยามเดียวกับ summarize.py · เทียบ `requests_*` และช่องที่หายใน summary.json ด้วย · กล่อง "ชุดวัดผลลับ: รอผู้สอนแจ้ง" ใน delivery_summary.png ไม่ทับป้าย 0.730 แล้ว
- `fake_vllm.py`: `FAKE_VLLM_BASE_MISS=DELIVERY,SHIPPING` (ซ้อมเท่านั้น · ค่าเริ่มว่าง = เดิม) ให้ base เดา 2 หมวดนี้ไม่ได้ เพื่อซ้อมทางผ่านของ K9 (รอบ 1 ซ้อมทางไม่ผ่านแล้ว)
- `rehearsal/`: ใช้ recorder ตัวจริง (`RECORDER_PY` · ตรวจ sha256 ทั้งใน rehearse.sh และ inner.sh) · ลบ `mock_recorder.py` · เพิ่ม preflight หลัง pack และ `kill <pid>` ตาม README · `local.md` อัปเดตตาม log จริง

## ข้อควรระวังจากของจริง

- **ภาพ timelapse ช่วง train**: recorder ไม่เขียนบรรทัดเมื่อมีไฟล์ใหม่ ภาพที่ถึงหลัง heartbeat จะถูกบันทึกในบรรทัดถัดไป (สูงสุด ~60 วินาที · ซ้อมได้ 50.3) ถ้า hw_checker เทียบกับ "เวลาในภาพ" (เวลาจับบนเครื่องเรา) ต้องบวกเวลา scp ด้วย → scp ทันทีหลังจับ อย่าพักภาพไว้
- preflight ที่รันก่อน heartbeat บรรทัดที่ 2 (< 60 วินาทีหลังเปิด recorder) ได้ WARN `last_push none` เป็นปกติ (push เกิดหลังบรรทัดแรก) · ตรวจ `push: ok` ใน recorder.log แทน
- ถ้าบรรทัดแรกของ recorder.log เป็น `instance_id=None (not-found)` ให้ `kill <pid>` แล้วเปิดใหม่ด้วย `--instance-id <id>` (โซ่ต่อเดิม)
- K3 จริงใช้เวลา push ฝั่ง GitHub · ในเครื่องตรวจได้แค่โดยประมาณ

## ยังไม่ได้ทดสอบ

- ติดตั้งจริงบน GPU (pip · vLLM · ดาวน์โหลดโมเดล) · เวลาเทรนบน RTX 3090 · load ด้วยเวลา 10 + 60 วินาทีต่อขั้น (รอบนี้ 2 + 8)
- push ไป GitHub จริง (token · เวลาฝั่ง server ของ K3) · ภาพจาก `dashboard/capture.py` + scp จริง (ซ้อมใช้ `frame_feeder.py`) · `backcheck.py` · คำสั่ง Windows ใน `local.md`
- ตัดกลางทางกลางขั้น load: `load-next` ถือว่าขั้นที่มีแถว run 1 อยู่แล้วเสร็จ แม้ถูกตัดก่อนครบเวลา · รอบนี้ตัดหลัง c1 N=2 เกือบครบ (คำขอสุดท้ายเริ่มที่ +9.6 จาก 10 วินาที) จึงยังไม่ได้ทดสอบกรณีนี้ · ในงานจริง loadgen worker ไม่ตายตาม session
