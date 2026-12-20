#!/usr/bin/env bash
# session.sh · รันงานบนเครื่องที่เช่าครบวงจร (SupportTriage · แทร็ก B · hw-6b-lraogo)
#
#   bash ~/hw/app/ai/run/session.sh <step>
#
# ขั้น (ทุกขั้นเขียน ~/hw/PHASE ตามตารางของโจทย์ก่อนเริ่มงาน · ไม่ถอย phase · ขั้นที่ครบแล้วจะข้ามโดยไม่เขียนทับ):
#   install          setup     apt (nginx ffmpeg …) · venv เทรน (torch ของ image + รุ่นที่ pin) · venv vLLM · ดาวน์โหลดโมเดลและ Dataset
#   preflight        setup     ตรวจ GPU 2 ใบ · nvidia-smi · ดิสก์ · nginx ffmpeg · recorder + push · nonce/tag · hidden_eval กับ manifest
#                              (รันซ้ำหลัง setup ได้ · ตอนนั้นไม่แตะ PHASE)
#   data             setup     prepare_data.py → results/train/split.json · DATA-CARD.md · prompt.md
#   train            train     train.py (ช่วง train ทั้งช่วง ≤ TRAIN_PHASE_MAX_MIN=55 นาที) → เปลี่ยนเป็น eval ทันทีที่จบ
#   eval             eval      cluster up-c3 → ชุดลับ baseline + trained → validation 2 โมเดล (ทั้งช่วง ≤ EVAL_PHASE_MAX_MIN=58)
#   serve            serve     cluster up-c3 + smoke · เตรียม 10 รายการแรกของ ORDER ให้ส่งผ่านเว็บ (ขั้น C1)
#   load             load      loadgen c1 → c2 → c3 ทีละขั้น N ตามกติกาหยุด (รันต่อจากที่ค้างได้) · summarize.py --check
#   failover         failover  failover.py (N_f จากความจุ c3 · หยุด GPU 1 ที่วินาทีที่ 30) · summarize.py --check
#   pack             (→ teardown) ปิด NGINX/vLLM · ffmpeg train.mp4 eval.mp4 · frames.csv · ตรวจ weights และไฟล์ผลใน heartbeat
#                              · push ล่าสุดของ recorder · results.tar.gz + sha256sums · เขียน teardown แล้วรอ heartbeat
#                              ช่วง teardown ขึ้น origin/evidence-live (recorder push ทันทีที่เข้า teardown)
#   all-until-serve            install → preflight → data → train → eval → serve (หยุดที่ขั้นแรกที่ล้ม)
#   status                     สรุป phase · ขั้นที่เสร็จ · worker · heartbeat (ไม่ล็อก ไม่แตะ PHASE)
#
# exit code: 0 สำเร็จหรือครบแล้ว · 1 ล้ม · 2 ใช้ผิด · 3 เงื่อนไขก่อนเริ่มไม่ครบ · 75 มีขั้นอื่นรันอยู่
# รันผ่าน nohup/tmux ได้: nohup bash ~/hw/app/ai/run/session.sh all-until-serve > ~/hw-run/nohup.out 2>&1 &
#   งานยาว (train.py · eval · loadgen) รันเป็น worker แยก process group (setsid) ถ้า session หลุด worker ยังทำต่อ
#   และสั่งขั้นเดิมซ้ำจะ "ต่อ" กับ worker เดิมแทนการเริ่มใหม่
#
# ค่า (อ่านจาก ~/hw-run/session.env ถ้ามี · ห้ามอยู่ใน repository):
#   NONCE STUDENT_TAG AI_API_KEY [INSTANCE_ID HF_TOKEN]
#   FAKE_MODEL=1        ซ้อมโดยไม่ใช้ GPU: fake_vllm · ข้อมูลสังเคราะห์ · โมเดลจิ๋ว (ย่อเวลา load ได้เฉพาะโหมดนี้)
#   HW_ROOT=~/hw  HIDDEN_DIR=~/hidden_eval  EVIDENCE_DIR=~/evidence  SESSION_DIR=~/hw-run
#   TRAIN_ARGS="--method lora --epochs 1"  TRAIN_TIME_MIN=38 (เพดานของ train.py เอง)  TRAIN_PHASE_MAX_MIN=55
#   EVAL_PHASE_MAX_MIN=58  HB_WAIT_S=90 (recorder 1.0-rc1: heartbeat ทุก 60 s · 5 s ช่วง eval load failover teardown)  C2_MAX_NUM_SEQS=256  C3_MAX_NUM_SEQS=256  MIN_DISK_GB=40
#   RECORDER_SHA256 (ค่าเริ่มต้น = ของผู้สอน 954d3c36…)  SKIP_RECORDER_GUARD=1 (ไม่แนะนำ)  FORCE_PHASE=1 (ยอมถอย phase)
set -uo pipefail

RUN_SCRIPT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/$(basename "${BASH_SOURCE[0]}")"
RUN="$(dirname "$RUN_SCRIPT")"
AI="$(cd "$RUN/.." && pwd)"
APP="$(cd "$AI/.." && pwd)"

SESSION_DIR="${SESSION_DIR:-$HOME/hw-run}"
# shellcheck disable=SC1091
[[ -f "$SESSION_DIR/session.env" ]] && { set -a; . "$SESSION_DIR/session.env"; set +a; }

export HW_ROOT="${HW_ROOT:-$HOME/hw}"
export FAKE_MODEL="${FAKE_MODEL:-0}"
RESULTS="$HW_ROOT/results"
PHASE_FILE="$HW_ROOT/PHASE"
HIDDEN_DIR="${HIDDEN_DIR:-$HOME/hidden_eval}"
EVIDENCE_DIR="${EVIDENCE_DIR:-$HOME/evidence}"
LIVE="$EVIDENCE_DIR/evidence/live"
LOGS="$SESSION_DIR/logs"
STATE="$SESSION_DIR/state"
WORK="$HW_ROOT/work/train"
MANIFEST="$HIDDEN_DIR/manifest.csv"
CLUSTER="$AI/serve/cluster.sh"
STEPLIB="$RUN/steplib.py"

TRAIN_PHASE_MAX_MIN="${TRAIN_PHASE_MAX_MIN:-55}"
TRAIN_TIME_MIN="${TRAIN_TIME_MIN:-38}"
EVAL_PHASE_MAX_MIN="${EVAL_PHASE_MAX_MIN:-58}"
HB_WAIT_S="${HB_WAIT_S:-90}"
export C2_MAX_NUM_SEQS="${C2_MAX_NUM_SEQS:-256}" C3_MAX_NUM_SEQS="${C3_MAX_NUM_SEQS:-256}"
export VLLM_BIN="${VLLM_BIN:-$HOME/venv-vllm/bin/vllm}"
export KEEP_GPU1=1          # cluster.sh: ไม่ปิด replica GPU 1 ตอน c1/c2 (GPU 1 มีหน่วยความจำใช้ตลอดช่วง load · K4)
PY=python3
if [[ -x "$HOME/venv-train/bin/python" ]]; then PY_TRAIN="$HOME/venv-train/bin/python"; else PY_TRAIN=python3; fi
if [[ "$FAKE_MODEL" == "1" ]]; then
  TRAIN_ARGS="${TRAIN_ARGS:---epochs 30}"
  MIN_DISK_GB="${MIN_DISK_GB:-1}"
else
  TRAIN_ARGS="${TRAIN_ARGS:---method lora --epochs 1}"
  MIN_DISK_GB="${MIN_DISK_GB:-40}"
fi
PHASES=(setup train eval serve load failover teardown)

mkdir -p "$LOGS" "$STATE" "$RESULTS" 2>/dev/null

# ---------------------------------------------------------------- utils
ts()   { date -u '+%Y-%m-%dT%H:%M:%SZ'; }
now()  { date -u '+%s'; }
say()  { printf '[session %s] %s\n' "$(ts)" "$*"; }
warn() { printf '[session %s] คำเตือน: %s\n' "$(ts)" "$*" >&2; }
fail() { printf '[session %s] ล้ม: %s\n' "$(ts)" "$*" >&2; return 1; }
journal() { printf '%s %s\n' "$(ts)" "$*" >> "$LOGS/session.log"; }
usage() { sed -n '2,33p' "$RUN_SCRIPT" | sed 's/^# \{0,1\}//'; }

phase_rank() { local i; for i in "${!PHASES[@]}"; do [[ "${PHASES[$i]}" == "$1" ]] && { echo "$i"; return; }; done; echo -1; }
cur_phase() { tr -d ' \r\n' < "$PHASE_FILE" 2>/dev/null || true; }

# set_phase <phase> [soft] · soft = ถ้า phase ปัจจุบันเลยไปแล้วไม่เขียน (ใช้กับขั้นของ setup)
set_phase() {
  local p="$1" soft="${2:-}" cur cr pr
  cur="$(cur_phase)"; cr="$(phase_rank "${cur:-setup}")"; pr="$(phase_rank "$p")"
  [[ "$pr" -ge 0 ]] || { fail "phase ไม่รู้จัก: $p"; return 1; }
  if [[ -n "$cur" && "$cr" -gt "$pr" ]]; then
    if [[ "$soft" == soft ]]; then say "PHASE ปัจจุบัน '$cur' เลย '$p' ไปแล้ว · ไม่แตะ PHASE"; return 0; fi
    if [[ "${FORCE_PHASE:-0}" != 1 ]]; then
      fail "PHASE ปัจจุบันคือ '$cur' จะถอยกลับเป็น '$p' ไม่ได้ (ตั้ง FORCE_PHASE=1 ถ้าตั้งใจ)"; return 1
    fi
  fi
  if [[ "$cur" != "$p" ]]; then
    printf '%s\n' "$p" > "$PHASE_FILE.tmp" && mv -f "$PHASE_FILE.tmp" "$PHASE_FILE"
    say "PHASE: ${cur:-<ว่าง>} → $p"
    journal "PHASE $p"
  fi
  [[ -s "$STATE/phase_$p.first" ]] || now > "$STATE/phase_$p.first"
}
phase_first() { cat "$STATE/phase_$1.first" 2>/dev/null || echo 0; }

need_env() {
  local bad=0
  [[ "${NONCE:-}" =~ ^[a-z0-9]{12}$ ]] || { fail "ต้องตั้ง NONCE (12 ตัว a-z0-9) ใน $SESSION_DIR/session.env"; bad=1; }
  [[ "${STUDENT_TAG:-}" =~ ^hw-[0-9]+[ab]-[a-z0-9]{6}$ ]] || { fail "ต้องตั้ง STUDENT_TAG เช่น hw-6b-<nonce6>"; bad=1; }
  if [[ "$bad" == 0 && "${STUDENT_TAG##*-}" != "${NONCE:0:6}" ]]; then fail "STUDENT_TAG ไม่ลงท้ายด้วย 6 ตัวแรกของ NONCE"; bad=1; fi
  [[ "$bad" == 0 ]] || return 3
  export NONCE STUDENT_TAG TAG="$STUDENT_TAG"
  SEED="$($PY -c "import hashlib,sys; print(int(hashlib.sha256(sys.argv[1].encode()).hexdigest()[:8], 16))" "$NONCE")"
  [[ -n "${AI_API_KEY:-}" ]] && export AI_API_KEY
  return 0
}

# recorder ต้องทำงานและเขียน heartbeat ล่าสุดไม่เกิน 180 วินาที ก่อนทุกขั้นที่สร้างไฟล์ผล
guard_recorder() {
  [[ "${SKIP_RECORDER_GUARD:-0}" == 1 ]] && { warn "ข้ามการตรวจ recorder (SKIP_RECORDER_GUARD=1)"; return 0; }
  pgrep -f "[r]ecorder\.py" >/dev/null 2>&1 || { fail "ไม่พบ process recorder.py · เปิด recorder ก่อน (README ขั้นที่ 2)"; return 3; }
  local age; age="$($PY "$STEPLIB" hb-age --live "$LIVE" 2>/dev/null)"
  if [[ -z "$age" || "$age" -lt 0 || "$age" -gt 180 ]]; then
    fail "heartbeat ล่าสุดเก่าเกิน 180 วินาที หรือไม่มี ($LIVE/heartbeat.jsonl · อายุ ${age:-?})"; return 3
  fi
}

# run_worker <name> <deadline_epoch|0> <cmd...> · รันแยก process group · ต่อกับ worker เดิมถ้ายังทำงาน
run_worker() {
  local name="$1" deadline="$2"; shift 2
  local pidf="$STATE/$name.pid" rcf="$STATE/$name.rc" wlog="$LOGS/$name.log" pid termed=0 tailpid
  if [[ -s "$pidf" ]] && kill -0 "$(cat "$pidf")" 2>/dev/null; then
    pid="$(cat "$pidf")"; say "ต่อกับ worker '$name' เดิม (pid $pid) · ล็อก $wlog"
  else
    rm -f "$rcf"
    printf '\n===== %s %s =====\n' "$(ts)" "$*" >> "$wlog"
    setsid bash -c 'rc_file="$1"; shift; "$@"; echo $? > "$rc_file"' _ "$rcf" "$@" >> "$wlog" 2>&1 < /dev/null 9>&- &
    pid=$!
    echo "$pid" > "$pidf"
    say "worker '$name' pid $pid · ล็อก $wlog"
  fi
  tail -n 0 -F --pid=$$ "$wlog" 2>/dev/null &   # --pid: ถ้า session ถูกฆ่า tail ก็จบตาม
  tailpid=$!
  while kill -0 "$pid" 2>/dev/null; do
    if [[ "$deadline" -gt 0 && "$(now)" -ge "$deadline" ]]; then
      if [[ "$termed" == 0 ]]; then
        warn "worker '$name' ถึงเพดานเวลา → SIGTERM"; kill -TERM -- "-$pid" 2>/dev/null; termed="$(now)"
      elif (( $(now) - termed >= ${KILL_GRACE_S:-90} )); then
        warn "worker '$name' ไม่หยุดหลัง SIGTERM → SIGKILL"; kill -KILL -- "-$pid" 2>/dev/null
      fi
    fi
    sleep 2
  done
  wait "$pid" 2>/dev/null
  sleep 0.5; kill "$tailpid" 2>/dev/null; wait "$tailpid" 2>/dev/null
  rm -f "$pidf"
  local rc; rc="$(cat "$rcf" 2>/dev/null || echo 255)"
  [[ "$termed" != 0 && "$rc" == 0 ]] && rc=124
  say "worker '$name' จบ exit $rc"
  return "$rc"
}

cluster() { HW_ROOT="$HW_ROOT" bash "$CLUSTER" "$@" 9>&-; }   # 9>&- = ไม่ส่ง fd ของ lock ให้ NGINX/vLLM ที่อยู่ยาว

loadgen_common() {  # อาร์กิวเมนต์ร่วมของ loadgen.py / failover.py
  printf '%s\n' --tag "$STUDENT_TAG" --nonce "$NONCE" --hidden-dir "$HIDDEN_DIR" --manifest "$MANIFEST" \
    --out-dir "$RESULTS/serving"
}

mark_done() { printf '%s\n' "$(ts)" > "$STATE/$1.done"; journal "DONE $1"; }

# ---------------------------------------------------------------- install
step_install() {
  set_phase setup soft || return 1
  local pkgs=() t
  for t in nginx ffmpeg git curl tmux pgrep setsid flock unzip; do
    command -v "$t" >/dev/null 2>&1 && continue
    case "$t" in pgrep) pkgs+=(procps) ;; setsid|flock) pkgs+=(util-linux) ;; *) pkgs+=("$t") ;; esac
  done
  if ((${#pkgs[@]})); then
    say "apt ติดตั้ง: ${pkgs[*]}"
    export DEBIAN_FRONTEND=noninteractive
    apt-get update -qq && apt-get install -y -qq --no-install-recommends "${pkgs[@]}" || { fail "apt-get install ไม่สำเร็จ"; return 1; }
  else
    say "เครื่องมือ apt ครบแล้ว (nginx ffmpeg git curl tmux procps util-linux unzip)"
  fi
  # ไม่ให้ nginx ของระบบจับพอร์ต (cluster.sh เปิด nginx เองด้วย config ของเรา)
  if pgrep -x nginx >/dev/null 2>&1 && ! [[ -s "$AI/serve/.run/nginx.pid" ]]; then
    warn "มี nginx ของระบบทำงานอยู่ · ปิดด้วย nginx -s quit"; nginx -s quit 2>/dev/null || true
  fi

  if [[ "$FAKE_MODEL" == 1 ]]; then
    say "FAKE_MODEL=1: ตรวจว่ารุ่นที่ pin resolve ร่วมกันได้ (uv pip compile อ่าน metadata อย่างเดียว · ไม่ติดตั้งจริง)"
    local tv; tv="$(mktemp -d)"
    if env -u PYTHONPATH python3 -m venv "$tv/v" >/dev/null 2>&1 \
       && env -u PYTHONPATH "$tv/v/bin/pip" install -q --disable-pip-version-check uv >/dev/null 2>&1; then
      local rf
      for rf in "$RUN/requirements-train.txt" "$AI/serve/requirements-vllm.txt"; do
        if env -u PYTHONPATH "$tv/v/bin/uv" pip compile -q --python-version 3.12 --python-platform x86_64-manylinux_2_28 \
             "$rf" -o "$tv/lock.txt" 2> "$tv/err.txt"; then
          say "$(basename "$rf") resolve ได้: $(grep -cE '^[a-z0-9]' "$tv/lock.txt") แพ็กเกจ · $(grep -E '^(torch|transformers|peft|vllm)==' "$tv/lock.txt" | tr '\n' ' ')"
        else
          warn "$(basename "$rf") resolve ไม่ได้: $(tail -n 3 "$tv/err.txt" | tr '\n' ' ')"
        fi
      done
    else
      warn "ติดตั้ง uv ใน venv ชั่วคราวไม่ได้ · ข้ามการตรวจ pin"
    fi
    rm -rf "$tv"
    $PY_TRAIN - <<'PY' || { fail "ดาวน์โหลดโมเดลจิ๋วไม่สำเร็จ"; return 1; }
from huggingface_hub import snapshot_download
p = snapshot_download("trl-internal-testing/tiny-Qwen3ForCausalLM")
print("โมเดลจิ๋ว (smoke) อยู่ที่", p)
PY
    mark_done install; return 0
  fi

  # venv ของการเทรน: torch ของ image + ไลบรารีที่ pin · constraint ล็อก torch ไม่ให้ pip เปลี่ยน
  local torch_v
  torch_v="$(python3 -c 'import torch; print(torch.__version__)' 2>/dev/null)" || { fail "python3 ของ image ไม่มี torch (ใช้ image pytorch/pytorch)"; return 1; }
  python3 -c 'import sys, torch; v = tuple(int(x) for x in torch.__version__.split("+")[0].split(".")[:2]); sys.exit(v < (2, 6))' \
    || { fail "torch ของ image คือ $torch_v · ไลบรารีที่ pin (accelerate 1.16) ต้องการ torch ≥ 2.6 · เช่าใหม่ด้วย image pytorch/pytorch รุ่น ≥ 2.6"; return 1; }
  [[ -x "$HOME/venv-train/bin/python" ]] || python3 -m venv --system-site-packages "$HOME/venv-train" || { fail "สร้าง ~/venv-train ไม่ได้"; return 1; }
  printf 'torch==%s\n' "$torch_v" > "$STATE/constraints-train.txt"
  "$HOME/venv-train/bin/pip" install -q --disable-pip-version-check -c "$STATE/constraints-train.txt" \
    -r "$RUN/requirements-train.txt" || { fail "pip install requirements-train.txt ไม่สำเร็จ"; return 1; }
  PY_TRAIN="$HOME/venv-train/bin/python"
  [[ "$($PY_TRAIN -c 'import torch; print(torch.__version__)')" == "$torch_v" ]] || { fail "torch ใน venv-train ถูกเปลี่ยน"; return 1; }
  # venv ของ vLLM แยก (vllm ล็อก torch และ transformers ของตัวเอง)
  [[ -x "$HOME/venv-vllm/bin/python" ]] || python3 -m venv "$HOME/venv-vllm" || { fail "สร้าง ~/venv-vllm ไม่ได้"; return 1; }
  "$HOME/venv-vllm/bin/pip" install -q --disable-pip-version-check -r "$AI/serve/requirements-vllm.txt" \
    || { fail "pip install vllm ไม่สำเร็จ (ลอง VLLM รุ่นอื่นแล้วบันทึกใน TEST.md)"; return 1; }
  say "ดาวน์โหลด Qwen/Qwen3-4B-Instruct-2507 และ Dataset ลง HF cache (ช่วง setup · ไม่กินเวลา train)"
  $PY_TRAIN - <<'PY' || { fail "ดาวน์โหลดโมเดลหรือ Dataset ไม่สำเร็จ"; return 1; }
import datasets
from huggingface_hub import snapshot_download
p = snapshot_download("Qwen/Qwen3-4B-Instruct-2507", allow_patterns=["*.json", "*.safetensors", "*.txt", "*.model", "merges.txt", "vocab.json"])
print("model:", p)
ds = datasets.load_dataset("bitext/Bitext-customer-support-llm-chatbot-training-dataset", split="train")
print("dataset rows:", len(ds))
PY
  {
    echo "torch_image=$torch_v"
    "$PY_TRAIN" -c 'import transformers, peft, accelerate, datasets; print("train:", "transformers", transformers.__version__, "peft", peft.__version__, "accelerate", accelerate.__version__, "datasets", datasets.__version__)'
    "$HOME/venv-vllm/bin/python" -c 'import vllm, torch, transformers; print("vllm:", vllm.__version__, "torch", torch.__version__, "transformers", transformers.__version__)'
  } | tee "$STATE/versions.txt"
  mark_done install
}

# ---------------------------------------------------------------- preflight
step_preflight() {
  set_phase setup soft || return 1
  local args=(--hw "$HW_ROOT" --app "$APP" --hidden "$HIDDEN_DIR" --evidence "$EVIDENCE_DIR" --py-train "$PY_TRAIN"
              --vllm-bin "$VLLM_BIN" --min-disk-gb "$MIN_DISK_GB" --json "$STATE/preflight.json")
  [[ -n "${NONCE:-}" ]] && args+=(--nonce "$NONCE")
  [[ -n "${STUDENT_TAG:-}" ]] && args+=(--tag "$STUDENT_TAG")
  [[ "$FAKE_MODEL" == 1 ]] && args+=(--fake)
  [[ -n "${RECORDER_SHA256:-}" ]] && args+=(--recorder-sha256 "$RECORDER_SHA256")
  $PY "$RUN/preflight.py" "${args[@]}"
  local rc=$?
  [[ "$rc" == 0 ]] && mark_done preflight
  return "$rc"
}

# ---------------------------------------------------------------- data
step_data() {
  need_env || return $?
  local fk=(); [[ "$FAKE_MODEL" == 1 ]] && fk=(--fake)
  if $PY "$STEPLIB" data-done --results "$RESULTS" --work "$WORK" --seed "$SEED" --tag "$STUDENT_TAG" "${fk[@]}"; then
    say "data ครบแล้ว · ข้าม (ไม่เขียนทับ split.json)"; return 0
  fi
  [[ "$(phase_rank "$(cur_phase)")" -gt 0 ]] && { fail "PHASE เลย setup แล้วแต่ข้อมูลยังไม่ครบ · ไม่สร้างใหม่ในช่วงอื่น"; return 3; }
  guard_recorder || return $?
  set_phase setup || return 1
  local sm=(); [[ "$FAKE_MODEL" == 1 ]] && sm=(--smoke)
  run_worker data 0 "$PY_TRAIN" -u "$AI/train/prepare_data.py" --nonce "$NONCE" --tag "$STUDENT_TAG" \
    --out "$RESULTS/train" --work "$WORK" "${sm[@]}" || { fail "prepare_data.py ล้ม"; return 1; }
  $PY "$STEPLIB" data-done --results "$RESULTS" --work "$WORK" --seed "$SEED" --tag "$STUDENT_TAG" "${fk[@]}" || return 1
  mark_done data
}

# ---------------------------------------------------------------- train
train_finalize() {  # รอ heartbeat ช่วง train ที่ใหม่กว่าบรรทัดสุดท้ายของ train-log แล้วปิดช่วง train
  local last
  last="$($PY "$STEPLIB" last-ts --csv "$RESULTS/train/train-log.csv")"
  last="$($PY -c "import sys; print(max(float(sys.argv[1]), float(sys.argv[2])))" "$last" \
          "$($PY "$STEPLIB" last-ts --csv "$RESULTS/train/val-log.csv")")"
  say "รอ heartbeat ช่วง train ที่ใหม่กว่าบรรทัดสุดท้ายของ log (≤ ${HB_WAIT_S}s · K5)"
  $PY "$STEPLIB" hb-wait --live "$LIVE" --phase train --after "$last" --timeout "$HB_WAIT_S" \
    || warn "ไม่พบ heartbeat ปิดช่วง train ภายในเวลา · เปลี่ยน phase ต่อ (ตรวจ K5 ด้วย check_evidence.py)"
  set_phase eval || return 1
  local t0; t0="$(phase_first train)"
  say "ช่วง train ใช้ $(( ($(now) - t0) / 60 )) นาที $(( ($(now) - t0) % 60 )) วินาที (เพดาน $TRAIN_PHASE_MAX_MIN · โจทย์ 60)"
}

step_train() {
  need_env || return $?
  local cur; cur="$(cur_phase)"
  if $PY "$STEPLIB" train-done --results "$RESULTS" --tag "$STUDENT_TAG" >/dev/null; then
    if [[ "$cur" == train ]]; then say "ผลเทรนครบแล้ว แต่ PHASE ยังเป็น train → ปิดช่วง train"; train_finalize; return $?; fi
    say "train ครบแล้ว · ข้าม (ไม่เขียนทับ train-log.csv / weights)"; return 0
  fi
  [[ "$(phase_rank "$cur")" -gt "$(phase_rank train)" ]] && { fail "PHASE เลย train แล้วแต่ผลเทรนไม่ครบ"; return 3; }
  local fk=(); [[ "$FAKE_MODEL" == 1 ]] && fk=(--fake)
  $PY "$STEPLIB" data-done --results "$RESULTS" --work "$WORK" --seed "$SEED" --tag "$STUDENT_TAG" "${fk[@]}" >/dev/null \
    || { fail "ยังไม่มีข้อมูลของขั้น data"; return 3; }
  guard_recorder || return $?
  if [[ "$FAKE_MODEL" != 1 ]]; then
    local busy; busy="$(/usr/bin/nvidia-smi -i 0 --query-compute-apps=pid --format=csv,noheader 2>/dev/null | tr -d ' ')"
    [[ -z "$busy" ]] || { fail "GPU 0 มี process ใช้อยู่ ($busy) · ตรวจ nvidia-smi (VLLM::EngineCore ค้าง?)"; return 3; }
  fi
  set_phase train || return 1
  local t0 deadline left limit
  t0="$(phase_first train)"
  deadline=$(( t0 + TRAIN_PHASE_MAX_MIN * 60 ))
  if [[ ! -s "$STATE/train.pid" ]] || ! kill -0 "$(cat "$STATE/train.pid")" 2>/dev/null; then
    say "รอ heartbeat แรกของช่วง train ก่อนเริ่ม (train-log ต้องอยู่ในช่วง train · K5)"
    $PY "$STEPLIB" hb-wait --live "$LIVE" --phase train --after "$t0" --timeout "$HB_WAIT_S" \
      || { fail "recorder ไม่เขียน heartbeat ช่วง train"; return 1; }
    left=$(( deadline - $(now) - HB_WAIT_S - 30 ))
    (( left >= 300 )) || { fail "งบเวลาช่วง train เหลือ ${left}s (เริ่มช่วงนี้เมื่อ $(date -u -d "@$t0" +%H:%M:%SZ)) ไม่พอเทรน"; return 1; }
    limit="$($PY -c "import sys; print(round(min(float(sys.argv[1]), int(sys.argv[2]) / 60), 2))" "$TRAIN_TIME_MIN" "$left")"
    say "train.py --time-limit-min $limit · งบทั้งช่วง ${TRAIN_PHASE_MAX_MIN} นาที (เหลือ $((left / 60)) นาที) · $TRAIN_ARGS"
  else
    limit="$TRAIN_TIME_MIN"
  fi
  local sm=(); [[ "$FAKE_MODEL" == 1 ]] && sm=(--smoke)
  # shellcheck disable=SC2086
  KILL_GRACE_S=90 run_worker train $(( deadline - HB_WAIT_S - 120 )) "$PY_TRAIN" -u "$AI/train/train.py" \
    --nonce "$NONCE" --tag "$STUDENT_TAG" --out "$RESULTS/train" --work "$WORK" --time-limit-min "$limit" \
    "${sm[@]}" $TRAIN_ARGS
  local rc=$?
  if ! $PY "$STEPLIB" train-done --results "$RESULTS" --tag "$STUDENT_TAG"; then
    fail "train.py exit $rc และผลไม่ครบ · PHASE ยังเป็น train (เหลืองบ $(( (deadline - $(now)) / 60 )) นาที)"; return 1
  fi
  [[ "$rc" == 0 ]] || warn "train.py exit $rc แต่ไฟล์ผลครบ (หยุดเพราะเพดานเวลา?)"
  train_finalize || return 1
  mark_done train
}

# ---------------------------------------------------------------- eval
step_eval() {
  need_env || return $?
  local fk=() sm=(); [[ "$FAKE_MODEL" == 1 ]] && { fk=(--fake); sm=(--smoke); }
  if $PY "$STEPLIB" eval-status --results "$RESULTS" --manifest "$MANIFEST" "${fk[@]}" >/dev/null 2>&1; then
    say "eval ครบแล้ว · ข้าม"; return 0
  fi
  $PY "$STEPLIB" train-done --results "$RESULTS" --tag "$STUDENT_TAG" || { fail "ยังไม่มีผลเทรน"; return 3; }
  [[ "$(phase_rank "$(cur_phase)")" -gt "$(phase_rank eval)" ]] && { fail "PHASE เลย eval แล้วแต่ผล eval ไม่ครบ"; return 3; }
  guard_recorder || return $?
  set_phase eval || return 1
  local t0 deadline; t0="$(phase_first eval)"; deadline=$(( t0 + EVAL_PHASE_MAX_MIN * 60 ))
  (( $(now) < deadline - 120 )) || { fail "งบเวลาช่วง eval (${EVAL_PHASE_MAX_MIN} นาที นับจาก $(date -u -d "@$t0" +%H:%M:%SZ)) หมดแล้ว"; return 1; }
  say "ช่วง eval เริ่ม $(date -u -d "@$t0" +%H:%M:%SZ) · ต้องจบก่อน $(date -u -d "@$deadline" +%H:%M:%SZ)"
  run_worker cluster_eval "$deadline" bash "$CLUSTER" up-c3 || { fail "เปิดแบบที่ 3 ไม่สำเร็จ"; return 1; }
  cluster smoke || { fail "cluster smoke ไม่ผ่าน (key · NGINX · contract)"; return 1; }
  local m
  for m in baseline trained; do
    run_worker "eval_hidden_$m" "$deadline" "$PY" -u "$AI/eval/eval_hidden.py" --model "$m" --tag "$STUDENT_TAG" \
      --nonce "$NONCE" --hidden-dir "$HIDDEN_DIR" --manifest "$MANIFEST" --out-dir "$RESULTS/quality" \
      || { fail "eval_hidden --model $m ไม่ครบ"; return 1; }
  done
  if ! $PY "$STEPLIB" eval-status --results "$RESULTS" --manifest "$MANIFEST" "${fk[@]}" 2>/dev/null \
       | $PY -c 'import json,sys; sys.exit(0 if json.load(sys.stdin)["val_predictions.jsonl"]["complete"] else 1)'; then
    run_worker eval_val "$deadline" "$PY" -u "$AI/train/eval_val.py" --nonce "$NONCE" --tag "$STUDENT_TAG" \
      --out "$RESULTS/train" --work "$WORK" "${sm[@]}" || { fail "eval_val.py ไม่ครบ"; return 1; }
  fi
  $PY "$STEPLIB" eval-status --results "$RESULTS" --manifest "$MANIFEST" "${fk[@]}" || { fail "ไฟล์ผล eval ยังไม่ครบ"; return 1; }
  $PY "$AI/train/eval_val.py" --recompute --tag "$STUDENT_TAG" --out "$RESULTS/train" --work "$WORK" | tail -n 5
  say "ช่วง eval ใช้ $(( ($(now) - t0) / 60 )) นาที (เพดาน ${EVAL_PHASE_MAX_MIN})"
  mark_done eval
}

# ---------------------------------------------------------------- serve
step_serve() {
  need_env || return $?
  [[ -f "$STATE/eval.done" ]] || $PY "$STEPLIB" eval-status --results "$RESULTS" --manifest "$MANIFEST" \
    $([[ "$FAKE_MODEL" == 1 ]] && echo --fake) >/dev/null 2>&1 || { fail "eval ยังไม่ครบ"; return 3; }
  guard_recorder || return $?
  set_phase serve || return 1
  run_worker cluster_serve 0 bash "$CLUSTER" up-c3 || { fail "เปิดแบบที่ 3 ไม่สำเร็จ"; return 1; }
  cluster smoke || { fail "cluster smoke ไม่ผ่าน"; return 1; }
  $PY "$STEPLIB" c1-items --hidden "$HIDDEN_DIR" --manifest "$MANIFEST" --nonce "$NONCE" \
    --out "$SESSION_DIR/c1_items.txt" --ids "$SESSION_DIR/c1_ids.txt" || { fail "สร้างรายการ C1 ไม่ได้"; return 1; }
  mark_done serve
  say "พร้อมขั้น C1: NGINX http://127.0.0.1:8080 (เครื่องเราเข้าผ่าน ssh -L) · 10 รายการแรกของ ORDER: $SESSION_DIR/c1_items.txt"
  say "ดึงไปวางใน /submit (ไฟล์นี้เป็นข้อมูลชุดลับ ห้าม commit) · เสร็จแล้วรัน: session.sh load"
}

# ---------------------------------------------------------------- load
step_load() {
  need_env || return $?
  [[ -f "$STATE/serve.done" ]] || warn "ยังไม่ได้ทำขั้น serve (C1) · ทำต่อได้แต่ต้องย้อนทำ C1 ไม่ได้หลังจากนี้"
  [[ -f "$STATE/load.done" ]] && { say "load ครบแล้ว · ข้าม"; return 0; }
  [[ "$(phase_rank "$(cur_phase)")" -gt "$(phase_rank load)" ]] && { fail "PHASE เลย load แล้ว"; return 3; }
  guard_recorder || return $?
  set_phase load || return 1
  local raw="$RESULTS/serving/loadgen_raw.jsonl" cfg n short=() up_done
  if [[ "$FAKE_MODEL" == 1 && -n "${REH_WARMUP_S:-}" ]]; then
    short=(--warmup-s "$REH_WARMUP_S" --measure-s "${REH_MEASURE_S:-8}")
    warn "FAKE_MODEL=1: ย่อเวลาต่อขั้นเป็น warm-up ${REH_WARMUP_S}s + วัด ${REH_MEASURE_S:-8}s (ซ้อมเท่านั้น)"
  fi
  mapfile -t common < <(loadgen_common)
  for cfg in c1 c2 c3; do
    up_done=0
    while :; do
      n="$($PY "$STEPLIB" load-next --raw "$raw" --config "$cfg")" || { fail "อ่าน loadgen_raw.jsonl ไม่ได้"; return 1; }
      [[ "$n" == done ]] && { say "$cfg ครบตามกติกาหยุดแล้ว"; break; }
      if [[ "$up_done" == 0 ]]; then
        run_worker "cluster_$cfg" 0 bash "$CLUSTER" "up-$cfg" || { fail "เปิดแบบ $cfg ไม่สำเร็จ"; return 1; }
        up_done=1
      fi
      run_worker "loadgen_${cfg}_$n" 0 "$PY" -u "$AI/loadgen/loadgen.py" --config "$cfg" --levels "$n" \
        "${common[@]}" "${short[@]}" || { fail "loadgen $cfg N=$n ล้ม"; return 1; }
    done
  done
  $PY "$AI/loadgen/summarize.py" --raw "$raw" --check "$RESULTS/serving/summary.json" || { fail "summarize.py --check ไม่ผ่าน"; return 1; }
  run_worker cluster_after_load 0 bash "$CLUSTER" up-c3 || warn "เปิดแบบที่ 3 กลับไม่สำเร็จ (failover จะลองอีกครั้ง)"
  mark_done load
}

# ---------------------------------------------------------------- failover
step_failover() {
  need_env || return $?
  local st; st="$($PY "$STEPLIB" failover-status --serving "$RESULTS/serving")"
  if [[ "$st" == done ]]; then
    say "failover ครบแล้ว (run 1) · ข้าม"
    $PY "$AI/loadgen/summarize.py" --raw "$RESULTS/serving/loadgen_raw.jsonl" --check "$RESULTS/serving/summary.json" || return 1
    [[ -f "$STATE/failover.done" ]] || mark_done failover
    return 0
  fi
  [[ "$st" == partial ]] && warn "มี failover ที่ค้างจากรอบก่อน · รอบนี้จะเป็น run ถัดไป (hw_checker ใช้รอบแรก)"
  [[ -f "$STATE/load.done" ]] || { fail "ยังไม่ได้ทำขั้น load ครบ (ต้องรู้ความจุของ c3)"; return 3; }
  guard_recorder || return $?
  set_phase failover || return 1
  run_worker cluster_failover 0 bash "$CLUSTER" up-c3 || { fail "เปิดแบบที่ 3 ไม่สำเร็จ"; return 1; }
  sleep 5
  mapfile -t common < <(loadgen_common)
  run_worker failover 0 "$PY" -u "$AI/loadgen/failover.py" "${common[@]}" \
    --stop-cmd "bash $CLUSTER stop-gpu1" || { fail "failover.py ล้ม"; return 1; }
  $PY "$AI/loadgen/summarize.py" --raw "$RESULTS/serving/loadgen_raw.jsonl" --check "$RESULTS/serving/summary.json" \
    || { fail "summarize.py --check ไม่ผ่าน"; return 1; }
  $PY - "$RESULTS/serving/summary.json" <<'PY'
import json, sys
f = json.load(open(sys.argv[1])).get("failover", {})
print(f"failover N_f={f.get('n_users')} · error [0,30)={f.get('errors_0_30')} [30,40)={f.get('errors_30_40')} "
      f"[40,90)={f.get('errors_40_90')} · {'ผ่าน' if f.get('pass') else 'ไม่ผ่าน'}")
PY
  mark_done failover
}

# ---------------------------------------------------------------- pack
make_video() {  # <phase> → $LIVE/timelapse/<phase>.mp4
  local ph="$1" frames="$LIVE/timelapse/frames" out="$LIVE/timelapse/$1.mp4" n crf=28 w=1280
  n="$(find "$frames" -maxdepth 1 -name "${ph}_*.jpg" 2>/dev/null | wc -l)"
  if [[ "$n" == 0 ]]; then warn "ไม่มีภาพ ${ph}_*.jpg ใน $frames · ไม่สร้าง $ph.mp4"; return 1; fi
  if [[ -s "$out" ]]; then say "$ph.mp4 มีอยู่แล้ว · ไม่สร้างใหม่"; return 0; fi
  (( n > 180 )) && warn "$ph มี $n ภาพ (> 180 = เกิน 60 นาทีที่ 20 วินาทีต่อภาพ)"
  while :; do
    ffmpeg -nostdin -loglevel error -y -framerate 1 -pattern_type glob -i "$frames/${ph}_*.jpg" \
      -vf "scale=$w:-2" -c:v libx264 -crf "$crf" -preset slow -pix_fmt yuv420p "$out.tmp.mp4" \
      || { fail "ffmpeg สร้าง $ph.mp4 ไม่ได้"; rm -f "$out.tmp.mp4"; return 1; }
    local sz; sz="$(stat -c %s "$out.tmp.mp4")"
    if (( sz <= 10 * 1024 * 1024 )) || [[ "$w" == 960 ]]; then break; fi
    warn "$ph.mp4 ใหญ่ $((sz / 1024)) KB > 10 MB · ลองใหม่ crf 32 กว้าง 960"; crf=32; w=960
  done
  mv -f "$out.tmp.mp4" "$out"
  say "$ph.mp4: $n ภาพ · $(( $(stat -c %s "$out") / 1024 )) KB"
}

step_pack() {
  need_env || return $?
  [[ "$(cur_phase)" == teardown && -f "$STATE/pack.done" ]] && { say "pack ครบแล้ว · ข้าม"; return 0; }
  [[ -f "$STATE/failover.done" ]] || [[ "${PACK_FORCE:-0}" == 1 ]] || { fail "ยังไม่ได้ทำ failover (PACK_FORCE=1 ถ้าตั้งใจ)"; return 3; }
  guard_recorder || return $?
  local bad=0 t_freeze
  if [[ "${PACK_KEEP_CLUSTER:-0}" != 1 ]]; then
    say "ปิด vLLM และ NGINX ให้ไฟล์ล็อกนิ่งก่อนเก็บ (nginx_access.log ห้ามเปลี่ยนหลังคัดลอก)"
    cluster down || warn "cluster down มีข้อผิดพลาด"
  fi
  mkdir -p "$LIVE/timelapse"
  make_video train || bad=1
  make_video eval || bad=1
  if [[ -d "$LIVE/timelapse/frames" && ! -s "$LIVE/timelapse/frames.csv" ]]; then
    $PY "$STEPLIB" frames-index --frames "$LIVE/timelapse/frames" --out "$LIVE/timelapse/frames.csv"
  fi
  t_freeze="$(now)"
  say "รอ heartbeat ที่ใหม่กว่าเวลาเก็บไฟล์ (recorder บันทึก sha256 ของวิดีโอและไฟล์ผลล่าสุด)"
  $PY "$STEPLIB" hb-wait --live "$LIVE" --phase "$(cur_phase)" --after "$t_freeze" --timeout "$HB_WAIT_S" || bad=1
  local shas
  shas="$($PY -c 'import json,sys; print(",".join(f["sha256"] for f in json.load(open(sys.argv[1]))["files"]))' \
          "$RESULTS/train/model-card.json")" || { fail "อ่าน model-card.json ไม่ได้"; return 1; }
  if $PY "$STEPLIB" hb-has --live "$LIVE" --sha "$shas" --not-phase teardown; then
    say "sha256 ของ asset ใน Release (adapter.tar.gz) อยู่ใน heartbeat ก่อน teardown แล้ว (K5)"
  else
    fail "sha256 ของ weights ยังไม่อยู่ใน heartbeat · ห้ามเข้า teardown"; return 1
  fi
  $PY "$STEPLIB" results-vs-hb --results "$RESULTS" --live "$LIVE" || { warn "มีไฟล์ใน results ที่ sha256 ล่าสุดยังไม่อยู่ใน heartbeat"; bad=1; }
  local vids=()
  for v in train eval; do [[ -s "$LIVE/timelapse/$v.mp4" ]] && vids+=("$(sha256sum "$LIVE/timelapse/$v.mp4" | cut -d' ' -f1)"); done
  ((${#vids[@]})) && { $PY "$STEPLIB" hb-has --live "$LIVE" --sha "$(IFS=,; echo "${vids[*]}")" || { warn "วิดีโอยังไม่อยู่ใน heartbeat"; bad=1; }; }
  # K3: recorder push ทุก 10 นาที · ช่อง last_push ของ heartbeat ล่าสุดต้องเป็น ok และสำเร็จไม่เกิน 11 นาที
  #     (เตือนอย่างเดียว · recorder ลองใหม่ทุก 60 s เอง · การไม่เข้า teardown ไม่ช่วยให้ push สำเร็จ)
  $PY "$STEPLIB" hb-push --live "$LIVE" || warn "push ล่าสุดของ recorder ไม่สำเร็จหรือเก่าเกิน 11 นาที (ดู ~/recorder.log · K3)"
  mkdir -p "$SESSION_DIR/pack"
  ( cd "$RESULTS" && find . -type f ! -name '*.tmp' -print0 | sort -z | xargs -0 sha256sum ) > "$SESSION_DIR/pack/sha256sums.txt"
  tar -C "$HW_ROOT" -czf "$SESSION_DIR/pack/results-$STUDENT_TAG.tar.gz.tmp" results \
    && mv -f "$SESSION_DIR/pack/results-$STUDENT_TAG.tar.gz.tmp" "$SESSION_DIR/pack/results-$STUDENT_TAG.tar.gz" \
    || { fail "สร้าง results tar ไม่ได้"; return 1; }
  say "ไฟล์ผลสำหรับดึงกลับ: $SESSION_DIR/pack/results-$STUDENT_TAG.tar.gz ($(du -h "$SESSION_DIR/pack/results-$STUDENT_TAG.tar.gz" | cut -f1)) · sha256sums.txt"
  if [[ "$bad" != 0 && "${PACK_FORCE:-0}" != 1 ]]; then
    fail "pack มีข้อที่ไม่ผ่าน (ดูด้านบน) · ยังไม่เข้า teardown · แก้แล้วรันซ้ำ หรือ PACK_FORCE=1"; return 1
  fi
  set_phase teardown || return 1
  mark_done pack
  # README ขั้นที่ 7.2: commit ล่าสุดของ evidence-live ต้องมี heartbeat ช่วง teardown (recorder push ทันทีที่เข้า teardown)
  say "รอ heartbeat ช่วง teardown ขึ้น origin/evidence-live (≤ ${HB_WAIT_S}s)"
  $PY "$STEPLIB" remote-hb --repo "$EVIDENCE_DIR" --phase teardown --timeout "$HB_WAIT_S" \
    || warn "ยังไม่เห็น heartbeat ช่วง teardown บน remote · push รอบสุดท้ายตอน kill recorder จะส่งให้ (ตรวจ final_push=ok)"
  say "ต่อไป (เครื่องเรา): vast_instance_end.json → ดึง results → kill recorder (ไม่ใช้ -9) รอ final_push=ok → ลบเครื่อง (local.md)"
}

# ---------------------------------------------------------------- status
step_status() {
  echo "PHASE: $(cur_phase) · HW_ROOT=$HW_ROOT · FAKE_MODEL=$FAKE_MODEL"
  local p; for p in "${PHASES[@]}"; do
    [[ -s "$STATE/phase_$p.first" ]] && echo "  เริ่มช่วง $p: $(date -u -d "@$(cat "$STATE/phase_$p.first")" +%FT%TZ)"
  done
  echo "ขั้นที่เสร็จ: $(cd "$STATE" && ls -1 ./*.done 2>/dev/null | sed 's|./||; s|\.done||' | tr '\n' ' ')"
  local f; for f in "$STATE"/*.pid; do
    [[ -e "$f" ]] || continue
    kill -0 "$(cat "$f")" 2>/dev/null && echo "worker ทำงาน: $(basename "$f" .pid) pid $(cat "$f")"
  done
  echo "heartbeat อายุ $($PY "$STEPLIB" hb-age --live "$LIVE" 2>/dev/null) วินาที · recorder: $(pgrep -f '[r]ecorder\.py' | tr '\n' ' ')"
  echo "push: $($PY "$STEPLIB" hb-push --live "$LIVE" 2>/dev/null)"
  if [[ "$(cur_phase)" == train ]]; then echo "งบช่วง train เหลือ $(( ( $(phase_first train) + TRAIN_PHASE_MAX_MIN * 60 - $(now) ) / 60 )) นาที"; fi
  cluster status 2>/dev/null || true
}

# ---------------------------------------------------------------- main
main() {
  local cmd="${1:-}"
  case "$cmd" in
    install|preflight|data|train|eval|serve|load|failover|pack|all-until-serve) ;;
    status) step_status; return 0 ;;
    -h|--help|help|"") usage; [[ -n "$cmd" ]]; return $? ;;
    *) usage; return 2 ;;
  esac
  if [[ "$FAKE_MODEL" != 1 && -n "${REH_WARMUP_S:-}" ]]; then fail "REH_WARMUP_S ใช้ได้เฉพาะ FAKE_MODEL=1"; return 2; fi
  exec 9>"$SESSION_DIR/session.lock"
  if ! flock -n 9; then fail "มีขั้นอื่นของ session.sh กำลังรันอยู่ (lock $SESSION_DIR/session.lock)"; return 75; fi
  local log="$LOGS/$cmd-$(date -u +%Y%m%dT%H%M%SZ).log"
  exec > >(tee -a "$log" 9>&-) 2>&1
  say "เริ่ม $cmd · ล็อก $log · FAKE_MODEL=$FAKE_MODEL"
  journal "START $cmd"
  local rc=0 s
  if [[ "$cmd" == all-until-serve ]]; then
    for s in install preflight data train eval serve; do
      if [[ -f "$STATE/$s.done" && "$s" == install ]]; then say "== install ทำแล้ว ($(cat "$STATE/install.done")) · ข้าม"; continue; fi
      say "== ขั้น $s"
      "step_${s//-/_}"; rc=$?
      journal "END $s rc=$rc"
      [[ "$rc" == 0 ]] || { fail "หยุดที่ขั้น $s (exit $rc) · แก้แล้วรัน all-until-serve ซ้ำได้ (ขั้นที่ครบจะข้าม)"; break; }
    done
  else
    "step_${cmd//-/_}"; rc=$?
  fi
  journal "END $cmd rc=$rc"
  say "จบ $cmd exit $rc"
  return "$rc"
}

main "$@"
