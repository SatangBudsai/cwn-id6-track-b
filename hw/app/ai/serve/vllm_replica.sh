#!/usr/bin/env bash
# vllm_replica.sh · เปิด vLLM 1 replica บน GPU 1 ใบ (ทำงาน foreground · cluster.sh เรียกแบบ background)
#
#   vllm_replica.sh <gpu> [max_num_seqs]
#     gpu 0 → พอร์ต 8001 (CUDA_VISIBLE_DEVICES=0) · gpu 1 → พอร์ต 8002 (CUDA_VISIBLE_DEVICES=1)
#
# โมเดลที่เรียกได้ (ชื่อตาม DESIGN.md ข้อ 5.1):
#   base   = Qwen/Qwen3-4B-Instruct-2507 ไม่ใส่ adapter (Baseline)
#   triage = base + LoRA adapter จาก ADAPTER_DIR (โมเดลที่เทรน)
#
# ตัวแปรแวดล้อม (ทุกตัวมีค่าเริ่มต้น):
#   BASE_MODEL       Qwen/Qwen3-4B-Instruct-2507
#   ADAPTER_DIR      <hw>/results/train/adapter (โฟลเดอร์ที่มี adapter_config.json)
#   MAX_LORA_RANK    อ่าน r จาก adapter_config.json (ปัดขึ้นเป็น 8/16/32/64/128/256)
#   GPU_MEM_UTIL     0.90
#   MAX_MODEL_LEN    2048
#   VLLM_BIN         vllm
#   VLLM_EXTRA_ARGS  อาร์กิวเมนต์เพิ่ม เช่น "--enforce-eager"
#   FAKE_MODEL=1     ใช้ fake_vllm.py แทน vLLM (ไม่ต้องมี GPU · ใช้ทดสอบ contract/NGINX/cluster.sh)
set -euo pipefail

SERVE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
HW_ROOT="${HW_ROOT:-$(cd "$SERVE_DIR/../../.." && pwd)}"

usage() { sed -n '2,20p' "$0" | sed 's/^# \{0,1\}//'; exit 2; }
[[ $# -ge 1 ]] || usage
GPU="$1"
MAX_NUM_SEQS="${2:-256}"
case "$GPU" in
  0) PORT=8001 ;;
  1) PORT=8002 ;;
  *) echo "vllm_replica.sh: gpu ต้องเป็น 0 หรือ 1 (ได้ '$GPU')" >&2; exit 2 ;;
esac
[[ "$MAX_NUM_SEQS" =~ ^[1-9][0-9]*$ ]] || { echo "vllm_replica.sh: max_num_seqs ต้องเป็นจำนวนเต็มบวก" >&2; exit 2; }

# กลุ่ม GPU 0 → CUDA_VISIBLE_DEVICES=0 · กลุ่ม GPU 1 → CUDA_VISIBLE_DEVICES=1 (ตามโจทย์กลาง)
export CUDA_VISIBLE_DEVICES="$GPU"

BASE_MODEL="${BASE_MODEL:-Qwen/Qwen3-4B-Instruct-2507}"
ADAPTER_DIR="${ADAPTER_DIR:-$HW_ROOT/results/train/adapter}"
GPU_MEM_UTIL="${GPU_MEM_UTIL:-0.90}"
MAX_MODEL_LEN="${MAX_MODEL_LEN:-2048}"

if [[ "${FAKE_MODEL:-0}" == "1" ]]; then
  exec python3 "$SERVE_DIR/fake_vllm.py" --host 127.0.0.1 --port "$PORT" --gpu "$GPU" \
       --max-num-seqs "$MAX_NUM_SEQS" --base-model "$BASE_MODEL"
fi

[[ -f "$ADAPTER_DIR/adapter_config.json" ]] || {
  echo "vllm_replica.sh: ไม่พบ $ADAPTER_DIR/adapter_config.json (ตั้ง ADAPTER_DIR ให้ชี้โฟลเดอร์ adapter)" >&2; exit 1; }

if [[ -z "${MAX_LORA_RANK:-}" ]]; then
  r="$(python3 -c 'import json,sys; print(int(json.load(open(sys.argv[1])).get("r", 16)))' \
        "$ADAPTER_DIR/adapter_config.json" 2>/dev/null || echo 16)"
  MAX_LORA_RANK=8
  for v in 8 16 32 64 128 256; do MAX_LORA_RANK=$v; (( r <= v )) && break; done
fi

VLLM_BIN="${VLLM_BIN:-vllm}"
# shellcheck disable=SC2206
EXTRA=( ${VLLM_EXTRA_ARGS:-} )

echo "vllm_replica: gpu=$GPU port=$PORT max_num_seqs=$MAX_NUM_SEQS base=$BASE_MODEL adapter=$ADAPTER_DIR max_lora_rank=$MAX_LORA_RANK" >&2
exec "$VLLM_BIN" serve "$BASE_MODEL" \
  --host 127.0.0.1 --port "$PORT" \
  --served-model-name base \
  --enable-lora --max-loras 1 --max-lora-rank "$MAX_LORA_RANK" \
  --lora-modules "triage=$ADAPTER_DIR" \
  --max-num-seqs "$MAX_NUM_SEQS" \
  --gpu-memory-utilization "$GPU_MEM_UTIL" \
  --max-model-len "$MAX_MODEL_LEN" \
  --max-logprobs 5 \
  --dtype bfloat16 \
  --generation-config vllm \
  "${EXTRA[@]}"
