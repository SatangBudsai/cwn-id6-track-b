#!/usr/bin/env bash
# cluster.sh · เปิด/ปิด Serving ของ SupportTriage (แทร็ก B · ป้ายเครื่อง hw-6b-lraogo)
#
# คำสั่ง (ทุกคำสั่ง up-* รอจน replica ตอบ /v1/models ครบทั้ง base และ triage และ NGINX ตอบ /healthz):
#   up-c1      แบบที่ 1: 1 replica บน GPU 0 (พอร์ต 8001) --max-num-seqs 1          + nginx_c1.conf
#   up-c2      แบบที่ 2: 1 replica บน GPU 0 (พอร์ต 8001) --max-num-seqs $C2_MAX_NUM_SEQS + nginx_c2.conf
#   up-c3      แบบที่ 3: replica บน GPU 0 (8001) และ GPU 1 (8002) หลัง least_conn   + nginx.conf
#   stop-gpu1  หยุด process ทั้งหมดของกลุ่ม GPU 1 (พอร์ต 8002) ทันที (ใช้ในการทดสอบ Failover)
#   down       หยุด replica ทั้งหมดและ NGINX แล้วรอจน GPU ว่าง
#   status     แสดงสถานะ replica และ NGINX
#   smoke      ยิงผ่าน NGINX: ไม่มี key → 401 · มี key → 200 สตรีมจบด้วย [DONE] · base และ triage
#
# ตัวแปรแวดล้อม (อ่านจาก ai/serve/serve.env ถ้ามี):
#   FAKE_MODEL=1        ใช้ fake_vllm.py แทน vLLM (ไม่ต้องมี GPU) · ค่าเริ่มต้น 0
#   AI_API_KEY          API key ที่ NGINX ตรวจ · ไม่ตั้งจะอ่าน/สร้างที่ $KEY_FILE
#   KEY_FILE            ai/serve/.secrets/api_key (chmod 600 · ไม่ commit)
#   KEY_CONF            /etc/nginx/api_key.conf (ไฟล์ที่ nginx*.conf include · ไม่ commit)
#   LOG_DIR             <hw>/results/serving (nginx_access.log · nginx_error.log · สำเนา nginx*.conf)
#   RUN_DIR             ai/serve/.run (pid · ล็อกของ replica · config ที่ใช้งานอยู่)
#   C2_MAX_NUM_SEQS=256 C3_MAX_NUM_SEQS=256 READY_TIMEOUT=900 (วินาที) · KEEP_GPU1=1 (c1/c2 ไม่ปิด GPU 1)
#   NGINX_BIN=nginx     NGINX_PORT=8080 (ต้องตรงกับ listen ใน nginx*.conf)
#   ตัวแปรของ vllm_replica.sh: BASE_MODEL ADAPTER_DIR MAX_LORA_RANK GPU_MEM_UTIL MAX_MODEL_LEN VLLM_EXTRA_ARGS
set -euo pipefail

SERVE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
[[ -f "$SERVE_DIR/serve.env" ]] && { set -a; . "$SERVE_DIR/serve.env"; set +a; }

export HW_ROOT="${HW_ROOT:-$(cd "$SERVE_DIR/../../.." && pwd)}"
export FAKE_MODEL="${FAKE_MODEL:-0}"
LOG_DIR="${LOG_DIR:-$HW_ROOT/results/serving}"
RUN_DIR="${RUN_DIR:-$SERVE_DIR/.run}"
KEY_FILE="${KEY_FILE:-$SERVE_DIR/.secrets/api_key}"
KEY_CONF="${KEY_CONF:-/etc/nginx/api_key.conf}"
NGINX_BIN="${NGINX_BIN:-nginx}"
NGINX_PORT="${NGINX_PORT:-8080}"
C1_MAX_NUM_SEQS=1
C2_MAX_NUM_SEQS="${C2_MAX_NUM_SEQS:-256}"
C3_MAX_NUM_SEQS="${C3_MAX_NUM_SEQS:-256}"
READY_TIMEOUT="${READY_TIMEOUT:-900}"
# KEEP_GPU1=1: up-c1/up-c2 ไม่ปิด replica ของ GPU 1 (NGINX c1/c2 ไม่ส่งงานไปหา แต่ GPU 1 ยังมีหน่วยความจำใช้ตลอดช่วง load · K4)
KEEP_GPU1="${KEEP_GPU1:-0}"
STOP_TIMEOUT="${STOP_TIMEOUT:-60}"

# ค่าตายตัวใน nginx*.conf ที่ cluster.sh แทนตอน render (ไฟล์ที่ commit ไม่ถูกแก้)
TPL_LOG_DIR="/root/hw/results/serving"
TPL_KEY_CONF="/etc/nginx/api_key.conf"
TPL_PID="/run/hw_nginx.pid"
ACTIVE_CONF="$RUN_DIR/nginx_active.conf"
NGINX_PID="$RUN_DIR/nginx.pid"

# ---------------------------------------------------------------- utils
ts()   { date -u '+%Y-%m-%dT%H:%M:%SZ'; }
now()  { python3 -c 'import time; print(f"{time.time():.3f}")'; }
log()  { printf '[cluster %s] %s\n' "$(ts)" "$*" >&2; }
die()  { printf '[cluster %s] ERROR: %s\n' "$(ts)" "$*" >&2; exit 1; }
usage() { sed -n '2,23p' "$0" | sed 's/^# \{0,1\}//'; }
need() { command -v "$1" >/dev/null 2>&1 || die "ต้องมีคำสั่ง '$1'"; }

port_of() { case "$1" in 0) echo 8001 ;; 1) echo 8002 ;; *) die "gpu ไม่รู้จัก: $1" ;; esac; }
http_code() { curl -s -o /dev/null -w '%{http_code}' --max-time "${2:-3}" "$1" 2>/dev/null || true; }

preflight() {
  need curl; need python3; need setsid
  mkdir -p "$RUN_DIR" "$LOG_DIR"
  if [[ "$FAKE_MODEL" != "1" ]]; then
    need nvidia-smi
    command -v "${VLLM_BIN:-vllm}" >/dev/null 2>&1 || die "ไม่พบ ${VLLM_BIN:-vllm} (ติดตั้งใน venv แยก: python3 -m venv ~/venv-vllm && ~/venv-vllm/bin/pip install -r ai/serve/requirements-vllm.txt แล้วตั้ง VLLM_BIN=~/venv-vllm/bin/vllm) หรือใช้ FAKE_MODEL=1"
  fi
}

# ---------------------------------------------------------------- API key
# key อยู่ใน $KEY_CONF ซึ่ง nginx*.conf include เข้ามา · ไม่พิมพ์ค่า key ลงจอหรือล็อก
load_key() {
  local key="${AI_API_KEY:-}"
  if [[ -z "$key" && -s "$KEY_FILE" ]]; then key="$(tr -d '\r\n' < "$KEY_FILE")"; fi
  if [[ -z "$key" ]]; then
    mkdir -p "$(dirname "$KEY_FILE")"; chmod 700 "$(dirname "$KEY_FILE")"
    key="$(python3 -c 'import secrets; print(secrets.token_hex(24))')"
    ( umask 077; printf '%s\n' "$key" > "$KEY_FILE" )
    log "สร้าง API key ใหม่ที่ $KEY_FILE (ใส่ค่านี้ใน AI_API_KEY ของ .env บนเครื่องเรา)"
  fi
  [[ "$key" =~ ^[A-Za-z0-9._~+/=-]+$ && ${#key} -ge 16 && ${#key} -le 256 ]] || die "AI_API_KEY ต้องยาว 16–256 ตัว และใช้ได้เฉพาะ A-Z a-z 0-9 . _ ~ + / = -"
  printf '%s' "$key"
}

write_key_conf() {
  local key tmp; key="$(load_key)"
  mkdir -p "$(dirname "$KEY_CONF")"
  tmp="$(mktemp "$(dirname "$KEY_CONF")/.api_key.XXXXXX")"
  {
    echo "# สร้างโดย ai/serve/cluster.sh · ห้าม commit"
    echo 'set $key_ok 0;'
    printf 'if ($http_authorization = "Bearer %s") {\n    set $key_ok 1;\n}\n' "$key"
  } > "$tmp"
  chmod 600 "$tmp"; mv -f "$tmp" "$KEY_CONF"
}

# ---------------------------------------------------------------- NGINX
conf_src() { case "$1" in c1) echo "$SERVE_DIR/nginx_c1.conf" ;; c2) echo "$SERVE_DIR/nginx_c2.conf" ;;
                          c3) echo "$SERVE_DIR/nginx.conf" ;; *) die "config ไม่รู้จัก: $1" ;; esac; }

render_conf() {  # $1 = c1|c2|c3 → $ACTIVE_CONF
  local src; src="$(conf_src "$1")"
  [[ -f "$src" ]] || die "ไม่พบ $src"
  for v in "$LOG_DIR" "$KEY_CONF" "$NGINX_PID"; do [[ "$v" != *[\|\&\\]* ]] || die "path มีอักขระ | & \\ ไม่ได้: $v"; done
  sed -e "s|$TPL_LOG_DIR|$LOG_DIR|g" -e "s|$TPL_KEY_CONF|$KEY_CONF|g" -e "s|$TPL_PID|$NGINX_PID|g" \
      "$src" > "$ACTIVE_CONF.tmp"
  mv -f "$ACTIVE_CONF.tmp" "$ACTIVE_CONF"
  echo "$1" > "$RUN_DIR/active_config"
  # สำเนาไฟล์ config ที่ใช้จริงไว้ใน results/serving (ไม่มีค่า key เพราะ key อยู่ในไฟล์ include)
  [[ "$(cd "$(dirname "$src")" && pwd)" == "$(cd "$LOG_DIR" && pwd)" ]] || cp -f "$src" "$LOG_DIR/$(basename "$src")"
}

nginx_running() { [[ -s "$NGINX_PID" ]] && kill -0 "$(cat "$NGINX_PID")" 2>/dev/null; }

nginx_up() {  # $1 = c1|c2|c3
  need "$NGINX_BIN"
  write_key_conf
  render_conf "$1"
  "$NGINX_BIN" -t -q -c "$ACTIVE_CONF" || die "nginx -t ไม่ผ่าน ($ACTIVE_CONF)"
  if nginx_running; then
    log "reload NGINX → $1 (ล็อกเขียนต่อไฟล์เดิม)"
    "$NGINX_BIN" -c "$ACTIVE_CONF" -s reload
  else
    [[ "$(http_code "http://127.0.0.1:$NGINX_PORT/healthz")" == "000" ]] \
      || die "พอร์ต $NGINX_PORT ถูกใช้อยู่โดย process อื่น (ไม่ใช่ NGINX ของ cluster.sh)"
    log "เปิด NGINX ($1) พอร์ต $NGINX_PORT · ล็อกที่ $LOG_DIR"
    "$NGINX_BIN" -c "$ACTIVE_CONF"
  fi
  local i
  for ((i = 0; i < 50; i++)); do
    [[ "$(http_code "http://127.0.0.1:$NGINX_PORT/healthz")" == "200" ]] && { sleep 0.5; return 0; }
    sleep 0.2
  done
  die "NGINX ไม่ตอบ /healthz ที่พอร์ต $NGINX_PORT"
}

nginx_down() {
  if nginx_running; then
    log "ปิด NGINX"
    "$NGINX_BIN" -c "$ACTIVE_CONF" -s quit 2>/dev/null || kill "$(cat "$NGINX_PID")" 2>/dev/null || true
    local i; for ((i = 0; i < 100; i++)); do nginx_running || break; sleep 0.2; done
    nginx_running && { kill -9 "$(cat "$NGINX_PID")" 2>/dev/null || true; }
  fi
  rm -f "$NGINX_PID" "$RUN_DIR/active_config"
}

# ---------------------------------------------------------------- replicas
rpid()  { echo "$RUN_DIR/replica_$1.pid"; }
rcfg()  { echo "$RUN_DIR/replica_$1.cfg"; }
rlog()  { echo "$RUN_DIR/replica_$1.log"; }
replica_alive() { [[ -s "$(rpid "$1")" ]] && kill -0 "$(cat "$(rpid "$1")")" 2>/dev/null; }
replica_want_cfg() { echo "seqs=$2 fake=$FAKE_MODEL base=${BASE_MODEL:-Qwen/Qwen3-4B-Instruct-2507} adapter=${ADAPTER_DIR:-$HW_ROOT/results/train/adapter}"; }

gpu_busy_pids() {  # pid ที่ยังใช้ GPU ใบนี้ (โหมดจริงเท่านั้น)
  [[ "$FAKE_MODEL" == "1" ]] && return 0
  nvidia-smi -i "$1" --query-compute-apps=pid --format=csv,noheader 2>/dev/null | tr -d ' ' | grep -E '^[0-9]+$' || true
}

wait_gpu_free() {  # $1 gpu $2 timeout
  [[ "$FAKE_MODEL" == "1" ]] && return 0
  local i busy
  for ((i = 0; i < $2; i++)); do
    busy="$(gpu_busy_pids "$1")"; [[ -z "$busy" ]] && return 0; sleep 1
  done
  log "คำเตือน: GPU $1 ยังมี process ใช้อยู่: $(echo "$busy" | tr '\n' ' ')(เช่น VLLM::EngineCore ค้าง · ตรวจ nvidia-smi)"
  return 1
}

stop_replica() {  # $1 gpu  $2 signal (TERM|KILL)
  local gpu="$1" sig="${2:-TERM}" port pid i
  port="$(port_of "$gpu")"
  if [[ -s "$(rpid "$gpu")" ]]; then
    pid="$(cat "$(rpid "$gpu")")"
    # replica เปิดด้วย setsid → pid = process group · kill ทั้งกลุ่มรวม VLLM::EngineCore
    kill -s "$sig" -- "-$pid" 2>/dev/null || kill -s "$sig" "$pid" 2>/dev/null || true
    for ((i = 0; i < STOP_TIMEOUT * 5; i++)); do kill -0 "$pid" 2>/dev/null || break; sleep 0.2; done
    if kill -0 "$pid" 2>/dev/null; then kill -9 -- "-$pid" 2>/dev/null || kill -9 "$pid" 2>/dev/null || true; fi
  fi
  # เก็บตกทุก process ที่ยังฟังพอร์ตของกลุ่มนี้ (เช่นเปิดด้วยมือ)
  pkill "-$sig" -f "[-]-port $port( |\$)" 2>/dev/null || true
  rm -f "$(rpid "$gpu")" "$(rcfg "$gpu")"
  for ((i = 0; i < 50; i++)); do
    [[ "$(http_code "http://127.0.0.1:$port/v1/models" 1)" == "000" ]] && return 0; sleep 0.2
  done
  pkill -9 -f "[-]-port $port( |\$)" 2>/dev/null || true
}

start_replica() {  # $1 gpu  $2 max_num_seqs
  local gpu="$1" seqs="$2" port want pid
  port="$(port_of "$gpu")"; want="$(replica_want_cfg "$gpu" "$seqs")"
  if replica_alive "$gpu" && [[ "$(cat "$(rcfg "$gpu")" 2>/dev/null)" == "$want" ]]; then
    log "GPU $gpu (พอร์ต $port) เปิดอยู่แล้วด้วยค่าเดียวกัน ($want)"; return 0
  fi
  if replica_alive "$gpu"; then log "GPU $gpu: ค่าเปลี่ยน → ปิด replica เดิม"; stop_replica "$gpu" TERM; fi
  [[ "$(http_code "http://127.0.0.1:$port/v1/models" 1)" == "000" ]] \
    || die "พอร์ต $port ถูกใช้อยู่โดย process ที่ cluster.sh ไม่ได้เปิด (ปิดก่อน หรือรัน '$0 down')"
  wait_gpu_free "$gpu" 60 || die "GPU $gpu ไม่ว่าง · เปิด replica ไม่ได้"
  log "เปิด replica GPU $gpu พอร์ต $port (CUDA_VISIBLE_DEVICES=$gpu · max-num-seqs $seqs · fake=$FAKE_MODEL) · ล็อก $(rlog "$gpu")"
  printf '\n===== %s start gpu=%s %s =====\n' "$(ts)" "$gpu" "$want" >> "$(rlog "$gpu")"
  CUDA_VISIBLE_DEVICES="$gpu" setsid "$SERVE_DIR/vllm_replica.sh" "$gpu" "$seqs" \
    >> "$(rlog "$gpu")" 2>&1 < /dev/null &
  pid=$!
  echo "$pid" > "$(rpid "$gpu")"
  echo "$want" > "$(rcfg "$gpu")"
}

wait_replica_ready() {  # $1 gpu
  local gpu="$1" port t0 body
  port="$(port_of "$gpu")"; t0=$SECONDS
  while (( SECONDS - t0 < READY_TIMEOUT )); do
    replica_alive "$gpu" || { tail -n 40 "$(rlog "$gpu")" >&2 || true; die "replica GPU $gpu ตายระหว่างเปิด (ดู $(rlog "$gpu"))"; }
    body="$(curl -sf --max-time 3 "http://127.0.0.1:$port/v1/models" 2>/dev/null || true)"
    if [[ "$body" == *'"base"'* && "$body" == *'"triage"'* ]]; then
      log "GPU $gpu พร้อม (พอร์ต $port · โมเดล base และ triage · $((SECONDS - t0)) วินาที)"; return 0
    fi
    sleep 2
  done
  tail -n 40 "$(rlog "$gpu")" >&2 || true
  die "replica GPU $gpu ไม่พร้อมภายใน $READY_TIMEOUT วินาที"
}

wait_proxy_ready() {  # ยิง /v1/models ผ่าน NGINX พร้อม key → ต้องได้ 200
  local key code i; key="$(load_key)"
  for ((i = 0; i < 30; i++)); do
    code="$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 -H "Authorization: Bearer $key" \
            "http://127.0.0.1:$NGINX_PORT/v1/models" 2>/dev/null || true)"
    [[ "$code" == "200" ]] && return 0; sleep 1
  done
  die "NGINX → upstream ยังไม่ตอบ 200 (ได้ $code)"
}

# ---------------------------------------------------------------- commands
cmd_up() {  # $1 = c1|c2|c3
  local cfg="$1"; preflight
  case "$cfg" in
    c1) [[ "$KEEP_GPU1" == 1 ]] || stop_replica 1 TERM; start_replica 0 "$C1_MAX_NUM_SEQS" ;;
    c2) [[ "$KEEP_GPU1" == 1 ]] || stop_replica 1 TERM; start_replica 0 "$C2_MAX_NUM_SEQS" ;;
    c3) start_replica 0 "$C3_MAX_NUM_SEQS"; start_replica 1 "$C3_MAX_NUM_SEQS" ;;
  esac
  wait_replica_ready 0
  [[ "$cfg" == "c3" ]] && wait_replica_ready 1
  nginx_up "$cfg"
  wait_proxy_ready
  log "พร้อม: $cfg · NGINX http://127.0.0.1:$NGINX_PORT · โมเดล base และ triage"
  cmd_status
}

cmd_stop_gpu1() {
  local t0 t1
  mkdir -p "$RUN_DIR"
  t0="$(now)"
  stop_replica 1 "${STOP_SIGNAL:-KILL}"
  t1="$(now)"
  wait_gpu_free 1 15 || true
  printf '{"event":"stop-gpu1","port":8002,"signal":"%s","t_stop":%s,"t_done":%s}\n' \
    "${STOP_SIGNAL:-KILL}" "$t0" "$t1" | tee -a "$RUN_DIR/events.jsonl"
  log "หยุดกลุ่ม GPU 1 (พอร์ต 8002) แล้ว · NGINX ยังใช้ config เดิม และส่งต่อไป GPU 0 เอง"
}

cmd_down() {
  mkdir -p "$RUN_DIR"
  log "ปิด replica ทั้งหมด"
  stop_replica 1 TERM
  stop_replica 0 TERM
  nginx_down
  wait_gpu_free 0 60 || true
  wait_gpu_free 1 60 || true
  log "ปิดครบแล้ว"
}

cmd_status() {
  local gpu port body active=""
  [[ -s "$RUN_DIR/active_config" ]] && active="$(cat "$RUN_DIR/active_config")"
  for gpu in 0 1; do
    port="$(port_of "$gpu")"
    body="$(curl -sf --max-time 2 "http://127.0.0.1:$port/v1/models" 2>/dev/null || true)"
    if replica_alive "$gpu"; then
      printf 'gpu%s  port %s  pid %-7s %-5s %s\n' "$gpu" "$port" "$(cat "$(rpid "$gpu")")" \
        "$([[ -n "$body" ]] && echo up || echo boot)" "$(cat "$(rcfg "$gpu")" 2>/dev/null)"
    else
      printf 'gpu%s  port %s  %s\n' "$gpu" "$port" "$([[ -n "$body" ]] && echo 'up (ไม่ได้เปิดโดย cluster.sh)' || echo down)"
    fi
  done
  if nginx_running; then
    printf 'nginx port %s  pid %-7s config %s  healthz %s\n' "$NGINX_PORT" "$(cat "$NGINX_PID")" "${active:-?}" \
      "$(http_code "http://127.0.0.1:$NGINX_PORT/healthz")"
  else
    echo "nginx down"
  fi
}

cmd_smoke() {  # ตรวจ contract ผ่าน NGINX
  local key base="http://127.0.0.1:$NGINX_PORT" tmp code model fail=0
  key="$(load_key)"; tmp="$(mktemp -d)"
  code="$(curl -s -o /dev/null -w '%{http_code}' -X POST "$base/v1/chat/completions" -d '{}')"
  [[ "$code" == "401" ]] && log "smoke ไม่มี key → 401 ✓" || { log "smoke ไม่มี key → $code ✗"; fail=1; }
  code="$(curl -s -o /dev/null -w '%{http_code}' -X POST -H 'Authorization: Bearer wrong-key-000000' "$base/v1/chat/completions" -d '{}')"
  [[ "$code" == "401" ]] && log "smoke key ผิด → 401 ✓" || { log "smoke key ผิด → $code ✗"; fail=1; }
  code="$(http_code "$base/healthz")"
  [[ "$code" == "200" ]] && log "smoke /healthz → 200 ✓" || { log "smoke /healthz → $code ✗"; fail=1; }
  for model in triage base; do
    code="$(curl -sN -D "$tmp/h" -o "$tmp/b" -w '%{http_code}' --max-time 60 -X POST "$base/v1/chat/completions" \
      -H "Authorization: Bearer $key" -H 'Content-Type: application/json' -H 'X-Attempt: 1' \
      -d '{"model":"'"$model"'","stream":true,"stream_options":{"include_usage":true},"temperature":0,"max_tokens":256,"logprobs":true,"top_logprobs":1,"messages":[{"role":"system","content":"Classify the customer message. Answer JSON {\"category\",\"intent\",\"reply\"}."},{"role":"user","content":"I want my money back for order 123"}]}')"
    if python3 - "$tmp/h" "$tmp/b" "$code" "$model" <<'PY'
import json, math, re, sys
h, b, code, model = open(sys.argv[1]).read(), open(sys.argv[2]).read(), sys.argv[3], sys.argv[4]
assert code == "200", f"HTTP {code}"
rid = re.search(r"(?im)^x-request-id:\s*([0-9a-f]+)\s*$", h); ups = re.search(r"(?im)^x-upstream:\s*(\S+)", h)
assert rid and len(rid.group(1)) == 32, "X-Request-Id 32 hex"
assert ups and re.fullmatch(r"127\.0\.0\.1:800[12]", ups.group(1)), f"X-Upstream {ups and ups.group(1)}"
events = [l[6:] for l in b.splitlines() if l.startswith("data: ")]
assert events and events[-1] == "[DONE]", "stream must end with [DONE]"
text, lps, usage = "", [], None
for e in events[:-1]:
    o = json.loads(e)
    if o.get("usage"): usage = o["usage"]
    for c in o.get("choices", []):
        piece = c.get("delta", {}).get("content") or ""
        text += piece
        # vLLM 0.35 ส่ง logprob ของ token หยุด (<|im_end|>) มาในก้อนสุดท้ายที่ content ว่าง · นับเฉพาะก้อนที่มีข้อความ (แบบเดียวกับ dispatcher ของเว็บ)
        if piece:
            lps += (c.get("logprobs") or {}).get("content") or []
ans = json.loads(text)
assert list(ans) == ["category", "intent", "reply"], f"keys {list(ans)}"
assert usage and usage["completion_tokens"] >= 2, "usage.completion_tokens"
assert "".join(x["token"] for x in lps) == text, "logprob tokens must rebuild raw.text"
i = re.search(r'"category"\s*:\s*"', text).end(); j = i + len(ans["category"])  # JSON ของ triage ไม่มีช่องว่างหลัง :
pos, s = 0, 0.0
for x in lps:
    if pos < j and pos + len(x["token"]) > i: s += x["logprob"]
    pos += len(x["token"])
print(f"  {model}: upstream={ups.group(1)} category={ans['category']} intent={ans['intent']} "
      f"conf_pct={math.floor(math.exp(s) * 100)} completion_tokens={usage['completion_tokens']} reply_len={len(ans['reply'].strip())}")
PY
    then log "smoke $model → 200 สตรีมครบตาม contract ✓"; else log "smoke $model ✗"; fail=1; fi
  done
  rm -rf "$tmp"
  return "$fail"
}

case "${1:-}" in
  up-c1)      cmd_up c1 ;;
  up-c2)      cmd_up c2 ;;
  up-c3)      cmd_up c3 ;;
  stop-gpu1)  cmd_stop_gpu1 ;;
  down)       cmd_down ;;
  status)     cmd_status ;;
  smoke)      cmd_smoke ;;
  -h|--help|help) usage ;;
  *)          usage; exit 2 ;;
esac
